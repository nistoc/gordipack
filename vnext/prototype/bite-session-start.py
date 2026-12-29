#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ПРИЁМКА: открытый чат сразу видит, что ждёт его роль, и команды в этой сводке исполнимы как напечатаны.

Испытуются scripts/hooks/session_start.py и scripts/last_run.py на стенде: база по схеме пакета, настоящая служба, подложное
хранилище сессий. Обработчик зовётся через entry.py, как его зовёт Claude Code.

  ① чат ни за кем не записан — одна строка с командой записи и ничего о чужих делах; сессия та же, что у роли, — команда с ролью
  ② роль, которой ничего не ждёт, — одна строка «ничего не ждёт»
  ③ лента: чужие записки за отметкой и сколько из них читать целиком — адресованное, копия, объявление и записка без адресата;
     своё не в счёт
  ④ долгий сон — больше 200 целиком или больше 1000 всего; ровно 200 и ровно 1000 — ещё обычная строка
  ⑤ куски долгого сна: вместе — весь долг без последних 20, каждый не больше 50, без повторов; предел в команде
     считает и свои записки: чужих после прохода остаётся ровно 20
  ⑥ объявления с меткой CTA: только чужие и неподтверждённые; напечатанная команда подтверждения исполняется, и строка уходит
  ⑦ общий прогон: отметки нет · 24 ч назад — молчит · старше суток — сказано, с непрошедшими · отметка испорчена — сказано
  ⑧ адрес: чат тот же, номер сессии новый — записан, прежний в истории; имя другое — команда, запись не тронута
  ⑨ адрес: номер верный, хранилища нет, оно чужое или запись в архиве — ни слова и ни правки
  ⑩ роль перешла в другой чат — прежний чат слышит об этом одну строку, адрес роли не тронут
  ⑪ чат за двумя ролями — сводка обеих, общий прогон назван один раз, адреса не тронуты
  ⑫ сводка не двигает отметку прочитанного и не подтверждает объявлений
  ⑬ службы нет или она зависла — причина словами, код 0, чат ждёт не дольше срока
  ⑭ guard-all.py ставит отметку прогона в конце; отметка читается той же программой; место занято — причина, а не падение
  ⑮ напечатанные команды чтения исполняются в той же записи

    python bite-session-start.py [--break]       --break — после случаев нарочные поломки в копиях испытуемых файлов

⛔ Живого контура и настоящего хранилища сессий не касается.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале
import mezo_target   # noqa: E402
import mezo_wall     # noqa: E402

PACK = HERE.parent.parent
# Скрипты и схема пакета рядом — судим их; каталог назван средой или пакета рядом нет — судим копию контура
SCHEMAS = [] if os.environ.get("MEZO_SCRIPTS_ROOT") else sorted(
    (PACK / "schema").glob("mezosync_v*.sql"), key=lambda p: int(p.stem.rpartition("_v")[2]))
SCRIPTS = PACK / "scripts" if SCHEMAS else mezo_target.scripts_root()
ME, OTHER, THIRD = "ALPHA", "BETA", "GAMMA"
CHAT, OLD_CHAT, NEW_CHAT = "aaaa-1111", "bbbb-2222", "cccc-3333"
SESSION, STALE = "local_alpha-now", "local_alpha-before"
START = "🧭 MEZO, старт чата"
FEED, SLEEP, CALLS, RUN = "· лента: ", "· лента после долгого сна: ", "· объявлений ждут", "· общий прогон"
STAMP = "%Y-%m-%d %H:%M:%S"

FAILED: list[str] = []
SHOW = True


def case(mark: str, title: str, facts: dict) -> None:
    """facts — «что обязано быть → так ли это»; непрошедшее называется поимённо."""
    lost = [what for what, held in facts.items() if not held]
    if lost:
        FAILED.append(mark)
    if SHOW:
        print(f"{'🔴' if lost else '✅'} {mark} {title}\n   " + (f"НЕТ: {'; '.join(lost)}" if lost else f"сверено: {len(facts)}"))


