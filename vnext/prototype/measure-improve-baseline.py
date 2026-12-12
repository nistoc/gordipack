#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""measure-improve-baseline.py — исходное состояние до механизма улучшений (план 16, этап 0).

Четыре группы чисел по НАЗВАННОЙ копии базы координации (SQLite) и по записям разговоров.
Программа ТОЛЬКО ЧИТАЕТ: копия открывается строкой file:...?mode=ro (uri=True) с PRAGMA query_only, а когда
журналов с данными рядом нет — ещё и с immutable=1 (иначе SQLite переписывает индекс -shm у копии в
режиме WAL; см. open_read_only); записи разговоров читаются построчно, файл целиком в память не берётся.
Пишет она один файл — названный ключом --out.

    python measure-improve-baseline.py --db <копия базы> [--as-of "ГГГГ-ММ-ДД ЧЧ:ММ:СС"]
                                       [--transcripts <каталог записей> [--days 14]] [--out <файл.json>]

ПОЧЕМУ ТОЛЬКО НАЗВАННАЯ КОПИЯ. Без --db — отказ кодом 2: живую базу программа не ищет и не открывает.
Числа нужны как исходная точка для сравнения после этапа 1; копия неподвижна, живая — нет.

МОМЕНТ ЗАМЕРА. Все возрасты — относительно него. По умолчанию это самая поздняя отметка времени
в копии: максимум из backlog_events.at и backlog.updated_at. Ключ --as-of задаёт его явно.
Системное время в расчёт не входит: повторный прогон на той же копии даёт те же числа, а файл --out —
те же байты. Отметка без часового пояса считается UTC; с поясом — переводится в UTC.

ГРУППА 1. Карточки-замечания. Карточка — замечание, если в её заголовке (backlog.title, без учёта
регистра) есть слово, НАЧИНАЮЩЕЕСЯ с одной из основ: замечан, находк, находок, доделк, доделок, улучш.
Начало слова — позиция, перед которой нет буквы (кириллица и латиница) и цифры. Либо в заголовке есть
ОБОРОТ «не ловит»: отдельное слово «не» (перед ним нет буквы и цифры), затем один или несколько пробелов,
затем слово, начинающееся с «лови», «ловя» или «пойма»; регистр не важен. Берутся «не ловит», «не ловят»,
«не ловится», «НЕ ЛОВЯТ», «не поймала», «не пойман». Не берутся «неловкий» (нет отдельного «не»),
«не ловушка» и «не ловкий» (слово после «не» начинается иначе), «оне ловит» и «2не ловит» («не» — часть
другого слова), «не. Ловит» (между словами не пробел; табуляция и неразрывный пробел тоже не пробел).
В счёте по основам оборот идёт отдельной строкой с ключом «не ловит»; карточка, подошедшая и под основу,
и под оборот, в «отобрано» считается один раз — как карточка с двумя основами. Состояния: закрыта —
done; снята — dropped, failed; не закрыта — все остальные. Для не закрытых — возраст в полных сутках
от created_at до момента замера: до 7 суток (7 включительно) · 8–30 · больше 30; старейшая — номер и
возраст. Печатаются также число по каждой основе (карточка с двумя основами — у каждой) и номера
отобранных.

ГРУППА 2. Уроки в памяти ролей без меры. Урок — запись phoenix_records с subject, равным «урок» или
«ошибка» (точное равенство), и alive = 'active'. Мера — ссылка на карточку (слово, начинающееся с
основы «карточк», и номер вида #123 вплотную, через один пробел или без него) ЛИБО имя правила свода
(значение rules.rule_key — таблица и столбец по schema/mezosync_v6.sql — отдельным словом в теле:
до и после него нет буквы и цифры; регистр имени учитывается; берутся ключи всех строк таблицы,
в каком бы состоянии правило ни было). Иначе — «без меры».

ГРУППА 3. Закрытые карточки без «принято» рукой не автора. Карточки в состоянии done. Хозяин —
backlog.role. Закрывающее событие — последнее (по часу, при равенстве — по номеру) событие
status_change с to_status = 'done'; закрыл — его actor_role. Роли сравниваются без учёта регистра.
«Принято рукой не автора» — на карточке есть событие вида comment или status_change от роли, не
равной хозяину, в теле которого есть слово, начинающееся с «принят» или «принима», и прямо перед этим
словом не стоит отдельное слово «не». Когда такое событие записано — не важно. Два окна: за всё время
и за 30 суток до момента замера по часу закрывающего события (границы включительно).
⚖️ Граница: основа «принят» берёт и «принять», и «принятие» — просьбу принять, а не саму приёмку.

ГРУППА 4. Где инструменты отказывают чаще всего. Источник — файлы *.jsonl каталога --transcripts (без
ключа группа не считается, и это печатается). Окно — --days суток до момента замера по отметке времени
строки с вызовом. Разбор строк — как у find-owner-word.py: файл открывается в UTF-8 с заменой
неразборчивого, строки читаются по одной, строка, которая не разбирается как JSON, пропускается и
считается. Отказ — вызов Bash или PowerShell, в команде которого есть путь к программе контура: файл
*.py из каталога, оканчивающегося на /.mezosync/scripts или /vnext-tools (обратные косые считаются
прямыми, подряд идущие косые — одной), а ответ на вызов помечен ошибкой либо несёт строку
«Exit code N» с N не нуль. Программа вызова — первая такая по ходу команды. Счёт — по парам
(программа, первая непустая строка ответа без краевых пробелов, до 120 знаков). Программы, чьё имя
начинается с bite-, guard-, check-, measure-, — проверки: их ненулевой код — находка, печатаются
отдельной таблицей. Один и тот же вызов (тот же номер вызова), записанный в нескольких файлах,
считается один раз; повторы называются числом.

ГРУППА 4, ВТОРАЯ ПОЛОВИНА: КОД, КОТОРЫЙ НАПЕЧАТАЛА САМА КОМАНДА. Команда часто печатает код выхода сама
(echo "exit=$?") и уводит вывод программы в файл: код программы не становится кодом команды, у ответа нет
признака ошибки, и первая половина такого отказа не видит. Правило:
  1. Ответ помечен ошибкой либо несёт «Exit code N» с N не нуль — это ВИДИМЫЙ отказ (первая половина).
     Такой вызов во вторую половину не попадает: напечатанный код в его ответе не считается ещё раз.
  2. Для остальных вызовов смотрится КОМАНДА: место печати кода — слово echo, Write-Output или Write-Host
     вне кавычек и его аргумент (до ; & | < > ) или перевода строки вне кавычек), в котором вне одинарных
     кавычек стоит $? или $LASTEXITCODE. В одинарных кавычках оболочка код не подставляет — такое место
     не берётся. Ведущие ключи echo (-n, -e) в аргумент не входят; слова аргумента склеены одним пробелом.
  3. Из аргумента строится образец строки ответа: буквенный текст как есть, на месте $? и $LASTEXITCODE —
     целое число, на месте прочих подстановок ($имя, ${…}, $(…)) — любой текст. Аргумент без единой буквы
     в буквенной части (голое echo $?) для сличения не берётся: строка из одного числа ни о чём не говорит.
     Место такое всё же есть — оно делит команду на куски (п. 5).
  4. В ответе ищутся строки (без краевых пробелов), совпадающие с образцом ЦЕЛИКОМ. Строка, похожая на
     печать кода, но без такого места в команде, не считается: она могла прийти из текста записки.
  5. Код относится к программе так: берётся кусок команды от предыдущего места печати кода (или от начала
     команды) до этого места. В куске ровно одна программа контура (одно имя, сколько бы раз оно ни
     стояло) — код её. Ни одной — это не отказ программы контура, не считается. Две и больше —
     программа не определена: отдельная строка счёта, в таблицы по программам не идёт.
  6. Одна форма печати (один и тот же образец) встречается в команде несколько раз: совпавших строк в
     ответе столько же, сколько таких мест, — сопоставляются по порядку; число другое — все ненулевые коды
     этой формы идут в «программа не определена» (строк не столько, сколько мест).
  7. Ненулевой код — отказ (у проверок — находка, своя таблица). Нуль — не отказ.
  8. Пара для счёта повторов — (программа, «код N напечатан командой»).
