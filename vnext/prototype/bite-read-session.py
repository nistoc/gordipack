#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: чтение базы через службу (mezo_read.py) отдаёт то же, что sqlite3, а отказ службы не похож на «строк нет».

ПОВОД (карточка 806, пункт ①). Программы пакета открывали файл базы сами. mezo_read.py открывает его службой: программа
получает строки, а не файл. Перевод годится, только если замена не видна программе: те же значения тех же видов, те же
ошибки теми же словами, — и если отказ службы нельзя принять за пустой ответ.

ЧТО СУДИТСЯ — на стенде, живая база не открывается на запись:
  ① ответы: на каждом запросе перечня строки, виды значений и описание столбцов равны ответу sqlite3 на той же базе
  ② отказы базы: тот же класс исключения и те же слова, строки до отказа доходят
  ③ запись не проходит: база открыта только на чтение — спрошено у самого SQLite; отказ теми же словами, что у sqlite3 с
     mode=ro, файл базы не изменился; копию базы запросом не снять (VACUUM INTO), и запрет этот вопросом не снимается
     (PRAGMA query_only=OFF)
  ④ брошенный недочитанный ответ не держит базу: после следующего вопроса другой пишет и сворачивает журнал WAL
  ⑤ чужая запись видна следующему же запросу
  ⑥ на программу один процесс службы; программа кончилась — его нет, упала — тоже нет
  ⑦ службы нет: код 69, причина в потоке ошибок, ветка «except sqlite3.Error» отказа не ловит
  ⑧ quiet=True: исключение то же, в поток ошибок — ни знака
  ⑨ служба без режима чтения (старше программы): код 69 со словами про обновление
  ⑩ программа говорит по более новой версии разговора, чем служба: код 69; служба новее — чтение работает
  ⑪ служба умерла посреди чтения: код 69, а не пустой ответ
  ⑫ row_factory = sqlite3.Row: доступ по имени и по номеру, как у прежних программ
  ⑬ отметки о чтении: названные две пишутся, повтор ожидания строки не добавляет, чужая отметка — отказ
  ⑭ именованный запрос: каждый из ReadQueries*.cs исполнен, и ответ равен ответу на тот же текст SQL
  ⑮ именованный запрос: значения не хватает или оно лишнее — ошибка вызова; имени служба не знает — код 69, а не пустой ответ
  ⑯ служба без именованных запросов (старше программы): код 69 со словами про обновление

ЗОВУТ ТАК:
    python bite-read-session.py             случаи
    python bite-read-session.py --break     нарочные поломки: в копии клиента и в копии исходников службы (сборка)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402
import mezo_wall     # noqa: E402

# В дереве пакета испытуются его же скрипты, а база строится из его схемы: контура рядом может не быть (задание Windows в CI).
# В контуре — установленные скрипты и схема его базы.
PACK = Path(__file__).resolve().parents[2]
SCHEMAS = [] if os.environ.get("MEZO_SCRIPTS_ROOT") else sorted(
    (PACK / "schema").glob("mezosync_v*.sql"), key=lambda p: int(p.stem.rpartition("_v")[2]))
CLIENT = PACK / "scripts" / "mezo_read.py" if SCHEMAS else mezo_target.script("mezo_read.py")
NO_SERVICE = 69
# Значения для случая ⑭ по их именам: у каждого именованного запроса исполняется набор из этой таблицы. Каждый обязан
# вернуть хоть одну строку, иначе равенство ответов ничего не доказывает
SAMPLES = {"role": "СТЕНД", "section": "state", "texts": 1, "id": 1, "since": "2000", "until": "3000", "layer": "hot",
           "word": "%ЁЛК%", "subjects": '["урок"]', "happened_at": None, "revoked": 0, "undecided": 1, "words": '"ёлка"', "limit": 5,
           "after": 0, "upto": None, "first": 0, "last": 999, "not_by": "СТЕНД", "by": "ДРУГАЯ", "to": "THIRD", "token": "ключ",
           "chat": "чат", "roles": '["СТЕНД", "НИКТО"]', "minutes": 60, "days": 7, "open": 1, "card": None, "tag": "заявка #1",
           "tail": 1, "piece": 2, "key": "проба", "set": "universal", "sha": "отпечаток", "table": "rules"}

