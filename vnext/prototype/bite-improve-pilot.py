#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-improve-pilot.py — приёмка программы порогов пилота measure-improve-pilot.py (план 16, этап 5).

    python vnext/prototype/bite-improve-pilot.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-improve-pilot.py --break <имя>    # одна нарочная поломка

ЧТО СУДИТСЯ. Программа считает мерки пилота механизма улучшений по названной копии базы. Приёмка сама строит во
временном каталоге mezo_stand маленькие базы с известным ответом: файл схемы пакета (самый свежий
schema/mezosync_v*.sql) и пять шагов механизма из scripts/migrations — события, меры, исход, цена разбора
(20261213-improve-cost) и вид цены разбора (20261219-improve-cost-kind; час его строки в журнале схемы приёмка ставит
на KIND_AT = 2026-10-01 00:00:00 — раньше всех строк журнала класса, кроме случая ㉗). Строки в базах выдуманные.
Служба не нужна: программа и приёмка — только Python и SQLite.
Программа зовётся в том же процессе (main с ключами, вывод перехвачен) — так прогон всех поломок укладывается в минуту;
в случае ㉒ она же зовётся отдельным процессом, как её зовут люди и приёмка bite-improve-guard.py.

Часы баз: начало пилота SINCE = 2026-11-01 00:00:00, срок 14 суток (конец 2026-11-15 00:00:00), час замера
AS_OF = 2026-11-20 00:00:00, если случай не называет другой.

Случаи (у каждой границы — данные с обеих сторон):
  ⓪ шапка: путь базы, размер и отпечаток SHA-256, начало пилота, час замера из базы (без --as-of — наибольший час,
     2026-11-18 12:00:00) и его источник, срок пилота; раскладка соседнего контура — три строки по порядку, подписи
     те же, что у программы этапа 0 (measure-improve-baseline.py); события по видам и источникам и меры по виду,
     хозяину и исходу — известный ответ (событие раньше срока не входит); строка «разборы» сходится с числами М6;
     строка М7 — дословно; справочные строки — четыре, по порядку, в форме «подпись: число» и с числами JSON
  ① М1, возраст: мера ровно 7 суток на час замера не в знаменателе, 7 суток и 1 секунда — в знаменателе
  ② М1, порог: ровно половина (2 из 4: verified 1 и failed 1) — выполнен; на одну меньше (1 из 4) — НЕ выполнен;
     мер старше 7 суток нет — «программой не считается (мер старше 7 суток нет)»
  ③ М1: мера с карточкой dropped — вне знаменателя и названа отдельно; среди мер без исхода число «check/tool со
     сроком после часа замера» — только check и tool (text со сроком после — не в нём; tool со сроком до — не в нём)
  ④ М2 по журналу: класс, просроченный на срезе первой недели и оценённый ПОСЛЕ среза, на этом срезе в счёте, а на
     срезе второй недели — нет; класс, оценённый до среза, — нигде; неоценённый — на обоих
  ⑤ М2, трое суток на срезе: first_at ровно за трое суток до среза — не в счёте, на секунду раньше — в счёте
  ⑥ М2, срезы: час замера ровно на срезе первой недели — срез напечатан, второй (не наступивший) — нет; на секунду
     раньше — срезов нет: «программой не считается (первая неделя не вышла)»
  ⑦ М3, отбор событий правилом службы: рядом с годным закрытием — три негодных (событие на секунду раньше первого
     взятия · событие другой роли · событие с номером другой карточки) не в счёте; событие ровно в час взятия — в
     счёте; роль события строчными буквами — та же роль
  ⑧ М3, порог: ровно 10 % (1 «не было» из 10) — выполнен; чуть больше (1 из 9) — НЕ выполнен; карточка с «не
     было» названа номером
  ⑨ М3: тело «yes n1 … n20 +3» читается как 23 события; повторное закрытие той же карточки — отдельная строка
  ⑩ М4: способ из одних пробелов — способа нет; карточка без строки способа — нет; пустая и непустая строки у одной
     карточки — способ есть; справочная строка «мер без способа проверки» — то же число
  ⑪ М5: текстовая мера, записанная после исхода failed текстовой меры того же класса, — в счёте; до исхода — нет;
     мера вида check после — нет; текстовая мера другого класса — нет; справочная строка «мер с исходом failed»
  ⑫ М6: оценка нового класса с мерой и ценой 1000 лежит в журнале ДВУМЯ строками (цена — только во второй): один
     разбор, сумма 1000
  ⑬ М6: «меру не вводим» — разбор и без слова о цене (он «без слова о цене»), и с ценой 700 (он «цена числом»);
     случай судит только счёт, не исход
  ⑭ М6, слово о цене не у всех (K = 1): сумма не больше 1 000 000 — «программой не считается (слово о цене у 1 из
     2)», строка М6 дословно; сумма больше 1 000 000 — НЕ выполнен
  ⑮ М6, слово о цене у всех (K = 0): сумма ровно 1 000 000 — выполнен, 1 000 001 — НЕ выполнен; разборов нет —
     «программой не считается (разборов нет)»
  ⑯ правило остановки: role 4 и tool 20 — сработало; role 5 и tool 20 — не сработало; role 4 и tool 19 — не сработало
  ⑰ края срока: событие на секунду раньше --since — вне срока, ровно в --since — в сроке; ровно в конце срока — в
     сроке, на секунду позже — вне
  ⑱ срок не вышел: строка «срок пилота не вышел: суток прошло 5 из 14 — исход предварительный», конец срока — час
     замера (событие после часа замера — вне срока); при вышедшем сроке такой строки нет
  ⑲ справочная строка M: мера со сроком за 30 минут до часа замера — в счёте, через 30 минут после — нет; карточка
     dropped — нет; не последняя мера класса — нет; мера с исходом — нет
  ⑳ справочная строка K: класс старше трёх суток на 30 минут — в счёте, младше на 30 минут — нет; класс, вышедший
     из new по журналу, — нет, оставшийся новым — в счёте
  ㉑ отказ считать — код 2, строка «⛔ ОТКАЗ СЧИТАТЬ», файла --out нет: без --since · без --db · файла базы нет ·
     --days 0 · в базе нет столбца цены (шаг 20261213-improve-cost не применён)
  ㉒ код 0 при исходе «НЕ выполнен»: у каждого прогона со счётом код 0, и отдельным процессом — тоже
  ㉓ повторный прогон с теми же ключами — тот же файл --out байт в байт
  ㉔ базы после всех прогонов не изменились (отпечаток SHA-256 до и после, состав каталога тот же); копия в режиме
     WAL с пустым -wal и файлом -shm — файл копии и -wal байт в байт, состав каталога тот же, числа те же (содержимое
     -shm не сверяется: базу читает служба, и рабочий индекс SQLite строит заново — данных копии в нём нет)
  ㉕ классы без живого решения: failed без следующей меры — в счёте, класс со следующей мерой — нет; «меру не
     вводим» и сбой после — в счёте, сбой до или near-miss после — нет; последняя мера с карточкой dropped — в
     счёте, dropped не у последней — нет
  ㉖ М6, своей рукой: разбор с ценой 1000 и разбор --own-hand (cost_kind 'own-hand', цена пуста) — слово о цене у
     обоих (K = 0), H = 1, сумма 1000, выполнен; строка М6 дословно
  ㉗ М6, до меры: час шага вида цены — 2026-11-05 10:00:00; разбор с ценой на секунду раньше и разбор без слова о
     цене раньше — в строке «до меры» (разборов 2 · с ценой числом 1), в N не входят; разбор с ценой ровно в час
     шага — в счёте (N = 1); база без шага вида цены — все строки «до меры», разборов нет; строка «до меры» дословно
     у обеих баз

⚖️ КАК РАЗВЕДЕНЫ СЛУЧАИ. У каждого случая — своя база (или свои базы), и случай читает только свои поля JSON. Поэтому
поломка одного правила меняет только числа своего случая. Шапка ⓪ сверяет строку «разборы» и справочные строки не
с числами, а с числами М6 и JSON того же прогона: поломку правил М6 и справочных чисел судят ⑫–⑮ и ⑩, ⑪, ⑲, ⑳, а ⓪
сверяет только то, что строки печатаются и сходятся. Коды выхода судят только ㉑ и ㉒: прочие случаи читают JSON.

Нарочные поломки (BREAKS): каждая правит КОПИЮ программы во временном каталоге — замена образца, который обязан
встретиться в программе ровно один раз, — и обязана провалить ровно названный случай:
  as-of-from-clock ............ час замера без ключа — системное время                     → ⓪
  layout-unwindowed ........... раскладка считает события без срока                        → ⓪
  m1-age-inclusive ............ мера ровно 7 суток — в знаменателе                         → ①
  m1-half-strict .............. половины мало: нужно больше половины                       → ②
  m1-failed-not-closed ........ исход failed не считается закрытием                        → ②
  dropped-in-denominator ...... мера с карточкой dropped — в знаменателе                   → ③
  due-after-any-kind .......... срок после часа замера считается и у text                  → ③
  m2-by-current-state ......... М2 по нынешнему состоянию, а не по журналу                 → ④
  journal-after-cut-counts .... выход из new ПОСЛЕ среза снимает класс со среза            → ④
  m2-three-days-inclusive ..... ровно трое суток — уже просрочен                           → ⑤
  m2-future-cut ............... печатается срез, до которого час замера не дошёл           → ⑥
  m2-cut-strict ............... срез ровно в час замера не считается наступившим          → ⑥
  m3-before-claim-counts ...... событие раньше первого взятия засчитывается                → ⑦
  m3-claim-exclusive .......... событие ровно в час взятия не засчитывается                → ⑦
  m3-any-role ................. событие другой роли засчитывается                          → ⑦
  m3-any-card ................. событие с номером другой карточки засчитывается            → ⑦
  m3-role-case-sensitive ...... роли сравниваются с учётом регистра                        → ⑦
  m3-limit-strict ............. ровно 10 % — уже НЕ выполнен                               → ⑧
  plus-k-ignored .............. «+K» в теле ответа не читается                             → ⑨
  repeat-closure-once ......... повторное закрытие карточки сливается с первым             → ⑨
  blank-method-counts ......... строка из пробелов — способ проверки                       → ⑩
  m5-any-time ................. текстовая мера до исхода failed — тоже вторая              → ⑪
  m5-any-class ................ исход failed другого класса — тоже повод                   → ⑪
  m5-any-kind ................. мера вида check после — тоже вторая текстовая              → ⑪
  failed-line-counts-all ...... «мер с исходом failed» считает любой исход                 → ⑪
  two-rows-two-reviews ........ первая строка оценки нового класса — отдельный разбор      → ⑫
  skip-needs-cost ............. «меру не вводим» без цены — не разбор (прежнее правило)    → ⑬
  skip-never-review ........... «меру не вводим» с ценой — не разбор                       → ⑬
  incomplete-judged-by-sum .... разборы без слова о цене судятся по сумме, как полные      → ⑭
  incomplete-big-not-counted .. без слова у части при сумме больше порога — «не считается» → ⑭
  cost-limit-strict ........... сумма ровно 1 000 000 — уже НЕ выполнен                    → ⑮
  stop-role-inclusive ......... role 5 ещё допускается                                     → ⑯
  stop-tool-strict ............ tool 20 уже мало                                           → ⑯
  since-exclusive ............. событие ровно в --since — вне срока                        → ⑰
  end-exclusive ............... событие ровно в конце срока — вне срока                    → ⑰
  preliminary-silent .......... строки «исход предварительный» нет                         → ⑱
  window-not-capped ........... срок не обрезан часом замера                               → ⑱
  due-from-clock .............. срок меры сравнивается с системным временем                → ⑲
  dropped-past-due-counts ..... мера с карточкой dropped — в счёте M                       → ⑲
  not-last-counts ............. не последняя мера класса — в счёте M                       → ⑲
  k-reference-ignores-journal . справочное K не смотрит журнал                             → ⑳
  k-reference-hour-later ...... справочное K считается на час позже часа замера            → ⑳
  since-defaulted ............. без --since берётся начало по умолчанию                    → ㉑
  cost-column-optional ........ столбец цены не требуется                                  → ㉑
  days-unchecked .............. --days 0 принимается                                       → ㉑
  not-met-exits-1 ............. исход «НЕ выполнен» — код 1                                → ㉒
  out-carries-clock ........... в файл --out пишется системное время                       → ㉓
  own-open .................... программа открывает базу сама и на запись, мимо службы     → ㉔
  failed-by-past-journal ...... «failed без решения» — любой класс, когда-либо failed      → ㉕
  skip-any-event-kind ......... после «меру не вводим» в счёт идёт любое событие           → ㉕
  skip-failures-any-time ...... сбой ДО оценки «меру не вводим» — тоже в счёт              → ㉕
  dropped-any-measure ......... dropped смотрится у первой меры класса, а не у последней   → ㉕
  own-hand-is-silent .......... «своей рукой» считается разбором без слова о цене          → ㉖
  before-kind-counted ......... строки раньше часа шага вида цены идут в счёт N            → ㉗
  kind-hour-inclusive ......... строка ровно в час шага — ещё «до меры»                    → ㉗
  no-step-counts-all .......... база без шага вида цены — все строки в счёте N             → ㉗
  before-line-silent .......... строки «до меры» нет                                       → ㉗