Печатаются ещё две таблицы того же вида, строка счёта (вызовов программ контура, где команда печатает
код сама; отказов с неопределённой программой — по двум причинам) и итог по программам: видимые и
напечатанные вместе, первые 10 обычных программ и первые 5 проверок. Строка раскладки «повторы класса»
считает видимые и напечатанные отказы обычных программ вместе.
⚖️ Границы: код, сохранённый в переменную и напечатанный позже (rc=$?; … echo "rc=$rc"), не виден;
printf не разбирается; в цепочке через && упавшая программа не определяется (в куске их две);
строка ответа, подошедшая под образцы двух разных форм, считается у каждой; $? у PowerShell печатает
True или False, а не число, — под образец не подходит и не считается; если в куске команды одна
программа контура и рядом посторонняя команда, напечатанный код отдаётся программе контура.

В КОНЦЕ — раскладка соседнего контура: его строки по порядку и что у нас есть на каждой. Где у нас
источника ещё нет — «механизма ещё нет (появится на этапе 1)», а не ноль.

КОДЫ ВЫХОДА. 0 — посчитано · 2 — считать не по чему (нет --db, нет файла, не база, нет нужной
таблицы или столбца, момент замера не задан и не выводится, нет каталога записей, неверный ключ) —
словами, чего именно. Отказ — не «ноль находок».
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Буква (кириллица и латиница) и цифра — всё, что НЕ может стоять перед началом слова.
LETTER_OR_DIGIT = "A-Za-zЀ-ӿ0-9"
LETTER_OR_DIGIT_CHAR = re.compile(f"[{LETTER_OR_DIGIT}]")

# ── группа 1 ─────────────────────────────────────────────────────────────────────────────────
FINDING_STEMS = ("замечан", "находк", "находок", "доделк", "доделок", "улучш")
FINDING_STEM_RES = {stem: re.compile(rf"(?<![{LETTER_OR_DIGIT}]){stem}", re.IGNORECASE) for stem in FINDING_STEMS}
# оборот «не ловит»: отдельное «не», один или несколько пробелов, слово с «лови», «ловя» или «пойма»
FINDING_PHRASE = "не ловит"          # его ключ в счёте по основам
FINDING_PHRASE_RE = re.compile(rf"(?<![{LETTER_OR_DIGIT}])не +(?:лови|ловя|пойма)", re.IGNORECASE)
CLOSED_STATES = ("done",)
DROPPED_STATES = ("dropped", "failed")
AGE_FIRST_MAX = 7          # «до 7 суток» — 7 включительно
AGE_SECOND_MAX = 30        # «8–30»

# ── группа 2 ─────────────────────────────────────────────────────────────────────────────────
LESSON_SUBJECTS = ("урок", "ошибка")
LESSON_SQL = ("SELECT id, role, body FROM phoenix_records WHERE subject IN (?, ?) "
              "AND alive = 'active'"
              " ORDER BY id")
CARD_REF_RE = re.compile(rf"(?<![{LETTER_OR_DIGIT}])карточк[A-Za-zЀ-ӿ]* ?#[0-9]+", re.IGNORECASE)
RULES_TABLE = "rules"      # таблица правил свода — schema/mezosync_v6.sql
RULES_KEY = "rule_key"     # её столбец ключа — там же

# ── группа 3 ─────────────────────────────────────────────────────────────────────────────────
RECENT_DAYS = 30
ACCEPT_RE = re.compile(rf"(?<![{LETTER_OR_DIGIT}])(?:принят|принима)", re.IGNORECASE)
NEGATION = "не"
ACCEPT_EVENT_TYPES = ("comment", "status_change")

# ── группа 4 ─────────────────────────────────────────────────────────────────────────────────
DEFAULT_DAYS = 14
SHELL_TOOLS = ("Bash", "PowerShell")
CONTOUR_PROGRAM_RE = re.compile(
    r"/+(?:\.mezosync/+scripts|vnext-tools)/+([^/\s\"'`;|&<>(){}]+?\.py)(?![A-Za-z0-9_])")
EXIT_CODE_RE = re.compile(r"Exit code (-?[0-9]+)")
CHECK_PREFIXES = ("bite-", "guard-", "check-", "measure-")
FIRST_LINE_MAX = 120
TOP_PROGRAMS = 15
TOP_PROGRAMS_WITH_LINES = 5
TOP_LINES = 3
# код, напечатанный самой командой
PRINT_WORDS = ("echo", "write-output", "write-host")    # слова печати; регистр не важен (PowerShell)
PRINT_WORD_BEFORE = " \t\r\n;&|({"                       # что может стоять прямо перед словом печати
ARGUMENT_END = ";&|<>)\r\n"                              # конец аргумента вне кавычек
CODE_VARIABLE_RE = re.compile(r"\?|LASTEXITCODE(?![A-Za-z0-9_])", re.IGNORECASE)   # после знака $
BASH_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
POWERSHELL_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?::[A-Za-z_][A-Za-z0-9_]*)?")    # $env:ИМЯ
SPECIAL_VARIABLES = "0123456789#@*!$-"
ECHO_OPTION_RE = re.compile(r"-[A-Za-z]+")
LETTER_RE = re.compile("[A-Za-zЀ-ӿ]")
PRINTED_LINE = "код {code} напечатан командой"
TOP_COMBINED_PROGRAMS = 10
TOP_COMBINED_CHECKS = 5

