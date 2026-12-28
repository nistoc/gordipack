#!/usr/bin/env python
# SURFACES: memory
# -*- coding: utf-8 -*-
r"""ГОРЯЧАЯ ПАМЯТЬ И АРХИВ: унести из раздела то, что роль не читает при пробуждении.

ПРЕДМЕТ (карточка #523). Память роли читается ЦЕЛИКОМ при каждом пробуждении, и замер
2026-09-04 13:25 UTC говорит, сколько это стои́т: 65 938 … 123 980 знаков на роль, семь
разделов у каждой. Порог 20 000 стои́т на РАЗДЕЛЕ, то есть разрешает 140 000 на роль —
ограничение поставлено не на тот предмет, что расходуется.

⚖️ ЧТО ЗДЕСЬ ГОРЯЧЕЕ, А ЧТО В АРХИВ — правило свода `memory-hot-and-archive`. Инструмент
его НЕ придумывает и не подменяет: он показывает блоки, предлагает разметку ПО ПРАВИЛУ
и переносит то, что назвала рука. Решение остаётся за ролью — но правило одно на всех,
иначе через неделю у девяти ролей девять разных устройств памяти.

⛔ РОЛЬ ЖМЁТ СВОЮ ПАМЯТЬ САМА. Слово владельца 2026-09-04 13:41 UTC: «только свою,
остальные сами». Чужую можно ПОКАЗАТЬ (--preview), но не перенести: у переноса чужой
памяти нет способа узнать, что в ней важно её владельцу.

ПОТЕРЬ НОЛЬ ПО ПОСТРОЕНИЮ: перенос — это строки в архив и укорачивание горячего тела ОДНОЙ
транзакцией, и прежнее тело раздела целиком остаётся в истории разделов. Ни один путь этого
инструмента не удаляет текст. Пишет служба контура (тело memory-write); здесь — разметка,
проверка суммы знаков и печать. Раздел изменён другим вызовом, пока шёл этот, — отказ.

🎯 КАРТОЧКА #627: перенос ТЕМ ЖЕ ВЫЗОВОМ сводит записи раздела (`phoenix_records`) с
укороченным текстом. Иначе записи оставались бы от ПРЕЖНЕГО (более длинного) тела до
следующего сохранения памяти — и поиск по памяти (find-phoenix.py) находил бы в «живой
памяти» то, что уже унесено в архив. Сбой записей переноса не отменяет: он назван строкой.

Зовут так:
    python <КОНТУР>/vnext-tools/memory-archive.py --role PROTO --section state --preview
    python <КОНТУР>/vnext-tools/memory-archive.py --role PROTO --section state --move 3 7 9
    python <КОНТУР>/vnext-tools/memory-archive.py --role PROTO --section state --move-lines 120-480 --expect-version 512
    python <КОНТУР>/vnext-tools/memory-archive.py --role PROTO --show 77 --out <файл>
    python <КОНТУР>/vnext-tools/memory-archive.py --role PROTO --find "будильник"
    python <КОНТУР>/vnext-tools/memory-archive.py --role PROTO --list
    python <КОНТУР>/vnext-tools/memory-archive.py --role PROTO --without-address
    python <КОНТУР>/vnext-tools/memory-archive.py --role PROTO --address 57 58 --to "карточка #12"

КУСКИ БЕЗ АДРЕСА кладёт в архив не рука, а save-phoenix.py: строки, исчезнувшие из памяти при сохранении раздела.
Среди них бывает незакрытое дело, поэтому роль называет, куда оно ушло (--address … --to …).
"""
from __future__ import annotations

import argparse
import datetime
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_memory  # noqa: E402 — запись памяти у службы контура: вызов и разбор её ответа
import mezo_paths  # noqa: E402 — пути машины выводятся, не впечатаны (#153)

# Прежние имена предметов записи: лежат в поле phoenix_records.subject, пока раздел не сохранили
# заново. Инструменты пишут новое имя, а читают оба (memory-records.py, find-phoenix.py).
OLD_SUBJECT_NAMES = {"надгробие": "пометка о снятии"}


def current_subject(name):
    """Предмет записи под нынешним именем."""
    return OLD_SUBJECT_NAMES.get(name, name)


HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
HOT_TARGET_CHARS = 4000        # знаков на раздел — цель карточки #523, не запрет
TOPIC_CHARS = 70               # знаков в теме куска: темы печатаются списком
CHAT_ENV = "CLAUDE_CODE_SESSION_ID"      # номер чата: по нему служба узнаёт второй чат той же роли

# ── ПРИМЕТЫ ПРАВИЛА ПЕРЕНОСА ───────────────────────────────────────────────────────
# ⚖️ Это ПОДСКАЗКА, а не приговор: приметы ищут слова, а решает смысл. Инструмент
# говорит «похоже на архивное» и «похоже на горячее», и обе стороны показывает
# ЧЕСТНО — молчание приметы не значит «можно уносить».
HOT_MARKERS = ("действует", "право", "разрешено", "запрещено", "⛔", "🔑",
               "инвариант", "слово владельца", "сейчас", "в работе", "план",
               "следующий шаг", "не отозван", "ЗАПРЕТ", "ОБЯЗАН")
# ⚖️ АРХИВНЫЕ ПРИМЕТЫ ДЕЛЯТСЯ НА ДВЕ ГРУППЫ, И ЭТО НЕ ОФОРМЛЕНИЕ. Правило
# memory-hot-and-archive ставит порог в семь суток НЕ ВСЕМУ: закрытым работам,
# прежним редакциям и подробностям замеров возраст не назначен вовсе, а разборам
# уроков и надгробиям — назначен. Один список на обе группы врал бы в обе стороны.
ARCHIVE_MARKERS_AGELESS = ("закрыт", "завершён", "завершен", "сделано", "прежн",
                      "было:", "история")
ARCHIVE_MARKERS_BY_AGE = ("⚰️", "надгробие", "пометка о снятии", "отозван", "снято", "оплачено", "урок")
ARCHIVE_MARKERS = ARCHIVE_MARKERS_AGELESS + ARCHIVE_MARKERS_BY_AGE
# «Пометка» склоняется: «несёт пометку о снятии», «отменён пометкой о снятии». Приметы сравниваются подстрокой, и без
# приведения к именительному такие строки не узнавались; у слова «надгробие» эти падежи находила сама подстрока.
WITHDRAWN_NOTE = re.compile(r"помет\w+\s+о\s+снятии")


def lowered_for_marks(text: str) -> str:
    """Текст, с которым сравнивают приметы: строчными, «пометка о снятии» — в именительном падеже."""
    return WITHDRAWN_NOTE.sub("пометка о снятии", text.lower())


RULE_LINE_RE = re.compile(r"^\s*[─═━=*-]{6,}\s*$")
# ⚡ ЧЕРТА С ТЕКСТОМ ВНУТРИ — «═══ §ПРАВА — ЧТО РАЗРЕШЕНО ═══». Нашёл @RCC 04.09 20:13 UTC
# (записка #4707): его разметка ВСЯ такая — 0 строк ловил образец выше, 52 такие. Раздел
# резался «по абзацам» механически, и на кусок, начатый посреди мысли, навешивались предмет
# и условие снятия. Число кусков при этом почти не менялось (5 против 7) — потому беда
# невидима любой проверке по количеству. Такая черта — ЗАГОЛОВОК: с неё блок НАЧИНАЕТСЯ.
# 🩸 И половина против неё, которую @RCC назвал сам (записка #4717): 2 из 6 его черт лежат
# ВНУТРИ огороженных «```» блоков — резать там нельзя, иначе блок кода разъедется пополам,
# а сумма знаков сойдётся и проверка смолчит. ⇒ обе черты не режут внутри ограды.
RULE_LINE_TEXT_RE = re.compile(r"^\s*[─═━]{3,}\s*(.+?)\s*[─═━]{3,}\s*$")
FENCE_RE = re.compile(r"^\s*```")
PARAGRAPH_TARGET_CHARS = 2000          # знаков — во что склеивать абзацы, когда разметки нет


