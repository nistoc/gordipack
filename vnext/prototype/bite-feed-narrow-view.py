#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""bite-feed-narrow-view.py — приёмка обычного чтения ленты: своё телами, остальное заголовками, ключ и отказы.

    python vnext/prototype/bite-feed-narrow-view.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-feed-narrow-view.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Обычное чтение: клиент scripts/read-messages.py без --to-me, --index и --wake и подкоманда read-feed тела
feed-write службы (vnext/service/GordiWall/FeedWriteBody.ReadFeed.cs): какая записка печатается телом, какая — заголовком,
где в выводе половины ключа, что записано при сбое — и какие номера клиент называет службе при --ack. Правило —
full-scan-every-tick. Отрезки 'read' и 'declared' после подтверждения судит bite-feed-read-ack.py, случай ㉓; строки
нового чата в обычном чтении — bite-read-mark.py; перевыдачу до подтверждения — и bite-r16.py.
Базу, копии scripts, настоящую и подставную службу строит устройство bite-feed-read-ack.py: самый свежий файл схемы и все
шаги, роли HELM, OMEGA, KEEL и RUDDER, отметки прочитанного с нуля. Читатель — HELM. Службу приёмка НЕ собирает: сборки
нет — строка «⛔ НЕ ЗАПУСТИЛАСЬ …» и код 2 (mezo_stand.refuse), ни один случай не гоняется. На подставной службе судится то,
что клиент делает сам: номера заголовков в запросе --ack (⑨) и слова при исходе неизвестен (⑲).

Случаи (строка итога на каждый, всего 22):
  ①  записка роли (--to) — телом, пометка «вам»
  ②  копия роли (--cc) — телом, пометка «копия»
  ③  объявление с колонкой broadcast — телом, пометка «всем»
  ④  объявление без колонки: метка ALL, метка CTA, слово «ВСЕМ» в поле адресата — телами, пометка «всем»
  ⑤  адресата в поле нет — телом, пометка «адресат не назван»
  ⑥  записка другой роли — заголовком: автор, адресат и первая строка есть, второй строки тела нет
  ⑦  своя записка — заголовком, и объявление всем от себя тоже
  ⑧  строка «📖 Телами …» называет ровно то, что напечатано ниже
  ⑨  --ack: клиент называет службе номера чужих заголовков, и только их — на записках всех видов это ровно те, что
     служба показала заголовком; колонки broadcast нет — то же; таблицы адресатов нет — пусто
  ⑩  --limit считает тела и заголовки вместе; остаток назван
  ⑪  перевыдача до подтверждения: тот же ключ, те же тела и заголовки
  ⑫  выдача из одних заголовков несёт обе половины ключа
  ⑬  таблицы адресатов нет — всё телами и строка об этом; нет ещё и колонки broadcast — то же
  ⑭  команда «Тело — по номеру» исполнима как напечатана: база в другом месте — с --db, по умолчанию — без него
  ⑮  строка заголовка: обрез на 240 знаках, «вы названы» — только по целому слову, «ваша карточка #N» — хозяину и
     приёмщику карточки; critical старше 12 часов названа словом, старая high — нет
  ⑯  --all снят: код 2 при обычном чтении, --to-me и --index; готовая команда db-q.py исполнима как напечатана, выдачи нет
  ⑰  конец вывода: записки → строка о новом с прошлого чтения → «[end-of-batch]» и вторая половина ключа последней
     строкой; читать нечего — строка о новом последняя, ключа нет
  ⑱  сбой посреди выдачи (метки записки — не JSON): код 70, ключ не напечатан и в базе его нет, слова об этом
  ⑲  исход неизвестен — код 6 и та же команда со всеми ключами; служба прежнего выпуска — код 64 и подсказка; службы нет — 69
  ⑳  неподтверждённая выдача старше 7 суток не перевыдаётся: ключ новый, и --ack его принимает
  ㉑  --tag, чтение целиком и снова --tag без подтверждений — ключ первой выдачи, без сбоя; остаток держит --limit
  ㉒  срочная записка вам: моложе 12 часов — пометка в шапке тела, старше — «снято» и возраст

