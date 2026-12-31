#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ПРИЁМКА: открытый чат сразу видит, что ждёт его роль, и команды в этой сводке исполнимы как напечатаны.

Испытуются scripts/hooks/session_start.py, scripts/last_run.py и scripts/drafts_cleanup.py на стенде: база по схеме пакета, настоящая служба, подложное
хранилище сессий. Обработчик зовётся через entry.py, как его зовёт Claude Code.

  ① чат ни за кем не записан — одна строка с командой записи и ничего о чужих делах; без слова владельца команда не
     исполнится, со словом записывает; чат очищен, сессия та же, что у роли, — команда с ролью и сводка роли
  ② роль, которой ничего не ждёт, — одна строка «ничего не ждёт» с часом и командой сводки; помощнику — ни слова
  ③ лента: чужие записки за отметкой и сколько из них читать целиком — адресованное, копия, объявление и записка без адресата;
     своё не в счёт; число то же, что у сводки непрочитанного
  ④ долгий сон — больше 200 целиком или больше 1000 всего; ровно 200 и ровно 1000 — ещё обычная строка
  ⑤ куски долгого сна: вместе — весь долг без последних 20, без повторов, по 50, а помощников не больше 10;
     предел в команде считает и свои записки: чужих после прохода остаётся ровно 20
  ⑥ объявления с меткой CTA: только чужие и неподтверждённые; напечатанная команда подтверждения исполняется, и строка уходит
  ⑦ общий прогон: отметки нет · 24 ч назад — молчит · старше суток — сказано, с непрошедшими и снятыми · отметка испорчена — сказано;
     чужая отметка за свою не принята
  ⑧ адрес: чат тот же, номер сессии новый — записан, прежний в истории; имя другое — команда, запись не тронута
  ⑨ адрес: номер верный, хранилища нет, оно чужое или запись в архиве — ни слова и ни правки; записей две — названы обе, а если
     приложение называет идущую сессию — взята она
  ⑩ роль перешла в другой чат — прежний чат слышит об этом одну строку, адрес роли не тронут
  ⑪ чат за двумя ролями — сводка обеих, у каждой своя отметка прогона, адреса не тронуты
  ⑫ сводка не двигает отметку прочитанного, не подтверждает объявлений и не отмечает общий прогон
  ⑬ службы нет или она зависла — причина словами, код 0, чат ждёт не дольше срока; что успело прийти, он видит
  ⑭ конец guard-all.py ставит отметку прогона; отметка читается той же программой; место занято — причина, а не падение
  ⑮ напечатанные команды чтения исполняются в той же записи
  ⑯ уборка черновиков начинается сама: свод несёт оба правила, чат записан за одной ролью, с прошлой прошло больше суток; старт
     чата её не ждёт, из двух стартов разом убирает один
  ⑰ итог уборки доходит до своего чата со следующим сообщением человека: перенесённое, отказ, падение — с папкой; нечего
     убирать или отказ прежний — молчит; оборванная уборка названа один раз
  ⑱ настоящая scratch-folders.py: старое уехало в подменную корзину, свежее осталось; папка не больше порога — не тронута
  ⑲ закрытая карточка (done, failed) называет временные каталоги, сохранённые проверками этого чата больше часа назад;
     напечатанная команда уносит в корзину только их. Подсказка о приёмщике — полная команда, она исполняется как напечатана
  ⑳ сводка роли называет объявления без подтверждения всем, а папки закрытых чатов — только координатору
  ㉑ отметка уборки в этот миг занята другим процессом (так бывает в Windows) — запись и чтение повторяются, итог не теряется
  ㉒ сам стенд: следующий случай не видит записок прошлого, даже если соединение с базой ещё открыто и записка лежит в журнале WAL

    python bite-session-start.py [--break]       --break — после случаев нарочные поломки в копиях испытуемых файлов