Образец не нашёлся или нашёлся не один раз — «НЕ ЗАПУСТИЛАСЬ», код 2.

Итог — строкой; код 0 — все случаи пройдены и каждая поломка провалила ровно свой случай, 1 — нет, 2 — приёмка не
смогла мерить (нет программы, схемы, шага, образца поломки). Живой базы не касается: всё во временном каталоге
mezo_stand.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import re
import sqlite3
import subprocess
import sys
import traceback
from collections import namedtuple
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.dont_write_bytecode = True      # копии программы грузятся в процессе: байт-код рядом с ними не нужен

HERE = Path(__file__).resolve().parent
PACK = HERE.parent.parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале

TOOL = HERE / "measure-improve-pilot.py"
BASELINE = HERE / "measure-improve-baseline.py"        # подписи раскладки соседнего контура — у неё
SCHEMA_DIR = PACK / "schema"
MIGRATIONS = PACK / "scripts" / "migrations"
STEPS = ("20261212-improve-events", "20261213-improve-measures", "20261213-improve-outcome", "20261213-improve-cost",
         "20261219-improve-cost-kind")
COST_STEP = "20261213-improve-cost"
KIND_STEP = "20261219-improve-cost-kind"    # вид цены разбора (выпуск 19.12): строки раньше его часа — «до меры»
KIND_AT = "2026-10-01 00:00:00"             # час шага вида цены в базах приёмки: раньше всех строк журнала класса
BEFORE_KIND_AT = "2026-11-05 10:00:00"      # ㉗: час шага вида цены посреди срока пилота

SINCE = "2026-11-01 00:00:00"
END = "2026-11-15 00:00:00"
AS_OF = "2026-11-20 00:00:00"
HEADER_AS_OF = "2026-11-18 12:00:00"      # наибольший час базы шапки: updated_at карточки 1
EARLY_AS_OF = "2026-11-06 00:00:00"       # ⑱: срок не вышел
R, Q, OWNER = "ZZREDA", "ZZQUILL", "ZZOMEGA"
NEIGHBOUR_LABELS = ("события по видам", "разборы", "новые механизмы")
M7_LINE = ("  М7 накладные · — · — · программой не считается (длину стартовой сводки и время общего прогона судит "
           "приёмка bite-improve-guard; запись события — одна команда improve.py add)")
REFERENCE_LABELS = (("мер без исхода с вышедшим сроком на час замера", "past_due_undecided"),
                    ("классов без оценки старше трёх суток на час замера", "overdue_classes"),
                    ("мер без способа проверки", "methodless"),
                    ("мер с исходом failed", "failed_measures"))
NOT_OK = "НЕ выполнен"
OK = "выполнен"

# (образец, замена) — образец обязан встретиться в программе ровно один раз; второе поле — случай, который
# поломка обязана провалить, и только его
BREAKS = {
    "as-of-from-clock": (
        [('    return moment_of(latest), "data"\n',
          '    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0), "data"\n')], {"⓪"}),
    "layout-unwindowed": (
        [('    events = [e for e in data["events"] if span.holds(e["at"])]\n', '    events = list(data["events"])\n')],
        {"⓪"}),
    "m1-age-inclusive": (
        [('not m["created_at"] < limit', 'not m["created_at"] <= limit')], {"①"}),
    "m1-half-strict": (
        [("elif 2 * closed >= len(counted):", "elif 2 * closed > len(counted):")], {"②"}),
    "m1-failed-not-closed": (
        [("    closed = verified + failed\n", "    closed = verified\n")], {"②"}),
    "dropped-in-denominator": (
        [('        if m["card_status"] == "dropped":\n            dropped.append(m["card"])\n            continue\n', "")],
        {"③"}),
    "due-after-any-kind": (
        [('if m["kind"] in ("check", "tool") and m["check_due"] is not None', 'if m["check_due"] is not None')], {"③"}),
    "m2-by-current-state": (
        [('        left = left_new.get(c["key"])\n        if left is not None and left < cut:\n            continue\n',
          '        if c["state"] != "new":\n            continue\n')], {"④"}),
    "journal-after-cut-counts": (
        [("        if left is not None and left < cut:\n", "        if left is not None:\n")], {"④"}),
    "m2-three-days-inclusive": (
        [("if first is None or not first < limit:", "if first is None or not first <= limit:")], {"⑤"}),
    "m2-future-cut": (
        [("        if cut <= as_of:\n", "        if True:\n")], {"⑥"}),
    "m2-cut-strict": (
        [("        if cut <= as_of:\n", "        if cut < as_of:\n")], {"⑥"}),
    "m3-before-claim-counts": (
        [('and ev["at"] is not None and start <= ev["at"] <= e["at"]]', 'and ev["at"] is not None and ev["at"] <= e["at"]]')],
        {"⑦"}),
    "m3-claim-exclusive": (
        [('start <= ev["at"] <= e["at"]', 'start < ev["at"] <= e["at"]')], {"⑦"}),
    "m3-any-role": (
        [('if ev["card"] is None and str(ev["actor"] or "").upper() == closer\n', 'if ev["card"] is None\n')], {"⑦"}),
    "m3-any-card": (
        [('if ev["card"] is None and str(', 'if True and str(')], {"⑦"}),
    "m3-role-case-sensitive": (
        [('and str(ev["actor"] or "").upper() == closer', 'and str(ev["actor"] or "") == closer')], {"⑦"}),
    "m3-limit-strict": (
        [("elif len(said_none) * 100 <= M3_LIMIT_PERCENT * total:", "elif len(said_none) * 100 < M3_LIMIT_PERCENT * total:")],
        {"⑧"}),
    "plus-k-ignored": (
        [("            count += int(word[1:])\n", "            pass\n")], {"⑨"}),
    "repeat-closure-once": (
        [('    closures.sort(key=lambda c: (c["at"], c["event_id"]))\n',
          '    closures = list({c["card"]: c for c in closures}.values())\n'
          '    closures.sort(key=lambda c: (c["at"], c["event_id"]))\n')], {"⑨"}),
    "blank-method-counts": (
        [("if isinstance(title, str) and title.strip():", "if isinstance(title, str) and title:")], {"⑩"}),
    "m5-any-time": (
        [('and f["outcome_at"] is not None and m["created_at"] > f["outcome_at"]', 'and f["outcome_at"] is not None')],
        {"⑪"}),
    "m5-any-class": (
        [('if (f["class"] == m["class"] and f["kind"] == "text"', 'if (f["kind"] == "text"')], {"⑪"}),
    "m5-any-kind": (
        [('        if m["kind"] != "text" or m["created_at"] is None:\n', '        if m["created_at"] is None:\n')], {"⑪"}),
    "failed-line-counts-all": (
        [('"failed_measures": sum(1 for m in data["measures"] if m["outcome"] == "failed"),',
          '"failed_measures": sum(1 for m in data["measures"] if m["outcome"]),')], {"⑪"}),
    "two-rows-two-reviews": (
        [('        if row["to"] == "measured":\n            kind = "measure"\n',
          '        if row["to"] == "measured" or (row["to"] == "assessed" and row["from"] == "new"\n'
          '                                       and not note.startswith(SKIP_NOTE)):\n            kind = "measure"\n')],
        {"⑫"}),
    "skip-needs-cost": (
        [('            kind = "skip"\n', '            if row["cost"] is None:\n                continue\n'
                                        '            kind = "skip"\n')], {"⑬"}),
    "skip-never-review": (
        [('        elif row["to"] == "assessed" and note.startswith(SKIP_NOTE):\n', "        elif False:\n")], {"⑬"}),
    "incomplete-judged-by-sum": (
        [('    elif k > 0:\n        verdict = NOT_OK if total > COST_LIMIT else not_counted(f"слово о цене у {m + h} из '
          '{n}")\n', "")], {"⑭"}),
    "incomplete-big-not-counted": (
        [('NOT_OK if total > COST_LIMIT else not_counted(f"слово о цене у {m + h} из {n}")',
          'not_counted(f"слово о цене у {m + h} из {n}")')], {"⑭"}),
    "cost-limit-strict": (
        [("    elif total <= COST_LIMIT:\n", "    elif total < COST_LIMIT:\n")], {"⑮"}),
    "stop-role-inclusive": (
        [('by_source["role"] < STOP_ROLE_BELOW', 'by_source["role"] <= STOP_ROLE_BELOW')], {"⑯"}),
    "stop-tool-strict": (
        [('by_source["tool"] >= STOP_TOOL_AT_LEAST', 'by_source["tool"] > STOP_TOOL_AT_LEAST')], {"⑯"}),
    "since-exclusive": (
        [("return t is not None and self.start <= t <= self.end", "return t is not None and self.start < t <= self.end")],
        {"⑰"}),
    "end-exclusive": (
        [("return t is not None and self.start <= t <= self.end", "return t is not None and self.start <= t < self.end")],
        {"⑰"}),
    "preliminary-silent": (
        [('        say(f"срок пилота не вышел: суток прошло {elapsed} из {a.days} — исход предварительный")\n',
          "        pass\n")], {"⑱"}),
    "window-not-capped": (
        [("span = Span(since, min(nominal_to, as_of))", "span = Span(since, nominal_to)")], {"⑱"}),
    "due-from-clock": (
        [("datetime(m.check_due) <= datetime(?)", "datetime(m.check_due) <= datetime('now') AND ? IS NOT NULL")], {"⑲"}),
    "dropped-past-due-counts": (
        [(" AND b.status IS NOT 'dropped'\")", "\")")], {"⑲"}),
    "not-last-counts": (
        [('WHERE " + LAST_MEASURE_FILTER + " AND " + UNDECIDED_FILTER', 'WHERE " + UNDECIDED_FILTER')], {"⑲"}),
    "k-reference-ignores-journal": (
        [('"overdue_classes": len(overdue_at(data["classes"], left_new, as_of)),',
          '"overdue_classes": len(overdue_at(data["classes"], {}, as_of)),')], {"⑳"}),
    "k-reference-hour-later": (
        [('"overdue_classes": len(overdue_at(data["classes"], left_new, as_of)),',
          '"overdue_classes": len(overdue_at(data["classes"], left_new, as_of + dt.timedelta(hours=1))),')], {"⑳"}),
    "since-defaulted": (
        [('        if not a.since:\n            raise Refusal("не задан ключ --since: начало пилота программа не угадывает")\n',
          '        if not a.since:\n            a.since = "2026-11-01 00:00:00"\n')], {"㉑"}),
    "cost-column-optional": (
        [('"note", "cost_tokens"),', '"note"),')], {"㉑"}),
    "days-unchecked": (
        [('        if a.days < 1:\n            raise Refusal(f"--days {a.days}: срок пилота должен быть не меньше суток")\n',
          "")], {"㉑"}),
    "not-met-exits-1": (
        [("    return 0\n",
          '    return 1 if any(isinstance(v, dict) and v.get("verdict") == NOT_OK for v in metrics.values()) else 0\n')],
        {"㉒"}),
    "out-carries-clock": (
        [('            "tool": "measure-improve-pilot.py",\n',
          '            "tool": "measure-improve-pilot.py", "written_at": dt.datetime.now().isoformat(),\n')], {"㉓"}),
    "own-open": (
        [("mezo_read.connect(path, __file__)", "sqlite3.connect(path)")], {"㉔"}),
    "failed-by-past-journal": (
        [('        if c["state"] == "failed":\n', "        if key in failed_at:\n"),
         ("            if not later:\n", "            if True:\n")], {"㉕"}),
    "skip-any-event-kind": (
        [('e["kind"] in FAILURE_KINDS and e["at"] is not None', 'e["at"] is not None')], {"㉕"}),
    "skip-failures-any-time": (
        [('\n                   and e["at"] > skip_at[key] for e in', " for e in")], {"㉕"}),
    "dropped-any-measure": (
        [('        last_measure[m["class"]] = m', '        last_measure.setdefault(m["class"], m)  #')], {"㉕"}),
    "own-hand-is-silent": (
        [('    h = sum(1 for r in reviews if r["cost"] is None and r["cost_kind"] == OWN_HAND)\n', "    h = 0\n")],
        {"㉖"}),
    "before-kind-counted": (
        [('        if kind_at is None or row["at"] < kind_at:\n', "        if kind_at is None:\n")], {"㉗"}),
    "kind-hour-inclusive": (
        [('        if kind_at is None or row["at"] < kind_at:\n',
          '        if kind_at is None or row["at"] <= kind_at:\n')], {"㉗"}),
    "no-step-counts-all": (
        [('        if kind_at is None or row["at"] < kind_at:\n',
          '        if kind_at is not None and row["at"] < kind_at:\n')], {"㉗"}),
    "before-line-silent": (
        [("    say(f\"       до меры: разборов {early['reviews']} · с ценой числом {early['with_cost']} — "
          "{before_words}\")\n", "    pass\n")], {"㉗"}),
}


