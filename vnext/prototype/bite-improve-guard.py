#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-improve-guard.py — приёмка контроля и чисел механизма улучшений (план 16, этап 5).

    python vnext/prototype/bite-improve-guard.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-improve-guard.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Тонкий клиент scripts/improve.py (подкоманды guard и brief, строка «не проверялись» при коде 69) с телом
improve службы: проверка guard и строка сводки brief (vnext/service/GordiWall/ImproveBody.Watch.cs), первая строка
сверки settle (ImproveBody.Settle.cs); проверки «улучшения» и «отказы записи» в общем прогоне scripts/guard-all.py;
раздел «улучшения» стартовой сводки scripts/role-brief.py; сличение чисел с программой порогов
vnext/prototype/measure-improve-pilot.py.
База — своя, во временном каталоге mezo_stand: файл схемы пакета (самый свежий schema/mezosync_v*.sql) и шаги STEPS из
scripts/schema_step_order.py. Три базы: «без таблиц механизма» (до шага 20261212-improve-events), «без таблицы мер» (до
шага 20261213-improve-measures) и полная. Классы, события, строки журнала классов, карточки-меры, строки способа и меры
приёмка кладёт прямой записью в свою базу — ей нужны часы первого события и сроки проверки с точностью до минут, а
служба пишет час «сейчас»; поэтому приёмка названа видом «стенд» в перечне vnext/tools/wall-writers.txt проверки
guard-wall-writers.py. Живой базы приёмка не касается.
Случаи ⑦ и ⑧ (общий прогон) идут на свежем контуре: его один раз на стенд собирает scripts/init-group.py пакета
(служба — готовая сборка пакета, та же, что нашёл mezo_wall.locate), каждый из этих случаев берёт свою копию контура.
Без собранной службы контур не собирается вовсе: init-group.py собрал бы службу сам.

СЛОИ СЛУЖБЫ — как у bite-improve-close.py: настоящая — сборка пакета для текущих исходников (mezo_wall.locate); её нет —
случаи на ней «НЕ ИЗМЕРЕНО» (третий исход). Случай ⑪ службы не требует: он и изображает её отсутствие.

Случаи (строка итога на каждый, всего 13). Карточки-меры принадлежат роли OMEGA, сводку читает роль ALPHA:
  ①  класс new, первое событие 3 суток и 1 час назад, события ролей ALPHA и BETA — improve.py guard: код 1, строка
     находки с ключом, «3 сут», «ALPHA, BETA» и «improve.py assess <ключ>»
  ②  класс new, первое событие 3 суток без 1 часа назад — код 0, строк находки нет
  ③  класс assessed, первое событие 5 суток назад (строка журнала new → assessed) — код 0, строк находки нет
  ④  мера без строки способа — код 1 и строка находки; мера со способом из одних пробелов — код 1 и строка находки; та
     же мера, способ вписан — код 0
  ⑤  таблиц механизма нет — код 0, «механизм улучшений не установлен»; таблицы событий есть, таблицы мер нет, класс
     просрочен — код 1, строка находки класса и «не проверялись: нет таблицы мер»
  ⑥  guard и brief базу не меняют: отпечаток содержимого до и после каждого один (guard код 1, brief печатает строку)
  ⑦  общий прогон guard-all.py свежего контура: со снятой проверкой (--skip улучшения) и с ней — код один, число
     проверок в строке итога больше ровно на одну; класс просрочен — общий прогон проваливается и называет
     «улучшения», а со снятой проверкой код прежний. Вместе с классом кладутся два отказа записи и один сбой проверки
     записи: общий прогон печатает по одной строке с числом о том и о другом, а провалом их не считает [свежий контур]
  ⑧  время: таблицы улучшений копии контура наполнены (1000 событий, 100 классов, 50 мер со способом; объём печатается)
     — по три общих прогона со снятой проверкой и с ней, через один; разница медиан не больше 5 с, обе медианы
     печатаются                                                                                       [свежий контур]
  ⑨  строка сводки role-brief.py: таблицы улучшений пусты — N строк, строки «УЛУЧШЕНИЯ» нет; классы вне new и меры
     без вышедшего срока или с исходом (нули) — те же N строк, строки нет; просроченный класс и мера с вышедшим сроком —
     N+1 строк, в строке «классов без оценки 1 (старшему 3 сут) · мер без исхода с вышедшим сроком 1»
  ⑩  одно M в трёх местах и K с M проверки — с программой порогов: строка сводки, первая строка показа settle и строка
     программы «мер без исхода с вышедшим сроком на час замера: M»; итог guard «из них старше трёх суток K» и «мер без
     способа проверки N» — со строками программы «классов без оценки старше трёх суток на час замера: K» и «мер без
     способа проверки: N»; всё — и с числами подложенной базы (M 1, K 2, N 1). В базе: класс старше трёх суток на 30
     минут и класс, которому до них не хватает 30 минут; мера со сроком 30 минут назад и мера со сроком через 30 минут;
     класс, вышедший из new (строки журнала), и новый, оба старше трёх суток; мера со способом из одних пробелов. Нет
     файла программы — «не проверено», код 2, с её путём
  ⑪  службы нет (копия scripts без wall-origin.txt, ни дерева пакета, ни контура выше; контур случая без службы) —
     improve.py guard: код 69, «не проверялись: служба недоступна (код 69)», строк находки нет; role-brief.py — тоже
     код 69 и «НАКАЗ НЕ СОБРАН», в потоке вывода пусто: базу ей читает та же служба                     [без службы]
  ⑫  путь базы доходит до службы: на месте базы контура случая лежит другая база (таблицы улучшений пусты), сводке
     названа подложенная (--db), MEZO_FORBID_LIVE=1 — строка «классов без оценки 2 (старшему 5 сут) · мер без исхода
     с вышедшим сроком 1»: числа названной базы
  ⑬  связь M и W: settle --apply, за ним показ settle и сводка — M показа и M сводки равны W («срок вышел W») из итога
     прогона с --apply, и W = 1. В базе: мера, ждущая сверки, со сроком 2 часа назад; мера вида text, которую сверка
     проверяет окном; мера со снятой карточкой (dropped); ранняя мера с пустым исходом под более поздней мерой того же
     класса (срок поздней — через двое суток)

Нарочные поломки — каждая обязана провалить ровно названный случай:
  служба (одна сборка копии исходников, переключатель — переменная среды BITE_IMPROVE_GUARD_BREAK):
  finding-no-roles .......... строка находки не называет роли событий                              → ①
  young-reported ............ строки находки печатаются и о классах младше трёх суток              → ②
  assessed-counted .......... классом без оценки считается и класс assessed                        → ③
  methodless-inner-join ..... мера без строки способа не считается мерой без способа               → ④
  blank-method-counts ....... способ из одних пробелов считается способом                          → ④ ⑩
  tables-unchecked .......... guard не смотрит, есть ли таблицы механизма                          → ⑤
  measures-table-unchecked .. guard не смотрит, есть ли таблица мер                                → ⑤
  guard-writes .............. guard пишет в базу                                                   → ⑥
  brief-writes .............. brief пишет в базу                                                   → ⑥
  guard-slow ................ guard на наполненной базе (от 40 классов без оценки) ждёт 7 секунд   → ⑧
  brief-at-zeros ............ brief печатает строку и при нулях                                    → ⑨
  brief-m-shifted ........... brief считает M на час позже «сейчас»                                → ⑩
  settle-m-shifted .......... первая строка settle считает M на час позже «сейчас»                 → ⑩
  guard-k-shifted ........... граница «старше трёх суток» у guard сдвинута на 45 минут              → ⑩
  total-methodless .......... итог guard называет 0 мер без способа                                → ⑩
  m-not-last ................ в M идёт и мера, не последняя у класса                               → ⑬
  m-dropped-counted ......... в M идёт мера со снятой карточкой                                     → ⑬
  копия scripts:
  guard-all-no-line ......... guard-all.py: строки проверки «улучшения» нет                         → ⑦
  guard-all-no-refusals ..... guard-all.py: сводки отказов записи нет                               → ⑦
  client-no-69-line ......... improve.py: при коде 69 у guard строки «не проверялись» нет            → ⑪
  brief-no-service-zero ..... role-brief.py: службы нет — код 0 вместо 69                           → ⑪
  brief-drops-db ............ role-brief.py: улучшения считаются по базе контура, а не по названной → ⑫
