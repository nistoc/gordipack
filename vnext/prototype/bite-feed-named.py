#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: запросы к ленте и карточкам лежат в службе, а программы зовут их по именам.

ПОВОД (карточка 806, пункт ①). Текст запроса в программе — это знание о таблице: переименованный столбец ломал каждую из них.
Теперь таблицы знает служба (ReadQueries.Feed.cs, ReadQueries.Cards.cs), а программа — имя запроса, его значения и столбцы.
Имя — обещание: служба у контура обновляется раньше программ, и прежние программы зовут те же имена.

ЧТО СУДИТСЯ — на стенде, живой базы приёмка не касается:
  ① ни одна программа пакета не носит текста SQL к таблицам ленты и карточек, кроме названных в LEFT с причиной; место,
    которого уже нет, — тоже провал. Проверки, замеры, выгрузки, приёмки и переносы не судятся: разовый вопрос к базе —
    их работа (NOT_JUDGED)
  ② каждый запрос службы к ленте и карточкам отдаёт обещанное: столбцы, их порядок, строки и порядок строк записаны в
    ANSWERS; запрос без записанного ответа и ответ без запроса — провал
  ③ база, где поздние шаги схемы не сведены: столбца нет — вместо него 0 или пусто, таблицы нет — feed-parts её не называет
  ④ «открытые карточки» у службы и у backlog.py — одни и те же состояния
Что каждое имя кто-нибудь зовёт и каждый вызов служба исполняет, судит bite-memory-read.py, случай ⑫.

ЗОВУТ ТАК:
    python bite-feed-named.py             случаи
    python bite-feed-named.py --break     и нарочные поломки: замены в текстах и в копиях службы (они собираются)
