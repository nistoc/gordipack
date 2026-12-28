# -*- coding: utf-8 -*-
"""read-guard — отказ чтения мимо службы: файл базы контура отвечает отказом каждой программе, которая открывает его сама.

    python <контур>/.mezosync/scripts/read-guard.py              включить
    python <контур>/.mezosync/scripts/read-guard.py --dry-run    проверить условия и сказать, что было бы сделано
    python <контур>/.mezosync/scripts/read-guard.py --remove     снять: база возвращается на прежнее место
    --db <путь>    база, если не своего контура

ЗАЧЕМ. Программы контура читают базу через службу. Чужая программа или команда, набранная руками, открывает файл сама и читает мимо
неё: берёт таблицы напрямую, без правил чтения и без ожидания записи. Отказ делает так, что мимо службы прочесть нечего.

КАК УСТРОЕНО. База переезжает в <каталог базы>/wall/base/, а на её месте остаётся указатель — маленькая база, где под именем каждой
таблицы стоит представление с теми же столбцами. На любой запрос оно отвечает «no such function: база_открывается_только_через_службу_…».
Служба узнаёт указатель по числу в заголовке и открывает настоящий файл; программы и роли называют прежний путь, ни одна команда не
меняется. Программам, которые открывают файл сами по праву (копия базы, установщик, шаги схемы), путь даёт mezo_paths.real_db.

ПОРЯДОК ПЕРЕЕЗДА: занять базу одному и сбросить её журнал в файл → собрать указатель рядом → убедиться, что файл больше ни у кого не
открыт, и перенести его → сверить число таблиц → поставить указатель. Базу держит другая программа — отказ, не изменено ничего. Обрыв
между переносом и указателем: база цела на новом месте, каждая команда контура называет эту программу, и повтор доводит дело до конца.
--remove кладёт базу поверх указателя одним действием. Одновременно идёт одна такая команда: вторая ждёт несколько секунд и отказывает.

УСЛОВИЯ ВКЛЮЧЕНИЯ (проверяются и при --dry-run); не выполнено хоть одно — отказ, база не тронута:
  · файл базы не открыт у другой программы, а у нового места базы нет непустого журнала SQLite;
  · служба контура цела и умеет открывать базу за указателем;
  · система отвечает, открыт ли файл базы у другой программы: Windows и Linux — да, macOS — нет, там отказ не включается;
  · программы пакета, стоящие в контуре, файл базы по прежнему адресу сами не открывают (разбор кода — db_opens.py).
Программы самого контура, которые открывают базу сами, называются строкой: после включения они получат отказ. Просматриваются каталог
программ, второй каталог установки и .mezosync/local, на любой глубине.

УКАЗАТЕЛЬ НЕ ОТСТАЁТ: шаг схемы, записанный в журнал схемы, обновляет его сам (schema_journal.py). Отстал всё же — guard-wall.py говорит об
этом, а повтор этой команды его обновляет.

ГРАНИЦА: это защита от случайного чтения, не от умысла. Кто знает, где лежит файл, откроет его и там.

КОДЫ: 0 — включён, снят, уже так или холостой прогон прошёл; 1 — отказано; 2 — не запустился: базы нет, она не читается или баз две.
"""
import argparse
import contextlib
import importlib.util
import json
import os
import shutil
import signal
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

if os.name == "nt":
    import _winapi
    import msvcrt
else:
    import fcntl

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import db_opens  # noqa: E402
import mezo_hooks  # noqa: E402
import mezo_paths  # noqa: E402

SHARING_VIOLATION = 32      # ответ Windows «файл занят другой программой»
DELETE_RIGHT, SHARE_ALL = 0x00010000, 7     # DELETE — его же требует перенос файла; FILE_SHARE_READ, _WRITE и _DELETE разом
REASON = "база_открывается_только_через_службу_mezo_read"      # имя несуществующей функции: его и видит чужая программа
WAIT = 5.0                          # сколько секунд ждать занятую базу или другую такую же команду, как sqlite3.connect
FREED_IN = 3.0                      # сколько секунд ждать, пока другая программа отпустит опустевший каталог
CLOSE = "Закройте то, что открывает базу этого контура (просмотр в браузере, другие программы), и"
READ_ONLY = b"\x03"                 # байт 18 заголовка: «писать в этот файл SQLite не умеет» — новую таблицу внутри указателя не завести


