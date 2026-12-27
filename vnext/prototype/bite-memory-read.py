#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: память ролей читает служба — команды памяти файл базы сами не открывают, а без службы отказывают словами.

ПОВОД (карточка 806, пункт ①). read-phoenix.py, save-phoenix.py, memory-archive.py и memory-records.py открывали файл базы
сами; теперь строки им отдаёт служба (mezo_read.py), а отметку «подсказка показана роли» пишет она же (mezo_hints.py).

ЧЕМ СУДИТСЯ. Счётчик открытий: sitecustomize.py в PYTHONPATH ставит в каждый процесс Python обработчик событий аудита и пишет
в файл, КАКОЙ модуль позвал sqlite3.connect. Любой свой вызов — провал, чей бы модуль его ни сделал.

ЧТО СУДИТСЯ — на стенде, живая база только читается:
  ① каждая команда отвечает по делу, а базу не открывает ни она, ни модули памяти — и на показ, и в холостом прогоне, и при записи
  ② счётчик не слеп: программа, открывшая базу сама, в нём видна
  ③ службы нет: код 69 и причина у каждой команды, ответа «ничего не нашлось» нет
  ④ файла базы нет: прежние слова «БД не найдена» и код 1
  ⑤ подсказка read-phoenix.py: первый показ целиком, второй — строкой; отметка в базе
  ⑥ подсказка у программы, которая ещё держит sqlite3: путь базы называет само соединение, отметку пишет служба
  ⑦ у вызывающего незавершённая запись: подсказка целиком и сразу — служба не ждёт того, кто ждёт её
  ⑧ у вызывающего копия базы в памяти (холостой прогон): отметки в живом файле нет, даже если путь назван
  ⑨ службы нет: подсказка целиком, отметки нет, вызывающий работает дальше, в потоке ошибок ни знака
  ⑩ регистр: fold службы сворачивает латиницу и кириллицу как str.casefold(); отбор записей находит «ёЛкУ», а «е» и «ё» различает
  ⑪ программы памяти не носят текста SQL к её таблицам: он в службе (ReadQueries.Memory.cs); где остался — перечень LEFT с причинами,
    и место, которого уже нет, — тоже провал
  ⑫ каждый вызов именованного запроса в рабочих программах служба исполняет: имя и набор значений из исходника программы;
    имя, которое есть в ReadQueries*.cs и которого никто не зовёт, — провал

ЗОВУТ ТАК:
    python bite-memory-read.py             случаи
    python bite-memory-read.py --break     и нарочные поломки: замены в копиях программ и одна в копии службы (она собирается)
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import re
import shutil
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402
import mezo_wall     # noqa: E402

NO_SERVICE = 69
ROLE, SECTION = "PROBE", "state"
FIRST = "## Сейчас\nвешаю гирлянду на ЁЛКУ\n\n## Дальше\nследующий шаг — сверка\n"
SECOND = FIRST + "\n## Замер\nчислом: 7 из 7\n"
THIRD = SECOND + "\n## Итог\nсверка сошлась\n"
SEAT = ("--role", ROLE, "--section", SECTION)

# Команда · ключи · что обязано быть в её ответе. Пишущие стоят последними: до них разбирается база, посаженная seed()
CALLS = (
    ("read-phoenix.py", ("--role", ROLE), "вешаю гирлянду на ЁЛКУ"),
    ("read-phoenix.py", ("--list",), f"{ROLE}  секций 1/"),
    ("save-phoenix.py", (*SEAT, "--read"), "вешаю гирлянду на ЁЛКУ"),
    ("save-phoenix.py", (*SEAT, "--history"), f"ВЕРСИИ {ROLE}/{SECTION}"),
    ("save-phoenix.py", (*SEAT, "--body", THIRD, "--dry-run"), "✔ сличение после записи"),
    ("memory-archive.py", ("--role", ROLE, "--find", "мишура"), "найдено кусков 1"),
    ("memory-archive.py", SEAT, "  Дальше"),
    ("memory-records.py", ("--role", ROLE), f"ПАМЯТЬ {ROLE} ЗАПИСЯМИ: 3 записей"),
    ("memory-records.py", ("--role", ROLE, "--отобрать", "сверка"), "записей 1"),
    ("save-phoenix.py", (*SEAT, "--body", THIRD), "✔ сличение после записи"),
    ("save-phoenix.py", (*SEAT, "--restore", "1"), "✔ сличение после записи"),
)
TOOLS = tuple(dict.fromkeys(tool for tool, _args, _words in CALLS))

