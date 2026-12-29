#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ПРИЁМКА: отказ чтения мимо службы (scripts/read-guard.py). База переезжает за указатель: чужая программа получает отказ с причиной,
а команды роли, обслуживание, шаги схемы, обновление и возврат версии работают как прежде.

СТЕНД. Учебный пакет — репозиторий git из трёх версий этого дерева: «прежняя» (указателя не знает), «испытуемая», «следующая» (новый шаг
схемы и новый файл). Контур собран init-group.py из испытуемой версии, с настоящей службой: берётся готовая сборка пакета.
Каждый случай получает свою копию контура. Живой базы приёмка не касается. Одновременность задаётся остановкой команды в нужном месте, а не
удачей: там целиком проходит вторая программа.

СЛУЧАИ названы словами; что именно сверено, видно по печати. Одинаковость ответов судится так: две копии контура, у одной отказ включён,
одни и те же команды подряд; коды и весь вывод обязаны совпасть знак в знак, кроме пути копии, часов и строки о самом отказе.

НАРОЧНЫЕ ПОЛОМКИ (--break) — замены в копиях программ контура; провалиться обязаны ровно названные случаи. Программа, упавшая с трассировкой,
пойманной поломкой не считается; исключение — упавшая на словах самого указателя. Поломки службы стоят в одной копии её исходников: каждый
случай они задевают свой, поэтому сборка одна. Для неё нужен .NET SDK; случаям без --break он не нужен. Две её правки — не поломки, а условия
опыта («подставная служба …»): с ними случай обязан пройти, а с поломкой поверх них — провалиться.

    python vnext/prototype/bite-read-guard.py             случаи
    python vnext/prototype/bite-read-guard.py --break     и нарочные поломки
