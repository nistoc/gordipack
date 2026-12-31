# -*- coding: utf-8 -*-
"""last_run.py — отметка последнего общего прогона проверок: когда он был, из какого чата и сколько не прошло.

ЗАЧЕМ. Общий прогон (guard-all.py) роль зовёт сама; был ли он сегодня, до этой отметки не знал никто, и напомнить
о нём было нечем. Пишет guard-all.py в конце прогона, читает программа, которая встречает чат при старте. У каждой роли
отметка своя: чужой прогон не выдаётся за её собственный, и два прогона разом друг друга не стирают.

ГДЕ. <каталог базы>/local/guard-all-last.<РОЛЬ>.json — рядом с базой, которую проверяли: прогон по копии отметку живого
контура не меняет. Это состояние машины, а не знание контура, поэтому не в базе.

ЧТО. at — час конца прогона, UTC; chat — номер чата или пусто (терминал, CI); total, failed — сколько проверок было и
имена не прошедших; unchecked — где не ответила служба; skipped — что сняли ключом --skip. Прогон, который до конца не
дошёл, отметки не ставит: прежняя остаётся.
"""
from __future__ import annotations

import contextlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import mezo_paths
import mezo_read
import read_mark

NOBODY = "без-роли"            # терминал, CI, чат без роли
CHAT_ENV = "CLAUDE_CODE_SESSION_ID"
STAMP = "%Y-%m-%d %H:%M:%S"


def path(db, role: str) -> Path:
    return mezo_paths.local_dir(db) / f"guard-all-last.{role or NOBODY}.json"


def role_here(db) -> str:
    """Чья это рука: MEZO_ROLE, иначе роль, за которой записан чат; не узналась — пусто."""
    named = (os.environ.get("MEZO_ROLE") or "").strip().upper()
    chat = (os.environ.get(CHAT_ENV) or "").strip().lower()
    if named or not chat:
        return named
    try:
        with contextlib.closing(mezo_read.connect(db, mezo_read.__file__, quiet=True)) as con:
            roles = read_mark.owners_of_chat(con, chat)
    except (mezo_read.NoService, sqlite3.Error):
        return ""
    return roles[0] if len(roles) == 1 else ""


def write(db, role: str, total: int, failed=(), unchecked=(), skipped=()) -> str:
    """→ "" — записано; иначе причина словами: исход самого прогона от отметки не зависит."""
    mark = {"at": datetime.now(timezone.utc).strftime(STAMP), "chat": (os.environ.get(CHAT_ENV) or "").strip().lower(),
            "total": total, "failed": list(failed), "unchecked": list(unchecked), "skipped": sorted(skipped)}
    target = path(db, role)
    draft = target.with_name(f"{target.name}.{os.getpid()}.tmp")       # два прогона разом не портят отметку друг другу
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(json.dumps(mark, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        os.replace(draft, target)
    except OSError as error:
        draft.unlink(missing_ok=True)
        return f"{target.as_posix()}: {error.strerror or error}"
    return ""


def read(db, role: str) -> tuple[dict | None, str]:
    """→ (отметка, "") · (None, "") — прогона с отметкой не было · (None, причина) — отметка есть, но не читается."""
    source = path(db, role)
    try:
        mark = json.loads(source.read_text(encoding="utf-8"))
        datetime.strptime(mark["at"], STAMP)
        if not isinstance(mark["total"], int) or not isinstance(mark["failed"], list):
            raise ValueError("total — не число или failed — не список")
    except FileNotFoundError:
        return None, ""
    except (OSError, ValueError, KeyError, TypeError) as error:
        return None, f"{source.as_posix()}: {type(error).__name__} {error}"
    return mark, ""


def age_hours(mark: dict, now: datetime | None = None) -> float:
    at = datetime.strptime(mark["at"], STAMP).replace(tzinfo=timezone.utc)
    return ((now or datetime.now(timezone.utc)) - at).total_seconds() / 3600
