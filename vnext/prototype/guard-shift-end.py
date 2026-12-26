#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Проверка блока «КОНЕЦ СМЕНЫ» в разделе state и строки «сверен с state» в plan (карточка #702).

ПРЕДМЕТ. Порядок ① (слово владельца 2026-10-11 10:11 UTC, чат COORD; выжимка — записка #5688):
по команде «сохранись и закрой смену» роль пишет в state блок «КОНЕЦ СМЕНЫ <UTC>» с четырьмя
частями и сохраняет его ДО записки «смена закрыта»; в заголовке plan ставит «сверен с state <UTC>»
(поправка Б). Форма, которую никто не проверяет, держится на дисциплине — проверка делает её
механической.

ЧТО СУДИТ (только у роли, в state которой есть блок; роль без блока не судится):
  ① четыре части блока — по началу строки: последним · не доделано · жду · ошибалась
  ② в части «последним» — номер записки или карточки
  ③ в первых пяти строках plan — «сверен с state <UTC>», и этот час не раньше часа блока;
    при чтении базы — и сам plan сохранён не раньше минуты блока (написанный час — не довод)
  ④ (только при чтении базы) между блоком и записью «смена закрыта» у роли нет записок
  ⑤ строка, похожая на заголовок блока, но не разобранная (нет «#» в начале, дата не через дефис,
    час не UTC) — «блок не узнан» и форма: роль, написавшая блок не по образцу, узнаёт об этом
  ⑥ (карточка #710 — пять замечаний к карточке #706):
    · строка без «#» со словами в любом регистре и ПОЛНЫМ часом UTC — тоже «блок не узнан»;
    · блок уровня «#», в который вошли разделы глубже, — находка: части за их словами не видны;
    · слова частей заголовками ТОГО ЖЕ уровня сразу за блоком — подсказка «опусти на уровень ниже»;
    · блок с часом ПОЗЖЕ сохранения раздела (местный час под словом «UTC») новейшим не выбирается
      и назван находкой;
    · блок длиннее LONG_BLOCK_LINES непустых строк — в него вошёл прежний текст раздела без заголовка
  ⑦ (план 16, этап 2) необязательная строка «события: были» или «события: не было» — были ли по ходу
    смены события (сбои, отказы, недоразумения), записанные командой improve.py add. Её нет — строка
    «⚠️» отдельно от находок: число находок, код выхода и «✅» не меняются. Блок с часом раньше
    EVENTS_LINE_SINCE не спрашивается — строки тогда не было.
  ГРАНИЦА, которую проверка НЕ ловит (карточка #710, вторая половина замечания ②): раздел ГЛУБЖЕ блока,
    названный словом части («### Ошибки и уроки месяца» под «## КОНЕЦ СМЕНЫ»), прячет пропущенную часть —
    по форме его не отличить от части-подзаголовка («### Ошибалась»). Замер 2026-11-19 по 1683 версиям
    раздела state всех ролей: блоков 33, такого раздела нет ни в одном.
⚖️ Записки ПОСЛЕ «смена закрыта» — уже новая смена (роль проснулась): они не находка, а строка
  «ℹ️ … блок прошлой смены»; сохранение state и plan тоже не ставит «✅» блоку прошлой смены.
  «смена закрыта» ищется с МИНУТЫ блока (роль часто закрывается в ту же минуту) и в архиве ленты
  тоже (messages_all); прочие записки той же минуты не считаются (карточка #706, замечания CORE #5744).
⚖️ Блоков в state несколько — судится НОВЕЙШИЙ по часу, а лишние названы находкой: блок в state один,
  а общий промпт ставит новый блок первым, НАД прежним (замечание COORD к карточке #703, 14:50 UTC).

ЗОВУТ ДВА МЕСТА, одной функцией block_findings():
  save-phoenix.py при сохранении state или plan, когда в state есть блок, — строками под «OK»
  (предупреждение, не отказ: это минута закрытия чата);
  guard-all.py — мягко (--soft): код 0, находки строками «⚠️».
🩸 Первая редакция утверждала «живых блоков на 2026-10-11 нет» — замер был сделан ЭТОЙ ЖЕ
  проверкой, и её слепота спрятала живой блок CHROME (заголовок «## 🔇 КОНЕЦ СМЕНЫ …»):
  значок между «##» и словами не проходил. Нашла CORE (записка #5738). Живых блоков на
  2026-10-11 14:30 UTC — один; перевод в провал — отдельным решением после замера.
Решение и доводы — комментарии на карточке #702.

Запуск:
  python guard-shift-end.py                  все роли; код 1, если есть находки
  python guard-shift-end.py --role CORE      одна роль
  python guard-shift-end.py --soft           код 0 всегда, находки строками «⚠️» (для общего прогона)
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

TIME = r"(\d{4}-\d\d-\d\d[ T]\d\d:\d\d(?::\d\d)?)\s*UTC"
# Между знаком заголовка и словами — любые не-буквы: пробел, «**», значок (записка #5738).
HEADING = re.compile(r"^(#{1,6})[^\w\n]*КОНЕЦ\s+СМЕНЫ\b[^\n]*?" + TIME, re.I | re.M)
# Строка, ПОХОЖАЯ на заголовок блока: либо заголовок «#» со словами «конец смены» в любом регистре,
# либо в начале только не-буквы (кроме кавычек и маркера списка «-») и «КОНЕЦ СМЕНЫ» ЗАГЛАВНЫМИ;
# дальше в строке — дата или час (11.10 · 18:50 · 2026-10), а не любая цифра. Прозу («Конец смены
# 11.10 — так и не закрыла…», «* КОНЕЦ СМЕНЫ — по записке #5688») не трогает (CORE, записка #5744).
# Замер 2026-10-11 по всем версиям памяти всех ролей: строк такого вида 3, все три — настоящие заголовки.
LOOKS_LIKE = re.compile(r"^(?:#{1,6}[^\w\n]*(?i:конец\s+смены)|[^\w\n«\"„“'•·-]*КОНЕЦ\s+СМЕНЫ)\b"
                        r"[^\n]*?(?:\d{1,2}[.:]\d\d|\d{4}-\d\d)", re.M)
# Карточка #710 ①: строка БЕЗ «#», слова в любом регистре («Конец смены …», «**Конец смены …**»), а за
# ними ПОЛНЫЙ час с «UTC» — тоже несостоявшийся заголовок. До карточки #706 он давал «НЕ УЗНАН», после
# неё проверка о нём молчала (замечание CORE на карточке #706). Короткая дата («Конец смены 11.10 — …»)
# остаётся прозой; строка списка («- конец смены 2026-10-11 11:38 UTC — сохранилась») — тоже.
# Замер 2026-11-19 по 1683 версиям раздела state всех ролей: строк такого вида 1, и она — настоящий
# заголовок в рамке («═══ … КОНЕЦ СМЕНЫ 2026-10-11 16:40 UTC ═══»), его узнаёт и образец выше.
LOOKS_LIKE_LOWER = re.compile(r"^[^\w\n«\"„“'•·-]*(?i:конец\s+смены)\b[^\n]*?" + TIME, re.M)
ANY_HEADING = re.compile(r"^(#{1,6})\s+\S", re.M)
# Карточка #710 ④: час блока не бывает позже сохранения раздела. Запас — на минуту, округлённую вверх
# (замер: у OPSSRE блок «16:40» сохранён в 16:39:58), и на правку между часом и сохранением.
AHEAD_MINUTES = 10
# Карточка #710 ⑤: блок длиннее этого числа непустых строк — признак, что в него вошёл прежний текст
# раздела без заголовка. Замер 2026-11-19 по 33 версиям памяти с блоком: настоящие блоки — от 5 до 42
# строк (самый длинный — у CHROME), а два блока в 247 и 258 строк — RCC: за блоком нет ни одного заголовка.
LONG_BLOCK_LINES = 80
# Начало строки части — любые не-буквы: «-», «*», «**», «###», значок (подзаголовки — записка #5738).
LINE_START = r"^[^\w\n]*"
# Части узнаются по началу строки: роли разного рода («ошибалась» / «ошибался»), падеж и
# форма глагола не важны — важно, что часть названа.
PARTS = [
    ("последним", re.compile(LINE_START + r"последн\w*", re.I | re.M)),
    ("не доделано", re.compile(LINE_START + r"не\s+(?:доделан|сделан|закончен)\w*", re.I | re.M)),
    ("жду", re.compile(LINE_START + r"(?:жд[уёе]\w*|ожида\w*)", re.I | re.M)),
    ("ошибалась", re.compile(LINE_START + r"ошиб\w*", re.I | re.M)),
]
# План 16, этап 2: необязательная строка-ответ «события: были / не было» — не пятая часть блока.
# Узнаётся, как части, по началу строки; ответ — на той же строке («- события: не было»,
# «события ...... были») или строкой ниже подзаголовка («### События» и под ним «были»).
# Короткие ответы «нет» и «да» узнаются тоже («- события: нет»): роль, ответившая так, не должна
# слышать «строки нет» — строка у неё есть.
EVENTS_LINE = re.compile(LINE_START + r"событи\w*[^\w\n]*\n?[^\w\n]*(?:был\w*|не\s+был\w*|нет\b|да\b)",
                         re.I | re.M)
# Строка появилась выпуском этапа 2 (UPGRADE-2026-12-12-card-close-answer.md). Блок, записанный раньше,
# её знать не мог: спрашивать его — шум общего прогона у ролей, которые смену с тех пор не закрывали.
EVENTS_LINE_SINCE = "2026-12-12 00:00:00"
NUMBER_REF = re.compile(r"(?:записк|карточк)\w*\s+#\d+", re.I)
PLAN_MARK = re.compile(r"сверен\w*\s+с\s+state\s+" + TIME, re.I)
CLOSED = re.compile(r"смена\s+закрыта", re.I)
PLAN_HEAD_LINES = 5
FORM = ["   форма блока (раздел state):",
        "      ## КОНЕЦ СМЕНЫ <YYYY-MM-DD HH:MM> UTC",
        "      - последним: … (записка #N или карточка #N)",
        "      - не доделано: … и почему",
        "      - жду: … от кого",
        "      - ошибалась: …",
        "      - события: были (каждое — improve.py add) или не было — строка необязательна"]


def norm(t):
    """Час к виду «YYYY-MM-DD HH:MM:SS» — так его хранит база, и строки сравнимы."""
    t = t.replace("T", " ")
    return t if len(t) == 19 else t + ":00"


def ahead_limit(reference):
    """Предел для часа блока: час сохранения раздела (или «сейчас») плюс запас; None — если часа нет."""
    if not reference:
        return None
    try:
        at = datetime.strptime(norm(str(reference).strip()[:19]), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    return (at + timedelta(minutes=AHEAD_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")


def later_than(hour, limit):
    """Час блока позже предела? Оба — «YYYY-MM-DD HH:MM:SS»; без предела — нет."""
    return bool(limit) and hour > limit


def same_level_parts(state_body, end, level):
    """Имена частей, записанных заголовками уровня блока ПОДРЯД сразу за ним (карточка #710 ③).

    Ряд кончается первым заголовком того же уровня или выше, который словом части не назван;
    заголовки глубже лежат внутри этих разделов и ряд не рвут."""
    names = []
    for h in ANY_HEADING.finditer(state_body, end):
        deep = len(h.group(1))
        if deep > level:
            continue
        if deep < level:
            break
        text = state_body[h.start():].split("\n", 1)[0]
        name = next((n for n, rx in PARTS if rx.match(text)), None)
        if name is None:
            break
        names.append(name)
    return names


def find_block(state_body, not_after=None):
    """(час блока, текст блока, начало заголовка) — по НОВЕЙШЕМУ по часу заголовку «КОНЕЦ СМЕНЫ», или None.

    not_after — час сохранения раздела (или «сейчас» при сохранении). Блок с часом ПОЗЖЕ него новейшим
    быть не может: это местный час под словом «UTC» (карточка #710 ④; такой сдвиг у себя поймала RCC,
    записка #5752). Если поздние все — выбирать не из чего, судится как прежде, а час назван находкой.

    Новейший, а не последний в тексте: новый блок ставят первым, и блок прошлой смены, если его
    не убрали, лежит НИЖЕ — по последнему проверка судила бы его (замечание COORD к карточке #703).

    Блок кончается ЛЮБЫМ следующим заголовком того же уровня или выше; части-подзаголовки
    («### последним») принимаются только глубже заголовка блока. Раздел того же уровня, названный
    словом части («## Ошибки и уроки месяца»), в блок не входит и пропущенную часть не прячет
    (CORE, записка #5744)."""
    if not state_body:
        return None
    found = list(HEADING.finditer(state_body))
    if not found:
        return None
    limit = ahead_limit(not_after)
    timely = [x for x in found if not later_than(norm(x.group(2)), limit)]
    found = timely or found
    m = max(found, key=lambda x: (norm(x.group(2)), x.start()))
    level = len(m.group(1))
    end = len(state_body)
    for h in ANY_HEADING.finditer(state_body, m.end()):
        if len(h.group(1)) <= level:
            end = h.start()
            break
    return norm(m.group(2)), state_body[m.start():end], m.start()


def unrecognized(state_body):
    """Строки, похожие на заголовок блока, но не разобранные, — после последнего узнанного
    заголовка (или все, если узнанного нет). Каждая — текст строки, до 100 знаков."""
    if not state_body:
        return []
    starts = {m.start() for m in HEADING.finditer(state_body)}
    last = max(starts) if starts else -1
    # Строка — целиком, а не совпавший кусок: образец кончается на первой дате, и «26.08 18:5x UTC»
    # иначе показывался бы обрубком «… 26.08» (замер по истории памяти, карточка #706).
    hits = {m.start() for m in LOOKS_LIKE.finditer(state_body)}
    # Карточка #710 ①: строчными без «#», но с полным часом UTC — тоже несостоявшийся заголовок.
    hits |= {m.start() for m in LOOKS_LIKE_LOWER.finditer(state_body)}
    return [state_body[s:].split("\n", 1)[0].strip()[:100] for s in sorted(hits)
            if s > last and s not in starts]


def plan_mark(plan_body):
    """Час из «сверен с state <UTC>» в первых строках plan, или None."""
    if not plan_body:
        return None
    head = [l for l in plan_body.splitlines() if l.strip()][:PLAN_HEAD_LINES]
    for line in head:
        m = PLAN_MARK.search(line)
        if m:
            return norm(m.group(1))
    return None


def block_findings(state_body, plan_body, not_after=None):
    """(час блока или None, находки по самому блоку, находка по plan или None).

    not_after — час сохранения раздела state (общий прогон) или «сейчас» (сохранение): см. find_block().

    Без блока — (None, [], None): роль, не закрывавшая смену, не судится.
    ⚖️ Находка по plan отдана ОТДЕЛЬНО: при сохранении state она — следующий шаг
    (plan сохраняют после state), а при сохранении plan и в общем прогоне — недочёт."""
    got = find_block(state_body, not_after)
    if not got:
        return None, [], None
    when, block, start = got
    findings = []
    heads = [norm(x.group(2))[:16] for x in HEADING.finditer(state_body)]
    if len(heads) > 1:
        findings.append(f"блоков «КОНЕЦ СМЕНЫ» в state {len(heads)} ({' · '.join(heads)} UTC) — судится "
                        f"новейший, {when[:16]} UTC; блок прошлой смены убери: блок в state один")
    # Карточка #710 ④: час блока позже сохранения раздела — местный час под словом «UTC».
    limit = ahead_limit(not_after)
    ahead = [norm(x.group(2))[:16] for x in HEADING.finditer(state_body) if later_than(norm(x.group(2)), limit)]
    if ahead:
        findings.append(f"час блока «КОНЕЦ СМЕНЫ» ({' · '.join(ahead)} UTC) позже сохранения раздела "
                        f"({str(not_after).strip()[:16]} UTC) — похоже на местный час под словом «UTC»: "
                        "впиши час UTC")
    # Карточка #710 ②: блок уровня «#» вбирает разделы «##» ниже, и слова этих разделов читаются частями.
    level = len(block) - len(block.lstrip("#"))
    inner = [h for h in ANY_HEADING.finditer(block) if h.start() > 0 and len(h.group(1)) > level]
    if level == 1 and inner:
        findings.append(f"заголовок блока — уровня «#»: разделов глубже в блок вошло {len(inner)}, и "
                        "пропущенная часть за их словами не видна; заголовок блока — «## КОНЕЦ СМЕНЫ …»")
    # Карточка #710 ⑤: прежний текст раздела без заголовка за блоком по форме не отличить от
    # многострочной части — судится длина: настоящие блоки короткие (замер — у LONG_BLOCK_LINES).
    lines = len([l for l in block.splitlines() if l.strip()])
    if lines > LONG_BLOCK_LINES:
        findings.append(f"блок длиной {lines} непустых строк (обычный — до {LONG_BLOCK_LINES}): похоже, в "
                        "него вошёл прежний текст раздела без заголовка, и пропущенная часть может прятаться "
                        "в нём; поставь за блоком заголовок раздела («## Состояние»)")
    starts, missing = [], []
    for name, rx in PARTS:
        m = rx.search(block)
        if m:
            starts.append((m.start(), name))
        else:
            missing.append(name)
            findings.append(f"нет части «{name}»")
    # Карточка #710 ③: часть, записанная заголовком ТОГО ЖЕ уровня, что и блок, блок закрывает.
    # «нет части» тогда верно по форме, но роль часть написала — говорим, что с ней не так.
    beside = same_level_parts(state_body, start + len(block), level)
    named_beside = [name for name in missing if name in beside]
    if named_beside:
        findings.append("слово части " + ", ".join(f"«{name}»" for name in named_beside) + " стоит заголовком "
                        "того же уровня, что и блок, сразу за ним: такой заголовок блок закрывает. Если это "
                        f"части блока — опусти их на уровень ниже («{'#' * (level + 1)} …») или запиши "
                        "строками списка")
    # Текст части «последним» — от её начала до начала следующей части (или конца блока).
    starts.sort()
    for i, (pos, name) in enumerate(starts):
        if name != "последним":
            continue
        end = starts[i + 1][0] if i + 1 < len(starts) else len(block)
        if not NUMBER_REF.search(block[pos:end]):
            findings.append("в части «последним» нет номера: «записка #N» или «карточка #N»")
    plan_finding = None
    if plan_body is None:
        plan_finding = "раздела plan нет — сверять не с чем"
    else:
        mark = plan_mark(plan_body)
        if mark is None:
            plan_finding = (f"в первых {PLAN_HEAD_LINES} строках plan нет «сверен с state <UTC>» "
                            f"(поправка Б); блок конца смены — {when} UTC")
        elif mark < when:
            plan_finding = (f"plan сверен с state {mark} UTC — раньше блока конца смены {when} UTC: "
                            "сохрани plan со свежей строкой «сверен с state <UTC>»")
    return when, findings, plan_finding


def events_warning(state_body, not_after=None):
    """Текст предупреждения, если в блоке нет строки «события: были / не было»; иначе None.

    План 16, этап 2. Отдельно от block_findings(): строка необязательна, её отсутствие — не находка,
    и вердикт проверки (число находок, код выхода, «✅») от неё не зависит. Судится тот же блок, что
    и там (not_after — тот же час). Блок старше EVENTS_LINE_SINCE не спрашивается."""
    got = find_block(state_body, not_after)
    if not got:
        return None
    when, block, _ = got
    if when < EVENTS_LINE_SINCE or EVENTS_LINE.search(block):
        return None
    return (f"в блоке «КОНЕЦ СМЕНЫ {when[:16]} UTC» нет строки «события: были» или «события: не было» — "
            "были ли по ходу смены сбои, отказы, недоразумения (каждое записывается командой improve.py add); "
            "строка необязательна: это предупреждение, не находка")


def unrecognized_lines(state_body):
    """Строки «⚠️ … блок не узнан» для save_lines() и общего прогона."""
    return [f"строка «{line}» похожа на заголовок блока конца смены, но блок НЕ УЗНАН: заголовок — "
            "«## КОНЕЦ СМЕНЫ YYYY-MM-DD HH:MM UTC» (знак «#» в начале строки, дата через дефис, час UTC)"
            for line in unrecognized(state_body)]


def shift_notes(con, role, when):
    """Записки роли после блока: (до «смена закрыта» — [(номер, час)], первая «смена закрыта» —
    (номер, час) или None, записок после неё — число).

    ⚖️ Час блока — с точностью до минуты. «смена закрыта» ищется С МИНУТЫ блока: роль часто
    сохраняет блок и закрывается в одну минуту (CHROME — за 74 с). Прочие записки той же минуты
    не считаются: они могли уйти до сохранения блока. Записки после «смена закрыта» — уже новая
    смена (роль проснулась), находкой они не считаются. Читается messages_all — лента вместе
    с архивом: роль спит и дольше срока переноса в архив (RCC — 34 дня)."""
    has_view = con.execute("SELECT 1 FROM sqlite_master WHERE name='messages_all'").fetchone()
    src = "messages_all" if has_view else "messages"
    next_minute = con.execute("SELECT datetime(?, '+60 seconds')", (when[:16] + ":00",)).fetchone()[0]
    since = when[:16] + ":00"
    rows = con.execute(
        f"SELECT id, timestamp, body_md FROM {src} WHERE writer_role=? "
        "AND timestamp >= ? ORDER BY timestamp, id", (role, since)).fetchall()
    before, closed, later, seen = [], None, 0, set()
    for i, ts, b in rows:
        if i in seen:
            continue
        seen.add(i)
        if closed:
            later += 1
        elif CLOSED.search("\n".join((b or "").splitlines()[:3])):
            closed = (i, ts)
        elif ts >= next_minute:
            before.append((i, ts))
    return before, closed, later


def past_shift_line(con, role, when):
    """«ℹ️ … блок прошлой смены», если после записки «смена закрыта» роль уже писала; иначе None."""
    if con is None or not role:
        return None
    _, closed, later = shift_notes(con, role, when)
    if not closed or not later:
        return None
    return (f"ℹ️ блок «КОНЕЦ СМЕНЫ {when[:16]} UTC» — прошлой смены: после записки «смена закрыта» "
            f"#{closed[0]} ({closed[1]} UTC) роль писала ещё {later}; проверка его как свежий не судит")


def save_lines(state_body, plan_body, section, con=None, role=None, now=None):
    """Строки для save-phoenix.py под «OK» (карточка #702, место вызова ①). Без блока — [].

    Предупреждение, не отказ: это минута закрытия чата (правило phoenix-save-on-stop).
    con и role (необязательны) — чтобы узнать блок прошлой смены и не ставить ему «✅»."""
    out = [f"⚠️ {line}" for line in unrecognized_lines(state_body)]
    need_form = bool(out)
    # Карточка #710 ④: раздел сохраняется сейчас — блок с часом позже «сейчас» новейшим не бывает.
    # now называет приёмка; в работе — час машины в UTC.
    reference = now or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    when, findings, plan_finding = block_findings(state_body, plan_body, reference)
    if when is None:
        return out + (FORM if need_form else [])
    past = past_shift_line(con, role, when)
    if past:
        return out + (FORM if need_form else []) + [past]
    head = f"блок «КОНЕЦ СМЕНЫ {when[:16]} UTC»"
    out += [f"⚠️ {head}: {f}" for f in findings]
    if any(f.startswith("нет части") for f in findings):
        need_form = True
    if need_form:
        out += FORM
    if plan_finding and section == "state":
        out.append(f"👉 {head} сохранён; следующим — plan со строкой «сверен с state {when[:16]} UTC» "
                   "в первых строках раздела")
    elif plan_finding:
        out.append(f"⚠️ {head}: {plan_finding}")
    if not out:
        out.append(f"✅ {head}: четыре части на месте, plan сверен")
    # План 16, этап 2: строки «события: …» нет — предупреждение ПОСЛЕ решения о «✅»: вердикт тот же
    note = events_warning(state_body, reference)
    if note:
        out.append(f"⚠️ {note}")
    return out


def check_role(con, role, soft):
    rows = {s: (b, t) for s, b, t in con.execute(
        "SELECT section, body, saved_at FROM phoenix WHERE role=? AND section IN ('state','plan')", (role,))}
    state_body, state_saved = rows.get("state", (None, None))
    plan_body, plan_saved = rows.get("plan", (None, None))
    mark = "⚠️ " if soft else "   "
    bad = unrecognized_lines(state_body)
    when, findings, plan_finding = block_findings(state_body, plan_body, state_saved)
    if when is None and not bad:
        return None
    findings = bad + findings
    missing_parts = bool(bad) or any(f.startswith("нет части") for f in findings)
    title = f"блок «КОНЕЦ СМЕНЫ {when[:16]} UTC»" if when else "блок конца смены"
    if when:
        if plan_finding:
            findings.append(plan_finding)
        elif plan_saved and plan_saved[:16] < when[:16]:
            findings.append(f"plan сохранён {plan_saved[:16]} UTC — раньше блока {when[:16]} UTC: строка "
                            "«сверен с state» написана, а раздел после блока не сохранялся")
        before, closed, later = shift_notes(con, role, when)
        if before:
            shown = " · ".join(f"записка #{i} ({ts} UTC)" for i, ts in before[:5])
            more = f" и ещё {len(before) - 5}" if len(before) > 5 else ""
            findings.append(f"после блока у роли записок: {len(before)} — {shown}{more}; блок конца смены "
                            "должен быть последним, кроме самой записки «смена закрыта»")
    if findings:
        print(f"{mark}{role}: {title} — находок {len(findings)}")
        for f in findings:
            print(f"{mark}   · {f}")
        if missing_parts and not soft:
            print("\n".join(FORM))
    else:
        print(f"✅ {role}: {title} — четыре части на месте, plan сверен, записок между блоком и "
              "«смена закрыта» нет")
    if when:
        past = past_shift_line(con, role, when)
        if past:
            print(f"   {role}: {past}")
        else:
            # План 16, этап 2: предупреждение не входит в находки — код выхода и итог от него не меняются.
            # Блок прошлой смены не спрашивается: роль уже проснулась, ответ дописывать некуда.
            note = events_warning(state_body, state_saved)
            if note:
                print(f"⚠️ {role}: {note}")
    return len(findings)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default=None, help="путь к базе (по умолчанию — живая база контура)")
    ap.add_argument("--role", default=None, help="одна роль; без флага — все роли с разделом state")
    ap.add_argument("--soft", action="store_true",
                    help="код 0 всегда, находки строками «⚠️» (для общего прогона guard-all.py)")
    a = ap.parse_args()
    # ⚖️ Импорт здесь, а не в шапке: save-phoenix.py грузит этот файл ради save_lines(),
    # и соседние модули ему не нужны — их отсутствие не должно ронять сохранение.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import mezo_read       # чтение базы — через службу
    if a.db:
        db = Path(a.db)
    else:
        import mezo_paths  # пути машины выводятся, не впечатаны
        db = mezo_paths.live_db()
    try:
        con = mezo_read.connect(db, __file__, check=True)
        con.execute("SELECT 1 FROM phoenix LIMIT 1")
    except sqlite3.Error as e:
        print(f"⛔ память не прочитана ({e}) — НЕ ПРОВЕРЕНО, это не «чисто»")
        return 2
    roles = [a.role.upper()] if a.role else [
        r for (r,) in con.execute("SELECT DISTINCT role FROM phoenix WHERE section='state' ORDER BY role")]
    judged, total = 0, 0
    for role in roles:
        n = check_role(con, role, a.soft)
        if n is not None:
            judged += 1
            total += n
    con.close()
    print(f"ИТОГ: ролей смотрено {len(roles)} · с блоком конца смены {judged} · находок {total}"
          + ("" if judged else " — блока нет ни у одной роли, судить нечего"))
    if a.soft:
        return 0
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