# ── раскладка соседнего контура: его строки по порядку; источник — наша группа или None ───────────
NO_MECHANISM = "механизма ещё нет (появится на этапе 1)"
NEIGHBOUR_ROWS = (
    ("события по видам", None),
    ("разборы", None),
    ("строки мер по состояниям", "findings"),
    ("повторы класса", "tool_failures"),
    ("новые механизмы", None),
    ("охват", "lessons"),
)

# Столбцы, без которых считать нельзя: их нет — отказ кодом 2, а не тихий ноль.
REQUIRED_COLUMNS = {
    "backlog": ("id", "role", "title", "status", "created_at", "updated_at", "reviewer"),
    "backlog_events": ("id", "backlog_id", "at", "actor_role", "event_type", "to_status", "body_md"),
    "phoenix_records": ("id", "role", "subject", "body", "alive"),
    RULES_TABLE: (RULES_KEY,),
}


class Refusal(Exception):
    """Считать не по чему: причина словами, код выхода 2."""


def parse_time(value) -> dt.datetime | None:
    """Отметка времени копии или записи разговора → наивное время UTC; не разобралась — None."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        moment = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is not None:
        moment = moment.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return moment


def show_time(moment: dt.datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def full_days(start: dt.datetime, end: dt.datetime) -> int:
    """Полные сутки от start до end (с округлением вниз)."""
    return int((end - start).total_seconds() // 86400)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def journal_with_data(path: Path) -> list[str]:
    """Файлы журнала рядом с копией, в которых есть данные (-wal, -journal не пустые)."""
    found = []
    for suffix in ("-wal", "-journal"):
        side = Path(str(path) + suffix)
        if side.is_file() and side.stat().st_size > 0:
            found.append(side.name)
    return found


def open_read_only(path: Path) -> tuple[sqlite3.Connection, str]:
    """Копия — только на чтение: file:...?mode=ro, uri=True. (соединение, как открыта — словами)

    Проба 2026-12-12 на копии в режиме WAL с пустым -wal и файлом -shm рядом: при одном mode=ro файл базы
    и -wal остались байт в байт, но SQLite переписал индекс -shm. Когда журналы рядом пусты или их нет,
    файл базы и есть всё её содержимое — тогда добавляется immutable=1, и SQLite не трогает файлов рядом.
    Журнал с данными (непустой -wal или -journal) читать надо — тогда только mode=ro, и это печатается.
    """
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
        raise Refusal(f"копию не открыть только на чтение: {type(exc).__name__}: {exc}") from exc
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
        raise Refusal("в копии нет того, по чему считать: " + "; ".join(missing))


def pick_as_of(conn: sqlite3.Connection, given: str | None) -> tuple[dt.datetime, str, int]:
    """(момент, откуда он, сколько отметок копии не разобралось)."""
    unparsed = 0
    latest = None
    for (value,) in conn.execute("SELECT at FROM backlog_events UNION ALL SELECT updated_at FROM backlog"):
        moment = parse_time(value)
        if moment is None:
            unparsed += 1
        elif latest is None or moment > latest:
            latest = moment
    if given is not None:
        try:
            return dt.datetime.strptime(given, "%Y-%m-%d %H:%M:%S"), "argument", unparsed
        except ValueError as exc:
            raise Refusal(f"--as-of «{given}» не разобрать: нужна форма ГГГГ-ММ-ДД ЧЧ:ММ:СС") from exc
    if latest is None:
        raise Refusal("момент замера не выводится: в копии нет разборчивых отметок backlog_events.at "
                      "и backlog.updated_at — задайте его ключом --as-of")
    return latest, "data", unparsed


# ═══ ГРУППА 1 ═══════════════════════════════════════════════════════════════════════════════
def measure_findings(conn: sqlite3.Connection, as_of: dt.datetime) -> dict:
    by_stem = {stem: 0 for stem in FINDING_STEMS}
    by_stem[FINDING_PHRASE] = 0
    by_state = {"closed": 0, "dropped": 0, "open": 0}
    ages = {"up_to_7": 0, "from_8_to_30": 0, "over_30": 0}
    selected = []
    oldest = None
    age_unparsed = 0
    total = 0
    for card_id, title, status, created_at in conn.execute(
            "SELECT id, title, status, created_at FROM backlog ORDER BY id"):
        total += 1
        title = title or ""
        stems = [stem for stem, rx in FINDING_STEM_RES.items() if rx.search(title)]
        if FINDING_PHRASE_RE.search(title):
            stems.append(FINDING_PHRASE)
        if not stems:
            continue
        selected.append(card_id)
        for stem in stems:
            by_stem[stem] += 1
        if status in CLOSED_STATES:
            by_state["closed"] += 1
            continue
        if status in DROPPED_STATES:
            by_state["dropped"] += 1
            continue
        by_state["open"] += 1
        created = parse_time(created_at)
        if created is None:
            age_unparsed += 1
            continue
        age = full_days(created, as_of)
        if age <= AGE_FIRST_MAX:
            ages["up_to_7"] += 1
        elif age <= AGE_SECOND_MAX:
            ages["from_8_to_30"] += 1
        else:
            ages["over_30"] += 1
        if oldest is None or age > oldest["age_days"]:
            oldest = {"id": card_id, "age_days": age}
    return {"cards_total": total, "selected_total": len(selected), "by_stem": by_stem,
            "by_state": by_state, "open_by_age": ages, "open_age_unparsed": age_unparsed,
            "oldest_open": oldest, "selected_ids": selected}


# ═══ ГРУППА 2 ═══════════════════════════════════════════════════════════════════════════════
def rule_name_re(keys: list[str]):
    keys = sorted({k for k in keys if k}, key=lambda k: (-len(k), k))
    if not keys:
        return None
    alternatives = "|".join(re.escape(k) for k in keys)
    return re.compile(rf"(?<![{LETTER_OR_DIGIT}])(?:{alternatives})(?![{LETTER_OR_DIGIT}])")


def measure_lessons(conn: sqlite3.Connection) -> dict:
    keys = [str(k) for (k,) in conn.execute(f'SELECT "{RULES_KEY}" FROM "{RULES_TABLE}"') if k is not None]
    rule_re = rule_name_re(keys)
    total = with_card = with_rule = with_both = 0
    without_by_role: Counter = Counter()
    for _id, role, body in conn.execute(LESSON_SQL, LESSON_SUBJECTS):
        total += 1
        body = body or ""
        card = bool(CARD_REF_RE.search(body))
        rule = bool(rule_re and rule_re.search(body))
        with_card += card
        with_rule += rule
        with_both += card and rule
        if not card and not rule:
            without_by_role[role or ""] += 1
    without = sum(without_by_role.values())
    ordered = dict(sorted(without_by_role.items(), key=lambda kv: (-kv[1], kv[0])))
    return {"lessons_total": total, "with_card_ref": with_card, "with_rule_name": with_rule,
            "with_both": with_both, "without_measure": without, "without_measure_by_role": ordered,
            "rule_keys_total": len(set(keys))}


# ═══ ГРУППА 3 ═══════════════════════════════════════════════════════════════════════════════
def previous_word(text: str, end: int) -> str:
    """Слово, стоящее прямо перед позицией end (через знаки, не буквы и не цифры)."""
    i = end
    while i > 0 and not LETTER_OR_DIGIT_CHAR.match(text[i - 1]):
        i -= 1
    j = i
    while j > 0 and LETTER_OR_DIGIT_CHAR.match(text[j - 1]):
        j -= 1
    return text[j:i]


def says_accepted(body: str) -> bool:
    for match in ACCEPT_RE.finditer(body):
        if previous_word(body, match.start()).casefold() == NEGATION:
            continue
        return True
    return False


def empty_window() -> dict:
    return {"closed_total": 0, "closed_by_owner": 0, "closed_by_other": 0, "no_closing_event": 0,
            "owner_closed_accepted": 0, "owner_closed_not_accepted": 0,
            "reviewer_filled": 0, "owner_closed_reviewer_filled": 0}


def measure_closed(conn: sqlite3.Connection, as_of: dt.datetime) -> dict:
    cards = {cid: {"owner": role or "", "reviewer": reviewer, "closing": None, "accepted": False}
             for cid, role, reviewer in conn.execute(
                 "SELECT id, role, reviewer FROM backlog WHERE status = 'done' ORDER BY id")}
    rows = conn.execute(
        "SELECT e.id, e.backlog_id, e.at, e.actor_role, e.event_type, e.to_status, e.body_md "
        "FROM backlog_events e JOIN backlog b ON b.id = e.backlog_id "
        "WHERE b.status = 'done' AND e.event_type IN (?, ?) ORDER BY e.id", ACCEPT_EVENT_TYPES)
    for event_id, card_id, at, actor, event_type, to_status, body in rows:
        card = cards[card_id]
        actor = actor or ""
        owner_key = card["owner"].casefold()
        if event_type == "status_change" and to_status == "done":
            moment = parse_time(at)
            key = (moment is not None, moment or dt.datetime.min, event_id)
            if card["closing"] is None or key > card["closing"]["key"]:
                card["closing"] = {"key": key, "moment": moment, "actor": actor}
        if card["accepted"]:
            continue
        if actor.casefold() == owner_key:
            continue
        if says_accepted(body or ""):
            card["accepted"] = True
    recent_from = as_of - dt.timedelta(days=RECENT_DAYS)
    windows = {"all_time": empty_window(), "last_30_days": empty_window()}
    closing_unparsed = 0
    for card in cards.values():
        closing = card["closing"]
        names = ["all_time"]
        if closing is not None and closing["moment"] is None:
            closing_unparsed += 1
        elif closing is not None and recent_from <= closing["moment"] <= as_of:
            names.append("last_30_days")
        reviewer_filled = bool(str(card["reviewer"] or "").strip())
        for name in names:
            w = windows[name]
            w["closed_total"] += 1
            w["reviewer_filled"] += reviewer_filled
            if closing is None:
                w["no_closing_event"] += 1
                continue
            if closing["actor"].casefold() != card["owner"].casefold():
                w["closed_by_other"] += 1
                continue
            w["closed_by_owner"] += 1
            w["owner_closed_reviewer_filled"] += reviewer_filled
            if card["accepted"]:
                w["owner_closed_accepted"] += 1
            else:
                w["owner_closed_not_accepted"] += 1
    return {"all_time": windows["all_time"], "last_30_days": windows["last_30_days"],
            "recent_days": RECENT_DAYS, "recent_from": show_time(recent_from),
            "closing_time_unparsed": closing_unparsed}


# ═══ ГРУППА 4 ═══════════════════════════════════════════════════════════════════════════════
def result_text(content) -> str:
    """Текст ответа на вызов: строка как есть; список — текстовые части через перевод строки."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(part.get("text", "") for part in content
                         if isinstance(part, dict) and part.get("type") == "text"
                         and isinstance(part.get("text"), str))
    return ""