# Программа-проба: лежит рядом с копией клиента, как настоящая программа, и печатает исходы одним документом JSON
PROBE = r'''# -*- coding: utf-8 -*-
import json, os, sqlite3, sys
import mezo_read

db, part = sys.argv[1], sys.argv[2]


def direct():
    return sqlite3.connect("file:" + db.replace(os.sep, "/") + "?mode=ro", uri=True)


def outcome(connection, sql, params):
    """Чем кончился запрос: строки с видами значений, описание столбцов, класс и слова отказа, сколько строк дошло до него."""
    rows, cursor = [], None
    try:
        cursor = connection.execute(sql, params)
        for row in cursor:
            rows.append(repr(row))
        failure = None
    except (sqlite3.Error, sqlite3.Warning, OverflowError, MemoryError) as e:
        failure = f"{type(e).__name__}: {e}"
    return {"failure": failure, "names": repr(cursor.description) if failure is None else None, "rows": rows}


def compare(queries):
    bad = []
    mine, theirs = mezo_read.connect(db, __file__), direct()
    for name, sql, params in queries:
        a, b = outcome(mine, sql, params), outcome(theirs, sql, params)
        # Python теряет строку, уже прочитанную перед отказом следующей; служба её отдаёт — это не расхождение
        if b["failure"] and a["rows"][:len(b["rows"])] == b["rows"] and len(a["rows"]) - len(b["rows"]) == 1:
            a["rows"].pop()
        if a != b:
            field = next(k for k in a if a[k] != b[k])
            bad.append(f"{name}: {field}: служба {str(a[field])[:160]} · sqlite3 {str(b[field])[:160]}")
    return bad


MANY = "WITH RECURSIVE c(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM c WHERE n < 1234) SELECT n, 'строка ' || n FROM c"
ANSWERS = [
    ("кириллица", "SELECT id, writer_role, body_md FROM messages WHERE body_md LIKE ? ORDER BY id", ("%ЗАПИСКА%",)),
    ("все виды значений", "SELECT * FROM probe_values ORDER BY id", ()),
    ("вид каждого значения", "SELECT id, typeof(v) FROM probe_values ORDER BY id", ()),
    ("поиск по словам", "SELECT rowid, snippet(probe_fts, 0, '[', ']', '…', 5) FROM probe_fts WHERE probe_fts MATCH ? ORDER BY rank", ('"карточка"',)),
    ("дробные", "SELECT 1.0, 0.1 + 0.2, 1e300, -0.0, 9e999, -9e999, julianday('2026-12-25 06:30:00'), 5e-324", ()),
    ("края целых", "SELECT 9223372036854775807, -9223372036854775808, 0", ()),
    ("ответ длиннее порции", MANY, ()),
    ("одна строка длиннее порции", "SELECT n, hex(zeroblob(900000)) FROM (SELECT 1 AS n UNION SELECT 2 UNION SELECT 3)", ()),
    ("пустой ответ", "SELECT id, body_md FROM messages WHERE id < 0", ()),
    ("одинаковые и русские имена столбцов", "SELECT 1 AS a, 2 AS a, 3 AS «имя», 4", ()),
    ("устройство таблицы", "PRAGMA table_info(messages)", ()),
    ("план запроса", "EXPLAIN QUERY PLAN SELECT * FROM messages WHERE id = 1", ()),
    ("значения по порядку", "SELECT ?, ?, ?, ?, ?, ?", (None, "", "ё🙂\n\"'", -7, 2.5, b"\x00\xff")),
    ("пустое двоичное", "SELECT ?, typeof(?), x''", (b"", b"")),
    ("дробное без дробной части", "SELECT ?, typeof(?)", (3.0, 3.0)),
    ("бесконечность и не-число", "SELECT ?, ?, typeof(?)", (float("inf"), float("-inf"), float("nan"))),
    ("логическое", "SELECT ?, ?", (True, False)),
    ("значения по именам", "SELECT :role, @n, $x, :role", {"role": "СТЕНД", "n": 5, "x": None, "лишнее": 1}),
    ("значения по номерам", "SELECT ?2, ?1, ?2", ("первое", "второе")),
    ("пояснение после запроса", "SELECT 1 ; -- пояснение\n /* ещё */ ", ()),
    ("пустой запрос", "", ()),
    ("одно пояснение", "-- ничего", ()),
    ("нулевой знак внутри текста", "SELECT 'а' || char(0) || 'б'", ()),
]
FAILURES = [
    ("нет столбца", "SELECT нет_такого FROM messages", ()),
    ("нет таблицы", "SELECT 1 FROM нет_такой", ()),
    ("ошибка записи запроса", "SELEC 1", ()),
    ("два запроса", "SELECT 1; SELECT 2", ()),
    ("вторая точка с запятой", "SELECT 1 ; /* ещё */ ;", ()),
    ("значений меньше", "SELECT ?, ?", (1,)),
    ("значений больше", "SELECT 1", (1,)),
    ("имя не дано", "SELECT :a", {"b": 1}),
    ("словарь к безымянному", "SELECT ?", {"a": 1}),
    ("вид значения не хранится", "SELECT ?", (object(),)),
    ("целое вне 64 бит", "SELECT ?", (1 << 63,)),
    ("битый текст", "SELECT CAST(X'41ff42' AS TEXT) AS t", ()),
    ("битый текст кириллицей", "SELECT CAST(X'd09fff42' AS TEXT) AS t", ()),
    ("отказ на первой строке", "SELECT abs(-9223372036854775808)", ()),
    ("отказ после тысячи строк", MANY.replace("SELECT n, ", "SELECT CASE WHEN n = 1100 THEN abs(-9223372036854775808) ELSE n END, "), ()),
    ("неизвестная функция", "SELECT нет_функции(1)", ()),
]


def refusal(connection, name, **values):
    """Чем отказал именованный запрос; отказа нет — сколько строк отдал."""
    try:
        return f"отказа нет, строк {len(connection.named(name, **values).fetchall())}"
    except (sqlite3.Error, mezo_read.NoService) as e:
        return f"{type(e).__name__}: {e}"


if part == "answers":
    result = compare(ANSWERS)
elif part == "named":
    connection = mezo_read.connect(db, __file__)
    result = []
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "queries.json"), encoding="utf-8") as listed:
        queries = json.load(listed)
    if not queries:
        result.append("в ReadQueries*.cs не прочтено ни одного запроса")
    for name, sql, values in queries:
        for _ in range(3):                           # нынешний час в ответе мог смениться между двумя вызовами
            a, b = connection.named(name, **values), connection.execute(sql, values)
            named, plain = (a.description, a.fetchall()), (b.description, b.fetchall())
            if named == plain:
                break
        if named != plain or not named[1]:
            result.append(f"{name}: по имени строк {len(named[1])}, по тексту {len(plain[1])}")
elif part == "named-refusals":
    connection = mezo_read.connect(db, __file__, quiet=True)
    known = dict(role="СТЕНД", section="state")
    result = []
    for case, said, words in (
            ("не хватает значения", refusal(connection, "memory-section", role="СТЕНД"), ("ProgrammingError", ":section")),
            ("лишнее значение", refusal(connection, "memory-section", **known, layer="hot"), ("ProgrammingError", "«layer»")),
            ("опечатка в имени", refusal(connection, "memory-sectoin", **known), ("NoService", "«memory-sectoin» служба не знает", "update-tools.py --apply")),
            ("после отказов соединение отвечает", refusal(connection, "memory-section", **known), ("отказа нет, строк 1",))):
        if not all(w in said for w in words):
            result.append(f"{case}: {said}")
elif part == "named-swallow":
    try:
        print("ДОШЛИ СТРОКИ", len(mezo_read.connect(db, __file__).named("memory-parts").fetchall()))
    except sqlite3.Error:
        print("ПРИНЯТО ЗА ПУСТОЙ ОТВЕТ")
    sys.exit(0)
elif part == "failures":
    result = compare(FAILURES)
    for name, path in (("файла базы нет", db + ".нет"), ("файл — не база", __file__)):
        said = []
        for opener in (lambda: mezo_read.connect(path, __file__),
                       lambda: sqlite3.connect("file:" + path.replace(os.sep, "/") + "?mode=ro", uri=True)):
            try:
                opener().execute("SELECT count(*) FROM sqlite_master").fetchall()
                said.append("отказа нет")
            except sqlite3.Error as e:
                said.append(f"{type(e).__name__}: {e}")
        if said[0] != said[1]:
            result.append(f"{name}: служба {said[0]} · sqlite3 {said[1]}")
elif part == "opened":
    # запрет записи (query_only) прячет, как открыт файл: отказ одинаков. План «BEGIN IMMEDIATE» это показывает: SQLite просит
    # запись (1) у базы, открытой на запись, и чтение (0) у открытой на чтение. Файл не трогается, чужие соединения не мешают
    def asks_write(connection):
        plan = connection.execute("EXPLAIN BEGIN IMMEDIATE").fetchall()
        return [row[3] for row in plan if row[1] == "Transaction" and row[2] == 0]
    result = [f"{name}: {got}, ждали {want}" for name, got, want in (
        ("служба", asks_write(mezo_read.connect(db, __file__)), [0]),
        ("признак на открытой только на чтение", asks_write(direct()), [0]),
        ("признак на открытой и на запись", asks_write(sqlite3.connect(":memory:")), [1])) if got != want]
elif part == "write":
    # режим журнала меняется и под запретом записи: его держит только открытие на чтение. Ответ не судится: пока базу держит
    # ещё одно соединение, смена не проходит при любом открытии: открытая на запись получает «database is locked», открытая
    # только на чтение — «disk I/O error». Судят случай «opened» и файл базы
    now = direct().execute("PRAGMA journal_mode").fetchone()[0]
    outcome(mezo_read.connect(db, __file__), f"PRAGMA journal_mode={'DELETE' if now == 'wal' else 'WAL'}", ())
    result = []
    for name, sql in (("UPDATE", "UPDATE messages SET body_md = 'испорчено'"), ("CREATE", "CREATE TABLE чужая (a)"),
                      ("DELETE", "DELETE FROM probe_values")):
        a, b = outcome(mezo_read.connect(db, __file__), sql, ()), outcome(direct(), sql, ())
        if a["failure"] is None or a["failure"] != b["failure"]:
            result.append(f"{name}: служба {a['failure']} · sqlite3 {b['failure']}")
elif part == "copy":
    result = []
    for name, first in (("сразу", "SELECT 1"), ("после попытки снять запрет", "PRAGMA query_only=OFF")):
        con, target = mezo_read.connect(db, __file__), f"{db}.{len(result)}.{len(name)}.copy"
        con.execute("SELECT 1").fetchall()
        con.execute(first).fetchall()
        said = outcome(con, f"VACUUM INTO '{target}'", ())["failure"]
        if not said or "attempt to write a readonly database" not in str(said):
            result.append(f"{name}: {said or 'отказа нет'}")
        # пустой файл с этим именем SQLite создаёт до отказа — у прежнего mode=ro с query_only было так же
        if os.path.exists(target) and os.path.getsize(target):
            result.append(f"{name}: копия базы записана, {os.path.getsize(target)} байт")
    # программы, открывавшие базу сами, шлют query_only=ON — через службу он обязан проходить; снятие живёт один вопрос
    con = mezo_read.connect(db, __file__)
    for sql in ("PRAGMA query_only=ON", "PRAGMA query_only=0"):
        if said := outcome(con, sql, ())["failure"]:
            result.append(f"{sql}: {said}")
    if (held := con.execute("PRAGMA query_only").fetchall()) != [(1,)]:
        result.append(f"после снятия запрет не вернулся: {held}")
elif part == "abandoned":
    connection = mezo_read.connect(db, __file__)
    cursor = connection.execute(MANY.replace("FROM c", "FROM c, messages"))
    next(cursor)
    del cursor                                       # недочитан и брошен
    connection.execute("SELECT 1").fetchall()        # с этим вопросом служба узнаёт, что он не нужен
    writer = sqlite3.connect(db, timeout=0.5, isolation_level=None)
    result = []
    try:
        writer.execute("INSERT INTO probe_values (v) VALUES ('после брошенного ответа')")
        if writer.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
            result.append("журнал WAL не свернуть: служба держит снимок базы под брошенным ответом")
    except sqlite3.Error as e:
        result.append(f"запись другого соединения: {type(e).__name__}: {e}")
elif part == "fresh":
    connection = mezo_read.connect(db, __file__)
    count = "SELECT count(*) FROM probe_values"
    before = connection.execute(count).fetchone()[0]
    writer = sqlite3.connect(db, timeout=0.5, isolation_level=None)
    writer.execute("INSERT INTO probe_values (v) VALUES ('чужая запись')")
    after = connection.execute(count).fetchone()[0]
    result = [] if after == before + 1 else [f"было {before}, после чужой записи {after}"]
elif part in ("processes", "crash"):
    first, second = mezo_read.connect(db, __file__), mezo_read.connect(db, __file__)
    first.execute("SELECT 1").fetchall()
    first.close()
    third = mezo_read.connect(db, __file__)
    result = sorted({c._service.process.pid for c in (first, second, third)})
    if part == "crash":
        print(json.dumps(result), flush=True)
        os._exit(3)
elif part == "names":
    connection = mezo_read.connect(db, __file__)
    connection.row_factory = sqlite3.Row
    row = connection.execute("SELECT 7 AS id, 'СТЕНД' AS writer_role").fetchone()
    checks = {"по имени": row["writer_role"] == "СТЕНД", "по имени без учёта регистра": row["ID"] == 7, "по номеру": row[0] == 7,
              "перечень имён": row.keys() == ["id", "writer_role"], "словарь": dict(row) == {"id": 7, "writer_role": "СТЕНД"},
              "распаковка": tuple(row) == (7, "СТЕНД")}
    try:
        row["нет"]
        checks["нет такого имени"] = False
    except IndexError:
        pass
    result = [name for name, ok in checks.items() if not ok]
elif part == "marks":
    connection = mezo_read.connect(db, __file__, quiet=True)
    for fingerprint in ("а1", "б2"):
        connection.mark("hint", role="СТЕНД", key="порядок", hash=fingerprint)
    for role in ("СТЕНД", "СТЕНД", None, None):
        connection.mark("lease-wait", lease=7, role=role, tool="probe.py")
    result = []
    hints = connection.execute("SELECT role, hint_key, content_hash, abs(julianday('now') - julianday(shown_at)) < 0.01, "
                               "length(shown_at), substr(shown_at, 11, 1) FROM hint_seen WHERE hint_key = 'порядок'").fetchall()
    if hints != [("СТЕНД", "порядок", "б2", 1, 19, "T")]:
        result.append(f"подсказка: {hints}")
    waits = connection.execute("SELECT lease_id, role, tool FROM tool_lease_waits WHERE lease_id = 7 ORDER BY id").fetchall()
    if waits != [(7, "СТЕНД", "probe.py"), (7, None, "probe.py")]:
        result.append(f"ожидание: {waits}")
    try:
        connection.mark("DELETE FROM messages")
        result.append("чужая отметка принята")
    except mezo_read.NoService as e:
        if "не знает" not in e.text:
            result.append(f"чужая отметка: {e.text}")
elif part in ("swallow", "quiet", "killed"):
    quiet = part == "quiet"
    try:
        connection = mezo_read.connect(db, __file__, quiet=quiet)
        if part == "killed":
            connection._service.process.kill()
            connection._service.process.wait()
        rows = connection.execute("SELECT id FROM messages").fetchall()
        print("ДОШЛИ СТРОКИ", len(rows))
    except sqlite3.Error:
        print("ПРИНЯТО ЗА ПУСТОЙ ОТВЕТ")
        sys.exit(0)
    except mezo_read.NoService as e:
        if quiet:
            print("ПОЙМАНО", bool(e.text))
        raise
    sys.exit(0)
print(json.dumps(result, ensure_ascii=False))
'''


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def new_base(db: Path) -> None:
    """Пустая база стенда: из последней схемы пакета, а в контуре — по схеме его базы."""
    if not SCHEMAS:
        mezo_stand.empty_db(mezo_paths.live_db(), db)
        return
    con = sqlite3.connect(db)
    con.executescript(SCHEMAS[-1].read_text(encoding="utf-8"))
    con.close()