КОДЫ: 0 — принято · 1 — случай не прошёл или поломка не поймана · 2 — мерить нечем
"""
from __future__ import annotations

import concurrent.futures
import contextlib
import functools
import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PACK = HERE.parents[1]
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402

if not (PACK / "scripts" / "read-guard.py").is_file() or not (PACK / "scripts" / "init-group.py").is_file():
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {PACK} нет scripts/read-guard.py или scripts/init-group.py — мерить нечем")
    sys.exit(mezo_stand.finish(2))

REASON = "база_открывается_только_через_службу_mezo_read"
STEP = "20270101-read-guard-probe.py"
STEP_TEXT = '''"""Учебный шаг схемы: новая таблица."""
import argparse
import os
import sqlite3
import sys

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SCRIPTS)
from schema_journal import record_step

ap = argparse.ArgumentParser()
ap.add_argument("--db", default=os.path.join(os.path.dirname(SCRIPTS), "mezosync.db"))
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
conn = sqlite3.connect(a.db, isolation_level=None)
try:
    conn.execute("BEGIN IMMEDIATE")
except sqlite3.Error as e:
    sys.exit(f"ERR: {e}")
conn.execute("CREATE TABLE step_probe (word TEXT)")
if a.dry_run:
    sys.exit(print("показ: таблица появилась бы"))
record_step(conn, "20270101-read-guard-probe", "учебный шаг")
conn.execute("COMMIT")
conn.close()
print("шаг применён")
'''
# Обрыв переезда: программа умирает на переносе в названный файл — до него или сразу после
ABORT = '''import importlib.util
import os
import sys

spec = importlib.util.spec_from_file_location("read_guard", sys.argv[1])
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
when, target, replace = sys.argv[2], os.path.abspath(sys.argv[3]), os.replace


def dying(source, to):
    hit = os.path.abspath(to) == target
    if hit and when == "до":
        os._exit(9)
    replace(source, to)
    if hit:
        os._exit(9)


os.replace = dying
sys.exit(guard.main(sys.argv[4:]))
'''
# Команда останавливается в названном месте, и там целиком проходит другая программа. Замок снят — видно, что держат остальные проверки
PAUSE = '''import contextlib
import importlib.util
import json
import subprocess
import sys
import time
import types

spec = importlib.util.spec_from_file_location("read_guard", sys.argv[1])
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
place, locked, other = json.loads(sys.argv[2])
came = []


def around(owner, name, before=lambda *a: None, after=lambda *a: None):
    real = getattr(owner, name)

    def wrapped(*args, **kw):
        before(*args)
        out = real(*args, **kw)
        after(*args)
        return out
    setattr(owner, name, wrapped)


def second(*_):
    if not came:
        came.append(1)
        done = subprocess.run(other, capture_output=True, stdin=subprocess.DEVNULL)
        print("ВТОРАЯ:", done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace").strip() + "\\nКОНЕЦ ВТОРОЙ", flush=True)


if not locked:
    guard.one_command = lambda db: contextlib.nullcontext()
if place == "нигде":                                    # это и есть вторая: замка она ждёт по своим часам, они идут, пока она спит
    clock = [0.0]
    guard.time = types.SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda s: clock.append(clock.pop() + s))
elif place == "перед переносом":                        # база занята и отпущена, проверки перед переносом ещё впереди
    taken = []
    around(guard, "take_alone", after=taken.append)
    around(guard.mezo_paths, "has_bytes", before=lambda *_: taken and second())
elif place == "после переноса":                         # на запись базу открывают дважды: занять её и пересчитать таблицы на новом месте
    opened = []
    around(guard.mezo_paths, "file_uri", before=lambda path, mode="ro": mode == "rw" and (opened.append(path) or len(opened) == 2) and second())
elif place == "пока файл наш":                          # Linux: вторая встаёт в очередь к файлу, пока право на него у первой, и ждёт её конца
    alone, move, asked = guard.nobody_else, guard._replace, []

    @contextlib.contextmanager
    def remembered(path):
        with alone(path) as still_nobody:
            asked.append(still_nobody)
            yield still_nobody

    def move_while_waited(source, to):
        if not came:
            came.append(subprocess.Popen(other, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT))
            until = time.monotonic() + 30
            while asked[-1]() and time.monotonic() < until:
                time.sleep(0.01)
        move(source, to)

    guard.nobody_else, guard._replace = remembered, move_while_waited
elif place == "система не отвечает":                    # Linux: так отвечает диск другой системы
    real = guard.fcntl.fcntl

    def silent(fd, what, *rest):
        if what == guard.fcntl.F_SETLEASE:
            raise OSError(22, "Invalid argument")
        return real(fd, what, *rest)

    guard.fcntl.fcntl = silent
elif place == "такого вопроса у системы нет":           # так отвечает macOS
    del guard.fcntl.F_SETLEASE
else:
    when, name = place.split()
    around(guard, name, **{"before" if when == "до" else "after": second})
sys.stdout.reconfigure(encoding="utf-8")
code = guard.main(sys.argv[3:])
if place == "нигде":
    print(f"прождала {clock[0]:.1f} с")
for waited in came if place == "пока файл наш" else ():
    said = waited.communicate()[0].decode("utf-8", "replace").strip()
    print("ВТОРАЯ:", waited.returncode, said)
sys.exit(code)
'''
# Программа, которая живёт дольше одной команды: на каждую строку — ответ службы и место базы; опрос ленты у неё обрывается ошибкой
LIVE = '''import importlib.util
import json
import pathlib
import sys

import mezo_paths
import mezo_read

db, near, watch = sys.argv[1:]
spec = importlib.util.spec_from_file_location("watch_feed", watch)
feed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feed)
feed._poll = lambda *_: 1 / 0
for _ in sys.stdin:
    try:
        con = mezo_read.connect(db, near, quiet=True)
        try:
            said = con.execute("SELECT count(*) FROM rules").fetchone()[0]
        finally:
            con.close()
    except (Exception, SystemExit) as e:
        said = str(e)
    try:
        feed.poll_feed(pathlib.Path(db), "CORE", {}, {})
    except ZeroDivisionError:
        pass
    print(json.dumps([said, pathlib.Path(mezo_paths.real_db(db)).as_posix()]), flush=True)
'''
# Включение между двумя переносами: база уже уехала, а указатель встаёт через back_in секунд после вопроса. Спрошена сама служба
BETWEEN = '''import json
import os
import sys
import threading
import time

import mezo_read

db, near, aside = sys.argv[1:]
first = mezo_read.connect(db, near)
service = first._service                                # уже запущена: счёт идёт от самого вопроса
first.close()


def asked(back_in):
    os.replace(db, aside)
    back = threading.Timer(back_in, os.replace, (aside, db))
    since = time.monotonic()
    back.start()
    answer = service.ask({"op": "open", "db": db, "busy_ms": 5000})
    took = time.monotonic() - since
    back.join()
    return took, "conn" in answer


# Наименьшее время и хотя бы один удачный ответ: занятая машина задержит вопрос или перенос, но не сделает службу торопливее
print(json.dumps([min(asked(1)[0] for _ in range(3)), any(asked(0.05)[1] for _ in range(5))]))
'''
# часы и то, что от них считается (ключ подтверждения, отпечаток записок), и сама строка общей проверки об отказе чтения
VARIES = re.compile(r"ℹ️ отказ чтения мимо службы .*|\b(?:[0-9a-f]{6}|[0-9a-f]{16}|[0-9a-f]{40})\b|\d{4}-\d\d-\d\d(?:[ T]\d\d:\d\d(?::\d\d(?:\.\d+)?)?)?Z?|\b\d\d:\d\d(?::\d\d)?\b|\b\d+(?:[.,]\d+)? (?:мс|с|сек|мин)\b")


CRASHED = []                        # (папка, последняя строка трассировки): такая программа не отказала, а упала


def run(args, env, cwd) -> tuple[int, str]:
    done = subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], capture_output=True, env=env, cwd=str(cwd), timeout=600,
                          stdin=subprocess.DEVNULL)
    out = (done.stdout + done.stderr).decode("utf-8", "replace").replace("\r\n", "\n")
    for trace in re.split(r"Traceback \(most recent call last\):\n(?=  File )", out)[1:]:
        last = next((ln for ln in trace.splitlines() if ln and not ln.startswith(" ")), "")
        # падение, в котором названы и беда, и команда, — ответ программы, которая сама о файле базы не спрашивает
        if REASON not in last and "read-guard.py" not in last:
            CRASHED.append((Path(cwd), f"{Path(str(args[0])).name}: {last}"))
    return done.returncode, out


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Contour:
    """Контур стенда: <root>/.mezosync."""

    def __init__(self, root: Path):
        self.root, self.mez = root, root / ".mezosync"
        self.db, self.scripts, self.wall = self.mez / "mezosync.db", self.mez / "scripts", self.mez / "wall"
        self.moved = self.wall / "base" / "mezosync.db"
        home = str(root / "home")
        self.env = mezo_stand.stand_env(root, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", USERPROFILE=home, HOME=home)
        for name in ("MEZO_SCRIPTS_ROOT", "MEZO_LIVE_DB", "MEZO_TEMPLATE"):    # ими вызывающий назвал бы контуру чужие программы и чужую базу
            self.env.pop(name, None)

    @property
    def base(self) -> Path:
        """Сам файл базы, где бы он ни лежал."""
        return self.moved if self.moved.is_file() else self.db

    def run(self, name, *args) -> tuple[int, str]:
        return run([name if Path(name).is_absolute() else self.scripts / name, *args], self.env, self.root)

    def guard(self, *args) -> tuple[int, str]:
        return self.run("read-guard.py", "--db", self.db, *args)

    def paused(self, place, other, *keys, locked=True) -> tuple[int, str]:
        """read-guard.py с ключами keys; в названном месте целиком проходит другая программа: ключи второй такой же команды или код Python."""
        script = self.root / "pause.py"
        script.write_text(PAUSE, encoding="utf-8")
        python = [sys.executable, "-X", "utf8"]
        if isinstance(other, str):
            other = [*python, "-c", other, str(self.db), str(self.moved)]
        else:
            other = [*python, str(script), str(self.scripts / "read-guard.py"), json.dumps(["нигде", locked, []]), "--db", str(self.db), *other]
        return self.run(script, self.scripts / "read-guard.py", json.dumps([place, locked, other]), "--db", self.db, *keys)

    def printed(self, text: str) -> tuple[int, str]:
        """Выполнить команду, которую напечатала программа: последняя строка, где есть «python »."""
        line = [ln for ln in text.splitlines() if "python " in ln][-1]
        return run(shlex.split(line[line.index("python ") + len("python "):]), self.env, self.root)

    def declare(self, **paths) -> None:
        """Записать ключи в файл путей контура."""
        file = self.mez / "local" / "paths.json"
        file.parent.mkdir(exist_ok=True)
        was = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
        file.write_text(json.dumps(was | paths), encoding="utf-8")

    def sql(self, text, *params, path=None) -> list:
        """Запрос к самому файлу базы, где бы он ни лежал."""
        conn = sqlite3.connect(path or self.base)
        conn.create_function("gordi_wall_writes_only", -1, lambda *_: 1)       # стенду отказ записи мимо службы не помеха
        try:
            rows = conn.execute(text, params).fetchall()
            conn.commit()
            return rows
        finally:
            conn.close()

    def layout(self, tails=False) -> list[str]:
        """Файлы базы и указателя; tails — и служебные файлы SQLite (-wal, -shm): чтение законно оставляет их рядом с базой.

        Временный файл чужой программы (28.12.2026 на Windows рядом с базой на миг появился «MEZOSYNC.DB-SHM.tmp») не судим:
        программы пакета таких имён не создают."""
        found = [p.relative_to(self.mez).as_posix() for p in (
            *self.mez.glob("mezosync.db*"), *self.wall.glob("*.pointer*"), *self.wall.glob("pointer-check-*"), *self.wall.glob("base"),
            *self.wall.glob("base/*")) if not p.name.lower().endswith(("-wal.tmp", "-shm.tmp"))]
        return sorted(p for p in found if tails or not p.endswith(("-wal", "-shm")))

    def lies(self, expected, tails=False) -> tuple[bool, list[str]]:
        """Те ли файлы лежат, и какие лежат. Снимок один: при провале печатается то, что судили."""
        got = self.layout(tails)
        return got == expected, got


OFF = ["mezosync.db"]
ON = ["mezosync.db", "wall/base", "wall/base/mezosync.db"]
OF_SERVICE = "service:"
OF_PACK = ("scripts/", "vnext/", OF_SERVICE)        # поломка программы, которой в контуре нет, названа путём в пакете, поломка службы — её файлом


def source_of(name: str) -> Path:
    """Файл пакета, который меняет поломка."""
    if name.startswith(OF_SERVICE):
        return PACK / "vnext" / "service" / "GordiWall" / name.removeprefix(OF_SERVICE)
    if name.startswith(OF_PACK):
        return PACK / name
    path = PACK / "scripts" / name
    return path if path.is_file() else PACK / "vnext" / "prototype" / name     # в контур обе папки ложатся в одну


def foreign(path, sql, **kw) -> str:
    """Что ответит база программе, которая открывает файл сама."""
    conn = sqlite3.connect(path, timeout=1, **kw)
    try:
        return f"прошло: {conn.execute(sql).fetchall()[:1]}"
    except sqlite3.Error as e:
        return str(e)
    finally:
        conn.close()


def git(repo: Path, *args) -> str:
    r = subprocess.run(["git", "-C", str(repo), "-c", "user.name=stand", "-c", "user.email=stand@example.invalid", "-c", "commit.gpgsign=false",
                        "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: учебный пакет не собрался (git {args[0]}): {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def edited(path: Path, was: str, now: str) -> bytes:
    """Текст файла с заменой; образец обязан стоять ровно один раз."""
    text = path.read_bytes().decode("utf-8")
    was, now = (s.replace("\n", "\r\n") if "\r\n" in text else s for s in (was, now))
    if text.count(was) != 1:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: образец встретился в {path.name} {text.count(was)} раз, нужен один: {was}")
    return text.replace(was, now).encode("utf-8")


def edit(path: Path, was: str, now: str) -> None:
    path.write_bytes(edited(path, was, now))


def build(home: Path) -> tuple[Path, list[str], Contour]:
    """(учебный пакет, его три версии, контур испытуемой версии с выключенным отказом)."""
    pack = home / "pack"
    skip = shutil.ignore_patterns("__pycache__", "pack-rules.db", ".git", "bin", "obj", "local", ".h8a-out")
    for name in ("rules", "schema", "scripts", "templates", "vnext"):
        shutil.copytree(PACK / name, pack / name, ignore=skip)
    git(pack, "init", "-q")
    paths = pack / "scripts" / "mezo_paths.py"
    tested, versions = paths.read_bytes(), []
    for number in range(3):
        if number == 0:
            edit(paths, "def real_db(", "def unknown_yet(")
        elif number == 1:
            paths.write_bytes(tested)
        else:
            (pack / "scripts" / "migrations" / STEP).write_text(STEP_TEXT, encoding="utf-8", newline="\n")
            (pack / "scripts" / "newcomer.py").write_text("print('новый файл')\n", encoding="utf-8", newline="\n")
        git(pack, "add", "-A", "-f")
        git(pack, "commit", "-q", "-m", f"версия {number + 1}")
        versions.append(git(pack, "rev-parse", "HEAD")[:12])
        if number == 1:
            contour = Contour(home / "contour")
            contour.root.mkdir()
            code, out = run([pack / "scripts" / "init-group.py", "--name", "ci", "--path", contour.mez, "--domain", "data-platform",
                             "--roles", "coord", "core", "stud"], contour.env, contour.root)
            if code != 0:
                mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: контур не собрался, код {code}:\n{out[-1500:]}")
    # слово владельца сверяется с записью разговора: чат стенда и одна реплика в нём
    chats = contour.root / "home" / ".claude" / "projects" / "stand"
    chats.mkdir(parents=True)
    chat = "5a5a5a5a-1111-2222-3333-444444444444"
    (chats / f"{chat}.jsonl").write_text(json.dumps(
        {"type": "user", "timestamp": "2026-12-03T10:00:00.000Z", "message": {"content": "проба слова берёза"}, "origin": {"kind": "human"}},
        ensure_ascii=False) + "\n", encoding="utf-8")
    contour.sql("INSERT INTO role_sessions (role, address, noted_by, source, transcript_id) VALUES ('STUD', 'стенд', 'ОПЫТ', 'self', ?)", chat)
    contour.sql("PRAGMA wal_checkpoint(TRUNCATE)")
    return pack, versions, contour


class World:
    """Стенд одного прогона: копии контура, у которых программы заменены по поломке."""

    def __init__(self, home: Path, pack: Path, versions: list[str], source: Contour, edits=(), broken_service=None):
        self.home, self.pack, self.versions, self.source, self.edits = home, pack, versions, source, edits
        self.broken_service = broken_service
        self.got, self.copies = {}, 0

    def copy(self, enabled=False, called="") -> Contour:
        self.copies += 1
        root = self.home / f"c{self.copies:02}{called}"
        shutil.copytree(self.source.root, root)
        contour = Contour(root)
        for name, was, now in self.edits:
            if not name.startswith(OF_PACK):
                edit(contour.scripts / name, was, now)
        if enabled:
            contour.enabled = contour.guard()
        if any(name.startswith(OF_SERVICE) for name, _, _ in self.edits):      # после включения: оно проверяет, цела ли служба
            mezo_stand.point_client_to(contour.scripts, self.broken_service)
        return contour

    def program(self, name: str) -> Path:
        """Программа дерева пакета, в контуре её нет; испорченная кладётся рядом — ей нужны соседи."""
        path = self.pack / name
        for broken, was, now in self.edits:
            if broken == name:
                path = path.with_name(f"{path.stem}-{self.home.name}.py")
                path.write_bytes(edited(self.pack / name, was, now))
        return path

    def case(self, name, **checks) -> None:
        """Проверка — True/False или (сошлось ли, что увидела)."""
        said = []
        for what, value in checks.items():
            ok, seen = value if isinstance(value, tuple) else (value, None)
            if not ok:
                said.append(what.replace("_", " ") + (f": {str(seen)[-500:]}" if seen is not None else ""))
        self.got[name] = said


# ── случаи ──────────────────────────────────────────────────────────────────────────────────────────────────────

def new_contour(w: World) -> None:
    c = w.copy()
    code, out = c.run("guard-wall.py", "--db", c.db)
    w.case("новый контур: отказ выключен, чужое чтение проходит", код=(code == 0, out), файлы=c.lies(OFF),
           строка=("ℹ️ отказ чтения мимо службы выключен\n" in out, out), чтение=foreign(c.db, "SELECT count(*) FROM rules").startswith("прошло"))


def shape(path) -> dict:
    """Имя каждой таблицы и представления → столбцы. Функция из отказа здесь есть: без неё SQLite столбцов представления не назовёт."""
    conn = sqlite3.connect(path)
    try:
        conn.create_function(REASON, 0, lambda: None)
        names = [n for n, in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view')") if not n.startswith("sqlite_")]
        return {n: [r[1] for r in conn.execute(f'PRAGMA table_info("{n}")')] for n in names}
    finally:
        conn.close()


NAMED_ALL = "под именем каждой таблицы и каждого представления в указателе стоит представление с теми же столбцами"


def foreign_programs(w: World) -> None:
    c = w.copy(enabled=True)
    asked = {
        "SELECT": "SELECT body FROM rules", "COUNT": "SELECT COUNT(*) FROM messages", "представление": "SELECT * FROM messages_all",
        "table_info": "PRAGMA table_info(backlog)", "INSERT": "INSERT INTO messages (writer_role, body_md) VALUES ('CORE', 'мимо')",
        "UPDATE": "UPDATE rules SET body = ''", "DELETE": "DELETE FROM messages"}
    pointer = sha(c.db)
    answers = {name: foreign(c.db, sql) for name, sql in asked.items()}
    answers["только чтение"] = foreign(f"file:{c.db.as_posix()}?mode=ro", asked["SELECT"], uri=True)
    answers["immutable"] = foreign(f"file:{c.db.as_posix()}?immutable=1", asked["SELECT"], uri=True)
    shutil.copyfile(c.db, c.root / "copied.db")
    answers["копия файла"] = foreign(c.root / "copied.db", asked["COUNT"])
    copy = "import sqlite3, sys; a, b = map(sqlite3.connect, sys.argv[1:]); a.backup(b); b.close(); a.close()"
    run(["-c", copy, c.db, c.root / "backup.db"], c.env, c.root)               # копию снимает чужая программа, своим процессом
    answers["backup()"] = foreign(c.root / "backup.db", asked["COUNT"])
    w.case("чужая программа: каждое обращение отклонено с причиной", включение=(c.enabled[0] == 0, c.enabled[1]),
           ответы=(all(f"no such function: {REASON}" in a for a in answers.values()), {k: v for k, v in answers.items() if REASON not in v}))
    base, known = shape(c.moved), shape(c.db)
    w.case(NAMED_ALL,
           имена=(base.keys() == known.keys() and len(base) > 40, sorted(base.keys() ^ known.keys())),
           столбцы=(all(known.get(n, base[n]) == base[n] for n in base), [n for n in base if known.get(n, base[n]) != base[n]]))
    made = foreign(c.db, "CREATE TABLE own (x)")
    w.case("чужая программа: в указатель ничего не записать", таблица=("readonly" in made, made), указатель=sha(c.db) == pointer,
           файлы=c.lies(ON))


ROLE = (
    ("write-message.py", "--role", "CORE", "--to", "COORD", "--body", "вопрос пробы"),
    ("read-messages.py", "--role", "COORD"),
    ("read-messages.py", "--role", "COORD", "--ack", "{ack}"),
    ("write-message.py", "--role", "COORD", "--to", "CORE", "--reply-to", "1", "--body", "ответ пробы"),
    ("broadcast.py", "--role", "COORD", "--body", "объявление пробы"),
    ("read-broadcasts.py", "--role", "CORE"),
    ("backlog.py", "add", "--role", "CORE", "--actor", "COORD", "--title", "карточка пробы", "--body", "тело", "--done-when", "видна в списке"),
    ("backlog.py", "comment", "1", "--actor", "CORE", "--body", "пометка пробы"),
    ("backlog.py", "list", "--role", "CORE"),
    ("backlog.py", "show", "1"),
    ("save-phoenix.py", "--role", "CORE", "--section", "state", "--file", "{memory}", "--actor", "CORE"),
    ("read-phoenix.py", "--role", "CORE"),
    ("find-phoenix.py", "--role", "CORE", "берёза"),
    ("set-rule.py", "--key", "zz-probe", "--body", "тело правила пробы", "--locked-by", "coord", "--actor", "COORD", "--basis", "проба",
     "--authorized-by", "проба", "--source-ref", "bite-read-guard", "--expiry-kind", "forever", "--apply"),
    ("set-rule.py", "--key", "zz-probe", "--show"),
    ("set-rule.py", "--list"),
    ("owner-word.py", "add", "--said-at", "2026-12-03 10:00:00 UTC", "--chat", "STUD", "--text", "проба слова берёза", "--heard-by", "STUD"),
    ("owner-word.py", "find", "берёза"),
    ("track.py", "open", "--id", "TRACK-PROBE", "--title", "набор пробы", "--actor", "COORD"),
    ("role-rights.py", "grant", "--role", "CORE", "--right", "проба", "--kind", "once", "--scope", "проба", "--authorized-by", "owner",
     "--granted-at", "2026-12-03 10:00 UTC", "--source-ref", "чат CORE, «проба права»"),
    ("role-brief.py", "--role", "CORE", "--full"),
    ("db-q.py", "SELECT writer_role, body_md FROM messages ORDER BY id"),
    ("stats.py",),
    ("guard-all.py",),
)
# программы, которые открывают файл базы сами по праву; {tree} — дерево пакета: в контур они не ставятся
SERVICE = (
    ("remove-rows.py", "--table", "messages", "--where", "id = ?", "--param", "3", "--actor", "COORD", "--basis", "проба", "--apply"),
    ("messages-fold.py", "--role", "COORD"),
    ("memory-history-fold.py", "--role", "CORE", "--dry-run"),
    ("clean-words.py", "check"),
    ("fix-relative-invocations.py", "--db", "{db}", "--i-know-its-live"),       # без --apply — только показ
    ("verify-install.py",),
    ("migrations/20261203-wall-write-guard.py", "--dry-run"),
    ("backup-db.py", "--out", "{root}/dump.sql", "--apply"),
    ("{tree}/vnext/tools/gen-schema.py", "--db", "{db}"),
    ("{tree}/vnext/tools/diff-schema-sample.py", "--live", "{db}"),
    ("{tree}/vnext/prototype/sandbox-bootstrap.py", "--live", "{db}", "--root", "{root}/sandbox"),
)


def plain(text: str, c: Contour) -> str:
    """Ответ без того, что у двух копий законно разное."""
    for root in (c.root, c.root.resolve()):            # временная папка бывает названа и коротким именем Windows
        for form in {str(root), root.as_posix(), str(root).replace("\\", "\\\\")}:
            text = text.replace(form, "<контур>")
    return VARIES.sub("<…>", text)


def answers_of(c: Contour, w: World, commands) -> list:
    memory = c.root / "memory.md"
    memory.write_text("# Память\n\n- берёза — запись пробы\n- второй пункт\n", encoding="utf-8", newline="\n")
    fill = {"memory": memory, "db": c.db.as_posix(), "root": c.root.as_posix(), "tree": w.pack.as_posix()}
    env = dict(c.env, PYTHONPATH=str(w.pack / "scripts"))      # программы дерева пакета ищут mezo_paths рядом с собой
    out = []
    for name, *args in commands:
        path = name.format(**fill) if name.startswith("{tree}") else c.scripts / name
        code, text = run([path, *(a.format(**fill) if "{" in a else a for a in args)], env if name.startswith("{tree}") else c.env, c.root)
        if name.startswith("{tree}"):                  # программы сборки пакета называют сам файл, где бы он ни лежал
            text = text.replace(f"wall{os.sep}base{os.sep}", "")
        halves = re.search(r"ПЕРВАЯ половина ([0-9a-f]+).*--ack <первая>-([0-9a-f]+)", text, re.S)
        if halves:
            fill["ack"] = "-".join(halves.groups())
        out.append((name.rpartition("/")[2] + " " + " ".join(args[:1]), code, plain(text, c)))
    return out


def unlike(off: list, on: list) -> tuple[bool, str]:
    """Сошлись ли ответы двух копий; разошлись — первая разница."""
    for (name, code, text), (_, code_on, text_on) in zip(off, on):
        if (code, text) != (code_on, text_on):
            pairs = zip([f"код {code}", *text.splitlines(), "—"], [f"код {code_on}", *text_on.splitlines(), "—"])
            return False, next((f"{name}: было «{a[:200]}», стало «{b[:200]}»" for a, b in pairs if a != b), name)
    return True, ""


def same_answers(w: World) -> None:
    off, on = w.copy(), w.copy(enabled=True)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        was, now = pool.map(lambda c: answers_of(c, w, ROLE), (off, on))
    failed = [f"{name}: код {code} «{text.strip()[-200:]}»" for name, code, text in was if code and not name.startswith("guard-all")]
    w.case("команды роли отвечают знак в знак как до включения", включение=(on.enabled[0] == 0, on.enabled[1]), ответы=unlike(was, now),
           команды_без_отказа=(not failed, failed), файлы=on.lies(ON))
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        was, now = pool.map(lambda c: answers_of(c, w, SERVICE), (off, on))
    failed = [f"{name}: код {code} «{text.strip()[-300:]}»" for name, code, text in was if code]
    copies = [plain(dump.read_text(encoding="utf-8"), c).splitlines() if (dump := c.root / "dump.sql").is_file() else [] for c in (off, on)]
    w.case("программы обслуживания отвечают как до включения, копия базы полная", ответы=unlike(was, now),
           программы_без_отказа=(not failed, failed), копия=(copies[0] == copies[1] and len(copies[0]) > 100, [(a, b) for a, b in zip(*copies) if a != b][:1] or [len(x) for x in copies]),
           строка_снята=on.sql("SELECT count(*) FROM messages WHERE id = 3") == [(0,)])


OLD_STEPS = (
    ("write-message.py", "--role", "CORE", "--to", "COORD", "--body", "записка пробы"),      # одному из шагов нужна хотя бы одна записка
    ("migrations/20260807-addressed-by-unset.py", "{db}"),
    ("migrations/20260807-addressed-by-unset.py",),
    ("migrations/20260808-message-addressee.py", "--db", "{db}"),
    ("migrations/20260808-backfill-addressee.py", "--db", "{db}"),
    ("migrations/20260808-backfill-addressee.py", "--db", "{db}", "--apply"),
    ("migrations/20260808-rule-basis-and-cancel.py", "{db}"),
    ("migrations/20260808-rule-basis-and-cancel.py",),
    ("migrations/20261005-local-paths-file.py", "--db", "{db}"),
)
WORDS_ANSWER = ("clean-words.py", "answer", "--no", "--word", "не сейчас", "--at", "2026-12-03 10:00 UTC", "--role", "COORD")


def written_behind(w: World) -> None:
    """Программы, которые сами пишут в базу за указателем, — с записью, а не показом."""
    pair = off, on = w.copy(), w.copy(enabled=True)
    version = ("INSERT INTO phoenix_history (role, section, body, body_chars, saved_at, actor, reason) "
               "VALUES ('CORE', 'state', ?, 1, '2026-01-01 00:00:00', 'CORE', 'save')")
    for c in pair:
        c.sql("INSERT INTO messages (writer_role, timestamp, body_md) VALUES ('CORE', '2026-01-01 00:00:00', 'давняя записка')")
        c.sql("UPDATE read_cursors SET last_read_id = 9")
        for body in "аб":                              # последняя версия раздела в архив не уходит
            c.sql(version, body)
        c.env["MEZO_ROLE"] = "CORE"
    was, now = (answers_of(c, w, (("messages-fold.py", "--role", "COORD", "--apply"), ("memory-history-fold.py", "--role", "CORE"))) for c in pair)
    kept = [[c.sql(f"SELECT count(*) FROM {table}")[0][0] for table in ("messages_archive", "phoenix_history_archive")] for c in pair]
    w.case("записки и версии памяти уносятся в архив базы за указателем", ответы=unlike(was, now), архив=(kept == [[1, 1], [1, 1]], (kept, now)))
    guards = "SELECT count(*) FROM sqlite_master WHERE type = 'trigger' AND name GLOB 'gordi_wall_guard_*'"
    step, whole = "migrations/20261203-wall-write-guard.py", on.sql(guards)[0][0]
    removed, left = on.run(step, "--remove"), on.sql(guards)[0][0]
    put, again = on.run(step), on.sql(guards)[0][0]
    w.case("отказ записи снимается и ставится в базе за указателем", снятие=(removed[0] == 0 and left == 0 < whole, (whole, left, removed[1])),
           включение=(put[0] == 0 and again == whole, (again, put[1])))
    c = w.copy(enabled=True)
    c.sql("INSERT INTO messages (writer_role, body_md) VALUES ('CORE', 'Поставил новый прибор у входа.')")
    model = c.root / "model.json"                      # ответы вместо модели
    model.write_text(json.dumps({"замена": [["новый [[прибор]]", {"from": "новый прибор", "to": "новый инструмент"}]],
                                 "проверка": [["", {"ok": True}]], "согласование": [["", {"ok": True}]]}), encoding="utf-8")
    c.env["MEZO_WORDS_MODEL_FILE"] = str(model)

    def owner(word) -> list:
        return ["--word", word, "--at", time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "--role", "COORD"]
    said = [c.run("clean-words.py", "answer", "--yes", *owner("Да, подберите замены")), c.run("clean-words.py", "plan")]
    plan = json.loads(c.sql("SELECT value FROM meta WHERE key = 'words_clean'")[0][0]).get("plan", {}).get("dir", "плана нет")
    code, out = c.run("clean-words.py", "apply", "--plan", plan, *owner("Да, записывайте"), "--go")
    place = re.search(r"положить её вместо (.+)", out)
    w.case("замена слов называет, куда вернуть копию: туда, где лежит сама база", код=(code == 0, (said, out)),
           место=(bool(place) and Path(place[1].strip()).resolve() == c.moved.resolve(), out),
           запись=c.sql("SELECT body_md FROM messages") == [("Поставил новый инструмент у входа.",)])


def rarely_called(w: World) -> None:
    """Программы, которые сами берут путь к базе, а в повседневной работе не зовутся."""
    pair = off, on = w.copy(), w.copy(enabled=True)
    for c in pair:                                     # шаг файла путей ошибку чтения глотает: видно её по ключу, взятому из базы
        c.sql("INSERT INTO meta (key, value) VALUES ('mirror_repo', 'зеркало')")
        c.run("migrations/20261203-wall-write-guard.py", "--remove")        # эти шаги старше отказа записи и пишут в базу сами

    def both(*commands) -> list[list]:                 # шаги печатают путь самой базы: каталог её нового места — законная разница
        return [[(name, code, re.sub(r"wall([/\\])base\1", "", text)) for name, code, text in answers_of(c, w, commands)] for c in pair]

    was, now = both(*OLD_STEPS)
    failed = [f"{name}: код {code} «{text.strip()[-300:]}»" for name, code, text in was if code]
    w.case("самые старые шаги схемы сами находят базу за указателем и отвечают как до включения", ответы=unlike(was, now),
           шаги_без_отказа=(not failed, failed), ключ_из_базы=("mirror_repo = зеркало" in was[-1][2], was[-1]))
    was, now = both(WORDS_ANSWER)
    written = "SELECT count(*) FROM audit_log WHERE action = 'clean-words'"
    w.case("замена слов пишет в базу за указателем", ответы=unlike(was, now), код=(was[0][1] == 0, was),
           запись=(off.sql(written) == on.sql(written) == [(1,)], on.sql(written)))
    for c in pair:
        c.declare(template_checkout=str(w.pack))
    was, now = both(("rules-from-pack.py",))           # пакет стенда стоит на следующей версии: отказ называет папку из файла путей
    w.case("сведение правил берёт файл путей у контура, а не рядом с самой базой", ответы=unlike(was, now),
           источник=("источник по умолчанию не годится" in was[0][2], was))


def schema_step(w: World) -> None:
    c = w.copy(enabled=True, called=" с пробелом")      # готовая команда шага обязана пережить пробел в пути
    (c.scripts / "migrations" / STEP).write_text(STEP_TEXT, encoding="utf-8", newline="\n")
    before = sha(c.moved)
    code, out = c.run(f"migrations/{STEP}")
    w.case("шаг схемы по прежнему адресу: отказ с готовой командой, база не тронута", код=(code == 2, out), слова="указатель" in out,
           база=sha(c.moved) == before)
    code, out = c.printed(out) if "python " in out else (code, out)
    known = foreign(c.db, "SELECT word FROM step_probe")
    w.case("шаг схемы прошёл: указатель знает новую таблицу", код=(code == 0 and "шаг применён" in out, out), сказано="обновлён" in out,
           указатель=(REASON in known, known), таблица=c.sql("SELECT count(*) FROM sqlite_master WHERE name = 'step_probe'") == [(1,)])
    checks = {}
    for change, words in (("CREATE TABLE by_hand (x)", "(не знает: by_hand)"), ("ALTER TABLE by_hand ADD COLUMN word TEXT", "(другие столбцы: by_hand)"),
                          ("DROP TABLE by_hand", "(лишние: by_hand)")):
        c.sql(change)
        code, out = c.run("guard-wall.py", "--db", c.db)
        told = [ln for ln in out.splitlines() if ln.startswith("⚠️") and words in ln]
        pointer = sha(c.db)
        dry, planned = c.guard("--dry-run")
        kept = sha(c.db) == pointer
        again, said = c.printed(told[0]) if told else (None, out)
        after = c.run("guard-wall.py", "--db", c.db)
        checks |= {f"{words}: код": (code == 0, out), f"{words}: строка": (bool(told), out), f"{words}: команда": (again == 0, said),
                   f"{words}: холостой прогон ничего не меняет": (dry == 0 and kept, planned),
                   f"{words}: потом": ("указатель знает все" in after[1], after[1])}
    w.case("указатель отстал от схемы: названо с командой, команда его обновляет", **checks)


def step_with_path(w: World) -> None:
    """Шаг одного контура назван с базой другого, за указателем."""
    here, checks, made = w.copy(), {}, "SELECT count(*) FROM sqlite_master WHERE name = 'step_probe'"
    (here.scripts / "migrations" / STEP).write_text(STEP_TEXT, encoding="utf-8", newline="\n")
    for form in ("ключ и путь", "ключ с «=»"):
        there = w.copy(enabled=True)
        before = sha(there.moved)
        code, out = here.run(f"migrations/{STEP}", *(("--db", there.db) if form == "ключ и путь" else (f"--db={there.db}",)))
        checks[f"{form}: отказ"] = (code == 2 and there.moved.as_posix() in out and sha(there.moved) == before, out)
        code, out = here.printed(out) if "python " in out else (None, out)
        known = foreign(there.db, "SELECT word FROM step_probe")
        checks[f"{form}: команда"] = (code == 0 and "шаг применён" in out and REASON in known, (out, known))
    w.case("шаг схемы, которому базу назвали ключом: отказ, и готовая команда меняет её", **checks, своя_база=here.sql(made) == [(0,)])
    there = w.copy(enabled=True)
    code, out = here.run(f"migrations/{STEP}", "--dry-run", "--db", there.db)
    again, said = here.printed(out) if "python " in out else (None, out)
    w.case("шаг схемы, у которого просили показ: и готовая команда только показывает", отказ=(code == 2, out),
           команда=(again == 0 and "показ: " in said, said), база=there.sql(made) == [(0,)])
    code, out = here.run("migrations/20260808-schema-journal-fingerprint.py", there.db)
    again, said = here.printed(out) if "python " in out else (None, out)
    w.case("шаг схемы, которому базу назвали первым словом: отказ, и готовая команда проходит", отказ=(code == 2, out), команда=(again == 0, said))


def update_and_back(w: World) -> None:
    c = w.copy(enabled=True)
    old, _, following = w.versions
    pack = ("--db", c.db, "--source", w.pack, "--rev")
    files = {p.name: sha(p) for p in c.scripts.glob("*.py")}
    stands = dict(c.sql("SELECT key, value FROM meta"))         # такую запись оставляет обновление с прежней версии
    c.sql("INSERT INTO meta (key, value) VALUES ('template_previous', ?)", json.dumps(
        {"commit": old, "wall_digest": stands.get("wall_digest"), "replaced_by": stands["template_commit"], "replaced_at": "2026-12-01 00:00 UTC"}))
    before, checks = sha(c.moved), {}
    for how, *keys in (("план", "--rev", old), ("--back", "--back", "--apply"), ("запись", "--rev", old, "--apply")):
        code, out = refused = c.run("update-tools.py", "--db", c.db, "--source", w.pack, *keys)
        checks |= {f"{how}: код": (code == 1, out), f"{how}: слова": ("отказ чтения мимо службы включён" in out and "--remove" in out, out),
                   f"{how}: файлы": {p.name: sha(p) for p in c.scripts.glob("*.py")} == files, f"{how}: база": c.moved.is_file() and sha(c.moved) == before}
        if code == 0 and "--apply" in keys:
            break                       # та версия встала, и дальше отвечала бы уже она
    w.case("версия, не знающая указателя: отказ с готовой командой, контур не тронут", **checks)
    if code == 0:
        return
    code, out = c.run("update-tools.py", *pack, following, "--apply")
    commit = c.sql("SELECT value FROM meta WHERE key = 'template_commit'")
    back, said = c.run("update-tools.py", "--db", c.db, "--source", w.pack, "--back", "--apply")
    w.case("обновление и возврат к версии, знающей указатель, идут при включённом отказе", обновление=(code == 0, out),
           версия=(commit == [(following,)], commit), новый_файл=(c.scripts / "newcomer.py").is_file(), возврат=(back == 0, said),
           файлы=c.lies(ON), чужое_чтение=REASON in foreign(c.db, "SELECT * FROM meta"))
    code, out = c.printed(refused[1])
    again, said = c.run("update-tools.py", *pack, old, "--apply")
    w.case("отказ снят — прежняя версия ставится, база на прежнем месте", снятие=(code == 0, out), установка=(again == 0, said),
           файлы=c.lies(OFF), чтение=foreign(c.db, "SELECT count(*) FROM rules").startswith("прошло"))


OLD_DRAFTS = ("feed.py", "feed-index.py", "phoenix-vnext.py", "write-message-vnext.py", "phoenix-machine-layer.py", "cursor-advance.py",
              "migrate-addressee.py", "migrate-addressee-vnext.py", "fix-phoenix-slashes.py")


def refusals(w: World) -> None:
    def refused(c: Contour, *words, where="") -> dict:
        before, checks = sha(c.db), {}
        for how, *keys in (("холостой прогон", "--dry-run"), ("включение",)):
            code, out = c.guard(*keys)
            checks |= {f"{where}{how}: код": (code == 1, out), f"{where}{how}: слова": (all(x in out for x in words), out),
                       f"{where}{how}: база": sha(c.db) == before, f"{where}{how}: файлы": c.lies(OFF)}
        return checks

    def installed(c: Contour, name, second=None) -> None:      # остался от прежней версии: файлов обновление не удаляет
        ((second or c.scripts) / name).write_text("import sqlite3\nprint(sqlite3.connect('mezosync.db'))\n", encoding="utf-8")
        put = json.loads(c.sql("SELECT value FROM meta WHERE key = 'template_files_sha'")[0][0])
        key = f"prototype-dir::/{name}" if second else name
        c.sql("UPDATE meta SET value = ? WHERE key = 'template_files_sha'", json.dumps({**put, key: "0"}))

    unmet = "⛔ условие включения не выполнено: "
    c = w.copy()
    (c.wall / "current.txt").rename(c.wall / "current-off.txt")
    w.case("включение отказано: службы нет", **refused(c, unmet + "служба контура не годна"))
    c = w.copy()                        # служба прежнего выпуска: ни числа указателя, ни нового места базы она не знает и открывает сам указатель
    edit(c.scripts / "mezo_paths.py", "READ_GUARD_ID = 0x4D5A5244", "READ_GUARD_ID = 0x4D5A5245")
    edit(c.scripts / "mezo_paths.py", '.parent / "wall" / "base" / Path(path).name', '.parent / "wall" / "elsewhere" / Path(path).name')
    w.case("включение отказано: служба указателя не знает", **refused(c, unmet + "служба контура не открывает базу за указателем", "no such function"))
    c = w.copy()
    with open(c.scripts / "set-rule.py", "a", encoding="utf-8", newline="") as f:
        f.write("\r\n\r\ndef straight(path):\r\n    import sqlite3\r\n    return sqlite3.connect(path)\r\n")
    checks = refused(c, unmet, "/scripts/set-rule.py (строки ")
    c = w.copy()                        # второй каталог установки называет файл путей контура
    (c.root / "tools").mkdir()
    (c.root / "tools" / "set-rule.py").write_text("import sqlite3\nprint(sqlite3.connect('mezosync.db'))\n", encoding="utf-8")
    c.declare(prototype_install_dir="tools")
    checks |= refused(c, unmet, f"{c.root.name}/tools/set-rule.py (строки 2)", where="второй каталог, ")
    c = w.copy()                        # обработчик пакета лежит глубже, но поставлен пакетом: он рабочий, а не свой
    with open(c.scripts / "hooks" / "entry.py", "a", encoding="utf-8", newline="") as f:
        f.write("\r\n\r\ndef straight(path):\r\n    import sqlite3\r\n    return sqlite3.connect(path)\r\n")
    w.case("включение отказано: рабочая программа открывает базу сама", **checks,
           **refused(c, unmet, "/scripts/hooks/entry.py (строки ", "update-tools.py --apply", where="обработчик пакета, "))
    c, old = w.copy(), "hook-unread-digest.py"
    installed(c, old)
    line, checks = {"type": "command", "command": f'python "$CLAUDE_PROJECT_DIR/.mezosync/scripts/{old}"'}, {}
    c.env["CLAUDE_CONFIG_DIR"] = str(c.root.resolve() / "home" / ".claude")
    for name, advice in ((".claude/settings.json", "второй запуск"), (".claude/settings.local.json", "убрать самому: "),
                         ("home/.claude/settings.json", "убрать самому: ")):
        place = c.root.resolve() / name                # обновление правит только первый файл: про остальные сказано, какой поправить
        place.parent.mkdir(parents=True, exist_ok=True)
        was = place.read_bytes() if place.is_file() else None
        said = json.loads(was.decode("utf-8-sig")) if was else {}
        said.setdefault("hooks", {}).setdefault("UserPromptSubmit", []).append({"hooks": [line]})
        place.write_text(json.dumps(said), encoding="utf-8")
        checks |= refused(c, unmet, f"/{old} (строки ", advice if advice == "второй запуск" else advice + place.as_posix(), where=f"{name}, ")
        place.write_bytes(was) if was else place.unlink()
    w.case("включение отказано: прежний файл hook ещё зовёт строка настроек", **checks)
    code, out = c.guard()
    w.case("прежний файл hook, которого никто не зовёт, назван и включению не мешает", код=(code == 0, out),
           строка=(any(ln.startswith("ℹ️") and old in ln for ln in out.splitlines()), out))
    c = w.copy()                        # черновики прежней версии в обоих каталогах: пакет их поставил, а теперь не присылает
    (c.root / "tools").mkdir()
    c.declare(prototype_install_dir="tools")
    for number, name in enumerate(OLD_DRAFTS):
        installed(c, name, c.root / "tools" if number % 2 else None)
    before = sha(c.db)
    dry, planned = c.guard("--dry-run")
    kept = c.layout() == OFF and sha(c.db) == before
    code, out = c.guard()

    def named(text) -> bool:
        lines = [ln for ln in text.splitlines() if ln.startswith("ℹ️ сами открывают файл базы")]
        return len(lines) == 1 and set(OLD_DRAFTS) <= set(lines[0].partition("отказ: ")[2].split(", "))

    w.case("старые черновики прежней версии, все девять, названы и включению не мешают", код=(code == 0, out),
           строка=(named(out), out), холостой_прогон=(dry == 0 and kept and named(planned), planned))
    c = w.copy()
    before = sha(c.db)                  # до соседа: на Linux прочесть файл в этом же процессе — снять с него и замок соседа
    neighbour = sqlite3.connect(c.db)   # прочёл и простаивает: переезд прошёл бы у него из-под рук
    neighbour.execute("SELECT count(*) FROM rules").fetchall()
    (code, out), (dry, planned) = c.guard(), c.guard("--dry-run")
    neighbour.close()
    w.case("включение отказано: базу держит другая программа", код=(code == 1, out), слова="держит другая программа" in out,
           холостой_прогон=(dry == 1 and unmet + "файл базы держит другая программа" in planned, planned),
           база=sha(c.db) == before, файлы=c.lies(OFF))
    c = w.copy()
    before = sha(c.db)
    neighbour = sqlite3.connect(c.db)   # открыл и ни о чём не спросил: замка SQLite на файле нет
    (code, out), (dry, planned) = c.guard(), c.guard("--dry-run")
    neighbour.close()
    number = re.compile(rf"процесс (?:\d+, )*{os.getpid()}\b")         # Windows его не говорит
    w.case("включение отказано: программа открыла базу и простаивает", код=(code == 1, out), слова="держит другая программа" in out,
           холостой_прогон=(dry == 1 and unmet + "файл базы держит другая программа" in planned, planned),
           база=sha(c.db) == before, файлы=c.lies(OFF),
           номер_процесса=(sys.platform != "linux" or bool(number.search(out) and number.search(planned)), (out, planned)))
    c = w.copy()
    c.moved.parent.write_text("не каталог", encoding="utf-8")
    code, out = c.guard()
    w.case("включение не вышло по другой причине: о чужой программе ни слова", код=(code == 1, out),
           слова=("не вышло" in out and "Ничего не изменено" in out and "держит" not in out and "Закройте" not in out, out), база=sha(c.db) == before)
    checks = {}
    for tail in ("-wal", "-journal"):
        c = w.copy()
        c.moved.parent.mkdir()
        log = Path(f"{c.moved}{tail}")
        log.write_bytes(b"x" * 100)
        (code, out), (dry, planned) = c.guard(), c.guard("--dry-run")
        checks |= {f"{tail}: код": (code == 1, out), f"{tail}: слова": ("не пуст" in out, out), f"{tail}: база": sha(c.db) == before,
                   f"{tail}: холостой прогон": (dry == 1 and "не пуст" in planned, planned),
                   f"{tail}: журнал": log.is_file() and log.read_bytes() == b"x" * 100,
                   f"{tail}: файлы": ((got := c.layout())[:1] == OFF and not c.moved.exists(), got)}
    w.case("включение отказано: рядом с новым местом базы лежит непустой журнал", **checks)
    c = w.copy()
    own = "import sqlite3\nprint(sqlite3.connect('mezosync.db'))\n"
    (c.scripts / "own-report.py").write_text(own, encoding="utf-8")
    (c.scripts / "hooks" / "own.py").write_text(own, encoding="utf-8")
    (c.mez / "local" / "deep").mkdir(parents=True, exist_ok=True)
    (c.mez / "local" / "own-check.py").write_text(own, encoding="utf-8")
    (c.mez / "local" / "deep" / "own.py").write_text(own, encoding="utf-8")
    before = sha(c.db)
    dry, planned = c.guard("--dry-run")
    kept = c.layout() == OFF and sha(c.db) == before
    code, out = c.guard()
    names = "hooks/own.py, own-report.py, local/deep/own.py, local/own-check.py"
    w.case("свои программы контура, и из local, названы строкой, включению не мешают", код=(code == 0, out), строка=(names in out, out),
           холостой_прогон=(dry == 0 and kept and names in planned, planned))


def interrupted(w: World) -> None:
    def aborted(c: Contour, when, target, *keys) -> None:
        script = c.root / "abort.py"
        script.write_text(ABORT, encoding="utf-8")
        code, out = c.run(script, c.scripts / "read-guard.py", when, target.resolve(), "--db", c.db, *keys)
        if code != 9:
            mezo_stand.refuse(f"⛔ обрыв не поставился ({when} переноса в {target}): код {code}\n{out[-600:]}")
    checks = {}
    for when, target in (("до", "moved"), ("после", "moved"), ("до", "db"), ("после", "db")):
        c = w.copy()
        data = sha(c.db)
        aborted(c, when, getattr(c, target))
        half = c.moved.is_file() and not c.db.is_file()
        told = [c.run("set-rule.py", "--list"), c.run("guard-wall.py", "--db", c.db), c.run("backup-db.py", "--db", c.db)] if half else []
        point = f"{when} переноса, {'база' if target == 'moved' else 'указатель'}"
        if half:
            dry, planned = c.guard("--dry-run")
            checks[f"{point}: холостой прогон ничего не меняет"] = (dry == 0 and not c.db.exists() and sha(c.moved) == data, (planned, c.layout()))
        code, out = c.guard()
        got = c.layout()
        checks[point] = (code == 0 and got == ON and sha(c.moved) == data, (code, out, got))
        checks[f"{point}: команды называют read-guard.py"] = (all(rc and "read-guard.py" in text for rc, text in told), told)
        checks[f"{point}: место обрыва"] = half == ((when, target) in (("после", "moved"), ("до", "db")))
    w.case("обрыв включения: повтор доводит до конца, данные целы", **checks)
    checks = {}
    for when in ("до", "после"):
        c = w.copy(enabled=True)
        data = sha(c.moved)
        aborted(c, when, c.db, "--remove")
        code, out = c.guard("--remove")
        got = c.layout()
        checks[when] = (code == 0 and got == OFF and sha(c.db) == data, (code, out, got))
    c = w.copy()
    data = sha(c.db)
    aborted(c, "после", c.moved)
    code, out = c.guard("--remove")
    got = c.layout()
    checks["оборванное включение снимается"] = (code == 0 and got == OFF and sha(c.db) == data, (code, out, got))
    w.case("обрыв снятия: повтор доводит до конца, данные целы", **checks)


LET_GO = "каталог базы на миг занят другой программой: снятие дожидается и убирает его"
# Стоит в каталоге базы, пока её не унесут, и ещё 0,4 с: в Windows такой каталог не удалить
INSIDE = """import os, sys, time
os.chdir(sys.argv[1])
print("вошла", flush=True)
while os.path.exists("mezosync.db"):
    time.sleep(0.02)
