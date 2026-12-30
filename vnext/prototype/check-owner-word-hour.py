#!/usr/bin/env python3
# SURFACES: owner-words
# -*- coding: utf-8 -*-
r"""check-owner-word-hour.py — час слова владельца в тексте: это час его ответа или час вопроса?

ЗАЧЕМ. Роль пишет «выбор владельца 23:53 UTC: «Сузить»», а 23:53 — час, когда ей показали окно вопросов; ответ пришёл
в 23:56:31. Час слова — доказательство права: по нему ищут запись чата, и час вопроса ведёт мимо.

    python check-owner-word-hour.py --file нота.md [--day 2026-12-04]
    python check-owner-word-hour.py --dir <каталог планов> [--dir <ещё>] [--days 3]
    python check-owner-word-hour.py --key значение.txt [--at "2026-12-04 23:56 UTC"]
    python check-owner-word-hour.py --said ответ.txt --at "2026-12-04 23:56 UTC"

ЧТО СУДИТСЯ. Предложение, где есть и «слово / выбор / ответ владельца» («владелец выбрал, ответил, сказал, решил, велел, разрешил»),
и цитата в «кавычках», и час с «UTC». Часы и даты ВНУТРИ кавычек, даже вложенных, не в счёт, как и час подписи, метки
«[РОЛЬ ЧЧ:ММ UTC]» и час самой записки в её начале («ГГГГ-ММ-ДД ЧЧ:ММ UTC · РОЛЬ»; роль — слово с латинской буквы или с двух
заглавных; другой вид судится: жирным выделен один час, с секундами, с тире).
Не судятся цитаты короче четырёх знаков («Да») и с пустой строкой внутри.
И ЦЕЛИКОМ. Час и цитата бывают в соседних предложениях, поэтому читаются ещё раздел markdown, в заголовке которого есть «слово
владельца» или другое из этих выражений, и абзац с таким выражением. Там речь бывает и о другом, поэтому о них сказано только одно:
назван час вопроса, а без даты и вчерашнего — «⚠️» с просьбой назвать дату. Часы старше трёх суток до дня текста в них не судятся
(WIDE_DAYS). Заголовок — от одной до шести «#» и пробел, вне блока кода; подчёркнутый чертой не читается. Незакрытый блок кода длится
до конца текста: заголовков ниже него нет, а раздел выше не кончается. Блок, начатый в строке самого пункта списка
(«- ```»), читается от своего закрывающего ряда: дальше с ним то же.
Нет в тексте ни одного такого места — записи чатов не открываются.
С ЧЕМ СВЕРЯЕТСЯ. С ответами в окне вопросов и с набранным человеком — их разбирает find-owner-word.py; он лежит рядом или во
втором каталоге установки (ключ prototype_install_dir файла путей).
ЧЬИ ЗАПИСИ ЧИТАЕТ. Только чатов своего контура: открытых в его каталоге или глубже. Чужие проекты той же машины не читаются (у
проекта с похожим именем — лишь первые строки: узнать, чей он); по всем ищет find-owner-word.py. Ключ --root — выбор человека:
читается ровно названное.
КАК. «в ЧЧ:ММ» — ±1 минута; «к», «до», «≤», «не позже» — ответ раньше названного часа, но не больше чем на 6 часов; «≈», «~»,
«около» — ±15 минут. День — ближайшая к часу дата предложения; даты нет — день текста, а сошёлся час и со вчерашним — тоже верно.
В разделе и абзаце у часа без даты в своём предложении пробуется, кроме этих дней, и ближайшая к нему дата раздела или абзаца;
оно кончается и на новом абзаце или пункте списка.
Предложение кончается на «.», «!», «?» и «;» перед заглавной буквой, «ёлочкой» или «*» и на «.**», «!**», «?**». Знак внутри «ёлочек» его
не кончает: «…сказал «новый!» Получено…» — одно предложение. Предложение, судимое само по себе, не кончается и сразу после цифры:
«05.12. «Беру»».
Час — «ЧЧ:ММ», за которым вскоре стоит «UTC», либо как в записи чата: «2026-03-10T09:28:42Z».
Число вида «3.12» читается датой, а «ёлочка» без пары сводится с парной и через абзац: час между ними — как внутри цитаты.
Ответ ищется не позже суток после названного часа. Слов в предложении несколько — верный час одного не оправдывает час вопроса другого.
ОТВЕТ И ЧАС ГОТОВЫМИ (--said с --at) — для программ, которые берут их ключами. В файле — ответ владельца на один вопрос, целиком:
набранное одним сообщением либо выбранное в окне, одно или всё вместе. Можно и «Вопрос: …», а с новой строки «Ответ: …»: судится то,
что за «Ответ…:», а сам вопрос с записью не сверяется. Час — минута ответа или следующая; ищется ответ за 25 часов до названного и за 25 после.
ЗНАЧЕНИЕ КЛЮЧА (--key) — для программ, где слово и его источник лежат одной строкой: «чат CORE 2026-12-04 23:56 UTC, «Сузить»».
СЛОВА — во внешних «ёлочках»; одна закрывающая закрывает и вложенную, и внешнюю. Сверяются буквы и цифры, а знаки, регистр, «е» и
«ё» и пометка «(рекомендую)» — нет. Довольно куска ответа целыми словами; многоточие стоит на месте пропущенных слов. Короче четырёх
букв и цифр («Да», «1», «1, 3») — только ответ целиком. Цитат несколько — довольно одной.
ЧАС — вне внешних «ёлочек» либо в --at (тогда часы строки не судятся): один, вида «ГГГГ-ММ-ДД ЧЧ:ММ UTC», «ДД.ММ ЧЧ:ММ UTC» (год —
нынешний или прошлый) или «…T…Z», можно с годом, секундами, запятой (KEY_HOUR); названа минута ответа или следующая. Код 5, когда рядом
другое «ЧЧ:ММ», нет даты или UTC, за «UTC» сдвиг («UTC+1»), перед часом «<», «>», «к», «до», «после», «не позже», «не раньше» и подобное
(BOUND) или где угодно вне «ёлочек» знак либо слово неточности (INEXACT): «≈», «~», «≤», «≥», «<=», «>=», «±», «около», «примерно»,
«приблизительно», «ориентировочно», «плюс-минус», «где-то», «верхняя граница», «или раньше», «или позже» — хотя бы и не о часе («≤15 слов»).
Не в счёт путь «~/», стрелка «->», скобки «чат <A>» и «>» первым знаком значения. Который из часов — час слова, программа не гадает.
КОГДА --said МОЖЕТ ОТКЛОНИТЬ ВЕРНЫЙ ОТВЕТ (перечень не полный). Своё «Ответ…:» есть и в вопросе («Берём? Ответы на выбор: А, Б»): в файл
кладут только ответ. В записи нет поля toolUseResult, а выбрано несколько или к варианту дописано своё: разбивки там нет, годится вся строка.

КОДЫ
    0 — сошлось, или судить нечего, или час не сошёлся ни с вопросом, ни с ответом (строка «⚠️» с обоими часами);
    1 — назван час вопроса: строка «🔴» несёт готовую замену; у --said — и любой другой чужой час, и ответ, которого в записях нет;
        у --key — и любой другой чужой час, когда слова найдены, и час, который ещё не наступил;
    3 — только у --key: записи прочитаны, а слов за 25 часов до названного и за 25 после в них нет; у коротких слов — нет в эту минуту;
    4 — только у --key: судить нечего, нет слов в «ёлочках» или ни одного часа;
    5 — только у --key: час назван, но не один точный;
    2 — не судила: цитаты нет в записях, своих записей нет или они не прочитаны (строка «⚠️» с причиной, у цитаты — и со счётом
        просмотренного); либо звать так нельзя. Ключ --unjudged-ok ставит вместо «не судила» код 0 — для общего прогона, где это не провал.

ПОЧЕМУ БЫСТРО. Запись долгого чата — гигабайты, а нужны часы вокруг названного. Файл дописывается только в конец, поэтому
нужный кусок ищется делением пополам по часам строк; из него берутся строки с признаком человека и с цитатой — в байтах, до
разбора JSON (кириллица бывает и как есть, и как \uXXXX).
ПОЧЕМУ ОТДЕЛЬНЫЙ ПРОЦЕСС. Чтение записи работающего чата может не вернуться, и такой процесс не снять. Читает поэтому второй
процесс, а этот ждёт его не дольше предела (FILE_LIMIT_S, SAID_LIMIT_S, DIR_LIMIT_S) и отвечает «не судила».

Ничего не пишет ни в базу, ни в записи чатов; свой временный каталог убирает.
"""
from __future__ import annotations