class Refused(Exception):
    """Приёмке мерить не по чему: код 2."""


# ═══ ПОДЛОЖЕННЫЕ БАЗЫ (всё выдумано) ═══════════════════════════════════════════════════════════════════════
class Seed:
    """Запись строк подложенной базы: карточки, способы, классы, журнал, меры, события."""

    def __init__(self, con: sqlite3.Connection):
        self.con = con
        # столбец вида цены (шаг 20261219-improve-cost-kind) есть не у всех заготовок: у «без вида цены» его нет
        self.kind_column = "cost_kind" in {row[1] for row in con.execute("PRAGMA table_info(improve_class_log)")}

    def card(self, cid: int, status: str = "open", *, updated: str = SINCE, created: str = SINCE,
             method: str | None = "способ пробы") -> None:
        self.con.execute("INSERT INTO backlog (id, role, title, status, created_by, created_at, updated_at) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?)", (cid, OWNER, f"карточка пробы {cid}", status, OWNER, created,
                                                          updated))
        if method is not None:
            self.method(cid, method)

    def method(self, cid: int, title: str) -> None:
        self.con.execute("INSERT INTO backlog_tests (backlog_id, title, method, created_by) VALUES (?, ?, 'check', ?)",
                         (cid, title, OWNER))

    def cls(self, key: str, first_at: str, state: str = "new") -> None:
        self.con.execute("INSERT INTO improve_classes (class_key, state, events_count, first_at, last_at, created_by) "
                         "VALUES (?, ?, 1, ?, ?, ?)", (key, state, first_at, first_at, OWNER))

    def log(self, key: str, at: str, frm: str | None, to: str, note: str = "проба", cost: int | None = None,
            kind: str | None = None) -> None:
        """Строка журнала класса. Вид цены — как его пишет служба: при цене числом — 'tokens', иначе — названный
        (own-hand) или пусто; у базы без столбца вида он не пишется вовсе."""
        if not self.kind_column:
            self.con.execute("INSERT INTO improve_class_log (class_key, at, actor_role, from_state, to_state, note, "
                             "cost_tokens) VALUES (?, ?, ?, ?, ?, ?, ?)", (key, at, OWNER, frm, to, note, cost))
            return
        kind = "tokens" if cost is not None else kind
        self.con.execute("INSERT INTO improve_class_log (class_key, at, actor_role, from_state, to_state, note, "
                         "cost_tokens, cost_kind) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         (key, at, OWNER, frm, to, note, cost, kind))

    def measure(self, cid: int, key: str, created: str, *, kind: str = "check", owner: str = "pack",
                due: str = "2026-12-31 00:00:00", outcome: str | None = None, outcome_at: str | None = None) -> None:
        self.con.execute("INSERT INTO improve_measures (backlog_id, class_key, layer, kind, owner, check_due, "
                         "created_at, created_by, outcome, outcome_at) VALUES (?, ?, 'cause', ?, ?, ?, ?, ?, ?, ?)",
                         (cid, key, kind, owner, due, created, OWNER, outcome, outcome_at))

    def event(self, at: str, *, actor: str = R, kind: str = "failure", source: str = "role", key: str = "probe:ev",
              card: int | None = None) -> int:
        return self.con.execute("INSERT INTO improve_events (at, actor_role, kind, source, class_key, body_md, "
                                "backlog_id) VALUES (?, ?, ?, ?, ?, 'событие пробы', ?)",
                                (at, actor, kind, source, key, card)).lastrowid

    def card_event(self, cid: int, at: str, actor: str, etype: str, to: str | None = None, body: str = "") -> None:
        self.con.execute("INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, to_status, body_md) "
                         "VALUES (?, ?, ?, ?, ?, ?)", (cid, at, actor, etype, to, body))

    def close(self, cid: int, at: str, actor: str, answer: str, status: str = "done") -> None:
        """Закрытие карточки, как его пишет служба: смена состояния и сразу за ней ответ о событиях."""
        self.card_event(cid, at, actor, "status_change", status)
        self.card_event(cid, at, actor, "events_answer", body=answer)


def yes(ids) -> str:
    """Тело ответа yes, как его пишет служба (EventsBody): не больше 20 номеров, остальные — «+K»."""
    ids = list(ids)
    return "yes " + " ".join(str(n) for n in ids[:20]) + (f" +{len(ids) - 20}" if len(ids) > 20 else "")


def hm(day: int, hour: int = 0, minute: int = 0, second: int = 0, month: int = 11) -> str:
    return f"2026-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}"


def sc_header(s: Seed) -> None:
    s.card(1, "done", updated=HEADER_AS_OF)
    s.card(2, "open", updated=hm(3, 10))
    s.card(3, "failed", updated=hm(12, 10), method=None)
    s.card(4, "open", created=hm(20, 10, month=10), updated=hm(20, 10, month=10))
    s.cls("probe:h-a", hm(24, 10, month=10), "verified")
    s.cls("probe:h-b", hm(24, 11, month=10), "measured")
    s.cls("probe:h-c", hm(24, 12, month=10), "failed")
    s.cls("probe:h-d", hm(19, 10, month=10), "measured")
    s.cls("probe:h-e", hm(4, 10), "assessed")
    s.cls("probe:h-f", hm(10, 10), "new")
    s.event(hm(2, 10), kind="failure", source="role", key="probe:h-a")
    s.event(hm(3, 10), kind="tool-gap", source="tool", key="probe:h-c")
    s.event(hm(5, 10), kind="near-miss", source="owner", key="probe:h-e")
    s.event(hm(20, 10, month=10), kind="new-task", source="contour", key="probe:h-d")     # раньше срока
    s.log("probe:h-a", hm(25, 10, month=10), "new", "assessed", "skip: пока нечего вводить", 100)
    s.log("probe:h-a", hm(2, 11), "assessed", "measured", "measure: card 1", 200)
    s.log("probe:h-a", hm(10, 10), "measured", "verified", "window · card 1")
    s.log("probe:h-b", hm(25, 11, month=10), "new", "assessed", "skip: пока нечего вводить", 100)
    s.log("probe:h-b", hm(3, 10), "assessed", "measured", "measure: card 2", 500)
    s.log("probe:h-c", hm(25, 12, month=10), "new", "assessed", "skip: пока нечего вводить")
    s.log("probe:h-c", hm(3, 11), "assessed", "measured", "measure: card 3")
    s.log("probe:h-c", hm(12, 10), "measured", "failed", "card: failed · card 3")
    s.log("probe:h-d", hm(20, 10, month=10), "new", "assessed", "measure: card 4")
    s.log("probe:h-d", hm(20, 10, month=10), "assessed", "measured", "measure: card 4", 900)
    s.log("probe:h-e", hm(6, 10), "new", "assessed", "skip: меру не вводим", 300)
    s.measure(1, "probe:h-a", hm(2, 11), kind="check", owner="pack", due=hm(9), outcome="verified",
              outcome_at=hm(10, 10))
    s.measure(2, "probe:h-b", hm(3, 10), kind="text", owner="role", due=hm(17))
    s.measure(3, "probe:h-c", hm(3, 11), kind="tool", owner="contour", due=hm(11), outcome="failed",
              outcome_at=hm(12, 10))
    s.measure(4, "probe:h-d", hm(20, 10, month=10), kind="check", owner="plugin")     # раньше срока


KNOWN_LAYOUT_EVENTS = {"total": 3, "by_kind": {"failure": 1, "tool-gap": 1, "new-task": 0, "near-miss": 1},
                       "by_source": {"role": 1, "tool": 1, "owner": 1, "contour": 0}}
KNOWN_LAYOUT_MECHANISMS = {"total": 3, "by_kind": {"text": 1, "check": 1, "tool": 1},
                           "by_owner": {"pack": 1, "contour": 1, "plugin": 0, "role": 1},
                           "by_outcome": {"verified": 1, "failed": 1, "none": 1}}


def sc_m1_age(s: Seed) -> None:
    for cid, key, created in ((11, "probe:a-7d", "2026-11-13 00:00:00"), (12, "probe:a-7d1s", "2026-11-12 23:59:59")):
        s.card(cid)
        s.cls(key, hm(12), "measured")
        s.measure(cid, key, created)


def m1_four(s: Seed, outcomes: dict) -> None:
    for n, cid in enumerate((21, 22, 23, 24)):
        key = f"probe:half-{cid}"
        s.card(cid, "done" if cid in outcomes else "open")
        s.cls(key, hm(2), "measured")
        outcome = outcomes.get(cid)
        s.measure(cid, key, hm(2, 10, n), outcome=outcome, outcome_at=hm(9) if outcome else None)


def sc_m1_half(s: Seed) -> None:
    m1_four(s, {21: "verified", 22: "failed"})


def sc_m1_less(s: Seed) -> None:
    m1_four(s, {21: "verified"})


def sc_m1_young(s: Seed) -> None:
    s.card(21)
    s.cls("probe:young", hm(13), "measured")
    s.measure(21, "probe:young", hm(14))


def sc_m1_dropped(s: Seed) -> None:
    rows = ((31, "dropped", "check", hm(25), None), (32, "open", "check", hm(25), None),
            (33, "open", "text", hm(25), None), (34, "open", "tool", hm(19), None),
            (35, "done", "check", hm(9), "verified"))
    for n, (cid, status, kind, due, outcome) in enumerate(rows):
        key = f"probe:drop-{cid}"
        s.card(cid, status)
        s.cls(key, hm(2), "measured")
        s.measure(cid, key, hm(2, 10, n), kind=kind, due=due, outcome=outcome, outcome_at=hm(9) if outcome else None)


def sc_m2_journal(s: Seed) -> None:
    s.cls("probe:j-early", hm(2), "assessed")
    s.log("probe:j-early", hm(3), "new", "assessed", "skip: проба", 100)
    s.cls("probe:j-late", hm(2), "measured")
    s.log("probe:j-late", hm(10), "new", "assessed", "measure: card 41")
    s.log("probe:j-late", hm(10), "assessed", "measured", "measure: card 41", 100)
    s.cls("probe:j-never", hm(2), "new")


def sc_m2_three(s: Seed) -> None:
    s.cls("probe:b-exact", "2026-11-05 00:00:00", "new")       # ровно трое суток до среза 2026-11-08
    s.cls("probe:b-plus", "2026-11-04 23:59:59", "new")        # на секунду больше


def sc_m2_cuts(s: Seed) -> None:
    s.cls("probe:c-old", hm(2), "new")


def sc_m3_select(s: Seed) -> None:
    for cid in (71, 72, 73, 74, 75):
        s.card(cid)
    # 71 — годное: событие ровно в час первого взятия
    s.card_event(71, hm(2, 10), R, "claim")
    e71 = s.event(hm(2, 10), actor=R)
    s.close(71, hm(2, 12), R, yes([e71]))
    # 72 — событие на секунду раньше первого взятия
    s.event(hm(3, 9, 59, 59), actor=R)
    s.card_event(72, hm(3, 10), R, "claim")
    s.close(72, hm(3, 12), R, "none")
    # 73 — событие другой роли
    s.card_event(73, hm(4, 10), R, "claim")
    s.event(hm(4, 11), actor=Q)
    s.close(73, hm(4, 12), R, "none")
    # 74 — событие с номером другой карточки
    s.card_event(74, hm(5, 10), R, "claim")
    s.event(hm(5, 11), actor=R, card=71)
    s.close(74, hm(5, 12), R, "none")
    # 75 — роль события записана строчными буквами
    s.card_event(75, hm(6, 10), R, "claim")
    e75 = s.event(hm(6, 11), actor=R.lower())
    s.close(75, hm(6, 12), R, yes([e75]))


def m3_cards(s: Seed, count: int) -> None:
    """count закрытий одной роли, по событию на каждое; первое — с ответом «не было» (none)."""
    for n in range(count):
        cid = 801 + n
        s.card(cid)
        s.card_event(cid, hm(2 + n // 4, 1 + 5 * (n % 4)), R, "claim")
        eid = s.event(hm(2 + n // 4, 1 + 5 * (n % 4), 30), actor=R)
        s.close(cid, hm(2 + n // 4, 2 + 5 * (n % 4)), R, "none" if n == 0 else yes([eid]))


def sc_m3_ten(s: Seed) -> None:
    m3_cards(s, 10)


def sc_m3_more(s: Seed) -> None:
    m3_cards(s, 9)


def sc_m3_plus(s: Seed) -> None:
    s.card(91)
    s.card(92)
    s.card_event(91, hm(2, 10), R, "claim")
    ids = [s.event(hm(2, 10, 0, n + 1), actor=R) for n in range(23)]
    s.close(91, hm(2, 11), R, yes(ids))
    s.card_event(92, hm(3, 10), R, "claim")
    e92 = s.event(hm(3, 10, 30), actor=R)
    s.close(92, hm(3, 11), R, "none")
    s.card_event(92, hm(4, 9), R, "status_change", "in_progress")
    s.close(92, hm(4, 12), R, yes([e92]), status="failed")


def sc_m4(s: Seed) -> None:
    s.card(101, method="способ пробы")
    s.card(102, method="   ")
    s.card(103, method=None)
    s.card(104, method="  ")
    s.method(104, "способ пробы")
    for cid in (101, 102, 103, 104):
        s.cls(f"probe:m4-{cid}", hm(2), "measured")
        s.measure(cid, f"probe:m4-{cid}", hm(2, 10))


def sc_m5(s: Seed) -> None:
    for cid in (111, 112, 113, 114, 115, 116):
        s.card(cid)
    s.cls("probe:t5", hm(2), "measured")
    s.cls("probe:u5", hm(2), "measured")
    s.cls("probe:v5", hm(2), "verified")
    s.measure(111, "probe:t5", hm(2, 10), kind="text", outcome="failed", outcome_at=hm(5, 10))
    s.measure(112, "probe:t5", hm(5, 9), kind="text")         # до исхода failed
    s.measure(113, "probe:t5", hm(6, 10), kind="text")        # после — вторая текстовая
    s.measure(114, "probe:t5", hm(7, 10), kind="check")       # после, но не текстовая
    s.measure(115, "probe:u5", hm(8, 10), kind="text")        # другой класс
    s.measure(116, "probe:v5", hm(2, 10), kind="check", outcome="verified", outcome_at=hm(4))


def sc_m6_two_rows(s: Seed) -> None:
    s.card(121)
    s.cls("probe:n6", hm(2), "verified")
    s.log("probe:n6", hm(3, 10), "new", "assessed", "measure: card 121")
    s.log("probe:n6", hm(3, 10), "assessed", "measured", "measure: card 121", 1000)
    s.log("probe:n6", hm(10, 10), "measured", "verified", "window · card 121")
    s.measure(121, "probe:n6", hm(3, 10), outcome="verified", outcome_at=hm(10, 10))


def sc_m6_skip(s: Seed) -> None:
    s.cls("probe:s6-free", hm(2), "assessed")
    s.log("probe:s6-free", hm(3, 10), "new", "assessed", "skip: меру не вводим")
    s.cls("probe:s6-paid", hm(2), "assessed")
    s.log("probe:s6-paid", hm(4, 10), "new", "assessed", "skip: меру не вводим", 700)


def m6_pair(s: Seed, first: int | None, second: int | None, second_kind: str | None = None) -> None:
    """Два класса, оценённых «меру не вводим» до срока и с мерой в сроке: цены второй оценки — first и second;
    second_kind — вид цены второго при пустой цене (own-hand) или пусто — слова о цене нет."""
    for n, (key, cost, kind) in enumerate((("probe:p6-1", first, None), ("probe:p6-2", second, second_kind))):
        s.cls(key, hm(20, month=10), "measured")
        s.log(key, hm(25, 10 + n, month=10), "new", "assessed", "skip: пока нечего вводить", 100)
        s.log(key, hm(3 + n, 10), "assessed", "measured", f"measure: card {131 + n}", cost, kind)


def sc_m6_part_small(s: Seed) -> None:
    m6_pair(s, 1000, None)


def sc_m6_part_big(s: Seed) -> None:
    m6_pair(s, 1_000_001, None)


def sc_m6_full_limit(s: Seed) -> None:
    m6_pair(s, 600_000, 400_000)


def sc_m6_full_over(s: Seed) -> None:
    m6_pair(s, 600_000, 400_001)


def sc_m6_own(s: Seed) -> None:
    m6_pair(s, 1000, None, "own-hand")


def sc_m6_before(s: Seed) -> None:
    """㉗: шаг вида цены применён посреди срока пилота; строки раньше его часа — «до меры». Строки — только
    assessed → measured: ни первой строки нового класса, ни «меру не вводим» здесь нет, поломки ⑫ и ⑬ сюда не
    дотягиваются."""
    s.con.execute("UPDATE schema_migrations SET applied_at = ? WHERE version = ?", (BEFORE_KIND_AT, KIND_STEP))
    for key in ("probe:b6-free", "probe:b6-paid", "probe:b6-at"):
        s.cls(key, hm(2), "measured")
    s.log("probe:b6-free", hm(4, 10), "assessed", "measured", "measure: card 141")                # до меры, без слова
    s.log("probe:b6-paid", "2026-11-05 09:59:59", "assessed", "measured", "measure: card 142", 300)  # на секунду раньше
    s.log("probe:b6-at", BEFORE_KIND_AT, "assessed", "measured", "measure: card 143", 400)       # ровно в час шага


def sc_m6_no_kind(s: Seed) -> None:
    """㉗: база без шага вида цены — разбор с ценой в сроке, но вся строка «до меры»."""
    s.cls("probe:nk6", hm(2), "measured")
    s.log("probe:nk6", hm(3, 10), "assessed", "measured", "measure: card 151", 500)


def sc_empty(s: Seed) -> None:
    s.card(1)


def stop_events(s: Seed, role: int, tool: int) -> None:
    for n in range(role):
        s.event(hm(2, 10, n), source="role")
    for n in range(tool):
        s.event(hm(3, 10, n), source="tool")
    s.event(hm(4, 10), source="owner")
    s.event(hm(4, 11), source="contour")


def sc_stop_4_20(s: Seed) -> None:
    stop_events(s, 4, 20)


def sc_stop_5_20(s: Seed) -> None:
    stop_events(s, 5, 20)


def sc_stop_4_19(s: Seed) -> None:
    stop_events(s, 4, 19)


def sc_edges(s: Seed) -> None:
    s.event("2026-10-31 23:59:59", source="role")       # на секунду раньше --since
    s.event(SINCE, source="tool")                        # ровно в --since
    s.event(END, source="owner")                         # ровно в конце срока
    s.event("2026-11-15 00:00:01", source="contour")    # на секунду позже конца


def sc_early(s: Seed) -> None:
    s.event(hm(5, 12), source="tool")                    # до часа замера ⑱
    s.event("2026-11-06 00:00:01", source="tool")       # после часа замера ⑱, но в сроке по --days


def sc_ref_due(s: Seed) -> None:
    rows = ((191, "open", "probe:r-before", "measured", "2026-11-19 23:30:00", None),
            (192, "open", "probe:r-after", "measured", "2026-11-20 00:30:00", None),
            (193, "dropped", "probe:r-dropped", "measured", hm(19), None),
            (194, "open", "probe:r-notlast", "measured", hm(19), None),
            (195, "open", "probe:r-notlast", "measured", hm(25), None),
            (196, "done", "probe:r-verified", "verified", hm(19), "verified"))
    seen = set()
    for cid, status, key, state, due, outcome in rows:
        s.card(cid, status)
        if key not in seen:
            s.cls(key, hm(2), state)
            seen.add(key)
        s.measure(cid, key, hm(10, 10), due=due, outcome=outcome, outcome_at=hm(19, 12) if outcome else None)


def sc_ref_new(s: Seed) -> None:
    s.cls("probe:k-old30", "2026-11-16 23:30:00", "new")       # старше трёх суток на 30 минут
    s.cls("probe:k-young30", "2026-11-17 00:30:00", "new")     # младше на 30 минут
    s.cls("probe:k-left", hm(10), "assessed")
    s.log("probe:k-left", hm(12), "new", "assessed", "skip: проба", 100)
    s.cls("probe:k-still", hm(10), "new")


def sc_no_live(s: Seed) -> None:
    for cid in (251, 252, 253, 254, 255, 256, 257):
        s.card(cid, "dropped" if cid in (255, 256) else "open")
    s.cls("probe:nl-f1", hm(20, month=10), "failed")
    s.log("probe:nl-f1", hm(25, month=10), "new", "assessed", "measure: card 251")
    s.log("probe:nl-f1", hm(25, month=10), "assessed", "measured", "measure: card 251", 100)
    s.log("probe:nl-f1", hm(5), "measured", "failed", "card: failed · card 251")
    s.measure(251, "probe:nl-f1", hm(25, month=10), kind="text", outcome="failed", outcome_at=hm(5))
    s.cls("probe:nl-f2", hm(20, month=10), "measured")
    s.log("probe:nl-f2", hm(25, month=10), "new", "assessed", "measure: card 252")
    s.log("probe:nl-f2", hm(25, month=10), "assessed", "measured", "measure: card 252", 100)
    s.log("probe:nl-f2", hm(5), "measured", "failed", "card: failed · card 252")
    s.log("probe:nl-f2", hm(6), "failed", "measured", "measure: card 253", 100)
    s.measure(252, "probe:nl-f2", hm(25, month=10), kind="text", outcome="failed", outcome_at=hm(5))
    s.measure(253, "probe:nl-f2", hm(6), kind="check")
    s.cls("probe:nl-s1", hm(2), "assessed")
    s.log("probe:nl-s1", hm(3), "new", "assessed", "skip: меру не вводим", 100)
    s.event(hm(4), kind="failure", key="probe:nl-s1")
    s.cls("probe:nl-s2", hm(1, 12), "assessed")
    s.log("probe:nl-s2", hm(3), "new", "assessed", "skip: меру не вводим", 100)
    s.event(hm(2), kind="failure", key="probe:nl-s2")
    s.event(hm(4), kind="near-miss", key="probe:nl-s2")
    s.cls("probe:nl-d1", hm(2), "measured")
    s.measure(254, "probe:nl-d1", hm(3))
    s.measure(255, "probe:nl-d1", hm(4))
    s.cls("probe:nl-d2", hm(2), "measured")
    s.measure(256, "probe:nl-d2", hm(3))
    s.measure(257, "probe:nl-d2", hm(4))


SCENARIOS = {
    "header": sc_header, "m1-age": sc_m1_age, "m1-half": sc_m1_half, "m1-less": sc_m1_less,
    "m1-young": sc_m1_young, "m1-dropped": sc_m1_dropped, "m2-journal": sc_m2_journal, "m2-three": sc_m2_three,
    "m2-cuts": sc_m2_cuts, "m3-select": sc_m3_select, "m3-ten": sc_m3_ten, "m3-more": sc_m3_more,
    "m3-plus": sc_m3_plus, "m4": sc_m4, "m5": sc_m5, "m6-two-rows": sc_m6_two_rows, "m6-skip": sc_m6_skip,
    "m6-part-small": sc_m6_part_small, "m6-part-big": sc_m6_part_big, "m6-full-limit": sc_m6_full_limit,
    "m6-full-over": sc_m6_full_over, "m6-own": sc_m6_own, "m6-before": sc_m6_before, "empty": sc_empty,
    "stop-4-20": sc_stop_4_20, "stop-5-20": sc_stop_5_20,
    "stop-4-19": sc_stop_4_19, "edges": sc_edges, "early": sc_early, "ref-due": sc_ref_due, "ref-new": sc_ref_new,
    "no-live": sc_no_live,
}

STD = ["--since", SINCE, "--as-of", AS_OF]
# прогон → (база, ключи после --db); база None — без --db; "no-cost" — база без шага цены; "no-kind" — база без шага
# вида цены; "missing" — файла нет
RUNS = {
    "header": ("header", ["--since", SINCE]),
    "repeat-1": ("header", ["--since", SINCE, "--as-of", HEADER_AS_OF]),
    "repeat-2": ("header", ["--since", SINCE, "--as-of", HEADER_AS_OF]),
    "m1-age": ("m1-age", STD), "m1-half": ("m1-half", STD), "m1-less": ("m1-less", STD),
    "m1-young": ("m1-young", STD), "m1-dropped": ("m1-dropped", STD),
    "m2-journal": ("m2-journal", STD), "m2-three": ("m2-three", STD),
    "m2-cut-reached": ("m2-cuts", ["--since", SINCE, "--as-of", "2026-11-08 00:00:00"]),
    "m2-cut-not": ("m2-cuts", ["--since", SINCE, "--as-of", "2026-11-07 23:59:59"]),
    "m3-select": ("m3-select", STD), "m3-ten": ("m3-ten", STD), "m3-more": ("m3-more", STD),
    "m3-plus": ("m3-plus", STD), "m4": ("m4", STD), "m5": ("m5", STD),
    "m6-two-rows": ("m6-two-rows", STD), "m6-skip": ("m6-skip", STD), "m6-part-small": ("m6-part-small", STD),
    "m6-part-big": ("m6-part-big", STD), "m6-full-limit": ("m6-full-limit", STD),
    "m6-full-over": ("m6-full-over", STD), "m6-none": ("empty", STD), "m6-own": ("m6-own", STD),
    "m6-before": ("m6-before", STD), "m6-no-kind": ("no-kind", STD),
    "stop-4-20": ("stop-4-20", STD), "stop-5-20": ("stop-5-20", STD), "stop-4-19": ("stop-4-19", STD),
    "edges": ("edges", STD), "early": ("early", ["--since", SINCE, "--as-of", EARLY_AS_OF]),
    "ref-due": ("ref-due", STD), "ref-new": ("ref-new", STD), "no-live": ("no-live", STD),
    "no-since": ("empty", ["--as-of", AS_OF]),
    "no-db": (None, STD),
    "no-file": ("missing", STD),
    "days-zero": ("empty", STD + ["--days", "0"]),
    "no-cost": ("no-cost", STD),
}
REFUSAL_RUNS = {"no-since": "--since", "no-db": "--db", "no-file": "файла базы нет", "days-zero": "--days",
                "no-cost": "cost_tokens"}

Ran = namedtuple("Ran", "code text data out")


# ═══ СБОРКА БАЗ ════════════════════════════════════════════════════════════════════════════════════════════
def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def latest_schema() -> Path:
    found = sorted(SCHEMA_DIR.glob("mezosync_v*.sql"),
                   key=lambda p: int("".join(ch for ch in p.stem.split("_v")[-1] if ch.isdigit()) or 0))
    if not found:
        raise Refused(f"в {SCHEMA_DIR} нет ни одного mezosync_v*.sql — базу строить не из чего")
    return found[-1]


def build_templates(folder: Path, stand: Path) -> tuple[Path, Path, Path]:
    """Три заготовки: схема пакета и пять шагов механизма (full; час шага вида цены — KIND_AT), та же без шага цены
    (no-cost) и та же без шага вида цены (no-kind)."""
    folder.mkdir(parents=True)
    full, no_cost, no_kind = folder / "full.db", folder / "no-cost.db", folder / "no-kind.db"
    con = sqlite3.connect(str(full))
    try:
        con.executescript(latest_schema().read_text(encoding="utf-8"))
        con.commit()
    finally:
        con.close()
    for step in STEPS:
        script = MIGRATIONS / f"{step}.py"
        if not script.is_file():
            raise Refused(f"нет шага схемы {script.relative_to(PACK).as_posix()}")
        if step == COST_STEP:
            no_cost.write_bytes(full.read_bytes())
        if step == KIND_STEP:
            no_kind.write_bytes(full.read_bytes())
        r = subprocess.run([sys.executable, str(script), "--db", str(full)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120,
                           env=mezo_stand.stand_env(stand, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1"))
        if r.returncode != 0:
            last = ((r.stderr or r.stdout).strip().splitlines() or ["—"])[-1]
            raise Refused(f"шаг {step} на своей базе ответил кодом {r.returncode}: {last[:200]}")
    con = sqlite3.connect(str(full))
    try:
        have = {row[1] for row in con.execute("PRAGMA table_info(improve_class_log)")}
        # шаг записал себя часом прогона приёмки; в базах случаев его час — KIND_AT, раньше всех строк журнала класса
        moved = con.execute("UPDATE schema_migrations SET applied_at = ? WHERE version = ?",
                            (KIND_AT, KIND_STEP)).rowcount
        con.commit()
    finally:
        con.close()
    if "cost_tokens" not in have:
        raise Refused("после шагов у improve_class_log нет столбца cost_tokens — шаг цены не применился")
    if "cost_kind" not in have or moved != 1:
        raise Refused(f"после шагов у improve_class_log нет столбца cost_kind или строки шага {KIND_STEP} в журнале "
                      "схемы — шаг вида цены не применился")
    return full, no_cost, no_kind


def build_dbs(folder: Path, stand: Path) -> dict:
    full, no_cost, no_kind = build_templates(folder / "templates", stand)
    dbs = {}
    fixtures = folder / "fixtures"
    fixtures.mkdir()
    for name, fill in SCENARIOS.items():
        path = fixtures / f"{name}.db"
        path.write_bytes(full.read_bytes())
        con = sqlite3.connect(str(path))
        try:
            fill(Seed(con))
            con.commit()
        finally:
            con.close()
        dbs[name] = path
    nc = fixtures / "no-cost.db"
    nc.write_bytes(no_cost.read_bytes())
    con = sqlite3.connect(str(nc))
    try:
        Seed(con).card(1)
        con.commit()
    finally:
        con.close()
    dbs["no-cost"] = nc
    nk = fixtures / "no-kind.db"
    nk.write_bytes(no_kind.read_bytes())
    con = sqlite3.connect(str(nk))
    try:
        sc_m6_no_kind(Seed(con))
        con.commit()
    finally:
        con.close()
    dbs["no-kind"] = nk
    dbs["missing"] = fixtures / "missing.db"
    return dbs


def build_wal_twin(db: Path, folder: Path) -> Path:
    """Двойник копии в режиме WAL: рядом пустой -wal и -shm — так выглядит копия, снятая при открытом соединении.
    Строки те же: запись в журнал — только номер user_version, его программа не читает."""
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
    return {p.name: "есть" if p.name.endswith("-shm") else sha256(p) for p in sorted(folder.iterdir()) if p.is_file()}


# ═══ ПРОГОН ════════════════════════════════════════════════════════════════════════════════════════════════
def load_program(path: Path, tag: str):
    spec = importlib.util.spec_from_file_location(f"measure_improve_pilot_{tag}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def call(mod, argv: list) -> tuple[int, str]:
    """Программа в том же процессе: main(argv), вывод перехвачен; исключение — код 1 и его след в тексте."""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            code = mod.main([str(x) for x in argv])
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
    except Exception:          # noqa: BLE001 — упавшая поломка — это исход прогона, а не отказ приёмки
        buf.write(traceback.format_exc())
        code = 1
    return code, buf.getvalue()


def spawn(tool: Path, argv: list, stand: Path) -> tuple[int, str]:
    r = subprocess.run([sys.executable, str(tool), *map(str, argv)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=300,
                       env=mezo_stand.stand_env(stand, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1"))
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def argv_of(run: str, dbs: dict, out: Path) -> list:
    db, keys = RUNS[run]
    return (["--db", dbs[db]] if db else []) + keys + ["--out", out]


def dig(data, *path):
    for key in path:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def words(got, want) -> str:
    if got == want:
        return "сходится"
    return f"получено {got!r}"[:400] + f" · ждали {want!r}"[:300]


def has_line(text: str, line: str) -> bool:
    return line in text.splitlines()


# ═══ СЛУЧАИ ════════════════════════════════════════════════════════════════════════════════════════════════
def baseline_labels() -> list[str]:
    text = BASELINE.read_text(encoding="utf-8") if BASELINE.is_file() else ""
    m = re.search(r"NEIGHBOUR_ROWS\s*=\s*\((.*?)\)\n", text, re.S)
    return re.findall(r'"([^"]+)"', m.group(1)) if m else []


def case_header(rs: dict, dbs: dict) -> tuple:
    r = rs["header"]
    d = r.data or {}
    notes, ok = [], True
    db = dbs["header"]
    sha = sha256(db)
    got = {"as_of": d.get("as_of"), "as_of_source": d.get("as_of_source"), "since": d.get("since"),
           "days": d.get("days"), "window": d.get("window"), "sha256": dig(d, "db", "sha256"),
           "size": dig(d, "db", "size_bytes")}
    want = {"as_of": HEADER_AS_OF, "as_of_source": "data", "since": SINCE, "days": 14,
            "window": {"from": SINCE, "to": END, "nominal_to": END, "complete": True, "elapsed_days": 17},
            "sha256": sha, "size": db.stat().st_size}
    ok &= got == want
    notes.append(f"час замера и срок: {words(got, want)}")
    lines = (f"  база ............ {db.resolve()}", f"  размер .......... {db.stat().st_size} байт · SHA-256 {sha}",
             f"  начало пилота ... {SINCE} UTC — задано ключом --since",
             f"  час замера ...... {HEADER_AS_OF} UTC — наибольший час в базе (backlog_events.at, backlog.updated_at "
             "и часы таблиц механизма)",
             f"  срок пилота ..... 14 суток: с {SINCE} по {END} UTC (обе границы включительно)")
    missing = [ln.strip()[:40] for ln in lines if not has_line(r.text, ln)]
    ok &= not missing and "срок пилота не вышел" not in r.text
    notes.append("строки шапки " + ("все на месте" if not missing else "НЕТ: " + "; ".join(missing))
                 + ("" if "срок пилота не вышел" not in r.text else " · лишняя строка «срок пилота не вышел»"))
    layout = d.get("neighbour_layout") or {}
    events_ok = layout.get("events") == KNOWN_LAYOUT_EVENTS
    mech_ok = layout.get("mechanisms") == KNOWN_LAYOUT_MECHANISMS
    m6 = dig(d, "metrics", "M6") or {}
    reviews_want = {k: m6.get(k) for k in ("with_measure", "skip", "with_cost", "own_hand", "without_word", "tokens")}
    reviews_want["total"] = m6.get("reviews")
    reviews_want["before_kind"] = dig(m6, "before_kind", "reviews")
    reviews_ok = layout.get("reviews") == reviews_want and m6.get("reviews") is not None
    ok &= events_ok and mech_ok and reviews_ok
    notes.append(f"события: {words(layout.get('events'), KNOWN_LAYOUT_EVENTS)} · меры: "
                 f"{words(layout.get('mechanisms'), KNOWN_LAYOUT_MECHANISMS)} · «разборы» с М6: "
                 f"{words(layout.get('reviews'), reviews_want)}")
    base = baseline_labels()
    at = [r.text.find(f"  {label} ") for label in NEIGHBOUR_LABELS]
    labels_ok = all(label in base for label in NEIGHBOUR_LABELS) and all(x >= 0 for x in at) and at == sorted(at)
    ok &= labels_ok
    notes.append(f"подписи раскладки у программы этапа 0 {'есть' if all(lb in base for lb in NEIGHBOUR_LABELS) else 'НЕТ'}"
                 f", по порядку {'да' if labels_ok else 'НЕТ'}")
    m7_ok = has_line(r.text, M7_LINE) and dig(d, "metrics", "M7", "verdict") == M7_LINE.split(" · ")[-1]
    ok &= m7_ok
    notes.append(f"строка М7 {'дословно' if m7_ok else 'НЕ та'}")
    ref = d.get("reference") or {}
    positions, ref_bad = [], []
    for label, key in REFERENCE_LABELS:
        found = [i for i, ln in enumerate(r.text.splitlines()) if re.fullmatch(rf"{re.escape(label)}: (\d+)", ln)]
        if len(found) != 1 or r.text.splitlines()[found[0]] != f"{label}: {ref.get(key)}":
            ref_bad.append(label)
        positions.append(found[0] if found else -1)
    order = ["📏 МЕРКИ ПИЛОТА", "═══ РАСКЛАДКА", "  М1 ", "  М2 ", "  М3 ", "  М4 ", "  М5 ", "  М6 ", "  М7 ",
             "  правило остановки", "═══ СПРАВОЧНЫЕ СТРОКИ", "═══ КЛАССЫ БЕЗ ЖИВОГО РЕШЕНИЯ"]
    spots = [r.text.find(x) for x in order]
    order_ok = all(x >= 0 for x in spots) and spots == sorted(spots) and positions == sorted(positions)
    ok &= not ref_bad and order_ok
    notes.append("справочные строки " + ("на месте, числа как в JSON" if not ref_bad else "НЕ те: " + "; ".join(ref_bad))
                 + f" · порядок разделов {'верен' if order_ok else 'НЕ верен'}")
    return ok, " · ".join(notes)


def case_m1_age(rs: dict) -> tuple:
    m1 = dig(rs["m1-age"].data, "metrics", "M1") or {}
    got = {"denominator": m1.get("denominator"), "cards": m1.get("cards"), "older_than": m1.get("older_than")}
    want = {"denominator": 1, "cards": [12], "older_than": "2026-11-13 00:00:00"}
    return got == want, f"ровно 7 суток (карточка 11) и 7 суток + 1 с (карточка 12): {words(got, want)}"


def case_m1_half(rs: dict) -> tuple:
    def pick(run):
        m1 = dig(rs[run].data, "metrics", "M1") or {}
        return {k: m1.get(k) for k in ("closed", "denominator", "verified", "failed", "verdict")}
    want = {"m1-half": {"closed": 2, "denominator": 4, "verified": 1, "failed": 1, "verdict": OK},
            "m1-less": {"closed": 1, "denominator": 4, "verified": 1, "failed": 0, "verdict": NOT_OK},
            "m1-young": {"closed": 0, "denominator": 0, "verified": 0, "failed": 0,
                         "verdict": "программой не считается (мер старше 7 суток нет)"}}
    got = {run: pick(run) for run in want}
    line = "  М1 доля мер, закрытых по доказательству · 2 из 4 (verified 1 · failed 1) · не меньше половины · выполнен"
    line_ok = has_line(rs["m1-half"].text, line)
    notes = [f"{run}: {words(got[run], want[run])}" for run in want]
    notes.append(f"строка М1 {'дословно' if line_ok else 'НЕ та'}")
    return got == want and line_ok, " · ".join(notes)


def case_m1_dropped(rs: dict) -> tuple:
    m1 = dig(rs["m1-dropped"].data, "metrics", "M1") or {}
    got = {k: m1.get(k) for k in ("denominator", "dropped", "dropped_cards", "undecided", "due_after_as_of",
                                  "due_after_cards")}
    want = {"denominator": 4, "dropped": 1, "dropped_cards": [31], "undecided": 3, "due_after_as_of": 1,
            "due_after_cards": [32]}
    return got == want, words(got, want)


def m2_of(run: Ran) -> dict:
    m2 = dig(run.data, "metrics", "M2") or {}
    return {"cuts": [(c.get("week"), c.get("at"), c.get("classes")) for c in m2.get("cuts") or []],
            "verdict": m2.get("verdict")}


def case_m2_journal(rs: dict) -> tuple:
    got = m2_of(rs["m2-journal"])
    want = {"cuts": [(1, "2026-11-08 00:00:00", ["probe:j-late", "probe:j-never"]),
                     (2, "2026-11-15 00:00:00", ["probe:j-never"])], "verdict": NOT_OK}
    return got == want, f"оценён после среза первой недели (j-late): {words(got, want)}"


def case_m2_three(rs: dict) -> tuple:
    got = m2_of(rs["m2-three"])
    want = {"cuts": [(1, "2026-11-08 00:00:00", ["probe:b-plus"]),
                     (2, "2026-11-15 00:00:00", ["probe:b-exact", "probe:b-plus"])], "verdict": NOT_OK}
    return got == want, f"ровно трое суток (b-exact) и на секунду больше (b-plus): {words(got, want)}"


def case_m2_cuts(rs: dict) -> tuple:
    reached, not_yet = rs["m2-cut-reached"], rs["m2-cut-not"]
    got = {"reached": m2_of(reached), "not": m2_of(not_yet)}
    want = {"reached": {"cuts": [(1, "2026-11-08 00:00:00", ["probe:c-old"])], "verdict": NOT_OK},
            "not": {"cuts": [], "verdict": "программой не считается (первая неделя не вышла)"}}
    printed = (has_line(reached.text, "       срез недели 1 (2026-11-08 00:00:00 UTC): 1 — probe:c-old")
               and "срез недели 2" not in reached.text and "срез недели" not in not_yet.text)
    return got == want and printed, (f"час замера ровно на срезе и на секунду раньше: {words(got, want)} · печать "
                                     f"срезов {'верна' if printed else 'НЕ верна'}")


def m3_of(run: Ran) -> dict:
    m3 = dig(run.data, "metrics", "M3") or {}
    return m3


def case_m3_select(rs: dict) -> tuple:
    m3 = m3_of(rs["m3-select"])
    got = {"cards": [c.get("card") for c in m3.get("closures") or []], "none": m3.get("none"),
           "verdict": m3.get("verdict")}
    want = {"cards": [71, 75], "none": 0, "verdict": OK}
    return got == want, (f"72 — событие раньше взятия, 73 — другой роли, 74 — с номером карточки 71, 75 — роль "
                         f"строчными: {words(got, want)}")


def case_m3_limit(rs: dict) -> tuple:
    def pick(run):
        m3 = m3_of(rs[run])
        return {"denominator": m3.get("denominator"), "none": m3.get("none"), "none_cards": m3.get("none_cards"),
                "verdict": m3.get("verdict")}
    want = {"m3-ten": {"denominator": 10, "none": 1, "none_cards": [801], "verdict": OK},
            "m3-more": {"denominator": 9, "none": 1, "none_cards": [801], "verdict": NOT_OK}}
    got = {run: pick(run) for run in want}
    line_ok = has_line(rs["m3-ten"].text, "  М3 доля ответов «не было» · 1 из 10 (10 %) · не больше 10 % · выполнен")
    notes = [f"{run}: {words(got[run], want[run])}" for run in want]
    notes.append(f"строка М3 {'дословно' if line_ok else 'НЕ та'}")
    return got == want and line_ok, " · ".join(notes)


def case_m3_plus(rs: dict) -> tuple:
    m3 = m3_of(rs["m3-plus"])
    got = {"rows": [(c.get("card"), c.get("status"), c.get("answer"), c.get("answer_events"))
                    for c in m3.get("closures") or []], "yes_events": m3.get("yes_events"),
           "denominator": m3.get("denominator")}
    want = {"rows": [(91, "done", "yes", 23), (92, "done", "none", 0), (92, "failed", "yes", 1)], "yes_events": 24,
            "denominator": 3}
    return got == want, f"«+3» и повторное закрытие карточки 92: {words(got, want)}"


def case_m4(rs: dict) -> tuple:
    r = rs["m4"]
    m4 = dig(r.data, "metrics", "M4") or {}
    got = {"value": m4.get("value"), "cards": m4.get("cards"), "reference": dig(r.data, "reference", "methodless"),
           "line": has_line(r.text, "мер без способа проверки: 2")}
    want = {"value": 2, "cards": [102, 103], "reference": 2, "line": True}
    return got == want, f"102 — пробелы, 103 — без строки, 104 — пустая и непустая: {words(got, want)}"


def case_m5(rs: dict) -> tuple:
    r = rs["m5"]
    m5 = dig(r.data, "metrics", "M5") or {}
    got = {"value": m5.get("value"), "cards": m5.get("cards"), "failed": dig(r.data, "reference", "failed_measures"),
           "line": has_line(r.text, "мер с исходом failed: 1")}
    want = {"value": 1, "cards": [113], "failed": 1, "line": True}
    return got == want, (f"112 — до исхода, 113 — после, 114 — check, 115 — другой класс: {words(got, want)}")


def m6_of(run: Ran) -> dict:
    m6 = dig(run.data, "metrics", "M6") or {}
    return {k: m6.get(k) for k in ("reviews", "with_cost", "own_hand", "without_word", "tokens", "verdict")}


def m6_want(n: int, m: int, h: int, k: int, t: int, verdict: str | None) -> dict:
    return {"reviews": n, "with_cost": m, "own_hand": h, "without_word": k, "tokens": t, "verdict": verdict}


def m6_line(n: int, m: int, h: int, k: int, t: int, verdict: str) -> str:
    return (f"  М6 цена разборов · разборов {n} · цена числом {m} · своей рукой {h} · без слова о цене {k} · сумма {t} "
            f"tokens помощников · не больше 1 000 000 tokens · {verdict}")


def case_m6_two_rows(rs: dict) -> tuple:
    got = m6_of(rs["m6-two-rows"])
    want = m6_want(1, 1, 0, 0, 1000, OK)
    return got == want, f"оценка нового класса с мерой — две строки журнала: {words(got, want)}"


def case_m6_skip(rs: dict) -> tuple:
    # только счёт: исход у разбора без слова — «не считается», его судит ⑭, а не этот случай
    got = m6_of(rs["m6-skip"])
    got.pop("verdict")
    got["skip"] = dig(rs["m6-skip"].data, "metrics", "M6", "skip")
    want = m6_want(2, 1, 0, 1, 700, None)
    want.pop("verdict")
    want["skip"] = 2
    return got == want, f"«меру не вводим» без слова о цене и с ценой 700: {words(got, want)}"


def case_m6_partial(rs: dict) -> tuple:
    want = {"m6-part-small": m6_want(2, 1, 0, 1, 1000, "программой не считается (слово о цене у 1 из 2)"),
            "m6-part-big": m6_want(2, 1, 0, 1, 1_000_001, NOT_OK)}
    got = {run: m6_of(rs[run]) for run in want}
    line_ok = has_line(rs["m6-part-small"].text,
                       m6_line(2, 1, 0, 1, 1000, "программой не считается (слово о цене у 1 из 2)"))
    notes = [f"{run}: {words(got[run], want[run])}" for run in want]
    notes.append(f"строка М6 {'дословно' if line_ok else 'НЕ та'}")
    return got == want and line_ok, " · ".join(notes)


def case_m6_full(rs: dict) -> tuple:
    want = {"m6-full-limit": m6_want(2, 2, 0, 0, 1_000_000, OK),
            "m6-full-over": m6_want(2, 2, 0, 0, 1_000_001, NOT_OK),
            "m6-none": m6_want(0, 0, 0, 0, 0, "программой не считается (разборов нет)")}
    got = {run: m6_of(rs[run]) for run in want}
    return got == want, " · ".join(f"{run}: {words(got[run], want[run])}" for run in want)


def case_m6_own(rs: dict) -> tuple:
    got = m6_of(rs["m6-own"])
    want = m6_want(2, 1, 1, 0, 1000, OK)
    line_ok = has_line(rs["m6-own"].text, m6_line(2, 1, 1, 0, 1000, OK))
    return got == want and line_ok, (f"разбор с ценой 1000 и разбор своей рукой: {words(got, want)} · строка М6 "
                                     f"{'дословно' if line_ok else 'НЕ та'}")


def case_m6_before(rs: dict) -> tuple:
    def pick(run):
        m6 = dig(rs[run].data, "metrics", "M6") or {}
        return {**m6_of(rs[run]), "before_kind": m6.get("before_kind"), "kind_step_at": m6.get("kind_step_at")}
    want = {"m6-before": {**m6_want(1, 1, 0, 0, 400, OK), "before_kind": {"reviews": 2, "with_cost": 1},
                          "kind_step_at": BEFORE_KIND_AT},
            "m6-no-kind": {**m6_want(0, 0, 0, 0, 0, "программой не считается (разборов нет)"),
                           "before_kind": {"reviews": 1, "with_cost": 1}, "kind_step_at": None}}
    got = {run: pick(run) for run in want}
    lines = {"m6-before": (f"       до меры: разборов 2 · с ценой числом 1 — строки раньше шага {KIND_STEP} "
                           f"({BEFORE_KIND_AT} UTC), в счёт выше не входят"),
             "m6-no-kind": f"       до меры: разборов 1 · с ценой числом 1 — шаг {KIND_STEP} не применён: все строки до меры"}
    lines_ok = {run: has_line(rs[run].text, line) for run, line in lines.items()}
    notes = [f"{run}: {words(got[run], want[run])}" for run in want]
    notes.append("строка «до меры» " + ", ".join(f"{run} {'дословно' if ok else 'НЕ та'}" for run, ok in lines_ok.items()))
    return got == want and all(lines_ok.values()), " · ".join(notes)


def case_stop(rs: dict) -> tuple:
    want = {"stop-4-20": "сработало", "stop-5-20": "не сработало", "stop-4-19": "не сработало"}
    got = {run: dig(rs[run].data, "metrics", "stop", "verdict") for run in want}
    sources = {run: dig(rs[run].data, "metrics", "stop", "by_source") for run in want}
    sources_want = {"stop-4-20": {"role": 4, "tool": 20, "owner": 1, "contour": 1},
                    "stop-5-20": {"role": 5, "tool": 20, "owner": 1, "contour": 1},
                    "stop-4-19": {"role": 4, "tool": 19, "owner": 1, "contour": 1}}
    return got == want and sources == sources_want, f"исходы: {words(got, want)} · счёт: {words(sources, sources_want)}"


def case_edges(rs: dict) -> tuple:
    got = dig(rs["edges"].data, "metrics", "stop", "by_source")
    want = {"role": 0, "tool": 1, "owner": 1, "contour": 0}
    return got == want, (f"role — на секунду раньше --since, tool — ровно в --since, owner — ровно в конце, contour — "
                         f"на секунду позже: {words(got, want)}")


def case_early(rs: dict) -> tuple:
    early, done = rs["early"], rs["edges"]
    got = {"window": dig(early.data, "window"), "tool": dig(early.data, "metrics", "stop", "by_source", "tool"),
           "line": has_line(early.text, "срок пилота не вышел: суток прошло 5 из 14 — исход предварительный"),
           "complete_silent": "срок пилота не вышел" not in done.text and dig(done.data, "window", "complete") is True}
    want = {"window": {"from": SINCE, "to": EARLY_AS_OF, "nominal_to": END, "complete": False, "elapsed_days": 5},
            "tool": 1, "line": True, "complete_silent": True}
    return got == want, words(got, want)


def case_ref_due(rs: dict) -> tuple:
    r = rs["ref-due"]
    got = {"json": dig(r.data, "reference", "past_due_undecided"),
           "line": has_line(r.text, "мер без исхода с вышедшим сроком на час замера: 1")}
    want = {"json": 1, "line": True}
    return got == want, (f"срок за 30 минут до (191) и через 30 минут после (192), dropped (193), не последняя (194), с "
                         f"исходом (196): {words(got, want)}")


def case_ref_new(rs: dict) -> tuple:
    r = rs["ref-new"]
    got = {"json": dig(r.data, "reference", "overdue_classes"),
           "line": has_line(r.text, "классов без оценки старше трёх суток на час замера: 2")}
    want = {"json": 2, "line": True}
    return got == want, f"старше на 30 минут, младше на 30 минут, вышел из new, остался новым: {words(got, want)}"


def case_refusals(rs: dict) -> tuple:
    bad = []
    for run, word in REFUSAL_RUNS.items():
        r = rs[run]
        if not (r.code == 2 and "⛔ ОТКАЗ СЧИТАТЬ:" in r.text and word in r.text and not r.out.exists()):
            bad.append(f"{run}: код {r.code}, слово «{word}» {'есть' if word in r.text else 'НЕТ'}, файл --out "
                       f"{'ЕСТЬ' if r.out.exists() else 'нет'}")
    return not bad, ("все пять — код 2, строка отказа, файла --out нет" if not bad else "; ".join(bad))


def case_exit_codes(rs: dict, spawned: tuple) -> tuple:
    nonzero = [f"{run} {r.code}" for run, r in rs.items() if run not in REFUSAL_RUNS and r.code != 0]
    code, text = spawned
    verdict = dig(rs["m1-less"].data, "metrics", "M1", "verdict")
    proc_ok = code == 0 and "  М1 доля мер" in text and NOT_OK in text
    ok = not nonzero and proc_ok and verdict == NOT_OK
    return ok, (f"прогонов со счётом с кодом не 0: {', '.join(nonzero) or 'нет'} · М1 «{verdict}» · отдельным "
                f"процессом — код {code}")


def case_repeat(rs: dict) -> tuple:
    a, b = rs["repeat-1"].out, rs["repeat-2"].out
    same = a.is_file() and b.is_file() and a.read_bytes() == b.read_bytes()
    return same, ("файлы --out двух прогонов совпали байт в байт" if same else "файлы --out РАЗНЫЕ (или их нет)")


def case_untouched(before: dict, after: dict, listing: tuple, twin: tuple, rs: dict) -> tuple:
    changed = sorted(name for name in before if before[name] != after.get(name))
    twin_before, twin_after, twin_data = twin
    keys = ("metrics", "reference", "neighbour_layout", "no_live_decision")
    same_numbers = twin_data is not None and all(twin_data.get(k) == (rs["repeat-1"].data or {}).get(k) for k in keys)
    ok = not changed and listing[0] == listing[1] and twin_before == twin_after and same_numbers
    return ok, (f"баз изменилось: {', '.join(changed) or 'ни одной'} · состав каталога "
                f"{'тот же' if listing[0] == listing[1] else 'ДРУГОЙ'} · копия WAL (база, -wal, -shm): "
                f"{'файл и -wal байт в байт, состав каталога тот же' if twin_before == twin_after else 'ИЗМЕНИЛАСЬ'}, числа "
                f"{'те же' if same_numbers else 'ДРУГИЕ'}")


def case_no_live(rs: dict) -> tuple:
    got = dig(rs["no-live"].data, "no_live_decision")
    want = {"failed_without_next": ["probe:nl-f1"], "skip_with_failures_after": ["probe:nl-s1"],
            "last_measure_dropped": ["probe:nl-d1"]}
    return got == want, words(got, want)


CASE_NAMES = {
    "⓪": "шапка, час замера из базы, раскладка соседнего контура (подписи этапа 0), строка М7, справочные строки",
    "①": "М1: мера ровно 7 суток — не в знаменателе, 7 суток и 1 секунда — в знаменателе",
    "②": "М1: ровно половина — выполнен, на одну меньше — НЕ выполнен; мер старше 7 суток нет — не считается",
    "③": "М1: карточка dropped вне знаменателя; «check/tool со сроком после часа замера» — только check и tool",
    "④": "М2 по журналу: класс, оценённый после среза, на срезе в счёте",
    "⑤": "М2: ровно трое суток до среза — не в счёте, на секунду больше — в счёте",
    "⑥": "М2: срез ровно в час замера напечатан, не наступивший — нет; ни одного среза — не считается",
    "⑦": "М3: событие раньше взятия, другой роли, с номером другой карточки — не в счёте; ровно в час взятия — в счёте",
    "⑧": "М3: ровно 10 % — выполнен, чуть больше — НЕ выполнен; карточка «не было» названа",
    "⑨": "М3: «yes n1 … n20 +3» — 23 события; повторное закрытие — отдельная строка",
    "⑩": "М4: способ из одних пробелов — способа нет; справочная строка — то же число",
    "⑪": "М5: текстовая мера после исхода failed текстовой — в счёте, до исхода, другой вид, другой класс — нет",
    "⑫": "М6: оценка нового класса с мерой — две строки журнала, один разбор, сумма 1000",
    "⑬": "М6: «меру не вводим» — разбор и без слова о цене, и с ценой",
    "⑭": "М6: слово о цене не у всех — не считается, а при сумме больше 1 000 000 — НЕ выполнен",
    "⑮": "М6: слово у всех, сумма ровно 1 000 000 — выполнен, 1 000 001 — НЕ выполнен; разборов нет — не считается",
    "⑯": "правило остановки: 4 и 20 — сработало; 5 и 20, 4 и 19 — не сработало",
    "⑰": "края срока: секунда до --since — вне, ровно --since — в сроке; ровно конец — в сроке, секунда после — вне",
    "⑱": "срок не вышел: строка «исход предварительный», конец срока — час замера; при вышедшем сроке строки нет",
    "⑲": "справочное M: срок за 30 минут до часа замера — в счёте, через 30 минут — нет; dropped, не последняя — нет",
    "⑳": "справочное K: старше трёх суток на 30 минут — в счёте, младше — нет; вышедший из new — нет",
    "㉑": "отказ считать — код 2: без --since, без --db, нет файла, --days 0, нет столбца цены",
    "㉒": "код 0 при исходе «НЕ выполнен» — и в процессе, и отдельным процессом",
    "㉓": "повторный прогон — тот же файл --out байт в байт",
    "㉔": "базы не изменились (отпечаток до и после); копия WAL — файл и -wal байт в байт, числа те же",
    "㉕": "классы без живого решения: failed без следующей меры, сбой после «меру не вводим», dropped у последней меры",
    "㉖": "М6: разбор своей рукой — слово о цене есть (H), не число; K = 0 — выполнен",
    "㉗": "М6: строки раньше часа шага вида цены — «до меры», ровно в час — в счёте; без шага — все «до меры»",
}


def judge(tool: Path, mod, work: Path, dbs: dict, stand: Path) -> dict:
    work.mkdir(parents=True)
    fixtures = dbs["header"].parent
    before = {name: sha256(p) for name, p in dbs.items() if p.is_file()}
    listing_before = sorted(p.name for p in fixtures.iterdir())
    rs = {}
    for run in RUNS:
        out = work / f"{run}.json"
        code, text = call(mod, argv_of(run, dbs, out))
        rs[run] = Ran(code, text, load(out) if out.is_file() else None, out)
    spawned = spawn(tool, argv_of("m1-less", dbs, work / "spawned.json"), stand)
    twin = build_wal_twin(dbs["header"], work / "wal-twin")
    twin_before = files_state(twin.parent)
    twin_out = work / "twin.json"
    call(mod, ["--db", twin, "--since", SINCE, "--as-of", HEADER_AS_OF, "--out", twin_out])
    twin_after = files_state(twin.parent)
    after = {name: sha256(p) for name, p in dbs.items() if p.is_file()}
    listing_after = sorted(p.name for p in fixtures.iterdir())
    return {
        "⓪": case_header(rs, dbs), "①": case_m1_age(rs), "②": case_m1_half(rs), "③": case_m1_dropped(rs),
        "④": case_m2_journal(rs), "⑤": case_m2_three(rs), "⑥": case_m2_cuts(rs), "⑦": case_m3_select(rs),
        "⑧": case_m3_limit(rs), "⑨": case_m3_plus(rs), "⑩": case_m4(rs), "⑪": case_m5(rs),
        "⑫": case_m6_two_rows(rs), "⑬": case_m6_skip(rs), "⑭": case_m6_partial(rs), "⑮": case_m6_full(rs),
        "⑯": case_stop(rs), "⑰": case_edges(rs), "⑱": case_early(rs), "⑲": case_ref_due(rs),
        "⑳": case_ref_new(rs), "㉑": case_refusals(rs), "㉒": case_exit_codes(rs, spawned), "㉓": case_repeat(rs),
        "㉔": case_untouched(before, after, (listing_before, listing_after),
                            (twin_before, twin_after, load(twin_out)), rs),
        "㉕": case_no_live(rs), "㉖": case_m6_own(rs), "㉗": case_m6_before(rs),
    }


def broken_copy(name: str, folder: Path) -> Path:
    text = TOOL.read_text(encoding="utf-8")
    for anchor, replacement in BREAKS[name][0]:
        n = text.count(anchor)
        if n != 1:
            raise Refused(f"поломку «{name}» вложить некуда: образец встретился в программе {n} раз, а нужно ровно 1 — "
                          f"{anchor[:80]!r}")
        text = text.replace(anchor, replacement)
    copy = mezo_stand.copy_tool(TOOL, folder)      # вместе с соседями и адресом службы: базу читает она
    copy.write_text(text, encoding="utf-8", newline="\n")
    return copy


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка программы порогов пилота measure-improve-pilot.py")
    ap.add_argument("--break", dest="break_name", choices=sorted(BREAKS),
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    print(f"⚖️ испытуется: {TOOL}")
    if not TOOL.is_file():
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: программы нет рядом с приёмкой ({TOOL}). Это не «провал» и не «принята».")
        return 2

    stand = mezo_stand.new("bite-improve-pilot-")
    try:
        dbs = build_dbs(stand / "dbs", stand)
        breaks = [a.break_name] if a.break_name else sorted(BREAKS)
        copies = {name: broken_copy(name, stand / "breaks" / name) for name in breaks}
        modules = {name: load_program(copies[name], f"break_{n}") for n, name in enumerate(breaks)}
        clean = None if a.break_name else load_program(TOOL, "clean")
    except Refused as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)
    except Exception as e:      # noqa: BLE001 — программа или её копия не загрузилась: мерить нечем
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {type(e).__name__}: {e}. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)

    failed = 0
    if clean is not None:
        res = judge(TOOL, clean, stand / "clean", dbs, stand)
        for mark in CASE_NAMES:
            ok, detail = res[mark]
            print(f"{'✅' if ok else '🔴'} {mark} {CASE_NAMES[mark]}")
            print(f"   {detail}")
            failed += not ok
        print()

    caught = 0
    for name in breaks:
        expected = BREAKS[name][1]
        res = judge(copies[name], modules[name], stand / "runs" / name, dbs, stand)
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
