#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-improve-measure.py — приёмка первой оценки класса событий: «меру не вводим» или мера (план 16, этап 3; цена
разбора --tokens — этап 5; слово о цене обязательно, --tokens N либо --own-hand — выпуск 19.12).

    python vnext/prototype/bite-improve-measure.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-improve-measure.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Шаг схемы scripts/migrations/20261213-improve-measures.py (таблица improve_measures), тонкий клиент
scripts/improve.py (подкоманда assess) с телом improve службы (vnext/service/GordiWall/ImproveBody.Assess.cs, строка
меры в show — ImproveBody.cs) и отказ backlog.py add по метке, начинающейся на «improv» (BacklogWriteBody.Add.cs).
База — своя, во временном каталоге mezo_stand: файл схемы пакета (самый свежий schema/mezosync_v*.sql) и шаги STEPS из
scripts/schema_step_order.py. Пять баз: «без таблиц событий» (до шага этапа 1, 20261212-improve-events), «без таблицы
мер» (до шага этапа 3), «без цены» (до шага этапа 5, 20261213-improve-cost: столбец cost_tokens журнала класса), «без
вида цены» (до шага выпуска 19.12, 20261219-improve-cost-kind: столбец cost_kind) и полная. Слово о цене разбора (этап 5,
выпуск 19.12): у assess ровно один из ключей --tokens N (tokens помощников) и --own-hand (своей рукой), строка «цена
разбора» в выводе assess и в show (ImproveBody.cs). Шаг цены испытывается здесь только как условие отказа, шаг вида
цены — ещё и своим CHECK (случай ㉗); оба применяются при постройке баз (ответил не кодом 0 — «НЕ ЗАПУСТИЛАСЬ»).
Классы событий заводятся программой improve.py add (служба), карточки и строки мер для случая ⑦ и состояние
карточки-меры в ⑭ — прямой записью в backlog и improve_measures (за прямую запись приёмка названа видом «стенд» в
перечне vnext/tools/wall-writers.txt проверки guard-wall-writers.py); в improve_classes и improve_events приёмка прямо
не пишет, в improve_class_log — только случай ㉗ (CHECK столбца cost_kind, без службы). Испытуемое зовётся программами
из КОПИЙ каталога scripts пакета. Живой базы приёмка не касается.

СЛОИ СЛУЖБЫ — как у bite-card-close-answer.py:
  настоящая ... сборка пакета для текущих исходников (mezo_wall.locate от scripts/improve.py пакета). Её нет — случаи
                на ней печатают «НЕ ИЗМЕРЕНО» (третий исход, см. ниже). Приёмка службу НЕ собирает.
  подставная .. рядом с копией scripts лежит wall-origin.txt, называющий интерпретатор Python; в каталоге случая —
                файл «body»: дописывает полученный запрос в журнал случая и выходит кодом 0. Так видно, звал ли клиент
                службу вовсе (случай ⑪), — без сборки службы.

Случаи (строка итога на каждый, всего 27). Оценивает роль ALPHA; случаи не о цене зовут оценку с ключом --own-hand
(без слова о цене служба отказывает) и слова о цене не судят:
  ①  шаг схемы: применяется (таблица, указатель, строка журнала схемы); посаженная строка меры переживает повтор,
     повтор отвечает «уже сведено», код 0, файл базы байт в байт тот же; --dry-run базу не трогает      [без службы]
  ②  CHECK таблицы: прямая вставка каждого своего слоя, вида и чьей меры принята; чужой слой, чужой вид, чужая чья,
     повтор номера карточки, срок без часа — отказ базы                                                   [без службы]
  ③  база без таблиц этапа 1 и база без таблицы мер — отказ --skip и --measure кодом 1 с именем шага схемы, база та
     же; тот же --skip после применения шага этапа 3 и шагов STEPS за ним (исход, цена, вид цены) — принят
  ④  класса нет — отказ --skip и --measure кодом 1 со словами «класса «…» нет», база та же; класс есть — --skip принят
  ⑤  --skip с причиной «   » — отказ, база та же; с причиной «x» — состояние assessed, одна строка журнала «skip: x»
  ⑥  --skip по новому классу принят; повтор по оценённому — отказ «уже оценён», строк журнала не прибавилось, база та же
  ⑦  новый класс с открытой мерой (карточка open) — --skip отказ с номером карточки, база та же; с закрытой (done) —
     --skip принят
  ⑧  мера из new: карточка с меткой ["improve"] и критерием = способ проверки, строка backlog_tests (способ, вид),
     строка improve_measures (слой, вид, чья, срок), состояние measured, две строки журнала (new → assessed,
     assessed → measured) с ОДНИМ часом и телом «measure: card N»; в выводе номер карточки, срок, способ и строка
     «принять меру может не хозяин карточки»
  ⑨  мера из assessed — ровно одна новая строка журнала: assessed → measured, «measure: card N»
  ⑩  запрос к телу improve напрямую (минуя перечни клиента): чужой слой, чужой вид, чужая чья — код 1, слова «не из
     перечня» и перечень допустимых, база та же; свои значения — принято
  ⑪  клиент: чужое --layer, --kind, --whose, --skip вместе с --measure, --measure без --title — код 2, служба не
     звалась; свои значения — запрос дошёл (подставная служба), с теми же слоем, видом и чьей и с own_hand; оба
     ключа цены (--tokens 7 --own-hand) клиент не судит — оба уходят в запрос, судит служба (㉔)       [без службы]
  ⑫  вид text: с --due — отказ, с --check — отказ, база та же; без них — срок = час записи + 7 суток, критерий
     карточки «окно 7 суток без нового сбоя (failure или tool-gap) класса <ключ>» записан службой (так способ
     говорит то, что судит сверка этапа 4)
  ⑬  вид check: без --check, с --check «   », без --due, со сроком минуту назад, со сроком «завтра» и с несуществующей
     датой (31 февраля через пять лет) — отказ, база та же (два последних — словами «не по форме»); срок через сутки —
     принят как дан; вид tool со сроком-датой — хранится концом суток, 23:59:59; существующая дата (28 февраля того же
     года, другой класс) — принята
  ⑭  открытая мера: карточка open и frozen — новая мера отказ с номером карточки; после done, dropped и failed — новая
     мера принята
  ⑮  backlog.py add с меткой improve, Improve, improvement и «a, improve» — отказ с готовой командой improve.py assess,
     база та же; с меткой measure и import — принято
  ⑯  show: у класса без меры строки «мера:» нет; после меры — номер карточки-меры и срок
  ⑰  тело меры из пробелов — отказ словами «тело карточки пусто» (служба, а не общий код карточки), база та же;
     тело «x» — принято
  ⑱  чья карточка-мера: без --role роль карточки и рука (created_by) — оценивающая ALPHA; с --role BETA — роль
     карточки BETA (и в выводе [BETA]), рука ALPHA
  ⑲  цена числом у меры (этап 5): --measure --tokens 1000 по новому классу — сумма cost_tokens по журналу класса ровно
     1000, слово о цене только у строки, переводящей класс в measured (строка new → assessed — без него), вид
     'tokens'; в выводе «цена разбора: 1000 tokens помощников»; show печатает ту же строку с «· оценка …»
  ⑳  граница цены: --tokens 0 — отказ кодом 1 с подсказкой «назови --own-hand, а не ноль», база та же; --tokens 1 —
     принято, цена 1 и вид 'tokens' у строки measured
  ㉑  цена числом у «меру не вводим»: --skip --tokens 300 — строка журнала «skip: проба» (→ assessed) несёт 300 и вид
     'tokens', других строк со словом о цене нет; в выводе «цена разбора: 300 tokens помощников»
  ㉒  базы без шагов цены: без шага 20261213-improve-cost (а значит и без шага вида) — отказ кодом 1 с именами обоих
     шагов и словами «до первой оценки», база та же; без одного шага 20261219-improve-cost-kind — отказ с его именем и
     теми же словами, шаг цены не назван, база та же; после шага вида из копии scripts — --tokens 5 принят
  ㉓  нет слова о цене: --measure и --skip без ключа цены — отказ кодом 1 словами «нет слова о цене разбора» с обоими
     ключами (--tokens N и --own-hand), база та же; та же мера с --own-hand — принята
  ㉔  оба ключа: --tokens 5 --own-hand — отказ службы кодом 1 словами «названы оба ключа цены разбора» с обоими ключами,
     база та же; --tokens 5 один — принят, у строки measured цена 5 и вид 'tokens'
  ㉕  своей рукой у меры: --measure --own-hand по новому классу — слово о цене только у строки measured: вид 'own-hand',
     cost_tokens пуст; в выводе «цена разбора: своей рукой (помощников не было)»; show печатает ту же строку
     с «· оценка …»
  ㉖  своей рукой у «меру не вводим»: --skip --own-hand — строка «skip: проба» несёт вид 'own-hand' с пустой ценой,
     других строк со словом о цене нет; в выводе строка «цена разбора: своей рукой (помощников не было)»
  ㉗  CHECK столбца cost_kind: шаг вида из копии scripts на базе без него применён (столбец, строка журнала схемы);
     прямая вставка в журнал класса 'tokens' с числом, 'own-hand' без числа и пустого вида без числа (строка до шага)
     принята; 'own-hand' с числом, 'tokens' без числа, вид «» и вид «Tokens» — отказ базы (IntegrityError) [без службы]