import argparse
import bisect
import datetime as dt
import functools
import importlib.util
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import mezo_paths

HERE = Path(__file__).resolve().parent
FINDER = "find-owner-word.py"

OK, QUESTION_HOUR, NOT_JUDGED, NO_WORDS, NO_FORM, NO_EXACT = range(6)
UTC = dt.timezone.utc
EXACT_S = 61                # «в ЧЧ:ММ»: соседняя минута — округление
ABOUT_S = 15 * 60           # «≈», «около»
LIMIT_S = 6 * 3600          # «к ЧЧ:ММ»: насколько раньше названного часа мог прийти ответ
TWIN_S = 6 * 60             # «в те же минуты» — такой же вопрос в другом чате
ANSWER_WAIT = dt.timedelta(days=1)      # сколько ждём ответа после названного часа: вопрос, заданный на ночь
SAID_NEAR = dt.timedelta(hours=25)      # у готового ответа ищем вокруг часа в обе стороны: дату путают на сутки
FILE_LIMIT_S = 30           # предел чтения записей для одного текста: его автор ждёт, обычно это секунды
SAID_LIMIT_S = 90           # для готового ответа: шаг редкий, непроверенный час в нём дороже минуты ожидания
DIR_LIMIT_S = 180           # для каталогов: слова там за разные месяцы, и читаются почти все записи
PIECE = 8 * 1024 * 1024     # кусок записи при поиске по времени; больше самого длинного блока старых строк, перенесённых
#                             в конец при продолжении чата (замер: 3,4 МБ), иначе такой блок сошёл бы за старое место
HEAD_LINES = 20             # среди скольких первых строк записи ищется рабочий каталог чата (замер: он в первых пяти)
PHRASE = 4                  # букв и цифр в словах ключа, которые ищут внутри ответа; короче — только ответ целиком
SHOWN = 5                   # столько строк «⚠️» печатается у каталогов, прочие — числом
WIDE_DAYS = dt.timedelta(days=3)        # в разделе и абзаце целиком судятся часы не старше: прежние слова сверены, когда их писали

# ── места текста ────────────────────────────────────────────────────────────────────────────────────────────
MARK = re.compile(r"(?<![^\W_])(?:слов\w{0,3}|(?:выбор|ответ)(?:\w{0,2}|ами))[*_]* [*_]*владельца|"       # «_Слово_ **владельца**» — тоже оно
                  r"владелец(?:[^.]|\.(?=\d)){0,40}?(?:выбрал|ответил|сказал|решил|велел|разрешил)", re.I)
QUOTED = re.compile(r"«[^«»]*»")
HOUR = re.compile(r"(?<![\d:.])(\d{1,2}):(\d\d)(?::(\d\d))?(?:\s?[–—-]\s?(\d{1,2}):(\d\d)(?::(\d\d))?)?(?![\d:])")
UTC_NEAR = 45               # «23:53 и 23:56 UTC»: одно «UTC» на несколько часов
ZONE = re.compile(r"UTC|(?<=:\d\d)Z\b|(?<=\d\.\d{3})Z\b")       # «2026-12-04T23:56:31.123Z» — так час лежит в записи чата; «сборка 12Z» — не час
DATE = re.compile(r"(20\d\d)-(\d\d)-(\d\d)|(?<![\d.])(\d{1,2})\.(\d\d)(?:\.(20\d\d))?(?!\.?\d)")
_DATE_BEFORE = r"(?:в\s+)?(?:(?:20\d\d-\d\d-\d\d|\d{1,2}\.\d\d(?:\.20\d\d)?)[,\sT]*)?(?:в\s+)?$"
BY_HOUR = re.compile(r"(?:\bк|\bдо|≤|не\s+позже|верхн\w+(?:\s+границ\w+)?)\s*" + _DATE_BEFORE, re.I)
ABOUT = re.compile(r"(?:≈|~|\bоколо|\bпримерно)\s*" + _DATE_BEFORE, re.I)
PARAGRAPH = re.compile(r"\n\s*\n|\n(?=\s*(?:[-·•*]|\d+[.)])\s)|\n(?=\|)")
QUOTE_SIGN = re.compile(r"^[ \t]*>[ \t]?", re.M)     # «>» у цитаты в несколько строк стоит посреди её слов
_STAMPED = r"[A-ZА-Я0-9][A-ZА-Я0-9-]{1,15},?\s+(?:до\s+)?(?:20\d\d-\d\d-\d\d\s+)?\d\d:\d\d(?::\d\d)?\s*UTC"
SIGNATURE = re.compile(r"\n[ \t]*[—–-]{1,3}[ \t]*" + _STAMPED + r"\s*\Z")      # час записки, а не слова
LABEL = re.compile(r"\[" + _STAMPED + r"\]")
SENTENCE_START = re.compile(r"[.!?]\s(?=[А-ЯЁA-Z«])")
_ENDED = r"[.!?;]\s+(?=[А-ЯЁA-Z*«])|[.!?]\*\*\s"
SENTENCE_END = re.compile(r"(?<!\d)" + _ENDED)
SENTENCE_CUT = re.compile(_ENDED + "|" + PARAGRAPH.pattern)      # в разделе и абзаце целиком: чья дата у часа
HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*))?$", re.M)
FENCED = re.compile(r"^ {0,3}(`{3,}(?=[^`\n]*$)|~{3,})[^\n]*\n.*?(?:^ {0,3}\1[`~]*[ \t]*$|\Z)", re.M | re.S)      # «#» в блоке кода — не заголовок
BLANK = re.compile(r"\n\s*\n")
# час самой записки в её первых строках: «🕐 2026-12-04 23:56 UTC · CORE»; не роль за точкой — час события, а не записки
HEADER = re.compile(r"\A(?:#[^\n]*\n)?\W*20\d\d-\d\d-\d\d \d\d:\d\d UTC(?= · (?:(?:пишет|отвечает|передаёт|передает) )?\W{0,3}(?:[A-Za-z]|[А-ЯЁ]{2}))")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("Ё", "Е").replace("ё", "е").lower()).strip(" .…")


def quotes_of(sentence: str) -> list:
    """Цитаты предложения: без жирного и пометки «рекомендую»; у сокращённой многоточием — её длинный кусок."""
    found = []
    for q in QUOTED.findall(sentence):
        q = re.sub(r"\*\*|\((?:рекомендую|recommended)\)", "", q[1:-1], flags=re.I)
        q = max(re.split(r"…|\.\.\.", q), key=len).strip(" .")
        if len(norm(q)) >= 4:
            found.append(q)
    return found