time.sleep(0.4)
os.chdir(sys.prefix)
"""


def removed(w: World) -> None:
    c = w.copy()
    data = sha(c.db)
    on, off, again = c.guard(), c.guard("--remove"), c.guard("--remove")
    w.case("снятие: файл тот же, хвостов нет, повтор — «уже снят»", включение=(on[0] == 0, on[1]), снятие=(off[0] == 0, off[1]),
           повтор=(again[0] == 0 and "уже снят" in again[1], again[1]), файл=sha(c.db) == data,
           файлы=c.lies(OFF, tails=True))
    c, checks = w.copy(), {}
    for keys, lies in ((["--dry-run"], OFF), ([], ON), (["--remove"], OFF)):       # так команду и набирает человек
        code, out = c.run("read-guard.py", *keys)
        got = c.layout()
        checks[" ".join(["без --db", *keys])] = (code == 0 and got == lies, (code, out, got))
    w.case("команда без --db берёт базу своего контура", **checks)
    c = w.copy(enabled=True)
    neighbour = sqlite3.connect(c.moved)
    neighbour.execute("SELECT count(*) FROM rules").fetchall()
    code, out = c.guard("--remove")
    neighbour.close()
    w.case("снятие отказано, пока базу держит другая программа", код=(code == 1, out), слова="держит другая программа" in out,
           указатель=REASON in foreign(c.db, "SELECT * FROM meta"), база=c.moved.is_file())
    c = w.copy(enabled=True)
    inside = subprocess.Popen([sys.executable, "-c", INSIDE, str(c.moved.parent)], stdout=subprocess.PIPE, text=True)
    inside.stdout.readline()                           # вошла в каталог
    code, out = c.guard("--remove")
    w.case(LET_GO, код=(code == 0, out), файлы=c.lies(OFF))
    inside.communicate()
    c = w.copy(enabled=True)
    twice = c.guard()
    inside = c.run("read-guard.py", "--db", c.moved)
    w.case("повтор включения — «уже включён», и по адресу самой базы тоже", повтор=(twice[0] == 0 and "уже включён" in twice[1], twice[1]),
           сама_база=(inside[0] == 0 and "уже включён" in inside[1], inside[1]), файлы=c.lies(ON))
    (c.wall / "current.txt").rename(c.wall / "current-off.txt")
    code, out = c.guard("--remove")
    w.case("служба не найдена — отказ всё равно снимается", код=(code == 0, out), файлы=c.lies(OFF, tails=True))


def unreadable(w: World) -> None:
    checks = {}
    for when in ("включённый отказ", "оборванное включение"):
        c = w.copy(enabled=True)
        c.moved.write_bytes(b"\xff" * 5000)
        if when == "оборванное включение":
            c.db.unlink()
        told = [c.guard("--dry-run"), c.guard()] if when == "включённый отказ" else []
        judged, named = c.run("guard-wall.py", "--db", c.db)
        code, out = c.guard("--remove")
        got = c.layout()
        checks[when] = (code == 0 and got == OFF and c.db.read_bytes() == b"\xff" * 5000, (code, out, got))
        checks[f"{when}: слова снятия"] = ("не читается" in out and "Вернуть базу из копии" in out and "откроет любая программа" not in out, out)
        if told:
            checks["слова о нечитаемой базе"] = (all(rc == 2 and "не читается" in words and "--remove" in words for rc, words in told), told)
            checks["проверка службы говорит то же"] = (
                judged == 1 and any(ln.startswith("⛔") and "не читается" in ln and "--remove" in ln for ln in named.splitlines()), named)
    w.case("база за указателем испорчена: снятие возвращает файл как есть", **checks)


def two_bases(w: World) -> None:
    c = w.copy(enabled=True)
    shutil.copyfile(c.moved, c.db)
    c.sql("CREATE TABLE only_here (x)", path=c.db)
    before = sha(c.db), sha(c.moved)
    code, out = c.guard()
    check, told = c.run("guard-wall.py", "--db", c.db)
    asked = [c.run("db-q.py", "SELECT count(*) FROM rules"), c.run("read-messages.py", "--role", "CORE"),
             c.run("write-message.py", "--role", "CORE", "--to", "COORD", "--body", "мимо"),
             # эти открывают файл базы сами
             c.run("messages-fold.py", "--role", "COORD"), c.run("update-tools.py", "--db", c.db, "--source", w.pack),
             c.run("migrations/20260808-message-addressee.py", "--db", c.db)]
    w.case("на прежнем месте и на новом лежат две базы: ни прочесть, ни записать, обе целы", код=(code == 2, out), слова="решает человек" in out,
           базы=(sha(c.db), sha(c.moved)) == before, проверка=(check == 1 and "решает человек" in told, told),
           команды=(all(rc and "решает человек" in text for rc, text in asked), asked))
    c = w.copy(enabled=True)
    c.moved.rename(c.root / "taken.db")
    code, out = c.guard()
    listed, _ = c.run("set-rule.py", "--list")
    check, told = c.run("guard-wall.py", "--db", c.db)
    for tail in ("-wal", "-shm"):       # убрать их перед возвратом велит документ выпуска
        Path(f"{c.moved}{tail}").unlink(missing_ok=True)
    named = re.search(r"положить копию в (.+\.db)", out)
    if named:
        shutil.copyfile(c.root / "taken.db", named[1])
    back, rules = c.guard(), c.run("set-rule.py", "--list")
    w.case("указатель есть, а базы за ним нет: так и сказано, и копия, положенная по этим словам, работает",
           код=(code == 2 and "Вернуть её из копии" in out, out), проверка=(check == 1 and "Вернуть её из копии" in told, told),
           команда=listed != 0, после_возврата=(back[0] == 0 and "уже включён" in back[1], back), чтение=(rules[0] == 0, rules))
    c = w.copy(enabled=True)
    data = sha(c.moved)
    with open(c.db, "r+b") as f:        # заголовок с числом указателя цел, перечень таблиц за ним испорчен
        f.seek(100)
        f.write(b"\xff" * 3000)
    code, out = c.guard()
    w.case("указатель испорчен: та же команда собирает его заново", код=(code == 0, out), база=sha(c.moved) == data,
           указатель=REASON in foreign(c.db, "SELECT * FROM meta"))


def moved_by_hand(w: World) -> None:
    """Там, где система не говорит, открыт ли файл, снять отказ командой нельзя: документ велит переложить файлы самому."""
    c = w.copy()
    c.sql("CREATE TABLE by_hand (x)")
    on = c.guard()
    run(["-c", UNSAVED, c.moved], c.env, c.root)
    tails = [tail for tail in ("", "-wal", "-shm") if Path(f"{c.moved}{tail}").is_file()]
    for tail in tails:
        os.replace(f"{c.moved}{tail}", f"{c.db}{tail}")
    check, off = c.run("guard-wall.py", "--db", c.db), c.guard("--remove")
    files, kept = c.layout(), c.sql("SELECT x FROM by_hand")
    again = c.guard()
    w.case("файлы базы переложены на прежнее место руками: отказ снят, записи целы, включить можно снова", включение=(on[0] == 0, on[1]),
           журнал_был=("-wal" in tails, tails), проверка=(check[0] == 0 and "ℹ️ отказ чтения мимо службы выключен" in check[1], check[1]),
           снятие=(off[0] == 0 and "уже снят" in off[1], off[1]), файлы=(files == OFF, files), запись=(kept == [(7,)], kept),
           снова=((got := c.layout()) == ON and again[0] == 0, (again[1], got)))


def whole_check(w: World) -> None:
    c = w.copy()
    said = [c.run("guard-all.py")[1]]
    on = c.guard()
    c.sql("CREATE TABLE by_hand (x)")
    said.append(c.run("guard-all.py")[1])
    off, behind = ([ln.strip() for ln in text.splitlines() if "отказ чтения мимо службы" in ln] for text in said)
    w.case("общая проверка контура говорит, выключен ли отказ и отстал ли указатель", включение=(on[0] == 0, on[1]),
           выключен=(off == ["ℹ️ отказ чтения мимо службы выключен"], off),
           отстал=(len(behind) == 1 and behind[0].startswith("⚠️") and "(не знает: by_hand)" in behind[0] and "read-guard.py" in behind[0], behind))


def opens_of(c: Contour):
    """Разбор «открывает ли программа базу сама» — модуль этого контура."""
    spec = importlib.util.spec_from_file_location("db_opens_judged", c.scripts / "db_opens.py")
    opens = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(opens)
    return opens


def whole_tree(w: World) -> None:
    c = w.copy()
    opens = opens_of(c)
    named = dict(re.findall(r'(PointerId|MovedFolder) = "?([^";]+)', (PACK / "vnext/service/GordiWall/Sqlite.cs").read_text(encoding="utf-8-sig")))
    asked = "import mezo_paths, pathlib; print(hex(mezo_paths.READ_GUARD_ID), mezo_paths.moved_db(pathlib.Path('x/a.db')).as_posix())"
    said = run(["-c", asked], dict(c.env, PYTHONPATH=str(c.scripts)), c.root)[1].split()
    straight = [f"{p.relative_to(PACK).as_posix()}: {lines}" for top in ("scripts", "vnext/prototype", "vnext/tools", "vnext/sandbox")
                for p in sorted((PACK / top).glob("*.py")) if not p.name.startswith("bite-")
                if (lines := opens.keeps_old_address(p.name, p.read_text(encoding="utf-8-sig")))]
    gone = [n for n in opens.OTHER_FILES if not any((PACK / top / f"{n}.py").is_file() for top in ("scripts", "vnext/prototype", "vnext/tools"))]
    w.case("служба и клиенты узнают указатель по одному числу и одному месту",
           число=(int(named["PointerId"], 16) == int(said[0], 16), (named, said)), место=(f"x/{named['MovedFolder']}a.db" == said[1], (named, said)))
    w.case("каждая программа, открывающая файл сама, берёт путь у real_db или названа", программы=(not straight, straight), лишние=(not gone, gone))
    sample = ("import sqlite3\nfrom mezo_paths import real_db\n\n\ndef fits(path):\n    return sqlite3.connect(real_db(path))\n\n\n"
              "def straight(path):\n    return sqlite3.connect(path)\n")
    lines = opens.keeps_old_address("sample.py", sample)
    w.case("судится каждое место открытия, а не слово real_db в тексте программы", строки=(lines == [10], lines))


def crowd(w: World) -> None:
    c = w.copy(enabled=True)
    commands = [("write-message.py", "--role", "CORE", "--to", "COORD", "--body", f"записка {n}") for n in range(4)]
    commands += [("read-messages.py", "--role", "COORD"), ("set-rule.py", "--list"), ("messages-fold.py", "--role", "COORD"),
                 ("clean-words.py", "check")]
    with concurrent.futures.ThreadPoolExecutor(len(commands)) as pool:
        got = list(pool.map(lambda args: c.run(*args), commands))
    w.case("чтение, запись и обслуживание разом", коды=(all(code == 0 for code, _ in got), [out for code, out in got if code]),
           записки=c.sql("SELECT count(*) FROM messages") == [(4,)], база=c.sql("PRAGMA integrity_check") == [("ok",)])


# ── одновременные команды и посторонняя программа посреди команды ───────────────────────────────────────────────

def two_commands(w: World) -> None:
    checks = {}
    for what, enabled, place, keys, other, files in (
            ("включение и включение", False, "до take_alone", [], [], ON), ("снятие и снятие", True, "до take_alone", ["--remove"], ["--remove"], OFF),
            ("обновление указателя и снятие", True, "до _put_pointer", [], ["--remove"], ON)):
        c = w.copy(enabled=enabled)
        if "обновление" in what:
            c.sql("CREATE TABLE by_hand (x)")
        data = sha(c.base)
        code, out = c.paused(place, other, *keys)
        got = c.layout()
        checks[what] = (code == 0 and "ВТОРАЯ: 1" in out and "другая такая же команда" in out and "прождала 5.1 с" in out     # спит по 0,1 с
                        and got == files and sha(c.base) == data, (code, out, got))
    w.case("две команды разом: вторая отказывает словами, первая доходит до конца", **checks)
    c = w.copy(enabled=True)
    step = c.scripts / "migrations" / STEP
    step.write_text(STEP_TEXT, encoding="utf-8", newline="\n")
    c.sql("CREATE TABLE by_hand (x)")
    call = f"import subprocess, sys; sys.exit(subprocess.run([sys.executable, {str(step)!r}, '--db', sys.argv[2]]).returncode)"
    code, out = c.paused("до _put_pointer", call)
    told = [ln for ln in out.splitlines() if "не обновлён" in ln]
    again, said = c.printed(told[0]) if told else (None, "")
    known = foreign(c.db, "SELECT word FROM step_probe")
    w.case("шаг схемы посреди обновления указателя: применён, о неудаче обновления сказано с командой", коды=(code == 0 and "ВТОРАЯ: 0" in out, out),
           слова=(bool(told), out), команда=(again == 0 and "обновлён" in said, said), указатель=(REASON in known, known))


FOREIGN_BASE = "import shutil, sys; shutil.copyfile(sys.argv[2], sys.argv[1])"
NO_POINTER = "import pathlib, sys; pathlib.Path(sys.argv[1]).parent.joinpath('wall', 'mezosync.db.pointer').unlink()"
FOREIGN_TABLE = "import sqlite3, sys; c = sqlite3.connect(sys.argv[2]); c.execute('{}'); c.commit(); c.close()"
NO_SERVICE = "import pathlib, sys; f = pathlib.Path(sys.argv[1]).with_name('wall') / 'current.txt'; f.rename(f.with_name('current-off.txt'))"
# журнал с нулём в начале SQLite за недописанный не считает, а базу поверх него класть нельзя
NO_WAY_BACK = NO_SERVICE + "; pathlib.Path(sys.argv[1] + '-journal').write_bytes(bytes(100))"
NO_PLACE = NO_POINTER + "; pathlib.Path(sys.argv[1]).mkdir()"
# сохранила запись и умерла, не закрыв базу: запись осталась в журнале рядом с ней
UNSAVED = "import os, sqlite3, sys; c = sqlite3.connect(sys.argv[1]); c.execute('INSERT INTO by_hand VALUES (7)'); c.commit(); os._exit(0)"
# вид: (отказ включён, где стоит первая, её ключи, вторая, что лежит после, слова первой)
KEPT = ["mezosync.db", "wall/base", "wall/base/stray.txt"]      # посторонний файл: каталог переживает снятие, и пустую базу в нём завести можно
HALF_LEFT = "указатель не встал, и базу не вернуть: названа команда, которая доводит до конца"
NOT_BACK = "служба за указателем не ответила, и базу не вернуть: названо снятие отказа"
MEANWHILE = {
    "базу уже перенесла другая команда: включение её не трогает": (False, "до take_alone", [], [], ON, "readonly"),
    "базу перенесли перед самым переносом: указатель на её место не ложится": (False, "перед переносом", [], [], ON, "уже не база"),
    "базу уже вернула другая команда: снятие не заводит пустой файл": (True, "до take_alone", ["--remove"], ["--remove"], KEPT, "уже не база"),
    "база вернулась перед заменой указателя: указатель поверх неё не ложится": (
        True, "до _put_pointer", [], ["--remove"], KEPT, "указатель поверх неё не ставлю"),
    "на прежнем месте появилась чужая база: снятие поверх неё не кладёт": (
        True, "перед переносом", ["--remove"], FOREIGN_BASE, [*ON, KEPT[-1]], "поверх него базу не кладу"),
    "чужая программа завела базу посреди включения: сказано, что баз две": (
        False, "после переноса", [], FOREIGN_BASE, ON, ("Сейчас: баз две", "решает человек")),
    HALF_LEFT: (False, "после переноса", [], NO_PLACE, ON, ("Сейчас: база цела и лежит в", "Довести до конца: python")),
    NOT_BACK: (False, "после move_in", [], NO_WAY_BACK, [ON[0], f"{ON[0]}-journal", *ON[1:]], ("Сейчас: ", "снять отказ: python", "--remove")),
    "таблиц после переноса меньше, чем до него: база возвращена": (
        False, "после переноса", [], FOREIGN_TABLE.format("DROP TABLE by_hand"), OFF, "таблиц до переноса было"),
    "таблиц после переноса больше, чем до него: база возвращена": (
        False, "после переноса", [], FOREIGN_TABLE.format("CREATE TABLE newcomer (x)"), OFF, "таблиц до переноса было"),
    "в базу записали перед самым переносом, запись ещё в журнале: база остаётся на месте": (False, "перед переносом", [], UNSAVED, OFF, "не пуст"),
    "таблиц после снятия меньше, чем до него: база снова за указателем": (
        True, "после переноса", ["--remove"], FOREIGN_TABLE.format("DROP TABLE by_hand").replace("argv[2]", "argv[1]"), [*ON, KEPT[-1]],
        "таблиц до переноса было"),
    "указатель не встал на прежнее место: база возвращена": (False, "после переноса", [], NO_POINTER, OFF, "Ничего не изменено"),
    "служба прочла за указателем не всё: база возвращена": (
        False, "после move_in", [], FOREIGN_TABLE.format("DROP TABLE by_hand"), OFF, "база возвращена на прежнее место"),
    "служба прочла за указателем лишнее: база возвращена": (
        False, "после move_in", [], FOREIGN_TABLE.format("CREATE TABLE newcomer (x)"), OFF, "база возвращена на прежнее место"),
    "служба за указателем не ответила: база возвращена": (False, "после move_in", [], NO_SERVICE, OFF, "база возвращена на прежнее место"),
}


def meanwhile(w: World, name: str) -> None:
    """Замок одной команды снят: базу держат остальные проверки."""
    enabled, place, keys, other, files, words = MEANWHILE[name]
    c = w.copy()
    c.sql("CREATE TABLE by_hand (x)")
    c.sql("PRAGMA wal_checkpoint(TRUNCATE)")
    if enabled:
        c.guard()
        (c.mez / KEPT[-1]).touch()
    if place == "до _put_pointer":
        c.sql("CREATE TABLE unknown_yet (x)")
    data = sha(c.base)
    code, out = c.paused(place, other, *keys, locked=False)
    same = "TABLE" in str(other) or sha(c.base) == data and (other != FOREIGN_BASE or sha(c.db) == data)
    try:
        whole = c.sql("SELECT count(*) > 20 FROM rules") == [(1,)] and c.sql("PRAGMA integrity_check") == [("ok",)] and (
            other != UNSAVED or c.sql("SELECT x FROM by_hand") == [(7,)])
    except sqlite3.Error as e:          # базу потеряли: это провал случая, а не остановка приёмки
        whole = str(e)
    said = out.partition("КОНЕЦ ВТОРОЙ")[2]
    now = [ln for ln in said.splitlines() if "Сейчас: " in ln]
    w.case(name, код=(code == 1, out), слова=(all(x in said for x in ([words] if isinstance(words, str) else words)), out),
           что_делать=(not now or "решает человек" in now[0] or "read-guard.py" in now[0], now), вторая=("ВТОРАЯ: 0" in out, out), файлы=c.lies(files),
           база=(same and whole is True, (same, whole)))


def came_meanwhile(w: World) -> None:
    """Linux: программа открывает базу в ту минуту, когда та переезжает. Windows такой перенос не даёт сделать вовсе."""
    write = FOREIGN_TABLE.format("INSERT INTO by_hand VALUES (7)")
    for what, enabled, keys, other, files in (("включения", False, [], write.replace("argv[2]", "argv[1]"), OFF), ("снятия", True, ["--remove"], write, ON)):
        c = w.copy()
        c.sql("CREATE TABLE by_hand (x)")
        c.sql("PRAGMA wal_checkpoint(TRUNCATE)")
        if enabled:
            c.guard()
        code, out = c.paused("пока файл наш", other, *keys)
        w.case(f"Linux: программа открыла базу посреди {what}: перенос отменён, её запись цела", код=(code == 1, out),
               слова=("начавшая работу в минуту переноса" in out, out), вторая=("ВТОРАЯ: 0" in out, out), файлы=c.lies(files),
               запись=(c.sql("SELECT x FROM by_hand") == [(7,)], c.sql("SELECT x FROM by_hand")))


SILENT_REMOVAL = "Linux: система не отвечает, открыт ли файл: снятие называет причину и что делать"
SILENT_ENABLING = "Linux: система не отвечает, открыт ли файл: включение отказано до переноса, и холостой прогон тоже"
SILENT = {SILENT_REMOVAL, SILENT_ENABLING}


def no_answer(w: World) -> None:
    removal, enabling = {}, {}
    for place, why in (("система не отвечает", "(Invalid argument)"), ("такого вопроса у системы нет", "(такого вопроса у неё нет)")):
        c = w.copy(enabled=True)
        code, out = c.paused(place, "", "--remove")
        words = "система не отвечает", why, "там, где контур работает", "Ничего не изменено"
        got = c.layout()
        removal[place] = (code == 1 and all(x in out for x in words) and got == ON, (code, out, got))
        c = w.copy()
        data = sha(c.db)
        for keys in (["--dry-run"], []):
            code, out = c.paused(place, "", *keys)
            words = "⛔ условие включения не выполнено: система не отвечает", why
            got = c.layout()
            enabling[f"{place} {keys}"] = (code == 1 and all(x in out for x in words) and got == OFF and sha(c.db) == data, (code, out, got))
    w.case(SILENT_REMOVAL, **removal)
    w.case(SILENT_ENABLING, **enabling)


def living_program(w: World) -> None:
    c = w.copy()
    script = c.root / "live.py"
    script.write_text(LIVE, encoding="utf-8")
    alive = subprocess.Popen(
        [sys.executable, "-X", "utf8", str(script), str(c.db), str(c.scripts / "set-rule.py"), str(w.program("vnext/prototype/watch-feed.py"))],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(c.env, PYTHONPATH=str(c.scripts)), cwd=str(c.root),
        text=True, encoding="utf-8")

    def ask() -> list:
        with contextlib.suppress(OSError):              # программа умерла: об этом скажет пустой ответ
            alive.stdin.write("\n")
            alive.stdin.flush()
        return json.loads(alive.stdout.readline() or '["не ответила"]')

    try:
        off, on, behind, gone, back = ask(), c.guard(), ask(), c.guard("--remove"), ask()
    finally:
        with contextlib.suppress(OSError):
            alive.stdin.close()
        said = alive.stderr.read()
        alive.wait()
    was, now = c.db.resolve().as_posix(), c.moved.resolve().as_posix()
    w.case("отказ включили и сняли при работающей программе: следующее её обращение отвечает верно", включение=(on[0] == 0, on[1]),
           снятие=(gone[0] == 0, gone[1]), ответы=(off[0] == behind[0] == back[0] and off[0] > 20, (off, behind, back, said)),
           места=([Path(x[-1]).resolve().as_posix() for x in (off, behind, back)] == [was, now, was], (off, behind, back)))


def after_abort(w: World) -> None:
    c = w.copy(enabled=True)
    data = sha(c.moved)
    c.db.unlink()                       # так выглядит включение, оборванное между переносом базы и указателем
    steps = sorted((c.scripts / "migrations").glob("*.py"))

    def step(path):
        key = ["--db"] if "--db" in path.read_text(encoding="utf-8") else []
        return path.name, *c.run(f"migrations/{path.name}", *key, c.db)

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = list(pool.map(step, steps))
    silent = [(name, code, out[-300:]) for name, code, out in got if not code or "read-guard.py" not in out]
    w.case("включение оборвалось: каждый шаг схемы называет причину и команду, пустого файла не заводит", шагов=(len(steps) > 40, len(steps)),
           слова=(not silent, silent[:3]), база=sha(c.moved) == data, прежнее_место=(not c.db.exists(), c.layout()))
    c.db.unlink(missing_ok=True)        # шаг без проверки завёл бы здесь пустой файл, а установщика спрашивают о прерванном включении
    init = [w.program("scripts/init-group.py"), "--name", "ci", "--path", c.mez, "--domain", "data-platform", "--roles", "coord"]
    code, out = run(init, c.env, c.root)
    w.case("включение оборвалось: новый контур на этом месте не заводится", код=(code == 2 and "read-guard.py" in out, out),
           база=sha(c.moved) == data, прежнее_место=(not c.db.exists(), c.layout()))


# ключи, без которых программа до базы не доходит; {base} — «--db <путь>» или ничего
KEYS = {
    "backlog.py": "{base} list --role CORE", "bridge-groups.py": "--source-db {db} --target-db {db} --target-group сосед", "broadcast.py": "{base} --role CORE --body проба",
    "check-dangling-refs.py": "--scan-cards", "clean-words.py": "check {base}", "db-q.py": "{base} SELECT(1)",
    "find-phoenix.py": "{base} --role CORE слово", "gordi-issue.py": "poll {base} --role CORE --fixture {json}", "improve.py": "{base} list",
    "guard-printed-names.py": "", "lease.py": "status {base}", "measure-improve-baseline.py": "--db {db}",
    "measure-improve-pilot.py": "--db {db} --since {second}", "measure-memory-search.py": "{base} --actor CORE --set {set}",
    "measure-owner-replies.py": "{base} --since {since} --until {until}", "measure-tool-brevity.py": "--role CORE --out {out}",
    "memory-archive.py": "{base} --role CORE --list",
    "memory-exam.py": "prepare {base} --role CORE", "memory-history-fold.py": "{base} --role CORE --dry-run",
    "memory-records.py": "{base} --role CORE --show", "messages-fold.py": "{base} --role COORD",
    "new-bridge-letter.py": "{base} --role CORE --to сосед --kind ask --topic тема --file {json}", "owner-word.py": "{base} list",
    "read-messages.py": "{base} --role CORE", "rebirth-mark.py": "{base} --role CORE",
    "remove-rows.py": "{base} --table messages --where id=? --param 1 --actor CORE --basis проба", "role-brief.py": "{base} --role CORE",
    "role-card.py": "{base} --role CORE", "role-prompts.py": "{base} --role CORE", "role-rights.py": "{base} list",
    "save-phoenix.py": "{base} --role CORE --section state --file {json} --actor CORE", "set-registry.py": "{base} list all",
    "set-rule.py": "{base} --list", "share-rules.py": "{base} --to сосед", "sieve-role-memory.py": "{base} --role CORE",
    "sync_backoff.py": "{base} --role CORE", "track.py": "{base} view", "update-tools.py": "{base} --source {pack}",
    "watch-feed.py": "{base} --role CORE --once", "write-message.py": "{base} --role CORE --to COORD --body проба"}
# о базе эти программы здесь не отвечают → почему
NO_BASE = {
    "check-acceptance-env.py": "судит тексты приёмок, база ей лишь уточняет строку итога", "guard-scripts-drift.py": "сличает файлы",
    "guard-stray-db.py": "ищет лишние файлы баз во временных каталогах", "check-viewer-readonly.py": "сначала спрашивает просмотр базы, а здесь его нет",
    "guard-stub-expectations.py": "спрашивает базу только о подписанных заглушках портала, а его здесь нет"}


def every_command(w: World) -> None:
    c = w.copy(enabled=True)
    data = sha(c.moved)
    c.db.unlink()
    tools, letter = c.root / "tools", c.root / "letter.json"
    tools.mkdir()
    for p in (w.pack / "vnext" / "prototype").glob("*.py"):            # второй каталог установки: программы, которых в scripts нет
        if not re.match(r"bite-|\d{8}-", p.name) and not re.search(r"-w\d+\.py$", p.name):        # приёмки и шаги схемы — не программы контура
            shutil.copyfile(w.program(f"vnext/prototype/{p.name}"), tools / p.name)
    c.declare(prototype_install_dir="tools")
    letter.write_text(json.dumps([{"number": 1, "title": "проба", "createdAt": "2026-12-01T00:00:00Z", "comments": []}]), encoding="utf-8")
    (c.root / "set.json").write_text(json.dumps([{"n": 1, "query": "слово", "role": "CORE", "section": "state", "expect_word": "слово", "note": "проба"}]),
                                     encoding="utf-8")
    hint = run(["-c", "import mezo_paths; print(mezo_paths.local_path('mirror_repo').hint)"], dict(c.env, PYTHONPATH=str(c.scripts)), c.root)[1]
    place = c.root / "place"                           # без своих каталогов часть программ кончает раньше, чем спросит о базе
    place.mkdir()
    (c.root / ".claude" / "skills").mkdir(parents=True, exist_ok=True)
    c.declare(**dict.fromkeys(("chat_records", "generated_dir"), str(place)))
    temp = c.root / "temp"
    temp.mkdir()
    env = c.env | dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(temp))
    calls = []
    for p in (*sorted(c.scripts.glob("*.py")), *sorted(p for p in tools.glob("*.py") if not (c.scripts / p.name).is_file())):
        text = p.read_text(encoding="utf-8-sig")
        if p.name in NO_BASE or p.name in ("read-guard.py", "init-group.py") or p.name.startswith("bite-") or not re.search(
                r"""^if __name__ == ["']__main__["']""", text, re.M) or not re.search(r"""["']--db["']|\b(?:live|default|resolve|real)_db\(""", text):
            continue
        keys = KEYS.get(p.name, "{base}" if '"--db"' in text else "").split()
        fill = dict(db=c.db, json=letter, set=c.root / "set.json", out=c.root / "out.json", pack=w.pack, since="2026-12-01 00:00", second="2026-12-01 00:00:00", until="2026-12-02 00:00")
        for base in ([], ["--db", c.db]) if "{base}" in keys else ([],):
            if base or not re.search(r"""["']--db["'], required=True""", text):
                calls.append((f"{p.name}{' --db' if base else ''}", [p, *(x for k in keys for x in (base if k == "{base}" else [k.format(**fill)]))]))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda call: (call[0], *run(call[1], env, c.root)), calls))
    silent = {name: (False, (code, out[-300:])) for name, code, out in got if not code or "read-guard.py" not in out}
    w.case("включение оборвалось: каждая программа контура, которой нужна база, называет причину и команду", программ=(len(got) > 100, len(got)),
           база=sha(c.moved) == data, прежнее_место=(not c.db.exists(), c.layout()),
           подсказка_о_ключе=("mirror_repo" in hint and "read-guard.py" in hint, hint), **silent)