def ago(hours: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime(STAMP)


class Stand:
    """Контур на стенде: копия скриптов, база по схеме пакета, адрес настоящей службы, подложное хранилище сессий."""

    def __init__(self, root: Path):
        self.root = root
        self.scripts = root / ".mezosync" / "scripts"
        self.db = root / ".mezosync" / "mezosync.db"
        self.store = root / "sessions"
        self.mark = root / ".mezosync" / "local" / "guard-all-last.json"
        shutil.copytree(SCRIPTS, self.scripts, ignore=shutil.ignore_patterns("__pycache__", "bite-*", "wall-origin.txt"))
        mezo_stand.copy_tool(HERE / "signal-templates.py" if (HERE / "signal-templates.py").is_file()
                             else SCRIPTS / "signal-templates.py", root / "vnext-tools")
        self.exe = str(mezo_wall.locate(SCRIPTS / "mezo_wall.py"))
        self.service(self.exe)
        self.build()
        self.seeded = self.db.read_bytes()

    def service(self, exe) -> None:
        for folder in (self.scripts, self.root / "vnext-tools"):
            (folder / "wall-origin.txt").write_text(f"{Path(exe).as_posix()}\n{folder.resolve().as_posix()}\n",
                                                    encoding="utf-8", newline="\n")

    def build(self) -> None:
        if SCHEMAS:
            with closing(sqlite3.connect(self.db)) as con:
                con.executescript(SCHEMAS[-1].read_text(encoding="utf-8"))
        else:
            mezo_stand.empty_db(mezo_paths.live_db(), self.db)
        steps = subprocess.run([sys.executable, "-c", "import schema_step_order as s; print('\\n'.join(s.STEPS))"],
                               cwd=self.scripts, env=self.env(), capture_output=True, text=True, encoding="utf-8").stdout.split()
        for step in steps:
            done = self.run(self.scripts / "migrations" / f"{step}.py", "--db", self.db)
            if done.returncode:
                mezo_stand.refuse(f"шаг схемы {step} на базе стенда ответил кодом {done.returncode}: {done.stderr[-300:]}")
        mezo_stand.strip_wall_guard(self.db)
        mezo_stand.seed_roles(self.db, [ME, OTHER, THIRD])

    def fresh(self) -> None:
        """Роль ALPHA в своём чате, ничего не ждёт: отметка на месте, прогон был только что, адрес верен."""
        self.db.write_bytes(self.seeded)
        self.service(self.exe)
        shutil.rmtree(self.store, ignore_errors=True)
        self.home(ME, "alpha чат [a1]", SESSION, CHAT)
        self.session(SESSION, CHAT, "alpha чат")
        self.ran(0)

    def sql(self, text: str, *values):
        with closing(sqlite3.connect(self.db)) as con:
            rows = con.execute(text, values).fetchall()
            con.commit()
        return rows

    def home(self, role: str, address: str, session: str, chat: str) -> None:
        self.sql("INSERT OR REPLACE INTO role_sessions (role, address, noted_at, noted_by, source, session_id, transcript_id) "
                 "VALUES (?, ?, ?, ?, 'self', ?, ?)", role, address, ago(1), role, session, chat)

    def session(self, number: str, chat: str, title: str, archived: bool = False) -> None:
        self.store.mkdir(exist_ok=True)
        (self.store / f"{number}.json").write_text(json.dumps(
            {"sessionId": number, "cliSessionId": chat, "title": title, "isArchived": archived, "cwd": str(self.root)}), encoding="utf-8")

    def ran(self, hours: float, failed=()) -> None:
        self.mark.parent.mkdir(parents=True, exist_ok=True)
        self.mark.write_text(json.dumps({"at": ago(hours), "chat": "", "total": 48, "failed": list(failed), "unchecked": [],
                                         "skipped": []}), encoding="utf-8")

    def note(self, writer: str = OTHER, to: str = "", kind: str = "to", tags: str | None = None, broadcast: int = 0) -> int:
        with closing(sqlite3.connect(self.db)) as con:
            number = con.execute("INSERT INTO messages (writer_role, body_md, timestamp, tags, broadcast) VALUES (?, 'записка', ?, ?, ?)",
                                 (writer, ago(1), tags, broadcast)).lastrowid
            if to:
                con.execute("INSERT INTO message_addressee (message_id, role, kind) VALUES (?, ?, ?)", (number, to, kind))
            con.commit()
        return number

    def notes(self, count: int, to: str) -> None:
        """Много записок одной правкой: свои через одну, чтобы номера чужих шли с пропусками."""
        with closing(sqlite3.connect(self.db)) as con:
            for _ in range(count):
                con.execute("INSERT INTO messages (writer_role, body_md, timestamp) VALUES (?, 'своя', ?)", (ME, ago(1)))
                number = con.execute("INSERT INTO messages (writer_role, body_md, timestamp) VALUES (?, 'чужая', ?)",
                                     (OTHER, ago(1))).lastrowid
                con.execute("INSERT INTO message_addressee (message_id, role, kind) VALUES (?, ?, 'to')", (number, to))
            con.commit()

    def env(self, **extra) -> dict:
        env = mezo_stand.stand_env(self.root, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", MEZO_SESSION_STORE=str(self.store),
                                   MEZO_ROLE=ME, **extra)
        env.pop("MEZO_SCRIPTS_ROOT", None)
        return env

    def run(self, program, *args, said: str = "", **extra) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(program), *map(str, args)], input=said, env=self.env(**extra), cwd=self.root,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)

    def start(self, chat: str = CHAT, **extra) -> str:
        """Что услышал чат: событие «чат начался» — на вход entry.py."""
        event = {"hook_event_name": "SessionStart", "session_id": chat, "source": "startup", "cwd": str(self.root)}
        done = self.run(self.scripts / "hooks" / "entry.py", said=json.dumps(event), **extra)
        self.code = done.returncode
        out = json.loads(done.stdout or "{}").get("hookSpecificOutput", {})
        return "\n".join(line for line in out.get("additionalContext", "").splitlines())

    def said_command(self, text: str, program: str) -> subprocess.CompletedProcess:
        """Напечатанная команда, исполненная в той же записи: всё после имени программы до знака препинания."""
        found = re.search(rf"python (\S*{re.escape(program)})((?: (?:\"[^\"]*\"|[^\s;,—\"]+))*)", text)
        return self.run(found[1], *shlex.split(found[2])) if found else subprocess.CompletedProcess([], -1, "", "команды нет")

    def address(self) -> tuple:
        return self.sql("SELECT address, session_id, transcript_id FROM role_sessions WHERE role = ?", ME)[0]


