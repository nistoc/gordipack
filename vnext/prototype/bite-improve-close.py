#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-improve-close.py — приёмка исхода меры класса событий: «не удержала» и сверка мер (план 16, этапы 4 и 5).

    python vnext/prototype/bite-improve-close.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-improve-close.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Шаг схемы scripts/migrations/20261213-improve-outcome.py (столбцы outcome, outcome_at, outcome_note в
improve_measures), тонкий клиент scripts/improve.py (подкоманда settle, ключ --track у assess) с телом improve службы:
«не удержала» в add и сверка settle (vnext/service/GordiWall/ImproveBody.Settle.cs), исход в show (ImproveBody.cs),
открытая мера, вторая текстовая мера, мера сдерживания вида text и --track у assess (ImproveBody.Assess.cs,
BacklogWriteBody.Add.cs); этап 5 — первая строка сверки (число мер без исхода с вышедшим сроком, ImproveBody.Watch.cs),
карточка меры failed и dropped в сверке, хвост «(карточка …)» у примечания события, строка итога с разбивкой ждущих,
граница окна близких промахов и строка show у меры со снятой карточкой. База — своя, во временном каталоге mezo_stand:
файл схемы пакета (самый свежий schema/mezosync_v*.sql) и шаги STEPS из scripts/schema_step_order.py. Две базы: «без
исхода» (до шага этапа 4) и полная.
Классы и меры заводит служба (improve.py add и assess). ДАТЫ приёмка подкладывает прямой записью в свою базу: час записи
меры и срок проверки (improve_measures), а ещё строки карточек и мер, которых служба не заводит (backlog: состояние
карточки; improve_measures: мера прежнего выпуска; backlog_events: «принято» хозяина; tracks: набор) — поэтому приёмка
названа видом «стенд» в перечне vnext/tools/wall-writers.txt проверки guard-wall-writers.py. В improve_classes,
improve_events и improve_class_log приёмка прямо не пишет. Час события — всегда час службы: его приёмка не подменяет, а
сдвигает час меры («мера позже событий» — add их не судит; затем «мера раньше» — их судит сверка). Класс заводится
событием вида new-task: оно меру не роняет и в близкие промахи не идёт. Живой базы приёмка не касается.

СЛОИ СЛУЖБЫ — как у bite-improve-measure.py: настоящая — сборка пакета для текущих исходников (mezo_wall.locate); её
нет — случаи на ней «НЕ ИЗМЕРЕНО» (третий исход). Подставная — файл «body» в каталоге случая дописывает запрос в журнал
и выходит кодом 0: так видно, что шлёт клиент (случай ⑯), без сборки службы.

Случаи (строка итога на каждый, всего 19). Оценивает и сверяет роль ALPHA:
  ①  шаг схемы: применяется (три столбца, строка журнала схемы); повтор — «уже сведено», файл байт в байт тот же;
     часть столбцов на месте — отказ «часть столбцов», база та же; --dry-run базу не трогает          [без службы]
  ②  час события и сверка добирает: два сбоя, которых add не судил (мера была «позже»); час меры = час последнего
     сбоя — сверка (показ) ничего не ставит; час меры на секунду раньше первого — сверка ставит failed,
     «event: N» самого раннего, час исхода — час события, класс → failed, строка журнала
  ③  вид события (add): near-miss и new-task — без перехода; failure — failed «event: N», класс → failed, строка
     журнала, строка роли «не удержала … improve.py assess … закрой её»; tool-gap — failed
  ④  слой меры (add): containment — без перехода; cause — failed
  ⑤  состояние класса (add): new и assessed (мера подложена) — без перехода; measured — failed (verified — в ⑮)
  ⑥  без шага схемы: add пишет событие как прежде, код 0, исхода нет; settle — отказ «шаг схемы
     20261213-improve-outcome не применён», код 1, база та же. Шаги цены разбора (20261213-improve-cost и
     20261219-improve-cost-kind) случай ставит на эту базу сам: без них служба отказывает в оценке, а мера случаю нужна
  ⑦  окно text: срок вышел, событий нет — verified «window», класс → verified, строка журнала; срок не вышел — нет,
     строка «срок не вышел»; мера сдерживания вида text (подложена: прежний выпуск) — нет, строка «мера сдерживания
     окном не проверяется»; два близких промаха после меры, второй — ровно в час срока (граница включительно) —
     verified «window; near-miss: N, M», та же строка в выводе; близкий промах на секунду позже срока — verified
     «window», промах не назван; карточка меры закрыта done — verified «window»
  ⑧  check и tool: карточка done и «принято» не владельца — verified «accepted: N»; done без «принято» — нет; «принято»
     есть, карточка открыта — нет; done и «принято» только от хозяина — нет
  ⑨  показ, запись и повтор: без --apply — «поставила бы», база та же; с --apply — записано, итог «проверено 1 · не
     удержали 0 · ждут 2 (срок вышел 1 · срок не вышел 1) · не проверяются 0 (карточка dropped)»; второй --apply
     базу не меняет; мера, не последняя у класса, не тронута
  ⑩  вторая text: после не удержавшей text — отказ «уже не удержала» с номером карточки, база та же; check после неё
     проходит; text после не удержавшей tool — проходит (карточки прежних мер закрыты)
  ⑪  --track: один активный набор — без ключа карточка-мера frozen; с ключом open и набор записан; неизвестный набор —
     как у backlog.py add --track на той же базе
  ⑫  show и list: show печатает исход «verified (window)» и у меры без исхода с вышедшим сроком — «ждёт сверки:
     improve.py settle»; отпечаток базы до и после show и list один
  ⑬  открытая мера: исход пуст, карточка frozen — отказ, как в этапе 3; мера уронена событием, карточка открыта —
     новая мера проходит; мера verified окном, карточка открыта — новая мера проходит
  ⑭  мера сдерживания на входе: text со слоем containment — отказ «мера сдерживания словами не проверяется — вид
     check или tool», база та же; check и tool со слоем containment — проходят
  ⑮  verified → failed: сбой после проверенной меры — failed, примечание «event: N (было verified: window, час)»,
     класс → failed, строка журнала verified → failed
  ⑯  клиент: settle шлёт apply false и true, class_key; assess --track шлёт track; settle без --actor — код 2, служба
     не звалась                                                                                        [без службы]
  ⑰  первая строка сверки (этап 5): «мер без исхода с вышедшим сроком: 1» — в показе и при --apply; мера со сроком
     минуту назад в счёт, со сроком через сутки — нет, со снятой карточкой (dropped) — нет, не последняя у класса (срок
     вышел, а у последней — через сутки) — нет; сверка одного класса —
     число по нему и «(класс «…»)»: 1 у класса с вышедшим сроком, 0 у класса со сроком впереди
  ⑱  карточка меры failed (этап 5): мера вида check и мера вида text (срок не вышел) без событий — failed «card:
     failed», класс → failed, строка журнала «card: failed · card N»; мера с открытой карточкой — без исхода;
     карточка failed и сбой после меры — первым правило события: примечание «event: N …», а не «card: failed»
  ⑲  карточка меры dropped (этап 5): check и text со сроком минуту назад — исход не ставится, строка «карточка снята
     (dropped) — мера не проверяется», класс остаётся «мера внесена»; итог «ждут 0 (срок вышел 0 · срок не вышел 0) ·
     не проверяются 2 (карточка dropped)»; сбой после меры со снятой карточкой — сверка: failed «event: N (карточка
     dropped)»; add при снятой и при закрытой failed карточке — «event: N (карточка dropped)» и «event: N (карточка
     failed)» (своя база, сверка её не трогает); show — «не проверяется: карточка снята (dropped)», а не «ждёт сверки»

Нарочные поломки — каждая обязана провалить ровно названный случай:
  служба (одна сборка копии исходников, переключатель — переменная среды BITE_IMPROVE_CLOSE_BREAK):
  event-not-after ........... «позже меры» сравнивается как «не раньше» (>= вместо >)               → ②
  settle-no-events .......... сверка не ищет сбоев после меры                                      → ② ⑱ ⑲
  any-kind-fails ............ add роняет меру событием любого вида                                 → ③
  containment-fails ......... add роняет и меру сдерживания                                        → ④
  any-state-fails ........... add роняет меру при любом состоянии класса                           → ⑤
  add-ignores-step .......... add не смотрит, применён ли шаг схемы исхода                         → ⑥
  window-ignores-due ........ окно text не смотрит срок                                            → ⑦
  window-containment ........ окно text проверяет и меру сдерживания                               → ⑦
  near-miss-unnamed ......... близкие промахи окна не называются                                   → ⑦
  window-unbounded .......... близкий промах после срока меры называется в окне                     → ⑦
  settle-ignores-status ..... check и tool: состояние карточки не смотрится                        → ⑧
  settle-ignores-accept ..... check и tool: «принято» не смотрится                                 → ⑧
  owner-accept-counts ....... check и tool: «принято» хозяина карточки идёт в счёт                 → ⑧
  settle-not-last ........... сверка берёт и не последнюю меру класса                              → ⑨
  settle-redecides .......... сверка берёт меры с решённым исходом                                 → ⑨
  show-writes ............... показ сверки пишет в базу                                            → ⑨
  waiting-split-wrong ....... итог: все ждущие идут в «срок не вышел»                              → ⑨
  second-text-allowed ....... вторая text после не удержавшей text принимается                     → ⑩
  failed-tool-blocks-text ... text не принимается после не удержавшей меры любого вида             → ⑩
  track-dropped ............. --track до карточки-меры не доходит                                  → ⑪
  show-no-outcome ........... show не печатает исход                                               → ⑫
  decided-still-open ........ мера с решённым исходом и открытой карточкой считается открытой      → ⑬
  text-containment-allowed .. text со слоем containment принимается                                → ⑭
  verified-note-lost ........ при verified → failed прежний исход стирается из примечания           → ⑮
  m-class-ignored ........... первая строка сверки одного класса считает все классы                 → ⑰
  m-ignores-dropped ......... мера со снятой карточкой идёт в число мер с вышедшим сроком          → ⑰
  m-counts-not-last ......... в число мер с вышедшим сроком идёт и мера, не последняя у класса     → ⑰
  card-failed-ignored ....... карточка failed не роняет меру                                       → ⑱
  card-before-event ......... при карточке failed правило карточки идёт раньше правила события     → ⑱
  dropped-waits ............. мера со снятой карточкой судится как прочие (ждёт или проверена)     → ⑲
  event-note-no-card ........ у примечания «event: N» нет хвоста «(карточка …)»                    → ⑲
  show-dropped-waits ........ show у меры со снятой карточкой пишет «ждёт сверки»                  → ⑲
  копия scripts (шаг — без службы; клиент — с подставной службой):
  step-no-already ........... шаг схемы: проверка «уже сведено» убрана                             → ①
  step-no-partial-check ..... шаг схемы: отказ при части столбцов убран                            → ①
  settle-actor-optional ..... improve.py settle: --actor не обязателен                              → ⑯
