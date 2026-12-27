#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: служебные строки пишет служба — те же, что прежде писали сами программы, целиком или никак.

ПОВОД (карточка 806, пункт ①). Десять программ открывали файл базы сами, чтобы оставить служебную строку: объявление о правке,
счёт нового, фазу перехода, отметку пересоздания, адрес чата, замер, память сверки с пакетом. Теперь файл открывает служба, а
строку пишет её названная отметка (ReadSession.Marks): программа передаёт только значения. Замена годится, если строки остались
теми же, отметка не ложится наполовину, а без службы программа говорит об этом, а не молчит.

ЧТО СУДИТСЯ — на стенде, живой базы приёмка не касается. В ①–⑨ программа зовётся на базе стенда, а на её копии исполняются
запросы, которыми эту же строку писала прежняя программа (ЭТАЛОН); таблицы обеих баз обязаны совпасть до строки, часы — до пяти
минут:
  ① объявление о правке взято; имя занято — отказ (код 3) и одна строка ожидания; рядом с чужим — две строки журнала правок
  ② объявление снято с пометкой и без неё; чужое и уже снятое не снимаются, таблицы прежние
  ③ сон до сверки и счёт нового: первый вызов, тишина, новая записка, сброс, чтение ленты
  ④ то же на старой базе: таблицы sync_backoff нет; столбца отметки моста нет, журнала схемы — тоже (столбец заводит служба);
    журнал схемы есть — столбец на ходу не заводится, программа называет шаг схемы
  ⑤ отметка пересоздания; вторая за час не ставится
  ⑥ фаза перехода: запись, повтор, снятие; холостой прогон не пишет ничего и показывает ту же шапку, что покажет запись
  ⑦ адрес чата: прежняя строка ушла в историю; на базе без столбца transcript_id — тоже
  ⑧ снимок счётчиков; таблицы stats_log нет — заводится
  ⑨ память сверки с пакетом: опора и отказы
  ⑩ шесть ролей берут один инструмент разом: одна взяла, остальным отказ, живое объявление одно
  ⑪ последний запрос отметки отказал — не записано ничего, у каждой отметки из нескольких запросов
  ⑫ служба не знает отметки: код 69 и команда обновления, база не тронута
  ⑬ службы нет: каждая программа — код 69 с причиной, база не тронута; строка в конце чтения ленты и строка о черновой папке
    вызывающего не роняют и причину называют
  ⑭ правила соседнего контура читает ЕГО служба; её нет — отказ словами, код 69
  ⑮ ни одна программа за весь прогон файла базы не открыла

Открытия считает ловушка sys.addaudithook на sqlite3.connect: она подключается к каждому запуску через sitecustomize.

ЗОВУТ ТАК:
    python bite-house-marks.py             случаи
    python bite-house-marks.py --break     и нарочные поломки: в копиях программ и в копии исходников службы (одна сборка)
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402

NO_SERVICE = 69
ME, OTHER = "ALPHA", "BETA"
SCRIPTS = ("lease.py", "sync_backoff.py", "rebirth-mark.py", "md-phase.py", "stats.py", "check-errors.py", "share-rules.py",
           "rules-from-pack.py", "set-rule.py", "read-phoenix.py")          # последние две зовут испытуемые
TOOLS = ("signal-templates.py", "scratch-folders.py")          # лежат рядом с приёмками
PHASE_RULE = "md-to-sqlite-phased-cutover"

# Каждое открытие базы самой программой — строка в файле: кто открыл и что
HOOK = '''import os
import sys


def note(event, args):
    if event == "sqlite3.connect":
        with open(os.environ["HOUSE_MARKS_OPENS"], "a", encoding="utf-8") as out:
            out.write(f"{sys._getframe(1).f_code.co_filename}: {args[0]}\\n")


sys.addaudithook(note)
'''

# Программа-проба: лежит рядом с испытуемыми; зовёт то, что другие программы берут у них как у модулей
PROBE = r'''# -*- coding: utf-8 -*-
import importlib.util, json, sys
from pathlib import Path
import mezo_read, sync_backoff

db, part, *rest = sys.argv[1:]
if part == "news":
    print(sync_backoff.news_line(db, rest[0]))
elif part == "rhythm":
    print(sync_backoff.line(db, rest[0]))
elif part == "meta":
    spec = importlib.util.spec_from_file_location("rules_from_pack", Path(__file__).with_name("rules-from-pack.py"))
    pack = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pack)
    pack.save_meta_map(mezo_read.connect(db, __file__), rest[0], json.loads(rest[1]))
elif part == "mark":
    try:
        print(json.dumps(mezo_read.connect(db, __file__).mark(rest[0], **json.loads(rest[1]))))
    except mezo_read.sqlite3.Error as e:
        sys.exit(f"отказ базы: {e}")
'''

