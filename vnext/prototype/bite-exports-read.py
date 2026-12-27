#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: выгрузки и замеры берут строки у службы — файл базы сами не открывают, а отказ службы прежнюю выгрузку не портит.

ПОВОД (карточка 806, пункт ①). Программы выгрузок (dashboard.py, export-*.py, rules-to-skills.py) и замеров (measure-*.py)
открывали файл базы сами; теперь строки им отдаёт служба (mezo_read.py). Выгрузка обязана остаться прежней байт в байт, а
отказ службы — не стать ни пустым файлом, ни «ноль находок».

ЧЕМ СУДИТСЯ. Счётчик открытий: sitecustomize.py в PYTHONPATH ставит в каждый процесс Python обработчик событий аудита и пишет
в файл, КАКОЙ модуль позвал sqlite3.connect. Поимённый перечень NEIGHBOURS — программы и общие модули, которые ещё открывают
базу сами: перевели такой — случай ② велит убрать его отсюда. Прямое чтение для сличения — та же программа, у которой одна
строка import заменена: вместо службы строки отдаёт sqlite3. Тексты именованных запросов для него — из исходников службы; нет
их рядом (установленный контур) — программу, которая зовёт запросы по именам, случай ④ не судит и говорит об этом.

ЧТО СУДИТСЯ — на стенде, живая база не нужна:
  ① каждая программа отвечает по делу и пишет свои файлы, а базу сама не открывает
  ② счётчик не слеп: программа, открывшая базу сама, в нём видна; модуль из перечня NEIGHBOURS открывает базу на деле
  ③ службы нет: код 69 и причина у каждой программы, ответа нет, прежние файлы выгрузки целы
  ④ ответ и каждый файл выгрузки — байт в байт те же, что при чтении через sqlite3 (часы прогона не в счёт)
  ⑤ служба умерла посреди работы — на каждом вопросе по очереди: код 69, каждый файл — либо прежний, либо новый целиком.
     Первые вопросы может задавать общий модуль (пути контура), а он без ответа обходится: тогда выгрузка вся и новая
  ⑥ файла базы нет: отказ (замер ритма говорит, что имена ролей взял образцом), пустая база на месте опечатки не
     появляется, прежние файлы целы
  ⑦ у правил нет столбца состояния (шаг схемы не сведён): сборка навыков отказывает и называет шаг, а не правило снятым; прежние
     файлы целы

ЗОВУТ ТАК:
    python bite-exports-read.py             случаи
    python bite-exports-read.py --break     и нарочные поломки: замены в копиях программ, сборка службы не нужна
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402
named_queries = importlib.import_module("bite-read-session").named_queries    # тексты именованных запросов службы

# В дереве пакета испытуются его же программы, а база строится из его схемы: контура рядом может не быть (задание Windows в CI).
# В контуре — установленные программы и схема его базы.
PACK = HERE.parents[1]
SCHEMAS = [] if os.environ.get("MEZO_SCRIPTS_ROOT") else sorted(
    (PACK / "schema").glob("mezosync_v*.sql"), key=lambda p: int(p.stem.rpartition("_v")[2]))
NO_SERVICE = 69
ROLE, OTHER = "PROBE", "SECOND"
PREVIOUS = "прежняя выгрузка\n"
MANY = 620                                    # записок у роли: больше порции службы (500 строк)
SINCE, UNTIL = "2026-09-01 00:00:00", "2026-09-30 00:00:00"

