#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-improve-baseline.py — приёмка замера исходного состояния measure-improve-baseline.py (план 16, этап 0).

    python vnext/prototype/bite-improve-baseline.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-improve-baseline.py --break <имя>    # одна нарочная поломка

ЧТО СУДИТСЯ. Замер считает четыре группы чисел по названной копии базы и по записям разговоров. Приёмка
сама строит во временном каталоге подложенную базу (таблицы backlog, backlog_events, phoenix_records,
rules — определения из schema/mezosync_v6.sql пакета, строки выдуманные) и подложенный каталог записей
разговоров, гоняет замер с --out и сверяет JSON с известным ответом, записанным здесь числами (KNOWN_*).
Чужая форма входит в известный ответ: заголовок ЗАГЛАВНЫМИ буквами, основа в середине слова
(«Недоделки»), запись разговора с окончаниями строк CRLF, путь программы с обратными косыми.

Случаи:
  ⓪ шапка и сводка: момент замера, окна, размер и отпечаток копии, охват записей разговоров;
     итоги таблиц группы 4 сходятся с их строками; раскладка соседнего контура — шесть строк по порядку,
     у строк без источника слова «механизма ещё нет (появится на этапе 1)», у прочих — числа своих групп
  ① группа 1 — известный ответ; слово с основой не в начале слова («Недоделки») не отобрано, заголовок
     ЗАГЛАВНЫМИ отобран; оборот «не ловит» отобран (в том числе «НЕ ЛОВЯТ», «не поймала», «не пойман», два
     пробела между словами) и в счёте по основам — своей строкой; карточка и с основой, и с оборотом
     отобрана один раз; встречные «неловкий», «не ловушка», «не ловкий», «оне ловит», «2не ловит»,
     «не. Ловит» не отобраны. Оборот сверяется здесь, а не отдельным случаем: от него зависят «отобрано»,
     состояния и возрасты — поля ①, и отделить их можно было бы только вырезав карточки оборота из сверки
  ② группа 2 — известный ответ; снятая запись памяти (alive не 'active') уроком не считается
  ③ группа 3, закрытые раньше окна 30 суток (разность окон «всё время» и «30 суток») — известный ответ;
     «принято» от самого хозяина не засчитано (такие карточки закрыты раньше окна)
  ④ группа 3, окно 30 суток — известный ответ; «не принято» от чужой роли не засчитано (такая
     карточка закрыта в окне)
  ⑤ группа 4, строки отказов обычных программ — известный ответ; успешный вызов (в том числе с
     «Exit code 0») не отказ: программы только с успешными вызовами в таблицах нет
  ⑥ группа 4: вызов программы не из каталогов контура не отказ — её нет ни в одной таблице, вызовов
     программ контура в окне и без ответа — как в известном ответе
  ⑦ группа 4: проверки (bite-, guard-, check-, measure-) — своя таблица, как в известном ответе
     (guard-all.py — и по пути с обратными косыми); в таблице отказов их нет
  ⑧ без --db — код 2 и слово «--db»; с несуществующим файлом копии — код 2
  ⑨ повторный прогон на той же копии — тот же файл --out байт в байт
  ⑩ копия базы после всех прогонов не изменилась: отпечаток SHA-256 до и после, состав каталога тот же;
     у копии в режиме WAL с пустым -wal и файлом -shm рядом — файл копии и -wal байт в байт, состав каталога
     тот же, и числа групп 1–3 у неё те же. Содержимое -shm не сверяется: копию читает служба, и рабочий
     индекс SQLite строит заново — данных копии в нём нет
  ⑪ без --transcripts группа 4 не считается и это сказано словами; группы 1–3 те же
  ⑫ с ключом --as-of момент замера берётся из ключа: возраст старейшего не закрытого замечания, начало
     окна 30 суток и окно записей разговоров сдвигаются вместе с ним (вызов ровно на границе окна — в
     окне); --as-of не той формы — код 2. Сверяется только то, чего не задевают поломки других случаев
  Код, который напечатала сама команда (вторая половина группы 4; записи — файл c/printed.jsonl):
  ⑬ строки отказов card-sync.py и pool-brief.py — известный ответ: формы echo "exit=$?", echo "код $?"
     (без знака равенства), echo rc=$? без кавычек, Write-Output "exit=$LASTEXITCODE" у PowerShell, форма с
     лишним словом (echo "refs rc=$?"), подстановка $имя в аргументе; напечатанный нуль (phoenix-trim.py)
     не отказ — его нет ни в одной таблице
  ⑭ строки отказов notes-pull.py и notes-push.py и счёт «строк не столько, сколько мест» — известный
     ответ: две печати разных форм у двух программ в одной команде; одна форма дважды при равном числе
     строк (по порядку) и при неравном (в неопределённые); строка другой формы (exit=1 при печати rc=)
     и строка exit=1 в ответе команды без печати не считаются
  ⑮ счёт «в куске команды программ несколько» — известный ответ; ни одна из программ такого куска
     (bridge-in.py, bridge-out.py), ни программа после куска без программы (memory-pack.py), ни программа
     с голым echo $? (digest.py) не попала ни в одну таблицу
  ⑯ видимый отказ с напечатанным кодом в том же ответе (lease-claim.py) — в таблице видимых один раз, в
     таблицах напечатанных его нет
  ⓪ сверяет ещё: число вызовов, где команда печатает код сама; итоги четырёх таблиц со строками; итог по
     программам (видимые и напечатанные вместе) — с четырьмя таблицами; строку «повторы класса» — с видимыми
     и напечатанными вместе; число неопределённых — с суммой двух причин

⚖️ ПОЧЕМУ ③ И ④ — РАЗНЫЕ ЧАСТИ ОДНОЙ ГРУППЫ. Итог «за всё время» включает окно 30 суток, поэтому поломка,
задевшая карточку в окне, задела бы оба итога. ④ сверяет окно 30 суток, ③ — разность «всё время минус
окно»: вместе они дают весь известный ответ группы 3, а каждая нарочная поломка задевает ровно одну часть.
По той же причине группа 4 поделена по именам программ: ⑤ — обычные программы, ⑥ — программа не из
каталогов контура, ⑦ — проверки; итоги таблиц сверяются в ⓪ со строками, а строки — в ⑤–⑦.
Вторая половина группы 4 поделена так же: у каждого из случаев ⑬–⑯ свои программы, у ⑦ — проверки
(напечатанные тоже). Нули напечатаны только у phoenix-trim.py; в ответах ⑬, ⑮ и ⑦ одна строка с числом
на место печати — поэтому образец «любая строка с числом в конце» меняет только данные ⑭. Таблицы
напечатанных держатся в пределах пяти программ и под любой одной поломкой: у всех видны первые строки.
Итог по программам и строка «повторы класса» складываются из тех же счётчиков и сверяются в ⓪ с
таблицами, а не с числами: поломка любого решения меняет их согласованно, а числа таблиц судят ⑤–⑦, ⑬–⑯.

Нарочные поломки (BREAKS): каждая правит КОПИЮ замера во временном каталоге — замена образца, который
обязан встретиться в замере ровно один раз, — и обязана провалить ровно названный случай:
  stem-anywhere ......... основа ищется в любом месте слова                 → ①
  case-sensitive-title .. заголовок сравнивается с учётом регистра         → ①
  phrase-ignored ........ оборот «не ловит» не учитывается                 → ①
  phrase-anywhere ....... «не» оборота не обязано быть отдельным словом     → ①
  retired-is-lesson ..... запись памяти — урок при любом alive              → ②
  owner-accepts-own ..... «принято» хозяина засчитывается                  → ③
  negation-ignored ...... «не» перед словом не смотрится                   → ④
  success-is-failure .... ответ со строкой «Exit code 0» — отказ            → ⑤
  any-directory ......... программа из любого каталога — программа контура → ⑥
  checks-in-failures .... проверки не выделяются в свою таблицу            → ⑦
  own-open .............. замер открывает копию сам и на запись, мимо службы → ⑩
  as-of-ignored ......... ключ --as-of читается, а момент остаётся прежним → ⑫
  printed-zero-is-failure напечатанный нуль считается отказом             → ⑬
  print-anywhere ........ печать ищется в ответе без оглядки на команду:
                          образец строки не из аргумента, а «что угодно и число» → ⑭
  several-to-first ...... кусок с двумя программами отдаётся первой       → ⑮
  visible-counted-twice . видимый отказ считается и в напечатанных         → ⑯
