#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""measure-improve-pilot.py — мерки пилота механизма улучшений и их пороги (план 16, этап 5).

    python measure-improve-pilot.py --db <копия базы> --since "ГГГГ-ММ-ДД ЧЧ:ММ:СС"
                                    [--as-of "ГГГГ-ММ-ДД ЧЧ:ММ:СС"] [--days 14] [--out <файл.json>]

ТОЛЬКО ЧТЕНИЕ. База открывается строкой file:...?mode=ro (uri=True) с PRAGMA query_only, а когда журналов с данными
рядом нет — ещё и с immutable=1 (как у программы этапа 0 measure-improve-baseline.py: при одном mode=ro SQLite
переписывает индекс -shm у копии в режиме WAL). Пишет программа один файл — названный ключом --out. Живую базу она
не ищет: без --db — отказ.

ЧАСЫ. Все часы — UTC. --since — начало пилота (обязателен). --as-of — час замера; без ключа — наибольший час в базе:
максимум из backlog_events.at и backlog.updated_at (как у программы этапа 0) и из часов таблиц механизма
(improve_events.at, improve_class_log.at, improve_measures.created_at и outcome_at). Системное время в расчёт не
входит: повторный прогон на той же базе даёт те же числа, а файл --out — те же байты. Каждый час базы читается через
datetime() SQLite — тем же разбором, что у службы; значение, которого datetime() не разобрал, ни в один срок не входит
(их число печатается). Срок пилота — от --since до --since + --days суток, обе границы включительно, но не позже часа
замера; срок ещё не вышел — строка «срок пилота не вышел: суток прошло X из N — исход предварительный».

МЕРКИ — строкой «мерка · значение · порог · исход»; исход — «выполнен», «НЕ выполнен» или «программой не считается
(причина)»:
  М1 доля мер, закрытых по доказательству. Знаменатель — меры, записанные в срок пилота, СТРОГО старше 7 суток на час
     замера, карточка меры не dropped. Числитель — исход меры не пуст (verified и failed — раздельно). Отдельно — меры
     с карточкой dropped (те же срок и возраст) и среди мер знаменателя без исхода — виды check и tool со сроком
     проверки позже часа замера. Порог — не меньше половины. Знаменатель пуст — не считается.
  М2 классы без первой оценки старше трёх суток, на конец каждой недели пилота: срезы --since + 7 и + 14 суток (и далее
     по 7, пока не больше --days), только те, до которых дошёл час замера. На срезе считается класс, чей first_at
     раньше часа среза БОЛЬШЕ чем на трое суток и в журнале которого (improve_class_log) нет перехода из состояния new
     раньше часа среза. Счёт — по журналу, а не по нынешнему состоянию: класс, оценённый после среза, на срезе был
     просрочен. Порог — 0 на каждом срезе, исход — по худшему. Ни один срез не наступил — не считается.
  М3 доля ответов «не было». Закрытия карточек (status_change в done или failed) в срок пилота, за которыми записан
     ответ events_answer (первый ответ той же карточки после закрытия и до её следующей смены состояния), где
     закрывающая роль брала карточку (claim) и записала события без номера карточки от первого своего взятия до
     закрытия. Отбор событий — ТЕМ ЖЕ правилом, каким служба засчитывает ответ yes. ОРИГИНАЛ ПРАВИЛА:
     vnext/service/GordiWall/BacklogWriteBody.Status.cs, CheckEventsAnswer, строки 381–413 (на 13.12.2026; ищется по
     комментарию «Точка отсчёта для событий роли без номера карточки»): первое взятие этой ролью по datetime(at), затем
     по номеру события; роли сравниваются без учёта регистра; запрос «SELECT id, actor_role FROM improve_events WHERE
     backlog_id IS NULL AND datetime(at) >= datetime(?)». Вид тела — там же: EventsBodyLimit (строка 329) и EventsBody
     (строки 433–439); запись ответа сразу за сменой состояния — строки 151–154. Не засчитываются: событие раньше
     первого взятия, событие другой роли, событие с номером другой карточки. События с номером САМОЙ карточки служба
     тоже засчитывает в yes, но условие мерки — события без номера, поэтому закрытие только с ними в счёт не идёт.
     Отличия от оригинала названы: служба судит в час закрытия, верхней границы у неё нет —
     программа судит позже и ставит её сама (час закрытия включительно), а взятия смотрит только записанные до
     закрытия; карточку, которую закрывающая роль не брала, служба судила бы от заведения карточки — здесь такое
     закрытие в счёт не идёт (так велит задание этапа). Каждое закрытие — отдельный ответ; повторное закрытие той же
     карточки — отдельная строка. Тело «none» — ответ «не было»; тело «yes n1 … n20 +K» читается как 20 + K событий.
     Порог — не больше 10 %. Таких закрытий нет — не считается.
  М4 меры без способа проверки: у карточки меры нет ни одной строки backlog_tests с непустым title; строка из одних
     пробелов — пустая (str.strip, как PyText.Strip у службы). ОРИГИНАЛ: ImproveBody.Watch.cs, MeasuresWithoutMethod
     (строки 56–74 на 13.12.2026).
     Все меры базы, без срока пилота. Порог 0.
  М5 вторая текстовая мера после не удержавшей текстовой: мера вида text, записанная СТРОГО позже часа исхода
     (outcome_at) меры вида text того же класса с исходом failed. Все меры базы, без срока пилота. Порог 0.
  М6 цена разборов (выпуск 19.12). Цена разбора — tokens помощников (subagent, workflow); разбор своей рукой в цену не
     входит и не меряется, и это не ноль. Разбор — КАЖДАЯ строка журнала класса в срок пилота, переводящая класс в
     measured (оценка с мерой) или в assessed с телом «skip: …» (оценка «меру не вводим»), с ценой или без. Строка
     new → assessed с телом «measure: card N», которую оценка с мерой пишет новому классу первой, разбором не
     считается: слово о цене несёт вторая строка (ImproveBody.Assess.cs). Слово о цене у разбора: число в cost_tokens —
     «цена числом»; cost_kind 'own-hand' при пустом cost_tokens — «своей рукой»; ни того, ни другого — «без слова о
     цене». Строки раньше часа применения шага 20261219-improve-cost-kind (applied_at его строки в schema_migrations;
     строка ровно в этот час — уже после) — отдельной строкой «до меры: разборов B · с ценой числом Bm»: тогда слово о
     цене было необязательным, в счёт N, M, H, K они не входят. Шага в журнале схемы нет (или его час не разобрать) —
     все строки «до меры». Строка «разборов N · цена числом M · своей рукой H · без слова о цене K · сумма T tokens
     помощников». Исход: N = 0 — не считается; K > 0 — не считается (слово о цене у M + H из N), но при T больше
     1 000 000 — НЕ выполнен; K = 0 — выполнен при T не больше 1 000 000, иначе НЕ выполнен. Ложное «своей рукой»
     программа не видит: она судит, названо ли слово, а не верно ли.
  М7 накладные — программой не считается: их судит приёмка bite-improve-guard.py.
  Правило остановки — события срока по источнику (source): role · tool · owner · contour; «сработало», если role
     меньше 5 и tool не меньше 20, иначе «не сработало».