def stand_cleanup(w: World) -> None:
    c = w.copy(enabled=True)
    temp = c.root / "temp"              # временная папка своя: в общей лежат чужие каталоги
    stand = temp / "pointer-check-abcdefgh"                 # нет ни одного старого каталога — уборка базу не спрашивает
    stand.mkdir(parents=True)
    os.utime(stand, (0, 0))
    code, out = run([c.scripts / "janitor-stands.py"], c.env | dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(temp)), c.root)
    told = [ln for ln in out.splitlines() if "по базе контура" in ln]
    w.case("уборка временных каталогов читает признаки «нужен» из базы за указателем", код=(code == 0, out),
           строка=(bool(told) and "не прочитана" not in told[0] and "прочитана" in told[0], told or out))


def odd_path(w: World) -> None:
    c = w.copy(called=" #1 %41")        # «%41» SQLite прочла бы как букву, «#» — как конец пути
    before, on = c.run("guard-wall.py", "--db", c.db), c.guard()
    asked, after, off = c.run("db-q.py", "SELECT count(*) FROM rules"), c.run("guard-wall.py", "--db", c.db), c.guard("--remove")
    w.case("в пути к контуру «#», «%» и пробел", проверка=(before[0] == 0, before[1]), включение=(on[0] == 0, on[1]), чтение=(asked[0] == 0, asked[1]),
           проверка_при_включённом=(after[0] == 0 and "указатель знает все" in after[1], after[1]), снятие=(off[0] == 0, off[1]),
           файлы=c.lies(OFF))