def _by_headings(lines):
    chunks, current = [], {"тема": "⟨шапка раздела⟩", "уровень": 0, "строки": []}
    for line in lines:
        m = HEADING_RE.match(line.rstrip("\n"))
        if m:
            if current["строки"]:
                chunks.append(current)
            current = {"тема": m.group(2), "уровень": len(m.group(1)), "строки": [line]}
        else:
            current["строки"].append(line)
    if current["строки"]:
        chunks.append(current)
    return chunks


def _rule_lines_outside_fences(lines) -> int:
    """Сколько черт-разделителей (обоих видов) стоит ВНЕ огороженных блоков кода."""
    n, in_fence = 0, False
    for line in lines:
        s = line.rstrip("\n")
        if FENCE_RE.match(s):
            in_fence = not in_fence
            continue
        if not in_fence and (RULE_LINE_RE.match(s) or RULE_LINE_TEXT_RE.match(s)):
            n += 1
    return n


def _by_rule_lines(lines):
    chunks, current = [], {"тема": "⟨до первой черты⟩", "уровень": 1, "строки": []}
    in_fence = False
    for line in lines:
        s = line.rstrip("\n")
        if FENCE_RE.match(s):
            in_fence = not in_fence          # внутри ограды ни одна черта не режет
        # 🩸 ЧИСТАЯ ЧЕРТА ПРОВЕРЯЕТСЯ ПЕРВОЙ: «──────────» подходит и под образец «черта с
        # текстом» (три чёрточки · «текст» из чёрточек · три чёрточки) — контроль ③ приёмки
        # покраснел на первом же прогоне: темы «─». Порядок проверок здесь несущий.
        m = None if in_fence or FENCE_RE.match(s) or RULE_LINE_RE.match(s) else RULE_LINE_TEXT_RE.match(s)
        if m:                            # черта с текстом — заголовок: блок НАЧИНАЕТСЯ с неё
            if current["строки"]:
                chunks.append(current)
            current = {"тема": m.group(1)[:70], "уровень": 1, "строки": [line]}
            continue
        current["строки"].append(line)
        if not in_fence and RULE_LINE_RE.match(s) and current["строки"]:
            chunks.append(current)        # чистая черта — блок ЗАКРЫВАЕТСЯ ею, как и прежде
            current = {"тема": "⟨после черты⟩", "уровень": 1, "строки": []}
    if current["строки"]:
        chunks.append(current)
    for chunk in chunks:                       # тема — первая содержательная строка куска
        if not chunk["тема"].startswith("⟨"):  # черта с текстом уже дала тему — не затирать
            continue
        for line in chunk["строки"]:
            stripped = line.strip()
            if stripped and not RULE_LINE_RE.match(stripped):
                chunk["тема"] = stripped[:70]
                break
    return chunks


def _by_paragraphs(lines):
    """Склеить абзацы (группы строк между пустыми) в куски около PARAGRAPH_TARGET_CHARS знаков.

    🩸 ВТОРАЯ ДВЕРЬ (карточка #541, находка @RCC записка #4735, 04.09 21:30 UTC): резка по
    черте ограду уже уважала, а ЭТА — нет. Пустая строка ВНУТРИ блока «```» считалась
    границей абзаца, и до-резка крупного куска ставила границу посреди кода: кусок 2/3
    начинался с открывающей ограды без закрывающей, кусок 3/3 — наоборот. Сумма знаков
    при этом сходилась знак в знак — проверка по числам эту беду не покрасит НИКОГДА.
    ⚡ КЛАСС (его): починка одного представителя класса оставляет класс живым; предмет
    один (ограда), механизмы разные (черта · абзац). И его же встречный случай «черта
    внутри ограды не режет» был зелен ПО ПОСТРОЕНИЮ — определял предмет разметкой, а беда
    пришла длиной. Верный встречный — ПО ДЛИНЕ: блок кода длиннее порога до-резки, границы
    не попадают внутрь ограды (в приёмке).
    ⇒ Пустая строка внутри ограды абзац НЕ закрывает. Непарная ограда (нечётное число «```»
    в разделе) держит «в коде» до конца — тогда хвост уйдёт одним куском, и это честнее,
    чем разрезать то, чью границу мы не знаем.
    """
    paragraphs, current, in_fence = [], [], False
    for line in lines:
        current.append(line)
        if FENCE_RE.match(line.rstrip("\n")):
            in_fence = not in_fence
            continue
        if not line.strip() and not in_fence:
            paragraphs.append(current)
            current = []
    if current:
        paragraphs.append(current)
    chunks, accumulator = [], []
    for paragraph in paragraphs:
        accumulator.extend(paragraph)
        if len("".join(accumulator)) >= PARAGRAPH_TARGET_CHARS:
            chunks.append(accumulator)
            accumulator = []
    if accumulator:
        chunks.append(accumulator)
    ready = []
    for chunk_lines in chunks:
        # тема — первая содержательная строка, но НЕ сама ограда: кусок, начатый с «```»,
        # звался бы «```» и по предмету его было бы не спросить
        topic = next((line.strip()[:70] for line in chunk_lines
                     if line.strip() and not FENCE_RE.match(line.rstrip("\n"))),
                    "⟨без первой строки⟩")
        ready.append({"тема": topic, "уровень": 1, "строки": chunk_lines})
    return ready


def blocks(text: str) -> tuple[list[dict], str]:
    """Разбить тело раздела на блоки. ВОЗВРАЩАЕТ И СПОСОБ, которым разрезано.

    🩸 ПОЧЕМУ СПОСОБОВ ТРИ, А НЕ ОДИН — замер 2026-09-04 13:31 UTC по всем 63 разделам
    девяти ролей: заголовков «#» нет ВОВСЕ у RCC во всех её разделах, и ещё у четырёх
    ролей часть разделов без разметки — 16 из 63. Инструмент с одним способом работал
    бы у трёх четвертей контура и МОЛЧА не работал бы у RCC целиком, выдавая её память
    одним нерезаемым куском.
    ⚡ Класс: «работает на моих данных» — это своя ветка, и она молчит о чужих.

    ⚖️ И СПОСОБ ПЕЧАТАЕТСЯ ВСЛУХ. Резка по абзацам даёт куски, границы которых выбрал
    механизм, а не автор памяти, — читающий обязан это знать, иначе примет случайную
    границу за смысловую.

    ⚖️ КЛЮЧИ СЛОВАРЯ КУСКА («тема» · «уровень» · «строки» · «тело» · «знаков») ОСТАВЛЕНЫ
    ПО-РУССКИ НАРОЧНО (карточка #627, перевод имён memory-archive.py): их читает ЧУЖОЙ
    файл, memory-records.py (`_ma.блоки(body)[...]["тело"]`, `["знаков"]`, `["тема"]`),
    который эта правка не трогает — «ключи словарей, уходящие в чужой файл» не переводятся.
    """
    lines = text.splitlines(keepends=True)
    heading_count = sum(1 for line in lines if HEADING_RE.match(line.rstrip("\n")))
    if heading_count >= 2:
        chunks, method = _by_headings(lines), "по заголовкам («#»)"
    elif _rule_lines_outside_fences(lines) >= 2:
        chunks, method = _by_rule_lines(lines), "по чертам-разделителям (в т.ч. с текстом внутри; внутри «```» не режет)"
    else:
        chunks, method = _by_paragraphs(lines), (
            f"ПО АБЗАЦАМ (~{PARAGRAPH_TARGET_CHARS}б) — разметки в разделе нет, границы выбрал "
            "механизм, а не автор памяти")
    # ── ДО-РЕЗКА КРУПНЫХ КУСКОВ ────────────────────────────────────────────────
    # 🩸 ОПЛАЧЕНО СВОЕЙ ЖЕ ПАМЯТЬЮ: у PROTO·state ДВА заголовка на 19 709 знаков —
    # признак «заголовки есть» срабатывал, а резка давала кусок в 17 810 знаков,
    # то есть не давала ничего. ⚡ КЛАСС: признак проверял НАЛИЧИЕ разметки, а нужен
    # был ЕЁ РЕЗУЛЬТАТ. Проверка наличия зеленеет там, где толку нет.
    large_threshold = 2 * PARAGRAPH_TARGET_CHARS
    was_recut = False
    smaller = []
    for chunk in chunks:
        body = "".join(chunk["строки"])
        if len(body) <= large_threshold:
            smaller.append(chunk)
            continue
        was_recut = True
        parts = _by_paragraphs(chunk["строки"])
        for n, part in enumerate(parts, 1):
            # 🩸 ТЕМА КУСКА — ЕГО ПЕРВАЯ СОДЕРЖАТЕЛЬНАЯ СТРОКА, А НЕ «часть N ИЗ M».
            # Первая редакция звала до-резанные куски «⟨шапка раздела⟩ · часть 2/7» —
            # и такой архив НЕЛЬЗЯ СПРОСИТЬ ПО ПРЕДМЕТУ: номер части не предмет.
            # ⚡ Класс: механическая резка даёт механические имена, и вместе с ними
            # уходит ровно то, ради чего архив заводили. Поймано на своей же памяти
            # через минуту после первого переноса (2026-09-04 13:36 UTC).
            own_parts = _by_paragraphs(part["строки"])  # тема уже вычислена внутри
            part["тема"] = (own_parts[0]["тема"] if own_parts else chunk["тема"])[:70]
            if len(parts) > 1:
                part["тема"] += f"  ⟨{n}/{len(parts)} из «{chunk['тема'][:28]}»⟩"
            part["уровень"] = chunk["уровень"]
            smaller.append(part)
    chunks = smaller
    if was_recut:
        method += f" + крупные куски (>{large_threshold}б) до-резаны по абзацам"

    for chunk in chunks:
        chunk["тело"] = "".join(chunk["строки"])
        chunk["знаков"] = len(chunk["тело"])
    return chunks, method