⚖️ ОТСТУПЛЕНИЯ:
  · blank-method-counts проваливает два случая (④ ⑩): база ⑩ по требованию этапа держит меру со способом из одних
    пробелов. Своя поломка, проваливающая ровно ④, — methodless-inner-join.
  · ⑦ и ⑧ (общий прогон на свежем контуре) повторяются только под своими поломками (guard-all-no-line,
    guard-all-no-refusals и guard-slow); под прочими поломками и в контрольном прогоне они не повторяются — их исход
    берётся из чистого прогона: один общий прогон идёт десятки секунд, а ⑧ — шесть прогонов. Повтор ⑧ под guard-slow
    идёт после всех прочих прогонов, один: одновременные прогоны исказили бы замер времени.
  · ⑧ судит только время; что проверка в общем прогоне есть и снимается по --skip, судит ⑦.
  · В ⑨, ⑩ и ⑬ база лежит на месте базы контура случая: пропажа --db у сводки там невидима по устройству; различает её
    ⑫, где на этом месте лежит другая база. В ⑨ карточки-меры положены во все три состояния одинаково, а меняются
    только таблицы улучшений: иначе прочие разделы сводки (карточки, пул) меняли бы число строк сами.
  · Под поломками, ждущими случай ⑩, а ⑩ не измерен (нет программы порогов), поломка тоже «не проверено».
  · Граница «3 суток ± 1 час» и «± 30 минут» — часы подкладываются от «сейчас» приёмки, а служба берёт «сейчас» SQLite
    чуть позже; запас — минуты, прогон идёт секунды.

ПОЛОМКИ СЛУЖБЫ — ОДНОЙ СБОРКОЙ, как у bite-improve-close.py: все вложены в одну копию исходников
(mezo_stand.build_broken_service), каждая действует, только когда BITE_IMPROVE_GUARD_BREAK равна её имени; помощник
переключателя вкладывается в класс ImproveBody (файл Watch). Без переменной копия обязана вести себя как чистая служба —
это сверяет контрольный прогон случаев на ней («контроль», строкой без знака исхода). Образец поломки не нашёлся или
нашёлся не один раз — «НЕ ЗАПУСТИЛАСЬ», код 2 (проверяется до прогона, и без службы тоже). Контроль и поломки идут
одновременно, по WORKERS прогонов; печать — после, в порядке перечня. Поломка копии guard-all.py кладётся в копию
контура случая ⑦; поломки improve.py и role-brief.py прогоняют все случаи, кроме ⑦ и ⑧.

ТРЕТИЙ ИСХОД. Случаю, которому нужна настоящая служба, при её отсутствии — «⚪ … пропущен: не проверено: НЕ ИЗМЕРЕНО …»;
поломкам службы — так же; ⑩ без программы порогов — так же, со словами о программе. Всё прочее прошло — итог «✅ ПРИНЯТА —
пройдено N, не проверено M; код 2», пропуск объявлен mezo_stand.accepted_with_skips. Там, где служба собрана и программа
порогов есть (CI), пропусков нет: код 0 — все случаи и все поломки; 1 — нет; 2 — не смогла мерить или часть не
проверена. Знаков «✅» в выводе при полном прохождении: 13 случаев + 22 поломки (17 службы, 5 копии scripts) + строка
итога = 36; «🔴» — ни одного.

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS), без
признаков сессии и без BITE_IMPROVE_GUARD_BREAK вызывающего; домашняя и временная папки — внутри каталога случая,
MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER — каталог случая. Сборка свежего контура и общий прогон на нём — в среде
mezo_stand.stand_env(корень контура), как у bite-fresh-circuit.py и bite-guard-verify-line.py.

⚖️ ГРАНИЦЫ: занятая база, отказ службы кодом 70 и сводка роли без реестра ролей здесь не проверяются; что пишет
программа порогов сверх трёх строк сличения, судит её собственная приёмка.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sqlite3
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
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
PROGRAM = HERE / "measure-improve-pilot.py"   # программа порогов: сличение M, K и N (случай ⑩)
CLIENT = "improve.py"
BRIEF = "role-brief.py"
GUARD_ALL = "guard-all.py"
EVENTS_STEP = "20261212-improve-events"
MEASURES_STEP = "20261213-improve-measures"
OUTCOME_STEP = "20261213-improve-outcome"
CHECK_NAME = "улучшения"                      # имя проверки в общем прогоне (guard-all.py, sub_guard)
SWITCH_ENV = "BITE_IMPROVE_GUARD_BREAK"      # какая поломка копии службы включена
WORKERS = 4                                  # прогонов поломок одновременно (контроль и поломки)
DROP_ENV = {"CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID",
            "CLAUDE_CODE_EXECPATH", SWITCH_ENV}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)
# В обоих прогонах каждой пары сняты проверки, которые долго идут и к предмету не относятся (список
# bite-guard-verify-line.py) и сверка тел установки: копия guard-all.py с нарочной поломкой иначе была бы расхождением
COMMON_SKIP = ["drift", "память", "utc", "чтение ленты", "замороженные md", "метка-под-UTC", "объём разделов памяти",
               "права: строка памяти без записи реестра", "отметки прочитанного: реестр",
               "приёмки: env закреплённого стенда", "verify-install"]
TIMING_RUNS = 3                              # прогонов в каждом плече замера времени
TIMING_LIMIT_S = 5.0                         # предел разницы медиан, секунд
SLOW_CLASSES = 40                            # от стольких классов без оценки действует поломка guard-slow

ACTOR = "ALPHA"                              # роль сводки и сверки
CARD_ROLE = "OMEGA"                          # чьи карточки-меры: не роль сводки — её разделы карточек не меняются
METHOD = "прогон пробы проходит"
NO_SERVICE_LINE = "не проверялись: служба недоступна (код 69)"
BRIEF_NO_SERVICE = "НАКАЗ НЕ СОБРАН"

# ═══ НАРОЧНЫЕ ПОЛОМКИ ══════════════════════════════════════════════════════════════════════════════════════
WATCH = "ImproveBody.Watch.cs"
SETTLE = "ImproveBody.Settle.cs"

SWITCH_HELPERS = [(
    WATCH, "    // ───────────── guard ─────────────\n",
    "    /// <summary>Нарочная поломка приёмки bite-improve-guard.py: включена переменной среды.</summary>\n"
    "    private static bool BiteBroken(string name) =>\n"
    f"        Environment.GetEnvironmentVariable(\"{SWITCH_ENV}\") == name;\n"
    "\n"
    "    // ───────────── guard ─────────────\n")]


def guarded(file: str, line: str, name: str, cases: set) -> tuple:
    """Поломка «условие выключено»: к строке «if (…)» дописывается «&& !BiteBroken(имя)»."""
    assert line.endswith(")\n")
    return (file, line, line[:-2] + f" && !BiteBroken(\"{name}\"))\n", cases)