СПРАВОЧНЫЕ СТРОКИ — ровно в таком виде, их сличает со службой приёмка bite-improve-guard.py:
  «мер без исхода с вышедшим сроком на час замера: M» — последняя (по номеру) мера своего класса, исход пуст, класс
     в состоянии measured, check_due не позже часа замера, карточка не dropped. ОРИГИНАЛ ОПРЕДЕЛЕНИЯ:
     ImproveBody.Watch.cs, PastDueUndecided (строки 81–90; фильтры LastMeasureFilter и UndecidedFilter —
     ImproveBody.Settle.cs, строки 36 и 39); «сейчас» службы (datetime('now')) здесь — час замера;
  «классов без оценки старше трёх суток на час замера: K» — правило журнала М2 со срезом в час замера. Служба считает
     то же по НЫНЕШНЕМУ состоянию new (ImproveBody.Watch.cs, NewClasses, строки 35–44): числа совпадают, когда час
     замера не раньше последней строки журнала; на час в прошлом программа видит класс, оценённый позже, неоценённым,
     а служба — нет;
  «мер без способа проверки: M» — число М4;
  «мер с исходом failed: N» — меры базы с исходом failed.

КЛАССЫ БЕЗ ЖИВОГО РЕШЕНИЯ — три числа без порога, по нынешнему состоянию базы: класс failed, у которого после
последнего перехода в failed не записано ни одной меры · класс assessed, чья последняя оценка «меру не вводим» и после
неё есть сбои (события failure или tool-gap СТРОГО позже) · класс, у последней меры которого карточка dropped.

КОДЫ ВЫХОДА. 0 — посчитано, при любом исходе мерок (и при «НЕ выполнен») · 2 — отказ считать: нет ключа --db или
--since, нет файла, не та форма часа, --days меньше 1, час замера раньше начала пилота, нет нужной таблицы или
столбца — строкой «⛔ ОТКАЗ СЧИТАТЬ: …». Отказ — не ноль.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TIME_FORM = "%Y-%m-%d %H:%M:%S"
DEFAULT_DAYS = 14
WEEK_DAYS = 7                 # срезы М2 — конец каждой недели пилота
M1_MIN_AGE_DAYS = 7           # мера в знаменателе М1 — СТРОГО старше стольких суток на час замера
OVERDUE_DAYS = 3              # класс без первой оценки просрочен, когда first_at раньше среза БОЛЬШЕ чем на столько
M3_LIMIT_PERCENT = 10         # доля ответов «не было» — не больше
COST_LIMIT = 1_000_000        # цена разборов срока — не больше, tokens
STOP_ROLE_BELOW = 5           # правило остановки: role меньше …
STOP_TOOL_AT_LEAST = 20       # … и tool не меньше

EVENT_KINDS = ("failure", "tool-gap", "new-task", "near-miss")
FAILURE_KINDS = ("failure", "tool-gap")
SOURCES = ("role", "tool", "owner", "contour")
MEASURE_KINDS = ("text", "check", "tool")
OWNERS = ("pack", "contour", "plugin", "role")
CLOSING_STATUSES = ("done", "failed")
SKIP_NOTE = "skip:"           # тело строки журнала у оценки «меру не вводим» (ImproveBody.Assess.cs)
OWN_HAND = "own-hand"         # cost_kind разбора своей рукой (шаг 20261219-improve-cost-kind)
KIND_STEP = "20261219-improve-cost-kind"   # с часа этого шага слово о цене обязательно; строки раньше — «до меры»

OK = "выполнен"
NOT_OK = "НЕ выполнен"
NEIGHBOUR_ROWS = ("события по видам", "разборы", "новые механизмы")   # подписи — у программы этапа 0
M7_REASON = ("длину стартовой сводки и время общего прогона судит приёмка bite-improve-guard; запись события — одна "
             "команда improve.py add")