⚖️ success-is-failure до 12.12 делала ответ на любой вызов программы контура видимым отказом. Со второй
половиной группы 4 так нельзя: видимый отказ в напечатанные не идёт, и такая поломка опустошала бы их
таблицы при любых данных — проваливала бы и ⑦, и ⑬–⑮. Решение то же («успешный вызов не отказ»), место
уже: строка «Exit code 0» (её несёт успешный вызов save-phoenix.py).
Образец не нашёлся или нашёлся не один раз — «НЕ ЗАПУСТИЛАСЬ», код 2.

Итог — строкой; код 0 — все случаи пройдены и каждая поломка провалила ровно свой случай, 1 — нет,
2 — приёмка не смогла мерить (нет замера, схемы, образца поломки). Живой базы и настоящих записей
разговоров не касается: всё во временном каталоге mezo_stand.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале

TOOL = HERE / "measure-improve-baseline.py"
SCHEMA = HERE.parent.parent / "schema" / "mezosync_v6.sql"
NEEDED_TABLES = ("backlog", "backlog_events", "phoenix_records", "rules")
NO_MECHANISM = "механизма ещё нет (появится на этапе 1)"
CHECK_PREFIXES = ("bite-", "guard-", "check-", "measure-")
NON_CONTOUR_PROGRAM = "export-markdown.py"      # программа ⑥: вызвана не из каталога контура
SUCCESS_ONLY_PROGRAM = "save-phoenix.py"        # программа ⑤: только успешные вызовы

# (образец, замена) — образец обязан встретиться в замере ровно один раз; второе поле — случай, который
# поломка обязана провалить, и только его
BREAKS = {
    "stem-anywhere": (
        [('rf"(?<![{LETTER_OR_DIGIT}]){stem}", re.IGNORECASE) for stem in FINDING_STEMS',
          'rf"{stem}", re.IGNORECASE) for stem in FINDING_STEMS')], {"①"}),
    "case-sensitive-title": (
        [("re.IGNORECASE) for stem in FINDING_STEMS", "0) for stem in FINDING_STEMS")], {"①"}),
    "phrase-ignored": (
        [("        if FINDING_PHRASE_RE.search(title):\n            stems.append(FINDING_PHRASE)\n", "")], {"①"}),
    "phrase-anywhere": (
        [('rf"(?<![{LETTER_OR_DIGIT}])не +(?:лови|ловя|пойма)"', 'rf"не +(?:лови|ловя|пойма)"')], {"①"}),
    "retired-is-lesson": (
        [("\"AND alive = 'active'\"", '""')], {"②"}),
    "owner-accepts-own": (
        [("        if actor.casefold() == owner_key:\n            continue\n", "")], {"③"}),
    "negation-ignored": (
        [("        if previous_word(body, match.start()).casefold() == NEGATION:\n            continue\n", "")],
        {"④"}),
    "success-is-failure": (
        [("        if m and int(m.group(1)) != 0:\n", "        if m:\n")], {"⑤"}),
    "any-directory": (
        [(r"(?:\.mezosync/+scripts|vnext-tools)", r"[^/\s]+")], {"⑥"}),
    "checks-in-failures": (
        [('CHECK_PREFIXES = ("bite-", "guard-", "check-", "measure-")', "CHECK_PREFIXES = ()")], {"⑦"}),
    "own-open": (
        [("mezo_read.connect(path, __file__)", "sqlite3.connect(path)")], {"⑩"}),
    "as-of-ignored": (
        [('            return dt.datetime.strptime(given, "%Y-%m-%d %H:%M:%S"), "argument", unparsed\n',
          '            dt.datetime.strptime(given, "%Y-%m-%d %H:%M:%S")\n'
          '            return latest, "argument", unparsed\n')], {"⑫"}),
    "printed-zero-is-failure": (
        [("                            if code == 0:\n                                continue\n", "")], {"⑬"}),
    "print-anywhere": (
        [('    return re.compile("".join(pattern))\n', '    return re.compile(r"\\D*?(-?[0-9]+)")\n')], {"⑭"}),
    "several-to-first": (
        [("            if len(owners) > 1:\n                if code != 0:\n                    several += 1\n"
          "                continue\n", "")], {"⑮"}),
    "visible-counted-twice": (
        [("                            target[(program, first_line(text))] += 1\n                            continue\n",
          "                            target[(program, first_line(text))] += 1\n")], {"⑯"}),
}

# ═══ ПОДЛОЖЕННАЯ БАЗА (всё выдумано) ═════════════════════════════════════════════════════════
# Момент замера по умолчанию — самая поздняя отметка: updated_at карточки 9.
AS_OF = "2026-11-30 12:00:00"
A, B, G = "ZZALPHA", "ZZBETA", "ZZGAMMA"

# (номер, хозяин, заголовок, состояние, created_at, updated_at, reviewer)
CARDS = [
    (1, A, "Замечания приёмки по выпуску", "open", "2026-11-23 12:00:00", "2026-11-23 12:00:00", None),
    (2, B, "ДОДЕЛКИ ПОСЛЕ ПРОВЕРКИ", "in_progress", "2026-10-31 12:00:00", "2026-11-20 09:00:00", None),
    (3, A, "Находка: пропуск в отчёте", "blocked", "2026-10-01 11:00:00", "2026-10-02 10:00:00", None),
    (4, A, "Список находок недели", "done", "2026-09-01 10:00:00", "2026-09-20 10:00:00", None),
    (5, B, "Улучшить подсказку", "dropped", "2026-09-05 10:00:00", "2026-09-06 10:00:00", None),
    (6, G, "Пять доделок по карточке", "failed", "2026-09-07 10:00:00", "2026-09-08 10:00:00", None),
    (7, B, "Недоделки в окне вывода", "open", "2026-11-29 08:00:00", "2026-11-29 08:00:00", None),
    (8, G, "Сверка улучшенных правил и замечаний", "open", "2026-08-01 12:00:00", "2026-08-02 12:00:00", None),
    (9, G, "Обычная работа без признаков", "open", "2026-11-01 12:00:00", AS_OF, None),
    (10, B, "Отчёт о находках", "done", "2026-10-10 10:00:00", "2026-11-25 10:00:00", G),
    (11, A, "Закрыта хозяйкой с её же отметкой", "done", "2026-10-01 10:00:00", "2026-10-15 10:00:00", None),
    (12, B, "Закрыта, чужая роль против", "done", "2026-11-01 10:00:00", "2026-11-20 10:00:00", None),
    (13, G, "Закрыта после согласия другой роли", "done", "2026-11-02 10:00:00", "2026-11-22 10:00:00", A),
    (14, A, "Закрыта чужой рукой", "done", "2026-11-03 10:00:00", "2026-11-26 10:00:00", "  "),
    (15, B.lower(), "Хозяин записан строчными буквами", "done", "2026-10-05 10:00:00", "2026-10-20 10:00:00", None),
    (16, G, "Нет события закрытия", "done", "2026-10-04 10:00:00", "2026-10-05 10:00:00", B),
    (17, A, "Закрыта дважды", "done", "2026-09-25 10:00:00", "2026-11-28 09:00:00", B),
    (18, B, "Согласие после запятой", "done", "2026-11-10 10:00:00", "2026-11-24 10:00:00", None),
    # оборот «не ловит» (случай ①): все не закрыты и не сняты, созданы 26–29.11 — моложе 7 суток на момент
    # замера по умолчанию; группу 3, старейшую не закрытую (карточка 8) и окно 30 суток не сдвигают
    (19, A, "Проверка форм не ловит пустую строку", "open", "2026-11-26 10:00:00", "2026-11-26 10:00:00", None),
    (20, B, "Приёмки не  ловят двойной пробел", "in_progress", "2026-11-26 11:00:00", "2026-11-26 11:00:00", None),
    (21, G, "Ошибка не ловится сразу", "blocked", "2026-11-27 10:00:00", "2026-11-27 10:00:00", None),
    (22, A, "ПРОВЕРКИ НЕ ЛОВЯТ ПОВТОРЫ", "open", "2026-11-27 11:00:00", "2026-11-27 11:00:00", None),
    (23, B, "Сверка не поймала лишнюю строку", "open", "2026-11-28 10:00:00", "2026-11-28 10:00:00", None),
    (24, G, "Сбой не пойман вовремя", "open", "2026-11-28 11:00:00", "2026-11-28 11:00:00", None),
    (25, A, "Замечание: разбор не ловит кавычки", "open", "2026-11-29 10:00:00", "2026-11-29 10:00:00", None),
    # встречные: оборота нет — не отобраны
    (26, B, "Неловкий оборот в справке", "open", "2026-11-26 12:00:00", "2026-11-26 12:00:00", None),
    (27, G, "Это не ловушка для разбора", "open", "2026-11-26 13:00:00", "2026-11-26 13:00:00", None),
    (28, A, "Не ловкий ход в подписи", "open", "2026-11-27 12:00:00", "2026-11-27 12:00:00", None),
    (29, B, "Слово оне ловит чужое", "open", "2026-11-27 13:00:00", "2026-11-27 13:00:00", None),
    (30, G, "Шаг 2не ловит", "open", "2026-11-28 12:00:00", "2026-11-28 12:00:00", None),
    (31, A, "Совсем не. Ловит иногда", "open", "2026-11-29 11:00:00", "2026-11-29 11:00:00", None),
]