def same_words(w: World) -> None:
    """Беду с местом базы видят и клиенты на Python, и служба; служба спрошена мимо клиента."""
    c = w.copy(enabled=True)
    ask = c.root / "ask.py"
    ask.write_text("import json, sys\nimport mezo_paths, mezo_read\ndb, near = sys.argv[1:]\nsaid = mezo_paths.astray(db)\n"
                   "try:\n    mezo_read.connect(db, near, quiet=True).execute('SELECT 1')\n    answer = 'открыла'\n"
                   "except Exception as e:\n    answer = str(e)\nprint(json.dumps([said and said[1], answer]))\n", encoding="utf-8")
    cards = c.root / "cards.py"          # backlog.py отказывает раньше службы: здесь она спрошена мимо его вопроса
    cards.write_text("import pathlib, sys\nimport backlog\nbacklog.resolve_db = lambda path, *_, **__: pathlib.Path(path)\n"
                     "sys.argv = ['backlog.py', '--db', *sys.argv[1:]]\nbacklog.main()\n", encoding="utf-8")
    pointer, checks, commands, direct = c.db.read_bytes(), {}, {}, {}

    def put(what, at_old, behind, words):
        for path, data in ((c.db, at_old), (c.moved, behind)):
            path.write_bytes(data) if data else path.unlink(missing_ok=True)
        # каталог — полным именем: короткое имя Windows служба разворачивает, а Python оставляет
        code, out = run([ask, c.mez.resolve() / c.db.name, c.scripts / "set-rule.py"], dict(c.env, PYTHONPATH=str(c.scripts)), c.root)
        client, service = json.loads(out.strip().splitlines()[-1]) if code == 0 else (None, out)
        checks[what] = (bool(client) and client in service and words in client, (client, service))
        for name, *args in (("role-rights.py", "list"), ("read-phoenix.py", "--role", "CORE"),
                            ("save-phoenix.py", "--role", "CORE", "--section", "state", "--file", ask, "--actor", "CORE"),
                            ("owner-word.py", "--db", c.db, "list"), ("backlog.py", "list", "--role", "CORE"),
                            ("bridge-groups.py", "--source-db", c.db, "--target-db", c.db, "--target-group", "сосед")):
            code, out = c.run(name, *args)
            commands[f"{what}, {name}"] = (code != 0 and words in out, (code, out))
        code, out = run([cards, c.db, "list", "--role", "CORE"], dict(c.env, PYTHONPATH=str(c.scripts)), c.root)
        direct[what] = (code != 0 and words in out, (code, out))

    base = c.moved.read_bytes()
    put("включение оборвалось", None, base, "включение отказа чтения ещё идёт или оборвалось")
    put("баз две", base, base, "баз две: на прежнем месте")
    put("базы нет", pointer, None, "Вернуть её из копии")
    w.case("служба и клиенты называют беду с местом базы одними словами", **checks)
    w.case("команды роли называют беду с местом базы, а не говорят «базы нет»", **commands)
    w.case("карточки, спрошенные у службы мимо клиента, называют ту же беду", **direct)