def nobody(s: Stand) -> None:
    s.note(to=ME)
    s.session("local_new", NEW_CHAT, "новый чат")
    unknown = s.start(NEW_CHAT)
    s.session(SESSION, NEW_CHAT, "alpha чат")
    (s.store / "local_new.json").unlink()
    cleared = s.start(NEW_CHAT)
    done = s.said_command(cleared, "signal-templates.py")
    case("①", "чат ни за кем не записан — одна строка с командой записи; сессия роли — команда с ролью", {
        "одна строка": len(unknown.splitlines()) == 1 and unknown.startswith(START),
        "роль назначает владелец": "Роль назначает владелец" in unknown and "--role <РОЛЬ>" in unknown,
        "имя и номер сессии чата в команде": '"новый чат [' in unknown and "--session-id local_new" in unknown,
        "чужих дел не названо": "лента" not in unknown,
        "после очистки в команде стоит роль": f"--role {ME} --session-id {SESSION}" in cleared and len(cleared.splitlines()) == 1,
        "команда исполнилась, и чат узнан": done.returncode == 0 and s.start(NEW_CHAT).startswith(f"{START} роли {ME}")})


def quiet(s: Stand) -> None:
    said = s.start()
    case("②", "роль, которой ничего не ждёт, — одна строка", {
        "ровно она": said == f"{START} роли {ME}: ничего не ждёт", "код 0": s.code == 0,
        "номер чата узнан и заглавными": s.start(CHAT.upper()) == said})