⚖️ ОТСТУПЛЕНИЯ:
  · «в тот же час» для add не ставится детерминированно: час события add — час службы. Сравнение «позже меры» у add и
    у сверки — один помощник службы (IsAfter); равенство часов судит ② через сверку, где час меры подложен равным часу
    события. Сторону «секунду позже» для add судят ③–⑤ (час меры сдвинут на 10 минут назад).
  · ⑪: backlog.py add неизвестный набор НЕ отвергает (карточка open, набор записан как дан); assess --track ведёт себя
    так же — случай сверяет одинаковость с add, а не отказ.
  · ⑧: «принято» только от хозяина подложено прямой записью (сам backlog.py accept хозяину отказывает).
  · ③–⑮ проверяют каждый свою сторону по номерам карточек и строкам базы, а не по итогу сверки: итог числами судит ⑨.
  · settle-no-events проваливает не один случай, а три (② ⑱ ⑲): «правило события первое» (⑱) и хвост «(карточка
    dropped)» у примечания сверки (⑲) без правила события не проверить. Своя поломка, проваливающая ровно его, у ⑱ —
    card-failed-ignored, у ⑲ — dropped-waits.
  · ⑦ (этап 5): граница окна близких промахов судится двумя мерами — промах ровно в час срока (входит) и промах на
    секунду позже срока (срок подложен на секунду раньше промаха): час события подменять нельзя, сдвигается срок.
  · ⑱: «другая сторона» карточки failed — открытая карточка, а не done без «принято»: иначе поломка
    settle-ignores-accept (⑧) провалила бы и ⑱.
  · ⑲: add при карточке dropped и failed — на своей базе: сверка с поломкой settle-redecides иначе взяла бы и эти меры
    с решённым исходом, и итог ⑲ разошёлся бы.

ПОЛОМКИ СЛУЖБЫ — ОДНОЙ СБОРКОЙ, как у bite-improve-measure.py: все вложены в одну копию исходников
(mezo_stand.build_broken_service), каждая действует, только когда BITE_IMPROVE_CLOSE_BREAK равна её имени; помощник
переключателя вкладывается в оба класса (ImproveBody — файл Settle, BacklogWriteBody — файл Add). Без переменной копия
обязана вести себя как чистая служба — это сверяет контрольный прогон всех случаев на ней («контроль», строкой без
знака исхода). Образец поломки не нашёлся или нашёлся не один раз (образцы вкладываются по порядку, каждый ищется в
уже правленом тексте) — «НЕ ЗАПУСТИЛАСЬ», код 2 (проверяется до прогона, и без службы тоже). Контроль и поломки идут
одновременно, по WORKERS прогонов (у каждого свои каталоги и базы); печать — после, в порядке перечня. Поломки шага
схемы прогоняют случаи без службы (① и ⑯): шаг службой не зовётся, базы стенда строятся из исходных scripts; поломка
клиента — все случаи.

ТРЕТИЙ ИСХОД. Случаю, которому нужна настоящая служба, при её отсутствии — «⚪ … пропущен: не проверено: НЕ ИЗМЕРЕНО …»;
поломкам службы — так же. Всё прочее прошло — итог «✅ ПРИНЯТА — пройдено N, не проверено M; код 2», пропуск объявлен
mezo_stand.accepted_with_skips. Там, где служба собрана (CI), пропусков нет: код 0 — все случаи и все поломки; 1 — нет;
2 — не смогла мерить или часть не проверена. Знаков «✅» в выводе при полном прохождении: 19 случаев + 35 поломок
(32 службы, 2 шага схемы, 1 клиента) + строка итога = 55; «🔴» — ни одного.

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS), без
признаков сессии и без BITE_IMPROVE_CLOSE_BREAK вызывающего; домашняя и временная папки — внутри каталога случая,
MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER — каталог случая.

⚖️ ГРАНИЦЫ: две одновременные сверки, занятая база и отказ службы кодом 70 здесь не проверяются; закрытие карточки-меры
приёмка ставит прямой записью состояния (закрытие done со своими проверками судит приёмка этапа 2).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале
import mezo_wall  # noqa: E402 — двойник scripts/mezo_wall.py: поиск службы и файл wall-origin.txt

PACK = HERE.parent.parent
SCRIPTS = PACK / "scripts"
SCHEMA_DIR = PACK / "schema"
SERVICE_DIR = PACK / "vnext" / "service" / "GordiWall"
CLIENT = "improve.py"
BACKLOG = "backlog.py"
MEASURES_STEP = "20261213-improve-measures"
STEP = "20261213-improve-outcome"            # испытуемый шаг: база «без исхода» — без него
STEP_FILE = f"migrations/{STEP}.py"
# Шаги цены разбора (этап 5 и выпуск 19.12): без них оценка отказывает — случай ⑥ ставит их на базу «без исхода» сам
COST_STEPS = ("20261213-improve-cost", "20261219-improve-cost-kind")
OUTCOME_COLUMNS = ("outcome", "outcome_at", "outcome_note")
SWITCH_ENV = "BITE_IMPROVE_CLOSE_BREAK"     # какая поломка копии службы включена
WORKERS = 4                                 # прогонов поломок одновременно (контроль и поломки)
DROP_ENV = {"CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID",
            "CLAUDE_CODE_EXECPATH", SWITCH_ENV}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)

ACTOR = "ALPHA"
OTHER = "BETA"                              # приёмщик, не владеющий карточкой
BODY = "почему случилось: проба · почему не поймали: проба · почему система позволила: проба"
CHECK = "прогон пробы проходит"
POOL = "pool-a"