# (карточка, at, роль, вид, из, в, тело)
EVENTS = [
    (2, "2026-11-20 09:00:00", B, "status_change", "open", "in_progress", "взята"),
    (3, "2026-10-02 10:00:00", A, "status_change", "open", "blocked", "ждёт ответа"),
    (4, "2026-09-20 10:00:00", A, "status_change", "open", "done", "сделано"),
    (10, "2026-11-24 10:00:00", G, "comment", None, None, "проверено и принято"),
    (10, "2026-11-25 10:00:00", B, "status_change", "in_review", "done", "закрыто"),
    (11, "2026-10-14 10:00:00", A, "comment", None, None, "принято, проверила сама"),
    (11, "2026-10-15 10:00:00", A, "status_change", "open", "done", "закрыто"),
    (12, "2026-11-19 10:00:00", G, "comment", None, None, "Не принято: нет случая для пустой ленты"),
    (12, "2026-11-20 10:00:00", B, "status_change", "open", "done", "закрыто"),
    (13, "2026-11-21 10:00:00", A, "comment", None, None, "Принимаю: всё сходится"),
    (13, "2026-11-22 10:00:00", G, "status_change", "in_review", "done", "закрыто"),
    (14, "2026-11-26 10:00:00", B, "status_change", "open", "done", "закрыто чужой рукой"),
    (15, "2026-10-19 10:00:00", B, "comment", None, None, "принято"),
    (15, "2026-10-20 10:00:00", B, "status_change", "open", "done", "закрыто"),
    (16, "2026-10-05 10:00:00", G, "status_change", "open", "in_progress", "взята"),
    (17, "2026-10-01 10:00:00", B, "status_change", "open", "done", "закрыто"),
    (17, "2026-10-02 10:00:00", A, "status_change", "done", "open", "возвращено"),
    (17, "2026-11-26 10:00:00", B, "comment", None, None, "непринятое осталось в журнале"),
    (17, "2026-11-27 10:00:00", B, "reviewer_set", None, None, "приёмщик: ZZBETA, принято"),
    (17, "2026-11-28T09:00:00Z", A, "status_change", "open", "done", "закрыто"),
    (18, "2026-11-23 10:00:00", A, "comment", None, None, "не возражаю, принято"),
    (18, "2026-11-24 10:00:00", B, "status_change", "in_review", "done", "закрыто"),
]

# (роль, subject, alive, тело)
MEMORY = [
    (A, "урок", "active", "Сверять размер до записи; заведена карточка #812."),
    (A, "ошибка", "active", "Перед ответом открыть правило plain-talk и сверить слова."),
    (B, "урок", "active", "Читал ленту не целиком — пропустил записку."),
    (B, "урок", "active", "См. Карточку#77 и правило no-cut-output."),
    (G, "ошибка", "active", "Слово plain-talkx в тексте; карточка 15 без решётки."),
    (G, "урок", "revoked", "Без меры вовсе."),
    (A, "урок", "active", "Ссылка на #45 без слова и подкарточка #46."),
    (B, "наблюдение", "active", "карточка #5"),
    (G, "урок", "active", "Правило old-rule снято, но имя названо."),
    (A, "Урок", "active", "карточка #9"),
    (B, "урок", "active", "Снова не дочитал ленту до конца."),
]

# (ключ, состояние)
RULES = [("plain-talk", "active"), ("reply-form", "active"), ("no-cut-output", "active"),
         ("keep-while-needed", "active"), ("old-rule", "revoked")]

# ═══ ПОДЛОЖЕННЫЕ ЗАПИСИ РАЗГОВОРОВ ═══════════════════════════════════════════════════════════
SCRIPTS = "/home/zz/box/.mezosync/scripts/"
TOOLS = "/home/zz/box/vnext-tools/"
LONG_ERR = "ERR: " + "х" * 200


def call(call_id, ts, program_path, content, is_error=True, tool="Bash", answered=True):
    return {"id": call_id, "ts": ts, "tool": tool, "command": f"python -X utf8 {program_path} --role ZZALPHA",
            "content": content, "is_error": is_error, "answered": answered}


# Файл → (окончание строк, записи по порядку). Запись — вызов (dict) или готовая строка (str).
# В ответах нет знаков ✅ и 🔴: подробности поломок печатают первые строки ответов, а набор считает знаки.
TRANSCRIPTS = {
    "a/s1.jsonl": ("\n", [
        '{"type":"user","timestamp":"2026-11-20T09:59:00.000Z","message":{"role":"user","content":"начнём"}}',
        call("zz01", "2026-11-20T10:00:00.000Z", SCRIPTS + "read-messages.py", "Exit code 1\nERR: роль не найдена"),
        call("zz02", "2026-11-21T10:00:00.000Z", SCRIPTS + "read-messages.py", "Exit code 1\nERR: роль не найдена"),
        call("zz03", "2026-11-22T10:00:00.000Z", SCRIPTS + "read-messages.py", "Exit code 2\nОТКАЗ: нет базы",
             is_error=False),
        call("zz04", "2026-11-23T10:00:00.000Z", SCRIPTS + "read-messages.py",
             [{"type": "text", "text": "\n  \nExit code 1\nERR: долг"}]),
        call("zz05", "2026-11-23T12:00:00.000Z", SCRIPTS + "read-messages.py", "Exit code 1\nERR: долг"),
        call("zz06", "2026-11-24T10:00:00.000Z", SCRIPTS + "read-messages.py", "📬 новых записок: 0",
             is_error=False),
        call("zz07", "2026-11-25T10:00:00.000Z", SCRIPTS + "backlog.py", "Exit code 1\nERR: нет роли"),
        call("zz08", "2026-11-25T10:01:00.000Z", SCRIPTS + "backlog.py", "Exit code 1\nERR: нет роли"),
        call("zz09", "2026-11-25T10:02:00.000Z", SCRIPTS + "backlog.py", "Exit code 1\nERR: нет роли"),
        call("zz10", "2026-11-25T10:03:00.000Z", SCRIPTS + "backlog.py", "ERR: карточка не найдена\nExit code 1"),
        call("zz11", "2026-11-26T10:00:00.000Z", SCRIPTS + SUCCESS_ONLY_PROGRAM, "Exit code 0\nпамять сохранена",
             is_error=False),
        call("zz12", "2026-11-26T11:00:00.000Z", "/home/zz/pack/vnext/prototype/" + NON_CONTOUR_PROGRAM,
             "Exit code 1\nERR: нет базы"),
        call("zz13", "2026-11-26T12:00:00.000Z", TOOLS + "bite-plain-words.py", "Exit code 1\nнаходка: 1"),
        call("zz14", "2026-11-26T13:00:00.000Z", TOOLS + "measure-rhythm.py", "Exit code 2\n⛔ ОТКАЗ МЕРИТЬ"),
        call("zz15", "2026-11-26T14:00:00.000Z", SCRIPTS + "check-errors.py", "Exit code 1\nнайдено: 1"),
        call("zz16", "2026-11-26T15:00:00.000Z", SCRIPTS + "guard-all.py", "Exit code 1\nнаходок: 2"),
        {"id": "zz17", "ts": "2026-11-27T10:00:00.000Z", "tool": "Bash", "command": "git status",
         "content": "On branch main", "is_error": False, "answered": True},
        '{"type":"assistant","timestamp":"2026-11-27T10:01:00.000Z","message":{"role":"assistant",'
        '"content":[{"type":"text","text":"готово"}]}}',
    ]),
    "a/s2-crlf.jsonl": ("\r\n", [
        '{"type":"user","timestamp":"2026-11-18T08:00:00.000Z","message":{"role":"user","content":"дальше"}}',
        call("zz21", "2026-11-18T08:01:00.000Z", SCRIPTS + "write-message.py", "Exit code 1\nERR: нет файла"),
        call("zz22", "2026-11-18T08:02:00.000Z", SCRIPTS + "write-message.py", "Exit code 1\nERR: нет файла"),
        call("zz23", "2026-11-18T08:03:00.000Z", SCRIPTS + "write-message.py",
             'Traceback (most recent call last):\n  File "x.py", line 1'),
        call("zz24", "2026-11-18T08:04:00.000Z", SCRIPTS + "write-message.py", "записка записана",
             is_error=False),
        call("zz25", "2026-11-18T09:00:00.000Z", SCRIPTS + "read-phoenix.py", "Exit code 1\nERR: нет роли"),
        call("zz26", "2026-11-18T09:01:00.000Z", SCRIPTS + "read-phoenix.py", "Exit code 1\nERR: нет роли"),
        call("zz27", "2026-11-18T09:02:00.000Z", SCRIPTS + "read-phoenix.py", "Exit code 1\nERR: нет роли"),
        call("zz28", "2026-11-19T09:00:00.000Z", SCRIPTS + "set-rule.py", "Exit code 1\nERR: нет ключа"),
        call("zz29", "2026-11-19T09:01:00.000Z", SCRIPTS + "set-rule.py", "Exit code 1\nERR: нет ключа"),
        call("zz30", "2026-11-19T09:02:00.000Z", SCRIPTS + "set-rule.py", LONG_ERR),
        call("zz31", "2026-11-19T10:00:00.000Z", SCRIPTS + "track.py", "Exit code 1\nERR: нет набора"),
    ]),
    "b/sub/s3.jsonl": ("\n", [
        call("zz41", "2026-11-28T10:00:00.000Z", "E:\\zz\\box\\.mezosync\\scripts\\guard-all.py",
             "Exit code 1\nнаходок: 1", tool="PowerShell"),
        call("zz01", "2026-11-20T10:00:00.000Z", SCRIPTS + "read-messages.py", "Exit code 1\nERR: роль не найдена"),
        call("zz42", "2026-11-10T10:00:00.000Z", SCRIPTS + "read-messages.py", "Exit code 1\nERR: давно"),
        call("zz43", "2026-11-28T11:00:00.000Z", SCRIPTS + "backlog.py", "", answered=False),
        '{"type":"assistant","message":{"content":[{"type":"tool_use","id":"zz44"',
        {"id": "zz45", "ts": "2026-11-28T12:00:00.000Z", "tool": "Read",
         "command": SCRIPTS + "read-messages.py", "content": "нет такого файла", "is_error": True, "answered": True},
        call("zz46", None, SCRIPTS + "read-messages.py", "Exit code 1\nERR: без часа"),
    ]),
    "b/notes.txt": ("\n", [
        call("zz51", "2026-11-28T13:00:00.000Z", SCRIPTS + "read-messages.py", "Exit code 1\nERR: не запись"),
    ]),
}