def between_moves(w: World) -> None:
    c = w.copy(enabled=True)
    c.db.replace(c.root / "pointer")    # база уже уехала, указателя ещё нет; встанет он, пока программа ждёт перед вторым вопросом
    code, out = run(["-c", "import os, sys, mezo_paths\nmezo_paths.time.sleep = lambda _: os.replace(sys.argv[2], sys.argv[1])\n"
                           "print(mezo_paths.astray(sys.argv[1]))", c.db, c.root / "pointer"], dict(c.env, PYTHONPATH=str(c.scripts)), c.root)
    w.case("вопрос застал включение между двумя переносами: беды не названо", код=(code == 0, out), ответ=(out.strip() == "None", out))


def service_between_moves(w: World) -> None:
    c = w.copy(enabled=True)
    script = c.root / "between.py"
    script.write_text(BETWEEN, encoding="utf-8")
    code, out = run([script, c.db, c.scripts / "set-rule.py", c.root / "aside.db"], dict(c.env, PYTHONPATH=str(c.scripts)), c.root)
    waited, opened = json.loads(out.strip().splitlines()[-1]) if code == 0 else (0, False)
    w.case("вопрос застал службу между двумя переносами включения: она спрашивает ещё раз и открывает базу", код=(code == 0, out),
           выждала=(waited > 0.15, waited), открыла=(opened, out))


# Подставная служба (сборка для --break): файл рядом с базой просит её остановиться между вопросом «есть ли файл» и открытием
LOST = '''import json
import os
import pathlib
import sys
import threading
import time

import mezo_read

db, near, aside, once = sys.argv[1:]
first = mezo_read.connect(db, near)
service = first._service
first.close()
for mark in (".stand", *([".once"] if once else [])):
    pathlib.Path(db + mark).touch()
got = []
asking = threading.Thread(target=lambda: got.append(service.ask({"op": "open", "db": db, "busy_ms": 5000})))
asking.start()


def met(mark):
    until = time.monotonic() + 20
    while not os.path.exists(db + mark) and asking.is_alive() and time.monotonic() < until:
        time.sleep(0.01)
    return os.path.exists(db + mark)


asked = met(".asked")                                   # файл есть, открытия ещё не было
os.replace(db, aside)
again = met(".again")                                   # открыть не вышло, служба спрашивает снова
os.replace(aside, db)
asking.join()
print(json.dumps([asked, again, "conn" in got[0], str(got[0])]))
'''
LOST_FILE = "файл унесли между вопросом и открытием: служба спрашивает ещё раз и открывает базу"
BLIND = "самопроверка службы замечает, что указателя та не узнаёт"


def lost_file(w: World, once="") -> None:
    c = w.copy(enabled=True)
    script = c.root / "lost.py"
    script.write_text(LOST, encoding="utf-8")
    code, out = run([script, c.db, c.scripts / "set-rule.py", c.root / "aside.db", once], dict(c.env, PYTHONPATH=str(c.scripts)), c.root)
    asked, again, opened, answer = json.loads(out.strip().splitlines()[-1]) if code == 0 else (False, False, False, out)
    w.case(LOST_FILE, остановилась=(asked, out), спросила_снова=(again, answer), открыла=(opened, answer))


def self_check(w: World, **stand) -> None:
    c = w.copy()
    asked = ("import mezo_wall, sys\ntry:\n    mezo_wall.self_check(mezo_wall.locate(sys.argv[1]))\nexcept mezo_wall.WallError as e:\n    sys.exit(str(e))\n"
             "print('сошлась')")
    code, out = run(["-c", asked, c.scripts / "set-rule.py"], c.env | {"PYTHONPATH": str(c.scripts)} | stand, c.root)
    w.case(BLIND, код=(code == 1 and "самопроверка службы не сошлась" in out, out), шаг=("за указателем" in out, out))


SECTIONS = (new_contour, foreign_programs, same_answers, written_behind, rarely_called, schema_step, step_with_path, update_and_back, refusals, interrupted,
            removed, unreadable, two_bases, moved_by_hand, whole_check, service_between_moves, whole_tree, crowd, two_commands, *(functools.partial(meanwhile, name=name) for name in MEANWHILE), living_program, after_abort, every_command,
            stand_cleanup, odd_path, same_words, between_moves, *((came_meanwhile, no_answer) if sys.platform == "linux" else ()))