"""
from __future__ import annotations

import argparse
import ast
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
# Имя таблицы, подставленное в строку: у программ из LEFT — тоже место
GLUED_SQL = re.compile(FEED_SQL.pattern + r"|\b(?:FROM|JOIN|INTO|UPDATE)\s+\{\}")
NOT_JUDGED = re.compile(r"(?:bite|guard|check|measure|export|migrate)-(?!errors\.py)|(?:dashboard|init-group|mezo_stand)\.py")

OWN = "ходит в базу своим соединением sqlite3: опытный образец, из рабочих программ его не зовут"
COMMAND = "не запрос, а команда для db-q.py, которую программа печатает человеку"
# Где текст SQL к ленте и карточкам остался: программа → (функции; None — вся программа), почему
LEFT = {
    "messages-fold.py": (None, "переносит записки в архив своим пишущим соединением"),
    "mezo_refs.py": (("existing_ids", "resolve"), "зовёт messages-fold.py на своём пишущем соединении"),
    "read_mark.py": (("_seen", "_cursor", "window", "first_touch", "_window_lines"),
                     "first_touch — образец для приёмок, пишет соединением sqlite3; _window_lines печатает команду для db-q.py"),
    "phoenix_lag.py": (("notes_after",), "считает и для проверки guard-section-lag.py, а у баз её самопроверки нет столбца tags"),
    "mezo_paths.py": (("is_zero_day",), "принимает и соединение sqlite3: его зовут проверки и приёмки"),
    "urgency.py": (("urgency_state",), "рабочие программы не зовут: счёт ведёт служба, модуль держит приёмка показа срочности"),
    "scratch-folders.py": (("has_messages_table",), "спрашивает чужой файл, база это контура или нет"),
    "read-messages.py": (("_touch_check_cmd", "main"), COMMAND),
    "machine_layer.py": (("_own_notes_command",), COMMAND),
    **dict.fromkeys(("cursor-advance.py", "feed-index.py", "feed.py", "phoenix-machine-layer.py", "phoenix-vnext.py",
                     "write-message-vnext.py"), (None, OWN)),
}

ME, OTHER, LATE = "СТЕНД", "ДРУГАЯ", "ТРЕТЬЯ"        # роли посева bite-read-session.py (seed_feed)
D1, D2, D3 = "2026-01-01 10:00:00", "2026-01-02 10:00:00", "2026-01-03 10:00:00"
AGO = ...                                            # час прогона или возраст: сверяется, что столбец на месте
LONG = "объявление " + "ё" * 300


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
    ("feed-marks", {"role": None}, "reader_role last_read_id", [(OTHER, 104), (ME, 101)]),
    ("feed-marks", {"role": ME}, "reader_role last_read_id", [(ME, 101)]),
    ("feed-batch", {"token": "ключ", "role": ME}, "shown", [(103,)]),
    ("feed-batch", {"token": "старый", "role": ME}, "shown", [(102,)]),
    ("feed-batch", {"token": "ключ", "role": OTHER}, "shown", []),
    ("feed-chat-seen", {"role": ME, "chat": "чат"}, "first_at", [("2026-01-02 12:00:00",)]),
    ("feed-notes", {"after": 101, "upto": 104, "texts": 0}, NOTES, [
        (102, OTHER, D2, "high", "[]", 0, "@СТЕНД, посмотри", None),
        (103, OTHER, "2026-01-02 11:00:00", "critical", "[]", 0, "без имени в тексте", None),
        (104, OTHER, D3, "normal", "[]", 1, LONG[:200], None)]),
    ("feed-notes", {"after": 103, "upto": None, "texts": 1}, NOTES, [
        (104, OTHER, D3, "normal", "[]", 1, LONG[:200], LONG), (105, LATE, AGO, "normal", "[]", 0, "написана сейчас", "написана сейчас")]),
    ("feed-addressees", {"first": 103, "last": 104}, "message_id role kind name",
     [(103, ME, "to", ME), (103, "third", "cc", "THIRD"), (104, ME, "cc", ME)]),
    ("feed-own", {"role": ME, "since": "2025-11-01 00:00:00"}, "id timestamp body_md",
     [(51, "2025-12-01 10:00:00", "унесена в архив"), (101, D1, "первая")]),
    ("feed-last-own", {"role": ME}, "id timestamp", [(101, D1)]),
    ("feed-last", {"not_by": None}, "id", [(105,)]),
    ("feed-last", {"not_by": LATE}, "id", [(104,)]),
    ("feed-last-to", {"by": OTHER, "to": "THIRD"}, "addressed latest", [(103, 104)]),
    ("feed-last-to", {"by": "НИКТО", "to": ME}, "addressed latest", [(None, None)]),
    ("feed-write-errors", {}, "id writer_role timestamp priority tags resolved source body_md", [
        (51, ME, "2025-12-01 10:00:00", "normal", '["DWERR"]', 1, "archive", "унесена в архив"),
        (101, ME, D1, "normal", '["DWERR"]', 0, "live", "первая")]),
    ("feed-unread", {"role": ME, "after": 0}, UNREAD, [(4, 1, 1, 1)]),
    ("feed-unread", {"role": OTHER, "after": 101}, UNREAD, [(1, 0, 0, 0)]),
    ("feed-unread-addressed", {"role": ME, "after": 0}, UNREAD, [(4, 2, 1, 1)]),
    ("feed-size", {"after": 0, "upto": None}, "source notes bytes", [("archive", 1, 28), ("history", 1, 12), ("live", 5, 724)]),
    ("feed-size", {"after": 101, "upto": 102}, "source notes bytes", [("live", 1, 29)]),
    ("feed-recent-count", {"minutes": 60}, "notes", [(1,)]),
    ("feed-authors", {}, "writer_role notes last_at", [(OTHER, 3, D3), (ME, 3, D1), (LATE, 1, AGO)]),
    ("feed-writers", {}, "writer_role", [(OTHER,), (ME,), (LATE,)]),
    ("feed-silence", {"roles": json.dumps(["НИКТО", ME])}, "role hours", [("НИКТО", None), (ME, AGO)]),
    ("card-list", {"role": ME, "open": 1, "texts": 1}, CARDS, [
        card(4, "awaiting_word", body="текст"), card(2, "in_progress", pool="ПУЛ-Б", body="текст"),
        card(5, "in_review", reviewer=OTHER, body="текст"), card(1, "open", pool="ПУЛ-Б", body="текст")]),
    ("card-list", {"role": None, "open": 0, "texts": 0}, CARDS, [
        card(4, "awaiting_word"), card(3, "blocked", OTHER), card(7, "failed"), card(9, "frozen"),
        card(2, "in_progress", pool="ПУЛ-Б"), card(5, "in_review", reviewer=OTHER), card(1, "open", pool="ПУЛ-Б")]),
    ("card-tagged", {"tag": "заявка #1"}, "id status", [(1, "open")]),
    ("card-questions", {}, "id role blocked_reason hours", [(4, ME, None, AGO)]),
    ("card-claims", {"card": 1}, CLAIMS, [CLAIM_1]),
    ("card-claims", {"card": None}, CLAIMS, [
        CLAIM_1, (2, "карточка in_progress", "in_progress", "claim_release", OTHER, "", "2026-01-02 09:30:00", "2026-01-02 09:30:00"),
        (3, "карточка blocked", "blocked", "claim", OTHER, "до вечера", AGO, AGO)]),
    ("card-claims-day", {}, "backlog_id title actor_role body_md at last_event",
     [(3, "карточка blocked", OTHER, "до вечера", AGO, "claim")]),
    ("card-pools", {}, "track_id title skills", [("ПУЛ-Б", "идущий", "разбор")]),
)
# База без поздних шагов схемы: чего в ней нет · те же вопросы
EARLIER = ("ALTER TABLE messages DROP COLUMN broadcast", "ALTER TABLE backlog DROP COLUMN reviewer", "ALTER TABLE tracks DROP COLUMN skills",
           "DROP TABLE message_addressee", "DROP TABLE read_batches",
           "CREATE TABLE read_batches (token TEXT PRIMARY KEY, role TEXT NOT NULL, last_id INTEGER NOT NULL)")
EARLIER_ANSWERS = (
    ("feed-parts", {}, "part", [("batches",)]),
    ("feed-notes", {"after": 103, "upto": 104, "texts": 0}, NOTES, [(104, OTHER, D3, "normal", "[]", 0, LONG[:200], None)]),
    ("feed-unread", {"role": ME, "after": 0}, UNREAD, [(4, 1, 1, 1)]),
    ("card-list", {"role": OTHER, "open": 1, "texts": 0}, CARDS, [card(3, "blocked", OTHER)]),
    ("card-pools", {}, "track_id title skills", [("ПУЛ-Б", "идущий", None)]),
)


def neighbour(name: str):
    """Соседняя приёмка модулем: посев ленты и карточек и разбор исходников живут там."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def seed(root: Path) -> tuple[Path, Path]:
    """База по последней схеме с посевом и она же без поздних шагов схемы."""
    session = neighbour("bite-read-session")
    now, earlier = root / "now.db", root / "earlier.db"
    session.new_base(now)
    con = sqlite3.connect(now)
    session.seed_feed(con)
    con.commit()
    con.close()
    shutil.copyfile(now, earlier)
    con = sqlite3.connect(earlier)
    for sql in EARLIER:
        con.execute(sql)
    con.commit()
    con.close()
    return now, earlier


