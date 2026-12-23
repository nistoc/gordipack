#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""bite-feed-narrow-view.py — приёмка вида обычного чтения ленты: своё телами, остальное заголовками.

    python vnext/prototype/bite-feed-narrow-view.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-feed-narrow-view.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Обычное чтение scripts/read-messages.py (без --to-me, --index и --wake): какая записка печатается телом,
какая — заголовком, и какие номера клиент называет службе при --ack. Правило — full-scan-every-tick. Подтверждение
настоящей службой (отрезки 'read' и 'declared') судит bite-feed-read-ack.py, случай ㉓.
Базу и копии scripts строит устройство bite-feed-read-ack.py: самый свежий файл схемы и все шаги, роли HELM, OMEGA, KEEL
и RUDDER, отметки прочитанного с нуля. Читатель — HELM. Настоящая служба не нужна: чтение исполняет Python, а --ack
отвечает подставная.

Случаи (строка итога на каждый, всего 16):
  ①  записка роли (--to) — телом, пометка «вам»
  ②  копия роли (--cc) — телом, пометка «копия»
  ③  объявление с колонкой broadcast — телом, пометка «всем»
  ④  объявление без колонки: метка ALL, метка CTA, слово «ВСЕМ» в поле адресата — телами, пометка «всем»
  ⑤  адресата в поле нет — телом, пометка «адресат не назван»
  ⑥  записка другой роли — заголовком: автор, адресат и первая строка есть, второй строки тела нет
  ⑦  своя записка — заголовком, и объявление всем от себя тоже
  ⑧  строка «📖 Телами …» называет ровно то, что напечатано ниже
  ⑨  --ack: клиент называет службе номера чужих заголовков, и только их; таблицы адресатов нет — пусто
  ⑩  --limit считает тела и заголовки вместе; остаток назван
  ⑪  перевыдача до подтверждения: тот же ключ, те же тела и заголовки
  ⑫  выдача из одних заголовков несёт обе половины ключа
  ⑬  таблицы адресатов нет — всё телами и строка об этом; нет ещё и колонки broadcast — то же
  ⑭  команда «Тело — по номеру» исполнима как напечатана: база в другом месте — с --db, по умолчанию — без него
  ⑮  строка заголовка: обрез на 240 знаках, «вы названы» — только по целому слову, «ваша карточка #N» — хозяину и
     приёмщику карточки; critical старше 12 часов названа словом, старая high — нет
  ⑯  --all печатает телами всё, ключа нет

Нарочные поломки (правки копии read-messages.py) — каждая обязана провалить ровно названные случаи:
  tag-forgotten ........ метка ALL не считается объявлением                    → ④
  name-forgotten ....... слово «ВСЕМ» в поле адресата не считается объявлением  → ④
  column-forgotten ..... колонка broadcast не читается                          → ③ ⑧
  copy-forgotten ....... копия считается чужой запиской                         → ②
  own-after-everyone ... своё объявление печатается телом                       → ⑦
  nobody-as-head ....... записка без адресата печатается заголовком             → ⑤
  own-named-as-head .... клиент называет службе и свои записки                  → ⑨
  heads-not-sent ....... клиент номеров не называет                             → ⑨
  no-table-silent ...... таблицы адресатов нет, а строки об этом нет            → ⑬
  count-of-bodies ...... счёт в строке «📖» — только по телам                   → ⑧
  command-without-db ... команда «Тело — по номеру» без --db                    → ⑭
  head-uncut ........... первая строка не обрезается                            → ⑮
  name-inside-word ..... имя роли внутри другого слова считается обращением     → ⑮
  critical-faded ....... погасшая critical в заголовке не названа               → ⑮
  all-with-heads ....... --all делит записки на тела и заголовки                → ⑯
  column-required ...... колонка broadcast спрашивается, даже когда её нет       → ⑬

