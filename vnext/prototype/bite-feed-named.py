#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: запросы к ленте и карточкам лежат в службе, а программы зовут их по именам.

ПОВОД (карточка 806, пункт ①). Текст запроса в программе — это знание о таблице: переименованный столбец ломал каждую из них.
Теперь таблицы знает служба (ReadQueries.Feed.cs, ReadQueries.Cards.cs), а программа — имя запроса, его значения и столбцы.
Имя — обещание: служба у контура обновляется раньше программ, и прежние программы зовут те же имена.

ЧТО СУДИТСЯ — на стенде, живой базы приёмка не касается:
  ① ни одна программа пакета, в том числе примеры к plugins, не носит текста SQL к таблицам ленты и карточек, кроме
    названных в LEFT с причиной; место, которого уже нет, и новое место в названной функции — тоже провал. Проверки, замеры,
    выгрузки, приёмки и переносы не судятся: разовый вопрос к базе — их работа (NOT_JUDGED)
  ② каждый запрос службы к ленте и карточкам отдаёт обещанное: столбцы, их порядок, строки и порядок строк записаны в
    ANSWERS; запрос без записанного ответа и ответ без запроса — провал. Порядок строк не сличается у имён из UNORDERED
  ③ база, где поздние шаги схемы не сведены: столбца нет — вместо него 0 или пусто, таблицы нет — feed-parts её не называет
  ④ «открытые карточки» во всём пакете — одни и те же состояния: каждый перечень в исходниках службы и программ сличён с
    ответом запроса card-list
  ⑤ порядок строк назван (ORDER BY) у каждого именованного запроса службы, о чём бы он ни был, кроме перечней UNORDERED и
    SINGLE; лишнее имя в перечне — тоже провал
  ⑥ таблицы заведены в базе в обратном порядке — ответы те же
Что каждое имя кто-нибудь зовёт и каждый вызов служба исполняет, судит bite-memory-read.py, случай ⑫.

ЗОВУТ ТАК:
    python bite-feed-named.py             случаи
    python bite-feed-named.py --break     и нарочные поломки: замены в текстах и в копиях службы (они собираются; нет .NET
                                          SDK — эти поломки не проверены, код 2)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402
import mezo_wall     # noqa: E402

sys.path.insert(0, str(mezo_target.scripts_root()))
import mezo_read     # noqa: E402 — клиент из испытуемого каталога

TABLE = (r"(?:messages(?:_archive|_history|_all)?|message_(?:thread|task|addressee)|broadcast_acks|read_cursors|cursor_segments|"
         r"read_batch(?:es|_voids)|chat_seen|backlog(?:_events|_tests)?|tracks|track_verdicts|improve_(?:events|measures|classes))\b")
FEED_SQL = re.compile(rf"\b(?:FROM|JOIN|INTO|UPDATE)\s+{TABLE}|\btable_info\({TABLE}|\bname\s*=\s*'{TABLE}")
# Имя таблицы, подставленное в строку, — тоже место: какая это таблица, по тексту не видно
GLUED_SQL = re.compile(FEED_SQL.pattern + r"|\b(?:FROM|JOIN|INTO|UPDATE)\s+\{\}")
NOT_JUDGED = re.compile(r"(?:bite|guard|check|measure|export|migrate)-(?!errors\.py)|(?:dashboard|init-group|mezo_stand)\.py")