@functools.lru_cache(maxsize=2)
def dates_of(plain: str, day: dt.date) -> list:
    """Даты текста: [(начало, конец, дата)]. Дата без года — недавняя: «31.12» в январе — прошлый год, а «16.12» в тексте от 12.12 —
    чей-то срок, а не день слова. Ответ запоминается: в разделе бывают сотни часов, и каждый спрашивает о датах того же текста."""
    found = []
    for m in DATE.finditer(plain):
        try:
            if m[1]:
                date = dt.date(int(m[1]), int(m[2]), int(m[3]))
            else:
                date = dt.date(int(m[6] or day.year), int(m[5]), int(m[4]))
                if not m[6] and date > day + dt.timedelta(days=1):
                    date = date.replace(year=day.year - 1)
                    if (day - date).days > 183:
                        continue
        except ValueError:
            continue
        found.append((m.start(), m.end(), date))
    return found


def date_near(plain: str, hour, day: dt.date, start: int = 0, stop: int = sys.maxsize):
    """Ближайшая к часу дата предложения или None; start и stop — его границы в тексте."""
    near = [(hour.start() - end if end <= hour.start() else begin - hour.end(), begin, date)
            for begin, end, date in dates_of(plain, day) if start <= begin and end <= stop]
    return min(near)[2] if near else None


def from_midnight(hour, minute, second) -> dt.timedelta:
    """Час — временем от полуночи: «24:00» — это полночь следующего дня. Не час — ValueError."""
    if (int(hour), int(minute), int(second or 0)) == (24, 0, 0):
        return dt.timedelta(days=1)
    t = dt.time(int(hour), int(minute), int(second or 0))
    return dt.timedelta(hours=t.hour, minutes=t.minute, seconds=t.second)


def hours_of(plain: str, day: dt.date, cuts: tuple = ()) -> list:
    """Часы предложения: {text, mode, dated, spans: [(начало, конец)]} — по одному промежутку на каждый возможный день.

    cuts — где в тексте начинаются его предложения, когда их несколько: своя дата у часа — из своего предложения, соседняя — лишь ещё один день."""
    found = []
    for m in HOUR.finditer(plain):
        if not ZONE.search(plain, m.end(), m.end() + UTC_NEAR):
            continue
        try:
            first = from_midnight(m[1], m[2], m[3])
            last = from_midnight(m[4], m[5], m[6]) if m[4] else first
        except ValueError:
            continue
        own = bisect.bisect_right(cuts, m.start())
        before = plain[max(0, m.start() - 40, *cuts[own - 1:own]):m.start()]
        date = date_near(plain, m, day, *cuts[own - 1:own + 1])
        spans = []
        for d in ([date] if date else [day, day - dt.timedelta(days=1), *filter(None, [date_near(plain, m, day)])]):
            start, end = (dt.datetime.combine(d, dt.time(), UTC) + x for x in (first, last))
            spans.append((start, end if end >= start else end + dt.timedelta(days=1)))
        found.append({"text": m[0], "dated": date is not None, "spans": spans,
                      "mode": "к" if BY_HOUR.search(before) else "≈" if ABOUT.search(before) else "="})
    return found


def hidden(line: str) -> str:
    """Содержимое кавычек, внешних и вложенных, закрыто знаками той же длины: точка, час и дата внутри цитаты — не наши."""
    while QUOTED.search(line):
        line = QUOTED.sub(lambda m: "\1" + "x" * (len(m[0]) - 2) + "\2", line)
    return line.replace("\1", "«").replace("\2", "»")


def about_owner(text: str) -> bool:
    """Есть ли вне кавычек выражение о слове владельца — хотя бы и на двух строках, и с выделением посередине."""
    return MARK.search(hidden(" ".join(text.split()))) is not None


def wide_places(text: str, day: dt.date, source: str) -> list:
    """Раздел под заголовком о слове владельца и абзац, где оно названо, — целиком: час и цитата бывают в соседних предложениях.

    Цитаты и часы здесь не обязательно о слове владельца, поэтому судится одно: не назван ли час вопроса вместо часа ответа."""
    heads = list(HEADING.finditer(FENCED.sub(lambda m: m[0].replace("#", "x"), text)))
    areas = [text[head.start():next((h.start() for h in heads[n:] if len(h[1]) <= len(head[1])), len(text))]
             for n, head in enumerate(heads, 1) if about_owner(head[2] or "")]
    places = []
    edge = dt.datetime.combine(day, dt.time(), UTC) - WIDE_DAYS
    for area in areas + [part for part in BLANK.split(text) if about_owner(part)]:
        sentences = [" ".join(s.split()) for s in SENTENCE_CUT.split(hidden(area))]
        hours = hours_of(" ".join(sentences), day, [0, *itertools.accumulate(len(s) + 1 for s in sentences)])
        for hour in hours:
            hour["spans"] = [span for span in hour["spans"] if span[1] >= edge]
        hours = [h for h in hours if h["spans"]]
        quotes = [q for part in BLANK.split(area) for q in quotes_of(" ".join(part.split()))]
        if hours and quotes:
            places.append({"source": source, "hours": hours, "quotes": quotes, "wide": True})
    return places


def places_of(text: str, day: dt.date, source: str = "") -> list:
    """Места текста, которые можно судить: предложение с меткой, цитатой и часом; за ними — разделы и абзацы целиком."""
    places = []
    text = HEADER.sub(" ", LABEL.sub(" ", QUOTE_SIGN.sub("", SIGNATURE.sub("", text.replace("\r", "")))))
    for para in PARAGRAPH.split(text):
        line = re.sub(r"\s+", " ", para)
        plain = hidden(line)
        seen = set()
        for mark in MARK.finditer(plain):
            start = max([0] + [m.end() for m in SENTENCE_START.finditer(plain) if m.end() <= mark.start()])
            stop = SENTENCE_END.search(plain, mark.end())
            bounds = (start, stop.end() if stop else len(plain))
            if bounds in seen:
                continue
            seen.add(bounds)
            hours, quotes = hours_of(plain[slice(*bounds)], day), quotes_of(line[slice(*bounds)])
            if hours and quotes:
                places.append({"source": source, "hours": hours, "quotes": quotes})
    return places + wide_places(text, day, source)


# ── готовый ответ и час ────────────────────────────────────────────────────────────────────────────────────
RECOMMENDED = re.compile(r"\*\*|\((?:рекомендую|recommended)\)", re.I)
FINDER_NOTE = re.compile(r"⟨[^⟨⟩]*⟩(?=\W{0,9}$)")         # приписка искателя: «пришло посреди хода», «косая команда»
# «Вопрос: … Ответ владельца …: …». Двоеточие часа — не конец подписи; пределы держат время на длинном файле
ASKED_AND_SAID = re.compile(
    r"\s*[^\w«]{0,9}(?:Вопрос\w{0,3}\b(?:«[^«»]*»|[^«»:\n]|\d:\d){0,120}:.*?[\n»?.!;…)—–-][^\w«]{0,9})?"
    r"Ответ\w{0,3}\b(?:«[^«»]*»|[^«»:\n]|\d:\d){0,120}(?:(?<!\d):|:(?!\d))", re.I | re.S)
AROUND = ("«»", "“”", "„“", "„”", '""')


def bare(text: str) -> str:
    """Слова без жирного, пометки «рекомендую» и приписки искателя."""
    return FINDER_NOTE.sub("", RECOMMENDED.sub("", text).rstrip())


def whole(text: str) -> str:
    """Ответ целиком — в одном виде для слов роли и для записи; кавычки вокруг снимаются и тогда, когда за ними точка."""
    text = norm(bare(text)).strip(" .…,!")
    if text[:1] + text[1:][-1:] in AROUND:
        text = text[1:-1]
    return re.sub(r"\s*,\s*", ", ", text).strip(" .…,!")