# Программы и модули, которые читают память ролей через службу
MEMORY_PROGRAMS = ("read-phoenix.py", "save-phoenix.py", "find-phoenix.py", "mezo_memory.py", "machine_layer.py", "read_mark.py",
                   "memory-archive.py", "memory-records.py", "memory-exam.py")
BY_TEXT = "читает через службу текстом SQL: память для неё — одна из многих таблиц, на имена она переводится своим выпуском"
# Где текст SQL к таблицам памяти остался: (программа, функция) → почему
LEFT = {
    ("read_mark.py", "latest_mark"): "зовёт её first_touch: он пишет и идёт своим соединением sqlite3",
    ("dashboard.py", "collect"): BY_TEXT,
    ("stats.py", "collect"): BY_TEXT,
    ("role-prompts.py", "counts"): BY_TEXT,
    ("phoenix_lag.py", "_look"): BY_TEXT,
    ("phoenix_lag.py", "seen_at"): BY_TEXT,
    ("phoenix_lag.py", "memory_lag"): BY_TEXT,
    ("phoenix_lag.py", "_roles"): BY_TEXT,
}
# Обращение к таблице памяти в тексте SQL; «{}» — имя таблицы, подставленное в строку: у программ памяти оно тоже провал
MEMORY_SQL = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+phoenix|\btable_info\(phoenix|\bname\s*=\s*'phoenix")
GLUED_SQL = re.compile(MEMORY_SQL.pattern + r"|\b(?:FROM|JOIN|INTO|UPDATE)\s+\{\}")

COUNTER = '''# -*- coding: utf-8 -*-
import os
import sys


def note(event, args):
    if event == "sqlite3.connect":
        caller = os.path.basename(sys._getframe(1).f_code.co_filename)
        with open(os.environ["PROBE_OPENINGS"], "a", encoding="utf-8") as log:
            log.write(caller + "\\n")


sys.addaudithook(note)
'''

# Программа рядом с копией mezo_hints.py: зовёт подсказку дважды и печатает последней строкой, что вышло
PROBE = '''# -*- coding: utf-8 -*-
import json
import sqlite3
import sys
import time

import mezo_hints
import mezo_read

db, part = sys.argv[1], sys.argv[2]
result = {}
if part == "opens":
    sqlite3.connect(db).close()
elif part == "fold":
    letters = "".join(map(chr, range(0x20, 0x530)))
    folded = mezo_read.connect(db, __file__).execute("SELECT fold(?)", (letters,)).fetchone()[0]
    result["same"] = folded == letters.casefold()
elif part == "named":
    result["refused"] = []
    with open(sys.argv[3], encoding="utf-8") as calls:
        for name, values in json.load(calls):
            try:
                mezo_read.connect(db, __file__, quiet=True).named(name, **values).fetchall()
            except (sqlite3.Error, SystemExit) as e:
                result["refused"].append([name, sorted(values), type(e).__name__, str(e)])
else:
    path = None
    if part == "none":
        conn, path = None, db
    else:
        conn = sqlite3.connect("file:" + db.replace(chr(92), "/") + "?mode=" + ("rw" if part == "unfinished" else "ro"), uri=True)
    if part == "unfinished":
        conn.execute("INSERT INTO hint_seen (role, hint_key, content_hash, shown_at) VALUES ('PROBE', 'чужой ключ', 'x', 'x')")
    elif part == "memory":
        source, path = conn, db
        conn = sqlite3.connect(":memory:")
        source.backup(conn)
    began = time.monotonic()
    result["full"] = [mezo_hints.подсказка(conn, "PROBE", "проба " + part, "ТЕКСТ ПОДСКАЗКИ", db_path=path) for _ in range(2)]
    result["seconds"] = round(time.monotonic() - began, 1)
print(json.dumps(result))
'''


def seed(root: Path) -> Path:
    """Контур стенда: пустая база по схеме живой, роль, две версии раздела (пишет служба) и кусок архива. → путь базы."""
    db = root / "seed" / ".mezosync" / "mezosync.db"
    db.parent.mkdir(parents=True)
    mezo_stand.empty_db(mezo_paths.live_db(), db)
    mezo_stand.seed_roles(db, [ROLE])
    for body in (FIRST, SECOND):
        done = subprocess.run([sys.executable, "-X", "utf8", str(mezo_target.script("save-phoenix.py")), "--db", str(db), *SEAT,
                               "--body", body], env=mezo_stand.stand_env(db.parents[1], MEZO_ROLE=ROLE), capture_output=True,
                              text=True, encoding="utf-8", errors="replace")
        if done.returncode:
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: память стенда не посажена — код {done.returncode}: "
                              f"{(done.stderr or done.stdout).strip()[-500:]}")
    con = sqlite3.connect(db)
    con.execute("INSERT INTO phoenix_archive (role, section, topic, body, body_chars, moved_at, moved_by) "
                "VALUES (?, ?, 'Прошлое', 'снята мишура', 12, '2026-01-01T00:00:00', ?)", (ROLE, SECTION, ROLE))
    con.commit()
    try:                                                   # проба посева случая ⑫: схема — базы контура, шаги в ней сведены не все
        con.execute("BEGIN")                               # без него CREATE TABLE посева остался бы в стенде и после отката
        fill(con)
    except sqlite3.OperationalError as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: в схеме базы контура нет того, что сеет случай ⑫, — {e}\n"
                          "   👉 сведи шаги схемы этого контура или позови приёмку на другом (MEZO_CONTAINER)")
    con.rollback()
    con.close()
    return db


