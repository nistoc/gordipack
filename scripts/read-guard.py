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

ПОРЯДОК ПЕРЕЕЗДА: занять базу одному и сбросить её журнал в файл → собрать указатель рядом → перенести базу → поставить указатель. Базу
держит другая программа — отказ, не изменено ничего. Обрыв между двумя последними шагами: база цела на новом месте, каждая команда
контура называет эту программу, и повтор доводит дело до конца. --remove кладёт базу поверх указателя одним действием.

УСЛОВИЯ ВКЛЮЧЕНИЯ (проверяются и при --dry-run); не выполнено хоть одно — отказ, база не тронута:
  · служба контура цела и умеет открывать базу за указателем;
  · программы пакета, стоящие в контуре, файл базы по прежнему адресу сами не открывают (разбор кода — db_opens.py).
Программы самого контура, которые открывают базу сами, называются строкой: после включения они получат отказ.

УКАЗАТЕЛЬ НЕ ОТСТАЁТ: шаг схемы, записанный в журнал схемы, обновляет его сам (schema_journal.py). Отстал всё же — guard-wall.py говорит об
этом, а повтор этой команды его обновляет.

ГРАНИЦА: это защита от случайного чтения, не от умысла. Кто знает, где лежит файл, откроет его и там.

КОДЫ: 0 — включён, снят, уже так или холостой прогон прошёл; 1 — отказано, база не тронута; 2 — не запустился: базы нет или их две.
"""
import argparse
import importlib.util
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import db_opens  # noqa: E402
import mezo_paths  # noqa: E402

REASON = "база_открывается_только_через_службу_mezo_read"      # имя несуществующей функции: его и видит чужая программа
WAIT = 5.0                          # сколько секунд ждать занятую базу, как sqlite3.connect
READ_ONLY = b"\x03"                 # байт 18 заголовка: «писать в этот файл SQLite не умеет» — новую таблицу внутри указателя не завести


def _quoted(name) -> str:
    return '"' + str(name).replace('"', '""') + '"'


def open_to_read(path) -> sqlite3.Connection:
    return sqlite3.connect("file:" + quote(Path(path).as_posix(), safe="/:") + "?mode=ro", uri=True, timeout=WAIT)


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


def state_of(db) -> tuple[str, str]:
    """(состояние, слова): off · on · stale (указатель отстал от схемы) · half (база только на новом месте) · lost (указатель без базы) ·
    both (две базы) · absent (базы нет)."""
    db, moved = Path(db), mezo_paths.moved_db(db)
    if not mezo_paths.is_pointer(db):
        here = db.is_file() and db.stat().st_size > 0
        if moved.is_file():
            if here:
                return "both", (f"на прежнем месте ({db.as_posix()}) база, и в {moved.as_posix()} лежит ещё одна: какая из них нужна, "
                                f"решает человек — лишнюю убрать самому")
            return "half", (f"база цела и лежит в {moved.as_posix()}, а на прежнем месте её нет: включение отказа чтения оборвалось. "
                            f"Довести до конца: {command(db)}")
        return ("off", "отказ чтения мимо службы выключен") if here else ("absent", f"нет файла базы {db.as_posix()}")
    if not moved.is_file():
        return "lost", f"в {db.as_posix()} только указатель, а самой базы {moved.as_posix()} нет: вернуть её из копии"
    base, pointer = open_to_read(moved), open_to_read(db)
    try:
        want = views_for(base)
        try:
            have = dict(pointer.execute("SELECT name, sql FROM sqlite_master"))
        except sqlite3.DatabaseError:                  # указатель испорчен: снять отказ и собрать новый это не мешает
            have = {}
    finally:
        base.close()
        pointer.close()
    if have == want:
        return "on", f"отказ чтения мимо службы включён, указатель знает все таблицы и представления ({len(want)})"
    parts = [f"{what}: {', '.join(names)}" for what, names in (
        ("не знает", sorted(want.keys() - have.keys())), ("лишние", sorted(have.keys() - want.keys())),
        ("другие столбцы", sorted(n for n in want.keys() & have.keys() if want[n] != have[n]))) if names]
    return "stale", f"отказ чтения мимо службы включён, но указатель отстал от схемы ({'; '.join(parts)})"


def refresh(db) -> str | None:
    """Указатель отстал от схемы — собрать и поставить новый. Слова о сделанном; None — обновлять нечего."""
    state, words = state_of(db)
    if state != "stale":
        return None
    base = open_to_read(mezo_paths.moved_db(db))
    try:
        path = build_pointer(base, db)
    finally:
        base.close()
    os.replace(path, db)
    return f"указатель на прежнем месте базы обновлён; до этого — {words}"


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
        base = sqlite3.connect(moved)
        base.executescript("CREATE TABLE t (word TEXT); INSERT INTO t VALUES ('из базы')")
        os.replace(build_pointer(base, probe), probe)
        base.close()
        got = mezo_read.connect(probe, __file__, quiet=True).execute("SELECT word FROM t").fetchone()[0]
        return None if got == "из базы" else f"служба контура прочла за указателем не то: {got!r}"
    except (sqlite3.Error, mezo_read.NoService) as e:
        return f"служба контура не открывает базу за указателем ({str(e).strip()}): сначала обновить контур — update-tools.py --apply"
    finally:
        mezo_read.shutdown()                           # служба держит файлы пробы, а дальше держала бы и базу
        shutil.rmtree(folder, ignore_errors=True)


def install_folders(db) -> list[Path]:
    """Где лежат программы контура: рабочие скрипты и второй каталог установки, если он назван в файле путей."""
    second = mezo_paths.local_path("prototype_install_dir", mezo_dir=db.parent).path
    return [HERE] + ([Path(second)] if second and Path(second).is_dir() else [])


def direct_openers(db) -> tuple[list[str], list[str]]:
    """Программы, которые открывают базу по прежнему адресу: (рабочие программы пакета, остальные — свои у контура и старые черновики)."""
    base = open_to_read(db)
    try:
        row = base.execute("SELECT value FROM meta WHERE key = 'template_files_sha'").fetchone()
    finally:
        base.close()
    shipped = {Path(k).name for k in json.loads(row[0])} if row and row[0] else set()
    working, others = [], []
    for folder in install_folders(db):
        for path in sorted(folder.glob("*.py")):
            if path.name.startswith("bite-"):
                continue                               # приёмки работают с подставными базами
            try:
                lines = db_opens.keeps_old_address(path.name, path.read_text(encoding="utf-8-sig"))
            except (SyntaxError, ValueError, OSError):
                lines = []                             # не разобрать — не запустится и сама
            if lines:
                # отпечатков установки нет — своё от поставленного не отличить, и строже считать программу рабочей
                own = path.stem in db_opens.DRAFTS or (shipped and path.name not in shipped)
                (others if own else working).append(path.name if own else f"{path.as_posix()} (строки {', '.join(map(str, lines))})")
    return working, others


# ── переезд ─────────────────────────────────────────────────────────────────────────────────────────────────────

class Busy(Exception):
    """Базу держит другая программа."""


def take_alone(path) -> sqlite3.Connection:
    """Соединение, кроме которого базу никто не держит; журнал сброшен в файл. Кто-то держит — Busy."""
    conn = sqlite3.connect(path, timeout=WAIT, isolation_level=None)
    try:
        conn.execute("PRAGMA locking_mode = EXCLUSIVE")
        conn.execute("BEGIN EXCLUSIVE")
        conn.execute("COMMIT")
        if conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
            raise Busy("журнал базы не сбрасывается в файл")
    except (sqlite3.OperationalError, Busy) as e:
        conn.close()
        raise Busy(str(e)) from e
    return conn


def _move(conn, source, target) -> None:
    """Перенести файл базы, пока её держим только мы. Windows открытый файл не переносит — там соединение закрывается прямо перед
    переносом; на остальных системах замок держится до его конца."""
    if os.name == "nt":
        conn.close()
    try:
        for log in (f"{source}-wal", f"{target}-wal"):  # свой непустой журнал потерялся бы, чужой применился бы к базе на новом месте
            if os.path.exists(log) and os.path.getsize(log):
                raise Busy(f"журнал {log} не пуст")
        os.replace(source, target)
    except OSError as e:
        raise Busy(e.strerror or str(e)) from e
    finally:
        conn.close()
    drop_tails(source)


def drop_tails(path) -> None:
    """Убрать пустой журнал и его указатель у базы, которая отсюда уехала. Непустой журнал не трогается."""
    for tail in ("-wal", "-shm"):
        left = Path(f"{path}{tail}")
        if left.is_file() and (tail == "-shm" or not left.stat().st_size):
            left.unlink()


def move_in(db) -> None:
    """База — на новое место, указатель — на прежнее."""
    moved = mezo_paths.moved_db(db)
    conn = take_alone(db)
    try:
        pointer = build_pointer(conn, db)
        moved.parent.mkdir(parents=True, exist_ok=True)
        _move(conn, db, moved)
    except Busy:
        clean_up(db)
        raise
    finally:
        conn.close()
    try:
        os.replace(pointer, db)
    except OSError:
        os.replace(moved, db)                          # указатель не встал — базу вернуть; не вышло и это — повтор команды доведёт
        raise


def finish_half(db) -> None:
    """База уже на новом месте — осталось поставить указатель."""
    base = open_to_read(mezo_paths.moved_db(db))
    try:
        pointer = build_pointer(base, db)
    finally:
        base.close()
    os.replace(pointer, db)
    drop_tails(db)


def move_back(db) -> None:
    """База — на прежнее место, поверх указателя."""
    moved = mezo_paths.moved_db(db)
    _move(take_alone(moved), moved, db)
    clean_up(db)


def clean_up(db) -> None:
    """Убрать за собой: непоставленный указатель и каталог, из которого база вернулась."""
    _new_pointer(db).unlink(missing_ok=True)
    moved = mezo_paths.moved_db(db)
    if not moved.is_file():
        drop_tails(moved)
    try:
        moved.parent.rmdir()
    except OSError:
        pass                                           # каталога нет или в нём ещё что-то лежит


def reads_through_service(db) -> str | None:
    """Прочла ли служба базу по прежнему адресу; None — прочла, иначе причина."""
    import mezo_read
    base = open_to_read(mezo_paths.moved_db(db))
    try:
        count = "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table'"
        want = base.execute(count).fetchone()[0]
        got = mezo_read.connect(db, __file__, quiet=True).execute(count).fetchone()[0]
        return None if got == want else f"таблиц видно {got}, а в базе их {want}"
    except (sqlite3.Error, mezo_read.NoService) as e:
        return str(e).strip()
    finally:
        base.close()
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
            print(f"✅ {refresh(db)}")
        else:
            finish_half(db)
            print(f"✅ включение доведено до конца: {state_of(db)[1]}")
        return 0
    trouble = service_trouble(db)
    working, others = direct_openers(db)
    if others:
        print(f"ℹ️ сами открывают файл базы и после включения получат отказ: {', '.join(others)}")
    problems = ([trouble] if trouble else []) + [
        f"{p} — открывает файл базы сама и остановилась бы. Обновить: update-tools.py --apply; в пакете её больше нет — убрать"
        for p in working]
    for p in problems:
        print(f"⛔ условие включения не выполнено: {p}")
    if problems:
        print(f"⛔ включение отказано: условий не выполнено — {len(problems)}; база не тронута")
        return 1
    if dry:
        print(f"✅ холостой прогон: условия выполнены; база переехала бы в {mezo_paths.moved_db(db).as_posix()}. База не тронута")
        return 0
    move_in(db)
    trouble = reads_through_service(db)
    if trouble:
        move_back(db)
        print(f"⛔ включение отменено: служба не прочла базу за указателем ({trouble}); база возвращена на прежнее место")
        return 1
    print(f"✅ {state_of(db)[1]}")
    print(f"   база: {mezo_paths.moved_db(db).as_posix()} · пути в командах прежние · снять: {command(db, '--remove')}")
    return 0


def remove(db, state) -> int:
    if state == "off":
        clean_up(db)
        print("✅ уже снят: база на прежнем месте, ничего не изменено")
        return 0
    move_back(db)
    print(f"⚠️ отказ чтения мимо службы снят: база снова в {db.as_posix()}, её откроет любая программа")
    return 0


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
    try:
        state, words = state_of(db)
        if state in ("absent", "lost", "both"):
            print(f"⛔ не запустился: {words}")
            return 2
        return remove(db, state) if a.remove else enable(db, state, words, a.dry_run)
    except (Busy, OSError, sqlite3.OperationalError) as e:
        half = mezo_paths.moved_db(db).is_file() and not db.is_file()
        print(f"⛔ файл держит другая программа ({e}): "
              + ("перенос не закончен, база цела — её доведёт повтор команды" if half else "ничего не изменено"))
        print("   Закройте то, что открывает базу этого контура (просмотр в браузере, другие программы), и повторите ту же команду")
        return 1


if __name__ == "__main__":
    sys.exit(main())