def feed(s: Stand) -> None:
    s.note(writer=ME)
    s.note(to=OTHER)
    headers = s.start()
    for arguments in ({"to": ME}, {"to": ME, "kind": "cc"}, {"to": OTHER, "broadcast": 1}, {"to": OTHER, "tags": '["ALL"]'}, {"to": "ВСЕМ"}, {}):
        s.note(**arguments)
    said = s.start()
    s.sql("UPDATE read_cursors SET last_read_id = (SELECT max(id) FROM messages) WHERE reader_role = ?", ME)
    case("③", "лента: чужие записки и сколько читать целиком", {
        "чужое другой роли — не целиком": "чужих записок за отметкой 1, целиком читать 0" in headers,
        "адресованное, копия, объявления и без адресата — целиком": "чужих записок за отметкой 7, целиком читать 6" in said,
        "после отметки строки нет": FEED not in s.start()})


def sleep_bounds(s: Stand) -> None:
    said = {}
    for name, count, to in (("200 целиком", 200, ME), ("201 целиком", 201, ME), ("1000 всего", 1000, OTHER), ("1001 всего", 1001, OTHER)):
        s.fresh()
        s.notes(count, to)
        said[name] = s.start()
    case("④", "долгий сон — больше 200 целиком или больше 1000 всего", {
        **{f"{name} — обычная строка": FEED in said[name] and SLEEP not in said[name] for name in ("200 целиком", "1000 всего")},
        **{f"{name} — долгий сон": SLEEP in said[name] and FEED not in said[name] for name in ("201 целиком", "1001 всего")}})


def pieces(s: Stand) -> None:
    s.notes(231, ME)
    foreign = [row[0] for row in s.sql("SELECT id FROM messages WHERE writer_role <> ? ORDER BY id", ME)]
    said = s.start()
    ranges = [tuple(map(int, x)) for x in re.findall(r"(\d+)–(\d+)", said)]
    taken = [[n for n in foreign if first <= n <= last] for first, last in ranges]
    passed = s.said_command(said, "read-messages.py")
    mark = s.sql("SELECT last_read_id FROM read_cursors WHERE reader_role = ?", ME)[0][0]
    case("⑤", "куски долгого сна: весь долг без последних 20, каждый не больше 50", {
        "вместе — всё, кроме последних 20": [n for piece in taken for n in piece] == foreign[:-20],
        "по 50, последний — остаток": [len(piece) for piece in taken] == [50, 50, 50, 50, 11],
        "счёт кусков назван": "Кусков 5: " in said and "кусков 5, отмечено" in said,
        "напечатанный проход старой части исполнился и оставил ровно 20": passed.returncode == 0 and mark == foreign[-21]})


def broadcasts(s: Stand) -> None:
    mine, acked = s.note(writer=ME, tags='["CTA"]'), s.note(tags='["CTA"]')
    first, second = s.note(tags='["CTA", "FYI"]'), s.note(writer=THIRD, tags='["CTA"]')
    s.note(tags='["FYI"]')
    s.sql("INSERT INTO broadcast_acks (message_id, role, acked_at) VALUES (?, ?, ?)", acked, ME, ago(1))
    s.sql("INSERT INTO broadcast_acks (message_id, role, acked_at) VALUES (?, ?, ?)", first, OTHER, ago(1))
    said = next((line for line in s.start().splitlines() if CALLS in line), "")
    done = s.said_command(said.split("подтверди:")[-1], "read-broadcasts.py")
    case("⑥", "объявления с меткой CTA: только чужие и неподтверждённые, команда исполняется", {
        "две, поимённо": "подтверждения: 2," in said and said.endswith(f"--ack {first} {second}"),
        "своё и подтверждённое не названы": not re.search(rf"--ack.*\b({mine}|{acked})\b", said),
        "команда исполнилась": done.returncode == 0, "после неё строки нет": CALLS not in s.start()})