def call_failed(is_error, text: str) -> bool:
    """Ответ помечен ошибкой либо несёт строку «Exit code N» с N не нуль."""
    if is_error:
        return True
    for line in text.splitlines():
        m = EXIT_CODE_RE.fullmatch(line.strip())
        if m and int(m.group(1)) != 0:
            return True
    return False


def first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:FIRST_LINE_MAX]
    return ""


def contour_program(command: str) -> str | None:
    match = CONTOUR_PROGRAM_RE.search(command.replace("\\", "/"))
    return match.group(1) if match else None


def is_check(program: str) -> bool:
    return program.startswith(CHECK_PREFIXES)


def table_of(pairs: Counter) -> dict:
    by_program: Counter = Counter()
    for (program, _line), n in pairs.items():
        by_program[program] += n
    ranked = sorted(by_program.items(), key=lambda kv: (-kv[1], kv[0]))
    top = []
    for rank, (program, n) in enumerate(ranked[:TOP_PROGRAMS]):
        lines = []
        if rank < TOP_PROGRAMS_WITH_LINES:
            mine = sorted(((line, k) for (p, line), k in pairs.items() if p == program),
                          key=lambda lk: (-lk[1], lk[0]))
            lines = [{"line": line, "count": k} for line, k in mine[:TOP_LINES]]
        top.append({"program": program, "count": n, "first_lines": lines})
    return {"total": sum(by_program.values()), "programs": len(by_program), "top": top}