def place_said(text: str, at: dt.datetime) -> dict:
    """Место из готовых частей: ответ владельца и его час. У «Вопрос: … Ответ: …» ответ — от «Ответ…:» и до конца."""
    text = bare(text)
    asked = ASKED_AND_SAID.match(text)
    return {"source": "", "said": at, "quotes": [q for q in (text, text[asked.end():] if asked else "") if whole(q)],
            "hours": [{"text": f"{at:%Y-%m-%d %H:%M}", "dated": True, "mode": "=", "spans": [(at, at)]}]}


# ── значение ключа ──────────────────────────────────────────────────────────────────────────────────────────
KEY_HOUR = re.compile(r"(?<![\w.-])(?<!\d:)(?:(20\d\d)-(\d\d)-(\d\d)|(\d{1,2})\.(\d\d)(?:\.(20\d\d))?)(?:T|,?\s(?:в\s)?)"
                      r"(\d{1,2}):(\d\d)(?::(\d\d)(?:\.\d+)?)?(?:\s?UTC|Z)(?!\w|\s?[+−–-]\d|\s?\+\s\d)", re.I)
ANY_HOUR = re.compile(r"(?<!\d)(?<!\d[:.])\d{1,2}:\d\d(?!\d)")
INEXACT = re.compile(r"[≈≤≥±]|(?<!\w)~(?!/)|[<>]=|(?<![^\W_])(?:около|примерно|приблизительно|ориентировочно|плюс-минус|где-то|"
                     r"верхн\w+\s+границ[^\W_]+|или\s+(?:раньше|ранее|позже|позднее))(?![^\W_])", re.I)
BOUND = re.compile(r"(?:\b(?:к|до|после|(?:не\s+)?(?:позже|позднее|раньше|ранее)(?:,?\s+чем)?)|(?<![=-])<|(?<![=—–-])>)"
                   r"[\s:(—–-]*(?:в\s+)?$", re.I)     # перед часом; «->» — стрелка, а не «больше»
PAIRED = re.compile(r"<([^\s=<>-][^<>]*(?<![\s=-]))>")          # «чат <A>» — скобки, а не «меньше» и «больше»
MARKDOWN = re.compile(r"^(?:>(?!=)\s?)+")                       # «>» первым знаком — цитата в markdown, «>=» — неточность
SIGNS = re.compile(r"[\W_]+")
SKIPPED = re.compile(r"…|\.\.\.")


def outer_quotes(line: str) -> list:
    """Внешние «ёлочки» строки: [(начало, конец)]. Лишняя закрывающая не в счёт; незакрытая открывающая кончается там же, где
    ближайшая пара после неё: по правилу набора «Берём вариант «А» закрывает одна."""
    pairs, opened = [], []
    for i, sign in enumerate(line):
        if sign == "«":
            opened.append(i)
        elif sign == "»" and opened:
            pairs.append((opened.pop(), i + 1))
    outer, edge = [], len(line)
    for start, end in reversed(pairs):
        if end <= edge:
            outer.append((start, end))
            edge = start
    outer = outer[::-1]
    for lone in reversed(opened):
        after = next((n for n, (start, _end) in enumerate(outer) if start > lone), None)
        if after is not None:
            outer[after] = lone, outer[after][1]
    return outer


def only_words(text: str) -> str:
    """Буквы и цифры через один пробел: знаки и пометка «рекомендую» не сверяются."""
    return SIGNS.sub(" ", norm(RECOMMENDED.sub(" ", text))).strip()


def key_hour(text: str) -> tuple:
    """Минута, названная в значении: (минута, ""), (None, "") — часа нет, (None, что названо) — час есть, но не один точный."""
    text = PAIRED.sub(r" \1 ", text)
    found, today = list(KEY_HOUR.finditer(text)), dt.datetime.now(UTC).date()
    bounds = [BOUND.search(text[max(0, m.start() - 40):m.start()]) for m in found]
    spare = ANY_HOUR.findall(KEY_HOUR.sub(" ", text))
    vague = [m[0] for m in INEXACT.finditer(text)] if found or spare else []
    moments = set()
    for m in found:
        try:
            month, day = (m[2], m[3]) if m[1] else (m[5], m[4])
            date = dt.date(int(m[1] or m[6] or today.year), int(month), int(day))
            if not (m[1] or m[6]) and date > today:         # «31.12» в январе — прошлый год
                date = date.replace(year=today.year - 1)
            moments.add((dt.datetime.combine(date, dt.time(), UTC) + from_midnight(m[7], m[8], m[9])).replace(second=0))
        except ValueError:
            spare.append(m[0])
    if len(moments) == 1 and not spare and not vague and not any(bounds):
        return moments.pop(), ""
    return None, " · ".join(dict.fromkeys([*vague, *((b[0] if b else "") + m[0] for b, m in zip(bounds, found)), *spare]))


def place_key(text: str, at: str = "") -> dict:
    """Место из значения ключа: слова — во внешних «ёлочках», час — вне их либо готовый; у готового «UTC» могли не написать."""
    line, at = MARKDOWN.sub("", " ".join(text.split())), " ".join(at.split())
    outside, edge, quotes = "", 0, []
    for start, end in outer_quotes(line):
        outside, edge = f"{outside}{line[edge:start]}«»", end
        parts = [w for w in map(only_words, SKIPPED.split(line[start + 1:end - 1])) if w]
        if parts:
            quotes.append({"text": line[start + 1:end - 1], "parts": parts, "short": len("".join(parts).replace(" ", "")) < PHRASE})
    moment, named = key_hour((at if re.search(r"UTC|Z$", at, re.I) else at + " UTC") if at else outside + line[edge:])
    pieces = [p for q in quotes for p in SKIPPED.split(RECOMMENDED.sub(" ", q["text"])) if only_words(p)]
    return {"source": "", "key": quotes, "quotes": pieces, "said": moment, "named": named,
            "hours": [{"text": f"{moment:%Y-%m-%d %H:%M}", "dated": True, "mode": "=", "spans": [(moment, moment)]}] if moment else []}


def answers_of(text: str, window: dict | None, raw: bytes) -> set:
    """Что здесь ответ целиком: набранное; у окна — каждое выбранное, своё, пометка к выбору и всё вместе.

    Всё вместе — как лежит в записи и как печатает искатель, через « · ». Где выбрать можно одно, частей не бывает: своё,
    начатое с подписи варианта («Да, но без удаления»), искатель делит, а владелец набрал его одним ответом."""
    if window is None:
        return {whole(text)}
    parts = [*window["picked"], *([window["own"]] if window["own"] else [])]
    tool = json.loads(raw)["toolUseResult"] if parts and window["source"] == "поле записи" else {"answers": {}, "questions": []}
    lies = tool["answers"].get(window["question"], "")
    asked = next((q for q in tool["questions"] if isinstance(q, dict) and q.get("question") == window["question"]), {})
    if len(parts) > 1 and asked.get("multiSelect") is False:
        parts = []
    return {whole(x) for x in (*parts, " · ".join(parts), window["note"] or "",
                               lies if isinstance(lies, str) else ", ".join(map(str, lies)))} - {""}


# ── записи чатов ────────────────────────────────────────────────────────────────────────────────────────────
STAMP = re.compile(rb'"timestamp":\s?"(20\d\d-\d\d-\d\dT\d\d:\d\d:\d\d)')