def general_run(s: Stand) -> None:
    def line() -> str:
        return next((x for x in s.start().splitlines() if RUN in x), "")
    s.ran(23.99)
    day = line()
    s.ran(24.1, ["чистые деревья", "лента"])
    old = line()
    s.ran(30)
    clean = line()
    s.mark.write_text('{"at": "вчера"}', encoding="utf-8")
    spoiled = line()
    s.mark.unlink()
    case("⑦", "общий прогон: нет отметки, свежая, старше суток, испорченная", {
        "суток не прошло — молчит": day == "", "старше суток — час и непрошедшие": "24 ч назад, не прошли 2: чистые деревья, лента" in old,
        "непрошедших не было — сказано": "прошли все" in clean, "испорченная названа": "отметка не читается" in spoiled,
        "отметки нет — сказано": "отметки нет" in line(), "команда названа": "guard-all.py" in old})


def new_number(s: Stand) -> None:
    s.home(ME, "alpha чат [a1]", STALE, CHAT)
    said = s.start()
    written, kept = s.address(), s.sql("SELECT session_id FROM role_sessions_history WHERE role = ? ORDER BY id DESC LIMIT 1", ME)
    again = s.start()
    s.home(ME, "другое имя [a1]", STALE, CHAT)
    named = s.start()
    case("⑧", "чат тот же, номер сессии новый — записан; имя другое — команда", {
        "номер записан, адрес и чат прежние": written == ("alpha чат [a1]", SESSION, CHAT), "сказано об этом": f"записан новый: {SESSION}" in said,
        "прежний номер в истории": kept == [(STALE,)], "второй раз молчит": again == f"{START} роли {ME}: ничего не ждёт",
        "имя другое — запись не тронута": s.address() == ("другое имя [a1]", STALE, CHAT),
        "команда с именем и номером": f'--set-address "alpha чат [' in named and f"--session-id {SESSION}" in named})


def silent_address(s: Stand) -> None:
    empty = f"{START} роли {ME}: ничего не ждёт"
    right = s.start()
    s.home(ME, "alpha чат [a1]", STALE, CHAT)
    foreign = s.start(CLAUDE_CODE_HOST_SESSION_ID="local_nobody")
    s.session(SESSION, CHAT, "alpha чат", archived=True)
    archived = s.start()
    s.session("local_twin-1", CHAT, "alpha чат")
    s.session("local_twin-2", CHAT, "alpha чат")
    twins = s.start()
    shutil.rmtree(s.store)
    case("⑨", "адрес сверить не с чем или он верен — ни слова и ни правки", {
        "номер верный": right == empty, "хранилище чужое": foreign == empty, "запись в архиве": archived == empty,
        "записей две": twins == empty, "хранилища нет": s.start() == empty, "запись не тронута": s.address()[1] == STALE})


def moved(s: Stand) -> None:
    s.sql("INSERT INTO role_sessions_history (role, address, noted_at, noted_by, source, session_id, transcript_id, superseded_at) "
          "VALUES (?, 'alpha чат [a0]', ?, ?, 'self', ?, ?, ?)", ME, ago(9), ME, STALE, OLD_CHAT, ago(8))
    s.session(STALE, OLD_CHAT, "alpha чат")
    s.note(to=ME)
    said = s.start(OLD_CHAT)
    case("⑩", "роль перешла в другой чат — прежний слышит одну строку", {
        "одна строка, новый чат назван": len(said.splitlines()) == 1 and "теперь она записана за чатом «alpha чат [a1]»" in said,
        "без слова владельца не работать": "только по слову владельца" in said, "адрес роли не тронут": s.address()[1:] == (SESSION, CHAT)})