def seed(db: Path) -> None:
    """Свои строки стенда: записки кириллицей, все виды значений и таблица поиска по словам."""
    con = sqlite3.connect(db)
    con.executemany("INSERT INTO messages (writer_role, body_md) VALUES (?, ?)",
                    [("СТЕНД", f"ЗАПИСКА {i}: «кавычки», перевод\nстроки и знак 🙂") for i in range(3)])
    con.execute("CREATE TABLE probe_values (id INTEGER PRIMARY KEY, v)")
    con.executemany("INSERT INTO probe_values (v) VALUES (?)",
                    [(None,), (0,), (1.0,), (-1.5,), ("",), ("1",), (b"",), (b"\x00\x01\xff",), ("ё" * 3000,), (1 << 62,)])
    con.execute("CREATE VIRTUAL TABLE probe_fts USING fts5(t, tokenize='unicode61 remove_diacritics 2')")
    con.executemany("INSERT INTO probe_fts (t) VALUES (?)",
                    [("Карточка о чтении базы",), ("записка без нужного слова",), ("ещё одна КАРТОЧКА, она длиннее прочих",)])
    seed_memory(con)
    seed_feed(con)
    seed_rules(con)
    con.commit()
    con.close()


def seed_memory(con: sqlite3.Connection) -> None:
    """Память роли СТЕНД: раздел, его версии, архивы и записи — чтобы каждому именованному запросу было что отдать."""
    if "layer" not in {row[1] for row in con.execute("PRAGMA table_info(phoenix_records)")}:       # шаги схемы, которых в ней может не быть
        con.execute("ALTER TABLE phoenix_records ADD COLUMN layer TEXT NOT NULL DEFAULT 'hot'")
    con.execute("CREATE TABLE IF NOT EXISTS phoenix_read_marks (id INTEGER PRIMARY KEY, role TEXT, at TEXT, read_mark INTEGER, how TEXT, "
                "chat_id TEXT, actor TEXT)")
    place, hour, body = ("СТЕНД", "state"), "2026-12-01 10:00:00", "## Ёлка\nвешаю гирлянду на ёлку\n"
    con.execute("INSERT INTO phoenix (role, section, body, saved_at) VALUES (?, ?, ?, ?)", (*place, body, hour))
    for table, extra in (("phoenix_history", {}), ("phoenix_history_archive", {"moved_by": "СТЕНД", "rule": "проба"})):
        for i in (1, 2):
            version = {"id": i if extra else i + 10, "role": place[0], "section": place[1], "body": body * i, "body_chars": len(body) * i,
                       "saved_at": hour, "actor": "СТЕНД", "reason": "save", **extra}
            con.execute(f"INSERT INTO {table} ({', '.join(version)}) VALUES ({', '.join('?' * len(version))})", tuple(version.values()))
    con.executemany("INSERT INTO phoenix_archive (role, section, topic, body, body_chars, moved_at, moved_by) VALUES (?, ?, ?, ?, 6, ?, 'СТЕНД')",
                    [(*place, "Прошлое", "мишура", hour), (*place, "Давнее", "хлопок", hour), (*place, "⟨без адреса⟩ шишки", "шишки\n", hour)])
    con.executemany("INSERT INTO phoenix_records (role, section, subject, body, body_chars, ord, origin_chars, created_by) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 'СТЕНД')",
                    [(*place, subject, text, len(text), i, len(body)) for i, (subject, text) in enumerate(
                        [("разное", "## Ёлка\n"), ("урок", "снимать гирлянду"), ("разное", "вешаю гирлянду на ёлку\n"), ("разное", "не про то")])])
    con.executemany("INSERT INTO phoenix_read_marks (role, at, read_mark, how) VALUES ('СТЕНД', ?, ?, 'save')", [(hour, 3), (hour, 5)])
    # экзамену памяти: живое право роли и отметка о прошлом экзамене
    con.execute("INSERT INTO role_rights (id, role, right_key, scope, note, kind, authorized_by, granted_at, source_ref) "
                "VALUES (901, 'СТЕНД', 'tinsel', 'вешать мишуру', 'кроме верхней ветки', 'standing', 'владелец', ?, 'проба')", (hour,))
    con.execute("INSERT INTO audit_log (id, actor_role, action, target, diff_md) VALUES (901, 'СТЕНД', 'memory_exam', 'phoenix.СТЕНД', '{}')")