# Программа · ключи · что обязано быть в её ответе. {out} — свой каталог вызова, {box} — подложенные записи и наборы
CALLS = (
    ("dashboard.py", ("--db", "{db}", "--out", "{out}/dashboard.html"), "OK → "),
    ("export-channels.py", ("--db", "{db}", "--out-dir", "{out}", "--apply"), f"{ROLE}    {MANY} нот"),
    ("export-markdown.py", ("--db", "{db}", "--out", "{out}/dump.md", "--last", "600"), "✅ Экспорт"),
    ("export-markdown.py", ("--db", "{db}"), "записка 7: «кавычки»"),
    ("export-rules.py", ("--db", "{db}", "--out", "{out}/rules.md", "--apply"), "✅ Записано"),
    ("rules-to-skills.py", ("--db", "{db}", "--out", "{out}", "--write"), "probe-owner-reply"),
    ("measure-card-selfcontained.py", ("--db", "{db}", "--full"), "(2 шт.)"),
    ("measure-context-cost.py", ("--db", "{db}"), ROLE),
    ("measure-fact-origin.py", (), ROLE),
    ("measure-improve-baseline.py", ("--db", "{db}", "--out", "{out}/baseline.json"), "только на чтение"),
    ("measure-improve-pilot.py", ("--db", "{db}", "--since", SINCE, "--out", "{out}/pilot.json"), "только на чтение"),
    ("measure-memory-search.py", ("--db", "{db}", "--set", "{box}/set.json", "--actor", ROLE, "--out", "{out}/search.json"),
     "сохранено: "),
    ("measure-old-words.py", ("--db", "{db}", "--short"), "правило plain-words v7"),
    ("measure-owner-replies.py", ("--db", "{db}", "--since", SINCE[:16], "--until", UNTIL[:16], "--projects-root", "{box}/projects",
                                  "--claude-md", "{box}/CLAUDE.md", "--out", "{out}/replies.json"), "ЗАМЕР КАЧЕСТВА ОТВЕТОВ"),
    ("measure-rhythm.py", ("--db", "{db}", "--dir", "{box}/chats", "--at", "2026-09-01T03:20"), "ДЕРЖИТСЯ"),
    ("measure-rights-wider-than-given.py", (), f"{ROLE}·state"),
    ("measure-urgency-threshold.py", ("--db", "{db}"), "ПОРОГ:"),
)
TOOLS = tuple(dict.fromkeys(tool for tool, _args, _words in CALLS))
EXPORTS = ("dashboard.py", "export-channels.py", "export-markdown.py", "export-rules.py", "rules-to-skills.py")
# Рядом с программами по именам файлов, а не импортом: их зовут отдельными процессами или грузят по пути
BESIDE = ("find-phoenix.py", "read-phoenix.py", "find-owner-word.py", "check-dangling-refs.py")
NEIGHBOURS: set[str] = set()          # пуст с выпуска, где общие модули читают через службу
# Шаги схемы сверх файла схемы: столбец номера чата и таблицы улучшений нужны двум замерам. Повторный прогон шага ничего не меняет
STEPS = ("20260913-role-sessions-session-id", "20260924-role-sessions-transcript-id", "20261212-improve-events",
         "20261213-improve-measures", "20261213-improve-outcome", "20261213-improve-cost", "20261219-improve-cost-kind")
SKILLS = {"probe-owner-reply": {"описание": "Проба.", "когда": "Перед ответом.", "правила": ["owner-reply-format", "plain-words"]},
          "probe-acceptance": {"описание": "Проба.", "когда": "Перед проверкой.", "правила": ["acceptance-e2e"]}}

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

# Вместо службы строки отдаёт sqlite3: с этим сличается ответ и выгрузка
DIRECT = '''# -*- coding: utf-8 -*-
import json
import sqlite3
from pathlib import Path
from mezo_read import *


class Direct(sqlite3.Connection):
    def named(self, name, /, **values):
        return self.execute(json.loads((Path(__file__).parent / "named.json").read_text(encoding="utf-8"))[name], values)


def connect(db, script_file, *, timeout=5.0, quiet=False):
    return sqlite3.connect("file:" + str(db).replace(chr(92), "/") + "?mode=ro", uri=True, timeout=timeout, factory=Direct)
'''