# ── код, который напечатала сама команда: свои программы у каждого случая ─────────────────────────
CARD_SYNC, POOL_BRIEF, ZERO_ONLY = "card-sync.py", "pool-brief.py", "phoenix-trim.py"        # ⑬
NOTES_PULL, NOTES_PUSH = "notes-pull.py", "notes-push.py"                                   # ⑭
BRIDGE_IN, BRIDGE_OUT, AFTER_NO_OWNER, BARE_PRINT = "bridge-in.py", "bridge-out.py", "memory-pack.py", "digest.py"  # ⑮
VISIBLE_PRINTED = "lease-claim.py"                                                           # ⑯
PS_SCRIPTS = "D:\\zz\\box\\.mezosync\\scripts\\"
PS_TOOLS = "E:\\zz\\box\\vnext-tools\\"


def shell(call_id, minute, command, content, tool="Bash", is_error=False):
    return {"id": call_id, "ts": f"2026-11-29T08:{minute:02d}:00.000Z", "tool": tool, "command": command,
            "content": content, "is_error": is_error, "answered": True}


TRANSCRIPTS["c/printed.jsonl"] = ("\n", [
    # ⑬ — по одному месту печати на команду, в ответе одна строка с числом
    shell("zz61", 1, f"python -X utf8 {SCRIPTS}{CARD_SYNC} --role ZZALPHA > /tmp/zz-out.txt; echo \"exit=$?\"", "exit=1"),
    shell("zz62", 2, f"python {SCRIPTS}{CARD_SYNC} 2>&1 | tail -n 3; echo \"код $?\"", "готово\nкод 2"),
    shell("zz63", 3, f"python {SCRIPTS}{POOL_BRIEF}; echo rc=$?", "rc=1"),
    shell("zz64", 4, f"python {PS_SCRIPTS}{POOL_BRIEF} --role ZZALPHA; Write-Output \"exit=$LASTEXITCODE\"", "exit=1",
          tool="PowerShell"),
    shell("zz65", 5, f"python {TOOLS}{CARD_SYNC}; echo \"refs rc=$?\"", "refs rc=3"),
    shell("zz66", 6, f"python {SCRIPTS}{ZERO_ONLY}; echo \"exit=$?\"", "exit=0"),
    shell("zz67", 7, f"p=card-sync; python {SCRIPTS}{CARD_SYNC}; echo \"$p exit=$?\"", "card-sync exit=2"),
    # ⑭ — две формы у двух программ; одна форма дважды при равном и неравном числе строк; чужие строки
    shell("zz71", 11, f"python {SCRIPTS}{NOTES_PULL}; echo \"pull=$?\"; python {SCRIPTS}{NOTES_PUSH}; echo \"push=$?\"",
          "pull=1\npush=2"),
    shell("zz72", 12, f"python {SCRIPTS}{NOTES_PULL}; echo \"exit=$?\"; python {SCRIPTS}{NOTES_PUSH}; echo \"exit=$?\"",
          "exit=3\nexit=4"),
    shell("zz73", 13, f"python {SCRIPTS}{NOTES_PULL}; echo \"exit=$?\"; python {SCRIPTS}{NOTES_PUSH}; echo \"exit=$?\"",
          "exit=5"),
    shell("zz74", 14, f"python {SCRIPTS}{NOTES_PULL}; echo \"rc=$?\"", "exit=1\nrc=4"),
    shell("zz75", 15, f"python {SCRIPTS}{NOTES_PUSH} --dry-run", "exit=1\nготово"),
    # ⑮ — кусок с двумя программами; кусок без программы контура; голое echo $?
    shell("zz81", 21, f"python {SCRIPTS}{BRIDGE_IN} && python {SCRIPTS}{BRIDGE_OUT}; echo \"rc=$?\"", "rc=1"),
    shell("zz82", 22, f"git status; echo \"git=$?\"; python {SCRIPTS}{AFTER_NO_OWNER} > /tmp/zz-pack.txt", "git=1"),
    shell("zz83", 23, f"python {SCRIPTS}{BARE_PRINT}; echo $?", "1"),
    # ⑯ — видимый отказ, а код напечатан ещё и командой
    shell("zz91", 31, f"python {SCRIPTS}{VISIBLE_PRINTED} --role ZZALPHA; echo \"exit=$?\"; exit 2",
          "Exit code 2\nexit=2", is_error=True),
    # ⑦ — проверки, код которых напечатала команда
    shell("zz95", 35, f"python {TOOLS}bite-notes.py > /tmp/zz-bite.txt; echo \"exit=$?\"", "exit=1"),
    shell("zz96", 36, f"python {PS_TOOLS}guard-all.py; echo \"код $LASTEXITCODE\"", "код 2", tool="PowerShell"),
])

# ═══ ИЗВЕСТНЫЙ ОТВЕТ ═════════════════════════════════════════════════════════════════════════
KNOWN_HEAD = {"as_of": AS_OF, "as_of_source": "data", "timestamps_unparsed": 0,
              "windows": {"closed_recent_days": 30, "transcripts_days": 14}}