def seed_feed(con: sqlite3.Connection) -> None:
    """Лента и карточки: записки живые, в архиве и в давней истории, адресаты, выдача, отметки, карточка в каждом состоянии,
    объявления о взятии и пулы. Ответы на этих строках записаны поимённо в bite-feed-named.py."""
    me, other = "СТЕНД", "ДРУГАЯ"
    con.execute("CREATE TABLE IF NOT EXISTS chat_seen (role TEXT, chat_id TEXT, first_at TEXT, cursor_before INTEGER, "
                "cursor_after INTEGER, mark_id INTEGER, source TEXT)")          # шаг схемы, которого в ней может не быть
    con.executemany("INSERT INTO messages (id, writer_role, timestamp, body_md, tags, priority, broadcast) VALUES (?, ?, ?, ?, ?, ?, ?)", [
        (101, me, "2026-01-01 10:00:00", "первая", '["DWERR"]', "normal", 0),
        (102, other, "2026-01-02 10:00:00", "@СТЕНД, посмотри", "[]", "high", 0),
        (103, other, "2026-01-02 11:00:00", "без имени в тексте", "[]", "critical", 0),
        (104, other, "2026-01-03 10:00:00", "объявление " + "ё" * 300, "[]", "normal", 1)])
    con.execute("INSERT INTO messages (id, writer_role, body_md) VALUES (105, 'ТРЕТЬЯ', 'написана сейчас')")
    con.execute("UPDATE messages SET tags = '[\"CTA\"]' WHERE id IN (104, 105)")          # просят подтвердить; второе роль подтвердила
    con.execute("INSERT INTO broadcast_acks (message_id, role, acked_at) VALUES (105, ?, '2026-01-03 12:00:00')", (me,))
    con.execute("INSERT INTO messages_archive (id, writer_role, timestamp, body_md, tags, resolved, moved_by, rule) "
                "VALUES (51, ?, '2025-12-01 10:00:00', 'унесена в архив', '[\"DWERR\"]', 1, ?, 'проба')", (me, me))
    con.execute("INSERT INTO messages_history (id, writer_role, timestamp, body_md) VALUES (11, ?, '2025-07-01 10:00:00', 'давняя')", (me,))
    con.executemany("INSERT INTO message_addressee (message_id, role, kind) VALUES (?, ?, ?)",
                    [(103, me, "to"), (103, "third", "cc"), (104, me, "cc")])
    con.executemany("INSERT INTO read_cursors (reader_role, last_read_id, updated_at) VALUES (?, ?, '2026-01-02 12:00:00')", [(me, 101), (other, 104)])
    con.executemany("INSERT INTO read_batches (token, role, last_id, shown_max) VALUES (?, ?, ?, ?)", [("ключ", me, 104, 103), ("старый", me, 102, None)])
    con.execute("INSERT INTO chat_seen (role, chat_id, first_at, source) VALUES (?, 'чат', '2026-01-02 12:00:00', 'проба')", (me,))
    con.executemany("INSERT INTO tracks (track_id, title, status, skills, owner_decision, updated_at) VALUES (?, ?, ?, ?, ?, '2026-01-01 10:00:00')",
                    [("ПУЛ-Б", "идущий", "active", "разбор", None), ("ПУЛ-А", "отложенный", "paused", None, "позже")])
    states = ("open", "in_progress", "blocked", "awaiting_word", "in_review", "done", "failed", "dropped", "frozen", "rejected", "closed")
    con.executemany("INSERT INTO backlog (id, role, title, body_md, status, tags, parent_track, reviewer, created_at, updated_at) "
                    "VALUES (?, ?, ?, 'текст', ?, ?, ?, ?, '2026-01-01 10:00:00', '2026-01-02 10:00:00')",
                    [(i, other if state == "blocked" else me, f"карточка {state}", state, '["заявка #1"]' if i == 1 else "[]",
                      "ПУЛ-Б" if i < 3 else None, other if state == "in_review" else None) for i, state in enumerate(states, 1)])
    con.executemany("INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, to_status, body_md) VALUES (?, ?, ?, ?, ?, ?)", [
        (4, "2026-01-02 09:00:00", me, "status", "awaiting_word", ""),
        (1, "2026-01-02 09:00:00", me, "claim", None, "до 2026-01-02 10:00:00 UTC · чиню"),
        (1, "2026-01-02 11:00:00", me, "comment", None, "готово наполовину"),
        (2, "2026-01-02 09:00:00", other, "claim", None, "до 2026-01-02 10:00:00 UTC · смотрю"),
        (2, "2026-01-02 09:30:00", other, "claim_release", None, "")])
    con.execute("INSERT INTO backlog_events (backlog_id, actor_role, event_type, body_md) VALUES (3, ?, 'claim', 'до вечера')", (other,))
    # Порядок виден там, где строк больше одной: вопрос давнее прежнего и вопрос той же давности, два взятия одной секунды,
    # второй идущий пул. Последняя записка лежит в архиве, и такого автора в живой ленте нет
    con.executemany("INSERT INTO backlog (id, role, title, body_md, status, tags, created_at, updated_at) VALUES "
                    "(?, ?, 'карточка awaiting_word', 'текст', 'awaiting_word', ?, '2026-01-01 10:00:00', '2026-01-02 10:00:00')",
                    [(12, me, "[]"), (13, me, '["заявка #1"]')])
    con.executemany("INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, to_status, body_md) VALUES (?, ?, ?, 'status', 'awaiting_word', '')",
                    [(12, "2026-01-01 09:00:00", me), (13, "2026-01-02 09:00:00", me)])
    con.execute("INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, body_md) VALUES "
                "(13, datetime('now', '-2 hours'), ?, 'claim', 'до вечера'), (12, datetime('now', '-2 hours'), ?, 'claim', 'до вечера')", (me, me))
    con.execute("INSERT INTO tracks (track_id, title, status, updated_at) VALUES ('ПУЛ-0', 'второй идущий', 'active', '2026-01-01 10:00:00')")
    con.execute("INSERT INTO messages_archive (id, writer_role, timestamp, body_md, moved_by, rule) "
                "VALUES (200, 'УНЕСЕНА', datetime('now'), 'унесена сегодня', ?, 'проба')", (me,))
    # час — нынешний (умолчание столбца): запрос спрашивает отказы за последние сутки
    con.execute("INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (?, 'write_refused', 'note:write-message.py', 'secret')", (me,))