def sources(edits: dict[str, str]) -> dict[str, str]:
    """Программы пакета и тексты запросов службы: имя файла → исходник, с правками поломки."""
    service = mezo_wall.tree_service_dir(HERE)
    files = [path for folder in (HERE, mezo_target.scripts_root()) for path in sorted(folder.glob("*.py"))]
    files += sorted((service / "GordiWall").glob("ReadQueries.*.cs")) if service else []
    return {path.name: edits.get(path.name) or path.read_text(encoding="utf-8-sig") for path in files}


def differences(tool: Path, db: Path, answers: tuple) -> list[str]:
    """Чем ответы службы отличаются от записанных."""
    connection, said = mezo_read.connect(db, tool), []
    for name, values, columns, rows in answers:
        try:
            cursor = connection.named(name, **values)
            got = [" ".join(d[0] for d in cursor.description), *cursor.fetchall()]
        except (sqlite3.Error, mezo_read.NoService) as e:
            got = [f"{type(e).__name__}: {e}"]
        same = len(got) == len(rows) + 1 and got[0] == columns and all(
            len(a) == len(b) and all(want is AGO or value == want for value, want in zip(a, b)) for a, b in zip(got[1:], rows))
        if not same:
            said.append(f"{name} {values}: {str(got)[:400]}")
    connection.close()
    return said