# Служба умирает перед вопросом с номером PROBE_DIES_AT (0 — приветствие, 1 — открытие базы, дальше запросы и порции)
DYING = '''# -*- coding: utf-8 -*-
import os
import mezo_read
from mezo_read import *

left = [int(os.environ["PROBE_DIES_AT"])]
ask = mezo_read._Service.ask


def dying(service, question, *args, **kwargs):
    if left[0] == 0:
        service.process.kill()
        service.process.wait()
        open(os.environ["PROBE_DIED"], "w").close()
    left[0] -= 1
    return ask(service, question, *args, **kwargs)


mezo_read._Service.ask = dying
'''
READERS = {"direct": DIRECT, "dying": DYING}


def source_of(tool: str) -> Path:
    if tool.startswith("measure-") or tool in ("rules-to-skills.py", "find-owner-word.py", "check-dangling-refs.py"):
        return HERE / tool
    return PACK / "scripts" / tool if SCHEMAS else mezo_target.script(tool)


def seed(db: Path) -> None:
    """База стенда: схема пакета (или контура) и свои строки — столько, чтобы каждой программе было что считать."""
    if SCHEMAS:
        con = sqlite3.connect(db)
        con.executescript(SCHEMAS[-1].read_text(encoding="utf-8"))
        con.close()
    else:
        mezo_stand.empty_db(mezo_paths.live_db(), db)
    for step in STEPS:
        done = subprocess.run([sys.executable, "-X", "utf8", str(source_of("migrations") / f"{step}.py"), "--db", str(db)],
                              env=mezo_stand.stand_env(db.parent), capture_output=True, text=True, encoding="utf-8", errors="replace")
        if done.returncode:
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: шаг схемы {step} не лёг — код {done.returncode}: "
                              f"{(done.stderr or done.stdout).strip()[-500:]}")
    mezo_stand.seed_roles(db, [ROLE, OTHER])
    con = sqlite3.connect(db)
    start, hour_ago = dt.datetime(2026, 9, 1), dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('group_name', 'probe')")
    con.executemany("INSERT INTO messages (writer_role, timestamp, body_md, tags, priority) VALUES (?, ?, ?, ?, ?)",
                    [(ROLE, f"{start + dt.timedelta(minutes=i):%Y-%m-%d %H:%M:%S}",
                      f"записка {i % 40}: «кавычки», перевод\nстроки и знак 🙂", '["проба"]' if i % 3 else None,
                      "critical" if i % 50 == 0 else "normal") for i in range(MANY)]
                    + [(OTHER, f"2026-09-02 10:0{i}:00", f"ответ {i} на записку #{i + 1}", None, "normal") for i in range(3)]
                    + [(OTHER, f"{hour_ago:%Y-%m-%d %H:%M:%S}", "свежая записка", None, "normal")])
    con.executemany("INSERT INTO message_thread (message_id, reply_to) VALUES (?, ?)", [(MANY + 1, 1), (MANY + 2, 2)])
    con.executemany("INSERT INTO rules (rule_key, body, locked_by, version, status) VALUES (?, ?, ?, ?, ?)",
                    [("owner-reply-format", "Отчёт, разбор, итог.", "owner", 3, "active"),
                     ("plain-words", "Говори обычными словами.", "owner", 7, "active"),
                     ("acceptance-e2e", "Проверяй по делу.", "coord", 1, "active"),
                     ("вне-разделов", "Правило, которого нет в разделах.", "coord", 2, "active")])
    con.executemany("INSERT INTO invariants (code, description) VALUES (?, ?)", [("И-1", "Первый."), ("И-2", "Второй.")])
    con.executemany("INSERT INTO tracks (track_id, title, status) VALUES (?, ?, ?)",
                    [("T-1", "Первый трек", "active"), ("T-2", "Второй трек", "done")])
    con.executemany("INSERT INTO phoenix (role, section, body, saved_at) VALUES (?, ?, ?, '2026-09-01 12:00:00')",
                    [(ROLE, "state", "push разрешён, можно без отдельного слова\nпроверок 12 в файле\nвешаю гирлянду"),
                     (OTHER, "state", "карточек 7, замер 2026-09-01 10:00")])
    con.executemany("INSERT INTO phoenix_records (role, section, subject, body, body_chars, created_by) VALUES (?, ?, ?, ?, ?, ?)",
                    [(ROLE, "state", "урок", "вешаю гирлянду на ёлку", 22, ROLE), (OTHER, "state", "факт", "сверка", 6, OTHER)])
    con.executemany("INSERT INTO backlog (id, role, title, body_md, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [(1, ROLE, "карточка без признаков", "", "open", "2026-09-01 10:00:00", "2026-09-01 10:00:00"),
                     (2, OTHER, "замечание приёмки", "файл scripts/a.py, проверка: код 0", "done", "2026-09-02 10:00:00", "2026-09-03 10:00:00")])
    con.execute("INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, from_status, to_status) "
                "VALUES (2, '2026-09-03 10:00:00', ?, 'status_change', 'open', 'done')", (ROLE,))
    con.execute("INSERT INTO role_status (role, status, updated_at) VALUES (?, 'работаю', '2026-09-02 10:00:00')", (ROLE,))
    con.execute("INSERT INTO audit_log (timestamp, actor_role, action, target) VALUES ('2026-09-02 10:00:00', ?, 'revoke_rule', 'x')", (ROLE,))
    con.commit()
    con.close()