class Refused(Exception):
    """Дальше нельзя, причина — словами."""


class Busy(Refused):
    """Файл базы держит другая программа."""


def _quoted(name) -> str:
    return '"' + str(name).replace('"', '""') + '"'


def open_to_read(path) -> sqlite3.Connection:
    return sqlite3.connect(mezo_paths.file_uri(path), uri=True, timeout=WAIT)


def tables(conn) -> int:
    return conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0]


def command(db, *keys) -> str:
    return " ".join([f'python "{(HERE / Path(__file__).name).as_posix()}"', *keys, f'--db "{Path(db).as_posix()}"'])


# ── указатель ───────────────────────────────────────────────────────────────────────────────────────────────────

def views_for(conn) -> dict:
    """Имя таблицы или представления базы → представление указателя с теми же столбцами."""
    out = {}
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY name").fetchall():
        if name.lower().startswith("sqlite_"):
            continue                                   # имена sqlite_… SQLite заводит только сама
        try:
            columns = [r[1] for r in conn.execute(f"PRAGMA table_info({_quoted(name)})")]
        except sqlite3.OperationalError:               # представление базы само сломано: столбцов не узнать, имя важнее
            columns = []
        out[name] = (f"CREATE VIEW {_quoted(name)} AS SELECT "
                     + ", ".join(f"{_quoted(REASON)}() AS {_quoted(c)}" for c in columns or ["причина"]))
    return out


def _new_pointer(db) -> Path:
    return db.parent / "wall" / (db.name + ".pointer")


