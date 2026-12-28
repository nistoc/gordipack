#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: Перископ читает базу через службу контура — все его адреса отвечают верно, а отказ службы виден словами.

ПОВОД (карточка 806, пункт ①). Перископ открывал файл базы сам, своей библиотекой SQLite. Теперь файл открывает служба
(gordi-wall read), а Перископ задаёт ей вопросы: src/Gordi.Periscope.Api/Data/WallSession.cs. Приёмка собирает его из
исходников, кладёт на стенд базу и службу рядом с ней, запускает и спрашивает, как спрашивало бы окно.

ЧТО СУДИТСЯ — на стенде; базу приёмка строит из схемы пакета, контур не нужен:
  ① каждый адрес GET из ApiEndpoints.cs отвечает 200 и своими данными, в том числе ответы длиннее одной порции службы
  ② значения доходят как есть: кириллица, пустые, дробные; в поиске «%», «_» и «\\» — обычные знаки
  ③ файл базы открывает служба, только на чтение: в сборке нет библиотек SQLite, а readOnly — замер: служба, которая
    открыла базу на запись и запись не запрещает, делает его ложным
  ④ переключение базы действует; выбран файл, который не база, — статус «error» и причина словами; отказ прежней базы,
    пришедший после переключения, новой не приписан
  ⑤ службы нет, служба старше Перископа, --wall называет не то — статус «error», ответ 503 и причина словами; команда
    periscope-alive.py такой Перископ живым не называет
  ⑥ после обхода и оборванного запроса нет ни одного процесса службы, файлы базы те же
  ⑦ контур отклоняет чтение мимо службы (read-guard.py): Перископ открывает базу по прежнему адресу, показывает её одну, с её
    размером и временем, и видит новую запись

ЗОВУТ ТАК (нужен .NET SDK 10; нет его или мало памяти на сборку — код 2 с причиной):
    python bite-periscope-read.py             случаи
    python bite-periscope-read.py --break     ещё и нарочные поломки в копии исходников Перископа
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_wall     # noqa: E402

PROJECT = Path(os.environ.get("PERISCOPE_PROJECT") or mezo_paths.template_root() / "src" / "Gordi.Periscope.Api")
ALIVE = PROJECT.parents[1] / "periscope-alive.py"
# База строится из схемы того же пакета, откуда взят Перископ: контура рядом может не быть (задание Windows в CI)
SCHEMA = max((PROJECT.parents[1] / "schema").glob("mezosync_v*.sql"), key=lambda p: int(p.stem.rpartition("_v")[2]), default=None)
READ_GUARD = PROJECT.parents[1] / "scripts" / "read-guard.py"
CARDS, MOVED = 700, 610          # больше порции службы (500 строк): и карточек, и событий
LONG_NOTE = 1_200_000            # знаков в одной записке — больше порции по знакам (1 000 000)
HANG = "stand-hang"              # на запросе с этим словом подставная служба молчит

# Подставная служба — копия настоящей, которую переменная STAND_SERVICE просит вести себя иначе
SERVICE_EDITS = (
    ("Program.cs", "if (mode == ReadMode)", 'if (mode == ReadMode && Environment.GetEnvironmentVariable("STAND_SERVICE") != "earlier")'),
    ("Sqlite.cs", "Open(path, OpenReadOnlyFlag, busyMs)",
     'Open(path, Environment.GetEnvironmentVariable("STAND_SERVICE") == "writable" ? OpenReadWrite : OpenReadOnlyFlag, busyMs)'),
    # Второй запрет записи — перед каждым вопросом: оставить его значит получить отказ и на базе, открытой на запись
    ("ReadSession.cs", "db.Exec(NoWrites);", 'if (Environment.GetEnvironmentVariable("STAND_SERVICE") != "writable") db.Exec(NoWrites);'),
    ("ReadSession.cs", '                Bind(statement, given);\n',
     f'                if (given.GetRawText().Contains("{HANG}")) Thread.Sleep(Timeout.Infinite);\n'
     '                Bind(statement, given);\n'),
    ("ReadSession.cs", "        private void Open(Utf8JsonWriter w, JsonElement q)\n        {\n",
     '        private void Open(Utf8JsonWriter w, JsonElement q)\n        {\n'
     '            if (Environment.GetEnvironmentVariable("STAND_SERVICE") == "slow" && q.GetProperty("db").GetString()!.EndsWith("not-a-base.db")) Thread.Sleep(3000);\n'),
)