def combined_rows(visible: Counter, printed: Counter, limit: int) -> list[dict]:
    """Итог по программам: видимые и напечатанные вместе, первые limit."""
    rows: dict = {}
    for source, counter in (("visible", visible), ("printed", printed)):
        for (program, _line), n in counter.items():
            rows.setdefault(program, {"program": program, "visible": 0, "printed": 0})[source] += n
    ranked = sorted(({**r, "total": r["visible"] + r["printed"]} for r in rows.values()),
                    key=lambda r: (-r["total"], r["program"]))
    return ranked[:limit]


# ── код, напечатанный самой командой ─────────────────────────────────────────────────────────
def read_dollar(command: str, i: int, tool: str) -> tuple[tuple, int]:
    """Подстановка, начатая знаком $ в позиции i: (часть образца, позиция после неё)."""
    n = len(command)
    code = CODE_VARIABLE_RE.match(command, i + 1)
    if code:
        return ("code", ""), code.end()
    if i + 1 < n and command[i + 1] in "({":
        opener = command[i + 1]
        closer = ")" if opener == "(" else "}"
        depth = 0
        for j in range(i + 1, n):
            if command[j] == opener:
                depth += 1
            elif command[j] == closer:
                depth -= 1
                if depth == 0:
                    return ("any", ""), j + 1
        return ("any", ""), n
    name = (POWERSHELL_NAME_RE if tool == "PowerShell" else BASH_NAME_RE).match(command, i + 1)
    if name:
        return ("any", ""), name.end()
    if i + 1 < n and command[i + 1] in SPECIAL_VARIABLES:
        return ("any", ""), i + 2
    return ("text", "$"), i + 1


def merge_parts(parts: list) -> list:
    merged: list = []
    for kind, text in parts:
        if kind == "text" and merged and merged[-1][0] == "text":
            merged[-1] = ("text", merged[-1][1] + text)
        else:
            merged.append((kind, text))
    return merged


def read_argument(command: str, start: int, tool: str) -> tuple[list, int]:
    """Аргумент слова печати с позиции start: (части образца, позиция конца аргумента).

    Часть — ("text", буквы) · ("code", "") на месте $? и $LASTEXITCODE · ("any", "") на месте прочих
    подстановок. Слова аргумента склеены одним пробелом, как их печатает echo; ведущие ключи (-n) отброшены.
    """
    escape = "`" if tool == "PowerShell" else "\\"
    words: list = []
    word: list | None = None
    i, n = start, len(command)
    while i < n:
        c = command[i]
        if c in " \t":
            if word is not None:
                words.append(word)
                word = None
            i += 1
            continue
        if c in ARGUMENT_END:
            break
        if word is None:
            word = []
        if c == escape and i + 1 < n:
            word.append(("text", command[i + 1]))
            i += 2
        elif c == "'":
            # одинарные кавычки: всё буквально, код не подставляется
            j = i + 1
            while j < n:
                if command[j] == "'":
                    if tool == "PowerShell" and j + 1 < n and command[j + 1] == "'":
                        word.append(("text", "'"))
                        j += 2
                        continue
                    break
                word.append(("text", command[j]))
                j += 1
            i = j + 1
        elif c == '"':
            j = i + 1
            while j < n:
                d = command[j]
                if d == '"':
                    if tool == "PowerShell" and j + 1 < n and command[j + 1] == '"':
                        word.append(("text", '"'))
                        j += 2
                        continue
                    break
                if d == escape and j + 1 < n and (tool == "PowerShell" or command[j + 1] in '$`"\\'):
                    word.append(("text", command[j + 1]))
                    j += 2
                elif d == "$":
                    part, j = read_dollar(command, j, tool)
                    word.append(part)
                else:
                    word.append(("text", d))
                    j += 1
            i = j + 1
        elif c == "$":
            part, i = read_dollar(command, i, tool)
            word.append(part)
        else:
            word.append(("text", c))
            i += 1
    if word is not None:
        words.append(word)
    words = [merge_parts(w) for w in words]
    while words and len(words[0]) == 1 and words[0][0][0] == "text" and ECHO_OPTION_RE.fullmatch(words[0][0][1]):
        words.pop(0)
    parts: list = []
    for k, w in enumerate(words):
        if k:
            parts.append(("text", " "))
        parts.extend(w)
    parts = merge_parts(parts)
    if parts and parts[0][0] == "text":
        parts[0] = ("text", parts[0][1].lstrip())
    if parts and parts[-1][0] == "text":
        parts[-1] = ("text", parts[-1][1].rstrip())
    return [p for p in parts if p != ("text", "")], i


def print_word_at(command: str, i: int) -> str | None:
    """Слово печати (echo, Write-Output, Write-Host) в позиции i — если оно стоит отдельным словом."""
    if i > 0 and command[i - 1] not in PRINT_WORD_BEFORE:
        return None
    for word in PRINT_WORDS:
        end = i + len(word)
        if command[i:end].lower() == word and end < len(command) and command[end] in " \t":
            return command[i:end]
    return None


def code_print_places(command: str, tool: str) -> list[dict]:
    """Места, где команда печатает код выхода, по порядку: {start, end, form, taken}.

    form — части образца (кортеж); taken — место берётся для сличения (в буквенной части есть буква).
    Слово печати ищется только вне кавычек."""
    escape = "`" if tool == "PowerShell" else "\\"
    places = []
    quote = None
    i, n = 0, len(command)
    while i < n:
        c = command[i]
        if quote is not None:
            if quote == '"' and c == escape and i + 1 < n:
                i += 2
                continue
            if c == quote:
                if tool == "PowerShell" and i + 1 < n and command[i + 1] == quote:
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if c == escape and i + 1 < n:
            i += 2
            continue
        if c in "'\"":
            quote = c
            i += 1
            continue
        word = print_word_at(command, i)
        if word is None:
            i += 1
            continue
        parts, end = read_argument(command, i + len(word), tool)
        if any(kind == "code" for kind, _text in parts):
            letters = "".join(text for kind, text in parts if kind == "text")
            places.append({"start": i, "end": end, "form": tuple(parts),
                           "taken": bool(LETTER_RE.search(letters))})
        i = max(end, i + len(word))
    return places