# Файлов *.jsonl 4 (notes.txt не в счёт); строк 71 в прежних трёх и 36 в c/printed.jsonl (18 вызовов с ответом);
# вызовов оболочки в окне 30 + 18 (все новые — 29.11). Команда печатает код сама (место с буквой есть) — 16 из
# 18 новых: без такого места zz75 (печати нет) и zz83 (только голое echo $?).
KNOWN_COVERAGE = {"files_read": 4, "lines_read": 107, "lines_unparsed": 1, "shell_calls_in_window": 48,
                  "shell_calls_outside_window": 1, "shell_calls_without_time": 1, "repeated_call_lines": 1,
                  "days": 14, "window_from": "2026-11-16 12:00:00", "window_to": AS_OF,
                  "commands_with_code_print": 16}
# Группа 1, счёт рукой. Карточек 31. По основам: замечан — 1 «Замечания», 8 «замечаний», 25 «Замечание» → 3;
# находк — 3 «Находка», 10 «находках» → 2; находок — 4 → 1; доделк — 2 «ДОДЕЛКИ» → 1; доделок — 6 → 1;
# улучш — 5 «Улучшить», 8 «улучшенных» → 2 (у 8 две основы, в «отобрано» она одна). 7 «Недоделки» — основа
# не в начале слова, не отобрана. Оборот «не ловит»: 19 «не ловит», 20 «не  ловят» (два пробела),
# 21 «не ловится», 22 «НЕ ЛОВЯТ», 23 «не поймала», 24 «не пойман», 25 «не ловит» → 7; встречные 26–31 —
# нет. Отобрано: 1–6, 8, 10 (8 шт.) и 19–25 (7 шт.) = 15; 25 — и основа, и оборот, но в «отобрано» одна.
# Состояния отобранных: закрыта 4, 10 → 2; снята 5, 6 → 2; не закрыта 1, 2, 3, 8, 19–25 → 11.
# Возраст на 30.11 12:00: до 7 — 1 (ровно 7) и 19–25 (1–4 суток) → 8; 8–30 — 2 (30); больше 30 — 3, 8 → 2.
KNOWN_FINDINGS = {
    "cards_total": 31, "selected_total": 15,
    "by_stem": {"замечан": 3, "находк": 2, "находок": 1, "доделк": 1, "доделок": 1, "улучш": 2, "не ловит": 7},
    "by_state": {"closed": 2, "dropped": 2, "open": 11},
    "open_by_age": {"up_to_7": 8, "from_8_to_30": 1, "over_30": 2}, "open_age_unparsed": 0,
    "oldest_open": {"id": 8, "age_days": 121},
    "selected_ids": [1, 2, 3, 4, 5, 6, 8, 10, 19, 20, 21, 22, 23, 24, 25],
}
KNOWN_LESSONS = {
    "lessons_total": 8, "with_card_ref": 2, "with_rule_name": 3, "with_both": 1, "without_measure": 4,
    "without_measure_by_role": {B: 2, A: 1, G: 1}, "rule_keys_total": 5,
}
KNOWN_CLOSED_ALL = {"closed_total": 10, "closed_by_owner": 8, "closed_by_other": 1, "no_closing_event": 1,
                    "owner_closed_accepted": 3, "owner_closed_not_accepted": 5,
                    "reviewer_filled": 4, "owner_closed_reviewer_filled": 3}
KNOWN_CLOSED_30 = {"closed_total": 6, "closed_by_owner": 5, "closed_by_other": 1, "no_closing_event": 0,
                   "owner_closed_accepted": 3, "owner_closed_not_accepted": 2,
                   "reviewer_filled": 3, "owner_closed_reviewer_filled": 3}
KNOWN_CLOSED_EXTRA = {"recent_days": 30, "recent_from": "2026-10-31 12:00:00", "closing_time_unparsed": 0}


def lines(*pairs):
    return [{"line": line, "count": n} for line, n in pairs]


KNOWN_FAILURE_ROWS = [
    {"program": "read-messages.py", "count": 5, "first_lines": lines(("Exit code 1", 4), ("Exit code 2", 1))},
    {"program": "backlog.py", "count": 4, "first_lines": lines(("Exit code 1", 3), ("ERR: карточка не найдена", 1))},
    {"program": "read-phoenix.py", "count": 3, "first_lines": lines(("Exit code 1", 3))},
    {"program": "set-rule.py", "count": 3, "first_lines": lines(("Exit code 1", 2), (LONG_ERR[:120], 1))},
    {"program": "write-message.py", "count": 3,
     "first_lines": lines(("Exit code 1", 2), ("Traceback (most recent call last):", 1))},
    {"program": VISIBLE_PRINTED, "count": 1, "first_lines": []},     # zz91: видимый отказ (⑯)
    {"program": "track.py", "count": 1, "first_lines": []},
]
KNOWN_CONTOUR_CALLS = {"contour_calls_in_window": 46, "contour_calls_unanswered": 1}   # 28 + 18 новых
KNOWN_CHECK_TABLE = {"total": 5, "programs": 4, "top": [
    {"program": "guard-all.py", "count": 2, "first_lines": lines(("Exit code 1", 2))},
    {"program": "bite-plain-words.py", "count": 1, "first_lines": lines(("Exit code 1", 1))},
    {"program": "check-errors.py", "count": 1, "first_lines": lines(("Exit code 1", 1))},
    {"program": "measure-rhythm.py", "count": 1, "first_lines": lines(("Exit code 2", 1))},
]}


def printed(code):
    return f"код {code} напечатан командой"


# Напечатанные командой находки проверок: zz95 bite-notes.py — exit=1; zz96 guard-all.py (PowerShell) — код 2.
KNOWN_PRINTED_CHECK_TABLE = {"total": 2, "programs": 2, "top": [
    {"program": "bite-notes.py", "count": 1, "first_lines": lines((printed(1), 1))},
    {"program": "guard-all.py", "count": 1, "first_lines": lines((printed(2), 1))},
]}
# ⑬ счёт рукой. card-sync.py: zz61 exit=1, zz62 код 2, zz65 refs rc=3, zz67 «card-sync exit=2» → 4 (код 2 — дважды);
# pool-brief.py: zz63 rc=1, zz64 exit=1 (PowerShell) → 2. phoenix-trim.py: zz66 exit=0 — нуль, не отказ.
PRINTED_13 = (CARD_SYNC, POOL_BRIEF)
KNOWN_PRINTED_13 = [
    {"program": CARD_SYNC, "count": 4, "first_lines": lines((printed(2), 2), (printed(1), 1), (printed(3), 1))},
    {"program": POOL_BRIEF, "count": 2, "first_lines": lines((printed(1), 2))},
]
# ⑭ счёт рукой. notes-pull.py: zz71 pull=1, zz72 первое exit=3 (строк 2 на 2 места — по порядку), zz74 rc=4
# (строка exit=1 — другой формы, не считается) → 3. notes-push.py: zz71 push=2, zz72 второе exit=4 → 2;
# zz75 — печати в команде нет, строка exit=1 не считается. zz73: одна строка exit=5 на два места одной
# формы — в неопределённые «строк не столько»: 1.
PRINTED_14 = (NOTES_PULL, NOTES_PUSH)
KNOWN_PRINTED_14 = [
    {"program": NOTES_PULL, "count": 3, "first_lines": lines((printed(1), 1), (printed(3), 1), (printed(4), 1))},
    {"program": NOTES_PUSH, "count": 2, "first_lines": lines((printed(2), 1), (printed(4), 1))},
]
KNOWN_LINES_MISMATCH = 1
# ⑮ счёт рукой: zz81 — в куске bridge-in.py и bridge-out.py, rc=1 → «программ несколько»: 1. zz82 — кусок
# «git status; » без программы контура: не считается. zz83 — голое echo $?: не берётся.
KNOWN_SEVERAL_PROGRAMS = 1
ABSENT_15 = (BRIDGE_IN, BRIDGE_OUT, AFTER_NO_OWNER, BARE_PRINT)
LAYOUT_ROWS = [("события по видам", None), ("разборы", None), ("строки мер по состояниям", "findings"),
               ("повторы класса", "tool_failures"), ("новые механизмы", None), ("охват", "lessons")]

# ⑫ — те же база и записи, но момент замера задан ключом: на 7 суток позже самой поздней отметки копии.
# Счёт рукой: старейшее не закрытое замечание — карточка 8 (создана 01.08 12:00 → 128 полных суток);
# окно записей — с 23.11 12:00: в нём 15 вызовов оболочки (вызов zz05 стоит ровно на границе), вне — 16;
# 18 вызовов c/printed.jsonl (29.11) — тоже в окне: 15 + 18 = 33.
AS_OF_GIVEN = "2026-12-07 12:00:00"
KNOWN_GIVEN = {"as_of": AS_OF_GIVEN, "as_of_source": "argument", "oldest_open": {"id": 8, "age_days": 128},
               "recent_from": "2026-11-07 12:00:00", "window_from": "2026-11-23 12:00:00",
               "window_to": AS_OF_GIVEN, "shell_calls_in_window": 33, "shell_calls_outside_window": 16}