@functools.cache
def load_finder():
    """Искатель слов владельца: разбор записей чата — его, второй копии здесь нет.

    Каталогов установки бывает два, и обновление кладёт новый файл в scripts, а прежний оставляет, где он лежал."""
    places = [HERE, HERE.parent / ".mezosync" / "scripts"]
    try:
        places.insert(1, mezo_paths.local_path("prototype_install_dir", __file__).path or HERE)
    except AttributeError:      # прежний mezo_paths.py файла путей не знает
        pass
    where = next((p for p in places if (p / FINDER).is_file()), HERE)
    spec = importlib.util.spec_from_file_location("find_owner_word", where / FINDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def windows_of(places: list) -> list:
    """Промежутки времени, где искать: от «к ЧЧ:ММ» назад и до ответа, которого ждали долго; соседние слиты."""
    spans = sorted((s - SAID_NEAR, e + SAID_NEAR) if "said" in p else
                   (s - dt.timedelta(seconds=LIMIT_S if h["mode"] == "к" else ABOUT_S), e + ANSWER_WAIT)
                   for p in places for h in p["hours"] for s, e in h["spans"])
    merged = [spans[0]]
    for since, until in spans[1:]:
        if since <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(until, merged[-1][1]))
        else:
            merged.append((since, until))
    return merged


