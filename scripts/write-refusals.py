#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""write-refusals.py — сколько записей остановлено проверками: записка, объявление, карточка, память роли.

    python write-refusals.py              # за 7 суток: какая проверка, что писали, чья рука
    python write-refusals.py --days 30
    python write-refusals.py --line       # одна строка — её зовёт общий прогон проверок

Строку журнала на каждый отказ пишет служба (action 'write_refused'); текста отказа и того, что писали, в ней нет.
Отказ — работа проверки, а не сбой: число нужно, чтобы увидеть проверку, которая мешает (отказов много) или не нужна
(ни одного за месяцы). «⚠️» — другое: проверка не выполнилась, и записи прошли без неё.
Код: 0 — сводка напечатана, 2 — прочитать не удалось, 69 — службы нет.
"""
import argparse
import sqlite3
import sys
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mezo_read
from mezo_paths import resolve_db

NAMES = {
    "secret": "пароль или ключ в тексте", "foreign-chat": "чужая роль", "duplicate": "та же записка дважды",
    "unknown-addressee": "незнакомый адресат", "open-fence": "незакрытый блок кода", "no-basis": "critical без основания",
    "word-hour": "час вопроса вместо часа ответа", "own-letter": "разбор своего же письма", "empty-body": "пустой раздел",
    "service-block": "служебный блок в разделе", "old-version": "прежний текст раздела", "stale-version": "раздел изменила другая рука",
    "older-file": "файл старше раздела", "shrink": "раздел резко сокращён", "request-card": "просьба без карточки",
    "ready-signal": "готовый сигнал", "other": "прочие отказы",
}
CRASH = ":сбой"
WHAT = {"feed": "лента", "backlog": "карточки", "memory": "память роли", "improve": "карточки-меры"}


def said(check: str) -> str:
    return NAMES.get(check, check)


def top(counts: Counter) -> str:
    return " · ".join(f"{said(check)} {n}" for check, n in counts.most_common())


def main() -> int:
    ap = argparse.ArgumentParser(description="сколько записей остановлено проверками")
    ap.add_argument("--db", default=None, help="путь к базе (по умолчанию — база контура)")
    ap.add_argument("--days", type=int, default=7, metavar="N", help="за сколько суток (по умолчанию 7)")
    ap.add_argument("--line", action="store_true", help="одна строка для общего прогона проверок")
    a = ap.parse_args()
    if a.days < 1:
        ap.error("--days: нужно число от 1")
    db = resolve_db(a.db, __file__, readonly=True)
    try:
        conn = mezo_read.connect(db, __file__, check=True)
        rows = conn.named("write-refusals", days=a.days).fetchall()
        conn.close()
    except sqlite3.Error as e:
        print(f"⛔ отказы записи не прочитаны ({e}) — это не «отказов нет»")
        return 2

    checks, crashes, targets, hands, refused = Counter(), Counter(), Counter(), Counter(), 0
    for target, hand, check, number in rows:
        if check.endswith(CRASH):
            crashes[check[:-len(CRASH)]] += number
            continue
        refused += number
        for one in check.split(","):       # отказ с двумя причинами — одна запись и две проверки
            checks[one] += number
        targets[target] += number
        hands[hand] += number

    if crashes:
        print(f"⚠️ проверка записи не выполнялась, и записи прошли без неё: {top(crashes)} — за {a.days} сут")
    if not refused:
        print(f"✅ отказов записи за {a.days} сут нет")
        return 0
    print(f"ℹ️ отказов записи за {a.days} сут: {refused} — {top(checks)}")
    if a.line:
        return 0
    for title, counts in (("что писали", targets), ("чья рука", hands)):
        print(f"   {title}: " + " · ".join(f"{name} {n}" for name, n in (
            (WHAT.get(key.split(":")[0], key.split(":")[0]) + f" ({key.split(':')[1]})" if ":" in key else key, n)
            for key, n in counts.most_common())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