ASKED = '    if os.name == "nt":\n        yield lambda: True\n'
BY_DEFAULT = "real_db(sys.argv[1] if len(sys.argv) > 1 else mezo_paths.live_db(__file__))"
BY_DEFAULT_LOST = "real_db(sys.argv[1]) if len(sys.argv) > 1 else mezo_paths.live_db(__file__)"
# поломка: (замены «программа контура · было · стало», раздел, случаи, которые обязаны провалиться)
BREAKS = {
    "указатель молчит: вместо отказа пустое поле": (
        [("read-guard.py", 'f"{_quoted(REASON)}() AS {_quoted(c)}"', 'f"NULL AS {_quoted(c)}"')], foreign_programs,
        {"чужая программа: каждое обращение отклонено с причиной"}),
    "представлений в указателе нет": (
        [("read-guard.py", "WHERE type IN ('table', 'view') ORDER", "WHERE type = 'table' ORDER")], foreign_programs,
        {"чужая программа: каждое обращение отклонено с причиной", NAMED_ALL}),
    "одной таблицы указатель не знает": ([("read-guard.py", 'ORDER BY name").fetchall():', 'ORDER BY name").fetchall()[:-1]:')], foreign_programs,
                                         {NAMED_ALL}),
    "столбцов в указателе нет": (
        [("read-guard.py", '[r[1] for r in conn.execute(f"PRAGMA table_info({_quoted(name)})")]', "[]")], foreign_programs, {NAMED_ALL}),
    "в указатель можно писать": ([("read-guard.py", "        f.write(READ_ONLY)\n", "        pass\n")], foreign_programs,
                                 {"чужая программа: в указатель ничего не записать"}),
    "программы обслуживания открывают указатель": (
        [("mezo_paths.py", '''def real_db(path) -> Path:
''', '''def real_db(path) -> Path:
    return Path(path)
''')], same_answers,
        {"команды роли отвечают знак в знак как до включения", "программы обслуживания отвечают как до включения, копия базы полная"}),
    "старый шаг схемы открывает указатель": (
        [("migrations/20260808-message-addressee.py", "db = mezo_paths.real_db(args.db)\n", "db = Path(args.db)\n")], rarely_called,
        {"самые старые шаги схемы сами находят базу за указателем и отвечают как до включения"}),
    "замена слов пишет в указатель": (
        [("clean-words.py", "    path = mezo_paths.real_db(path)\n", "    path = path if write else mezo_paths.real_db(path)\n")], rarely_called,
        {"замена слов пишет в базу за указателем"}),
    "файл путей ищется рядом с самой базой": (
        [("rules-from-pack.py", "return (mezo_paths.pointer_of(path) or path).parent", "return path.parent")], rarely_called,
        {"сведение правил берёт файл путей у контура, а не рядом с самой базой"}),
    "записки в архив уносятся мимо базы": (
        [("messages-fold.py", "    base = mezo_paths.real_db(db)\n", "    base = mezo_paths.real_db(db) if not a.apply else db\n")], written_behind,
        {"записки и версии памяти уносятся в архив базы за указателем"}),
    "версии памяти в архив уносятся мимо базы": (
        [("memory-history-fold.py", "    db = mezo_paths.real_db(a.db or mezo_paths.live_db())\n",
          "    db = mezo_paths.real_db(a.db or mezo_paths.live_db()) if a.dry_run else pathlib.Path(a.db or mezo_paths.live_db())\n")], written_behind,
        {"записки и версии памяти уносятся в архив базы за указателем"}),
    "отказ записи снимается у указателя": (
        [("migrations/20261203-wall-write-guard.py", "    conn = sqlite3.connect(mezo_paths.real_db(a.db))\n",
          "    conn = sqlite3.connect(mezo_paths.real_db(a.db) if a.dry_run else a.db)\n")], written_behind,
        {"отказ записи снимается и ставится в базе за указателем"}),
    "копию базы велено положить поверх указателя": (
        [("clean-words.py", "{mezo_paths.real_db(a.base).as_posix()}", "{Path(a.base).as_posix()}")], written_behind,
        {"замена слов называет, куда вернуть копию: туда, где лежит сама база"}),
    "шаг файла путей читает указатель": (
        [("migrations/20261005-local-paths-file.py", "    where = {}\n    con = sqlite3.connect(mezo_paths.file_uri(mezo_paths.real_db(db))",
          "    where = {}\n    con = sqlite3.connect(mezo_paths.file_uri(db)")], rarely_called,
        {"самые старые шаги схемы сами находят базу за указателем и отвечают как до включения"}),
    "старый шаг схемы пишет в указатель": (
        [("migrations/20260808-backfill-addressee.py", "    db = mezo_paths.real_db(args.db)\n",
          "    db = mezo_paths.real_db(args.db) if not args.apply else Path(args.db)\n")], rarely_called,
        {"самые старые шаги схемы сами находят базу за указателем и отвечают как до включения"}),
    "старый шаг схемы без пути открывает указатель": (
        [("migrations/20260807-addressed-by-unset.py", BY_DEFAULT, BY_DEFAULT_LOST)], rarely_called,
        {"самые старые шаги схемы сами находят базу за указателем и отвечают как до включения"}),
    "второй старый шаг схемы без пути открывает указатель": (
        [("migrations/20260808-rule-basis-and-cancel.py", BY_DEFAULT, BY_DEFAULT_LOST)], rarely_called,
        {"самые старые шаги схемы сами находят базу за указателем и отвечают как до включения"}),
    "шаг схемы указателя не замечает": ([("schema_journal.py", "\n_refuse_step_at_pointer()\n", "\n")], schema_step,
                                        {"шаг схемы по прежнему адресу: отказ с готовой командой, база не тронута",
                                         "шаг схемы прошёл: указатель знает новую таблицу"}),
    "шаг схемы указатель не обновляет": ([("schema_journal.py", "    _keep_pointer(conn)\n", "")], schema_step,
                                         {"шаг схемы прошёл: указатель знает новую таблицу",
                                          "указатель отстал от схемы: названо с командой, команда его обновляет"}),
    "отставший указатель не назван": ([("read-guard.py", "    if have == want:\n", "    if True:\n")], schema_step,
                                      {"шаг схемы прошёл: указатель знает новую таблицу",
                                       "указатель отстал от схемы: названо с командой, команда его обновляет"}),
    "другие столбцы не замечены": ([("read-guard.py", "    if have == want:\n", "    if have.keys() == want.keys():\n")], schema_step,
                                   {"указатель отстал от схемы: названо с командой, команда его обновляет"}),
    "холостой прогон обновляет указатель": ([("read-guard.py", "        if dry:\n", "        if False:\n")], schema_step,
                                            {"указатель отстал от схемы: названо с командой, команда его обновляет"}),
    "базу, названную шагу ключом, не проверяют": (
        [("schema_journal.py", '    if named is None and "--db" in args[:-1]:\n', "    if False:\n")], step_with_path,
        {"шаг схемы, которому базу назвали ключом: отказ, и готовая команда меняет её",
         "шаг схемы, у которого просили показ: и готовая команда только показывает"}),
    "готовая команда шага повторяет прежний путь": ([("schema_journal.py", "        keys[0] = real\n", "        pass\n")], step_with_path,
                                                    {"шаг схемы, которому базу назвали первым словом: отказ, и готовая команда проходит"}),
    "прежний путь остаётся в готовой команде лишним словом": (
        [("schema_journal.py", 'del keys[i:i + 2 if keys[i] == "--db" else i + 1]', "del keys[i:i + 1]")], step_with_path,
        {"шаг схемы, которому базу назвали ключом: отказ, и готовая команда меняет её",
         "шаг схемы, у которого просили показ: и готовая команда только показывает"}),
    "готовая команда шага теряет прочие ключи": (
        [("schema_journal.py", "    keys = sys.argv[1:]\n", "    keys = [k for k in sys.argv[1:] if k != \"--dry-run\"]\n")], step_with_path,
        {"шаг схемы, у которого просили показ: и готовая команда только показывает"}),
    "вместо снятия установщик печатает включение": (
        [("update-tools.py", '.as_posix()}" --remove --db "', '.as_posix()}" --db "')], update_and_back,
        {"отказ снят — прежняя версия ставится, база на прежнем месте", "версия, не знающая указателя: отказ с готовой командой, контур не тронут"}),
    "установщик ставит версию, не знающую указателя": (
        [("update-tools.py", "        if mezo_paths.is_pointer(db) and not knows_pointer(src_dir):\n", "        if False:\n")], update_and_back,
        {"версия, не знающая указателя: отказ с готовой командой, контур не тронут"}),
    "возврат к прежней версии указателя не спрашивает": (
        [("update-tools.py", "is_pointer(db) and not knows_pointer(src_dir):", "is_pointer(db) and not knows_pointer(src_dir) and not a.back:")],
        update_and_back, {"версия, не знающая указателя: отказ с готовой командой, контур не тронут"}),
    "план версии, не знающей указателя, об отказе молчит": (
        [("update-tools.py", "is_pointer(db) and not knows_pointer(src_dir):", "is_pointer(db) and not knows_pointer(src_dir) and a.apply:")],
        update_and_back, {"версия, не знающая указателя: отказ с готовой командой, контур не тронут"}),
    "служба на указателе не пробуется": (
        [("read-guard.py", "(service_trouble(db), moving_trouble(db, dry))", "(moving_trouble(db, dry),)")], refusals,
        {"включение отказано: службы нет", "включение отказано: служба указателя не знает"}),
    "холостой прогон о невыполненных условиях говорит, что они выполнены": (
        [("read-guard.py", "    if problems:\n", "    if problems and not dry:\n")], refusals,
        {"включение отказано: службы нет", "включение отказано: служба указателя не знает",
         "включение отказано: рабочая программа открывает базу сама", "включение отказано: прежний файл hook ещё зовёт строка настроек",
         "включение отказано: базу держит другая программа", "включение отказано: программа открыла базу и простаивает",
         "включение отказано: рядом с новым местом базы лежит непустой журнал"}),
    "второй каталог установки не просмотрен": (
        [("read-guard.py", "    return [HERE] + ([Path(second)] if second and Path(second).is_dir() else [])\n", "    return [HERE]\n")], refusals,
        {"включение отказано: рабочая программа открывает базу сама", "старые черновики прежней версии, все девять, названы и включению не мешают"}),
    "рабочие программы не проверяются": (
        [("read-guard.py", "    return working, others\n", "    return [], others + working\n")], refusals,
        {"включение отказано: рабочая программа открывает базу сама",
         "включение отказано: прежний файл hook ещё зовёт строка настроек",
         "прежний файл hook, которого никто не зовёт, назван и включению не мешает"}),
    "прежний файл hook мешает всегда": (
        [("read-guard.py", " or calls.get(name) == []", "")], refusals,
        {"прежний файл hook, которого никто не зовёт, назван и включению не мешает"}),
    "настройки контура не прочитаны": (
        [("mezo_hooks.py", "if any(old in line for line in lines)]", "if False]")], refusals,
        {"включение отказано: прежний файл hook ещё зовёт строка настроек",
         "прежний файл hook, которого никто не зовёт, назван и включению не мешает"}),
    "прочитан один файл настроек из трёх": (
        [("mezo_hooks.py", "settings_places(settings_path(scripts))", "settings_places(settings_path(scripts))[:1]")], refusals,
        {"включение отказано: прежний файл hook ещё зовёт строка настроек",
         "прежний файл hook, которого никто не зовёт, назван и включению не мешает"}),      # включено уже на первом файле: называть его некому
    "про чужие настройки совет тот же": (
        [("read-guard.py", "    by_hand = [p.as_posix() for p in calls if p != ours]\n", "    by_hand = []\n")], refusals,
        {"включение отказано: прежний файл hook ещё зовёт строка настроек"}),
    "о занятой базе холостой прогон молчит": (
        [("read-guard.py", "повторите\" if dry else None", "повторите\" if False else None")], refusals,
        {"включение отказано: базу держит другая программа", "включение отказано: программа открыла базу и простаивает"}),
    "о журнале у нового места холостой прогон молчит": (
        [("read-guard.py", "        no_log_at(mezo_paths.moved_db(db))\n", "")], refusals,
        {"включение отказано: рядом с новым местом базы лежит непустой журнал"}),
    "просмотрен только верх каталогов": (
        [("read-guard.py", 'sorted(folder.rglob("*.py"))', 'sorted(folder.glob("*.py"))')], refusals,
        {"свои программы контура, и из local, названы строкой, включению не мешают", "включение отказано: рабочая программа открывает базу сама"}),
    "обработчик пакета принят за свой": (
        [("read-guard.py", "for name in (key, Path(key).name)}", "for name in (Path(key).name,)}")], refusals,
        {"включение отказано: рабочая программа открывает базу сама"}),
    "свои программы названы только после включения": (
        [("read-guard.py", "    if others:\n", "    if others and not dry:\n")], refusals,
        {"свои программы контура, и из local, названы строкой, включению не мешают", "старые черновики прежней версии, все девять, названы и включению не мешают"}),
    "занятую базу копируют": (
        [("read-guard.py", '        conn.execute("BEGIN EXCLUSIVE")\n        conn.execute("COMMIT")\n', ""),
         ("read-guard.py", "PRAGMA locking_mode = EXCLUSIVE", "PRAGMA locking_mode = NORMAL"),
         ("read-guard.py", ASKED, "    if True:\n        yield lambda: True\n"),
         ("read-guard.py", "        os.replace(source, target)\n", "        shutil.copyfile(source, target)\n")], refusals,
        {"включение отказано: базу держит другая программа", "включение отказано: программа открыла базу и простаивает",
         "прежний файл hook, которого никто не зовёт, назван и включению не мешает",      # копия оставляет две базы и без соседа
         "свои программы контура, и из local, названы строкой, включению не мешают",
         "старые черновики прежней версии, все девять, названы и включению не мешают"}),
    "оборванное включение не узнано": (
        [("mezo_paths.py", "    if not behind:\n", "    if not behind or not has_bytes(here):\n")], interrupted,
        {"обрыв включения: повтор доводит до конца, данные целы", "обрыв снятия: повтор доводит до конца, данные целы"}),
    "холостой прогон доводит оборванное включение до конца": ([("read-guard.py", "        if dry:\n", "        if False:\n")], interrupted,
                                                             {"обрыв включения: повтор доводит до конца, данные целы"}),
    "снятие оставляет каталог": ([("read-guard.py", "    drop_empty(moved.parent)\n", "    pass\n")], removed,
                                 {LET_GO, "снятие: файл тот же, хвостов нет, повтор — «уже снят»", "служба не найдена — отказ всё равно снимается",
                                  "команда без --db берёт базу своего контура"}),
    "без --db база ищется рядом с программой": (
        [("read-guard.py", "Path(a.db or HERE.parent / mezo_paths.DB_NAME)", "Path(a.db or HERE / mezo_paths.DB_NAME)")], removed,
        {"команда без --db берёт базу своего контура"}),
    "вторая база не замечена": ([("mezo_paths.py", '    if has_bytes(here):\n        return "both"', '    if False:\n        return "both"')], two_bases,
                                {"на прежнем месте и на новом лежат две базы: ни прочесть, ни записать, обе целы"}),
    "программа, открывающая файл сама, берёт одну из двух баз": (
        [("mezo_paths.py", "    _refuse_astray(path)\n    return moved_db(path)", '    (astray(path) or "x")[0] == "both" or _refuse_astray(path)\n    return moved_db(path)')],
        two_bases, {"на прежнем месте и на новом лежат две базы: ни прочесть, ни записать, обе целы"}),
    "копию базы велено положить на прежнее место": (
        [("mezo_paths.py", 'f"в {there}")', 'f"в {here}")')], two_bases,
        {"указатель есть, а базы за ним нет: так и сказано, и копия, положенная по этим словам, работает"}),
    "после переноса руками каталог остаётся": (
        [("read-guard.py", '        clean_up(db)\n        print("✅ уже снят', '        print("✅ уже снят')], moved_by_hand,
        {"файлы базы переложены на прежнее место руками: отказ снят, записи целы, включить можно снова"}),
    "общая проверка службу не спрашивает": (
        [("guard-all.py", 'sub_guard("служба", "guard-wall.py", skip, "--db", str(DB))', "pass")], whole_check,
        {"общая проверка контура говорит, выключен ли отказ и отстал ли указатель"}),
    "служба второй раз спрашивает сразу": ([("service:Sqlite.cs", "Thread.Sleep(200);", "")], service_between_moves,
                                           {"вопрос застал службу между двумя переносами включения: она спрашивает ещё раз и открывает базу"}),
    "слова владельца и карточки вместо причины говорят «базы нет»": (
        [("service:OwnerWordBody.cs", "if (!File.Exists(db) && !SqliteDb.MovedAway(db))", "if (!File.Exists(db))"),
         ("service:CardsCommon.cs", " && !SqliteDb.MovedAway(db))\n        {\n            io.PrintErr($\"ERR: БД", ")\n        {\n            io.PrintErr($\"ERR: БД")],
        same_words, {"команды роли называют беду с местом базы, а не говорят «базы нет»",
                     "карточки, спрошенные у службы мимо клиента, называют ту же беду"}),
    "подставная служба остановилась между вопросом и открытием": ([("service:Sqlite.cs", """                here = HasBytes(path) ? OpenFile(""", """                bool Met(string mark, bool there)
                {
                    if (!File.Exists(path + ".stand")) return true;
                    File.WriteAllText(path + mark, "");
                    SpinWait.SpinUntil(() => File.Exists(path) == there, 20000);
                    return true;
                }
                if (last) Met(".again", true);
                here = HasBytes(path) && (last || Met(".asked", false)) ? OpenFile(""")], lost_file, set()),
    "унесённый файл служба второй раз не спрашивает": (
        [("service:Sqlite.cs", "when (!last && e.Code == CannotOpen)", 'when (last == File.Exists(path + ".once") && e.Code == CannotOpen)')],
        functools.partial(lost_file, once="да"), {LOST_FILE}),
    "подставная служба указателя не узнаёт": (
        [("service:Sqlite.cs", "[0][0] is PointerId;", '[0][0] is PointerId && Environment.GetEnvironmentVariable("STAND_BLIND") is null;')],
        functools.partial(self_check, STAND_BLIND="1"), set()),
    "неудача шага об указателе не меняет итога самопроверки": (
        [("service:Bodies.cs", "allOk &= RunStep(io, 4, ", 'allOk &= (Environment.GetEnvironmentVariable("STAND_DEAF") is not null) | RunStep(io, 4, ')],
        functools.partial(self_check, STAND_BLIND="1", STAND_DEAF="1"), {BLIND}),
    "число указателя у клиентов другое": ([("mezo_paths.py", "READ_GUARD_ID = 0x4D5A5244", "READ_GUARD_ID = 0x4D5A5245")], whole_tree,
                                          {"служба и клиенты узнают указатель по одному числу и одному месту"}),
    "программа не названа": ([("db_opens.py", '    "scratch-folders": ', '    "scratch-gone": ')], whole_tree,
                             {"каждая программа, открывающая файл сама, берёт путь у real_db или названа"}),
    "старый черновик сочтён рабочей программой": ([("read-guard.py", "path.stem in db_opens.DRAFTS or ", "")], refusals,
                                                  {"старые черновики прежней версии, все девять, названы и включению не мешают"}),
    "один черновик выпал из перечня": ([("db_opens.py", '          "migrate-addressee", ', "          ")], refusals,
                                       {"старые черновики прежней версии, все девять, названы и включению не мешают"}),
    "черновики второго каталога сочтены рабочими": (
        [("read-guard.py", "path.stem in db_opens.DRAFTS or ", "(folder == HERE and path.stem in db_opens.DRAFTS) or ")], refusals,
        {"старые черновики прежней версии, все девять, названы и включению не мешают"}),
    "довольно слова real_db в тексте программы": (
        [("db_opens.py", "        comes_from_real_db(path, line)\n", '        "real_db" in text\n')], whole_tree,
        {"судится каждое место открытия, а не слово real_db в тексте программы"}),
    "свои программы в local не просмотрены": ([("read-guard.py", "(*install_folders(db), local)", "install_folders(db)")], refusals,
                                              {"свои программы контура, и из local, названы строкой, включению не мешают"}),
    "любая неудача названа чужой программой": (
        [("read-guard.py", "        busy = isinstance(e, Busy) or is_locked(e)\n", "        busy = True\n")], refusals,
        {"включение не вышло по другой причине: о чужой программе ни слова"}),
    "непустой журнал рядом не замечен": (
        [("read-guard.py", "        if os.path.exists(log) and os.path.getsize(log):", "        if False:")], refusals,
        {"включение отказано: рядом с новым местом базы лежит непустой журнал"}),
    "рядом с базой ищут журнал только одного вида": (
        [("read-guard.py", 'for tail in ("-wal", "-journal"))', 'for tail in ("-wal",))')], refusals,
        {"включение отказано: рядом с новым местом базы лежит непустой журнал"}),
    "проверка службы не считает нечитаемую базу бедой": (
        [("guard-wall.py", 'if state in ("off", "on", "stale") else "fail"', 'if state in ("off", "on", "stale", "unread") else "fail"')], unreadable,
        {"база за указателем испорчена: снятие возвращает файл как есть"}),
    "испорченная база не возвращается": ([("read-guard.py", "        conn, unread = None, str(e)\n    try:\n", "        raise\n    try:\n")], unreadable,
                                         {"база за указателем испорчена: снятие возвращает файл как есть"}),
    "о нечитаемой базе при снятии не сказано": ([("read-guard.py", "    if unread:\n", "    if False:\n")], unreadable,
                                                {"база за указателем испорчена: снятие возвращает файл как есть"}),
    "о нечитаемой базе говорит только холостой прогон": (
        [("read-guard.py", 'if state not in ("absent", "lost", "both", "unread"):',
          'if state not in ("absent", "lost", "both") and (state != "unread" or a.dry_run is False):')], unreadable,
        {"база за указателем испорчена: снятие возвращает файл как есть"}),
    "замок у каждой команды свой": ([("read-guard.py", '"wall" / "read-guard.lock"', '"wall" / f"read-guard-{os.getpid()}.lock"')], two_commands,
                                    {"две команды разом: вторая отказывает словами, первая доходит до конца",
                                     "шаг схемы посреди обновления указателя: применён, о неудаче обновления сказано с командой"}),
    "вторая команда замка не ждёт": ([("read-guard.py", "                if time.monotonic() > until:\n", "                if True:\n")], two_commands,
                                     {"две команды разом: вторая отказывает словами, первая доходит до конца"}),
    "ответ «указатель ли это» запоминается": (
        [("mezo_paths.py", "def is_pointer(path) -> bool:", "@__import__('functools').lru_cache\ndef is_pointer(path) -> bool:")], living_program,
        {"отказ включили и сняли при работающей программе: следующее её обращение отвечает верно"}),
    "опрос ленты при ошибке не закрывает соединение": (
        [("vnext/prototype/watch-feed.py", "    with contextlib.closing(", "    with contextlib.nullcontext(")], living_program,
        {"отказ включили и сняли при работающей программе: следующее её обращение отвечает верно"}),
    # без этой проверки шаги заводят пустой файл и падают на нём: падение здесь — сама беда, а не помеха
    "шаг схемы об обрыве молчит": ([("schema_journal.py", "        if trouble:\n", "        if False:\n")], after_abort,
                                   {"включение оборвалось: каждый шаг схемы называет причину и команду, пустого файла не заводит",
                                    "программа упала с трассировкой"}),
    "шаг отказа записи об обрыве молчит": (
        [("migrations/20261203-wall-write-guard.py", "    if trouble:\n        print(f\"⛔ не запустился: {trouble[1]}", "    if False:\n        print(f\"⛔ не запустился: {trouble[1]}")],
        after_abort, {"включение оборвалось: каждый шаг схемы называет причину и команду, пустого файла не заводит"}),
    "программы об обрыве не спрашивают": (
        [("mezo_paths.py", "        _refuse_astray(path)\n    return Path(path).is_file()\n", "        pass\n    return Path(path).is_file()\n")], every_command,
        {"включение оборвалось: каждая программа контура, которой нужна база, называет причину и команду"}),
    "подсказка о ключе пути беду с базой глотает": (
        [("mezo_paths.py", "            if has_bytes(place) or has_bytes(moved_db(place)):", "            if _is_db_file(place):")], every_command,
        {"включение оборвалось: каждая программа контура, которой нужна база, называет причину и команду"}),
    "опрос ленты спрашивает о базе сам": (
        [("vnext/prototype/watch-feed.py", "if not mezo_paths.has_db(db):", "if not db.exists():")], every_command,
        {"включение оборвалось: каждая программа контура, которой нужна база, называет причину и команду"}),
    "новый контур об обрыве не спрашивает": (
        [("scripts/init-group.py", "    if astray or mezo_paths.is_pointer(db_path):\n", "    if False:\n")], after_abort,
        {"включение оборвалось: новый контур на этом месте не заводится"}),
    "уборка читает указатель вместо базы": ([("mezo_stand.py", "        return mezo_paths.real_db(src)\n", "        return src\n")], stand_cleanup,
                                            {"уборка временных каталогов читает признаки «нужен» из базы за указателем"}),
    "путь в адресе базы не экранирован": ([("mezo_paths.py", "quote(path, safe='/:')", "path")], odd_path, {"в пути к контуру «#», «%» и пробел"}),
    "слова клиента разошлись со службой": ([("mezo_paths.py", "до этого ни одна не открывается", "до тех пор ни одна не открывается")], same_words,
                                           {"служба и клиенты называют беду с местом базы одними словами"}),
    "готовая команда шага без кавычек": ([("schema_journal.py", """ else f'"{x}"' for x in""", " else x for x in")], schema_step,
                                         {"шаг схемы прошёл: указатель знает новую таблицу"}),
    "о беде с местом базы второй раз не спрошено": ([("mezo_paths.py", "    time.sleep(0.2) ", "    pass            ")], between_moves,
                                                    {"вопрос застал включение между двумя переносами: беды не названо"}),
    "память роли вместо причины говорит «базы нет»": (
        [("read-phoenix.py", 'f"ERR: {e}" if Path(args.db).exists() else ', "")], same_words,
        {"команды роли называют беду с местом базы, а не говорят «базы нет»"}),
}
# поломка одной проверки → вид из MEANWHILE, который её держит
for _broken, _was, _now, _held in (
        ("база открывается и там, где файла нет", 'mezo_paths.file_uri(path, "rw"), uri=True, timeout=WAIT, isolation_level',
         'mezo_paths.file_uri(path, "rwc"), uri=True, timeout=WAIT, isolation_level', "базу уже вернула другая команда: снятие не заводит пустой файл"),
        ("что лежит на месте базы, перед переносом не проверено", "    if not mezo_paths.has_bytes(source) or mezo_paths.is_pointer(source):\n",
         "    if False:\n", "базу перенесли перед самым переносом: указатель на её место не ложится"),
        ("куда ложится база, не проверено", "    if mezo_paths.has_bytes(target) and not mezo_paths.is_pointer(target):\n", "    if False:\n",
         "на прежнем месте появилась чужая база: снятие поверх неё не кладёт"),
        ("куда ложится указатель, не проверено", "    if mezo_paths.has_bytes(db) and not mezo_paths.is_pointer(db):\n", "    if False:\n",
         "база вернулась перед заменой указателя: указатель поверх неё не ложится"),
        ("«ничего не изменено» сказано без проверки", "now == before else f\"   Сейчас", "True else f\"   Сейчас",
         "чужая программа завела базу посреди включения: сказано, что баз две"),
        ("таблицы после переноса не сосчитаны", "        if got != count:\n", "        if False:\n",
         "таблиц после переноса меньше, чем до него: база возвращена"),
        ("указатель не встал, а база не возвращена", "        except (OSError, Refused):                     # указатель не встал\n            _take_back(moved, db)\n",
         "        except (OSError, Refused):\n", "указатель не встал на прежнее место: база возвращена"),
        ("после неудачного снятия указателя нет", "        if not mezo_paths.has_bytes(db) and mezo_paths.has_bytes(moved):\n", "        if False:\n",
         "таблиц после снятия меньше, чем до него: база снова за указателем"),
        ("после переноса замечена только недостача таблиц", "        if got != count:\n", "        if got < count:\n",
         "таблиц после переноса больше, чем до него: база возвращена"),
        ("журнал у прежнего места не просмотрен", "no_log_at(source, target)", "no_log_at(target)",
         "в базу записали перед самым переносом, запись ещё в журнале: база остаётся на месте"),
        ("служба прочла меньше, чем лежит в базе, а включение состоялось", "got == want else", "got <= want else",
         "служба прочла за указателем не всё: база возвращена"),
        ("служба прочла больше, чем было в базе, а включение состоялось", "got == want else", "got >= want else",
         "служба прочла за указателем лишнее: база возвращена"),
        ("служба не ответила, а включение состоялось", "        return str(e).strip()\n", "        return None\n",
         "служба за указателем не ответила: база возвращена"),
        ("служба после переноса не спрошена", "    trouble = reads_through_service(db, move_in(db))\n", "    trouble = move_in(db) and None\n",
         "служба прочла за указателем не всё: база возвращена")):
    BREAKS[_broken] = ([("read-guard.py", _was, _now)], functools.partial(meanwhile, name=_held), {_held})