def judge(root: Path, bases: tuple[Path, Path], edits: dict[str, str] | None = None, only: str | None = None, show: bool = True,
          exe: Path | None = None) -> list[str]:
    """Прогнать случаи; вернуть номера не прошедших."""
    failed: list[str] = []
    texts = sources(edits or {})
    in_pack = any(name.startswith("ReadQueries.") for name in texts)

    def case(number: str, name: str, bad: list[str]) -> None:
        if bad:
            failed.append(number)
        if show or bad:
            print(f"{'🔴' if bad else '✅'} {number} {name}" + "".join(f"\n     {line}" for line in bad))

    def wanted(number: str) -> bool:
        return only is None or only == number

    if wanted("①") and in_pack:
        places = neighbour("bite-memory-read").sql_places
        bad, judged = [], [name for name in texts if name.endswith(".py") and not NOT_JUDGED.match(name)]
        for name in judged:
            found = places(texts[name], GLUED_SQL if name in LEFT else FEED_SQL)
            named = LEFT.get(name, ((), ""))[0]
            if named is None:                # названа вся программа: хоть одно место в ней обязано быть
                named = found or {"вся программа"}
            bad += [f"{name}, {function}(): текст SQL к ленте или карточкам не в службе" for function in sorted(found - set(named))]
            bad += [f"{name}, {function}: в LEFT названо, а текста SQL там нет" for function in sorted(set(named) - found)]
        bad += [f"{name}: в LEFT названо, а такой программы нет" for name in LEFT if name not in judged]
        case("①", f"текст SQL к ленте и карточкам — только в названных местах ({len(LEFT)} программ из {len(judged)})", bad)
    elif wanted("①"):
        print("⚪ ① НЕ ПРОВЕРЕНО: судится дерево пакета, а в каталоге контура лежат и его собственные программы")
    tool = mezo_stand.copy_tool(mezo_target.script("mezo_read.py"), root / "tools")
    if exe is not None:
        mezo_stand.point_client_to(root / "tools", exe)
    if wanted("②"):
        bad = differences(tool, bases[0], ANSWERS)
        if in_pack:
            known = {name for file in ("ReadQueries.Feed.cs", "ReadQueries.Cards.cs")
                     for name in re.findall(r'^ +\["([^"]+)"\] = ', texts[file], re.M)}
            bad += [f"{name}: ответ записан, а запроса в службе нет, или наоборот" for name in sorted(known ^ {a[0] for a in ANSWERS})]
        case("②", f"запросы ленты и карточек отдают обещанное: вопросов {len(ANSWERS)}", bad)
    if wanted("③"):
        case("③", f"поздних шагов схемы нет — запросы отвечают: вопросов {len(EARLIER_ANSWERS)}", differences(tool, bases[1], EARLIER_ANSWERS))
    if wanted("④"):
        own = next(ast.literal_eval(node.value) for node in ast.parse(texts["backlog.py"]).body
                   if isinstance(node, ast.Assign) and node.targets[0].id == "OPEN_STATUSES")
        connection = mezo_read.connect(bases[0], tool)
        told = {row[3] for row in connection.named("card-list", role=None, open=1, texts=0)}
        connection.close()
        case("④", "открытые состояния у службы и у backlog.py одни и те же",
             [] if told == set(own) else [f"служба: {sorted(told)} · backlog.py: {sorted(own)}"])
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · файл · образец · замена · какой случай обязан не пройти ══
BREAKS = (
    ("программа носит свой текст SQL", "role-prompts.py", 'conn.named("feed-marks", role=role)',
     'conn.execute("SELECT reader_role, last_read_id FROM read_cursors WHERE reader_role = ?", (role,))', "①"),
    ("в LEFT названо место, которого уже нет", "mezo_paths.py", "FROM messages", "FROM записки", "①"),
    ("запрос службы остался без записанного ответа", "ReadQueries.Cards.cs", '["card-tagged"] = ', '["card-labelled"] = ', "②"),
    ("backlog.py считает открытой и замороженную", "backlog.py", '"awaiting_word", "in_review"]\nPRIORITY', '"awaiting_word", "in_review", "frozen"]\nPRIORITY', "④"),
)
# То же в копиях исходников службы: каждая собирается, без .NET SDK поломка не поставлена
SERVICE_BREAKS = (
    ("столбцы ответа поменялись местами", "ReadQueries.Cards.cs", '"SELECT id, status FROM backlog', '"SELECT status, id FROM backlog', "②"),
    ("порядок строк другой", "ReadQueries.Feed.cs", "ORDER BY message_id, kind DESC, role", "ORDER BY message_id, kind, role", "②"),
    ("роль записана адресатом, а запрос этого не считает", "ReadQueries.Feed.cs", "a.role = :role AND a.kind = 'to'", "a.role = :role AND a.kind = 'for'", "②"),
    ("столбца прежней схемы запрос не заменяет", "ReadQueries.Cards.cs", "{Reviewer} AS reviewer", "reviewer", "③"),
    ("отложенная карточка названа открытой", "ReadQueries.Cards.cs", "'awaiting_word', 'in_review')", "'awaiting_word', 'in_review', 'frozen')", "④"),
)


