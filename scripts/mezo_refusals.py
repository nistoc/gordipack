#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mezo_refusals.py — счёт отказов, которые программа записи даёт сама, до вызова службы.

    mezo_refusals.count(__file__, args.db, args.role, "feed:note", "duplicate", dry_run=args.dry_run)
    sys.exit(3)

Отказы проверок службы считает служба (vnext/service/GordiWall/WriteRefusals.cs). Отказ, до которого она не дошла, видит
только программа: она называет его этим вызовом перед своим выходом. Отказ службы сюда не приносят — он уже посчитан.

Считается отказ, после которого переделывают саму запись: негодный текст, незнакомый адресат, повтор, резкое сокращение.
Неверно набранные ключи не считаются: записи ещё не было.
Счёт молчит: нет базы, нет службы, база занята — вызов вернётся ни с чем, а причину отказа роль прочтёт как всегда.
Сводка — write-refusals.py.
"""
import mezo_wall

LIMIT_S = 10     # дольше счёт ждать не вправе: за ним стоит отказ, который роль ещё не прочла


def count(script_file, db, role, target, check, dry_run=False):
    """Одна строка журнала: чья рука, «что пишут:команда», имя проверки. db — путь к базе или None (база контура)."""
    if dry_run:
        return
    try:
        from mezo_paths import resolve_db
        path = resolve_db(db, script_file, readonly=True)
        mezo_wall.call_body(script_file, "feed-write", {
            "cmd": "refusal", "db": str(path), "dry_run": False, "role": role, "target": target, "check": check}, timeout=LIMIT_S)
    except (Exception, SystemExit):  # noqa: BLE001 — сбой счёта не вправе заслонить сам отказ
        pass