class Refused(Exception):
    """Приёмке нечем мерить: код 2."""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def create_statements(schema_text: str) -> dict:
    """CREATE TABLE нужных таблиц из файла схемы: {имя: текст}. Разбор — по целым выражениям SQL."""
    found, chunk = {}, []
    for line in schema_text.splitlines(keepends=True):
        chunk.append(line)
        text = "".join(chunk)
        if not sqlite3.complete_statement(text):
            continue
        chunk = []
        bare = "\n".join(x for x in text.splitlines() if not x.strip().startswith("--"))
        m = re.match(r"\s*CREATE TABLE IF NOT EXISTS\s+[\"']?(\w+)[\"']?\s*\(", bare)
        if m and m.group(1) in NEEDED_TABLES:
            found[m.group(1)] = text
    return found


def build_db(path: Path) -> None:
    if not SCHEMA.is_file():
        raise Refused(f"нет файла схемы {SCHEMA} — подложенную базу строить не из чего")
    statements = create_statements(SCHEMA.read_text(encoding="utf-8"))
    missing = [t for t in NEEDED_TABLES if t not in statements]
    if missing:
        raise Refused(f"в {SCHEMA.name} нет определений таблиц: {', '.join(missing)}")
    conn = sqlite3.connect(path)
    try:
        for table in NEEDED_TABLES:
            conn.executescript(statements[table])
        conn.executemany("INSERT INTO backlog (id, role, title, status, created_at, updated_at, reviewer, "
                         "created_by) VALUES (?, ?, ?, ?, ?, ?, ?, 'zz')", CARDS)
        conn.executemany("INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, from_status, "
                         "to_status, body_md) VALUES (?, ?, ?, ?, ?, ?, ?)", EVENTS)
        conn.executemany("INSERT INTO phoenix_records (role, section, subject, body, body_chars, alive, "
                         "created_by) VALUES (?, 'lessons', ?, ?, ?, ?, ?)",
                         [(role, subject, body, len(body), alive, role) for role, subject, alive, body in MEMORY])
        for key, status in RULES:
            revoked = ("2026-10-01 00:00:00", "ZZALPHA", "выдуманная причина") if status == "revoked" else (None,) * 3
            conn.execute("INSERT INTO rules (rule_key, body, status, revoked_at, revoked_by, revoked_reason) "
                         "VALUES (?, ?, ?, ?, ?, ?)", (key, f"выдуманное правило {key}", status, *revoked))
        conn.commit()
    finally:
        conn.close()


def transcript_lines(entry) -> list[str]:
    if isinstance(entry, str):
        return [entry]
    use = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": entry["id"], "name": entry["tool"],
         "input": {"command": entry["command"], "description": "выдуманный вызов"}}]}}
    result = {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": entry["id"], "content": entry["content"],
         "is_error": entry["is_error"]}]}}
    if entry["ts"] is not None:
        use["timestamp"] = entry["ts"]
        result["timestamp"] = entry["ts"]
    out = [json.dumps(use, ensure_ascii=False)]
    if entry["answered"]:
        out.append(json.dumps(result, ensure_ascii=False))
    return out


def build_transcripts(root: Path) -> None:
    for rel, (newline, entries) in TRANSCRIPTS.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = [line for entry in entries for line in transcript_lines(entry)]
        path.write_bytes((newline.join(rows) + newline).encode("utf-8"))


def build_wal_twin(db: Path, folder: Path) -> Path:
    """Двойник копии в режиме WAL: рядом пустой -wal и -shm — так выглядит копия, снятая при открытом
    соединении. Строки те же: запись в журнал — только номер user_version, его замер не читает."""
    src, dst = folder / "src", folder / "copy"
    src.mkdir(parents=True)
    dst.mkdir(parents=True)
    live = src / "twin.db"
    live.write_bytes(db.read_bytes())
    conn = sqlite3.connect(live)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA user_version = 7")
        conn.commit()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        for suffix in ("", "-wal", "-shm"):
            Path(str(dst / "twin.db") + suffix).write_bytes(Path(str(live) + suffix).read_bytes())
    finally:
        conn.close()
    return dst / "twin.db"


def files_state(folder: Path) -> dict:
    """Имя → отпечаток; у рабочего индекса -shm — только «есть»: его SQLite строит заново при каждом чтении."""
    return {p.name: "есть" if p.name.endswith("-shm") else sha256(p) for p in sorted(folder.iterdir())}