# ══ СТЕНД: две базы контура, файл «не база», база вне контура, служба рядом с базой ══
def seed(db: Path) -> None:
    con = sqlite3.connect(db)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    con.close()
    mezo_stand.seed_roles(db, ["COORD", "STAND"])
    con = sqlite3.connect(db)
    con.executemany("INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                    [("group_name", "стенд «Ёж»")])
    con.executemany("INSERT INTO messages (id, writer_role, timestamp, body_md, tags, priority) VALUES (?, ?, ?, ?, ?, ?)",
                    [(i, "STAND", f"2026-12-{i:02} 10:00:00", f"записка {i}", "[]", "normal") for i in range(1, 25)]
                    + [(25, "COORD", "2026-12-25 11:00:00", "ё" * LONG_NOTE, '["тег","ещё"]', "high")])
    con.execute("INSERT INTO messages_history (id, writer_role, timestamp, body_md) VALUES (900, 'STAND', '2026-01-01 00:00:00', 'прежняя')")
    con.executemany("INSERT INTO backlog (id, role, title, body_md, status, tags, parent_track, done_when, created_at) "
                    "VALUES (?, 'STAND', ?, ?, ?, ?, ?, ?, '2026-12-01 00:00:00')",
                    [(i, f"Карточка {i}", "тело\nс «ё» 🙂" if i == 1 else "", "dropped" if i == CARDS else "done" if i % 10 == 0 else "open",
                      '["тег","ещё"]' if i == 1 else "[]", "набор" if i <= 3 else None, "проверить «ё»" if i == 1 else "\t")
                     for i in range(1, CARDS + 1)])
    event = "INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, from_status, to_status, body_md) VALUES (?, ?, ?, ?, ?, ?, ?)"
    con.executemany(event, [(i, "2026-12-01 00:00:00", "STAND", "created", None, "open", "") for i in range(1, CARDS + 1)]
                    + [(i, "2026-12-02 00:00:00", "STAND", "status_change", "open", "in_progress", "") for i in range(1, MOVED + 1)]
                    + [(CARDS, "2026-12-03 00:00:00", "STAND", "status_change", "open", "dropped", "не «нужна»"),
                       (1, "2026-12-03 00:00:00", "STAND", "claim", None, None, "до 2099-01-01 00:00:00 UTC · беру"),
                       (2, "2019-12-31 00:00:00", "COORD", "claim", None, None, "до 2020-01-01 00:00:00 UTC · молчит")])
    con.execute("INSERT INTO backlog_tests (backlog_id, title, method, status) VALUES (1, 'проверка «ё»', 'руками', 'pending')")
    con.execute("INSERT INTO message_task (message_id, task_id) VALUES (1, 1)")
    con.execute("INSERT INTO tracks (track_id, title, status, plan_md) VALUES ('набор', 'Набор «ё»', 'active', ?)",
                ("\n".join(f"строка {n}" for n in range(1, 12)),))
    con.execute("INSERT INTO track_verdicts (track_id, role, kind, verdict) VALUES ('набор', 'STAND', 'process', 'принято')")
    con.executemany("INSERT INTO rules (rule_key, body, status, revoked_at, revoked_by, revoked_reason) VALUES (?, ?, ?, ?, ?, ?)",
                    [("а-первое", "Правило «ё».", "active", None, None, None), ("б-второе", "Снято.", "revoked", "2026-12-01", "COORD", "устарело")])
    con.execute("INSERT INTO phoenix (role, section, body) VALUES ('STAND', 'state', 'память')")
    con.execute("INSERT INTO cursor_segments (role, from_id, to_id, kind) VALUES ('STAND', 1, 5, 'read')")
    con.execute("INSERT INTO role_status (role, status) VALUES ('STAND', 'занята проверкой «ё»')")
    con.commit()
    con.close()


def seed_guarded(db: Path) -> Path:
    """База, чтение которой мимо службы отклоняется: на прежнем месте указатель. Вернуть, где лежит сам файл."""
    moved = mezo_paths.moved_db(db)
    if moved.exists():
        return moved
    moved.parent.mkdir(parents=True)
    seed(moved)
    spec = importlib.util.spec_from_file_location("read_guard", READ_GUARD)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    con = sqlite3.connect(moved)
    os.replace(guard.build_pointer(con, db), db)
    con.close()
    return moved


def seed_loose(db: Path) -> None:
    """База другого устройства: таблиц меньше, а у столбцов нет вида — дробное в них остаётся дробным."""
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, writer_role, timestamp, body_md, tags, priority)")
    con.executemany("INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)", [
        (1, "СТЕНД", None, "", None, 2.5), (2, "СТЕНД", "2026-12-01 00:00:00", "готово на 100%", "[]", 0.1),
        (3, "СТЕНД", "2026-12-01 00:00:00", "готово на 1000", "не список", 1e300), (4, "Ёж", "2026-12-01 00:00:00", "файл a_b", "[]", 3.0),
        (5, "Ёж", "2026-12-01 00:00:00", "файл axb", "[]", -7), (6, "Ёж", "2026-12-01 00:00:00", "путь C:\\temp", "[]", None),
        (7, "Ёж", "2026-12-01 00:00:00", "путь C:temp\nи 🙂", "[]", "")])
    con.execute("CREATE TABLE backlog (id INTEGER PRIMARY KEY, role, title, status, priority, parent_id)")
    con.execute("INSERT INTO backlog VALUES (1, 'СТЕНД', 'Единственная', 'open', 0.5, 12.0)")
    con.commit()
    con.close()


