#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмка карточки #702: проверка блока «КОНЕЦ СМЕНЫ» в state и строки «сверен с state» в plan.

ЧТО СУДИМ — критерий карточки #702 по пунктам:
  ①  блок найден, каждая недостающая часть названа по имени; разные формы строк узнаются
  ①б в части «последним» нет номера записки или карточки — находка; номер есть — нет
  ①в заголовок CHROME дословно («## 🔇 КОНЕЦ СМЕНЫ …», части в блоке кода) и части подзаголовками
     «### …» под «## КОНЕЦ СМЕНЫ» — блок узнан, ложных «нет части» нет (возврат CORE, записка #5738)
  ②  plan «сверен с state» старше блока — находка с ОБОИМИ часами; свежий — нет; строки нет — находка
  ②б (общий прогон) plan со свежей строкой «сверен с state», но сохранён раньше минуты блока — находка
  ③  встречный: блока нет (и «конец смены» в обычной речи) — не находка, ни строки
  ③б заголовок похож, но не разобран (без UTC · местный час · дата 11.10.2026 · «**…**» без «#» ·
     рамка ═══ · заголовок CORE 26.08 · «## Конец смены» строчными) — «блок НЕ УЗНАН» и форма; старый
     неразобранный ВЫШЕ узнанного — тишина
  ③в раздел того же уровня, названный словом части («## Ошибки и уроки месяца», «## Ожидания владельца»),
     в блок не входит — пропущенная часть названа (карточка #706, замечание CORE ③)
  ③г проза в начале строки («Конец смены 11.10 — …», «* КОНЕЦ СМЕНЫ — по записке #5688») — без «НЕ УЗНАН»
  ③д два блока: новый первым, прошлой смены ниже — судится новейший (его недостающая часть названа),
     лишний блок — находка с обоими часами (замечание COORD к карточке #703, 14:50 UTC)
  ④  нарочные поломки (--break): каждая проваливает ровно свои случаи
  ⑤  save-phoenix.py: строки под «OK», не отказ; «👉 следующим — plan»; «✅» на полном блоке;
     без блока — тишина; сбой самой проверки — «НЕ выполнена», тело записано
  ⑥  общий прогон: записка роли после блока — находка; «смена закрыта» и записка той же минуты — нет;
     --soft — код 0 и строки «⚠️»
  ⑥б роль проснулась: записка ПОСЛЕ «смена закрыта» — не находка, а «ℹ️ … прошлой смены»; сохранение
     state не ставит «✅» блоку прошлой смены
  ⑥в то же, когда «смена закрыта» ушла в ту же минуту, что блок (карточка #706, замечание CORE ①)
  ⑥г то же, когда записка «смена закрыта» унесена в архив ленты (карточка #706, замечание CORE ②)
  ⑦а–⑦д — карточка #710, пять замечаний к карточке #706:
  ⑦а строка без «#» строчными с ПОЛНЫМ часом UTC («Конец смены 2026-10-11 11:38 UTC», «**Конец смены …**») —
     «блок НЕ УЗНАН» и форма; строка списка и час посреди фразы — тишина; «## Конец смены …» — узнанный блок
  ⑦б блок уровня «#», в который вошёл раздел глубже («## Ожидания владельца»), — находка «уровня «#»»;
     блок «#» без разделов глубже, блок «##» и части «### …» под ним — без неё
  ⑦в слова частей заголовками ТОГО ЖЕ уровня сразу за блоком — «нет части» и подсказка «опусти на уровень
     ниже» с именами частей; заголовок, не названный словом части, — без подсказки, и ряд частей он кончает:
     «## Жду» после «## Прочее» в подсказку не идёт
  ⑦г прошлый блок с местным часом под словом «UTC» (позже сохранения раздела) новейшим не выбирается:
     судится новый, его пропущенная часть названа, поздний час назван; без часа сохранения — как прежде;
     час, округлённый на минуту вверх, поздним не считается; час ровно на пределе (сохранение + запас) —
     тоже, а минутой позже — поздний
  ⑦д блок длиннее обычного (прежний текст раздела без заголовка) — находка «блок длиной»; блок ровно
     в предел и обычные блоки — без неё
  ⑧а–⑧б — план 16, этап 2: необязательная строка «события: были / не было»:
  ⑧а строка есть («- события: были …», «- события: не было», «- события: нет», «- события: да …»,
     «события ...... не было», «### События» и
     под ним «не было») — предупреждения нет; блок старше выпуска без строки — тоже нет
  ⑧б строки нет — предупреждение «⚠️ … нет строки «события: …»»; вердикт тот же: находок нет, «✅»
     при сохранении на месте; общий прогон — код 0, «✅ роль» и строка «⚠️», с --soft — то же

ЧЕМ СУДИМ. Функции — из guard-shift-end.py рядом с приёмкой (или --guard). Сохранения —
настоящим save-phoenix.py (испытуемая копия mezo_target) на СОГЛАСОВАННОЙ КОПИИ живой базы
(mezo_stand.snapshot_db); живую базу приёмка не открывает на запись. Роли набора BITE702A…D
живут только в копии; записки случая ⑥ вставляются тоже только в копию.

Запуск:
  python bite-shift-end.py                    все случаи
  python bite-shift-end.py --break part       часть «ошибалась» убрана из проверки → ①, ⑤а, ③в (③в держится на ней же)
  python bite-shift-end.py --break plan       сравнение часов plan выключено → ②, ⑤б
  python bite-shift-end.py --break closed     «смена закрыта» не узнаётся → ⑥, ⑥б, ⑥в, ⑥г
  python bite-shift-end.py --break heading    заголовок прежней формы (без значка) → ①в
  python bite-shift-end.py --break looks      похожие заголовки не ищутся → ③б
  python bite-shift-end.py --break samelevel  заголовок того же уровня блок не кончает → ③в, ⑦в (⑦в стоит на том же)
  python bite-shift-end.py --break prose      похожий заголовок — любая цифра и любой регистр → ③г
  python bite-shift-end.py --break minute     записки — со следующей минуты, как в первой редакции → ⑥в
  python bite-shift-end.py --break archive    читается только messages, без архива → ⑥г
  python bite-shift-end.py --break newest     судится последний в тексте блок, как в первой редакции → ③д
  python bite-shift-end.py --break twoblocks  лишний блок не называется → ③д
  python bite-shift-end.py --break lowerfull  строчный заголовок с полным часом не ищется → ⑦а
  python bite-shift-end.py --break toplevel   блок уровня «#» не называется → ⑦б
  python bite-shift-end.py --break levelhint  подсказки о частях того же уровня нет → ⑦в
  python bite-shift-end.py --break future     блок с часом позже сохранения выбирается новейшим → ⑦г
  python bite-shift-end.py --break atlimit    час блока ровно на пределе назван поздним → ⑦г
  python bite-shift-end.py --break rowend     чужой заголовок ряд частей не кончает → ⑦в
  python bite-shift-end.py --break longblock  длина блока не судится → ⑦д
  python bite-shift-end.py --break events     предупреждение о строке «события» не печатается → ⑧б
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand   # noqa: E402 — судим согласованную копию, не живую базу (карточка #629)
import mezo_target  # noqa: E402 — какую копию инструмента испытываем (карточка #148)

print(f"⚖️ испытуется: {mezo_target.label()}")

# поломка → (что заменить в guard-shift-end.py, чем, какие случаи обязаны провалиться)
BREAKS = {
    "part": ('    ("ошибалась", re.compile(LINE_START + r"ошиб\\w*", re.I | re.M)),\n', "",
             {"①", "⑤а", "③в"}),
    "plan": ("        elif mark < when:", "        elif False:", {"②", "⑤б"}),
    "closed": ("        elif CLOSED.search(", "        elif False and CLOSED.search(", {"⑥", "⑥б", "⑥в", "⑥г"}),
    "samelevel": ("        if len(h.group(1)) <= level:", "        if len(h.group(1)) < level:", {"③в", "⑦в"}),
    "prose": ('[^\\n]*?(?:\\d{1,2}[.:]\\d\\d|\\d{4}-\\d\\d)", re.M)', '[^\\n]*?\\d", re.M | re.I)', {"③г"}),
    "minute": ('    since = when[:16] + ":00"\n', "    since = next_minute\n", {"⑥в"}),
    "archive": ('src = "messages_all" if has_view else "messages"', 'src = "messages" if has_view else "messages"',
                {"⑥г"}),
    "heading": ('HEADING = re.compile(r"^(#{1,6})[^\\w\\n]*КОНЕЦ',
                'HEADING = re.compile(r"^(#{1,6})[ \\t]*(?:\\*\\*)?[ \\t]*КОНЕЦ', {"①в"}),
    "looks": ("for m in LOOKS_LIKE.finditer(state_body)", 'for m in LOOKS_LIKE.finditer("")', {"③б"}),
    "newest": ("    m = max(found, key=lambda x: (norm(x.group(2)), x.start()))\n", "    m = found[-1]\n", {"③д"}),
    "twoblocks": ("    if len(heads) > 1:\n", "    if False:\n", {"③д"}),
    # карточка #710
    "lowerfull": ("for m in LOOKS_LIKE_LOWER.finditer(state_body)", 'for m in LOOKS_LIKE_LOWER.finditer("")',
                  {"⑦а"}),
    "toplevel": ("    if level == 1 and inner:\n", "    if False:\n", {"⑦б"}),
    "levelhint": ("    if named_beside:\n", "    if False:\n", {"⑦в"}),
    "future": ("    timely = [x for x in found if not later_than(norm(x.group(2)), limit)]\n",
               "    timely = []\n", {"⑦г"}),
    "atlimit": ("    return bool(limit) and hour > limit\n", "    return bool(limit) and hour >= limit\n", {"⑦г"}),
    "rowend": ("        if name is None:\n            break\n", "        if name is None:\n            continue\n", {"⑦в"}),
    "longblock": ("    if lines > LONG_BLOCK_LINES:\n", "    if False:\n", {"⑦д"}),
    # план 16, этап 2
    "events": ("    if when < EVENTS_LINE_SINCE or EVENTS_LINE.search(block):\n", "    if True:\n", {"⑧б"}),
}

FULL = """# Состояние роли

## Работа смены
- что-то делала

## КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC
- последним: проверка блока конца смены, записка #5726
- не доделано: приёмка чужой рукой — CORE занята
- жду: вердикт CORE по карточке #705
- ошибалась: обрезала вывод инструмента

## Прочее
- строка после блока
"""
# Разные формы строк: жирный, «*», ждём, «не сделано», мужской род «ошибся», заголовок третьего уровня.
VARIANT = """### **КОНЕЦ СМЕНЫ 2026-10-11T10:00 UTC**
* **Последним** занимался карточкой #702
* **Не сделано:** приёмка — и почему
* Ждём: слова владельца
- Ошибся: в часе записки
"""
NO_WAIT_NO_ERR = """## КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC
- последним: записка #5726
- не доделано: приёмка
"""
NO_NUMBER = FULL.replace("записка #5726", "проверка без номера")
PROSE = """# Состояние
Владелец просил: по команде «конец смены» писать блок. Сегодня смену не закрывала.
## План
- КОНЕЦ СМЕНЫ — в разделе state, не здесь
"""
# Заголовок CHROME дословно (state:223 на 2026-10-11), части — в блоке кода с отточиями.
CHROME = """═══════════════════════════════════════════════════════════════════════════════
## 🔇 КОНЕЦ СМЕНЫ 2026-10-11 11:38 UTC — ПАУЗА И ПРОБУЖДЕНИЯ (первая проба порядка обновления, слово владельца «Б1», записка #5700)
```
последним .... 11.10: сверка после 17 суток паузы → «Б1»: сохраняюсь и закрываю смену (записка #5700)
пауза ........ работу начинает только живое слово владельца
не доделано .. ① уборка черновой папки — ждёт слова владельца
жду .......... @COORD — правку двух строк plan
ошибалась .... 11.10: обрезка вывода инструмента (head)
```
"""
CHROME_PLAN = "📌 сверен с state 2026-10-11 11:38 UTC; строки правлены COORD\nПлан на пробуждение.\n"
SUBHEADS = """## КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC
### Последним
записка #5726
### Не доделано
приёмка
### Жду
вердикт CORE
### Ошибалась
обрезала вывод
## Прочее
"""
SAME_LEVEL = {
    "ошибалась": "## КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC\n- последним: записка #5726\n- не доделано: приёмка\n"
                 "- жду: вердикт CORE\n\n## Ошибки и уроки месяца\n- ошибалась в часе записки\n",
    "жду": "## КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC\n- последним: записка #5726\n- не доделано: приёмка\n"
           "- ошибалась: в часе\n\n## Ожидания владельца\n- жду слова владельца\n",
}
PROSE_LINES = ("Конец смены 11.10 — так и не закрыла, ушла в пробуждение\n"
               "* КОНЕЦ СМЕНЫ — по записке #5688\n")
UNRECOGNIZED = {
    "без UTC": "## КОНЕЦ СМЕНЫ 2026-10-11 11:38\n- последним: записка #1\n",
    "местный час": "## КОНЕЦ СМЕНЫ 2026-10-11 13:38 местное\n- последним: записка #1\n",
    "дата 11.10.2026": "## КОНЕЦ СМЕНЫ 11.10.2026 11:38 UTC\n- последним: записка #1\n",
    "«**…**» без #": "**КОНЕЦ СМЕНЫ 2026-10-11 11:38 UTC**\n- последним: записка #1\n",
    "рамка ═══": "═══════\nКОНЕЦ СМЕНЫ 2026-10-11 11:38 UTC\n═══════\n- последним: записка #1\n",
    "заголовок CORE 26.08": "### 🛑 КОНЕЦ СМЕНЫ 26.08 18:5x UTC — ГДЕ Я ОСТАНОВИЛСЯ (дописано ПОСЛЕ записи ниже)\n",
    "«## Конец смены» строчными": "## Конец смены 11.10.2026 11:38\n- последним: записка #1\n",
}
OLD_BAD_ABOVE = "**КОНЕЦ СМЕНЫ 10.10.2026 09:00**\n- старый неразобранный\n\n" + FULL
# Новый блок первым (без «жду»), под ним — прежний state с полным блоком прошлой смены (10:00).
TWO_BLOCKS = ("## КОНЕЦ СМЕНЫ 2026-10-11 12:00 UTC\n- последним: записка #5743\n- не доделано: приёмка\n"
              "- ошибалась: в часе\n\n" + FULL)
PLAN_FRESH = "# План роли · сверен с state 2026-10-11 10:00 UTC\n- пункт\n"
PLAN_OLD = "# План роли · сверен с state 2026-10-11 09:15 UTC\n- пункт\n"
PLAN_NONE = "# План роли\n- пункт\n"
PLAN_DEEP = "# План\n- а\n- б\n- в\n- г\n- д\n- сверен с state 2026-10-11 10:00 UTC\n"

# ── карточка #710: пять замечаний к карточке #706 ───────────────────────────────────────────
LOWER_FULL = {
    "строчными без «#»": "Конец смены 2026-10-11 11:38 UTC\n- последним: записка #1\n",
    "«**…**» строчными": "**Конец смены 2026-10-11 11:38 UTC**\n- последним: записка #1\n",
}
LOWER_QUIET = {
    "строка списка": "- конец смены 2026-10-11 11:38 UTC — сохранилась, записка #5\n",
    "час посреди фразы": "Владелец сказал: конец смены 2026-10-11 11:38 UTC, дальше пауза\n",
}
LOWER_HEADING = ("## Конец смены 2026-10-11 10:00 UTC\n- последним: записка #5726\n- не доделано: приёмка\n"
                 "- жду: вердикт CORE\n- ошибалась: в часе\n")
# Пример CORE: блок «#» без «жду», а раздел глубже назван словом этой части.
TOP_LEVEL = ("# КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC\n- последним: записка #5726\n- не доделано: приёмка\n"
             "- ошибалась: в часе\n\n## Ожидания владельца\n- жду слова владельца\n")
TOP_LEVEL_PLAIN = ("# КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC\n- последним: записка #5726\n- не доделано: приёмка\n"
                   "- жду: вердикт CORE\n- ошибалась: в часе\n\n# Прочее\n- строка после блока\n")
# Три части заголовками уровня блока; четвёртая («ошибалась») — строкой внутри блока.
PARTS_BESIDE = ("### КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC\n- ошибалась: в часе\n### Последним\nзаписка #5726\n"
                "### Не доделано\nприёмка\n### Жду\nвердикт CORE\n## Прочее\n")
# Пример CORE дословно: все четыре части заголовками уровня блока.
ALL_PARTS_BESIDE = ("### КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC\n### последним\nзаписка #5726\n### не доделано\n"
                    "приёмка\n### жду\nвердикт CORE\n### ошибалась\nв часе\n")
NOT_A_PART_BESIDE = NO_WAIT_NO_ERR + "\n## Прочее\n- жду слова владельца\n- ошибалась в часе\n"
# Слово части — заголовком уровня блока, но не сразу за блоком: ряд частей кончился на «## Прочее».
PART_AFTER_OTHER = NO_WAIT_NO_ERR + "\n## Прочее\n- строка\n## Жду\nвердикт CORE\n"
# По примеру CORE: новый блок 09:30 UTC без одной части первым, ниже — прошлый с местным часом под «UTC».
# Пропущена «жду», а не «ошибалась» (как у CORE), чтобы случай не зависел от поломки part; между блоками —
# заголовок уровня «#», чтобы он не зависел от поломки samelevel.
LOCAL_HOUR = ("## КОНЕЦ СМЕНЫ 2026-10-11 09:30 UTC\n- последним: записка #5752\n- не доделано: приёмка\n"
              "- ошибалась: в часе\n\n# Состояние роли\n\n"
              "## КОНЕЦ СМЕНЫ 2026-10-11 11:00 UTC\n- последним: записка #5726\n- не доделано: приёмка\n"
              "- жду: вердикт CORE\n- ошибалась: в часе\n")
PLAN_0930 = "# План роли · сверен с state 2026-10-11 09:30 UTC\n- пункт\n"
# Замер по истории памяти: у OPSSRE блок «16:40» сохранён в 16:39:58 — минута округлена вверх.
ROUNDED_UP = ("## КОНЕЦ СМЕНЫ 2026-10-11 16:40 UTC\n- последним: записка #5726\n- не доделано: приёмка\n"
              "- жду: вердикт CORE\n- ошибалась: в часе\n")
SHORT_BLOCK = ("## КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC\n- последним: записка #5726\n- не доделано: приёмка\n"
               "- ошибалась: в часе\n")

# ── план 16, этап 2: необязательная строка «события: были / не было» ─────────────────────────
# Блок после выпуска строки (час не раньше 2026-12-12), все четыре части на месте.
EVENTS_BASE = ("## КОНЕЦ СМЕНЫ 2026-12-12 10:00 UTC\n- последним: записка #6100\n- не доделано: приёмка\n"
               "- жду: вердикт приёмщика\n- ошибалась: в часе\n")
EVENTS_PRESENT = {
    "«- события: были …»": EVENTS_BASE + "- события: были — записаны improve.py add\n",
    "«- события: не было»": EVENTS_BASE + "- события: не было\n",
    "«- события: нет»": EVENTS_BASE + "- события: нет\n",
    "«- события: да …»": EVENTS_BASE + "- события: да — записаны improve.py add\n",
    "«события ...... не было»": EVENTS_BASE + "события ...... не было\n",
    "«### События» и строкой ниже": EVENTS_BASE + "### События\nне было\n",
}
EVENTS_PLAN = "# План роли · сверен с state 2026-12-12 10:00 UTC\n- пункт\n"
EVENTS_NOW = "2026-12-12 10:01:00"


def swallowed(lines_total):
    """Блок без «жду» и прежний текст раздела БЕЗ заголовка за ним; непустых строк в блоке — lines_total."""
    tail = ["⏰ прежний текст раздела, заголовка перед ним нет"]
    tail += [f"строка прежнего текста {i}" for i in range(lines_total - 6)]
    tail.insert(len(tail) // 2, "Жду ответа владельца по карточке #1")
    return SHORT_BLOCK + "\n" + "\n".join(tail) + "\n"


def load_guard(path):
    spec = importlib.util.spec_from_file_location("guard_shift_end_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verdict(results, mark, what, problems, output=""):
    ok = not problems
    results.append((mark, ok))
    print(f"  {'✅' if ok else '🔴'} {mark} {what}")
    if not ok:
        print(f"       {' · '.join(problems)}")
        for l in [l for l in output.splitlines() if l.strip()][:6]:
            print(f"       │ {l[:110]}")


def cases_direct(g, results):
    """①, ①б, ②, ③ — прямо на функции block_findings()."""
    print("── ① части блока по имени")
    problems = []
    when, f, _ = g.block_findings(NO_WAIT_NO_ERR, PLAN_FRESH)
    named = {x for x in f if x.startswith("нет части")}
    if when != "2026-10-11 10:00:00":
        problems.append(f"час блока {when!r}, ждали 2026-10-11 10:00:00")
    for name in ("жду", "ошибалась"):
        if f"нет части «{name}»" not in named:
            problems.append(f"не названа недостающая часть «{name}»")
    for name in ("последним", "не доделано"):
        if f"нет части «{name}»" in named:
            problems.append(f"названа как недостающая часть «{name}», а она есть")
    when2, f2, _ = g.block_findings(VARIANT, PLAN_FRESH)
    if when2 is None or any(x.startswith("нет части") for x in f2):
        problems.append(f"разные формы строк не узнаны: {f2}")
    when3, f3, _ = g.block_findings(FULL, PLAN_FRESH)
    if f3:
        problems.append(f"полный блок дал находки: {f3}")
    verdict(results, "①", "недостающие «жду» и «ошибалась» названы; жирный, «*», «ждём», «ошибся» узнаны; "
            "полный блок — без находок", problems, "\n".join(f + f2 + f3))

    print("── ①б номер в части «последним»")
    _, f, _ = g.block_findings(NO_NUMBER, PLAN_FRESH)
    problems = [] if any("нет номера" in x for x in f) else ["нет находки о номере"]
    verdict(results, "①б", "«последним» без номера записки или карточки — находка", problems, "\n".join(f))

    print("── ①в заголовок CHROME дословно и части подзаголовками")
    problems = []
    w, f, p = g.block_findings(CHROME, CHROME_PLAN)
    if w != "2026-10-11 11:38:00":
        problems.append(f"блок CHROME не найден: час {w!r}")
    elif f or p:
        problems.append(f"блок CHROME дал находки: {f} · plan: {p!r}")
    for name, body in (("«### …» под «## КОНЕЦ»", SUBHEADS),):
        w2, f2, _ = g.block_findings(body, PLAN_FRESH)
        if w2 is None or any(x.startswith("нет части") for x in f2):
            problems.append(f"{name}: час {w2!r}, находки {f2}")
    lines = g.save_lines(CHROME, CHROME_PLAN, "plan")
    if not any(l.startswith("✅") for l in lines):
        problems.append(f"save_lines по блоку CHROME без «✅»: {lines}")
    verdict(results, "①в", "«## 🔇 КОНЕЦ СМЕНЫ 2026-10-11 11:38 UTC …» узнан, чист, «✅»; части «### …» "
            "под «##» — без «нет части»", problems, "\n".join(f + lines))

    print("── ② plan против блока")
    problems = []
    _, _, p_old = g.block_findings(FULL, PLAN_OLD)
    if not p_old or "09:15" not in p_old or "10:00" not in p_old:
        problems.append(f"plan старше блока: ждали находку с обоими часами, вышло {p_old!r}")
    _, _, p_fresh = g.block_findings(FULL, PLAN_FRESH)
    if p_fresh:
        problems.append(f"свежий plan дал находку: {p_fresh!r}")
    _, _, p_none = g.block_findings(FULL, PLAN_NONE)
    if not p_none or "сверен с state" not in p_none:
        problems.append(f"plan без строки: ждали находку, вышло {p_none!r}")
    _, _, p_deep = g.block_findings(FULL, PLAN_DEEP)
    if not p_deep:
        problems.append("строка «сверен с state» ниже пятой непустой засчитана")
    verdict(results, "②", "plan 09:15 при блоке 10:00 — находка с обоими часами; свежий — нет; "
            "без строки и строка глубже пятой — находка", problems, f"{p_old}\n{p_none}\n{p_deep}")

    print("── ③ встречный: блока нет")
    problems = []
    for name, body in (("пустой state", ""), ("нет state", None), ("«конец смены» в обычной речи", PROSE)):
        res = g.block_findings(body, PLAN_NONE)
        if res != (None, [], None):
            problems.append(f"{name}: {res}")
        if g.save_lines(body, PLAN_NONE, "state"):
            problems.append(f"{name}: save_lines не пуст")
    verdict(results, "③", "без блока — ни находки, ни строки (в т.ч. слова «конец смены» в прозе)", problems)

    print("── ③б похожий, но не разобранный заголовок")
    problems, shown = [], []
    for name, body in UNRECOGNIZED.items():
        lines = g.save_lines(body, PLAN_NONE, "state")
        shown += lines[:1]
        if not any("НЕ УЗНАН" in l for l in lines):
            problems.append(f"{name}: нет «НЕ УЗНАН»")
        if not any("## КОНЕЦ СМЕНЫ <YYYY-MM-DD HH:MM> UTC" in l for l in lines):
            problems.append(f"{name}: нет формы блока")
    lines = g.save_lines(OLD_BAD_ABOVE, PLAN_FRESH, "plan")
    if any("НЕ УЗНАН" in l for l in lines):
        problems.append("старый неразобранный заголовок выше узнанного назван")
    verdict(results, "③б", "семь видов неразобранного заголовка — «НЕ УЗНАН» и форма; старый выше "
            "узнанного — тишина", problems, "\n".join(shown + lines))

    print("── ③в раздел того же уровня со словом части")
    problems, shown = [], []
    for part, body in SAME_LEVEL.items():
        w, f, _ = g.block_findings(body, PLAN_FRESH)
        shown += f
        if f"нет части «{part}»" not in f:
            problems.append(f"раздел того же уровня спрятал пропущенную часть «{part}»: {f}")
    w, f, _ = g.block_findings(SUBHEADS, PLAN_FRESH)
    if any(x.startswith("нет части") for x in f):
        problems.append(f"«### …»-части под «## КОНЕЦ» дали «нет части»: {f}")
    verdict(results, "③в", "«## Ошибки и уроки месяца» и «## Ожидания владельца» после блока — пропущенная часть "
            "названа; «### …»-части — без находок", problems, "\n".join(shown))

    print("── ③г проза в начале строки")
    lines = g.save_lines(PROSE_LINES, PLAN_NONE, "state") + g.save_lines(PROSE_LINES + FULL, PLAN_FRESH, "plan")
    problems = [f"проза дала «НЕ УЗНАН»: {l[:90]}" for l in lines if "НЕ УЗНАН" in l]
    verdict(results, "③г", "«Конец смены 11.10 — …» и «* КОНЕЦ СМЕНЫ — по записке #5688» — без «НЕ УЗНАН»",
            problems, "\n".join(lines))

    print("── ③д два блока: новый первым, прошлой смены ниже")
    problems = []
    w, f, _ = g.block_findings(TWO_BLOCKS, PLAN_FRESH)
    if w != "2026-10-11 12:00:00":
        problems.append(f"судится не новейший блок: час {w!r}, ждали 2026-10-11 12:00:00")
    if "нет части «жду»" not in f:
        problems.append(f"недостающая часть «жду» нового блока не названа: {f}")
    if not any("блоков «КОНЕЦ СМЕНЫ» в state 2" in x and "12:00" in x and "10:00" in x for x in f):
        problems.append(f"лишний блок не назван с обоими часами: {f}")
    _, f1, _ = g.block_findings(FULL, PLAN_FRESH)
    if any("блоков" in x for x in f1):
        problems.append(f"один блок назван лишним: {f1}")
    verdict(results, "③д", "новый блок 12:00 над блоком 10:00 — судится 12:00, «жду» названа, лишний блок — "
            "находка с обоими часами; один блок — без неё", problems, "\n".join(f + f1))


class Stand:
    def __init__(self, tool, db, workdir, env):
        self.tool, self.db, self.workdir, self.env = tool, db, Path(workdir), env
        self.n = 0

    def save(self, role, section, body, tool=None):
        self.n += 1
        f = self.workdir / f"body{self.n}.md"
        f.write_text(body, encoding="utf-8")
        cmd = [sys.executable, str(tool or self.tool), "--db", str(self.db), "--role", role,
               "--section", section, "--file", str(f), "--allow-shrink"]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=self.env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def body(self, role, section):
        con = sqlite3.connect(self.db)
        row = con.execute("SELECT body FROM phoenix WHERE role=? AND section=?", (role, section)).fetchone()
        con.close()
        return row[0] if row else None


def after_ok(out, needle):
    """Есть ли строка с needle ПОСЛЕ строки «OK phoenix/…»."""
    lines = out.splitlines()
    ok = next((i for i, l in enumerate(lines) if l.startswith("OK phoenix/")), None)
    return ok is not None and any(needle in l for l in lines[ok + 1:])


def cases_save(st, results, broken_dir):
    """⑤ — настоящим save-phoenix.py на копии базы."""
    print("── ⑤ save-phoenix.py: строки под «OK»")
    role = "BITE702A"
    code, out = st.save(role, "state", NO_WAIT_NO_ERR.replace("последним: записка #5726",
                                                               "последним: записка #5726 и карточка #702"))
    problems = []
    if code != 0 or not out.startswith("OK phoenix/") and "OK phoenix/" not in out:
        problems.append(f"сохранение не прошло, код {code}")
    if not after_ok(out, "нет части «ошибалась»"):
        problems.append("под «OK» нет строки «нет части «ошибалась»»")
    if not after_ok(out, "👉") or not after_ok(out, "следующим — plan"):
        problems.append("нет строки «👉 … следующим — plan»")
    if "⛔" in out:
        problems.append("в выводе отказ «⛔»")
    verdict(results, "⑤а", "блок без двух частей: «OK», под ним названные части и «следующим — plan», "
            "код 0", problems, out)

    code, out = st.save(role, "state", FULL)
    problems = []
    if code != 0 or "нет части" in out:
        problems.append(f"полный блок: код {code} или есть «нет части»")
    if not after_ok(out, "следующим — plan"):
        problems.append("нет «следующим — plan» при plan без строки сверки")
    code2, out2 = st.save(role, "plan", PLAN_FRESH)
    if code2 != 0 or not after_ok(out2, "✅ блок «КОНЕЦ СМЕНЫ 2026-10-11 10:00 UTC»"):
        problems.append(f"plan со строкой сверки: ждали «✅ блок …», код {code2}")
    code3, out3 = st.save(role, "plan", PLAN_OLD)
    if code3 != 0 or not after_ok(out3, "09:15") or not after_ok(out3, "⚠️"):
        problems.append(f"plan старше блока при сохранении plan: ждали «⚠️ … 09:15 …», код {code3}")
    verdict(results, "⑤б", "полный блок → «следующим — plan»; plan сверен → «✅»; plan старше → «⚠️» "
            "с часом", problems, out + out2 + out3)

    code, out = st.save("BITE702B", "state", PROSE)
    problems = []
    if code != 0 or "КОНЕЦ СМЕНЫ" in out:
        problems.append(f"без блока есть строка о блоке, код {code}")
    verdict(results, "⑤в", "без блока — ни одной строки о блоке", problems, out)

    # Сбой проверки: копия save-phoenix.py рядом с испорченным guard-shift-end.py.
    lone = broken_dir / "lone"
    runner = mezo_stand.copy_tool(st.tool, lone)
    (lone / "guard-shift-end.py").write_text("def (:\n", encoding="utf-8")
    code, out = st.save("BITE702B", "state", FULL, tool=runner)
    problems = []
    if code != 0:
        problems.append(f"сохранение упало, код {code}")
    if not after_ok(out, "НЕ выполнена"):
        problems.append("нет строки «НЕ выполнена»")
    if st.body("BITE702B", "state") != FULL:
        problems.append("тело не записано")
    verdict(results, "⑤г", "проверка сломана — «НЕ выполнена», код 0, тело записано", problems, out)


def cases_guard(st, results, guard_path):
    """⑥ — общий прогон: guard-shift-end.py по копии базы."""
    print("── ⑥ общий прогон: записки после блока")
    con = sqlite3.connect(st.db)
    for role in ("BITE702C", "BITE702D"):
        for section, body in (("state", FULL), ("plan", PLAN_FRESH)):
            con.execute("INSERT INTO phoenix (role, section, body) VALUES (?,?,?) "
                        "ON CONFLICT(role, section) DO UPDATE SET body=excluded.body", (role, section, body))
    rows = [("BITE702C", "2026-10-11 10:00:30", "записка той же минуты, что и блок"),
            ("BITE702C", "2026-10-11 10:30:00", "обычная записка после блока"),
            ("BITE702C", "2026-10-11 10:40:00", "# @COORD — смена закрыта"),
            ("BITE702D", "2026-10-11 10:40:00", "# @COORD — смена закрыта")]
    ids = []
    for r in rows:
        ids.append(con.execute("INSERT INTO messages (writer_role, timestamp, body_md) VALUES (?,?,?)", r).lastrowid)
    con.commit()
    con.close()

    def run(role, *extra):
        p = subprocess.run([sys.executable, str(guard_path), "--db", str(st.db), "--role", role, *extra],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=st.env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    problems = []
    code, out = run("BITE702C")
    if code != 1:
        problems.append(f"BITE702C: код {code}, ждали 1")
    if f"записка #{ids[1]}" not in out:
        problems.append(f"не названа записка #{ids[1]} (после блока)")
    for i in (ids[0], ids[2]):
        if f"записка #{i}" in out:
            problems.append(f"названа записка #{i} (той же минуты или «смена закрыта»)")
    code2, out2 = run("BITE702D")
    if code2 != 0 or "✅ BITE702D" not in out2:
        problems.append(f"BITE702D (только «смена закрыта»): код {code2}, ждали 0 и «✅»")
    code3, out3 = run("BITE702C", "--soft")
    if code3 != 0 or "⚠️ BITE702C" not in out3:
        problems.append(f"--soft: код {code3}, ждали 0 и строку «⚠️ BITE702C»")
    verdict(results, "⑥", "записка после блока — находка; той же минуты и «смена закрыта» — нет; "
            "--soft — код 0 и «⚠️»", problems, out + out2 + out3)

    print("── ②б plan сохранён раньше блока")
    con = sqlite3.connect(st.db)
    for section, body, saved in (("state", FULL, "2026-10-11 10:00:20"), ("plan", PLAN_FRESH, "2026-10-11 09:50:00")):
        con.execute("INSERT INTO phoenix (role, section, body, saved_at) VALUES ('BITE702F',?,?,?) "
                    "ON CONFLICT(role, section) DO UPDATE SET body=excluded.body, saved_at=excluded.saved_at",
                    (section, body, saved))
    con.commit()
    con.close()
    code, out = run("BITE702F")
    problems = [] if code == 1 and "plan сохранён 2026-10-11 09:50" in out else [
        f"код {code}, ждали 1 и «plan сохранён 2026-10-11 09:50»"]
    verdict(results, "②б", "строка «сверен с state 10:00» есть, а plan сохранён в 09:50 — находка с часом "
            "сохранения", problems, out)

    print("── ⑥б роль проснулась после «смена закрыта»")
    role = "BITE702G"
    problems = []
    for section, body in (("state", FULL), ("plan", PLAN_FRESH)):
        c, o = st.save(role, section, body)
        if c != 0:
            problems.append(f"начальное сохранение {section}: код {c}")
    con = sqlite3.connect(st.db)
    closing = con.execute("INSERT INTO messages (writer_role, timestamp, body_md) VALUES (?,?,?)",
                          (role, "2026-10-11 10:40:00", "# @COORD — смена закрыта")).lastrowid
    woke = con.execute("INSERT INTO messages (writer_role, timestamp, body_md) VALUES (?,?,?)",
                       (role, "2026-10-11 11:00:00", "# новый чат проснулся")).lastrowid
    con.commit()
    con.close()
    code, out = run(role)
    if code != 0:
        problems.append(f"общий прогон: код {code}, ждали 0")
    if f"записка #{woke}" in out:
        problems.append(f"записка нового чата #{woke} названа находкой")
    if "прошлой смены" not in out or f"#{closing}" not in out:
        problems.append("нет строки «ℹ️ … прошлой смены» с номером записки «смена закрыта»")
    code2, out2 = st.save(role, "state", FULL + "- правка новой смены\n")
    if code2 != 0 or not after_ok(out2, "прошлой смены"):
        problems.append(f"сохранение state новым чатом: код {code2}, ждали «ℹ️ … прошлой смены» под «OK»")
    if after_ok(out2, "✅"):
        problems.append("сохранение state поставило «✅» блоку прошлой смены")
    verdict(results, "⑥б", "записка после «смена закрыта» — не находка, «ℹ️ … прошлой смены»; сохранение "
            "state новым чатом — без «✅»", problems, out + out2)

    def woke_case(mark, role, closing_ts, archived, what):
        print(f"── {mark} {what}")
        problems = []
        for section, body in (("state", FULL), ("plan", PLAN_FRESH)):
            c, o = st.save(role, section, body)
            if c != 0:
                problems.append(f"начальное сохранение {section}: код {c}")
        con = sqlite3.connect(st.db)
        if archived:
            closing = 900000000 + int(role[-1], 36)
            con.execute("INSERT INTO messages_archive (id, writer_role, timestamp, body_md, moved_by, rule) "
                        "VALUES (?,?,?,?,?,?)", (closing, role, closing_ts, "# @COORD — смена закрыта", "BITE706",
                                                 "приёмка карточки #706"))
        else:
            closing = con.execute("INSERT INTO messages (writer_role, timestamp, body_md) VALUES (?,?,?)",
                                  (role, closing_ts, "# @COORD — смена закрыта")).lastrowid
        woke = con.execute("INSERT INTO messages (writer_role, timestamp, body_md) VALUES (?,?,?)",
                           (role, "2026-10-11 11:00:00", "# новый чат проснулся")).lastrowid
        con.commit()
        con.close()
        code, out = run(role)
        if code != 0:
            problems.append(f"общий прогон: код {code}, ждали 0")
        if f"записка #{woke}" in out:
            problems.append(f"записка нового чата #{woke} названа находкой")
        if "прошлой смены" not in out or f"#{closing}" not in out:
            problems.append("нет строки «ℹ️ … прошлой смены» с номером записки «смена закрыта»")
        code2, out2 = st.save(role, "state", FULL + "- правка новой смены\n")
        if code2 != 0 or not after_ok(out2, "прошлой смены"):
            problems.append(f"сохранение state новым чатом: код {code2}, ждали «ℹ️ … прошлой смены» под «OK»")
        if after_ok(out2, "✅"):
            problems.append("сохранение state поставило «✅» блоку прошлой смены")
        verdict(results, mark, f"{what}: «ℹ️ … прошлой смены», код 0, сохранение state без «✅»", problems,
                out + out2)

    woke_case("⑥в", "BITE706A", "2026-10-11 10:00:50", False, "«смена закрыта» в ту же минуту, что блок")
    woke_case("⑥г", "BITE706B", "2026-10-11 10:40:00", True, "«смена закрыта» в архиве ленты")


def cases_710(st, results, guard_path):
    """⑦а–⑦д — пять замечаний карточки #710 (приёмка CORE по карточке #706 и граница, названная PROTO)."""
    g = load_guard(guard_path)

    def run(role, *extra):
        p = subprocess.run([sys.executable, str(guard_path), "--db", str(st.db), "--role", role, *extra],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=st.env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    print("── ⑦а строка без «#» строчными с полным часом UTC")
    problems, shown = [], []
    for name, body in LOWER_FULL.items():
        lines = g.save_lines(body, PLAN_NONE, "state")
        shown += lines[:1]
        if not any("НЕ УЗНАН" in l for l in lines):
            problems.append(f"{name}: нет «НЕ УЗНАН»")
        if not any("## КОНЕЦ СМЕНЫ <YYYY-MM-DD HH:MM> UTC" in l for l in lines):
            problems.append(f"{name}: нет формы блока")
    for name, body in LOWER_QUIET.items():
        lines = g.save_lines(body, PLAN_NONE, "state")
        if lines:
            problems.append(f"{name}: ждали тишину, вышло {lines[:1]}")
    lines = g.save_lines(LOWER_HEADING, PLAN_FRESH, "plan")
    if any("НЕ УЗНАН" in l for l in lines) or not any(l.startswith("✅") for l in lines):
        problems.append(f"«## Конец смены …» с «#» — узнанный блок, ждали «✅» без «НЕ УЗНАН»: {lines}")
    verdict(results, "⑦а", "«Конец смены 2026-10-11 11:38 UTC» и «**Конец смены …**» — «НЕ УЗНАН» и форма; "
            "строка списка и час посреди фразы — тишина; «## Конец смены …» — узнан", problems,
            "\n".join(shown + lines))

    print("── ⑦б блок уровня «#» с разделом глубже")
    problems = []
    _, f, _ = g.block_findings(TOP_LEVEL, PLAN_FRESH)
    if not any("уровня «#»" in x for x in f):
        problems.append(f"блок «#» с разделом «## Ожидания владельца» не назван: {f}")
    for name, body in (("блок «#» без разделов глубже", TOP_LEVEL_PLAIN), ("блок «##»", FULL),
                       ("части «### …» под «##»", SUBHEADS)):
        _, f2, _ = g.block_findings(body, PLAN_FRESH)
        if any("уровня «#»" in x for x in f2):
            problems.append(f"{name}: ложная находка об уровне: {f2}")
    verdict(results, "⑦б", "«# КОНЕЦ СМЕНЫ» без «жду» + «## Ожидания владельца» — находка «уровня «#»»; "
            "блок «#» без разделов глубже, блок «##», части «### …» — без неё", problems, "\n".join(f))

    print("── ⑦в части заголовками того же уровня, что и блок")
    problems = []
    _, f, _ = g.block_findings(PARTS_BESIDE, PLAN_FRESH)
    hint = [x for x in f if "заголовком того же уровня" in x]
    for name in ("последним", "не доделано", "жду"):
        if f"нет части «{name}»" not in f:
            problems.append(f"часть «{name}» заголовком уровня блока не названа недостающей: {f}")
        if not any(f"«{name}»" in x for x in hint):
            problems.append(f"в подсказке нет части «{name}»: {hint}")
    if any("«ошибалась»" in x for x in hint):
        problems.append(f"в подсказку попала часть «ошибалась», стоящая строкой внутри блока: {hint}")
    _, f4, _ = g.block_findings(ALL_PARTS_BESIDE, PLAN_FRESH)
    if not any("заголовком того же уровня" in x for x in f4):
        problems.append(f"четыре части заголовками уровня блока — подсказки нет: {f4}")
    _, f5, _ = g.block_findings(SAME_LEVEL["жду"], PLAN_FRESH)
    if not any("заголовком того же уровня" in x and "«жду»" in x for x in f5):
        problems.append(f"«## Ожидания владельца» сразу за блоком без «жду» — подсказки нет: {f5}")
    for name, body in (("полный блок", FULL), ("за блоком раздел «## Прочее»", NOT_A_PART_BESIDE),
                       ("«## Жду» после «## Прочее»", PART_AFTER_OTHER)):
        _, f6, _ = g.block_findings(body, PLAN_FRESH)
        if any("заголовком того же уровня" in x for x in f6):
            problems.append(f"{name}: ложная подсказка: {f6}")
    verdict(results, "⑦в", "«### Последним» · «### Не доделано» · «### Жду» за «### КОНЕЦ СМЕНЫ» — «нет части» "
            "и подсказка с тремя именами; раздел «## Прочее», «## Жду» после него и полный блок — без подсказки", problems,
            "\n".join(f + f4))

    print("── ⑦г прошлый блок с местным часом под словом «UTC»")

    def findings_at(body, plan, saved):
        """block_findings() с часом сохранения. Прежняя редакция проверки третьего довода не знает —
        это провал случая с названной причиной, а не обрыв приёмки."""
        try:
            return g.block_findings(body, plan, saved)
        except TypeError as e:
            return None, [f"испытуемая проверка не принимает час сохранения: {e}"], None

    problems = []
    w, f, _ = findings_at(LOCAL_HOUR, PLAN_0930, "2026-10-11 09:31:00")
    if w != "2026-10-11 09:30:00":
        problems.append(f"при сохранении в 09:31 судится блок {w!r}, ждали 2026-10-11 09:30:00")
    if "нет части «жду»" not in f:
        problems.append(f"пропущенная часть нового блока не названа: {f}")
    if not any("позже сохранения" in x and "11:00" in x for x in f):
        problems.append(f"блок с часом позже сохранения не назван: {f}")
    for name, ref in (("без часа сохранения", None), ("оба блока раньше сохранения", "2026-10-11 12:00:00")):
        w2, f2, _ = findings_at(LOCAL_HOUR, PLAN_0930, ref)
        if w2 != "2026-10-11 11:00:00" or any("позже сохранения" in x for x in f2):
            problems.append(f"{name}: ждали прежнее — судится 11:00, находки о часе нет; вышло {w2!r} {f2}")
    _, f4, _ = findings_at(ROUNDED_UP, PLAN_FRESH, "2026-10-11 16:39:58")
    if any("позже сохранения" in x for x in f4):
        problems.append(f"час 16:40 при сохранении в 16:39:58 назван поздним: {f4}")
    # граница: блок FULL — 10:00, предел — час сохранения плюс запас проверки
    for past, late in ((0, False), (1, True)):
        saved = datetime(2026, 10, 11, 10) - timedelta(minutes=getattr(g, "AHEAD_MINUTES", 10) + past)
        _, f5, _ = findings_at(FULL, PLAN_FRESH, f"{saved:%Y-%m-%d %H:%M:%S}")
        if any("позже сохранения" in x for x in f5) != late:
            problems.append(f"час блока {'на минуту позже предела' if late else 'ровно на пределе'} "
                            f"{'не назван' if late else 'назван'} поздним: {f5}")
    try:
        lines = g.save_lines(LOCAL_HOUR, PLAN_0930, "plan", now="2026-10-11 09:31:00")
    except TypeError as e:
        lines = [f"испытуемая проверка не принимает час «сейчас»: {e}"]
    if not any("2026-10-11 09:30 UTC" in l and "нет части «жду»" in l for l in lines):
        problems.append(f"сохранение в 09:31: пропущенная часть блока 09:30 не названа: {lines}")
    # общий прогон: час сохранения раздела берётся из базы
    con = sqlite3.connect(st.db)
    for section, body, saved in (("state", LOCAL_HOUR, "2026-10-11 09:31:00"),
                                 ("plan", PLAN_0930, "2026-10-11 09:32:00")):
        con.execute("INSERT INTO phoenix (role, section, body, saved_at) VALUES ('BITE710D',?,?,?) "
                    "ON CONFLICT(role, section) DO UPDATE SET body=excluded.body, saved_at=excluded.saved_at",
                    (section, body, saved))
    con.commit()
    con.close()
    code, out = run("BITE710D")
    if code != 1:
        problems.append(f"общий прогон: код {code}, ждали 1")
    for needle in ("КОНЕЦ СМЕНЫ 2026-10-11 09:30 UTC", "нет части «жду»", "позже сохранения"):
        if needle not in out:
            problems.append(f"общий прогон: в выводе нет «{needle}»")
    verdict(results, "⑦г", "новый блок 09:30 над блоком «11:00 UTC» при сохранении в 09:31 — судится 09:30, "
            "«жду» названа, поздний час назван; без часа сохранения — как прежде; 16:40 при 16:39:58 — "
            "не поздний; ровно на пределе — не поздний, минутой позже — поздний", problems,
            "\n".join(f + lines) + "\n" + out)

    print("── ⑦д блок длиннее обычного: прежний текст раздела без заголовка")
    problems = []
    limit = getattr(g, "LONG_BLOCK_LINES", 80)
    _, f, _ = g.block_findings(swallowed(limit + 1), PLAN_FRESH)
    if not any("блок длиной" in x and str(limit + 1) in x for x in f):
        problems.append(f"блок в {limit + 1} непустую строку не назван: {f}")
    for name, body in ((f"блок ровно в {limit} строк", swallowed(limit)), ("полный блок", FULL),
                       ("блок CHROME", CHROME)):
        _, f2, _ = g.block_findings(body, PLAN_FRESH)
        if any("блок длиной" in x for x in f2):
            problems.append(f"{name}: ложная находка о длине: {f2}")
    verdict(results, "⑦д", f"блок без «жду» и прежний текст без заголовка, {limit + 1} строк, — находка "
            f"«блок длиной»; ровно {limit} строк и обычные блоки — без неё", problems, "\n".join(f))


def cases_events(st, results, guard_path):
    """⑧а–⑧б — план 16, этап 2: необязательная строка «события: были / не было» в блоке."""
    g = load_guard(guard_path)
    needle = "нет строки «события"

    def run(role, *extra):
        p = subprocess.run([sys.executable, str(guard_path), "--db", str(st.db), "--role", role, *extra],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=st.env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def seat(role, state_body):
        con = sqlite3.connect(st.db)
        for section, body, saved in (("state", state_body, "2026-12-12 10:00:30"),
                                     ("plan", EVENTS_PLAN, "2026-12-12 10:01:00")):
            con.execute("INSERT INTO phoenix (role, section, body, saved_at) VALUES (?,?,?,?) "
                        "ON CONFLICT(role, section) DO UPDATE SET body=excluded.body, saved_at=excluded.saved_at",
                        (role, section, body, saved))
        con.commit()
        con.close()

    print("── ⑧а строка «события: были / не было» есть")
    problems, shown = [], []
    for name, body in EVENTS_PRESENT.items():
        lines = g.save_lines(body, EVENTS_PLAN, "plan", now=EVENTS_NOW)
        shown += lines
        if any(needle in l for l in lines):
            problems.append(f"{name}: строка есть, а предупреждение напечатано")
        if not any(l.startswith("✅") for l in lines):
            problems.append(f"{name}: нет «✅»: {lines}")
    old = g.save_lines(FULL, PLAN_FRESH, "plan", now="2026-10-11 10:01:00")
    if any(needle in l for l in old):
        problems.append("блок 2026-10-11, записанный до выпуска строки, спрошен о ней")
    seat("BITE1216B", EVENTS_PRESENT["«- события: не было»"])
    code, out = run("BITE1216B")
    if code != 0 or "✅ BITE1216B" not in out or needle in out:
        problems.append(f"общий прогон со строкой: код {code}, ждали 0, «✅ BITE1216B» и без предупреждения")
    verdict(results, "⑧а", "«- события: были …», «- события: не было», «- события: нет», «- события: да …», "
            "«события ...... не было», «### События» "
            "со строкой ниже — без предупреждения; блок до выпуска строки не спрашивается", problems,
            "\n".join(shown + old) + "\n" + out)

    print("── ⑧б строки «события: …» нет")
    problems = []
    when, f, p = g.block_findings(EVENTS_BASE, EVENTS_PLAN)
    if when != "2026-12-12 10:00:00" or f or p:
        problems.append(f"блок без строки дал находки (вердикт обязан не меняться): час {when!r}, {f}, plan {p!r}")
    lines = g.save_lines(EVENTS_BASE, EVENTS_PLAN, "plan", now=EVENTS_NOW)
    if not any(l.startswith("✅") for l in lines):
        problems.append(f"при сохранении пропал «✅»: {lines}")
    if not any(l.startswith("⚠️") and needle in l for l in lines):
        problems.append(f"при сохранении нет строки «⚠️ … {needle}…»: {lines}")
    seat("BITE1216A", EVENTS_BASE)
    code, out = run("BITE1216A")
    if code != 0 or "✅ BITE1216A" not in out:
        problems.append(f"общий прогон: код {code}, ждали 0 и «✅ BITE1216A»")
    if not any(l.startswith("⚠️ BITE1216A") and needle in l for l in out.splitlines()):
        problems.append("общий прогон: нет строки «⚠️ BITE1216A: … нет строки «события»»")
    if "находок 0" not in out:
        problems.append("общий прогон: в итоге не «находок 0» — предупреждение посчитано находкой")
    code2, out2 = run("BITE1216A", "--soft")
    if code2 != 0 or not any(l.startswith("⚠️ BITE1216A") and needle in l for l in out2.splitlines()):
        problems.append(f"--soft: код {code2}, ждали 0 и строку «⚠️ BITE1216A: … нет строки «события»»")
    verdict(results, "⑧б", "блок без строки — «⚠️ … нет строки «события: …»»; находок нет, «✅» на месте; общий "
            "прогон — код 0, «✅ роль», «находок 0» и «⚠️»", problems, "\n".join(lines) + "\n" + out + out2)


def main():
    ap = argparse.ArgumentParser(description="Приёмка карточки #702: блок «КОНЕЦ СМЕНЫ» в памяти роли")
    ap.add_argument("--guard", help="путь к guard-shift-end.py (по умолчанию — рядом с приёмкой)")
    ap.add_argument("--tool", help="путь к save-phoenix.py (по умолчанию — испытуемая копия)")
    ap.add_argument("--db", help="путь к базе (по умолчанию — согласованная КОПИЯ живой)")
    ap.add_argument("--break", dest="breakage", choices=sorted(BREAKS),
                    help="нарочная поломка: part — часть «ошибалась» убрана; plan — сравнение часов "
                         "plan выключено; closed — «смена закрыта» не узнаётся; heading — заголовок "
                         "прежней формы (без значка); looks — похожие заголовки не ищутся; samelevel — "
                         "заголовок того же уровня блок не кончает; prose — похожий заголовок по любой "
                         "цифре; minute — записки со следующей минуты; archive — без архива ленты; "
                         "newest — судится последний в тексте блок; twoblocks — лишний блок не называется; "
                         "lowerfull — строчный заголовок с полным часом не ищется; toplevel — блок уровня "
                         "«#» не называется; levelhint — подсказки о частях того же уровня нет; future — "
                         "блок с часом позже сохранения выбирается новейшим; atlimit — час ровно на пределе "
                         "назван поздним; rowend — чужой заголовок ряд частей не кончает; longblock — длина не судится; "
                         "events — предупреждение о строке «события» не печатается")
    a = ap.parse_args()

    guard = Path(a.guard) if a.guard else Path(__file__).resolve().parent / "guard-shift-end.py"
    tool = Path(a.tool) if a.tool else mezo_target.script("save-phoenix.py")
    for what, p in (("проверки", guard), ("инструмента", tool)):
        if not p.exists():
            print(f"⛔ ОПЫТ НЕ ПОСТАВЛЕН: {what} нет — {p}")
            return 2
    workdir = Path(tempfile.mkdtemp(prefix="bite702-"))
    env = mezo_stand.stand_env(str(workdir))

    if a.db:
        db = Path(a.db)
        if not db.exists():
            print(f"⛔ ОПЫТ НЕ ПОСТАВЛЕН: базы нет — {db}")
            return 2
        db_kind = "названа явно --db"
    else:
        # Снимок — всегда с живой базы КОНТУРА, а не «рядом с инструментом»: в клоне пакета
        # рядом лежит свой mezosync.db без таблиц памяти.
        live_db = mezo_target.LIVE_SCRIPTS.parent / "mezosync.db"
        if not live_db.exists():
            print(f"⛔ ОПЫТ НЕ ПОСТАВЛЕН: живой базы нет — {live_db}")
            return 2
        db = workdir / "mezosync.db"
        mezo_stand.snapshot_db(live_db, db)
        db_kind = "согласованная КОПИЯ живой"

    runner, guard_run = tool, guard
    if a.breakage:
        # Поломка — в копии проверки; копия save-phoenix.py кладётся РЯДОМ с ней, чтобы
        # сохранение нашло именно сломанную (vnext_tool ищет и в своём каталоге).
        anchor, broken, _ = BREAKS[a.breakage]
        src = guard.read_text(encoding="utf-8")
        if src.count(anchor) != 1:
            print(f"⛔ ПОЛОМКА НЕ ВСТАЛА: место поломки «{a.breakage}» в проверке найдено "
                  f"{src.count(anchor)} раз, ждали ровно 1.\n"
                  "   Это отказ ОПЫТА: без поставленной поломки прошедшие случаи ничего не доказывают.")
            return 2
        bdir = workdir / "scripts"
        bdir.mkdir()
        guard_run = bdir / "guard-shift-end.py"
        guard_run.write_text(src.replace(anchor, broken), encoding="utf-8")
        runner = mezo_stand.copy_tool(tool, bdir)
        env = dict(env, PYTHONPATH=str(tool.parent) + os.pathsep + env.get("PYTHONPATH", ""))
    else:
        env = dict(env, PYTHONPATH=str(tool.parent) + os.pathsep + env.get("PYTHONPATH", ""))

    print("═" * 92)
    print(f"ПРИЁМКА карточки #702 · проверка: {guard} · сохранение: {tool} · база: {db.name} ({db_kind})"
          + (f" · НАРОЧНАЯ ПОЛОМКА «{a.breakage}»" if a.breakage else ""))
    print("═" * 92)
    results = []
    try:
        cases_direct(load_guard(guard_run), results)
        st = Stand(runner, db, workdir, env)
        cases_save(st, results, workdir)
        cases_guard(st, results, guard_run)
        cases_710(st, results, guard_run)
        cases_events(st, results, guard_run)
    finally:
        mezo_stand.remove_tree(workdir)

    passed = sum(ok for _, ok in results)
    failed = [m for m, ok in results if not ok]
    print("─" * 92)
    print(f"прошло {passed} · провалилось {len(failed)}" + (f": {', '.join(failed)}" if failed else ""))
    if a.breakage:
        want = BREAKS[a.breakage][2]
        if set(failed) == want:
            print(f"НАРОЧНАЯ ПОЛОМКА ПОЙМАНА: провалились ровно {', '.join(sorted(want))} — "
                  "случаи смотрят на предмет")
        else:
            print(f"⚠️ НАРОЧНАЯ ПОЛОМКА: ждали провалов ровно {sorted(want)}, вышло {failed or 'ни одного'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