# ⚖️ ПСЕВДОНИМ, А НЕ ПЕРЕИМЕНОВАНИЕ ЗВОНЯЩИХ (карточка #627, ловушка ②): функцию зовут
# СНАРУЖИ по этому имени — memory-records.py (`_ma.блоки(body)`, файл трогать запрещено)
# и приёмки bite-memory-archive.py / bite-memory-archive-nodate.py (`m.блоки(...)`,
# импорт через importlib, тоже по имени). Оставляем прежнее имя рабочим псевдонимом —
# правка вызывающих здесь либо запрещена, либо не входит в это задание.
блоки = blocks


AGE_THRESHOLD_DAYS = 7            # правило memory-hot-and-archive: разборы моложе — НЕ уносят
DATE_PATTERNS = (
    re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)\b"),          # 2026-09-04
    re.compile(r"\b(\d\d)\.(\d\d)\.(20\d\d)\b"),        # 04.09.2026
    re.compile(r"\b(\d\d)\.(\d\d)\b(?!\.)"),            # 04.09 — год подразумевается текущий
)


def freshness_detail(body: str, today: datetime.date):
    """(сколько суток самой свежей дате НЕ В БУДУЩЕМ | None, самая поздняя дата в будущем | None).

    🩸 КАРТОЧКА 786 (находка @CORE, записка #6469 §⑤): возраст считался по самой свежей дате
    в теле БЕЗ оглядки на «сегодня», и дата-горизонт («до 2027-09-01») давала возраст −290
    суток: блок считался свежим, и правило «разборы держим до 7 суток» запирало его НАВСЕГДА —
    чем дальше горизонт, тем прочнее замок. Будущая дата — это срок, а не возраст: в счёт
    возраста она не идёт. Если же в теле ТОЛЬКО будущие даты, возраст неизвестен (первое
    значение None, второе — самая поздняя из них): блок не выдаётся ни за свежий, ни за старый.
    ⚡ КЛАСС: «самая свежая» и «самая близкая к сегодня» — разные порядки, пока в данных
    бывают даты после сегодня."""
    found = []
    for n, pattern in enumerate(DATE_PATTERNS):
        for m in pattern.finditer(body):
            try:
                if n == 0:
                    d = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                elif n == 1:
                    d = datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                else:
                    d = datetime.date(today.year, int(m.group(2)), int(m.group(1)))
                    # ⚖️ «04.09» без года: если вышло будущее — значит это прошлый год.
                    # Иначе декабрьские записи в январе выглядели бы свежими на год вперёд.
                    if d > today:
                        d = d.replace(year=today.year - 1)
            except ValueError:
                continue                      # 32.13 и подобное — не дата, молча мимо
            found.append(d)
    not_future = [d for d in found if d <= today]
    future = [d for d in found if d > today]
    return ((today - max(not_future)).days if not_future else None,
            max(future) if future else None)


def freshness(body: str, today: datetime.date):
    """Сколько суток самой СВЕЖЕЙ дате в блоке, не считая дат в будущем. None — возраст
    мерить нечем: дат нет вовсе либо в теле только даты после сегодняшней (см. freshness_detail).

    🩸 ЗАЧЕМ — находка @COORD при приёмке карточки #523 (записка #4679): примета судила
    по СЛОВУ в тексте («закрыт», «снято», «оплачено»), а правило судит по ВОЗРАСТУ.
    Слово в тексте есть почти всегда, возраст — отдельная вещь, и они разошлись:
    блоку четверо суток, примета звала унести, правило запрещало.
    ⚡ КЛАСС: ПОДСКАЗКА И ПРАВИЛО ОТВЕЧАЮТ НА РАЗНЫЕ ВОПРОСЫ, А ЧИТАЮТСЯ КАК ОДИН.
    Роль, послушавшая подсказку, унесла бы запрещённое — и проверки на это нет ни одной.
    """
    return freshness_detail(body, today)[0]


