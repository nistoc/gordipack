#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-card-turn.py — приёмка «чей ход следующий» и «новое на твоих карточках».

    python vnext/prototype/bite-card-turn.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-card-turn.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Расчёт службы vnext/service/GordiWall/CardsTurn.cs — через клиентов: backlog.py (list, show, news, ключ --turn у
comment и status), write-message.py (строки «погашено») и role-brief.py (раздел сводки). База, копии scripts и прогоны —
устройством bite-card-close-answer.py; события и записки сажаются прямо в базу случая с названными часами. Живой базы
приёмка не касается. Настоящей службы нет — отказ, код 2: судить нечем.

Случаи — в CASE_NAMES (строка итога на каждый), нарочные поломки и случаи, которые каждая обязана провалить, —
в SERVICE_BREAKS и CLIENT_BREAKS. Поломки службы вложены в ОДНУ копию исходников и включаются переменной среды
BITE_CARD_TURN_BREAK; без неё копия обязана пройти все случаи (контроль). Поломки клиентов — заменой в копии scripts.

⚖️ ГРАНИЦЫ: show требовал столбца reviewer и до этой работы, поэтому случай базы без столбца (㉑) его не зовёт; холостой
прогон и предел ожидания подсказки у write-message.py не проверяются.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import shutil
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand  # noqa: E402
import mezo_wall  # noqa: E402

kit = importlib.import_module("bite-card-close-answer")   # база, копии scripts и среда случая — одним устройством
SWITCH_ENV = "BITE_CARD_TURN_BREAK"
kit.SWITCH_ENV = SWITCH_ENV
kit.DROP_ENV = kit.DROP_ENV | {SWITCH_ENV}
OWNER, OTHER, THIRD = kit.OWNER, kit.OTHER, kit.THIRD      # ALPHA — хозяин карточек, BETA и GAMMA — другие роли
ANYONE = f"любая роль, кроме {OWNER}"
UNOWNED = "любая роль (хозяина у карточки нет)"

NOTHING_NEW = "🆕 нового на твоих карточках нет (окно 30 суток)"
NEW_HEAD = "🆕 НОВОЕ НА ТВОИХ КАРТОЧКАХ: "
MY_TURNS = "🫱 ХОД ТВОЙ НА ЧУЖИХ КАРТОЧКАХ: "
GONE = "👁 погашено «новое» на карточке"
NO_NOTES = "записки не посчитаны: таблиц записок в базе нет"
NOT_BUILT = "раздел не построен: "
TURN_LOST = "ход НЕ передан: служба прежнего выпуска"
NOT_COUNTED = "запись состоялась, а ход и погашенное не посчитаны"

# Тело службы случаев ⑮ и ⑳: записку пишет настоящая служба, прочее отвечает отказом
HALF_BODY = '''# -*- coding: utf-8 -*-
import json, os, subprocess, sys
if sys.argv[1] == "feed-write":
    sys.exit(subprocess.run([*json.loads(os.environ["TURN_REAL_SERVICE"]), *sys.argv[1:]]).returncode)
sys.stderr.buffer.write("нарочный отказ приёмки\\n".encode("utf-8"))
sys.exit(70)
'''

# Читает базу и у подставной службы настоящая
FAKE_READ = "import subprocess, sys\nsys.exit(subprocess.run([{exe!r}, 'read']).returncode)\n"