Нарочные поломки — каждая обязана провалить ровно случаи, названные в SERVICE_BREAKS и CLIENT_BREAKS. Поломки службы —
правки одной копии её исходников (одна сборка mezo_stand.build_broken_service), каждая включается своим значением
переменной среды; без переменной копия обязана пройти все случаи, как чистая служба («контроль»). Поломки клиента —
правки копии read-messages.py. Образец, который не нашёлся или нашёлся не один раз, — «НЕ ЗАПУСТИЛАСЬ», код 2.

⚖️ ГРАНИЦЫ. Поле адресата судится как записано: верно ли его поставил автор, приёмка не видит. Прежние базы, где адресат
разобран из текста (linked_by='backfill'), отдельно не проверяются — чтение на linked_by не смотрит. Замок записи против
второго чтения той же роли в тот же миг не судится.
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

stand_kit = importlib.import_module("bite-feed-read-ack")   # база, копии scripts и обе службы — одним устройством

READER = stand_kit.READER
CLIENT = stand_kit.CLIENT
HEAD_SECTION = "── ЗАГОЛОВКАМИ ("
SECOND = "вторая строка записки"   # есть у каждой записки: по ней видно, что напечатано тело, а не заголовок

READFEED = "FeedWriteBody.ReadFeed.cs"
CLASS_HEAD = "internal static partial class FeedWriteBody\n{\n"
SWITCH_EDITS = [(READFEED, CLASS_HEAD,
                 CLASS_HEAD
                 + "    /// <summary>Нарочная поломка приёмки bite-feed-narrow-view.py: включена переменной среды.</summary>\n"
                   "    private static bool BiteBroken(string name) =>\n"
                 + f'        Environment.GetEnvironmentVariable("{stand_kit.SWITCH_ENV}") == name;\n\n')]


def swap(anchor: str, replacement: str) -> tuple:
    return READFEED, anchor, replacement