def advise(body: str, today=None) -> tuple[str, str, bool]:
    """Что приметы говорят об этом блоке.

    Возвращает (знак, пояснение, держится_без_даты).
    Третье — ПРАВДА только для блока, который держат ИМЕННО за то, что возраст
    мерить нечем. По нему считается итог «блоков без даты: N» (карточка #556):
    такой приговор не изменится сам НИКОГДА, и это надо видеть числом.
    """
    today = today or datetime.datetime.now(datetime.UTC).date()
    lowered = lowered_for_marks(body)
    hot_hits = [marker for marker in HOT_MARKERS if marker.lower() in lowered]
    archive_hits = [marker for marker in ARCHIVE_MARKERS if marker.lower() in lowered]
    age_days, future_date = freshness_detail(body, today)
    # 786: даты в теле есть, но все после сегодняшней — возраст неизвестен ИНАЧЕ, чем «дат нет»:
    # это горизонт, и приговор сменится САМ, когда дата пройдёт (потому «держится без даты» — нет)
    future_only = age_days is None and future_date is not None
    # ⛔ ВОЗРАСТ СИЛЬНЕЕ СЛОВА — НО ТОЛЬКО ТАМ, ГДЕ ПРАВИЛО ЕГО НАЗНАЧИЛО.
    # 🩸 Первая редакция этой починки держала ВСЁ моложе семи суток и была ШИРЕ правила:
    # она запретила бы перенос закрытых работ, у которых возрастного условия нет вовсе —
    # то есть мой же законный перенос двумя часами ранее. ⚡ Тот самый класс, о котором
    # я пишу в записках: признак, взятый в одиночку, гасит и то, что ищет. Поймано
    # прогоном на живой памяти через минуту после написания.
    is_young = age_days is not None and age_days < AGE_THRESHOLD_DAYS
    archive_by_age = [marker for marker in archive_hits if marker in ARCHIVE_MARKERS_BY_AGE]
    if archive_by_age and is_young:
        return "🔒", (f"слова зовут в архив ({', '.join(archive_by_age[:2])}), НО свежей дате "
                      f"{age_days} сут — правило держит разборы и пометки о снятии до {AGE_THRESHOLD_DAYS}"), False
    # ⚡ ТРЕТЬЕ СОСТОЯНИЕ ЗАМКА, найдено @CHROME 2026-09-04 и признано с ходу.
    # 🩸 Строка выше меряет так: «молодой = дата есть И она свежая». Когда дат в блоке
    # НЕТ ВОВСЕ, «молодой» получается ЛОЖЬЮ — и замок пропускает блок дальше, к 📦.
    # То есть замок молчит ровно там, где мерить НЕЧЕМ, а его молчание неотличимо от
    # «проверил и разрешаю». Блок, написанный СЕГОДНЯ, но без даты внутри, звался
    # в архив уверенным знаком; оговорка «дат в блоке НЕТ» стояла в пояснении, куда
    # смотрят после знака, а не вместо него.
    # ⚖️ Почему НЕ 🔒: держать блок только за отсутствие даты — тот же перегиб, что уже
    # был здесь однажды (см. разбор выше про закрытые работы). Неизвестность — это
    # СПОР, а не запрет: знак ⚖️ и причина названа словом «нечем».
    if archive_by_age and future_only:
        # 786: блок ни за свежий, ни за старый не выдаётся — знак спора, причина названа словом
        return "⚖️", (f"слова зовут в архив ({', '.join(archive_by_age[:2])}), но ВОЗРАСТ НЕИЗВЕСТЕН — "
                      f"в блоке только даты в будущем (самая поздняя {future_date}): это срок, а не "
                      f"возраст. Блок не свежий и не старый; приговор сменится сам, когда даты пройдут "
                      f"— до тех пор смотри глазами"), False
    if archive_by_age and age_days is None:
        # 🔴 ПОСЛЕДСТВИЕ НАЗЫВАЕТСЯ ВСЛУХ (карточка #556, находка @OPSSRE 05.09 06:37 UTC).
        # Прежде тут стояла только ПРИЧИНА — «возраст мерить нечем, смотри сам», — и она
        # читалась как оговорка осторожного механизма. А означает она другое: без даты
        # блок НЕ СТАНЕТ старше порога ни через неделю, ни через год, и этот приговор
        # не изменится САМ НИКОГДА. Ждать его смены бессмысленно, а именно так его и читают.
        # ⚡ КЛАСС: честное «я не знаю» и ВЕЧНЫЙ отказ выглядят одинаково. Первое ждут,
        # второе чинят — а строка одна и та же.
        return "⚖️", (f"слова зовут в архив ({', '.join(archive_by_age[:2])}), но ВОЗРАСТ "
                      f"МЕРИТЬ НЕЧЕМ — дат в блоке нет. "
                      f"🔴 ЭТОТ ПРИГОВОР НЕ ИЗМЕНИТСЯ САМ НИКОГДА: без даты блок не станет "
                      f"старше {AGE_THRESHOLD_DAYS} сут ни через неделю, ни через год. "
                      f"Хочешь, чтобы механизм звал его в архив, — ПРОСТАВЬ ДАТУ в заголовке"), True
    if hot_hits and not archive_hits:
        return "🔥", f"горячее: {', '.join(hot_hits[:3])}", False
    if archive_hits and not hot_hits:
        # сюда доходят приметы ВНЕ возрастной группы (закрытые работы и подобное):
        # у них возрастного условия нет по правилу, и отсутствие дат им не помеха.
        age_text = (f"свежей дате {age_days} сут" if age_days is not None
                   else ("в блоке только даты в будущем — возраст неизвестен, но этим приметам он и не нужен"
                         if future_only else
                         "дат в блоке нет, но этим приметам возраст и не нужен"))
        return "📦", f"похоже на архивное: {', '.join(archive_hits[:3])} · {age_text}", False
    if hot_hits and archive_hits:
        tail = (f" · свежей дате {age_days} сут" if age_days is not None
                 else (" · в блоке только даты в будущем — возраст неизвестен" if future_only
                       else " · дат в блоке НЕТ — возраст неизвестен"))
        return "⚖️", (f"и то и другое ({', '.join(hot_hits[:2])} / {', '.join(archive_hits[:2])})"
                      f"{tail} — решай сам"), False
    # ⚖️ ГРАНИЦА, названная нарочно: «дат нет» ЗДЕСЬ не считается бедой. Этот блок
    # никто не держит — у него просто нет примет, и решает глаз, а не порог. Считать
    # его в число «не разгрузятся сами» значило бы завести признак, горящий почти
    # всегда, — ровно то, от чего эта правка и лечит.
    return "⚪", (("примет нет — смотри глазами" + (" · даты в блоке только будущие — возраст неизвестен"
                                                  if future_only else "")) if age_days is None
                 else f"примет нет · свежей дате {age_days} сут"), False


# ⚖️ ПСЕВДОНИМ (карточка #627, ловушка ②): приёмки bite-memory-archive.py и
# bite-memory-archive-nodate.py держат имя `совет` снаружи через importlib (`m.совет(...)`).
совет = advise


def read_section(conn, role, section):
    r = conn.named("memory-section", role=role, section=section).fetchone()
    if not r:
        sys.exit(f"⛔ У роли {role} нет раздела «{section}». "
                 "Разделы: identity · state · plan · history · launcher · rebirth · sources")
    return r[:2]          # текст и час записи


def section_version(conn, role, section):
    """→ (текст раздела | None, номер новейшей версии | None, верен ли номер тексту).

    Номер и текст берутся ОДНИМ запросом: он видит одно состояние базы. Номер неверен тексту, когда раздел
    правили мимо инструментов, — версии об этом не знают."""
    if "history" not in mezo_memory.parts(conn):
        row = conn.named("memory-section", role=role, section=section).fetchone()
        return (row[0] if row else None), None, False
    row = conn.named("memory-section-version", role=role, section=section).fetchone()
    if row is None:
        return None, None, False
    return row[0], row[1], row[1] is not None and row[4] == row[0]


def line_spans(body, chunks):
    """Строки каждого куска: [(первая, последняя), …]. Счёт — только по «\n», как в файле и в редакторе: «строки 120–480»
    отсюда и строки 120–480 файла из save-phoenix.py --read --out — одни и те же."""
    spans, start = [], 0
    for chunk in chunks:
        end = start + len(chunk["тело"])
        spans.append((body.count("\n", 0, start) + 1, body.count("\n", 0, max(start, end - 1)) + 1))
        start = end
    return spans