def two_roles(s: Stand) -> None:
    s.home(OTHER, "beta чат [b1]", STALE, CHAT)
    s.note(writer=THIRD, to=OTHER)
    s.mark.unlink()
    said = s.start()
    case("⑪", "чат за двумя ролями — сводка обеих", {
        "сказано, что их две": f"сразу за ролями {ME}, {OTHER}" in said, "сводка каждой": all(f"{START} роли {r}: " in said for r in (ME, OTHER)),
        "общий прогон — один раз": said.count(RUN) == 1, "адреса не тронуты": s.sql("SELECT count(*) FROM role_sessions_history")[0][0] == 0
        and s.sql("SELECT session_id FROM role_sessions WHERE role = ?", OTHER) == [(STALE,)]})


def untouched(s: Stand) -> None:
    s.note(to=ME)
    s.note(tags='["CTA"]')
    watched = [f"SELECT * FROM {t} ORDER BY 1, 2" for t in ("read_cursors", "broadcast_acks", "role_sessions", "messages", "chat_seen")]
    before = [s.sql(q) for q in watched]
    said = s.start()
    case("⑫", "сводка не двигает отметку прочитанного и не подтверждает объявлений", {
        "сводка была": FEED in said and CALLS in said, "таблицы те же": [s.sql(q) for q in watched] == before})


def no_service(s: Stand) -> None:
    s.service(s.root / "нет-такой-службы.exe")
    absent, code = s.start(), s.code
    s.service(sys.executable)           # отвечает «службой», которая молчит: файл read ждёт ввода и не пишет ничего
    (s.root / "read").write_text("import sys\nsys.stdin.buffer.read()\n", encoding="utf-8")
    began = time.monotonic()
    hung, spent = s.start(), time.monotonic() - began
    (s.root / "read").unlink()
    case("⑬", "службы нет или она зависла — причина словами, чат ждёт не дольше срока", {
        "нет службы — причина": absent.startswith(f"{START}: ") and "не снят" in absent and "ничего не ждёт" not in absent, "код 0": code == 0 == s.code,
        "зависла — причина": "не снят" in hung and "ничего не ждёт" not in hung, f"не дольше 10 с (вышло {spent:.1f})": spent < 10})


def mark_of_run(s: Stand) -> None:
    probe = s.root / "probe.py"
    probe.write_text("import json, sys\nsys.path.insert(0, sys.argv[1])\nimport last_run\n"
                     "print(json.dumps([last_run.write(sys.argv[2], 3, ['а'], ['б'], {'в'}), *last_run.read(sys.argv[2])]))\n", encoding="utf-8")
    refused, mark, trouble = json.loads(s.run(probe, s.scripts, s.db, CLAUDE_CODE_SESSION_ID="ЧАТ-1").stdout)
    left = [p.name for p in s.mark.parent.iterdir() if p.name.endswith(".tmp")]
    s.mark.unlink()
    s.mark.mkdir()                      # место отметки занято каталогом — записать нельзя
    busy, _mark, unread = json.loads(s.run(probe, s.scripts, s.db).stdout or '["", null, ""]')
    s.mark.rmdir()
    tail = (s.scripts / "guard-all.py").read_text(encoding="utf-8").rsplit("last_run.write(", 1)
    case("⑭", "отметка прогона: записана целиком, читается, отказ — словами", {
        "записана и прочитана": not refused and not trouble and {k: v for k, v in mark.items() if k != "at"} == {
            "chat": "чат-1", "total": 3, "failed": ["а"], "unchecked": ["б"], "skipped": ["в"]},
        "час — сейчас": mark and abs((datetime.now(timezone.utc) - datetime.strptime(mark["at"], STAMP).replace(tzinfo=timezone.utc))
                                     .total_seconds()) < 60,
        "черновиков не осталось": not left, "место занято — причина, и чтение её называет": bool(busy) and bool(unread),
        "guard-all.py пишет её последней перед выходом": len(tail) == 2 and "sys.exit(1 if bad else 0)" in tail[1]})