def fill(con: sqlite3.Connection):
    """Посев памяти, ленты, карточек, свода и ролей из bite-read-session.py; его модуль — в ответ."""
    session = read_session_bite()
    session.seed_memory(con)
    session.seed_feed(con)
    session.seed_rules(con)
    return session


def programs(edits: dict[str, str]) -> dict[str, str]:
    """Рабочие программы и модули: имя → исходник, с правками поломки."""
    scripts = mezo_target.script("read-phoenix.py").parent
    folders = (HERE, scripts, scripts / "hooks")
    found = {path.name: path for folder in folders for path in folder.glob("*.py") if not path.name.startswith("bite-")}
    return {name: edits.get(name) or path.read_text(encoding="utf-8") for name, path in found.items()}


def sql_places(source: str, pattern: re.Pattern) -> Counter[str]:
    """Функции, в строках которых есть обращение к таблице памяти, и сколько таких строк; описания функций и модулей не в счёт."""
    found = Counter()

    def walk(node, function: str) -> None:
        if isinstance(node, ast.FunctionDef):
            function = node.name
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            return
        if isinstance(node, ast.JoinedStr):
            text = "".join(part.value if isinstance(part, ast.Constant) else "{}" for part in node.values)
        else:
            text = node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""
        if pattern.search(text):
            found[function] += 1
        for child in () if isinstance(node, ast.JoinedStr) else ast.iter_child_nodes(node):
            walk(child, function)

    walk(ast.parse(source), "")
    return found


def named_calls(sources: dict[str, str]) -> tuple[dict, list[str]]:
    """Вызовы именованных запросов: (имя, ключи значений) → программы; и вызовы, которые по исходнику не прочесть."""
    calls, unread = {}, []
    for program, source in sources.items():
        if ".named(" not in source:
            continue
        for node in ast.walk(ast.parse(source)):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "named"):
                continue
            keys = [k.arg for k in node.keywords]
            if len(node.args) != 1 or not isinstance(node.args[0], ast.Constant) or None in keys:
                unread.append(f"{program}, строка {node.lineno}: имя запроса и ключи значений пишут в вызове прямо")
            else:
                calls.setdefault((node.args[0].value, tuple(sorted(keys))), set()).add(program)
    return calls, unread