# Кандидат сверки службы — последняя мера своего класса с пустым исходом при классе measured (ImproveBody.Settle.cs)
LAST_MEASURE_FILTER = "m.id = (SELECT MAX(id) FROM improve_measures WHERE class_key = m.class_key)"
UNDECIDED_FILTER = "m.outcome IS NULL AND c.state = 'measured'"

# Часы, из которых без --as-of выводится час замера: наибольший из них
AS_OF_COLUMNS = (("backlog_events", "at"), ("backlog", "updated_at"),        # как у программы этапа 0
                 ("improve_events", "at"), ("improve_class_log", "at"),      # и часы механизма
                 ("improve_measures", "created_at"), ("improve_measures", "outcome_at"))
OTHER_TIME_COLUMNS = (("improve_classes", "first_at"), ("improve_measures", "check_due"))

# Столбцы, без которых считать нельзя: их нет — отказ кодом 2, а не тихий ноль
REQUIRED_COLUMNS = {
    "backlog": ("id", "status", "updated_at"),
    "backlog_events": ("id", "backlog_id", "at", "actor_role", "event_type", "to_status", "body_md"),
    "backlog_tests": ("id", "backlog_id", "title"),
    "improve_classes": ("class_key", "state", "first_at"),
    "improve_events": ("id", "at", "actor_role", "kind", "source", "class_key", "backlog_id"),
    "improve_class_log": ("id", "class_key", "at", "from_state", "to_state", "note", "cost_tokens"),
    "improve_measures": ("id", "backlog_id", "class_key", "kind", "owner", "check_due", "created_at", "outcome",
                         "outcome_at"),
}


class Refusal(Exception):
    """Считать не по чему: причина словами, код выхода 2."""


def not_counted(why: str) -> str:
    return f"программой не считается ({why})"


def show(moment: dt.datetime | None) -> str | None:
    return None if moment is None else moment.strftime(TIME_FORM)


def moment_of(value) -> dt.datetime | None:
    """Значение datetime() SQLite («ГГГГ-ММ-ДД ЧЧ:ММ:СС» или NULL) → время."""
    return None if value is None else dt.datetime.strptime(value, TIME_FORM)


def key_time(name: str, value: str) -> dt.datetime:
    try:
        return dt.datetime.strptime(value, TIME_FORM)
    except (TypeError, ValueError) as exc:
        raise Refusal(f"{name} «{value}» не разобрать: нужна форма ГГГГ-ММ-ДД ЧЧ:ММ:СС, час UTC") from exc


def percent(part: int, whole: int) -> str:
    return f"{round(100 * part / whole, 1):g} %"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def journal_with_data(path: Path) -> list[str]:
    """Файлы журнала рядом с базой, в которых есть данные (-wal, -journal не пустые)."""
    found = []
    for suffix in ("-wal", "-journal"):
        side = Path(str(path) + suffix)
        if side.is_file() and side.stat().st_size > 0:
            found.append(side.name)
    return found


def open_read_only(path: Path) -> tuple[sqlite3.Connection, str]:
    """База — только на чтение: file:...?mode=ro, uri=True; без журналов с данными рядом — ещё immutable=1
    (то же решение и та же проба, что у программы этапа 0, open_read_only)."""
    busy = journal_with_data(path)
    uri = path.resolve().as_uri() + "?mode=ro" + ("" if busy else "&immutable=1")
    words = (f"только на чтение (mode=ro); рядом журнал с данными ({', '.join(busy)}) — его строки входят "
             "в данные, но не в отпечаток, а индекс -shm SQLite может переписать" if busy
             else "только на чтение (mode=ro, immutable=1: журналов с данными рядом нет)")
    try:
        conn = sqlite3.connect(uri, uri=True)
        conn.execute("PRAGMA query_only = 1")
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.Error as exc:
        raise Refusal(f"базу не открыть только на чтение: {type(exc).__name__}: {exc}") from exc
    return conn, words


