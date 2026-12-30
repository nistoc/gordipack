#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: команды ленты, стартовая сводка роли и напоминания читают базу через службу.

ПОВОД (карточка 806, пункт ①). Прежде каждая из этих программ открывала файл базы сама. Теперь файл открывает служба, и у
трёх родов программ разные обещания на случай, когда её нет: команда роли отвечает кодом 69 и причиной; напоминание не роняет
и не задерживает того, кто его позвал; записка, уже легшая в базу, не называется неотправленной.

ЧТО СУДИТСЯ — на стенде, живой базы приёмка не касается:
  ① сводка роли: разделы по данным базы, файл базы не открыт, процессов службы три — чтение и два раздела, которые считает она
  ② наказы пересоздания, ③ опрос заявок, ④ письмо соседнему контуру, ⑤ чтение ленты с подтверждением, ⑦ карточка роли —
    отвечают по данным базы, файл базы не открыт
  ⑥ записка: легла одна строка, повтор остановлен кодом 3 с её номером, молчащий адресат и память роли названы; холостой
    прогон ничего не записал и сказал об этом в начале и в конце; файл базы не открыт
  ⑧ напоминание о непрочитанном при слове человека, ⑨ наблюдение за лентой, ⑩ строка примера для расширения turn-status —
    считают по базе, файл базы не открыт
  ⑪ службы нет: команды роли отвечают кодом 69 и причиной, в потоке вывода пусто; у сводки — слова «это не пустой наказ»
  ⑫ службы нет: напоминание печатает одну строку «счёт непрочитанного не снят» с причиной, код 0
  ⑬ службы нет: наблюдение называет неудачный опрос и не падает
  ⑭ службы нет или нет её клиента: пример молчит, код 0; причину говорит --explain
  ⑮ службы нет до записи: «НЕ записано», велено сказать владельцу, код 69, в базе ничего не прибавилось
  ⑯ служба замолчала сразу после записи: код 0, номер записки назван, непроверенное названо словами
  ⑰ служба умерла посреди сводки: код 69, начала сводки в выводе нет
  ⑱ наблюдение: два опроса — одна служба; служба умерла между опросами — следующий заводит новую и говорит об этом
  ⑲ служба зависла: напоминание отпускает ход человека в срок и говорит об этом
  ⑳ шаг, включающий отказ записи мимо службы, признаёт write-message.py клиентом службы: иначе новый контур не собрать
  ㉑ сводка печатает целиком право, навыки под задачу, умение и срок его годности, приёмщика и что изменилось в освободившемся
     инструменте; у длинного вопроса владельцу названы число оставшихся знаков и команда, у заголовка — «…»; своё право стоит
     раньше общего, помечено только общее
  ㉒ при пробуждении названы все открытые карточки роли, при чтении ленты — пять и число остальных
  ㉓ большой раздел памяти: текст для закрытия чата и отказ при потере раздела ведут в архив, а не к вырезанию
  ㉔ строка об отставании памяти: отставшая роль названа; нет представления messages_all — «НЕ посчитано», имя и «сперва сведите
    шаги схемы»; у пулов нет столбца навыков — сводка называет шаг схемы, а не шлёт к заводившему пул
  ㉕ числа контура и ошибки двойной записи: архив, исправленные, отметка роли в двух регистрах; сводка ошибок — по порядку
  ㉖ объявление о взятии просрочено: назван молчащий, отозвавшийся после срока — нет; объявления спрошены одним запросом;
    взятие снято — сигнал «держишь» не печатается
  ㉗ повтор записки ищется среди двадцати последних своих за полчаса, новые первыми
  ㉘ служба прежнего выпуска имени запроса не знает: команды отвечают кодом 69, кто падать не вправе — говорит об этом строкой;
    перечень программ и их слов — OLD_SERVICE
  ㉙ правило, заменённое другим, не действует: ритм, форма ответа и просмотр базы в сводке — «снято» или «не активно», будильник не
    заводится, шапки о переходе нет, строки сна нет, фаза не пишется; действующих в сводке одно, снятых после сохранения памяти шесть, всего семь

Открытия и запуски службы считает ловушка sys.addaudithook: она подключается к каждому запуску через sitecustomize.

ЗОВУТ ТАК:
    python bite-feed-commands-read.py             случаи
    python bite-feed-commands-read.py --break     и нарочные поломки в копиях программ (службу не собирает)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402
import mezo_wall     # noqa: E402

PACK = HERE.parent.parent
# Скрипты и схема пакета рядом — судим их; каталог назван средой или пакета рядом нет — тот каталог и схему его базы
SCHEMAS = [] if os.environ.get("MEZO_SCRIPTS_ROOT") else sorted(
    (PACK / "schema").glob("mezosync_v*.sql"), key=lambda p: int(p.stem.rpartition("_v")[2]))
SCRIPTS = PACK / "scripts" if SCHEMAS else mezo_target.scripts_root()
EXAMPLE = PACK / "plugins" / "turn-status" / "examples" / "unread-notes.py"
SECOND = ("role-card.py", "watch-feed.py", "signal-templates.py", "rules-to-skills.py")      # каталог vnext-tools контура
MEMORY = ("guard-phoenix-volume.py", "memory-records.py", "memory-archive.py")      # их зовёт запись памяти роли, оттуда же
OWN = ("role-brief.py", "role-prompts.py", "gordi-issue.py", "new-bridge-letter.py", "read-messages.py", "write-message.py",
       "dryrun.py", "unread-notes.py", "unread_digest.py", *SECOND)
NO_SERVICE = 69
ME, OTHER = "ALPHA", "BETA"
ORIGIN = "wall-origin.txt"
GUARD_STEP = "20261203-wall-write-guard.py"

# Обработчики событий: их зовёт не команда, а entry.py
HOOK_EVENTS = {"unread_digest.py": "UserPromptSubmit", "session_start.py": "SessionStart"}
# Служба прежнего выпуска: начала имён, которых она не знает → что обещано программам, которые эти имена зовут: вызов, код и
# слова перед причиной. Код 69 — отказ: причина в потоке ошибок, вывод пуст, только чтение памяти успевает напечатать заголовок. Новый
# выпуск с запросами по имени дописывает своё
OLD_SERVICE = {"feed|card": (
    (f"read-messages.py --role {ME}", NO_SERVICE, ()),
    (f"read-messages.py --role {ME} --ack aaaa-bbbb", NO_SERVICE, ()),
    (f"write-message.py --role {ME} --to {OTHER} --body записка", NO_SERVICE, ()),
    (f"role-brief.py --role {ME}", NO_SERVICE, ()),
    (f"role-prompts.py --role {ME}", NO_SERVICE, ()),
    ("stats.py", NO_SERVICE, ()),
    ("check-errors.py", NO_SERVICE, ()),
    (f"signal-templates.py --role {ME} --to {OTHER}", NO_SERVICE, ()),
    (f"gordi-issue.py poll --role {OTHER} --fixture issues.json", NO_SERVICE, ()),
    (f"sync_backoff.py --role {ME}", NO_SERVICE, ()),
    ("unread_digest.py", 0, ("счёт непрочитанного не снят: ",)),
    ("session_start.py", 0, ("🧭 MEZO, старт чата: сводка не снята — ",)),
    (f"watch-feed.py --role {ME} --once", 0, ("опрос не удался, служба контура не ответила: ",)),
    (f"read-phoenix.py --role {ME}", 0, ("список открытых карточек НЕ ПОКАЗАН (служба контура не ответила: ",
                                         "машинный слой НЕ СОБРАН: служба контура не ответила (")),
    (f"unread-notes.py --role {ME} --explain", 0, ("служба контура не ответила: ",))),
    # прочие запросы ленты такая служба знает: подтверждение чтения обязано остановиться и на одном незнакомом
    "feed-batch": ((f"read-messages.py --role {ME} --ack aaaa-bbbb", NO_SERVICE, ()),),
    # служба прошлого выпуска не знает ровно этих двух
    "feed-debt|feed-calls": ((f"role-brief.py --role {ME}", NO_SERVICE, ()), ("session_start.py", 0, ("🧭 MEZO, старт чата: сводка не снята — ",)))}

# Открыл базу сам — строка «файл программы: база»; запустил службу — строка «служба: команда»
HOOK = '''import os
import sys


def note(event, args):
    line = None
    if event == "sqlite3.connect":
        line = f"{os.path.basename(sys._getframe(1).f_code.co_filename)}: {args[0]}"
    elif event == "subprocess.Popen" and "gordi-wall" in str(args[1]):
        line = f"служба: {args[1]}"
    if line:
        with open(os.environ["FEED_READ_LOG"], "a", encoding="utf-8") as out:
            out.write(line + "\\n")


sys.addaudithook(note)
'''