# Поломка службы: имя → (файл в GordiWall, образец, замена, случаи). Вкладываются по порядку в ОДНУ копию исходников.
SERVICE_BREAKS = {
    "assessed-counted": (
        WATCH, "\"datetime(first_at) < datetime(?, ?) FROM improve_classes WHERE state = 'new' \"",
        "\"datetime(first_at) < datetime(?, ?) FROM improve_classes WHERE state IN ('new', '\" "
        "+ (BiteBroken(\"assessed-counted\") ? \"assessed\" : \"new\") + \"') \"", {"③"}),
    "guard-k-shifted": (
        WATCH, "\"ORDER BY datetime(first_at), class_key\", now, now, $\"-{OverdueDays} days\"))",
        "\"ORDER BY datetime(first_at), class_key\", now, now,\n"
        "                     BiteBroken(\"guard-k-shifted\") ? $\"-{OverdueDays * 24 * 60 - 45} minutes\" "
        ": $\"-{OverdueDays} days\"))", {"⑩"}),
    "blank-method-counts": (
        WATCH, "            if (r[3] is string title && PyText.Strip(title).Length > 0)\n",
        "            if (r[3] is string title\n"
        "                && (BiteBroken(\"blank-method-counts\") ? title.Length : PyText.Strip(title).Length) > 0)\n",
        {"④", "⑩"}),
    "methodless-inner-join": (
        WATCH, "+ \"LEFT JOIN backlog_tests t ON t.backlog_id = m.backlog_id ORDER BY m.id, t.id\"))",
        "+ (BiteBroken(\"methodless-inner-join\") ? \"JOIN\" : \"LEFT JOIN\")\n"
        "                                        + \" backlog_tests t ON t.backlog_id = m.backlog_id ORDER BY m.id, t.id\"))",
        {"④"}),
    "m-not-last": (
        WATCH, "\"LEFT JOIN backlog b ON b.id = m.backlog_id WHERE \" + LastMeasureFilter + \" AND \" + UndecidedFilter",
        "\"LEFT JOIN backlog b ON b.id = m.backlog_id WHERE \" + (BiteBroken(\"m-not-last\") ? \"1\" : LastMeasureFilter)\n"
        "                  + \" AND \" + UndecidedFilter", {"⑬"}),
    "m-dropped-counted": (
        WATCH, "+ \" AND datetime(m.check_due) <= datetime(?) AND b.status IS NOT 'dropped'\";",
        "+ \" AND datetime(m.check_due) <= datetime(?)\"\n"
        "                  + (BiteBroken(\"m-dropped-counted\") ? \"\" : \" AND b.status IS NOT 'dropped'\");", {"⑬"}),
    "tables-unchecked": guarded(WATCH, "        if (!HasEventTables(conn))\n", "tables-unchecked", {"⑤"}),
    "guard-writes": (
        WATCH, "        var now = NowText(conn);\n"
               "        var classes = NewClasses(conn, now);\n"
               "        var overdue = classes.Where(c => c.Overdue).ToList();\n",
        "        var now = NowText(conn);\n"
        "        if (BiteBroken(\"guard-writes\"))\n"
        "        {\n"
        "            conn.Execute(\"INSERT OR REPLACE INTO meta (key, value) VALUES ('bite-improve-guard', datetime('now'))\");\n"
        "            conn.Commit();\n"
        "        }\n"
        "        var classes = NewClasses(conn, now);\n"
        f"        if (BiteBroken(\"guard-slow\") && classes.Count >= {SLOW_CLASSES}) System.Threading.Thread.Sleep(7000);\n"
        "        var overdue = classes.Where(c => c.Overdue).ToList();\n", {"⑥"}),
    # guard-slow живёт в замене guard-writes (одно место кода)
    "guard-slow": (None, None, None, {"⑧"}),
    "young-reported": (
        WATCH, "        foreach (var c in overdue)\n",
        "        foreach (var c in BiteBroken(\"young-reported\") ? classes : overdue)\n", {"②"}),
    "finding-no-roles": (
        WATCH, "{string.Join(\", \", EventAuthors(conn, c.Key))}",
        "{(BiteBroken(\"finding-no-roles\") ? \"—\" : string.Join(\", \", EventAuthors(conn, c.Key)))}", {"①"}),
    "measures-table-unchecked": (
        WATCH, "        if (HasTable(conn, \"improve_measures\"))\n",
        "        if (HasTable(conn, \"improve_measures\") || BiteBroken(\"measures-table-unchecked\"))\n", {"⑤"}),
    "total-methodless": (
        WATCH, "+ $\"{Number(overdue.Count)} · мер без способа проверки {Number(methodless)}\");",
        "+ $\"{Number(overdue.Count)} · мер без способа проверки \"\n"
        "                 + $\"{Number(BiteBroken(\"total-methodless\") ? 0 : methodless)}\");", {"⑩"}),
    "brief-writes": (
        WATCH, "        if (!HasEventTables(conn)) return 0;\n",
        "        if (BiteBroken(\"brief-writes\"))\n"
        "        {\n"
        "            conn.Execute(\"INSERT OR REPLACE INTO meta (key, value) VALUES ('bite-improve-brief', datetime('now'))\");\n"
        "            conn.Commit();\n"
        "        }\n"
        "        if (!HasEventTables(conn)) return 0;\n", {"⑥"}),
    "brief-m-shifted": (
        WATCH, "        var pastDue = PastDueUndecided(conn, now, null);\n",
        "        var biteNow = BiteBroken(\"brief-m-shifted\") ? Show(conn.One(\"SELECT datetime(?, '+1 hour')\", now)![0]) : now;\n"
        "        var pastDue = PastDueUndecided(conn, biteNow, null);\n", {"⑩"}),
    "brief-at-zeros": (
        WATCH, "        if (classes.Count == 0 && pastDue == 0) return 0;\n",
        "        if (classes.Count == 0 && pastDue == 0 && !BiteBroken(\"brief-at-zeros\")) return 0;\n", {"⑨"}),
    "settle-m-shifted": (
        SETTLE, "        io.Print($\"мер без исхода с вышедшим сроком: {Number(PastDueUndecided(conn, now, key))}\"",
        "        var biteNow = BiteBroken(\"settle-m-shifted\") ? Show(conn.One(\"SELECT datetime(?, '+1 hour')\", now)![0]) : now;\n"
        "        io.Print($\"мер без исхода с вышедшим сроком: {Number(PastDueUndecided(conn, biteNow, key))}\"", {"⑩"}),
}