class Stand:
    """Каталоги стенда и открытое пишущее соединение: база проверяется такой, какой живёт, — с непустым журналом WAL."""

    def __init__(self, root: Path, exe: Path):
        self.contour = root / "contour"
        home = self.contour / ".mezosync"
        self.exe = home / "wall" / exe.parent.name / exe.name
        shutil.copytree(exe.parent, self.exe.parent)
        self.current = home / "wall" / "current.txt"
        self.current.write_text(self.exe.parent.name + "\n", encoding="utf-8", newline="\n")
        self.db, self.loose, self.alien = home / "mezosync.db", self.contour / "earlier" / "earlier.db", self.contour / "earlier" / "not-a-base.db"
        self.loose.parent.mkdir()
        seed(self.db)
        seed_loose(self.loose)
        self.alien.write_text("это не база\n" * 100, encoding="utf-8")
        self.alone = root / "alone" / "copy.db"
        self.alone.parent.mkdir()
        shutil.copyfile(self.loose, self.alone)
        self.alive = root / ALIVE.name
        shutil.copyfile(ALIVE, self.alive)
        self.writer = sqlite3.connect(self.db, isolation_level=None)
        self.writer.execute("PRAGMA wal_autocheckpoint = 0")

    def write(self) -> None:
        """Чужая запись: остаётся в журнале WAL."""
        self.writer.execute("UPDATE meta SET value = value WHERE key = 'group_name'")

    def files(self) -> dict:
        """Имена и содержимое файлов базы; -shm — общая память соединений, её содержимое не сверяется."""
        return {p.name: "" if p.name.endswith("-shm") else hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(self.db.parent.glob(self.db.name + "*"))}


# ══ СБОРКА И ЗАПУСК ══
def altered(path: Path, old: str, new: str) -> bytes:
    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    if text.count(old) != 1:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: место поломки в {path.name} найдено {text.count(old)} раз — {old.strip()[:100]}")
    return text.replace(old, new).encode("utf-8")


def build(folder: Path, edits=()) -> Path:
    """Собрать копию исходников Перископа; сеть закрыта: пакетов у него нет, качать нечего. Вернуть программу."""
    shutil.copytree(PROJECT, folder, ignore=shutil.ignore_patterns("bin", "obj"))
    for name, old, new in edits:
        (folder / name).write_bytes(altered(folder / name, old, new))
    try:
        dotnet, _sdk = mezo_wall.find_dotnet_sdk()
        print(f"   {mezo_wall.check_build_memory()}")
    except mezo_wall.WallError as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: Перископ не собрать — {e}")
    done = subprocess.run([dotnet, "build", "-c", "Release", "-m:1", "--nologo", "-v:q", "-nodeReuse:false",
                           "-p:UseSharedCompilation=false"], cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=600, env=mezo_wall._dotnet_env(folder.parent.as_posix()), stdin=subprocess.DEVNULL)
    if done.returncode != 0:
        print((done.stdout + done.stderr)[-3000:])
        raise SystemExit(mezo_stand.finish(1))
    return folder / "bin" / "Release" / "net10.0" / "Gordi.Viewer.Api.dll"


class Periscope:
    """Запущенный Перископ. На свободном порту, без настроек вызывающего; кончается вместе с блоком with."""

    def __init__(self, dll: Path, log: Path, db: Path, *args, service="", broken=""):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if not k.startswith("GORDI_")}
        env.update(STAND_SERVICE=service, STAND_BREAK=broken)
        with open(log, "ab") as out:
            self.process = subprocess.Popen(["dotnet", str(dll), "--db", str(db), "--port", str(self.port), "--refresh", "2", *map(str, args)],
                                            stdout=out, stderr=out, stdin=subprocess.DEVNULL, env=env)

    def __enter__(self):
        for _ in range(120):          # до минуты: первый опрос базы закончен, удачей или отказом
            if isinstance(health := self.ask("/health")[1], dict) and health.get("lastRefreshUtc"):
                break
            time.sleep(0.5)
        return self

    def __exit__(self, *_):
        self.process.kill()
        self.process.wait()

    def ask(self, path: str, body=None, timeout=60):
        """(код, документ или слова отказа); код 0 — ответа не было вовсе."""
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}/api{urllib.parse.quote(path, safe='/?&=%')}",
                                         data=None if body is None else json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as answer:
                return answer.status, json.loads(answer.read())
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")
        except (OSError, ValueError) as e:
            return 0, repr(e)