def commands(s: Stand) -> None:
    s.note(to=ME)
    said = s.start()
    read = s.said_command(said, "read-messages.py")
    s.notes(201, ME)
    long = s.start()
    order = s.run(s.scripts / "set-rule.py", "--key", "full-scan-every-tick", "--annex")
    case("⑮", "напечатанные команды чтения исполняются", {
        "лента прочитана": read.returncode == 0 and "записка" in read.stdout, "правило с порядком названо": "--key full-scan-every-tick --annex" in long,
        "set-rule.py знает этот ключ": "unrecognized" not in order.stderr and order.returncode in (0, 1)})


CASES = {"①": nobody, "②": quiet, "③": feed, "④": sleep_bounds, "⑤": pieces, "⑥": broadcasts, "⑦": general_run, "⑧": new_number,
         "⑨": silent_address, "⑩": moved, "⑪": two_roles, "⑫": untouched, "⑬": no_service, "⑭": mark_of_run, "⑮": commands}

HANDLER, MARK, ENTRY = "hooks/session_start.py", "last_run.py", "guard-all.py"
# что сломано · файл · образец · замена · случай, который обязан не пройти
BREAKS = (
    ("незаписанному чату показаны дела первой роли", HANDLER, "        if not roles:\n", "        roles = roles or [min(home)]\n        if not roles:\n", "①"),
    ("после очистки роль в команде не названа", HANDLER, "    if len(known) == 1:", "    if len(known) == 2:", "①"),
    ("номер чата сверяется с регистром", HANDLER, ".strip().lower()\n    if not chat", ".strip()\n    if not chat", "②"),
    ("целиком читать — весь долг", HANDLER, "целиком читать {whole} — {read}", "целиком читать {notes} — {read}", "③"),
    ("порог целиком — с 200", HANDLER, "whole <= WHOLE_MANY", "whole < WHOLE_MANY", "④"),
    ("порог всего долга — с 1000", HANDLER, "notes <= DEBT_MANY", "notes < DEBT_MANY", "④"),
    ("порог целиком забыт", HANDLER, "whole <= WHOLE_MANY and ", "", "④"),
    ("порог всего долга забыт", HANDLER, " and notes <= DEBT_MANY", "", "④"),
    ("последние записки тоже розданы", HANDLER, "piece=PIECE, tail=TAIL", "piece=PIECE, tail=0", "⑤"),
    ("кусок больше обещанного", HANDLER, "PIECE, TAIL = 50, 20", "PIECE, TAIL = 60, 20", "⑤"),
    ("предел прохода забывает свои записки", HANDLER, "--limit {pieces[-1][2]}", "--limit {notes - TAIL}", "⑤"),
    ("команда подтверждения без номеров", HANDLER, " --ack {' '.join(str(row[0]) for row in waiting)}", "", "⑥"),
    ("прогон суточной давности уже назван", HANDLER, "RUN_STALE_H = 24", "RUN_STALE_H = 23", "⑦"),
    ("прогон старше суток не назван", HANDLER, "RUN_STALE_H = 24", "RUN_STALE_H = 48", "⑦"),
    ("испорченная отметка молчит", HANDLER, "    if trouble:\n", "    if trouble:\n        return []\n", "⑦"),
    ("непрошедшие не названы", HANDLER, "{age:.0f} ч назад{failed}", "{age:.0f} ч назад", "⑦"),
    ("другое имя переписано молча", HANDLER, 'if (session.title or "") != name:', "if False:", "⑧"),
    ("номер сессии не записан", HANDLER, "    con.mark(", "    (lambda *a, **k: None)(", "⑧"),
    ("чужое хранилище принято за своё", HANDLER, "mezo_sessions.trusted(mezo_sessions.read_store())", "mezo_sessions.read_store()", "⑨"),
    ("архивная запись принята за живую", HANDLER, " and not s.archived]", "]", "⑨"),
    ("из двух записей взята первая", HANDLER, "here[0] if len(here) == 1", "here[0] if here", "⑨"),
    ("прежний чат роли считается её чатом", HANDLER, '.strip().lower() != chat:', '.strip().lower() == "":', "⑩"),
    ("о двух ролях не сказано", HANDLER, "if len(roles) > 1:", "if len(roles) > 2:", "⑪"),
    ("общий прогон назван каждой роли", HANDLER, "            if role == roles[0]:\n", "            if True:\n", "⑪"),
    ("у двух ролей адрес правится", HANDLER, "            if len(roles) == 1:\n", "            if True:\n", "⑪"),
    ("сводка сама подтверждает объявления", HANDLER, "    waiting = con.named(\"feed-calls-waiting\", role=role).fetchall()\n",
     "    waiting = con.named(\"feed-calls-waiting\", role=role).fetchall()\n    con.execute(\"DELETE FROM chat_seen\")\n", "⑫"),
    ("зависшую службу ждут без срока", HANDLER, "done.wait(LIMIT_S)", "done.wait(60)", "⑬"),
    ("без службы чат слышит «ничего не ждёт»", HANDLER, 'f"🧭 MEZO, старт чата: сводка не снята — {e}"', '"🧭 MEZO, старт чата: ничего не ждёт"', "⑬"),
    ("отказ записи отметки роняет прогон", MARK, "    except OSError as error:\n        draft", "    except ZeroDivisionError as error:\n        draft", "⑭"),
    ("непрошедшие в отметку не попали", MARK, '"failed": list(failed)', '"failed": []', "⑭"),
    ("общий прогон отметки не ставит", ENTRY, "    refused = last_run.write(DB, len(RESULTS), bad,", "    refused = (lambda *a: '')(DB, len(RESULTS), bad,", "⑭"),
    ("ключ приложения в команде неверен", HANDLER, "--annex, раздел", "--приложение, раздел", "⑮"),
)