def show(conn, role, section):
    body, saved = read_section(conn, role, section)
    now, version, version_ok = section_version(conn, role, section)
    version_ok = version_ok and now == body          # раздел сохранили между двумя чтениями — номер уже не наш
    chunks, method = blocks(body)
    spans = line_spans(body, chunks)
    print("=" * 84)
    print(f"{role} · {section} — {len(body)} знаков, {len(chunks)} блоков "
          f"(сохранено {saved[:16]} UTC)")
    print(f"РЕЗАНО: {method}")
    print(f"цель горячей части: {HOT_TARGET_CHARS} знаков — цель, а не запрет: действующее право, запрет и "
          f"незакрытое обязательство остаются при любом числе")
    print(f"версия раздела: {version}" if version_ok else
          "⚠️ номера версии, верного этому тексту, нет: "
          + ("истории разделов в базе нет" if version is None else
             f"новейшая версия {version} другая — раздел правили мимо инструментов")
          + ". Уносить можно номерами блоков (--move), но не строками (--move-lines)")
    print("=" * 84)
    no_date_count, no_date_chars = 0, 0
    for i, chunk in enumerate(chunks, 1):
        mark, why, holds_without_date = advise(chunk["тело"])
        if holds_without_date:
            no_date_count += 1
            no_date_chars += chunk["знаков"]
        indent = "  " * max(0, chunk["уровень"] - 1)
        print(f"{i:3}. {mark} {chunk['знаков']:>6}б  {indent}{chunk['тема'][:60]}")
        print(f"          └ строки {spans[i - 1][0]}–{spans[i - 1][1]} · {why}")
    print("-" * 84)
    # 🔴 ИТОГ ЧИСЛОМ (карточка #556). Одна строка на блок теряется среди тридцати:
    # роль видит её, кивает и идёт дальше. Число собирает беду в одно место.
    # ⚖️ При нуле строка НЕ печатается вовсе — признак, который горит всегда,
    # перестаёт что-либо значить, а «блоков без даты: 0» именно так бы и горел.
    if no_date_count:
        print(f"🔴 БЛОКОВ БЕЗ ДАТЫ: {no_date_count} · суммарно {no_date_chars} знаков — "
              f"ОНИ НЕ РАЗГРУЗЯТСЯ САМИ НИКОГДА.")
        print(f"   Их приговор не изменится со временем: без даты в тексте блок не станет "
              f"старше {AGE_THRESHOLD_DAYS} сут. Проставь дату в заголовке — и механизм")
        print("   начнёт считать их возраст сам.")
        print("-" * 84)
    print("👉 Унести: --move <номера через пробел>. Номера — из ЭТОГО вывода;")
    print("   он пересчитывается после каждого переноса, поэтому уноси за один вызов.")
    if version_ok:
        scripts = mezo_paths.live_scripts(__file__).as_posix()
        print("👉 Блок слипся или нужна его часть — унеси строками. Прочти раздел файлом (строки те же):")
        print(f"   python {scripts}/save-phoenix.py --role {role} --section {section} --read --out <файл>")
        print(f"   и назови отрезки: --move-lines 120-480 900-1000 --expect-version {version}")
    print("⚖️ Приметы — подсказка, не приговор. Что горячее, а что нет, говорит правило:")
    # каталог инструментов вычисляется (корень контейнера ищет mezo_paths), а не пишется заглушкой
    print(f"   python {mezo_paths.live_scripts(__file__).as_posix()}/set-rule.py "
          "--key memory-hot-and-archive --show")


# ⚖️ ПСЕВДОНИМ (карточка #627, ловушка ②): bite-memory-archive-nodate.py держит имя
# `показать` снаружи через importlib (`m.показать(c, "X", "state")`).
показать = show


BAN_KEEP_CHARS = 600           # запрет длиннее — уже рассказ: остаётся только с меткой
SIMILAR = 0.60                 # та же мера похожести, что у отчёта о сохранении (save-phoenix.py)


def is_heading(line) -> bool:
    """«## …» или черта с текстом. Чистая черта подходит и под второй образец, но заголовком не бывает."""
    line = line.rstrip("\n")
    return bool(HEADING_RE.match(line) or RULE_LINE_TEXT_RE.match(line) and not RULE_LINE_RE.match(line))


def keep_bans(conn, role, section, layout):
    """Запреты уносимых кусков остаются в разделе: на месте куска, дословно, под своим заголовком.

    layout — раздел по порядку: [(тема уносимого куска | None, текст)]; None — остаётся. → (новый layout, оставленные
    строки, ушедшие с куском [(строка, почему)], темы кусков, оставшихся целиком).
    ⚖️ Остаются строки с меткой и запреты, узнанные по слову; обязательство по слову, запрет-рассказ и повтор уходят и
    печатаются. Замер за 30 суток, 130 переносов: оставляй всё узнанное — в 104 из них что-то вернулось бы в раздел,
    97 тысяч знаков; так — в 27, меньше 12 тысяч."""
    left = [line for topic, text in layout if topic is None for line in text.splitlines()]
    left += [line for _role, name, *_, text in conn.named("memory-sections", role=role, texts=True) if name != section
             for line in text.splitlines()]
    here = {mezo_memory.bare(line) for line in left}
    marked = [line.strip() for line in left if mezo_memory.mark_of(line)]

    def goes(line, mark):
        if mezo_memory.LABEL.match(line):
            return None
        if mark == "обязательство":
            return "обязательство остаётся только с меткой [обязательство]"
        if len(line.strip()) > BAN_KEEP_CHARS:
            return f"длиннее {BAN_KEEP_CHARS} знаков: такой запрет остаётся только с меткой [запрет]"
        similar = mezo_memory.similar_line(line.strip(), marked, SIMILAR)
        return similar and f"в памяти остаётся похожая: {similar[:100]}"

    after, kept, gone, whole = [], [], [], []
    for topic, text in layout:
        if topic is None:
            after.append((None, text))
            continue
        heading, stay, rest = None, [], []
        for line in text.splitlines(keepends=True):
            heads = is_heading(line)
            mark = mezo_memory.mark_of(line)
            if heads:
                heading = line
            if not mark or mezo_memory.bare(line) in here:
                if not heads:
                    rest.append(line)
                continue
            why = goes(line, mark)
            if why:
                gone.append((line.strip(), why))
                rest.append(line)
                continue
            stay += [line] if heading in (None, line) else [heading, line]
            heading = None
            here.add(mezo_memory.bare(line))
            marked.append(line.strip())
        if stay and not any(c.isalnum() for line in rest for c in line):
            whole.append(topic)                  # кроме запретов, в куске ничего: уносить нечего
            after.append((None, text))
            continue
        kept += stay
        after += [(None, "".join(stay)), (topic, text)]
    return after, kept, gone, whole


def say_kept(kept, gone, whole):
    if kept:
        print(f"  🔒 остаются в разделе, на месте куска: запреты и их заголовки, строк {len(kept)}")
        for line in kept:
            print(f"       {line.strip()}")
    for topic in whole:
        print(f"  🔒 остаётся целиком: «{topic[:64]}» — кроме запретов, в нём ничего нет")
    if kept or whole:
        print("     Запрет отслужил — убери строку при сохранении раздела; вовсе не запрет — начни её с [обычная].")
    if gone:
        print(f"  ⚠️ ушли с куском, хотя похожи на запрет или обязательство: {len(gone)}")
        for line, why in gone:
            print(f"       {line[:300]}{'…' if len(line) > 300 else ''}\n         └ {why}")


def move_to_archive(conn, db_path, role, section, numbers, actor):
    # Что прочитано, запоминается ДО самого текста: запись между двумя чтениями кончится отказом службы
    _, seen = mezo_memory.read_section(conn, role, section)
    body, _ = read_section(conn, role, section)
    chunks, method = blocks(body)
    bad = [n for n in numbers if not (1 <= n <= len(chunks))]
    if bad:
        sys.exit(f"⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО: блоков {len(chunks)}, а названы {bad}. "
                 "Отказ целиком, а не частично: перенос половины названного роль "
                 "прочла бы как перенос всего.")
    taken = sorted(set(numbers))
    print(f"РОЛЬ {role} · РАЗДЕЛ {section} · резано {method}")
    print(f"  блоков:  {len(chunks)} → {len(chunks) - len(taken)}")
    print("  уносим:")
    for i in taken:
        print(f"    📦 {chunks[i-1]['знаков']:>6}б  {chunks[i-1]['тема'][:64]}")
    write_move(conn, db_path, role, section, actor, seen, body,
               [(chunk["тема"] if i in taken else None, chunk["тело"]) for i, chunk in enumerate(chunks, 1)])