def seed_rules(con: sqlite3.Connection) -> None:
    """Свод с правилом в каждом состоянии, роли, их права и умения, запись о себе, журнал правок и таблицы базы правил пакета.
    Ответы на этих строках записаны поимённо в bite-rules-named.py."""
    me, other = "СТЕНД", "ДРУГАЯ"
    d1, d2, d3 = "2026-01-01 10:00:00", "2026-01-02 10:00:00", "2026-01-03 10:00:00"
    con.executemany("INSERT INTO rules (id, rule_key, body, locked_by, version, updated_at, basis, expiry_kind, expiry_cond, status, revoked_at, "
                    "revoked_by, revoked_reason, superseded_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        (1, "проба", "действующее", "owner", 3, d2, "слово владельца", "until", "до переезда", "active", None, None, None, None),
        (2, "снятое", "⛔ ОТОЗВАНО: прежний порядок", "coord", 2, d3, None, None, None, "revoked", d3, me, "порядок сменился", None),
        (3, "заменённое", "прежняя редакция", "coord", 1, d1, None, None, None, "superseded", None, None, None, 1)])
    con.executemany("INSERT INTO roles (role, lifecycle, lifecycle_at, lifecycle_reason, zone) VALUES (?, ?, ?, ?, ?)",
                    [(me, "alive", d1, "Координатор стенда", "проверки"), (other, "closed", d2, None, None)])
    con.executemany("INSERT INTO role_skill (id, role, skill, evidence, measured_at, until_cond, written_by, expired_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [
        (1, me, "читать базу", "записка", d1, "до смены службы", me, None), (2, me, "строить стенд", "карточка", d2, None, other, None),
        (3, me, "мерить время", "замер", d2, None, me, d3), (4, other, "молчать", "замер", d3, None, other, None)])
    con.executemany("INSERT INTO role_rights (id, role, right_key, scope, kind, authorized_by, granted_at, source_ref, note, spent_at, revoked_at) "
                    "VALUES (?, ?, ?, ?, ?, 'owner', ?, 'чат', ?, ?, ?)", [
        (1, "ALL", "общее", "всем", "standing", d1, None, None, None), (2, me, "своё", "стенд", "once", d2, "до вечера", None, None),
        (3, me, "отозванное", None, "standing", d1, None, None, d3), (4, me, "потраченное", None, "once", d1, None, d3, None),
        (5, other, "чужое", None, "standing", d1, None, None, None), (6, me, "отзыв пуст", None, "standing", d1, None, None, ""),
        (7, me, "трата пуста", None, "once", d1, None, "", None)])
    con.execute("INSERT INTO meta (key, value) VALUES ('проба', 'значение')")
    con.execute("INSERT INTO audit_log (id, actor_role, action, target) VALUES (41, ?, 'проба', 'посев')", (me,))
    con.execute("CREATE TABLE pack_rules (rule_set TEXT, rule_key TEXT, body TEXT, locked_by TEXT, text_sha TEXT, pack_updated_at TEXT, "
                "pack_commit TEXT, removed_at TEXT)")
    con.execute("CREATE TABLE pack_rules_history (rule_set TEXT, rule_key TEXT, text_sha TEXT, body TEXT, locked_by TEXT, first_commit TEXT, "
                "first_seen_at TEXT, replaced_at TEXT)")
    con.executemany("INSERT INTO pack_rules VALUES ('universal', ?, ?, 'coord', ?, ?, 'abc1234', ?)",
                    [("проба", "текст пакета", "отпечаток", d2, None), ("прежнее", "убрано", "иной", d1, d3)])
    con.execute("INSERT INTO pack_rules_history VALUES ('universal', 'проба', 'отпечаток', 'текст пакета', 'coord', 'abc1234', ?, NULL)", (d2,))