# Служба прежнего выпуска: комментарий записала, ключа --turn не знает и о нём молчит
OLD_BODY = '''# -*- coding: utf-8 -*-
import sys
sys.stdout.buffer.write("✅ комментарий добавлен\\n".encode("utf-8"))
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ: имя → (файл, образец, замена, случаи) ══════════════════════════════════════════════
TURN = "CardsTurn.cs"
SWITCH_HELPER = (
    TURN, "    private static string Text(object? value)",
    "    private static bool BiteBroken(string name) =>\n"
    f"        Environment.GetEnvironmentVariable(\"{SWITCH_ENV}\") == name;\n\n"
    "    private static string Text(object? value)")
SERVICE_BREAKS = {
    "reviewer-guessed": (
        TURN, ": AnyBut(card.Owner),\n", ": BiteBroken(\"reviewer-guessed\") ? card.Owner : AnyBut(card.Owner),\n",
        {"①", "㉑"}),
    "unowned-blank": (
        TURN, "PyText.Upper(owner) : NoOwner", "PyText.Upper(owner) : BiteBroken(\"unowned-blank\") ? \"\" : NoOwner", {"①"}),
    "unowned-excluded": (
        TURN, "=> owner == NoOwner ? NoOwner", "=> owner == NoOwner && !BiteBroken(\"unowned-excluded\") ? NoOwner", {"①"}),
    "claim-never-expires": (
        TURN, "            if (until is null || ", "            if (BiteBroken(\"claim-never-expires\") || until is null || ", {"②"}),
    "release-not-returned": (
        TURN, "Go(state == \"in_review\" && ", "Go(!BiteBroken(\"release-not-returned\") && state == \"in_review\" && ", {"③"}),
    "accepted-keeps-turn": (
        TURN, "                    Go(owner, $\"принято (",
        "                    Go(BiteBroken(\"accepted-keeps-turn\") ? e.Actor : owner, $\"принято (", {"④"}),
    "comment-keeps-turn": (
        TURN, "if ((e.Type == \"comment\" || passed) &&",
        "if (((e.Type == \"comment\" && !BiteBroken(\"comment-keeps-turn\")) || passed || BiteBroken(\"any-event-returns\")) &&",
        {"⑤"}),
    "any-event-returns": (None, None, None, {"⑥"}),        # живёт в замене comment-keeps-turn: одно место кода
    "turn-returned-by-any": (
        TURN, "(e.Actor == turn.Who || ", "(e.Actor == turn.Who || (passed && BiteBroken(\"turn-returned-by-any\")) || ", {"⑦"}),
    "turn-tied-to-claim": (
        TURN, "                    holder = until = null;\n                    Go(pass.Groups[1].Value, ",
        "                    if (!BiteBroken(\"turn-tied-to-claim\") || pass.Groups[1].Value != holder) holder = until = null;\n"
        "                    Go(pass.Groups[1].Value, ", {"⑦"}),
    "journal-over-state": (
        TURN, "        if (state != card.Status && ", "        if (!BiteBroken(\"journal-over-state\") && state != card.Status && ",
        {"⑧"}),
    "reader-not-named": (
        TURN, "{(who == reader ? ", "{(who == reader && !BiteBroken(\"reader-not-named\") ? ", {"⑨"}),
    "status-turn-lost": (
        "BacklogWriteBody.Status.cs", "        if (turn is not null) Event(",
        "        if (turn is not null && Environment.GetEnvironmentVariable(\"" + SWITCH_ENV + "\") != \"status-turn-lost\") Event(",
        {"⑩"}),
    "any-word-accepted": (
        TURN, "        if (!turns._alive.Contains(to))\n",
        "        if (!turns._alive.Contains(to) && !BiteBroken(\"any-word-accepted\"))\n", {"⑪"}),
    "turn-in-second-transaction": (
        "BacklogWriteBody.Edit.cs", "        if (turn is not null) Event(",
        "        if (Environment.GetEnvironmentVariable(\"" + SWITCH_ENV + "\") == \"turn-in-second-transaction\") cards.Commit();\n"
        "        if (turn is not null) Event(", {"⑫"}),
    "window-ignored": (
        TURN, "$\"-{NoteDays} days\"", "BiteBroken(\"window-ignored\") ? \"-3000 days\" : $\"-{NoteDays} days\"", {"⑬"}),
    "announcement-counted": (
        TURN, "|| !toAll.Contains(n.Id)", "|| BiteBroken(\"announcement-counted\") || !toAll.Contains(n.Id)", {"⑬"}),
    "bare-number-counted": (
        TURN, "        CardRefs.Matches(text)",
        "        (BiteBroken(\"bare-number-counted\") ? new Regex(@\"#(?<n>[0-9]{1,5})\\b\") : CardRefs).Matches(text)", {"⑭"}),
    "rest-not-counted": (
        TURN, "        if (gone.Count > Shown) ", "        if (gone.Count > Shown && !BiteBroken(\"rest-not-counted\")) ", {"⑰"}),
    "late-entry-lost": (
        TURN, "e.Id <= last || e.Actor != actor)", "e.Id <= last || (e.Actor != actor && !BiteBroken(\"late-entry-lost\")))", {"⑰"}),
    "fast-not-told": (
        TURN, "is >= 0 and < FastSeconds)", "is >= 0 and < FastSeconds && !BiteBroken(\"fast-not-told\"))", {"⑱"}),
    "quench-silent": (
        TURN, "        if (gone.Count == 0) return;\n", "        if (gone.Count == 0 || BiteBroken(\"quench-silent\")) return;\n",
        {"⑰", "⑱", "⑲", "㉑"}),
    "missing-notes-silent": (
        TURN, "        if (notes is null) io.Print(", "        if (notes is null && !BiteBroken(\"missing-notes-silent\")) io.Print(",
        {"㉑"}),
    "failure-after-write": (
        TURN, "        catch (Exception e)     // любой сбой",
        "        catch (Exception e) when (!BiteBroken(\"failure-after-write\"))     // любой сбой", {"㉒"}),
}
CLIENT_BREAKS = {
    "brief-refusal-hidden": (
        "role-brief.py", "чужие карточки с твоим ходом: раздел не построен: {e}\")\n",
        "чужие карточки с твоим ходом: нет\")\n", {"⑮"}),
    "brief-section-below": (
        "role-brief.py", "    section(\"новое на твоих карточках\", news, out)\n    section(\"тебя ждут\", waiting_on_you, out)\n",
        "    section(\"тебя ждут\", waiting_on_you, out)\n    section(\"новое на твоих карточках\", news, out)\n", {"⑯"}),
    "quench-below-ok": (
        "write-message.py", "    if msg_id is not None and not dry:\n        _print_quenched(db_path, msg_id, args.body)\n",
        "    if msg_id is not None and not dry:\n"
        "        import atexit\n        atexit.register(_print_quenched, db_path, msg_id, args.body)\n", {"⑲", "⑳"}),
    "note-refusal-hidden": (
        "write-message.py", "        print(f\"что погашено — не посчитано: ", "        (lambda _line: None)(f\"что погашено — не посчитано: ",
        {"⑳"}),
    "old-service-silent": (
        "backlog.py", "    if code == 0 and \"\\n   ход: \" not in out ", "    if False and code == 0 and \"\\n   ход: \" not in out ", {"㉓"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

CASE_NAMES = {
    "①": "состояния: открыта — у хозяина; на приёмке — у приёмщика или «любая роль, кроме хозяина»; ждёт слова — у владельца; "
         "заблокирована — «неизвестно» и причина; заморожена и закрыта — хода нет; хозяина нет — у любой роли",
    "②": "взятие: до срока ход у взявшей; срок вышел — туда, куда велит состояние, «истекло без итога»",
    "③": "снятие взятия: по состоянию, а на приёмке чужой рукой — к хозяину",
    "④": "«принято» — ход у хозяина, осталось закрыть",
    "⑤": "комментарий приёмщика возвращает ход хозяину; с живым взятием и от посторонней роли — нет",
    "⑥": "критерий, набор, название и ответ о событиях ход не переводят",
    "⑦": "передача хода держится до записи названной роли, взятия или смены состояния; чужая запись и срок прежнего взятия её "
         "не снимают",
    "⑧": "состояние карточки, о котором нет события, главнее журнала",
    "⑨": "comment --turn: два события, «ход: BETA» хозяину, «ход: BETA (ты)» и отдельный раздел — BETA; ответ возвращает ход",
    "⑩": "status in_progress --turn — событие turn той же командой",
    "⑪": "--turn на чужое слово, себя, владельца и на карточке без хода — отказ с подсказкой, база та же",
    "⑫": "событие turn не легло — не лёг и комментарий",
    "⑬": "новое — чужие события и записки после последнего следа хозяина; свой след, срок 30 суток, объявление всем и закрытая "
         "карточка в счёт не идут",
    "⑭": "номер карточки в записке: общие примеры с проверкой ссылок",
    "⑮": "«нового нет» и «не посчитано» — разные строки: у news и у сводки роли",
    "⑯": "сводка роли: новое, затем ход на чужих — выше «тебя ждут»",
    "⑰": "comment и status печатают, что погашено: пять строк и остаток числом; запись, пришедшая вместе с ответом, названа",
    "⑱": "погашено раньше трёх минут — вопрос, ответ ли это",
    "⑲": "write-message.py: погашенное — выше подтверждения, «OK #» — третья строка с конца",
    "⑳": "write-message.py: расчёт отказал — записка отправлена, код 0, «не посчитано» сказано",
    "㉑": "база без таблиц записок и без столбца reviewer: события считаются, о записках сказано",
    "㉒": "расчёт после записи сорвался — комментарий на месте, код 0, сказано, что ход не посчитан",
    "㉓": "служба прежнего выпуска ключа --turn не знает — клиент говорит, что ход не передан",
}


# ═══ ПОСАДКА В БАЗУ СЛУЧАЯ ═══════════════════════════════════════════════════════════════════════════════════
case_start = datetime.now(timezone.utc)      # час отсчёта — начало случая: посадка и сверка не расходятся на границе часа


def at(minutes: float) -> str:
    """Час столько минут до начала случая; отрицательное — после него."""
    return (case_start - timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")


def ev(minutes: float, role: str, kind: str, body: str = "", to: str | None = None) -> tuple:
    return at(minutes), role, kind, to, body


def claim(minutes: float, role: str, until: float) -> tuple:
    return ev(minutes, role, "claim", f"до {at(until)} UTC · проба")


def card(db: Path, title: str, *events, status: str = "open", reviewer=None, reason=None, owner: str = OWNER,
         body: str = "тело пробы") -> int:
    """Карточка, заведённая хозяином двое суток назад, и её журнал."""
    cid = kit.write_rows(db, "INSERT INTO backlog (role, title, body_md, done_when, status, blocked_reason, reviewer, "
                             "created_by, created_at, updated_at) VALUES (?, ?, ?, 'критерий', ?, ?, ?, ?, ?, ?)",
                         owner, title, body, status, reason, reviewer, owner, at(2880), at(7))
    for when, role, kind, to, text in (ev(2880, owner, "created", title, "open"), *events):
        kit.write_rows(db, "INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, to_status, body_md) "
                           "VALUES (?, ?, ?, ?, ?, ?)", cid, when, role, kind, to, text)
    return cid


def note(db: Path, minutes: float, role: str, body: str, *, broadcast: int = 0) -> int:
    return kit.write_rows(db, "INSERT INTO messages (writer_role, timestamp, body_md, broadcast) VALUES (?, ?, ?, ?)",
                          role, at(minutes), body, broadcast)


# ═══ ПРОГОН И СУД ═══════════════════════════════════════════════════════════════════════════════════════════
def told(checks: list, *runs) -> tuple:
    """(True / False, подробность): checks — [(что, верно ли)]; при провале — концы вывода программ."""
    bad = [name for name, ok in checks if not ok]
    if not bad:
        return True, f"сверено {len(checks)}: " + "; ".join(name for name, _ok in checks)[:300]
    return False, "не сошлось: " + "; ".join(bad) + "".join(kit.tail(r) for r in runs)


def turns(run, where: Path, db: Path) -> dict:
    """«ход: …» у каждой карточки хозяина из list — номер → чей."""
    r = run.backlog(where, db, "list", "--role", OWNER, "--status", "all")
    found = (re.match(r"  \S*#(\d+) .*· ход: (.+)$", line) for line in r.out.splitlines())
    return {int(m[1]): m[2].removesuffix(" (ты)") for m in found if m}


def turn_line(run, where: Path, db: Path, cid: int, reader: str = "") -> str:
    r = run.backlog(where, db, "show", cid, **({"MEZO_ROLE": reader} if reader else {}))
    return next((x for x in r.out.splitlines() if x.startswith("ход: ")), f"строки нет, код {r.code}")


def table(run, tag: str, rows: list) -> tuple:
    """Строка: название · чей ход по list · слова события по show (None — не сверять) · карточка (события и поля).
    Карточку без хозяина list не покажет: он спрашивает роль. Её ход судим по show."""
    where, db = run.base(tag)
    cards = [(name, who, what, card(db, name, *events, **fields)) for name, who, what, events, fields in rows]
    seen, checks = turns(run, where, db), []
    for name, who, what, cid in cards:
        if who != UNOWNED:
            checks.append((f"{name}: {seen.get(cid)}" + ("" if seen.get(cid) == who else f", ждали {who}"), seen.get(cid) == who))
        if what is not None:
            line = turn_line(run, where, db, cid)
            checks.append((f"«{line}»", line.startswith(f"ход: {who}, {what}")))
    return told(checks)


SENT = ev(300, OWNER, "status_change", "сдала", "in_review")
ON_REVIEW = {"status": "in_review", "reviewer": OTHER}


def case_states(run) -> tuple:
    def moved(state: str) -> list:
        return [ev(300, OWNER, "status_change", "причина пробы", state)]
    return table(run, "states", [
        ("заведена", OWNER, f"заведена, с {at(2880)[:13]}", [], {}),
        ("на приёмке", OTHER, "сдана на приёмку, с ", [SENT], ON_REVIEW),
        ("приёмщик не назван", ANYONE, None, [SENT], {"status": "in_review"}),
        ("приёмщик словами", ANYONE, "сдана на приёмку, приёмщик словами: «любая, не писавшая»", [SENT],
         {"status": "in_review", "reviewer": "любая, не писавшая"}),
        ("ждёт слова", "владелец", "ждёт слова владельца", [*moved("awaiting_word"), ev(200, OTHER, "comment", "и я жду")],
         {"status": "awaiting_word"}),
        ("заблокирована", "неизвестно", "заблокирована: «жду BETA»", moved("blocked"), {"status": "blocked", "reason": "жду BETA"}),
        ("заморожена", "нет", None, moved("frozen"), {"status": "frozen"}),
        ("закрыта", "нет", None, [*moved("done"), claim(200, OTHER, -60)], {"status": "done"}),
        ("хозяина нет", UNOWNED, "заведена, с ", [], {"owner": ""}),
        ("хозяина нет, на приёмке", UNOWNED, "сдана на приёмку", [SENT], {"status": "in_review", "owner": ""}),
    ])


def case_claim(run) -> tuple:
    return table(run, "claim", [
        ("взята", OTHER, "взятие до ", [claim(30, OTHER, -60)], {"status": "in_progress"}),
        ("взята, переведена в работу", OTHER, None,
         [claim(30, OTHER, -60), ev(20, OTHER, "status_change", "", "in_progress")], {"status": "in_progress"}),
        ("истекло", OWNER, f"взятие {OTHER} истекло без итога, с {at(100)[:13]}", [claim(200, OTHER, 100)], {}),
        ("истекло на приёмке", OTHER, f"взятие {OTHER} истекло без итога", [SENT, claim(200, OTHER, 100)], ON_REVIEW),
        ("истекло у хозяина", OWNER, f"взятие {OWNER} истекло без итога", [claim(200, OWNER, 100)], {}),
    ])


def case_release(run) -> tuple:
    return table(run, "release", [
        ("снято", OWNER, f"взятие снято ({OTHER})", [claim(60, OTHER, -60), ev(50, OTHER, "claim_release", "сделано")], {}),
        ("снято на приёмке", OWNER, f"взятие снято ({OTHER})",
         [SENT, claim(60, OTHER, -60), ev(50, OTHER, "claim_release", "проверила")], ON_REVIEW),
        ("снято после срока", OWNER, f"взятие снято ({OTHER})",
         [claim(200, OTHER, 100), ev(50, OTHER, "claim_release", "сделано")], {}),
    ])


def case_accepted(run) -> tuple:
    return table(run, "accepted", [
        ("принято", OWNER, f"принято ({OTHER}), осталось закрыть", [SENT, ev(50, OTHER, "accepted", "claimed: no")], ON_REVIEW)])


def case_comment(run) -> tuple:
    return table(run, "comment", [
        ("ответил приёмщик", OWNER, f"ответила {OTHER}", [SENT, ev(50, OTHER, "comment", "две правки")], ON_REVIEW),
        ("приёмщик взял и пишет", OTHER, "взятие до ", [SENT, claim(60, OTHER, -60), ev(50, OTHER, "comment", "смотрю")], ON_REVIEW),
        ("пишет посторонняя", OTHER, "сдана на приёмку", [SENT, ev(50, THIRD, "comment", "и я видела")], ON_REVIEW),
        ("приёмщик не назван, ответила роль", OWNER, None, [SENT, ev(50, THIRD, "comment", "проверила")], {"status": "in_review"}),
    ])


def case_quiet_events(run) -> tuple:
    return table(run, "quiet", [
        (kind, OTHER, None, [SENT, ev(50, OTHER, kind, "проба")], ON_REVIEW)
        for kind in ("criterion_set", "retrack", "retitle", "events_answer")])


def case_passed(run) -> tuple:
    passed = ev(100, OWNER, "turn", f"ход: {OTHER} (прежде: {OWNER})")
    return table(run, "passed", [
        ("передан", OTHER, f"передала {OWNER}", [passed], {}),
        ("пишет третья", OTHER, f"передала {OWNER}", [passed, ev(50, THIRD, "comment", "мимо")], {}),
        ("названная поправила критерий", OWNER, f"ответила {OTHER}", [passed, ev(50, OTHER, "criterion_set", "точнее")], {}),
        ("взяла третья", THIRD, None, [passed, claim(50, THIRD, -60)], {}),
        ("передан взявшей, срок взятия вышел", OTHER, f"передала {OWNER}", [claim(200, OTHER, 90), passed], {}),
        ("передан взявшей, она ответила", OWNER, f"ответила {OTHER}", [claim(200, OTHER, -60), passed, ev(50, OTHER, "comment", "вот")],
         {}),
        ("сменилось состояние", "владелец", None, [passed, ev(50, OWNER, "status_change", "вопрос", "awaiting_word")],
         {"status": "awaiting_word"}),
    ])


def case_state_first(run) -> tuple:
    return table(run, "state-first", [
        ("взятие без события о состоянии", OWNER, "заведена", [], {"status": "in_progress"}),
        ("ждёт слова без события", "владелец", "ждёт слова владельца, события об этом нет", [], {"status": "awaiting_word"}),
    ])


def journal(db: Path, cid: int) -> list:
    return kit.read_rows(db, "SELECT event_type, body_md FROM backlog_events WHERE backlog_id = ? AND event_type <> 'created' "
                             "ORDER BY id", cid)


def case_turn_by_comment(run) -> tuple:
    where, db = run.base("turn-comment")
    cid = card(db, "прошу принять")
    r = run.backlog(where, db, "comment", cid, "--actor", OWNER, "--turn", OTHER.lower(), "--body", "прими")
    got = journal(db, cid)
    mine, hers = turn_line(run, where, db, cid, OWNER), turn_line(run, where, db, cid, OTHER)
    history = run.backlog(where, db, "show", cid).out
    listed = run.backlog(where, db, "list", "--role", OTHER).out
    back = run.backlog(where, db, "comment", cid, "--actor", OTHER, "--body", "приняла")
    checks = [("код 0", r.code == 0),
              ("события", got == [("comment", "прими"), ("turn", f"ход: {OTHER} (прежде: {OWNER})")]),
              ("подтверждение называет ход", f"   ход: {OTHER}, передала {OWNER}, с " in r.out),
              (f"хозяину «{mine}»", mine.startswith(f"ход: {OTHER}, передала {OWNER}")),
              (f"названной «{hers}»", hers.startswith(f"ход: {OTHER} (ты), передала {OWNER}")),
              ("в истории show словами", f"] передала ход: {OTHER}" in history),
              ("раздел в list названной", MY_TURNS + "1" in listed and f"   карточка #{cid} [{OWNER}] прошу принять — ход: " in listed),
              ("ответ вернул ход", f"   ход: {OWNER}, ответила {OTHER}, с " in back.out),
              ("о прежней службе не сказано", TURN_LOST not in r.err)]
    return told(checks, r, back)


def case_turn_by_status(run) -> tuple:
    where, db = run.base("turn-status")
    cid = card(db, "передаю работу")
    r = run.backlog(where, db, "status", cid, "in_progress", "--actor", OWNER, "--turn", THIRD, "--note", "дальше ты")
    kinds = [kind for kind, _body in journal(db, cid)]
    return told([("код 0", r.code == 0), (f"события {kinds}", kinds == ["status_change", "turn"]),
                 ("подтверждение называет ход", f"   ход: {THIRD}, передала {OWNER}, с " in r.out)], r)


def case_turn_refused(run) -> tuple:
    where, db = run.base("turn-refused")
    cards = {state: card(db, state, status=state) for state in ("open", "done", "frozen", "awaiting_word")}
    alive = f"живые роли: {OWNER} · {OTHER} · {THIRD}"
    checks, last = [], None
    for state, new, name, words in (("open", None, "NOBODY", alive), ("open", None, OWNER, "claim"),
                                    ("open", None, "владелец", "awaiting_word --actor"), ("done", None, OTHER, "ход: нет"),
                                    ("frozen", None, OTHER, "ход: нет"), ("awaiting_word", None, OTHER, "ход: владелец"),
                                    ("open", "in_review", OTHER, f"--reviewer {OTHER}"), ("open", "dropped", OTHER, "ход: нет")):
        what = ["status", cards[state], new, "--note", "проба"] if new else ["comment", cards[state], "--body", "проба"]
        before = kit.fingerprint(db)
        r = run.backlog(where, db, *what, "--actor", OWNER, "--turn", name)
        good = r.code == 1 and words in r.err and kit.unchanged(db, before)
        checks.append((f"{new or 'comment'} на {state} --turn {name}: код {r.code}, «{words}» {kit.said(words in r.err)}", good))
        last = last if good else r
    return told(checks, *([last] if last else []))


def case_one_transaction(run) -> tuple:
    where, db = run.base("turn-atomic")
    cid = card(db, "передача сорвётся")
    kit.write_rows(db, "CREATE TRIGGER no_turn BEFORE INSERT ON backlog_events WHEN NEW.event_type = 'turn' "
                       "BEGIN SELECT RAISE(ABORT, 'нарочный отказ'); END")
    r = run.backlog(where, db, "comment", cid, "--actor", OWNER, "--turn", OTHER, "--body", "прими")
    return told([(f"код {r.code}, не 0", r.code != 0), ("комментария нет", journal(db, cid) == [])], r)


def case_news(run) -> tuple:
    where, db = run.base("news")
    told_card = card(db, "есть чужой комментарий", ev(120, OWNER, "comment", "спросила"), ev(60, OTHER, "comment", "ответ  про срок"))
    noted = card(db, "есть чужая записка", ev(70, OTHER, "comment", "раньше"))
    first = note(db, 50, OTHER, f"по карточке #{noted} всё готово")
    seen_note = card(db, "хозяин ответил запиской", ev(60, OTHER, "comment", "вопрос"))
    note(db, 30, OWNER, f"карточка #{seen_note}: видела")
    card(db, "хозяин ответил на карточке", ev(60, OTHER, "comment", "вопрос"), ev(30, OWNER, "claim_release", "сделано"))
    archived = card(db, "свой след в архиве", ev(100000, OTHER, "comment", "давний вопрос"))
    kit.write_rows(db, "INSERT INTO messages_archive (id, writer_role, timestamp, body_md, moved_by, rule) "
                       "VALUES (90001, ?, ?, ?, 'проба', 'проба')", OWNER, at(90000), f"карточка #{archived}: видела")
    old, loud = card(db, "записка старше срока"), card(db, "объявление всем")
    kit.write_rows(db, "UPDATE backlog_events SET at = ? WHERE backlog_id = ?", at(90000), old)
    note(db, 60 * 24 * 40, OTHER, f"карточка #{old} когда-то")
    note(db, 40, OTHER, f"всем: карточка #{loud}", broadcast=1)
    card(db, "закрыта", ev(60, OWNER, "status_change", "готово", "done"), ev(50, OTHER, "comment", "спасибо"), status="done")
    card(db, "без чужих записей")
    r = run.backlog(where, db, "news", "--role", OWNER)
    lines = [x for x in r.out.splitlines() if x.startswith("   карточка #")]
    want = [f"   карточка #{noted} есть чужая записка — записка #{first} ({OTHER}, {at(50)[:10]}) и ещё 1",
            f"   карточка #{told_card} есть чужой комментарий — {OTHER}: комментарий, {at(60)[:13]}"]
    return told([("код 0", r.code == 0), ("в заголовке 2", f"{NEW_HEAD}2 (" in r.out), (f"строк {len(lines)}", len(lines) == 2),
                 ("записка и счёт остальных", lines[:1] == want[:1]),
                 ("комментарий с текстом", len(lines) == 2 and lines[1].startswith(want[1]) and "«ответ про срок»" in lines[1])], r)


# Общие примеры с проверкой ссылок: текст · какие карточки засчитаны · какие номера проверка зовёт неразрешимыми.
# «карточка 5» — названное расхождение: проверка знака «#» не требует, счёт — требует
REF_EXAMPLES = [
    ("карточка #{a}", "a", ""), ("в карточке #{a} и карточку #{b}", "ab", ""), ("карточки #{a} · #{b}", "ab", ""),
    ("карточки #{a}, #{b} и #{c} — все", "abc", ""), ("#{a} готова", "", "a"), ("записка #{a}", "", ""),
    ("карточка ядра #{a}", "", "a"), ("карточка {a}", "", ""), ("пример: `карточка #{a}`", "a", ""),
]


def case_refs(run) -> tuple:
    where, db = run.base("refs")
    with mock.patch.dict(os.environ, MEZO_CONTAINER=str(where)):     # базу контура проверка ссылок ищет уже при подключении
        dangling = importlib.import_module("check-dangling-refs")
    want, checks = {}, []
    for text, counted, unresolved in REF_EXAMPLES:
        ids = {name: card(db, f"пример {name}") for name in "abc"}
        body = text.format(**ids)
        note(db, 30, OTHER, body)
        want[text] = ({ids[n] for n in counted}, set(ids.values()))
        found = [ref for _line, _col, ref, _around in dangling.find(body)]
        checks.append((f"проверка ссылок, «{text}»: {found}", found == [f"#{ids[n]}" for n in unresolved]))
    r = run.backlog(where, db, "news", "--role", OWNER, "--full")
    listed = {int(x) for x in re.findall(r"^   карточка #(\d+) ", r.out, re.M)}
    for text, (counted, own) in want.items():
        checks.append((f"счёт, «{text}»", listed & own == counted))
    return told(checks, r)


def role_brief(run, where: Path, db: Path, scripts: Path, role: str = OWNER):
    return kit.run_py(scripts / "role-brief.py", ["--db", db, "--role", role], env=run.env(where), cwd=where)


def fake_service(run, where: Path, body: str) -> None:
    """Подставная служба случая: тело — body, а чтение базы — настоящее."""
    (where / "body").write_text(body, encoding="utf-8")
    (where / "read").write_text(FAKE_READ.format(exe=str(run.exe)), encoding="utf-8")


def case_nothing_or_refusal(run) -> tuple:
    where, db = run.base("nothing")
    card(db, "тихая карточка")
    calm = run.backlog(where, db, "news", "--role", OWNER)
    calm_brief = role_brief(run, where, db, run.scripts("real"))
    stranger = run.backlog(where, db, "news", "--role", "NOBODY")
    alone = run.root / "scripts-no-service"            # копия scripts, у которой службы нет нигде
    if not alone.is_dir():
        kit.copy_scripts(alone, run.broken)
    dead = kit.run_py(alone / kit.CLIENT, ["--db", db, "news", "--role", OWNER], env=run.env(where), cwd=where)
    dead_brief = role_brief(run, where, db, alone)
    fake_service(run, where, HALF_BODY)
    half_brief = role_brief(run, where, db, run.scripts("fake"))
    return told([("нового нет — своя строка", calm.code == 0 and NOTHING_NEW in calm.out.splitlines()),
                 ("та же строка в сводке", NOTHING_NEW in calm_brief.out.splitlines()),
                 ("незнакомая роль названа", "роли «NOBODY» в базе нет" in stranger.out and "в базе нет" not in calm.out),
                 (f"службы нет — код {dead.code} и причина", dead.code == 69 and "служба не найдена" in dead.err and not dead.out),
                 (f"службы нет — сводка не собрана, код {dead_brief.code}",
                  dead_brief.code == 69 and "НАКАЗ НЕ СОБРАН" in dead_brief.err and not dead_brief.out),
                 ("расчёт отказал — раздел сводки не построен", half_brief.code == 0 and NOTHING_NEW not in half_brief.out
                  and NOT_BUILT + "код 70: нарочный отказ приёмки" in half_brief.out)],
                calm, dead, dead_brief, half_brief)


def case_brief_order(run) -> tuple:
    where, db = run.base("brief")
    card(db, "спросили хозяина", ev(60, OTHER, "comment", "вопрос"))
    card(db, "ждёт хозяина", ev(60, OTHER, "status_change", "сдала", "in_review"), owner=OTHER, status="in_review",
         reviewer=OWNER, body=f"{OWNER}, прими")
    r = role_brief(run, where, db, run.scripts("real"))
    places = [r.out.find(x) for x in (NEW_HEAD + "1", MY_TURNS + "1", "ТЕБЯ ЖДУТ")]
    return told([(f"порядок разделов {places}", -1 not in places and places == sorted(places))], r)


def case_quenched(run) -> tuple:
    where, db = run.base("quenched")
    cid = card(db, "семь вопросов", *(ev(100 - 5 * n, OTHER, "comment", f"вопрос {n}") for n in range(7)))
    r = run.backlog(where, db, "comment", cid, "--actor", OWNER, "--body", "отвечаю на все")
    lines = r.out.splitlines()
    shown = [x for x in lines if x.startswith(f"   · {OTHER} · ")]
    other = card(db, "сменю состояние", ev(60, OTHER, "comment", "когда начнёшь"))
    s = run.backlog(where, db, "status", other, "in_progress", "--actor", OWNER, "--note", "начала")
    after = run.backlog(where, db, "news", "--role", OWNER)
    late = card(db, "коллега пишет в ту же секунду")
    kit.write_rows(db, "CREATE TRIGGER colleague BEFORE INSERT ON backlog_events WHEN NEW.backlog_id = %d AND NEW.actor_role = '%s' "
                       "BEGIN INSERT INTO backlog_events (backlog_id, actor_role, event_type, body_md) "
                       "VALUES (NEW.backlog_id, '%s', 'comment', 'успела раньше'); END" % (late, OWNER, OTHER))
    together = run.backlog(where, db, "comment", late, "--actor", OWNER, "--body", "пишу")
    return told([("comment: погашено 7", f"   {GONE} #{cid}: 7" in lines),
                 (f"пять последних строк ({len(shown)})", len(shown) == 5 and shown[-1].endswith("UTC · комментарий «вопрос 6»")),
                 ("остаток числом", any(x.startswith("   … и ещё 2") for x in lines)),
                 ("status: погашено 1", f"   {GONE} #{other}: 1" in s.out), ("нового не осталось", NOTHING_NEW in after.out),
                 ("пришедшая вместе с ответом названа", f"   {GONE} #{late}: 1" in together.out and "«успела раньше»" in together.out)],
                r, s, together)


def case_fast(run) -> tuple:
    where, db = run.base("fast")
    fast, slow = (card(db, "вопрос", ev(m, OTHER, "comment", "вопрос")) for m in (0.5, 10))
    r, s = (run.backlog(where, db, "comment", cid, "--actor", OWNER, "--body", "своё") for cid in (fast, slow))
    asked = re.compile(rf"   ⚠️ погашено через \d+ с после записи {OTHER} — ответ ли это\?")
    return told([("полминуты — спрошено", bool(asked.search(r.out))),
                 ("десять минут — нет", f"{GONE} #{slow}: 1" in s.out and not asked.search(s.out))], r, s)


def send(run, where: Path, db: Path, text: str, kind: str = "real", **extra):
    """Записка с часом в шапке: при ней за подтверждением идут две строки о времени, и «OK #» — третья с конца."""
    body = f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n{text}"
    return kit.run_py(run.scripts(kind) / "write-message.py", ["--db", db, "--role", OWNER, "--to", OTHER, "--body", body],
                      env=run.env(where, **extra), cwd=where)


def note_checks(r, line: str) -> list:
    lines = r.out.splitlines()
    ok = [n for n, x in enumerate(lines) if x.startswith("OK #")]
    place = next((n for n, x in enumerate(lines) if line in x), None)
    return [(f"код {r.code}", r.code == 0), ("«OK #» третья с конца", ok == [len(lines) - 3]),
            (f"строка «{line}» выше подтверждения", place is not None and bool(ok) and place < ok[0] - 1)]


def case_note(run) -> tuple:
    where, db = run.base("note")
    cid = card(db, "вопрос в карточке", ev(60, OTHER, "comment", "вопрос"))
    other = card(db, "чужая карточка", ev(60, THIRD, "comment", "вопрос"), owner=OTHER)
    r = send(run, where, db, f"карточка #{cid} готова, карточка #{other} — твоя")
    quiet = send(run, where, db, f"ещё раз: карточка #{cid} готова")
    return told([*note_checks(r, f"{GONE} #{cid}: 1"), ("чужая карточка не названа", f"{GONE} #{other}" not in r.out),
                 ("вторая записка гасить нечего", quiet.code == 0 and GONE not in quiet.out)], r)


def service_command(run) -> list:
    return [str(run.exe), "body"]


def case_note_refused(run) -> tuple:
    where, db = run.base("note-refused")
    cid = card(db, "вопрос в карточке", ev(60, OTHER, "comment", "вопрос"))
    fake_service(run, where, HALF_BODY)
    r = send(run, where, db, f"карточка #{cid} готова", kind="fake", TURN_REAL_SERVICE=json.dumps(service_command(run)))
    sent = kit.read_rows(db, "SELECT COUNT(*) FROM messages WHERE writer_role = ?", OWNER)[0][0]
    return told([*note_checks(r, "что погашено — не посчитано: нарочный отказ приёмки"), ("записка в базе", sent == 1)], r)


def case_poor_base(run) -> tuple:
    where, db = run.base("poor")
    con = sqlite3.connect(str(db))
    for (view,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'view'").fetchall():
        con.execute(f'DROP VIEW "{view}"')
    for name in ("message_task", "message_addressee", "messages_archive", "messages_history", "messages"):
        con.execute(f"DROP TABLE IF EXISTS {name}")
    con.commit()
    con.close()
    cid = card(db, "сдана", ev(60, OTHER, "status_change", "сдана", "in_review"), status="in_review")
    kit.write_rows(db, "ALTER TABLE backlog DROP COLUMN reviewer")
    first = run.backlog(where, db, "news", "--role", OWNER)
    listed = turns(run, where, db)
    r = run.backlog(where, db, "comment", cid, "--actor", OWNER, "--body", "отвечаю")
    last = run.backlog(where, db, "news", "--role", OWNER)
    return told([("новое по событиям", first.code == 0 and NEW_HEAD + "1" in first.out), ("о записках сказано", NO_NOTES in first.out),
                 (f"ход посчитан: {listed}", listed == {cid: ANYONE}),
                 ("погашено по событиям", r.code == 0 and f"{GONE} #{cid}: 1" in r.out),
                 ("comment говорит о записках", NO_NOTES in r.out),
                 ("«нового нет» не сказано", NOTHING_NEW not in last.out and NO_NOTES in last.out)], first, r)


def case_failure_after_write(run) -> tuple:
    where, db = run.base("after-write")
    cid = card(db, "в журнале негодный текст", ev(60, OTHER, "comment", "вопрос"))
    kit.write_rows(db, "UPDATE backlog_events SET body_md = CAST(X'D0' AS TEXT) WHERE backlog_id = ? AND actor_role = ?", cid, OTHER)
    r = run.backlog(where, db, "comment", cid, "--actor", OWNER, "--body", "отвечаю")
    written = kit.read_rows(db, "SELECT COUNT(*) FROM backlog_events WHERE backlog_id = ? AND actor_role = ? AND "
                                "event_type = 'comment'", cid, OWNER)[0][0]
    return told([(f"код {r.code}", r.code == 0), (f"комментариев {written}", written == 1),
                 ("сказано, что не посчитано", NOT_COUNTED in r.err and "   ход: " not in r.out)], r)


def case_old_service(run) -> tuple:
    where, db = run.base("old-service")
    fake_service(run, where, OLD_BODY)
    call = ("comment", 1, "--actor", OWNER, "--body", "прими")
    r, plain = run.backlog(where, db, *call, "--turn", OTHER, kind="fake"), run.backlog(where, db, *call, kind="fake")
    return told([("код 0, ответ службы напечатан", r.code == 0 and "✅ комментарий добавлен" in r.out),
                 ("сказано, что ход не передан", TURN_LOST in r.err), ("без ключа — молчит", plain.code == 0 and not plain.err)], r, plain)


CASES = dict(zip(CASE_NAMES, (
    case_states, case_claim, case_release, case_accepted, case_comment, case_quiet_events, case_passed, case_state_first,
    case_turn_by_comment, case_turn_by_status, case_turn_refused, case_one_transaction, case_news, case_refs,
    case_nothing_or_refusal, case_brief_order, case_quenched, case_fast, case_note, case_note_refused, case_poor_base,
    case_failure_after_write, case_old_service),
    strict=True))


# Какие случаи зовут клиента: под его поломкой повторяются только они, прочим она не видна
CLIENT_CASES = {"role-brief.py": "⑮⑯", "write-message.py": "⑲⑳", "backlog.py": "⑨㉓"}


def run_all(run, only: str | None = None) -> dict:
    """Случай → (прошёл ли, подробность); сбой самого случая — его провал, а не трасса."""
    global case_start
    results = {}
    for case, func in CASES.items():
        if only is not None and case not in only:
            continue
        case_start = datetime.now(timezone.utc)
        try:
            results[case] = func(run)
        except Exception as e:  # noqa: BLE001
            results[case] = False, f"сбой случая: {e.__class__.__name__}: {str(e)[:200]}"
    return results


def anchored(folder: Path, breaks: dict) -> None:
    """Образец каждой поломки обязан встретиться в своём файле ровно один раз — иначе ломать нечего."""
    for name, (file, anchor, _replacement, _cases) in breaks.items():
        if file is None:
            continue
        n = (folder / file).read_bytes().decode("utf-8").replace("\r\n", "\n").count(anchor)
        if n != 1:
            raise kit.Refused(f"поломку «{name}» вложить некуда: образец встретился в {file} {n} раз, а нужно ровно 1 — "
                              f"{anchor.strip()[:90]!r}")


def broken_run(stand, name: str, real_exe: Path, broken_exe: Path | None):
    if name in SERVICE_BREAKS:
        return kit.Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
    file, anchor, replacement, _cases = CLIENT_BREAKS[name]
    text = (kit.SCRIPTS / file).read_bytes().decode("utf-8").replace("\r\n", "\n")
    return kit.Run(stand, f"break-{name}", {file: text.replace(anchor, replacement)}, real_exe)


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка «чей ход следующий» и «новое на твоих карточках»")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: {TURN} службы ({kit.SERVICE_DIR}) и клиенты backlog.py, write-message.py, role-brief.py")
    try:
        real_exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
    except mezo_wall.WallError as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: настоящей службы нет: {e}. Это не «провал» и не «принята».")
    broken_exe = None
    try:
        anchored(kit.SERVICE_DIR, {"переключатель": (*SWITCH_HELPER, set()), **SERVICE_BREAKS})
        anchored(kit.SCRIPTS, CLIENT_BREAKS)
        stand = kit.Stand(mezo_stand.new("bite-card-turn-"), real_exe, "")
        stand.build_bases()
        mezo_stand.seed_roles(stand.full_db, [OWNER, OTHER, THIRD])
        if any(name in SERVICE_BREAKS for name in names):
            edits = [SWITCH_HELPER] + [b[:3] for b in SERVICE_BREAKS.values() if b[0]]
            broken_exe = mezo_stand.build_broken_service(kit.SCRIPTS / kit.CLIENT, edits, stand.root / "broken-service")
    except (kit.Refused, mezo_stand.BrokenServiceRefused) as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kit.plain(str(e))[:400]}. Это не «провал» и не «принята».")

    results = run_all(kit.Run(stand, "clean", {}, real_exe))
    for case, (ok, detail) in results.items():
        print(f"{'✅' if ok else '🔴'} {case} {CASE_NAMES[case]}\n   {kit.plain(detail)}")
    failed = [case for case, (ok, _d) in results.items() if not ok]
    if broken_exe is not None:
        control = run_all(kit.Run(stand, "control", {}, broken_exe, exe_is_broken=True))
        off = [case for case, (ok, _d) in control.items() if not ok]
        print(f"\n   контроль: копия службы с поломками без переключателя — {'провалила ' + ' '.join(off) if off else 'как чистая'}")
        for case in off:
            print(f"   {case}: {kit.plain(control[case][1])}")
        failed += [f"контроль-{case}" for case in off]

    caught = 0
    for name in names:
        expected = (SERVICE_BREAKS.get(name) or CLIENT_BREAKS.get(name))[3]
        broken = run_all(broken_run(stand, name, real_exe, broken_exe),
                         CLIENT_CASES[CLIENT_BREAKS[name][0]] if name in CLIENT_BREAKS else None)
        fell = {case for case, (ok, _d) in broken.items() if not ok}
        caught += fell == expected
        print(f"{'✅' if fell == expected else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(fell)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}")
        if fell != expected:
            for case in sorted(fell | expected):
                print(f"   {case}: {kit.plain(broken[case][1])}")

    good = not failed and caught == len(names)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено "
          f"{sum(ok for ok, _d in results.values())} из {len(CASES)}" + (f", провалено {' '.join(failed)}" if failed else "")
          + f" · нарочных поломок провалили ровно свои случаи {caught} из {len(names)}")
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