# Поломка копии scripts: имя → (файл в scripts, образец, замена, случаи)
SCRIPT_BREAKS = {
    "guard-all-no-line": (
        GUARD_ALL, "    sub_guard(\"улучшения\", \"improve.py\", skip, \"--db\", str(DB), \"guard\")\n",
        "    pass  # нарочная поломка bite-improve-guard.py: проверки «улучшения» нет\n", {"⑦"}),
    "guard-all-no-refusals": (
        GUARD_ALL, "    sub_guard(\"отказы записи\", \"write-refusals.py\", skip, \"--db\", str(DB), \"--line\")\n",
        "    pass  # нарочная поломка bite-improve-guard.py: сводки отказов записи нет\n", {"⑦"}),
    "client-no-69-line": (
        CLIENT, "        print(GUARD_NO_SERVICE)\n",
        "        pass  # нарочная поломка bite-improve-guard.py: строки «не проверялись» нет\n", {"⑪"}),
    "brief-no-service-zero": (
        BRIEF, "              file=sys.stderr)\n        raise\n",
        "              file=sys.stderr)\n        sys.exit(0)  # нарочная поломка bite-improve-guard.py\n", {"⑪"}),
    "brief-drops-db": (
        BRIEF, "{\"cmd\": \"brief\", \"db\": str(db_path)}",
        "{\"cmd\": \"brief\", \"db\": os.path.join(  # нарочная поломка\n"
        "            os.environ[\"MEZO_CONTAINER\"], \".mezosync\", \"mezosync.db\")}", {"⑫"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(SCRIPT_BREAKS)

CASE_NAMES = {
    "①": "класс new старше трёх суток на час: guard код 1, в строке находки ключ, возраст, роли и команда assess",
    "②": "класс new младше трёх суток на час: guard код 0, строк находки нет",
    "③": "класс assessed старше трёх суток: guard код 0",
    "④": "мера без строки способа и со способом из пробелов: код 1; способ вписан — код 0",
    "⑤": "таблиц механизма нет — код 0 и «не установлен»; нет таблицы мер — класс судится, «нет таблицы мер»",
    "⑥": "guard и brief базу не меняют",
    "⑦": "общий прогон свежего контура: снятая проверка — код тот же, проверок на одну меньше; просрочка названа; отказы "
         "записи и сбой её проверки — по строке, не провал",
    "⑧": "время общего прогона на наполненной базе: разница медиан не больше 5 с",
    "⑨": "сводка: при нулях строк столько же и «УЛУЧШЕНИЯ» нет; при просрочке — на одну больше, числа верны",
    "⑩": "одно M в сводке, сверке и программе порогов; K и N проверки — как у программы",
    "⑪": "службы нет: guard код 69 и «не проверялись», без находок; сводка — код 69 и «не собран», вывода нет",
    "⑫": "путь базы доходит до службы: сводка с --db показывает числа названной базы",
    "⑬": "M показа сверки и сводки равно W из итога сверки с --apply",
}


class Refused(Exception):
    """Приёмка не может мерить: нет файла схемы, шага, образца поломки, база не строится."""


class NotMeasured(Exception):
    """Случай не измерен (третий исход): нечем мерить — нет программы порогов, контур не собран."""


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
    r = subprocess.run(cmd, env=env, cwd=str(cwd),  # env: caller — среду собирает приёмка (case_env или stand_env)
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


def contour_env(root: Path, switch: str | None = None) -> dict:
    """Среда сборки свежего контура и общего прогона на нём: закреплена за контуром (как у bite-fresh-circuit.py)."""
    env = mezo_stand.stand_env(root, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    env.pop(SWITCH_ENV, None)
    if switch:
        env[SWITCH_ENV] = switch
    return env


def read_rows(db: Path, sql: str, *params) -> list:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def fingerprint(db: Path) -> str:
    """Отпечаток СОДЕРЖИМОГО базы (схема и строки всех таблиц, кроме счёта отказов записи), а не байтов файла."""
    return mezo_stand.content_digest(db)


def has_table(db: Path, table: str) -> bool:
    return bool(read_rows(db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", table))


def columns(db: Path, table: str) -> set:
    return {r[1] for r in read_rows(db, f"PRAGMA table_info({table})")}


# ═══ ПОДКЛАДКА В БАЗУ СЛУЧАЯ: классы, события, журнал классов, карточки-меры, способы, меры ════════════════════
@contextmanager
def seeded(db: Path):
    """Соединение для подкладки: одна транзакция на весь набор строк."""
    con = sqlite3.connect(str(db))
    try:
        with con:
            yield con
    finally:
        con.close()


# Путь класса по журналу: строки «из → в», которые оставила бы служба, доведя класс до этого состояния
STATE_PATH = {
    "new": [],
    "assessed": [("new", "assessed")],
    "measured": [("new", "assessed"), ("assessed", "measured")],
    "verified": [("new", "assessed"), ("assessed", "measured"), ("measured", "verified")],
}


def seat_class(con, key: str, *, first_at: str, state: str = "new", authors=(ACTOR,), events: int | None = None) -> None:
    """Класс, его события (час каждого — first_at) и строки журнала класса (через час после первого события)."""
    n = events if events is not None else len(authors)
    con.execute("INSERT INTO improve_classes (class_key, state, events_count, first_at, last_at, created_by) "
                "VALUES (?, ?, ?, ?, ?, ?)", (key, state, n, first_at, first_at, authors[0]))
    for i in range(n):
        con.execute("INSERT INTO improve_events (at, actor_role, kind, source, class_key, body_md) "
                    "VALUES (?, ?, 'failure', 'role', ?, 'событие пробы')", (first_at, authors[i % len(authors)], key))
    for k, (from_state, to_state) in enumerate(STATE_PATH[state]):
        con.execute("INSERT INTO improve_class_log (class_key, at, actor_role, from_state, to_state, note) "
                    "VALUES (?, ?, ?, ?, ?, 'проба')", (key, shift(first_at, hours=1, seconds=k), ACTOR, from_state,
                                                       to_state))


def seat_card(con, *, status: str = "open", method: str | None = METHOD, kind: str = "check") -> int:
    """Карточка-мера роли CARD_ROLE и (если method не None) её строка способа проверки."""
    card = con.execute("INSERT INTO backlog (role, title, body_md, status, tags, created_by, done_when) "
                       "VALUES (?, 'мера пробы', 'тело пробы', ?, '[\"improve\"]', ?, 'критерий пробы')",
                       (CARD_ROLE, status, CARD_ROLE)).lastrowid
    if method is not None:
        con.execute("INSERT INTO backlog_tests (backlog_id, title, method, spec_md, created_by) "
                    "VALUES (?, ?, ?, 'мера пробы', ?)", (card, method, kind, ACTOR))
    return card


def seat_measure(con, key: str, card: int, *, due: str, kind: str = "check", created_at: str | None = None) -> None:
    """Строка меры класса по карточке; час записи — 12 часов назад, если не назван."""
    con.execute("INSERT INTO improve_measures (backlog_id, class_key, layer, kind, owner, check_due, created_at, "
                "created_by) VALUES (?, ?, 'cause', ?, 'pack', ?, ?, ?)",
                (card, key, kind, due, created_at or utc(hours=-12), ACTOR))


def seat_measured(con, key: str, *, due: str, method: str | None = METHOD, status: str = "open",
                  kind: str = "check", created_at: str | None = None) -> int:
    """Карточка, способ и мера одним вызовом. Возврат — номер карточки."""
    card = seat_card(con, status=status, method=method, kind=kind)
    seat_measure(con, key, card, due=due, kind=kind, created_at=created_at)
    return card


def fill_volume(db: Path) -> str:
    """Наполнение для замера времени (⑧): 100 классов по 10 событий (4 роли), из них 50 без оценки (25 старше трёх
    суток, 25 младше) и 50 «мера внесена» с мерой со способом (срок — через 10 суток). → строка объёма по базе."""
    authors = ("ALPHA", "BETA", "GAMMA", "DELTA")
    with seeded(db) as con:
        for n in range(100):
            key = f"probe:load-{n:03d}"
            if n < 25:
                seat_class(con, key, first_at=utc(days=-4, minutes=-n), authors=authors, events=10)
            elif n < 50:
                seat_class(con, key, first_at=utc(days=-1, minutes=-n), authors=authors, events=10)
            else:
                seat_class(con, key, first_at=utc(days=-6, minutes=-n), state="measured", authors=authors, events=10)
                seat_measured(con, key, due=utc(days=10))
    events = read_rows(db, "SELECT COUNT(*) FROM improve_events")[0][0]
    classes = read_rows(db, "SELECT COUNT(*) FROM improve_classes")[0][0]
    new = read_rows(db, "SELECT COUNT(*) FROM improve_classes WHERE state = 'new'")[0][0]
    old = read_rows(db, "SELECT COUNT(*) FROM improve_classes WHERE state = 'new' "
                        "AND datetime(first_at) < datetime('now', '-3 days')")[0][0]
    methods = read_rows(db, "SELECT COUNT(DISTINCT m.id) FROM improve_measures m "
                            "JOIN backlog_tests t ON t.backlog_id = m.backlog_id WHERE trim(t.title) <> ''")[0][0]
    return (f"событий {events}, классов {classes} (без оценки {new}, из них старше трёх суток {old}), "
            f"мер со способом проверки {methods}")


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
def load_steps() -> list:
    import importlib.util
    spec = importlib.util.spec_from_file_location("schema_step_order_for_guard", SCRIPTS / "schema_step_order.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.STEPS)


class Stand:
    """Общее для всех прогонов: три базы и (по требованию) свежий контур."""

    def __init__(self, root: Path, real_exe: Path | None, real_why: str):
        self.root = root
        self.real_exe = real_exe
        self.real_why = real_why
        base = root / "base"
        self.dbs = {"no-events": base / "no-events.db", "pre-measures": base / "pre-measures.db",
                    "full": base / "full.db"}
        self._contour: Path | None = None
        self._contour_why = ""

    def build_bases(self) -> None:
        """Файл схемы, затем шаги STEPS по порядку; копии снимаются перед шагом событий и перед шагом мер."""
        schemas = sorted(SCHEMA_DIR.glob("mezosync_v*.sql"),
                         key=lambda p: int("".join(ch for ch in p.stem.split("_v")[-1] if ch.isdigit()) or 0))
        if not schemas:
            raise Refused(f"в {SCHEMA_DIR} нет ни одного mezosync_v*.sql — базу строить не из чего")
        steps = load_steps()
        for need in (EVENTS_STEP, MEASURES_STEP, OUTCOME_STEP):
            if need not in steps:
                raise Refused(f"шага {need} нет в STEPS scripts/schema_step_order.py — порядок шагов отстал от шага")
        at_events, at_measures = steps.index(EVENTS_STEP), steps.index(MEASURES_STEP)
        if at_measures < at_events:
            raise Refused(f"шаг {MEASURES_STEP} стоит в STEPS раньше {EVENTS_STEP}")
        target = self.dbs["full"]
        target.parent.mkdir()
        con = sqlite3.connect(str(target))
        con.executescript(schemas[-1].read_text(encoding="utf-8"))
        con.commit()
        con.close()
        env = case_env(self.root / "base-env", container=None)
        for n, step in enumerate(steps):
            if n == at_events:
                shutil.copyfile(target, self.dbs["no-events"])
            if n == at_measures:
                shutil.copyfile(target, self.dbs["pre-measures"])
            r = run_py(SCRIPTS / "migrations" / f"{step}.py", ["--db", target], env=env, cwd=self.root)
            if r.code != 0:
                last = ((r.err or r.out).strip().splitlines() or ["—"])[-1]
                raise Refused(f"шаг {step} пакета на своей базе ответил кодом {r.code}: {plain(last)[:200]}")
        shapes = [(name, has_table(db, "improve_classes"), has_table(db, "improve_measures"))
                  for name, db in self.dbs.items()]
        if shapes != [("no-events", False, False), ("pre-measures", True, False), ("full", True, True)]:
            raise Refused(f"базы не разошлись по таблицам механизма: {shapes}")
        if "outcome" not in columns(target, "improve_measures"):
            raise Refused("в полной базе у improve_measures нет столбца outcome — шаг исхода не применился")
        mezo_stand.seed_roles(target, [ACTOR])

    def fresh_contour(self) -> Path:
        """Свежий контур из пакета (init-group.py) — один на стенд, строится по первому требованию; случаи ⑦ и ⑧ берут
        его копии. Зовётся только при найденной службе: без неё init-group.py собрал бы службу сам."""
        if self._contour is None and not self._contour_why:
            root = self.root / "fresh"
            root.mkdir()
            mez = root / ".mezosync"
            r = run_py(SCRIPTS / "init-group.py", ["--name", "bite", "--path", mez, "--roles", "coord"],
                       env=contour_env(root), cwd=root, timeout=900)
            if r.code != 0 or not (mez / "mezosync.db").is_file() or not (mez / "scripts" / GUARD_ALL).is_file():
                self._contour_why = f"свежий контур не собран: init-group.py код {r.code}{tail(r)}"
            else:
                self._contour = mez
        if self._contour is None:
            raise NotMeasured(self._contour_why)
        return self._contour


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
        """real — настоящая служба (или копия с поломками); none — без службы: wall-origin.txt нет, контура выше нет."""
        if kind in self._dirs:
            return self._dirs[kind]
        d = copy_scripts(self.root / f"scripts-{kind}", self.broken)
        if kind == "real":
            if self.exe_is_broken:
                mezo_stand.point_client_to(d, self.exe)
            else:
                mezo_wall.write_origin(d, self.exe)
        self._dirs[kind] = d
        return d

    def case_dir(self, tag: str) -> Path:
        self._n += 1
        where = self.root / f"{self._n:02d}-{tag}"
        where.mkdir(parents=True)
        return where

    def base(self, tag: str, which: str = "full") -> tuple[Path, Path]:
        """Каталог случая и база в нём (копия одной из баз стенда) — НЕ на месте базы контура случая."""
        where = self.case_dir(tag)
        (where / "copy").mkdir()
        db = where / "copy" / "mezosync.db"
        shutil.copyfile(self.stand.dbs[which], db)
        return where, db

    def contour_base(self, tag: str) -> tuple[Path, Path]:
        """Каталог случая и полная база НА МЕСТЕ базы контура случая (<каталог>/.mezosync/mezosync.db)."""
        where = self.case_dir(tag)
        (where / ".mezosync").mkdir()
        db = where / ".mezosync" / "mezosync.db"
        shutil.copyfile(self.stand.dbs["full"], db)
        return where, db

    def env(self, where: Path, **extra) -> dict:
        switch = {SWITCH_ENV: self.switch} if self.switch else {}
        return case_env(where, container=where, **switch, **extra)

    def improve(self, where: Path, db: Path, *args, **extra_env) -> Ran:
        return run_py(self.scripts("real") / CLIENT, ["--db", db, *args], env=self.env(where, **extra_env), cwd=where)

    def role_brief(self, where: Path, db: Path, *, kind: str = "real", **extra_env) -> Ran:
        return run_py(self.scripts(kind) / BRIEF, ["--role", ACTOR, "--db", db, "--full"],
                      env=self.env(where, **extra_env), cwd=where, timeout=300)

    def contour(self, tag: str) -> tuple[Path, Path, Path]:
        """Копия свежего контура для случая: (корень контура, его scripts, его база). Поломанная служба прогона
        подставлена клиенту контура; поломанные файлы scripts прогона положены поверх."""
        source = self.stand.fresh_contour()
        root = self.case_dir(tag) / "c"
        shutil.copytree(source, root / ".mezosync", ignore=shutil.ignore_patterns("__pycache__"))
        scripts = root / ".mezosync" / "scripts"
        for rel, text in self.broken.items():
            (scripts / rel).write_text(text, encoding="utf-8", newline="\n")
        if self.exe_is_broken:
            try:
                mezo_stand.point_client_to(scripts, self.exe)
            except mezo_stand.BrokenServiceRefused as e:
                raise NotMeasured(f"поломанную службу контуру случая подставить не удалось: {e}") from e
        return root, scripts, root / ".mezosync" / "mezosync.db"

    def guard_all(self, root: Path, scripts: Path, *, skip_check: bool) -> tuple[Ran, float]:
        """Общий прогон копии контура → (вывод, секунды). skip_check — снять проверку «улучшения»."""
        skip = COMMON_SKIP + ([CHECK_NAME] if skip_check else [])
        started = time.monotonic()
        r = run_py(scripts / GUARD_ALL, ["--skip", ",".join(skip)], env=contour_env(root, self.switch), cwd=root,
                   timeout=900)
        return r, time.monotonic() - started


# ═══ ПОМОЩНИКИ СЛУЧАЕВ ══════════════════════════════════════════════════════════════════════════════════════
def findings(out: str) -> list:
    """Строки находки проверки guard: со знаком 🔴."""
    return [x for x in out.splitlines() if x.startswith("🔴")]


def finding_of(out: str, key: str) -> str:
    return next((x for x in findings(out) if f"«{key}»" in x), "")


def total_of(out: str) -> str:
    return next((x for x in out.splitlines() if x.startswith("ИТОГО улучшения:")), "")


def improvements_line(out: str) -> str:
    return next((x for x in out.splitlines() if "УЛУЧШЕНИЯ" in x), "")


def number(pattern: str, text: str) -> int | None:
    m = re.search(pattern, text)
    return int(m.group(1)) if m else None


SUMMARY = re.compile(r"\((\d+) проверок\)\s*$")


def refusal_lines(r: Ran) -> list:
    """Строки сводки отказов записи в выводе общего прогона."""
    return [line.strip() for line in r.out.splitlines()
            if line.strip().startswith(("ℹ️ отказов записи", "⚠️ проверка записи"))]


def summary(r: Ran) -> tuple[str, int | None]:
    """Строка итога общего прогона и число проверок в ней."""
    for line in reversed(r.out.splitlines()):
        m = SUMMARY.search(line)
        if m:
            return line.strip(), int(m.group(1))
    return "", None


def red_names(line: str) -> list:
    """Имена проваленных проверок из строки итога общего прогона с провалом: «⛔ …: k — имя, имя (N проверок)»."""
    if not line.startswith("⛔") or " — " not in line:
        return []
    return [n.strip() for n in line.split(" — ", 1)[1].rsplit(" (", 1)[0].split(", ")]


def guard_case(run: Run, tag: str, which: str, seat, *, want_code: int, key: str | None = None) -> tuple:
    """Одна база, одна проверка guard. → (код, вывод, строка находки по key)."""
    where, db = run.base(tag, which)
    if seat is not None:
        with seeded(db) as con:
            seat(con)
    r = run.improve(where, db, "guard")
    return r, (finding_of(r.out, key) if key else ""), r.code == want_code


# ═══ СЛУЧАИ: каждый → (True / False, подробность) ═══════════════════════════════════════════════════════════
def case_1(run: Run) -> tuple:
    key = "probe:old"
    r, line, code_ok = guard_case(
        run, "overdue", "full",
        lambda con: seat_class(con, key, first_at=utc(days=-3, hours=-1), authors=("ALPHA", "BETA")),
        want_code=1, key=key)
    parts = {"ключ": bool(line), "«3 сут»": "3 сут" in line, "роли «ALPHA, BETA»": "ALPHA, BETA" in line,
             f"«improve.py assess {key}»": f"improve.py assess {key}" in line}
    ok = code_ok and all(parts.values())
    return ok, (f"код {r.code} (ждали 1) · " + ", ".join(f"{k} {said(v)}" for k, v in parts.items())
                + ("" if ok else tail(r)))


def case_2(run: Run) -> tuple:
    r, _line, code_ok = guard_case(run, "young", "full",
                                   lambda con: seat_class(con, "probe:young", first_at=utc(days=-3, hours=1)),
                                   want_code=0)
    found = findings(r.out)
    ok = code_ok and not found
    return ok, (f"код {r.code} (ждали 0), строк находки {len(found)}"
                + ("" if ok else f": {plain(found[0]) if found else ''}{tail(r)}"))


def case_3(run: Run) -> tuple:
    r, _line, code_ok = guard_case(
        run, "assessed", "full",
        lambda con: seat_class(con, "probe:assessed", first_at=utc(days=-5), state="assessed"), want_code=0)
    found = findings(r.out)
    ok = code_ok and not found
    return ok, (f"код {r.code} (ждали 0), строк находки {len(found)}"
                + ("" if ok else f": {plain(found[0]) if found else ''}{tail(r)}"))


def case_4(run: Run) -> tuple:
    notes, ok = [], True

    def no_row(con):
        seat_class(con, "probe:no-row", first_at=utc(days=-1), state="measured")
        seat_measured(con, "probe:no-row", due=utc(days=10), method=None)

    ra, line, code_ok = guard_case(run, "no-method-row", "full", no_row, want_code=1, key="probe:no-row")
    good = code_ok and "без способа проверки" in line
    ok &= good
    notes.append(f"без строки способа: код {ra.code} (ждали 1), строка находки {said(good)}"
                 + ("" if good else tail(ra)))

    where, db = run.base("blank-method")
    with seeded(db) as con:
        seat_class(con, "probe:blank", first_at=utc(days=-1), state="measured")
        card = seat_measured(con, "probe:blank", due=utc(days=10), method="   ")
    rb = run.improve(where, db, "guard")
    line = finding_of(rb.out, "probe:blank")
    good = rb.code == 1 and "без способа проверки" in line
    ok &= good
    notes.append(f"способ из пробелов: код {rb.code} (ждали 1), строка находки {said(good)}"
                 + ("" if good else tail(rb)))

    with seeded(db) as con:
        con.execute("UPDATE backlog_tests SET title = ? WHERE backlog_id = ?", (METHOD, card))
    rc = run.improve(where, db, "guard")
    good = rc.code == 0 and not findings(rc.out)
    ok &= good
    notes.append(f"способ вписан: код {rc.code} (ждали 0), строк находки {len(findings(rc.out))}"
                 + ("" if good else tail(rc)))
    return ok, " · ".join(notes)


def case_5(run: Run) -> tuple:
    notes, ok = [], True
    ra, _line, code_ok = guard_case(run, "no-tables", "no-events", None, want_code=0)
    good = code_ok and "механизм улучшений не установлен" in ra.out
    ok &= good
    notes.append(f"таблиц механизма нет: код {ra.code} (ждали 0), «не установлен» {said('не установлен' in ra.out)}"
                 + ("" if good else tail(ra)))
    rb, line, code_ok = guard_case(run, "no-measures", "pre-measures",
                                   lambda con: seat_class(con, "probe:pre", first_at=utc(days=-4)),
                                   want_code=1, key="probe:pre")
    said_no_table = "не проверялись: нет таблицы мер" in rb.out
    good = code_ok and bool(line) and said_no_table
    ok &= good
    notes.append(f"нет таблицы мер: код {rb.code} (ждали 1), строка находки класса {said(bool(line))}, "
                 f"«нет таблицы мер» {said(said_no_table)}" + ("" if good else tail(rb)))
    return ok, " · ".join(notes)


def case_6(run: Run) -> tuple:
    where, db = run.base("read-only")
    with seeded(db) as con:
        seat_class(con, "probe:fp-old", first_at=utc(days=-4))
        seat_class(con, "probe:fp-measured", first_at=utc(days=-2), state="measured")
        seat_measured(con, "probe:fp-measured", due=utc(hours=-2), method=None)
    before = fingerprint(db)
    rg = run.improve(where, db, "guard")
    after_guard = fingerprint(db)
    rb = run.improve(where, db, "brief")
    after_brief = fingerprint(db)
    same_g, same_b = after_guard == before, after_brief == after_guard
    ok = rg.code == 1 and rb.code == 0 and "УЛУЧШЕНИЯ" in rb.out and same_g and same_b
    return ok, (f"guard код {rg.code} (ждали 1), база {'та же' if same_g else 'ИЗМЕНИЛАСЬ'} · brief код {rb.code}, "
                f"строка {said('УЛУЧШЕНИЯ' in rb.out)}, база {'та же' if same_b else 'ИЗМЕНИЛАСЬ'}"
                + ("" if ok else tail(rg) + tail(rb)))


def case_7(run: Run) -> tuple:
    notes, ok = [], True
    root, scripts, db = run.contour("guard-all")
    rs, _t = run.guard_all(root, scripts, skip_check=True)
    rn, _t = run.guard_all(root, scripts, skip_check=False)
    (ls, ns), (ln, nn) = summary(rs), summary(rn)
    pair = rs.code == rn.code and ns is not None and nn is not None and nn == ns + 1
    ok &= pair
    notes.append(f"свежий контур: со снятой проверкой код {rs.code}, проверок {ns}; с ней код {rn.code}, проверок {nn}"
                 + ("" if pair else f" — ждали код тот же и проверок на одну больше · итог: {plain(ln or ls)}"
                    + tail(rn)))
    with seeded(db) as con:
        seat_class(con, "probe:contour-old", first_at=utc(days=-4))
        for check in ("secret", "secret", "foreign-chat:сбой"):
            con.execute("INSERT INTO audit_log (actor_role, action, target, diff_md) "
                        "VALUES (?, 'write_refused', 'feed:note', ?)", (ACTOR, check))
    ro, _t = run.guard_all(root, scripts, skip_check=False)
    lo, _n = summary(ro)
    named = ro.code == 1 and CHECK_NAME in red_names(lo)
    ok &= named
    notes.append(f"класс просрочен: код {ro.code} (ждали 1), «{CHECK_NAME}» в проваленных {said(CHECK_NAME in red_names(lo))}"
                 + ("" if named else f" · итог: {plain(lo)}" + tail(ro)))
    rk, _t = run.guard_all(root, scripts, skip_check=True)
    calm = rk.code == rs.code
    ok &= calm
    notes.append(f"он же со снятой проверкой: код {rk.code} (ждали {rs.code}, как у свежего)"
                 + ("" if calm else f" · итог: {plain(summary(rk)[0])}"))
    expected = ["⚠️ проверка записи не выполнялась, и записи прошли без неё: чужая роль 1 — за 7 сут",
                "ℹ️ отказов записи за 7 сут: 2 — пароль или ключ в тексте 2"]
    told = [refusal_lines(r) for r in (rs, rn, ro, rk)]
    counted = told == [[], [], expected, expected]
    ok &= counted
    notes.append(f"отказы записи: пока их нет — ни строки; два отказа и сбой — по строке, код от них прежний: {said(counted)}"
                 + ("" if counted else f" · напечатано: {told}"))
    return ok, " · ".join(notes)


def case_8(run: Run) -> tuple:
    root, scripts, db = run.contour("timing")
    mezo_stand.strip_wall_guard(db)     # наполнение пишет карточки прямо в базу стенда; после него отказ возвращается
    volume = fill_volume(db)
    mezo_stand.arm_wall_guard(db)
    times: dict = {True: [], False: []}
    codes: dict = {True: [], False: []}
    complete = True
    for _ in range(TIMING_RUNS):
        for skip_check in (True, False):       # через один: медленный дрейф машины ложится на оба плеча
            r, spent = run.guard_all(root, scripts, skip_check=skip_check)
            times[skip_check].append(spent)
            codes[skip_check].append(r.code)
            complete &= summary(r)[1] is not None
    m_skip, m_with = statistics.median(times[True]), statistics.median(times[False])
    diff = m_with - m_skip
    ok = complete and diff <= TIMING_LIMIT_S
    return ok, (f"наполнено: {volume} · медиана со снятой проверкой {m_skip:.1f} с, с ней {m_with:.1f} с, разница "
                f"{diff:+.1f} с (предел {TIMING_LIMIT_S:.0f} с) · коды {codes[True]} и {codes[False]}"
                + ("" if complete else " · общий прогон не дошёл до строки итога"))


def case_9(run: Run) -> tuple:
    notes, ok = [], True
    states = {}
    for state in ("empty", "zeros", "due"):
        where, db = run.contour_base(f"brief-{state}")
        with seeded(db) as con:
            # одни и те же карточки во всех трёх состояниях: меняются только таблицы улучшений
            open_card = seat_card(con)
            done_card = seat_card(con, status="done")
            if state == "zeros":
                seat_class(con, "probe:z-measured", first_at=utc(days=-5), state="measured")
                seat_measure(con, "probe:z-measured", open_card, due=utc(days=7))
                seat_class(con, "probe:z-verified", first_at=utc(days=-6), state="verified")
                seat_measure(con, "probe:z-verified", done_card, due=utc(days=-1), created_at=utc(days=-3))
                con.execute("UPDATE improve_measures SET outcome = 'verified', outcome_at = ?, outcome_note = 'window' "
                            "WHERE backlog_id = ?", (utc(hours=-12), done_card))
            elif state == "due":
                seat_class(con, "probe:b-old", first_at=utc(days=-3, hours=-2))
                seat_class(con, "probe:b-due", first_at=utc(days=-2), state="measured")
                seat_measure(con, "probe:b-due", open_card, due=utc(hours=-2))
        states[state] = run.role_brief(where, db)
    counts = {s: len(r.out.splitlines()) for s, r in states.items()}
    codes_ok = all(r.code == 0 for r in states.values())
    ok &= codes_ok
    if not codes_ok:
        notes.append("коды сводки " + ", ".join(f"{s} {r.code}" for s, r in states.items())
                     + "".join(tail(r) for r in states.values() if r.code != 0))
    for state in ("empty", "zeros"):
        silent = "УЛУЧШЕНИЯ" not in states[state].out
        ok &= silent
        notes.append(f"{'таблицы пусты' if state == 'empty' else 'нули'}: строк {counts[state]}, «УЛУЧШЕНИЯ» "
                     f"{said(not silent)}" + ("" if silent else f": {plain(improvements_line(states[state].out))}"))
    same = counts["zeros"] == counts["empty"]
    plus_one = counts["due"] == counts["empty"] + 1
    line = improvements_line(states["due"].out)
    want = "🔧 УЛУЧШЕНИЯ: классов без оценки 1 (старшему 3 сут) · мер без исхода с вышедшим сроком 1 —"
    right = line.startswith(want)
    ok &= same and plus_one and right
    notes.append(f"при нулях строк столько же {said(same)}; просрочка: строк {counts['due']} — на одну больше "
                 f"{said(plus_one)}, числа верны {said(right)}" + ("" if right else f" · строка: {plain(line) or '—'}"))
    return ok, " · ".join(notes)


def case_10(run: Run) -> tuple:
    if not PROGRAM.is_file():
        raise NotMeasured(f"программы порогов нет: {PROGRAM.relative_to(PACK).as_posix()} — сличать M, K и N не с "
                          "чем; случай измерится, когда она появится")
    where, db = run.contour_base("three-places")
    with seeded(db) as con:
        seat_class(con, "probe:t-new", first_at=utc(days=-4))                     # новый, старше трёх суток
        seat_class(con, "probe:t-old30", first_at=utc(days=-3, minutes=-30))      # старше трёх суток на 30 минут
        seat_class(con, "probe:t-young30", first_at=utc(days=-3, minutes=30))     # до трёх суток не хватает 30 минут
        seat_class(con, "probe:t-out", first_at=utc(days=-4), state="measured")   # вышел из new: строки журнала
        seat_measured(con, "probe:t-out", due=utc(minutes=30))                    # срок через 30 минут
        seat_class(con, "probe:t-due", first_at=utc(days=-2), state="measured")
        seat_measured(con, "probe:t-due", due=utc(minutes=-30))                   # срок 30 минут назад
        seat_class(con, "probe:t-blank", first_at=utc(days=-2), state="measured")
        seat_measured(con, "probe:t-blank", due=utc(days=30), method="   ")       # способ из одних пробелов
    rb = run.role_brief(where, db)
    rs = run.improve(where, db, "settle", "--actor", ACTOR)
    rg = run.improve(where, db, "guard")
    since, as_of = utc(days=-14), utc()                                           # UTC, как «сейчас» службы
    rp = run_py(PROGRAM, ["--db", db, "--since", since, "--as-of", as_of], env=run.env(where), cwd=where, timeout=300)
    first = (rs.out.splitlines() or [""])[0]
    total = total_of(rg.out)
    got = {
        "M сводки": number(r"мер без исхода с вышедшим сроком (\d+)", improvements_line(rb.out)),
        "M сверки": number(r"^мер без исхода с вышедшим сроком: (\d+)$", first),
        "M программы": number(r"мер без исхода с вышедшим сроком на час замера:\s*(\d+)", rp.out),
        "K проверки": number(r"из них старше трёх суток (\d+)", total),
        "K программы": number(r"классов без оценки старше трёх суток на час замера:\s*(\d+)", rp.out),
        "N проверки": number(r"мер без способа проверки (\d+)", total),
        "N программы": number(r"мер без способа проверки:\s*(\d+)", rp.out),
    }
    want = {"M сводки": 1, "M сверки": 1, "M программы": 1, "K проверки": 2, "K программы": 2, "N проверки": 1,
            "N программы": 1}
    wrong = [f"{k} {got[k]} (ждали {v})" for k, v in want.items() if got[k] != v]
    codes = rb.code == 0 and rs.code == 0 and rg.code == 1 and rp.code == 0
    ok = codes and not wrong
    detail = (f"M: сводка {got['M сводки']}, сверка {got['M сверки']}, программа {got['M программы']} · K: проверка "
              f"{got['K проверки']}, программа {got['K программы']} · N: проверка {got['N проверки']}, программа "
              f"{got['N программы']} · коды: сводка {rb.code}, сверка {rs.code}, проверка {rg.code}, программа {rp.code}")
    if not ok:
        detail += (" · расходится: " + "; ".join(wrong) if wrong else "") + tail(rp if rp.code else rg)
    return ok, detail


def case_11(run: Run) -> tuple:
    where, db = run.contour_base("no-service")
    with seeded(db) as con:
        seat_class(con, "probe:ns-old", first_at=utc(days=-4))
    scripts = run.scripts("none")
    rg = run_py(scripts / CLIENT, ["--db", db, "guard"], env=run.env(where), cwd=where)
    rb = run.role_brief(where, db, kind="none")
    found = findings(rg.out)
    g_ok = rg.code == 69 and NO_SERVICE_LINE in rg.out and not found
    b_ok = rb.code == 69 and BRIEF_NO_SERVICE in rb.err and not rb.out
    ok = g_ok and b_ok
    return ok, (f"guard: код {rg.code} (ждали 69), «{NO_SERVICE_LINE}» {said(NO_SERVICE_LINE in rg.out)}, строк "
                f"находки {len(found)}" + ("" if g_ok else tail(rg))
                + f" · сводка: код {rb.code} (ждали 69), «{BRIEF_NO_SERVICE}» {said(BRIEF_NO_SERVICE in rb.err)}, "
                f"знаков вывода {len(rb.out)}" + ("" if b_ok else tail(rb)))


def case_12(run: Run) -> tuple:
    where, _decoy = run.contour_base("db-path")    # на месте базы контура — база с пустыми таблицами улучшений
    named = where / "named" / "mezosync.db"
    named.parent.mkdir()
    shutil.copyfile(run.stand.dbs["full"], named)
    with seeded(named) as con:
        seat_class(con, "probe:p-old4", first_at=utc(days=-4, hours=-1))
        seat_class(con, "probe:p-old5", first_at=utc(days=-5, hours=-1))
        seat_class(con, "probe:p-due", first_at=utc(days=-2), state="measured")
        seat_measured(con, "probe:p-due", due=utc(hours=-2))
        seat_class(con, "probe:p-later", first_at=utc(days=-2), state="measured")
        seat_measured(con, "probe:p-later", due=utc(days=2))
    r = run.role_brief(where, named, MEZO_FORBID_LIVE="1")
    line = improvements_line(r.out)
    want = "🔧 УЛУЧШЕНИЯ: классов без оценки 2 (старшему 5 сут) · мер без исхода с вышедшим сроком 1 —"
    ok = r.code == 0 and line.startswith(want)
    return ok, (f"код {r.code} (ждали 0), строка «{plain(line) or '—'}»"
                + ("" if ok else f" · ждали начало «{plain(want)}» (у базы на месте базы контура случая таблицы "
                                 "улучшений пусты: пустая строка — вызов ушёл не в названную базу)" + tail(r)))


def case_13(run: Run) -> tuple:
    where, db = run.contour_base("m-and-w")
    with seeded(db) as con:
        seat_class(con, "probe:w-due", first_at=utc(days=-3), state="measured")
        seat_measured(con, "probe:w-due", due=utc(hours=-2))                          # ждёт: карточка открыта
        seat_class(con, "probe:w-text", first_at=utc(days=-3), state="measured")
        seat_measured(con, "probe:w-text", due=utc(hours=-1), kind="text")            # сверка проверит окном
        seat_class(con, "probe:w-drop", first_at=utc(days=-3), state="measured")
        seat_measured(con, "probe:w-drop", due=utc(hours=-2), status="dropped")       # не проверяется
        seat_class(con, "probe:w-early", first_at=utc(days=-5), state="measured")
        seat_measured(con, "probe:w-early", due=utc(hours=-3), status="done", created_at=utc(days=-4))  # ранняя
        seat_measured(con, "probe:w-early", due=utc(days=2))                          # поздняя: срок впереди
    ra = run.improve(where, db, "settle", "--actor", ACTOR, "--apply")
    rs = run.improve(where, db, "settle", "--actor", ACTOR)
    rb = run.role_brief(where, db)
    apply_total = next((x for x in ra.out.splitlines() if x.startswith("итог:")), "")
    w = number(r"срок вышел (\d+)", apply_total)
    m_show = number(r"^мер без исхода с вышедшим сроком: (\d+)$", (rs.out.splitlines() or [""])[0])
    m_brief = number(r"мер без исхода с вышедшим сроком (\d+)", improvements_line(rb.out))
    ok = ra.code == 0 and rs.code == 0 and rb.code == 0 and w == 1 and m_show == w and m_brief == w
    return ok, (f"W из итога с --apply {w} (ждали 1) · M показа {m_show} · M сводки {m_brief}"
                + ("" if ok else f" · итог с --apply: {plain(apply_total) or '—'}" + tail(ra if ra.code else rs)))


@dataclass
class Part:
    case: str
    real: bool                      # нужна настоящая служба
    func: object
    heavy: bool = False             # общий прогон на копии свежего контура


PARTS = [
    Part("①", True, case_1), Part("②", True, case_2), Part("③", True, case_3), Part("④", True, case_4),
    Part("⑤", True, case_5), Part("⑥", True, case_6), Part("⑦", True, case_7, heavy=True),
    Part("⑧", True, case_8, heavy=True), Part("⑨", True, case_9), Part("⑩", True, case_10),
    Part("⑪", False, case_11), Part("⑫", True, case_12), Part("⑬", True, case_13),
]
LIGHT = [p for p in PARTS if not p.heavy]


def run_part(part: Part, run: Run) -> tuple:
    """(исход «pass» · «fail» · «skip», подробность)."""
    if part.real and run.exe is None:
        return "skip", f"НЕ ИЗМЕРЕНО — {run.stand.real_why}"
    try:
        ok, detail = part.func(run)
    except NotMeasured as e:
        return "skip", str(e)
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
    """Правки копии исходников службы — помощник переключателя и все поломки — в порядке вкладывания; каждый образец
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


def expected_of(name: str) -> set:
    return SERVICE_BREAKS[name][3] if name in SERVICE_BREAKS else SCRIPT_BREAKS[name][3]


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка контроля и чисел механизма улучшений: проверка guard, строка "
                                             "сводки brief, первая строка сверки, общий прогон (план 16, этап 5)")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: {CLIENT} (guard, brief), {GUARD_ALL}, {BRIEF} (копии из {SCRIPTS}), тело improve службы "
          f"({SERVICE_DIR}: Watch и первая строка Settle)")
    real_exe, real_why = find_real_service()
    print(f"   служба: {'настоящая — ' + str(real_exe) if real_exe else real_why + ' — случаи на ней НЕ ИЗМЕРЕНЫ'}")
    print(f"   программа порогов: {PROGRAM.relative_to(PACK).as_posix()} — "
          + ("есть" if PROGRAM.is_file() else "НЕТ: случай ⑩ и его поломки — «не проверено»"))

    stand_root = mezo_stand.new("bite-improve-guard-")
    stand = Stand(stand_root, real_exe, real_why)
    try:
        service_edits = anchored_service()
        script_texts = {name: anchored_scripts(name) for name in SCRIPT_BREAKS}
        stand.build_bases()
    except Refused as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)

    # Чистый прогон: сначала лёгкие случаи, затем ⑦ и ⑧ — одни, без соседних прогонов (⑧ мерит время)
    clean = Run(stand, "clean", {}, real_exe)
    results = {p.case: run_part(p, clean) for p in LIGHT}
    for p in PARTS:
        if p.heavy:
            results[p.case] = run_part(p, clean)
    results = {p.case: results[p.case] for p in PARTS}       # порядок перечня, а не порядок прогона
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

    def rerun(run: Run, parts: list) -> dict:
        return {p.case: run_part(p, run) for p in parts}

    # Контроль и поломки на лёгких случаях идут ОДНОВРЕМЕННО (WORKERS прогонов): у каждого свои каталоги, базы и копии
    # scripts. ⑦ и ⑧ повторяются ПОСЛЕ, по одному, и только под поломками, которые их ждут.
    jobs, runs, control_job = {}, {}, None
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        if broken_exe is not None:
            control_job = pool.submit(rerun, Run(stand, "control", {}, broken_exe, exe_is_broken=True),
                                      [p for p in LIGHT if p.real])
        for name in names:
            if name in SERVICE_BREAKS:
                if broken_exe is None:
                    continue
                run = Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
                parts = [p for p in LIGHT if p.real]
            else:
                # Копию guard-all.py зовёт только общий прогон (⑦); improve.py и role-brief.py — лёгкие случаи
                run = Run(stand, f"break-{name}", script_texts[name], real_exe)
                parts = [] if SCRIPT_BREAKS[name][0] == GUARD_ALL else LIGHT
            runs[name] = run
            jobs[name] = pool.submit(rerun, run, parts)
    heavy_results = {}
    for name in names:
        heavy = [p for p in PARTS if p.heavy and p.case in expected_of(name)]
        if name in runs and heavy:
            heavy_results[name] = rerun(runs[name], heavy)
    if control_job is not None:
        for case, (state, detail) in control_job.result().items():
            if state != "pass" and not (state == "skip" and results[case][0] == "skip"):
                control_failed.append(case)
                print(f"🔴 контроль: копия с поломками без переключателя провалила {case} — {plain(detail)}")
        if not control_failed:
            print("   контроль: копия службы с поломками без переключателя прошла лёгкие случаи, как чистая служба")

    caught = skipped_breaks = 0
    caught_lines, skipped_break_names = [], []
    for name in names:
        expected = expected_of(name)
        if name not in jobs:
            skipped_breaks += 1
            skipped_break_names.append(f"поломка {name}")
            print(f"⚪ нарочная поломка «{name}»: ждали ровно {' '.join(sorted(expected))}")
            print(f"   пропущен: не проверено: НЕ ИЗМЕРЕНО — {real_why}")
            continue
        res = dict(results)
        res.update(jobs[name].result())
        res.update(heavy_results.get(name, {}))
        unmeasured = [c for c in sorted(expected) if res[c][0] == "skip"]
        if unmeasured:
            skipped_breaks += 1
            skipped_break_names.append(f"поломка {name}")
            print(f"⚪ нарочная поломка «{name}»: ждали ровно {' '.join(sorted(expected))}")
            print(f"   пропущен: не проверено: случай {unmeasured[0]} не измерен — {plain(res[unmeasured[0]][1])}")
            continue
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