def line_ranges(words):
    """Отрезки строк из доводов --move-lines по порядку: «120-480» либо одна строка «120»."""
    ranges = []
    for word in words:
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", word)
        if not m:
            sys.exit(f"⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО: «{word}» — не отрезок строк. Пиши так: --move-lines 120-480 900-1000")
        first, last = int(m.group(1)), int(m.group(2) or m.group(1))
        if not 1 <= first <= last:
            sys.exit(f"⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО: отрезок {word} — счёт строк с единицы, первая не больше последней.")
        ranges.append((first, last))
    ranges.sort()
    for (_, end), (start, stop) in zip(ranges, ranges[1:]):
        if start <= end:
            sys.exit(f"⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО: строка {start} названа дважды — отрезки пересекаются.")
    return ranges


def open_fence(lines, first, last):
    """Чем плоха граница отрезка — либо None. Строка-ограда «```» без пары портит и кусок, и остаток: у одного код
    без начала, у другого всё после него читается кодом."""
    fences = [n for n, line in enumerate(lines, 1) if FENCE_RE.match(line)]
    inside = [n for n in fences if first <= n <= last]
    if len(inside) % 2 == 0:
        return None
    above = [n for n in fences if n < first]
    if len(above) % 2:                   # отрезок начат внутри кода: его первая ограда закрывает открытую выше
        return (f"ограда «```» на строке {inside[0]} закрывает открытую выше, на строке {above[-1]}: начни отрезок "
                f"со строки {above[-1]} либо после строки {inside[0]}")
    below = next((n for n in fences if n > last), None)
    return (f"ограда «```» открыта на строке {inside[-1]} и в отрезке не закрыта: закончи отрезок раньше неё"
            + (f" либо продли до строки {below}, где её пара" if below else "; пары ей до конца раздела нет"))


def topic_of(lines) -> str:
    """Тема куска — первая содержательная строка: не пустая, не ограда, не черта; у заголовка — его текст."""
    for line in lines:
        text = line.strip()
        if not text or FENCE_RE.match(text) or RULE_LINE_RE.match(text):
            continue
        m = HEADING_RE.match(text) or RULE_LINE_TEXT_RE.match(text)
        return (m.group(m.lastindex) if m else text)[:TOPIC_CHARS]
    return "⟨без первой строки⟩"


def move_lines(conn, db_path, role, section, words, expected, actor):
    """Унести названные строки. Номер версии обязателен: номера строк верны только тому тексту, который роль читала,
    а у раздела, сохранённого с тех пор, под теми же номерами лежат другие строки."""
    nothing = "⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО"
    ranges = line_ranges(words)
    tool = pathlib.Path(__file__).resolve().as_posix()
    look = f"👉 Возьми строки и номер заново: python {tool} --role {role} --section {section} --preview"
    if expected is None:
        sys.exit(f"{nothing}: не названа версия раздела, по которой считаны строки (--expect-version <номер>).\n   {look}")
    body, version, version_ok = section_version(conn, role, section)
    if body is None:
        read_section(conn, role, section)            # скажет, что раздела нет, и назовёт разделы
    if version is None:
        sys.exit(f"{nothing}: у раздела нет ни одной версии — сверить строки не с чем. Уноси номерами блоков: --move.")
    if version != expected:
        sys.exit(f"{nothing}: раздел читали в версии {expected}, а сейчас в нём версия {version} — под этими номерами "
                 f"другие строки.\n   {look}")
    if not version_ok:
        sys.exit(f"{nothing}: текст раздела не совпадает с его новейшей версией {version} — его правили мимо "
                 f"инструментов. Уноси номерами блоков: --move.")
    lines = re.findall(r"[^\n]*\n|[^\n]+", body)
    if ranges[-1][1] > len(lines):
        sys.exit(f"{nothing}: в разделе строк {len(lines)}, а назван отрезок до {ranges[-1][1]}.\n   {look}")
    for first, last in ranges:
        trouble = open_fence(lines, first, last)
        if trouble:
            sys.exit(f"{nothing}: в отрезке {first}-{last} {trouble}.")
    layout, passed = [], 0
    for first, last in ranges:
        layout += [(None, "".join(lines[passed:first - 1])),
                   (topic_of(lines[first - 1:last]), "".join(lines[first - 1:last]))]
        passed = last
    layout.append((None, "".join(lines[passed:])))
    if not any(text.strip() for topic, text in layout if topic is None):
        sys.exit(f"{nothing}: в разделе не осталось бы ни слова. Оставь в нём то, что роль обязана знать при пробуждении.")
    print(f"РОЛЬ {role} · РАЗДЕЛ {section} · строки названы рукой, версия {version}")
    print("  уносим:")
    for (first, last), (topic, text) in zip(ranges, layout[1::2]):
        print(f"    📦 {len(text):>6}б  строки {first}–{last}  {topic[:64]}")
    seen = {"body_sha256": mezo_memory.text_sha(body), "version_id": version}
    write_move(conn, db_path, role, section, actor, seen, body, layout)
    print("👉 Строки сдвинулись, версия новая: перед следующим переносом возьми --preview заново.")


def write_move(conn, db_path, role, section, actor, seen, body, layout):
    """Запись переноса — одна на оба способа (--move и --move-lines). layout — раздел по порядку (см. keep_bans)."""
    layout, kept, gone, whole = keep_bans(conn, role, section, layout)
    say_kept(kept, gone, whole)
    pieces = [(topic, text) for topic, text in layout if topic is not None]
    if not pieces:
        sys.exit("⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО: кроме запретов, в названном ничего нет, а запреты остаются в разделе.")
    new_body = "".join(text for topic, text in layout if topic is None)
    moved_chars, kept_chars = sum(len(text) for _, text in pieces), sum(map(len, kept))
    print(f"  горячее: {len(body)} → {len(new_body)} знаков (унесено {moved_chars}"
          + (f", из них осталось и в разделе {kept_chars}" if kept else "") + ")")
    # ⚖️ ВСТРЕЧНАЯ ПРОВЕРКА ЗДЕСЬ, А НЕ В ПРИЁМКЕ: сумма обязана сойтись ДО записи.
    # Приёмка проверяет то, что уже случилось; здесь мы отказываемся случаться.
    if len(new_body) + moved_chars - kept_chars != len(body):
        sys.exit(f"⛔ НЕ ЗАПИСАНО: {len(new_body)} + {moved_chars} − {kept_chars} ≠ {len(body)}. "
                 "Знаки не сошлись — значит разбор раздела потерял текст. "
                 "Это отказ по построению: память не место для «почти сошлось».")
    print("  ✅ сумма сошлась: горячее + унесённое" + (" − оставленное в обоих" if kept else "") + " = прежнее тело, знак в знак")
    # Дальше пишет служба, одной транзакцией и ОДНИМ часом: куски в phoenix_archive, укороченный текст
    # раздела, версия в историю и записи раздела. Час один нарочно (возврат COORD, карточка #605):
    # read-phoenix.py (archive_move_look) узнаёт перенос по равенству часов архива, раздела и истории.
    tool = pathlib.Path(__file__).with_name("memory-records.py")
    part, why = mezo_memory.records_part(tool, new_body)
    conn.close()
    base = pathlib.Path(db_path).as_posix()
    answer = mezo_memory.write(__file__, {
        "cmd": "archive-move", "db": str(db_path), "dry_run": False, "role": role, "actor": actor,
        "section": section, "seen": seen, "body": new_body,
        "reason": f"archive-move: унесено {len(pieces)} кусков, {moved_chars} знаков", "records": part,
        "moved": [{"topic": topic, "body": text} for topic, text in pieces],
        **({"kept": kept} if kept else {}), "chat": os.environ.get(CHAT_ENV),
    }, f"python {pathlib.Path(__file__).resolve().as_posix()} --db {base} --role {role} --list")
    if answer["version"] is None:
        print("⚠️ ИСТОРИИ РАЗДЕЛОВ В ЭТОЙ БАЗЕ НЕТ — перенос НЕобратим штатным путём. "
              "Это сказано вслух, а не пропущено молча.")
    print(f"✅ ПЕРЕНЕСЕНО. В архиве этого раздела: {answer['archive_pieces']} кусков, "
          f"{answer['archive_chars']} знаков")
    if answer["version"] is not None:
        print("⚠️ Прежнее тело раздела ЦЕЛИКОМ осталось в истории разделов — "
              "перенос обратим: save-phoenix --history / --restore <номер>")
    # 🎯 КАРТОЧКА #627, ПУНКТ 1: строка о записях — ПОСЛЕ «✅ ПЕРЕНЕСЕНО»: это выборка того же текста,
    # и её сбой состоявшегося переноса не отменяет.
    for line in mezo_memory.records_lines(answer["records"], why,
                                          f"python {tool.as_posix()} --db {base} --role {role} "
                                          f"--section {section} --rebuild", dry=False):
        print(line)