# Подставная служба: Python вместо исполняемого файла, а режим чтения и тело — файлы «read» и «body» в рабочем каталоге.
# Ответы даёт настоящая служба; молчит подставная по приказу среды или как только тело что-то записало, —
# кроме прежней: та отвечает и после записи, только имён не знает. Имена спрошенных запросов она
# складывает в файл «asked»; FEED_OLD — начала имён, которых прежняя служба не знает: ей они уходят искажёнными
READ = r'''import os, re, subprocess, sys
stop_after, asked = int(os.environ.get("FEED_STOP_AFTER") or 0), 0
real = subprocess.Popen([os.environ["FEED_SERVICE"], "read"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
for line in sys.stdin.buffer:
    asked += 1
    if os.environ.get("FEED_HANG"):
        sys.stdin.buffer.read()
        break
    if asked > stop_after > 0 or os.path.exists("written") and not os.environ.get("FEED_OLD"):
        break
    name = re.search(rb'"op": "named", "name": "([a-z-]+)"', line)
    if name:
        with open("asked", "ab") as out:
            out.write(name[1] + b"\n")
        if re.match(os.environ.get("FEED_OLD") or "$", name[1].decode()):
            line = line.replace(name[0], name[0][:-1] + b'-of-tomorrow"')
    real.stdin.write(line)
    real.stdin.flush()
    sys.stdout.buffer.write(real.stdout.readline())
    sys.stdout.buffer.flush()
real.stdin.close()
real.wait()
'''
BODY = '''import os, subprocess, sys
code = subprocess.run([os.environ["FEED_SERVICE"], "body", *sys.argv[1:]]).returncode
if sys.argv[1] == "feed-write":
    open("written", "w").close()
sys.exit(code)
'''

# Три опроса наблюдения одной программой; перед третьим служба убита
WATCH = r'''# -*- coding: utf-8 -*-
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("watch_feed", Path(__file__).with_name("watch-feed.py"))
watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watch)
import mezo_read
state, service, said = {}, {}, []
for turn in range(3):
    if turn == 2:
        for running in mezo_read._services.values():
            running.process.kill()
            running.process.wait()
    said.append(watch.poll_feed(Path(sys.argv[1]), sys.argv[2], state, service))
print(json.dumps(said, ensure_ascii=False))
'''

VERDICT = r'''# -*- coding: utf-8 -*-
import importlib.util, os, sys
spec = importlib.util.spec_from_file_location("guard_step", sys.argv[1])
step = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step)
print(*step.client_verdict(sys.argv[2], [os.path.dirname(sys.argv[2])], {"messages"}))
'''

# Последняя строка чтения ленты: сон, пока правило ритма действует, иначе — только счёт нового
SLEEP_LINE = "import sys, sync_backoff\nprint(sync_backoff.reader_line(*sys.argv[1:]))\n"

# Служба, которая старше запросов к правилам, правам, ролям и записям о себе
OLD_SERVICE["rule|role|right|meta"] = (
    ("rules-from-pack.py", NO_SERVICE, ()),
    ("rules-from-pack.py --summary", 2, ()),
    ("rules-from-pack.py --summary --source pack", 2, ()),       # так её зовёт обновление контура
    ("share-rules.py --to near --diff", NO_SERVICE, ()),
    (f"role-brief.py --role {ME}", NO_SERVICE, ()),
    (f"role-card.py --role {ME}", NO_SERVICE, ()),
    (f"role-prompts.py --role {ME}", NO_SERVICE, ()),
    (f"read-phoenix.py --role {ME}", NO_SERVICE, ()),
    ("md-phase.py", NO_SERVICE, ()),
    (f"write-message.py --role {ME} --to {OTHER} --body записка", NO_SERVICE, ()),
    (f"sync_backoff.py --role {ME}", NO_SERVICE, ()),
    (f"rebirth-mark.py --role {ME} --list", NO_SERVICE, ()),
    (f"new-bridge-letter.py --role {ME} --to COORD@onto --kind ask --topic proba --file letter.md --box bridges/stand-onto --dry-run",
     NO_SERVICE, ()),
    ("rules-to-skills.py --out skills", NO_SERVICE, ()),
    (f"signal-templates.py --role {ME} --to {OTHER}", NO_SERVICE, ()),
    ("stats.py", NO_SERVICE, ()),
    ("unread_digest.py", 0, ("счёт непрочитанного не снят: ",)),
    (f"read-messages.py --role {ME}", 0, ("новое с прошлого чтения НЕ ПОСЧИТАНО (NoService: ",)))

# Правила, о которых спрашивают программы ㉙
ASKED_RULES = ("sync-alarm-in-chat", "owner-reply-format", "periscope-viewer", "md-to-sqlite-phased-cutover", "sync-sleep-backoff")


def ago(**span) -> str:
    """Час, который был столько назад, — как его пишет база."""
    return f"{datetime.now(timezone.utc) - timedelta(**span):%Y-%m-%d %H:%M:%S}"


def tool(name: str) -> Path:
    """Файл испытуемой программы: среди скриптов, иначе рядом с приёмкой."""
    return next((folder / name for folder in (SCRIPTS, HERE) if (folder / name).is_file()), SCRIPTS / name)