⛔ Живого контура и настоящего хранилища сессий не касается.
"""
from __future__ import annotations

import argparse
import importlib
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

hour_kit = importlib.import_module("bite-owner-word-hour")      # строки записей чата

PACK = HERE.parent.parent
# Скрипты и схема пакета рядом — судим их; каталог назван средой или пакета рядом нет — судим копию контура
SCHEMAS = [] if os.environ.get("MEZO_SCRIPTS_ROOT") else sorted(
    (PACK / "schema").glob("mezosync_v*.sql"), key=lambda p: int(p.stem.rpartition("_v")[2]))
SCRIPTS = PACK / "scripts" if SCHEMAS else mezo_target.scripts_root()
ME, OTHER, THIRD = "ALPHA", "BETA", "GAMMA"
CHAT, OLD_CHAT, NEW_CHAT = (f"{letter * 8}-1111-4111-8111-{letter * 12}" for letter in "abc")
SESSION, STALE = "local_alpha-now", "local_alpha-before"
START = "🧭 MEZO, старт чата"
HEAD = r" \(на (\d\d:\d\d) UTC, сводка — (python \S+ --role \w+)\)"
FEED, SLEEP, CALLS, RUN = "· лента: ", "· лента после долгого сна: ", "· объявлений ждут", "· общий прогон"
STAMP = "%Y-%m-%d %H:%M:%S"

FAILED: list[str] = []
HEARD: list[str] = []      # что услышал чат в этом случае: печатается, когда случай не прошёл
SHOW = True


def case(mark: str, title: str, facts: dict) -> None:
    """facts — «что обязано быть → так ли это»; непрошедшее называется поимённо."""
    lost = [what for what, held in facts.items() if not held]
    if lost:
        FAILED.append(mark)
    if SHOW:
        print(f"{'🔴' if lost else '✅'} {mark} {title}\n   " + (f"НЕТ: {'; '.join(lost)}" if lost else f"сверено: {len(facts)}"))
        for text in dict.fromkeys(HEARD if lost else ()):
            print(f"   чат слышал: {text[:400]!r}{f' … всего знаков {len(text)}' if len(text) > 400 else ''}")


def ago(hours: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime(STAMP)


class Stand:
    """Контур на стенде: копия скриптов, база по схеме пакета, адрес настоящей службы, подложное хранилище сессий."""

    def __init__(self, root: Path):
        self.root = root
        self.scripts = root / ".mezosync" / "scripts"
        self.db = root / ".mezosync" / "mezosync.db"
        self.store = root / "sessions"
        self.mark = root / ".mezosync" / "local" / f"guard-all-last.{ME}.json"
        shutil.copytree(SCRIPTS, self.scripts, ignore=shutil.ignore_patterns("__pycache__", "bite-*", "wall-origin.txt"))
        for tool in ("signal-templates.py", "scratch-folders.py", "janitor-stands.py", "check-owner-word-hour.py", "find-owner-word.py"):
            mezo_stand.copy_tool(HERE / tool if (HERE / tool).is_file() else SCRIPTS / tool, root / "vnext-tools")
        self.cleaner = root / "vnext-tools" / "scratch-folders.py"
        self.marks, self.state = root / ".mezosync" / "local" / "drafts-cleanup", root / ".mezosync" / ".hook-state"
        self.exe = str(mezo_wall.locate(SCRIPTS / "mezo_wall.py"))
        self.service(self.exe)
        self.build()
        self.seed = mezo_stand.snapshot_db(self.db, root / "seed.db")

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
        mezo_stand.snapshot_db(self.seed, self.db)      # не байтами файла: рядом остался бы журнал WAL с записками прошлого случая
        self.service(self.exe)
        for folder in (self.store, self.marks, self.state):
            mezo_stand.remove_tree(folder)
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

    def ran(self, hours: float, failed=(), **more) -> None:
        self.mark.parent.mkdir(parents=True, exist_ok=True)
        self.mark.write_text(json.dumps({"at": ago(hours), "chat": "", "total": 48, "failed": list(failed), "unchecked": [],
                                         "skipped": [], **more}), encoding="utf-8")

    def note(self, writer: str = OTHER, to: str = "", kind: str = "to", tags: str | None = None, broadcast: int = 0, hours: float = 1) -> int:
        with closing(sqlite3.connect(self.db)) as con:
            number = con.execute("INSERT INTO messages (writer_role, body_md, timestamp, tags, broadcast) VALUES (?, 'записка', ?, ?, ?)",
                                 (writer, ago(hours), tags, broadcast)).lastrowid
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
        env = mezo_stand.stand_env(self.root, **{
            "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1", "MEZO_SESSION_STORE": str(self.store), "MEZO_ROLE": ME,
            "MEZO_SCRATCH_ROOT": str(self.root / "scratch"), "MEZO_TRASH_DIR": str(self.root / "trash"),
            "USERPROFILE": str(self.root / "home"), "HOME": str(self.root / "home"), **extra})      # здесь ищут записи чатов
        env.pop("MEZO_SCRIPTS_ROOT", None)
        return env

    def run(self, program, *args, said: str = "", **extra) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(program), *map(str, args)], input=said, env=self.env(**extra), cwd=self.root,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)

    def start(self, chat: str = CHAT, name: str = "SessionStart", more: dict | None = None, **extra) -> str:
        """Что услышал чат: событие — на вход entry.py. Час и команда сводки в заголовке — в self.heads, а не в ответе."""
        event = {"hook_event_name": name, "session_id": chat, "source": "startup", "cwd": str(self.root), **(more or {})}
        done = self.run(self.scripts / "hooks" / "entry.py", said=json.dumps(event), **extra)
        self.code = done.returncode
        said = json.loads(done.stdout or "{}").get("hookSpecificOutput", {}).get("additionalContext", "")
        self.heads = re.findall(HEAD, said)
        HEARD.append(re.sub(HEAD, "", said))
        return HEARD[-1]

    def said_command(self, text: str, program: str, **extra) -> subprocess.CompletedProcess:
        """Напечатанная команда, исполненная в той же записи: всё после имени программы до знака препинания."""
        found = re.search(rf"python \"?(\S*{re.escape(program)})\"?((?: (?:\"[^\"]*\"|[^\s;,—\"]+))*)", text)
        return self.run(found[1], *shlex.split(found[2].replace("\\", "/")), **extra) if found else subprocess.CompletedProcess([], -1, "", "команды нет")

    def address(self) -> tuple:
        return self.sql("SELECT address, session_id, transcript_id FROM role_sessions WHERE role = ?", ME)[0]


def nobody(s: Stand) -> None:
    s.note(to=ME)
    s.session("local_new", NEW_CHAT, "новый чат")
    unknown = s.start(NEW_CHAT)
    (s.store / "local_new.json").unlink()
    before = s.address()
    beside = s.start(NEW_CHAT, CLAUDE_CODE_HOST_SESSION_ID=SESSION)
    early = s.start(NEW_CHAT, more={"source": "clear"}, CLAUDE_CODE_HOST_SESSION_ID=SESSION)
    s.session(SESSION, NEW_CHAT, "alpha чат")
    cleared = s.start(NEW_CHAT, more={"source": "clear"})
    unwritten = s.address() == before
    done = s.said_command(cleared, "signal-templates.py")
    recorded = s.start(NEW_CHAT)

    def take(*more, number=("--session-id", "local_new")) -> subprocess.CompletedProcess:
        return s.run(s.root / "vnext-tools" / "signal-templates.py", "--role", ME, "--set-address", "новый чат [a1b2c3]", *number, *more,
                     CLAUDE_CODE_SESSION_ID=NEW_CHAT)

    def anew() -> tuple:
        s.fresh()
        s.session("local_new", NEW_CHAT, "новый чат")
        return s.address()
    anew()
    asked, answered = (datetime.now(timezone.utc) - timedelta(minutes=m) for m in (40, 30))
    said, hour = f"«ты — {ME}»", f"{answered:%Y-%m-%d %H:%M} UTC"
    unrecorded, before = take("--owner-word", f"{said} {hour}"), anew()
    hour_kit.chats(s.root, opened=s.root.resolve(), alpha=hour_kit.window(asked, answered, f"ты — {ME}"))
    alone, by_owner, unsaid = take(), take("--source", "owner"), take("--owner-word", f"«бери роль {ME}» {hour}")
    short, wrong_hour = take(number=()), take("--owner-word", f"{said} {asked:%Y-%m-%d %H:%M} UTC")
    signs = take("--owner-word", f"чат {ME} {hour}, «+»")
    kept = s.address() == before
    ready, before = take("--owner-word", f"чат {ME} {hour}, {said}"), anew()
    reason, before = take("--owner-word", f"«бери роль {ME}» {hour}", "--word-hour-reason", "сказано голосом"), anew()
    filled = {"<РОЛЬ>": ME, "<различитель из ListAgents>": "a1b2c3", "«<его слова>» <ГГГГ-ММ-ДД ЧЧ:ММ> UTC": f"{said} {hour}"}
    printed = re.sub("|".join(map(re.escape, filled)), lambda blank: filled[blank[0]], unknown)
    word = s.said_command(printed, "signal-templates.py", CLAUDE_CODE_SESSION_ID=NEW_CHAT)
    written = s.address()
    s.session("local_beta-now", OLD_CHAT, "beta чат")
    listed = s.run(s.root / "vnext-tools" / "signal-templates.py", "--role", OTHER, "--set-address", "beta чат [b1b2b3]", "--source", "listing",
                   CLAUDE_CODE_SESSION_ID=NEW_CHAT)
    newcomer = s.run(s.scripts / "role-prompts.py", "--role", THIRD, "--no-prompt-file", CLAUDE_CODE_SESSION_ID=NEW_CHAT)
    s.sql("DELETE FROM role_sessions")
    unhomed = take()
    homeless = s.sql("SELECT count(*) FROM role_sessions") == [(0,)]
    case("①", "чат ни за кем не записан — одна строка с командой записи; сессия роли — команда с ролью", {
        "одна строка": len(unknown.splitlines()) == 1 and unknown.startswith(START),
        "роль назначает владелец": "Роль назначает владелец" in unknown and "--role <РОЛЬ>" in unknown and "--owner-word" in unknown,
        "без его слова чат роль не берёт": alone.returncode == by_owner.returncode == 2 and kept and "Роль чату назначает владелец" in alone.stdout,
        "в отказе — форма ключа, с датой и часом": '--owner-word "«' in alone.stdout and '» ГГГГ-ММ-ДД ЧЧ:ММ UTC"' in alone.stdout,
        "в тексте для нового чата — тоже": newcomer.returncode == 0 and '--owner-word "«' in newcomer.stdout,
        "и без номера сессии в команде — тоже отказ": short.returncode == 2 and "Роль чату назначает владелец" in short.stdout,
        "слова, которых в записи чата нет, не приняты": unsaid.returncode == 2,
        "ответ из одних знаков сверить нечем — просит причину": signs.returncode == 2 and "--word-hour-reason" in signs.stdout,
        "строка, которую программа печатает после ответа в окне, годится целиком": ready.returncode == 0,
        "с причиной — приняты, она названа": reason.returncode == 0 and "сказано голосом" in reason.stdout,
        "час вопроса вместо часа ответа — отказ с верным часом": wrong_hour.returncode == 2 and f"{answered:%H:%M}" in wrong_hour.stdout,
        "записей чатов нет — предупреждение, а не отказ": unrecorded.returncode == 0 and "⚠️" in unrecorded.stdout,
        "роль ещё ни за кем — тоже по слову": unhomed.returncode == 2 and homeless and "ещё ни за каким чатом не записана" in unhomed.stdout,
        "со словом — записан, той самой напечатанной командой": word.returncode == 0 and written == ("новый чат [a1b2c3]", "local_new", NEW_CHAT),
        "адрес соседа из перечня сессий — без слова": listed.returncode == 0,
        "имя и номер сессии чата в команде": '"новый чат [' in unknown and "--session-id local_new" in unknown,
        "чужих дел не названо": "лента" not in unknown,
        "после очистки в команде стоит роль": f"--role {ME} --session-id {SESSION}" in cleared and unwritten,
        "и приходит её сводка": f"{START} роли {ME}: ждёт —" in cleared and FEED in cleared,
        "приложение ещё помнит прежний разговор — то же": early == cleared,
        "чат, который не чистили, рядом с сессией роли — ничей": "--role <РОЛЬ>" in beside and FEED not in beside,
        "команда исполнилась, и чат узнан": done.returncode == 0 and recorded.startswith(f"{START} роли {ME}")})


def quiet(s: Stand) -> None:
    said = s.start()
    heads, now = s.heads, datetime.now(timezone.utc)
    brief = s.said_command(heads[0][1] if heads else "", "role-brief.py")
    s.note(to=ME)
    helper = s.start(more={"agent_id": "a1"})
    s.sql("UPDATE read_cursors SET last_read_id = (SELECT max(id) FROM messages) WHERE reader_role = ?", ME)
    case("②", "роль, которой ничего не ждёт, — одна строка", {
        "час — сейчас": bool(heads) and heads[0][0] in {f"{now - timedelta(minutes=m):%H:%M}" for m in (0, 1)},
        "команда сводки исполнилась": brief.returncode == 0 and ME in brief.stdout, "помощнику — ни слова": helper == "",
        "ровно она": said == f"{START} роли {ME}: ничего не ждёт", "код 0": s.code == 0,
        "номер чата узнан и заглавными": s.start(CHAT.upper()) == said})


def feed(s: Stand) -> None:
    s.note(writer=ME)
    s.note(to=OTHER)
    headers = s.start()
    for arguments in ({"to": ME}, {"to": ME, "kind": "cc"}, {"to": OTHER, "broadcast": 1}, {"to": OTHER, "tags": '["ALL"]'}, {"to": "ВСЕМ"}, {}):
        s.note(**arguments)
    said, digest = s.start(), s.start(name="UserPromptSubmit")
    s.sql("UPDATE read_cursors SET last_read_id = (SELECT max(id) FROM messages) WHERE reader_role = ?", ME)
    case("③", "лента: чужие записки и сколько читать целиком", {
        "число то же, что у сводки непрочитанного": re.search(rf"{ME}\D+7\b", digest) is not None,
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
        **{f"{name} — долгий сон": SLEEP in said[name] and FEED not in said[name] for name in ("201 целиком", "1001 всего")},
        "чужое другой роли и тогда не целиком": "отметкой 1001, целиком читать 0." in said["1001 всего"]})


def pieces(s: Stand) -> None:
    counts = {}
    for count in (520, 521, 1500):
        s.fresh()
        s.notes(count, ME)
        counts[count] = [int(b) - int(a) for a, b in re.findall(r"(\d+)–(\d+)", s.start())]
    s.fresh()
    s.notes(231, ME)
    foreign = [row[0] for row in s.sql("SELECT id FROM messages WHERE writer_role <> ? ORDER BY id", ME)]
    said = s.start()
    ranges = [tuple(map(int, x)) for x in re.findall(r"(\d+)–(\d+)", said)]
    taken = [[n for n in foreign if first <= n <= last] for first, last in ranges]
    passed = s.said_command(said, "read-messages.py")
    mark = s.sql("SELECT last_read_id FROM read_cursors WHERE reader_role = ?", ME)[0][0]
    rest = s.said_command(said.rpartition(", и ")[2], "read-messages.py")
    case("⑤", "куски долгого сна: весь долг без последних 20, по 50, помощников не больше 10", {
        "помощников не больше 10": [len(counts[n]) for n in (520, 521, 1500)] == [10, 10, 10],
        "вместе — всё, кроме последних 20": [n for piece in taken for n in piece] == foreign[:-20],
        "по 50, последний — остаток": [len(piece) for piece in taken] == [50, 50, 50, 50, 11],
        "последние 20 роль читает сама — сказано, и команда их даёт": "последние 20 прочти сама" in said and rest.returncode == 0
        and rest.stdout.count("чужая") == 20,
        "счёт кусков назван": "Кусков 5: " in said and "кусков 5, отмечено" in said,
        "напечатанный проход старой части исполнился и оставил ровно 20": passed.returncode == 0 and mark == foreign[-21]})


def broadcasts(s: Stand) -> None:
    mine, acked = s.note(writer=ME, tags='["CTA"]'), s.note(tags='["CTA"]')
    first, second = s.note(tags='["CTA", "FYI"]', hours=5), s.note(writer=THIRD, tags='["CTA"]')
    s.note(tags='["FYI"]')
    earliest = s.sql("SELECT timestamp FROM messages WHERE id = ?", first)[0][0][:16]
    s.sql("INSERT INTO broadcast_acks (message_id, role, acked_at) VALUES (?, ?, ?)", acked, ME, ago(1))
    s.sql("INSERT INTO broadcast_acks (message_id, role, acked_at) VALUES (?, ?, ?)", first, OTHER, ago(1))
    said = next((line for line in s.start().splitlines() if CALLS in line), "")
    read = s.said_command(said.partition("прочти: ")[2], "read-broadcasts.py")
    done = s.said_command(said.split("подтверди:")[-1], "read-broadcasts.py")
    case("⑥", "объявления с меткой CTA: только чужие и неподтверждённые, команда исполняется", {
        "две, поимённо": "подтверждения: 2," in said and said.endswith(f"--ack {first} {second}"),
        "час самого раннего": f"самое раннее от {earliest} UTC" in said, "команда чтения исполнилась": read.returncode == 0 and "записка" in read.stdout,
        "своё и подтверждённое не названы": not re.search(rf"--ack.*\b({mine}|{acked})\b", said),
        "команда исполнилась": done.returncode == 0, "после неё строки нет": CALLS not in s.start()})


def general_run(s: Stand) -> None:
    def line() -> str:
        return next((x for x in s.start().splitlines() if RUN in x), "")
    s.ran(23.99)
    day = line()
    s.ran(24.1, ["чистые деревья", "лента"])
    old, at = line(), json.loads(s.mark.read_text(encoding="utf-8"))["at"][:16]
    s.ran(30)
    clean = line()
    s.ran(30, unchecked=["адреса"], skipped=["лента", "вид"])
    partly = line()
    s.mark.write_text('{"at": "вчера"}', encoding="utf-8")
    spoiled = line()
    s.mark.rename(s.mark.with_name(f"guard-all-last.{OTHER}.json"))
    s.mark.with_name(f"guard-all-last.{OTHER}.json").write_text(json.dumps({"at": ago(1), "total": 48, "failed": []}), encoding="utf-8")
    foreign = line()
    s.mark.with_name(f"guard-all-last.{OTHER}.json").unlink()
    absent = line()
    named = [Path(x.rpartition(" — python ")[2]) for x in (old, partly, spoiled, absent)]   # на Windows путь бывает и коротким: сличаем файл
    case("⑦", "общий прогон: нет отметки, свежая, старше суток, испорченная", {
        "суток не прошло — молчит": day == "", "старше суток — час и непрошедшие": "24 ч назад, не прошли 2: чистые деревья, лента" in old,
        "сам час прогона": f"был {at} UTC, " in old,
        "непрошедших не было — сказано": "прошли все" in clean, "испорченная названа": "отметка не читается" in spoiled,
        "прошли не все — сказано, чего не проверили": "служба не ответила у 1: адреса; сняты ключом --skip 2: лента, вид" in partly
        and "прошли все" not in partly,
        "чужая за свою не принята": "твоей отметки нет" in foreign,
        "отметки нет — сказано": "твоей отметки нет" in absent,
        "команда названа всегда": all(p.is_absolute() and p.is_file() and p.samefile(s.scripts / "guard-all.py") for p in named)})


def new_number(s: Stand) -> None:
    s.home(ME, "alpha чат [a1]", STALE, CHAT)
    said = s.start()
    written, kept = s.address(), s.sql("SELECT session_id FROM role_sessions_history WHERE role = ? ORDER BY id DESC LIMIT 1", ME)
    again = s.start()
    s.home(ME, "другое имя [a1]", STALE, CHAT)
    named, untouched_row = s.start(), s.address()
    done = s.said_command(named.replace("<различитель из ListAgents>", "a1b2c3"), "signal-templates.py", CLAUDE_CODE_SESSION_ID=CHAT)
    case("⑧", "чат тот же, номер сессии новый — записан; имя другое — команда", {
        "номер записан, адрес и чат прежние": written == ("alpha чат [a1]", SESSION, CHAT), "сказано об этом": f"был {STALE}, стал {SESSION}" in said,
        "прежний номер в истории": kept == [(STALE,)], "второй раз молчит": again == f"{START} роли {ME}: ничего не ждёт",
        "имя другое — запись не тронута": untouched_row == ("другое имя [a1]", STALE, CHAT),
        "команда исполняется без слова владельца: чат свой": done.returncode == 0 and s.address()[1:] == (SESSION, CHAT)
        and s.address()[0] == "alpha чат [a1b2c3]",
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
    kept = s.address()[1] == STALE
    s.start(CLAUDE_CODE_HOST_SESSION_ID="local_twin-2")
    chosen = s.address()[1]
    s.home(ME, "alpha чат [a1]", STALE, CHAT)
    mezo_stand.remove_tree(s.store)
    case("⑨", "адрес сверить не с чем или он верен — ни слова и ни правки", {
        "номер верный": right == empty, "хранилище чужое": foreign == empty, "запись в архиве": archived == empty,
        "записей две — названы обе, и команда": "local_twin-1" in twins and "local_twin-2" in twins
        and f"signal-templates.py --role {ME} --session-id <sessionId>" in twins,
        "приложение назвало идущую — взята она": chosen == "local_twin-2",
        "хранилища нет": s.start() == empty, "запись не тронута": kept and s.address()[1] == STALE})


def moved(s: Stand) -> None:
    s.sql("INSERT INTO role_sessions_history (role, address, noted_at, noted_by, source, session_id, transcript_id, superseded_at) "
          "VALUES (?, 'alpha чат [a0]', ?, ?, 'self', ?, ?, ?)", ME, ago(9), ME, STALE, OLD_CHAT, ago(8))
    s.session(STALE, OLD_CHAT, "alpha чат")
    s.note(to=ME)
    said = s.start(OLD_CHAT)
    case("⑩", "роль перешла в другой чат — прежний слышит одну строку", {
        "одна строка, новый чат назван": len(said.splitlines()) == 1 and "теперь она записана за чатом «alpha чат [a1]»" in said,
        "без слова владельца не работать": "только по слову владельца" in said,
        "есть слово — команда готова": f'--role {ME} --set-address "alpha чат [' in said and f"--session-id {STALE} --owner-word" in said, "адрес роли не тронут": s.address()[1:] == (SESSION, CHAT)})


def two_roles(s: Stand) -> None:
    s.home(ME, "alpha чат [a1]", STALE, CHAT)
    s.home(OTHER, "beta чат [b1]", STALE, CHAT)
    s.note(writer=THIRD, to=OTHER)
    said = s.start()
    listed = s.said_command(said, "signal-templates.py")
    case("⑪", "чат за двумя ролями — сводка обеих", {
        "сказано, что их две, и что делать": f"сразу за ролями {ME}, {OTHER} — оставь одну: у другой запиши её чат" in said,
        "команда показывает, кто где записан": listed.returncode == 0 and "beta чат" in listed.stdout, "сводка каждой": all(f"{START} роли {r}: " in said for r in (ME, OTHER)),
        "отметка прогона у каждой своя": said.count(RUN) == 1 and said.index(RUN) > said.index(f"роли {OTHER}: "), "адреса не тронуты": s.sql("SELECT count(*) FROM role_sessions_history")[0][0] == 0
        and s.sql("SELECT session_id FROM role_sessions") == [(STALE,)] * 2})


def untouched(s: Stand) -> None:
    s.note(to=ME)
    s.note(tags='["CTA"]')
    watched = [f"SELECT * FROM {t} ORDER BY 1, 2" for t in ("read_cursors", "broadcast_acks", "role_sessions", "messages", "chat_seen")]
    before = [s.sql(q) for q in watched]
    s.mark.unlink()
    guard, launched = s.scripts / "guard-all.py", s.root / "launched"
    whole = guard.read_bytes()
    guard.write_text(f"import pathlib\npathlib.Path({str(launched)!r}).touch()\n", encoding="utf-8")
    said = s.start()
    time.sleep(1.5)                     # запущенный отдельным процессом успел бы
    guard.write_bytes(whole)
    case("⑫", "сводка не двигает отметку прочитанного и не подтверждает объявлений", {
        "сводка была": FEED in said and CALLS in said, "таблицы те же": [s.sql(q) for q in watched] == before,
        "общий прогон не запущен и не отмечен": RUN in said and not s.mark.exists() and not launched.exists()})


# Настоящая служба, которая молчит перед ответом на вопрос со словом START_AT
SLOW = """import os, subprocess, sys, time
real = subprocess.Popen([os.environ["START_SERVICE"], "read"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
for line in sys.stdin.buffer:
    if os.environ["START_AT"].encode() in line:
        time.sleep(float(os.environ["START_PAUSE"]))
    real.stdin.write(line)
    real.stdin.flush()
    sys.stdout.buffer.write(real.stdout.readline())
    sys.stdout.buffer.flush()
real.stdin.close()
real.wait()
"""


def no_service(s: Stand) -> None:
    s.service(s.root / "нет-такой-службы.exe")
    absent, code = s.start(), s.code
    s.service(sys.executable)           # отвечает «службой», которая молчит: файл read ждёт ввода и не пишет ничего
    (s.root / "read").write_text("import sys\nsys.stdin.buffer.read()\n", encoding="utf-8")
    began = time.monotonic()
    hung, spent = s.start(), time.monotonic() - began
    (s.root / "read").write_text(SLOW, encoding="utf-8")
    slow = {"START_SERVICE": s.exe, "START_AT": "feed-calls-waiting"}
    late = s.start(START_PAUSE="2", **slow)
    s.note(to=ME)
    partly = s.start(START_PAUSE="12", **slow)
    (s.root / "read").unlink()
    case("⑬", "службы нет или она зависла — причина словами, чат ждёт не дольше срока", {
        "нет службы — причина": absent.startswith(f"{START}: ") and "не снят" in absent and "ничего не ждёт" not in absent, "код 0": code == 0 == s.code,
        "ответила через 2 с — сводка цела": late == f"{START} роли {ME}: ничего не ждёт",
        "замолчала посреди — видно, что успело": FEED in partly and CALLS not in partly and "остальное не снято — служба не ответила за 5 с" in partly,
        "зависла — причина": "не снят" in hung and "ничего не ждёт" not in hung, f"не дольше 10 с (вышло {spent:.1f})": spent < 10})


def mark_of_run(s: Stand) -> None:
    probe = s.root / "probe.py"
    probe.write_text("import json, sys\nsys.path.insert(0, sys.argv[1])\nimport last_run\n"
                     "role = last_run.role_here(sys.argv[2])\n"
                     "print(json.dumps([last_run.write(sys.argv[2], role, 3, ['а'], ['б'], {'в'}), *last_run.read(sys.argv[2], role), role]))\n", encoding="utf-8")
    refused, mark, trouble, role = json.loads(s.run(probe, s.scripts, s.db, CLAUDE_CODE_SESSION_ID="ЧАТ-1").stdout)
    by_chat = json.loads(s.run(probe, s.scripts, s.db, CLAUDE_CODE_SESSION_ID=CHAT, MEZO_ROLE="").stdout)[3]
    unknown = json.loads(s.run(probe, s.scripts, s.db, CLAUDE_CODE_SESSION_ID=NEW_CHAT, MEZO_ROLE="").stdout)[3]
    left = [p.name for p in s.mark.parent.iterdir() if p.name.endswith(".tmp")]
    s.mark.unlink()
    s.mark.mkdir()                      # место отметки занято каталогом — записать нельзя
    busy, _mark, unread, _role = json.loads(s.run(probe, s.scripts, s.db).stdout or '["", null, "", ""]')
    s.mark.rmdir()
    # весь прогон — минуты, и судит он чужое; исполняем его конец с заданными итогами
    text = (s.scripts / "guard-all.py").read_text(encoding="utf-8")
    tail = text[text.rindex("    bad = [n for n, ok, _ in RESULTS if not ok]"):text.rindex("    sys.exit(1 if bad else 0)")]
    probe.write_text("import sys\nsys.path.insert(0, sys.argv[1])\nimport last_run\nDB = sys.argv[2]\n"
                     "RESULTS, NOT_CHECKED, skip = [('г', True, ''), ('д', False, '')], [('е', '')], {'ж'}\nif True:\n" + tail, encoding="utf-8")
    ended_run = s.run(probe, s.scripts, s.db)
    stamped = json.loads(s.mark.read_text(encoding="utf-8")) if s.mark.is_file() else {}
    case("⑭", "отметка прогона: записана целиком, читается, отказ — словами", {
        "записана и прочитана": not refused and not trouble and {k: v for k, v in mark.items() if k != "at"} == {
            "chat": "чат-1", "total": 3, "failed": ["а"], "unchecked": ["б"], "skipped": ["в"]},
        "роль — из среды, иначе по чату, иначе ничья": [role, by_chat, unknown] == [ME, ME, ""],
        "час — сейчас": mark and abs((datetime.now(timezone.utc) - datetime.strptime(mark["at"], STAMP).replace(tzinfo=timezone.utc))
                                     .total_seconds()) < 60,
        "черновиков не осталось": not left, "место занято — причина, и чтение её называет": bool(busy) and bool(unread),
        "конец guard-all.py пишет свои итоги": ended_run.returncode == 0 and {k: stamped.get(k) for k in ("total", "failed", "unchecked", "skipped")}
        == {"total": 2, "failed": ["д"], "unchecked": ["е"], "skipped": ["ж"]}})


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


FAKE = """import json, os, pathlib, sys, time
here = pathlib.Path(__file__).parent
with open(here / "calls.txt", "a", encoding="utf-8") as f:
    f.write(json.dumps([os.environ.get("MEZO_ROLE"), os.environ.get("CLAUDE_CODE_SESSION_ID"), sys.argv[1:]]) + "\\n")
until = time.monotonic() + 30
while (here / "hold").exists() and time.monotonic() < until:
    time.sleep(0.05)
code, text = json.loads((here / "answer.json").read_text(encoding="utf-8"))
sys.stdout.reconfigure(encoding="utf-8")
print(text)
sys.exit(code)
"""
QUIET = (0, "ИТОГ УБОРКИ: перенесено 0 папок")


class Cleaner:
    """Подставная scratch-folders.py: пишет, как её позвали, и отвечает заданным. Настоящая возвращается на выходе."""

    def __init__(self, s: Stand):
        self.s, self.real = s, s.cleaner.read_bytes()
        self.calls, self.hold = s.cleaner.with_name("calls.txt"), s.cleaner.with_name("hold")

    def __enter__(self):
        self.s.cleaner.write_text(FAKE, encoding="utf-8")
        self.answer(*QUIET)
        with closing(sqlite3.connect(self.s.db)) as con:
            for key in ("stand-lives-while-needed", "own-scratch-folders"):
                con.execute("INSERT INTO rules (rule_key, body, locked_by, status) VALUES (?, 'текст', 'coord', 'active')", (key,))
            con.commit()
        return self

    def __exit__(self, *_):
        self.hold.unlink(missing_ok=True)
        self.settle()
        self.s.cleaner.write_bytes(self.real)
        self.calls.unlink(missing_ok=True)

    def answer(self, code: int, text: str) -> None:
        self.s.cleaner.with_name("answer.json").write_text(json.dumps([code, text]), encoding="utf-8")

    def settle(self) -> list:
        settle(self.s)
        return [json.loads(line) for line in self.calls.read_text(encoding="utf-8").splitlines()] if self.calls.exists() else []

    def count(self, **start) -> int:
        """Сколько уборок начал один старт чата."""
        before = len(self.settle())
        self.s.start(**start)
        return len(self.settle()) - before


def settle(s: Stand) -> None:
    """Дождаться конца начатых уборок."""
    until = time.monotonic() + 60
    while time.monotonic() < until and any(not ended(p) for p in s.marks.glob("*.json")):
        time.sleep(0.05)


def ended(mark: Path) -> str:
    """Час конца уборки; отметку в этот миг заменяют (Windows) — ещё не кончена."""
    try:
        return json.loads(mark.read_text(encoding="utf-8"))["ended"]
    except PermissionError:
        return ""


def aged(s: Stand, hours: float, **more) -> None:
    """Последняя уборка роли будто началась столько часов назад."""
    marks = list(s.marks.glob(f"{ME}-*.json"))
    assert marks, f"уборка роли {ME} не начиналась, отметки нет: ответила ли чату служба, видно по его словам ниже"
    last = max(marks, key=lambda p: int(p.stem.rpartition("-")[2]))
    last.write_text(json.dumps({**json.loads(last.read_text(encoding="utf-8")), "at": ago(hours), **more}), encoding="utf-8")


def cleaning_starts(s: Stand) -> None:
    plain = s.start()
    unruled = plain == f"{START} роли {ME}: ничего не ждёт" and not s.marks.exists()
    with Cleaner(s) as cleaner:
        revoked = []
        for key in ("stand-lives-while-needed", "own-scratch-folders"):
            s.sql("UPDATE rules SET status = 'revoked', revoked_at = ?, revoked_by = 'coord', revoked_reason = 'проба' WHERE rule_key = ?", ago(1), key)
            revoked.append(cleaner.count())
            s.sql("UPDATE rules SET status = 'active', revoked_at = NULL, revoked_by = NULL, revoked_reason = NULL")
        unknown = cleaner.count(chat=NEW_CHAT)
        cleared = cleaner.count(chat=NEW_CHAT, more={"source": "clear"}, CLAUDE_CODE_HOST_SESSION_ID=SESSION)
        s.home(OTHER, "beta чат [b1]", STALE, CHAT)
        two = cleaner.count()
        s.sql("DELETE FROM role_sessions WHERE role = ?", OTHER)
        cleaner.hold.touch()
        heard = s.start(more={"source": "compact"}, MEZO_ROLE="")
        waited = [ended(p) for p in s.marks.glob("*.json")]
        cleaner.hold.unlink()
        calls, again = cleaner.settle(), cleaner.count()
        aged(s, 23.9)
        same_day = cleaner.count()
        aged(s, 24.1)
        next_day = cleaner.count(more={"source": "resume"})
        aged(s, 25)
        third, left = cleaner.count(), len(list(s.marks.glob("*.json")))
        probe = s.root / "twice.py"
        probe.write_text("import pathlib, sys\nsys.path.insert(0, sys.argv[1])\nimport drafts_cleanup as d, mezo_read\n"
                         "d.marks, started = (lambda *a: []), []\nd.launch = lambda *a: started.append(a)\n"
                         f"con = mezo_read.connect(sys.argv[2], mezo_read.__file__, quiet=True)\n"
                         f"[d.at_start(con, pathlib.Path(sys.argv[2]), '{THIRD}', '{NEW_CHAT}') for _ in 'аб']\nprint(len(started))\n",
                         encoding="utf-8")
        raced = s.run(probe, s.scripts, s.db).stdout.strip()
        for mark in s.marks.glob(f"{THIRD}-*.json"):
            mark.unlink()
    case("⑯", "уборка черновиков начинается сама, раз в сутки, и чат её не ждёт", {
        "правил в своде нет — не начата": unruled, "снято любое из двух — не начата": revoked == [0, 0],
        "чат ничей или только что очищен — не начата": unknown == cleared == 0,
        "чат за двумя ролями — не начата": two == 0, "после сжатия начата одна, старт её не ждал": len(calls) == 1 and waited == [""] and heard == plain,
        "роль, чат и порог переданы": calls[:1] == [[ME, CHAT, ["--role", ME, "--apply", "--over-gb", "2"]]],
        "второй старт и 23,9 ч — нет": again == same_day == 0, "24,1 ч — да": next_day == 1 == third, "прежние отметки не копятся": left == 2,
        "из двух стартов разом убирает один": raced == "1"})


def cleaning_told(s: Stand) -> None:
    folder = "   📂 новая раскладка: C:/папка/черновиков"
    refusal = f"{folder}\nИТОГ УБОРКИ: перенесено 1 папок · отказов 1\n⛔ отказы:\n   старьё · не влезает в корзину"
    heard = {}

    def day(name: str, *answer) -> None:
        cleaner.answer(*answer)
        aged(s, 25) if s.marks.exists() else None
        s.start()
        cleaner.settle()
        heard[name] = s.start(name="UserPromptSubmit")
    with Cleaner(s) as cleaner:
        day("нечего убирать", *QUIET)
        day("отказ", 1, refusal)
        day("тот же отказ", 1, refusal)
        day("перенесено", 0, f"{folder}\nИТОГ УБОРКИ: перенесено 3 папок")
        day("не начата", 2, "⛔ УБОРКА НЕ НАЧАТА: корзина не проверена")
        day("упала", 1, "Traceback\nValueError: беда")
        day("своей папки не нашла", 0, "папок короткой раскладки 2\n👉 команда: scratch-folders.py --folder <ПУТЬ>")
        day("длинный итог", 1, "\n".join([f"{folder}", "ИТОГ УБОРКИ: перенесено 1 папок", *(f"   папка {n}" for n in range(30))]))
        s.start(OLD_CHAT, name="UserPromptSubmit")
        aged(s, 1, ended="", pid=0)
        broken_off, once = s.start(), s.start()
        aged(s, 1, ended="", pid=os.getpid())
        alive = s.start()
        aged(s, 0.5 / 60, ended="", pid=0)
        fresh = s.start()
        aged(s, 0, ended="да", pid=0)
    clean = f"{START} роли {ME}: ничего не ждёт"
    case("⑰", "итог уборки доходит до чата со следующим сообщением человека", {
        "нечего убирать — молчит": "🧹" not in heard["нечего убирать"], "отказ — с папкой и причиной": all(
            x in heard["отказ"] for x in ("🧹 MEZO, черновики роли", "C:/папка/черновиков", "не влезает в корзину")),
        "отказ прежний — молчит": "🧹" not in heard["тот же отказ"], "перенесённое названо": "перенесено 3 папок" in heard["перенесено"],
        "не начата — причина": "корзина не проверена" in heard["не начата"], "упала — код и последняя строка": "код 1: ValueError: беда" in heard["упала"],
        "папку без номера чата назовёт чат": "--folder <ПУТЬ>" in heard["своей папки не нашла"],
        "длинный итог обрезан, остаток назван": "папка 12" in heard["длинный итог"] and "папка 13" not in heard["длинный итог"]
        and "ещё строк 17" in heard["длинный итог"],
        "оборванная названа один раз": "уборка черновиков оборвалась: начата " in broken_off and "scratch-folders.py" in broken_off and once == clean,
        "идущая и только что начатая — молчит": alive == clean == fresh})


def busy_mark(s: Stand) -> None:
    probe = s.root / "busy-probe.py"
    probe.write_text("""import json, os, pathlib, sys
sys.path.insert(0, sys.argv[1])
import drafts_cleanup
place, replace, read, left = pathlib.Path(sys.argv[2]), os.replace, pathlib.Path.read_text, [2, 2]
def busy(which, step):
    def call(*args, **more):
        left[which] -= 1
        if left[which] >= 0:
            raise PermissionError(13, "занят")
        return step(*args, **more)
    return call
os.replace, pathlib.Path.read_text = busy(0, replace), busy(1, read)
drafts_cleanup.save(place, {"at": "2026-01-01 10:00:00", "ended": "2026-01-01 10:05:00", "said": ["итог"]})
print(json.dumps(drafts_cleanup.load(place), ensure_ascii=False))
""", encoding="utf-8")
    said = s.run(probe, s.scripts, s.root / "mark.json")
    mark = json.loads(said.stdout or "{}")
    case("㉑", "отметку уборки заменяют или читают в этот самый миг — программа ждёт, а не теряет итог", {
        "записана со второго отказа": said.returncode == 0 and mark.get("ended") == "2026-01-01 10:05:00",
        "прочитана со второго отказа": mark.get("at") == "2026-01-01 10:00:00" and mark.get("said") == ["итог"]})


def base_returned(s: Stand) -> None:
    def notes(db) -> int:
        with closing(sqlite3.connect(db)) as con:
            return con.execute("SELECT count(*) FROM messages").fetchone()[0]
    mode, by_bytes = s.sql("PRAGMA journal_mode")[0][0], s.root / "by-bytes.db"
    with closing(sqlite3.connect(s.db)) as open_still:
        open_still.execute("PRAGMA journal_mode = WAL")
        open_still.execute("INSERT INTO messages (writer_role, body_md, timestamp) VALUES (?, 'прошлый случай', ?)", (OTHER, ago(1)))
        open_still.commit()
        shutil.copyfile(s.seed, by_bytes)
        shutil.copyfile(f"{s.db}-wal", f"{by_bytes}-wal")
        before, seen = notes(s.db), notes(by_bytes)
        s.fresh()
        after = notes(s.db)
    s.sql(f"PRAGMA journal_mode = {mode}")
    case("㉒", "база стенда возвращается целиком, вместе с журналом WAL", {
        "записка прошлого случая была": before == 1, "после возврата её нет": after == 0,
        "возврат одних байтов файла её оставил бы — случаю есть что ловить": seen == 1})


def cleaning_real(s: Stand) -> None:
    drafts, trash = s.root / "scratch" / "0123456789abcdef" / CHAT / "scratchpad", s.root / "trash"
    old, new = "o", "n"                 # коротко: путь длиннее 260 знаков настоящая программа не трогает

    def fill() -> None:
        for folder in (drafts, trash):
            mezo_stand.remove_tree(folder)
        trash.mkdir()
        for name in (old, new):
            (drafts / name).mkdir(parents=True)
            (drafts / name / "x").write_bytes(b"x" * (3 * 2 ** 20 if name == old else 0))
        for path in (drafts / old / "x", drafts / old):
            os.utime(path, (time.time() - 5 * 3600,) * 2)

    def moved(limit: float) -> bool:
        fill()
        done = s.run(s.cleaner, "--role", ME, "--apply", "--over-gb", limit, CLAUDE_CODE_SESSION_ID=CHAT)
        return done.returncode == 0 and (trash / old).is_dir() and not (drafts / old).exists() and (drafts / new).is_dir()
    with Cleaner(s) as cleaner:
        s.cleaner.write_bytes(cleaner.real)
        above, equal = moved(2.9 / 1024), moved(3 / 1024)
        kept = (drafts / old).is_dir()
        alone = s.run(s.cleaner, "--role", ME, "--over-gb", 1)
        fill()
        program = s.scripts / "drafts_cleanup.py"
        text = program.read_text(encoding="utf-8")
        program.write_text(text.replace("OVER_GB = 2\n", "OVER_GB = 0.001\n"), encoding="utf-8")
        try:
            s.start(more={"source": "compact"}, MEZO_ROLE="")
            settle(s)
        finally:
            program.write_text(text, encoding="utf-8")
        said, by_start = s.start(name="UserPromptSubmit"), (trash / old).is_dir() and (drafts / new).is_dir()
        mezo_stand.remove_tree(s.root / "scratch")
        (s.root / "scratch" / "s" / "123456789012" / "scratchpad" / "o").mkdir(parents=True)
        aged(s, 25)
        s.start()
        settle(s)
        unnamed = s.start(name="UserPromptSubmit")
    case("⑱", "настоящая уборка: старое — в подменной корзине, свежее на месте, малая папка не тронута", {
        "папка больше порога — старое уехало, свежее осталось": above, "ровно порог — не тронута": not equal and kept,
        "порог без --apply — отказ": alone.returncode == 2 and "--over-gb" in alone.stdout,
        "со старта чата — то же": by_start,
        "чат об этом услышал": "перенесено 1 папок" in said and drafts.name in said,
        "папки с номером чата нет, рядом безымянная — чат слышит команду": f"--role {ME} --folder " in unnamed})


def card_closed(s: Stand) -> None:
    temp, trash, backlog = s.root / "t", s.root / "b", s.scripts / "backlog.py"
    for folder in (temp, trash):
        mezo_stand.remove_tree(folder)
        folder.mkdir()
    probe = s.root / "vnext-tools" / "keep-probe.py"
    probe.write_text('import mezo_stand\nfolder = mezo_stand.new("keep-probe-")\n(folder / "x").write_text("x")\nprint(f"стенд={folder}")\n'
                     "raise SystemExit(mezo_stand.finish(1))\n", encoding="utf-8")
    # места на диске «нет»: общая уборка удаляла бы насовсем, а каталоги чата и тогда уходят в Корзину
    place = {"TMP": str(temp), "TEMP": str(temp), "TMPDIR": str(temp), "MEZO_STAND_TEST_BIN": str(trash), "MEZO_STAND_TEST_DISK_GB": "0",
             "CLAUDE_CODE_SESSION_ID": CHAT}

    def keep(chat: str, hours: float) -> Path:
        """Каталог, который сохранила провалившаяся проверка чата."""
        said = s.run(probe, chat, hours, **{**place, "CLAUDE_CODE_SESSION_ID": chat}).stdout
        folder = Path(re.search("^стенд=(.+)$", said, re.M)[1])
        label, at = folder / ".mezo_stand_kept", time.time() - hours * 3600
        label.write_text(re.sub(r"at_ts=.*", f"at_ts={at}", label.read_text(encoding="utf-8")), encoding="utf-8")
        for path in (folder / "x", label, folder):
            os.utime(path, (at, at))
        return folder

    def card(status: str, *more, db=None, role: str = ME, by: str = ME) -> subprocess.CompletedProcess:
        where = ["--db", db] if db else []
        s.run(backlog, *where, "add", "--role", role, "--actor", by, "--title", "проба", "--body", "тело", "--done-when", "сделано")
        with closing(sqlite3.connect(db or s.db)) as con:
            number = con.execute("SELECT max(id) FROM backlog").fetchone()[0]
        return s.run(backlog, *where, "status", number, status, "--actor", ME, *more, **place)
    closed = ("--events", "none", "--note", "проба")
    old, older, young, foreign, nameless = keep(CHAT, 1.1), keep(CHAT, 5), keep(CHAT, 0.9), keep(OLD_CHAT, 3), keep(CHAT, 3)
    label = nameless / ".mezo_stand_kept"           # так метку писал прежний выпуск: чата в ней нет
    label.write_text(re.sub(r"(?m)^chat=.*\n", "", label.read_text(encoding="utf-8")), encoding="utf-8")
    done, failed, handed = card("done", *closed), card("failed", *closed), card("in_review")
    beside = s.root / "beside.db"
    shutil.copyfile(s.db, beside)
    other = card("in_review", db=beside)
    swept = s.said_command(done.stdout, "janitor-stands.py", **place)
    named = s.said_command(handed.stdout, "backlog.py")
    others = [card("in_review", by=OTHER), card("in_review", "--foreign", OTHER, role=OTHER, by=OTHER)]
    asked = [s.said_command(x.stdout, "backlog.py") for x in others]
    reviewers = s.sql("SELECT reviewer FROM backlog ORDER BY id DESC LIMIT 2")
    base = re.search(r"backlog\.py --db (\S+) status", other.stdout)
    case("⑲", "закрытая карточка называет свои временные каталоги, команда уносит только их", {
        "done и failed: названы оба старых": all("временных каталогов: 2." in x.stdout and x.returncode == 0 for x in (done, failed)),
        "сдача на приёмку — молчит": "🧹" not in handed.stdout and handed.returncode == 0,
        "команда унесла их в Корзину": swept.returncode == 0 and not old.exists() and not older.exists() and len(list(trash.iterdir())) == 2
        and "НАСОВСЕМ" not in swept.stdout,
        "свежий, чужой и без номера чата на месте": young.is_dir() and foreign.is_dir() and nameless.is_dir(),
        "подсказка о приёмщике — полной командой": f"python {backlog.resolve().as_posix()} status" in handed.stdout and "--db" not in handed.stdout,
        "она исполнилась": named.returncode == 0 and "приёмщик: любая, не писавшая правку" in named.stdout,
        "карточку завела другая роль — принимает она, команды исполнились": [x.returncode for x in (*others, *asked)] == [0] * 4
        and reviewers == [(OTHER,)] * 2 and f"--foreign {OTHER}" in others[1].stdout,
        "база названа, когда она не своя": base is not None and Path(base[1]).samefile(beside)})


def brief(s: Stand) -> None:
    def said(role: str = ME) -> str:
        return s.run(s.scripts / "role-brief.py", "--role", role).stdout
    calls, folders = "📢 ОБЪЯВЛЕНИЯ БЕЗ ТВОЕГО ПОДТВЕРЖДЕНИЯ: ", "🧹 ЧЕРНОВЫЕ ПАПКИ ЗАКРЫТЫХ ЧАТОВ: "
    calm = said()
    s.note(tags='["CTA"]', hours=5), s.note(writer=THIRD, tags='["CTA"]')
    waiting, earliest = said(), s.sql("SELECT min(timestamp) FROM messages")[0][0][:16]
    done = s.said_command(waiting.partition("подтверди: ")[2], "read-broadcasts.py")
    after = said()
    mezo_stand.remove_tree(s.root / "scratch")
    s.sql("UPDATE roles SET lifecycle_reason = 'координатор контура' WHERE role = ?", ME)
    second = CHAT.replace("a", "e")
    for chat in (CHAT, OLD_CHAT, NEW_CHAT, second):         # CHAT жив, но в истории есть: раньше он был у другой роли
        s.sql("INSERT INTO role_sessions_history (role, address, noted_at, noted_by, source, superseded_by, transcript_id) "
              "VALUES (?, 'прежний', ?, ?, 'self', ?, ?)", OTHER, ago(5), OTHER, OTHER, chat)
    for chat in (CHAT, OLD_CHAT, NEW_CHAT, second, CHAT.replace("a", "d")):
        (s.root / "scratch" / "0123456789abcdef" / chat / "scratchpad").mkdir(parents=True)
        if chat != NEW_CHAT:
            (s.root / "scratch" / "0123456789abcdef" / chat / "scratchpad" / "x").write_text("x")
    mine, theirs = said(), said(OTHER)
    listed = s.said_command(mine, "scratch-folders.py")
    case("⑳", "сводка роли: объявления — всем, папки закрытых чатов — координатору", {
        "ждать нечего — строк нет": calls not in calm and folders not in calm and "НЕ ПРОЧИТАН" not in calm + waiting + mine + theirs,
        "объявления названы, с часом самого раннего": f"{calls}2, самое раннее от {earliest} UTC" in waiting, "подтвердила — строка ушла": done.returncode == 0 and calls not in after,
        "координатору — две папки": f"{folders}2 " in mine, "остальным — ни слова": folders not in theirs,
        "команда показывает размер каждой": listed.returncode == 0 and all(re.search(rf"≈[\d.]+ [ГМ]Б · {chat} ", listed.stdout) for chat in (OLD_CHAT, second))})


CASES = {"①": nobody, "②": quiet, "③": feed, "④": sleep_bounds, "⑤": pieces, "⑥": broadcasts, "⑦": general_run, "⑧": new_number,
         "⑨": silent_address, "⑩": moved, "⑪": two_roles, "⑫": untouched, "⑬": no_service, "⑭": mark_of_run, "⑮": commands, "⑯": cleaning_starts,
         "⑰": cleaning_told, "⑱": cleaning_real,
         "⑲": card_closed, "⑳": brief, "㉑": busy_mark, "㉒": base_returned}

# пути — от корня пакета: по ним образцы сверяет vnext/tools/guard-break-anchors.py, а стенд находит свою копию
HANDLER = "scripts/hooks/session_start.py"
MARK = "scripts/last_run.py"
ENTRY = "scripts/guard-all.py"
CLEAN = "scripts/drafts_cleanup.py"
TAKE = "vnext/prototype/signal-templates.py"
FOLDERS = "vnext/prototype/scratch-folders.py"
# что сломано · файл · образец · замена · случай, который обязан не пройти
BREAKS = (
    ("незаписанному чату показаны дела первой роли", HANDLER, "        if not roles:\n", "        roles = roles or [min(home)]\n        if not roles:\n", "①"),
    ("после очистки роль в команде не названа", HANDLER, "            if len(known) != 1:\n", "            if True:\n", "①"),
    ("после очистки сводки роли нет", HANDLER, "            yield from summary(con, db, scripts, known[0])\n", "", "①"),
    ("очищенный чат не узнан по идущей сессии", HANDLER, "(alive if cleared else here)", "here", "①"),
    ("чат, который не чистили, принят за очищенный", HANDLER, "(alive if cleared else here)", "alive", "①"),
    ("идущая сессия из двух записей не взята", HANDLER, "if s.session_id == store.current_session] or here", "if False] or here", "⑨"),
    ("роль, что ещё ни за кем, берётся без слова", TAKE, "if previous is not None and ((previous[6]", "if previous is None or ((previous[6]", "①"),
    ("в форме ключа нет даты и часа", TAKE, 'дословно» ГГГГ-ММ-ДД ЧЧ:ММ UTC"\'', 'дословно»"\'', "①"),
    ("команда размера папок не показывает", FOLDERS, "{size_words(scan.size, scan.disk, approx=True):>10} · {name}", "{name}", "⑳"),
    ("слово владельца с записью чата не сверено", TAKE,
     "owner_hour.mark_of(a.owner_word, db=db_path, script_file=__file__, reason=a.word_hour_reason, sample=OWNER_WORD_FORM)", '""', "①"),
    ("роль берётся без слова ключом --source owner", TAKE, 'if not chat or a.source == "listing":', 'if not chat or a.source != "self":', "①"),
    ("адрес соседа из перечня просит слова", TAKE, 'if not chat or a.source == "listing":', "if not chat:", "①"),
    ("номер сессии роли из реестра принят за названный чатом", TAKE, '(a.session_id or "").strip(), db_path)', "new_sid, db_path)", "①"),
    ("причина, почему слов в записи нет, потеряна", TAKE, "reason=a.word_hour_reason", "reason=None", "①"),
    ("час перед словами владельца не прочитан", TAKE, "owner_hour.mark_of(a.owner_word,", "owner_hour.mark_of(a.owner_word[a.owner_word.find('«'):],", "①"),
    ("ответ из одних знаков принят без причины", TAKE, "reason=a.word_hour_reason, sample=OWNER_WORD_FORM)",
     "reason=a.word_hour_reason, sample=OWNER_WORD_FORM, must=False)", "①"),
    ("в команде чату без роли программа названа коротко", HANDLER, "return (f\"python {tool('signal-templates.py')} --role {role} --set-address",
     "return (f\"python signal-templates.py --role {role} --set-address", "①"),
    ("в отказе нет формы ключа", TAKE, "{OWNER_WORD_FORM}; не назначал", "; не назначал", "①"),
    ("в тексте для нового чата о слове владельца ни строки", "scripts/role-prompts.py", "--owner-word", "--owner", "①"),
    ("свой чат просит слова владельца", TAKE, '(previous[6] or "").strip().lower() == chat or ', "", "⑧"),
    ("номер чата сверяется с регистром", HANDLER, ".strip().lower()\n    if not chat", ".strip()\n    if not chat", "②"),
    ("целиком читать — весь долг", HANDLER, "целиком читать {whole} — {read}", "целиком читать {notes} — {read}", "③"),
    ("порог целиком — с 200", HANDLER, "whole <= WHOLE_MANY", "whole < WHOLE_MANY", "④"),
    ("порог всего долга — с 1000", HANDLER, "notes <= DEBT_MANY", "notes < DEBT_MANY", "④"),
    ("порог целиком забыт", HANDLER, "whole <= WHOLE_MANY and ", "", "④"),
    ("после долгого сна целиком читать — весь долг", HANDLER, "{whole}. Старую часть", "{notes}. Старую часть", "④"),
    ("порог всего долга забыт", HANDLER, " and notes <= DEBT_MANY", "", "④"),
    ("последние записки тоже розданы", HANDLER, "piece=size, tail=TAIL", "piece=size, tail=0", "⑤"),
    ("кусок больше обещанного", HANDLER, "PIECE, TAIL = 50, 20", "PIECE, TAIL = 60, 20", "⑤"),
    ("о последних записках не сказано", HANDLER, "последние {TAIL} прочти сама", "последние {TAIL} не нужны", "⑤"),
    ("предел прохода забывает свои записки", HANDLER, "--limit {pieces[-1][2]}", "--limit {notes - TAIL}", "⑤"),
    ("команда подтверждения без номеров", HANDLER, " --ack {' '.join(str(row[0]) for row in waiting)}", "", "⑥"),
    ("объявления без команды чтения", HANDLER, "прочти: {read}; ", "", "⑥"),
    ("час последнего объявления вместо первого", HANDLER, "waiting[0][2]", "waiting[-1][2]", "⑥"),
    ("прогон суточной давности уже назван", HANDLER, "RUN_STALE_H = 24", "RUN_STALE_H = 23", "⑦"),
    ("прогон старше суток не назван", HANDLER, "RUN_STALE_H = 24", "RUN_STALE_H = 48", "⑦"),
    ("испорченная отметка молчит", HANDLER, "    if trouble:\n", "    if trouble:\n        return []\n", "⑦"),
    ("непрошедшие не названы", HANDLER, '("failed", "не прошли"), ', "", "⑦"),
    ("проверки без ответа службы не названы", HANDLER, '("unchecked", "служба не ответила у"), ', "", "⑦"),
    ("снятые проверки не названы", HANDLER, ', ("skipped", "сняты ключом --skip")', "", "⑦"),
    ("час прогона не назван", HANDLER, "{mark['at'][:16]} UTC, ", "", "⑦"),
    ("отметки нет — и команды нет", HANDLER, "твоей отметки нет — {command}", "твоей отметки нет", "⑦"),
    ("отметка испорчена — и команды нет", HANDLER, "({trouble}) — {command}", "({trouble})", "⑦"),
    ("сводка сама отмечает общий прогон", HANDLER, "    mark, trouble = last_run.read(db, role)\n",
     "    mark, trouble = last_run.read(db, role)\n    last_run.write(db, role, 0, [], [], [])\n", "⑫"),
    ("сводка сама запускает общий прогон", HANDLER, "    mark, trouble = last_run.read(db, role)\n", "    mark, trouble = last_run.read(db, role)\n"
     "    import subprocess, sys\n    subprocess.Popen([sys.executable, str(scripts / 'guard-all.py')])\n", "⑫"),
    ("другое имя переписано молча", HANDLER, 'if (session.title or "") != name:', "if False:", "⑧"),
    ("номер сессии не записан", HANDLER, "    con.mark(", "    (lambda *a, **k: None)(", "⑧"),
    ("чужое хранилище принято за своё", HANDLER, "mezo_sessions.trusted(mezo_sessions.read_store())", "mezo_sessions.read_store()", "⑨"),
    ("архивная запись принята за живую", HANDLER, "for s in store.sessions if not s.archived]", "for s in store.sessions]", "⑨"),
    ("о двух записях сказано без команды", HANDLER, "python {tool('signal-templates.py')} --role {role} --session-id <sessionId>", "", "⑨"),
    ("прежний чат роли команды не слышит", HANDLER, "\n                   + take(roles[0], next(iter(own_sessions(chat, cleared)), None)))", ")", "⑩"),
    ("о двух ролях — без просьбы оставить одну", HANDLER, " — оставь одну: у другой запиши её ", " ", "⑪"),
    ("из двух записей взята первая", HANDLER, "    if len(here) > 1:", "    if len(here) > 9:", "⑨"),
    ("прежний чат роли считается её чатом", HANDLER, '.strip().lower() != chat:', '.strip().lower() == "":', "⑩"),
    ("о двух ролях не сказано", HANDLER, "if len(roles) > 1:", "if len(roles) > 2:", "⑪"),
    ("чужая отметка прогона принята за свою", MARK, "guard-all-last.{role or NOBODY}.json", "guard-all-last.json", "⑦"),
    ("у двух ролей адрес правится", HANDLER, "        if len(roles) == 1:\n", "        if True:\n", "⑪"),
    ("помощник слышит сводку роли", HANDLER, ' or event.get("agent_id")', "", "②"),
    ("команда сводки без роли", HANDLER, "{tool('role-brief.py')} --role {role})", "{tool('role-brief.py')} --role НИКТО)", "②"),
    ("помощников сколько выйдет", HANDLER, "HELPERS = 10 ", "HELPERS = 99 ", "⑤"),
    ("роль берётся без слова владельца", TAKE, '    if not (a.owner_word or "").strip():', "    if False:", "①"),
    ("прогон чата без MEZO_ROLE остался ничьим", MARK, "    return roles[0] if len(roles) == 1", "    return roles[0] if len(roles) == 9", "⑭"),
    ("сводка сама подтверждает объявления", HANDLER, "    waiting = con.named(\"feed-calls-waiting\", role=role).fetchall()\n",
     "    waiting = con.named(\"feed-calls-waiting\", role=role).fetchall()\n    con.execute(\"DELETE FROM chat_seen\")\n", "⑫"),
    ("зависшую службу ждут без срока", HANDLER, "done.wait(LIMIT_S)", "done.wait(60)", "⑬"),
    ("срок длиннее обещанного", HANDLER, "LIMIT_S = 5 ", "LIMIT_S = 8 ", "⑬"),
    ("срок короче ответа", HANDLER, "LIMIT_S = 5 ", "LIMIT_S = 2 ", "⑬"),
    ("что успело прийти, потеряно", HANDLER, "lines = [*lines, f", "lines = [f", "⑬"),
    ("строки сводки ждут последней", HANDLER, "    for part, source in ((debt, con), (calls, con), (run, db)):", "    for part, source in "
     "[(lambda *a, lines=list(p(x, role, scripts)): lines, x) for p, x in ((debt, con), (calls, con), (run, db))]:", "⑬"),
    ("без службы чат слышит «ничего не ждёт»", HANDLER, 'f"🧭 MEZO, старт чата: сводка не снята — {e}"', '"🧭 MEZO, старт чата: ничего не ждёт"', "⑬"),
    ("отказ записи отметки роняет прогон", MARK, "    except OSError as error:\n        draft", "    except ZeroDivisionError as error:\n        draft", "⑭"),
    ("непрошедшие в отметку не попали", MARK, '"failed": list(failed)', '"failed": []', "⑭"),
    ("общий прогон отметки не ставит", ENTRY, "    refused = last_run.write(DB, last_run.role_here(DB), len(RESULTS), bad,", "    refused = (lambda *a: '')(DB, len(RESULTS), bad,", "⑭"),
    ("общий прогон не назвал непрошедших", ENTRY, "len(RESULTS), bad, [n for n", "len(RESULTS), [], [n for n", "⑭"),
    ("уборка идёт и без правил свода", CLEAN, "    if any(con.named(", "    if False and any(con.named(", "⑯"),
    ("уборке довольно одного правила", CLEAN, 'RULES = ("stand-lives-while-needed", "own-scratch-folders")', 'RULES = ("own-scratch-folders",)', "⑯"),
    ("уборка у чата с двумя ролями", HANDLER, "        if len(roles) == 1:\n            yield from address(con, roles[0], chat, home[roles[0]])\n",
     "        if len(roles) == 1:\n            yield from address(con, roles[0], chat, home[roles[0]])\n        if roles:\n", "⑯"),
    ("уборка чаще раза в сутки", CLEAN, "EVERY_H = 24\n", "EVERY_H = 23\n", "⑯"),
    ("уборка реже раза в сутки", CLEAN, "EVERY_H = 24\n", "EVERY_H = 25\n", "⑯"),
    ("два старта разом — две уборки", CLEAN, 'open(place, "x", encoding', 'open(place, "w", encoding', "⑯"),
    ("роль уборке не передана", CLEAN, "env = dict(os.environ, MEZO_ROLE=role, CLAUDE_CODE_SESSION_ID=chat, ", "env = dict(os.environ, ", "⑯"),
    ("порог уборке не передан", CLEAN, ',\n                           "--over-gb", str(OVER_GB)]', "]", "⑯"),
    ("прежние отметки копятся", CLEAN, "        old.unlink(missing_ok=True)", "        pass", "⑯"),
    ("старт чата ждёт конца уборки", CLEAN, '    if os.name != "nt":\n', '    if subprocess.run(command, **quiet):\n        return\n    if os.name != "nt":\n', "⑯"),
    ("итог до чата не дошёл", CLEAN, "    if said and said != before:", "    if said and said == before:", "⑰"),
    ("прежний отказ повторён", CLEAN, "    if said and said != before:", "    if said:", "⑰"),
    ("папка в итоге не названа", CLEAN, "else folders + lines[start:]", "else lines[start:]", "⑰"),
    ("итог «нечего убирать» назван", CLEAN, 'if done.returncode == 0 and "перенесено 0 " in lines[start] else', "if False else", "⑰"),
    ("оборванная уборка не названа", CLEAN, '    if mark and not mark["ended"]:', "    if False:", "⑰"),
    ("только что начатая принята за оборванную", CLEAN, "STARTING_S = 60 ", "STARTING_S = 1 ", "⑰"),
    ("идущая принята за оборванную", CLEAN, "mezo_stand._pid_alive(mark[\"pid\"])", "False", "⑰"),
    ("причина падения не названа", CLEAN, "return folders + (refusals or [", "return folders + (refusals or [][:0] and [", "⑰"),
    ("длинный итог целиком", CLEAN, "LINES = 15 ", "LINES = 99 ", "⑰"),
    ("ровно порог — уже уборка", FOLDERS, "total_disk <= args.over_gb * GB", "total_disk < args.over_gb * GB", "⑱"),
    ("порог забыт", FOLDERS, "    if args.over_gb is not None and total_disk", "    if False and total_disk", "⑱"),
    ("команда с --folder только при замере", FOLDERS, "for line in unnamed or [", "for line in (unnamed if not args.apply else []) or [", "⑱"),
    ("порог без --apply молчит", FOLDERS, "    if args.over_gb is not None and not args.apply:", "    if False:", "⑱"),
    ("занятую отметку не заменяют", CLEAN, "    patiently(lambda: os.replace(draft, path))\n", "    os.replace(draft, path)\n", "㉑"),
    ("занятая отметка прочитана как испорченная", CLEAN, "patiently(lambda: path.read_text(encoding=\"utf-8\"))", "path.read_text(encoding=\"utf-8\")", "㉑"),
    ("чат в метку каталога не записан", "vnext/prototype/mezo_stand.py", 'chat=os.environ.get("CLAUDE_CODE_SESSION_ID", ""))', 'chat="")', "⑲"),
    ("названы и каталоги моложе часа", "scripts/mezo_stand.py", 'float(fields["at_ts"]) > SIGN_FRESH_S:', 'float(fields["at_ts"]) > 0:', "⑲"),
    ("временных каталогов всегда один", "scripts/mezo_stand.py", "временных каталогов: {len(kept)}", "временных каталогов: 1", "⑲"),
    ("каталог старше часа не назван", "scripts/mezo_stand.py", 'float(fields["at_ts"]) > SIGN_FRESH_S:', 'float(fields["at_ts"]) > 2 * SIGN_FRESH_S:', "⑲"),
    ("названы каталоги чужих чатов", "scripts/mezo_stand.py", '(fields.get("chat"), fields.get("stand")) == (chat, _real(temp / name))',
     'fields.get("stand") == _real(temp / name)', "⑲"),
    ("провал карточки закрытием не считается", "scripts/backlog.py", 'None) in ("done", "failed"):', 'None) in ("done",):', "⑲"),
    ("каталоги названы и при сдаче на приёмку", "scripts/backlog.py", 'None) in ("done", "failed"):', "None):", "⑲"),
    ("команда уносит и чужие каталоги", "vnext/prototype/janitor-stands.py", " or (own is not None and d not in own):", ":", "⑲"),
    ("свой каталог ждёт общего срока", "vnext/prototype/janitor-stands.py", "a.all = a.all or own is not None", "a.all = a.all", "⑲"),
    ("при нехватке места каталоги чата удалены насовсем", "vnext/prototype/janitor-stands.py", "PRESSURE_SHORT and own is None", "PRESSURE_SHORT", "⑲"),
    ("каталоги чата удалены насовсем, хотя в плане Корзина", "vnext/prototype/janitor-stands.py", "if not short or current.state", "if current.state", "⑲"),
    ("каталог без номера чата принят за свой", "scripts/mezo_stand.py", '(fields.get("chat"), ', '(fields.get("chat") or chat, ', "⑲"),
    ("подсказка о приёмщике — коротким именем", "scripts/backlog.py", '        "tool": f"python', '        "tools": f"python', "⑲"),
    ("в подсказке не названа чужая база", "scripts/backlog.py", 'f" --db {Path(a.db).as_posix()}"),', '""),', "⑲"),
    ("сводка молчит об объявлениях", "scripts/role-brief.py", '    section("объявления", broadcasts, out)', "    pass", "⑳"),
    ("в сводке час последнего объявления", "scripts/role-brief.py", "waiting[0][2]", "waiting[-1][2]", "⑳"),
    ("папки закрытых чатов названы всем", "scripts/role-brief.py", "        if find_coordinator(conn)[0] != role:", "        if False:", "⑳"),
    ("координатор о папках не узнал", "scripts/role-brief.py", '    section("папки закрытых чатов", closed_folders, out)', "    pass", "⑳"),
    ("папок закрытых чатов всегда одна", "scripts/role-brief.py", "ЗАКРЫТЫХ ЧАТОВ: {len(chats)}", "ЗАКРЫТЫХ ЧАТОВ: 1", "⑳"),
    ("папка живого чата среди закрытых", FOLDERS, "if chat.lower() not in owners and (", "if (", "⑳"),
    ("чат чужого контура среди закрытых", FOLDERS, "(name == contour or chat.lower() in known) and not linked", "not linked", "⑳"),
    ("пустая папка среди закрытых", FOLDERS, "sp.is_dir() and any(sp.iterdir()):", "sp.is_dir():", "⑳"),
    ("ключ приложения в команде неверен", HANDLER, "--annex, раздел", "--приложение, раздел", "⑮"),
)


def judge(stand: Stand, marks, fall: bool = False) -> list[str]:
    """Случай упал — он не прошёл, причина названа, остальные идут дальше; fall — падение отдать зовущему."""
    FAILED.clear()
    for mark in marks:
        HEARD.clear()
        stand.fresh()
        try:
            CASES[mark](stand)
        except Exception as error:      # noqa: BLE001 — случай разбирает чужой вывод и падает чем угодно
            if fall:
                raise
            case(mark, "случай упал", {f"{type(error).__name__}: {error}": False})
    return list(FAILED)


def broken(stand: Stand, name: str, sample: str, change: str, mark: str) -> tuple[bool, str]:
    """Поломка в копии: случай обязан её заметить, а не упасть вместе с ней."""
    target = stand.scripts / name.removeprefix("scripts/") if name.startswith("scripts/") else stand.root / "vnext-tools" / Path(name).name
    whole = target.read_bytes()
    text = whole.decode("utf-8").replace("\r\n", "\n")
    if text.count(sample) != 1:
        return False, f"образец стоит {text.count(sample)} раз вместо одного — ломать нечего"
    target.write_text(text.replace(sample, change), encoding="utf-8", newline="\n")
    try:
        return judge(stand, [mark], fall=True) == [mark], f"случай {mark}"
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