⚖️ ГРАНИЦЫ. Поле адресата судится как записано: верно ли его поставил автор, приёмка не видит. Прежние базы, где адресат
разобран из текста (linked_by='backfill'), отдельно не проверяются — чтение на linked_by не смотрит.
"""
from __future__ import annotations

import argparse
import importlib
import re
import shlex
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале

stand_kit = importlib.import_module("bite-feed-read-ack")   # база, копии scripts и подставная служба — одним устройством

READER = stand_kit.READER
CLIENT = stand_kit.CLIENT
HEAD_SECTION = "── ЗАГОЛОВКАМИ ("
SECOND = "вторая строка записки"   # есть у каждой записки: по ней видно, что напечатано тело, а не заголовок

BREAKS = {
    "tag-forgotten": (
        'EVERYONE_TAGS = {"ALL", "CTA"}\n', 'EVERYONE_TAGS = {"CTA"}\n', {"④"}),
    "name-forgotten": (
        'EVERYONE_NAMES = {"ALL", "ВСЕ", "ВСЕМ"}\n', 'EVERYONE_NAMES = set()\n', {"④"}),
    "column-forgotten": (
        "        elif (broadcast or EVERYONE_TAGS", "        elif (EVERYONE_TAGS", {"③", "⑧"}),
    "copy-forgotten": (
        'kinds[mid] = "to" if "to" in mine else "cc"\n', 'kinds[mid] = "to" if "to" in mine else "other"\n', {"②"}),
    "own-after-everyone": (
        '        if (writer or "").upper() == role:\n', '        if (writer or "").upper() == role and not broadcast:\n',
        {"⑦"}),
    "nobody-as-head": (
        'kinds[mid] = "other" if mid in names else "none"\n', 'kinds[mid] = "other"\n', {"⑤"}),
    "own-named-as-head": (
        '(kinds or {}).items() if kind == "other"]\n', '(kinds or {}).items() if kind in ("other", "own")]\n', {"⑨"}),
    "heads-not-sent": (
        '"client": client, "heads": heads}\n', '"client": client, "heads": []}\n', {"⑨"}),
    "no-table-silent": (
        "        return None, {}\n    kinds = {}\n", "        names = {}\n    kinds = {}\n", {"⑬"}),
    "count-of-bodies": (
        "count = collections.Counter(kinds[r[0]] for r in rows)\n",
        "count = collections.Counter(kinds[r[0]] for r in bodies)\n", {"⑧"}),
    "command-without-db": (
        'python {dbq}{_db_part(args.db, None)} "\n', 'python {dbq} "\n', {"⑭"}),
    "head-uncut": (
        "    if len(first) > HEAD_CHARS:\n", "    if False:\n", {"⑮"}),
    "name-inside-word": (
        '        if re.search(rf"(?<!\\w){re.escape(role)}(?!\\w)", body or ""):\n', '        if role in (body or ""):\n',
        {"⑮"}),
    "critical-faded": (
        '        if priority == "critical" and not state[0]:\n', '        if False:\n', {"⑮"}),
    "all-with-heads": (
        "(None, {}) if args.all else note_kinds(conn, role, rows)\n", "note_kinds(conn, role, rows)\n", {"⑯"}),
    "column-required": (
        '    return NOTE_COLUMNS if there else NOTE_COLUMNS.replace("broadcast", "0 AS broadcast")\n',
        "    return NOTE_COLUMNS\n", {"⑬"}),
}

CASE_NAMES = {
    "①": "записка роли — телом, «вам»",
    "②": "копия роли — телом, «копия»",
    "③": "объявление с колонкой broadcast — телом, «всем»",
    "④": "объявление меткой ALL, меткой CTA и словом «ВСЕМ» в поле — телами, «всем»",
    "⑤": "адресата в поле нет — телом, «адресат не назван»",
    "⑥": "записка другой роли — заголовком, тела нет",
    "⑦": "своя записка и своё объявление — заголовками",
    "⑧": "строка «📖» называет ровно напечатанное",
    "⑨": "--ack называет службе номера чужих заголовков, и только их",
    "⑩": "--limit считает тела и заголовки вместе",
    "⑪": "перевыдача — тот же ключ и тот же вид",
    "⑫": "выдача из одних заголовков несёт ключ",
    "⑬": "таблицы адресатов нет — всё телами и строка об этом",
    "⑭": "команда «Тело — по номеру» исполнима как напечатана",
    "⑮": "строка заголовка: обрез, «вы названы», «ваша карточка», погасшая critical",
    "⑯": "--all печатает телами всё, ключа нет",
}


def note(mid: int, writer: str, *, to=(), cc=(), first: str | None = None, tags: str = "[]", broadcast: int = 0,
         task: int | None = None, priority: str = "normal") -> dict:
    return {"id": mid, "priority": priority, "writer": writer, "to": to, "cc": cc, "tags": tags, "broadcast": broadcast, "task": task,
            "body": f"{first if first is not None else f'суть записки {mid}'}\n\n{SECOND} {mid}"}


def seed_notes(db: Path, notes, sql=()) -> None:
    con = sqlite3.connect(str(db))
    try:
        with con:
            for n in notes:
                con.execute("INSERT INTO messages (id, writer_role, timestamp, body_md, tags, priority, resolved, "
                            "broadcast) VALUES (?, ?, ?, ?, ?, ?, 0, ?)",
                            (n["id"], n["writer"], f"2026-06-15 09:{n['id']:02d}:00", n["body"], n["tags"],
                             n["priority"], n["broadcast"]))
                for kind in ("to", "cc"):
                    con.executemany("INSERT INTO message_addressee (message_id, role, kind, linked_by) "
                                    "VALUES (?, ?, ?, 'field')", [(n["id"], who, kind) for who in n[kind]])
                if n["task"] is not None:
                    con.execute("INSERT INTO message_task (message_id, task_id, linked_by) VALUES (?, ?, 'field')",
                                (n["id"], n["task"]))
            for statement in sql:
                con.execute(statement)
    finally:
        con.close()


class View:
    """Разобранный вывод чтения: тела с пометками, строки заголовков, строка счёта, половины ключа."""

    def __init__(self, text: str):
        self.text = text
        # «--- #5 [OMEGA] <час> · вам [метки]»: пометка — между часом и метками
        self.bodies = {int(m[1]): m[2] for m in re.finditer(r"^--- #(\d+) \[\w+\](.*)$", text, re.M)}
        _before, found, section = text.partition(HEAD_SECTION)
        self.section_count = int(section.split(")", 1)[0]) if found else 0
        self.heads = {int(m[1]): m[0] for m in re.finditer(r"^  #(\d+) .*$", section.split("   Тело — по номеру", 1)[0],
                                                           re.M)} if found else {}
        self.summary = next((line for line in text.splitlines() if line.startswith("📖 Телами ")), "")
        first = re.search(r"ПЕРВАЯ половина ([0-9a-f]{6})", text)
        last = re.search(r"--ack\s+<первая>-([0-9a-f]{6})", text)
        self.key = f"{first[1]}-{last[1]}" if first and last else None

    def body_shown(self, mid: int, mark: str) -> bool:
        return mid in self.bodies and f" · {mark} " in self.bodies[mid] + " " and f"{SECOND} {mid}" in self.text

    def head_shown(self, mid: int) -> bool:
        return mid in self.heads and mid not in self.bodies and f"{SECOND} {mid}" not in self.text


def read(run, tag: str, notes, *extra, sql=()):
    """Свежая база случая с записками и одно обычное чтение: (каталог, база, вызов, разобранный вывод)."""
    where, db = run.base(tag)
    seed_notes(db, notes, sql)
    r = run.client(where, "--db", db, "--role", READER, *extra, kind="fake")
    return where, db, r, View(r.out)


def told(r, view: View, checks) -> tuple:
    """Исход случая по списку (что проверено, верно ли)."""
    wrong = [name for name, ok in checks if not ok]
    if r.code != 0:
        wrong.insert(0, f"код {r.code}: {(r.err or r.out).strip()[-200:]}")
    return not wrong, ("; ".join(name for name, _ok in checks) if not wrong else
                       "НЕ ТАК: " + "; ".join(wrong) + f" · тела {sorted(view.bodies)}, заголовки {sorted(view.heads)}")


def case_to(run) -> tuple:
    _w, _db, r, v = read(run, "to", [note(1, "OMEGA", to=[READER]), note(2, "OMEGA", to=["KEEL", READER])])
    return told(r, v, [("единственный адресат", v.body_shown(1, "вам")),
                       ("один из двух адресатов", v.body_shown(2, "вам"))])


def case_cc(run) -> tuple:
    _w, _db, r, v = read(run, "cc", [note(1, "OMEGA", to=["KEEL"], cc=[READER])])
    return told(r, v, [("копия телом", v.body_shown(1, "копия"))])


def case_everyone_column(run) -> tuple:
    _w, _db, r, v = read(run, "everyone-column", [note(1, "OMEGA", broadcast=1)])
    return told(r, v, [("объявление телом", v.body_shown(1, "всем"))])


def case_everyone_other(run) -> tuple:
    _w, _db, r, v = read(run, "everyone-other", [note(1, "OMEGA", tags='["ALL"]'),
                                                 note(2, "OMEGA", tags='["CTA"]'), note(3, "OMEGA", to=["ВСЕМ"])])
    return told(r, v, [("метка ALL", v.body_shown(1, "всем")), ("метка CTA", v.body_shown(2, "всем")),
                       ("слово в поле адресата", v.body_shown(3, "всем"))])


def case_nobody(run) -> tuple:
    _w, _db, r, v = read(run, "nobody", [note(1, "OMEGA")])
    return told(r, v, [("телом с пометкой", v.body_shown(1, "адресат не назван"))])


def case_foreign(run) -> tuple:
    _w, _db, r, v = read(run, "foreign", [note(1, "OMEGA", to=["KEEL"], cc=["RUDDER"], first="## суть для чужой роли")])
    line = v.heads.get(1, "")
    return told(r, v, [("заголовком, тела нет", v.head_shown(1)),
                       ("автор и адресаты", "[OMEGA ] → KEEL, RUDDER: " in line),
                       ("первая строка без разметки", ": суть для чужой роли" in line)])


def case_own(run) -> tuple:
    _w, _db, r, v = read(run, "own", [note(1, READER, to=["KEEL"]), note(2, READER, broadcast=1),
                                      note(3, "OMEGA", to=[READER])])
    return told(r, v, [("своя записка", v.head_shown(1)), ("своё объявление", v.head_shown(2)),
                       ("рядом чужая вам — телом", v.body_shown(3, "вам"))])


MIXED = [note(1, "OMEGA", to=[READER]), note(2, "OMEGA", to=["KEEL"]), note(3, READER, to=["KEEL"]),
         note(4, "KEEL", broadcast=1), note(5, "KEEL", to=["OMEGA"]), note(6, "RUDDER", to=["OMEGA"])]


def case_summary(run) -> tuple:
    _w, _db, r, v = read(run, "summary", MIXED)
    want = ("📖 Телами 2: вам 1 · копия 0 · всем 1 · адресат не назван 0. Заголовками 4: чужих 3 · своих 1.")
    return told(r, v, [("строка счёта", v.summary == want), ("тел напечатано 2", len(v.bodies) == 2),
                       ("заголовков напечатано 4", len(v.heads) == 4 == v.section_count)])


def case_ack_request(run) -> tuple:
    """Подтверждение на подставной службе: запрос клиента, до записи дело не доходит."""
    checks = []
    for tag, sql, want in (("ack-request", (), [2, 5, 6]),
                           ("ack-no-table", ["DROP TABLE message_addressee"], [])):
        where, db, r, v = read(run, tag, MIXED, sql=sql)
        answer = stand_kit.reply(0, f"[ack] {READER}: 0 → 6\n")
        done = run.client(where, "--db", db, "--role", READER, "--ack", v.key or "нет", kind="fake",
                          FEED_FAKE_REPLY=answer)
        calls = [c["request"] for c in stand_kit.fake_log(where) if c["argv"] == [stand_kit.WRITE_BODY]]
        got = calls[-1].get("heads") if calls else None
        checks += [(f"{tag}: код 0 ({done.code})", done.code == 0), (f"{tag}: номера {got}, ждали {want}", got == want)]
    return told(r, v, checks)


def case_limit(run) -> tuple:
    _w, _db, r, v = read(run, "limit", MIXED, "--limit", "3")
    return told(r, v, [("показаны записки 1–3", sorted([*v.bodies, *v.heads]) == [1, 2, 3]),
                       ("в первой строке три записки", "[begin-of-batch] 3 нот, #1…#3" in r.out),
                       ("остаток назван", "ещё 3 нот" in r.out)])


def case_reissue(run) -> tuple:
    where, db, _first, was = read(run, "reissue", MIXED)
    r = run.client(where, "--db", db, "--role", READER, kind="fake")
    v = View(r.out)
    return told(r, v, [("тот же ключ", v.key is not None and v.key == was.key),
                       ("те же тела", v.bodies.keys() == was.bodies.keys() == {1, 4}),
                       ("те же заголовки", v.heads == was.heads and len(v.heads) == 4)])


def case_only_heads(run) -> tuple:
    _w, _db, r, v = read(run, "only-heads", [note(1, "OMEGA", to=["KEEL"]), note(2, "KEEL", to=["OMEGA"])])
    return told(r, v, [("тел нет", not v.bodies and v.summary.startswith("📖 Телами 0: ")),
                       ("два заголовка", sorted(v.heads) == [1, 2]), ("обе половины ключа", v.key is not None)])


def no_column_checks(run) -> list:
    """База ранней схемы: нет ни таблицы адресатов, ни колонки broadcast."""
    _w, _db, r, v = read(run, "no-column", [n for n in MIXED if not n["broadcast"]],
                         sql=["DROP TABLE message_addressee", "ALTER TABLE messages DROP COLUMN broadcast"])
    return [(f"без колонки broadcast: код 0 и телами ({r.code})", r.code == 0 and sorted(v.bodies) == [1, 2, 3, 5, 6])]


def case_no_table(run) -> tuple:
    _w, _db, r, v = read(run, "no-table", MIXED, sql=["DROP TABLE message_addressee"])
    return told(r, v, [("все записки телами", sorted(v.bodies) == [1, 2, 3, 4, 5, 6] and not v.heads),
                       ("строка об этом", "⚠️ поле адресата не прочитано (таблицы message_addressee в базе нет) — "
                                          "показано всё целиком." in r.out.splitlines()),
                       *no_column_checks(run)])


def case_command(run) -> tuple:
    """Команда берётся из вывода и исполняется как напечатана — обе раскладки базы."""
    where, db, r, v = read(run, "command", [note(1, "OMEGA", to=["KEEL"])])
    checks = []
    scripts, home_db = run.home("fake")
    seed_notes(home_db, [note(1, "OMEGA", to=["KEEL"])])
    near = run.client(where, "--role", READER, scripts=scripts)
    for label, text, has_db in (("база в другом месте", r.out, True), ("база по умолчанию", near.out, False)):
        line = next((x for x in text.splitlines() if x.startswith("   Тело — по номеру: python ")), "")
        words = shlex.split(line.partition(": python ")[2]) or ["нет"]
        ran = (stand_kit.run_py(Path(words[0]), words[1:], env=run.env(where), cwd=where)
               if Path(words[0]).is_file() else stand_kit.Ran(-1, "", "команды нет"))
        checks += [(f"{label}: код 0 и тело ({ran.code})", ran.code == 0 and f"{SECOND} 1" in ran.out),
                   (f"{label}: --db {'есть' if has_db else 'нет'}", ("--db" in words) == has_db)]
    return told(r, v, checks)


def case_head_line(run) -> tuple:
    long = "длинная первая строка " * 20
    notes = [note(1, "OMEGA", to=["KEEL"], first=long), note(2, "OMEGA", to=["KEEL"], first=f"просьба к {READER}: гляньте"),
             note(3, "OMEGA", to=["KEEL"], first=f"про {READER}ET и ничего больше"),
             note(4, "OMEGA", to=["KEEL"], task=901), note(5, "OMEGA", to=["KEEL"], task=902),
             note(6, "OMEGA", to=["KEEL"], task=903), note(7, "OMEGA", to=["KEEL"], priority="critical"),
             note(8, "OMEGA", to=["KEEL"], priority="high")]
    cards = [f"INSERT INTO backlog (id, role, title, body_md, status, created_by, reviewer) VALUES "
             f"({cid}, '{owner}', 'карточка приёмки', 'тело', 'open', 'OMEGA', '{reviewer}')"
             for cid, owner, reviewer in ((901, READER, "OMEGA"), (902, "KEEL", READER), (903, "KEEL", "OMEGA"))]
    _w, _db, r, v = read(run, "head-line", notes, sql=cards)
    line = {mid: v.heads.get(mid, "") for mid in range(1, 9)}
    return told(r, v, [("обрез на 240 знаках", line[1].endswith(": " + long.strip()[:240] + "…")),
                       ("«вы названы» по слову", line[2].endswith(" · вы названы")),
                       ("не внутри слова", line[3] != "" and "вы названы" not in line[3]),
                       ("карточка хозяина", line[4].endswith(" · ваша карточка #901")),
                       ("карточка приёмщика", line[5].endswith(" · ваша карточка #902")),
                       ("чужая карточка без пометки", line[6] != "" and "ваша карточка" not in line[6]),
                       ("погасшая critical названа", " critical·снято [OMEGA ]" in line[7]),
                       ("погасшая high без слова", line[8] != "" and "снято" not in line[8])])


def case_all(run) -> tuple:
    _w, _db, r, v = read(run, "all", MIXED, "--all")
    return told(r, v, [("все записки телами", sorted(v.bodies) == [1, 2, 3, 4, 5, 6] and not v.heads),
                       ("ключа нет", v.key is None and "[--all] разведка" in r.out)])


CASES = {"①": case_to, "②": case_cc, "③": case_everyone_column, "④": case_everyone_other, "⑤": case_nobody,
         "⑥": case_foreign, "⑦": case_own, "⑧": case_summary, "⑨": case_ack_request, "⑩": case_limit,
         "⑪": case_reissue, "⑫": case_only_heads, "⑬": case_no_table, "⑭": case_command, "⑮": case_head_line,
         "⑯": case_all}


def run_case(func, run) -> tuple:
    try:
        return func(run)
    except Exception as e:  # noqa: BLE001 — сбой самого случая называется его провалом, а не трассой
        return False, f"сбой случая: {e.__class__.__name__}: {str(e)[:200]}"


def broken_client(name: str) -> str:
    """Копия читающего с одной поломкой. Образец обязан встретиться ровно один раз — иначе мерить нечем."""
    anchor, replacement, _cases = BREAKS[name]
    text = (stand_kit.SCRIPTS / CLIENT).read_bytes().decode("utf-8").replace("\r\n", "\n")
    n = text.count(anchor)
    if n != 1:
        raise stand_kit.Refused(f"поломку «{name}» вложить некуда: образец встретился в {CLIENT} {n} раз, а нужно "
                                f"ровно 1 — {anchor.strip()[:90]!r}")
    return text.replace(anchor, replacement)


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка вида обычного чтения ленты: своё телами, остальное заголовками")
    ap.add_argument("--break", dest="break_name", choices=list(BREAKS),
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else list(BREAKS)
    print(f"⚖️ испытуется: обычное чтение {CLIENT} (копии из {stand_kit.SCRIPTS})")
    try:
        texts = {name: broken_client(name) for name in BREAKS}
        stand = stand_kit.Stand(mezo_stand.new("bite-feed-narrow-view-"), None)
        stand.build_base()
    except stand_kit.Refused as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")

    clean = stand_kit.Run(stand, "clean", {}, None)
    results = {case: run_case(func, clean) for case, func in CASES.items()}
    for case, (ok, detail) in results.items():
        print(f"{'✅' if ok else '🔴'} {case} {CASE_NAMES[case]}\n   {stand_kit.plain(detail)}")
    print()

    caught = 0
    for name in names:
        expected = BREAKS[name][2]
        run = stand_kit.Run(stand, f"break-{name}", {CLIENT: texts[name]}, None)
        broken = {case: run_case(func, run) for case, func in CASES.items()}
        red = {case for case, (ok, _d) in broken.items() if not ok}
        caught += red == expected
        print(f"{'✅' if red == expected else '🔴'} нарочная поломка «{name}»: провалились "
              f"{' '.join(sorted(red)) or 'никто'} · ждали ровно {' '.join(sorted(expected))}")
        if red != expected:
            for case in sorted(red | expected):
                print(f"   {case}: {stand_kit.plain(broken[case][1])}")

    failed = [case for case, (ok, _d) in results.items() if not ok]
    good = not failed and caught == len(names)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено {len(CASES) - len(failed)} из {len(CASES)}"
          + (f", провалено {' '.join(failed)}" if failed else "")
          + f" · нарочных поломок провалили ровно свои случаи {caught} из {len(names)}")
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