def place_regex(parts) -> re.Pattern:
    """Образец строки ответа: буквенный текст как есть, код — целое число (первое — в группе), прочее — любой текст."""
    pattern, code_seen = [], False
    for kind, text in parts:
        if kind == "text":
            pattern.append(re.escape(text))
        elif kind == "code":
            pattern.append("-?[0-9]+" if code_seen else "(-?[0-9]+)")
            code_seen = True
        else:
            pattern.append(".*?")
    return re.compile("".join(pattern))


def segment_programs(segment: str) -> list[str]:
    """Программы контура в куске команды — по порядку появления, каждое имя один раз."""
    found: list[str] = []
    for match in CONTOUR_PROGRAM_RE.finditer(segment.replace("\\", "/")):
        if match.group(1) not in found:
            found.append(match.group(1))
    return found


def printed_codes(command: str, places: list[dict], text: str) -> tuple[list, int, int]:
    """Коды, которые напечатала команда: ([(программа, код)], ненулевых «в куске программ несколько»,
    ненулевых «строк не столько, сколько мест одной формы»)."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    owners_of, previous_end = [], 0
    for place in places:
        owners_of.append(segment_programs(command[previous_end:place["start"]]))
        previous_end = place["end"]
    forms: dict = {}
    for index, place in enumerate(places):
        if place["taken"]:
            forms.setdefault(place["form"], []).append(index)
    attributed, several, mismatch = [], 0, 0
    for form, indexes in forms.items():
        regex = place_regex(form)
        codes = [int(m.group(1)) for line in lines if (m := regex.fullmatch(line))]
        if len(codes) != len(indexes):
            mismatch += sum(1 for code in codes if code != 0)
            continue
        for index, code in zip(indexes, codes):
            owners = owners_of[index]
            if not owners:
                continue
            if len(owners) > 1:
                if code != 0:
                    several += 1
                continue
            attributed.append((owners[0], code))
    return attributed, several, mismatch


def measure_transcripts(root: Path, days: int, as_of: dt.datetime) -> dict:
    window_from = as_of - dt.timedelta(days=days)
    files = sorted(p for p in root.rglob("*.jsonl") if p.is_file())
    lines_read = lines_unparsed = 0
    shell_in = shell_out = shell_no_time = 0
    contour_in = repeated = with_print = 0
    pending: dict[str, dict] = {}      # номер вызова → программа, команда, места печати кода (вызовы в окне)
    seen: set[str] = set()             # номера вызовов, уже взятых в счёт
    failures: Counter = Counter()      # (программа, первая строка) → сколько — видимые отказы
    findings: Counter = Counter()
    printed_failures: Counter = Counter()   # (программа, «код N напечатан командой») → сколько
    printed_findings: Counter = Counter()
    unattributed_several = unattributed_mismatch = 0
    for path in files:
        try:
            fh = open(path, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                lines_read += 1
                if "tool_" not in line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    lines_unparsed += 1
                    continue
                if not isinstance(rec, dict):
                    continue
                message = rec.get("message")
                content = message.get("content") if isinstance(message, dict) else None
                if not isinstance(content, list):
                    continue
                for item in content:
                    if not isinstance(item, dict):
                        continue
                    if item.get("type") == "tool_use" and item.get("name") in SHELL_TOOLS:
                        call_id = str(item.get("id") or "")
                        if call_id and call_id in seen:
                            repeated += 1
                            continue
                        seen.add(call_id)
                        moment = parse_time(rec.get("timestamp"))
                        if moment is None:
                            shell_no_time += 1
                            continue
                        if not window_from <= moment <= as_of:
                            shell_out += 1
                            continue
                        shell_in += 1
                        command = (item.get("input") or {}).get("command")
                        program = contour_program(command) if isinstance(command, str) else None
                        if program is None:
                            continue
                        contour_in += 1
                        places = code_print_places(command, item.get("name"))
                        with_print += any(place["taken"] for place in places)
                        pending[call_id] = {"program": program, "command": command, "places": places}
                    elif item.get("type") == "tool_result":
                        call = pending.pop(str(item.get("tool_use_id") or ""), None)
                        if call is None:
                            continue
                        program = call["program"]
                        text = result_text(item.get("content"))
                        if call_failed(item.get("is_error"), text):
                            # видимый отказ: во вторую половину не идёт, напечатанный код не считается ещё раз
                            target = findings if is_check(program) else failures
                            target[(program, first_line(text))] += 1
                            continue
                        attributed, several, mismatch = printed_codes(call["command"], call["places"], text)
                        unattributed_several += several
                        unattributed_mismatch += mismatch
                        for owner, code in attributed:
                            if code == 0:
                                continue
                            target = printed_findings if is_check(owner) else printed_failures
                            target[(owner, PRINTED_LINE.format(code=code))] += 1
    # повторы класса — видимые и напечатанные отказы обычных программ вместе
    combined = failures + printed_failures
    pairs_repeated = sum(1 for n in combined.values() if n >= 2)
    return {"computed": True, "transcripts_dir": str(root.resolve()), "days": days,
            "window_from": show_time(window_from), "window_to": show_time(as_of),
            "files_read": len(files), "lines_read": lines_read, "lines_unparsed": lines_unparsed,
            "shell_calls_in_window": shell_in, "shell_calls_outside_window": shell_out,
            "shell_calls_without_time": shell_no_time, "repeated_call_lines": repeated,
            "contour_calls_in_window": contour_in, "contour_calls_unanswered": len(pending),
            "failure_pairs_total": len(combined), "failure_pairs_repeated": pairs_repeated,
            "failure_programs_total": len({program for program, _line in combined}),
            "failures": table_of(failures), "check_findings": table_of(findings),
            "commands_with_code_print": with_print,
            "printed_unattributed": {"total": unattributed_several + unattributed_mismatch,
                                     "several_programs": unattributed_several,
                                     "lines_mismatch": unattributed_mismatch},
            "printed_failures": table_of(printed_failures),
            "printed_check_findings": table_of(printed_findings),
            "combined_top": {"programs": combined_rows(failures, printed_failures, TOP_COMBINED_PROGRAMS),
                             "checks": combined_rows(findings, printed_findings, TOP_COMBINED_CHECKS)}}


# ═══ РАСКЛАДКА СОСЕДНЕГО КОНТУРА ════════════════════════════════════════════════════════════
def neighbour_layout(findings: dict, lessons: dict, tools: dict) -> list[dict]:
    rows = []
    for row, source in NEIGHBOUR_ROWS:
        if source is None:
            rows.append({"row": row, "source": None, "value": NO_MECHANISM})
        elif source == "findings":
            rows.append({"row": row, "source": "findings", "value": dict(findings["by_state"])})
        elif source == "lessons":
            rows.append({"row": row, "source": "lessons",
                         "value": {"with_measure": lessons["lessons_total"] - lessons["without_measure"],
                                   "lessons_total": lessons["lessons_total"]}})
        elif not tools.get("computed"):
            rows.append({"row": row, "source": "tool_failures", "value": None})
        else:
            visible, printed = tools["failures"]["total"], tools["printed_failures"]["total"]
            rows.append({"row": row, "source": "tool_failures",
                         "value": {"failures_total": visible + printed,
                                   "visible_total": visible, "printed_total": printed,
                                   "programs": tools["failure_programs_total"],
                                   "pairs_total": tools["failure_pairs_total"],
                                   "pairs_repeated": tools["failure_pairs_repeated"]}})
    return rows


# ═══ ПЕЧАТЬ ═════════════════════════════════════════════════════════════════════════════════
def say(line: str = "") -> None:
    print(line)


def say_ids(ids: list[int], per_line: int = 16) -> None:
    for i in range(0, len(ids), per_line):
        say("      " + " ".join(f"#{n}" for n in ids[i:i + per_line]))


def print_findings(g: dict) -> None:
    say("═══ ГРУППА 1. КАРТОЧКИ-ЗАМЕЧАНИЯ (в заголовке слово, начинающееся с основы, или оборот «не ловит») ═══")
    say(f"  карточек в копии: {g['cards_total']} · отобрано: {g['selected_total']}")
    say("  по основам и обороту (карточка с двумя — у каждой, в «отобрано» — один раз): "
        + " · ".join(f"оборот «{stem}» {n}" if stem == FINDING_PHRASE else f"{stem} {n}"
                     for stem, n in g["by_stem"].items()))
    s = g["by_state"]
    say(f"  по состояниям: закрыта {s['closed']} · снята {s['dropped']} · не закрыта {s['open']}")
    a = g["open_by_age"]
    say(f"  не закрытые по возрасту (полных суток от created_at): до 7 — {a['up_to_7']} · "
        f"8–30 — {a['from_8_to_30']} · больше 30 — {a['over_30']}")
    if g["open_age_unparsed"]:
        say(f"  ⚠️ у не закрытых не разобран created_at: {g['open_age_unparsed']} — в разбивку по возрасту не вошли")
    oldest = g["oldest_open"]
    say(f"  старейшая не закрытая: карточка #{oldest['id']}, {oldest['age_days']} суток" if oldest
        else "  старейшей не закрытой нет: не закрытых с разборчивым created_at нет")
    say(f"  номера отобранных ({g['selected_total']}):")
    say_ids(g["selected_ids"])


def print_lessons(g: dict) -> None:
    say("═══ ГРУППА 2. УРОКИ В ПАМЯТИ РОЛЕЙ БЕЗ МЕРЫ ═══")
    say(f"  всего уроков: {g['lessons_total']} · со ссылкой на карточку: {g['with_card_ref']} · "
        f"с именем правила: {g['with_rule_name']} (с тем и другим: {g['with_both']}) · "
        f"без меры: {g['without_measure']}")
    by_role = g["without_measure_by_role"]
    say("  без меры по ролям: " + (" · ".join(f"{r or '(роль пуста)'} {n}" for r, n in by_role.items())
                                   if by_role else "нет"))
    say(f"  имён правил в своде (строки всех состояний): {g['rule_keys_total']}")


def print_closed(g: dict) -> None:
    say("═══ ГРУППА 3. ЗАКРЫТЫЕ КАРТОЧКИ БЕЗ «ПРИНЯТО» РУКОЙ НЕ АВТОРА ═══")
    titles = (("all_time", "за всё время"),
              ("last_30_days", f"за {g['recent_days']} суток до момента замера (с {g['recent_from']} UTC, "
                               "по часу закрывающего события)"))
    for key, title in titles:
        w = g[key]
        say(f"  {title}:")
        say(f"      закрыто {w['closed_total']} · закрыл хозяин {w['closed_by_owner']} · "
            f"закрыл не хозяин {w['closed_by_other']} · закрывающего события нет {w['no_closing_event']}")
        say(f"      из закрытых хозяином: с «принято» рукой не автора {w['owner_closed_accepted']} · "
            f"без него {w['owner_closed_not_accepted']}")
        say(f"      поле reviewer заполнено: у {w['reviewer_filled']} закрытых · "
            f"у {w['owner_closed_reviewer_filled']} закрытых хозяином")
    if g["closing_time_unparsed"]:
        say(f"  ⚠️ час закрывающего события не разобран у {g['closing_time_unparsed']} карточек — "
            "они только в окне «за всё время»")


def print_table(title: str, table: dict) -> None:
    say(f"  {title}: всего {table['total']}, программ {table['programs']}")
    if not table["top"]:
        say("      нет")
    for row in table["top"]:
        say(f"    {row['count']:>5}  {row['program']}")
        for item in row["first_lines"]:
            say(f"           {item['count']:>4} × {item['line']}")


def print_tools(g: dict) -> None:
    say("═══ ГРУППА 4. ГДЕ ИНСТРУМЕНТЫ ОТКАЗЫВАЮТ ЧАЩЕ ВСЕГО ═══")
    if not g.get("computed"):
        say(f"  ⚪ ГРУППА 4 НЕ СЧИТАЛАСЬ: {g['reason']}. Это отказ считать, а не ноль отказов.")
        return
    say(f"  записи разговоров: {g['transcripts_dir']} · файлов *.jsonl {g['files_read']} · "
        f"строк {g['lines_read']} · не разобрано {g['lines_unparsed']}")
    say(f"  окно: {g['days']} суток — с {g['window_from']} по {g['window_to']} UTC "
        "(по отметке времени строки с вызовом)")
    say(f"  вызовов оболочки (Bash, PowerShell): в окне {g['shell_calls_in_window']} · "
        f"вне окна {g['shell_calls_outside_window']} · без отметки времени {g['shell_calls_without_time']} · "
        f"повторных строк того же вызова {g['repeated_call_lines']}")
    say(f"  из них с программой контура: {g['contour_calls_in_window']} · "
        f"ответа в записях нет: {g['contour_calls_unanswered']}")
    print_table(f"отказы программ контура (первые {TOP_PROGRAMS}; первые строки ответа — у первых "
                f"{TOP_PROGRAMS_WITH_LINES})", g["failures"])
    print_table("находки проверок (bite-, guard-, check-, measure-: ненулевой код — находка, а не отказ)",
                g["check_findings"])
    u = g["printed_unattributed"]
    say(f"  команда печатает код сама (echo, Write-Output, Write-Host с $? или $LASTEXITCODE): вызовов программ "
        f"контура {g['commands_with_code_print']} · отказов с неопределённой программой {u['total']} "
        f"(в куске команды программ несколько — {u['several_programs']}; совпавших строк не столько, сколько "
        f"мест одной формы — {u['lines_mismatch']})")
    print_table("отказы, код которых напечатала сама команда (видимые отказы сюда не входят)", g["printed_failures"])
    print_table("находки проверок, код которых напечатала сама команда", g["printed_check_findings"])
    for key, title in (("programs", f"обычные программы, первые {TOP_COMBINED_PROGRAMS}"),
                       ("checks", f"проверки, первые {TOP_COMBINED_CHECKS}")):
        rows = g["combined_top"][key]
        say(f"  ИТОГ — видимые и напечатанные вместе, {title}: "
            + (" · ".join(f"{r['program']} {r['total']} ({r['visible']}+{r['printed']})" for r in rows)
               if rows else "нет"))


def print_layout(rows: list[dict], tools: dict) -> None:
    say("═══ РАСКЛАДКА СОСЕДНЕГО КОНТУРА: ЧТО У НАС ЕСТЬ НА ЕЁ СТРОКАХ ═══")
    width = max(len(r["row"]) for r in rows) + 4
    for r in rows:
        value = r["value"]
        if r["source"] is None:
            text = NO_MECHANISM
        elif r["source"] == "findings":
            text = (f"группа 1 — замечаний закрыто {value['closed']} · снято {value['dropped']} · "
                    f"не закрыто {value['open']}")
        elif r["source"] == "lessons":
            text = f"группа 2 — уроков с мерой {value['with_measure']} из {value['lessons_total']}"
        elif value is None:
            text = f"группа 4 не считалась: {tools['reason']}"
        else:
            text = (f"группа 4 — пар «программа + первая строка или напечатанный код» {value['pairs_total']}, "
                    f"из них встретились дважды и больше {value['pairs_repeated']}; отказов {value['failures_total']} "
                    f"у {value['programs']} программ (видимых {value['visible_total']}, напечатанных командой "
                    f"{value['printed_total']})")
        say(f"  {(r['row'] + ' ').ljust(width, '.')} {text}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="замер исходного состояния до механизма улучшений (план 16, этап 0): "
                    "четыре группы чисел по названной копии базы и записям разговоров; только чтение")
    ap.add_argument("--db", help="копия базы координации (обязательно; живая база не ищется)")
    ap.add_argument("--as-of", dest="as_of", help="момент замера «ГГГГ-ММ-ДД ЧЧ:ММ:СС» UTC; "
                                                  "без ключа — самая поздняя отметка копии")
    ap.add_argument("--transcripts", help="каталог записей разговоров (*.jsonl); без ключа группа 4 не считается")
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS,
                    help=f"окно группы 4 в сутках до момента замера (по умолчанию {DEFAULT_DAYS})")
    ap.add_argument("--out", help="те же числа в файл JSON")
    a = ap.parse_args(argv)

    try:
        if not a.db:
            raise Refusal("не задан ключ --db: программа считает только названную копию базы, "
                          "живую базу она не ищет")
        db = Path(a.db)
        if not db.is_file():
            raise Refusal(f"файла копии нет: {db}")
        if a.days < 1:
            raise Refusal(f"--days {a.days}: окно должно быть не меньше суток")
        transcripts = Path(a.transcripts) if a.transcripts else None
        if transcripts is not None and not transcripts.is_dir():
            raise Refusal(f"каталога записей разговоров нет: {transcripts}")
        size = db.stat().st_size
        sha = file_sha256(db)
        conn, open_words = open_read_only(db)
        try:
            check_columns(conn)
            as_of, as_of_source, unparsed = pick_as_of(conn, a.as_of)
            findings = measure_findings(conn, as_of)
            lessons = measure_lessons(conn)
            closed = measure_closed(conn, as_of)
        finally:
            conn.close()
        if transcripts is None:
            tools = {"computed": False, "reason": "не задан ключ --transcripts <каталог>"}
        else:
            tools = measure_transcripts(transcripts, a.days, as_of)
    except Refusal as exc:
        say(f"⛔ ОТКАЗ СЧИТАТЬ: {exc}. Код 2 — не посчитано, это не ноль.")
        return 2

    layout = neighbour_layout(findings, lessons, tools)
    say("📏 ЗАМЕР ИСХОДНОГО СОСТОЯНИЯ ДО МЕХАНИЗМА УЛУЧШЕНИЙ (план 16, этап 0) — только чтение")
    say(f"  копия базы ...... {db.resolve()}")
    say(f"  размер .......... {size} байт · SHA-256 {sha}")
    say(f"  открыта ......... {open_words}")
    source_words = ("самая поздняя отметка копии (backlog_events.at, backlog.updated_at)"
                    if as_of_source == "data" else "задан ключом --as-of")
    say(f"  момент замера ... {show_time(as_of)} UTC — {source_words}")
    if unparsed:
        say(f"  ⚠️ не разобрано отметок времени копии: {unparsed} — в выбор момента не вошли")
    days_words = (f"записи разговоров — {a.days} суток до него" if tools.get("computed")
                  else "записи разговоров — не считались")
    say(f"  окна ............ не закрытые замечания — возраст до момента замера · закрытые карточки — "
        f"всё время и {RECENT_DAYS} суток до него · {days_words}")
    say()
    print_findings(findings)
    say()
    print_lessons(lessons)
    say()
    print_closed(closed)
    say()
    print_tools(tools)
    say()
    print_layout(layout, tools)

    if a.out:
        report = {
            "tool": "measure-improve-baseline.py",
            "db": {"path": str(db.resolve()), "size_bytes": size, "sha256": sha},
            "as_of": show_time(as_of), "as_of_source": as_of_source, "timestamps_unparsed": unparsed,
            "windows": {"closed_recent_days": RECENT_DAYS,
                        "transcripts_days": a.days if tools.get("computed") else None},
            "findings": findings, "lessons": lessons, "closed_cards": closed,
            "tool_failures": tools, "neighbour_layout": layout,
        }
        out = Path(a.out)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8", newline="\n")
        say()
        say(f"  числа записаны: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