def named_queries() -> list[tuple[str, str, dict]]:
    """Именованные запросы службы: имя, текст SQL и значения для пробы. Исходников службы рядом нет (установленный контур) — пусто."""
    service = mezo_wall.tree_service_dir(Path(__file__).resolve().parent)
    if service is None:
        return []
    parts = [*sorted((service / "GordiWall").glob("ReadQueries*.cs")), service / "GordiWall/RuleStatus.cs"]      # там условие «правило действует»
    source = "\n".join(part.read_text(encoding="utf-8") for part in parts)
    pieces = dict(re.findall(r'const string (\w+) =\s*"(.*)";', source))
    queries = []
    for name, long, short in re.findall(r'\["([^"]+)"\] = \$?(?:"""(.*?)"""|"([^"\n]*)")', source, re.S):
        sql = re.sub(r"\{(?:RuleStatus\.)?(\w+)\}", lambda m: pieces[m[1]], long or short)
        queries.append((name, sql, {key: SAMPLES[key] for key in dict.fromkeys(re.findall(r":([a-z_]+)", sql))}))
    unread = set(re.findall(r'^ +\["([^"]+)"\] = ', source, re.M)) - {name for name, _sql, _values in queries}
    if unread:
        print(f"🔴 текст запроса не стоит строкой у имени, сличить его не с чем: {', '.join(sorted(unread))}")
        raise SystemExit(mezo_stand.finish(1))      # исход объявлен: иначе стенд остаётся с меткой «падение или прерывание»
    return queries


def layout(folder: Path, client_text: str | None = None, exe: Path | None = None) -> Path:
    """Каталог программы-пробы: копия клиента с соседями, адрес службы и сама проба. Вернуть путь пробы."""
    copied = mezo_stand.copy_tool(CLIENT, folder)
    if client_text is not None:
        copied.write_text(client_text, encoding="utf-8", newline="\n")
    if exe is not None:
        mezo_stand.point_client_to(folder, exe)
    probe = folder / "probe.py"
    probe.write_text(PROBE, encoding="utf-8", newline="\n")
    return probe