def judge(stand: Stand, marks) -> list[str]:
    FAILED.clear()
    for mark in marks:
        stand.fresh()
        CASES[mark](stand)
    return list(FAILED)


def broken(stand: Stand, name: str, sample: str, change: str, mark: str) -> tuple[bool, str]:
    """Поломка в копии: случай обязан её заметить, а не упасть вместе с ней."""
    target = stand.scripts / name
    whole = target.read_bytes()
    text = whole.decode("utf-8").replace("\r\n", "\n")
    if text.count(sample) != 1:
        return False, f"образец стоит {text.count(sample)} раз вместо одного — ломать нечего"
    target.write_text(text.replace(sample, change), encoding="utf-8", newline="\n")
    try:
        return judge(stand, [mark]) == [mark], f"случай {mark}"
    except Exception as error:      # noqa: BLE001 — падение приёмки поломку не доказывает
        return False, f"случай {mark} упал: {type(error).__name__}: {error}"
    finally:
        target.write_bytes(whole)


def main() -> int:
    global SHOW
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки в копиях")
    chosen = options.parse_args()
    stand = Stand(mezo_stand.new("bite-session-start-"))
    failed = judge(stand, CASES)
    missed = []
    if chosen.broken and not failed:
        SHOW = False
        print("\n── нарочные поломки: каждую обязан заметить свой случай")
        for what, name, sample, change, mark in BREAKS:
            caught, detail = broken(stand, name, sample, change, mark)
            print(f"{'✅' if caught else '🔴'} {what} — {'поймана' if caught else 'НЕ ПОЙМАНА'}: {detail}")
            missed += [] if caught else [what]
    print(f"\nИТОГ: случаев {len(CASES)}, не прошли {len(failed)}" + (f": {' '.join(failed)}" if failed else "")
          + (f"; поломок {len(BREAKS)}, не поймано {len(missed)}" if chosen.broken and not failed else ""))
    return mezo_stand.finish(1 if failed or missed else 0)


if __name__ == "__main__":
    sys.exit(main())
