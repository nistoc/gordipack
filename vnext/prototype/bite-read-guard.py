#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ПРИЁМКА: отказ чтения мимо службы (scripts/read-guard.py). База переезжает за указатель: чужая программа получает отказ с причиной,
а команды роли, обслуживание, шаги схемы, обновление и возврат версии работают как прежде.

СТЕНД. Учебный пакет — репозиторий git из трёх версий этого дерева: «прежняя» (указателя не знает), «испытуемая», «следующая» (новый шаг
схемы и новый файл). Контур собран init-group.py из испытуемой версии, с настоящей службой: берётся готовая сборка пакета, dotnet не нужен.
Каждый случай получает свою копию контура. Живой базы приёмка не касается.

СЛУЧАИ названы словами; что именно сверено, видно по печати. Одинаковость ответов судится так: две копии контура, у одной отказ включён,
одни и те же команды подряд; коды и весь вывод обязаны совпасть знак в знак, кроме пути копии, часов и строки о самом отказе.

НАРОЧНЫЕ ПОЛОМКИ (--break) — замены в копиях программ контура; провалиться обязаны ровно названные случаи.

    python vnext/prototype/bite-read-guard.py             случаи
    python vnext/prototype/bite-read-guard.py --break     и нарочные поломки
КОДЫ: 0 — принято · 1 — случай не прошёл или поломка не поймана · 2 — мерить нечем
"""
from __future__ import annotations

import concurrent.futures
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
conn = sqlite3.connect(ap.parse_args().db, isolation_level=None)
conn.execute("BEGIN IMMEDIATE")
conn.execute("CREATE TABLE step_probe (word TEXT)")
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
# часы и то, что от них считается (ключ подтверждения, отпечаток записок), и сама строка общей проверки об отказе чтения
VARIES = re.compile(r"ℹ️ отказ чтения мимо службы .*|\b(?:[0-9a-f]{6}|[0-9a-f]{16}|[0-9a-f]{40})\b|\d{4}-\d\d-\d\d(?:[ T]\d\d:\d\d(?::\d\d(?:\.\d+)?)?)?Z?|\b\d\d:\d\d(?::\d\d)?\b|\b\d+(?:[.,]\d+)? (?:мс|с|сек|мин)\b")


def run(args, env, cwd) -> tuple[int, str]:
    done = subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], capture_output=True, env=env, cwd=str(cwd), timeout=600,
                          stdin=subprocess.DEVNULL)
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace").replace("\r\n", "\n")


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

    def run(self, name, *args) -> tuple[int, str]:
        return run([name if Path(name).is_absolute() else self.scripts / name, *args], self.env, self.root)

    def guard(self, *args) -> tuple[int, str]:
        return self.run("read-guard.py", "--db", self.db, *args)

    def printed(self, text: str) -> tuple[int, str]:
        """Выполнить команду, которую напечатала программа: последняя строка, где есть «python »."""
        line = [ln for ln in text.splitlines() if "python " in ln][-1]
        return run(shlex.split(line[line.index("python ") + len("python "):]), self.env, self.root)

    def sql(self, text, *params, path=None) -> list:
        """Запрос к самому файлу базы, где бы он ни лежал."""
        conn = sqlite3.connect(path or (self.moved if self.moved.is_file() else self.db))
        try:
            rows = conn.execute(text, params).fetchall()
            conn.commit()
            return rows
        finally:
            conn.close()

    def layout(self, tails=False) -> list[str]:
        """Файлы базы и указателя; tails — и служебные файлы SQLite (-wal, -shm): чтение законно оставляет их рядом с базой."""
        found = [p.relative_to(self.mez).as_posix() for p in (
            *self.mez.glob("mezosync.db*"), *self.wall.glob("*.pointer*"), *self.wall.glob("pointer-check-*"), *self.wall.glob("base"),
            *self.wall.glob("base/*"))]
        return sorted(p for p in found if tails or not p.endswith(("-wal", "-shm")))


OFF = ["mezosync.db"]
ON = ["mezosync.db", "wall/base", "wall/base/mezosync.db"]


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

    def __init__(self, home: Path, pack: Path, versions: list[str], source: Contour, edits=()):
        self.home, self.pack, self.versions, self.source, self.edits = home, pack, versions, source, edits
        self.got, self.copies = {}, 0

    def copy(self, enabled=False) -> Contour:
        self.copies += 1
        root = self.home / f"c{self.copies:02}"
        shutil.copytree(self.source.root, root)
        contour = Contour(root)
        for name, was, now in self.edits:
            edit(contour.scripts / name, was, now)
        if enabled:
            contour.enabled = contour.guard()
        return contour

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
    w.case("новый контур: отказ выключен, чужое чтение проходит", код=(code == 0, out), файлы=(c.layout() == OFF, c.layout()),
           строка=("ℹ️ отказ чтения мимо службы выключен\n" in out, out), чтение=foreign(c.db, "SELECT count(*) FROM rules").startswith("прошло"))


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
    made = foreign(c.db, "CREATE TABLE own (x)")
    w.case("чужая программа: в указатель ничего не записать", таблица=("readonly" in made, made), указатель=sha(c.db) == pointer,
           файлы=(c.layout() == ON, c.layout()))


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
     "--granted-at", "2026-12-03 10:00 UTC", "--source-ref", "проба"),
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
           команды_без_отказа=(not failed, failed), файлы=(on.layout() == ON, on.layout()))
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        was, now = pool.map(lambda c: answers_of(c, w, SERVICE), (off, on))
    failed = [f"{name}: код {code} «{text.strip()[-300:]}»" for name, code, text in was if code]
    copies = [plain(dump.read_text(encoding="utf-8"), c).splitlines() if (dump := c.root / "dump.sql").is_file() else [] for c in (off, on)]
    w.case("программы обслуживания отвечают как до включения, копия базы полная", ответы=unlike(was, now),
           программы_без_отказа=(not failed, failed), копия=(copies[0] == copies[1] and len(copies[0]) > 100, [(a, b) for a, b in zip(*copies) if a != b][:1] or [len(x) for x in copies]),
           строка_снята=on.sql("SELECT count(*) FROM messages WHERE id = 3") == [(0,)])


def schema_step(w: World) -> None:
    c = w.copy(enabled=True)
    (c.scripts / "migrations" / STEP).write_text(STEP_TEXT, encoding="utf-8", newline="\n")
    before = sha(c.moved)
    code, out = c.run(f"migrations/{STEP}")
    w.case("шаг схемы по прежнему адресу: отказ с готовой командой, база не тронута", код=(code == 2, out), слова="указатель" in out,
           база=sha(c.moved) == before)
    code, out = c.printed(out) if "python " in out else (code, out)
    known = foreign(c.db, "SELECT word FROM step_probe")
    w.case("шаг схемы прошёл: указатель знает новую таблицу", код=(code == 0 and "шаг применён" in out, out), сказано="обновлён" in out,
           указатель=(REASON in known, known), таблица=c.sql("SELECT count(*) FROM sqlite_master WHERE name = 'step_probe'") == [(1,)])
    c.sql("CREATE TABLE by_hand (x)")
    code, out = c.run("guard-wall.py", "--db", c.db)
    told = [ln for ln in out.splitlines() if ln.startswith("⚠️") and "by_hand" in ln]
    again, said = c.printed(told[0]) if told else (None, out)
    after = c.run("guard-wall.py", "--db", c.db)
    w.case("указатель отстал от схемы: названо с командой, команда его обновляет", код=(code == 0, out), строка=(bool(told), out),
           команда=(again == 0, said), потом=("указатель знает все" in after[1], after[1]))


def update_and_back(w: World) -> None:
    c = w.copy(enabled=True)
    old, _, following = w.versions
    pack = ("--db", c.db, "--source", w.pack, "--rev")
    files = {p.name: sha(p) for p in c.scripts.glob("*.py")}
    before = sha(c.moved)
    code, out = c.run("update-tools.py", *pack, old, "--apply")
    w.case("версия, не знающая указателя: отказ с готовой командой, контур не тронут", код=(code == 1, out),
           слова="отказ чтения мимо службы включён" in out, файлы={p.name: sha(p) for p in c.scripts.glob("*.py")} == files,
           база=c.moved.is_file() and sha(c.moved) == before)
    code, out = c.run("update-tools.py", *pack, following, "--apply")
    commit = c.sql("SELECT value FROM meta WHERE key = 'template_commit'")
    back, said = c.run("update-tools.py", "--db", c.db, "--source", w.pack, "--back", "--apply")
    w.case("обновление и возврат к версии, знающей указатель, идут при включённом отказе", обновление=(code == 0, out),
           версия=(commit == [(following,)], commit), новый_файл=(c.scripts / "newcomer.py").is_file(), возврат=(back == 0, said),
           файлы=(c.layout() == ON, c.layout()), чужое_чтение=REASON in foreign(c.db, "SELECT * FROM meta"))
    code, out = c.guard("--remove")
    again, said = c.run("update-tools.py", *pack, old, "--apply")
    w.case("отказ снят — прежняя версия ставится, база на прежнем месте", снятие=(code == 0, out), установка=(again == 0, said),
           файлы=(c.layout() == OFF, c.layout()), чтение=foreign(c.db, "SELECT count(*) FROM rules").startswith("прошло"))


def refusals(w: World) -> None:
    def refused(c: Contour, *words) -> dict:
        before = sha(c.db)
        code, out = c.guard()
        return {"код": (code == 1, out), "слова": (all(x in out for x in words), out), "база": sha(c.db) == before,
                "файлы": (c.layout() == OFF, c.layout())}
    unmet = "⛔ условие включения не выполнено: "
    c = w.copy()
    (c.wall / "current.txt").rename(c.wall / "current-off.txt")
    w.case("включение отказано: службы нет", **refused(c, unmet + "служба контура не годна"))
    c = w.copy()                        # служба прежнего выпуска: число указателя ей незнакомо
    edit(c.scripts / "mezo_paths.py", "READ_GUARD_ID = 0x4D5A5244", "READ_GUARD_ID = 0x4D5A5245")
    w.case("включение отказано: служба указателя не знает", **refused(c, unmet + "служба контура не открывает базу за указателем"))
    c = w.copy()
    with open(c.scripts / "set-rule.py", "a", encoding="utf-8", newline="") as f:
        f.write("\r\n\r\ndef straight(path):\r\n    import sqlite3\r\n    return sqlite3.connect(path)\r\n")
    w.case("включение отказано: рабочая программа открывает базу сама", **refused(c, unmet, "/set-rule.py (строки "))
    c = w.copy()
    before = sha(c.db)                  # до соседа: на Linux прочесть файл в этом же процессе — снять с него и замок соседа
    neighbour = sqlite3.connect(c.db)   # прочёл и простаивает: переезд прошёл бы у него из-под рук
    neighbour.execute("SELECT count(*) FROM rules").fetchall()
    code, out = c.guard()
    neighbour.close()
    w.case("включение отказано: базу держит другая программа", код=(code == 1, out), слова="держит другая программа" in out,
           база=sha(c.db) == before, файлы=(c.layout() == OFF, c.layout()))
    c = w.copy()
    (c.scripts / "own-report.py").write_text("import sqlite3\nprint(sqlite3.connect('mezosync.db'))\n", encoding="utf-8")
    before = sha(c.db)
    dry, planned = c.guard("--dry-run")
    kept = c.layout() == OFF and sha(c.db) == before
    code, out = c.guard()
    named = [ln for ln in out.splitlines() if ln.startswith("ℹ️") and "own-report.py" in ln]
    w.case("своя программа контура названа строкой, включению не мешает", код=(code == 0, out), строка=(bool(named), out),
           холостой_прогон=(dry == 0 and kept, planned))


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
        code, out = c.guard()
        point = f"{when} переноса, {'база' if target == 'moved' else 'указатель'}"
        checks[point] = (code == 0 and c.layout() == ON and sha(c.moved) == data, (code, out, c.layout()))
        checks[f"{point}: команды называют read-guard.py"] = (all(rc and "read-guard.py" in text for rc, text in told), told)
        checks[f"{point}: место обрыва"] = half == ((when, target) in (("после", "moved"), ("до", "db")))
    w.case("обрыв включения: повтор доводит до конца, данные целы", **checks)
    checks = {}
    for when in ("до", "после"):
        c = w.copy(enabled=True)
        data = sha(c.moved)
        aborted(c, when, c.db, "--remove")
        code, out = c.guard("--remove")
        checks[when] = (code == 0 and c.layout() == OFF and sha(c.db) == data, (code, out, c.layout()))
    c = w.copy()
    data = sha(c.db)
    aborted(c, "после", c.moved)
    code, out = c.guard("--remove")
    checks["оборванное включение снимается"] = (code == 0 and c.layout() == OFF and sha(c.db) == data, (code, out, c.layout()))
    w.case("обрыв снятия: повтор доводит до конца, данные целы", **checks)


def removed(w: World) -> None:
    c = w.copy()
    data = sha(c.db)
    on, off, again = c.guard(), c.guard("--remove"), c.guard("--remove")
    w.case("снятие: файл тот же, хвостов нет, повтор — «уже снят»", включение=(on[0] == 0, on[1]), снятие=(off[0] == 0, off[1]),
           повтор=(again[0] == 0 and "уже снят" in again[1], again[1]), файл=sha(c.db) == data,
           файлы=(c.layout(tails=True) == OFF, c.layout(tails=True)))
    c = w.copy(enabled=True)
    neighbour = sqlite3.connect(c.moved)
    neighbour.execute("SELECT count(*) FROM rules").fetchall()
    code, out = c.guard("--remove")
    neighbour.close()
    w.case("снятие отказано, пока базу держит другая программа", код=(code == 1, out), слова="держит другая программа" in out,
           указатель=REASON in foreign(c.db, "SELECT * FROM meta"), база=c.moved.is_file())
    twice = c.guard()
    inside = c.run("read-guard.py", "--db", c.moved)
    w.case("повтор включения — «уже включён», и по адресу самой базы тоже", повтор=(twice[0] == 0 and "уже включён" in twice[1], twice[1]),
           сама_база=(inside[0] == 0 and "уже включён" in inside[1], inside[1]), файлы=(c.layout() == ON, c.layout()))
    (c.wall / "current.txt").rename(c.wall / "current-off.txt")
    code, out = c.guard("--remove")
    w.case("служба не найдена — отказ всё равно снимается", код=(code == 0, out), файлы=(c.layout(tails=True) == OFF, c.layout(tails=True)))


def two_bases(w: World) -> None:
    c = w.copy(enabled=True)
    shutil.copyfile(c.moved, c.db)
    c.sql("CREATE TABLE only_here (x)", path=c.db)
    before = sha(c.db), sha(c.moved)
    code, out = c.guard()
    check, told = c.run("guard-wall.py", "--db", c.db)
    w.case("на прежнем месте и на новом лежат две базы: отказ, обе целы", код=(code == 2, out), слова="решает человек" in out,
           базы=(sha(c.db), sha(c.moved)) == before, проверка=(check == 1 and "решает человек" in told, told))
    c = w.copy(enabled=True)
    c.moved.rename(c.root / "taken.db")
    code, out = c.guard()
    listed, _ = c.run("set-rule.py", "--list")
    check, told = c.run("guard-wall.py", "--db", c.db)
    w.case("указатель есть, а базы за ним нет: так и сказано", код=(code == 2 and "вернуть её из копии" in out, out),
           проверка=(check == 1 and "вернуть её из копии" in told, told), команда=listed != 0)
    c = w.copy(enabled=True)
    data = sha(c.moved)
    with open(c.db, "r+b") as f:        # заголовок с числом указателя цел, перечень таблиц за ним испорчен
        f.seek(100)
        f.write(b"\xff" * 3000)
    code, out = c.guard()
    w.case("указатель испорчен: та же команда собирает его заново", код=(code == 0, out), база=sha(c.moved) == data,
           указатель=REASON in foreign(c.db, "SELECT * FROM meta"))


def whole_tree(w: World) -> None:
    c = w.copy()
    spec = importlib.util.spec_from_file_location("db_opens_judged", c.scripts / "db_opens.py")
    opens = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(opens)
    named = dict(re.findall(r'(PointerId|MovedFolder) = "?([^";]+)', (PACK / "vnext/service/GordiWall/Sqlite.cs").read_text(encoding="utf-8-sig")))
    asked = "import mezo_paths, pathlib; print(hex(mezo_paths.READ_GUARD_ID), mezo_paths.moved_db(pathlib.Path('x/a.db')).as_posix())"
    said = run(["-c", asked], dict(c.env, PYTHONPATH=str(c.scripts)), c.root)[1].split()
    straight = [f"{p.relative_to(PACK).as_posix()}: {lines}" for top in ("scripts", "vnext/prototype", "vnext/tools", "vnext/sandbox")
                for p in sorted((PACK / top).glob("*.py")) if not p.name.startswith("bite-") and p.stem not in opens.DRAFTS
                if (lines := opens.keeps_old_address(p.name, p.read_text(encoding="utf-8-sig")))]
    gone = [n for n in opens.OTHER_FILES if not any((PACK / top / f"{n}.py").is_file() for top in ("scripts", "vnext/prototype", "vnext/tools"))]
    w.case("служба и клиенты узнают указатель по одному числу и одному месту",
           число=(int(named["PointerId"], 16) == int(said[0], 16), (named, said)), место=(f"x/{named['MovedFolder']}a.db" == said[1], (named, said)))
    w.case("каждая программа, открывающая файл сама, берёт путь у real_db или названа", программы=(not straight, straight), лишние=(not gone, gone))
    asked = ("import importlib, pathlib, sys; f = importlib.import_module('update-tools').closure_of_prototype_links; "
             "print('связано', *sorted(f(*map(pathlib.Path, sys.argv[1:]))))")
    _, linked = run(["-c", asked, c.scripts, PACK / "vnext/prototype"], dict(c.env, PYTHONPATH=str(c.scripts)), c.root)
    drafts = [n for n in linked.split() if Path(n).stem in opens.DRAFTS]
    w.case("старых черновиков установщик контуру не кладёт", черновики=(linked.startswith("связано ") and not drafts, drafts or linked[-300:]))


def crowd(w: World) -> None:
    c = w.copy(enabled=True)
    commands = [("write-message.py", "--role", "CORE", "--to", "COORD", "--body", f"записка {n}") for n in range(4)]
    commands += [("read-messages.py", "--role", "COORD"), ("set-rule.py", "--list"), ("messages-fold.py", "--role", "COORD"),
                 ("clean-words.py", "check")]
    with concurrent.futures.ThreadPoolExecutor(len(commands)) as pool:
        got = list(pool.map(lambda args: c.run(*args), commands))
    w.case("чтение, запись и обслуживание разом", коды=(all(code == 0 for code, _ in got), [out for code, out in got if code]),
           записки=c.sql("SELECT count(*) FROM messages") == [(4,)], база=c.sql("PRAGMA integrity_check") == [("ok",)])


SECTIONS = (new_contour, foreign_programs, same_answers, schema_step, update_and_back, refusals, interrupted, removed, two_bases, whole_tree,
            crowd)

# поломка: (замены «программа контура · было · стало», раздел, случаи, которые обязаны провалиться)
BREAKS = {
    "указатель молчит: вместо отказа пустое поле": (
        [("read-guard.py", 'f"{_quoted(REASON)}() AS {_quoted(c)}"', 'f"NULL AS {_quoted(c)}"')], foreign_programs,
        {"чужая программа: каждое обращение отклонено с причиной"}),
    "представлений в указателе нет": (
        [("read-guard.py", "WHERE type IN ('table', 'view') ORDER", "WHERE type = 'table' ORDER")], foreign_programs,
        {"чужая программа: каждое обращение отклонено с причиной"}),
    "в указатель можно писать": ([("read-guard.py", "        f.write(READ_ONLY)\n", "        pass\n")], foreign_programs,
                                 {"чужая программа: в указатель ничего не записать"}),
    "программы обслуживания открывают указатель": (
        [("mezo_paths.py", '''def real_db(path) -> Path:
''', '''def real_db(path) -> Path:
    return Path(path)
''')], same_answers,
        {"команды роли отвечают знак в знак как до включения", "программы обслуживания отвечают как до включения, копия базы полная"}),
    "шаг схемы указателя не замечает": ([("schema_journal.py", "\n_refuse_step_at_pointer()\n", "\n")], schema_step,
                                        {"шаг схемы по прежнему адресу: отказ с готовой командой, база не тронута",
                                         "шаг схемы прошёл: указатель знает новую таблицу"}),
    "шаг схемы указатель не обновляет": ([("schema_journal.py", "    _keep_pointer(conn)\n", "")], schema_step,
                                         {"шаг схемы прошёл: указатель знает новую таблицу"}),
    "отставший указатель не назван": ([("read-guard.py", "    if have == want:\n", "    if True:\n")], schema_step,
                                      {"шаг схемы прошёл: указатель знает новую таблицу",
                                       "указатель отстал от схемы: названо с командой, команда его обновляет"}),
    "установщик ставит версию, не знающую указателя": (
        [("update-tools.py", "        if mezo_paths.is_pointer(db) and not knows_pointer(src_dir):\n", "        if False:\n")], update_and_back,
        {"версия, не знающая указателя: отказ с готовой командой, контур не тронут",
         "обновление и возврат к версии, знающей указатель, идут при включённом отказе",
         "отказ снят — прежняя версия ставится, база на прежнем месте"}),
    "служба на указателе не пробуется": (
        [("read-guard.py", "    trouble = service_trouble(db)\n", "    trouble = None\n")], refusals,
        {"включение отказано: службы нет", "включение отказано: служба указателя не знает"}),
    "рабочие программы не проверяются": (
        [("read-guard.py", "f\"{path.as_posix()} (строки {', '.join(map(str, lines))})\")\n",
          "path.name)\n    others, working = others + working, []\n")], refusals,
        {"включение отказано: рабочая программа открывает базу сама"}),
    "занятую базу копируют": (
        [("read-guard.py", '        conn.execute("BEGIN EXCLUSIVE")\n        conn.execute("COMMIT")\n', ""),
         ("read-guard.py", "PRAGMA locking_mode = EXCLUSIVE", "PRAGMA locking_mode = NORMAL"),
         ("read-guard.py", "        os.replace(source, target)\n", "        shutil.copyfile(source, target)\n")], refusals,
        {"включение отказано: базу держит другая программа"}),
    "оборванный переезд не узнан командой": ([("read-guard.py", '            return "half", (f"', '            return "absent", (f"')], interrupted,
                                             {"обрыв включения: повтор доводит до конца, данные целы",
                                              "обрыв снятия: повтор доводит до конца, данные целы"}),
    "оборванный переезд не назван командам": (
        [("mezo_paths.py", "        _refuse_half_moved(path)\n", "        pass\n")], interrupted,
        {"обрыв включения: повтор доводит до конца, данные целы"}),
    "снятие оставляет каталог": ([("read-guard.py", "        moved.parent.rmdir()\n", "        pass\n")], removed,
                                 {"снятие: файл тот же, хвостов нет, повтор — «уже снят»", "служба не найдена — отказ всё равно снимается"}),
    "вторая база не замечена": ([("read-guard.py", "            if here:\n", "            if False:\n")], two_bases,
                                {"на прежнем месте и на новом лежат две базы: отказ, обе целы"}),
    "число указателя у клиентов другое": ([("mezo_paths.py", "READ_GUARD_ID = 0x4D5A5244", "READ_GUARD_ID = 0x4D5A5245")], whole_tree,
                                          {"служба и клиенты узнают указатель по одному числу и одному месту"}),
    "программа не названа": ([("db_opens.py", '    "scratch-folders": ', '    "scratch-gone": ')], whole_tree,
                             {"каждая программа, открывающая файл сама, берёт путь у real_db или названа"}),
    "черновик назван именем файла": ([("db_opens.py", "SCHEMA_STEP = re.compile(", '_ = "feed.py"\nSCHEMA_STEP = re.compile(')], whole_tree,
                                     {"старых черновиков установщик контуру не кладёт"}),
}


def main() -> int:
    for edits, _, _ in BREAKS.values():
        for name, was, now in edits:
            edited(PACK / "scripts" / name, was, now)
    home = mezo_stand.new("bite-read-guard-")
    built = build(home)

    def results(number, section, edits=()) -> dict:
        world = World(home / f"w{number:02}", *built, edits)
        section(world)
        return world.got

    jobs = [(section, ()) for section in SECTIONS]
    if "--break" in sys.argv[1:]:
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
                f"поймана, случаев {len(fallen)}" if set(fallen) == expected else f"ждали провала {sorted(expected)}, провалились {fallen}"), flush=True)
    print(f"ИТОГ: прошло {total - failed} из {total}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