OWN = "ходит в базу своим соединением sqlite3: опытный образец, из рабочих программ его не зовут"
COMMAND = "не запрос, а команда для db-q.py, которую программа печатает человеку"
ANY_TABLE = "правит тексты в разных таблицах своим пишущим соединением, имя таблицы приходит значением"
# Где текст SQL к ленте и карточкам остался: программа → (функция → сколько в ней мест; None — вся программа), почему
LEFT = {
    "messages-fold.py": (None, "переносит записки в архив своим пишущим соединением"),
    "mezo_refs.py": ({"existing_ids": 1, "resolve": 1}, "зовёт messages-fold.py на своём пишущем соединении"),
    "read_mark.py": ({"_seen": 1, "_cursor": 1, "window": 2, "first_touch": 5, "_window_lines": 1},
                     "first_touch — образец для приёмок, пишет соединением sqlite3; _window_lines печатает команду для db-q.py"),
    "clean-words.py": ({"planned_rows": 1, "read_text": 1, "what_returns": 1, "write_text": 1}, ANY_TABLE),
    "plain_words.py": ({"scan": 1}, "обходит таблицы для clean-words.py на его соединении, имя таблицы приходит значением"),
    "fix-relative-invocations.py": ({"main": 2}, "таблицы здесь — память и правила, не лента; имя подставлено в строку"),
    "mezo_paths.py": ({"is_zero_day": 1}, "принимает и соединение sqlite3: его зовут проверки и приёмки"),
    "urgency.py": ({"urgency_state": 1}, "рабочие программы не зовут: счёт ведёт служба, модуль держит приёмка показа срочности"),
    "scratch-folders.py": ({"has_messages_table": 1}, "спрашивает чужой файл, база это контура или нет"),
    "read-messages.py": ({"_touch_check_cmd": 1, "main": 1}, COMMAND),
    "write-message.py": ({"card_state": 1}, "состояние одной карточки, в том числе закрытой: в запросах службы такого нет, а служба этого выпуска прежняя"),
    "machine_layer.py": ({"_own_notes_command": 1}, COMMAND),
}

ME, OTHER, LATE = "СТЕНД", "ДРУГАЯ", "ТРЕТЬЯ"        # роли посева bite-read-session.py (seed_feed)
D1, D2, D3 = "2026-01-01 10:00:00", "2026-01-02 10:00:00", "2026-01-03 10:00:00"
READ_AT = "2026-01-02 12:00:00"
AGO = ...                                            # час прогона или возраст: сверяется, что столбец на месте
LONG = "объявление " + "ё" * 300


# Порядка строк эти запросы не обещают: они перечисляют, что в базе есть, и отдают это, как хранит база. Ответ — множество
UNORDERED = ("feed-parts", "memory-parts", "memory-archive-origins")
# Без ORDER BY, но больше одной строки у них не бывает: ответ — счёт либо строка, названная ключом
SINGLE = ("feed-batch", "feed-chat-seen", "feed-last-live", "feed-last-to", "feed-unread", "feed-unread-addressed", "feed-debt", "feed-recent-count",
          "memory-section", "memory-last-version", "memory-section-version", "memory-record", "memory-work-since-save",
          "rule-status", "rule-one", "rule-terms", "rule-pack-text", "meta-value", "meta-audit-next", "right-by-id")
QUERY = re.compile(r'^ +\["([^"]+)"\] = \$?(?:"""(.*?)"""|"([^"\n]*)")', re.M | re.S)


def card(number: int, status: str, role: str = ME, pool: str | None = None, reviewer: str | None = None, body: str | None = None) -> tuple:
    return (number, role, f"карточка {status}", status, "normal", None, AGO, pool, None, reviewer, D2, AGO, body)