def read_session_bite():
    """Приёмка bite-read-session.py: у неё образцы значений и память роли, где каждому запросу есть что отдать."""
    spec = importlib.util.spec_from_file_location("bite_read_session", HERE / "bite-read-session.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Bench:
    """Копии программ, их база и счётчик открытий; один на прогон — обычный или с поломкой."""

    def __init__(self, root: Path, seeded: Path, edits: dict[str, str], *, service: bool = True, exe: Path | None = None):
        self.tools = root / "tools"
        for tool in TOOLS:
            mezo_stand.copy_tool(HERE / tool if tool.startswith("memory-") else mezo_target.script(tool), self.tools)
        for name, text in edits.items():
            (self.tools / name).write_text(text, encoding="utf-8", newline="\n")
        (self.tools / "probe.py").write_text(PROBE, encoding="utf-8", newline="\n")
        if not service:
            (self.tools / "wall-origin.txt").write_text(f"{(root / 'нет' / 'gordi-wall').as_posix()}\n{self.tools.as_posix()}\n",
                                                        encoding="utf-8", newline="\n")
        if exe is not None:
            mezo_stand.point_client_to(self.tools, exe)
        self.container = root / "contour"
        self.db = self.container / ".mezosync" / "mezosync.db"
        self.db.parent.mkdir(parents=True)
        shutil.copyfile(seeded, self.db)
        (root / "counter").mkdir()
        (root / "counter" / "sitecustomize.py").write_text(COUNTER, encoding="utf-8", newline="\n")
        self.log = root / "openings.txt"
        self.env = mezo_stand.stand_env(self.container, MEZO_ROLE=ROLE, PYTHONPATH=str(root / "counter"),
                                        PROBE_OPENINGS=str(self.log))

    def run(self, tool: str, *args) -> subprocess.CompletedProcess:
        self.log.write_text("", encoding="utf-8")
        return subprocess.run([sys.executable, "-X", "utf8", str(self.tools / tool), *map(str, args)], env=self.env,
                              cwd=self.container, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)

    def opened(self) -> set[str]:
        """Модули, которые в последнем запуске открыли базу сами."""
        return set(self.log.read_text(encoding="utf-8").split())

    def probe(self, part: str, *more) -> tuple[subprocess.CompletedProcess, dict]:
        done = self.run("probe.py", self.db, part, *more)
        try:
            return done, json.loads(done.stdout.splitlines()[-1])
        except (IndexError, ValueError):
            return done, {}

    def marks(self, key: str) -> int:
        con = sqlite3.connect(self.db)
        try:
            return con.execute("SELECT COUNT(*) FROM hint_seen WHERE role = ? AND hint_key = ?", (ROLE, key)).fetchone()[0]
        finally:
            con.close()


def told(done: subprocess.CompletedProcess) -> str:
    return f"код {done.returncode} · вывод: {done.stdout.strip()[-300:]} · ошибки: {done.stderr.strip()[-500:]}"


def judge(root: Path, seeded: Path, edits: dict[str, str] | None = None, only: str | None = None, show: bool = True,
          exe: Path | None = None) -> list[str]:
    """Прогнать случаи; вернуть номера не прошедших."""
    failed: list[str] = []

    def case(number: str, name: str, ok: bool, detail: str = "") -> None:
        if not ok:
            failed.append(number)
        if show or not ok:
            print(f"{'✅' if ok else '🔴'} {number} {name}" + (f"\n     {detail}" if detail and not ok else ""))

    def wanted(*numbers: str) -> bool:
        return only is None or only in numbers

    bench = Bench(root / "with", seeded, edits or {}, exe=exe)
    lost = Bench(root / "without", seeded, edits or {}, service=False) if wanted("③", "⑨") else None

    if wanted("⑤"):
        key = "read-phoenix-canon"
        shows = [bench.run("read-phoenix.py", "--db", bench.db, "--role", ROLE) for _ in range(2)]
        whole = ["📌 КАНОН" in done.stdout for done in shows]
        case("⑤", "read-phoenix.py: подсказка целиком один раз, дальше строкой", whole == [True, False]
             and f"подсказка «{key}» показана" in shows[1].stdout and bench.marks(key) == 1,
             f"целиком: {whole}, отметок {bench.marks(key)} · {told(shows[1])}")
    if wanted("①"):
        for tool, args, words in CALLS:
            done = bench.run(tool, "--db", bench.db, *args)
            own = bench.opened()
            shown = " ".join(a.splitlines()[0] for a in args)
            case("①", f"{tool} {shown}: ответ есть, базу открывает служба", done.returncode == 0 and words in done.stdout and not own,
                 f"базу открыли сами: {', '.join(sorted(own)) or 'никто'} · {told(done)}")
    if wanted("②"):
        done, _ = bench.probe("opens")
        case("②", "счётчик видит программу, открывшую базу сама", bench.opened() == {"probe.py"}, f"{bench.opened()} · {told(done)}")
    if wanted("③"):
        for tool, args, _words in CALLS:
            done = lost.run(tool, "--db", lost.db, *args)
            case("③", f"{tool} {' '.join(a.splitlines()[0] for a in args)}: службы нет — код 69 и причина",
                 done.returncode == NO_SERVICE and "служба не найдена" in done.stderr and not done.stdout.strip(), told(done))
    if wanted("④"):
        for tool in TOOLS:
            done = bench.run(tool, "--db", bench.db.parent / "нет.db", *SEAT, *(("--read",) if tool == "save-phoenix.py" else ()))
            case("④", f"{tool}: файла базы нет — «БД не найдена»", done.returncode == 1 and "БД не найдена" in done.stderr
                 and "Traceback" not in done.stderr, told(done))

    def hint(number: str, name: str, place: Bench, part: str, full: list[bool], marks: int, more=lambda done, got: True) -> None:
        done, got = place.probe(part)
        ok = (done.returncode == 0 and got.get("full") == full and place.marks("проба " + part) == marks
              and done.stdout.count("ТЕКСТ ПОДСКАЗКИ") == full.count(True) and more(done, got))
        case(number, name, ok, f"{got}, отметок {place.marks('проба ' + part)} · {told(done)}")

    if wanted("⑥"):
        hint("⑥", "соединение sqlite3 без db_path: второй показ — строкой, отметку записала служба", bench, "path", [True, False], 1,
             lambda done, got: "mezo_hints.py" not in bench.opened())
    if wanted("⑦"):
        hint("⑦", "незавершённая запись вызывающего: подсказка сразу, отметки нет", bench, "unfinished", [True, True], 0,
             lambda done, got: got["seconds"] < 4)
    if wanted("⑧"):
        hint("⑧", "копия базы в памяти: отметки в живом файле нет", bench, "memory", [True, True], 0)
    if wanted("⑨"):
        for part, name in (("path", "у вызывающего соединение"), ("none", "у вызывающего только путь")):
            hint("⑨", f"службы нет, {name}: подсказка целиком, вызывающий не падает", lost, part, [True, True], 0,
                 lambda done, got: not done.stderr.strip())
    if wanted("⑩"):
        done, got = bench.probe("fold")
        case("⑩", "fold службы сворачивает латиницу и кириллицу как str.casefold()", got.get("same") is True, told(done))
        for word, count in (("ёЛкУ", 1), ("елку", 0)):
            done = bench.run("memory-records.py", "--db", bench.db, "--role", ROLE, "--отобрать", word)
            case("⑩", f"отбор по «{word}» — записей {count}", f"→ записей {count}\n" in done.stdout, told(done))

    service = mezo_wall.tree_service_dir(HERE)
    if wanted("⑪"):
        sources = programs(edits or {})
        judged = dict.fromkeys((*MEMORY_PROGRAMS, *(program for program, _function in LEFT)))
        missing = [name for name in judged if name not in sources and service]       # в контуре может стоять не всё
        found = {(name, function) for name in judged if name in sources
                 for function in sql_places(sources[name], GLUED_SQL if name in MEMORY_PROGRAMS else MEMORY_SQL)}
        extra = [place for place in LEFT if place not in found and place[0] in sources]
        case("⑪", f"программ памяти без текста SQL к её таблицам: {len(MEMORY_PROGRAMS)}, оставшиеся места названы: {len(LEFT)}",
             not (missing or extra or found - LEFT.keys()),
             f"текст SQL не в службе: {sorted(found - LEFT.keys())} · в LEFT названо лишнее: {extra} · программы нет: {missing}")
    if wanted("⑫"):
        calls, unread = named_calls(programs(edits or {}))
        con = sqlite3.connect(bench.db)
        session = fill(con)
        con.commit()
        con.close()
        listed = root / "calls.json"
        listed.write_text(json.dumps([(name, {key: session.SAMPLES.get(key) for key in keys}) for name, keys in calls]),
                          encoding="utf-8", newline="\n")
        done, got = bench.probe("named", listed)
        refused = [f"{name} ({', '.join(keys)}): {kind} {said} — {', '.join(sorted(calls[name, tuple(keys)]))}"
                   for name, keys, kind, said in got.get("refused", [])]
        case("⑫", f"вызовов именованных запросов в программах {len(calls)}: служба знает каждое имя и его значения",
             bool(calls) and got.get("refused") == [] and not unread, " · ".join(refused + unread) or told(done))
        if service:
            names = [name for part in (service / "GordiWall").glob("ReadQueries*.cs")
                     for name in re.findall(r'^ +\["([^"]+)"\] = ', part.read_text(encoding="utf-8"), re.M)]
            idle = sorted(set(names) - {name for name, _keys in calls})
            case("⑫", f"каждый запрос службы кто-нибудь зовёт: {len(names)}", bool(names) and not idle, f"не зовёт никто: {idle}")
        else:
            print("⚪ ⑫ НЕ ПРОВЕРЕНО: исходников службы рядом нет — не видно, все ли её именованные запросы кто-нибудь зовёт")
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · файл · образец · замена · какой случай обязан не пройти ══
BREAKS = (
    ("read-phoenix.py открывает файл сам", "read-phoenix.py", "conn = mezo_read.connect(args.db, __file__)",
     "conn = sqlite3.connect(args.db)", "①"),
    ("общее чтение памяти открывает файл само", "mezo_memory.py", "return mezo_read.connect(db, __file__)",
     "return sqlite3.connect(db)", "①"),
    ("холостой прогон снимает копию базы", "save-phoenix.py", "conn = mezo_memory.open_to_read(args.db)\n",
     "conn = dryrun.connect(args.db, True) if args.dry_run else mezo_memory.open_to_read(args.db)\n", "①"),
    ("отказ службы выдан за отсутствие базы", "mezo_memory.py", "except sqlite3.OperationalError as e:",
     "except (sqlite3.OperationalError, mezo_read.NoService) as e:", "③"),
    ("отсутствие базы не названо", "mezo_memory.py", "except sqlite3.OperationalError as e:", "except ZeroDivisionError as e:", "④"),
    ("показ при чтении через службу не отмечен", "mezo_hints.py", 'conn.mark("hint", role=role, key=key, hash=text_hash)', "pass", "⑤"),
    ("путь базы у соединения не спрошен", "mezo_hints.py", "mezo_read.connect(db_path or file, ", "mezo_read.connect(db_path, ", "⑥"),
    ("незавершённую запись не замечают", "mezo_hints.py", "    if conn.in_transaction:\n", "    if False:\n", "⑦"),
    ("копию в памяти принимают за базу", "mezo_hints.py", "    if not file: ", "    if False: ", "⑧"),
    ("отказ службы роняет вызывающего", "mezo_hints.py", "        except (Exception, mezo_read.NoService):  # noqa: BLE001 — в следующий",
     "        except Exception:  # noqa: BLE001 — в следующий", "⑨"),
    ("программа памяти носит свой текст SQL", "save-phoenix.py", 'row = conn.named("memory-section", role=role, section=other)',
     'row = conn.execute("SELECT body FROM phoenix WHERE role=? AND section=?", (role, other))', "⑪"),
    ("имя таблицы подставлено в текст SQL", "mezo_memory.py", 'conn.named("memory-last-version", role=role, section=section)',
     'conn.execute(f"SELECT max(id) FROM {TABLE} WHERE role=? AND section=?", (role, section))', "⑪"),
    ("в перечне оставшихся мест названо лишнее", "read_mark.py", "SELECT id, read_mark, at, how FROM phoenix_read_marks", "SELECT 1", "⑪"),
    ("опечатка в имени запроса", "read-phoenix.py", 'conn.named("memory-archive-origins", ', 'conn.named("memory-archive-origin", ', "⑫"),
    ("значение запросу не передано", "mezo_memory.py", '"memory-last-version", role=role, section=section)', '"memory-last-version", role=role)', "⑫"),
    ("именованный запрос никто не зовёт", "read_mark.py", 'conn.named("memory-read-mark", role=role).fetchone()', "latest_mark(conn, role)", "⑫"),
)
# То же в копии исходников службы: она собирается, без .NET SDK поломка не проверена
SERVICE_BREAKS = (
    ("регистр сворачивает lower() базы", "ReadQueries.Memory.cs", "fold(subject) LIKE fold(:word) OR fold(body) LIKE fold(:word)",
     "lower(subject) LIKE lower(:word) OR lower(body) LIKE lower(:word)", "⑩"),
)


def source_text(name: str) -> str:
    path = HERE / name if name.startswith("memory-") else mezo_target.script(name)
    return path.read_text(encoding="utf-8")


def breaks(root: Path, seeded: Path) -> int:
    survived, unchecked = [], []
    for number, (name, file, old, new, expected) in enumerate(BREAKS, 1):
        print(f"═══ {file}: {name} ═══")
        text = source_text(file)
        if text.count(old) != 1:
            print(f"🔴 НЕ ПОСТАВЛЕНА: образец найден {text.count(old)} раз")
            survived.append(name)
            continue
        failed = judge(root / f"b{number}", seeded, {file: text.replace(old, new)}, only=expected, show=False)
        if expected not in failed:
            survived.append(name)
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: ждали отказ случая {expected}")
    for number, (name, file, old, new, expected) in enumerate(SERVICE_BREAKS, 1):
        print(f"═══ в копии службы, {file}: {name} ═══")
        try:
            exe = mezo_stand.build_broken_service(HERE / "mezo_memory.py", [(file, old, new)], root / f"s{number}")
        except mezo_stand.BrokenServiceRefused as e:
            print(f"⚪ НЕ ПРОВЕРЕНО: {e}")
            unchecked.append(name)
            continue
        failed = judge(root / f"s{number}" / "stand", seeded, only=expected, show=False, exe=exe)
        if expected not in failed:
            survived.append(name)
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: ждали отказ случая {expected}")
    total = len(BREAKS) + len(SERVICE_BREAKS)
    print("-" * 76)
    print(f"{'🔴' if survived else '⚪' if unchecked else '✅'} нарочных поломок поймано {total - len(survived) - len(unchecked)} из {total}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else "")
          + (f"; не проверены: {' · '.join(unchecked)}" if unchecked else ""))
    if unchecked and not survived:
        mezo_stand.accepted_with_skips()
    return 1 if survived else 2 if unchecked else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="приёмка чтения памяти ролей через службу")
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки")
    args = parser.parse_args()
    print(f"⚖️ испытуется: {mezo_target.label()}")
    root = mezo_stand.new("memory-read-")
    seeded = seed(root)
    failed = judge(root / "main", seeded)
    print("-" * 76)
    if failed:
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(failed))}")
        return 1
    print("✅ ПРИНЯТО: память читает служба, а без неё команды отказывают словами")
    return breaks(root / "breaks", seeded) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