def chat(role: str) -> str:
    """Запись разговора: слово человека, ответ и пять пробуждений по часам."""
    rows = [{"type": "user", "timestamp": "2026-09-01T00:30:00.000Z", "origin": {"kind": "human"},
             "message": {"role": "user", "content": "что такое порция? опять не понимаю"}},
            {"type": "assistant", "timestamp": "2026-09-01T00:31:00.000Z", "message": {"role": "assistant", "content": [
                {"type": "text", "text": "Сделано: выгрузка. Не сделано: замер. Вариант один."},
                {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": f"python read-phoenix.py --role {role}"}}]}},
            {"type": "user", "timestamp": "2026-09-01T00:40:00.000Z", "origin": {"kind": "human"},
             "message": {"role": "user", "content": "спасибо"}}]
    for i in range(5):
        at = dt.datetime(2026, 9, 1, 1) + dt.timedelta(minutes=30 * i)
        rows.append({"type": "user", "promptSource": "sdk", "isMeta": True, "timestamp": f"{at:%Y-%m-%dT%H:%M:%S}.000Z",
                     "message": {"role": "user", "content": "пробуждение по часам"}})
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


class Bench:
    """Контур стенда: копии программ, своя копия базы, подложенные записи. reader — кто отдаёт строки вместо службы."""

    def __init__(self, root: Path, seeded: Path, edits: dict[str, str], reader: str | None = None, *, service: bool = True):
        self.root = root
        self.container = root / "contour"
        self.tools = self.container / ".mezosync" / "scripts"
        for tool in (*TOOLS, *BESIDE):
            mezo_stand.copy_tool(source_of(tool), self.tools)
        for name, text in edits.items():
            (self.tools / name).write_text(text, encoding="utf-8", newline="\n")
        if reader:
            (self.tools / f"{reader}_read.py").write_text(READERS[reader], encoding="utf-8", newline="\n")
            for tool in TOOLS:
                text, count = re.subn(r"(?m)^import mezo_read\b", f"import {reader}_read as mezo_read",
                                      (self.tools / tool).read_text(encoding="utf-8"))
                if count != 1:
                    mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {tool} строк «import mezo_read» {count}, а нужна одна")
                (self.tools / tool).write_text(text, encoding="utf-8", newline="\n")
        if not service:
            (self.tools / "wall-origin.txt").write_text(f"{(root / 'нет' / 'gordi-wall').as_posix()}\n{self.tools.as_posix()}\n",
                                                        encoding="utf-8", newline="\n")
        (self.tools / "probe.py").write_text("import sqlite3, sys\nsqlite3.connect(sys.argv[1]).close()\n", encoding="utf-8")
        self.db = self.container / ".mezosync" / "mezosync.db"
        shutil.copyfile(seeded, self.db)
        (self.db.parent / "skill-packages.json").write_text(json.dumps(SKILLS, ensure_ascii=False), encoding="utf-8")
        self.box = root / "box"
        project = self.box / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.container))
        for folder in (project, self.box / "chats", root / "counter"):
            folder.mkdir(parents=True)
        for place in (project, self.box / "chats"):
            (place / "chat1.jsonl").write_text(chat(ROLE), encoding="utf-8", newline="\n")
        (self.box / "CLAUDE.md").write_text("правила\n", encoding="utf-8")
        (self.box / "set.json").write_text(json.dumps([{"n": 1, "query": "гирлянду", "role": ROLE, "section": "state",
                                                        "expect_word": "гирлянду", "note": "проба"}], ensure_ascii=False), encoding="utf-8")
        (root / "counter" / "sitecustomize.py").write_text(COUNTER, encoding="utf-8", newline="\n")
        self.log = root / "openings.txt"
        self.calls = 0
        self.env = mezo_stand.stand_env(self.container, MEZO_ROLE=ROLE, PYTHONPATH=str(root / "counter"),
                                        PROBE_OPENINGS=str(self.log))
        for name in ("MEZO_SCRIPTS_ROOT", "MEZO_LIVE_DB"):
            self.env.pop(name, None)

    def python(self, tool: str, *args, **env) -> subprocess.CompletedProcess:
        self.log.write_text("", encoding="utf-8")
        return subprocess.run([sys.executable, "-X", "utf8", str(self.tools / tool), *map(str, args)], env={**self.env, **env},
                              cwd=self.container, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)

    def opened(self) -> set[str]:
        """Модули, которые в последнем запуске открыли базу сами."""
        return set(self.log.read_text(encoding="utf-8").split())

    def call(self, tool: str, args: tuple, before=(), db: Path | None = None, **env) -> tuple[subprocess.CompletedProcess, dict[str, str]]:
        """Вызов из перечня CALLS в свежем каталоге выгрузки. before — какие файлы там уже лежат. → исход и файлы после него."""
        self.calls += 1
        out = self.root / "out" / f"{self.calls}" / "files"
        out.mkdir(parents=True)
        for name in before:
            (out / name).parent.mkdir(parents=True, exist_ok=True)
            (out / name).write_text(PREVIOUS, encoding="utf-8", newline="")
        done = self.python(tool, *(a.format(db=db or self.db, out=out, box=self.box) for a in args), **env)
        return done, {p.relative_to(out).as_posix(): p.read_bytes().decode("utf-8") for p in sorted(out.rglob("*")) if p.is_file()}

    def normal(self, text: str) -> str:
        """Текст без того, что у двух прогонов законно разное: пути стенда и часы прогона."""
        for form in {str(self.root), str(self.root.resolve())}:
            for spelled in (form, form.replace("\\", "/"), form.replace("\\", "\\\\"), re.sub(r"[^A-Za-z0-9]", "-", form)):
                text = text.replace(spelled, "<стенд>")
        text = re.sub(r"(<стенд>[\\/]+out[\\/]+)\d+", r"\1N", text)
        today = dt.datetime.now(dt.timezone.utc)
        days = "|".join(f"{today + dt.timedelta(days=d):%Y-%m-%d}" for d in (-1, 0))
        text = re.sub(rf"({days})[ T]\d\d:\d\d(:\d\d)?", "<час>", text)
        # длительности — только у замера поиска: столбец таблицы, поля JSON и строка итога
        return re.sub(r"(?m)\b\d+\.\d{3}(?=\s*$)|elapsed_s\": [\d.]+|\d+\.\d+ с\b", "<время>", text)


def told(done: subprocess.CompletedProcess) -> str:
    return f"код {done.returncode} · вывод: {done.stdout.strip()[-300:]} · ошибки: {done.stderr.strip()[-500:]}"


def first_difference(a: str, b: str) -> str:
    at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return f"с знака {at}: служба {a[at:at + 80]!r} · sqlite3 {b[at:at + 80]!r}"


def judge(root: Path, seeded: Path, edits: dict[str, str] | None = None, only: tuple[str, str] | None = None) -> list[str]:
    """Прогнать случаи; вернуть номера не прошедших. only — (случай, программа): прогон с нарочной поломкой."""
    edits, failed = edits or {}, []
    calls = [c for c in CALLS if only is None or c[0] == only[1]]

    def case(number: str, name: str, ok: bool, detail: str = "") -> None:
        if not ok:
            failed.append(number)
        if only is None or not ok:
            print(f"{'✅' if ok else '🔴'} {number} {name}" + (f"\n     {detail}" if detail and not ok else ""))

    def wanted(number: str) -> bool:
        return only is None or only[0] == number

    def title(tool: str, args: tuple) -> str:
        return " ".join([tool, *(a for a in args if a.startswith("--") and a != "--db")])

    bench = Bench(root / "served", seeded, edits)
    good, neighbours = [], set()                 # good — образец для ③, ⑤ и ⑥: какие файлы пишет программа
    for tool, args, words in calls:
        done, files = bench.call(tool, args)
        good.append(files)
        own = bench.opened() - NEIGHBOURS
        neighbours |= bench.opened() & NEIGHBOURS
        wrote = bool(files) or not any("{out}" in a for a in args)
        if wanted("①"):
            case("①", f"{title(tool, args)}: ответ есть, файлов {len(files)}, базу открывает служба",
                 done.returncode == 0 and words in done.stdout and wrote and not own,
                 f"базу открыли сами: {', '.join(sorted(own)) or 'никто'} · файлы: {', '.join(files) or 'нет'} · {told(done)}")
    if wanted("②"):
        done = bench.python("probe.py", bench.db)
        case("②", "счётчик видит программу, открывшую базу сама", bench.opened() == {"probe.py"}, f"{bench.opened()} · {told(done)}")
        case("②", f"ещё открывают базу сами: {', '.join(sorted(NEIGHBOURS)) or 'никто'}", neighbours == NEIGHBOURS,
             f"больше не открывают, уберите из NEIGHBOURS: {', '.join(sorted(NEIGHBOURS - neighbours))}")
    if wanted("③"):
        lost = Bench(root / "absent", seeded, edits, service=False)
        for (tool, args, _words), files in zip(calls, good):
            done, left = lost.call(tool, args, before=files)
            kept = left == dict.fromkeys(files, PREVIOUS)
            case("③", f"{title(tool, args)}: службы нет — код 69 и причина, прежних файлов цело {len(files)}",
                 done.returncode == NO_SERVICE and "служба не найдена" in done.stderr and "Traceback" not in done.stderr and kept,
                 f"файлы {'целы' if kept else 'ИСПОРЧЕНЫ'} · {told(done)}")
    if wanted("④"):
        # обе копии базы свежие, имена каталогов одной длины: отметки показанных подсказок и длина путей у обоих одинаковы
        served, direct, signs = Bench(root / "single", seeded, edits), Bench(root / "direct", seeded, edits, "direct"), 0
        texts = {name: sql for name, sql, _values in named_queries()}
        (direct.tools / "named.json").write_text(json.dumps(texts), encoding="utf-8", newline="\n")
        for tool, args, _words in calls:
            if not texts and ".named(" in (direct.tools / tool).read_text(encoding="utf-8"):
                print(f"⚪ ④ НЕ ПРОВЕРЕНО: {tool} — исходников службы рядом нет, текстов именованных запросов взять негде")
                continue
            for _attempt in range(2):          # часы могли перевалить за минуту между двумя прогонами — тогда ещё раз оба
                mine, my_files = served.call(tool, args)
                theirs, their_files = direct.call(tool, args)
                a = {"код": str(mine.returncode), "вывод": served.normal(mine.stdout), "поток ошибок": served.normal(mine.stderr),
                     **{name: served.normal(text) for name, text in my_files.items()}}
                b = {"код": str(theirs.returncode), "вывод": direct.normal(theirs.stdout), "поток ошибок": direct.normal(theirs.stderr),
                     **{name: direct.normal(text) for name, text in their_files.items()}}
                if a == b:
                    break
            signs += sum(map(len, a.values()))
            wrong = [name for name in sorted(set(a) | set(b)) if a.get(name) != b.get(name)]
            case("④", f"{title(tool, args)}: ответ и файлов {len(my_files)} — как при чтении через sqlite3", theirs.returncode == 0 and not wrong,
                 "; ".join(f"{name}: {first_difference(a.get(name, ''), b.get(name, ''))}" for name in wrong) or told(theirs))
        if only is None:
            print(f"     сличено знаков: {signs}")
    if wanted("⑤"):
        dying = Bench(root / "dying", seeded, edits, "dying")
        for (tool, args, _words), files in zip(calls, good):
            if tool not in EXPORTS or not files:
                continue
            whole = {name: bench.normal(text) for name, text in files.items()}
            wrong, questions, refused = [], 0, 0
            while questions < 60:
                died = dying.root / f"died-{dying.calls}"
                done, left = dying.call(tool, args, before=files, PROBE_DIES_AT=str(questions), PROBE_DIED=str(died))
                if not died.exists():          # вопросов кончилось раньше, чем служба умерла
                    break
                torn = [name for name in left if left[name] != PREVIOUS and dying.normal(left[name]) != whole.get(name)]
                if done.returncode == NO_SERVICE and "служба не найдена" in done.stderr:
                    refused += 1
                elif done.returncode or PREVIOUS in left.values():      # обошлась без ответа — тогда выгрузка вся и новая
                    wrong.append(f"вопрос {questions}: не код 69 и не вся выгрузка · {told(done)}")
                if torn or set(left) != set(files):
                    wrong.append(f"вопрос {questions}: оборваны {', '.join(torn) or 'никакие'}, файлов {len(left)} · {told(done)}")
                questions += 1
            case("⑤", f"{title(tool, args)}: служба умирала на каждом вопросе — код 69 или вся выгрузка, оборванных файлов нет",
                 not wrong and 2 < refused and questions < 60 and not done.returncode,
                 " | ".join(wrong[:3]) or f"вопросов {questions}, из них с кодом 69 — {refused}")
    if wanted("⑥"):
        for (tool, args, _words), files in zip(calls, good):
            if "{db}" not in args:
                continue
            missing = bench.db.parent / "нет.db"
            done, left = bench.call(tool, args, before=files, db=missing)
            kept = left == dict.fromkeys(files, PREVIOUS)
            # ритму база нужна только для имён ролей: без неё он судит дальше, но говорит об этом
            refused = done.returncode not in (0, NO_SERVICE) or "имена ролей взяты ОБРАЗЦОМ" in done.stdout
            case("⑥", f"{title(tool, args)}: файла базы нет — так и сказано, на его месте ничего не появилось",
                 refused and not missing.exists() and kept,
                 f"файл базы {'ПОЯВИЛСЯ' if missing.exists() else 'не появился'}, прежние {'целы' if kept else 'ИСПОРЧЕНЫ'} · {told(done)}")
            missing.unlink(missing_ok=True)
    if wanted("⑦"):
        older = bench.db.with_name("older.db")
        shutil.copyfile(bench.db, older)
        con = sqlite3.connect(older)
        con.executescript("CREATE TABLE kept AS SELECT rule_key, body, locked_by, version, updated_at FROM rules; DROP TABLE rules; "
                          "CREATE TABLE rules AS SELECT * FROM kept; DROP TABLE kept")
        con.close()
        for (tool, args, _words), files in zip(calls, good):
            if tool != "rules-to-skills.py":
                continue
            done, left = bench.call(tool, args, before=files, db=older)
            case("⑦", f"{title(tool, args)}: у правил нет столбца состояния — назван шаг схемы, прежних файлов цело {len(files)}",
                 done.returncode not in (0, NO_SERVICE) and "20260810-rule-status-field.py" in done.stderr and "СНЯТО" not in done.stderr
                 and "Traceback" not in done.stderr and left == dict.fromkeys(files, PREVIOUS), told(done))
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · файл · образец · замена · случай, который обязан не пройти · на какой программе ══
BREAKS = (
    ("выгрузка правил открывает файл сама", "export-rules.py", "mezo_read.connect(args.db, __file__)",
     '__import__("sqlite3").connect(args.db)', "①", "export-rules.py"),
    ("замер открывает файл сам", "measure-context-cost.py", "mezo_read.connect(a.db, __file__)",
     '__import__("sqlite3").connect(a.db)', "①", "measure-context-cost.py"),
    ("страница открыта на запись до чтения", "dashboard.py", "    data = collect(args.db)\n",
     '    open(args.out, "w").close()\n    data = collect(args.db)\n', "③", "dashboard.py"),
    ("отказ службы превращён в обычный отказ сборки навыков", "rules-to-skills.py",
     "if not isinstance(refusal, mezo_read.NoService):", "if True:", "⑤", "rules-to-skills.py"),
    ("отказ службы выдан за «имён ролей нет»", "measure-rhythm.py", "    except Exception as e:  # noqa: BLE001\n",
     "    except (Exception, mezo_read.NoService) as e:  # noqa: BLE001\n", "③", "measure-rhythm.py"),
    ("отказ службы выдан за негодную копию", "measure-improve-baseline.py", "    except sqlite3.Error as exc:",
     "    except (sqlite3.Error, mezo_read.NoService) as exc:", "③", "measure-improve-baseline.py"),
    ("вторая порция ответа потеряна", "mezo_read.py", 'self._more = answer.get("cursor")', "self._more = None", "④", "export-channels.py"),
    ("выгрузка пишется по частям", "export-markdown.py", "    rows = conn.execute(\n",
     '    if args.out:\n        Path(args.out).write_text("\\n".join(lines), encoding="utf-8")\n    rows = conn.execute(\n', "⑤", "export-markdown.py"),
    ("опечатка пути заводит пустую базу", "rules-to-skills.py", "    con = mezo_read.connect(db, __file__)\n    found, missing = [], []",
     '    con = __import__("sqlite3").connect(db)\n    found, missing = [], []', "⑥", "rules-to-skills.py"),
    ("база без состояния правил названа базой со снятым правилом", "rules-to-skills.py", "if live is None:", "if False:", "⑦", "rules-to-skills.py"),
)


def breaks(root: Path, seeded: Path) -> int:
    survived = []
    for number, (name, file, old, new, expected, tool) in enumerate(BREAKS, 1):
        print(f"═══ {file}: {name} ═══")
        text = source_of(file).read_text(encoding="utf-8")
        if text.count(old) != 1:
            print(f"🔴 НЕ ПОСТАВЛЕНА: образец найден {text.count(old)} раз")
            survived.append(name)
            continue
        failed = judge(root / f"b{number}", seeded, {file: text.replace(old, new)}, only=(expected, tool))
        if expected not in failed:
            survived.append(name)
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: ждали отказ случая {expected}")
    print("-" * 76)
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {len(BREAKS) - len(survived)} из {len(BREAKS)}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else ""))
    return 1 if survived else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="приёмка чтения базы выгрузками и замерами через службу")
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки")
    args = parser.parse_args()
    print(f"⚖️ испытуется: {f'дерево пакета: {PACK}' if SCHEMAS else mezo_target.label()}")
    root = mezo_stand.new("exports-read-")
    seeded = root / "seed.db"
    seed(seeded)
    failed = judge(root / "main", seeded)
    print("-" * 76)
    if failed:
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(failed))}")
        return 1
    print("✅ ПРИНЯТО: выгрузки и замеры читают через службу, а её отказ прежних файлов не трогает")
    return breaks(root / "breaks", seeded) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