def check_columns(conn: sqlite3.Connection) -> None:
    missing = []
    for table, columns in REQUIRED_COLUMNS.items():
        have = {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')}
        if not have:
            missing.append(f"нет таблицы {table}")
            continue
        missing += [f"нет столбца {table}.{col}" for col in columns if col not in have]
    if missing:
        raise Refusal("в базе нет того, по чему считать: " + "; ".join(missing))


def kind_step_at(conn: sqlite3.Connection) -> dt.datetime | None:
    """Час применения шага вида цены разбора по журналу схемы; шага нет (или час не разобрать) — None: тогда все
    строки журнала класса — «до меры»."""
    journal = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'")
    if journal.fetchone() is None:
        return None
    row = conn.execute("SELECT datetime(applied_at) FROM schema_migrations WHERE version = ?", (KIND_STEP,)).fetchone()
    return moment_of(row[0]) if row else None


def pick_as_of(conn: sqlite3.Connection, given: str | None) -> tuple[dt.datetime, str]:
    if given is not None:
        return key_time("--as-of", given), "argument"
    union = " UNION ALL ".join(f'SELECT datetime("{col}") AS t FROM "{table}"' for table, col in AS_OF_COLUMNS)
    latest = conn.execute(f"SELECT MAX(t) FROM ({union})").fetchone()[0]
    if latest is None:
        raise Refusal("час замера не выводится: в базе нет разборчивых часов — задайте его ключом --as-of")
    return moment_of(latest), "data"


def unparsed_times(conn: sqlite3.Connection) -> int:
    """Сколько часов базы datetime() не разобрал: в сроки они не входят."""
    total = 0
    for table, col in AS_OF_COLUMNS + OTHER_TIME_COLUMNS:
        total += conn.execute(f'SELECT COUNT(*) FROM "{table}" WHERE "{col}" IS NOT NULL '
                              f'AND datetime("{col}") IS NULL').fetchone()[0]
    return total


class Span:
    """Срок пилота: от начала до конца, обе границы включительно."""

    def __init__(self, start: dt.datetime, end: dt.datetime):
        self.start = start
        self.end = end

    def holds(self, t: dt.datetime | None) -> bool:
        return t is not None and self.start <= t <= self.end


# ═══ ЧТЕНИЕ БАЗЫ ═══════════════════════════════════════════════════════════════════════════════════════════
def read_data(conn: sqlite3.Connection) -> dict:
    classes = [{"key": key, "first_at": moment_of(first), "state": state}
               for key, first, state in conn.execute(
                   "SELECT class_key, datetime(first_at), state FROM improve_classes ORDER BY class_key")]
    events = [{"id": eid, "at": moment_of(at), "actor": actor, "kind": kind, "source": source, "class": key,
               "card": card}
              for eid, at, actor, kind, source, key, card in conn.execute(
                  "SELECT id, datetime(at), actor_role, kind, source, class_key, backlog_id FROM improve_events "
                  "ORDER BY id")]
    # cost_kind — столбец шага вида цены (выпуск 19.12): его нет — вида нет ни у одной строки
    have = {row[1] for row in conn.execute('PRAGMA table_info("improve_class_log")')}
    kind_column = "cost_kind" if "cost_kind" in have else "NULL"
    log = [{"id": lid, "class": key, "at": moment_of(at), "from": frm, "to": to, "note": note, "cost": cost,
            "cost_kind": kind}
           for lid, key, at, frm, to, note, cost, kind in conn.execute(
               "SELECT id, class_key, datetime(at), from_state, to_state, note, cost_tokens, " + kind_column
               + " FROM improve_class_log ORDER BY id")]
    measures = [{"id": mid, "card": card, "class": key, "kind": kind, "owner": owner, "check_due": moment_of(due),
                 "created_at": moment_of(created), "outcome": outcome, "outcome_at": moment_of(outcome_at),
                 "card_status": status}
                for mid, card, key, kind, owner, due, created, outcome, outcome_at, status in conn.execute(
                    "SELECT m.id, m.backlog_id, m.class_key, m.kind, m.owner, datetime(m.check_due), "
                    "datetime(m.created_at), m.outcome, datetime(m.outcome_at), b.status FROM improve_measures m "
                    "LEFT JOIN backlog b ON b.id = m.backlog_id ORDER BY m.id")]
    card_events: dict = {}
    for eid, card, at, actor, etype, to_status, body in conn.execute(
            "SELECT id, backlog_id, datetime(at), actor_role, event_type, to_status, body_md FROM backlog_events "
            "WHERE event_type IN ('status_change', 'events_answer', 'claim') ORDER BY id"):
        card_events.setdefault(card, []).append({"id": eid, "at": moment_of(at), "actor": actor, "type": etype,
                                                 "to": to_status, "body": body})
    return {"classes": classes, "events": events, "log": log, "measures": measures, "card_events": card_events}


# ═══ РАСКЛАДКА СОСЕДНЕГО КОНТУРА ═══════════════════════════════════════════════════════════════════════════
def count_by(items, field: str, names) -> dict:
    counts = {name: 0 for name in names}
    for item in items:
        value = item[field] if item[field] is not None else "(пусто)"
        counts[value] = counts.get(value, 0) + 1
    return counts


def neighbour_layout(data: dict, span: Span, reviews: dict) -> dict:
    events = [e for e in data["events"] if span.holds(e["at"])]
    measures = [m for m in data["measures"] if span.holds(m["created_at"])]
    outcomes = {"verified": 0, "failed": 0, "none": 0}
    for m in measures:
        outcomes[m["outcome"] if m["outcome"] in ("verified", "failed") else "none"] += 1
    return {"events": {"total": len(events), "by_kind": count_by(events, "kind", EVENT_KINDS),
                       "by_source": count_by(events, "source", SOURCES)},
            "reviews": {"total": reviews["reviews"], "with_measure": reviews["with_measure"], "skip": reviews["skip"],
                        "with_cost": reviews["with_cost"], "own_hand": reviews["own_hand"],
                        "without_word": reviews["without_word"], "tokens": reviews["tokens"],
                        "before_kind": reviews["before_kind"]["reviews"]},
            "mechanisms": {"total": len(measures), "by_kind": count_by(measures, "kind", MEASURE_KINDS),
                           "by_owner": count_by(measures, "owner", OWNERS), "by_outcome": outcomes}}


# ═══ М1 ════════════════════════════════════════════════════════════════════════════════════════════════════
def measure_m1(data: dict, span: Span, as_of: dt.datetime) -> dict:
    limit = as_of - dt.timedelta(days=M1_MIN_AGE_DAYS)
    counted, dropped, undecided, due_after = [], [], [], []
    verified = failed = 0
    for m in data["measures"]:
        if not span.holds(m["created_at"]) or not m["created_at"] < limit:
            continue
        if m["card_status"] == "dropped":
            dropped.append(m["card"])
            continue
        counted.append(m["card"])
        if m["outcome"] == "verified":
            verified += 1
        elif m["outcome"] == "failed":
            failed += 1
        else:
            undecided.append(m["card"])
            if m["kind"] in ("check", "tool") and m["check_due"] is not None and m["check_due"] > as_of:
                due_after.append(m["card"])
    closed = verified + failed
    if not counted:
        verdict = not_counted("мер старше 7 суток нет")
    elif 2 * closed >= len(counted):
        verdict = OK
    else:
        verdict = NOT_OK
    return {"denominator": len(counted), "closed": closed, "verified": verified, "failed": failed,
            "undecided": len(undecided), "due_after_as_of": len(due_after), "dropped": len(dropped),
            "cards": counted, "dropped_cards": dropped, "due_after_cards": due_after, "older_than": show(limit),
            "verdict": verdict}


# ═══ М2 и справочное число классов без оценки ══════════════════════════════════════════════════════════════
def left_new_at(data: dict) -> dict:
    """Час первого перехода класса из состояния new по журналу: {ключ: час}."""
    found: dict = {}
    for row in data["log"]:
        if row["from"] == "new" and row["at"] is not None:
            if row["class"] not in found or row["at"] < found[row["class"]]:
                found[row["class"]] = row["at"]
    return found


def overdue_at(classes: list, left_new: dict, cut: dt.datetime) -> list[str]:
    """Классы без первой оценки на час cut: first_at раньше cut больше чем на трое суток, перехода из new раньше cut
    в журнале нет."""
    limit = cut - dt.timedelta(days=OVERDUE_DAYS)
    found = []
    for c in classes:
        first = c["first_at"]
        if first is None or not first < limit:
            continue
        left = left_new.get(c["key"])
        if left is not None and left < cut:
            continue
        found.append(c["key"])
    return found


def measure_m2(data: dict, left_new: dict, since: dt.datetime, days: int, as_of: dt.datetime) -> dict:
    cuts = []
    week = 1
    while WEEK_DAYS * week <= days:
        cut = since + dt.timedelta(days=WEEK_DAYS * week)
        if cut <= as_of:
            keys = overdue_at(data["classes"], left_new, cut)
            cuts.append({"week": week, "at": show(cut), "overdue": len(keys), "classes": keys})
        week += 1
    if not cuts:
        worst, verdict = None, not_counted("первая неделя не вышла")
    else:
        worst = max(c["overdue"] for c in cuts)
        verdict = OK if worst == 0 else NOT_OK
    return {"cuts": cuts, "worst": worst, "verdict": verdict}


# ═══ М3 ════════════════════════════════════════════════════════════════════════════════════════════════════
def read_answer(body) -> tuple[str | None, int]:
    """Тело events_answer → (первое слово, событий в нём): «yes n1 … n20 +K» — 20 + K, «none» — 0."""
    words = str(body or "").split()
    if not words:
        return None, 0
    count = 0
    for word in words[1:]:
        if word.startswith("+") and word[1:].isdigit():
            count += int(word[1:])
        elif word.isdigit():
            count += 1
    return words[0], count


def measure_m3(data: dict, span: Span) -> dict:
    closures = []
    for card in sorted(data["card_events"]):
        rows = data["card_events"][card]
        for i, e in enumerate(rows):
            if e["type"] != "status_change" or e["to"] not in CLOSING_STATUSES or not span.holds(e["at"]):
                continue
            answer = None
            for later in rows[i + 1:]:
                if later["type"] == "status_change":
                    break
                if later["type"] == "events_answer":
                    answer = later
                    break
            if answer is None:
                continue
            closer = str(e["actor"] or "").upper()
            # первое взятие закрывающей ролью — по часу, затем по номеру; только взятия, записанные до закрытия
            claims = sorted((r for r in rows[:i] if r["type"] == "claim" and r["at"] is not None
                             and str(r["actor"] or "").upper() == closer), key=lambda r: (r["at"], r["id"]))
            if not claims:
                continue
            start = claims[0]["at"]
            own = [ev["id"] for ev in data["events"]
                   if ev["card"] is None and str(ev["actor"] or "").upper() == closer
                   and ev["at"] is not None and start <= ev["at"] <= e["at"]]
            if not own:
                continue
            word, count = read_answer(answer["body"])
            closures.append({"card": card, "event_id": e["id"], "at": show(e["at"]), "status": e["to"],
                             "closer": closer, "claimed_at": show(start), "own_events": own, "answer": word,
                             "answer_body": answer["body"], "answer_events": count})
    closures.sort(key=lambda c: (c["at"], c["event_id"]))
    said_none = [c for c in closures if c["answer"] == "none"]
    said_yes = [c for c in closures if c["answer"] == "yes"]
    total = len(closures)
    if total == 0:
        verdict = not_counted("закрытий с событиями нет")
    elif len(said_none) * 100 <= M3_LIMIT_PERCENT * total:
        verdict = OK
    else:
        verdict = NOT_OK
    return {"closures": closures, "denominator": total, "none": len(said_none),
            "none_cards": [c["card"] for c in said_none], "yes": len(said_yes),
            "yes_events": sum(c["answer_events"] for c in said_yes), "verdict": verdict}


# ═══ М4, М5 ════════════════════════════════════════════════════════════════════════════════════════════════
def measures_without_method(conn: sqlite3.Connection) -> list[int]:
    """Карточки мер без способа проверки, по порядку записи мер (ImproveBody.Watch.cs, MeasuresWithoutMethod)."""
    order, cards, with_method = [], {}, set()
    for mid, card, title in conn.execute(
            "SELECT m.id, m.backlog_id, t.title FROM improve_measures m "
            "LEFT JOIN backlog_tests t ON t.backlog_id = m.backlog_id ORDER BY m.id, t.id"):
        if mid not in cards:
            order.append(mid)
            cards[mid] = card
        if isinstance(title, str) and title.strip():
            with_method.add(mid)
    return [cards[mid] for mid in order if mid not in with_method]


def second_text_measures(data: dict) -> list[int]:
    """Карточки мер вида text, записанных СТРОГО позже исхода failed текстовой меры того же класса."""
    found = []
    for m in data["measures"]:
        if m["kind"] != "text" or m["created_at"] is None:
            continue
        for f in data["measures"]:
            if (f["class"] == m["class"] and f["kind"] == "text" and f["outcome"] == "failed"
                    and f["outcome_at"] is not None and m["created_at"] > f["outcome_at"]):
                found.append(m["card"])
                break
    return found


# ═══ М6 ════════════════════════════════════════════════════════════════════════════════════════════════════
def measure_m6(data: dict, span: Span, kind_at: dt.datetime | None) -> dict:
    reviews, before = [], []
    for row in data["log"]:
        if not span.holds(row["at"]):
            continue
        note = str(row["note"] or "")
        if row["to"] == "measured":
            kind = "measure"
        elif row["to"] == "assessed" and note.startswith(SKIP_NOTE):
            kind = "skip"
        else:
            continue
        item = {"log_id": row["id"], "class": row["class"], "kind": kind, "cost": row["cost"],
                "cost_kind": row["cost_kind"]}
        # раньше часа шага вида цены слово о цене было необязательным — такие строки идут отдельной строкой
        if kind_at is None or row["at"] < kind_at:
            before.append(item)
        else:
            reviews.append(item)
    n = len(reviews)
    m = sum(1 for r in reviews if r["cost"] is not None)
    h = sum(1 for r in reviews if r["cost"] is None and r["cost_kind"] == OWN_HAND)
    k = n - m - h
    total = sum(r["cost"] for r in reviews if r["cost"] is not None)
    if n == 0:
        verdict = not_counted("разборов нет")
    elif k > 0:
        verdict = NOT_OK if total > COST_LIMIT else not_counted(f"слово о цене у {m + h} из {n}")
    elif total <= COST_LIMIT:
        verdict = OK
    else:
        verdict = NOT_OK
    return {"reviews": n, "with_cost": m, "own_hand": h, "without_word": k, "tokens": total,
            "with_measure": sum(1 for r in reviews if r["kind"] == "measure"),
            "skip": sum(1 for r in reviews if r["kind"] == "skip"),
            "before_kind": {"reviews": len(before), "with_cost": sum(1 for r in before if r["cost"] is not None)},
            "kind_step_at": show(kind_at), "rows": reviews, "before_rows": before, "verdict": verdict}


# ═══ ПРАВИЛО ОСТАНОВКИ ═════════════════════════════════════════════════════════════════════════════════════
def stop_rule(data: dict, span: Span) -> dict:
    by_source = count_by([e for e in data["events"] if span.holds(e["at"])], "source", SOURCES)
    works = by_source["role"] < STOP_ROLE_BELOW and by_source["tool"] >= STOP_TOOL_AT_LEAST
    return {"by_source": by_source, "verdict": "сработало" if works else "не сработало"}


# ═══ СПРАВОЧНЫЕ СТРОКИ ═════════════════════════════════════════════════════════════════════════════════════
def past_due_undecided(conn: sqlite3.Connection, at: dt.datetime) -> int:
    """Мер без исхода с вышедшим сроком на час at — запрос PastDueUndecided службы, «сейчас» = at."""
    sql = ("SELECT COUNT(*) FROM improve_measures m JOIN improve_classes c ON c.class_key = m.class_key "
           "LEFT JOIN backlog b ON b.id = m.backlog_id WHERE " + LAST_MEASURE_FILTER + " AND " + UNDECIDED_FILTER
           + " AND datetime(m.check_due) <= datetime(?) AND b.status IS NOT 'dropped'")
    return conn.execute(sql, (show(at),)).fetchone()[0]


# ═══ КЛАССЫ БЕЗ ЖИВОГО РЕШЕНИЯ ═════════════════════════════════════════════════════════════════════════════
def no_live_decision(data: dict) -> dict:
    failed_at, skip_at = {}, {}
    for row in data["log"]:
        if row["at"] is None:
            continue
        if row["to"] == "failed":
            failed_at[row["class"]] = max(row["at"], failed_at.get(row["class"], row["at"]))
        if row["to"] == "assessed" and str(row["note"] or "").startswith(SKIP_NOTE):
            skip_at[row["class"]] = max(row["at"], skip_at.get(row["class"], row["at"]))
    last_measure: dict = {}
    for m in data["measures"]:
        last_measure[m["class"]] = m          # меры идут по номеру: последняя запись — последняя мера
    without_next, skip_failing, dropped_last = [], [], []
    for c in data["classes"]:
        key = c["key"]
        if c["state"] == "failed":
            fell = failed_at.get(key)
            later = [m for m in data["measures"] if m["class"] == key and fell is not None
                     and m["created_at"] is not None and m["created_at"] > fell]
            if not later:
                without_next.append(key)
        if c["state"] == "assessed" and key in skip_at:
            if any(e["class"] == key and e["kind"] in FAILURE_KINDS and e["at"] is not None
                   and e["at"] > skip_at[key] for e in data["events"]):
                skip_failing.append(key)
        last = last_measure.get(key)
        if last is not None and last["card_status"] == "dropped":
            dropped_last.append(key)
    return {"failed_without_next": without_next, "skip_with_failures_after": skip_failing,
            "last_measure_dropped": dropped_last}


# ═══ ПЕЧАТЬ ════════════════════════════════════════════════════════════════════════════════════════════════
def say(line: str = "") -> None:
    print(line)


def joined(counts: dict) -> str:
    return " · ".join(f"{name} {n}" for name, n in counts.items())


def few(items, limit: int = 10) -> str:
    shown = ", ".join(str(x) for x in items[:limit])
    return shown + (f" и ещё {len(items) - limit}" if len(items) > limit else "")


def cards_words(cards) -> str:
    return " ".join(f"#{c}" for c in cards) if cards else "нет"


def print_layout(layout: dict) -> None:
    say("═══ РАСКЛАДКА СОСЕДНЕГО КОНТУРА: СТРОКИ, КОТОРЫХ НЕ БЫЛО НА ЭТАПЕ 0 (в срок пилота) ═══")
    width = max(len(r) for r in NEIGHBOUR_ROWS) + 4
    ev, rv, mech = layout["events"], layout["reviews"], layout["mechanisms"]
    texts = {
        "события по видам": (f"событий {ev['total']}: {joined(ev['by_kind'])}; по источнику (source): "
                             f"{joined(ev['by_source'])}"),
        "разборы": (f"разборов {rv['total']} (оценок с мерой {rv['with_measure']} · «меру не вводим» {rv['skip']}) · "
                    f"цена числом {rv['with_cost']} · своей рукой {rv['own_hand']} · без слова о цене "
                    f"{rv['without_word']} · сумма {rv['tokens']} tokens помощников · до меры {rv['before_kind']}"),
        "новые механизмы": (f"мер {mech['total']}: по виду {joined(mech['by_kind'])}; по хозяину инструкции "
                            f"{joined(mech['by_owner'])}; по исходу verified {mech['by_outcome']['verified']} · "
                            f"failed {mech['by_outcome']['failed']} · без исхода {mech['by_outcome']['none']}"),
    }
    for row in NEIGHBOUR_ROWS:
        say(f"  {(row + ' ').ljust(width, '.')} {texts[row]}")


def print_metrics(r: dict) -> None:
    say("═══ МЕРКИ ПИЛОТА: мерка · значение · порог · исход ═══")
    m1 = r["M1"]
    value = (f"{m1['closed']} из {m1['denominator']} (verified {m1['verified']} · failed {m1['failed']})"
             if m1["denominator"] else "мер нет")
    say(f"  М1 доля мер, закрытых по доказательству · {value} · не меньше половины · {m1['verdict']}")
    say(f"       мер старше 7 суток (записаны раньше {m1['older_than']} UTC): без исхода {m1['undecided']}, "
        f"из них check/tool со сроком после часа замера: {m1['due_after_as_of']} · мер с карточкой dropped "
        f"(вне знаменателя): {m1['dropped']}")
    m2 = r["M2"]
    value = f"худший срез {m2['worst']}" if m2["cuts"] else "срезов нет"
    say(f"  М2 классы без первой оценки старше трёх суток · {value} · 0 на каждом срезе · {m2['verdict']}")
    for cut in m2["cuts"]:
        say(f"       срез недели {cut['week']} ({cut['at']} UTC): {cut['overdue']}"
            + (f" — {few(cut['classes'])}" if cut["classes"] else ""))
    m3 = r["M3"]
    value = (f"{m3['none']} из {m3['denominator']} ({percent(m3['none'], m3['denominator'])})"
             if m3["denominator"] else "закрытий нет")
    say(f"  М3 доля ответов «не было» · {value} · не больше {M3_LIMIT_PERCENT} % · {m3['verdict']}")
    say(f"       ответ «не было» (none) — карточки: {cards_words(m3['none_cards'])} · ответов «были» (yes) "
        f"{m3['yes']}, событий в них {m3['yes_events']}")
    m4 = r["M4"]
    say(f"  М4 меры без способа проверки · {m4['value']} · 0 · {m4['verdict']}"
        + (f" — карточки {cards_words(m4['cards'])}" if m4["cards"] else ""))
    m5 = r["M5"]
    say(f"  М5 вторая текстовая мера после не удержавшей текстовой · {m5['value']} · 0 · {m5['verdict']}"
        + (f" — карточки {cards_words(m5['cards'])}" if m5["cards"] else ""))
    m6 = r["M6"]
    say(f"  М6 цена разборов · разборов {m6['reviews']} · цена числом {m6['with_cost']} · своей рукой "
        f"{m6['own_hand']} · без слова о цене {m6['without_word']} · сумма {m6['tokens']} tokens помощников · "
        f"не больше 1 000 000 tokens · {m6['verdict']}")
    early = m6["before_kind"]
    before_words = (f"строки раньше шага {KIND_STEP} ({m6['kind_step_at']} UTC), в счёт выше не входят"
                    if m6["kind_step_at"] else f"шаг {KIND_STEP} не применён: все строки до меры")
    say(f"       до меры: разборов {early['reviews']} · с ценой числом {early['with_cost']} — {before_words}")
    say(f"  М7 накладные · — · — · {r['M7']['verdict']}")
    stop = r["stop"]
    say(f"  правило остановки · {joined(stop['by_source'])} · role меньше {STOP_ROLE_BELOW} и tool не меньше "
        f"{STOP_TOOL_AT_LEAST} · {stop['verdict']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="мерки пилота механизма улучшений и их пороги (план 16, этап 5) по названной копии базы; "
                    "только чтение")
    ap.add_argument("--db", help="копия базы координации (обязательно; живая база не ищется)")
    ap.add_argument("--since", help="начало пилота «ГГГГ-ММ-ДД ЧЧ:ММ:СС» UTC (обязательно)")
    ap.add_argument("--as-of", dest="as_of", help="час замера «ГГГГ-ММ-ДД ЧЧ:ММ:СС» UTC; без ключа — наибольший "
                                                  "час в базе")
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS,
                    help=f"срок пилота в сутках от --since (по умолчанию {DEFAULT_DAYS})")
    ap.add_argument("--out", help="те же числа в файл JSON")
    a = ap.parse_args(argv)

    try:
        if not a.db:
            raise Refusal("не задан ключ --db: программа считает только названную копию базы, живую базу она не ищет")
        if not a.since:
            raise Refusal("не задан ключ --since: начало пилота программа не угадывает")
        since = key_time("--since", a.since)
        db = Path(a.db)
        if not db.is_file():
            raise Refusal(f"файла базы нет: {db}")
        if a.days < 1:
            raise Refusal(f"--days {a.days}: срок пилота должен быть не меньше суток")
        size = db.stat().st_size
        sha = file_sha256(db)
        conn, open_words = open_read_only(db)
        try:
            check_columns(conn)
            as_of, as_of_source = pick_as_of(conn, a.as_of)
            if as_of < since:
                raise Refusal(f"час замера {show(as_of)} раньше начала пилота {show(since)} — считать нечего")
            unparsed = unparsed_times(conn)
            data = read_data(conn)
            nominal_to = since + dt.timedelta(days=a.days)
            span = Span(since, min(nominal_to, as_of))
            complete = as_of >= nominal_to
            elapsed = int((as_of - since).total_seconds() // 86400)
            left_new = left_new_at(data)
            methodless = measures_without_method(conn)
            second_text = second_text_measures(data)
            m6 = measure_m6(data, span, kind_step_at(conn))
            metrics = {
                "M1": measure_m1(data, span, as_of),
                "M2": measure_m2(data, left_new, since, a.days, as_of),
                "M3": measure_m3(data, span),
                "M4": {"value": len(methodless), "cards": methodless, "verdict": OK if not methodless else NOT_OK},
                "M5": {"value": len(second_text), "cards": second_text, "verdict": OK if not second_text else NOT_OK},
                "M6": m6,
                "M7": {"verdict": not_counted(M7_REASON)},
                "stop": stop_rule(data, span),
            }
            reference = {
                "past_due_undecided": past_due_undecided(conn, as_of),
                "overdue_classes": len(overdue_at(data["classes"], left_new, as_of)),
                "methodless": len(methodless),
                "failed_measures": sum(1 for m in data["measures"] if m["outcome"] == "failed"),
            }
            layout = neighbour_layout(data, span, m6)
            no_live = no_live_decision(data)
        finally:
            conn.close()
    except Refusal as exc:
        say(f"⛔ ОТКАЗ СЧИТАТЬ: {exc}. Код 2 — не посчитано, это не ноль.")
        return 2

    say("📏 МЕРКИ ПИЛОТА МЕХАНИЗМА УЛУЧШЕНИЙ (план 16, этап 5) — только чтение")
    say(f"  база ............ {db.resolve()}")
    say(f"  размер .......... {size} байт · SHA-256 {sha}")
    say(f"  открыта ......... {open_words}")
    say(f"  начало пилота ... {show(since)} UTC — задано ключом --since")
    source_words = ("наибольший час в базе (backlog_events.at, backlog.updated_at и часы таблиц механизма)"
                    if as_of_source == "data" else "задан ключом --as-of")
    say(f"  час замера ...... {show(as_of)} UTC — {source_words}")
    say(f"  срок пилота ..... {a.days} суток: с {show(span.start)} по {show(span.end)} UTC (обе границы включительно)")
    if not complete:
        say(f"срок пилота не вышел: суток прошло {elapsed} из {a.days} — исход предварительный")
    if unparsed:
        say(f"  ⚠️ часов базы, которых не разобрал datetime(): {unparsed} — ни в один срок не вошли")
    say("  повторить прогон: --db <та же база> --since "
        f"\"{show(since)}\" --as-of \"{show(as_of)}\" --days {a.days}")
    say()
    print_layout(layout)
    say()
    print_metrics(metrics)
    say()
    say("═══ СПРАВОЧНЫЕ СТРОКИ (их сличает со службой приёмка bite-improve-guard.py) ═══")
    say(f"мер без исхода с вышедшим сроком на час замера: {reference['past_due_undecided']}")
    say(f"классов без оценки старше трёх суток на час замера: {reference['overdue_classes']}")
    say(f"мер без способа проверки: {reference['methodless']}")
    say(f"мер с исходом failed: {reference['failed_measures']}")
    say()
    say("═══ КЛАССЫ БЕЗ ЖИВОГО РЕШЕНИЯ (без порога) ═══")
    say(f"  в состоянии failed без следующей меры: {len(no_live['failed_without_next'])} · «меру не вводим», а после "
        f"оценки были сбои: {len(no_live['skip_with_failures_after'])} · последняя мера с карточкой dropped: "
        f"{len(no_live['last_measure_dropped'])}")

    if a.out:
        report = {
            "tool": "measure-improve-pilot.py",
            "db": {"path": str(db.resolve()), "size_bytes": size, "sha256": sha},
            "since": show(since), "as_of": show(as_of), "as_of_source": as_of_source, "days": a.days,
            "window": {"from": show(span.start), "to": show(span.end), "nominal_to": show(nominal_to),
                       "complete": complete, "elapsed_days": elapsed},
            "timestamps_unparsed": unparsed,
            "neighbour_layout": layout, "metrics": metrics, "reference": reference, "no_live_decision": no_live,
        }
        out = Path(a.out)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8", newline="\n")
        say()
        say(f"  числа записаны: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