def matching(pieces, word):
    """Куски, у которых word стоит в теме или в тексте (зовёт и find-phoenix.py)."""
    lowered = word.lower()
    return [r for r in pieces if lowered in r[2].lower() or lowered in r[5].lower()]


def find_in_archive(conn, role, word):
    # 🩸 ОТБОР ИДЁТ В PYTHON, А НЕ ЧЕРЕЗ LIKE — и это не вкус, а оплаченная находка.
    # LIKE в SQLite регистронезависим ТОЛЬКО ДЛЯ ЛАТИНИЦЫ: кириллица сравнивается
    # строго. Поиск «выдуманный час» не нашёл куска, где стои́т «ВЫДУМАН», и ответил
    # «совпадений нет» — уверенно и неверно.
    # ⚡ КЛАСС: МОЛЧАЩИЙ ОТКАЗ ЧИТАЕТСЯ КАК ОТВЕТ. Пустой ответ поиска неотличим от
    # «такого в архиве нет», и роль пойдёт восстанавливать то, что у неё уже есть.
    # ⚖️ Цена честного пути — чтение всего архива роли в память. Архив измеряется
    # тысячами знаков, а не мегабайтами; когда перестанет — это предмет карточки #525
    # (поиск), и там ему место, а не здесь в виде тихой неправоты.
    pieces = conn.named("memory-archive", role=role, texts=True).fetchall()
    rows = matching(pieces, word)
    print("=" * 84)
    print(f"АРХИВ {role} — поиск «{word}»: найдено кусков {len(rows)}")
    print("=" * 84)
    if not rows:
        # ⚖️ Пустой ответ обязан отличать «не нашлось» от «искать негде»: одно «ничего»
        # на две разные беды заставляет спрашивающего гадать, и гадает он неверно.
        total = len(pieces)
        print(f"⚪ совпадений нет. В архиве роли {total} кусков — "
              + ("значит слово не встречается." if total else
                 "архив ПУСТ, то есть искать было негде: это не «нет такого», "
                 "а «ещё ничего не унесено»."))
        return
    for id_, section, topic, chars, when, body in rows:
        print(f"\n📦 #{id_} · {section} · {chars}б · унесено {when} UTC")
        print(f"   ТЕМА: {topic}")
        print("   " + "─" * 78)
        for line in body.splitlines():
            print(f"   {line}")
    print("\n" + "-" * 84)
    print("⚖️ Показаны ТЕЛА целиком, а не выдержки: обрезанный архив равен удалению.")


# ⚖️ ПСЕВДОНИМ (карточка #627, ловушка ②): find-phoenix.py держит имя `найти` снаружи
# через importlib (`_memory_archive.найти(conn, role, args.query)`, .mezosync/scripts —
# правка этого файла не входит в это задание).
найти = find_in_archive


def still_standing(conn, role, section, piece):
    """Строки куска, оставленные переносом в разделе: запреты и заголовок прямо над ними. → {строка: её номер в разделе}"""
    row = conn.named("memory-section", role=role, section=section).fetchone()
    lines, inside, found, below = row[0].splitlines() if row else [], set(piece.splitlines()), {}, False
    for n in range(len(lines), 0, -1):
        line = lines[n - 1]
        below = line in inside and bool(mezo_memory.mark_of(line) or (below and is_heading(line)))
        if below:
            found[line] = n
    return found


def show_piece(conn, role, number, out):
    """Текст куска дословно, без отступов и рамок: --find печатает его с отступом, и вернуть такой текст в память нельзя."""
    row = next((r for r in conn.named("memory-archive", role=role, texts=True) if r[0] == number), None)
    if row is None:
        sys.exit(f"⛔ В архиве роли {role} куска #{number} нет: номера нет вовсе либо кусок другой роли. Номера своих — "
                 f"python {pathlib.Path(__file__).resolve().as_posix()} --role {role} --list")
    _, section, topic, chars, when, body = row
    about = f"📦 #{number} · {section} · {chars} знаков · унесено {when} UTC · {topic}"
    if out is None:
        # Байтами: печать текста на Windows меняет концы строк, и кусок перестал бы быть дословным
        print(about, file=sys.stderr, flush=True)
        sys.stdout.buffer.write(body.encode("utf-8"))
        sys.stdout.flush()
        return
    stays = still_standing(conn, role, section, body)
    pathlib.Path(out).write_text("".join(whole for whole, line in zip(body.splitlines(keepends=True), body.splitlines())
                                         if line not in stays), encoding="utf-8", newline="")
    print(about)
    print(f"   записано в {out}{'' if stays else ' дословно'}. Вернуть в память: возьми раздел файлом (номер версии — там же), "
          f"вставь кусок и сохрани:")
    if stays:
        print("   в файл НЕ вошли строки, которые при переносе остались в разделе, — иначе встали бы дважды; вставь кусок сразу "
              "под ними. Строки раздела:")
        for line, n in sorted(stays.items(), key=lambda pair: pair[1]):
            print(f"      {n}: {line.strip()[:100]}")
    print(f"   python {mezo_paths.live_scripts(__file__).as_posix()}/save-phoenix.py --role {role} --section {section} "
          f"--read --out <файл>")


def list_archive(conn, role):
    rows = sorted(conn.named("memory-archive", role=role, texts=False), key=lambda r: r[1])   # по разделам, внутри — по номеру
    hot_chars = sum(r[4] for r in conn.named("memory-sections", role=role, texts=False))
    archive_chars = sum(r[3] for r in rows)
    print("=" * 84)
    print(f"ПАМЯТЬ {role}: горячее {hot_chars} знаков · архив {archive_chars} знаков "
          f"({len(rows)} кусков)")
    print(f"  читается при пробуждении: {hot_chars}. Архив НЕ читается — он спрашивается.")
    print("=" * 84)
    if not rows:
        print("⚪ архив пуст — ничего не уносилось")
        return
    section = None
    for id_, s, topic, chars, when, _body in rows:
        if s != section:
            section = s
            print(f"\n── {s} ──")
        print(f"  #{id_:<4} {chars:>6}б  {when} UTC  {topic[:56]}")
    print("\n👉 Достать кусок: --find «слово из темы или тела»; дословно, одним куском: --show <номер> [--out <файл>]")


def show_without_address(conn, role):
    rows = conn.named("memory-archive-lost", role=role, texts=True).fetchall()
    print("=" * 84)
    print(f"АРХИВ {role} — без адреса: кусков {len(rows)}, строк {sum(r[6] for r in rows)}")
    print("  исчезли из раздела при его сохранении; куда ушло дело, ещё не названо")
    print("=" * 84)
    for id_, section, _topic, when, origin, chars, lines, body in rows:
        print(f"\n📦 #{id_} · {section} · исчезло {when} UTC (стояло в тексте от {origin} UTC) · строк {lines}, {chars} знаков")
        for line in body.splitlines():
            print(f"   {line}")
    if rows:
        print("\n" + "-" * 84)
        print(f"👉 Назвать адрес: python {pathlib.Path(__file__).resolve().as_posix()} --role {role} --actor {role} "
              f"--address {rows[0][0]} --to \"карточка #…\"")
        print("   Адрес — куда ушло дело: «карточка #…», «право #…», «сделано <дата>», «не нужно: <почему>». "
              "Номеров можно несколько.")