CARDS = "id role title status priority done_when age_days parent_track blocked_reason reviewer updated_at still_hours body"
NOTES = "id writer_role timestamp priority tags broadcast head body"
UNREAD = "notes named high critical"
CLAIMS = "backlog_id title status event_type actor_role body_md at actor_last_at"
CLAIM_1 = (1, "карточка open", "open", "claim", ME, "до 2026-01-02 10:00:00 UTC · чиню", "2026-01-02 09:00:00", "2026-01-02 11:00:00")
# Запрос, значения · столбцы · строки
ANSWERS = (
    ("feed-parts", {}, "part", [("addressee",), ("batches",), ("shown_max",), ("acked_at",)]),
    ("feed-marks", {"role": None}, "reader_role last_read_id updated_at", [(OTHER, 104, READ_AT), (ME, 101, READ_AT)]),
    ("feed-marks", {"role": ME}, "reader_role last_read_id updated_at", [(ME, 101, READ_AT)]),
    ("feed-batch", {"token": "ключ", "role": ME}, "shown", [(103,)]),
    ("feed-batch", {"token": "старый", "role": ME}, "shown", [(102,)]),
    ("feed-batch", {"token": "ключ", "role": OTHER}, "shown", []),
    ("feed-chat-seen", {"role": ME, "chat": "чат"}, "first_at", [(READ_AT,)]),
    ("feed-notes", {"after": 101, "upto": 104, "texts": 0}, NOTES, [
        (102, OTHER, D2, "high", "[]", 0, "@СТЕНД, посмотри", None),
        (103, OTHER, "2026-01-02 11:00:00", "critical", "[]", 0, "без имени в тексте", None),
        (104, OTHER, D3, "normal", '["CTA"]', 1, LONG[:200], None)]),
    ("feed-notes", {"after": 103, "upto": None, "texts": 1}, NOTES, [
        (104, OTHER, D3, "normal", '["CTA"]', 1, LONG[:200], LONG), (105, LATE, AGO, "normal", '["CTA"]', 0, "написана сейчас", "написана сейчас")]),
    ("feed-addressees", {"first": 103, "last": 104}, "message_id role kind name",
     [(103, ME, "to", ME), (103, "third", "cc", "THIRD"), (104, ME, "cc", ME)]),
    ("feed-own-all", {"role": ME, "since": "2025-11-01 00:00:00"}, "id timestamp body_md tags",
     [(51, "2025-12-01 10:00:00", "унесена в архив", '["DWERR"]'), (101, D1, "первая", '["DWERR"]')]),
    ("feed-last-own-all", {"role": ME}, "id timestamp", [(101, D1)]),
    ("feed-last-live", {"not_by": None}, "id", [(105,)]),
    ("feed-last-live", {"not_by": LATE}, "id", [(104,)]),
    ("feed-last-to", {"by": OTHER, "to": "THIRD"}, "addressed latest", [(103, 104)]),
    ("feed-last-to", {"by": "НИКТО", "to": ME}, "addressed latest", [(None, None)]),
    ("feed-write-errors", {}, "id writer_role timestamp priority tags resolved source body_md", [
        (51, ME, "2025-12-01 10:00:00", "normal", '["DWERR"]', 1, "archive", "унесена в архив"),
        (101, ME, D1, "normal", '["DWERR"]', 0, "live", "первая")]),
    ("feed-unread", {"role": ME, "after": 0}, UNREAD, [(4, 1, 1, 1)]),
    ("feed-unread", {"role": OTHER, "after": 101}, UNREAD, [(1, 0, 0, 0)]),
    ("feed-unread", {"role": "", "after": 102}, UNREAD, [(3, 0, 0, 1)]),
    ("feed-unread", {"role": ME, "after": 105}, UNREAD, [(0, 0, 0, 0)]),
    ("feed-unread-addressed", {"role": ME, "after": 0}, UNREAD, [(4, 2, 1, 1)]),
    ("feed-unread-addressed", {"role": ME, "after": 105}, UNREAD, [(0, 0, 0, 0)]),
    ("feed-debt", {"role": ME, "after": 0}, "notes whole", [(4, 4)]),
    ("feed-debt", {"role": "ЧЕТВЁРТАЯ", "after": 102}, "notes whole", [(3, 2)]),
    ("feed-debt", {"role": ME, "after": 105}, "notes whole", [(0, 0)]),
    ("feed-debt-pieces", {"role": ME, "after": 0, "piece": 2, "tail": 1}, "first last through", [(102, 103, 3), (104, 104, 4)]),
    ("feed-debt-pieces", {"role": ME, "after": 0, "piece": 2, "tail": 4}, "first last through", []),
    ("feed-calls-waiting", {"role": ME}, "id writer_role timestamp", [(104, OTHER, D3)]),
    ("feed-calls-waiting", {"role": LATE}, "id writer_role timestamp", [(104, OTHER, D3)]),
    ("feed-calls-waiting", {"role": "ЧЕТВЁРТАЯ"}, "id writer_role timestamp", [(104, OTHER, D3), (105, LATE, AGO)]),
    ("feed-size", {"after": 0, "upto": None}, "source notes bytes", [("archive", 2, 57), ("history", 1, 12), ("live", 5, 724)]),
    ("feed-size", {"after": 101, "upto": 102}, "source notes bytes", [("live", 1, 29)]),
    ("feed-recent-count", {"minutes": 60}, "notes", [(1,)]),
    ("feed-authors-all", {}, "writer_role notes last_at", [(OTHER, 3, D3), (ME, 3, D1), (LATE, 1, AGO), ("УНЕСЕНА", 1, AGO)]),
    ("feed-authors-live", {}, "writer_role", [(OTHER,), (ME,), (LATE,)]),
    ("feed-silence", {"roles": json.dumps(["НИКТО", ME])}, "role hours", [("НИКТО", None), (ME, AGO)]),
    ("card-list", {"role": ME, "open": 1, "texts": 1}, CARDS, [
        *(card(i, "awaiting_word", body="текст") for i in (4, 12, 13)), card(2, "in_progress", pool="ПУЛ-Б", body="текст"),
        card(5, "in_review", reviewer=OTHER, body="текст"), card(1, "open", pool="ПУЛ-Б", body="текст")]),
    ("card-list", {"role": None, "open": 0, "texts": 0}, CARDS, [
        *(card(i, "awaiting_word") for i in (4, 12, 13)), card(3, "blocked", OTHER), card(7, "failed"), card(9, "frozen"),
        card(2, "in_progress", pool="ПУЛ-Б"), card(5, "in_review", reviewer=OTHER), card(1, "open", pool="ПУЛ-Б")]),
    ("card-tagged", {"tag": "заявка #1"}, "id status", [(1, "open"), (13, "awaiting_word")]),
    ("card-questions", {}, "id role blocked_reason hours", [(i, ME, None, AGO) for i in (12, 4, 13)]),
    ("card-claims", {"card": 1}, CLAIMS, [CLAIM_1]),
    ("card-claims", {"card": None}, CLAIMS, [
        CLAIM_1, (2, "карточка in_progress", "in_progress", "claim_release", OTHER, "", "2026-01-02 09:30:00", "2026-01-02 09:30:00"),
        (3, "карточка blocked", "blocked", "claim", OTHER, "до вечера", AGO, AGO),
        *((i, "карточка awaiting_word", "awaiting_word", "claim", ME, "до вечера", AGO, AGO) for i in (13, 12))]),
    ("card-claims-day", {}, "backlog_id title actor_role body_md at last_event",
     [(3, "карточка blocked", OTHER, "до вечера", AGO, "claim"),
      *((i, "карточка awaiting_word", ME, "до вечера", AGO, "claim") for i in (12, 13))]),
    ("card-pools", {}, "track_id title skills", [("ПУЛ-Б", "идущий", "разбор"), ("ПУЛ-0", "второй идущий", None)]),
)
# Запросы памяти, чей порядок строк не обещан: их ответ нужен случаю ⑥
MEMORY_ANSWERS = (
    ("memory-parts", {}, "part", [(part,) for part in ("history", "history-archive", "archive", "records", "search", "confirmed", "layer")]),
    ("memory-archive-origins", {"role": ME, "section": "state", "since": "2000", "until": "3000"}, "origin_saved_at", [(D1,), (D2,)]),
)
# База без поздних шагов схемы: чего в ней нет · те же вопросы
EARLIER = ("ALTER TABLE messages DROP COLUMN broadcast", "ALTER TABLE backlog DROP COLUMN reviewer", "ALTER TABLE tracks DROP COLUMN skills",
           "DROP TABLE message_addressee", "DROP TABLE read_batches",
           "CREATE TABLE read_batches (token TEXT PRIMARY KEY, role TEXT NOT NULL, last_id INTEGER NOT NULL)",
           f"INSERT INTO read_batches VALUES ('ключ', '{ME}', 104)")