NOW = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
CLOCK = re.compile(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d")


def clockless(value):
    """Час, поставленный прогоном, — словом «сейчас» со сдвигом в минутах (шаг пять минут); часы посева остаются собой."""
    def word(match):
        away = (datetime.datetime.fromisoformat(match[0].replace("T", " ")) - NOW).total_seconds() / 60
        return match[0] if abs(away) > 600 else f"<сейчас{5 * round(away / 5):+} мин>"
    return CLOCK.sub(word, value) if isinstance(value, str) else value


def rows(db: Path) -> dict:
    """Все таблицы базы: имя → строки со значениями без часов прогона."""
    con = sqlite3.connect(db)
    try:
        names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        result = {}
        for name in names:
            cursor = con.execute(f'SELECT * FROM "{name}"')
            columns = [c[0] for c in cursor.description]
            # счётчик номеров с нулём SQLite заводит и запросом, который строк не вставил: следующая строка всё равно первая
            result[name] = sorted(repr([(c, clockless(v)) for c, v in zip(columns, row)]) for row in cursor
                                  if name != "sqlite_sequence" or row[1])
        return result
    finally:
        con.close()


def difference(left: dict, right: dict) -> str:
    """Чем разошлись таблицы; пусто — ничем."""
    said = []
    for name in sorted(left.keys() | right.keys()):
        mine, theirs = left.get(name), right.get(name)
        if mine != theirs:
            extra = [r for r in mine or [] if r not in (theirs or [])]
            missing = [r for r in theirs or [] if r not in (mine or [])]
            said.append(f"{name}: лишние {extra[:2] or 'нет'}, не хватает {missing[:2] or 'нет'}")
    return "; ".join(said)


class Stand:
    """Стенд: контур с копиями испытуемых программ и своей базой, сосед с такой же раскладкой, ловушка открытий."""

    def __init__(self, root: Path):
        self.root = root
        self.home = root / "contour"
        self.scripts, self.tools = self.home / ".mezosync" / "scripts", self.home / "vnext-tools"
        self.db = self.home / ".mezosync" / "mezosync.db"
        self.copy = root / "copy.db"                       # здесь исполняется эталон
        self.opens = root / "opens.txt"
        self.scripts.mkdir(parents=True)
        self.opens.write_text("", encoding="utf-8")
        for name in SCRIPTS:
            mezo_stand.copy_tool(mezo_target.script(name), self.scripts)
        for name in TOOLS:
            mezo_stand.copy_tool(Path(__file__).with_name(name), self.tools)
        (self.scripts / "house_probe.py").write_text(PROBE, encoding="utf-8", newline="\n")
        (root / "hook").mkdir()
        (root / "hook" / "sitecustomize.py").write_text(HOOK, encoding="utf-8", newline="\n")
        self.clean = root / "clean.db"
        mezo_stand.empty_db(mezo_paths.live_db(), self.clean)
        mezo_stand.seed_roles(self.clean, [ME, OTHER])
        for table in ("role_sessions", "role_sessions_history"):       # у базы из файла схемы шаги об адресах ещё не сделаны
            self.write(self.clean, [HISTORY])
            con = sqlite3.connect(self.clean)
            has = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
            con.close()
            self.write(self.clean, [f"ALTER TABLE {table} ADD COLUMN {c} TEXT" for c in ("session_id", "transcript_id") if c not in has])
        self.neighbour = root / "neighbour" / ".mezosync"
        for name in ("set-rule.py", "mezo_read.py"):
            mezo_stand.copy_tool(self.scripts / name, self.neighbour / "scripts")
        self.write(self.clean, [
            "INSERT INTO messages (id, writer_role, body_md) VALUES (1, 'BETA', 'записка стенда')",
            f"INSERT INTO rules (rule_key, body, status) VALUES ('{PHASE_RULE}', 'переход идёт по фазам', 'active')",
            "INSERT INTO rules (rule_key, body, status) VALUES ('stand-rule', 'правило стенда', 'active')",
            f"INSERT INTO cross_links (source_group, target_group, target_db_path) VALUES "
            f"('stand', 'near', '{(self.neighbour / 'mezosync.db').as_posix()}')",
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('group_name', 'stand')"])
        shutil.copyfile(self.clean, self.neighbour / "mezosync.db")
        self.write(self.neighbour / "mezosync.db", ["UPDATE rules SET body = 'текст соседа' WHERE rule_key = 'stand-rule'"])
        self.origins = {p: p.read_bytes() for p in root.rglob("wall-origin.txt")}
        self.fresh()

    @staticmethod
    def write(db: Path, statements) -> None:
        con = sqlite3.connect(db)
        for sql in statements:
            con.execute(sql)
        con.commit()
        con.close()

    def fresh(self, *statements) -> None:
        """Чистая база стенда с посевом случая и такая же копия для эталона."""
        shutil.copyfile(self.clean, self.db)
        self.write(self.db, statements)
        shutil.copyfile(self.db, self.copy)

    def service(self, present: bool, neighbour_too=True) -> None:
        for path, text in self.origins.items():
            if present:
                path.write_bytes(text)
            elif neighbour_too or self.neighbour not in path.parents:
                path.write_text(f"{(self.root / 'нет' / 'gordi-wall').as_posix()}\n{path.parent.as_posix()}\n", encoding="utf-8",
                                newline="\n")

    def command(self, script: str, args, role) -> dict:
        folder = self.tools if script in TOOLS else self.scripts
        env = mezo_stand.stand_env(self.home, PYTHONPATH=str(self.root / "hook"), HOUSE_MARKS_OPENS=str(self.opens),
                                   PYTHONDONTWRITEBYTECODE="1", MEZO_SESSION_STORE=str(self.root / "нет-хранилища"),
                                   MEZO_SCRATCH_ROOT=str(self.root / "scratch"))
        for name in ("MEZO_LEASE_TEST", "MEZO_LEASE_BYPASS", "MEZO_ROLE"):
            env.pop(name, None)
        if role:
            env["MEZO_ROLE"] = role
        return {"args": [sys.executable, "-X", "utf8", str(folder / script), *map(str, args)], "env": env, "text": True,
                "encoding": "utf-8", "errors": "replace"}

    def run(self, script: str, *args, role=ME) -> subprocess.CompletedProcess:
        return subprocess.run(**self.command(script, args, role), capture_output=True, timeout=180)

    def probe(self, part: str, *args) -> subprocess.CompletedProcess:
        return self.run("house_probe.py", self.db, part, *args)


def audit(actor, action, target, words) -> str:
    return f"INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES ('{actor}', '{action}', '{target}', '{words}')"


def taken(role, tools, reason, minutes=30, number="NULL") -> str:
    return (f"INSERT INTO tool_leases (id, role, tools, reason, until_utc) VALUES ({number}, '{role}', '{tools}', '{reason}', "
            f"datetime('now', '+{minutes} minutes'))")


def rhythm(role, sleep, streak, seen) -> str:
    return (f"INSERT INTO sync_backoff (role, sleep_sec, quiet_streak, last_seen_id, last_bridge_mtime, updated_at) VALUES "
            f"('{role}', {sleep}, {streak}, {seen}, NULL, datetime('now')) ON CONFLICT(role) DO UPDATE SET "
            f"sleep_sec = excluded.sleep_sec, quiet_streak = excluded.quiet_streak, last_seen_id = excluded.last_seen_id, "
            f"updated_at = excluded.updated_at")


# Прежняя программа заводила таблицу без последнего столбца и добавляла его следом
RHYTHM_TABLE = ["DROP TABLE IF EXISTS sync_backoff",
                "CREATE TABLE sync_backoff (role TEXT PRIMARY KEY, sleep_sec INTEGER NOT NULL, quiet_streak INTEGER NOT NULL DEFAULT 0, "
                "last_seen_id INTEGER NOT NULL DEFAULT 0, updated_at TEXT)"]
RHYTHM_COLUMN = "ALTER TABLE sync_backoff ADD COLUMN last_bridge_mtime REAL"
HISTORY = ("CREATE TABLE IF NOT EXISTS role_sessions_history (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, address TEXT, "
           "session_id TEXT, noted_at TEXT, noted_by TEXT, source TEXT, note TEXT, superseded_at TEXT NOT NULL DEFAULT (datetime('now')), "
           "superseded_by TEXT)")
OLD_ADDRESS = ("INSERT INTO role_sessions (role, address, session_id, noted_at, noted_by, source, note{0}) VALUES ('ALPHA', "
               "'alpha-old [111aaa]', 'local_old', '2026-01-02 03:04:05', 'ALPHA', 'self', 'пометка'{1})")
NEW_ADDRESS = ("--role", ME, "--set-address", "alpha-new [222bbb]", "--session-id", "local_new", "--source", "listing")
NOTE = "INSERT INTO messages (id, writer_role, body_md) VALUES ({0}, 'BETA', 'новая записка')"


def judge(stand: Stand, only=None, show=True) -> list[str]:
    """Прогнать случаи; вернуть номера не прошедших."""
    failed: list[str] = []

    def case(number: str, name: str, ok: bool, detail: str = "") -> None:
        if not ok:
            failed.append(number)
        if show:
            print(f"{'✅' if ok else '🔴'} {number} {name}" + (f"\n     {detail[:1500]}" if detail and not ok else ""))

    def wanted(number: str) -> bool:
        return only is None or number in only

    def tail(done) -> str:
        return f"код {done.returncode} · вывод: {done.stdout.strip()[-300:]} · ошибки: {done.stderr.strip()[-400:]}"

    def same(number, name, call, expected, code=0, words="") -> None:
        """Программа на базе стенда и эталон на её копии оставили одинаковые таблицы; база для следующего шага — та же."""
        done = call()
        stand.write(stand.copy, expected)
        gap = difference(rows(stand.db), rows(stand.copy))
        case(number, name, done.returncode == code and words in done.stdout + done.stderr and not gap,
             f"{tail(done)}" + (f" · таблицы: {gap}" if gap else "") + (f" · ждали код {code}, слова «{words}»" if words else ""))

    def program(script, *args, role=ME):
        return lambda: stand.run(script, *args, role=role)

    lease_args = ("--db", stand.db, "--role", ME, "--reason", "проба", "--minutes", "30")
    if wanted("①"):
        stand.fresh()
        same("①", "объявление взято", program("lease.py", "take", *lease_args, "--tools", "one.py, two.py ПОМЕТКА"),
             [taken(ME, "one.py, two.py ПОМЕТКА", "проба"), audit(ME, "lease_take", "one.py, two.py ПОМЕТКА", "30 мин · проба")])
        stand.fresh(taken(OTHER, "one.py three.py", "правка", number=7), taken(OTHER, "two.py", "правка", number=9))
        for attempt in ("отказ и строка ожидания", "второй отказ строк не добавляет"):
            same("①", f"имя занято — {attempt}", program("lease.py", "take", *lease_args, "--tools", "one.py four.py"),
                 [f"INSERT INTO tool_lease_waits (lease_id, role, tool) SELECT 7, '{ME}', 'one.py' "
                  f"WHERE NOT EXISTS (SELECT 1 FROM tool_lease_waits)"], code=3, words="ОТКАЗ")
        same("①", "взято рядом с двумя чужими", program("lease.py", "take", *lease_args, "--tools", "two.py one.py", "--alongside", " вдвоём "),
             [taken(ME, "two.py one.py", "проба"), audit(ME, "lease_take", "two.py one.py", "30 мин · проба"),
              audit(ME, "lease_take_alongside", "10", "рядом с чужими: #7 BETA (общее: one.py); #9 BETA (общее: two.py) · причина: вдвоём")],
             words="ОБЪЯВЛЕНО РЯДОМ")
    if wanted("②"):
        stand.fresh(*(taken(role, "one.py", "правка", number=n) for n, role in ((7, ME), (8, ME), (9, OTHER))))
        release = ("lease.py", "release", "--db", stand.db, "--role", ME, "--id")
        same("②", "снято с пометкой", program(*release, "7", "--note", "готово"),
             ["UPDATE tool_leases SET released_at = datetime('now'), note = 'готово' WHERE id = 7", audit(ME, "lease_release", "7", "готово")])
        same("②", "снято без пометки", program(*release, "8"),
             ["UPDATE tool_leases SET released_at = datetime('now') WHERE id = 8", audit(ME, "lease_release", "8", "без пометки")])
        same("②", "чужое не снимается", program(*release, "9"), [], code=1, words="ОТКАЗ")
        for number, name in ((7, "уже снятого"), (9, "чужого")):
            done = stand.probe("mark", "lease-release", json.dumps({"lease": number, "role": ME, "note": "ещё раз"}))
            gap = difference(rows(stand.db), rows(stand.copy))
            case("②", f"отметка {name} не меняет и отвечает «изменено 0»",
                 done.returncode == 0 and json.loads(done.stdout)["changed"] == 0 and not gap, f"{tail(done)} · {gap}")
    if wanted("③"):
        stand.fresh()
        sleep = program("sync_backoff.py", "--db", stand.db, "--role", ME)
        same("③", "первый вызов", sleep, [rhythm(ME, 300, 0, 1)])
        same("③", "тишина: сон прибавлен", sleep, [rhythm(ME, 600, 1, 1)])
        for db in (stand.db, stand.copy):
            stand.write(db, [NOTE.format(5)])
        same("③", "новое в ленте прочитано: сон прежний, виденная записка сдвинута", lambda: stand.probe("news", ME),
             ["UPDATE sync_backoff SET last_seen_id = 5, updated_at = datetime('now')"], words="чужих записок 1")
        same("③", "сброс", program("sync_backoff.py", "--db", stand.db, "--role", ME, "--reset"),
             ["UPDATE sync_backoff SET sleep_sec = 300, quiet_streak = 0, updated_at = datetime('now')"])
        same("③", "сброс роли, которой в счёте нет, строк не заводит",
             program("sync_backoff.py", "--db", stand.db, "--role", OTHER, "--reset"), [])
        same("③", "первое чтение ленты другой ролью", lambda: stand.probe("news", OTHER), [rhythm(OTHER, 300, 0, 0)], words="первое чтение")
    if wanted("④"):
        stand.fresh(*RHYTHM_TABLE, "DROP TABLE sync_backoff", "DROP TABLE schema_migrations")
        same("④", "таблицы счёта нет — заведена", program("sync_backoff.py", "--db", stand.db, "--role", ME),
             [*RHYTHM_TABLE, RHYTHM_COLUMN, rhythm(ME, 300, 0, 1)])
        old = f"INSERT INTO sync_backoff VALUES ('{ME}', 900, 3, 1, '2026-01-02 03:04:05')"
        stand.fresh(*RHYTHM_TABLE, old, "DROP TABLE schema_migrations")
        same("④", "столбца отметки моста нет — заведён, прошлый опрос учтён", program("sync_backoff.py", "--db", stand.db, "--role", ME),
             [RHYTHM_COLUMN, rhythm(ME, 1200, 4, 1)])
        stand.fresh(*RHYTHM_TABLE, old)
        same("④", "столбца нет, а журнал схемы есть: схема не тронута, назван шаг", lambda: stand.probe("news", ME), [],
             words="20260822-sync-backoff-bridge-mtime.py")
    if wanted("⑤"):
        stand.fresh()
        call = program("rebirth-mark.py", "--db", stand.db, "--role", ME)
        same("⑤", "холостой прогон отметки не ставит", program("rebirth-mark.py", "--db", stand.db, "--role", ME, "--dry-run"), [],
             words="база не тронута")
        same("⑤", "пересоздание отмечено", call,
             [f"INSERT INTO role_rebirths (role, at, source, noted_by) VALUES ('{ME}', datetime('now'), 'rebirth-mark', '{ME}')",
              f"INSERT INTO audit_log (actor_role, action, target, diff_md) SELECT role, 'rebirth', 'role_rebirths.{ME}', "
              f"'пересоздание отмечено ' || at || ' UTC самой ролью' FROM role_rebirths"])
        same("⑤", "вторая отметка за час не ставится", call, [], words="отметка уже есть")
        done = stand.probe("mark", "rebirth", json.dumps({"role": ME}))
        case("⑤", "вторую не ставит и сама отметка службы", done.returncode == 0 and json.loads(done.stdout)["changed"] == 0, tail(done))
    if wanted("⑥"):
        stand.fresh()
        phase = ("md-phase.py", "--db", stand.db, "--actor", ME)
        upsert = "INSERT OR REPLACE INTO meta (key, value) VALUES ('md_phase', '{0}')"

        def shown(done) -> str:                          # без строки о номере в журнале и общей строки холостого прогона
            return "\n".join(line for line in done.stdout.splitlines() if "холост" not in line.lower())
        dry = stand.run(*phase, "--set", "4", "--dry-run")
        case("⑥", "холостой прогон ничего не пишет", dry.returncode == 0 and rows(stand.db) == rows(stand.copy), tail(dry))
        wet = stand.run(*phase, "--set", "4")
        stand.write(stand.copy, [audit(ME, "md_phase_set", "meta.md_phase", "— → 4"), upsert.format(4)])
        gap = difference(rows(stand.db), rows(stand.copy))
        case("⑥", "фаза записана, строка журнала правок рядом; показ — тот же, что обещал холостой прогон",
             wet.returncode == 0 and not gap and shown(wet) == shown(dry),
             f"{tail(wet)} · таблицы: {gap} · холостой показал: {shown(dry)[-300:]}")
        same("⑥", "повтор той же фазы строк не добавляет", program(*phase, "--set", "4"), [], words="уже записано")
        same("⑥", "другая фаза", program(*phase, "--set", "1"),
             [audit(ME, "md_phase_set", "meta.md_phase", "4 → 1"), upsert.format(1)])
        same("⑥", "признак убран", program(*phase, "--clear"),
             [audit(ME, "md_phase_clear", "meta.md_phase", "1 → —"), "DELETE FROM meta WHERE key = 'md_phase'"])
    if wanted("⑦"):
        for number, column in enumerate(("transcript_id", None)):
            drop = [] if column else [f"ALTER TABLE {t} DROP COLUMN transcript_id" for t in ("role_sessions", "role_sessions_history")]
            extra = (", transcript_id", ", 'запись-1'") if column else ("", "")
            stand.fresh(*drop, OLD_ADDRESS.format(*extra))
            same("⑦", "прежний адрес ушёл в историю, новый записан" + ("" if column else " — и на базе без номера записи разговора"),
                 program("signal-templates.py", "--db", stand.db, *NEW_ADDRESS),
                 [f"INSERT INTO role_sessions_history (role, address, session_id, noted_at, noted_by, source, note{extra[0]}, superseded_by) "
                  f"SELECT role, address, session_id, noted_at, noted_by, source, note{extra[0]}, '{ME}' FROM role_sessions",
                  f"UPDATE role_sessions SET address = 'alpha-new [222bbb]', session_id = 'local_new', noted_at = datetime('now'), "
                  f"noted_by = '{ME}', source = 'listing'" + (", transcript_id = NULL" if column else "")])
        stand.fresh()
        same("⑦", "первый адрес роли: истории нет", program("signal-templates.py", "--db", stand.db, *NEW_ADDRESS),
             [f"INSERT INTO role_sessions (role, address, session_id, noted_at, noted_by, source) VALUES "
              f"('{ME}', 'alpha-new [222bbb]', 'local_new', datetime('now'), '{ME}', 'listing')"])
    if wanted("⑧"):
        for name, drop in (("снимок записан", []), ("таблицы снимков нет — заведена", ["DROP TABLE IF EXISTS stats_log"])):
            stand.fresh(*drop)
            done = stand.run("stats.py", "--db", stand.db, "--json", "--record")
            con = sqlite3.connect(stand.copy)
            con.execute("CREATE TABLE IF NOT EXISTS stats_log (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                        "captured_at TEXT NOT NULL DEFAULT (datetime('now')), snapshot_json TEXT NOT NULL)")
            shot = json.loads(done.stdout) if done.stdout.strip().startswith("{") else {}
            con.execute("INSERT INTO stats_log (snapshot_json) VALUES (?)", (json.dumps(shot, ensure_ascii=False),))
            con.commit()
            con.close()
            gap = difference(rows(stand.db), rows(stand.copy))
            case("⑧", name, done.returncode == 0 and bool(shot) and not gap, f"{tail(done)} · {gap}")
    if wanted("⑨"):
        stand.fresh("INSERT INTO meta (key, value) VALUES ('pack_rules_base', '{}')")
        for key in ("pack_rules_base", "pack_rules_skipped"):
            same("⑨", f"{key} записан", lambda key=key: stand.probe("meta", key, '{"б/правило": "f00", "а/правило": "ba7"}'),
                 [f"INSERT OR REPLACE INTO meta (key, value) VALUES ('{key}', '{{\"а/правило\": \"ba7\", \"б/правило\": \"f00\"}}')"])
    if wanted("⑩"):
        stand.fresh()
        crowd = [subprocess.Popen(**stand.command("lease.py", ("take", "--db", stand.db, "--role", f"ROLE{n}", "--tools", "one.py",
                                                               "--reason", "проба", "--minutes", "30"), f"ROLE{n}"),
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for n in range(6)]
        said = [p.communicate(timeout=180)[0] for p in crowd]
        codes = sorted(p.returncode for p in crowd)
        con = sqlite3.connect(stand.db)
        alive, waits = (con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("tool_leases", "tool_lease_waits"))
        con.close()
        case("⑩", "шесть ролей разом: взяла одна, пятерым отказ и строка ожидания", codes == [0] + [3] * 5 and (alive, waits) == (1, 5),
             f"коды {codes}, объявлений {alive}, ожиданий {waits} · {[s[-200:] for s in said if 'ОТКАЗ' not in s]}")
    if wanted("⑪"):
        # закрытая таблица отказывает последнему запросу отметки, а первые уже исполнены
        closed = "CREATE TRIGGER closed BEFORE {1} ON {0} BEGIN SELECT RAISE(ABORT, 'таблица закрыта стендом'); END"
        whole = {
            "lease-take": (("audit_log", "INSERT"), {"role": ME, "tools": "one.py", "reason": "проба", "term": "+30 minutes",
                                                     "names": '["one.py"]', "note": "проба", "alongside": None}),
            "lease-release": (("audit_log", "INSERT"), {"lease": 7, "role": ME, "note": "готово"}),
            "rebirth": (("audit_log", "INSERT"), {"role": ME}),
            "md-phase": (("meta", "INSERT"), {"actor": ME, "value": "4"}),
            "md-phase-clear": (("meta", "DELETE"), {"actor": ME}),
            "session-address": (("role_sessions", "UPDATE"), {"role": ME, "address": "a [1]", "session": "s", "actor": ME, "source": "self",
                                                              "transcript": None}),
            "backoff": (("sync_backoff", "INSERT"), {"role": ME, "sleep": 300, "streak": 0, "seen": 1, "bridge": None}),
            "backoff-news": (("sync_backoff", "INSERT"), {"role": ME, "sleep": 300, "seen": 1, "bridge": None}),
            "backoff-reset": (("sync_backoff", "UPDATE"), {"role": ME, "sleep": 300})}
        bad = []
        for mark, (table, values) in whole.items():
            seeds = [taken(ME, "one.py", "правка", number=7)] if mark == "lease-release" else []
            seeds += [OLD_ADDRESS.format("", "")] if mark == "session-address" else []
            seeds += ["INSERT INTO meta (key, value) VALUES ('md_phase', '1')"] if mark.startswith("md-phase") else []
            if mark.startswith("backoff"):               # у старой базы первым идёт столбец: отказ обязан убрать и его
                seeds += [*RHYTHM_TABLE, f"INSERT INTO sync_backoff VALUES ('{ME}', 900, 3, 1, '2026-01-02 03:04:05')", "DROP TABLE schema_migrations"]
            stand.fresh(*seeds, closed.format(*table))
            done = stand.probe("mark", mark, json.dumps(values))
            gap = difference(rows(stand.db), rows(stand.copy))
            if done.returncode != 1 or "таблица закрыта стендом" not in done.stderr or gap:
                bad.append(f"{mark}: {tail(done)} · {gap}")
        case("⑪", f"отметка из нескольких запросов не ложится наполовину: {len(whole)} отметок", not bad, "\n     ".join(bad))
    if wanted("⑫"):
        stand.fresh()
        path = stand.scripts / "stats.py"
        text = path.read_bytes()
        path.write_bytes(text.replace(b'mark("stats"', b'mark("stats-of-tomorrow"'))
        try:
            done = stand.run("stats.py", "--db", stand.db, "--record")
        finally:
            path.write_bytes(text)
        case("⑫", "служба не знает отметки: код 69, названы отметка и команда обновления, база не тронута",
             done.returncode == NO_SERVICE and "«stats-of-tomorrow»" in done.stderr and "update-tools.py --apply" in done.stderr
             and "Traceback" not in done.stderr and rows(stand.db) == rows(stand.copy), tail(done))
    if wanted("⑬"):
        stand.fresh()
        stand.service(False)
        try:
            calls = {"lease.py": ("take", *lease_args, "--tools", "one.py"), "sync_backoff.py": ("--db", stand.db, "--role", ME),
                     "rebirth-mark.py": ("--db", stand.db, "--role", ME), "md-phase.py": ("--db", stand.db, "--set", "4", "--actor", ME),
                     "stats.py": ("--db", stand.db, "--record"), "check-errors.py": ("--db", stand.db),
                     "share-rules.py": ("--db", stand.db, "--to", "near", "--diff"), "rules-from-pack.py": ("--db", stand.db),
                     "signal-templates.py": ("--db", stand.db, *NEW_ADDRESS), "scratch-folders.py": ("--db", stand.db, "--contour")}
            for script, args in calls.items():
                done = stand.run(script, *args)
                case("⑬", f"{script} без службы: код 69 и причина", done.returncode == NO_SERVICE and "служба не найдена" in done.stderr
                     and "Traceback" not in done.stderr, tail(done))
            for part, words in (("news", "НЕ ПОСЧИТАНО"), ("rhythm", "НЕ ПОСЧИТАН")):
                done = stand.probe(part, ME)
                case("⑬", f"строка в конце чтения ленты ({part}) вызывающего не роняет и причину называет",
                     done.returncode == 0 and words in done.stdout and "такого файла нет" in done.stdout and not done.stderr, tail(done))
            done = stand.run("scratch-folders.py", "--db", stand.db, "--role", ME, "--brief")
            case("⑬", "строка о черновой папке вызывающего не роняет и причину называет",
                 done.returncode == 0 and "замер не сделан" in done.stdout and "такого файла нет" in done.stdout, tail(done))
        finally:
            stand.service(True)
        case("⑬", "база без службы не тронута", rows(stand.db) == rows(stand.copy), difference(rows(stand.db), rows(stand.copy)))
    if wanted("⑭"):
        stand.fresh()
        ask = ("--db", stand.db, "--to", "near", "--diff")
        done = stand.run("share-rules.py", *ask)
        case("⑭", "расхождение с соседом показано по данным его базы", done.returncode == 0 and "текст расходится: 1" in done.stdout
             and "stand-rule" in done.stdout, tail(done))
        for path in stand.origins:
            if stand.neighbour in path.parents:
                path.write_text(f"{(stand.root / 'нет' / 'gordi-wall').as_posix()}\n{path.parent.as_posix()}\n", encoding="utf-8", newline="\n")
        done = stand.run("share-rules.py", *ask)
        stand.service(True)
        case("⑭", "у соседа нет службы: отказ словами, код 69, своей службой его базу не читают",
             done.returncode == NO_SERVICE and "служба контура «near»" in done.stderr and not done.stdout.strip(), tail(done))
    if wanted("⑮"):
        stand.fresh()
        for script, *args in (("lease.py", "status"), ("stats.py",), ("md-phase.py",), ("check-errors.py",), ("check-errors.py", "--stats"),
                              ("rebirth-mark.py", "--role", ME, "--list"), ("signal-templates.py", "--list"),
                              ("scratch-folders.py", "--role", ME, "--brief")):
            done = stand.run(script, *args, "--db", stand.db)
            case("⑮", f"{' '.join([script, *args])}: показ отвечает", done.returncode == 0, tail(done))
        ours = [line for line in stand.opens.read_text(encoding="utf-8").splitlines() if "mezosync.db" in line]
        case("⑮", "файла базы — своей и соседа — ни одна программа за прогон не открыла", not ours, " · ".join(sorted(set(ours))[:6]))
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ в копиях программ: имя · файл · образец · замена · какой случай обязан не пройти ══
BREAKS = (
    ("программа открывает файл базы сама", "stats.py", "conn = mezo_read.connect(db_path, __file__)", "import sqlite3; conn = sqlite3.connect(db_path)", "⑮"),
    ("холостой прогон фазы пишет", "md-phase.py", "    if dry:\n        row", "    if False:\n        row", "⑥"),
    ("холостой прогон фазы показывает прежнюю шапку", "md-phase.py", "        return row, AsWritten(conn, value)", "        return row, conn", "⑥"),
    ("занятость не доходит до службы", "lease.py", "names=json.dumps(my_names, ensure_ascii=False)", 'names="[]"', "①"),
    ("сон не передан", "sync_backoff.py", 'conn.mark("backoff", role=role, sleep=sleep, streak=streak', 'conn.mark("backoff", role=role, sleep=sleep, streak=0', "③"),
    ("схему без журнала программа не читает", "sync_backoff.py", '        if "no such column" not in str(e):', "        if True:", "④"),
    ("отказ службы роняет строку чтения ленты", "sync_backoff.py", "    except (Exception, mezo_read.NoService) as exc:                # noqa: BLE001 — см. line()", "    except Exception as exc:", "⑬"),
    ("причина отказа у черновой папки — одно число", "scratch-folders.py", "said = e.text if isinstance(e, mezo_read.NoService) else e.code", "said = e.code", "⑬"),
    ("совет обновить контур потерян", "mezo_read.py", '". Обновите контур: update-tools.py --apply" if question["op"] == "mark" else ""', '""', "⑫"),
    ("базу соседа читает своя служба", "share-rules.py", 'mezo_read.connect(their_db, their_db.parent / "scripts" / "set-rule.py", quiet=True)', "mezo_read.connect(their_db, __file__, quiet=True)", "⑭"),
    ("опора и отказы перепутаны", "rules-from-pack.py", '{"pack_rules_base": "pack-base", "pack_rules_skipped": "pack-skip"}', '{"pack_rules_base": "pack-skip", "pack_rules_skipped": "pack-base"}', "⑨"),
)
# ══ и в копии исходников службы — одной сборкой: случаи у них разные ══
SERVICE_BREAKS = (
    ("занятость не судится", "WHERE :alongside IS NOT NULL OR NOT EXISTS ({BusyTools})", "WHERE :alongside IS NOT NULL OR 1", "⑩"),
    ("снятие без пометки пишет пустое", "coalesce(nullif(:note, ''), 'без пометки')", "coalesce(:note, '')", "②"),
    ("тишина не копится", "quiet_streak = excluded.quiet_streak, last_seen_id", "quiet_streak = 0, last_seen_id", "③"),
    ("пересоздание отмечается сколько угодно раз", " AND at >= datetime('now', '-1 hour'))", " AND 0)", "⑤"),
    ("фаза без строки журнала правок", "(:actor, 'md_phase_set', 'meta.md_phase', ", "(:actor, 'md_phase', 'meta.md_phase', ", "⑥"),
    ("прежний адрес в историю не уходит", "note, transcript_id, :actor FROM role_sessions WHERE role = :role", "note, transcript_id, :actor FROM role_sessions WHERE 0 AND role = :role", "⑦"),
    ("таблица снимков не заводится", "CREATE TABLE IF NOT EXISTS stats_log", "CREATE TEMP TABLE IF NOT EXISTS stats_log", "⑧"),
    ("отметка ложится по частям", '            db.Exec("BEGIN IMMEDIATE");\n            foreach (var step in steps)', '            db.Exec("BEGIN IMMEDIATE"); db.Exec("COMMIT");\n            foreach (var step in steps)', "⑪"),
    ("отметка ложится по частям: конец", 'total_changes()")[0][0]!;\n            db.Exec("COMMIT");', 'total_changes()")[0][0]!;', "⑪"),
)


def breaks(stand: Stand, root: Path) -> int:
    """Итог поломок: 0 — все пойманы, 1 — нет, 2 — службу собрать нечем, её поломки не проверены."""
    survived, unchecked = [], 0

    def verdict(name: str, expected: str, caught: bool, why: str = "") -> None:
        if not caught:
            survived.append(name)
        print(f"{'✅ поймана' if caught else '🔴 НЕ ПОЙМАНА'}: {name} — ждали отказ случая {expected}{why}")

    for name, file, old, new, expected in BREAKS:
        paths = [p for p in (stand.scripts / file, stand.tools / file) if p.exists()]
        whole = [p.read_bytes() for p in paths]
        text = whole[0].decode("utf-8").replace("\r\n", "\n")
        if text.count(old) != 1:
            verdict(name, expected, False, f" — НЕ ПОСТАВЛЕНА: образец найден {text.count(old)} раз")
            continue
        for path in paths:
            path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
        stand.opens.write_text("", encoding="utf-8")
        try:
            verdict(name, expected, expected in judge(stand, only={expected}, show=False))
        finally:
            for path, before in zip(paths, whole):
                path.write_bytes(before)
    try:
        exe = mezo_stand.build_broken_service(mezo_target.script("lease.py"), [("ReadSession.cs", old, new) for _, old, new, _ in SERVICE_BREAKS], root)
        mezo_stand.point_client_to(stand.scripts, exe)
        mezo_stand.point_client_to(stand.tools, exe)
        stand.origins = {p: p.read_bytes() for p in stand.origins}
    except mezo_stand.BrokenServiceRefused as e:
        unchecked = len(SERVICE_BREAKS)
        print(f"⚠️ НЕ ПРОВЕРЕНЫ {unchecked} поломок в копии службы: {e}")
    else:
        failed = judge(stand, only={expected for *_, expected in SERVICE_BREAKS}, show=False)
        for name, _, _, expected in SERVICE_BREAKS:
            verdict(name, expected, expected in failed)
    total = len(BREAKS) + len(SERVICE_BREAKS)
    print("-" * 76)
    print(f"{'🔴' if survived else '⚠️' if unchecked else '✅'} нарочных поломок поймано {total - len(survived) - unchecked} из {total}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else "") + (f"; не проверены: {unchecked}" if unchecked else ""))
    return 1 if survived else 2 if unchecked else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки (собирает службу)")
    args = parser.parse_args()
    print(f"⚖️ испытуется: {mezo_target.label()}")
    root = mezo_stand.new("house-marks-")
    lost = mezo_stand.give_service(mezo_target.scripts_root(), root)
    if lost:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {lost}\n   Это ОТКАЗ мерить, а не провал: код 2.")
        mezo_stand.release(root)
        return 2
    stand = Stand(root / "stand")
    failed = judge(stand)
    print("-" * 76)
    if failed:
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(failed))}")
        return 1
    print("✅ ПРИНЯТО: служебные строки пишет служба — те же, что писали программы, целиком или никак")
    (root / "broken").mkdir()
    return breaks(stand, root / "broken") if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
