#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: служебные строки, пометку «исправлено» и правила для соседа пишет служба — те же, что прежде писали сами программы,
целиком или никак.

ПОВОД (карточка 806, пункт ①). Десять программ открывали файл базы сами, чтобы оставить служебную строку: объявление о правке,
счёт нового, фазу перехода, отметку пересоздания, адрес чата, замер, память сверки с пакетом. Теперь файл открывает служба, а
строку пишет её названная отметка (ReadSession.Marks): программа передаёт только значения. Замена годится, если строки остались
теми же, отметка не ложится наполовину, а без службы программа говорит об этом, а не молчит. Так же судятся две записи, у которых своё тело
службы: check-errors.py --resolve (пометка в ленте) и share-rules.py --apply --invited (правила в базу соседа — их пишет ЕГО
служба).

ЧТО СУДИТСЯ — на стенде, живой базы приёмка не касается. В ①–⑨ и ⑯–⑲ программа зовётся на базе стенда, а на её копии исполняются
запросы, которыми эту же строку писала прежняя программа (ЭТАЛОН); таблицы обеих баз обязаны совпасть до строки, часы — до пяти
минут:
  ① объявление о правке взято; имя занято — отказ (код 3) и одна строка ожидания; рядом с чужим — две строки журнала правок
  ② объявление снято с пометкой и без неё; чужое и уже снятое не снимаются, таблицы прежние
  ③ сон до сверки и счёт нового: первый вызов, тишина, новая записка, сброс, чтение ленты
  ④ то же на старой базе: таблицы sync_backoff нет; столбца отметки моста нет, журнала схемы — тоже (столбец заводит служба);
    журнал схемы есть — столбец на ходу не заводится, программа называет шаг схемы
  ⑤ отметка пересоздания; вторая за час не ставится, роли вне реестра — тоже
  ⑥ фаза перехода: запись, повтор, снятие; холостой прогон не пишет ничего и показывает ту же шапку, что покажет запись, и тот же
    номер строки журнала правок
  ⑦ адрес чата: прежняя строка ушла в историю; на базе без столбца transcript_id — тоже
  ⑧ снимок счётчиков; таблицы stats_log нет — заводится
  ⑨ память сверки с пакетом: опора и отказы
  ⑩ шесть ролей берут один инструмент разом: одна взяла, остальным отказ, живое объявление одно
  ⑪ последний запрос отметки отказал — не записано ничего, у каждой отметки из нескольких запросов
  ⑫ служба не знает отметки: код 69 и команда обновления, база не тронута
  ⑬ службы нет: каждая программа — код 69 с причиной, база не тронута; строка в конце чтения ленты и строка о черновой папке
    вызывающего не роняют и причину называют
  ⑭ правила соседнего контура читает ЕГО служба; её нет — отказ словами, код 69, и при показе разницы, и при записи
  ⑮ ни одна программа за весь прогон файла базы не открыла — судится последним
  ⑯ пометка «исправлено» легла на записку с тегом DWERR и только на неё, повтор ничего не меняет; столбца пометки нет — заведён
  ⑰ сбой посреди номеров: не помечено ничего, столбец не заведён, строк «помечено» на экране нет
  ⑱ правила легли в базу соседа: новое появилось, у прежнего сменились текст и основание, замок и
    срок прежние; на каждое — строка журнала правок с прежним и новым текстом; писала служба соседа
  ⑲ сбой посреди правил: у соседа не осталось ничего
  ⑳ обе записи проходят при включённом отказе записи мимо службы
  ㉑ служба старше программы и такой записи не знает: код 64, слова, что делать, база не тронута
  ㉒ ответ службы потерян: код 6 и «исход неизвестен», а не «сделано»
  ㉓ правило, запертое владельцем соседа, по приглашению не меняется: отказывают и программа, и служба соседа, и не ложится ничего;
    каталог его отдаёт, и команда в нём замка не трогает; без слов, чем попросили, ничего не пишется
  ㉔ чем попросили — в основании перенесённых правил

Открытия считает ловушка sys.addaudithook на sqlite3.connect: она подключается к каждому запуску через sitecustomize.

ЗОВУТ ТАК:
    python bite-house-marks.py             случаи
    python bite-house-marks.py --break     и нарочные поломки: в копиях программ и в копии исходников службы (каждой своя сборка)
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402
import mezo_wall     # noqa: E402

NO_SERVICE = 69
ME, OTHER = "ALPHA", "BETA"
SCRIPTS = ("lease.py", "sync_backoff.py", "rebirth-mark.py", "md-phase.py", "stats.py", "check-errors.py", "share-rules.py",
           "rules-from-pack.py", "set-rule.py", "read-phoenix.py")          # последние две зовут испытуемые
TOOLS = ("signal-templates.py", "scratch-folders.py")          # лежат рядом с приёмками
PHASE_RULE = "md-to-sqlite-phased-cutover"