def ask(probe: Path, db: Path, part: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    return subprocess.run([sys.executable, "-X", "utf8", str(probe), str(db), part], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=180, env=env)


def gone(pid: int, seconds: float = 10) -> bool:
    """Кончился ли процесс; ждём недолго: служба выходит сама, как только закрылся её ввод."""
    until = time.monotonic() + seconds
    while mezo_stand._pid_alive(pid):
        if time.monotonic() > until:
            return False
        time.sleep(0.1)
    return True


def judge(root: Path, db: Path, client_text: str | None = None, exe: Path | None = None, only=None, show=True) -> list[str]:
    """Прогнать случаи против клиента и службы; вернуть номера не прошедших."""
    failed: list[str] = []
    probe = layout(root / "program", client_text, exe)

    def case(number: str, name: str, ok: bool, detail: str = "") -> None:
        if not ok:
            failed.append(number)
        if show or not ok:
            print(f"{'✅' if ok else '🔴'} {number} {name}" + (f"\n     {detail[:900]}" if detail and not ok else ""))

    def wanted(number: str) -> bool:
        return only is None or number in only

    def listed(number: str, name: str, part: str) -> None:
        """Случай, у которого проба печатает перечень расхождений: пусто — прошёл."""
        done = ask(probe, db, part)
        try:
            bad = json.loads(done.stdout)
        except ValueError:
            bad = [f"проба не ответила: код {done.returncode}, {(done.stderr or done.stdout).strip()[-700:]}"]
        case(number, name, not bad, " ‖ ".join(map(str, bad)))

    if wanted("①"):
        listed("①", "ответы равны ответам sqlite3: значения, их виды, описание столбцов", "answers")
    if wanted("②"):
        listed("②", "отказы базы — того же класса и теми же словами, строки до отказа доходят", "failures")
    if wanted("③"):
        before = digest(db)
        listed("③", "база открыта только на чтение: так её видит сам SQLite", "opened")
        listed("③", "запись отвергнута теми же словами, что при открытии только на чтение", "write")
        case("③", "файл базы после попыток записи не изменился", digest(db) == before)
        listed("③", "копию базы запросом не снять, и запрет вопросом не снимается", "copy")
    if wanted("④"):
        listed("④", "брошенный недочитанный ответ не держит базу", "abandoned")
    if wanted("⑤"):
        listed("⑤", "чужая запись видна следующему запросу", "fresh")
    if wanted("⑥"):
        for part, name, code in (("processes", "кончилась", 0), ("crash", "упала", 3)):
            done = ask(probe, db, part)
            pids = json.loads(done.stdout) if done.stdout.strip() else []
            case("⑥", f"три соединения — один процесс службы; программа {name} — процесса нет",
                 done.returncode == code and len(pids) == 1 and gone(pids[0]),
                 f"код {done.returncode}, процессы {pids}, {done.stderr.strip()[-400:]}")

    def refused(number: str, name: str, where: Path, part: str, words: str, silent=False) -> None:
        done = ask(where, db, part)
        said = done.stderr.strip()
        ok = done.returncode == NO_SERVICE and "ПРИНЯТО ЗА ПУСТОЙ ОТВЕТ" not in done.stdout and "ДОШЛИ" not in done.stdout
        ok = ok and (said == "" and "ПОЙМАНО True" in done.stdout if silent else words in said)
        case(number, name, ok, f"код {done.returncode} · вывод: {done.stdout.strip()[:200]} · ошибки: {said[-500:]}")

    text = client_text if client_text is not None else CLIENT.read_text(encoding="utf-8")
    if wanted("⑦") or wanted("⑧"):
        lost = layout(root / "no-service", client_text, exe)
        (lost.parent / "wall-origin.txt").write_text(f"{(root / 'нет' / 'gordi-wall').as_posix()}\n{lost.parent.as_posix()}\n",
                                                     encoding="utf-8", newline="\n")
        if wanted("⑦"):
            refused("⑦", "службы нет: код 69 с причиной, за пустой ответ не принимается", lost, "swallow", "служба не найдена")
        if wanted("⑧"):
            refused("⑧", "службы нет, quiet=True: в поток ошибок ни знака", lost, "quiet", "", silent=True)
    for number, name, part, old, new, words in (
            ("⑨", "служба не знает режима чтения: код 69 со словами про обновление", "swallow", '[str(exe), "read"]', '[str(exe), "read-earlier"]', "старше этой программы"),
            ("⑩", "программа новее службы: код 69", "swallow", "\nPROTOCOL = 1 ", "\nPROTOCOL = 99 ", "служба старше этой программы"),
            ("⑯", "служба не знает именованных запросов: код 69 со словами про обновление", "named-swallow",
             '{"op": "named", ', '{"op": "named-earlier", ', "старше этой программы")):
        if not wanted(number):
            continue
        if text.count(old) != 1:
            case(number, name, False, f"место замены в клиенте найдено {text.count(old)} раз: случай не поставлен")
            continue
        refused(number, name, layout(root / f"client-{ord(number)}", text.replace(old, new), exe), part, words)
    if wanted("⑩"):
        done = ask(layout(root / "client-older", text.replace("\nPROTOCOL = 1 ", "\nPROTOCOL = 0 "), exe), db, "names")
        case("⑩", "служба новее программы: чтение работает", done.returncode == 0 and done.stdout.strip() == "[]",
             f"код {done.returncode} · {(done.stderr or done.stdout).strip()[-500:]}")
    if wanted("⑪"):
        refused("⑪", "служба умерла посреди чтения: код 69, а не пустой ответ", probe, "killed", "замолчала")
    if wanted("⑫"):
        listed("⑫", "строка с доступом по имени и номеру", "names")
    if wanted("⑬"):
        listed("⑬", "отметки о чтении: подсказка и ожидание записаны по одному разу, чужая отметка — отказ", "marks")
    if wanted("⑭"):
        queries = named_queries()
        if queries or SCHEMAS:
            (probe.parent / "queries.json").write_text(json.dumps(queries), encoding="utf-8", newline="\n")
            listed("⑭", f"именованные запросы ({len(queries)}): ответ равен ответу на тот же текст SQL, пустых нет", "named")
        else:
            print("⚪ ⑭ НЕ ПРОВЕРЕНО: исходников службы рядом нет, текстов именованных запросов взять негде")
    if wanted("⑮"):
        listed("⑮", "именованный запрос: нехватка, лишнее значение и неизвестное имя — отказ, а не пустой ответ", "named-refusals")
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · где · образец · замена · какой случай обязан не пройти ══
CLIENT_BREAKS = (
    ("отказ службы стал ошибкой базы", "class NoService(SystemExit):", "class NoService(sqlite3.OperationalError):", "⑦"),
    ("молчание службы стало пустым ответом", "        said = self.stop()\n        raise _refuse(silence", "        said = self.stop()\n        if question.get(\"op\") == \"query\":\n            return {}\n        raise _refuse(silence", "⑪"),
    ("классы ошибок базы забыты", "_ERROR_CLASSES.get(code & 0xFF, sqlite3.DatabaseError)", "sqlite3.DatabaseError", "②"),
    ("брошенный ответ службе не назван", "self.connection._service.dropped.append(self._more)", "pass", "④"),
    ("неизвестное имя отвергнуто без слов про обновление", "if any(words in error[\"internal\"] for words in _UNKNOWN):", "if False:", "⑮"),
    ("прежняя служба отвергнута без слов про обновление", '("службе неизвестен", "служба не знает")', '("служба не знает",)', "⑯"),
    ("quiet не слушают", "    if lead:\n        sys.stderr.write", "    if True:\n        sys.stderr.write", "⑧"),
)
SERVICE_BREAKS = (
    ("ответ кончается на первой порции", "ReadSession.cs", "                    more = true;\n", "                    more = rows < 0;\n", "①"),
    ("дробное отдаётся целым", "SqliteStatement.cs", "ReadNative.sqlite3_column_double(_stmt, column)", "SqliteNative.sqlite3_column_int64(_stmt, column)", "①"),
    ("ожидание пишется при каждом отказе", "ReadSession.cs", " AND role IS :role)", " AND role IS :role AND 0)", "⑬"),
    ("именованный запрос отдаёт не весь ответ", "ReadSession.cs", 'Query(w, q, sql, q.GetProperty("values"), name)', 'Query(w, q, $"SELECT * FROM ({sql}) LIMIT 1", q.GetProperty("values"), name)', "⑭"),
    ("нехватка значения стала пустым значением", "ReadSession.cs", 'throw new ReadUsageException($"You did not supply a value for binding parameter {name}.");', "continue;", "⑮"),
    ("лишнее значение пропущено молча", "ReadSession.cs", "if (named is not null) RefuseExtra(statement, given, named);", "", "⑮"),
    ("неизвестное имя — пустой ответ", "ReadSession.cs", 'throw new InvalidOperationException($"запроса «{name}» служба не знает");', 'sql = "SELECT 1 AS a WHERE 0 AND :role = :section";', "⑮"),
    ("служба не понимает прежних программ", "ReadSession.cs", "asked <= ProtocolVersion", "asked == ProtocolVersion", "⑩"),
    ("копию базы можно снять запросом", "ReadSession.cs", "            db.Exec(NoWrites);\n", "", "③"),
    ("запрет записи ставится только до первого ответа", "ReadSession.cs", "            db.Exec(NoWrites);",
     "            if (_lastNumber == conn) db.Exec(NoWrites);", "③"),
    ("база открыта и на запись", "Sqlite.cs", "Open(path, OpenReadOnlyFlag, busyMs)", "Open(path, OpenReadWrite | (OpenReadOnlyFlag & 0), busyMs)", "③"),
)


def breaks(root: Path, db: Path) -> int:
    text = CLIENT.read_text(encoding="utf-8")
    survived = []

    def verdict(name: str, expected: str, failed: list[str] | None, why: str = "") -> None:
        caught = failed is not None and expected in failed
        if not caught:
            survived.append(name)
        print(f"{'✅ поймана' if caught else '🔴 НЕ ПОЙМАНА'}: {name} — ждали отказ случая {expected}"
              + (f"; {why}" if why else f"; не прошли: {', '.join(failed) if failed else 'нет таких'}"))

    for number, (name, old, new, expected) in enumerate(CLIENT_BREAKS, 1):
        print(f"═══ в копии клиента: {name} ═══")
        if text.count(old) != 1:
            verdict(name, expected, None, f"образец найден {text.count(old)} раз — поломка не поставлена")
            continue
        verdict(name, expected, judge(fresh(root / f"c{number}"), db, text.replace(old, new), only={expected}, show=False))
    for number, (name, file, old, new, expected) in enumerate(SERVICE_BREAKS, 1):
        print(f"═══ в копии службы: {name} ═══")
        place = fresh(root / f"s{number}")
        copy = place / "copy.db"
        shutil.copyfile(db, copy)
        try:
            exe = mezo_stand.build_broken_service(CLIENT, [(file, old, new)], place)
        except mezo_stand.BrokenServiceRefused as e:
            verdict(name, expected, None, f"поломка не построена: {e}")
            continue
        verdict(name, expected, judge(place, copy, exe=exe, only={expected}, show=False))
    total = len(CLIENT_BREAKS) + len(SERVICE_BREAKS)
    print("-" * 76)
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {total - len(survived)} из {total}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else ""))
    return 1 if survived else 0


def fresh(path: Path) -> Path:
    path.mkdir(parents=True)
    return path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки (собирает службу)")
    args = parser.parse_args()
    print(f"⚖️ испытуется: {'скрипты пакета, база из ' + SCHEMAS[-1].name if SCHEMAS else mezo_target.label()}")
    root = mezo_stand.new("read-session-")
    db = root / "stand.db"
    new_base(db)
    seed(db)
    failed = judge(fresh(root / "main"), db)
    print("-" * 76)
    if failed:
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(failed))}")
        return 1
    print("✅ ПРИНЯТО: чтение через службу неотличимо от sqlite3, отказ службы — не пустой ответ")
    return breaks(root / "breaks", db) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