def name_address(db_path, role, numbers, address, actor):
    numbers = list(dict.fromkeys(numbers))
    mezo_memory.write(__file__, {"cmd": "archive-address", "db": str(db_path), "dry_run": False, "role": role, "actor": actor,
                                 "ids": numbers, "address": address},
                      f"python {pathlib.Path(__file__).resolve().as_posix()} --db {pathlib.Path(db_path).as_posix()} "
                      f"--role {role} --without-address")
    print(f"✅ АДРЕС НАЗВАН: «{address}» — куски #{', #'.join(map(str, numbers))}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--role", required=True, help="чья память (ВЕРХНИМ регистром)")
    ap.add_argument("--section", help="раздел: state · plan · identity · history · "
                                      "launcher · rebirth · sources")
    ap.add_argument("--preview", action="store_true", help="показать блоки раздела")
    ap.add_argument("--move", nargs="+", type=int, metavar="N",
                    help="унести блоки с этими номерами (из --preview) в архив")
    ap.add_argument("--move-lines", nargs="+", metavar="A-B",
                    help="унести в архив названные строки раздела (номера — из --preview): когда блок слипся и целиком "
                         "его уносить нельзя. Нужен --expect-version")
    ap.add_argument("--expect-version", type=int, metavar="N",
                    help="версия раздела, по которой считаны строки (печатает --preview); другая — отказ")
    ap.add_argument("--show", type=int, metavar="N", help="текст куска архива дословно (номер — из --list)")
    ap.add_argument("--out", metavar="ФАЙЛ", help="куда записать текст куска из --show")
    ap.add_argument("--find", metavar="СЛОВО", help="искать в архиве по теме и телу")
    ap.add_argument("--list", action="store_true", help="что лежит в архиве роли")
    ap.add_argument("--without-address", action="store_true",
                    help="строки, исчезнувшие из разделов при сохранении, у которых не названо, куда ушло дело")
    ap.add_argument("--address", nargs="+", type=int, metavar="N",
                    help="назвать адрес кускам с этими номерами (из --without-address); вместе с --to")
    ap.add_argument("--to", metavar="КУДА", help="адрес: «карточка #…», «право #…», «сделано <дата>», «не нужно: <почему>»")
    ap.add_argument("--actor", help="чья РУКА переносит (по умолчанию — сама роль)")
    a = ap.parse_args()
    address = " ".join((a.to or "").split())
    if bool(a.address) != bool(address):
        sys.exit("⛔ НЕ СДЕЛАНО НИЧЕГО: --address <номера> и --to \"<куда ушло дело>\" зовут вместе.")

    db = pathlib.Path(a.db) if a.db else mezo_paths.live_db()
    conn = mezo_memory.open_to_read(db)
    if "archive" not in mezo_memory.parts(conn):
        # путь шага — ОТ РАСПОЛОЖЕНИЯ ЭТОГО СКРИПТА (как у memory-records.py), а не от
        # --db (карточка #632, находка COORD 2026-09-14): «от --db» верно, только пока
        # db лежит рядом со scripts/ по формуле .mezosync/mezosync.db — а --db на КОПИЮ
        # базы (приёмка, песочница) этой формуле не подчиняется и печатал tmp/scripts/…,
        # несуществующий путь на вид правильным текстом. mezo_paths.live_scripts(__file__)
        # ищет корень контейнера ПО ПРИЗНАКУ (.mezosync/mezosync.db), не по соседству с db.
        migration = mezo_paths.live_scripts(__file__) / "migrations" / "20260904-phoenix-archive.py"
        sys.exit("⛔ В этой базе нет архива памяти. Накати шаг:\n"
                 f"   python {migration.as_posix()}")

    role = a.role.upper()      # токен роли регистрозависим — приводим сразу
    # 🪤 РУКА БЕРЁТСЯ ИЗ СРЕДЫ, А НЕ ИЗ АРГУМЕНТА — и вот почему это не придирка.
    # Первая редакция ставила руку по умолчанию равной ВЛАДЕЛЬЦУ памяти: «--actor
    # или сама роль». Тогда запрет на чужую руку обходился тем, что флаг просто
    # НЕ НАЗЫВАЛИ — то есть защита срабатывала лишь у того, кто и так назвался честно.
    # ⚡ Класс: ЗАПРЕТ, КОТОРЫЙ ОБХОДИТСЯ НЕУКАЗАНИЕМ ФЛАГА, защищает только
    # добросовестного. Поймано своей же проверкой через минуту после написания.
    # ⚖️ ГРАНИЦА НАЗЫВАЕТСЯ ЧЕСТНО: MEZO_ROLE тоже можно подменить. Но подмена среды —
    # сознательный обход, а забытый флаг — случайность; механизм отделяет одно от другого
    # и большего обещать не вправе.
    env_actor = (os.environ.get("MEZO_ROLE") or "").strip().upper()
    actor = (env_actor or (a.actor or "").upper())
    # 📌 Имя руки нужно ПЕРЕНОСУ (--move, --move-lines), а не чтению: --list / --find / --preview / --show ничего не
    # пишут. Первая редакция отказывала и чтению — словами про перенос («без имени руки
    # ПЕРЕНОС памяти не делается»): читающему сообщали про запись, и он искал, что же он
    # переносит. Нашёл @RCC (записка #4737 §④), правлено 2026-09-05 (карточка #541).
    if a.move and a.move_lines:
        sys.exit("⛔ НЕ ПЕРЕНЕСЕНО НИЧЕГО: назови что-то одно — блоки (--move) или строки (--move-lines).")
    if (a.move or a.move_lines) and not actor:
        sys.exit("⛔ НЕ ЗНАЮ, ЧЬЯ РУКА. Назовись: MEZO_ROLE=<ТВОЯ РОЛЬ> перед вызовом "
                 "(или --actor). Без имени руки перенос памяти не делается: "
                 "у переноса обязан быть автор.")
    if a.address and not actor:
        sys.exit("⛔ АДРЕС НЕ НАЗВАН: не знаю, чья рука. Добавь --actor <ТВОЯ РОЛЬ> (или MEZO_ROLE).")

    if a.list:
        list_archive(conn, role)
        return 0
    if a.show is not None:
        show_piece(conn, role, a.show, a.out)
        return 0
    if a.find:
        find_in_archive(conn, role, a.find)
        return 0
    if a.without_address:
        show_without_address(conn, role)
        return 0
    if a.address:
        name_address(db, role, a.address, address, actor)      # чужую руку и чужие номера отвергает служба
        return 0
    if not a.section:
        sys.exit("⛔ нужен --section (или --list / --find / --show)")
    if a.move or a.move_lines:
        if actor != role:
            # ⚖️ Отказ, а не предупреждение. Слово владельца 2026-09-04 13:41 UTC:
            # «только свою, остальные сами». У чужой руки нет способа узнать, что
            # в памяти важно её владельцу, — а перенос выглядит аккуратной уборкой.
            sys.exit(f"⛔ НЕ ПЕРЕНЕСЕНО: {actor} уносит из памяти роли {role}. Роль разгружает "
                     "СВОЮ память сама (слово владельца 2026-09-04 13:41 UTC).\n"
                     "   Показать чужую память можно: --preview. Унести — нет.")
        if a.move_lines:
            move_lines(conn, db, role, a.section, a.move_lines, a.expect_version, actor)
        else:
            move_to_archive(conn, db, role, a.section, a.move, actor)
        return 0
    show(conn, role, a.section)
    return 0


if __name__ == "__main__":
    sys.exit(main())