def file_span(f, size: int, since: dt.datetime, until: dt.datetime) -> tuple:
    """Какой кусок файла мог быть записан между since и until: (начало, конец) в байтах.

    Строка со старым часом бывает и в конце файла, а с будущим не бывает нигде: позднейший час куска — это час, когда
    кусок писался, и по кускам он только растёт. На нём и стоит деление пополам."""
    if size <= PIECE:
        return 0, size
    count = -(-size // PIECE)

    def stamped(n: int) -> tuple:
        """Первый кусок с часом, начиная с n-го, и его позднейший час: внутри очень длинной строки часов нет."""
        for n in range(n, count):
            f.seek(n * PIECE)
            stamps = STAMP.findall(f.read(PIECE))
            if stamps:
                return n, max(stamps)
        return count, b"9"

    def first_after(moment: dt.datetime) -> int:
        edge, low, high = moment.strftime("%Y-%m-%dT%H:%M:%S").encode(), 0, count
        while low < high:
            middle = (low + high) // 2
            n, latest = stamped(middle)
            if latest < edge:
                low = n + 1
            else:
                high = middle
        return low

    first = first_after(since)
    if first == count:
        return 0, 0
    last = count if until > dt.datetime.now(UTC) else stamped(first_after(until))[0]
    # кусок назад: строка через границу кусков начинается в прежнем, а час несёт в своём конце
    return max(0, first - 1) * PIECE, min(size, (last + 1) * PIECE)


def probe_of(quote: str) -> list:
    """Самый длинный ровный кусок цитаты (буквы и цифры, без «е» и «ё») строчными — как он может лежать в строке JSON."""
    run = max(re.split(r"[\W_ЕеЁё]+", quote), key=len)
    # знаками — в любом регистре; кодами «\\uXXXX» прописная и строчная буквы различны, поэтому написаний четыре
    return sorted({run.lower(), *(json.dumps(word)[1:-1].lower() for word in (run, run.lower(), run.upper(), run.capitalize()))})


def opened_inside(path: Path, container: Path, unsaid: bool) -> bool:
    """Чат записи открыт в каталоге контура или глубже? Рабочего каталога в первых строках нет, запись не открылась — unsaid."""
    try:
        with open(path, "rb") as f:
            for raw in itertools.islice(f, HEAD_LINES):
                try:
                    rec = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(rec, dict) and rec.get("cwd"):
                    return Path(str(rec["cwd"])).is_relative_to(container)
    except OSError:
        pass
    return unsaid


def records_of(root: str | None, say) -> tuple:
    """Какие записи читать: (каталог для адресов, файлы, "") или (каталог, [], почему читать нечего).

    Каталог записей Claude Code называет по рабочему каталогу чата: каждый знак, кроме латинских букв и цифр, — «-». Поэтому
    начало «имя-» несут и чаты глубже своего каталога, и соседний проект «имя-другой», а «атлас» и «орион» дают одно имя:
    чей чат, решает рабочий каталог в самой записи. В каталоге с именем контура запись без него — своя."""
    if root:
        base = Path(root)
        files = sorted(base.rglob("*.jsonl"))
        return base, files, "" if files else f"записей чатов нет: {root}"
    base = load_finder().DEFAULT_ROOT
    try:
        container = mezo_paths.container_root(__file__).resolve()
    except SystemExit as e:
        return base, [], f"чьи записи читать, неизвестно: {str(e).splitlines()[0].removeprefix('ERR: ')}"
    own = os.path.normcase(re.sub(r"[^A-Za-z0-9]", "-", str(container)))
    files = []
    for folder in sorted(base.glob("*")):
        name = os.path.normcase(folder.name)
        if name == own or name.startswith(own + "-"):
            for path in sorted(folder.rglob("*.jsonl")):
                say({"start": path.as_posix()})
                if opened_inside(path, container, name == own):
                    files.append(path)
    return base, files, "" if files else f"своих записей нет: в {base} ни одного чата, открытого в {container} или глубже"


def read_words(files: list, places: list, temp: Path, say) -> dict:
    """Слова владельца с цитатами и показанные вопросы — из записей за нужные часы."""
    finder = load_finder()
    windows = windows_of(places)
    probes = [probe_of(q) for q in sorted({q for p in places for q in p["quotes"]})]
    signs = (b'"AskUserQuestion"', b'"human"', *(p.encode("utf-8") for p in finder.CHOICE_PREFIXES))
    seen = {"files": 0, "lines": 0, "damaged": 0, "unread": []}
    asks, kept = {}, []                 # kept: (строка, файл, место строки, номер вызова окна)

    def keep(raw: bytes, path: Path, place: int, quoted: bool) -> None:
        try:
            rec = json.loads(raw)
            note_asks(asks, rec, path)
            if quoted:
                kept.append((raw.rstrip(b"\r\n") + b"\n", path, place, call_of(rec)))
        except Exception:       # noqa: BLE001 — одна негодная строка не снимает суд с прочих
            seen["damaged"] += 1

    for path in files:
        try:
            stat = path.stat()
            near = [w for w in windows if stat.st_mtime >= w[0].timestamp()]
            if not near:
                continue
            say({"start": path.as_posix()})
            seen["files"] += 1
            with open(path, "rb") as f:
                done = 0
                for start, end in [file_span(f, stat.st_size, *w) for w in near]:
                    f.seek(max(start, done))
                    if start > done:        # начало куска — середина строки
                        done = start + len(f.readline())
                    for raw in f if done < end else ():
                        place, done = done, done + len(raw)
                        seen["lines"] += 1
                        for sign in signs:      # дешёвый отбор: таких строк — доли процента
                            if sign in raw:
                                low = raw.decode("utf-8", "replace").lower()
                                quoted = any(form in low for forms in probes for form in forms)
                                if quoted or sign == signs[0]:
                                    keep(raw, path, place, quoted)
                                break
                        if done >= end:
                            break
        except OSError as e:
            seen["unread"].append(f"{path.as_posix()} — {e.__class__.__name__}")
    # разбор отобранных строк — тот же, что у искателя: он читает файл, поэтому строки сложены в файл
    words, where = [], {}
    while kept:
        temp.write_bytes(b"".join(raw for raw, *_ in kept))
        try:
            for ts, kind, text, origin, _marks, window in finder.user_turns(temp, where):
                raw, path, place, call = kept[where["line"] - 1]
                if kind == "выбор":     # выбранные вместе варианты запись чата разделяет запятой, а искатель — строками
                    text = window["answer_text"]
                    text += " | " + re.sub(r"\n+", ", ", text)
                elif (kind not in ("текст", "посреди-хода") or origin != "человек"
                      or text.lstrip().startswith(finder.OLD_ALARM_WRAPPER)):
                    continue
                at = moment_of(ts)
                if at:
                    words.append({"at": at, "text": norm(text), "call": call if kind == "выбор" else None, "path": path,
                                  "place": place, "whole": answers_of(text, window, raw)})
            break
        except Exception:       # noqa: BLE001 — строка, на которой искатель упал: разбор начинается заново без неё
            seen["damaged"] += 1
            del kept[where["line"] - 1]
            words.clear()
    return {"words": words, "asks": asks, **seen}


def moment_of(ts):
    try:
        at = dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def content_of(rec) -> list:
    message = rec.get("message") if isinstance(rec, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    return [c for c in content if isinstance(c, dict)] if isinstance(content, list) else []


def call_of(rec):
    """Номер вызова окна, на который отвечает строка: им ответ связан со своим вопросом."""
    return next((c.get("tool_use_id") for c in content_of(rec) if c.get("type") == "tool_result"), None)


def note_asks(asks: dict, rec, path: Path) -> None:
    """Показанные вопросы строки. Запись продолженного чата несёт те же вопросы второй раз — берётся первый."""
    for c in content_of(rec):
        if c.get("name") != "AskUserQuestion" or not moment_of(rec.get("timestamp")) or c.get("id") in asks:
            continue
        questions = (c.get("input") or {}).get("questions")
        labels = [str(o.get("label", "")) for q in (questions if isinstance(questions, list) else []) if isinstance(q, dict)
                  for o in q.get("options") or [] if isinstance(o, dict)]
        asks[c.get("id")] = {"at": moment_of(rec["timestamp"]), "labels": norm(" | ".join(labels)), "path": path}


def line_number(path: Path, place: int) -> int:
    number = 1
    with open(path, "rb") as f:
        while place > 0:
            block = f.read(min(place, PIECE))
            if not block:
                break
            number += block.count(b"\n")
            place -= len(block)
    return number


# ── суд ─────────────────────────────────────────────────────────────────────────────────────────────────────
def apart(moment: dt.datetime, span: tuple) -> float:
    """Секунды от промежутка до часа: раньше — с минусом, внутри — ноль."""
    return min(0.0, (moment - span[0]).total_seconds()) + max(0.0, (moment - span[1]).total_seconds())


def answered(hour: dict, span: tuple, at: dt.datetime) -> bool:
    gap = apart(at, span)
    if hour["mode"] == "к":
        return -LIMIT_S <= gap <= EXACT_S
    return abs(gap) <= (ABOUT_S if hour["mode"] == "≈" else EXACT_S)


def stamp(at: dt.datetime) -> str:
    return at.strftime("%Y-%m-%d %H:%M:%S")


def short(quote: str) -> str:
    """Слова в строку отчёта: одной строкой, длинные — началом."""
    line = " ".join(quote.split())
    return f"«{line[:60]}…»" if len(line) > 60 else f"«{line}»"


def judge(place: dict, found: dict, address) -> tuple:
    """Место → (сошлось | вопрос | мимо | нет, строка человеку); address — полный путь записи чата."""
    head = f"{place['source']}: " if place["source"] else ""
    quotes = [norm(q) for q in place["quotes"]]

    def said(text: str = "") -> str:
        """Цитата места — та, что нашлась в этом слове владельца; без слова — первая."""
        return "«" + next((q for q in place["quotes"] if norm(q) in text), place["quotes"][0])[:60] + "»"

    def fits(wanted: list) -> list:
        return [w for w in words if any(q in w["text"] for q in wanted)]

    # запись меньше куска читается целиком, а исход от её размера зависеть не должен
    windows = windows_of([place])
    words = [w for w in found["words"] if any(a <= w["at"] <= b for a, b in windows)]
    right = [(n, w) for n, h in enumerate(place["hours"]) for w in fits(quotes) if any(answered(h, s, w["at"]) for s in h["spans"])]
    # верный час оправдывает своё слово, а не соседнее: дальше судятся прочие цитаты и прочие часы
    quotes = [q for q in quotes if not any(q in w["text"] for _n, w in right)]
    hours = [h for n, h in enumerate(place["hours"]) if n not in {n for n, _w in right}]
    fit = fits(quotes)
    if right and (not fit or found["unread"]):
        return "сошлось", ""
    if found["unread"]:
        return "нет", f"⚠️ {head}час слова владельца не проверен: не прочитано файлов записей: {len(found['unread'])}, первый: {found['unread'][0]}"
    if not fit:
        days = " и ".join(f"{a:%Y-%m-%d %H:%M} … {b:%Y-%m-%d %H:%M}" for a, b in windows[:3])
        among = "записях чатов своего контура" if found["own"] else "записях чатов"
        return "нет", (f"⚠️ {head}час слова владельца не проверен: цитаты {said()} нет в {among}: просмотрено файлов {found['files']}, "
                       f"строк {found['lines']}, за {days} UTC"
                       + (f"; не разобрано повреждённых строк: {found['damaged']}" if found["damaged"] else "")
                       + ("; по записям всех проектов ищет find-owner-word.py" if found["own"] else ""))

    calls = {w["call"] for w in fit if w["call"]}
    hint = ""
    for hour in hours:
        reach = ABOUT_S if hour["mode"] == "≈" else EXACT_S
        for n, span in enumerate(hour["spans"]):
            near = [(abs(apart(a["at"], span)), call, a) for call, a in found["asks"].items()
                    if abs(apart(a["at"], span)) <= max(TWIN_S, reach)
                    and (call in calls or any(q in a["labels"] for q in quotes))]
            own = min((x for x in near if x[1] in calls and x[0] <= reach), default=None, key=lambda x: x[0])
            if own is None:
                continue
            if len({a["path"] for _gap, _call, a in near}) > 1:
                hint = " · такой же вопрос в те же минуты стоял в двух чатах, чей это час — не различить"
                continue
            word = next(w for w in fit if w["call"] == own[1])
            if n == 1:  # даты в предложении нет, а сошёлся только вчерашний день: чей это час — решает дата
                hint = f" · это час вчерашнего вопроса, ответ на него — {stamp(word['at'])} UTC; назови дату"
                continue
            return "вопрос", (
                f"🔴 {head}написано {hour['text']} UTC — это час вопроса, а не ответа. Замена: {word['at']:%H:%M:%S} UTC "
                f"({word['at']:%Y-%m-%d}), чат {word['path'].name[:8]}\n"
                f"   ответ {said(word['text'])}: {address(word['path'])}:{line_number(word['path'], word['place'])} · "
                f"вопрос показан {stamp(own[2]['at'])} UTC\n"
                "   это час другого события? Тогда допиши в то же предложение час ответа")
    if right and not hint.endswith("назови дату"):
        return "сошлось", ""
    gap, hour, word = min(((abs(apart(w["at"], s)), h, w) for h in hours for s in h["spans"] for w in fit),
                          key=lambda x: x[0])
    ask = found["asks"].get(word["call"])
    return "мимо", (f"⚠️ {head}час не сошёлся ни с вопросом, ни с ответом: написано {hour['text']} UTC, а ближайший ответ "
                    f"{said(word['text'])} — "
                    f"{stamp(word['at'])} UTC" + (f" (вопрос показан {stamp(ask['at'])} UTC)" if ask else "")
                    + f", чат {word['path'].name[:8]}{hint}")


def judge_wide(place: dict, found: dict, address) -> tuple:
    """Раздел или абзац целиком: сказать есть что, только когда назван час вопроса — без даты и вчерашнего — или записи не прочитаны."""
    kind, line = judge(place, found, address)
    return (kind, line) if kind == "вопрос" or line and (found["unread"] or line.endswith("назови дату")) else ("молча", "")


def judge_said(place: dict, found: dict, address) -> tuple:
    """Готовый ответ и час → то же, что у judge. Ответ сравнивается целиком: кусок фразы нашёлся бы и в чужих словах."""
    at, forms, given = place["said"], {whole(q) for q in place["quotes"]}, short(place["quotes"][-1])
    words = sorted((w for w in found["words"] if abs(w["at"] - at) <= SAID_NEAR), key=lambda w: abs(w["at"] - at))

    def is_hour(moment: dt.datetime) -> bool:
        return -60 <= (moment - at).total_seconds() < 60          # названа минута события или следующая

    def shown(word: dict) -> str:
        return f"{address(word['path'])}:{line_number(word['path'], word['place'])}"

    same = [w for w in words if not forms.isdisjoint(w["whole"])]
    if any(is_hour(w["at"]) for w in same):
        return "сошлось", ""
    if found["unread"]:
        return "нет", f"⚠️ час слова владельца не проверен: не прочитано файлов записей: {len(found['unread'])}, первый: {found['unread'][0]}"
    if same:
        asked = [w for w in same if w["call"] in found["asks"] and is_hour(found["asks"][w["call"]]["at"])]
        word = (asked or same)[0]
        return "вопрос" if asked else "мимо", (
            f"🔴 названо {at:%Y-%m-%d %H:%M} UTC — {'это час вопроса, а не ответа' if asked else 'это не час ответа'}. "
            f'Замена: --at "{word["at"]:%Y-%m-%d %H:%M} UTC", чат {word["path"].name[:8]}\n   ответ {given}: {shown(word)}')
    seen = f"просмотрено файлов {found['files']}, строк {found['lines']}, за {at - SAID_NEAR:%Y-%m-%d %H:%M} … {at + SAID_NEAR:%Y-%m-%d %H:%M} UTC"
    if found["damaged"]:
        return "нет", f"⚠️ час слова владельца не проверен: ответа {given} нет в записях чатов, {seen}; не разобрано повреждённых строк: {found['damaged']}"
    part = next((w for w in words if any(len(f) > 3 and f in whole(w["text"]) for f in forms)), None)
    if part:
        return "мимо", (f"🔴 {given} — только часть слов владельца от {stamp(part['at'])} UTC. Нужен его ответ целиком: {shown(part)}")
    return "мимо", (f"🔴 ответа владельца {given} нет в записях чатов{' своего контура' if found['own'] else ''}: {seen}. Нужен его ответ целиком, "
                    "дословно, и час, когда он ответил; по всем проектам и дням ищет find-owner-word.py")


def said_in(quote: dict, word: dict) -> bool:
    """Есть ли слова ключа в этом ответе: куски цитаты — по порядку и целыми словами, короткие — ответом целиком."""
    forms = [only_words(x) for x in word["whole"]]
    if quote["short"]:
        return " ".join(quote["parts"]) in forms
    return any(in_order(quote["parts"], f" {form} ") for form in forms)


def in_order(parts: list, text: str) -> bool:
    place = 0
    for part in parts:
        place = text.find(f" {part} ", place)
        if place < 0:
            return False
        place += len(part) + 1
    return True


def judge_key(place: dict, found: dict, address) -> tuple:
    """Значение ключа → (сошлось | вопрос | мимо | пусто | нет, строка). «пусто» — записи прочитаны, а таких слов нет."""
    at = place["said"]
    seen = (f"просмотрено файлов {found['files']}, строк {found['lines']}, за {at - SAID_NEAR:%Y-%m-%d %H:%M} … "
            f"{at + SAID_NEAR:%Y-%m-%d %H:%M} UTC, каталог {found['base']}")

    def is_minute(moment: dt.datetime) -> bool:
        return 0 <= at.timestamp() // 60 - moment.timestamp() // 60 <= 1          # названа минута события или следующая

    words = [w for w in found["words"] if abs(w["at"] - at) <= SAID_NEAR]
    fit = [w for w in words if any(said_in(q, w) for q in place["key"])]
    if any(is_minute(w["at"]) for w in fit):
        return "сошлось", ""
    if unread := found["unread"]:
        return "нет", f"⚠️ час слова владельца не проверен: не прочитано файлов записей: {len(unread)}, первый: {unread[0]}"
    asked = [w for w in fit if w["call"] in found["asks"] and is_minute(found["asks"][w["call"]]["at"])]
    # «Да» и «1» отвечают часто: такой же ответ в другой час не доказывает, что этот час чужой
    others = [w for w in fit if any(not q["short"] and said_in(q, w) for q in place["key"])]
    word = min(asked or others, key=lambda w: abs(w["at"] - at), default=None)
    if word:
        ask = found["asks"].get(word["call"])
        said = next(q["text"] for q in place["key"] if said_in(q, word))
        return "вопрос" if asked else "мимо", (
            f"🔴 названо {at:%Y-%m-%d %H:%M} UTC — "
            + ("это час вопроса, а не ответа" if asked else "час не сошёлся ни с вопросом, ни с ответом; ближайший такой ответ — в замене")
            + f". Замена: {word['at']:%H:%M:%S} UTC ({word['at']:%Y-%m-%d}), чат {word['path'].name[:8]}\n"
            f"   ответ {short(said)}: {address(word['path'])}:{line_number(word['path'], word['place'])}"
            + (f" · вопрос показан {stamp(ask['at'])} UTC" if ask else ""))
    if not found["lines"] or found["damaged"]:
        return "нет", (f"⚠️ час слова владельца не проверен: слов нет в записях чатов, {seen}"
                       + (f"; не разобрано повреждённых строк: {found['damaged']}" if found["damaged"] else ""))
    brief = all(q["short"] for q in place["key"])
    return "пусто", (f"🔴 {'ответа' if brief else 'слов'} владельца {' · '.join(short(q['text']) for q in place['key'])}"
                     f"{' в названную минуту' if brief else ''} нет в записях чатов{' своего контура' if found['own'] else ''}: {seen}; "
                     "по всем проектам и дням ищет find-owner-word.py")


# ── тексты и прогон ─────────────────────────────────────────────────────────────────────────────────────────
def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8-sig", errors="replace")


def texts_of(a) -> tuple:
    """Что судить: ([(подпись, день, путь)], строки о каталогах)."""
    if a.file:
        return [("", dt.date.fromisoformat(a.day) if a.day else dt.datetime.now(UTC).date(), Path(a.file))], []
    is_link = load_finder().is_link
    texts, lines, counts, edge = [], [], [], time.time() - a.days * 86400
    for name in a.dir:
        if not Path(name).is_dir():
            lines.append(f"⚠️ каталога нет, судить в нём нечего: {name}")
            continue
        count = 0
        for top, dirs, files in os.walk(name):
            dirs[:] = sorted(d for d in dirs if not is_link(os.path.join(top, d)))
            for path in (Path(top) / f for f in sorted(files) if f.lower().endswith(".md")):
                changed = path.stat().st_mtime
                if changed >= edge:
                    texts.append((path.as_posix(), dt.datetime.fromtimestamp(changed, UTC).date(), path))
                    count += 1
        counts.append(f"{Path(name).as_posix()} — {count}")
    said = f"файлов *.md, менявшихся за {a.days:g} сут.: {len(texts)}" + (f" ({' · '.join(counts)})" if counts else "")
    return texts, [*lines, f"ℹ️ судила {said}" if texts else f"⚠️ судить нечего — {said}"]


def scan(a, places: list, temp: Path, out) -> None:
    """Читающий процесс: записи, суд и готовые строки ответа — строками JSON в файл out."""
    def say(rec: dict) -> None:
        out.write(json.dumps(rec) + "\n")
        out.flush()

    base, files, trouble = records_of(a.root, say)
    if trouble:
        say({"verdicts": [], "trouble": trouble})
        return
    found = {"own": not a.root, "base": base.as_posix(), **read_words(files, places, temp, say)}
    real = base.resolve()
    say({"verdicts": [(judge_key if "key" in p else judge_said if "said" in p else judge_wide if "wide" in p else judge)(
        p, found, lambda path: load_finder().full_path(base, real, path)) for p in places]})


def verdicts_of(a, places: list) -> tuple:
    """Суд мест в отдельном процессе: ([(исход, строка)], "") или ([], почему не судила)."""
    finder = load_finder()
    limit = SAID_LIMIT_S if a.said or a.key else FILE_LIMIT_S if a.file else DIR_LIMIT_S
    home = finder.work_home()
    finder.sweep_stale(home, time.time())       # следы прогонов, чей читающий процесс не вернулся
    work = Path(tempfile.mkdtemp(prefix=finder.WORK_PREFIX, dir=home))
    try:
        with open(work / "err.txt", "wb") as err:
            proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), *sys.argv[1:], "--scan-into", str(work)],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err)
        try:
            code = proc.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            proc.kill()         # не ждём: повисший в чтении процесс не снимается, и ожидание повисло бы вместе с ним
            code = None
        last = (finder.read_records(work / "out.jsonl") or [{}])[-1]
        if "verdicts" in last:
            seen, verdicts = set(), []
            for place, (kind, line) in zip(places, last["verdicts"]):
                found = line.split("\n")[0]
                if "wide" in place and (kind == "молча" or found in seen):      # о том же часе уже сказано по предложению
                    continue
                seen.add(found)
                verdicts.append((kind, line))
            return verdicts, last.get("trouble", "")
        on = f", файл {last['start']}" if last else ""
        if code is None:
            return [], f"записи чатов не прочитаны за {limit} с{on}"
        tail = (work / "err.txt").read_text(encoding="utf-8", errors="replace").strip().splitlines()
        return [], f"чтение записей чатов упало, код {code}{on}: {tail[-1][:200] if tail else 'без слов'}"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="час слова владельца в тексте: час ответа или час вопроса")
    ap.add_argument("--file", help="судить один текст")
    ap.add_argument("--day", help="день текста ГГГГ-ММ-ДД для часов без даты (по умолчанию — сегодня, UTC); только с --file")
    ap.add_argument("--said", metavar="ФАЙЛ", help="вместо текста — сам ответ владельца целиком, в UTF-8; его час — ключом --at")
    ap.add_argument("--key", metavar="ФАЙЛ", help="вместо текста — значение ключа программы: слова владельца в «ёлочках» и час")
    ap.add_argument("--at", help="час ответа к --said, обязателен: ГГГГ-ММ-ДД ЧЧ:ММ UTC; к --key — когда часа нет в самой строке")
    ap.add_argument("--dir", action="append", default=[],
                    help="судить файлы *.md каталога и его подкаталогов, менявшиеся недавно; можно повторять; "
                         "день файла — день его изменения")
    ap.add_argument("--days", type=float, default=3, help="за сколько суток брать файлы у --dir (по умолчанию 3)")
    ap.add_argument("--root", help="каталог записей чатов, читается весь (по умолчанию — записи чатов своего контура)")
    ap.add_argument("--unjudged-ok", action="store_true",
                    help="«не судила» — не провал: код 0 вместо 2, причина строкой «⚠️» (для общего прогона проверок)")
    ap.add_argument("--scan-into", help=argparse.SUPPRESS)
    a = ap.parse_args()
    said = None
    if a.key:
        spare, a.file = a.said or a.file or a.dir or a.day, a.key
        try:
            said = place_key(Path(a.key).read_bytes().decode("utf-8-sig"), a.at or "")
        except (ValueError, OSError):
            pass
        if spare or not said:
            print("⛔ отказ: --key ФАЙЛ в UTF-8 идёт без прочих текстов", file=sys.stderr)
            return NOT_JUDGED
        lacks = [what for what, there in (("слов владельца в «ёлочках»", said["key"]), ("часа", said["said"] or said["named"])) if not there]
        if lacks:
            print(f"⛔ судить нечего: нет {' и нет '.join(lacks)}")
            return NO_FORM
        if not said["said"]:
            print(f"⛔ час не сверить: нужен один точный, вида «ГГГГ-ММ-ДД ЧЧ:ММ UTC», — минута ответа; а названо: {said['named']}")
            return NO_EXACT
        if said["said"] > dt.datetime.now(UTC) + dt.timedelta(minutes=1):
            print(f"🔴 названо {said['said']:%Y-%m-%d %H:%M} UTC — этот час ещё не наступил")
            return QUESTION_HOUR
    elif a.said or a.at:
        a.file, spare = a.said, a.file or a.dir or a.day
        try:
            said = place_said(Path(a.said).read_bytes().decode("utf-8-sig"),
                              dt.datetime.strptime(a.at.strip(), "%Y-%m-%d %H:%M UTC").replace(tzinfo=UTC))
        except (AttributeError, TypeError, ValueError, OSError):
            pass
        if spare or not said or not said["quotes"]:
            print("⛔ отказ: --said ФАЙЛ с ответом владельца в UTF-8 и --at \"ГГГГ-ММ-ДД ЧЧ:ММ UTC\" идут вдвоём и без прочих текстов", file=sys.stderr)
            return NOT_JUDGED
    refusal = ("назови, что судить: --file <текст> или --dir <каталог>" if not a.file and not a.dir else
               "--file и --dir вместе не судятся: день у них считается по-разному" if a.file and a.dir else
               f"файла нет: {a.file}" if a.file and not Path(a.file).is_file() else "")
    if a.day and not refusal:
        try:
            dt.date.fromisoformat(a.day)
        except ValueError:
            refusal = f"--day «{a.day}» — не дата, нужна форма ГГГГ-ММ-ДД"
    if refusal:
        print(f"⛔ отказ: {refusal}", file=sys.stderr)
        return NOT_JUDGED

    texts, lines = texts_of(a) if not said else ([], [])
    places = [said] if said else [p for source, day, path in texts for p in places_of(read_text(path), day, source)]
    if a.scan_into:
        work = Path(a.scan_into)
        with open(work / "out.jsonl", "w", encoding="utf-8") as out:
            scan(a, places, work / "lines.jsonl", out)
        return OK

    verdicts, trouble = verdicts_of(a, places) if places else ([], "")
    counts = {kind: sum(k == kind for k, _line in verdicts) for kind in ("сошлось", "вопрос", "мимо", "нет", "пусто")}
    lines += [line for kind, line in verdicts if kind == "вопрос"]
    warned = [line for kind, line in verdicts if kind in ("мимо", "нет", "пусто")]
    lines += warned if a.file else warned[:SHOWN]
    if len(warned) > SHOWN and not a.file:
        lines.append(f"⚠️ и ещё таких мест: {len(warned) - SHOWN} — все покажет --file <файл> --day <день правки>")
    if trouble:
        lines.append(f"⚠️ час слова владельца не проверен: {trouble}")
        counts["нет"] = len(places)
    wide = sum("wide" in p for p in places)
    lines.append(f"ИТОГО: мест со словом владельца, цитатой и часом {len(places) - wide}"
                 + (f", разделов и абзацев целиком {wide}" if wide else "")
                 + (f" — сошлось {counts['сошлось']} · назван час вопроса {counts['вопрос']} · не сошлось ни с чем "
                    f"{counts['мимо'] + counts['пусто']} · не проверено {counts['нет']}" if places else ": судить нечего"))
    print("\n".join(lines))
    if counts["вопрос"] or said and counts["мимо"]:
        return QUESTION_HOUR
    if counts["пусто"]:
        return NO_WORDS
    return NOT_JUDGED if counts["нет"] and not a.unjudged_ok else OK


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        sys.exit(main())
    except Exception as e:      # noqa: BLE001 — код 1 занят находкой: сбой обязан отличаться от неё
        if "--scan-into" in sys.argv:
            raise               # причину сбоя читающего процесса первый берёт из его stderr
        print(f"⚠️ час слова владельца не проверен: проверка упала — {e.__class__.__name__}: {e}")
        sys.exit(NOT_JUDGED)