def breaks(root: Path, bases: tuple[Path, Path]) -> int:
    texts, survived = sources({}), []

    def caught(name: str, expected: str, failed: list[str]) -> None:
        if expected not in failed:
            survived.append(name)
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: ждали отказ случая {expected}")

    for number, (name, file, old, new, expected) in enumerate(BREAKS, 1):
        print(f"═══ {file}: {name} ═══")
        if texts[file].count(old) != 1:
            print(f"🔴 НЕ ПОСТАВЛЕНА: образец найден {texts[file].count(old)} раз")
            survived.append(name)
            continue
        caught(name, expected, judge(root / f"b{number}", bases, {file: texts[file].replace(old, new)}, only=expected, show=False))
    for number, (name, file, old, new, expected) in enumerate(SERVICE_BREAKS, 1):
        print(f"═══ в копии службы, {file}: {name} ═══")
        try:
            exe = mezo_stand.build_broken_service(HERE / "mezo_read.py", [(file, old, new)], root / f"s{number}")
        except mezo_stand.BrokenServiceRefused as e:
            print(f"🔴 НЕ ПОСТАВЛЕНА: {e}")
            survived.append(name)
            continue
        caught(name, expected, judge(root / f"s{number}" / "stand", bases, only=expected, show=False, exe=exe))
    total = len(BREAKS) + len(SERVICE_BREAKS)
    print("-" * 76)
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {total - len(survived)} из {total}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else ""))
    return 1 if survived else 0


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
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(failed))}")
        return 1
    print("✅ ПРИНЯТО: таблицы ленты и карточек знает служба, программы зовут её запросы по именам")
    return breaks(root / "breaks", bases) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