Нарочные поломки — каждая обязана провалить ровно названные случаи:
  служба (одна сборка копии исходников, переключатель — переменная среды BITE_IMPROVE_MEASURE_BREAK):
  tables-not-checked .... нет проверки таблиц этапа: отказ базы вместо слов                       → ③
  class-not-checked ..... класс не проверяется на существование                                    → ④
  reason-not-stripped ... причина не обрезается                                                   → ⑤
  skip-any-state ........ «меру не вводим» из любого состояния                                    → ⑥
  skip-ignores-open ..... «меру не вводим» не смотрит открытую меру                               → ⑦
  new-one-row ........... из new — одна строка журнала                                            → ⑧
  state-not-updated ..... состояние класса после меры не меняется                                 → ⑧
  no-tests-row .......... строки способа проверки в backlog_tests нет                             → ⑧
  assessed-two-rows ..... из assessed — две строки журнала                                        → ⑨
  layer-not-checked ..... слой службой не сверяется (остаётся CHECK базы: код 70 вместо слов)    → ⑩
  kind-not-checked ...... вид службой не сверяется (то же)                                        → ⑩
  whose-not-checked ..... чья мера службой не сверяется (то же)                                   → ⑩
  text-due-accepted ..... у вида text --due принимается                                           → ⑫
  text-check-accepted ... у вида text --check принимается                                         → ⑫
  check-not-stripped .... способ проверки не обрезается                                           → ⑬
  due-not-required ...... у видов check и tool срок не обязателен                                 → ⑬
  due-past-accepted ..... срок в прошлом принимается                                              → ⑬
  due-date-unchecked .... сверка «datetime(срок) равен сроку» убрана: 31 февраля принимается      → ⑬
  frozen-closed ......... мера с карточкой frozen считается закрытой                              → ⑭
  failed-open ........... мера с карточкой failed считается открытой                              → ⑭
  tag-case-sensitive .... add сверяет метку с учётом регистра                                     → ⑮
  tag-exact-only ........ add отказывает только метке improve дословно                            → ⑮
  show-no-measure ....... show не печатает меру                                                   → ⑯
  body-not-checked ...... тело меры службой не проверяется (отказывает общий код карточки другими
                          словами)                                                                → ⑰
  role-ignored .......... --role не учитывается: карточка — оценивающей роли                     → ⑱
  cost-both-rows ........ слово о цене пишется и в строку new → assessed                          → ⑲ ㉕
  show-no-cost .......... show не печатает цену числом (строки «своей рукой» — печатает)          → ⑲
  tokens-zero-accepted .. --tokens 0 не отказывается словами (отказывает CHECK базы, код 70)      → ⑳
  skip-cost-lost ........ у «меру не вводим» слово о цене не пишется                              → ㉑ ㉖
  cost-step-unchecked ... шаги цены не проверяются (отказ базы «нет столбца» вместо слов)         → ㉒
  cost-word-optional .... без ключа цены оценка не отказывается словами (отказ CHECK базы)        → ㉓
  both-keys-accepted .... оба ключа цены не отказываются словами (отказ CHECK базы)               → ㉔
  own-hand-kind-lost .... у --own-hand вид цены не пишется: строка без слова о цене               → ㉕ ㉖
  show-no-own-hand ...... show не печатает строки «своей рукой»                                   → ㉕
  копия scripts (служба — настоящая; шаг — без службы):
  step-no-already ....... шаг схемы: проверка «уже сведено» убрана                                → ①
  step-no-layer-check ... шаг схемы: CHECK слоя убран                                             → ②
  kind-check-dropped .... шаг вида цены: CHECK столбца cost_kind убран                            → ㉗
  layer-any-value ....... improve.py: --layer не сверяется перечнем                               → ⑪
  client-keys-exclusive . improve.py: оба ключа цены отказывает сам клиент (код 2)                → ⑪ ㉔
⚖️ ОТСТУПЛЕНИЯ — ради правила «поломка проваливает РОВНО свой случай»: ⑨ судит строки журнала, а не состояние класса
(состояние судит ⑧: иначе state-not-updated провалила бы и ⑨); ⑫ судит способ проверки по критерию карточки, а не по
строке backlog_tests (её судит ⑧: иначе no-tests-row провалила бы и ⑫); ⑭ не судит строки журнала; ⑲ не судит число
строк журнала и состояние «из какого» (иначе new-one-row провалила бы и ⑲) — только сумму цены и в какое состояние
переводит строка, несущая её; ⑳ и ㉔ не судят, какие ещё строки несут слово о цене (иначе cost-both-rows провалила
бы и их), — только то, что его несёт строка measured; ㉖ не судит show (строку «своей рукой» в show судит ㉕: иначе
show-no-own-hand провалила бы и ㉖), а show-no-cost прячет только строки с числом (иначе провалила бы и ㉕); случаи не
о цене слова о цене не судят. Два случая у четырёх поломок — по существу, а не по недосмотру: cost-both-rows (⑲ и ㉕
оба судят, что слово о цене только у строки measured, — числом и своей рукой), skip-cost-lost (㉑ ㉖ — то же у «меру
не вводим»), own-hand-kind-lost (㉕ ㉖ — вид 'own-hand' у меры и у «меру не вводим»), client-keys-exclusive (⑪ —
запрос с обоими ключами до подставной службы, ㉔ — до слов отказа настоящей).

ПОЛОМКИ СЛУЖБЫ — ОДНОЙ СБОРКОЙ, как у bite-card-close-answer.py: все вложены в одну копию исходников
(mezo_stand.build_broken_service), каждая действует, только когда BITE_IMPROVE_MEASURE_BREAK равна её имени; помощник
переключателя вкладывается в оба класса (ImproveBody и BacklogWriteBody). Одна правка копии — без переключателя:
у due-not-required срок в DueText уходит с подстановкой «?? "2999-01-01"» (с выключенным отказом компилятор с Nullable
видит, что срок может быть пуст, и копия не собралась бы); без переменной срок там всегда есть, поведение то же.
Замена own-hand-kind-lost меняет тип CostKind на string? (иначе с Nullable копия не собралась бы); без переменной
значение то же.
Без переменной копия обязана вести себя как чистая служба — это сверяет контрольный прогон всех случаев на ней
(«контроль», строкой без знака исхода).
Образец поломки не нашёлся или нашёлся не один раз (образцы вкладываются по порядку, каждый ищется в уже правленом
тексте) — «НЕ ЗАПУСТИЛАСЬ», код 2 (проверяется до прогона, и без службы тоже). Копия службы не собралась — так же.

ТРЕТИЙ ИСХОД. Случаю, которому нужна настоящая служба, при её отсутствии — «⚪ … пропущен: не проверено: НЕ ИЗМЕРЕНО …»;
поломкам службы — так же. Всё прочее прошло — итог «✅ ПРИНЯТА — пройдено N, не проверено M; код 2», пропуск объявлен
mezo_stand.accepted_with_skips. Там, где служба собрана (CI), пропусков нет: код 0 — все случаи и все поломки; 1 — нет;
2 — не смогла мерить или часть не проверена. Знаков «✅» в выводе при полном прохождении: 27 случаев + 39 поломок
(34 службы, 3 шагов схемы, 2 клиента) + строка итога = 67; «🔴» — ни одного.

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS), без
признаков сессии и без BITE_IMPROVE_MEASURE_BREAK вызывающего; домашняя и временная папки — внутри каталога случая,
MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER — каталог случая.

⚖️ ГРАНИЦЫ: две одновременные оценки одного класса, занятая база и отказ службы кодом 70 (кроме ⑩ под поломкой) здесь
не проверяются; переходы verified и failed — не этот этап; подделку имени в --actor приёмка не судит. Верно ли
названа цена, приёмка не судит, и служба этого не видит: ложное «своей рукой» проходит так же, как правдивое, —
судится только то, что слово о цене названо, ровно одно и легло в журнал.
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
EVENTS_STEP = "20261212-improve-events"     # база «без таблиц событий» — без него
STEP = "20261213-improve-measures"          # испытуемый шаг: база «без таблицы мер» — без него
STEP_FILE = f"migrations/{STEP}.py"
STEP_OBJECTS = ("improve_measures", "improve_measures_class")
COST_STEP = "20261213-improve-cost"         # шаг цены разбора (этап 5): база «без цены» — без него
KIND_STEP = "20261219-improve-cost-kind"    # шаг вида цены (выпуск 19.12): база «без вида цены» — без него
KIND_STEP_FILE = f"migrations/{KIND_STEP}.py"
FIRST_ASSESS = "до первой оценки"           # слова отказа службы без шагов цены: когда шаг применять
OWN_HAND = ("--own-hand",)                  # ключ цены у случаев не о цене: без слова о цене оценка отказывает
OWN_HAND_LINE = "цена разбора: своей рукой (помощников не было)"
SWITCH_ENV = "BITE_IMPROVE_MEASURE_BREAK"   # какая поломка копии службы включена
DROP_ENV = {"CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID",
            "CLAUDE_CODE_EXECPATH", SWITCH_ENV}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)

ACTOR = "ALPHA"
BODY = "почему случилось: проба · почему не поймали: проба · почему система позволила: проба"
CHECK = "прогон пробы проходит"
LAYERS = ("containment", "cause", "detection", "systemic")
KINDS = ("text", "check", "tool")
OWNERS = ("pack", "contour", "plugin", "role")
ACCEPT_LINE = "принять меру может не хозяин карточки"
OTHER_ROLE = "BETA"                         # чья карточка-мера, названная --role (случай ⑱)