EARLIER_ANSWERS = (
    ("feed-parts", {}, "part", [("batches",)]),
    ("feed-batch", {"token": "ключ", "role": ME}, "shown", [(104,)]),
    ("feed-notes", {"after": 103, "upto": 104, "texts": 0}, NOTES, [(104, OTHER, D3, "normal", '["CTA"]', 0, LONG[:200], None)]),
    ("feed-unread", {"role": ME, "after": 0}, UNREAD, [(4, 1, 1, 1)]),
    ("card-list", {"role": OTHER, "open": 1, "texts": 0}, CARDS, [card(3, "blocked", OTHER)]),
    ("card-pools", {}, "track_id title skills", [("ПУЛ-Б", "идущий", None), ("ПУЛ-0", "второй идущий", None)]),
)


def neighbour(name: str):
    """Соседняя приёмка модулем: посев ленты и карточек и разбор исходников живут там."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def seed(root: Path) -> tuple[Path, Path, Path]:
    """База по последней схеме с посевом, она же без поздних шагов схемы и она же с таблицами в обратном порядке."""
    session = neighbour("bite-read-session")
    now, earlier, turned = root / "now.db", root / "earlier.db", root / "turned.db"
    session.new_base(now)
    con = sqlite3.connect(now)
    session.seed_memory(con)
    session.seed_feed(con)
    con.execute("UPDATE phoenix_archive SET origin_saved_at = '2026-01-0' || id || ' 10:00:00'")
    con.commit()
    con.close()
    shutil.copyfile(now, earlier)
    con = sqlite3.connect(earlier)
    for sql in EARLIER:
        con.execute(sql)
    con.commit()
    con.close()
    shutil.copyfile(now, turned)
    turn_over(turned)
    return now, earlier, turned


def turn_over(db: Path) -> None:
    """Завести таблицы базы заново в обратном порядке, строки прежние: так выходит у контура, где шаги схемы сведены в иной очерёдности."""
    con = sqlite3.connect(db)
    own = {name for _schema, name, kind, *_ in con.execute("PRAGMA main.table_list") if kind == "table" and not name.startswith("sqlite_")}
    made = con.execute("SELECT type, name, tbl_name, sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY rowid").fetchall()
    for kind, name, _table, sql in reversed(made):
        if kind == "table" and name in own:
            rows = con.execute(f'SELECT * FROM "{name}"').fetchall()
            con.execute(f'DROP TABLE "{name}"')
            con.execute(sql)
            if rows:
                con.executemany(f'INSERT INTO "{name}" VALUES ({", ".join("?" * len(rows[0]))})', rows)
    for kind, _name, table, sql in made:
        if kind in ("index", "trigger") and table in own:
            con.execute(sql)
    con.commit()
    con.close()


def sources(edits: dict[str, str]) -> dict[str, str]:
    """Программы пакета, примеры к plugins и исходники службы: имя файла → текст, с правками поломки."""
    service = mezo_wall.tree_service_dir(HERE)
    scripts = mezo_target.scripts_root()
    files = [path for folder in (HERE, scripts, scripts / "hooks") for path in sorted(folder.glob("*.py"))]
    if service:
        files += [*sorted((service.parents[1] / "plugins").rglob("*.py")), *sorted((service / "GordiWall").glob("*.cs"))]
    return {path.name: edits.get(path.name) or path.read_text(encoding="utf-8-sig") for path in files}


def without_order(texts: dict[str, str]) -> set[str]:
    """Именованные запросы службы, где порядок строк ответа не назван; ORDER BY внутри скобок — порядок вложенного запроса."""
    found = set()
    for name, long, short in (query for file, text in texts.items() if file.startswith("ReadQueries") for query in QUERY.findall(text)):
        sql, before = long or short, ""
        while sql != before:
            before, sql = sql, re.sub(r"\([^()]*\)", "", sql)
        if "ORDER BY" not in sql:
            found.add(name)
    return found


def differences(tool: Path, db: Path, answers: tuple, unordered: tuple = UNORDERED) -> list[str]:
    """Чем ответы службы отличаются от записанных; у имён из unordered порядок строк не в счёт."""
    connection, said = mezo_read.connect(db, tool), []
    for name, values, columns, rows in answers:
        try:
            cursor = connection.named(name, **values)
            got = [" ".join(d[0] for d in cursor.description), *cursor.fetchall()]
        except (sqlite3.Error, mezo_read.NoService) as e:
            got = [f"{type(e).__name__}: {e}"]
        if name in unordered:
            got[1:], rows = sorted(got[1:], key=str), sorted(rows, key=str)
        same = len(got) == len(rows) + 1 and got[0] == columns and all(
            len(a) == len(b) and all(want is AGO or value == want for value, want in zip(a, b)) for a, b in zip(got[1:], rows))
        if not same:
            said.append(f"{name} {values}: {str(got)[:400]}")
    connection.close()
    return said


def judge(root: Path, bases: tuple[Path, Path, Path], edits: dict[str, str] | None = None, only: str | None = None, show: bool = True,
          exe: Path | None = None, unordered: tuple = UNORDERED) -> list[str]:
    """Прогнать случаи (only — знаки нужных); вернуть номера не прошедших, а у ② и ⑥ — и имена запросов: «② card-list»."""
    failed: list[str] = []
    texts = sources(edits or {})
    in_pack = any(name.startswith("ReadQueries.") for name in texts)

    def case(number: str, name: str, bad: list[str]) -> None:
        if bad:
            failed.append(number)
        if show or bad:
            print(f"{'🔴' if bad else '✅'} {number} {name}" + "".join(f"\n     {line}" for line in bad))

    def wanted(number: str) -> bool:
        return only is None or number in only

    if wanted("①") and in_pack:
        places = neighbour("bite-memory-read").sql_places
        bad, judged = [], [name for name in texts if name.endswith(".py") and not NOT_JUDGED.match(name)]
        for name in judged:
            found = places(texts[name], GLUED_SQL)
            named = LEFT.get(name, ({}, ""))[0]
            if named is None:                # названа вся программа: хоть одно место в ней обязано быть
                named = found or {"вся программа": 1}
            bad += [f"{name}, {function}(): мест с текстом SQL к ленте или карточкам {found[function]}, а в LEFT названо {named.get(function, 0)}"
                    for function in sorted({*found, *named}) if found[function] != named.get(function, 0)]
        bad += [f"{name}: в LEFT названо, а такой программы нет" for name in LEFT if name not in judged]
        case("①", f"текст SQL к ленте и карточкам — только в названных местах ({len(LEFT)} программ из {len(judged)})", bad)
    elif wanted("①"):
        print("⚪ ① НЕ ПРОВЕРЕНО: судится дерево пакета, а в каталоге контура лежат и его собственные программы")
    tool = mezo_stand.copy_tool(mezo_target.script("mezo_read.py"), root / "tools")
    if exe is not None:
        mezo_stand.point_client_to(root / "tools", exe)
    if wanted("②"):
        bad = differences(tool, bases[0], ANSWERS, unordered)
        failed += [f"② {line.split()[0]}" for line in bad]
        if in_pack:
            known = {name for file in ("ReadQueries.Feed.cs", "ReadQueries.Cards.cs")
                     for name in re.findall(r'^ +\["([^"]+)"\] = ', texts[file], re.M)}
            bad += [f"{name}: ответ записан, а запроса в службе нет, или наоборот" for name in sorted(known ^ {a[0] for a in ANSWERS})]
        case("②", f"запросы ленты и карточек отдают обещанное: вопросов {len(ANSWERS)}", bad)
    if wanted("③"):
        case("③", f"поздних шагов схемы нет — запросы отвечают: вопросов {len(EARLIER_ANSWERS)}", differences(tool, bases[1], EARLIER_ANSWERS, unordered))
    if wanted("④"):
        listed = [(name, set(re.findall(r'"(\w+)"', states))) for name, text in texts.items()
                  for states in re.findall(r"^ *(?:[\w\[\] ]+ OpenStatuses|OPEN_STATUSES) = [\[(]([^\])]+)", text, re.M)]
        connection = mezo_read.connect(bases[0], tool)
        told = {row[3] for row in connection.named("card-list", role=None, open=1, texts=0)}
        connection.close()
        bad = [f"{name}: {sorted(own)} · запрос card-list: {sorted(told)}" for name, own in listed if own != told]
        bad += [f"{name}: перечня открытых состояний не найдено" for name in ("backlog.py", *(("CardsCommon.cs",) if in_pack else ()))
                if name not in dict(listed)]
        case("④", f"открытые состояния везде одни и те же: перечней {len(listed)} — {', '.join(name for name, _own in listed)}", bad)
    if wanted("⑤") and in_pack:
        loose, listed = without_order(texts), {*UNORDERED, *SINGLE}
        bad = [f"{name}: порядок строк не назван, а в UNORDERED и SINGLE имени нет" for name in sorted(loose - listed)]
        bad += [f"{name}: назван в UNORDERED или SINGLE, а порядок у него есть либо запроса нет" for name in sorted(listed - loose)]
        bad += [f"{name}: назван в SINGLE, а строк в ответе {len(rows)}" for name, _values, _columns, rows in ANSWERS if name in SINGLE and len(rows) > 1]
        case("⑤", f"порядок строк назван у всех запросов службы, кроме {len(UNORDERED)}, где он не обещан, и {len(SINGLE)}, где строка одна", bad)
    elif wanted("⑤"):
        print("⚪ ⑤ НЕ ПРОВЕРЕНО: исходников службы рядом нет — порядок строк виден только в них")
    if wanted("⑥"):
        every = (*ANSWERS, *MEMORY_ANSWERS)
        bad = differences(tool, bases[2], every, unordered)
        failed += [f"⑥ {line.split()[0]}" for line in bad]
        case("⑥", f"таблицы заведены в обратном порядке — ответы те же: вопросов {len(every)}", bad)
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · файл · образец · замена · какой случай обязан не пройти ══
BREAKS = (
    ("программа носит свой текст SQL", "role-prompts.py", 'conn.named("feed-marks", role=role)',
     'conn.execute("SELECT reader_role, last_read_id FROM read_cursors WHERE reader_role = ?", (role,))', "①"),
    ("в LEFT названо место, которого уже нет", "mezo_paths.py", "FROM messages", "FROM записки", "①"),
    ("в названной функции место прибавилось", "read-messages.py", "def main(wake_half=None):\n",
     'def main(wake_half=None):\n    conn.execute("SELECT count(*) FROM messages")\n', "①"),
    ("запрос службы остался без записанного ответа", "ReadQueries.Cards.cs", '["card-tagged"] = ', '["card-labelled"] = ', "②"),
    ("backlog.py list считает открытой и замороженную", "CardsCommon.cs", 'OpenStatuses = ["open", ', 'OpenStatuses = ["open", "frozen", ', "④"),
    ("запрос перестал называть порядок строк", "ReadQueries.Cards.cs", "LIKE '%' || :tag || '%' ORDER BY id", "LIKE '%' || :tag || '%'", "⑤"),
    ("в UNORDERED имя, у которого порядок назван", "ReadQueries.Feed.cs", "IN ('shown_max', 'acked_at')", "IN ('shown_max', 'acked_at') ORDER BY part", "⑤"),
)
# То же в копиях исходников службы: каждая собирается, без .NET SDK поломка не проверена. Назван и запрос («② имя») — поломка
# судится по нему, поэтому поломки разных запросов стоят в одной копии
SERVICE_BREAKS = (
    ("столбцы ответа поменялись местами", "ReadQueries.Cards.cs", '"SELECT id, status FROM backlog', '"SELECT status, id FROM backlog', "② card-tagged"),
    ("порядок строк другой", "ReadQueries.Feed.cs", "ORDER BY message_id, kind DESC, role", "ORDER BY message_id, kind, role", "② feed-addressees"),
    ("роль записана адресатом, а запрос этого не считает", "ReadQueries.Feed.cs", "a.role = :role AND a.kind = 'to'", "a.role = :role AND a.kind = 'for'",
     "② feed-unread-addressed"),
    ("вопросы к владельцу идут не от самого давнего", "ReadQueries.Cards.cs", "ORDER BY hours DESC, b.id", "ORDER BY b.id", "② card-questions"),
    ("вопросы равной давности идут по убыванию номера", "ReadQueries.Cards.cs", "ORDER BY hours DESC, b.id", "ORDER BY hours DESC, b.id DESC", "② card-questions"),
    ("объявления за сутки идут не от самого нового", "ReadQueries.Cards.cs", "ORDER BY e.at DESC, e.id DESC", "ORDER BY e.at, e.id", "② card-claims-day"),
    ("объявления одной секунды идут по возрастанию номера", "ReadQueries.Cards.cs", "ORDER BY e.at DESC, e.id DESC", "ORDER BY e.at DESC, e.id", "② card-claims-day"),
    ("карточки одного состояния идут по убыванию номера", "ReadQueries.Cards.cs", "ORDER BY status, id", "ORDER BY status, id DESC", "② card-list"),
    ("среди авторов живой ленты — автор из архива", "ReadQueries.Feed.cs", "SELECT DISTINCT writer_role FROM messages ", "SELECT DISTINCT writer_role FROM messages_all ",
     "② feed-authors-live"),
    ("последней живой названа записка из архива", "ReadQueries.Feed.cs", "SELECT max(id) AS id FROM messages WHERE :not_by", "SELECT max(id) AS id FROM messages_all WHERE :not_by",
     "② feed-last-live"),
    ("в счёт живых записок вошла архивная", "ReadQueries.Feed.cs", "SELECT count(*) AS notes FROM messages WHERE timestamp", "SELECT count(*) AS notes FROM messages_all WHERE timestamp",
     "② feed-recent-count"),
    ("столбца прежней схемы запрос не заменяет", "ReadQueries.Cards.cs", "{Reviewer} AS reviewer", "reviewer", "③"),
    ("отложенная карточка названа открытой", "ReadQueries.Cards.cs", "'awaiting_word', 'in_review')", "'awaiting_word', 'in_review', 'frozen')", "④"),
)


def breaks(root: Path, bases: tuple[Path, ...], judge=judge, edits: tuple = BREAKS, service_edits: tuple = SERVICE_BREAKS, strict: tuple = ()) -> int:
    """Поставить каждую поломку и убедиться, что её случай не прошёл; таблицы и судья — свои или соседней приёмки. strict — имена
    из UNORDERED: у каждого приёмка на время ждёт порядка строк, и случай ② или ⑥ обязан не пройти."""
    texts, survived, unchecked = sources({}), [], []

    def misplaced(name: str, file: str, old: str) -> bool:
        found = texts[file].count(old)
        if found != 1:
            print(f"🔴 НЕ ПОСТАВЛЕНА: образец найден {found} раз")
            survived.append(name)
        return found != 1

    def caught(name: str, expected: str, failed: list[str]) -> None:
        found = any(one in failed for one in expected.split(" или "))
        if not found:
            survived.append(name)
        print(f"{'✅ поймана' if found else '🔴 НЕ ПОЙМАНА'}: {name} — ждали отказ случая {expected}")

    for number, (name, file, old, new, expected) in enumerate(edits, 1):
        print(f"═══ {file}: {name} ═══")
        if misplaced(name, file, old):
            continue
        caught(name, expected, judge(root / f"b{number}", bases, {file: texts[file].replace(old, new)}, only=expected, show=False))
    # Строки такого запроса идут в том порядке, в каком заведены таблицы, и от записанного он отличается ровно на одной из двух
    # баз. На какой — решает схема, а она у пакета и у контура разная: судят обе, и ещё раз — поменяв их местами
    for name in strict:
        print(f"═══ приёмка ждёт от {name} порядка строк, которого он не обещает ═══")
        for place, (made, order) in {"order": ("как в схеме", bases), "turned": ("наоборот", bases[::-1])}.items():
            caught(f"порядок строк {name}, таблицы заведены {made}", f"② {name} или ⑥ {name}",
                   judge(root / f"{place}-{name}", order, only="②⑥", show=False, unordered=tuple(n for n in UNORDERED if n != name)))
    copies: list[list[tuple]] = []
    for edit in service_edits:
        copy = next((c for c in copies if " " in edit[4] and all(" " in other[4] and other[4] != edit[4] for other in c)), None)
        if copy is None:
            copies.append(copy := [])
        copy.append(edit)
    for number, copy in enumerate(copies, 1):
        print(f"═══ в копии службы {number}: {' · '.join(edit[0] for edit in copy)} ═══")
        copy = [edit for edit in copy if not misplaced(*edit[:3])]
        try:
            exe = mezo_stand.build_broken_service(HERE / "mezo_read.py", [edit[1:4] for edit in copy], root / f"s{number}")
        except mezo_stand.BrokenServiceRefused as e:
            print(f"⚪ НЕ ПРОВЕРЕНО: {e}")
            unchecked += [edit[0] for edit in copy]
            continue
        cases = "".join(re.findall("[①-⑳]", " ".join(edit[4] for edit in copy)))
        failed = judge(root / f"s{number}" / "stand", bases, only=cases, show=False, exe=exe) if copy else []
        for name, _file, _old, _new, expected in copy:
            caught(name, expected, failed)
    total = len(edits) + 2 * len(strict) + len(service_edits)
    print("-" * 76)
    print(f"{'🔴' if survived else '⚪' if unchecked else '✅'} нарочных поломок поймано {total - len(survived) - len(unchecked)} из {total}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else "")
          + (f"; не проверены: {' · '.join(unchecked)}" if unchecked else ""))
    if unchecked and not survived:
        mezo_stand.accepted_with_skips()
    return 1 if survived else 2 if unchecked else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="приёмка именованных запросов к ленте и карточкам")
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки")
    args = parser.parse_args()
    print(f"⚖️ испытуется: {mezo_target.label()}")
    root = mezo_stand.new("feed-named-")
    bases = seed(root)
    failed = judge(root / "main", bases)
    print("-" * 76)
    if failed:
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(number[0] for number in failed))}")
        return 1
    print("✅ ПРИНЯТО: таблицы ленты и карточек знает служба, программы зовут её запросы по именам")
    return breaks(root / "breaks", bases, strict=("feed-parts",)) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