def build_pointer(conn, db) -> Path:
    """Собрать указатель базы conn рядом с её новым местом; на прежнее место его ставит вызывающий."""
    path = _new_pointer(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    pointer = sqlite3.connect(path, isolation_level=None)
    try:
        pointer.execute(f"PRAGMA application_id = {mezo_paths.READ_GUARD_ID}")
        pointer.execute("BEGIN")
        for sql in views_for(conn).values():
            pointer.execute(sql)
        pointer.execute("COMMIT")
    finally:
        pointer.close()
    with open(path, "r+b") as f:
        f.seek(18)
        f.write(READ_ONLY)
    return path


def _put_pointer(pointer, db) -> None:
    """Поставить указатель — только туда, где базы нет: на прежнем месте она уже может лежать снова."""
    if mezo_paths.has_bytes(db) and not mezo_paths.is_pointer(db):
        raise Refused(f"на прежнем месте {Path(db).as_posix()} уже лежит база: указатель поверх неё не ставлю")
    _replace(pointer, db)


def state_of(db) -> tuple[str, str]:
    """(состояние, слова): off · on · stale (указатель отстал от схемы) · unread (база за указателем не читается) · half, both, lost — база
    не на своём месте (mezo_paths.astray) · absent (базы нет)."""
    db, moved = Path(db), mezo_paths.moved_db(db)
    trouble = mezo_paths.astray(db)
    if trouble:
        return trouble
    if not mezo_paths.is_pointer(db):
        return ("off", "отказ чтения мимо службы выключен") if mezo_paths.has_bytes(db) else ("absent", f"нет файла базы {db.as_posix()}")
    try:
        with contextlib.closing(open_to_read(moved)) as base:
            want = views_for(base)
        if not want:
            raise sqlite3.DatabaseError("в файле нет ни одной таблицы")
    except sqlite3.DatabaseError as e:
        if is_locked(e):
            raise
        return "unread", (f"отказ чтения мимо службы включён, но база {moved.as_posix()} не читается: {e}. Вернуть её из копии: положить "
                          f"копию туда же; вернуть на прежнее место файл как есть: {command(db, '--remove')}")
    try:
        with contextlib.closing(open_to_read(db)) as pointer:
            have = dict(pointer.execute("SELECT name, sql FROM sqlite_master"))
    except sqlite3.DatabaseError:                      # указатель испорчен: снять отказ и собрать новый это не мешает
        have = {}
    if have == want:
        return "on", f"отказ чтения мимо службы включён, указатель знает все таблицы и представления ({len(want)})"
    parts = [f"{what}: {', '.join(names)}" for what, names in (
        ("не знает", sorted(want.keys() - have.keys())), ("лишние", sorted(have.keys() - want.keys())),
        ("другие столбцы", sorted(n for n in want.keys() & have.keys() if want[n] != have[n]))) if names]
    return "stale", f"отказ чтения мимо службы включён, но указатель отстал от схемы ({'; '.join(parts)})"


@contextlib.contextmanager
def one_command(db):
    """Одна команда за раз: на время блока эту базу переносим и указатель ставим только мы. Замок держит система и снимает сама, даже если
    программа умерла; оставшийся файл ничего не значит."""
    path = Path(db).parent / "wall" / "read-guard.lock"
    path.parent.mkdir(exist_ok=True)
    with open(path, "ab") as f:
        until = time.monotonic() + WAIT
        while True:
            try:
                if os.name == "nt":
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as e:
                if time.monotonic() > until:
                    raise Refused("эту базу сейчас включает, снимает или обновляет другая такая же команда: дождаться её конца и "
                                  "повторить") from e
            time.sleep(0.1)
        yield


def refresh(db) -> str | None:
    """Указатель отстал от схемы — собрать и поставить новый. Слова о сделанном; None — обновлять нечего. Зовёт и schema_journal.py."""
    with one_command(db):
        return _refresh(db, *state_of(db))


def _refresh(db, state, words) -> str | None:
    if state != "stale":
        return None
    _new_pointer_at(db)
    return f"указатель на прежнем месте базы обновлён; до этого — {words}"


def _new_pointer_at(db) -> None:
    """База на новом месте — собрать по ней указатель и поставить на прежнее."""
    with contextlib.closing(open_to_read(mezo_paths.moved_db(db))) as base:
        pointer = build_pointer(base, db)
    try:
        _put_pointer(pointer, db)
    finally:
        pointer.unlink(missing_ok=True)
    drop_tails(db)


# ── условия включения ───────────────────────────────────────────────────────────────────────────────────────────

def _guard_wall():
    spec = importlib.util.spec_from_file_location("guard_wall_of_read_guard", HERE / "guard-wall.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def service_trouble(db) -> str | None:
    """Почему служба контура не годится для включения; None — годится. Умеет ли она открывать базу за указателем, решает проба на
    маленькой базе, а не номер выпуска."""
    outcome, words = _guard_wall().judge_service(HERE, db, deep=True)
    if outcome != "ok":
        return f"служба контура не годна: {words}"
    import mezo_read
    folder = Path(tempfile.mkdtemp(prefix="pointer-check-", dir=db.parent / "wall"))
    try:
        probe = folder / "probe.db"
        moved = mezo_paths.moved_db(probe)
        moved.parent.mkdir(parents=True)
        with contextlib.closing(sqlite3.connect(moved)) as base:
            base.executescript("CREATE TABLE t (word TEXT); INSERT INTO t VALUES ('из базы')")
            os.replace(build_pointer(base, probe), probe)
        got = mezo_read.connect(probe, __file__, quiet=True).execute("SELECT word FROM t").fetchone()[0]
        return None if got == "из базы" else f"служба контура прочла за указателем не то: {got!r}"
    except (sqlite3.Error, mezo_read.NoService) as e:
        return f"служба контура не открывает базу за указателем ({str(e).strip()}): сначала обновить контур — update-tools.py --apply"
    finally:
        mezo_read.shutdown()                           # служба держит файлы пробы, а дальше держала бы и базу
        try:
            shutil.rmtree(folder)
        except OSError as e:
            print(f"⚠️ папка пробы осталась, убрать её самому: {folder.as_posix()} ({e})")


def moving_trouble(db, dry) -> str | None:
    """Почему базу здесь не перенести без риска; None — можно. Держит ли её кто-то прямо сейчас, говорит только холостой прогон (dry):
    настоящему это скажет сам перенос, он же и ждёт, пока её отпустят."""
    try:
        no_log_at(mezo_paths.moved_db(db))
        if dry and os.name == "nt" and _is_held(db):
            raise Busy(f"{db.as_posix()} открыт")
        with nobody_else(db):
            return None
    except Busy as e:
        return f"файл базы держит другая программа: {e}. {CLOSE} повторите" if dry else None
    except (OSError, Refused) as e:
        return str(e)


def install_folders(db) -> list[Path]:
    """Где лежат программы контура: рабочие скрипты и второй каталог установки, если он назван в файле путей."""
    second = mezo_paths.local_path("prototype_install_dir", mezo_dir=db.parent).path
    return [HERE] + ([Path(second)] if second and Path(second).is_dir() else [])


def _cure(calls) -> str:
    """Что сделать с рабочей программой, которая открывает базу сама. calls — файлы настроек, которые зовут её как прежний файл hook."""
    ours = calls and mezo_hooks.settings_path(HERE)
    by_hand = [p.as_posix() for p in calls if p != ours]
    steps = []
    if not calls or ours in calls:
        steps.append("Обновить: update-tools.py --apply" + (" — прежнюю строку hook снимает второй запуск" if calls else ""))
    if by_hand:
        steps.append(f"Строку hook, которая её зовёт, убрать самому: {', '.join(by_hand)} — обновление правит только settings.json контура")
    return ". ".join(steps)


def direct_openers(db) -> tuple[list[str], list[str]]:
    """Программы, которые открывают базу по прежнему адресу: (рабочие программы пакета и что с каждой делать, остальные — свои у контура,
    старые черновики и прежние файлы hook, которых настройки уже не зовут)."""
    with contextlib.closing(open_to_read(db)) as base:
        row = base.execute("SELECT value FROM meta WHERE key = 'template_files_sha'").fetchone()
    put = json.loads(row[0]) if row and row[0] else {}
    shipped = {name for key in put for name in (key, Path(key).name)}      # файл второго каталога записан с приставкой
    working, others, calls = [], [], mezo_hooks.callers_of_old_files(HERE)
    local = db.parent / "local"                        # своё у контура: пакет туда ничего не ставит
    for folder, path in [(folder, p) for folder in (*install_folders(db), local) for p in sorted(folder.rglob("*.py"))]:
        if path.name.startswith("bite-"):
            continue                                   # приёмки работают с подставными базами
        try:
            lines = db_opens.keeps_old_address(path.name, path.read_text(encoding="utf-8-sig"))
        except (SyntaxError, ValueError, OSError):
            lines = []                                 # не разобрать — не запустится и сама
        if not lines:
            continue
        name = path.relative_to(folder).as_posix()
        if folder == local:
            others.append(f"local/{name}")
        # отпечатков установки нет — своё от поставленного не отличить, и строже считать программу рабочей
        elif path.stem in db_opens.DRAFTS or calls.get(name) == [] or (shipped and name not in shipped):
            others.append(name)
        else:
            working.append(f"{path.as_posix()} (строки {', '.join(map(str, lines))}) — открывает файл базы сама и остановилась бы. "
                           + _cure(calls.get(name, [])))
    return working, others


# ── переезд ─────────────────────────────────────────────────────────────────────────────────────────────────────

def is_locked(error) -> bool:
    return isinstance(error, sqlite3.OperationalError) and "locked" in str(error)


def take_alone(path) -> sqlite3.Connection:
    """Соединение, кроме которого базу никто не держит; журнал сброшен в файл. Файла нет — отказ, а не новый пустой файл на его месте."""
    conn = sqlite3.connect(mezo_paths.file_uri(path, "rw"), uri=True, timeout=WAIT, isolation_level=None)
    try:
        conn.execute("PRAGMA locking_mode = EXCLUSIVE")
        conn.execute("BEGIN EXCLUSIVE")
        conn.execute("COMMIT")
        if conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
            raise Busy("журнал базы не сбрасывается в файл")
        if not tables(conn):
            raise sqlite3.DatabaseError("в файле нет ни одной таблицы")
    except BaseException:
        conn.close()
        raise
    return conn


@contextlib.contextmanager
def nobody_else(path):
    """На время блока файл не открыт больше ни у кого; открыт — Busy. Отдаёт вопрос «всё ещё никто?». Замка SQLite мало: программа, которая
    открыла базу и ждёт, держит файл без замка и после переноса записала бы в журнал у прежнего адреса. Windows открытый файл не
    переносит сама. Linux даёт исключительное право на файл, только если он ни у кого не открыт, а нового желающего задерживает — это видно."""
    if os.name == "nt":
        yield lambda: True
        return
    if not hasattr(fcntl, "F_SETLEASE"):
        raise _no_answer("такого вопроса у неё нет")
    signal.signal(signal.SIGIO, signal.SIG_IGN)        # им ядро сообщает о новом желающем; по умолчанию он завершает программу
    fd = os.open(path, os.O_RDWR)
    try:
        try:
            fcntl.fcntl(fd, fcntl.F_SETLEASE, fcntl.F_WRLCK)
        except BlockingIOError as e:
            raise Busy(f"{Path(path).as_posix()} открыт: {_who_holds(path)}") from e
        except OSError as e:                           # диск другой системы, сетевой диск, файл другого пользователя
            raise _no_answer(e.strerror) from e
        yield lambda: fcntl.fcntl(fd, fcntl.F_GETLEASE) == fcntl.F_WRLCK
    finally:
        os.close(fd)


def _no_answer(why) -> Refused:
    return Refused(f"система не отвечает, открыт ли файл базы у другой программы ({why}): запись, начатая в минуту переноса, потерялась "
                   f"бы. Включать и снимать отказ — там, где контур работает: на той же системе, на её диске, от имени того же пользователя")


def _who_holds(path) -> str:
    file, found = os.stat(path), []
    for fd in Path("/proc").glob("[0-9]*/fd/*"):
        with contextlib.suppress(OSError):             # чужие процессы не показывают своих файлов
            if os.path.samestat(os.stat(fd), file) and fd.parts[2] not in (str(os.getpid()), *found):
                found.append(fd.parts[2])
    return f"процесс {', '.join(found)}" if found else "процесс другого пользователя, номера не видно"


def _replace(source, target) -> None:
    """os.replace, который отличает занятый файл от прочих бед: Windows на занятую цель отвечает «нет доступа»."""
    try:
        os.replace(source, target)
    except PermissionError as e:
        held = next((p for p in (source, target) if os.name == "nt" and _is_held(p)), None)
        if held or getattr(e, "winerror", None) == SHARING_VIOLATION:      # второе — файл успел освободиться, пока спрашивали
            raise Busy(f"{Path(held or source).as_posix()} открыт") from e
        raise


def _is_held(path) -> bool:
    """Windows: держит ли файл другая программа так, что его не перенести. Спрошено право на перенос, и никому при этом не мешая: тот, кто
    перенос разрешает (так читает файлы защита системы), занятым его не делает."""
    try:
        _winapi.CloseHandle(_winapi.CreateFile(str(path), DELETE_RIGHT, SHARE_ALL, 0, _winapi.OPEN_EXISTING, 0, 0))
        return False
    except OSError as e:
        return e.winerror == SHARING_VIOLATION


def no_log_at(*places) -> None:
    """У этих мест базы нет непустого журнала; есть — отказ."""
    for log in (f"{place}{tail}" for place in places for tail in ("-wal", "-journal")):
        if os.path.exists(log) and os.path.getsize(log):       # свой потерялся бы, чужой применился бы к базе на новом месте
            raise Refused(f"журнал {Path(log).as_posix()} не пуст: записи из него потерялись бы или легли бы в чужую базу")


def _move(conn, source, target) -> int | None:
    """Перенести файл базы туда, где базы нет; число таблиц — если база читалась (conn не None). Соединение закрывается здесь: с ним файл
    не перенесёт Windows, а Linux не скажет, держит ли его кто-то ещё."""
    count = None
    if conn:
        with contextlib.closing(conn):
            count = tables(conn)
    if not mezo_paths.has_bytes(source) or mezo_paths.is_pointer(source):
        raise Refused(f"в {Path(source).as_posix()} уже не база: её перенесла другая программа")
    if mezo_paths.has_bytes(target) and not mezo_paths.is_pointer(target):
        raise Refused(f"в {Path(target).as_posix()} уже лежит другой файл: поверх него базу не кладу")
    with nobody_else(source) as still_nobody:
        no_log_at(source, target)
        _replace(source, target)
        if not still_nobody():
            _take_back(target, source)
            raise Busy(f"{Path(source).as_posix()} открыла программа, начавшая работу в минуту переноса")
    if conn:
        with contextlib.closing(sqlite3.connect(mezo_paths.file_uri(target, "rw"), uri=True, timeout=WAIT)) as moved:
            got = tables(moved)
        if got != count:
            _take_back(target, source)
            raise Refused(f"таблиц до переноса было {count}, после — {got}")
    drop_tails(source)
    return count


def _take_back(target, source) -> None:
    """Вернуть перенесённую базу, если её место ещё пусто. Не вернулась — она цела на новом месте, и повтор команды доведёт дело до конца."""
    if not mezo_paths.has_bytes(source):
        _replace(target, source)


def drop_tails(path) -> None:
    """Убрать пустой журнал и его указатель у базы, которая отсюда уехала. Непустой журнал не трогается."""
    for tail in ("-wal", "-shm"):
        left = Path(f"{path}{tail}")
        if left.is_file() and (tail == "-shm" or not left.stat().st_size):
            left.unlink()


def move_in(db) -> int:
    """База — на новое место, указатель — на прежнее. Вернуть число таблиц базы, сосчитанное до переноса."""
    moved = mezo_paths.moved_db(db)
    conn = take_alone(db)
    try:
        moved.parent.mkdir(parents=True, exist_ok=True)
        pointer = build_pointer(conn, db)
        count = _move(conn, db, moved)
        try:
            _put_pointer(pointer, db)
        except (OSError, Refused):                     # указатель не встал
            _take_back(moved, db)
            raise
    except BaseException:
        conn.close()
        clean_up(db)
        raise
    return count


def move_back(db) -> str | None:
    """База — на прежнее место, поверх указателя. Не читается — возвращается как есть (сверять нечего), а почему, говорит ответ."""
    moved, unread = mezo_paths.moved_db(db), None
    try:
        conn = take_alone(moved)
    except sqlite3.DatabaseError as e:
        if is_locked(e):
            raise
        conn, unread = None, str(e)
    try:
        _move(conn, moved, db)
    except (OSError, Refused):
        if not mezo_paths.has_bytes(db) and mezo_paths.has_bytes(moved):
            _new_pointer_at(db)                        # база вернулась за указатель, а он уже затёрт
        raise
    clean_up(db)
    return unread


def drop_empty(folder: Path) -> None:
    """Убрать каталог, если он пуст. В Windows его на миг держат чужие программы, антивирус или поиск: пробуем ещё, пока не отпустят."""
    until = time.monotonic() + FREED_IN
    while True:
        with contextlib.suppress(OSError):
            folder.rmdir()
        if not os.path.exists(folder) or time.monotonic() > until:
            return
        with contextlib.suppress(OSError):
            if next(folder.iterdir(), None):           # в нём ещё что-то лежит
                return
        time.sleep(0.05)


def clean_up(db) -> None:
    """Убрать за собой: непоставленный указатель и каталог, из которого база вернулась."""
    _new_pointer(db).unlink(missing_ok=True)
    moved = mezo_paths.moved_db(db)
    if not moved.is_file():
        drop_tails(moved)
    drop_empty(moved.parent)


def reads_through_service(db, want) -> str | None:
    """Прочла ли служба базу по прежнему адресу — все want таблиц; None — прочла, иначе причина."""
    import mezo_read
    try:
        with contextlib.closing(mezo_read.connect(db, __file__, quiet=True)) as conn:
            got = tables(conn)
        return None if got == want else f"таблиц видно {got}, а в базе их {want}"
    except (sqlite3.Error, mezo_read.NoService) as e:
        return str(e).strip()
    finally:
        mezo_read.shutdown()


# ── команды ─────────────────────────────────────────────────────────────────────────────────────────────────────

def enable(db, state, words, dry) -> int:
    if state == "on":
        print(f"✅ уже включён: {words}")
        return 0
    if state in ("stale", "half"):
        if dry:
            print(f"✅ холостой прогон: {words}; без --dry-run — поставлю новый указатель, база не тронута")
        elif state == "stale":
            print(f"✅ {_refresh(db, state, words)}")
        else:
            _new_pointer_at(db)
            print(f"✅ включение доведено до конца: {state_of(db)[1]}")
        return 0
    troubles = [t for t in (service_trouble(db), moving_trouble(db, dry)) if t]
    working, others = direct_openers(db)
    if others:
        print(f"ℹ️ сами открывают файл базы и после включения получат отказ: {', '.join(others)}")
    problems = troubles + working
    for p in problems:
        print(f"⛔ условие включения не выполнено: {p}")
    if problems:
        print(f"⛔ включение отказано: условий не выполнено — {len(problems)}; база не тронута")
        return 1
    if dry:
        print(f"✅ холостой прогон: условия выполнены; база переехала бы в {mezo_paths.moved_db(db).as_posix()}. База не тронута")
        return 0
    trouble = reads_through_service(db, move_in(db))
    if trouble:
        print(f"⛔ служба не прочла базу за указателем ({trouble}): возвращаю базу на прежнее место")
        move_back(db)
        print("⛔ включение отменено: база возвращена на прежнее место")
        return 1
    print(f"✅ {state_of(db)[1]}")
    print(f"   база: {mezo_paths.moved_db(db).as_posix()} · пути в командах прежние · снять: {command(db, '--remove')}")
    return 0


def remove(db, state) -> int:
    if state == "off":
        clean_up(db)
        print("✅ уже снят: база на прежнем месте, ничего не изменено")
        return 0
    unread = move_back(db)
    if unread:
        print(f"⚠️ отказ чтения мимо службы снят: файл базы возвращён в {db.as_posix()} как есть, но он не читается: {unread}. Вернуть базу "
              f"из копии: положить копию туда же")
    else:
        print(f"⚠️ отказ чтения мимо службы снят: база снова в {db.as_posix()}, её откроет любая программа")
    return 0


def next_step(db, before, now, removing) -> str:
    """Что делать дальше — к словам о состоянии, в которых этого нет. before и now — состояния до команды и после её неудачи."""
    if now in ("half", "both", "lost", "unread"):
        return ""
    if now == "absent":
        return ". Вернуть её из копии: положить копию туда же"
    if before == "off" and now in ("on", "stale"):     # служба не прочла базу, а вернуть её не вышло
        return f". Если служба базу не читает, снять отказ: {command(db, '--remove')}"
    return f". Повторить: {command(db, *(['--remove'] if removing else []))}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="отказ чтения базы контура мимо службы: включить (без ключей) или снять")
    ap.add_argument("--db", help="база (по умолчанию — база своего контура)")
    what = ap.add_mutually_exclusive_group()
    what.add_argument("--dry-run", action="store_true", help="проверить условия и сказать, что было бы сделано")
    what.add_argument("--remove", action="store_true", help="снять отказ: вернуть базу на прежнее место")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    db = Path(a.db or HERE.parent / mezo_paths.DB_NAME).resolve()
    db = mezo_paths.pointer_of(db) or db               # назвали сам файл за указателем
    before = None
    try:
        before = state_of(db)
        if before[0] != "absent":                      # нет базы — нет и каталога, где лежать замку
            with one_command(db):
                before = state, words = state_of(db)
                if a.remove and state not in ("absent", "lost", "both"):
                    return remove(db, state)
                if state not in ("absent", "lost", "both", "unread"):
                    return enable(db, state, words, a.dry_run)
        print(f"⛔ не запустился: {before[1]}")
        return 2
    except (Refused, OSError, sqlite3.Error) as e:
        busy = isinstance(e, Busy) or is_locked(e)
        print(f"⛔ файл базы держит другая программа: {e}" if busy else f"⛔ не вышло: {e}")
        now = before
        if before:
            try:
                now = state_of(db)
            except (OSError, sqlite3.Error) as again:
                now = ("", f"состояние базы не прочесть ({again})")
            print("   Ничего не изменено" if now == before else f"   Сейчас: {now[1]}{next_step(db, before[0], now[0], a.remove)}")
        if busy:
            print(f"   {CLOSE} {'повторите ту же команду' if now == before else 'сделайте названное строкой выше'}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