FAKE_BODY = '''# -*- coding: utf-8 -*-
"""Подставное тело службы приёмки bite-improve-measure.py: `python body <имя тела> --request <файл>`.
Дописывает запрос в журнал MEASURE_FAKE_LOG одной строкой JSON и выходит кодом 0. Базу не открывает."""
import json
import os
import sys

args = sys.argv[1:]
with open(args[args.index("--request") + 1], encoding="utf-8") as f:
    request = json.load(f)
log = os.environ.get("MEASURE_FAKE_LOG")
if log:
    with open(log, "a", encoding="utf-8") as out:
        out.write(json.dumps({"argv": args[:1], "request": request}, ensure_ascii=False) + "\\n")
sys.exit(0)
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ ══════════════════════════════════════════════════════════════════════════════════════
# Помощник переключателя — в оба класса, которые ломаются: ImproveBody (partial, файл Assess) и BacklogWriteBody.
ASSESS = "ImproveBody.Assess.cs"
IMPROVE_CS = "ImproveBody.cs"
ADD = "BacklogWriteBody.Add.cs"


def switch_helper(file: str, anchor: str) -> tuple:
    return (file, anchor,
            "    /// <summary>Нарочная поломка приёмки bite-improve-measure.py: включена переменной среды.</summary>\n"
            "    private static bool BiteBroken(string name) =>\n"
            f"        Environment.GetEnvironmentVariable(\"{SWITCH_ENV}\") == name;\n"
            "\n" + anchor)


SWITCH_HELPERS = [switch_helper(ASSESS, "    // ───────────── слова для человека ─────────────\n"),
                  switch_helper(ADD, "    // ───────────── add ─────────────\n")]

# Поломка службы: имя → (файл в GordiWall, образец, замена, случаи). Вкладываются по порядку в ОДНУ копию исходников.
SERVICE_BREAKS = {
    "tables-not-checked": (
        ASSESS, "        if (missingTables.Count > 0)\n",
        "        if (missingTables.Count > 0 && !BiteBroken(\"tables-not-checked\"))\n", {"③"}),
    "class-not-checked": (
        ASSESS, "        if (classRow is null)\n",
        "        if (classRow is null && !BiteBroken(\"class-not-checked\"))\n", {"④"}),
    "reason-not-stripped": (
        ASSESS, "        var reason = PyText.Strip(m.Reason ?? \"\");\n",
        "        var reason = BiteBroken(\"reason-not-stripped\") ? m.Reason ?? \"\" : PyText.Strip(m.Reason ?? \"\");\n",
        {"⑤"}),
    "skip-any-state": (
        ASSESS, "        if (state is not \"new\")\n",
        "        if (state is not \"new\" && !BiteBroken(\"skip-any-state\"))\n", {"⑥"}),
    "skip-ignores-open": (
        ASSESS,
        "        var open = OpenMeasure(conn, key);\n        if (open is not null)\n"
        "            throw CardsCommon.Die(io, $\"⛔ оценка НЕ записана",
        "        var open = BiteBroken(\"skip-ignores-open\") ? null : OpenMeasure(conn, key);\n"
        "        if (open is not null)\n            throw CardsCommon.Die(io, $\"⛔ оценка НЕ записана", {"⑦"}),
    "new-one-row": (
        ASSESS, "        if (state is \"new\")\n",
        "        if ((state is \"new\" && !BiteBroken(\"new-one-row\")) || BiteBroken(\"assessed-two-rows\"))\n", {"⑧"}),
    "state-not-updated": (
        ASSESS, "        conn.Execute(SetStateSql, \"measured\", key);\n",
        "        if (!BiteBroken(\"state-not-updated\")) conn.Execute(SetStateSql, \"measured\", key);\n", {"⑧"}),
    "no-tests-row": (
        ASSESS, "        conn.Execute(\"INSERT INTO backlog_tests (backlog_id,",
        "        if (!BiteBroken(\"no-tests-row\"))\n            conn.Execute(\"INSERT INTO backlog_tests (backlog_id,",
        {"⑧"}),
    # assessed-two-rows живёт в замене new-one-row (одно место кода); своего образца у неё нет
    "assessed-two-rows": (None, None, None, {"⑨"}),
    "layer-not-checked": (
        ASSESS, "        RequireListed(io, m.Layer, \"--layer\", \"слой\", Layers, LayerWords);\n",
        "        if (!BiteBroken(\"layer-not-checked\")) RequireListed(io, m.Layer, \"--layer\", \"слой\", Layers, "
        "LayerWords);\n", {"⑩"}),
    "kind-not-checked": (
        ASSESS, "        RequireListed(io, m.MeasureKind, \"--kind\", \"вид\", MeasureKinds, MeasureKindWords);\n",
        "        if (!BiteBroken(\"kind-not-checked\")) RequireListed(io, m.MeasureKind, \"--kind\", \"вид\", MeasureKinds, "
        "MeasureKindWords);\n", {"⑩"}),
    "whose-not-checked": (
        ASSESS, "        RequireListed(io, m.Whose, \"--whose\", \"чья мера\", Owners, OwnerWords);\n",
        "        if (!BiteBroken(\"whose-not-checked\")) RequireListed(io, m.Whose, \"--whose\", \"чья мера\", Owners, "
        "OwnerWords);\n", {"⑩"}),
    "text-due-accepted": (
        ASSESS, "            if (m.Due is not null)\n",
        "            if (m.Due is not null && !BiteBroken(\"text-due-accepted\"))\n", {"⑫"}),
    "text-check-accepted": (
        ASSESS, "            if (m.Check is not null)\n",
        "            if (m.Check is not null && !BiteBroken(\"text-check-accepted\"))\n", {"⑫"}),
    "check-not-stripped": (
        ASSESS, "            method = PyText.Strip(m.Check ?? \"\");\n",
        "            method = BiteBroken(\"check-not-stripped\") ? m.Check ?? \"\" : PyText.Strip(m.Check ?? \"\");\n",
        {"⑬"}),
    # подстановка срока в DueText при выключенном отказе — сопутствующая правка SERVICE_COMPANIONS ниже
    "due-not-required": (
        ASSESS, "            if (m.Due is null)\n",
        "            if (m.Due is null && !BiteBroken(\"due-not-required\"))\n", {"⑬"}),
    "due-past-accepted": (
        ASSESS, "            if (conn.One(\"SELECT datetime(?) <= datetime(?)\", due, now)![0] is not 0L)\n",
        "            if (!BiteBroken(\"due-past-accepted\")\n"
        "                && conn.One(\"SELECT datetime(?) <= datetime(?)\", due, now)![0] is not 0L)\n", {"⑬"}),
    "due-date-unchecked": (
        ASSESS, "        if (due is null || conn.One(\"SELECT datetime(?)\", due)![0] as string != due)\n",
        "        if (due is null\n"
        "            || (!BiteBroken(\"due-date-unchecked\") && conn.One(\"SELECT datetime(?)\", due)![0] as string != due))\n",
        {"⑬"}),
    "frozen-closed": (
        ASSESS, "        var closed = string.Join(\", \", ClosedCardStatuses.Select(s => $\"'{s}'\"));\n",
        "        var closed = string.Join(\", \", ClosedCardStatuses\n"
        "            .Where(s => s != \"failed\" || !BiteBroken(\"failed-open\"))\n"
        "            .Concat(BiteBroken(\"frozen-closed\") ? new[] { \"frozen\" } : Array.Empty<string>())\n"
        "            .Select(s => $\"'{s}'\"));\n", {"⑭"}),
    # failed-open живёт в замене frozen-closed (одно место кода)
    "failed-open": (None, None, None, {"⑭"}),
    "tag-case-sensitive": (
        ADD,
        "            var measureTag = tagItems.FirstOrDefault(t => PyText.Lower(t).StartsWith(MeasureTagPrefix, "
        "StringComparison.Ordinal));\n",
        "            var measureTag = tagItems.FirstOrDefault(t =>\n"
        "            {\n"
        "                var low = BiteBroken(\"tag-case-sensitive\") ? t : PyText.Lower(t);\n"
        "                return BiteBroken(\"tag-exact-only\")\n"
        "                    ? low == MeasureTag\n"
        "                    : low.StartsWith(MeasureTagPrefix, StringComparison.Ordinal);\n"
        "            });\n", {"⑮"}),
    # tag-exact-only живёт в замене tag-case-sensitive (одно место кода)
    "tag-exact-only": (None, None, None, {"⑮"}),
    "show-no-measure": (
        IMPROVE_CS, "        foreach (var measure in measures)\n",
        "        foreach (var measure in measures.Where(_ => !BiteBroken(\"show-no-measure\")))\n", {"⑯"}),
    "body-not-checked": (
        ASSESS, "        if (PyText.Strip(body).Length == 0)\n",
        "        if (PyText.Strip(body).Length == 0 && !BiteBroken(\"body-not-checked\"))\n", {"⑰"}),
    "role-ignored": (
        ASSESS, "        var role = PyText.Strip(m.Role ?? \"\").Length > 0 ? m.Role! : a.Actor!;\n",
        "        var role = PyText.Strip(m.Role ?? \"\").Length > 0 && !BiteBroken(\"role-ignored\") ? m.Role! : a.Actor!;\n",
        {"⑱"}),
    # этап 5 и выпуск 19.12: слово о цене разбора (--tokens N либо --own-hand)
    "cost-both-rows": (
        ASSESS, "            WriteClassLog(conn, key, now, actor, \"new\", \"assessed\", note);\n",
        "            WriteClassLog(conn, key, now, actor, \"new\", \"assessed\", note,\n"
        "                BiteBroken(\"cost-both-rows\") ? m : null);\n", {"⑲", "㉕"}),
    # прячет только строки с числом: строку «своей рукой» в show судит своя поломка show-no-own-hand
    "show-no-cost": (
        IMPROVE_CS, "        foreach (var cost in costs)\n",
        "        foreach (var cost in costs.Where(c => c[3] is null || !BiteBroken(\"show-no-cost\")))\n", {"⑲"}),
    "tokens-zero-accepted": (
        ASSESS, "        if (m.Tokens is long given && given <= 0)\n",
        "        if (m.Tokens is long given && given <= 0 && !BiteBroken(\"tokens-zero-accepted\"))\n", {"⑳"}),
    "skip-cost-lost": (
        ASSESS, "        WriteClassLog(conn, key, now, actor, state, \"assessed\", $\"skip: {reason}\", m);\n",
        "        WriteClassLog(conn, key, now, actor, state, \"assessed\", $\"skip: {reason}\",\n"
        "            BiteBroken(\"skip-cost-lost\") ? null : m);\n", {"㉑", "㉖"}),
    "cost-step-unchecked": (
        ASSESS, "        if (missingCostSteps.Count > 0)\n",
        "        if (missingCostSteps.Count > 0 && !BiteBroken(\"cost-step-unchecked\"))\n", {"㉒"}),
    "cost-word-optional": (
        ASSESS, "        if (m.Tokens is null && !m.OwnHand)\n",
        "        if (m.Tokens is null && !m.OwnHand && !BiteBroken(\"cost-word-optional\"))\n", {"㉓"}),
    "both-keys-accepted": (
        ASSESS, "        if (m.Tokens is not null && m.OwnHand)\n",
        "        if (m.Tokens is not null && m.OwnHand && !BiteBroken(\"both-keys-accepted\"))\n", {"㉔"}),
    "own-hand-kind-lost": (
        ASSESS, "    private static string CostKind(AssessArgs m) => m.OwnHand ? CostKindOwnHand : CostKindTokens;\n",
        "    private static string? CostKind(AssessArgs m) =>\n"
        "        m.OwnHand ? (BiteBroken(\"own-hand-kind-lost\") ? null : CostKindOwnHand) : CostKindTokens;\n",
        {"㉕", "㉖"}),
    "show-no-own-hand": (
        IMPROVE_CS,
        "            var ownHandRows = HasCostKind(conn) ? $\" OR cost_kind = '{CostKindOwnHand}'\" : \"\";\n",
        "            var ownHandRows = HasCostKind(conn) && !BiteBroken(\"show-no-own-hand\")\n"
        "                ? $\" OR cost_kind = '{CostKindOwnHand}'\" : \"\";\n", {"㉕"}),
}
# Сопутствующие правки копии службы: без своего переключателя, поведение копии без переменной не меняют.
# due-not-required: с выключенным отказом «нет срока» компилятор (Nullable, предупреждения — ошибки) видит, что срок
# может быть null; без переключателя срок здесь всегда есть, и подстановка ничего не меняет.
SERVICE_COMPANIONS = [
    (ASSESS, "            due = DueText(conn, io, m.Due);\n",
     "            due = DueText(conn, io, m.Due ?? \"2999-01-01\");\n"),
]
# Поломки копии scripts: имя → (файл от scripts, образец, замена, случаи). Служба — настоящая (или не нужна)
SCRIPT_BREAKS = {
    "step-no-already": (
        STEP_FILE, "    if existing == set(OBJECTS):\n",
        "    if False:  # нарочная поломка: проверка «уже сведено» убрана\n", {"①"}),
    "step-no-layer-check": (
        STEP_FILE, "    layer      TEXT NOT NULL CHECK (layer IN ('containment','cause','detection','systemic')),\n",
        "    layer      TEXT NOT NULL,\n", {"②"}),
    "kind-check-dropped": (
        KIND_STEP_FILE,
        "DEFINITION = (\"TEXT CHECK (cost_kind IS NULL OR (cost_kind = 'tokens' AND cost_tokens IS NOT NULL) \"\n"
        "              \"OR (cost_kind = 'own-hand' AND cost_tokens IS NULL))\")\n",
        "DEFINITION = \"TEXT\"  # нарочная поломка: CHECK вида цены убран\n", {"㉗"}),
    "layer-any-value": (
        CLIENT, "    ass.add_argument(\"--layer\", choices=LAYERS, help=LAYER_HELP)\n",
        "    ass.add_argument(\"--layer\", help=LAYER_HELP)  # нарочная поломка: значение не сверяется перечнем\n",
        {"⑪"}),
    "client-keys-exclusive": (
        CLIENT, "    if a.cmd == \"assess\" and a.measure:\n",
        "    if a.cmd == \"assess\" and a.tokens is not None and a.own_hand:  # нарочная поломка: оба ключа судит клиент\n"
        "        ass.error(\"--tokens и --own-hand вместе не принимаются\")\n"
        "    if a.cmd == \"assess\" and a.measure:\n", {"⑪", "㉔"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(SCRIPT_BREAKS)

CASE_NAMES = {
    "①": "шаг схемы: применяется; строка меры переживает повтор «уже сведено», файл тот же; --dry-run базу не трогает",
    "②": "CHECK таблицы: свои слой, вид и чья приняты; чужие, повтор карточки и срок без часа — отказ базы",
    "③": "базы без таблиц этапа — отказ --skip и --measure с именем шага, база та же; после шагов — принято",
    "④": "класса нет — отказ «класса «…» нет», база та же; класс есть — принято",
    "⑤": "причина «   » — отказ, база та же; «x» — assessed и одна строка журнала «skip: x»",
    "⑥": "--skip по новому принят; по оценённому — отказ, строк журнала не прибавилось",
    "⑦": "открытая мера (open) — --skip отказ с номером карточки; закрытая (done) — --skip принят",
    "⑧": "мера из new: метка improve, backlog_tests, improve_measures, measured, две строки журнала одним часом",
    "⑨": "мера из assessed — одна строка журнала assessed → measured",
    "⑩": "запрос к телу напрямую: чужие слой, вид, чья — отказ словами с перечнем, база та же; свои — принято",
    "⑪": "клиент: чужие значения и --skip с --measure — код 2, служба не звалась; свои и оба ключа цены — запрос дошёл",
    "⑫": "вид text: --due и --check — отказ; без них срок + 7 суток и способ записан службой",
    "⑬": "вид check: без способа, способ из пробелов, без срока, срок в прошлом, «завтра», 31 февраля — отказ; "
         "через сутки и 28 февраля — принято",
    "⑭": "открытая мера open и frozen — отказ с номером; после done, dropped, failed — новая мера принята",
    "⑮": "backlog.py add с меткой improv* в любом регистре — отказ с командой assess; measure и import — принято",
    "⑯": "show: без меры строки нет; с мерой — номер карточки и срок",
    "⑰": "тело меры из пробелов — отказ службы «тело карточки пусто», база та же; тело «x» — принято",
    "⑱": "без --role карточка-мера оценивающей роли; с --role BETA — роль BETA, рука ALPHA",
    "⑲": "--tokens 1000 у меры: в журнале ровно 1000 и вид tokens, только у строки → measured; show печатает цену",
    "⑳": "--tokens 0 — отказ с подсказкой --own-hand, база та же; --tokens 1 — принято",
    "㉑": "--skip --tokens 300 — цена и вид tokens у строки «меру не вводим» (new → assessed)",
    "㉒": "базы без шагов цены — отказ с их именами и «до первой оценки», база та же; после шага вида — принято",
    "㉓": "без ключа цены --measure и --skip — отказ «нет слова о цене» с обоими ключами; с --own-hand — принято",
    "㉔": "--tokens 5 --own-hand — отказ службы «названы оба ключа»; --tokens 5 один — принят, вид tokens",
    "㉕": "--own-hand у меры: вид own-hand без числа только у строки → measured, строка вывода; show — «своей рукой»",
    "㉖": "--skip --own-hand — вид own-hand без числа у строки «меру не вводим», строка вывода",
    "㉗": "CHECK столбца cost_kind: число с tokens, own-hand без числа и пусто — приняты; прочее — отказ базы",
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
    """Конец вывода программы для подробности провала."""
    text = (r.err.strip() or r.out.strip()).replace("\n", " ⏎ ")
    return f" · вывод: {plain(text[-240:])}" if text else ""


def said(flag: bool) -> str:
    return "есть" if flag else "НЕТ"


def utc(**delta) -> str:
    """Час UTC со сдвигом, в виде базы «ГГГГ-ММ-ДД ЧЧ:ММ:СС»."""
    return (datetime.now(timezone.utc) + timedelta(**delta)).strftime("%Y-%m-%d %H:%M:%S")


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


def has_table(db: Path, name: str) -> bool:
    return bool(read_rows(db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", name))


def class_state(db: Path, key: str) -> str:
    rows = read_rows(db, "SELECT state FROM improve_classes WHERE class_key = ?", key)
    return rows[0][0] if rows else "<нет класса>"


def class_log(db: Path, key: str) -> list:
    """Строки журнала класса по порядку записи: (из какого состояния, в какое, час, тело)."""
    return read_rows(db, "SELECT from_state, to_state, at, note FROM improve_class_log WHERE class_key = ? ORDER BY id",
                     key)


def measures_of(db: Path, key: str) -> list:
    """Меры класса по порядку записи: (карточка, слой, вид, чья, срок, час записи)."""
    return read_rows(db, "SELECT backlog_id, layer, kind, owner, check_due, created_at FROM improve_measures "
                         "WHERE class_key = ? ORDER BY id", key)


# ═══ ПОСАДКА В БАЗУ СЛУЧАЯ: только backlog и improve_measures ════════════════════════════════════════════════
def seat_card(db: Path, status: str) -> int:
    return write_rows(db, "INSERT INTO backlog (role, title, body_md, status, tags, created_by, done_when) "
                          "VALUES (?, 'мера пробы', 'тело пробы', ?, '[\"improve\"]', ?, 'критерий пробы')",
                      ACTOR, status, ACTOR)


def seat_measure(db: Path, card: int, key: str) -> None:
    write_rows(db, "INSERT INTO improve_measures (backlog_id, class_key, layer, kind, owner, check_due, created_by) "
                   "VALUES (?, ?, 'cause', 'check', 'pack', '2030-01-01 00:00:00', ?)", card, key, ACTOR)


def set_card_status(db: Path, card: int, status: str) -> None:
    write_rows(db, "UPDATE backlog SET status = ? WHERE id = ?", status, card)


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
def load_steps() -> list:
    import importlib.util
    spec = importlib.util.spec_from_file_location("schema_step_order_for_measure", SCRIPTS / "schema_step_order.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.STEPS)


class Stand:
    """Общее для всех прогонов: пять баз и подставное тело."""

    def __init__(self, root: Path, real_exe: Path | None, real_why: str):
        self.root = root
        self.real_exe = real_exe
        self.real_why = real_why
        self.body = root / "body"
        self.body.write_text(FAKE_BODY, encoding="utf-8")
        base = root / "base"
        self.dbs = {"pre1": base / "no-event-tables.db", "pre3": base / "no-measures.db",
                    "pre-cost": base / "no-cost.db", "pre-kind": base / "no-cost-kind.db", "full": base / "full.db"}

    def build_bases(self) -> None:
        """Файл схемы, затем шаги STEPS по порядку; копии снимаются перед шагом этапа 1, перед шагом этапа 3, перед
        шагом цены этапа 5 и перед шагом вида цены выпуска 19.12 (базы «без цены» и «без вида цены» дальше не ведутся:
        шагов после снимка на них нет)."""
        schemas = sorted(SCHEMA_DIR.glob("mezosync_v*.sql"),
                         key=lambda p: int("".join(ch for ch in p.stem.split("_v")[-1] if ch.isdigit()) or 0))
        if not schemas:
            raise Refused(f"в {SCHEMA_DIR} нет ни одного mezosync_v*.sql — базу строить не из чего")
        steps = load_steps()
        for need in (EVENTS_STEP, STEP, COST_STEP, KIND_STEP):
            if need not in steps:
                raise Refused(f"шага {need} нет в STEPS scripts/schema_step_order.py — порядок шагов отстал от шага")
        at1, at3, at5 = steps.index(EVENTS_STEP), steps.index(STEP), steps.index(COST_STEP)
        at6 = steps.index(KIND_STEP)
        if at3 < at1:
            raise Refused(f"шаг {STEP} стоит в STEPS раньше {EVENTS_STEP}")
        if at5 < at3:
            raise Refused(f"шаг {COST_STEP} стоит в STEPS раньше {STEP}")
        if at6 < at5:
            raise Refused(f"шаг {KIND_STEP} стоит в STEPS раньше {COST_STEP}")
        self.dbs["pre1"].parent.mkdir()
        con = sqlite3.connect(str(self.dbs["pre1"]))
        con.executescript(schemas[-1].read_text(encoding="utf-8"))
        con.commit()
        con.close()
        env = case_env(self.root / "base-env", container=None)
        target = self.dbs["pre1"]
        for n, step in enumerate(steps):
            if n == at1:
                shutil.copyfile(target, self.dbs["pre3"])
                target = self.dbs["pre3"]
            if n == at3:
                shutil.copyfile(target, self.dbs["full"])
                target = self.dbs["full"]
            if n == at5:
                shutil.copyfile(target, self.dbs["pre-cost"])     # снимок; полная база идёт дальше
            if n == at6:
                shutil.copyfile(target, self.dbs["pre-kind"])     # снимок; полная база идёт дальше
            r = run_py(SCRIPTS / "migrations" / f"{step}.py", ["--db", target], env=env, cwd=self.root)
            if r.code != 0:
                last = ((r.err or r.out).strip().splitlines() or ["—"])[-1]
                raise Refused(f"шаг {step} пакета на своей базе ответил кодом {r.code}: {plain(last)[:200]}")

        def log_columns(db: Path) -> set:
            return {r[1] for r in read_rows(db, "PRAGMA table_info(improve_class_log)")}

        shapes = [(name, has_table(db, "improve_classes"), has_table(db, "improve_measures"),
                   "cost_tokens" in log_columns(db), "cost_kind" in log_columns(db))
                  for name, db in self.dbs.items()]
        if shapes != [("pre1", False, False, False, False), ("pre3", True, False, False, False),
                      ("pre-cost", True, True, False, False), ("pre-kind", True, True, True, False),
                      ("full", True, True, True, True)]:
            raise Refused(f"базы не разошлись по таблицам и столбцам этапов: {shapes}")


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
        """Каталог случая и база программы в нём (копия одной из баз стенда)."""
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

    def body_request(self, where: Path, request: dict, label: str) -> Ran:
        """Запрос к телу improve службы напрямую, минуя клиент и его перечни."""
        req = where / f"request-{label}.json"
        req.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([str(self.exe), "body", "improve", "--request", str(req)], capture_output=True,
                           stdin=subprocess.DEVNULL, env=self.env(where), cwd=str(where), timeout=120)
        return Ran(r.returncode, r.stdout.decode("utf-8", errors="replace"), r.stderr.decode("utf-8", errors="replace"))


def new_class(run: Run, where: Path, db: Path, key: str) -> None:
    """Класс заводит служба: improve.py add — первое событие класса, состояние new. Отказ — сбой случая."""
    r = run.improve(where, db, "add", "--actor", ACTOR, "--kind", "failure", "--class", key, "--text", "событие пробы")
    if r.code != 0 or class_state(db, key) != "new":
        raise RuntimeError(f"класс {key} не заведён: improve.py add код {r.code}{tail(r)}")


def skip(run: Run, where: Path, db: Path, key: str, reason: str, cost: tuple = OWN_HAND) -> Ran:
    """assess --skip; cost — ключи цены разбора как даны (по умолчанию --own-hand, пусто — ключа нет)."""
    return run.improve(where, db, "assess", key, "--actor", ACTOR, "--skip", "--reason", reason, *cost)


# Чья мера по умолчанию — contour: у меры pack с этапа 6 обязателен --role (ImproveBody.Pack.cs, своя приёмка
# bite-improve-pack.py), а случаи этой приёмки судят прочие проверки оценки и без получателя карточки
def measure_args(key: str, *, kind: str = "check", layer: str = "cause", whose: str = "contour",
                 check: str | None = CHECK, due: str | None = None, title: str = "мера пробы", body: str = BODY,
                 role: str | None = None, cost: tuple = OWN_HAND) -> list:
    """Аргументы assess --measure; check=None, due=None и role=None — ключа нет. Срок по умолчанию у check и tool —
    через сутки. cost — ключи цены разбора как даны, последними (по умолчанию --own-hand, пусто — ключа нет)."""
    args = ["assess", key, "--actor", ACTOR, "--measure", "--title", title, "--layer", layer, "--kind", kind,
            "--whose", whose, "--body", body]
    if role is not None:
        args += ["--role", role]
    if check is not None:
        args += ["--check", check]
    if due is not None:
        args += ["--due", due]
    elif kind != "text":
        args += ["--due", utc(days=1)]
    return args + list(cost)


def drop_flag(args: list, flag: str) -> list:
    """Аргументы без ключа flag и его значения."""
    at = args.index(flag)
    return args[:at] + args[at + 2:]


def measure(run: Run, where: Path, db: Path, key: str, **kw) -> Ran:
    return run.improve(where, db, *measure_args(key, **kw))


def refused(r: Ran, db: Path, before: str, words: str) -> tuple:
    """Отказ: код 1, база та же, words — в потоке ошибок. → (годится ли, подробность)."""
    same = fingerprint(db) == before
    ok = r.code == 1 and same and words in r.err
    return ok, (f"код {r.code}, база {'та же' if same else 'ИЗМЕНИЛАСЬ'}, «{words}» {said(words in r.err)}"
                + ("" if ok else tail(r)))


def refused_all(r: Ran, db: Path, before: str, words: tuple) -> tuple:
    """Отказ, как у refused, но в потоке ошибок обязаны быть ВСЕ слова words. → (годится ли, подробность)."""
    same = fingerprint(db) == before
    missing = [w for w in words if w not in r.err]
    ok = r.code == 1 and same and not missing
    return ok, (f"код {r.code}, база {'та же' if same else 'ИЗМЕНИЛАСЬ'}, слов {len(words) - len(missing)} из {len(words)}"
                + (f" (нет: {', '.join(missing)})" if missing else "") + ("" if ok else tail(r)))


# ═══ СЛУЧАИ: каждый → (True / False, подробность) ═══════════════════════════════════════════════════════════
def case_1(run: Run) -> tuple:
    step = run.scripts("step") / STEP_FILE
    where, db = run.base("step-apply", "pre3")
    env = case_env(where, container=None)
    notes, ok = [], True
    r1 = run_py(step, ["--db", db], env=env, cwd=where)
    have = {o for o in STEP_OBJECTS if read_rows(db, "SELECT 1 FROM sqlite_master WHERE name = ?", o)}
    journal = read_rows(db, "SELECT COUNT(*) FROM schema_migrations WHERE version = ?", STEP)[0][0]
    good = r1.code == 0 and "ПРИМЕНЕНО" in r1.out and have == set(STEP_OBJECTS) and journal == 1
    ok &= good
    notes.append(f"применение: код {r1.code}, объектов {len(have)} из {len(STEP_OBJECTS)}, строк журнала {journal}"
                 + ("" if good else tail(r1)))
    if have == set(STEP_OBJECTS):
        seat_measure(db, 1, "probe:step:row")
    before = file_sha(db)
    r2 = run_py(step, ["--db", db], env=env, cwd=where)
    rows = read_rows(db, "SELECT COUNT(*) FROM improve_measures") if has_table(db, "improve_measures") else [[0]]
    same = file_sha(db) == before
    good = r2.code == 0 and "уже сведено" in r2.out and same and rows[0][0] == 1
    ok &= good
    notes.append(f"повтор: код {r2.code}, «уже сведено» {said('уже сведено' in r2.out)}, файл "
                 f"{'тот же' if same else 'ИЗМЕНИЛСЯ'}, строк меры {rows[0][0]}" + ("" if good else tail(r2)))
    where2, db2 = run.base("step-dry", "pre3")
    before = file_sha(db2)
    r3 = run_py(step, ["--db", db2, "--dry-run"], env=case_env(where2, container=None), cwd=where2)
    have = {o for o in STEP_OBJECTS if read_rows(db2, "SELECT 1 FROM sqlite_master WHERE name = ?", o)}
    same = file_sha(db2) == before
    good = r3.code == 0 and "ВХОЛОСТУЮ" in r3.out and same and not have
    ok &= good
    notes.append(f"--dry-run: код {r3.code}, файл {'тот же' if same else 'ИЗМЕНИЛСЯ'}, объектов {len(have)}"
                 + ("" if good else tail(r3)))
    return ok, " · ".join(notes)


def case_2(run: Run) -> tuple:
    where, db = run.base("check-constraints", "pre3")
    r = run_py(run.scripts("step") / STEP_FILE, ["--db", db], env=case_env(where, container=None), cwd=where)
    if r.code != 0 or not has_table(db, "improve_measures"):
        return False, f"шаг из копии на базе случая: код {r.code}" + tail(r)
    sql = ("INSERT INTO improve_measures (backlog_id, class_key, layer, kind, owner, check_due, created_by) "
           "VALUES (?, 'probe:check:k', ?, ?, ?, ?, 'ALPHA')")
    due = "2030-01-01 00:00:00"
    own = [(LAYERS[n], KINDS[n % len(KINDS)], OWNERS[n]) for n in range(len(LAYERS))]
    taken = []
    for n, (layer, kind, owner) in enumerate(own, 1):
        try:
            write_rows(db, sql, n, layer, kind, owner, due)
            taken.append(f"{layer}/{kind}/{owner}")
        except sqlite3.Error as e:
            return False, f"своё {layer}/{kind}/{owner} — отказ базы: {e}"
    foreign = [("чужой слой", (10, "bogus", "check", "pack", due)),
               ("чужой вид", (11, "cause", "bogus", "pack", due)),
               ("чужая чья", (12, "cause", "check", "bogus", due)),
               ("повтор карточки", (1, "cause", "check", "pack", due)),
               ("срок без часа", (13, "cause", "check", "pack", "2030-01-01"))]
    passed_through = []
    for label, values in foreign:
        try:
            write_rows(db, sql, *values)
            passed_through.append(label)
        except sqlite3.IntegrityError:
            pass
    count = read_rows(db, "SELECT COUNT(*) FROM improve_measures")[0][0]
    ok = not passed_through and count == len(own)
    return ok, (f"своих принято {len(taken)} из {len(own)} ({', '.join(taken)}) · чужих прошло мимо CHECK: "
                f"{', '.join(passed_through) or 'ни одного'} · строк {count}")


def case_3(run: Run) -> tuple:
    notes, ok = [], True
    for which, need in (("pre1", EVENTS_STEP), ("pre3", STEP)):
        where, db = run.base(f"no-tables-{which}", which)
        key = f"probe:tables:{which}"
        if which == "pre3":
            new_class(run, where, db, key)
        before = fingerprint(db)
        good1, d1 = refused(skip(run, where, db, key, "проба"), db, before, need)
        good2, d2 = refused(measure(run, where, db, key), db, before, need)
        ok &= good1 and good2
        notes.append(f"база {which}: --skip {d1}; --measure {d2}")
        if which == "pre3":
            # Шаг этапа 3 и все шаги STEPS за ним (исход, цена, вид цены): без шагов цены оценка отказывает (㉒)
            steps = load_steps()
            later = steps[steps.index(STEP):]
            applied = [run_py(run.scripts("real") / "migrations" / f"{s}.py", ["--db", db],
                              env=case_env(where, container=None), cwd=where) for s in later]
            r = skip(run, where, db, key, "проба")
            good = all(x.code == 0 for x in applied) and r.code == 0 and class_state(db, key) == "assessed"
            ok &= good
            notes.append(f"после шагов {STEP} … {later[-1]} ({len(later)}): коды шагов {[x.code for x in applied]}, "
                         f"--skip код {r.code}, состояние {class_state(db, key)}"
                         + ("" if good else "".join(tail(x) for x in applied) + tail(r)))
    return ok, " · ".join(notes)


def case_4(run: Run) -> tuple:
    where, db = run.base("no-class")
    key = "probe:missing"
    before = fingerprint(db)
    words = f"класса «{key}» нет"
    ok1, d1 = refused(skip(run, where, db, key, "проба"), db, before, words)
    ok2, d2 = refused(measure(run, where, db, key), db, before, words)
    real = "probe:present"
    new_class(run, where, db, real)
    r = skip(run, where, db, real, "проба")
    ok3 = r.code == 0 and class_state(db, real) == "assessed"
    return ok1 and ok2 and ok3, (f"--skip: {d1} · --measure: {d2} · класс есть: код {r.code}, состояние "
                                 f"{class_state(db, real)}" + ("" if ok3 else tail(r)))


def case_5(run: Run) -> tuple:
    where, db = run.base("reason")
    key = "probe:reason"
    new_class(run, where, db, key)
    before = fingerprint(db)
    ok1, d1 = refused(skip(run, where, db, key, "   "), db, before, "причина пуста")
    log_before = class_log(db, key)
    r = skip(run, where, db, key, "x")
    added = class_log(db, key)[len(log_before):]
    ok2 = (r.code == 0 and class_state(db, key) == "assessed" and len(added) == 1
           and added[0][0] == "new" and added[0][1] == "assessed" and added[0][3] == "skip: x")
    return ok1 and ok2, (f"причина «   »: {d1} · причина «x»: код {r.code}, состояние {class_state(db, key)}, новых "
                         f"строк журнала {len(added)} {[(a[0], a[1], a[3]) for a in added]}"
                         + ("" if ok2 else tail(r)))


def case_6(run: Run) -> tuple:
    where, db = run.base("skip-twice")
    key = "probe:twice"
    new_class(run, where, db, key)
    r1 = skip(run, where, db, key, "меру не вводим: проба")
    rows = len(class_log(db, key))
    before = fingerprint(db)
    ok2, d2 = refused(skip(run, where, db, key, "второй раз"), db, before, "уже оценён")
    rows_after = len(class_log(db, key))
    ok = r1.code == 0 and ok2 and rows_after == rows
    return ok, (f"первая оценка: код {r1.code} · повтор: {d2}, строк журнала было {rows}, стало {rows_after}"
                + ("" if r1.code == 0 else tail(r1)))


def case_7(run: Run) -> tuple:
    where, db = run.base("skip-open-measure")
    open_key, closed_key = "probe:open", "probe:closed"
    new_class(run, where, db, open_key)
    new_class(run, where, db, closed_key)
    open_card = seat_card(db, "open")
    seat_measure(db, open_card, open_key)
    closed_card = seat_card(db, "done")
    seat_measure(db, closed_card, closed_key)
    before = fingerprint(db)
    r1 = skip(run, where, db, open_key, "проба")
    same = fingerprint(db) == before
    named = f"карточка {open_card} (open)" in r1.err
    ok1 = r1.code == 1 and same and "открытая мера" in r1.err and named
    r2 = skip(run, where, db, closed_key, "проба")
    ok2 = r2.code == 0 and class_state(db, closed_key) == "assessed"
    return ok1 and ok2, (f"мера с карточкой {open_card} (open): код {r1.code}, база {'та же' if same else 'ИЗМЕНИЛАСЬ'}, "
                         f"номер карточки {said(named)} · мера с карточкой {closed_card} (done): код {r2.code}, "
                         f"состояние {class_state(db, closed_key)}" + ("" if ok1 else tail(r1)) + ("" if ok2 else tail(r2)))


def case_8(run: Run) -> tuple:
    where, db = run.base("measure-from-new")
    key = "probe:from-new"
    new_class(run, where, db, key)
    due = utc(days=1)
    r = measure(run, where, db, key, due=due)
    rows = measures_of(db, key)
    if r.code != 0 or len(rows) != 1:
        return False, f"код {r.code}, мер {len(rows)}" + tail(r)
    card, layer, kind, owner, stored_due, _created = rows[0]
    tags, done_when = read_rows(db, "SELECT tags, done_when FROM backlog WHERE id = ?", card)[0]
    tests = read_rows(db, "SELECT title, method FROM backlog_tests WHERE backlog_id = ?", card)
    log = class_log(db, key)[1:]
    note = f"measure: card {card}"
    good_card = json.loads(tags or "[]") == ["improve"] and done_when == CHECK
    good_tests = tests == [(CHECK, "check")]
    good_row = (layer, kind, owner, stored_due) == ("cause", "check", "contour", due)
    good_state = class_state(db, key) == "measured"
    good_log = ([(x[0], x[1], x[3]) for x in log] == [("new", "assessed", note), ("assessed", "measured", note)]
                and len({x[2] for x in log}) == 1)
    good_out = all(w in r.out for w in (f"карточка-мера {card} [", f"срок проверки: {due} UTC",
                                        f"способ проверки: {CHECK}", ACCEPT_LINE))
    ok = good_card and good_tests and good_row and good_state and good_log and good_out
    return ok, (f"карточка {card}: метки {tags}, критерий {said(done_when == CHECK)} · backlog_tests {tests} · мера "
                f"{layer}/{kind}/{owner} срок {stored_due} · состояние {class_state(db, key)} · журнал "
                f"{[(x[0], x[1], x[3]) for x in log]}, часов {len({x[2] for x in log})} · вывод {said(good_out)}"
                + ("" if ok else tail(r)))


def case_9(run: Run) -> tuple:
    where, db = run.base("measure-from-assessed")
    key = "probe:from-assessed"
    new_class(run, where, db, key)
    r1 = skip(run, where, db, key, "проба")
    before = len(class_log(db, key))
    r2 = measure(run, where, db, key)
    added = class_log(db, key)[before:]
    cards = [m[0] for m in measures_of(db, key)]
    note = f"measure: card {cards[0]}" if cards else "—"
    ok = r1.code == 0 and r2.code == 0 and [(x[0], x[1], x[3]) for x in added] == [("assessed", "measured", note)]
    return ok, (f"--skip код {r1.code} · мера код {r2.code}, новых строк журнала {len(added)} "
                f"{[(x[0], x[1], x[3]) for x in added]}" + ("" if ok else tail(r1) + tail(r2)))


def assess_request(db: Path, key: str, **values) -> dict:
    """Запрос assess --measure к телу improve со всеми ключами, какие шлёт клиент; values — замены."""
    request = {"cmd": "assess", "db": str(db), "actor": ACTOR, "class_key": key, "skip": False, "measure": True,
               "reason": None, "title": "мера пробы", "layer": "cause", "measure_kind": "check", "whose": "contour",
               "body": BODY, "body_file": None, "role": None, "priority": "normal", "check": CHECK,
               "due": utc(days=1), "refs_checker": None, "python": sys.executable, "env_role": None, "track": None,
               "tokens": None, "own_hand": True}
    request.update(values)
    return request


def case_10(run: Run) -> tuple:
    where, db = run.base("body-lists")
    key = "probe:lists"
    new_class(run, where, db, key)
    notes, ok = [], True
    for field, flag, allowed in (("layer", "--layer", LAYERS), ("measure_kind", "--kind", KINDS),
                                 ("whose", "--whose", OWNERS)):
        before = fingerprint(db)
        r = run.body_request(where, assess_request(db, key, **{field: "bogus"}), field)
        same = fingerprint(db) == before
        listed = "не из перечня" in r.err and flag in r.err and all(v in r.err for v in allowed)
        good = r.code == 1 and same and listed
        ok &= good
        notes.append(f"чужое {flag}: код {r.code}, база {'та же' if same else 'ИЗМЕНИЛАСЬ'}, перечень {said(listed)}"
                     + ("" if good else tail(r)))
    r = run.body_request(where, assess_request(db, key, layer="detection", measure_kind="tool", whose="plugin"), "own")
    rows = measures_of(db, key)
    good = r.code == 0 and [m[1:4] for m in rows] == [("detection", "tool", "plugin")]
    ok &= good
    notes.append(f"свои detection/tool/plugin: код {r.code}, мер {len(rows)}" + ("" if good else tail(r)))
    return ok, " · ".join(notes)


def case_11(run: Run) -> tuple:
    where, db = run.base("client-lists")
    key = "probe:client"
    log = where / "fake-log.jsonl"

    def calls() -> list:
        return [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []

    before = fingerprint(db)
    notes, ok = [], True
    bad = [("чужое --layer", measure_args(key, layer="bogus"), "--layer"),
           ("чужое --kind", measure_args(key, kind="bogus"), "--kind"),
           ("чужое --whose", measure_args(key, whose="bogus"), "--whose"),
           ("--skip с --measure", measure_args(key) + ["--skip", "--reason", "проба"], "--skip"),
           ("--measure без --title", drop_flag(measure_args(key), "--title"), "--title")]
    for label, args, flag in bad:
        r = run.improve(where, db, *args, kind="fake", MEASURE_FAKE_LOG=log)
        good = r.code == 2 and flag in r.err and not calls()
        ok &= good
        notes.append(f"{label}: код {r.code}, вызовов службы {len(calls())}" + ("" if good else tail(r)))
    r = run.improve(where, db, *measure_args(key, layer="systemic", kind="tool", whose="role"), kind="fake",
                    MEASURE_FAKE_LOG=log)
    got = calls()
    req = got[-1]["request"] if got else {}
    good = (r.code == 0 and len(got) == 1 and got[0]["argv"] == ["improve"]
            and (req.get("cmd"), req.get("layer"), req.get("measure_kind"), req.get("whose"), req.get("skip"),
                 req.get("measure"), req.get("tokens"), req.get("own_hand"))
            == ("assess", "systemic", "tool", "role", False, True, None, True))
    ok &= good
    notes.append(f"свои значения: код {r.code}, вызовов {len(got)}, слой/вид/чья в запросе "
                 f"{req.get('layer')}/{req.get('measure_kind')}/{req.get('whose')}, own_hand {req.get('own_hand')}"
                 + ("" if good else tail(r)))
    # Оба ключа цены клиент не судит: уходят в запрос как даны, ровно ли один назван — решает служба (случай ㉔)
    r = run.improve(where, db, *measure_args(key, cost=("--tokens", "7", "--own-hand")), kind="fake",
                    MEASURE_FAKE_LOG=log)
    got = calls()
    req = got[-1]["request"] if len(got) == 2 else {}
    good = r.code == 0 and len(got) == 2 and (req.get("tokens"), req.get("own_hand")) == (7, True)
    ok &= good
    notes.append(f"оба ключа цены: код {r.code}, вызовов {len(got)}, в запросе tokens {req.get('tokens')} и own_hand "
                 f"{req.get('own_hand')}" + ("" if good else tail(r)))
    same = fingerprint(db) == before
    ok &= same
    notes.append(f"база {'та же' if same else 'ИЗМЕНИЛАСЬ'}")
    return ok, " · ".join(notes)


def case_12(run: Run) -> tuple:
    where, db = run.base("text-kind")
    key = "probe:text"
    new_class(run, where, db, key)
    before = fingerprint(db)
    ok1, d1 = refused(measure(run, where, db, key, kind="text", check=None, due=utc(days=3)), db, before,
                      "у вида text ключ --due не принимается")
    ok2, d2 = refused(measure(run, where, db, key, kind="text", check=CHECK), db, before,
                      "у вида text ключ --check не принимается")
    r = measure(run, where, db, key, kind="text", check=None)
    rows = measures_of(db, key)
    if r.code != 0 or len(rows) != 1:
        return False, f"--due: {d1} · --check: {d2} · без них: код {r.code}, мер {len(rows)}" + tail(r)
    card, _layer, kind, _owner, due, created = rows[0]
    week = read_rows(db, "SELECT datetime(?, '+7 days')", created)[0][0]
    method = f"окно 7 суток без нового сбоя (failure или tool-gap) класса {key}"
    done_when = read_rows(db, "SELECT done_when FROM backlog WHERE id = ?", card)[0][0]
    ok3 = kind == "text" and due == week and done_when == method
    return ok1 and ok2 and ok3, (f"--due: {d1} · --check: {d2} · без них: срок {due} при записи {created} "
                                 f"(ждали {week}), способ службы {said(done_when == method)}")


def case_13(run: Run) -> tuple:
    where, db = run.base("check-kind")
    key = "probe:check"
    new_class(run, where, db, key)
    # 31 февраля SQLite переносит на 3 марта; год — через пять лет, чтобы существующая дата была впереди
    year = datetime.now(timezone.utc).year + 5
    no_such_day, real_day = f"{year}-02-31", f"{year}-02-28"
    notes, ok = [], True
    before = fingerprint(db)
    for label, args, words in (("без --check", measure_args(key, check=None), "нужен способ проверки"),
                               ("--check «   »", measure_args(key, check="   "), "нужен способ проверки"),
                               ("без --due", drop_flag(measure_args(key, kind="tool"), "--due"), "нужен срок проверки"),
                               ("срок минуту назад", measure_args(key, due=utc(minutes=-1)), "не позже текущего часа"),
                               ("срок «завтра»", measure_args(key, due="завтра"), "не по форме"),
                               (f"срок {no_such_day}", measure_args(key, due=no_such_day), "не по форме")):
        good, detail = refused(run.improve(where, db, *args), db, before, words)
        ok &= good
        notes.append(f"{label}: {detail}")
    due = utc(days=1)
    r = measure(run, where, db, key, due=due)
    rows = measures_of(db, key)
    good = r.code == 0 and [m[4] for m in rows] == [due]
    ok &= good
    notes.append(f"срок через сутки: код {r.code}, сроки {[m[4] for m in rows]}" + ("" if good else tail(r)))
    key2 = "probe:tool-date"
    new_class(run, where, db, key2)
    day = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%d")
    r = measure(run, where, db, key2, kind="tool", due=day)
    rows = measures_of(db, key2)
    good = r.code == 0 and [m[4] for m in rows] == [f"{day} 23:59:59"]
    ok &= good
    notes.append(f"tool со сроком {day}: код {r.code}, хранится {[m[4] for m in rows]}" + ("" if good else tail(r)))
    key3 = "probe:real-day"
    new_class(run, where, db, key3)
    r = measure(run, where, db, key3, due=real_day)
    rows = measures_of(db, key3)
    good = r.code == 0 and [m[4] for m in rows] == [f"{real_day} 23:59:59"]
    ok &= good
    notes.append(f"срок {real_day} (другой класс): код {r.code}, хранится {[m[4] for m in rows]}"
                 + ("" if good else tail(r)))
    return ok, " · ".join(notes)


def case_14(run: Run) -> tuple:
    where, db = run.base("open-measure")
    key = "probe:reopen"
    new_class(run, where, db, key)
    first = measure(run, where, db, key)
    cards = [m[0] for m in measures_of(db, key)]
    if first.code != 0 or len(cards) != 1:
        return False, f"первая мера: код {first.code}, мер {len(cards)}" + tail(first)
    notes, ok = [], True
    for status in ("open", "frozen"):
        set_card_status(db, cards[-1], status)
        before = fingerprint(db)
        r = measure(run, where, db, key)
        same = fingerprint(db) == before
        named = f"карточка {cards[-1]} ({status})" in r.err and "открытая мера" in r.err
        good = r.code == 1 and same and named
        ok &= good
        notes.append(f"карточка {cards[-1]} {status}: код {r.code}, номер {said(named)}" + ("" if good else tail(r)))
    for status in ("done", "dropped", "failed"):
        set_card_status(db, cards[-1], status)
        r = measure(run, where, db, key)
        now = [m[0] for m in measures_of(db, key)]
        good = r.code == 0 and len(now) == len(cards) + 1
        ok &= good
        notes.append(f"карточка {cards[-1]} {status}: код {r.code}, мер {len(now)}" + ("" if good else tail(r)))
        cards = now
    return ok, " · ".join(notes)


def case_15(run: Run) -> tuple:
    where, db = run.base("add-tags")
    notes, ok = [], True

    def add(tags: str) -> Ran:
        return run.backlog(where, db, "add", "--role", ACTOR, "--actor", ACTOR, "--title", f"карточка {tags.strip()}",
                           "--body", "тело пробы", "--done-when", "критерий пробы", "--tags", tags)

    for tags in ("improve", "Improve", "improvement", "a, improve"):
        before = fingerprint(db)
        good, detail = refused(add(tags), db, before, "improve.py assess")
        ok &= good
        notes.append(f"«{tags}»: {detail}")
    for tags in ("measure", "import"):
        r = add(tags)
        good = r.code == 0 and read_rows(db, "SELECT COUNT(*) FROM backlog WHERE tags = ?", json.dumps([tags]))[0][0] == 1
        ok &= good
        notes.append(f"«{tags}»: код {r.code}" + ("" if good else tail(r)))
    return ok, " · ".join(notes)


def case_16(run: Run) -> tuple:
    where, db = run.base("show")
    key = "probe:show"
    new_class(run, where, db, key)
    r1 = run.improve(where, db, "show", key)
    bare = r1.code == 0 and "мера:" not in r1.out
    due = utc(days=1)
    r2 = measure(run, where, db, key, due=due)
    cards = [m[0] for m in measures_of(db, key)]
    r3 = run.improve(where, db, "show", key)
    line = bool(cards) and f"мера: карточка {cards[0]} (" in r3.out and f"срок проверки {due} UTC" in r3.out
    ok = bare and r2.code == 0 and r3.code == 0 and line
    return ok, (f"без меры: код {r1.code}, строки «мера:» {'нет' if bare else 'ЕСТЬ'} · мера: код {r2.code} · с мерой: "
                f"код {r3.code}, номер и срок {said(line)}" + ("" if ok else tail(r1) + tail(r3)))


def case_17(run: Run) -> tuple:
    where, db = run.base("measure-body")
    key = "probe:body"
    new_class(run, where, db, key)
    before = fingerprint(db)
    # Слова отказа — службы (тело меры), а не общего кода карточки: тот отказал бы «не хватает: тело задачи»
    ok1, d1 = refused(measure(run, where, db, key, body="   "), db, before, "тело карточки пусто")
    r = measure(run, where, db, key, body="x")
    rows = measures_of(db, key)
    body_md = read_rows(db, "SELECT body_md FROM backlog WHERE id = ?", rows[0][0])[0][0] if rows else None
    ok2 = r.code == 0 and len(rows) == 1 and body_md == "x"
    return ok1 and ok2, (f"тело «   »: {d1} · тело «x»: код {r.code}, мер {len(rows)}, тело карточки "
                         f"{said(body_md == 'x')}" + ("" if ok2 else tail(r)))


def card_owner(db: Path, key: str) -> tuple:
    """Чья карточка-мера класса и чья рука её завела: (backlog.role, backlog.created_by)."""
    rows = read_rows(db, "SELECT b.role, b.created_by FROM improve_measures m JOIN backlog b ON b.id = m.backlog_id "
                         "WHERE m.class_key = ?", key)
    return tuple(rows[0]) if rows else ("<нет меры>", "<нет меры>")


def costs_of(db: Path, key: str) -> list:
    """Строки журнала класса по порядку записи: (в какое состояние, тело, цена числом, вид цены)."""
    return read_rows(db, "SELECT to_state, note, cost_tokens, cost_kind FROM improve_class_log WHERE class_key = ? "
                         "ORDER BY id", key)


def worded(rows: list) -> list:
    """Строки журнала, несущие слово о цене разбора (число или вид): [(в какое состояние, цена числом, вид)]."""
    return [(to, cost, kind) for to, _note, cost, kind in rows if cost is not None or kind is not None]


def case_19(run: Run) -> tuple:
    where, db = run.base("cost-measure")
    key = "probe:cost"
    new_class(run, where, db, key)
    r = measure(run, where, db, key, cost=("--tokens", "1000"))
    carriers = worded(costs_of(db, key))
    total = sum(cost or 0 for _to, cost, _kind in carriers)
    said_cost = "цена разбора: 1000 tokens помощников" in r.out
    # Слово о цене — только у строки, которой оценка переводит класс (→ measured); строка new → assessed — без него
    ok1 = r.code == 0 and total == 1000 and carriers == [("measured", 1000, "tokens")] and said_cost
    rs = run.improve(where, db, "show", key)
    shown = rs.code == 0 and "цена разбора: 1000 tokens помощников · оценка " in rs.out
    return ok1 and shown, (f"--tokens 1000: код {r.code}, сумма цены по журналу {total}, строки со словом о цене "
                           f"{carriers}, строка вывода {said(said_cost)} · show: цена {said(shown)}"
                           + ("" if ok1 else tail(r)) + ("" if shown else tail(rs)))


def case_20(run: Run) -> tuple:
    where, db = run.base("cost-zero")
    key = "probe:cost-zero"
    new_class(run, where, db, key)
    before = fingerprint(db)
    ok1, d1 = refused(measure(run, where, db, key, cost=("--tokens", "0")), db, before, "назови --own-hand, а не ноль")
    r = measure(run, where, db, key, cost=("--tokens", "1"))
    carriers = worded(costs_of(db, key))
    # Судится только граница: цена 1 принята и записана строке measured. Какие ещё строки несут слово о цене — предмет ⑲
    ok2 = r.code == 0 and ("measured", 1, "tokens") in carriers
    return ok1 and ok2, (f"--tokens 0: {d1} · --tokens 1: код {r.code}, строки со словом о цене {carriers}"
                         + ("" if ok2 else tail(r)))


def case_21(run: Run) -> tuple:
    where, db = run.base("cost-skip")
    key = "probe:cost-skip"
    new_class(run, where, db, key)
    r = skip(run, where, db, key, "проба", cost=("--tokens", "300"))
    rows = costs_of(db, key)
    assessed = [(note, cost, kind) for to, note, cost, kind in rows if to == "assessed"]
    carriers = worded(rows)
    said_cost = "цена разбора: 300 tokens помощников" in r.out
    ok = (r.code == 0 and assessed == [("skip: проба", 300, "tokens")] and carriers == [("assessed", 300, "tokens")]
          and said_cost)
    return ok, (f"--skip --tokens 300: код {r.code}, строка «меру не вводим» {assessed}, строки со словом о цене "
                f"{carriers}, строка вывода {said(said_cost)}" + ("" if ok else tail(r)))


def case_22(run: Run) -> tuple:
    notes, ok = [], True
    where, db = run.base("cost-no-steps", "pre-cost")
    key = "probe:cost-no-steps"
    new_class(run, where, db, key)
    before = fingerprint(db)
    good, detail = refused_all(measure(run, where, db, key), db, before, (COST_STEP, KIND_STEP, FIRST_ASSESS))
    ok &= good
    notes.append(f"без шагов {COST_STEP} и {KIND_STEP}: {detail}")
    where2, db2 = run.base("cost-no-kind", "pre-kind")
    key2 = "probe:cost-no-kind"
    new_class(run, where2, db2, key2)
    before = fingerprint(db2)
    r = measure(run, where2, db2, key2, cost=("--tokens", "5"))
    good, detail = refused_all(r, db2, before, (KIND_STEP, FIRST_ASSESS))
    # Шаг цены на этой базе применён — назвать его значило бы гнать роль применять то, что уже есть
    good &= COST_STEP not in r.err
    ok &= good
    notes.append(f"без шага {KIND_STEP}: {detail}, шаг цены назван {said(COST_STEP in r.err)}")
    step = run_py(run.scripts("real") / KIND_STEP_FILE, ["--db", db2], env=case_env(where2, container=None), cwd=where2)
    r = measure(run, where2, db2, key2, cost=("--tokens", "5"))
    good = step.code == 0 and r.code == 0 and len(measures_of(db2, key2)) == 1
    ok &= good
    notes.append(f"после шага {KIND_STEP}: шаг код {step.code}, --tokens 5 код {r.code}, мер {len(measures_of(db2, key2))}"
                 + ("" if good else tail(step) + tail(r)))
    return ok, " · ".join(notes)


def case_23(run: Run) -> tuple:
    where, db = run.base("cost-no-word")
    key = "probe:cost-no-word"
    new_class(run, where, db, key)
    words = ("нет слова о цене разбора", "--tokens N", "--own-hand")
    before = fingerprint(db)
    ok1, d1 = refused_all(measure(run, where, db, key, cost=()), db, before, words)
    ok2, d2 = refused_all(skip(run, where, db, key, "проба", cost=()), db, before, words)
    r = measure(run, where, db, key, cost=OWN_HAND)
    ok3 = r.code == 0 and len(measures_of(db, key)) == 1
    return ok1 and ok2 and ok3, (f"--measure без ключа цены: {d1} · --skip без ключа цены: {d2} · --measure --own-hand: "
                                 f"код {r.code}, мер {len(measures_of(db, key))}" + ("" if ok3 else tail(r)))


def case_24(run: Run) -> tuple:
    where, db = run.base("cost-both-keys")
    key = "probe:cost-both-keys"
    new_class(run, where, db, key)
    before = fingerprint(db)
    ok1, d1 = refused_all(measure(run, where, db, key, cost=("--tokens", "5", "--own-hand")), db, before,
                          ("названы оба ключа цены разбора", "--tokens N", "--own-hand"))
    r = measure(run, where, db, key, cost=("--tokens", "5"))
    carriers = worded(costs_of(db, key))
    # Судится граница: один ключ принят и лёг строке measured. Какие ещё строки несут слово о цене — предмет ⑲
    ok2 = r.code == 0 and ("measured", 5, "tokens") in carriers
    return ok1 and ok2, (f"--tokens 5 --own-hand: {d1} · --tokens 5: код {r.code}, строки со словом о цене {carriers}"
                         + ("" if ok2 else tail(r)))


def case_25(run: Run) -> tuple:
    where, db = run.base("own-hand-measure")
    key = "probe:own-hand"
    new_class(run, where, db, key)
    r = measure(run, where, db, key, cost=OWN_HAND)
    carriers = worded(costs_of(db, key))
    said_cost = OWN_HAND_LINE in r.out
    # Своей рукой — вид 'own-hand' и пустое число, и тоже только у строки → measured
    ok1 = r.code == 0 and carriers == [("measured", None, "own-hand")] and said_cost
    rs = run.improve(where, db, "show", key)
    shown = rs.code == 0 and f"{OWN_HAND_LINE} · оценка " in rs.out
    return ok1 and shown, (f"--measure --own-hand: код {r.code}, строки со словом о цене {carriers}, строка вывода "
                           f"{said(said_cost)} · show: «своей рукой» {said(shown)}"
                           + ("" if ok1 else tail(r)) + ("" if shown else tail(rs)))


def case_26(run: Run) -> tuple:
    where, db = run.base("own-hand-skip")
    key = "probe:own-hand-skip"
    new_class(run, where, db, key)
    r = skip(run, where, db, key, "проба", cost=OWN_HAND)
    rows = costs_of(db, key)
    assessed = [(note, cost, kind) for to, note, cost, kind in rows if to == "assessed"]
    carriers = worded(rows)
    said_cost = OWN_HAND_LINE in r.out
    ok = (r.code == 0 and assessed == [("skip: проба", None, "own-hand")]
          and carriers == [("assessed", None, "own-hand")] and said_cost)
    return ok, (f"--skip --own-hand: код {r.code}, строка «меру не вводим» {assessed}, строки со словом о цене "
                f"{carriers}, строка вывода {said(said_cost)}" + ("" if ok else tail(r)))


def case_27(run: Run) -> tuple:
    where, db = run.base("kind-check", "pre-kind")
    r = run_py(run.scripts("step") / KIND_STEP_FILE, ["--db", db], env=case_env(where, container=None), cwd=where)
    columns = {row[1] for row in read_rows(db, "PRAGMA table_info(improve_class_log)")}
    journal = read_rows(db, "SELECT COUNT(*) FROM schema_migrations WHERE version = ?", KIND_STEP)[0][0]
    if r.code != 0 or "cost_kind" not in columns or journal != 1:
        return False, (f"шаг из копии на базе случая: код {r.code}, столбец cost_kind {said('cost_kind' in columns)}, "
                       f"строк журнала схемы {journal}" + tail(r))
    sql = ("INSERT INTO improve_class_log (class_key, actor_role, from_state, to_state, note, cost_tokens, cost_kind) "
           "VALUES ('probe:kind-check', ?, 'new', 'assessed', 'проба', ?, ?)")
    own = [("число с tokens", 5, "tokens"), ("own-hand без числа", None, "own-hand"), ("пусто без числа", None, None)]
    foreign = [("own-hand с числом", 5, "own-hand"), ("tokens без числа", None, "tokens"), ("вид «»", None, ""),
               ("вид «Tokens»", 5, "Tokens")]
    taken = []
    for label, cost, kind in own:
        try:
            write_rows(db, sql, ACTOR, cost, kind)
            taken.append(label)
        except sqlite3.Error as e:
            return False, f"своё «{label}» — отказ базы: {e}"
    passed_through = []
    for label, cost, kind in foreign:
        try:
            write_rows(db, sql, ACTOR, cost, kind)
            passed_through.append(label)
        except sqlite3.IntegrityError:
            pass
    count = read_rows(db, "SELECT COUNT(*) FROM improve_class_log WHERE class_key = 'probe:kind-check'")[0][0]
    ok = not passed_through and count == len(own)
    return ok, (f"шаг из копии: код {r.code}, строк журнала схемы {journal} · своих принято {len(taken)} из {len(own)} "
                f"({', '.join(taken)}) · чужих прошло мимо CHECK: {', '.join(passed_through) or 'ни одного'} · строк {count}")


def case_18(run: Run) -> tuple:
    where, db = run.base("measure-role")
    own_key, other_key = "probe:role-own", "probe:role-other"
    new_class(run, where, db, own_key)
    new_class(run, where, db, other_key)
    r1 = measure(run, where, db, own_key)
    r2 = measure(run, where, db, other_key, role=OTHER_ROLE)
    own, other = card_owner(db, own_key), card_owner(db, other_key)
    shown = f"[{OTHER_ROLE}]" in r2.out
    ok1 = r1.code == 0 and own == (ACTOR, ACTOR)
    ok2 = r2.code == 0 and other == (OTHER_ROLE, ACTOR) and shown
    return ok1 and ok2, (f"без --role: код {r1.code}, роль/рука {own[0]}/{own[1]} · с --role {OTHER_ROLE}: код {r2.code}, "
                         f"роль/рука {other[0]}/{other[1]}, [{OTHER_ROLE}] в выводе {said(shown)}"
                         + ("" if ok1 else tail(r1)) + ("" if ok2 else tail(r2)))


@dataclass
class Part:
    case: str
    real: bool
    func: object


PARTS = [
    Part("①", False, case_1), Part("②", False, case_2), Part("③", True, case_3), Part("④", True, case_4),
    Part("⑤", True, case_5), Part("⑥", True, case_6), Part("⑦", True, case_7), Part("⑧", True, case_8),
    Part("⑨", True, case_9), Part("⑩", True, case_10), Part("⑪", False, case_11), Part("⑫", True, case_12),
    Part("⑬", True, case_13), Part("⑭", True, case_14), Part("⑮", True, case_15), Part("⑯", True, case_16),
    Part("⑰", True, case_17), Part("⑱", True, case_18), Part("⑲", True, case_19), Part("⑳", True, case_20),
    Part("㉑", True, case_21), Part("㉒", True, case_22), Part("㉓", True, case_23), Part("㉔", True, case_24),
    Part("㉕", True, case_25), Part("㉖", True, case_26), Part("㉗", False, case_27),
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
    edits = (SWITCH_HELPERS + [(f, anchor, repl) for f, anchor, repl, _cases in SERVICE_BREAKS.values() if f]
             + SERVICE_COMPANIONS)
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
    ap = argparse.ArgumentParser(description="приёмка первой оценки класса событий: «меру не вводим» или мера "
                                             "(план 16, этап 3; цена разбора — этап 5; слово о цене обязательно — "
                                             "выпуск 19.12)")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: шаги {STEP_FILE} и {KIND_STEP_FILE}, {CLIENT} и {BACKLOG} (копии из {SCRIPTS}), тело "
          f"improve и add тела backlog-write службы ({SERVICE_DIR})")
    real_exe, real_why = find_real_service()
    print(f"   служба: {'настоящая — ' + str(real_exe) if real_exe else real_why + ' — случаи на ней НЕ ИЗМЕРЕНЫ'}")

    stand_root = mezo_stand.new("bite-improve-measure-")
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
        control = Run(stand, "control", {}, broken_exe, exe_is_broken=True)
        for p in PARTS:
            if p.real:
                state, detail = run_part(p, control)
                if state != "pass":
                    control_failed.append(p.case)
                    print(f"🔴 контроль: копия с поломками без переключателя провалила {p.case} — {plain(detail)}")
        if not control_failed:
            print("   контроль: копия службы с поломками без переключателя прошла все случаи, как чистая служба")

    caught = skipped_breaks = 0
    caught_lines, skipped_break_names = [], []
    for name in names:
        service_break = name in SERVICE_BREAKS
        expected = SERVICE_BREAKS[name][3] if service_break else SCRIPT_BREAKS[name][3]
        if service_break and broken_exe is None:
            skipped_breaks += 1
            skipped_break_names.append(f"поломка {name}")
            print(f"⚪ нарочная поломка «{name}»: ждали ровно {' '.join(sorted(expected))}")
            print(f"   пропущен: не проверено: НЕ ИЗМЕРЕНО — {real_why}")
            continue
        if service_break:
            run = Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
        else:
            run = Run(stand, f"break-{name}", script_texts[name], real_exe)
        res = dict(results)
        for p in PARTS:
            if p.real or not service_break:
                res[p.case] = run_part(p, run)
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
