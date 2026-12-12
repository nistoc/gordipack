# -*- coding: utf-8 -*-
"""mezo_improve.py — молчаливая запись события «программа отказала» в тело «improve» службы пакета (план 16, этап 1).

ЗАЧЕМ. Пять программ контура (db-q.py, read-messages.py, lease.py, update-tools.py, save-phoenix.py) в одном названном
месте отказа каждая сами записывают событие: вид «сбой» (failure), источник «инструмент» (tool), класс
«tool:<имя программы>:<место>». Так повтор одного и того же отказа виден счётчиком класса, а не перечитыванием ленты.
Одна функция на все пять: record_refusal(script_file, db, place, text, exit_code) -> bool.

⛔ МОЛЧИТ ВСЕГДА. Отказ программы важнее следа о нём и заслонять его нельзя: функция ничего не печатает ни в один
поток, не бросает исключений и не меняет код выхода программы. Службы нет, таблиц нет, база занята, тело отказало,
вышел срок (предел LIMIT_S секунд) — возвращает False, и всё. Поэтому mezo_wall.run_body здесь не годится (он печатает):
служба ищется тем же mezo_wall.locate, что у тонких клиентов, и зовётся здесь, оба её потока забираются.

КОГДА ПИШЕТ. Событие пишется, только когда программа работает с живой базой контура; работая с копией, не пишет
никуда. Точное правило (сравнение путей — Path.resolve() с обеих сторон, как в lease.check):
  · MEZO_FORBID_LIVE=1 и база живая (или db=None) — не пишет никогда, даже с MEZO_IMPROVE_TEST;
  · база живая, MEZO_FORBID_LIVE не равна «1» (нет её, пуста или иное значение) — пишет;
  Значение читается так же, как в mezo_paths.live_db: запрет — ровно «1», не любое непустое значение
  (план 16, этап 2: прежде здесь глушило любое непустое, а там — только «1», и одна переменная значила разное).
  · база не живая — не пишет никуда; исключение — MEZO_IMPROVE_TEST (тогда пишет в названную базу: так приёмка
    испытывает запись на своей копии);
  · живую базу назвать не удалось (mezo_paths.live_db() отказал) — база считается НЕ живой.
  db=None — взять mezo_paths.live_db().
Программа позвана с --dry-run — не пишет: холостой прогон обещал базу не трогать.

КТО. MEZO_ROLE → имя роли из командной строки самой программы (--actor / --role, та же функция, что у
lease._who_is_calling: отказ происходит ВНУТРИ процесса программы, sys.argv — её собственный вызов) →
«tool:<имя файла программы>».

ЧТО НЕ ПОПАДАЕТ В СОБЫТИЕ. Текст обрезается до TEXT_LIMIT знаков; учётные данные в адресе («схема://кто:пароль@»)
заменяются на «***». Текст запроса SQL и значения ключей подтверждения программы сюда не передают сами.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

BODY_NAME = "improve"
LIMIT_S = 10                 # предел ожидания службы: роль не должна висеть на несостоявшейся записи события
TEXT_LIMIT = 300             # сколько знаков текста отказа идёт в событие
FORBID_LIVE_ENV = "MEZO_FORBID_LIVE"   # запрет живой базы — ровно значение FORBID_LIVE_ON, как в mezo_paths
FORBID_LIVE_ON = "1"
TEST_ENV = "MEZO_IMPROVE_TEST"
ROLE_ENV = "MEZO_ROLE"
DRY_RUN_FLAG = "--dry-run"

# Учётные данные в адресе источника: «https://кто:пароль@хозяин/…» → «https://***@хозяин/…»
_URL_CREDENTIALS = re.compile(r"(\b[A-Za-z][A-Za-z0-9+.-]*://)[^/@\s]+@")
# Знаки вне формы ключа класса (строчные латинские буквы, цифры, «:._-») заменяются дефисом
_KEY_FOREIGN = re.compile(r"[^a-z0-9:._-]")


def _called_dry() -> bool:
    """Позвана ли программа с --dry-run (в том числе сокращением, которое примет argparse: --dry, --dry-r …)."""
    return any(arg.startswith("--dr") and DRY_RUN_FLAG.startswith(arg) for arg in sys.argv[1:])


def _live_db() -> Path | None:
    """Живая база контура (resolve) или None, если назвать её не удалось: тогда база считается НЕ живой."""
    try:
        import mezo_paths
        return Path(mezo_paths.live_db()).resolve()
    except BaseException:  # noqa: BLE001 — в том числе SystemExit отказа mezo_paths: молчим
        return None


def _target_db(db) -> Path | None:
    """База, в которую писать, или None — не писать (правило — в шапке файла)."""
    forbid = os.environ.get(FORBID_LIVE_ENV) == FORBID_LIVE_ON
    live = _live_db()
    if db is None:
        if forbid or live is None:
            return None
        return live
    target = Path(db).resolve()
    if live is not None and target == live:
        return None if forbid else target
    return target if os.environ.get(TEST_ENV) else None


def _who(tool_file: str) -> str:
    """Автор события: MEZO_ROLE → --actor / --role программы → «tool:<имя файла>»."""
    try:
        import lease
        name = lease._who_is_calling()
    except BaseException:  # noqa: BLE001
        name = (os.environ.get(ROLE_ENV) or "").strip().upper() or None
    return name or f"tool:{tool_file}"


def _class_key(program: str, place: str) -> str:
    return _KEY_FOREIGN.sub("-", f"tool:{program}:{place}".lower())


def _record(script_file, db, place, text, exit_code, program) -> bool:
    if _called_dry():
        return False
    target = _target_db(db)
    if target is None:
        return False
    tool_file = Path(script_file).name
    clean = _URL_CREDENTIALS.sub(r"\1***@", str(text))[:TEXT_LIMIT]
    request = {
        "cmd": "add", "db": str(target), "dry_run": False, "actor": _who(tool_file),
        "kind": "failure", "source": "tool", "class_key": _class_key(program or Path(script_file).stem, place),
        "text": clean, "text_file": None, "tool": tool_file,
        "exit_code": exit_code if isinstance(exit_code, int) and not isinstance(exit_code, bool) else None,
        "card": None, "note": None,
    }
    import mezo_wall
    exe = mezo_wall.locate(script_file)
    handle, path = tempfile.mkstemp(prefix="improve-request-", suffix=".json")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            json.dump(request, out, ensure_ascii=False)
        done = subprocess.run([str(exe), "body", BODY_NAME, "--request", path], capture_output=True,
                              stdin=subprocess.DEVNULL, timeout=LIMIT_S)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    return done.returncode == 0


def record_refusal(script_file, db, place, text, exit_code, *, program: str | None = None) -> bool:
    """Записать событие «программа отказала» молча. True — служба ответила «записано»; False — не записано (любая причина).

    script_file — файл программы, в которой отказ (по нему ищется служба, из него имя «tool»);
    db — путь к базе, с которой работает программа (None — живая база контура);
    place — место отказа (часть ключа класса); text — что случилось словами; exit_code — код выхода программы;
    program — имя программы в ключе класса, если оно не совпадает с файлом script_file (у lease.py отказ живёт в чужом
    процессе: программа там зовущий инструмент, а класс — «tool:lease:…»).
    """
    sink_out, sink_err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(sink_out), contextlib.redirect_stderr(sink_err):
            return _record(script_file, db, place, text, exit_code, program)
    except BaseException:  # noqa: BLE001 — ⛔ молчит всегда: исключение здесь заслонило бы отказ программы
        return False