FAKE_BODY = '''# -*- coding: utf-8 -*-
"""Подставное тело службы приёмки bite-improve-close.py: `python body <имя тела> --request <файл>`.
Дописывает запрос в журнал CLOSE_FAKE_LOG одной строкой JSON и выходит кодом 0. Базу не открывает."""
import json
import os
import sys

args = sys.argv[1:]
with open(args[args.index("--request") + 1], encoding="utf-8") as f:
    request = json.load(f)
log = os.environ.get("CLOSE_FAKE_LOG")
if log:
    with open(log, "a", encoding="utf-8") as out:
        out.write(json.dumps({"argv": args[:1], "request": request}, ensure_ascii=False) + "\\n")
sys.exit(0)
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ ══════════════════════════════════════════════════════════════════════════════════════
SETTLE = "ImproveBody.Settle.cs"
ASSESS = "ImproveBody.Assess.cs"
IMPROVE_CS = "ImproveBody.cs"
WATCH = "ImproveBody.Watch.cs"
ADD = "BacklogWriteBody.Add.cs"


def switch_helper(file: str, anchor: str) -> tuple:
    return (file, anchor,
            "    /// <summary>Нарочная поломка приёмки bite-improve-close.py: включена переменной среды.</summary>\n"
            "    private static bool BiteBroken(string name) =>\n"
            f"        Environment.GetEnvironmentVariable(\"{SWITCH_ENV}\") == name;\n"
            "\n" + anchor)


SWITCH_HELPERS = [switch_helper(SETTLE, "    // ───────────── add: мера не удержала ─────────────\n"),
                  switch_helper(ADD, "    // ───────────── add ─────────────\n")]


def guarded(file: str, line: str, name: str, cases: set) -> tuple:
    """Поломка «условие отказа выключено»: к строке «if (…)» дописывается «&& !BiteBroken(имя)»."""
    assert line.endswith(")\n")
    return (file, line, line[:-2] + f" && !BiteBroken(\"{name}\"))\n", cases)


# Поломка службы: имя → (файл в GordiWall, образец, замена, случаи). Вкладываются по порядку в ОДНУ копию исходников.
SERVICE_BREAKS = {
    "event-not-after": (
        SETTLE, "        conn.One(\"SELECT datetime(?) > datetime(?)\", later, earlier)![0] is 1L;\n",
        "        conn.One(BiteBroken(\"event-not-after\") ? \"SELECT datetime(?) >= datetime(?)\"\n"
        "            : \"SELECT datetime(?) > datetime(?)\", later, earlier)![0] is 1L;\n", {"②"}),
    "settle-no-events": (
        SETTLE, "            if (layer != \"containment\" && FirstFailureAfter(conn, cls, measureAt) is { } fell)\n",
        "            if (layer != \"containment\" && !BiteBroken(\"settle-no-events\")\n"
        "                && FirstFailureAfter(conn, cls, measureAt) is { } fell)\n", {"②", "⑱", "⑲"}),
    # вкладывается в уже правленый текст settle-no-events (образец ищется после неё)
    "card-before-event": (
        SETTLE, "            if (layer != \"containment\" && !BiteBroken(\"settle-no-events\")\n",
        "            if (layer != \"containment\" && !BiteBroken(\"settle-no-events\")\n"
        "                && !(BiteBroken(\"card-before-event\") && status is \"failed\")\n", {"⑱"}),
    "any-kind-fails": (
        SETTLE, "        if (Array.IndexOf(FailureKinds, kind) < 0) return null;\n",
        "        if (Array.IndexOf(FailureKinds, kind) < 0 && !BiteBroken(\"any-kind-fails\")) return null;\n", {"③"}),
    "containment-fails": (
        SETTLE, "        if (m[2] is \"containment\") return null;\n",
        "        if (m[2] is \"containment\" && !BiteBroken(\"containment-fails\")) return null;\n", {"④"}),
    "any-state-fails": (
        SETTLE, "        if (state is not (\"measured\" or \"verified\")) return null;\n",
        "        if (state is not (\"measured\" or \"verified\") && !BiteBroken(\"any-state-fails\")) return null;\n", {"⑤"}),
    "add-ignores-step": (
        SETTLE, "        if (!HasOutcome(conn)) return null;\n",
        "        if (!HasOutcome(conn) && !BiteBroken(\"add-ignores-step\")) return null;\n", {"⑥"}),
    "window-ignores-due": (
        SETTLE, "                else if (conn.One(\"SELECT datetime(?) <= datetime(?)\", due, now)![0] is not 1L)\n",
        "                else if (!BiteBroken(\"window-ignores-due\")\n"
        "                         && conn.One(\"SELECT datetime(?) <= datetime(?)\", due, now)![0] is not 1L)\n", {"⑦"}),
    "window-containment": guarded(SETTLE, "                if (layer == \"containment\")\n", "window-containment", {"⑦"}),
    "near-miss-unnamed": (
        SETTLE, "        return misses.Count == 0 ? \"window\" : ",
        "        return misses.Count == 0 || BiteBroken(\"near-miss-unnamed\") ? \"window\" : ", {"⑦"}),
    "window-unbounded": (
        SETTLE, "            .Where(e => IsAfter(conn, Show(e[1]), measureAt) && NotLater(conn, Show(e[1]), due))\n",
        "            .Where(e => IsAfter(conn, Show(e[1]), measureAt)\n"
        "                        && (BiteBroken(\"window-unbounded\") || NotLater(conn, Show(e[1]), due)))\n", {"⑦"}),
    "settle-ignores-status": guarded(SETTLE, "                if (status is not \"done\")\n", "settle-ignores-status",
                                     {"⑧"}),
    "settle-ignores-accept": (
        SETTLE, "                var accepted = AcceptedByOther(conn, card, c[8]);\n",
        "                var accepted = AcceptedByOther(conn, card, c[8])\n"
        "                               ?? (BiteBroken(\"settle-ignores-accept\") ? 0L : (long?)null);\n", {"⑧"}),
    "owner-accept-counts": (
        SETTLE,
        "            if (!string.Equals(PyText.Upper(e[1] as string ?? \"\"), ownerUpper, StringComparison.Ordinal))\n",
        "            if (BiteBroken(\"owner-accept-counts\")\n"
        "                || !string.Equals(PyText.Upper(e[1] as string ?? \"\"), ownerUpper, StringComparison.Ordinal))\n",
        {"⑧"}),
    "settle-not-last": (
        SETTLE, "        var filters = new List<string> { LastMeasureFilter, UndecidedFilter };\n",
        "        var filters = new List<string>\n"
        "        {\n"
        "            BiteBroken(\"settle-not-last\") ? \"1\" : LastMeasureFilter,\n"
        "            BiteBroken(\"settle-redecides\") ? \"1\" : UndecidedFilter,\n"
        "        };\n", {"⑨"}),
    # settle-redecides живёт в замене settle-not-last (одно место кода)
    "settle-redecides": (None, None, None, {"⑨"}),
    "show-writes": (
        SETTLE, "        var write = a.Apply;\n",
        "        var write = a.Apply || BiteBroken(\"show-writes\");\n", {"⑨"}),
    "waiting-split-wrong": (
        SETTLE, "                if (NotLater(conn, due, now)) waitingDue++;\n",
        "                if (NotLater(conn, due, now) && !BiteBroken(\"waiting-split-wrong\")) waitingDue++;\n", {"⑨"}),
    "verified-note-lost": (
        SETTLE, "        var note = m[5] is null ? eventNote : ",
        "        var note = m[5] is null || BiteBroken(\"verified-note-lost\") ? eventNote : ", {"⑮"}),
    "second-text-allowed": guarded(ASSESS, "            if (FailedTextMeasure(conn, key) is long failedCard)\n",
                                   "second-text-allowed", {"⑩"}),
    "failed-tool-blocks-text": (
        ASSESS, "        const string textOnly = \" AND kind = 'text'\";\n",
        "        var textOnly = BiteBroken(\"failed-tool-blocks-text\") ? \"\" : \" AND kind = 'text'\";\n", {"⑩"}),
    "decided-still-open": (
        ASSESS, "        var undecided = HasOutcome(conn) ? \" AND m.outcome IS NULL\" : \"\";\n",
        "        var undecided = HasOutcome(conn) && !BiteBroken(\"decided-still-open\") ? \" AND m.outcome IS NULL\" : \"\";\n",
        {"⑬"}),
    "text-containment-allowed": guarded(ASSESS, "        if (m.MeasureKind == \"text\" && m.Layer == \"containment\")\n",
                                        "text-containment-allowed", {"⑭"}),
    "track-dropped": (
        ADD, "Tags: MeasureTag, Parent: null, Track: m.Track,\n",
        "Tags: MeasureTag, Parent: null, Track: BiteBroken(\"track-dropped\") ? null : m.Track,\n", {"⑪"}),
    "show-no-outcome": guarded(IMPROVE_CS, "            if (measure[6] is not null)\n", "show-no-outcome", {"⑫"}),
    # этап 5: первая строка сверки — счёт мер без исхода с вышедшим сроком (ImproveBody.Watch.cs)
    "m-class-ignored": (
        WATCH, "        var row = key is null ? conn.One(sql, now) : conn.One(sql + \" AND m.class_key = ?\", now, key);\n",
        "        var row = key is null || BiteBroken(\"m-class-ignored\") ? conn.One(sql, now)\n"
        "            : conn.One(sql + \" AND m.class_key = ?\", now, key);\n", {"⑰"}),
    "m-ignores-dropped": (
        WATCH, "                  + \" AND datetime(m.check_due) <= datetime(?) AND b.status IS NOT 'dropped'\";\n",
        "                  + \" AND datetime(m.check_due) <= datetime(?)\"\n"
        "                  + (BiteBroken(\"m-ignores-dropped\") ? \"\" : \" AND b.status IS NOT 'dropped'\");\n", {"⑰"}),
    "m-counts-not-last": (
        WATCH, "                  + \"LEFT JOIN backlog b ON b.id = m.backlog_id WHERE \" + LastMeasureFilter + \" AND \" "
               "+ UndecidedFilter\n",
        "                  + \"LEFT JOIN backlog b ON b.id = m.backlog_id WHERE \"\n"
        "                  + (BiteBroken(\"m-counts-not-last\") ? \"1\" : LastMeasureFilter) + \" AND \" + UndecidedFilter\n",
        {"⑰"}),
    # этап 5: карточка меры failed и dropped в сверке, хвост примечания события, show
    "card-failed-ignored": guarded(SETTLE, "            else if (status is \"failed\")\n", "card-failed-ignored", {"⑱"}),
    "dropped-waits": guarded(SETTLE, "            else if (status is \"dropped\")\n", "dropped-waits", {"⑲"}),
    "event-note-no-card": (
        SETTLE, "        status is \"dropped\" or \"failed\" ? $\" (карточка {Show(status)})\" : \"\";\n",
        "        (status is \"dropped\" or \"failed\") && !BiteBroken(\"event-note-no-card\") ? $\" (карточка {Show(status)})\" "
        ": \"\";\n", {"⑲"}),
    "show-dropped-waits": guarded(IMPROVE_CS, "            else if (measure[1] is \"dropped\")\n", "show-dropped-waits",
                                  {"⑲"}),
}
# Поломки копии scripts: имя → (файл от scripts, образец, замена, случаи)
SCRIPT_BREAKS = {
    "step-no-already": (
        STEP_FILE, "    if existing == set(NAMES):\n",
        "    if False:  # нарочная поломка: проверка «уже сведено» убрана\n", {"①"}),
    "step-no-partial-check": (
        STEP_FILE, "    if existing:\n",
        "    if False:  # нарочная поломка: отказ при части столбцов убран\n", {"①"}),
    "settle-actor-optional": (
        CLIENT, "    stl.add_argument(\"--actor\", required=True, help=\"кто сверяет: имя роли\")\n",
        "    stl.add_argument(\"--actor\", help=\"кто сверяет: имя роли\")  # нарочная поломка: --actor не обязателен\n",
        {"⑯"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(SCRIPT_BREAKS)

CASE_NAMES = {
    "①": "шаг схемы: применяется; повтор «уже сведено», файл тот же; часть столбцов — отказ; --dry-run базу не трогает",
    "②": "час события: в тот же час — без перехода; секундой позже — сверка добирает failed «event: N» самого раннего",
    "③": "вид события: near-miss и new-task — без перехода; failure и tool-gap — failed, строка роли",
    "④": "слой меры: containment — без перехода; cause — failed",
    "⑤": "состояние класса: new и assessed — без перехода; measured — failed",
    "⑥": "без шага схемы: add пишет событие, код 0; settle — отказ словами о шаге, база та же",
    "⑦": "окно text: срок вышел — verified «window»; не вышел и сдерживание — нет; промахи названы до срока включительно",
    "⑧": "check и tool: done и «принято» не владельца — verified; без «принято», открытая, «принято» хозяина — нет",
    "⑨": "сверка: показ базу не меняет; --apply пишет, итог числами с разбивкой ждущих; повтор базу не меняет; не "
         "последняя мера не тронута",
    "⑩": "вторая text после не удержавшей text — отказ; check после неё и text после не удержавшей tool — проходят",
    "⑪": "--track: без ключа frozen; с ключом open и набор записан; неизвестный набор — как у backlog.py add",
    "⑫": "show печатает исход и «ждёт сверки»; show и list базу не меняют",
    "⑬": "открытая мера: пустой исход при frozen — отказ; уронена событием или verified при открытой карточке — проходит",
    "⑭": "text со слоем containment — отказ словами, база та же; check и tool со слоем containment — проходят",
    "⑮": "verified → failed: примечание хранит прежний исход, класс → failed, строка журнала",
    "⑯": "клиент: settle шлёт apply и класс; assess шлёт track; settle без --actor — код 2, служба не звалась",
    "⑰": "первая строка сверки: мер без исхода с вышедшим сроком — снятая и не последняя не в счёт; по одному классу",
    "⑱": "карточка failed: мера check и text — failed «card: failed»; открытая — нет; при сбое первым правило события",
    "⑲": "карточка dropped: исход не ставится, «не проверяются» отдельно от ждущих; хвост у «event: N»; show без «ждёт»",
}


class Refused(Exception):
    """Приёмка не может мерить: нет файла схемы, шага, образца поломки, база не строится."""


@dataclass
class Ran:
    code: int
    out: str
    err: str


def plain(text: str) -> str:
    """Подробность для печати: значки исхода из чужого вывода заменены словами (их считает общий прогон приёмок)."""
    return str(text).replace("✅", "[да]").replace("🔴", "[нет]")


def tail(r: Ran) -> str:
    text = (r.err.strip() or r.out.strip()).replace("\n", " ⏎ ")
    return f" · вывод: {plain(text[-240:])}" if text else ""


def said(flag: bool) -> str:
    return "есть" if flag else "НЕТ"


def utc(**delta) -> str:
    """Час UTC со сдвигом, в виде базы «ГГГГ-ММ-ДД ЧЧ:ММ:СС»."""
    return (datetime.now(timezone.utc) + timedelta(**delta)).strftime("%Y-%m-%d %H:%M:%S")


def shift(at: str, **delta) -> str:
    """Час базы, сдвинутый на delta."""
    return (datetime.strptime(at, "%Y-%m-%d %H:%M:%S") + timedelta(**delta)).strftime("%Y-%m-%d %H:%M:%S")


def run_py(script: Path, args, *, env: dict, cwd: Path, timeout: int = 120) -> Ran:
    cmd = [sys.executable, str(script), *map(str, args)]
    r = subprocess.run(cmd, env=env, cwd=str(cwd),  # env: caller — среду собирает приёмка (case_env): контур — каталог случая
                       capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                       timeout=timeout)
    return Ran(r.returncode, r.stdout or "", r.stderr or "")


def case_env(where: Path, *, container: Path | None, **extra) -> dict:
    """Среда программы случая: как tests/conftest.clean_env, домашняя и временная папки — внутри where."""
    env = {k: v for k, v in os.environ.items()
           if (not k.startswith("MEZO_") or k in KEEP_MEZO_ENV) and k not in DROP_ENV}
    home = where / "home"
    (home / "AppData" / "Roaming").mkdir(parents=True, exist_ok=True)
    tmp = where / "tmp"
    tmp.mkdir(exist_ok=True)
    env.update(HOME=str(home), USERPROFILE=str(home), APPDATA=str(home / "AppData" / "Roaming"),
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8",
               MEZO_STAND_MAX_AGE_H="0", MEZO_STAND_TEST_BIN=str(home / "stand-bin"),
               TEMP=str(tmp), TMP=str(tmp), TMPDIR=str(tmp))
    if container is not None:
        env["MEZO_CONTAINER"] = str(container)
    env.update({k: str(v) for k, v in extra.items()})
    return env


def read_rows(db: Path, sql: str, *params) -> list:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def write_rows(db: Path, sql: str, *params) -> int:
    con = sqlite3.connect(str(db))
    try:
        cur = con.execute(sql, params)
        con.commit()
        return cur.lastrowid
    finally:
        con.close()


def fingerprint(db: Path) -> str:
    """Отпечаток СОДЕРЖИМОГО базы (схема и строки всех таблиц), а не байтов файла."""
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return hashlib.sha256("\n".join(con.iterdump()).encode("utf-8")).hexdigest()
    finally:
        con.close()


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def columns(db: Path, table: str) -> set:
    return {r[1] for r in read_rows(db, f"PRAGMA table_info({table})")}


def class_state(db: Path, key: str) -> str:
    rows = read_rows(db, "SELECT state FROM improve_classes WHERE class_key = ?", key)
    return rows[0][0] if rows else "<нет класса>"


def class_log(db: Path, key: str) -> list:
    """Строки журнала класса по порядку записи: (из какого состояния, в какое, тело)."""
    return read_rows(db, "SELECT from_state, to_state, note FROM improve_class_log WHERE class_key = ? ORDER BY id", key)


def outcome(db: Path, card: int) -> tuple:
    """Исход меры по номеру карточки: (outcome, outcome_note, outcome_at)."""
    rows = read_rows(db, "SELECT outcome, outcome_note, outcome_at FROM improve_measures WHERE backlog_id = ?", card)
    return tuple(rows[0]) if rows else ("<нет меры>", None, None)


def cards_of(db: Path, key: str) -> list:
    return [r[0] for r in read_rows(db, "SELECT backlog_id FROM improve_measures WHERE class_key = ? ORDER BY id", key)]


def failures(db: Path, key: str, kinds=("failure", "tool-gap")) -> list:
    """События класса указанных видов: [(номер, час)] по порядку записи."""
    marks = ",".join("?" * len(kinds))
    return read_rows(db, f"SELECT id, at FROM improve_events WHERE class_key = ? AND kind IN ({marks}) ORDER BY id",
                     key, *kinds)


# ═══ ПОДКЛАДКА В БАЗУ СЛУЧАЯ: даты мер, карточки, меры прежнего выпуска, «принято» хозяина, набор ═══════════════
def set_measure(db: Path, card: int, *, created_at: str | None = None, check_due: str | None = None) -> None:
    if created_at is not None:
        write_rows(db, "UPDATE improve_measures SET created_at = ? WHERE backlog_id = ?", created_at, card)
    if check_due is not None:
        write_rows(db, "UPDATE improve_measures SET check_due = ? WHERE backlog_id = ?", check_due, card)


def set_card_status(db: Path, card: int, status: str) -> None:
    write_rows(db, "UPDATE backlog SET status = ? WHERE id = ?", status, card)


def seat_measure(db: Path, key: str, *, kind: str, layer: str, check_due: str, created_at: str) -> int:
    """Мера, заведённая мимо службы (прежний выпуск или чужая рука): карточка и строка меры."""
    card = write_rows(db, "INSERT INTO backlog (role, title, body_md, status, tags, created_by, done_when) "
                          "VALUES (?, 'мера пробы', 'тело пробы', 'open', '[\"improve\"]', ?, 'критерий пробы')",
                      ACTOR, ACTOR)
    write_rows(db, "INSERT INTO improve_measures (backlog_id, class_key, layer, kind, owner, check_due, created_at, "
                   "created_by) VALUES (?, ?, ?, ?, 'pack', ?, ?, ?)", card, key, layer, kind, check_due, created_at,
               ACTOR)
    return card


def seat_accept(db: Path, card: int, role: str) -> int:
    return write_rows(db, "INSERT INTO backlog_events (backlog_id, actor_role, event_type, body_md) "
                          "VALUES (?, ?, 'accepted', 'claimed: no')", card, role)


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
def load_steps() -> list:
    import importlib.util
    spec = importlib.util.spec_from_file_location("schema_step_order_for_close", SCRIPTS / "schema_step_order.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.STEPS)


class Stand:
    """Общее для всех прогонов: две базы и подставное тело."""

    def __init__(self, root: Path, real_exe: Path | None, real_why: str):
        self.root = root
        self.real_exe = real_exe
        self.real_why = real_why
        self.body = root / "body"
        self.body.write_text(FAKE_BODY, encoding="utf-8")
        base = root / "base"
        self.dbs = {"pre4": base / "no-outcome.db", "full": base / "full.db"}

    def build_bases(self) -> None:
        """Файл схемы, затем шаги STEPS по порядку; копия снимается перед шагом этапа 4."""
        schemas = sorted(SCHEMA_DIR.glob("mezosync_v*.sql"),
                         key=lambda p: int("".join(ch for ch in p.stem.split("_v")[-1] if ch.isdigit()) or 0))
        if not schemas:
            raise Refused(f"в {SCHEMA_DIR} нет ни одного mezosync_v*.sql — базу строить не из чего")
        steps = load_steps()
        for need in (MEASURES_STEP, STEP):
            if need not in steps:
                raise Refused(f"шага {need} нет в STEPS scripts/schema_step_order.py — порядок шагов отстал от шага")
        at3, at4 = steps.index(MEASURES_STEP), steps.index(STEP)
        if at4 < at3:
            raise Refused(f"шаг {STEP} стоит в STEPS раньше {MEASURES_STEP}")
        self.dbs["pre4"].parent.mkdir()
        con = sqlite3.connect(str(self.dbs["pre4"]))
        con.executescript(schemas[-1].read_text(encoding="utf-8"))
        con.commit()
        con.close()
        env = case_env(self.root / "base-env", container=None)
        target = self.dbs["pre4"]
        for n, step in enumerate(steps):
            if n == at4:
                shutil.copyfile(target, self.dbs["full"])
                target = self.dbs["full"]
            r = run_py(SCRIPTS / "migrations" / f"{step}.py", ["--db", target], env=env, cwd=self.root)
            if r.code != 0:
                last = ((r.err or r.out).strip().splitlines() or ["—"])[-1]
                raise Refused(f"шаг {step} пакета на своей базе ответил кодом {r.code}: {plain(last)[:200]}")
        shapes = [(name, set(OUTCOME_COLUMNS) <= columns(db, "improve_measures")) for name, db in self.dbs.items()]
        if shapes != [("pre4", False), ("full", True)]:
            raise Refused(f"базы не разошлись по столбцам исхода: {shapes}")


def copy_scripts(dest: Path, broken: dict) -> Path:
    shutil.copytree(SCRIPTS, dest, ignore=shutil.ignore_patterns("__pycache__", "wall-origin.txt*"))
    for rel, text in broken.items():
        (dest / rel).write_text(text, encoding="utf-8", newline="\n")
    return dest


class Run:
    """Один прогон: чистый, контрольный или с одной поломкой. Копии scripts делаются по требованию."""

    def __init__(self, stand: Stand, label: str, broken: dict, exe: Path | None, *, exe_is_broken: bool = False,
                 switch: str | None = None):
        self.stand = stand
        self.root = stand.root / "runs" / label
        self.root.mkdir(parents=True)
        self.broken = broken
        self.exe = exe
        self.exe_is_broken = exe_is_broken
        self.switch = switch
        self._dirs: dict = {}
        self._n = 0

    def scripts(self, kind: str) -> Path:
        """real — настоящая служба (или копия с поломками); fake — подставная; step — только шаг схемы, без службы."""
        if kind in self._dirs:
            return self._dirs[kind]
        d = copy_scripts(self.root / f"scripts-{kind}", self.broken)
        if kind == "fake":
            mezo_wall.write_origin(d, sys.executable)
        elif kind == "real":
            if self.exe_is_broken:
                mezo_stand.point_client_to(d, self.exe)
            else:
                mezo_wall.write_origin(d, self.exe)
        self._dirs[kind] = d
        return d

    def base(self, tag: str, which: str = "full") -> tuple[Path, Path]:
        """Каталог случая и база программы в нём (копия одной из двух баз стенда)."""
        self._n += 1
        where = self.root / f"{self._n:02d}-{tag}"
        (where / "copy").mkdir(parents=True)
        db = where / "copy" / "mezosync.db"
        shutil.copyfile(self.stand.dbs[which], db)
        shutil.copyfile(self.stand.body, where / "body")
        return where, db

    def env(self, where: Path, **extra) -> dict:
        switch = {SWITCH_ENV: self.switch} if self.switch else {}
        return case_env(where, container=where, **switch, **extra)

    def improve(self, where: Path, db: Path, *args, kind: str = "real", **extra_env) -> Ran:
        return run_py(self.scripts(kind) / CLIENT, ["--db", db, *args], env=self.env(where, **extra_env), cwd=where)

    def backlog(self, where: Path, db: Path, *args) -> Ran:
        return run_py(self.scripts("real") / BACKLOG, ["--db", db, *args], env=self.env(where), cwd=where)


# ═══ ПОМОЩНИКИ СЛУЧАЕВ ══════════════════════════════════════════════════════════════════════════════════════
def new_class(run: Run, where: Path, db: Path, key: str) -> None:
    """Класс заводит служба событием вида new-task: оно меру не роняет и в близкие промахи не идёт."""
    r = run.improve(where, db, "add", "--actor", ACTOR, "--kind", "new-task", "--class", key, "--text", "событие пробы")
    if r.code != 0 or class_state(db, key) != "new":
        raise RuntimeError(f"класс {key} не заведён: improve.py add код {r.code}{tail(r)}")


def measure_args(key: str, *, kind: str = "check", layer: str = "cause", track: str | None = None) -> list:
    # Чья мера — contour: у меры pack с этапа 6 обязателен --role (ImproveBody.Pack.cs), а эта приёмка судит закрытие.
    # Слово о цене разбора — --own-hand: без него оценка отказывает (выпуск 19.12), а цену эта приёмка не судит
    args = ["assess", key, "--actor", ACTOR, "--measure", "--title", "мера пробы", "--layer", layer, "--kind", kind,
            "--whose", "contour", "--body", BODY, "--own-hand"]
    if kind != "text":
        args += ["--check", CHECK, "--due", utc(days=1)]
    if track is not None:
        args += ["--track", track]
    return args


def assess(run: Run, where: Path, db: Path, key: str, **kw) -> Ran:
    return run.improve(where, db, *measure_args(key, **kw))


def measured(run: Run, where: Path, db: Path, key: str, *, kind: str = "check", layer: str = "cause",
             due_past: bool = False, fresh: bool = True) -> int:
    """Класс с мерой (служба: add и assess); час записи меры сдвинут на 10 минут назад — события после него «позже
    меры»; due_past — срок проверки минуту назад. Возврат — номер карточки-меры. Отказ — сбой случая."""
    if fresh:
        new_class(run, where, db, key)
    r = assess(run, where, db, key, kind=kind, layer=layer)
    cards = cards_of(db, key)
    if r.code != 0 or not cards:
        raise RuntimeError(f"мера класса {key} не записана: assess код {r.code}{tail(r)}")
    set_measure(db, cards[-1], created_at=utc(minutes=-10), check_due=utc(minutes=-1) if due_past else None)
    return cards[-1]


def event(run: Run, where: Path, db: Path, key: str, kind: str) -> Ran:
    return run.improve(where, db, "add", "--actor", ACTOR, "--kind", kind, "--class", key, "--text", f"{kind} пробы")


def settle(run: Run, where: Path, db: Path, key: str | None = None, *, apply: bool = False) -> Ran:
    return run.improve(where, db, "settle", *([key] if key else []), "--actor", ACTOR, *(["--apply"] if apply else []))


def refused(r: Ran, db: Path, before: str, words: str) -> tuple:
    """Отказ: код 1, база та же, words — в потоке ошибок. → (годится ли, подробность)."""
    same = fingerprint(db) == before
    ok = r.code == 1 and same and words in r.err
    return ok, (f"код {r.code}, база {'та же' if same else 'ИЗМЕНИЛАСЬ'}, «{words}» {said(words in r.err)}"
                + ("" if ok else tail(r)))


def line_of(out: str, card: int) -> str:
    """Строка вывода сверки о карточке-мере (или пусто)."""
    marker = f"· карточка {card}:"
    return next((x for x in out.splitlines() if marker in x), "")


# ═══ СЛУЧАИ: каждый → (True / False, подробность) ═══════════════════════════════════════════════════════════
def case_1(run: Run) -> tuple:
    step = run.scripts("step") / STEP_FILE
    notes, ok = [], True
    where, db = run.base("step-apply", "pre4")
    env = case_env(where, container=None)
    r1 = run_py(step, ["--db", db], env=env, cwd=where)
    have = set(OUTCOME_COLUMNS) & columns(db, "improve_measures")
    journal = read_rows(db, "SELECT COUNT(*) FROM schema_migrations WHERE version = ?", STEP)[0][0]
    good = r1.code == 0 and "ПРИМЕНЕНО" in r1.out and have == set(OUTCOME_COLUMNS) and journal == 1
    ok &= good
    notes.append(f"применение: код {r1.code}, столбцов {len(have)} из 3, строк журнала {journal}" + ("" if good else tail(r1)))
    before = file_sha(db)
    r2 = run_py(step, ["--db", db], env=env, cwd=where)
    same = file_sha(db) == before
    good = r2.code == 0 and "уже сведено" in r2.out and same
    ok &= good
    notes.append(f"повтор: код {r2.code}, «уже сведено» {said('уже сведено' in r2.out)}, файл "
                 f"{'тот же' if same else 'ИЗМЕНИЛСЯ'}" + ("" if good else tail(r2)))
    where2, db2 = run.base("step-partial", "pre4")
    con = sqlite3.connect(str(db2))
    con.execute("ALTER TABLE improve_measures ADD COLUMN outcome TEXT")   # прерванный прогон: один столбец из трёх
    con.commit()
    con.close()
    before = fingerprint(db2)
    r3 = run_py(step, ["--db", db2], env=case_env(where2, container=None), cwd=where2)
    good, detail = refused(Ran(r3.code, r3.out, r3.err), db2, before, "часть столбцов")
    ok &= good
    notes.append(f"часть столбцов: {detail}")
    where3, db3 = run.base("step-dry", "pre4")
    before = file_sha(db3)
    r4 = run_py(step, ["--db", db3, "--dry-run"], env=case_env(where3, container=None), cwd=where3)
    same = file_sha(db3) == before
    good = r4.code == 0 and "ВХОЛОСТУЮ" in r4.out and same and not (set(OUTCOME_COLUMNS) & columns(db3, "improve_measures"))
    ok &= good
    notes.append(f"--dry-run: код {r4.code}, файл {'тот же' if same else 'ИЗМЕНИЛСЯ'}" + ("" if good else tail(r4)))
    return ok, " · ".join(notes)


def case_2(run: Run) -> tuple:
    where, db = run.base("event-hour")
    key = "probe:hour"
    card = measured(run, where, db, key)
    set_measure(db, card, created_at=utc(hours=1))          # мера «позже» событий: add их не судит
    for _ in range(2):
        r = event(run, where, db, key, "failure")
        if r.code != 0:
            return False, f"сбой не записан: код {r.code}" + tail(r)
    fails = failures(db, key)
    if len(fails) != 2 or outcome(db, card)[0] is not None:
        return False, f"сбоев {len(fails)}, исход после add {outcome(db, card)[0]} (ждали пусто: мера была «позже»)"
    last_at, first_id, first_at = max(at for _id, at in fails), fails[0][0], min(at for _id, at in fails)
    set_measure(db, card, created_at=last_at)              # тот же час, что у последнего сбоя
    before = fingerprint(db)
    r1 = settle(run, where, db, key)
    line1 = line_of(r1.out, card)
    ok1 = (r1.code == 0 and fingerprint(db) == before and "failed" not in line1 and "не проверена" in line1)
    set_measure(db, card, created_at=shift(first_at, seconds=-1))   # секундой раньше первого сбоя
    r2 = settle(run, where, db, key, apply=True)
    got = outcome(db, card)
    log = class_log(db, key)
    note = f"event: {first_id}"
    ok2 = (r2.code == 0 and got == ("failed", note, first_at) and class_state(db, key) == "failed"
           and log[-1] == ("measured", "failed", f"{note} · card {card}"))
    return ok1 and ok2, (f"тот же час: код {r1.code}, строка «{plain(line1.strip())[:90]}» · секундой позже: код "
                         f"{r2.code}, исход {got}, ждали ('failed', '{note}', '{first_at}'), состояние "
                         f"{class_state(db, key)}, журнал {log[-1] if log else '—'}"
                         + ("" if ok1 else tail(r1)) + ("" if ok2 else tail(r2)))


def case_3(run: Run) -> tuple:
    where, db = run.base("event-kind")
    notes, ok = [], True
    key = "probe:kind"
    card = measured(run, where, db, key)
    for kind in ("near-miss", "new-task"):
        r = event(run, where, db, key, kind)
        good = r.code == 0 and outcome(db, card)[0] is None and class_state(db, key) == "measured"
        ok &= good
        notes.append(f"{kind}: код {r.code}, исход {outcome(db, card)[0]}, состояние {class_state(db, key)}"
                     + ("" if good else tail(r)))
    r = event(run, where, db, key, "failure")
    fid, fat = failures(db, key)[-1] if failures(db, key) else (None, None)
    got = outcome(db, card)
    log = class_log(db, key)
    said_line = all(w in r.out for w in ("не удержала", f"improve.py assess {key}", f"карточка {card} не закрыта",
                                         "закрой её"))
    good = (r.code == 0 and got == ("failed", f"event: {fid}", fat) and class_state(db, key) == "failed"
            and log[-1] == ("measured", "failed", f"event: {fid}") and said_line)
    ok &= good
    notes.append(f"failure: исход {got}, состояние {class_state(db, key)}, строка роли {said(said_line)}"
                 + ("" if good else tail(r)))
    key2 = "probe:kind-gap"
    card2 = measured(run, where, db, key2)
    r = event(run, where, db, key2, "tool-gap")
    got = outcome(db, card2)
    good = r.code == 0 and got[0] == "failed" and class_state(db, key2) == "failed"
    ok &= good
    notes.append(f"tool-gap: исход {got[0]}, состояние {class_state(db, key2)}" + ("" if good else tail(r)))
    return ok, " · ".join(notes)


def case_4(run: Run) -> tuple:
    where, db = run.base("measure-layer")
    notes, ok = [], True
    for key, layer, want in (("probe:layer-hold", "containment", None), ("probe:layer-cause", "cause", "failed")):
        card = measured(run, where, db, key, layer=layer)
        r = event(run, where, db, key, "failure")
        got = outcome(db, card)[0]
        state = class_state(db, key)
        good = r.code == 0 and got == want and state == ("failed" if want else "measured")
        ok &= good
        notes.append(f"{layer}: исход {got}, состояние {state}" + ("" if good else tail(r)))
    return ok, " · ".join(notes)


def case_5(run: Run) -> tuple:
    where, db = run.base("class-state")
    notes, ok = [], True
    for key, prep in (("probe:state-new", "new"), ("probe:state-assessed", "assessed")):
        new_class(run, where, db, key)
        if prep == "assessed":
            r = run.improve(where, db, "assess", key, "--actor", ACTOR, "--skip", "--reason", "проба", "--own-hand")
            if r.code != 0:
                return False, f"--skip код {r.code}" + tail(r)
        card = seat_measure(db, key, kind="check", layer="cause", check_due=utc(days=1), created_at=utc(minutes=-10))
        r = event(run, where, db, key, "failure")
        good = r.code == 0 and outcome(db, card)[0] is None and class_state(db, key) == prep
        ok &= good
        notes.append(f"{prep} с подложенной мерой: исход {outcome(db, card)[0]}, состояние {class_state(db, key)}"
                     + ("" if good else tail(r)))
    key = "probe:state-measured"
    card = measured(run, where, db, key)
    r = event(run, where, db, key, "failure")
    good = r.code == 0 and outcome(db, card)[0] == "failed" and class_state(db, key) == "failed"
    ok &= good
    notes.append(f"measured: исход {outcome(db, card)[0]}, состояние {class_state(db, key)}" + ("" if good else tail(r)))
    return ok, " · ".join(notes)


def case_6(run: Run) -> tuple:
    where, db = run.base("no-step", "pre4")
    key = "probe:no-step"
    new_class(run, where, db, key)
    # Шаги цены разбора стоят в STEPS после шага исхода, но от него не зависят; без них оценка отказывает (выпуск
    # 19.12) — на базу «без исхода» они ставятся здесь, из копии scripts шага: мера ложится, шаг исхода остаётся не применён
    for cost_step in COST_STEPS:
        rs = run_py(run.scripts("step") / "migrations" / f"{cost_step}.py", ["--db", db],
                    env=case_env(where, container=None), cwd=where)
        if rs.code != 0:
            return False, f"шаг {cost_step} на базе без исхода: код {rs.code}" + tail(rs)
    r0 = assess(run, where, db, key)
    if r0.code != 0:
        return False, f"мера без шага исхода: код {r0.code}" + tail(r0)
    before_events = len(failures(db, key))
    r1 = event(run, where, db, key, "failure")
    added = len(failures(db, key)) - before_events
    ok1 = r1.code == 0 and added == 1 and "не удержала" not in r1.out and class_state(db, key) == "measured"
    before = fingerprint(db)
    ok2, d2 = refused(settle(run, where, db, apply=True), db, before, f"шаг схемы {STEP} не применён")
    return ok1 and ok2, (f"add: код {r1.code}, событий прибавилось {added}, состояние {class_state(db, key)} · settle: {d2}"
                         + ("" if ok1 else tail(r1)))


def case_7(run: Run) -> tuple:
    where, db = run.base("text-window")
    w = measured(run, where, db, "probe:win", kind="text", due_past=True)
    f = measured(run, where, db, "probe:win-future", kind="text")
    measured(run, where, db, "probe:win-hold")                # класс «мера внесена»; последняя мера — подложенная
    hold = seat_measure(db, "probe:win-hold", kind="text", layer="containment", check_due=utc(minutes=-1),
                        created_at=utc(minutes=-5))
    done = measured(run, where, db, "probe:win-done", kind="text", due_past=True)
    set_card_status(db, done, "done")                         # текст введён, карточка закрыта done — окно судит
    # Карточка dropped у меры text — с этапа 5 своё правило сверки, его судит ⑲
    n = measured(run, where, db, "probe:win-miss", kind="text", due_past=True)
    set_measure(db, n, created_at=utc(hours=1))               # промахи — «раньше меры»: add их не судит
    for _ in range(2):
        event(run, where, db, "probe:win-miss", "near-miss")
    misses = failures(db, "probe:win-miss", kinds=("near-miss",))
    # Граница окна (этап 5): срок меры — ровно час второго промаха (входит); третий промах — секундой позже срока (не
    # входит). Час события подменять нельзя — сдвигается срок
    due = max((at for _i, at in misses), default="")
    set_measure(db, n, check_due=due)
    time.sleep(1.1)
    event(run, where, db, "probe:win-miss", "near-miss")
    late = failures(db, "probe:win-miss", kinds=("near-miss",))
    beyond = len(late) == 3 and late[-1][1] > due
    set_measure(db, n, created_at=utc(minutes=-10))           # мера раньше промахов: сверка их видит
    r = settle(run, where, db, apply=True)
    notes, ok = [], r.code == 0
    miss_note = "window; near-miss: " + ", ".join(str(i) for i, _at in misses)
    for label, card, key, want, words in (
            ("срок вышел", w, "probe:win", ("verified", "window"), "verified (window)"),
            ("срок не вышел", f, "probe:win-future", (None, None), "мера не проверена — срок не вышел"),
            ("сдерживание", hold, "probe:win-hold", (None, None), "мера сдерживания окном не проверяется"),
            ("карточка done", done, "probe:win-done", ("verified", "window"), "verified (window)"),
            ("промахи до срока включительно", n, "probe:win-miss", ("verified", miss_note), f"verified ({miss_note})")):
        got = outcome(db, card)[:2]
        line = line_of(r.out, card)
        good = got == want and words in line and len(misses) == 2 and beyond
        if want[0] == "verified":
            log = class_log(db, key)
            good = good and class_state(db, key) == "verified" and log[-1] == ("measured", "verified",
                                                                                f"{want[1]} · card {card}")
        ok &= good
        notes.append(f"{label}: исход {got}, строка {said(words in line)}")
    notes.append(f"промах позже срока: {'записан секундой позже' if beyond else 'НЕ ВЫШЕЛ за срок — граница не измерена'}")
    return ok, " · ".join(notes) + ("" if ok else tail(r))


def case_8(run: Run) -> tuple:
    where, db = run.base("check-accept")
    p = measured(run, where, db, "probe:acc-ok")
    q = measured(run, where, db, "probe:acc-none", kind="tool")
    o = measured(run, where, db, "probe:acc-open")
    s = measured(run, where, db, "probe:acc-owner")
    accepted = seat_accept(db, p, OTHER)
    seat_accept(db, o, OTHER)
    seat_accept(db, s, ACTOR)                                  # «принято» хозяина — не в счёт
    for card in (p, q, s):
        set_card_status(db, card, "done")
    r = settle(run, where, db, apply=True)
    notes, ok = [], r.code == 0
    for label, card, want, words in (
            ("done и «принято» не владельца", p, ("verified", f"accepted: {accepted}"), f"verified (accepted: {accepted})"),
            ("done без «принято»", q, (None, None), "нет «принято» не владельца"),
            ("«принято», карточка открыта", o, (None, None), "карточка не закрыта"),
            ("«принято» только хозяина", s, (None, None), "нет «принято» не владельца")):
        got = outcome(db, card)[:2]
        good = got == want and words in line_of(r.out, card)
        ok &= good
        notes.append(f"{label}: исход {got}, строка {said(words in line_of(r.out, card))}")
    return ok, " · ".join(notes) + ("" if ok else tail(r))


def case_9(run: Run) -> tuple:
    where, db = run.base("settle-show-apply")
    t = measured(run, where, db, "probe:set", kind="text", due_past=True)
    old = measured(run, where, db, "probe:set-old", kind="text", due_past=True)
    set_card_status(db, old, "done")
    new = measured(run, where, db, "probe:set-old", fresh=False)       # check, срок через сутки: ждёт, срок не вышел
    due = measured(run, where, db, "probe:set-due", due_past=True)     # check, карточка открыта: ждёт, срок вышел
    notes, ok = [], True
    before = fingerprint(db)
    r1 = settle(run, where, db)
    good = (r1.code == 0 and fingerprint(db) == before and "поставила бы verified (window)" in line_of(r1.out, t)
            and "показ, база не тронута" in r1.out)
    ok &= good
    notes.append(f"показ: код {r1.code}, база {'та же' if fingerprint(db) == before else 'ИЗМЕНИЛАСЬ'}"
                 + ("" if good else tail(r1)))
    r2 = settle(run, where, db, apply=True)
    total = ("итог: проверено 1 · не удержали 0 · ждут 2 (срок вышел 1 · срок не вышел 1) · не проверяются 0 "
             "(карточка dropped)")
    good = (r2.code == 0 and outcome(db, t)[:2] == ("verified", "window") and total in r2.out
            and outcome(db, old)[0] is None and outcome(db, new)[0] is None and outcome(db, due)[0] is None
            and not line_of(r2.out, old))
    ok &= good
    notes.append(f"--apply: исход {outcome(db, t)[:2]}, итог {said(total in r2.out)}, не последняя мера: исход "
                 f"{outcome(db, old)[0]}, строки о ней {'нет' if not line_of(r2.out, old) else 'ЕСТЬ'}"
                 + ("" if good else tail(r2)))
    before = fingerprint(db)
    r3 = settle(run, where, db, apply=True)
    same = fingerprint(db) == before
    ok &= r3.code == 0 and same
    notes.append(f"повтор --apply: код {r3.code}, база {'та же' if same else 'ИЗМЕНИЛАСЬ'}")
    return ok, " · ".join(notes)


def case_10(run: Run) -> tuple:
    where, db = run.base("second-text")
    notes, ok = [], True
    key = "probe:text-twice"
    card = measured(run, where, db, key, kind="text")
    r = event(run, where, db, key, "failure")
    said_text = "текстовая мера по этому классу больше не принимается" in r.out
    set_card_status(db, card, "done")                         # роль закрыла карточку меры
    before = fingerprint(db)
    good, detail = refused(assess(run, where, db, key, kind="text"), db, before, f"уже не удержала (карточка {card})")
    ok &= good and said_text and outcome(db, card)[0] == "failed"
    notes.append(f"text после не удержавшей text: {detail}; строка роли о text {said(said_text)}")
    r = assess(run, where, db, key, kind="check")
    good = r.code == 0 and len(cards_of(db, key)) == 2
    ok &= good
    notes.append(f"check после неё: код {r.code}, мер {len(cards_of(db, key))}" + ("" if good else tail(r)))
    key2 = "probe:text-after-tool"
    card2 = measured(run, where, db, key2, kind="tool")
    event(run, where, db, key2, "failure")
    set_card_status(db, card2, "done")
    r = assess(run, where, db, key2, kind="text")
    good = outcome(db, card2)[0] == "failed" and r.code == 0 and len(cards_of(db, key2)) == 2
    ok &= good
    notes.append(f"text после не удержавшей tool: исход tool {outcome(db, card2)[0]}, код {r.code}"
                 + ("" if good else tail(r)))
    return ok, " · ".join(notes)


def case_11(run: Run) -> tuple:
    where, db = run.base("track")
    write_rows(db, "INSERT INTO tracks (track_id, title, status) VALUES (?, 'набор пробы', 'active')", POOL)
    notes, ok = [], True

    def card_row(card: int) -> tuple:
        return tuple(read_rows(db, "SELECT status, parent_track FROM backlog WHERE id = ?", card)[0])

    for key, track, want in (("probe:track-none", None, ("frozen", None)), ("probe:track-pool", POOL, ("open", POOL))):
        new_class(run, where, db, key)
        r = assess(run, where, db, key, track=track)
        cards = cards_of(db, key)
        got = card_row(cards[-1]) if cards else ("<нет меры>", None)
        good = r.code == 0 and got == want
        ok &= good
        notes.append(f"--track {track or '—'}: карточка {got}" + ("" if good else tail(r)))
    key = "probe:track-unknown"
    new_class(run, where, db, key)
    r1 = assess(run, where, db, key, track="no-such-pool")
    r2 = run.backlog(where, db, "add", "--role", ACTOR, "--actor", ACTOR, "--title", "карточка пробы", "--body", "тело",
                     "--done-when", "критерий", "--track", "no-such-pool")
    cards = cards_of(db, key)
    via_assess = (r1.code, card_row(cards[-1]) if cards else None)
    added = read_rows(db, "SELECT status, parent_track FROM backlog WHERE title = 'карточка пробы' ORDER BY id DESC LIMIT 1")
    via_add = (r2.code, tuple(added[0]) if added else None)
    good = via_assess == via_add and via_add[1] is not None
    ok &= good
    notes.append(f"неизвестный набор: assess {via_assess}, add {via_add}" + ("" if good else tail(r1) + tail(r2)))
    return ok, " · ".join(notes)


def case_12(run: Run) -> tuple:
    where, db = run.base("show-list")
    v = measured(run, where, db, "probe:show-done", kind="text", due_past=True)
    r0 = settle(run, where, db, "probe:show-done", apply=True)
    d = measured(run, where, db, "probe:show-wait")
    set_measure(db, d, check_due=utc(minutes=-1))
    if r0.code != 0 or outcome(db, v)[0] != "verified":
        return False, f"сверка класса: код {r0.code}, исход {outcome(db, v)[0]}" + tail(r0)
    before = fingerprint(db)
    rv = run.improve(where, db, "show", "probe:show-done")
    rd = run.improve(where, db, "show", "probe:show-wait")
    rl = run.improve(where, db, "list", "--full")
    same = fingerprint(db) == before
    shown = "исход: verified (window)" in rv.out
    waits = "срок вышел — ждёт сверки: improve.py settle" in rd.out
    ok = rv.code == 0 and rd.code == 0 and rl.code == 0 and same and shown and waits
    return ok, (f"исход в show {said(shown)} · «ждёт сверки» {said(waits)} · база после show и list "
                f"{'та же' if same else 'ИЗМЕНИЛАСЬ'}" + ("" if ok else tail(rv) + tail(rd)))


def case_13(run: Run) -> tuple:
    where, db = run.base("open-measure")
    notes, ok = [], True
    a = measured(run, where, db, "probe:open-frozen")
    set_card_status(db, a, "frozen")
    before = fingerprint(db)
    good, detail = refused(assess(run, where, db, "probe:open-frozen"), db, before, f"карточка {a} (frozen)")
    ok &= good
    notes.append(f"исход пуст, карточка frozen: {detail}")
    b = measured(run, where, db, "probe:open-fell")
    event(run, where, db, "probe:open-fell", "failure")
    r = assess(run, where, db, "probe:open-fell")
    good = outcome(db, b)[0] == "failed" and r.code == 0 and len(cards_of(db, "probe:open-fell")) == 2
    ok &= good
    notes.append(f"уронена событием, карточка открыта: исход {outcome(db, b)[0]}, новая мера код {r.code}"
                 + ("" if good else tail(r)))
    c = measured(run, where, db, "probe:open-held", kind="text", due_past=True)
    settle(run, where, db, "probe:open-held", apply=True)
    r = assess(run, where, db, "probe:open-held")
    good = outcome(db, c)[0] == "verified" and r.code == 0 and len(cards_of(db, "probe:open-held")) == 2
    ok &= good
    notes.append(f"verified окном, карточка открыта: исход {outcome(db, c)[0]}, новая мера код {r.code}"
                 + ("" if good else tail(r)))
    return ok, " · ".join(notes)


def case_14(run: Run) -> tuple:
    where, db = run.base("containment-input")
    notes, ok = [], True
    key = "probe:hold-in"
    new_class(run, where, db, key)
    before = fingerprint(db)
    good, detail = refused(assess(run, where, db, key, kind="text", layer="containment"), db, before,
                           "мера сдерживания словами не проверяется — вид check или tool")
    ok &= good
    notes.append(f"text: {detail}")
    for k, kind in ((key, "check"), ("probe:hold-in-tool", "tool")):
        if k != key:
            new_class(run, where, db, k)
        r = assess(run, where, db, k, kind=kind, layer="containment")
        good = r.code == 0 and len(cards_of(db, k)) == 1
        ok &= good
        notes.append(f"{kind}: код {r.code}" + ("" if good else tail(r)))
    return ok, " · ".join(notes)


def case_15(run: Run) -> tuple:
    where, db = run.base("verified-fails")
    key = "probe:verified-fails"
    card = measured(run, where, db, key, kind="text", due_past=True)
    r0 = settle(run, where, db, key, apply=True)
    was = outcome(db, card)
    if r0.code != 0 or was[0] != "verified":
        return False, f"сверка: код {r0.code}, исход {was}" + tail(r0)
    r = event(run, where, db, key, "failure")
    fid, fat = failures(db, key)[-1]
    got = outcome(db, card)
    note = f"event: {fid} (было verified: {was[1]}, {was[2]})"
    log = class_log(db, key)
    ok = (r.code == 0 and got == ("failed", note, fat) and class_state(db, key) == "failed"
          and log[-1] == ("verified", "failed", f"event: {fid}"))
    return ok, (f"исход {got}, ждали ('failed', '{note}', '{fat}'), состояние {class_state(db, key)}, журнал "
                f"{log[-1] if log else '—'}" + ("" if ok else tail(r)))


def case_16(run: Run) -> tuple:
    where, db = run.base("client")
    log = where / "fake-log.jsonl"

    def calls() -> list:
        return [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []

    before = fingerprint(db)
    notes, ok = [], True
    r = run.improve(where, db, "settle", kind="fake", CLOSE_FAKE_LOG=log)
    good = r.code == 2 and "--actor" in r.err and not calls()
    ok &= good
    notes.append(f"settle без --actor: код {r.code}, вызовов службы {len(calls())}" + ("" if good else tail(r)))
    sent = []
    for args in (["settle", "--actor", ACTOR], ["settle", "probe:x", "--actor", ACTOR, "--apply"],
                 measure_args("probe:x", track=POOL)):
        r = run.improve(where, db, *args, kind="fake", CLOSE_FAKE_LOG=log)
        sent.append(r.code)
    got = [c["request"] for c in calls()]
    want = [("settle", False, None), ("settle", True, "probe:x")]
    good = (sent == [0, 0, 0] and len(got) == 3
            and [(g.get("cmd"), g.get("apply"), g.get("class_key")) for g in got[:2]] == want
            and got[2].get("cmd") == "assess" and got[2].get("track") == POOL)
    ok &= good
    notes.append(f"запросы: коды {sent}, settle {[(g.get('apply'), g.get('class_key')) for g in got[:2]]}, track "
                 f"{got[2].get('track') if len(got) > 2 else '—'}")
    same = fingerprint(db) == before
    ok &= same
    notes.append(f"база {'та же' if same else 'ИЗМЕНИЛАСЬ'}")
    return ok, " · ".join(notes)


def first_line(r: Ran) -> str:
    return next((x for x in r.out.splitlines() if x.strip()), "")


def fail_after(run: Run, where: Path, db: Path, key: str, card: int) -> tuple:
    """Сбой класса ПОСЛЕ меры, который add не судил: мера на час «позже», событие failure, затем мера на 10 минут
    назад — сбой оказывается после меры, а исход пуст. Возврат — (номер, час) сбоя. Отказ — сбой случая."""
    set_measure(db, card, created_at=utc(hours=1))
    r = event(run, where, db, key, "failure")
    if r.code != 0 or outcome(db, card)[0] is not None or not failures(db, key):
        raise RuntimeError(f"сбой класса {key} не подложен: add код {r.code}, исход {outcome(db, card)[0]}{tail(r)}")
    set_measure(db, card, created_at=utc(minutes=-10))
    return failures(db, key)[-1]


def case_17(run: Run) -> tuple:
    where, db = run.base("past-due-count")
    measured(run, where, db, "probe:m-due", due_past=True)       # check, карточка открыта, срок минуту назад — в счёт
    measured(run, where, db, "probe:m-later")                    # срок через сутки — не в счёт
    drop = measured(run, where, db, "probe:m-drop", due_past=True)
    set_card_status(db, drop, "dropped")                         # карточка снята — не в счёт
    old = measured(run, where, db, "probe:m-old", due_past=True)
    set_card_status(db, old, "done")                             # срок вышел, но мера не последняя у класса — не в счёт
    measured(run, where, db, "probe:m-old", fresh=False)         # последняя мера класса — срок через сутки
    # Ни одна мера стенда сверкой не решается (check без «принято» ждёт, dropped не проверяется): запись --apply число
    # не меняет, и вызовы ниже судят одну и ту же базу
    notes, ok = [], True
    head = "мер без исхода с вышедшим сроком:"
    for label, key, apply, want in (
            ("показ", None, False, f"{head} 1"),
            ("--apply", None, True, f"{head} 1"),
            ("класс со сроком минуту назад", "probe:m-due", False, f"{head} 1 (класс «probe:m-due»)"),
            ("класс со сроком через сутки", "probe:m-later", False, f"{head} 0 (класс «probe:m-later»)")):
        r = settle(run, where, db, key, apply=apply)
        got = first_line(r)
        good = r.code == 0 and got == want
        ok &= good
        notes.append(f"{label}: первая строка «{plain(got)[:80]}»" + ("" if good else f", ждали «{want}»" + tail(r)))
    return ok, " · ".join(notes)


def case_18(run: Run) -> tuple:
    where, db = run.base("card-failed")
    chk = measured(run, where, db, "probe:cf-check")
    txt = measured(run, where, db, "probe:cf-text", kind="text")   # срок не вышел: окно бы ждало
    opn = measured(run, where, db, "probe:cf-open")                # карточка открыта — другая сторона
    evt = measured(run, where, db, "probe:cf-event")
    fid, _fat = fail_after(run, where, db, "probe:cf-event", evt)
    for card in (chk, txt, evt):
        set_card_status(db, card, "failed")
    r = settle(run, where, db, apply=True)
    notes, ok = [], r.code == 0
    for label, card, key in (("check", chk, "probe:cf-check"), ("text", txt, "probe:cf-text")):
        got = outcome(db, card)[:2]
        log = class_log(db, key)
        said_line = "failed (card: failed)" in line_of(r.out, card)
        good = (got == ("failed", "card: failed") and class_state(db, key) == "failed"
                and bool(log) and log[-1] == ("measured", "failed", f"card: failed · card {card}") and said_line)
        ok &= good
        notes.append(f"{label}, карточка failed: исход {got}, состояние {class_state(db, key)}, журнал "
                     f"{log[-1] if log else '—'}, строка {said(said_line)}")
    got = outcome(db, opn)[0]
    good = got is None and class_state(db, "probe:cf-open") == "measured"
    ok &= good
    notes.append(f"карточка открыта: исход {got}, состояние {class_state(db, 'probe:cf-open')}")
    got = outcome(db, evt)[:2]
    head = (got[1] or "").split(" (")[0]
    good = got[0] == "failed" and head == f"event: {fid}"
    ok &= good
    notes.append(f"карточка failed и сбой после меры: исход {got}, ждали примечание с «event: {fid}»")
    return ok, " · ".join(notes) + ("" if ok else tail(r))


def case_19(run: Run) -> tuple:
    where, db = run.base("card-dropped")
    chk = measured(run, where, db, "probe:cd-check", due_past=True)
    txt = measured(run, where, db, "probe:cd-text", kind="text", due_past=True)
    evt = measured(run, where, db, "probe:cd-event")
    fid, _fat = fail_after(run, where, db, "probe:cd-event", evt)
    for card in (chk, txt, evt):
        set_card_status(db, card, "dropped")
    r = settle(run, where, db, apply=True)
    notes, ok = [], r.code == 0
    words = "карточка снята (dropped) — мера не проверяется"
    for label, card, key in (("check", chk, "probe:cd-check"), ("text", txt, "probe:cd-text")):
        got = outcome(db, card)[0]
        said_line = words in line_of(r.out, card)
        good = got is None and said_line and class_state(db, key) == "measured"
        ok &= good
        notes.append(f"{label}, срок вышел: исход {got}, строка {said(said_line)}, состояние {class_state(db, key)}")
    total = ("итог: проверено 0 · не удержали 1 · ждут 0 (срок вышел 0 · срок не вышел 0) · не проверяются 2 "
             "(карточка dropped)")
    ok &= total in r.out
    notes.append(f"итог {said(total in r.out)}")
    want = ("failed", f"event: {fid} (карточка dropped)")
    got = outcome(db, evt)[:2]
    ok &= got == want
    notes.append(f"сбой после меры, сверка: исход {got}, ждали {want}")
    rs = run.improve(where, db, "show", "probe:cd-check")
    shown = rs.code == 0 and "не проверяется: карточка снята (dropped)" in rs.out and "ждёт сверки" not in rs.out
    ok &= shown
    notes.append(f"show: «не проверяется» без «ждёт сверки» {said(shown)}" + ("" if shown else tail(rs)))
    # add — на своей базе: сверка с поломкой settle-redecides иначе взяла бы и эти меры
    where2, db2 = run.base("card-closed-add")
    for status in ("dropped", "failed"):
        key = f"probe:cd-add-{status}"
        card = measured(run, where2, db2, key)
        set_card_status(db2, card, status)
        ra = event(run, where2, db2, key, "failure")
        fails = failures(db2, key)
        want = ("failed", f"event: {fails[-1][0] if fails else '—'} (карточка {status})")
        got = outcome(db2, card)[:2]
        good = ra.code == 0 and got == want
        ok &= good
        notes.append(f"add при карточке {status}: исход {got}" + ("" if good else f", ждали {want}" + tail(ra)))
    return ok, " · ".join(notes) + ("" if ok else tail(r))


@dataclass
class Part:
    case: str
    real: bool
    func: object


PARTS = [
    Part("①", False, case_1), Part("②", True, case_2), Part("③", True, case_3), Part("④", True, case_4),
    Part("⑤", True, case_5), Part("⑥", True, case_6), Part("⑦", True, case_7), Part("⑧", True, case_8),
    Part("⑨", True, case_9), Part("⑩", True, case_10), Part("⑪", True, case_11), Part("⑫", True, case_12),
    Part("⑬", True, case_13), Part("⑭", True, case_14), Part("⑮", True, case_15), Part("⑯", False, case_16),
    Part("⑰", True, case_17), Part("⑱", True, case_18), Part("⑲", True, case_19),
]


def run_part(part: Part, run: Run) -> tuple:
    """(исход «pass» · «fail» · «skip», подробность)."""
    if part.real and run.exe is None:
        return "skip", f"НЕ ИЗМЕРЕНО — {run.stand.real_why}"
    try:
        ok, detail = part.func(run)
    except mezo_stand.BrokenServiceRefused:
        raise
    except Exception as e:  # noqa: BLE001 — сбой самого случая называется его провалом, а не трассой
        return "fail", f"сбой случая: {e.__class__.__name__}: {plain(str(e))[:200]}"
    return ("pass" if ok else "fail"), detail


def print_case(case: str, state: str, detail: str) -> None:
    mark = {"pass": "✅", "fail": "🔴", "skip": "⚪"}[state]
    print(f"{mark} {case} {CASE_NAMES[case]}")
    if state == "skip":
        print(f"   пропущен: не проверено: {plain(detail)}")
    else:
        print(f"   {plain(detail)}")


def anchored_service() -> list:
    """Правки копии исходников службы — помощники переключателя и все поломки — в порядке вкладывания; каждый образец
    ищется в уже правленом тексте и обязан встретиться ровно один раз (так же судит build_broken_service)."""
    edits = SWITCH_HELPERS + [(f, anchor, repl) for f, anchor, repl, _cases in SERVICE_BREAKS.values() if f]
    texts: dict = {}
    for name, anchor, replacement in edits:
        if name not in texts:
            path = SERVICE_DIR / name
            texts[name] = path.read_bytes().decode("utf-8").replace("\r\n", "\n") if path.is_file() else ""
        n = texts[name].count(anchor)
        if n != 1:
            raise Refused(f"поломку службы вложить некуда: образец встретился в {name} {n} раз, а нужно ровно 1 — "
                          f"{anchor.strip().splitlines()[0][:90]!r}")
        texts[name] = texts[name].replace(anchor, replacement)
    return edits


def anchored_scripts(name: str) -> dict:
    rel, anchor, replacement, _cases = SCRIPT_BREAKS[name]
    path = SCRIPTS / rel
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    n = text.count(anchor)
    if n != 1:
        raise Refused(f"поломку «{name}» вложить некуда: образец встретился в {rel} {n} раз, а нужно ровно 1 — "
                      f"{anchor.strip()[:90]!r}")
    return {rel: text.replace(anchor, replacement)}


def find_real_service() -> tuple:
    try:
        exe = mezo_wall.locate(SCRIPTS / CLIENT)
    except mezo_wall.WallError as e:
        return None, f"настоящей службы нет: {e}"
    return Path(exe), ""


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка исхода меры класса событий: «не удержала» и сверка мер "
                                             "(план 16, этапы 4 и 5)")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: шаг {STEP_FILE} и {CLIENT} (копии из {SCRIPTS}), тело improve и add тела backlog-write "
          f"службы ({SERVICE_DIR})")
    real_exe, real_why = find_real_service()
    print(f"   служба: {'настоящая — ' + str(real_exe) if real_exe else real_why + ' — случаи на ней НЕ ИЗМЕРЕНЫ'}")

    stand_root = mezo_stand.new("bite-improve-close-")
    stand = Stand(stand_root, real_exe, real_why)
    try:
        service_edits = anchored_service()
        script_texts = {name: anchored_scripts(name) for name in SCRIPT_BREAKS}
        stand.build_bases()
    except Refused as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)

    clean = Run(stand, "clean", {}, real_exe)
    results = {p.case: run_part(p, clean) for p in PARTS}
    if not a.break_name:
        for p in PARTS:
            print_case(p.case, *results[p.case])
    print()

    # Копия службы со всеми поломками — одна сборка; без переключателя она обязана вести себя как чистая
    broken_exe, control_failed = None, []
    service_names = [n for n in names if n in SERVICE_BREAKS]
    if service_names and real_exe is not None:
        try:
            broken_exe = mezo_stand.build_broken_service(SCRIPTS / CLIENT, service_edits,
                                                         stand.root / "runs" / "broken-service")
        except mezo_stand.BrokenServiceRefused as e:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: копия службы с нарочными поломками не построена: {plain(str(e))[:300]}. "
                  "Это не «поймана» и не «прошла».")
            return mezo_stand.finish(2)

    # Контроль и поломки идут ОДНОВРЕМЕННО (WORKERS прогонов): у каждого свои каталоги, базы и копии scripts, служба —
    # отдельный процесс на вызов; печать — после, в прежнем порядке. Так шаг CI короче при том же числе вызовов.
    def rerun(run: Run, parts: list) -> dict:
        return {p.case: run_part(p, run) for p in parts}

    jobs, control_job = {}, None
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        if broken_exe is not None:
            control_job = pool.submit(rerun, Run(stand, "control", {}, broken_exe, exe_is_broken=True),
                                      [p for p in PARTS if p.real])
        for name in names:
            if name in SERVICE_BREAKS:
                if broken_exe is None:
                    continue
                run = Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
                parts = [p for p in PARTS if p.real]
            else:
                # Шаг схемы служба не зовёт, а базы стенда строятся из исходных scripts: поломке шага хватает случаев
                # без службы. Поломка клиента — во всех случаях: клиент зовут все.
                run = Run(stand, f"break-{name}", script_texts[name], real_exe)
                parts = [p for p in PARTS if not p.real or SCRIPT_BREAKS[name][0] == CLIENT]
            jobs[name] = pool.submit(rerun, run, parts)
    if control_job is not None:
        for case, (state, detail) in control_job.result().items():
            if state != "pass":
                control_failed.append(case)
                print(f"🔴 контроль: копия с поломками без переключателя провалила {case} — {plain(detail)}")
        if not control_failed:
            print("   контроль: копия службы с поломками без переключателя прошла все случаи, как чистая служба")

    caught = skipped_breaks = 0
    caught_lines, skipped_break_names = [], []
    for name in names:
        service_break = name in SERVICE_BREAKS
        expected = SERVICE_BREAKS[name][3] if service_break else SCRIPT_BREAKS[name][3]
        if name not in jobs:
            skipped_breaks += 1
            skipped_break_names.append(f"поломка {name}")
            print(f"⚪ нарочная поломка «{name}»: ждали ровно {' '.join(sorted(expected))}")
            print(f"   пропущен: не проверено: НЕ ИЗМЕРЕНО — {real_why}")
            continue
        res = dict(results)
        res.update(jobs[name].result())
        red = {c for c, (state, _d) in res.items() if state == "fail"}
        exact = red == expected
        caught += exact
        print(f"{'✅' if exact else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(red)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}")
        for case in sorted(red | expected):
            state, detail = res[case]
            if state == "fail" or case in expected:
                print(f"   {case}: {plain(detail)}")
        if exact:
            caught_lines.append(f"   поломка «{name}» поймана случаем {' '.join(sorted(expected))}")

    cases_total = len(PARTS)
    passed = sum(1 for state, _d in results.values() if state == "pass")
    failed = [c for c, (state, _d) in results.items() if state == "fail"]
    skipped = [c for c, (state, _d) in results.items() if state == "skip"]
    measured_breaks = len(names) - skipped_breaks
    print()
    for line in caught_lines:
        print(line)
    if failed or control_failed or caught != measured_breaks:
        print(f"🔴 НЕ ПРИНЯТА — ИТОГ: случаев пройдено {passed} из {cases_total}"
              + (f", провалено {len(failed)} ({' '.join(failed)})" if failed else "")
              + (f" · контроль копии с поломками провалил {' '.join(control_failed)}" if control_failed else "")
              + f" · нарочных поломок провалили ровно свой случай {caught} из {measured_breaks}")
        return mezo_stand.finish(1)
    if skipped or skipped_breaks:
        total_skips = len(skipped) + skipped_breaks
        print(f"✅ ПРИНЯТА — пройдено {passed + caught}, не проверено {total_skips}; код 2 · случаев пройдено "
              f"{passed} из {cases_total} · нарочных поломок поймано ровно своим случаем {caught} из {len(names)}")
        print(f"⚪ не проверено {total_skips}: " + " · ".join(skipped + skipped_break_names))
        declare_skips = getattr(mezo_stand, "accepted_with_skips", None)
        if declare_skips is not None:
            declare_skips()
        return mezo_stand.finish(2)
    print(f"✅ ПРИНЯТА — ИТОГ: случаев пройдено {passed} из {cases_total} · нарочных поломок провалили ровно свой "
          f"случай {caught} из {len(names)}")
    return mezo_stand.finish(0)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