class Stand:
    """Стенд: каталог контура с копиями программ, своя база, ловушка открытий, подставная служба."""

    def __init__(self, root: Path):
        self.root = root
        self.scripts = root / ".mezosync" / "scripts"
        self.second = root / "vnext-tools"
        self.db = root / ".mezosync" / "mezosync.db"
        self.log = root / "log.txt"
        self.bridge = root / "bridges" / "stand-onto"
        self.bridge.mkdir(parents=True)
        shutil.copytree(SCRIPTS, self.scripts, ignore=shutil.ignore_patterns("__pycache__", "bite-*", ORIGIN + "*"))
        for name in (*SECOND, *MEMORY):
            mezo_stand.copy_tool(tool(name), self.second)
        (self.second / "watch_probe.py").write_text(WATCH, encoding="utf-8", newline="\n")
        (self.second / "verdict_probe.py").write_text(VERDICT, encoding="utf-8", newline="\n")
        (self.scripts / "sleep_line.py").write_text(SLEEP_LINE, encoding="utf-8", newline="\n")
        self.example = EXAMPLE.is_file()
        if self.example:
            (root / "tools").mkdir()
            shutil.copy2(EXAMPLE, root / "tools")
        (root / "hook").mkdir()
        (root / "hook" / "sitecustomize.py").write_text(HOOK, encoding="utf-8", newline="\n")
        (root / "read").write_text(READ, encoding="utf-8", newline="\n")
        (root / "body").write_text(BODY, encoding="utf-8", newline="\n")
        (root / "issues.json").write_text(json.dumps(
            [{"number": n, "title": f"заявка {n}", "createdAt": "2026-01-02T03:04:05Z", "comments": []} for n in (1, 2)]),
            encoding="utf-8")
        (root / "letter.md").write_text("Текст письма стенда.\n", encoding="utf-8")
        (root / "pack" / "rules").mkdir(parents=True)
        with closing(sqlite3.connect(root / "pack" / "rules" / "pack-rules.db")) as pack:
            pack.execute("CREATE TABLE pack_rules (rule_key TEXT)")
        self.exe = str(mezo_wall.locate(SCRIPTS / "mezo_wall.py"))
        self.service(self.exe)
        self.build_base()
        self.seed = mezo_stand.snapshot_db(self.db, root / "seed.db")

    def build_base(self) -> None:
        if SCHEMAS:
            con = sqlite3.connect(self.db)
            con.executescript(SCHEMAS[-1].read_text(encoding="utf-8"))
            con.close()
        else:
            mezo_stand.empty_db(mezo_paths.live_db(), self.db)
        order = subprocess.run([sys.executable, "-c", "import schema_step_order as s; print('\\n'.join(s.STEPS))"],
                               cwd=self.scripts, env=self.env(), capture_output=True, text=True, encoding="utf-8")
        for step in order.stdout.split():
            done = self.run(f".mezosync/scripts/migrations/{step}.py", "--db", str(self.db))
            if done.returncode != 0:
                mezo_stand.refuse(f"шаг схемы {step} на базе стенда ответил кодом {done.returncode}: {done.stderr[-300:]}")
        mezo_stand.seed_roles(self.db, [ME, OTHER])
        con = sqlite3.connect(self.db)
        for sql, *values in (
            ("UPDATE roles SET zone = 'зона стенда' WHERE role = ?", ME),
            ("UPDATE roles SET lifecycle_reason = 'Координатор стенда' WHERE role = ?", OTHER),
            ("UPDATE read_cursors SET updated_at = '2026-01-01 00:00:00'",),
            ("INSERT OR REPLACE INTO meta (key, value) VALUES ('group_name', 'stand')",),
            ("INSERT INTO messages (id, writer_role, body_md, priority, timestamp) "
             "VALUES (1, ?, 'первая записка стенда', 'high', '2026-01-01 00:00:00')", OTHER),
            ("INSERT INTO messages (id, writer_role, body_md, timestamp) "
             "VALUES (2, ?, 'вторая записка стенда', '2026-01-01 00:00:00')", OTHER),
            ("INSERT INTO message_addressee (message_id, role, kind) VALUES (2, ?, 'to')", ME),
            ("INSERT INTO backlog (id, role, title, status, tags) VALUES (1, ?, 'карточка стенда', 'open', '[\"gordi-issue #1\"]')", ME),
            ("INSERT INTO backlog (id, role, title, body_md) VALUES (2, ?, 'чужая карточка', 'ждёт ALPHA')", OTHER),
            ("INSERT INTO phoenix (role, section, body, saved_at) VALUES (?, 'state', 'память стенда', '2026-01-01 00:00:00')", ME),
            ("INSERT INTO role_skill (role, skill, evidence, measured_at, written_by) "
             "VALUES (?, 'умение стенда', 'проверено на стенде', '2026-01-01 00:00:00 UTC', ?)", ME, ME),
            # записей роли после сохранения памяти — четыре, записка случая ⑥ станет пятой: тогда и звучит напоминание
            *(("INSERT INTO backlog_events (backlog_id, at, actor_role, event_type) VALUES (1, ?, ?, 'comment')",
               f"2026-01-02 00:0{i}:00", ME) for i in range(4))):
            con.execute(sql, values)
        con.commit()
        con.close()

    def fresh(self) -> None:
        """База как после посева; следов прежних запусков нет."""
        mezo_stand.snapshot_db(self.seed, self.db)      # не байтами файла: журнал WAL прошлого случая остался бы рядом
        for junk in (self.root / "written", self.root / "asked", *self.second.glob(".watch-state-*")):
            junk.unlink(missing_ok=True)

    def service(self, exe) -> None:
        """Адрес службы для всех программ стенда: настоящая, подставная (sys.executable) или путь в никуда."""
        for folder in (self.scripts, self.second):
            (folder / ORIGIN).write_text(f"{Path(exe).as_posix()}\n{folder.resolve().as_posix()}\n", encoding="utf-8", newline="\n")

    def env(self, **extra) -> dict:
        env = mezo_stand.stand_env(self.root, PYTHONPATH=str(self.root / "hook"), FEED_READ_LOG=str(self.log),
                                   PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", MEZO_ROLE=ME,
                                   MEZO_LIVE_DB=str(self.db), **extra)
        for name in ("MEZO_LEASE_TEST", "MEZO_LEASE_BYPASS", "MEZO_SCRIPTS_ROOT"):
            env.pop(name, None)
        return env

    def run(self, script: str, *args: str, limit: float = 180, said: str = "", **extra) -> subprocess.CompletedProcess:
        self.log.write_text("", encoding="utf-8")
        command = [sys.executable, str(self.root / script), *args]
        try:
            return subprocess.run(command, env=self.env(**extra), cwd=self.root, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", input=said, timeout=limit)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(command, -1, "", f"не ответила за {limit} с")

    def command(self, name: str, *args: str, **extra) -> subprocess.CompletedProcess:
        return self.run(f".mezosync/scripts/{name}", *args, **extra)

    def digest(self, event: str = "UserPromptSubmit", **extra) -> subprocess.CompletedProcess:
        """Строка о непрочитанном или сводка при старте так, как их получает чат: событие — на вход entry.py, текст — из её ответа."""
        r = self.run(".mezosync/scripts/hooks/entry.py", limit=60, said=json.dumps({"hook_event_name": event, "session_id": "stand"}), **extra)
        r.stdout = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout else ""
        return r

    def copy_of(self, name: str) -> Path:
        """Копия программы, которую зовут случаи."""
        folder = {EXAMPLE.name: self.root / "tools", GUARD_STEP: self.scripts / "migrations",
                  "unread_digest.py": self.scripts / "hooks"}.get(name, self.scripts)
        return (self.second if name in SECOND else folder) / name

    def writer_verdict(self) -> subprocess.CompletedProcess:
        """Клиент ли службы write-message.py — судит функция шага схемы."""
        return self.run("vnext-tools/verdict_probe.py", str(self.copy_of(GUARD_STEP)), str(self.copy_of("write-message.py")))

    def opened(self) -> list[str]:
        """Кто из испытуемых программ открыл базу сам. Соседние модули судит своя приёмка."""
        return [x for x in self.log.read_text(encoding="utf-8").splitlines() if x.split(":")[0] in OWN]

    def started(self) -> int:
        return sum(x.startswith("служба:") for x in self.log.read_text(encoding="utf-8").splitlines())

    def add(self, sql: str, values) -> None:
        con = sqlite3.connect(self.db)
        con.execute(sql, values)
        con.commit()
        con.close()

    def put(self, table: str, **fields) -> None:
        self.add(f"INSERT INTO {table} ({', '.join(fields)}) VALUES ({', '.join('?' * len(fields))})", tuple(fields.values()))

    def note(self, number: int, writer: str = OTHER, text: str = "", to: str = "", kind: str = "to", **fields) -> None:
        """Записка; to и kind — её строка в таблице адресатов."""
        self.put("messages", id=number, writer_role=writer, body_md=text or f"записка {number}", **fields)
        if to:
            self.put("message_addressee", message_id=number, role=to, kind=kind)

    def asked(self, script: str, *args: str) -> tuple:
        """Ответ программы и имена запросов, которые она задала службе."""
        (self.root / "asked").unlink(missing_ok=True)
        self.service(sys.executable)
        r = self.command(script, *args, FEED_SERVICE=self.exe)
        self.service(self.exe)
        return r, (self.root / "asked").read_text(encoding="utf-8").split() if (self.root / "asked").exists() else []

    def rows(self, sql: str, *values) -> list:
        con = sqlite3.connect(self.db)
        try:
            return con.execute(sql, values).fetchall()
        finally:
            con.close()


def judge(stand: Stand, only=None, show=True) -> list[str]:
    """Прогнать случаи; вернуть номера не прошедших."""
    failed: list[str] = []

    def case(number: str, name: str, checks: dict, *runs) -> None:
        bad = [what for what, ok in checks.items() if not ok]
        if bad:
            failed.append(number)
        if show:
            print(f"{'🔴' if bad else '✅'} {number} {name}")
            for line in ([f"не сошлось: {'; '.join(bad)}"] + [tail(r) for r in runs]) if bad else ():
                print("     " + line)

    def wanted(number: str) -> bool:
        if only is not None and number not in only:
            return False
        stand.fresh()
        return True

    def tail(r) -> str:
        return f"код {r.returncode} · вывод: {r.stdout.strip()[-400:]!r} · ошибки: {r.stderr.strip()[-500:]!r}"

    def answered(r, code=0) -> dict:
        return {f"код {code}": r.returncode == code, "без трассировки": "Traceback" not in r.stderr,
                "файл базы не открыт": not stand.opened()}

    def refused(r) -> dict:
        return {"код 69": r.returncode == NO_SERVICE, "причина": "служба не найдена или не запустилась" in r.stderr,
                "вывод пуст": not r.stdout, "без трассировки": "Traceback" not in r.stderr}

    nowhere = stand.root / "нет" / mezo_wall.EXE_NAME
    commands = {
        "①": ("role-brief.py", "--role", ME), "②": ("role-prompts.py", "--role", ME),
        "③": ("gordi-issue.py", "poll", "--role", OTHER, "--fixture", str(stand.root / "issues.json")),
        "④": ("new-bridge-letter.py", "--role", ME, "--to", "COORD@onto", "--kind", "ask", "--topic", "proba", "--file",
              str(stand.root / "letter.md"), "--box", str(stand.bridge), "--dry-run"),
        "⑤": ("read-messages.py", "--role", ME)}
    note = ("write-message.py", "--role", ME, "--body", "записка приёмки", "--to", OTHER)

    if wanted("①"):
        for number, minutes in ((3, 130), (4, 310)):
            stand.put("backlog", id=number, role=ME, title="сданная карточка", status="in_review", updated_at=ago(minutes=minutes))
        r = stand.command(*commands["①"])
        case("①", "сводка роли отвечает по базе, процессов службы три", {
            **answered(r), "зона роли": f"РОЛЬ {ME} [alive] · зона: зона стенда" in r.stdout,
            "умение роли": "умение стенда" in r.stdout, "чужая карточка": "карточка #2" in r.stdout,
            "сданные — по часу правки, старые первыми":
            re.findall(r"карточка #(\d+) \((\d+) ч на полке", r.stdout) == [("4", "5"), ("3", "2")],
            "новое посчитано": "раздел не построен" not in r.stdout, "разделы прочитаны": "НЕ ПРОЧИТАН" not in r.stdout,
            f"процессов службы три, а их {stand.started()}": stand.started() == 3}, r)
    if wanted("②"):
        stand.note(3, ME)
        stand.put("tracks", track_id="POOL", title="пул стенда")
        for number, role, status, pool in ((3, ME, "open", "POOL"), (4, ME, "in_progress", "POOL"), (5, ME, "open", None),
                                           (6, OTHER, "open", "POOL")):
            stand.put("backlog", id=number, role=role, title="дело стенда", status=status, parent_track=pool)
        r = stand.command(*commands["②"])
        case("②", "наказы пересоздания собраны по базе", {
            **answered(r), "имя контура": "контура мезосинк stand" in r.stdout,
            "долг ленты — без своей записки": "Шаг 3 — лента (долг ~2 записок)" in r.stdout,
            "карточки роли в пуле, по номеру, и только они": re.findall(r"^   карточка #(\d+) — ", r.stdout, re.M) == ["3", "4"]}, r)
    if wanted("③"):
        r = stand.command(*commands["③"])
        case("③", "опрос заявок находит карточку по базе", {
            **answered(r), "карточка заявки 1": "карточка #1 (open)" in r.stdout, "заявка 2 без карточки": "БЕЗ КАРТОЧКИ" in r.stdout}, r)
    if wanted("④"):
        r = stand.command(*commands["④"])
        opened = stand.opened()
        stranger = stand.command("new-bridge-letter.py", "--role", "GAMMA", *commands["④"][3:])
        case("④", "письмо соседнему контуру: имя контура и роли — из базы", {
            **answered(stranger, 1), "код 0": r.returncode == 0, "файл базы не открыт и при годной роли": not opened,
            "автор": f"{ME}@stand" in r.stdout, "чужая роль отклонена": "нет в реестре ролей" in stranger.stdout + stranger.stderr},
             r, stranger)
    if wanted("⑤"):
        r = stand.command(*commands["⑤"])
        opened = stand.opened()
        token = (stand.rows("SELECT token FROM read_batches WHERE role = ?", ME) or [("нет",)])[-1][0]
        ack = stand.command("read-messages.py", "--role", ME, "--ack", token)
        case("⑤", "лента прочитана и подтверждена", {
            **answered(ack), "код чтения 0": r.returncode == 0, "файл базы не открыт при чтении": not opened,
            "адресованная записка телом": "вторая записка стенда" in r.stdout,
            "отметка прочитанного": stand.rows("SELECT last_read_id FROM read_cursors WHERE reader_role = ?", ME) == [(2,)]}, r, ack)
    if wanted("⑥"):
        dry = stand.command(*note, "--dry-run")
        after_dry, opened = stand.rows("SELECT count(*) FROM messages"), stand.opened()
        sent = stand.command(*note)
        opened += stand.opened()
        again = stand.command(*note)
        case("⑥", "записка легла один раз, повтор остановлен, холостой прогон ничего не записал", {
            **answered(again, 3), "коды 0": dry.returncode == sent.returncode == 0, "файл базы не открыт ни разу": not opened,
            "холостой прогон ничего не записал": after_dry == [(2,)],
            "о нём сказано в начале и в конце": dry.stderr.count("⟨ХОЛОСТОЙ ПРОГОН⟩") == 1 and dry.stderr.count("⟨ХОЛОСТОЙ ПРОГОН ЗАВЕРШЁН⟩") == 1,
            "номер назван": f"OK #3 [{ME}]" in sent.stdout, "записка одна": stand.rows("SELECT count(*) FROM messages") == [(3,)],
            "повтор называет её номер": "ЧТО #3 " in again.stderr,
            "молчащий адресат назван": "НЕ ПОДАВАЛ ПРИЗНАКОВ ЖИЗНИ" in sent.stdout,
            "память роли названа": f"⏳ память роли {ME} (раздел state) сохранена" in sent.stdout}, dry, sent, again)
    if wanted("⑦"):
        r = stand.run("vnext-tools/role-card.py", "--role", ME)
        case("⑦", "карточка роли собрана по базе", {**answered(r), "зона": "зона стенда" in r.stdout, "умение": "умение стенда" in r.stdout}, r)
    if wanted("⑧"):
        for number, text, priority in ((3, "", "high"), (4, "", "high"), (5, "", "critical"), (6, f"@{ME} взгляни", "normal")):
            stand.note(number, text=text, priority=priority)
        stand.note(7, ME, priority="high")
        r = stand.digest()
        case("⑧", "напоминание считает непрочитанное: всего, самых срочных, адресованных, важных", {
            **answered(r), "счёт обеих ролей": r.stdout.splitlines()[:1] and r.stdout.splitlines()[0].endswith(
                f": {ME} 6 🔴1 ✉2 ⚠3 · {OTHER} 1 ⚠1"), "поток ошибок пуст": not r.stderr}, r)
    if wanted("⑨"):
        first = stand.run("vnext-tools/watch-feed.py", "--role", ME, "--once")
        stand.note(3, text=f"@{ME} новая записка")
        stand.note(4, to=ME)
        stand.note(5, to=ME, kind="cc")
        stand.note(6, ME, priority="high")
        stand.note(7, priority="critical")
        stand.note(8)
        r = stand.run("vnext-tools/watch-feed.py", "--role", ME, "--once")
        case("⑨", "наблюдение называет адресованное роли и важное: копию, своё и прочее — нет", {
            **answered(r), "точка отсчёта": "записка #2" in first.stdout,
            "события": re.findall(r"📨 лента: #(\d+) от (\w+) \([-\d: ]+ UTC, ([^,)]+)\)", r.stdout) == [
                ("3", OTHER, "адресовано тебе"), ("4", OTHER, "адресовано тебе"), ("7", OTHER, "важность critical")]}, first, r)
    if stand.example and wanted("⑩"):
        r = stand.run("tools/unread-notes.py", "--role", ME)
        case("⑩", "пример для turn-status считает непрочитанное", {
            **answered(r), "счёт": "2 непрочитанные записки (из них чужих 2)" in r.stdout, "поток ошибок пуст": not r.stderr}, r)
        # от hook приходит имя записи разговора, а в session_id реестра — адрес чата: у настольного приложения они разные
        stand.put("role_sessions", role=ME, address="alpha [1a2b3c]", session_id="local_stand-address", transcript_id="Stand-Talk",
                  noted_at=ago(), noted_by=ME)
        talk, address, nobody = (stand.run("tools/unread-notes.py", "--session-id", who) for who in ("stand-talk", "stand-address", "stand-nobody"))
        stand.add("ALTER TABLE role_sessions DROP COLUMN transcript_id", ())
        older = stand.run("tools/unread-notes.py", "--session-id", "local_stand-address")
        case("⑩", "пример узнаёт чат по записи разговора и по адресу, чужого не узнаёт", {
            **{f"{name}: {what}": ok for name, r in (("по записи разговора", talk), ("по адресу", address), ("столбца записи ещё нет", older))
               for what, ok in {**answered(r), "счёт": "2 непрочитанные записки" in r.stdout, "поток ошибок пуст": not r.stderr}.items()},
            "незнакомый чат": "Этот чат не записан в реестр ролей" in nobody.stdout}, talk, address, older, nobody)

    if wanted("⑪"):
        stand.service(nowhere)
        done = {name: stand.command(*args) for name, args in commands.items()}
        done["подтверждение"] = stand.command("read-messages.py", "--role", ME, "--ack", "aaaa-bbbb")
        done["карточка роли"] = stand.run("vnext-tools/role-card.py", "--role", ME)
        stand.service(stand.exe)
        case("⑪", "службы нет: команды роли отвечают кодом 69 и причиной", {
            **{f"{name}: {what}": ok for name, r in done.items() for what, ok in refused(r).items()},
            "сводка: это не пустой наказ": "НАКАЗ НЕ СОБРАН" in done["①"].stderr}, *done.values())
    if wanted("⑫"):
        stand.service(nowhere)
        r = stand.digest()
        stand.service(stand.exe)
        case("⑫", "службы нет: напоминание говорит одной строкой, код 0", {
            **answered(r), "одна строка с причиной": len(r.stdout.splitlines()) == 1 and "счёт непрочитанного не снят: " in r.stdout
            and mezo_wall.EXE_NAME in r.stdout, "поток ошибок пуст": not r.stderr}, r)
    if wanted("⑬"):
        stand.service(nowhere)
        r = stand.run("vnext-tools/watch-feed.py", "--role", ME, "--once")
        stand.service(stand.exe)
        case("⑬", "службы нет: наблюдение называет неудачный опрос и не падает", {
            **answered(r), "причина": "опрос не удался, служба контура не ответила: " in r.stdout, "поток ошибок пуст": not r.stderr}, r)
    if stand.example and wanted("⑭"):
        checks, runs = {}, []
        client, away = stand.scripts / "mezo_read.py", stand.root / "mezo_read.away"
        for state in ("службы нет", "клиента нет"):
            if state == "службы нет":
                stand.service(nowhere)
            else:
                client.replace(away)
            silent = stand.run("tools/unread-notes.py", "--role", ME)
            said = stand.run("tools/unread-notes.py", "--role", ME, "--explain")
            if state == "службы нет":
                stand.service(stand.exe)
            else:
                away.replace(client)
            reason = "служба контура не ответила: " if state == "службы нет" else "читать базу нечем: "
            checks.update({f"{state}: молчание, код 0": (silent.returncode, silent.stdout, silent.stderr) == (0, "", ""),
                           f"{state}: причина по --explain": said.returncode == 0 and not said.stdout and said.stderr.startswith(reason)})
            runs += [silent, said]
        case("⑭", "службы или её клиента нет: пример молчит, причину говорит --explain", checks, *runs)
    if wanted("⑮"):
        stand.service(nowhere)
        done = {"записка": stand.command(*note), "с разбором письма": stand.command(*note, "--reviewed", "letter.md"),
                "холостой прогон": stand.command(*note, "--dry-run"), "статус": stand.command(*note[:3], "--poll", "занята")}
        stand.service(stand.exe)
        case("⑮", "службы нет до записи: «НЕ записано», код 69", {
            **{f"{name}: {what}": ok for name, r in done.items() for what, ok in refused(r).items()},
            **{f"{name}: велено сказать владельцу": f"{'статус роли НЕ записан' if name == 'статус' else 'записка НЕ записана'}; "
               "скажи владельцу живым словом" in r.stderr for name, r in done.items()},
            "в базе ничего не прибавилось": stand.rows("SELECT (SELECT count(*) FROM messages), (SELECT count(*) FROM role_status)") == [(2, 0)]},
             *done.values())
    if wanted("⑯"):
        stand.service(sys.executable)
        r = stand.command(*note, FEED_SERVICE=stand.exe)
        stand.service(stand.exe)
        case("⑯", "служба замолчала сразу после записи: записка названа записанной", {
            **answered(r), "записка одна": stand.rows("SELECT count(*) FROM messages") == [(3,)], "номер назван": f"OK #3 [{ME}]" in r.stdout,
            "молчание адресатов не проверено": "давно ли молчат адресаты, не проверено" in r.stderr,
            "достижимость не сверена": "НЕ сверена: служба не ответила — " in r.stdout,
            "подсказка о памяти не собрана": "давно ли сохранена память, узнать не удалось: " in r.stdout}, r)
    if wanted("⑰"):
        stand.service(sys.executable)
        r = stand.command(*commands["①"], FEED_SERVICE=stand.exe, FEED_STOP_AFTER="12")
        stand.service(stand.exe)
        case("⑰", "служба умерла посреди сводки: код 69, начала сводки нет", {
            **refused(r), "умерла посреди чтения": "служба замолчала посреди чтения" in r.stderr, "НАКАЗ НЕ СОБРАН": "НАКАЗ НЕ СОБРАН" in r.stderr}, r)
    if wanted("⑱"):
        r = stand.run("vnext-tools/watch_probe.py", str(stand.db), ME)
        said = json.loads(r.stdout) if r.returncode == 0 else [[], [], []]
        case("⑱", "два опроса — одна служба; умерла — следующий опрос заводит новую и говорит об этом", {
            **answered(r), "второй опрос молчит": said[1] == [], "служб за всё время две": stand.started() == 2,
            "третий опрос назвал замену": len(said[2]) == 1 and "умерла после прошлого опроса — заведена новая" in said[2][0]}, r)
    if wanted("⑲"):
        stand.service(sys.executable)
        r = stand.digest(FEED_SERVICE=stand.exe, FEED_HANG="1")
        stand.service(stand.exe)
        case("⑲", "служба зависла: напоминание отпускает ход в срок", {
            **answered(r), "сказано о сроке": "счёт непрочитанного не снят: служба не ответила за " in r.stdout}, r)
    if wanted("⑳"):
        r = stand.writer_verdict()
        case("⑳", "шаг, включающий отказ записи мимо службы, признаёт писателя ленты клиентом службы", {
            **answered(r), "признан": r.stdout.strip() == "True клиент службы"}, r)
    if wanted("㉑"):
        stand.put("role_rights", role="ALL", right_key="right-of-all", scope="право всех", kind="standing", authorized_by="владелец",
                  granted_at="2026-01-01 00:00:00", source_ref="стенд")
        stand.add("INSERT INTO role_rights (role, right_key, scope, kind, authorized_by, granted_at, source_ref) "
                  "VALUES (?, 'right-of-stand', ?, 'standing', 'владелец', '2026-01-01 00:00:00', 'стенд')",
                  (ME, "Отправлять записи стенда. " + "Слова права. " * 30 + "Кроме отправки за пределы стенда."))
        stand.add("INSERT INTO backlog (id, role, title, status, blocked_reason) VALUES (3, ?, ?, 'awaiting_word', ?)",
                  (ME, "Вопрос стенда", "Первая строка вопроса.\n" + "Довод стенда. " * 20))
        stand.add("INSERT INTO backlog (id, role, title, body_md) VALUES (4, ?, ?, 'ждёт ALPHA')", (OTHER, "Длинный заголовок " * 10))
        long = {name: f"{name}: " + "слова стенда " * 12 + f"конец — {name}." for name in
                ("навыки", "умение", "срок умения", "приёмщик", "перемена")}          # длиннее прежней обрезки, короче 200
        stand.add("INSERT INTO tracks (track_id, title, status, skills) VALUES ('TRACK-STAND', 'набор стенда', 'active', ?)", (long["навыки"],))
        stand.add("UPDATE backlog SET parent_track = 'TRACK-STAND' WHERE id = ?", (1,))
        stand.add("INSERT INTO role_skill (role, skill, evidence, measured_at, written_by, until_cond) "
                  "VALUES (?, ?, 'проверено на стенде', '2026-01-02 00:00:00 UTC', ?, ?)", (ME, long["умение"], ME, long["срок умения"]))
        stand.add("INSERT INTO backlog (id, role, title, status, reviewer) VALUES (5, ?, 'сдано на стенде', 'in_review', ?)", (ME, long["приёмщик"]))
        stand.add("INSERT INTO tool_leases (id, role, tools, reason, until_utc, released_at, note) "
                  "VALUES (1, ?, 'stand.py', 'правка стенда', '2026-01-01 00:00:00', datetime('now'), ?)", (OTHER, long["перемена"]))
        stand.add("INSERT INTO tool_lease_waits (lease_id, role, tool) VALUES (1, ?, 'stand.py')", (ME,))
        r = stand.command(*commands["①"])
        text = " ".join(r.stdout.split())
        asked = next((line for line in r.stdout.splitlines() if "Первая строка вопроса." in line), "")
        named = next((line for line in r.stdout.splitlines() if "карточка #4 " in line), "")
        case("㉑", "сводка: содержательное целиком, обрыв остального виден", {
            **answered(r), "право до последних слов": "Слова права. " * 30 + "Кроме отправки за пределы стенда." in text,
            **{f"{name} до последних слов": said in text for name, said in long.items()},
            "у вопроса — сколько осталось и команда": " знаков: python " in asked and asked.endswith("backlog.py show 3"),
            "своё право, потом общее, помечено общее": re.findall(r"· (right-of-\w+) \[standing(.*?)\]", r.stdout) == [
                ("right-of-stand", ""), ("right-of-all", ", общее")],
            "у заголовка — «…»": named.endswith("…")}, r)
    if wanted("㉒"):
        for number in range(11, 18):
            stand.add("INSERT INTO backlog (id, role, title, done_when) VALUES (?, ?, 'дело стенда', 'сделано')", (number, ME))
        numbers = [1, *range(11, 18)]
        woke, read = stand.command("read-phoenix.py", "--role", ME), stand.command(*commands["⑤"])
        listed = [[n for n in numbers if f"#{n} ○" in r.stdout] for r in (woke, read)]
        case("㉒", "при пробуждении видны все открытые карточки, при чтении ленты — пять", {
            **answered(read), "код чтения памяти 0": woke.returncode == 0, "при пробуждении все восемь": listed[0] == numbers,
            "остатка при пробуждении нет": "… и ещё 3" not in woke.stdout,
            "в ленте пять и число остальных": len(listed[1]) == 5 and "… и ещё 3" in read.stdout}, woke, read)
    if wanted("㉓"):
        stand.add("UPDATE phoenix SET body = ? WHERE role = ? AND section = 'state'", ("строка памяти стенда\n" * 1200, ME))
        farewell = stand.command(*commands["②"])
        lost = stand.command("save-phoenix.py", "--role", ME, "--section", "state", "--body", "строка памяти стенда\n" * 100)
        kept = stand.command("save-phoenix.py", "--role", ME, "--section", "state", "--confirm")
        move = f"memory-archive.py --role {ME} --section state --preview"
        case("㉓", "большой раздел: совет один — перенос в архив", {
            **answered(farewell), "закрытие чата: команда переноса": move in farewell.stdout,
            "закрытие чата: сохранить можно любой объём": "сохраняй как есть: сохранение проходит при" in farewell.stdout,
            "закрытие чата: резать не велено": not re.search("сожми|allow-shrink", farewell.stdout, re.I),
            "потеря раздела — отказ": lost.returncode == 1 and "⛔ ОТКАЗ: секция теряет" in lost.stderr,
            "в отказе перенос назван раньше ключа": 0 <= lost.stderr.find(move) < lost.stderr.find("скажи это словом: --allow-shrink"),
            "большой раздел при записи — сведение и перенос": kept.returncode == 0 and "ℹ️ РАЗДЕЛ ВЕЛИК" in kept.stdout and move in kept.stdout
            and "🔴" not in kept.stdout}, farewell, lost, kept)
    if wanted("㉔"):
        stand.note(3, ME, "закрыл #1")
        late = stand.digest()
        stand.add("DROP VIEW messages_all", ())
        r = stand.digest()
        stand.put("tracks", track_id="POOL", title="пул стенда")
        stand.add("UPDATE backlog SET parent_track = 'POOL' WHERE id = 1", ())
        stand.add("ALTER TABLE tracks DROP COLUMN skills", ())
        old = stand.command(*commands["①"])
        case("㉔", "отставание памяти: роль названа; нет представления ленты или столбца навыков — сказано, что сделать", {
            **answered(r), "отставшая роль": "💾 память отстала" in late.stdout and f"{ME} " in late.stdout.rpartition("замера): ")[2],
            "причина и совет": "отставание памяти ролей НЕ посчитано (OperationalError: no such table: messages_all; "
                               "сперва сведите шаги схемы)" in r.stdout,
            "навыки пула: шаг схемы": re.search(r"скиллы под задачу: в базе нет столбца tracks\.skills — шаг схемы не сведён:\s+python\s+\S+/"
                                               r"20260827-track-verdicts-and-skills\.py", old.stdout) is not None
            and "спроси заводившего" not in old.stdout}, late, r, old)
    if wanted("㉕"):
        for number, writer, fixed in ((3, OTHER, 0), (4, OTHER, 1), (5, OTHER, 1), (6, ME, 0), (7, "GAMMA", 0), (8, "GAMMA", 0)):
            stand.note(number, writer, tags='["DWERR"]', resolved=fixed)
        stand.put("messages_archive", id=9, writer_role="DELTA", body_md="давняя", timestamp="2025-12-01 00:00:00", tags='["DWERR"]',
                  moved_by=ME, rule="правило стенда")
        stand.add("UPDATE read_cursors SET last_read_id = 6 WHERE reader_role = ?", (ME,))
        stand.put("read_cursors", reader_role=ME.lower(), last_read_id=0)
        r, still, stats = stand.command("stats.py", "--json"), stand.command("check-errors.py"), stand.command("check-errors.py", "--stats")
        said = json.loads(r.stdout) if r.returncode == 0 else {"totals": {}, "per_role": {}}
        case("㉕", "числа контура и ошибки двойной записи: архив, исправленные, отметка роли в двух регистрах", {
            **answered(stats), "коды 0": r.returncode == still.returncode == 0,
            "всего записок с архивом, авторов живой ленты, за час": [
                *map(said["totals"].get, ("messages", "roles")), said.get("recent_messages")] == [9, 3, 6],
            "записки по ролям": {role: x["messages"] for role, x in said["per_role"].items()} == {ME: 1, OTHER: 5, "DELTA": 1, "GAMMA": 2},
            "ошибки с архивом": said.get("dwerr") == {"open": 5, "total": 7},
            "отставание — по большей отметке": said.get("cursors") == {ME: {"read": 6, "behind": 2}, OTHER: {"read": 0, "behind": 8}},
            "открытые в живой ленте": re.findall(r"^  #(\d+) \[", still.stdout, re.M) == ["3", "6", "7", "8"]
            and still.stdout.rstrip().endswith("--resolve 3 6 7 8"),
            "сводка ошибок: больше открытых — выше, потом всего": re.findall(r"^(\w+) +(\d+) +(\d+) +(\d+)$", stats.stdout, re.M) == [
                ("GAMMA", "2", "2", "0"), (OTHER, "3", "1", "2"), (ME, "1", "1", "0"), ("ИТОГО", "6", "4", "2")]}, r, still, stats)
    if wanted("㉖"):
        stand.put("tracks", track_id="POOL", title="пул стенда")
        for number, role in ((3, OTHER), (4, OTHER), (5, OTHER), (6, ME)):
            stand.put("backlog", id=number, role=role, title="дело стенда", parent_track="POOL")
        late, live = (f"до {ago(minutes=minutes)} UTC · шаг стенда" for minutes in (200, -60))
        for card, actor, event, body, hours in (
                (3, OTHER, "claim", late, 5), (3, ME, "comment", "как дела", 1), (4, OTHER, "claim", late, 5), (4, OTHER, "comment", "иду", 1),
                (5, OTHER, "claim", live, 1), (6, OTHER, "claim", live, 2), (6, OTHER, "claim_release", "", 1)):
            stand.put("backlog_events", backlog_id=card, actor_role=actor, event_type=event, body_md=body, at=ago(hours=hours))
        stand.put("sync_backoff", role=ME, sleep_sec=3000, last_seen_id=2)
        stand.put("role_sessions", role=OTHER, address="beta [1a2b3c]", noted_at=ago(), noted_by=OTHER)
        asked = {name: stand.asked(f"{name}.py", "--role", ME) for name in ("role-brief", "read-phoenix", "sync_backoff")}
        silent = {name: re.findall(r"⏰ (\w+) молчит над карточкой #(\d+) — шаг истёк (\d+) ч", r.stdout) for name, (r, _names) in asked.items()}
        signals = {card: stand.run("vnext-tools/signal-templates.py", "--role", ME, "--to", OTHER, "--kind", "держишь", "--card", card)
                   for card in ("5", "6")}
        case("㉖", "просроченное объявление о взятии: молчащий назван, отозвавшийся нет, запрос один; снятое никого не держит", {
            **answered(signals["6"], 2), "коды 0": {r.returncode for r, _names in asked.values()} == {0},
            "молчит одна": silent["role-brief"] == silent["read-phoenix"] == [(OTHER, "3", "3")],
            "сон — по живому объявлению": asked["sync_backoff"][0].stdout.startswith("15\n"),
            "запрос об объявлениях у каждой один": [names.count("card-claims") for _r, names in asked.values()] == [1, 1, 1],
            "действующее взятие в сигнале": signals["5"].returncode == 0 and "ТЫ держишь карточку #5 (взятие до " in signals["5"].stdout,
            "снятого в сигнале нет": "НИЧЕГО НЕ ЧИСЛИТСЯ" in signals["6"].stdout and "взятия карточки #6 в базе нет" in signals["6"].stdout},
             *(r for r, _names in asked.values()), *signals.values())
    if wanted("㉗"):
        for number in range(3, 28):
            stand.note(number, ME, timestamp=ago(minutes=20))
        for number, writer, minutes, text in ((28, ME, 10, "дважды"), (29, ME, 5, "дважды"), (30, OTHER, 31, "давно")):
            stand.note(number, writer, text, timestamp=ago(minutes=minutes))
        # «давно» пишет другая роль: у неё записок меньше двадцати, и записку старше получаса отсекает только час
        sent = {text: stand.command("write-message.py", "--role", writer, "--to", to, "--body", text) for text, writer, to in (
            ("дважды", ME, OTHER), ("записка 10", ME, OTHER), ("записка 9", ME, OTHER), ("давно", OTHER, ME))}
        case("㉗", "повтор ищется среди двадцати последних своих записок за полчаса, новые первыми", {
            **answered(sent["давно"]), "из двух одинаковых названа новая": sent["дважды"].returncode == 3 and "ЧТО #29 " in sent["дважды"].stderr,
            "двадцатая с конца — повтор": sent["записка 10"].returncode == 3 and "ЧТО #10 " in sent["записка 10"].stderr,
            "двадцать первая — уже нет": sent["записка 9"].returncode == 0,
            "легли две": stand.rows("SELECT body_md LIKE 'записка 9%', body_md LIKE 'давно%' FROM messages WHERE id > 30") == [(1, 0), (0, 1)]},
             *sent.values())
    if wanted("㉘"):
        stand.put("role_sessions", role=OTHER, address="beta [1a2b3c]", noted_at=ago(), noted_by=OTHER)
        stand.put("role_sessions", role=ME, address="alpha [1a2b3c]", noted_at=ago(), noted_by=ME, transcript_id="stand")
        stand.service(sys.executable)
        checks, runs = {}, []
        for unknown, promised in OLD_SERVICE.items():
            for call, code, words in promised:
                name, *args = call.split()
                if name == EXAMPLE.name and not stand.example:
                    continue
                r = (stand.digest(HOOK_EVENTS[name], FEED_SERVICE=stand.exe, FEED_OLD=unknown) if name in HOOK_EVENTS
                     else stand.run(stand.copy_of(name), *args, FEED_SERVICE=stand.exe, FEED_OLD=unknown))
                said = r.stderr if code else r.stdout + r.stderr
                bad = [word for word in words or ("",) if not re.search(re.escape(word) + r"служба не ответила на запрос: (\w+: )?запроса «", said)]
                checks[f"{call}: код {code}, причина и команда обновления"] = (
                    r.returncode == code and not bad and "-of-tomorrow» служба не знает" in said and "Traceback" not in said
                    # из отказа сводки правил (код 2) обновление показывает только последнюю строку
                    and "Обновите контур: update-tools.py --apply" in ("".join(said.splitlines()[-1:]) if code == 2 else said)
                    and not (code and len(r.stdout.splitlines()) > (name == "read-phoenix.py")))
                runs += [] if checks[f"{call}: код {code}, причина и команда обновления"] else [r]
            cards = stand.command("backlog.py", "list", "--role", ME, FEED_SERVICE=stand.exe, FEED_OLD=unknown)
            checks["список карточек работает"] = cards.returncode == 0 and "карточка стенда" in cards.stdout
            runs += [] if checks["список карточек работает"] else [cards]
            if stand.example and any(call.startswith(EXAMPLE.name) for call, _code, _words in promised):
                quiet = stand.run(stand.copy_of(EXAMPLE.name), "--role", ME, FEED_SERVICE=stand.exe, FEED_OLD=unknown)
                checks["пример без --explain молчит"] = (quiet.returncode, quiet.stdout, quiet.stderr) == (0, "", "")
        # Служба на стенд не установлена, и guard-wall.py сказал бы об этом раньше, чем проверка установки спросит базу
        guard, aside = stand.copy_of("guard-wall.py"), stand.root / "guard-wall.py"
        guard.replace(aside)
        installed = stand.command("verify-install.py", FEED_SERVICE=stand.exe, FEED_OLD="meta")
        aside.replace(guard)
        checks["verify-install.py: код 1 и причина в итоге"] = installed.returncode == 1 and re.search(
            r"^ИТОГ: РАСХОДИТСЯ — служба: на чтение не ответила: служба не ответила на запрос: .*служба не знает.*update-tools\.py --apply",
            installed.stdout, re.M) is not None
        runs += [] if checks["verify-install.py: код 1 и причина в итоге"] else [installed]
        stand.service(stand.exe)
        checks["записка не легла"] = stand.rows("SELECT count(*) FROM messages") == [(2,)]
        case("㉘", "служба прежнего выпуска: команды — код 69, остальные говорят строкой, список карточек работает", checks, *runs)
    if wanted("㉙"):
        stand.put("rules", rule_key="live-rule", body="текст правила", status="active", updated_at="2026-02-01 00:00:00")
        stand.put("rules", rule_key="revoked-rule", body="текст правила", status="revoked", revoked_at="2026-02-02 00:00:00", revoked_by=ME,
                  revoked_reason="стенд", updated_at="2026-02-02 00:00:00")
        for number, key in enumerate(ASKED_RULES, 3):
            stand.put("rules", rule_key=key, body="текст правила", status="superseded", superseded_by="live-rule",
                      updated_at=f"2026-02-0{number} 00:00:00")
        brief, prompts, woke, counted, phase, sleep = (stand.command(*call) for call in (
            ("role-brief.py", "--role", OTHER), commands["②"], ("read-phoenix.py", "--role", ME), ("stats.py", "--json"), ("md-phase.py",),
            ("sleep_line.py", str(stand.db), ME)))
        kept = "SELECT (SELECT count(*) FROM audit_log), (SELECT count(*) FROM meta WHERE key = 'md_phase')"
        before, written = stand.rows(kept), stand.command("md-phase.py", "--set", "3", "--actor", OTHER)
        changed = woke.stdout.partition("САМОГО СТАРОГО РАЗДЕЛА ПАМЯТИ: ")[2].splitlines()[:3]
        replaced = " · ".join(f"⚰️{key} v1 (superseded)" for key in reversed(ASKED_RULES))
        case("㉙", "заменённое правило не действует ни в одной программе", {
            "коды 0": {r.returncode for r in (brief, prompts, woke, counted, phase, sleep)} == {0},
            "сводка: ритм": "⏰ РИТМ: будильника сверок нет — правило sync-alarm-in-chat снято" in brief.stdout,
            "сводка: форма ответа": "правило owner-reply-format не активно" in brief.stdout and "перед КАЖДЫМ ответом" not in brief.stdout,
            "сводка: просмотр базы": "правило periscope-viewer в этом контуре снято" in brief.stdout,
            "сводка: действующее одно": "📜 СВОД: активных правил 1 —" in brief.stdout,
            "наказы: будильник не заводится": "будильник сверок НЕ заводи: правило sync-alarm-in-chat снято" in prompts.stdout,
            "память: шапки о переходе нет": "ФАЗА" not in woke.stdout.partition("§3")[0].upper(),
            "память: снятые сосчитаны и помечены": changed[:1] == ["7"]
            and changed[1:2] == [f"   {replaced} · ⚰️revoked-rule v1 (revoked) · live-rule v1"] and "из них СНЯТЫХ: 6 " in changed[2],
            "числа контура — все правила": counted.returncode == 0 and json.loads(counted.stdout)["totals"]["rules"] == 7,
            "фаза перехода: правило снято": "правило перехода снято (status = superseded)" in phase.stdout,
            "запись фазы: отказ": written.returncode == 2 and "снято (status = superseded)" in written.stderr and not written.stdout,
            "запись фазы: база не тронута": stand.rows(kept) == before and before[0][1] == 0,
            "сон: строки нет, счёт нового есть": sleep.stdout.startswith("📬 с прошлого чтения: ") and "СЛЕДУЮЩАЯ СВЕРКА" not in sleep.stdout},
             brief, prompts, woke, counted, phase, written, sleep)
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · файл в стенде · образец · замена · какой случай обязан не пройти ══
OPEN_ITSELF = "sqlite3.connect(db)"
BREAKS = (
    ("сводка открывает базу сама", "role-brief.py", "conn = mezo_read.connect(db, __file__)", "conn = " + OPEN_ITSELF, "①"),
    ("раздел сводки считает лишний процесс службы", "role-brief.py", "    code, out, err = mezo_wall.call_body(",
     "    mezo_wall.call_body(__file__, body, request)\n    code, out, err = mezo_wall.call_body(", "①"),
    ("заголовок сводки печатается до сборки", "role-brief.py", "        items = build(", "        print('НАКАЗ')\n        items = build(", "⑰"),
    ("отказ службы стал сбоем раздела", "role-brief.py", "    except Exception as e:                             # noqa: BLE001\n        out.append(f\"⚠️ {title}",
     "    except (Exception, SystemExit) as e:\n        out.append(f\"⚠️ {title}", "⑰"),
    ("наказы открывают базу сами", "role-prompts.py", "conn = mezo_read.connect(db, __file__)", "import sqlite3; conn = " + OPEN_ITSELF, "②"),
    ("опрос заявок открывает базу сам", "gordi-issue.py", "conn = mezo_read.connect(resolve_db(a.db, __file__), __file__)",
     "import sqlite3; conn = sqlite3.connect(resolve_db(a.db, __file__))", "③"),
    ("письмо читает роли само", "new-bridge-letter.py", "con = mezo_read.connect(db, __file__)\n        try:\n            return {",
     "con = " + OPEN_ITSELF + "\n        try:\n            return {", "④"),
    ("лента открывает базу сама", "read-messages.py", "conn = mezo_read.connect(db_path, __file__, timeout=5)", "conn = sqlite3.connect(db_path)", "⑤"),
    ("проверки до записи открывают базу сами", "write-message.py", "        return mezo_read.connect(db_path, __file__, timeout=5)\n",
     "        return sqlite3.connect(db_path)\n", "⑥"),
    ("о конце холостого прогона не сказано", "dryrun.py", "    atexit.register(_finish, None)\n", "", "⑥"),
    ("подсказка о памяти открывает базу сама", "mezo_memory.py", "contextlib.closing(mezo_read.connect(db, script_file, quiet=True))",
     "contextlib.closing(sqlite3.connect(db))", "⑥"),
    ("службы нет до записи — слова потеряны", "write-message.py", "    except mezo_read.NoService:\n        _stop_without_service(lost)\n",
     "    except ZeroDivisionError:\n        _stop_without_service(lost)\n", "⑮"),
    ("отказ после записи роняет записку", "write-message.py", "    except mezo_read.NoService as e:\n        print(\"⚠️ давно",
     "    except ZeroDivisionError as e:\n        print(\"⚠️ давно", "⑯"),
    ("отказ подсказки о памяти роняет записку", "mezo_memory.py", "    except (sqlite3.Error, mezo_read.NoService) as e:\n        print(f\"  (давно ли",
     "    except ZeroDivisionError as e:\n        print(f\"  (давно ли", "⑯"),
    ("карточка роли открывает базу сама", "role-card.py", "con = mezo_read.connect(db, __file__)\n    con.row_factory",
     "con = " + OPEN_ITSELF + "\n    con.row_factory", "⑦"),
    ("напоминание открывает базу само", "unread_digest.py", "mezo_read.connect(db, mezo_read.__file__, timeout=1.0, quiet=True)",
     "__import__('sqlite3').connect(db)", "⑧"),
    ("без службы напоминание не называет причины", "unread_digest.py", "    except mezo_read.NoService as e:", "    except ZeroDivisionError as e:", "⑫"),
    ("без службы напоминание печатает и в поток ошибок", "unread_digest.py", "timeout=1.0, quiet=True)", "timeout=1.0)", "⑫"),
    ("зависшую службу ждут без срока", "unread_digest.py", "reader.join(LIMIT_S)", "reader.join()", "⑲"),
    ("наблюдение открывает базу само", "watch-feed.py", "    with contextlib.closing(mezo_read.connect(db, __file__, timeout=2.0, quiet=True)) as con:",
     "    import sqlite3\n    sqlite3.connect(db).close()\n    with contextlib.closing(mezo_read.connect(db, __file__, timeout=2.0, quiet=True)) as con:", "⑨"),
    ("без службы наблюдение падает", "watch-feed.py", "        except mezo_read.NoService as exc:", "        except ZeroDivisionError as exc:", "⑬"),
    ("замена службы не названа", "watch-feed.py", '    service["pid"] = con.service_pid\n', "    service.clear()\n", "⑱"),
    ("пример открывает базу сам", "unread-notes.py", "con = mezo_read.connect(args.db, mezo_read.__file__, timeout=0.5, quiet=True)",
     "con = sqlite3.connect(args.db)", "⑩"),
    ("пример ищет чат только по адресу", "unread-notes.py", "if want in (normalize(r[1]), normalize(r[2]))}", "if want == normalize(r[1])}", "⑩"),
    ("на базе без записи разговора пример падает", "unread-notes.py", "        if 'no such column' not in str(err):", "        if True:", "⑩"),
    ("без службы пример выходит с отказом", "unread-notes.py", "    except mezo_read.NoService as err:", "    except ZeroDivisionError as err:", "⑭"),
    ("без клиента службы пример падает", "unread-notes.py", "    except ImportError as err:", "    except ZeroDivisionError as err:", "⑭"),
    ("без службы пример шумит", "unread-notes.py", "timeout=0.5, quiet=True)", "timeout=0.5)", "⑭"),
    ("чтение через службу сочтено записью мимо неё", GUARD_STEP, ' and not source.startswith("mezo_read.connect(")', "", "⑳"),
    ("писатель ленты открывает базу сам", "write-message.py", "conn = mezo_read.connect(db_path, __file__, timeout=5, quiet=True)",
     "conn = sqlite3.connect(db_path)", "⑳"),
    ("право печатается началом", "role-brief.py", "out += whole(scope, ", "out += whole((scope or '')[:90], ", "㉑"),
    ("навыки под задачу печатаются началом", "role-brief.py", "out += whole(skills or ", "out += whole((skills or '')[:150] or ", "㉑"),
    ("умение печатается началом", "role-brief.py", 'out += whole(f"{skill} (замер {mat[:10]}"', 'out += whole(f"{skill[:80]} (замер {mat[:10]}"', "㉑"),
    ("срок умения печатается началом", "role-brief.py", "протухнет: {cond}", "протухнет: {cond[:50]}", "㉑"),
    ("приёмщик печатается началом", "role-brief.py", 'f"приёмщик: {who}"', 'f"приёмщик: {who[:28]}"', "㉑"),
    ("перемена в инструменте печатается началом", "role-brief.py", "out += whole(change_note, ", "out += whole(change_note[:90], ", "㉑"),
    ("вопрос владельцу обрывается молча", "role-brief.py", "{clip(question, 84, f'python {S}/backlog.py show {bid}')}", "{question[:84]}", "㉑"),
    ("заголовок обрывается молча", "role-brief.py", "{age_text(age)}] {clip(t, 70)}", "{age_text(age)}] {t[:70]}", "㉑"),
    ("при пробуждении карточек пять", "read-phoenix.py", "            lines = reminder_block(args.db, role, top=None)\n"
     "            print(f\"\\n{'─' * 79}\\n## §4½ ОТКРЫТЫЕ КАРТОЧКИ   [живой запрос к базе, НЕ",
     "            lines = reminder_block(args.db, role)\n"
     "            print(f\"\\n{'─' * 79}\\n## §4½ ОТКРЫТЫЕ КАРТОЧКИ   [живой запрос к базе, НЕ", "㉒"),
    ("в ленте карточки все", "backlog_view.py", "def reminder_block(db_path, role, top=5)", "def reminder_block(db_path, role, top=None)", "㉒"),
    ("закрытие чата велит резать", "role-prompts.py", "Унеси отработанные куски в архив:", "СОЖМИ ниже порога, сохраняй с --allow-shrink:", "㉓"),
    ("большой раздел при записи назван ошибкой", "save-phoenix.py", "ℹ️ РАЗДЕЛ ВЕЛИК", "🔴 СВЕРХ ПОРОГА ОБЪЁМА", "㉓"),
    ("отказ при потере не ведёт в архив", "save-phoenix.py", "f\"--role {role} --section {args.section} --preview\",", "\"\",", "㉓"),
    ("сданные карточки не по часу правки", "role-brief.py", "sorted(rows, key=lambda r: r[10])", "rows", "①"),
    ("в долг ленты вошли свои записки", "role-prompts.py", '"feed-unread", role=role,', '"feed-unread", role="",', "②"),
    ("карточки пула не названы", "role-prompts.py", "if r[7] in pools)", "if False)", "②"),
    ("адресованные и важные переставлены", "unread_digest.py", "total, addressed, high, critical = (con.named(", "total, high, addressed, critical = (con.named(", "⑧"),
    ("адресатом сочтён получатель копии", "watch-feed.py", '(role, "to")}', '(role, "cc")}', "⑨"),
    ("без представления ленты отставание молчит", "phoenix_lag.py", 'in con.named("feed-own-all", role=role, since=since)]',
     'in (con.named("feed-own-all", role=role, since=since) if _has(con, "messages_all") else ())]', "㉔"),
    ("о шагах схемы не сказано", "phoenix_lag.py", '"; сперва сведите шаги схемы" if', '"" if', "㉔"),
    ("взята последняя отметка, а не большая", "stats.py", "= max(last, cursors.get(name.upper(), last))", "= last", "㉕"),
    ("исправленные ошибки сочтены открытыми", "stats.py", "= sum(not done for done in resolved), len(resolved)",
     "= len(resolved), len(resolved)", "㉕"),
    ("вместо записок сочтены авторы", "stats.py", "sum(notes for _role, notes, *_ in authors)", "len(authors)", "㉕"),
    ("исправленная ошибка названа открытой", "check-errors.py", "rows = [r for r in _live_errors(conn) if not r[5]]",
     "rows = _live_errors(conn)", "㉕"),
    ("ошибка из архива названа живой", "check-errors.py", 'if r[6] == "live"]', "if r[6]]", "㉕"),
    ("сводка ошибок — по алфавиту", "check-errors.py", "(-r[3], -r[1], r[0])", "(r[0],)", "㉕"),
    ("отозвавшийся после срока назван молчащим", "backlog.py", "        elif actor_last_at <= until:", "        else:", "㉖"),
    ("об объявлениях спрошено по каждой карточке", "backlog.py", 'for card, *rest in conn.named("card-claims", card=None)}',
     'for bid in card_ids for card, *rest in conn.named("card-claims", card=bid)}', "㉖"),
    ("снятое взятие держит карточку", "signal-templates.py", "if r is None or r[3] == 'claim_release':", "if r is None:", "㉖"),
    ("повтор ищется за три недели", "write-message.py", "timedelta(minutes=30)", "timedelta(minutes=30000)", "㉗"),
    ("повтор ищется среди первых двадцати", "write-message.py", "_fresh[-20:]", "_fresh[:20]", "㉗"),
    ("отказ старой службы стал нулями", "stats.py", "    except sqlite3.OperationalError:\n        return []",
     "    except (sqlite3.OperationalError, SystemExit):\n        return []", "㉘"),
    ("отказ старой службы не помешал подтвердить чтение", "read-messages.py", "except (sqlite3.Error, ValueError):   # учёт",
     "except (sqlite3.Error, ValueError, SystemExit):   # учёт", "㉘"),
    ("отказ старой службы роняет пробуждение", "backlog_view.py", "    except (ImportError, SystemExit) as e:", "    except ImportError as e:", "㉘"),
    ("отказ старой службы не помешал отправить записку", "write-message.py", "    except sqlite3.OperationalError:\n        return to, cc,",
     "    except (sqlite3.OperationalError, SystemExit):\n        return to, cc,", "㉘"),
    ("общее право раньше своего", "role-brief.py", "key=lambda r: r[0], reverse=True)       # общие", "key=lambda r: r[0])       # общие", "㉑"),
    ("общее право не помечено", "role-brief.py", "{', общее' if r_ == 'ALL' else ''}", "", "㉑"),
    ("столбца навыков нет — послано к заводившему пул", "role-brief.py",
     'if ("skills",) not in conn.named("meta-columns", table="tracks").fetchall():', "if False:", "㉔"),
    ("сводка: ритм по заменённому правилу", "role-brief.py", '        if st and st[0] != "active":\n            # 24.09',
     '        if st and st[0] == "revoked":\n            # 24.09', "㉙"),
    ("сводка: форма ответа по заменённому правилу", "role-brief.py", 'if not st or st[0] != "active":', 'if not st or st[0] == "revoked":', "㉙"),
    ("сводка: просмотр базы по заменённому правилу", "role-brief.py", '        if st[0] != "active":\n            out.append("🔭',
     '        if st[0] == "revoked":\n            out.append("🔭', "㉙"),
    ("сводка считает все правила", "role-brief.py", "n = sum(rule_status.in_force(body, live) for", "n = sum(True for", "㉙"),
    ("наказы заводят будильник по заменённому правилу", "role-prompts.py", "return backlog_debt, bloated, cards, (rule_row[0] if rule_row else None)",
     'return backlog_debt, bloated, cards, (rule_row[0].replace("superseded", "active") if rule_row else None)', "㉙"),
    ("шапка памяти по заменённому правилу", "read-phoenix.py", '(row[0] or "active") != "active"', 'row[0] == "revoked"', "㉙"),
    ("снятые после сохранения памяти не сосчитаны", "machine_layer.py", 'dead_count = sum(1 for _, _, st in fresh if st != "active")',
     "dead_count = 0", "㉙"),
    ("число правил потеряно", "stats.py", 'rules = len(_rows(lambda: conn.named("rule-list")))', "rules = 0", "㉙"),
    ("сводка правил отвечает кодом службы", "rules-from-pack.py", "    except mezo_read.NoService:\n        return 2 ",
     "    except mezo_read.NoService:\n        raise ", "㉘"),
    ("последняя строка отказа сводки правил — без причины", "rules-from-pack.py", "    except mezo_read.NoService:\n        return 2 ",
     "    except ZeroDivisionError:\n        return 2 ", "㉘"),
    ("фаза записана по заменённому правилу", "md-phase.py", 'if state != "active":', 'if state in ("нет", "revoked"):', "㉙"),
    ("сон по заменённому правилу", "sync_backoff.py", 'return bool(row) and row[0] == "active"', 'return bool(row) and row[0] != "revoked"', "㉙"),
)


def breaks(stand: Stand) -> int:
    survived = []
    judged = [b for b in BREAKS if stand.example or b[1] != EXAMPLE.name]
    for name, file, old, new, expected in judged:
        path = stand.copy_of(file)
        whole = path.read_bytes()
        text = whole.decode("utf-8").replace("\r\n", "\n")
        if text.count(old) != 1:
            print(f"🔴 НЕ ПОСТАВЛЕНА: {name} — образец найден {text.count(old)} раз")
            survived.append(name)
            continue
        path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
        try:
            failed = judge(stand, only={expected}, show=False)
        finally:
            path.write_bytes(whole)
        if expected not in failed:
            survived.append(name)
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: {name} — ждали отказ случая {expected}")
    print("-" * 76)
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {len(judged) - len(survived)} из {len(judged)}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else ""))
    return 1 if survived else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки в копиях программ")
    args = parser.parse_args()
    print(f"⚖️ испытуется: {'скрипты пакета, база из ' + SCHEMAS[-1].name if SCHEMAS else mezo_target.label()}")
    try:
        mezo_wall.locate(SCRIPTS / "mezo_wall.py")
    except mezo_wall.WallError as e:
        mezo_stand.refuse(f"службы испытуемого места нет: {e}")
    stand = Stand(mezo_stand.new("feed-read-") / "contour")
    failed = judge(stand)
    print("-" * 76)
    if failed:
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(failed))}")
        return 1
    print("✅ ПРИНЯТО: лента, сводка роли и напоминания читают базу через службу; без неё каждая держит своё обещание")
    if args.broken and breaks(stand):
        return 1
    if not stand.example:
        print("⚪ ⑩ и ⑭ не проверены: примера расширения turn-status рядом нет (он есть в пакете)")
        mezo_stand.accepted_with_skips()
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