def several(w: World, names) -> None:
    for name in names:
        meanwhile(w, name)


for _broken, _was, _now, _held in (
        ("что делать дальше, отрезано", "Сейчас: {now[1]}{", "Сейчас: {now[1].split('. ')[0]}{",
         ("чужая программа завела базу посреди включения: сказано, что баз две", HALF_LEFT)),
        ("следующий шаг не назван", "{next_step(db, before[0], now[0], a.remove)}", "",
         (NOT_BACK, "базу уже вернула другая команда: снятие не заводит пустой файл", "базу уже перенесла другая команда: включение её не трогает"))):
    BREAKS[_broken] = ([("read-guard.py", _was, _now)], functools.partial(several, names=_held), set(_held))
# открыт ли файл у другой программы, каждая система отвечает по-своему
BREAKS |= {"занятый файл не отличён от прочих бед": (
    [("read-guard.py", '        if held or getattr(e, "winerror", None) == SHARING_VIOLATION:', "        if False:")], refusals,
    {"включение отказано: программа открыла базу и простаивает"}),
    "занятый каталог убирают с одной попытки": ([("read-guard.py", "or time.monotonic() > until:\n            return\n        with", "or True:\n            return\n        with")],
                                                removed, {LET_GO})} if os.name == "nt" else {"открыт ли файл, система не спрошена": (
        [("read-guard.py", ASKED, "    if True:\n        yield lambda: True\n")], refusals,
        {"включение отказано: программа открыла базу и простаивает", "включение отказано: базу держит другая программа"})}
if sys.platform == "linux":
    BREAKS |= {
        "не спрошено, не пришла ли программа посреди переноса": (
            [("read-guard.py", "        if not still_nobody():\n", "        if False:\n")], came_meanwhile,
            {f"Linux: программа открыла базу посреди {what}: перенос отменён, её запись цела" for what in ("включения", "снятия")}
            | {"программа упала с трассировкой"}),        # упала пришедшая: базу у неё унесли из-под рук, это и есть беда
        "номер процесса не назван": (
            [("read-guard.py", "return f\"процесс {', '.join(found)}\" if found else", 'return "процесс" if found else')], refusals,
            {"включение отказано: программа открыла базу и простаивает"}),
        "ответ системы передан как есть": (
            [("read-guard.py", "            raise _no_answer(e.strerror) from e\n", "            raise\n")], no_answer, SILENT),
        "до включения система об открытом файле не спрошена": (
            [("read-guard.py", "(service_trouble(db), moving_trouble(db, dry)) if t]", "(service_trouble(db),) if t]")], no_answer, SILENT - {SILENT_REMOVAL}),
        "есть ли у системы такой вопрос, не проверено": (
            [("read-guard.py", '    if not hasattr(fcntl, "F_SETLEASE"):\n', "    if False:\n")], no_answer,
            SILENT | {"программа упала с трассировкой"})}        # вопроса нет — задать его значит упасть, это и есть беда


def main() -> int:
    for edits, _, _ in BREAKS.values():
        for name, was, now in edits:
            edited(source_of(name), was, now)
    home, breaking = mezo_stand.new("bite-read-guard-"), "--break" in sys.argv[1:]
    broken = [(name.removeprefix(OF_SERVICE), was, now) for edits, _, _ in BREAKS.values() for name, was, now in edits if name.startswith(OF_SERVICE)]
    try:
        broken_service = mezo_stand.build_broken_service(HERE / "mezo_read.py", broken, home / "broken-service") if breaking else None
    except mezo_stand.BrokenServiceRefused as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: служба с нарочными поломками не собралась — {e}")
    built = build(home)

    def results(number, section, edits=()) -> dict:
        world = World(home / f"w{number:02}", *built, edits, broken_service)
        section(world)
        crashed = [last for where, last in CRASHED if where.is_relative_to(world.home)]
        return world.got | ({"программа упала с трассировкой": crashed} if crashed else {})

    jobs = [(section, ()) for section in SECTIONS]
    if breaking:
        jobs += [(section, edits) for edits, section, _ in BREAKS.values()]
    failed = total = 0
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        answers = pool.map(lambda job: results(job[0], *job[1]), enumerate(jobs))
        for _ in SECTIONS:
            for name, said in next(answers).items():
                total, failed = total + 1, failed + bool(said)
                print(f"{'🔴' if said else '✅'} {name}" + "".join(f"\n   не сошлось — {x}" for x in said), flush=True)
        for (name, (_, _, expected)), got in zip(BREAKS.items(), answers):
            fallen = {n: said for n, said in got.items() if said}
            total, failed = total + 1, failed + (set(fallen) != expected)
            print(f"{'✅' if set(fallen) == expected else '🔴'} нарочная поломка «{name}»: " + (
                (f"поймана, случаев {len(fallen)}" if expected else "случай проходит, как и должен") if set(fallen) == expected else f"ждали провала {sorted(expected)}, провалились {fallen}"), flush=True)
    print(f"ИТОГ: прошло {total - failed} из {total}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