# Каждое открытие базы самой программой — строка в файле: кто открыл и что; каждый запуск службы — строка в другом. По просьбе
# случая ответ тела службы теряется по дороге: своё служба сделала, а программа получила пустоту
HOOK = '''import os
import subprocess
import sys


def note(event, args):
    if event == "sqlite3.connect":
        with open(os.environ["HOUSE_MARKS_OPENS"], "a", encoding="utf-8") as out:
            out.write(f"{sys._getframe(1).f_code.co_filename}: {args[0]}\\n")
    elif event == "subprocess.Popen":
        with open(os.environ["HOUSE_MARKS_CALLS"], "a", encoding="utf-8") as out:
            out.write(f"{args[1]}\\n")


sys.addaudithook(note)
if os.environ["HOUSE_MARKS_LOSE_ANSWER"]:
    whole = subprocess.run

    def run(*args, **options):
        done = whole(*args, **options)
        done.stdout = b""
        return done

    subprocess.run = run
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
        self.opens, self.calls = root / "opens.txt", root / "calls.txt"
        self.lost = False                                  # терять ли ответ службы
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
        exe = mezo_wall.locate(self.scripts / "set-rule.py")            # соседу — своя сборка: по пути видно, чью службу позвали
        shutil.copytree(exe.parent, self.neighbour / "service")
        mezo_wall.write_origin(self.neighbour / "scripts", self.neighbour / "service" / exe.name)
        self.near, self.near_clean = self.neighbour / "mezosync.db", root / "near-clean.db"
        mezo_stand.snapshot_db(self.clean, self.near_clean)
        self.write(self.near_clean, ["UPDATE rules SET body = 'текст соседа', locked_by = 'coord', basis = 'слово соседа', authorized = "
                                     "'владелец соседа', source_ref = 'письмо', expiry_kind = 'until_event', expiry_cond = 'до переезда' "
                                     "WHERE rule_key = 'stand-rule'"])
        mezo_stand.snapshot_db(self.near_clean, self.near)
        self.origins = {p: p.read_bytes() for p in root.rglob("wall-origin.txt")}
        self.fresh()

    @staticmethod
    def write(db: Path, statements) -> None:
        """Исполнить запросы: строка — запрос, пара — запрос и его значения."""
        con = sqlite3.connect(db)
        for sql in statements:
            con.execute(*([sql] if isinstance(sql, str) else sql))
        con.commit()
        con.close()

    def fresh(self, *statements) -> None:
        """Чистая база стенда с посевом случая и такая же копия для эталона."""
        mezo_stand.snapshot_db(self.clean, self.db)      # не копией файла: журнал WAL прошлого случая остался бы рядом
        self.write(self.db, statements)
        mezo_stand.snapshot_db(self.db, self.copy)

    def fresh_near(self, *statements) -> None:
        """Чистая база соседа с посевом случая и такая же копия для эталона."""
        mezo_stand.snapshot_db(self.near_clean, self.near)
        self.write(self.near, statements)
        mezo_stand.snapshot_db(self.near, self.copy)

    def packed(self) -> tuple:
        """Перенос каталогом: ответ программы, текст APPLY.txt и команды из него по ключам правил."""
        folder = Path(tempfile.mkdtemp(prefix="out-", dir=self.root)) / "rules"
        done = self.run("share-rules.py", "--db", self.db, *INVITED[:5], "--out", folder)
        said = (folder / "APPLY.txt").read_text(encoding="utf-8") if (folder / "APPLY.txt").is_file() else ""
        return done, said, {line.split("--key ")[1].split()[0]: line for line in said.splitlines() if line.startswith("python ")}

    def accept(self, line: str) -> subprocess.CompletedProcess:
        """Команда из APPLY.txt, исполненная у соседа: вместо меток — роль и кто разрешил."""
        words = [w.strip('"') for w in shlex.split(line.replace("<РОЛЬ>", ME).replace("<КТО_РАЗРЕШИЛ>", "coord"), posix=False)]
        return subprocess.run([sys.executable, "-X", "utf8", *words[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=180, env=mezo_stand.stand_env(self.neighbour.parent, MEZO_ROLE=ME, PYTHONDONTWRITEBYTECODE="1"))

    def near_rule(self) -> tuple:
        """Текст и замок правила stand-rule у соседа."""
        con = sqlite3.connect(self.near)
        row = con.execute("SELECT body, locked_by FROM rules WHERE rule_key = 'stand-rule'").fetchone()
        con.close()
        return row

    def without_mark(self) -> list:
        """Запросы, которыми лента теряет столбец пометки: представления на него ссылаются и мешают его снять."""
        con = sqlite3.connect(self.clean)
        views = [name for name, in con.execute("SELECT name FROM sqlite_master WHERE type = 'view'")]
        con.close()
        return [*(f"DROP VIEW {name}" for name in views), "ALTER TABLE messages DROP COLUMN resolved"]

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
                                   HOUSE_MARKS_CALLS=str(self.calls), HOUSE_MARKS_LOSE_ANSWER="1" if self.lost else "",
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
FAILURE = "INSERT INTO messages (id, writer_role, body_md, tags) VALUES ({0}, 'BETA', 'ошибка двойной записи', '[\"CORE\", \"DWERR\"]')"
RESOLVED = "UPDATE messages SET resolved = 1 WHERE id = {0}"
LENT = "INSERT INTO rules (rule_key, body, locked_by, status) VALUES ('lent-rule', 'новое правило', 'owner', 'active')"
# Правила, которые у нас уже не действуют: снятое и заменённое другим
GONE = ("INSERT INTO rules (rule_key, body, status, revoked_at, revoked_by, revoked_reason) VALUES "
        "('gone-rule', 'снятое правило', 'revoked', '2026-01-02 03:04:05', 'owner', 'порядок сменился')",
        "INSERT INTO rules (rule_key, body, status, superseded_by) SELECT 'replaced-rule', 'прежнее правило', 'superseded', id FROM rules "
        "WHERE rule_key = 'stand-rule'")
INVITED = ("--to", "near", "--keys", "lent-rule,stand-rule", "--apply", "--invited", "письмо соседа")
SHUT = ("--to", "near", "--keys", f"lent-rule,stand-rule,{PHASE_RULE}")          # последние два случай запирает у соседа
# Запрос, которым правила соседу клала прежняя программа
PUT_RULE = ("INSERT INTO rules (rule_key, body, locked_by, version, basis, authorized, source_ref, expiry_kind, status) "
            "VALUES (?,?,?,1,?,?,?,'forever','active') ON CONFLICT(rule_key) DO UPDATE SET body=excluded.body, basis=excluded.basis, "
            "source_ref=excluded.source_ref, version=rules.version+1, updated_at=datetime('now')")


def lent(near: Path) -> list:
    """Эталон переноса двух правил: запросы прежней программы и строки журнала правок. Минуту переноса ставит программа, эталон
    берёт её из базы соседа."""
    con = sqlite3.connect(near)
    said = con.execute("SELECT source_ref FROM rules WHERE rule_key = 'lent-rule'").fetchone()
    con.close()
    when = said[0].removeprefix("запрос соседа, перенос ") if said else "не перенесено"
    head = (f"📦 ПЕРЕНЕСЕНО ИЗ КОНТУРА-ДОНОРА `stand` {when}.\nИмена ролей и номера записок внутри — ЕГО: это следы, по которым "
            "правило заведено, а не адреса, куда идти (в его ленту вы не ходите). Пути инструментов приведены к вашему контуру "
            "замером, а не переписаны на глаз.\n⚖️ Если текст расходится с тем, как устроено У ВАС, — верьте своему устройству и "
            "перепишите правило: перенос даёт опыт, а не власть.\n\n")
    basis, source = "перенос из контура-донора stand; чем попросили: письмо соседа", f"запрос соседа, перенос {when}"

    def put(key, body, lock, action, versions, was, was_ground, now_ground) -> list:
        return [(PUT_RULE, (key, head + body, lock, basis, "просьба получателя", source)),
                ("INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES ('контур stand', ?, ?, ?)",
                 (action, key, f"{versions}\n\n--- БЫЛО ---\n{was}\n\n[основание было]\n{was_ground}"
                               f"\n\n--- СТАЛО ---\n{head + body}\n\n[основание стало]\n{now_ground}"))]
    return [*put("lent-rule", "новое правило", "coord", "create_rule", "v0 → v1", "(нет)", "(нет)",
                 f"основание: {basis}\nразрешил: просьба получателя\nсказано: {source}\nотмена: forever"),
            *put("stand-rule", "правило стенда", "coord", "update_rule", "v1 → v2", "текст соседа",
                 "основание: слово соседа\nразрешил: владелец соседа\nсказано: письмо\nотмена: until_event — до переезда",
                 f"основание: {basis}\nразрешил: владелец соседа\nсказано: {source}\nотмена: until_event — до переезда")]


@contextlib.contextmanager
def swapped(path: Path, old: str, new: str):
    """Программа с одной заменой в тексте — на время случая."""
    whole = path.read_bytes()
    if whole.count(old.encode("utf-8")) != 1:
        raise LookupError(f"{path.name}: образец «{old}» нужен ровно один")
    path.write_bytes(whole.replace(old.encode("utf-8"), new.encode("utf-8")))
    try:
        yield
    finally:
        path.write_bytes(whole)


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

    def same(number, name, call, expected, code=0, words="", db=stand.db, silent=False) -> None:
        """Программа на базе db и эталон на её копии оставили одинаковые таблицы; база для следующего шага — та же. Эталон-функция
        составляется после программы. silent: сделано не было ничего, и в stdout, где говорят о сделанном, пусто."""
        done = call()
        stand.write(stand.copy, expected() if callable(expected) else expected)
        gap = difference(rows(db), rows(stand.copy))
        case(number, name, done.returncode == code and words in done.stdout + done.stderr and not gap and not (silent and done.stdout),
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
        same("⑤", "роли нет в реестре: код 2, отметки нет", program("rebirth-mark.py", "--db", stand.db, "--role", "НИКТО", role="НИКТО"), [],
             code=2, words="роли НИКТО нет в реестре", silent=True)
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
        stand.fresh("INSERT INTO audit_log (id, actor_role, action, target) VALUES (41, 'BETA', 'проба', 'посев')")
        phase = ("md-phase.py", "--db", stand.db, "--actor", ME)
        upsert = "INSERT OR REPLACE INTO meta (key, value) VALUES ('md_phase', '{0}')"

        def shown(done) -> str:                          # без общей строки холостого прогона
            return "\n".join(line for line in done.stdout.splitlines() if "холост" not in line.lower())
        dry = stand.run(*phase, "--set", "4", "--dry-run")
        case("⑥", "холостой прогон ничего не пишет", dry.returncode == 0 and rows(stand.db) == rows(stand.copy), tail(dry))
        wet = stand.run(*phase, "--set", "4")
        stand.write(stand.copy, [audit(ME, "md_phase_set", "meta.md_phase", "— → 4"), upsert.format(4)])
        gap = difference(rows(stand.db), rows(stand.copy))
        case("⑥", "фаза записана, строка журнала правок рядом; показ — тот же, что обещал холостой прогон",
             wet.returncode == 0 and not gap and shown(wet) == shown(dry),
             f"{tail(wet)} · таблицы: {gap} · холостой показал: {shown(dry)[-300:]}")
        told = [re.findall(r"строка журнала правок (\d+)", done.stdout) for done in (dry, wet)]
        case("⑥", "номер строки журнала правок холостой прогон назвал тот, который она получила", told == [["42"], ["42"]], str(told))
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
        with swapped(stand.scripts / "stats.py", 'mark("stats"', 'mark("stats-of-tomorrow"'):
            done = stand.run("stats.py", "--db", stand.db, "--record")
        case("⑫", "служба не знает отметки: код 69, названы отметка и команда обновления, база не тронута",
             done.returncode == NO_SERVICE and "«stats-of-tomorrow»" in done.stderr and "update-tools.py --apply" in done.stderr
             and "Traceback" not in done.stderr and rows(stand.db) == rows(stand.copy), tail(done))
    if wanted("⑬"):
        stand.fresh()
        stand.service(False)
        try:
            for script, *args in (("lease.py", "take", *lease_args, "--tools", "one.py"), ("sync_backoff.py", "--db", stand.db, "--role", ME),
                                  ("rebirth-mark.py", "--db", stand.db, "--role", ME), ("md-phase.py", "--db", stand.db, "--set", "4", "--actor", ME),
                                  ("stats.py", "--db", stand.db, "--record"), ("check-errors.py", "--db", stand.db),
                                  ("check-errors.py", "--db", stand.db, "--resolve", 1),
                                  ("share-rules.py", "--db", stand.db, "--to", "near", "--diff"), ("rules-from-pack.py", "--db", stand.db),
                                  ("signal-templates.py", "--db", stand.db, *NEW_ADDRESS), ("scratch-folders.py", "--db", stand.db, "--contour")):
                done = stand.run(script, *args)
                case("⑬", f"{script}{' --resolve' if '--resolve' in args else ''} без службы: код 69 и причина", done.returncode == NO_SERVICE and "служба не найдена" in done.stderr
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
        stand.fresh(LENT, *GONE)
        stand.fresh_near()
        ask = ("--db", stand.db, "--to", "near", "--diff")
        done = stand.run("share-rules.py", *ask)
        case("⑭", "расхождение с соседом показано по данным его базы", done.returncode == 0 and "текст расходится: 1" in done.stdout
             and "stand-rule" in done.stdout, tail(done))
        case("⑭", "снятое и заменённое у нас в счёт не идут и недостающими у соседа не названы",
             "правил 2 · у нас живых 3" in done.stdout and "нет вовсе: 1\n" in done.stdout and "gone-rule" not in done.stdout
             and "replaced-rule" not in done.stdout, tail(done))
        with swapped(stand.scripts / "share-rules.py", 'conn.named("rule-list")', 'conn.named("rule-list-of-tomorrow")'):
            done, wrote = stand.run("share-rules.py", *ask), stand.run("share-rules.py", "--db", stand.db, *INVITED)
            packed, _said, commands = stand.packed()
        case("⑭", "та же старая служба: каталог собирается, а по приглашению — код 69 и не записано ничего", packed.returncode == 0
             and "и что заперто его владельцем, не знаю" in packed.stdout and sorted(commands) == ["lent-rule", "stand-rule"]
             and wrote.returncode == NO_SERVICE and rows(stand.near) == rows(stand.copy), f"{tail(packed)} · {tail(wrote)}")
        case("⑭", "служба соседа запроса не знает: код 69, обновить сказано ЕГО контур, а не наш",
             done.returncode == NO_SERVICE and "контур СОСЕДА" in done.stderr and "Обновите контур" not in done.stderr
             and "Traceback" not in done.stderr and not done.stdout.strip(), tail(done))
        for path in stand.origins:
            if stand.neighbour in path.parents:
                path.write_text(f"{(stand.root / 'нет' / 'gordi-wall').as_posix()}\n{path.parent.as_posix()}\n", encoding="utf-8", newline="\n")
        done, wrote = stand.run("share-rules.py", *ask), stand.run("share-rules.py", "--db", stand.db, *INVITED)
        packed, said, commands = stand.packed()
        stand.service(True)
        case("⑭", "каталог собирается и без ответа соседа: незнание названо, про слово его владельца сказано, замка в командах нет",
             packed.returncode == 0 and "Такое — по его слову" in said and "Что из названного у него уже есть" in packed.stdout and "появится" not in packed.stdout
             and sorted(commands) == ["lent-rule", "stand-rule"] and not any("--locked-by" in line for line in commands.values()), tail(packed))
        case("⑭", "у соседа нет службы: отказ словами, код 69, своей службой его базу не читают",
             done.returncode == NO_SERVICE and "служба контура «near»" in done.stderr and not done.stdout.strip(), tail(done))
        case("⑭", "и не пишут", wrote.returncode == NO_SERVICE and "служба контура «near»" in wrote.stderr and not wrote.stdout.strip()
             and rows(stand.near) == rows(stand.copy), tail(wrote))
        with swapped(stand.scripts / "share-rules.py", "call_body(their_client(their_db)", 'call_body(their_db.parent / "нет" / "нет.py"'):
            same("⑭", "служба соседа пропала между чтением и записью: код 69, не перенесено ничего",
                 program("share-rules.py", "--db", stand.db, *INVITED), [], code=NO_SERVICE, words="НЕ ПЕРЕНЕСЕНО НИЧЕГО", db=stand.near)
    if wanted("⑯"):
        stand.fresh(FAILURE.format(2), FAILURE.format(3))
        resolve = program("check-errors.py", "--db", stand.db, "--resolve", 2, 1, 77)
        said = "  ✅ #2 resolved\n  ⚠️  #1 не найден или не DWERR\n  ⚠️  #77 не найден или не DWERR\n"
        same("⑯", "помечена только записка с тегом DWERR", resolve, [RESOLVED.format(2)], words=said)
        same("⑯", "повтор ничего не меняет", resolve, [], words=said)
        stand.fresh(FAILURE.format(2), *stand.without_mark())
        same("⑯", "столбца пометки нет — заведён", resolve, ["ALTER TABLE messages ADD COLUMN resolved INTEGER DEFAULT 0", RESOLVED.format(2)])
    if wanted("⑰"):
        stand.fresh(FAILURE.format(2), FAILURE.format(3), *stand.without_mark(),
                    "CREATE TRIGGER closed BEFORE UPDATE ON messages WHEN new.id = 3 BEGIN SELECT RAISE(ABORT, 'записка закрыта стендом'); END")
        same("⑰", "вторую записку пометить нельзя: не помечена и первая — ни в базе, ни на экране, — столбец не заведён",
             program("check-errors.py", "--db", stand.db, "--resolve", 2, 3), [], code=70, words="не помечено ничего", silent=True)
    if wanted("⑱"):
        stand.fresh(LENT, *GONE)
        stand.fresh_near()
        same("⑱", "снятое, заменённое и неизвестное соседу не отдаются", program(
            "share-rules.py", "--db", stand.db, *INVITED[:2], "--keys", "gone-rule,replaced-rule,no-such-rule", *INVITED[4:]), [], code=1,
             words="⛔ gone-rule: снято у нас — отдавать нельзя\n⛔ replaced-rule: снято у нас — отдавать нельзя\n⛔ no-such-rule: у нас такого нет\n",
             db=stand.near)
        stand.calls.write_text("", encoding="utf-8")
        same("⑱", "правила и строки журнала правок у соседа — как у эталона", program("share-rules.py", "--db", stand.db, *INVITED),
             lambda: lent(stand.near), words=f"✅ Перенесено правил: 2 → {stand.near}", db=stand.near)
        asked = [line for line in stand.calls.read_text(encoding="utf-8").splitlines() if "rules-transfer" in line]
        case("⑱", "писала служба соседа, а не своя", len(asked) == 1 and "neighbour" in asked[0].split(" body ")[0], str(asked))
    if wanted("⑲"):
        stand.fresh(LENT)
        stand.fresh_near("CREATE TRIGGER closed BEFORE UPDATE ON rules BEGIN SELECT RAISE(ABORT, 'правила закрыты стендом'); END")
        same("⑲", "второе правило не легло: нет и первого, и строк журнала", program("share-rules.py", "--db", stand.db, *INVITED), [], code=1,
             words="НЕ ПЕРЕНЕСЕНО НИЧЕГО: запись в базу соседа не удалась", db=stand.near)
    if wanted("⑳"):
        stand.fresh(LENT, FAILURE.format(2))
        stand.fresh_near()
        for script, args, db, table, query, want in (
                ("check-errors.py", ("--resolve", 2), stand.db, "messages", "SELECT count(*) FROM messages WHERE resolved = 1", 1),
                ("share-rules.py", INVITED, stand.near, "rules", "SELECT count(*) FROM rules WHERE body LIKE '%ПЕРЕНЕСЕНО%'", 2)):
            # отказ стоит на одной таблице: всех, что под ним, у базы из файла схемы ещё нет
            stand.write(db, [mezo_wall.guard_trigger_sql(table, event) for event in mezo_wall.GUARD_EVENTS])
            done = stand.run(script, "--db", stand.db, *args)
            con = sqlite3.connect(db)
            found = con.execute(query).fetchone()[0]
            try:
                past = con.execute(f"DELETE FROM {table}").rowcount
            except sqlite3.Error:
                past = "отказано"
            con.close()
            case("⑳", f"{script}: запись прошла, а мимо службы та же таблица закрыта", done.returncode == 0 and (found, past) == (want, "отказано"),
                 f"{tail(done)} · записано строк {found}, запись мимо службы: {past}")
    if wanted("㉑"):
        for script, args, name, words, db in (
                ("check-errors.py", ("--resolve", 2), '"resolve", "db"', "Обновите контур: update-tools.py --apply", stand.db),
                ("share-rules.py", INVITED, '"rules-transfer"', "служба соседа этой записи не знает", stand.near)):
            stand.fresh(LENT, FAILURE.format(2))
            if db == stand.near:
                stand.fresh_near()
            with swapped(stand.scripts / script, name, name.replace('"', '"tomorrow-', 1)):
                same("㉑", f"{script}: отказ словами, база не тронута", program(script, "--db", stand.db, *args), [], code=64, words=words, db=db)
    if wanted("㉒"):
        stand.fresh(LENT, FAILURE.format(2))
        stand.fresh_near()
        stand.lost = True
        for script, *args in (("check-errors.py", "--resolve", 2), ("share-rules.py", *INVITED)):
            done = stand.run(script, "--db", stand.db, *args)
            case("㉒", f"{script}: исход назван неизвестным", done.returncode == 6 and "исход неизвестен" in done.stderr
                 and "✅" not in done.stdout, tail(done))
        stand.lost = False
    if wanted("㉓"):
        stand.fresh(LENT)
        ask = program("share-rules.py", "--db", stand.db, *SHUT, *INVITED[4:])
        for lock in ("owner", "owner-2026-07-29", " Owner"):
            stand.fresh_near(f"UPDATE rules SET locked_by = '{lock}' WHERE rule_key IN ('stand-rule', '{PHASE_RULE}')")
            same("㉓", f"замок соседа «{lock}»: по приглашению не легло ничего, оба запертых названы", ask, [], code=1,
                 words=f"НЕ ПЕРЕНЕСЕНО НИЧЕГО: у «near» заперто его владельцем: stand-rule, {PHASE_RULE}.", db=stand.near)
            with swapped(stand.scripts / "share-rules.py", "    if a.invited and closed:", "    if False:"):
                same("㉓", f"замок соседа «{lock}», а программа его не заметила: отказывает служба соседа, и новое правило тоже не легло", ask, [],
                     code=1, words=f"не удалась (заперто владельцем получателя: stand-rule, {PHASE_RULE})", db=stand.near)
        plan, asked = (stand.run("share-rules.py", "--db", stand.db, *SHUT, *more) for more in ((), INVITED[5:]))
        marked = [line.split()[1] for line in plan.stdout.splitlines() if "только каталогом" in line]
        case("㉓", "план помечает запертые правила, и только их", plan.returncode == 0 and marked == ["stand-rule", PHASE_RULE], tail(plan))
        case("㉓", "план с --invited об отказе говорит сразу", asked.returncode == 1 and "НЕ ПЕРЕНЕСЁТСЯ НИЧЕГО" in asked.stdout
             and "Готово к переносу" not in asked.stdout, tail(asked))
        packed, said, commands = stand.packed()
        case("㉓", "каталогом отдаётся: замка в командах нет ни у нового правила, ни у запертого, про слово владельца сказано",
             packed.returncode == 0 and sorted(commands) == ["lent-rule", "stand-rule"] and "Правило stand-rule заперто вашим владельцем" in said
             and "Правило lent-rule заперто" not in said and not any("--locked-by" in line for line in commands.values())
             and all('--authorized-by <КТО_РАЗРЕШИЛ> ' in line for line in commands.values()), tail(packed) + said)
        look, put = stand.accept(commands.get("stand-rule", "")[:-len("--apply")]), stand.accept(commands.get("stand-rule", ""))
        body, lock = stand.near_rule()
        eased = stand.accept(commands.get("stand-rule", "").replace("--apply", "--locked-by coord --apply"))
        case("㉓", "сосед применяет запертое сам: о слове владельца предупреждён, текст новый, замок прежний", look.returncode == put.returncode == 0
             and "ПРАВИЛО ЗАЛОЧЕНО ВЛАДЕЛЬЦЕМ" in look.stdout and body.startswith("📦 ПЕРЕНЕСЕНО") and lock == " Owner", f"{tail(look)} · {tail(put)}")
        case("㉓", "тем же текстом с --locked-by coord замок снимается", eased.returncode == 0 and stand.near_rule() == (body, "coord"), tail(eased))
        stand.fresh_near()
        for empty in ("", " "):
            same("㉓", f"--invited «{empty}»: отказ, к соседу не ходили", program("share-rules.py", "--db", stand.db, *INVITED[:-1], empty), [], code=1,
                 words="--invited пуст", db=stand.near)
        with swapped(stand.scripts / "share-rules.py", "    if a.invited is not None and not a.invited.strip():", "    if False:"):
            same("㉓", "просьбу без слов не примет и служба соседа: код 64", program("share-rules.py", "--db", stand.db, *INVITED[:-1], " "), [], code=64,
                 words="В базе соседа не изменено ничего", db=stand.near)
        with swapped(stand.scripts / "share-rules.py", '"invited": invited, ', ""):
            same("㉓", "прежняя программа не назвала, чем попросили: служба соседа не пишет, код 64", ask, [], code=64,
                 words="В базе соседа не изменено ничего", db=stand.near)
    if wanted("㉔"):
        stand.fresh(LENT)
        stand.fresh_near()
        done = stand.run("share-rules.py", "--db", stand.db, *INVITED)
        con = sqlite3.connect(stand.near)
        grounds = [row[0] for row in con.execute("SELECT basis FROM rules WHERE body LIKE '%ПЕРЕНЕСЕНО%'")]
        con.close()
        case("㉔", "чем попросили, видно в основании обоих правил", done.returncode == 0 and len(grounds) == 2
             and all(ground.endswith("чем попросили: письмо соседа") for ground in grounds), f"{tail(done)} · {grounds}")
    if wanted("⑮"):
        stand.fresh(LENT)
        stand.fresh_near()
        for script, *args in (("lease.py", "status"), ("stats.py",), ("md-phase.py",), ("check-errors.py",), ("check-errors.py", "--stats"),
                              ("check-errors.py", "--resolve", 1), ("share-rules.py", *INVITED),
                              ("rebirth-mark.py", "--role", ME, "--list"), ("signal-templates.py", "--list"),
                              ("scratch-folders.py", "--role", ME, "--brief")):
            done = stand.run(script, *args, "--db", stand.db)
            case("⑮", f"{' '.join(map(str, [script, *args]))}: отвечает", done.returncode == 0, tail(done))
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
    ("совет обновить контур потерян", "mezo_read.py", 'if any(words in error["internal"] for words in _UNKNOWN):', "if False:", "⑫"),
    ("базу соседа читает своя служба", "share-rules.py", "mezo_read.connect(their_db, their_client(their_db), quiet=True)", "mezo_read.connect(their_db, __file__, quiet=True)", "⑭"),
    ("старой службе соседа советуют обновить наш контур", "share-rules.py", '.removesuffix(" Обновите контур: update-tools.py --apply")', "", "⑭"),
    ("снятое правило отдаётся соседу", "share-rules.py", 'in ours.named("rule-list") if rule_status.in_force(body, live)}', 'in ours.named("rule-list")}', "⑭"),
    ("отметка пересоздания роли вне реестра", "rebirth-mark.py", 'conn.named("role-list", role=role)', 'conn.named("role-list", role=None)', "⑤"),
    ("холостой прогон называет не тот номер строки журнала", "md-phase.py", 'conn.named("meta-audit-next").fetchone()[0]', "1", "⑥"),
    ("правила соседу пишет своя служба", "share-rules.py", 'mezo_wall.call_body(their_client(their_db), "rules-transfer"', 'mezo_wall.call_body(__file__, "rules-transfer"', "⑱"),
    ("старая служба соседа не названа", "share-rules.py", "    if code == 64:", "    if code == 640:", "㉑"),
    ("потерянный ответ о правилах сошёл за успех", "share-rules.py", 'if code == 0 and out == f"✅ Перенесено правил: {len(plan)} → {their_db}\\n":', "if code == 0:", "㉒"),
    ("замок владельца соседа программа не видит", "share-rules.py", "rule_status.owner_locked(hers[k][1])]", "False]", "㉓"),
    ("замок с датой программа не узнаёт", "rule_status.py", r"\s*owner\b", r"\s*owner$", "㉓"),
    ("замок другим регистром программа не узнаёт", "rule_status.py", "locked_by or '', re.IGNORECASE)", "locked_by or '')", "㉓"),
    ("названо одно запертое правило из двух", "share-rules.py", "заперто его владельцем: {', '.join(closed)}. Просьба", "заперто его владельцем: {closed[0]}. Просьба", "㉓"),
    ("план запертого не помечает", "share-rules.py", 'if k in closed else "")', 'if False else "")', "㉓"),
    ("план с --invited обещает перенос", "share-rules.py", "        return 1\n    if not a.apply:", "        if a.apply:\n            return 1\n    if not a.apply:", "㉓"),
    ("команда каталога снимает замок владельца соседа", "share-rules.py", "f'--actor <РОЛЬ> --basis", "f'--locked-by coord --actor <РОЛЬ> --basis", "㉓"),
    ("каталог не говорит о слове владельца", "share-rules.py", " Такое — по его слову.", "", "⑭"),
    ("со старой службой соседа каталога нет", "share-rules.py", "        if not needed:", '        if not needed and "не знает" not in reason:', "⑭"),
    ("пустая просьба принята", "share-rules.py", 'sys.exit("⛔ --invited пуст', 'print("⛔ --invited пуст', "㉓"),
    ("чем попросили, соседу не сказано", "share-rules.py", "donor, when, a.invited, plan)", 'donor, when, "без слов", plan)', "㉔"),
    ("без ответа соседа каталога нет", "share-rules.py", "        if not needed:", "        if False:", "⑭"),
    ("старая служба, не знающая пометки, не названа", "check-errors.py", "        if code in (64, 70):", "        if code == 70:", "㉑"),
    ("на экране «помечено», а вызов откачен", "check-errors.py", "        if code == 0:                 # у откаченного вызова строки «помечено» уже неправда", "        if True:", "⑰"),
    ("потерянный ответ о пометке сошёл за успех", "check-errors.py", "code == 0 and _answers_all(out, ids)", "code == 0", "㉒"),
    ("опора и отказы перепутаны", "rules-from-pack.py", '{"pack_rules_base": "pack-base", "pack_rules_skipped": "pack-skip"}', '{"pack_rules_base": "pack-skip", "pack_rules_skipped": "pack-base"}', "⑨"),
)
# ══ и в копии исходников службы — каждая своей сборкой; порядок полей тот же ══
SERVICE_BREAKS = (
    ("занятость не судится", "ReadSession.cs", "WHERE :alongside IS NOT NULL OR NOT EXISTS ({BusyTools})", "WHERE :alongside IS NOT NULL OR 1", "⑩"),
    ("снятие без пометки пишет пустое", "ReadSession.cs", "coalesce(nullif(:note, ''), 'без пометки')", "coalesce(:note, '')", "②"),
    ("тишина не копится", "ReadSession.cs", "quiet_streak = excluded.quiet_streak, last_seen_id", "quiet_streak = 0, last_seen_id", "③"),
    ("пересоздание отмечается сколько угодно раз", "ReadSession.cs", " AND at >= datetime('now', '-1 hour'))", " AND 0)", "⑤"),
    ("фаза без строки журнала правок", "ReadSession.cs", "(:actor, 'md_phase_set', 'meta.md_phase', ", "(:actor, 'md_phase', 'meta.md_phase', ", "⑥"),
    ("прежний адрес в историю не уходит", "ReadSession.cs", "note, transcript_id, :actor FROM role_sessions WHERE role = :role", "note, transcript_id, :actor FROM role_sessions WHERE 0 AND role = :role", "⑦"),
    ("таблица снимков не заводится", "ReadSession.cs", "CREATE TABLE IF NOT EXISTS stats_log", "CREATE TEMP TABLE IF NOT EXISTS stats_log", "⑧"),
    ("отметка ложится по частям", "ReadSession.cs", '            db.Exec("BEGIN IMMEDIATE");\n            foreach (var step in steps)', '            db.Exec("BEGIN IMMEDIATE"); db.Exec("COMMIT");\n            foreach (var step in steps)', "⑪"),
    ("отметка до базы не доходит", "ReadSession.cs", 'total_changes()")[0][0]!;\n            db.Exec("COMMIT");', 'total_changes()")[0][0]!;', "①"),
    ("помечена и чужая записка", "FeedWriteBody.Resolve.cs", r"WHERE id = ? AND tags LIKE '%\"DWERR\"%'", "WHERE id = ?", "⑯"),
    ("пометки ложатся по одной", "FeedWriteBody.Resolve.cs", "            conn.Execute(MarkResolved, id);", "            conn.Commit(); conn.Execute(MarkResolved, id);", "⑰"),
    ("правило соседу без строки журнала правок", "RulesTransferBody.cs", '                SetRuleBody.LogEdit(conn, $"контур {donor}", key, old);', "                _ = old;", "⑱"),
    ("правила соседу ложатся по одному", "RulesTransferBody.cs", "                var old = SetRuleBody.RuleRow(conn, key);", "                conn.Commit(); var old = SetRuleBody.RuleRow(conn, key);", "⑲"),
    ("запертое владельцем получателя служба меняет", "RulesTransferBody.cs", "if (ownerLocked.Count > 0)", "if (ownerLocked.Count > 2)", "㉓"),
    ("служба называет одно запертое правило из двух", "RulesTransferBody.cs", '{string.Join(", ", ownerLocked)}', "{ownerLocked[0]}", "㉓"),
    ("замок с датой служба не узнаёт", "SetRuleBody.cs", r"\A\s*owner\b", r"\A\s*owner\z", "㉓"),
    ("замок другим регистром служба не узнаёт", "SetRuleBody.cs", r'owner\b", RegexOptions.IgnoreCase | ', r'owner\b", ', "㉓"),
    ("set-rule.py о замке владельца молчит", "SetRuleBody.cs", "if (old is not null && OwnerLocked(old[1])", "if (old is not null && OwnerLocked(null)", "㉓"),
    ("set-rule.py замок из команды не берёт", "SetRuleBody.cs", "!string.IsNullOrEmpty(a.LockedBy) ? a.LockedBy : old", "old", "㉓"),
    ("просьбу без слов служба принимает", "RulesTransferBody.cs", "if (string.IsNullOrWhiteSpace(invited))", "if (invited.Length == 0)", "㉓"),
    ("новое правило приехало запертым", "RulesTransferBody.cs", "VALUES (?,?,'coord',1", "VALUES (?,?,'owner',1", "⑱"),
    ("чем попросили, в правило не легло", "RulesTransferBody.cs", "; чем попросили: {invited}", "", "㉔"),
    ("запись правил соседу база не узнаёт как запись службы", "RulesTransferBody.cs", "dry: false, writes: true)", "dry: false, writes: false)", "⑳"),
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
    for number, (name, *edit, expected) in enumerate(SERVICE_BREAKS):
        # Каждой поломке — своя сборка: в общей две поломки одного случая прикрывали бы друг друга
        try:
            exe = mezo_stand.build_broken_service(mezo_target.script("lease.py"), [edit], root / str(number))
            mezo_stand.point_client_to(stand.scripts, exe)
            mezo_stand.point_client_to(stand.tools, exe)
            shutil.copytree(exe.parent, stand.neighbour / "service", dirs_exist_ok=True)
            stand.origins = {p: p.read_bytes() for p in stand.origins}
        except mezo_stand.BrokenServiceRefused as e:
            unchecked += 1
            print(f"⚠️ НЕ ПРОВЕРЕНА поломка в копии службы «{name}»: {e}")
        else:
            verdict(name, expected, expected in judge(stand, only={expected}, show=False))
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
    print("✅ ПРИНЯТО: служебные строки, пометку «исправлено» и правила соседу пишет служба — те же, что писали программы, целиком или никак")
    (root / "broken").mkdir()
    return breaks(stand, root / "broken") if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