def listing(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


def run(tool: Path, args: list, stand: Path) -> tuple[int, str]:
    r = subprocess.run([sys.executable, str(tool), *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=300,
                       env=mezo_stand.stand_env(stand, PYTHONIOENCODING="utf-8"))
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def diff_words(got, want) -> str:
    if got == want:
        return "сходится"
    if isinstance(got, dict) and isinstance(want, dict):
        keys = sorted(set(got) | set(want))
        bad = [f"{k}: {got.get(k)!r} ≠ {want.get(k)!r}" for k in keys if got.get(k) != want.get(k)]
        return "расходится — " + "; ".join(bad)[:600]
    return f"расходится — получено {got!r}"[:600] + f" · ждали {want!r}"[:300]


def minus(left: dict, right: dict) -> dict:
    return {k: left.get(k, 0) - right.get(k, 0) for k in set(left) | set(right)}


def is_check(name: str) -> bool:
    return name.startswith(CHECK_PREFIXES)


def combined_from(visible_top: list, printed_top: list, limit: int) -> list:
    """Итог по программам, сложенный из строк двух таблиц: так обязан сложить его замер."""
    rows: dict = {}
    for source, top in (("visible", visible_top), ("printed", printed_top)):
        for r in top:
            rows.setdefault(r["program"], {"program": r["program"], "visible": 0, "printed": 0})[source] += r["count"]
    ranked = sorted(({**r, "total": r["visible"] + r["printed"]} for r in rows.values()),
                    key=lambda r: (-r["total"], r["program"]))
    return ranked[:limit]


def judge(tool: Path, work: Path, db: Path, transcripts: Path, db_sha: str, db_size: int) -> dict:
    """Все случаи против одного экземпляра замера: {знак: (прошёл, подробность)}."""
    work.mkdir(parents=True, exist_ok=True)
    before = listing(db.parent)
    twin = build_wal_twin(db, work / "wal-twin")   # свой у каждого экземпляра: поломка own-open меняет файлы рядом с ним
    twin_before = files_state(twin.parent)
    out1, out2, out3, out_twin = (work / "out1.json", work / "out2.json", work / "out3.json",
                                  work / "out-twin.json")
    rc1, text1 = run(tool, ["--db", db, "--transcripts", transcripts, "--out", out1], work)
    rc2, _text2 = run(tool, ["--db", db, "--transcripts", transcripts, "--out", out2], work)
    rc_nodb, text_nodb = run(tool, ["--transcripts", transcripts], work)
    rc_gone, _text_gone = run(tool, ["--db", work / "нет-такой.db"], work)
    rc3, text3 = run(tool, ["--db", db, "--out", out3], work)
    rc_twin, _text_twin = run(tool, ["--db", twin, "--out", out_twin], work)
    out_given = work / "out-given.json"
    rc_given, _text_given = run(tool, ["--db", db, "--transcripts", transcripts, "--as-of", AS_OF_GIVEN,
                                       "--out", out_given], work)
    rc_badform, text_badform = run(tool, ["--db", db, "--as-of", "2026-12-07"], work)
    after = listing(db.parent)
    sha_after = sha256(db)
    twin_after = files_state(twin.parent)
    data = load(out1) if rc1 == 0 else None
    res = {}
    if data is None:
        why = f"замер не дал JSON: код {rc1}; хвост вывода: {text1[-400:]!r}"
        for mark in "⓪①②③④⑤⑥⑦⑬⑭⑮⑯":
            res[mark] = (False, why)
    else:
        tools = data.get("tool_failures") or {}
        failures = tools.get("failures") or {}
        checks = tools.get("check_findings") or {}
        p_failures = tools.get("printed_failures") or {}
        p_checks = tools.get("printed_check_findings") or {}
        f_top, c_top = failures.get("top") or [], checks.get("top") or []
        pf_top, pc_top = p_failures.get("top") or [], p_checks.get("top") or []
        unattributed = tools.get("printed_unattributed") or {}

        # ⓪ шапка, охват и сводка
        head = {k: data.get(k) for k in KNOWN_HEAD}
        coverage = {k: tools.get(k) for k in KNOWN_COVERAGE}
        sums_ok = all(t.get("total") == sum(r["count"] for r in t.get("top", []))
                      and t.get("programs") == len(t.get("top", []))
                      for t in (failures, checks, p_failures, p_checks))
        combined_want = {"programs": combined_from(f_top, pf_top, 10), "checks": combined_from(c_top, pc_top, 5)}
        combined_ok = tools.get("combined_top") == combined_want
        unattributed_ok = (unattributed.get("total") ==
                           (unattributed.get("several_programs") or 0) + (unattributed.get("lines_mismatch") or 0))
        layout = data.get("neighbour_layout") or []
        layout_ok = [(r.get("row"), r.get("source")) for r in layout] == LAYOUT_ROWS
        for r in layout:
            src, value = r.get("source"), r.get("value")
            if src is None:
                layout_ok &= value == NO_MECHANISM
            elif src == "findings":
                layout_ok &= value == data["findings"]["by_state"]
            elif src == "lessons":
                les = data["lessons"]
                layout_ok &= value == {"with_measure": les["lessons_total"] - les["without_measure"],
                                       "lessons_total": les["lessons_total"]}
            else:
                # «повторы класса» — видимые и напечатанные отказы обычных программ вместе
                programs = {r["program"] for r in f_top + pf_top}
                layout_ok &= (isinstance(value, dict)
                              and value.get("visible_total") == failures.get("total")
                              and value.get("printed_total") == p_failures.get("total")
                              and value.get("failures_total") == (failures.get("total") or 0) + (p_failures.get("total") or 0)
                              and value.get("programs") == len(programs)
                              and value.get("pairs_total") == tools.get("failure_pairs_total")
                              and value.get("pairs_repeated") == tools.get("failure_pairs_repeated")
                              and 0 <= value["pairs_repeated"] <= value["pairs_total"] <= value["failures_total"])
        db_ok = data.get("db", {}).get("sha256") == db_sha and data.get("db", {}).get("size_bytes") == db_size
        printed_ok = text1.count(NO_MECHANISM) == 3
        res["⓪"] = (head == KNOWN_HEAD and coverage == KNOWN_COVERAGE and sums_ok and layout_ok and db_ok
                    and printed_ok and combined_ok and unattributed_ok,
                    f"шапка {diff_words(head, KNOWN_HEAD)} · охват {diff_words(coverage, KNOWN_COVERAGE)} · "
                    f"итоги четырёх таблиц со строками {'сходятся' if sums_ok else 'НЕ сходятся'} · итог по программам "
                    f"с таблицами {'сходится' if combined_ok else 'НЕ сходится'} · неопределённые с суммой причин "
                    f"{'сходятся' if unattributed_ok else 'НЕ сходятся'} · раскладка "
                    f"{'сходится' if layout_ok else 'НЕ сходится'} · отпечаток и размер копии "
                    f"{'те же' if db_ok else 'ДРУГИЕ'} · «{NO_MECHANISM}» в выводе: {text1.count(NO_MECHANISM)} из 3")

        # ① группа 1
        res["①"] = (data.get("findings") == KNOWN_FINDINGS, diff_words(data.get("findings"), KNOWN_FINDINGS))
        # ② группа 2
        res["②"] = (data.get("lessons") == KNOWN_LESSONS, diff_words(data.get("lessons"), KNOWN_LESSONS))
        # ③ ④ группа 3
        closed = data.get("closed_cards") or {}
        all_time, recent = closed.get("all_time") or {}, closed.get("last_30_days") or {}
        older, older_want = minus(all_time, recent), minus(KNOWN_CLOSED_ALL, KNOWN_CLOSED_30)
        extra = {k: closed.get(k) for k in KNOWN_CLOSED_EXTRA}
        res["③"] = (older == older_want and extra == KNOWN_CLOSED_EXTRA,
                    f"закрытые раньше окна (всё время минус 30 суток) {diff_words(older, older_want)} · "
                    f"окно {diff_words(extra, KNOWN_CLOSED_EXTRA)}")
        res["④"] = (recent == KNOWN_CLOSED_30, f"окно 30 суток {diff_words(recent, KNOWN_CLOSED_30)}")
        # ⑤ обычные программы
        plain = [r for r in f_top if not is_check(r["program"]) and r["program"] != NON_CONTOUR_PROGRAM]
        success_only = [r["program"] for r in f_top + c_top if r["program"] == SUCCESS_ONLY_PROGRAM]
        res["⑤"] = (plain == KNOWN_FAILURE_ROWS and not success_only,
                    f"строки отказов обычных программ {diff_words(plain, KNOWN_FAILURE_ROWS)} · "
                    f"{SUCCESS_ONLY_PROGRAM} в таблицах: {'ЕСТЬ' if success_only else 'нет'}")
        # ⑥ программа не из каталогов контура
        foreign = [r["program"] for r in f_top + c_top if r["program"] == NON_CONTOUR_PROGRAM]
        contour = {k: tools.get(k) for k in KNOWN_CONTOUR_CALLS}
        res["⑥"] = (not foreign and contour == KNOWN_CONTOUR_CALLS,
                    f"{NON_CONTOUR_PROGRAM} в таблицах: {'ЕСТЬ' if foreign else 'нет'} · вызовы программ "
                    f"контура {diff_words(contour, KNOWN_CONTOUR_CALLS)}")
        # ⑦ проверки — своя таблица (и у видимых, и у напечатанных командой)
        checks_in_failures = [r["program"] for r in f_top + pf_top if is_check(r["program"])]
        res["⑦"] = (checks == KNOWN_CHECK_TABLE and p_checks == KNOWN_PRINTED_CHECK_TABLE and not checks_in_failures,
                    f"таблица проверок {diff_words(checks, KNOWN_CHECK_TABLE)} · напечатанные командой "
                    f"{diff_words(p_checks, KNOWN_PRINTED_CHECK_TABLE)} · проверки в таблицах отказов: "
                    f"{', '.join(checks_in_failures) or 'нет'}")

        # ⑬–⑯ код, который напечатала сама команда
        every = f_top + c_top + pf_top + pc_top
        combined_names = [r["program"] for part in (tools.get("combined_top") or {}).values() for r in part]
        rows_13 = [r for r in pf_top if r["program"] in PRINTED_13]
        zero_seen = [r["program"] for r in every if r["program"] == ZERO_ONLY] + [n for n in combined_names if n == ZERO_ONLY]
        res["⑬"] = (rows_13 == KNOWN_PRINTED_13 and not zero_seen,
                    f"строки {', '.join(PRINTED_13)} {diff_words(rows_13, KNOWN_PRINTED_13)} · "
                    f"{ZERO_ONLY} (напечатан только нуль) в таблицах: {'ЕСТЬ' if zero_seen else 'нет'}")
        rows_14 = [r for r in pf_top if r["program"] in PRINTED_14]
        mismatch = unattributed.get("lines_mismatch")
        res["⑭"] = (rows_14 == KNOWN_PRINTED_14 and mismatch == KNOWN_LINES_MISMATCH,
                    f"строки {', '.join(PRINTED_14)} {diff_words(rows_14, KNOWN_PRINTED_14)} · «строк не столько, "
                    f"сколько мест» {mismatch} (ждали {KNOWN_LINES_MISMATCH})")
        several = unattributed.get("several_programs")
        seen_15 = sorted({r["program"] for r in every if r["program"] in ABSENT_15}
                         | {n for n in combined_names if n in ABSENT_15})
        res["⑮"] = (several == KNOWN_SEVERAL_PROGRAMS and not seen_15,
                    f"«в куске программ несколько» {several} (ждали {KNOWN_SEVERAL_PROGRAMS}) · "
                    f"{', '.join(ABSENT_15)} в таблицах: {', '.join(seen_15) or 'нет'}")
        visible_rows = [r for r in f_top if r["program"] == VISIBLE_PRINTED]
        printed_rows = [r for r in pf_top + pc_top if r["program"] == VISIBLE_PRINTED]
        res["⑯"] = ([r["count"] for r in visible_rows] == [1] and not printed_rows,
                    f"{VISIBLE_PRINTED}: в видимых {[r['count'] for r in visible_rows]} (ждали [1]) · в напечатанных "
                    f"{[r['count'] for r in printed_rows] or 'нет'}")

    # ⑧ без --db и с несуществующей копией
    res["⑧"] = (rc_nodb == 2 and "--db" in text_nodb and rc_gone == 2,
                f"без --db код {rc_nodb} (слово «--db» {'есть' if '--db' in text_nodb else 'НЕТ'}) · "
                f"несуществующая копия — код {rc_gone}")
    # ⑨ повторный прогон
    same = rc1 == 0 and rc2 == 0 and out1.is_file() and out2.is_file() and out1.read_bytes() == out2.read_bytes()
    res["⑨"] = (same, f"коды {rc1} и {rc2} · файлы --out {'совпали байт в байт' if same else 'РАЗНЫЕ или их нет'}")
    # ⑩ копия не тронута; двойник в режиме WAL — файл и -wal те же, состав тот же, числа групп 1–3 те же
    data_twin = load(out_twin) if rc_twin == 0 else None
    twin_same = (data is not None and data_twin is not None
                 and all(data_twin.get(k) == data.get(k) for k in ("findings", "lessons", "closed_cards")))
    res["⑩"] = (sha_after == db_sha and before == after and twin_before == twin_after and twin_same,
                f"отпечаток {'тот же' if sha_after == db_sha else 'ДРУГОЙ'} · состав каталога копии "
                f"{'тот же' if before == after else f'был {before}, стал {after}'} · копия в режиме WAL "
                f"({', '.join(twin_before)}): файл и -wal {'те же байт в байт, состав каталога тот же' if twin_before == twin_after else 'ИЗМЕНИЛИСЬ'}, "
                f"код {rc_twin}, группы 1–3 {'те же' if twin_same else 'ДРУГИЕ или не посчитаны'}")
    # ⑪ без --transcripts
    data3 = load(out3) if rc3 == 0 else None
    if data3 is None or data is None:
        res["⑪"] = (False, f"прогон без --transcripts: код {rc3}; основной прогон: код {rc1}")
    else:
        t3 = data3.get("tool_failures") or {}
        same_groups = all(data3.get(k) == data.get(k) for k in ("findings", "lessons", "closed_cards"))
        res["⑪"] = (t3.get("computed") is False and "--transcripts" in str(t3.get("reason"))
                    and "ГРУППА 4 НЕ СЧИТАЛАСЬ" in text3 and same_groups,
                    f"группа 4 computed={t3.get('computed')!r} · причина: {t3.get('reason')!r} · "
                    f"группы 1–3 {'те же' if same_groups else 'ДРУГИЕ'}")
    # ⑫ момент замера задан ключом --as-of
    data_given = load(out_given) if rc_given == 0 else None
    badform_ok = rc_badform == 2 and "--as-of" in text_badform
    if data_given is None:
        res["⑫"] = (False, f"прогон с --as-of «{AS_OF_GIVEN}»: код {rc_given}, JSON нет")
    else:
        tg = data_given.get("tool_failures") or {}
        got = {"as_of": data_given.get("as_of"), "as_of_source": data_given.get("as_of_source"),
               "oldest_open": (data_given.get("findings") or {}).get("oldest_open"),
               "recent_from": (data_given.get("closed_cards") or {}).get("recent_from"),
               "window_from": tg.get("window_from"), "window_to": tg.get("window_to"),
               "shell_calls_in_window": tg.get("shell_calls_in_window"),
               "shell_calls_outside_window": tg.get("shell_calls_outside_window")}
        res["⑫"] = (got == KNOWN_GIVEN and badform_ok,
                    f"с --as-of «{AS_OF_GIVEN}» {diff_words(got, KNOWN_GIVEN)} · --as-of не той формы — "
                    f"код {rc_badform} (слово «--as-of» {'есть' if '--as-of' in text_badform else 'НЕТ'})")
    return res


CASE_NAMES = {
    "⓪": "шапка и сводка: момент замера, окна, отпечаток копии, охват записей, итоги таблиц, раскладка соседнего контура",
    "①": "группа 1: известный ответ; основа в середине слова не отобрана, заголовок ЗАГЛАВНЫМИ отобран; "
         "оборот «не ловит» отобран, встречные (неловкий, не ловушка, оне ловит…) — нет",
    "②": "группа 2: известный ответ; снятая запись памяти — не урок",
    "③": "группа 3, закрытые раньше окна: известный ответ; «принято» от самого хозяина не засчитано",
    "④": "группа 3, окно 30 суток: известный ответ; «не принято» от чужой роли не засчитано",
    "⑤": "группа 4: строки отказов обычных программ — известный ответ; успешный вызов не отказ",
    "⑥": "группа 4: вызов программы не из каталогов контура не отказ",
    "⑦": "группа 4: проверки (guard-… и др.) — в своей таблице, а не в отказах",
    "⑧": "без --db — код 2 (и с несуществующей копией — код 2)",
    "⑨": "повторный прогон — тот же JSON байт в байт",
    "⑩": "копия базы после прогона не изменилась (отпечаток до и после; у копии в режиме WAL — файл и -wal)",
    "⑪": "без --transcripts группа 4 не считается, и это сказано словами",
    "⑫": "с --as-of момент замера взят из ключа: возраст, окно 30 суток и окно записей сдвинулись; не та форма — код 2",
    "⑬": "код, напечатанный командой: формы exit=, «код », rc= без кавычек, Write-Output, лишнее слово; нуль — не отказ",
    "⑭": "код, напечатанный командой: строки сличаются с образцами своей команды — по формам, по порядку, по числу",
    "⑮": "код, напечатанный командой: кусок с двумя программами — в неопределённые; кусок без программы и голое echo $? — нигде",
    "⑯": "видимый отказ с напечатанным кодом в том же ответе — один раз, в видимых",
}


def broken_copy(name: str, folder: Path) -> Path:
    text = TOOL.read_text(encoding="utf-8")
    for anchor, replacement in BREAKS[name][0]:
        n = text.count(anchor)
        if n != 1:
            raise Refused(f"поломку «{name}» вложить некуда: образец встретился в замере {n} раз, а нужно ровно 1 — "
                          f"{anchor[:80]!r}")
        text = text.replace(anchor, replacement)
    copy = mezo_stand.copy_tool(TOOL, folder)      # вместе с соседями и адресом службы: базу читает она
    copy.write_text(text, encoding="utf-8", newline="\n")
    return copy


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка замера исходного состояния measure-improve-baseline.py")
    ap.add_argument("--break", dest="break_name", choices=sorted(BREAKS),
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    print(f"⚖️ испытуется: {TOOL}")
    if not TOOL.is_file():
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: замера нет рядом с приёмкой ({TOOL}). Это не «провал» и не «принята».")
        return 2

    stand = mezo_stand.new("bite-improve-baseline-")
    fixture = stand / "fixture"
    fixture.mkdir()
    db = fixture / "copy.db"
    transcripts = stand / "transcripts"
    try:
        build_db(db)
        build_transcripts(transcripts)
        breaks = [a.break_name] if a.break_name else sorted(BREAKS)
        copies = {name: broken_copy(name, stand / "breaks" / name) for name in breaks}
    except Refused as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)
    db_sha, db_size = sha256(db), db.stat().st_size

    failed = 0
    if not a.break_name:
        res = judge(TOOL, stand / "clean", db, transcripts, db_sha, db_size)
        for mark in CASE_NAMES:
            ok, detail = res[mark]
            print(f"{'✅' if ok else '🔴'} {mark} {CASE_NAMES[mark]}")
            print(f"   {detail}")
            failed += not ok
        print()

    caught = 0
    for name in breaks:
        expected = BREAKS[name][1]
        res = judge(copies[name], stand / "runs" / name, db, transcripts, db_sha, db_size)
        red = {mark for mark, (ok, _d) in res.items() if not ok}
        exact = red == expected
        caught += exact
        print(f"{'✅' if exact else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(red)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}")
        for mark in sorted(red | expected):
            print(f"   {mark} {res[mark][1]}")

    cases_total = 0 if a.break_name else len(CASE_NAMES)
    passed = cases_total - failed
    ok = failed == 0 and caught == len(breaks)
    print(f"\n{'✅ ПРИНЯТА' if ok else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено {passed} из {cases_total} · "
          f"нарочных поломок провалили ровно свой случай {caught} из {len(breaks)}")
    return mezo_stand.finish(0 if ok else 1)


if __name__ == "__main__":
    sys.exit(main())