# ══ ЧТО ОБЯЗАН ОТВЕТИТЬ КАЖДЫЙ АДРЕС: шаблон → [(вопрос, {место в ответе: значение})]; «#» — сколько элементов ══
def ids(*wanted):
    return lambda items: [item["id"] for item in items] == list(wanted)


ROUTES = {
    "/health": [("/health", {"status": "ok", "readOnly": True, "lastError": None})],
    "/sources": [("/sources", {"#": 3, "0.name": "mezosync.db", "0.isActive": True, "1.isActive": False})],
    "/overview": [("/overview", {"groupName": "стенд «Ёж»", "messages.value": 25, "messagesHistory.value": 1, "roles.value": 2, "rules.value": 2,
                                 "tasksTotal.value": CARDS, "tasksDone.value": CARDS // 10 - 1, "tasksOpen.value": CARDS - CARDS // 10,
                                 "tasksOpenWithoutCriterion.value": CARDS - CARDS // 10 - 1, "lastMessageUtc": "2026-12-25T11:00:00+00:00"})],
    "/schema": [("/schema", {"present": lambda v: any(o["name"] == "backlog" and "done_when" in o["columns"] for o in v)})],
    "/roles": [("/roles", {"items.#": 2, "items.1.role": "STAND", "items.1.statusNote": "занята проверкой «ё»", "items.1.messagesWritten": 24,
                           "items.1.cursorAt": 5, "items.1.phoenixSections": 1, "items.1.inRoster": True})],
    "/rules": [("/rules", {"#": 2, "0.ruleKey": "а-первое", "0.body": "Правило «ё».", "0.revoked": False, "1.revoked": True})],
    "/pool": [("/pool", {"active.#": 1, "active.0.trackId": "набор", "active.0.cards": ids(1, 2, 3), "active.0.liveClaims.0.cardId": 1,
                         "active.0.liveClaims.0.note": "беру", "active.0.overdueClaims.0.cardId": 2,
                         "active.0.overdueClaims.0.overdueHours": lambda v: v > 24 * 365, "active.0.verdicts.0.verdict": "принято",
                         "active.0.planHead": "\n".join(f"строка {n}" for n in range(1, 9))})],
    "/tracks": [("/tracks", {"items.0.title": "Набор «ё»", "items.0.taskCount": 3, "untracked": CARDS - 3, "tasksTotal": CARDS})],
    "/tasks": [("/tasks", {"#": CARDS, "0.tags": ["тег", "ещё"], "0.hasCriterion": True, "1.hasCriterion": False, f"{CARDS - 1}.id": CARDS,
                           f"{CARDS - 1}.droppedReason": "не «нужна»"}),
               ("/tasks?status=done", {"#": CARDS // 10 - 1, "0.id": 10}), ("/tasks?track=набор", {"": ids(1, 2, 3)}),
               ("/tasks?missingCriterion=true", {"#": CARDS - 1}), ("/tasks?role=НЕТ", {"#": 0})],
    "/tasks/grouped": [("/tasks/grouped", {"groups.#": 2, "groups.0.count": 3, "groups.1.count": CARDS - 3, "totalTasks": CARDS}),
                       ("/tasks/grouped?status=done", {"totalTasks": CARDS // 10 - 1})],
    "/tasks/history": [("/tasks/history", {"cards.#": CARDS, f"cards.{CARDS - 1}.id": CARDS, "events.#": MOVED + 1, "events.600.taskId": 601,
                                           f"events.{MOVED}.toStatus": "dropped", "steps.#": MOVED + 3, "notes.#": 26})],
    "/tasks/{id:long}": [("/tasks/1", {"task.title": "Карточка 1", "bodyMd": "тело\nс «ё» 🙂", "events.#": 3, "tests.0.title": "проверка «ё»",
                                       "linkedMessages.0.id": 1})],
    "/messages": [("/messages", {"items.#": 26, "total": 26, "limit": 50, "items.0.source": "history", "items.1.bodyLength": LONG_NOTE,
                                 "items.1.tags": ["тег", "ещё"], "items.2.id": 24, "items.25.id": 1}),
                  ("/messages?limit=2&offset=3", {"items": ids(23, 22), "total": 26}), ("/messages?role=COORD", {"items": ids(25)}),
                  ("/messages?priority=high", {"items": ids(25)}), ("/messages?source=history", {"items": ids(900)}),
                  ("/messages?search=записка 1&role=STAND&limit=3", {"items": ids(19, 18, 17), "total": 11})],
    "/messages/{id:long}": [("/messages/25", {"bodyMd": "ё" * LONG_NOTE, "writerRole": "COORD"})],
    "/writers": [("/writers", {"": ["COORD", "STAND"]})],
}
VALUES = [
    ("/messages", {"items.#": 7, "sourceObject": "messages", "items.0.bodyPreview": "путь C:temp\nи 🙂", "items.0.priority": "", "items.1.priority": None,
                   "items.2.priority": "-7", "items.3.priority": "3", "items.4.priority": "1E+300", "items.5.priority": "0.1", "items.6.priority": "2.5",
                   "items.6.timestamp": None, "items.6.bodyLength": 0, "items.4.tags": lambda v: isinstance(v, list)}),
    ("/messages/1", {"bodyMd": "", "writerRole": "СТЕНД"}), ("/messages/7", {"bodyMd": "путь C:temp\nи 🙂"}),
    ("/messages?search=100%25", {"items": ids(2)}), ("/messages?search=a_b", {"items": ids(4)}), ("/messages?search=C:\\temp", {"items": ids(6)}),
    ("/messages?search=ГОТОВО", {"total": 0}), ("/messages?role=Ёж", {"total": 4}), ("/writers", {"": ["Ёж", "СТЕНД"]}),
    ("/tasks", {"#": 1, "0.priority": "0.5", "0.parentId": 12, "0.criterionSupported": False}),
    ("/overview", {"groupName": None, "rules.value": None, "rules.supported": False, "tasksOpenWithoutCriterion.supported": False}),
]


def place(document, where: str):
    for step in filter(None, where.split(".")):
        document = len(document) if step == "#" else document[int(step)] if isinstance(document, list) else document[step]
    return document


def mismatches(periscope: Periscope, question: str, expected: dict) -> list[str]:
    code, answer = periscope.ask(question)
    if code != 200:
        return [f"{question}: код {code}, {str(answer)[:300]}"]
    bad = []
    for where, value in expected.items():
        try:
            got = place(answer, where)
            right = value(got) if callable(value) else got == value
        except (LookupError, TypeError):
            got, right = "такого места в ответе нет", False
        if not right:
            bad.append(f"{question} · {where or 'весь ответ'}: {str(got)[:160]}" + ("" if callable(value) else f" вместо {str(value)[:160]}"))
    return bad


def running(exe: Path) -> bool:
    """Жив ли хоть один процесс этой сборки службы: на Windows запущенный файл не открыть на запись."""
    if os.name == "nt":
        try:
            with open(exe, "r+b"):
                return False
        except PermissionError:
            return True
    listed = subprocess.run(["ps", "-A", "-o", "args="], capture_output=True, text=True, errors="replace", check=True).stdout
    return any(line.startswith(str(exe)) for line in listed.splitlines())


def gone(exe: Path, seconds: float = 15) -> bool:
    until = time.monotonic() + seconds
    while running(exe):
        if time.monotonic() > until:
            return False
        time.sleep(0.2)
    return True


def judge(dll: Path, stand: Stand, fake: Path, log: Path, only=None, broken="") -> list[str]:
    """Прогнать случаи; вернуть номера не прошедших."""
    failed: list[str] = []

    def run(db: Path, *args, service="") -> Periscope:
        return Periscope(dll, log, db, *args, service=service, broken=broken)

    def case(number: str, name: str, bad: list[str]) -> None:
        if bad:
            failed.append(number)
        if bad or not broken:
            print(f"{'🔴' if bad else '✅'} {number} {name}" + "".join(f"\n     {line[:700]}" for line in bad[:12]))

    def wanted(number: str) -> bool:
        return only is None or number == only

    def refused(periscope: Periscope, name: str, *words: str) -> list[str]:
        """Перископ признаёт отказ: статус не «ok», причина словами, данных прямым запросом нет."""
        code, health = periscope.ask("/health")
        said = f"{name}: код {code}, {health}"
        bad = [] if code == 200 and health["status"] == "error" and all(w in (health["lastError"] or "") for w in words) else [said]
        code, answer = periscope.ask("/messages?limit=1")
        return bad + ([] if code == 503 and all(w in json.loads(answer)["detail"] for w in words) else [f"{name}: /messages — код {code}, {answer}"])

    if wanted("①"):
        written = set(re.findall(r'\bMapGet\(\s*"([^"]+)"', (PROJECT / "Endpoints" / "ApiEndpoints.cs").read_text(encoding="utf-8")))
        bad = [f"адреса без вопроса в этой приёмке: {sorted(written - ROUTES.keys())}; вопросы без адреса: {sorted(ROUTES.keys() - written)}"] \
            if written != ROUTES.keys() else []
        with run(stand.db, "--dir", stand.contour) as periscope:
            bad += [line for questions in ROUTES.values() for question, expected in questions for line in mismatches(periscope, question, expected)]
        case("①", f"адреса GET ({len(written)}) отвечают своими данными, длинные ответы — целиком", bad)

    if wanted("②"):
        with run(stand.loose) as periscope:
            case("②", "значения доходят как есть: кириллица, пустые, дробные; «%», «_» и «\\» в поиске — обычные знаки",
                 [line for question, expected in VALUES for line in mismatches(periscope, question, expected)])

    if wanted("③"):
        built = [p for p in dll.parent.rglob("*") if p.is_file()]
        bad = [f"в сборке библиотека SQLite: {p.name}" for p in built if "sqlite" in p.name.lower()]
        bad += ["в перечне зависимостей сборки есть SQLite" for p in built if p.name.endswith(".deps.json") and "sqlite" in p.read_text(encoding="utf-8").lower()]
        for service, truth in (("", True), ("writable", False)):
            with run(stand.db, "--wall", fake, service=service) as periscope:
                health = periscope.ask("/health")[1]
            if not isinstance(health, dict) or (health["readOnly"], health["status"]) != (truth, "ok"):
                bad.append(f"служба {'пускает запись' if service else 'открыла базу только на чтение'}, а ответ: {health}")
        case("③", "файл базы открывает служба: библиотек SQLite в сборке нет, readOnly говорит, пускает ли служба запись", bad)

    if wanted("④"):
        with run(stand.db, "--dir", stand.contour) as periscope:
            bad = []
            for db, name, total in ((stand.loose, "earlier.db", 1), (stand.alien, "not-a-base.db", None), (stand.db, "mezosync.db", CARDS)):
                code, answer = periscope.ask("/sources/select", {"path": str(db)})
                if code != 200 or Path(answer["active"]).name != name:
                    bad.append(f"переключение на {name}: код {code}, {answer}")
                bad += refused(periscope, name, "not a database") if total is None else mismatches(periscope, "/overview", {"tasksTotal.value": total})
            code, answer = periscope.ask("/sources/select", {"path": str(stand.alone)})
            if code != 400:
                bad.append(f"база вне корня обхода: код {code}, {answer}")
        with run(stand.alien, "--dir", stand.contour, "--wall", fake, service="slow") as periscope:
            periscope.ask("/sources/select", {"path": str(stand.loose)})
            time.sleep(5)         # опрос прежней базы, начатый до переключения, за это время кончился отказом
            bad += mismatches(periscope, "/health", {"status": "ok", "lastError": None}) + mismatches(periscope, "/overview", {"tasksTotal.value": 1})
        case("④", "переключение базы действует, а файл «не база» — отказ словами", bad)

    def alive(periscope: Periscope) -> tuple[int, str]:
        """Команда «жив ли Перископ»; окна на стенде нет, его адресом назван сам Перископ: корень отвечает и у него."""
        env = {**os.environ, "PERISCOPE_CLIENT_PORT": str(periscope.port), "PERISCOPE_API_PORT": str(periscope.port)}
        done = subprocess.run([sys.executable, "-X", "utf8", str(stand.alive)], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        return done.returncode, done.stdout + done.stderr

    if wanted("⑤"):
        with run(stand.db) as periscope:
            hidden = stand.current.with_name("hidden.txt")
            stand.current.rename(hidden)
            bad = refused(periscope, "служба пропала на ходу", "служба чтения не найдена", "update-tools.py --apply")
            without = alive(periscope)
            hidden.rename(stand.current)
            until = time.monotonic() + 30
            while (still := mismatches(periscope, "/health", {"status": "ok", "lastError": None})) and time.monotonic() < until:
                time.sleep(0.5)   # ошибку фонового опроса снимает следующий удачный
            bad += still
            if without[0] != 2 or "служба чтения не найдена" not in without[1] or alive(periscope)[0] != 0:
                bad.append(f"periscope-alive.py: службы нет — {without}, служба есть — {alive(periscope)}")
        for name, args, service, *words in (("службы нет", (), "", "служба чтения не найдена", "--wall"),
                                            ("--wall называет не то", ("--wall", stand.alone.with_name("нет")), "", "такого файла нет"),
                                            ("служба старше Перископа", ("--wall", fake), "earlier", "Обнови контур", "отказ:")):
            with run(stand.alone, *args, service=service) as periscope:
                bad += refused(periscope, name, *words)
                code, answer = periscope.ask("/overview")
                if code != 503 or not all(w in answer for w in words):
                    bad.append(f"{name}: /overview — код {code}, {answer}")
        with run(stand.alone, "--wall", fake) as periscope:
            bad += mismatches(periscope, "/overview", {"tasksTotal.value": 1})
        case("⑤", "службы нет, она старше Перископа, --wall называет не то — отказ словами, а не пустой ответ", bad)

    if wanted("⑥"):
        stand.write()
        before = stand.files()
        with run(stand.db, "--wall", fake) as periscope:
            for questions in ROUTES.values():
                periscope.ask(questions[0][0])
            bad = [] if gone(fake) else ["после обхода остались процессы службы"]
            request = threading.Thread(target=periscope.ask, args=(f"/messages?search={HANG}",), kwargs={"timeout": 5})
            request.start()
            time.sleep(3)
            hung = request.is_alive() and running(fake)
            request.join()            # спросивший дальше не ждёт: соединение оборвано
            if not hung:
                bad.append("запрос не завис: обрывать было нечего")
            elif not gone(fake):
                bad.append("запрос оборван, а процесс службы остался")
        if stand.files() != before:
            bad.append(f"файлы базы изменились: было {before}, стало {stand.files()}")
        if stand.writer.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
            bad.append("журнал WAL не свернуть: кто-то держит базу")
        case("⑥", "после обхода и оборванного запроса процессов службы нет, файлы базы те же", bad)

    if wanted("⑦"):
        db = stand.contour.parent.resolve() / "guarded" / ".mezosync" / "mezosync.db"   # полный путь: указатель называет его, а не короткое имя Windows
        moved = seed_guarded(db)
        for file, when in ((db, 1_600_000_000), (moved, 1_700_000_000)):       # показано должно быть время самой базы, а не указателя
            os.utime(file, (when, when))
        with run(db, "--dir", db.parent, "--wall", stand.exe) as periscope:
            bad = mismatches(periscope, "/sources", {"#": 1, "0.path": str(db), "0.isActive": True, "0.sizeBytes": moved.stat().st_size,
                                                     "0.modifiedUtc": "2023-11-14T22:13:20+00:00"})
            before = periscope.ask("/overview")[1]["messages"]["value"]
            con = sqlite3.connect(moved)
            con.execute("INSERT INTO messages (writer_role, timestamp, body_md, tags, priority) VALUES ('STAND', '2026-12-26 10:00:00', 'новая', '[]', 'normal')")
            con.commit()
            con.close()
            until = time.monotonic() + 30
            while (still := mismatches(periscope, "/overview", {"messages.value": before + 1})) and time.monotonic() < until:
                time.sleep(0.5)       # опрос базы — раз в две секунды
            bad += still
        beside = db.parent.parent / "beside"          # обходят чужую папку: открытая база показана и тогда, тоже своими размером и временем
        beside.mkdir(exist_ok=True)
        os.utime(moved, (1_700_000_000, 1_700_000_000))
        with run(db, "--dir", beside, "--wall", stand.exe) as periscope:
            bad += mismatches(periscope, "/sources", {"#": 1, "0.path": str(db), "0.isActive": True, "0.sizeBytes": moved.stat().st_size,
                                                      "0.modifiedUtc": "2023-11-14T22:13:20+00:00"})
        case("⑦", "чтение мимо службы отклоняется: база открывается по прежнему адресу, показана одна, новая запись видна; вне папки обхода — тоже", bad)
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · файл · образец · замена · какой случай обязан не пройти ══
# Поломки Перископа стоят в одной копии исходников — сборка одна; действует та, чей номер назван переменной STAND_BREAK,
# «@@» — «поломка действует». Поломка periscope-alive.py — в его копии
BREAKS = (
    ("ответ кончается на первой порции", "Data/WallSession.cs", "if (_more is not { } cursor) return false;", "if (_more is not { } cursor || @@) return false;", "①"),
    ("дробное читается целым", "Data/WallSession.cs", "=> double.Parse(real.GetString()!, CultureInfo.InvariantCulture)",
     "=> @@ ? (long)double.Parse(real.GetString()!, CultureInfo.InvariantCulture) : double.Parse(real.GetString()!, CultureInfo.InvariantCulture)", "②"),
    ("readOnly — константа", "Data/ReadOnlyDb.cs", "        using var process = Process.GetCurrentProcess();\n",
     "        if (@@) return true;\n        using var process = Process.GetCurrentProcess();\n", "③"),
    ("переключение базы ничего не меняет", "Services/SourceRegistry.cs", "lock (_gate) _activePath = full;", "lock (_gate) if (!@@) _activePath = full;", "④"),
    ("отказ службы не попадает в статус", "Endpoints/ApiEndpoints.cs", "lastError = e.Message;", "if (!@@) lastError = e.Message;", "⑤"),
    ("закрытое соединение не кончает процесс службы", "Data/WallSession.cs", "        _stopOnCancel.Dispose();\n",
     "        if (@@) { AppDomain.CurrentDomain.SetData(Guid.NewGuid().ToString(), _process); return; }\n        _stopOnCancel.Dispose();\n", "⑥"),
    ("записи в базе за указателем не замечаются", "Data/ReadOnlyDb.cs", "return File.Exists(moved) ? moved : path;",
     "return !@@ && File.Exists(moved) ? moved : path;", "⑦"),
    ("отказ прежней базы достаётся новой", "Services/SnapshotRefreshService.cs", "catch when (sources.ActivePath != path)", "catch when (!@@ && sources.ActivePath != path)", "④"),
    ("отказ службы не мешает назвать Перископ живым", "periscope-alive.py", ' and j.get("status") != "ok":', ' and j.get("status") is None:', "⑤"),
    ("вместо времени базы показано время указателя", "Services/SourceRegistry.cs", "                            new DateTimeOffset(real.LastWriteTimeUtc",
     "                            new DateTimeOffset((@@ ? fi : real).LastWriteTimeUtc", "⑦"),
)
# файл назван в самой записи: в перечне образцов (vnext/tools/break-anchors.tsv) пути расписаны по номерам BREAKS
BREAKS_ASIDE = (
    ("вне папки обхода показан размер указателя", "Services/SourceRegistry.cs", "            var real = new FileInfo(ReadOnlyDb.RealFile(active));\n",
     "            var real = new FileInfo(@@ ? active : ReadOnlyDb.RealFile(active));\n", "⑦"),
)


def breaks(root: Path, stand: Stand, fake: Path, log: Path) -> int:
    print("═══ нарочные поломки в копии исходников Перископа ═══")
    every = BREAKS + BREAKS_ASIDE
    dll = build(root / "broken", [(file, old, new.replace("@@", f'(Environment.GetEnvironmentVariable("STAND_BREAK") == "{number}")'))
                                  for number, (_name, file, old, new, _case) in enumerate(every, 1) if file != ALIVE.name])
    survived = []
    for number, (name, file, old, new, expected) in enumerate(every, 1):
        if file == ALIVE.name:
            stand.alive.write_bytes(altered(ALIVE, old, new))
        caught = expected in judge(dll, stand, fake, log, only=expected, broken=str(number))
        if not caught:
            survived.append(name)
        print(f"{'✅ поймана' if caught else '🔴 НЕ ПОЙМАНА'}: {name} — ждали отказ случая {expected}")
    print("-" * 76)
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {len(every) - len(survived)} из {len(every)}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else ""))
    return 1 if survived else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки (ещё одна сборка)")
    args = parser.parse_args()
    if not PROJECT.is_dir():
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: исходников Перископа нет — {PROJECT}")
    if SCHEMA is None:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: у копии Перископа нет схемы базы — {(PROJECT.parents[1] / 'schema').as_posix()}/mezosync_v*.sql")
    if not ALIVE.is_file():
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: у копии Перископа нет {ALIVE.as_posix()} — случаю ⑤ нечего испытывать")
    print(f"⚖️ испытуется: {PROJECT.as_posix()}")
    root = mezo_stand.new("periscope-read-")
    dll = build(root / "app")
    try:
        exe = mezo_wall.locate(__file__)
        (root / "fake").mkdir()
        fake = mezo_stand.build_broken_service(__file__, SERVICE_EDITS, root / "fake")
    except (mezo_wall.WallError, mezo_stand.BrokenServiceRefused) as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: службы для стенда нет — {e}")
    stand, log = Stand(root, exe), root / "periscope.log"
    failed = judge(dll, stand, fake, log)
    print("-" * 76)
    if failed:
        print(log.read_text(encoding="utf-8", errors="replace")[-3000:])
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(failed)}; выше — конец вывода Перископа, целиком — {log}")
        return 1
    print("✅ ПРИНЯТО: Перископ читает базу через службу, отказ службы виден словами")
    return breaks(root, stand, fake, log) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