# Поломка службы: имя → (правки копии исходников, случаи)
SERVICE_BREAKS = {
    # метка ALL не считается объявлением
    "tag-forgotten": ([swap('TagItems(root).Any(t => t is "ALL" or "CTA");\n',
                            'TagItems(root).Any(t => t is "CTA" || (t is "ALL" && !BiteBroken("tag-forgotten")));\n')],
                      {"④", "⑨"}),
    # слово «ВСЕМ» в поле адресата не считается объявлением
    "name-forgotten": ([swap('to.Any(n => n.Who is "ALL" or "ВСЕ" or "ВСЕМ")) return "all";\n',
                             'to.Any(n => !BiteBroken("name-forgotten") && n.Who is "ALL" or "ВСЕ" or "ВСЕМ")) '
                             'return "all";\n')], {"④", "⑨"}),
    # колонка broadcast не читается
    "column-forgotten": ([swap("        if (row.Broadcast || IsTaggedForAll",
                               '        if (row.Broadcast && !BiteBroken("column-forgotten") || IsTaggedForAll')],
                         {"③", "⑧", "⑨"}),
    # копия считается чужой запиской
    "copy-forgotten": ([swap('        if (to.Any(n => n.Who == role)) return "cc";\n',
                             '        if (to.Any(n => n.Who == role) && !BiteBroken("copy-forgotten")) return "cc";\n')],
                       {"②", "⑨"}),
    # своё объявление печатается телом
    "own-after-everyone": ([swap('        if (IsWrittenBy(row, role)) return "own";\n',
                                 '        if (IsWrittenBy(row, role) && !(row.Broadcast && BiteBroken("own-after-everyone"))) '
                                 'return "own";\n')], {"⑦", "⑨"}),
    # записка без адресата печатается заголовком
    "nobody-as-head": ([swap('        return to.Count > 0 ? "other" : "none";\n',
                             '        return to.Count > 0 || BiteBroken("nobody-as-head") ? "other" : "none";\n')],
                       {"⑤", "⑨"}),
    # таблицы адресатов нет, а строки об этом нет
    "no-table-silent": ([swap('            ? "⚠️ поле адресата не прочитано (таблицы message_addressee в базе нет) — показано всё '
                              'целиком."\n',
                              '            ? BiteBroken("no-table-silent") ? "" : "⚠️ поле адресата не прочитано (таблицы '
                              'message_addressee в базе нет) — показано всё целиком."\n')], {"⑬"}),
    # счёт заголовков в строке «📖» — по телам
    "count-of-bodies": ([swap('$". Заголовками {heads.Count}: ',
                              '$". Заголовками {(BiteBroken("count-of-bodies") ? bodies.Count : heads.Count)}: ')], {"⑧"}),
    # команда «Тело — по номеру» без --db
    "command-without-db": ([swap("Тело — по номеру: python {a.DbQ}{a.DbOption} ",
                                 'Тело — по номеру: python {a.DbQ}{(BiteBroken("command-without-db") ? "" : a.DbOption)} ')],
                           {"⑭"}),
    # первая строка не обрезается
    "head-uncut": ([swap("        if (PyText.Length(first) > HeadChars) first",
                         '        if (PyText.Length(first) > HeadChars && !BiteBroken("head-uncut")) first')], {"⑮"}),
    # имя роли внутри другого слова считается обращением
    "name-inside-word": ([swap("            if (row.Body is string body && NamesRole(body, role)) ",
                               '            if (row.Body is string body && (NamesRole(body, role) || BiteBroken('
                               '"name-inside-word") && body.Contains(role, StringComparison.Ordinal))) ')], {"⑮"}),
    # погасшая critical в заголовке не названа
    "critical-faded": ([swap('            if (row.Priority is "critical" && !state.Burn) urgent',
                             '            if (row.Priority is "critical" && !state.Burn && !BiteBroken("critical-faded")) '
                             'urgent')], {"⑮"}),
    # колонка broadcast спрашивается, даже когда её нет
    "column-required": ([swap('.Any(c => c[1] is "broadcast") ? "broadcast" : "0";\n',
                              '.Any(c => c[1] is "broadcast") || BiteBroken("column-required") ? "broadcast" : "0";\n')],
                        {"⑨", "⑬"}),
    # то же в именованном запросе, которым --ack читает записки
    "notes-column-required": ([("ReadQueries.Feed.cs", "tags, {Broadcast} AS broadcast, substr(",
                                f'tags, {{(Environment.GetEnvironmentVariable("{stand_kit.SWITCH_ENV}") == '
                                '"notes-column-required" ? "broadcast" : Broadcast)} AS broadcast, substr(')], {"⑨"}),
    # ключ фиксируется до того, как собран вывод
    "key-before-text": ([swap("        var (first, second) = Halves(token);\n",
                              "        var (first, second) = Halves(token);\n"
                              '        if (BiteBroken("key-before-text")) conn.Commit();\n')], {"⑱"}),
    # выдачи старше 7 суток не убираются
    "old-batch-kept": ([swap("        conn.Execute(DropOldBatches, a.Role);\n",
                             '        if (!BiteBroken("old-batch-kept")) conn.Execute(DropOldBatches, a.Role);\n')], {"⑳"}),
    # неподтверждённая выдача с тем же верхом не ищется
    "same-top-forgotten": ([swap("        var token = conn.One(UnackedBatch, a.Role, confirmMax)?[0] as string ?? "
                                 "issued?[0] as string;\n",
                                 "        var token = conn.One(UnackedBatch, a.Role, confirmMax)?[0] as string ?? "
                                 "issued?[0] as string;\n"
                                 '        if (BiteBroken("same-top-forgotten")) token = issued?[0] as string;\n')], {"㉑"}),
    # прежняя выдача не ищется вовсе: каждый вызов даёт новый ключ
    "reissue-forgotten": ([swap("        var issued = conn.One(OpenIssue, a.Role, mark);\n",
                                '        var issued = BiteBroken("reissue-forgotten") ? null : conn.One(OpenIssue, a.Role, '
                                "mark);\n"),
                           swap("        if (token is null)\n",
                                '        if (BiteBroken("reissue-forgotten")) token = null;\n        if (token is null)\n'),
                           swap("            conn.Execute(InsertBatch, token,",
                                '            conn.Execute(BiteBroken("reissue-forgotten") ? InsertBatch.Replace("INSERT", '
                                '"INSERT OR REPLACE") : InsertBatch, token,')], {"⑪", "㉑"}),
    # остаток после --limit приписан прежней выдаче, хотя держит его --limit
    "held-always": ([swap("(cut || token == issued[0] as string)",
                          '(cut || BiteBroken("held-always") || token == issued[0] as string)')], {"㉑"}),
    # остаток за выдачей не назван
    "rest-forgotten": ([swap("        var restCount = (long)rest[0]!;\n",
                             '        var restCount = BiteBroken("rest-forgotten") ? 0 : (long)rest[0]!;\n')], {"⑩", "㉑"}),
    # прямой адресат принят за копию
    "to-as-copy": ([swap('        if (to.Contains((role, "to"))) return "to";\n',
                         '        if (to.Contains((role, "to")) && !BiteBroken("to-as-copy")) return "to";\n')],
                   {"①", "⑦", "⑧"}),
    # чужая записка печатается телом
    "other-as-body": ([swap('        var heads = rows.Where(r => kinds[r.Id] is "own" or "other").ToList();\n'
                            '        var bodies = rows.Where(r => kinds[r.Id] is not ("own" or "other")).ToList();\n',
                            '        var heads = rows.Where(r => kinds[r.Id] is "own" || (kinds[r.Id] is "other" '
                            '&& !BiteBroken("other-as-body"))).ToList();\n'
                            "        var bodies = rows.Except(heads).ToList();\n")],
                      {"⑥", "⑧", "⑨", "⑪", "⑫", "⑭", "⑮"}),
    # в заголовке не назван адресат
    "head-without-whom": ([swap('        var whom = to is null ? "" : ',
                                '        var whom = to is null || BiteBroken("head-without-whom") ? "" : ')], {"⑥"}),
    # срочность в шапке тела не печатается
    "body-mark-lost": ([swap("{BodyMark(urgency[row.Id], row.Priority)}",
                             '{(BiteBroken("body-mark-lost") ? "" : BodyMark(urgency[row.Id], row.Priority))}')], {"㉒"}),
}
# Поломка клиента: имя → (образец, замена, случаи)
CLIENT_BREAKS = {
    "client-tag-forgotten": (
        'EVERYONE_TAGS = {"ALL", "CTA"}\n', 'EVERYONE_TAGS = {"CTA"}\n', {"⑨"}),
    "client-name-forgotten": (
        'EVERYONE_NAMES = {"ALL", "ВСЕ", "ВСЕМ"}\n', 'EVERYONE_NAMES = set()\n', {"⑨"}),
    "client-column-forgotten": (
        "        elif (broadcast or EVERYONE_TAGS", "        elif (EVERYONE_TAGS", {"⑨"}),
    "client-copy-forgotten": (
        'kinds[mid] = "to" if "to" in mine else "cc"\n', 'kinds[mid] = "to" if "to" in mine else "other"\n', {"⑨"}),
    "client-nobody-as-head": (
        'kinds[mid] = "other" if mid in names else "none"\n', 'kinds[mid] = "other"\n', {"⑨"}),
    "own-named-as-head": (
        '(kinds or {}).items() if kind == "other"]\n', '(kinds or {}).items() if kind in ("other", "own")]\n', {"⑨"}),
    "heads-not-sent": (
        '"client": client, "heads": heads}\n', '"client": client, "heads": []}\n', {"⑨"}),
    "all-ignored": ("    if args.all:\n", "    if False:\n", {"⑯"}),
    "all-command-without-db": (
        "👉 python {dbq}{_db_part(args.db, None)} ", "👉 python {dbq} ", {"⑯"}),
    "key-before-news": (
        "            print(sync_backoff.reader_line(args.db, role))\n            if line[\"tail\"]:\n"
        "                print(line[\"tail\"])     # вторая половина ключа — последней строкой вывода, как обещает первая\n",
        "            if line[\"tail\"]:\n                print(line[\"tail\"])\n"
        "            print(sync_backoff.reader_line(args.db, role))\n", {"⑰"}),
    "70-without-key-words": (
        '                    notes.append("   ключ подтверждения НЕ выдан — повтори ту же команду")\n',
        "                    pass\n", {"⑱"}),
    "unknown-without-keys": ("ключом: {base}{same}{db_part}\")\n", "ключом: {base}{db_part}\")\n", {"⑲"}),
    "64-without-hint": ('        if code == 64 and cmd == "read-feed":\n', "        if False:\n", {"⑲"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

CASE_NAMES = {
    "①": "записка роли — телом, «вам»",
    "②": "копия роли — телом, «копия»",
    "③": "объявление с колонкой broadcast — телом, «всем»",
    "④": "объявление меткой ALL, меткой CTA и словом «ВСЕМ» в поле — телами, «всем»",
    "⑤": "адресата в поле нет — телом, «адресат не назван»",
    "⑥": "записка другой роли — заголовком, тела нет",
    "⑦": "своя записка и своё объявление — заголовками",
    "⑧": "строка «📖» называет ровно напечатанное",
    "⑨": "--ack называет службе номера чужих заголовков, и только их, — те же, что показала служба",
    "⑩": "--limit считает тела и заголовки вместе",
    "⑪": "перевыдача — тот же ключ и тот же вид",
    "⑫": "выдача из одних заголовков несёт ключ",
    "⑬": "таблицы адресатов нет — всё телами и строка об этом",
    "⑭": "команда «Тело — по номеру» исполнима как напечатана",
    "⑮": "строка заголовка: обрез, «вы названы», «ваша карточка», погасшая critical",
    "⑯": "--all снят — код 2 и готовая команда db-q.py",
    "⑰": "вторая половина ключа — последней строкой, перед ней строка о новом",
    "⑱": "сбой посреди выдачи — код 70, ключа нет ни в выводе, ни в базе",
    "⑲": "исход неизвестен, прежняя служба и нет службы — коды 6, 64, 69 и слова",
    "⑳": "неподтверждённая выдача старше 7 суток — ключ новый",
    "㉑": "--tag, целиком, снова --tag — ключ первой выдачи",
    "㉒": "срочность в шапке тела: горит и погасла",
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


def feed(run, where: Path, db: Path, *extra, **how):
    """Одно обычное чтение: (вызов, разобранный вывод)."""
    r = run.client(where, "--db", db, "--role", READER, *extra, **how)
    return r, View(r.out)


def read(run, tag: str, notes, *extra, sql=()):
    """Свежая база случая с записками и одно обычное чтение: (каталог, база, вызов, разобранный вывод)."""
    where, db = run.base(tag)
    seed_notes(db, notes, sql)
    return where, db, *feed(run, where, db, *extra)


def unacked(db: Path) -> list:
    return [t for t, in stand_kit.read_rows(db, "SELECT token FROM read_batches WHERE acked_at IS NULL ORDER BY token")]


def told(r, view: View, checks, code: int = 0) -> tuple:
    """Исход случая по списку (что проверено, верно ли)."""
    wrong = [name for name, ok in checks if not ok]
    if r.code != code:
        wrong.insert(0, f"код {r.code}, ждали {code}: {(r.err or r.out).strip()[-200:]}")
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


# Записки всех видов; у объявлений назван и адресат — иначе забытый признак «всем» не отличить от «адресат не назван»
EVERY_KIND = [note(1, "OMEGA", to=[READER]), note(2, "OMEGA", to=["KEEL"], cc=[READER]), note(3, "OMEGA", to=["KEEL"]),
              note(4, "OMEGA", to=["KEEL"], tags='["ALL"]'), note(5, "OMEGA", to=["KEEL"], tags='["CTA"]'),
              note(6, "OMEGA", to=["KEEL", "ВСЕМ"]), note(7, "OMEGA"), note(8, READER, to=["KEEL"]),
              note(9, "RUDDER", cc=["OMEGA"]), note(10, "KEEL", to=["OMEGA"])]
WITH_COLUMN = [*EVERY_KIND, note(11, "OMEGA", to=["KEEL"], broadcast=1), note(12, READER, broadcast=1)]


def case_ack_request(run) -> tuple:
    """Подтверждение на подставной службе: запрос клиента, до записи дело не доходит."""
    checks = []
    for tag, notes, sql, foreign, own in (
            ("ack-request", WITH_COLUMN, (), [3, 9, 10], [8, 12]),
            ("ack-no-column", EVERY_KIND, ["ALTER TABLE messages DROP COLUMN broadcast"], [3, 9, 10], [8]),
            ("ack-no-table", WITH_COLUMN, ["DROP TABLE message_addressee"], [], [])):
        where, db, r, v = read(run, tag, notes, sql=sql)
        done = run.client(where, "--db", db, "--role", READER, "--ack", v.key or "нет", kind="fake",
                          FEED_FAKE_REPLY=stand_kit.reply(0, f"[ack] {READER}: 0 → {len(notes)}\n"))
        calls = [c["request"] for c in stand_kit.fake_log(where) if c["argv"] == [stand_kit.WRITE_BODY]]
        got = calls[-1].get("heads") if calls else None
        checks += [(f"{tag}: код 0 ({done.code})", done.code == 0),
                   (f"{tag}: служба показала заголовками {sorted(v.heads)}", sorted(v.heads) == sorted(foreign + own)),
                   (f"{tag}: клиент назвал {got}, ждали {foreign}", got == foreign)]
    return told(r, v, checks)


def case_limit(run) -> tuple:
    _w, _db, r, v = read(run, "limit", MIXED, "--limit", "3")
    return told(r, v, [("показаны записки 1–3", sorted([*v.bodies, *v.heads]) == [1, 2, 3]),
                       ("в первой строке три записки", "[begin-of-batch] 3 нот, #1…#3" in r.out),
                       ("остаток назван", "ещё 3 нот" in r.out)])


def case_reissue(run) -> tuple:
    where, db, _first, was = read(run, "reissue", MIXED)
    r, v = feed(run, where, db)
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
    scripts, home_db = run.home("real")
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


def printed_command(text: str, mark: str, run, where: Path):
    """Команда из строки с пометкой mark, исполненная как напечатана: (слова команды, исход)."""
    line = next((x for x in text.splitlines() if mark in x), "")
    words = shlex.split(line.partition("python ")[2]) or ["нет"]
    if not Path(words[0]).is_file():
        return words, stand_kit.Ran(-1, "", "команды нет")
    return words, stand_kit.run_py(Path(words[0]), words[1:], env=run.env(where), cwd=where)


def case_all(run) -> tuple:
    where, db = run.base("all")
    seed_notes(db, MIXED)
    checks = []
    for mode in ([], ["--to-me"], ["--index"]):
        r, v = feed(run, where, db, "--all", *mode)
        name = " ".join(["--all", *mode])
        checks += [(f"{name}: код 2 ({r.code})", r.code == 2), (f"{name}: отказ", r.out.startswith("⛔ --all снят: "))]
    words, ran = printed_command(r.out, "👉 python ", run, where)
    return told(r, v, [*checks, (f"команда с --db исполнима ({ran.code})",
                                 "--db" in words and ran.code == 0 and "суть записки 1" in ran.out),
                       ("выдачи нет", not unacked(db))], code=2)


NEWS = "📬 с прошлого чтения"


def case_end(run) -> tuple:
    where, db, r, v = read(run, "end", MIXED)
    lines = r.out.rstrip("\n").split("\n")
    news = [i for i, x in enumerate(lines) if x.startswith(NEWS)]
    ends = [i for i, x in enumerate(lines) if x.startswith("[end-of-batch] ")]
    heads = max((i for i, x in enumerate(lines) if x.startswith("  #")), default=len(lines))
    command = f"{run.reader(run.scripts('real'), db)} --ack <первая>-{(v.key or '-').split('-')[1]}"
    with sqlite3.connect(str(db)) as con:
        con.execute("UPDATE read_cursors SET last_read_id = 6 WHERE reader_role = ?", (READER,))
    con.close()
    empty, nothing = feed(run, where, db)
    rest = empty.out.rstrip("\n").split("\n")
    return told(r, v, [("первая строка — с первой половиной", lines[0].startswith("[begin-of-batch] 6 нот, #1…#6")),
                       ("записки → строка о новом → конец", len(news) == len(ends) == 1 and heads < news[0] < ends[0]),
                       ("последняя строка — команда --ack", ends == [len(lines) - 2] and lines[-1] == "  " + command),
                       (f"читать нечего: код {empty.code}, ключа нет", empty.code == 0 and nothing.key is None),
                       ("читать нечего: две строки", len(rest) == 2 and "Нет непрочитанных" in rest[0]
                        and rest[1].startswith(NEWS))])


def case_failure(run) -> tuple:
    _w, db, r, v = read(run, "failure", [note(1, "OMEGA", to=[READER]), note(2, "OMEGA", to=["KEEL"], tags="не JSON")])
    return told(r, v, [("ни строки вывода", r.out == ""), ("ключа в базе нет", unacked(db) == []),
                       ("строка службы", r.err.startswith("тело feed-write: ")),
                       ("слова о ключе", "   ключ подтверждения НЕ выдан — повтори ту же команду" in r.err.splitlines())],
                code=70)


def case_unknown(run) -> tuple:
    """Подставная служба: ответ не разобран · служба прежнего выпуска; и службы нет вовсе."""
    where, db = run.base("unknown")
    again = f'{run.reader(run.scripts("fake"))} --register --tag "T" --limit 7 --db {db.resolve().as_posix()}'
    r, v = feed(run, where, db, "--register", "--tag", "T", "--limit", "7", kind="fake",
                FEED_FAKE_REPLY=stand_kit.reply(0, "ответ оборван\n"))
    old, _v = feed(run, where, db, kind="fake", FEED_FAKE_REPLY=stand_kit.reply(64, "", stand_kit.OLD_SERVICE_64))
    none, _v = feed(run, where, db, kind="none")
    first = (r.err.splitlines() or [""])[0]
    return told(r, v, [("исход неизвестен: та же команда", first == "⛔ исход неизвестен — ключ подтверждения мог быть выдан. "
                        f"Повтори ту же команду — неподтверждённая выдача вернётся с тем же ключом: {again}"),
                       (f"прежняя служба: код 64 ({old.code}), её строка и подсказка", old.code == 64
                        and old.err.startswith(stand_kit.OLD_SERVICE_64) and "служба старше скриптов" in old.err),
                       (f"службы нет: код 69 ({none.code})", none.code == 69
                        and none.err.startswith(stand_kit.NO_SERVICE_START))], code=6)


def case_old_batch(run) -> tuple:
    stale = "aaaaaa-bbbbbb"
    where, db, r, v = read(run, "old-batch", MIXED, sql=[
        f"INSERT INTO read_batches (token, role, last_id, shown_max, issued_at) VALUES ('{stale}', '{READER}', 6, 6, "
        "datetime('now', '-8 days'))"])
    left = unacked(db)
    ack = run.client(where, "--db", db, "--role", READER, "--ack", v.key or "нет")
    return told(r, v, [("ключ новый", v.key not in (None, stale)), (f"в базе только он ({left})", left == [v.key]),
                       (f"--ack принят: {ack.out.strip()}", ack.code == 0 and ack.out == stand_kit.moved_line(READER, 0, 6))])


def case_tag_again(run) -> tuple:
    where, db, first, tagged = read(run, "tag-again", [note(1, "OMEGA", to=["KEEL"]), note(2, "OMEGA", to=[READER], tags='["T"]'),
                                                       note(3, "OMEGA", to=[READER], tags='["T"]')], "--tag", "T", "--limit", "1")
    whole, everything = feed(run, where, db)
    r, v = feed(run, where, db, "--tag", "T", "--limit", "1")
    return told(r, v, [(f"--tag и чтение целиком: коды {first.code} {whole.code}", (first.code, whole.code) == (0, 0)),
                       ("ключи двух выдач разные", None not in (tagged.key, everything.key) and tagged.key != everything.key),
                       ("снова --tag — ключ первой", v.key == tagged.key),
                       ("пропуск назван", "ПОКАЗАНО НЕ ПОДРЯД: записка #1 " in r.out),
                       ("остаток держит --limit, а не прежняя выдача", "УПЁРСЯ В ЛИМИТ (--limit 1)" in r.out
                        and "ПЕРЕВЫДАН" not in r.out)])


def case_body_mark(run) -> tuple:
    _w, _db, r, v = read(run, "body-mark", [note(1, "OMEGA", to=[READER], priority="critical"),
                                            note(2, "OMEGA", to=[READER], priority="critical"), note(3, "OMEGA", to=[READER])],
                         sql=["UPDATE messages SET timestamp = datetime('now', '-1 hours') WHERE id > 1"])
    line = {mid: v.bodies.get(mid, "") + " " for mid in (1, 2, 3)}
    return told(r, v, [("старше 12 часов: снято и возраст", " ⚠️critical·снято: старше 12 ч (" in line[1]),
                       ("моложе: горит", " ⚠️critical · " in line[2]),
                       ("обычная: без пометки", line[3] != " " and "⚠️" not in line[3])])


PARTS = [stand_kit.Part(case, real, func) for case, real, func in (
    ("①", True, case_to), ("②", True, case_cc), ("③", True, case_everyone_column), ("④", True, case_everyone_other),
    ("⑤", True, case_nobody), ("⑥", True, case_foreign), ("⑦", True, case_own), ("⑧", True, case_summary),
    ("⑨", True, case_ack_request), ("⑩", True, case_limit), ("⑪", True, case_reissue), ("⑫", True, case_only_heads),
    ("⑬", True, case_no_table), ("⑭", True, case_command), ("⑮", True, case_head_line), ("⑯", False, case_all),
    ("⑰", True, case_end), ("⑱", True, case_failure), ("⑲", False, case_unknown), ("⑳", True, case_old_batch),
    ("㉑", True, case_tag_again), ("㉒", True, case_body_mark))]


def refuse(why) -> None:
    mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {why}. Это не «провал» и не «принята».")


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка обычного чтения ленты: своё телами, остальное заголовками")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: обычное чтение {CLIENT} (копии из {stand_kit.SCRIPTS}), подкоманда read-feed тела "
          f"{stand_kit.WRITE_BODY} службы")
    try:
        edits = stand_kit.anchored_service(SWITCH_EDITS, SERVICE_BREAKS)
        texts = {name: stand_kit.anchored_client(name, CLIENT_BREAKS) for name in CLIENT_BREAKS}
    except stand_kit.Refused as e:
        refuse(e)
    print(f"   образцы поломок: {len(edits)} правок службы и {len(texts)} правок клиента — каждый найден ровно один раз")
    exe, why = stand_kit.find_real_service()
    if exe is None:
        refuse(f"{why}. Приёмка службу не собирает: сборка — python scripts/mezo_wall.py build")
    stand = stand_kit.Stand(mezo_stand.new("bite-feed-narrow-view-"), exe)
    try:
        stand.build_base()
    except stand_kit.Refused as e:
        refuse(e)

    clean = stand_kit.Run(stand, "clean", {}, exe)
    results = {p.case: stand_kit.run_part(p, clean) for p in PARTS}
    for case, (state, detail) in results.items():
        print(f"{'✅' if state == 'pass' else '🔴'} {case} {CASE_NAMES[case]}\n   {stand_kit.plain(detail)}")
    print()

    # Копия службы со всеми поломками — одна сборка; без переключателя она обязана вести себя как чистая
    copy_exe, strayed = None, []
    if any(name in SERVICE_BREAKS for name in names):
        try:
            copy_exe = mezo_stand.build_broken_service(stand_kit.SCRIPTS / CLIENT, edits, stand.root / "runs" / "copy")
        except mezo_stand.BrokenServiceRefused as e:
            refuse(f"копия службы с нарочными поломками не построена: {stand_kit.plain(e)[:300]}")
        control = stand_kit.Run(stand, "control", {}, copy_exe, exe_is_copy=True)
        for p in PARTS:
            state, detail = stand_kit.run_part(p, control) if p.real else ("pass", "")
            if state != "pass":
                strayed.append(p.case)
                print(f"🔴 контроль: копия с поломками без переключателя провалила {p.case} — {stand_kit.plain(detail)}")

    caught = 0
    for name in names:
        in_service = name in SERVICE_BREAKS
        expected = SERVICE_BREAKS[name][1] if in_service else CLIENT_BREAKS[name][2]
        run = (stand_kit.Run(stand, f"break-{name}", {}, copy_exe, exe_is_copy=True, switch=name) if in_service
               else stand_kit.Run(stand, f"break-{name}", {CLIENT: texts[name]}, exe))
        # случаи без настоящей службы поломка службы задеть не может
        broken = {p.case: stand_kit.run_part(p, run) for p in PARTS if p.real or not in_service}
        red = {case for case, (state, _d) in broken.items() if state != "pass"}
        caught += red == expected
        print(f"{'✅' if red == expected else '🔴'} нарочная поломка «{name}»: провалились "
              f"{' '.join(sorted(red)) or 'никто'} · ждали ровно {' '.join(sorted(expected))}")
        if red != expected:
            for case in sorted(red | expected):
                print(f"   {case}: {stand_kit.plain(broken[case][1])}")

    failed = [case for case, (state, _d) in results.items() if state != "pass"]
    good = not failed and not strayed and caught == len(names)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено {len(PARTS) - len(failed)} из {len(PARTS)}"
          + (f", провалено {' '.join(failed)}" if failed else "")
          + (f" · контроль копии с поломками провалил {' '.join(strayed)}" if strayed else "")
          + f" · нарочных поломок провалили ровно свои случаи {caught} из {len(names)}")
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
