#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""bite-feed-broadcast.py — приёмка переноса объявления всем ролям (scripts/broadcast.py) в тело feed-write службы.

    python vnext/prototype/bite-feed-broadcast.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-feed-broadcast.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Тонкий клиент scripts/broadcast.py и тело feed-write службы, подкоманда broadcast
(vnext/service/GordiWall/FeedWriteBody.cs и печать значений в PyText.cs): список тегов на экран — как print() списка
у Python (repr), в базу — как json.dumps(теги, ensure_ascii=False); признак «печатаемый знак» — таблицей
TextTables.PrintableRanges, снятой с Python. База — своя, во временном каталоге mezo_stand: файл схемы пакета (самый
свежий schema/mezosync_v*.sql) и все шаги STEPS из scripts/schema_step_order.py; каждый случай пишет в свою копию.
Испытуемое зовётся программой из КОПИИ каталога scripts пакета. Живой базы приёмка не касается.

СЛОИ СЛУЖБЫ — как у bite-card-close-answer.py:
  настоящая ... сборка пакета для текущих исходников (mezo_wall.locate от scripts/broadcast.py пакета). Её нет — случаи
                на ней печатают «НЕ ИЗМЕРЕНО» (третий исход, см. ниже). Приёмка службу НЕ собирает.
  подставная .. рядом с копией scripts лежит wall-origin.txt, называющий интерпретатор Python; в каталоге случая —
                файл «body»: дописывает полученный запрос в журнал случая и выходит кодом 0. Так видно, что клиент
                прислал службе (⑲) и звал ли её вовсе (⑳), — без сборки службы.

Случаи (строка итога на каждый, всего 20). Роль ALPHA, текст объявления — «проба объявления»:
  ①  простое объявление — код 0, поток ошибок пуст; ровно одна новая строка ленты: writer_role ALPHA, текст как есть,
     tags ["ALL"], priority normal; вывод — ровно строка «📣 BROADCAST #N [ALPHA] FYI tags=['ALL']»
  ②  --cta — tags ["ALL", "CTA"], priority high; вывод — ровно строка «… CTA (ждёт ACK) tags=['ALL', 'CTA']» и
     строка о read-broadcasts.py
  ③  --tags « release ,ALL,,release,ui» — пробелы по краям срезаны, пустые и повторы (и ALL) пропущены:
     ['ALL', 'release', 'ui'] на экране, ["ALL", "release", "ui"] в базе
  ④–⑱ один дополнительный тег; судятся код, пустой поток ошибок, строка вывода целиком и столбец tags новой строки:
  ④  одинарная кавычка «it's» — repr в двойных кавычках
  ⑤  обе кавычки «it's"x"» — repr в одинарных, одинарная с обратной косой; в базе двойная с обратной косой
  ⑥  обратная косая «a\b» — с обратной косой и на экране, и в базе
  ⑦  кириллица «релиз» — как есть и на экране, и в базе
  ⑧  табуляция, перевод строки, возврат каретки — буквами \t \n \r и на экране, и в базе
  ⑨  U+001F — \x1f на экране, \u001f в базе (нижняя граница ASCII, непечатаемая сторона)
  ⑩  пробел U+0020 — как есть (та же граница, печатаемая сторона)
  ⑪  U+007F — \x7f на экране, в базе как есть (верхняя граница ASCII, непечатаемая сторона)
  ⑫  тильда U+007E — как есть (та же граница, печатаемая сторона)
  ⑬  U+00A0 — \xa0 (область \xNN, непечатаемая сторона)
  ⑭  U+00A1 — как есть (та же область, печатаемая сторона)
  ⑮  U+200B — \u200b (область \uNNNN, непечатаемая сторона)
  ⑯  U+2010 — как есть (та же область, печатаемая сторона)
  ⑰  U+E0001 — \U000e0001 (область \UNNNNNNNN, непечатаемая сторона)
  ⑱  U+1F600 — как есть (та же область, печатаемая сторона; в строке .NET это пара суррогатов — один знак)
  ⑲  --role « beta » (подставная служба) — код 0; клиент прислал телу feed-write подкоманду broadcast, роль BETA и
     полный путь базы
  ⑳  --db на несуществующий файл (подставная служба) — код 1, «ERR: БД не найдена: …» в поток ошибок, файл не создан,
     служба не звалась
Знак у ⑧–⑱ стоит ВНУТРИ тега («a<знак>b»): str.strip() у Python срезает по краям и U+001F, и U+00A0. Знаки границ
выбраны давно назначенными в Юникоде: на них Python 3.12, 3.13 и 3.14 печатают одинаково.

Нарочные поломки (BREAKS) — каждая обязана провалить ровно названный случай:
  fyi-priority-high ...... без --cta priority=high                                          → ①
  cta-priority-normal .... с --cta priority остаётся normal                                 → ②
  duplicates-kept ........ повторы тегов не пропускаются                                     → ③
  quote-always-single .... repr всегда в одинарных кавычках                                  → ④
  quote-ignores-double ... repr в двойных кавычках, хотя в строке есть и двойная             → ⑤
  json-quote-raw ......... двойная кавычка в базу без обратной косой                         → ⑤
  backslash-raw .......... обратная косая на экран без второй косой                          → ⑥
  json-backslash-raw ..... обратная косая в базу без второй косой                            → ⑥
  cyrillic-escaped ....... кириллица считается непечатаемой                                  → ⑦
  letters-as-hex ......... табуляция на экран как \x09                                       → ⑧
  json-letters-as-u ...... табуляция в базу как \u0009                                       → ⑧
  control-as-is .......... знаки до U+0020 (кроме \t \n \r) на экран как есть                → ⑨
  json-control-raw ....... знаки до U+0020 (кроме букв json) в базу как есть                 → ⑨
  space-escaped .......... пробел на экран как \x20                                          → ⑩
  del-as-is .............. U+007F на экран как есть                                          → ⑪
  json-del-escaped ....... U+007F в базу как \u007f                                          → ⑪
  tilde-escaped .......... тильда на экран как \x7e                                          → ⑫
  latin1-all-printable ... в области U+0080–U+00FF всё печатаемое                            → ⑬
  latin1-none-printable .. в области U+0080–U+00FF ничего печатаемого                        → ⑭
  punct-all-printable .... в области U+2000–U+2FFF всё печатаемое                            → ⑮
  punct-none-printable ... в области U+2000–U+2FFF ничего печатаемого                        → ⑯
  astral-all-printable ... выше U+FFFF всё печатаемое                                        → ⑰
  astral-none-printable .. выше U+FFFF ничего печатаемого                                    → ⑱
  role-not-uppercased .... broadcast.py: имя роли не поднято в верхний регистр               → ⑲
  missing-db-passed ...... broadcast.py: несуществующая база не отказывает в клиенте          → ⑳
⚖️ Поломки признака «печатаемый» ограничены одной областью кодов, а не переворачивают его целиком: перевёрнутый целиком
признак провалил бы сразу все знаковые случаи, а правило — «поломка проваливает РОВНО свои случаи». У каждой из пяти
границ (ASCII снизу и сверху, области \xNN, \uNNNN, \UNNNNNNNN) по поломке на каждую сторону.
⚖️ У случаев ⑤ ⑥ ⑧ ⑨ ⑪ по две поломки: одна портит строку вывода, другая — столбец tags. Набор проваленных случаев
у такой пары один, поэтому у каждой поломки знакового случая (④–⑱) судится ещё и сторона провала (SIDE_OF):
«экран» — разошёлся только вывод, «база» — только столбец tags. Не та сторона или обе — поломка не засчитана.

ПОЛОМКИ СЛУЖБЫ — ОДНОЙ СБОРКОЙ. Копию исходников с поломками собирает mezo_stand.build_broken_service, копии клиента её
подставляет mezo_stand.point_client_to — как у bite-card-close-answer.py. Все поломки службы вложены в одну копию, и
каждая включается своим значением переменной среды BITE_FEED_BROADCAST_BREAK (клиент передаёт среду службе): сборка
одна. Поломки печати знаков живут в помощниках BiteQuote, BiteRepr, BiteRegion и BiteJson, которые первыми правками
(SWITCH_EDITS) вкладываются в копию PyText.cs и зовутся из repr() и json.dumps до их обычной ветки. Без переменной копия
обязана вести себя как чистая служба — это сверяет контрольный прогон всех случаев на ней («контроль», строкой без знака
исхода); не сошлось — провал приёмки.
Образец поломки не нашёлся или нашёлся не один раз — «НЕ ЗАПУСТИЛАСЬ», код 2 (проверяется до прогона, и без службы
тоже). Копия службы с поломками не собралась — так же: это не «поймана» и не «прошла».

ТРЕТИЙ ИСХОД. Случаю, которому нужна настоящая служба, при её отсутствии — «⚪ … пропущен: не проверено: НЕ ИЗМЕРЕНО …»;
поломкам службы — так же. Всё прочее прошло — итог «✅ ПРИНЯТА — пройдено N, не проверено M; код 2», пропуск объявлен
mezo_stand.accepted_with_skips. Там, где служба собрана (CI), пропусков нет: код 0 — все случаи и все поломки; 1 — нет;
2 — не смогла мерить или часть не проверена.

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS), без
признаков сессии и без BITE_FEED_BROADCAST_BREAK вызывающего; домашняя и временная папки — внутри каталога случая,
PYTHONIOENCODING=utf-8, MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER — каталог случая.

⚖️ ГРАНИЦЫ: отказы, где прежний скрипт падал трассировкой (нет таблицы messages, --db на каталог или на файл не базы,
база занята дольше пяти секунд), и ответ клиента без службы (код 69) здесь не проверяются; знаки, назначенные в Юникоде
15.1 и 16.0, служба печатает по таблице своей версии Python (она названа в документе выпуска), а прежний скрипт на
Python 3.12 и 3.13 печатал их с обратной косой — этого расхождения приёмка не судит.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from dataclasses import dataclass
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
CLIENT = "broadcast.py"
BODY_NAME = "feed-write"
SWITCH_ENV = "BITE_FEED_BROADCAST_BREAK"   # какая поломка копии службы включена
DROP_ENV = {"CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID",
            "CLAUDE_CODE_EXECPATH", SWITCH_ENV}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)

ROLE = "ALPHA"
TEXT = "проба объявления"
CTA_LINE = "   Роли увидят через read-broadcasts.py и ACK'нут; статус — read-broadcasts.py --status"
MISSING_LINE = "ERR: БД не найдена: "

FAKE_BODY = '''# -*- coding: utf-8 -*-
"""Подставное тело службы приёмки bite-feed-broadcast.py: `python body <имя тела> --request <файл>`.
Дописывает запрос в журнал FEED_FAKE_LOG одной строкой JSON и выходит кодом 0. Базу не открывает."""
import json
import os
import sys

args = sys.argv[1:]
with open(args[args.index("--request") + 1], encoding="utf-8") as f:
    request = json.load(f)
log = os.environ.get("FEED_FAKE_LOG")
if log:
    with open(log, "a", encoding="utf-8") as out:
        out.write(json.dumps({"argv": args[:1], "request": request}, ensure_ascii=False) + "\\n")
sys.exit(0)
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ ══════════════════════════════════════════════════════════════════════════════════════
# Правки копии исходников, без которых поломки печати знаков не включить: помощники в PyText.cs и их вызовы из repr()
# и json.dumps. Каждая — (файл в GordiWall, образец, замена); образец обязан встретиться в файле ровно один раз.
PYTEXT = "PyText.cs"
FEED = "FeedWriteBody.cs"
HELPERS_ANCHOR = "    public static bool IsPrintable(int cp) => InRanges(TextTables.PrintableRanges, cp);\n"
HELPERS = r'''
    /// <summary>Нарочная поломка приёмки bite-feed-broadcast.py: включена переменной среды.</summary>
    internal static bool BiteBroken(string name) =>
        Environment.GetEnvironmentVariable("BITE_FEED_BROADCAST_BREAK") == name;

    /// <summary>Кавычка repr() с нарочными поломками приёмки.</summary>
    private static char BiteQuote(string s, char quote)
    {
        if (BiteBroken("quote-always-single")) return '\'';
        if (BiteBroken("quote-ignores-double") && s.Contains('\'')) return '"';
        return quote;
    }

    /// <summary>Признак «печатаемый» с нарочной поломкой в одной области кодов: true или false решила поломка, null — нет.</summary>
    private static bool? BiteRegion(int cp)
    {
        if (cp >= 0x80 && cp <= 0xFF && BiteBroken("latin1-all-printable")) return true;
        if (cp >= 0x80 && cp <= 0xFF && BiteBroken("latin1-none-printable")) return false;
        if (cp >= 0x400 && cp <= 0x4FF && BiteBroken("cyrillic-escaped")) return false;
        if (cp >= 0x2000 && cp <= 0x2FFF && BiteBroken("punct-all-printable")) return true;
        if (cp >= 0x2000 && cp <= 0x2FFF && BiteBroken("punct-none-printable")) return false;
        if (cp > 0xFFFF && BiteBroken("astral-all-printable")) return true;
        if (cp > 0xFFFF && BiteBroken("astral-none-printable")) return false;
        return null;
    }

    /// <summary>Знак repr() с нарочными поломками приёмки: true — знак уже напечатан поломкой.</summary>
    private static bool BiteRepr(StringBuilder sb, string s, int i, int cp, int width)
    {
        if (cp == '\\' && BiteBroken("backslash-raw")) sb.Append('\\');
        else if (cp == '\t' && BiteBroken("letters-as-hex")) sb.Append("\\x09");
        else if (cp < 0x20 && cp != '\t' && cp != '\n' && cp != '\r' && BiteBroken("control-as-is")) sb.Append((char)cp);
        else if (cp == 0x20 && BiteBroken("space-escaped")) sb.Append("\\x20");
        else if (cp == 0x7E && BiteBroken("tilde-escaped")) sb.Append("\\x7e");
        else if (cp == 0x7F && BiteBroken("del-as-is")) sb.Append((char)cp);
        else if (BiteRegion(cp) is bool printable)
        {
            if (printable) sb.Append(s, i, width);
            else if (cp <= 0xFF) sb.Append("\\x").Append(cp.ToString("x2", CultureInfo.InvariantCulture));
            else if (cp <= 0xFFFF) sb.Append("\\u").Append(cp.ToString("x4", CultureInfo.InvariantCulture));
            else sb.Append("\\U").Append(cp.ToString("x8", CultureInfo.InvariantCulture));
        }
        else return false;
        return true;
    }

    /// <summary>Знак json.dumps с нарочными поломками приёмки: true — знак уже напечатан поломкой.</summary>
    private static bool BiteJson(StringBuilder sb, char c)
    {
        if (c == '"' && BiteBroken("json-quote-raw")) sb.Append(c);
        else if (c == '\\' && BiteBroken("json-backslash-raw")) sb.Append(c);
        else if (c == '\t' && BiteBroken("json-letters-as-u")) sb.Append("\\u0009");
        else if (c < 0x20 && c != '\n' && c != '\r' && c != '\t' && c != '\b' && c != '\f'
                 && BiteBroken("json-control-raw")) sb.Append(c);
        else if (c == 0x7F && BiteBroken("json-del-escaped")) sb.Append("\\u007f");
        else return false;
        return true;
    }
'''
QUOTE_ANCHOR = "        sb.Append(quote);\n        for ("
REPR_ANCHOR = "            var cp = CodePointAt(s, i, out var width);\n            if (cp == quote || "
JSON_ANCHOR = "            foreach (var c in items[n])\n"
SWITCH_EDITS = [
    (PYTEXT, HELPERS_ANCHOR, HELPERS_ANCHOR + HELPERS),
    (PYTEXT, QUOTE_ANCHOR, "        quote = BiteQuote(s, quote);\n" + QUOTE_ANCHOR),
    (PYTEXT, REPR_ANCHOR, "            var cp = CodePointAt(s, i, out var width);\n"
                          "            if (BiteRepr(sb, s, i, cp, width)) { i += width; continue; }\n"
                          "            if (cp == quote || "),
    (PYTEXT, JSON_ANCHOR, JSON_ANCHOR + "                if (!BiteJson(sb, c))\n"),
]
# Поломка службы: имя → (файл в GordiWall, образец, замена, случаи). Все вкладываются в ОДНУ копию исходников; каждая
# действует, только когда BITE_FEED_BROADCAST_BREAK равна её имени. Запись из None — поломка живёт в помощнике из
# SWITCH_EDITS или в замене соседней записи (одно место кода).
SERVICE_BREAKS = {
    "fyi-priority-high": (
        FEED, "        var priority = a.Cta ? \"high\" : \"normal\";\n",
        "        var priority = (a.Cta && !PyText.BiteBroken(\"cta-priority-normal\"))\n"
        "                       || (!a.Cta && PyText.BiteBroken(\"fyi-priority-high\")) ? \"high\" : \"normal\";\n",
        {"①"}),
    "cta-priority-normal": (None, None, None, {"②"}),      # в замене fyi-priority-high
    "duplicates-kept": (
        FEED, "            if (t.Length > 0 && !tags.Contains(t)) tags.Add(t);\n",
        "            if (t.Length > 0 && (PyText.BiteBroken(\"duplicates-kept\") || !tags.Contains(t))) tags.Add(t);\n",
        {"③"}),
    "quote-always-single": (None, None, None, {"④"}),      # BiteQuote
    "quote-ignores-double": (None, None, None, {"⑤"}),     # BiteQuote
    "json-quote-raw": (None, None, None, {"⑤"}),           # BiteJson
    "backslash-raw": (None, None, None, {"⑥"}),            # BiteRepr
    "json-backslash-raw": (None, None, None, {"⑥"}),       # BiteJson
    "cyrillic-escaped": (None, None, None, {"⑦"}),         # BiteRegion
    "letters-as-hex": (None, None, None, {"⑧"}),           # BiteRepr
    "json-letters-as-u": (None, None, None, {"⑧"}),        # BiteJson
    "control-as-is": (None, None, None, {"⑨"}),            # BiteRepr
    "json-control-raw": (None, None, None, {"⑨"}),         # BiteJson
    "space-escaped": (None, None, None, {"⑩"}),            # BiteRepr
    "del-as-is": (None, None, None, {"⑪"}),                # BiteRepr
    "json-del-escaped": (None, None, None, {"⑪"}),         # BiteJson
    "tilde-escaped": (None, None, None, {"⑫"}),            # BiteRepr
    "latin1-all-printable": (None, None, None, {"⑬"}),     # BiteRegion
    "latin1-none-printable": (None, None, None, {"⑭"}),    # BiteRegion
    "punct-all-printable": (None, None, None, {"⑮"}),      # BiteRegion
    "punct-none-printable": (None, None, None, {"⑯"}),     # BiteRegion
    "astral-all-printable": (None, None, None, {"⑰"}),     # BiteRegion
    "astral-none-printable": (None, None, None, {"⑱"}),    # BiteRegion
}
# Поломка клиента: правится копия broadcast.py, служба — подставная (случаи ⑲ и ⑳ меряются и без сборки службы)
CLIENT_BREAKS = {
    "role-not-uppercased": (
        "    args.role = args.role.strip().upper()\n",
        "    args.role = args.role.strip()  # нарочная поломка: регистр роли не поднят\n", {"⑲"}),
    "missing-db-passed": (
        "    args.db = str(resolve_db(args.db, __file__))",
        "    args.db = str(resolve_db(args.db, __file__, must_exist=False))", {"⑳"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

# Знаковые случаи: тег, как он уходит в --tags, и как его обязан напечатать repr() (строка — дословно, не вычислением:
# приёмку могут гнать Python другой версии, а ожидание обязано быть одним)
SIGN_CASES = {
    "④": ("it's", "\"it's\""),
    "⑤": ("it's\"x\"", "'it\\'s\"x\"'"),
    "⑥": ("a\\b", "'a\\\\b'"),
    "⑦": ("релиз", "'релиз'"),
    "⑧": ("a\tb\nc\rd", "'a\\tb\\nc\\rd'"),
    "⑨": ("a\x1fb", "'a\\x1fb'"),
    "⑩": ("a b", "'a b'"),
    "⑪": ("a\x7fb", "'a\\x7fb'"),
    "⑫": ("a~b", "'a~b'"),
    "⑬": ("a\xa0b", "'a\\xa0b'"),
    "⑭": ("a\xa1b", "'a\xa1b'"),
    "⑮": ("a\u200bb", "'a\\u200bb'"),
    "⑯": ("a‐b", "'a‐b'"),
    "⑰": ("a\U000e0001b", "'a\\U000e0001b'"),
    "⑱": ("a\U0001f600b", "'a\U0001f600b'"),
}
# Сторона, на которой поломка знакового случая обязана быть видна: screen — строка вывода, base — столбец tags.
# У поломок одного случая стороны разные, и суд по одному набору проваленных случаев их бы не различил.
SIDE_OF = {name: ("base" if name.startswith("json-") else "screen")
           for name, (_file, _anchor, _repl, cases) in SERVICE_BREAKS.items() if cases <= set(SIGN_CASES)}
OUT_MARK = " · ждали вывод "     # так tags_verdict называет расхождение строки вывода
BASE_MARK = " · ждали tags "     # и расхождение столбца tags

CASE_NAMES = {
    "①": "простое объявление — строка ленты (роль, текст, ALL, normal) и ровно строка вывода",
    "②": "--cta — ALL и CTA, high; строка вывода и строка о read-broadcasts.py",
    "③": "теги с пробелами по краям, пустые и повторы — ['ALL', 'release', 'ui']",
    "④": "одинарная кавычка — repr в двойных кавычках",
    "⑤": "обе кавычки — repr в одинарных с обратной косой; в базе двойная с обратной косой",
    "⑥": "обратная косая — с обратной косой на экране и в базе",
    "⑦": "кириллица — как есть на экране и в базе",
    "⑧": "табуляция, перевод строки, возврат каретки — буквами на экране и в базе",
    "⑨": "U+001F — \\x1f на экране, \\u001f в базе",
    "⑩": "пробел — как есть",
    "⑪": "U+007F — \\x7f на экране, в базе как есть",
    "⑫": "тильда — как есть",
    "⑬": "U+00A0 — \\xa0",
    "⑭": "U+00A1 — как есть",
    "⑮": "U+200B — \\u200b",
    "⑯": "U+2010 — как есть",
    "⑰": "U+E0001 — \\U000e0001",
    "⑱": "U+1F600 — как есть (пара суррогатов — один знак)",
    "⑲": "--role « beta » — клиент прислал службе роль BETA, broadcast и полный путь базы",
    "⑳": "несуществующая база — код 1, «БД не найдена», файл не создан, служба не звалась",
}


class Refused(Exception):
    """Приёмка не может мерить: нет файла схемы, образца поломки, база не строится."""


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


def last_id(db: Path) -> int:
    return read_rows(db, "SELECT COALESCE(MAX(id), 0) FROM messages")[0][0]


def new_rows(db: Path, after: int) -> list:
    return read_rows(db, "SELECT id, writer_role, body_md, tags, priority FROM messages WHERE id > ? ORDER BY id", after)


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
class Stand:
    """Общее для всех прогонов: база и подставное тело."""

    def __init__(self, root: Path, real_exe: Path | None, real_why: str):
        self.root = root
        self.real_exe = real_exe
        self.real_why = real_why
        self.body = root / "body"
        self.body.write_text(FAKE_BODY, encoding="utf-8")
        self.db = root / "base" / "full.db"

    def build_base(self) -> None:
        """База «файл схемы + все шаги STEPS»: шаги пакета применены по порядку своими программами."""
        schemas = sorted(SCHEMA_DIR.glob("mezosync_v*.sql"),
                         key=lambda p: int("".join(ch for ch in p.stem.split("_v")[-1] if ch.isdigit()) or 0))
        if not schemas:
            raise Refused(f"в {SCHEMA_DIR} нет ни одного mezosync_v*.sql — базу строить не из чего")
        self.db.parent.mkdir()
        con = sqlite3.connect(str(self.db))
        con.executescript(schemas[-1].read_text(encoding="utf-8"))
        con.commit()
        con.close()
        env = case_env(self.root / "base-env", container=None)
        for step in load_steps():
            r = run_py(SCRIPTS / "migrations" / f"{step}.py", ["--db", self.db], env=env, cwd=self.root)
            if r.code != 0:
                last = ((r.err or r.out).strip().splitlines() or ["—"])[-1]
                raise Refused(f"шаг {step} пакета на своей базе ответил кодом {r.code}: {plain(last)[:200]}")
        if not read_rows(self.db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'messages'"):
            raise Refused("в базе из схемы и шагов пакета нет таблицы messages — объявлению писать некуда")


def load_steps() -> list:
    import importlib.util
    spec = importlib.util.spec_from_file_location("schema_step_order_for_feed_broadcast",
                                                  SCRIPTS / "schema_step_order.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.STEPS)


def copy_scripts(dest: Path, changed: dict) -> Path:
    shutil.copytree(SCRIPTS, dest, ignore=shutil.ignore_patterns("__pycache__", "wall-origin.txt*"))
    for rel, text in changed.items():
        (dest / rel).write_text(text, encoding="utf-8", newline="\n")
    return dest


class Run:
    """Один прогон: чистый, контрольный или с одной поломкой. Копии scripts делаются по требованию."""

    def __init__(self, stand: Stand, label: str, changed: dict, exe: Path | None, *, exe_is_copy: bool = False,
                 switch: str | None = None):
        self.stand = stand
        self.root = stand.root / "runs" / label
        self.root.mkdir(parents=True)
        self.changed = changed
        self.exe = exe
        self.exe_is_copy = exe_is_copy
        self.switch = switch
        self._dirs: dict = {}
        self._n = 0

    def scripts(self, kind: str) -> Path:
        """real — настоящая служба (или копия с поломками); fake — подставная."""
        if kind in self._dirs:
            return self._dirs[kind]
        d = copy_scripts(self.root / f"scripts-{kind}", self.changed)
        if kind == "fake":
            mezo_wall.write_origin(d, sys.executable)
        elif self.exe_is_copy:
            mezo_stand.point_client_to(d, self.exe)
        else:
            mezo_wall.write_origin(d, self.exe)
        self._dirs[kind] = d
        return d

    def base(self, tag: str) -> tuple[Path, Path]:
        """Каталог случая и база программы в нём (копия базы стенда)."""
        self._n += 1
        where = self.root / f"{self._n:02d}-{tag}"
        (where / "copy").mkdir(parents=True)
        db = where / "copy" / "mezosync.db"
        shutil.copyfile(self.stand.db, db)
        shutil.copyfile(self.stand.body, where / "body")
        return where, db

    def env(self, where: Path, **extra) -> dict:
        switch = {SWITCH_ENV: self.switch} if self.switch else {}
        return case_env(where, container=where, **switch, **extra)

    def broadcast(self, where: Path, *args, kind: str = "real", **extra_env) -> Ran:
        return run_py(self.scripts(kind) / CLIENT, list(args), env=self.env(where, **extra_env), cwd=where)


def said(flag: bool) -> str:
    return "да" if flag else "НЕТ"


def announce_line(n: int, role: str, kind: str, shown_tags: str) -> str:
    return f"📣 BROADCAST #{n} [{role}] {kind} tags={shown_tags}"


# ═══ СЛУЧАИ: каждый → (True / False, подробность) ═══════════════════════════════════════════════════════════
def run_and_read(run: Run, tag: str, *args) -> tuple:
    """Объявление ролью ALPHA в свою копию базы: (вывод программы, новые строки ленты)."""
    where, db = run.base(tag)
    before = last_id(db)
    r = run.broadcast(where, "--db", db, "--role", ROLE, "--body", TEXT, *args)
    return r, new_rows(db, before)


def case_fyi(run: Run) -> tuple:
    r, rows = run_and_read(run, "fyi")
    if len(rows) != 1:
        return False, f"код {r.code}, новых строк ленты {len(rows)} (ждали 1){tail(r)}"
    n, writer, body, tags, priority = rows[0]
    want_out = announce_line(n, ROLE, "FYI", "['ALL']") + "\n"
    ok = (r.code == 0 and r.err == "" and r.out == want_out
          and (writer, body, tags, priority) == (ROLE, TEXT, '["ALL"]', "normal"))
    return ok, (f"код {r.code}, вывод {r.out!r}, поток ошибок {'пуст' if not r.err else repr(r.err[:120])}, "
                f"строка ленты {(writer, body, tags, priority)!r}")


def case_cta(run: Run) -> tuple:
    r, rows = run_and_read(run, "cta", "--cta")
    if len(rows) != 1:
        return False, f"код {r.code}, новых строк ленты {len(rows)} (ждали 1){tail(r)}"
    n, writer, body, tags, priority = rows[0]
    want_out = announce_line(n, ROLE, "CTA (ждёт ACK)", "['ALL', 'CTA']") + "\n" + CTA_LINE + "\n"
    ok = (r.code == 0 and r.err == "" and r.out == want_out
          and (writer, body, tags, priority) == (ROLE, TEXT, '["ALL", "CTA"]', "high"))
    return ok, (f"код {r.code}, вывод {r.out!r}, поток ошибок {'пуст' if not r.err else repr(r.err[:120])}, "
                f"строка ленты {(writer, body, tags, priority)!r}")


def tags_verdict(r: Ran, rows: list, shown: str, stored: str) -> tuple:
    """Код 0, поток ошибок пуст, ровно одна новая строка; вывод — ровно строка FYI с shown; столбец tags — stored."""
    if len(rows) != 1:
        return False, f"код {r.code}, новых строк ленты {len(rows)} (ждали 1){tail(r)}"
    n, _writer, _body, tags, _priority = rows[0]
    want_out = announce_line(n, ROLE, "FYI", shown) + "\n"
    ok = r.code == 0 and r.err == "" and r.out == want_out and tags == stored
    detail = f"код {r.code}, вывод {r.out!r}, tags в базе {tags!r}"
    if r.out != want_out:
        detail += f"{OUT_MARK}{want_out!r}"
    if tags != stored:
        detail += f"{BASE_MARK}{stored!r}"
    if r.err:
        detail += f" · поток ошибок {r.err[:160]!r}"
    return ok, detail


def case_repeated(run: Run) -> tuple:
    r, rows = run_and_read(run, "repeated", "--tags", " release ,ALL,,release,ui")
    return tags_verdict(r, rows, "['ALL', 'release', 'ui']", '["ALL", "release", "ui"]')


def sign_case(case: str):
    raw, shown = SIGN_CASES[case]

    def check(run: Run) -> tuple:
        r, rows = run_and_read(run, f"sign-{len(raw)}-{ord(raw[1]):x}", "--tags", raw)
        return tags_verdict(r, rows, f"['ALL', {shown}]", json.dumps(["ALL", raw], ensure_ascii=False))
    return check


def fake_log(where: Path) -> list:
    log = where / "fake-log.jsonl"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def case_role(run: Run) -> tuple:
    where, db = run.base("role")
    log = where / "fake-log.jsonl"
    r = run.broadcast(where, "--db", db, "--role", " beta ", "--body", TEXT, kind="fake", FEED_FAKE_LOG=log)
    calls = fake_log(where)
    request = calls[0]["request"] if len(calls) == 1 else {}
    argv = calls[0]["argv"] if len(calls) == 1 else []
    ok = (r.code == 0 and len(calls) == 1 and argv == [BODY_NAME] and request.get("cmd") == "broadcast"
          and request.get("role") == "BETA" and request.get("db") == str(db.resolve()))
    return ok, (f"код {r.code}, вызовов службы {len(calls)}, тело {argv}, подкоманда {request.get('cmd')!r}, "
                f"роль {request.get('role')!r}, путь базы полный: {said(request.get('db') == str(db.resolve()))}"
                + ("" if ok else tail(r)))


def case_missing(run: Run) -> tuple:
    where, db = run.base("missing")
    absent = db.parent / "absent.db"
    log = where / "fake-log.jsonl"
    r = run.broadcast(where, "--db", absent, "--role", ROLE, "--body", TEXT, kind="fake", FEED_FAKE_LOG=log)
    calls = fake_log(where)
    said_missing = r.err.startswith(MISSING_LINE)
    ok = r.code == 1 and said_missing and not absent.exists() and not calls
    return ok, (f"код {r.code}, «{MISSING_LINE.strip()}» в потоке ошибок: {said(said_missing)}, файл создан: "
                f"{said(absent.exists())}, вызовов службы {len(calls)}" + ("" if ok else tail(r)))


@dataclass
class Part:
    case: str
    real: bool
    func: object


PARTS = ([Part("①", True, case_fyi), Part("②", True, case_cta), Part("③", True, case_repeated)]
         + [Part(c, True, sign_case(c)) for c in SIGN_CASES]
         + [Part("⑲", False, case_role), Part("⑳", False, case_missing)])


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
    """Правки копии исходников службы: помощники и их вызовы, затем все поломки. Образец не один — Refused."""
    edits = list(SWITCH_EDITS) + [(f, anchor, repl) for f, anchor, repl, _cases in SERVICE_BREAKS.values() if f]
    texts: dict = {}
    for name, anchor, _repl in edits:
        path = SERVICE_DIR / name
        if name not in texts:
            texts[name] = path.read_bytes().decode("utf-8").replace("\r\n", "\n") if path.is_file() else ""
        n = texts[name].count(anchor)
        if n != 1:
            raise Refused(f"поломку службы вложить некуда: образец встретился в {name} {n} раз, а нужно ровно 1 — "
                          f"{anchor.strip().splitlines()[0][:90]!r}")
    return edits


def anchored_client(name: str) -> str:
    anchor, replacement, _cases = CLIENT_BREAKS[name]
    path = SCRIPTS / CLIENT
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    n = text.count(anchor)
    if n != 1:
        raise Refused(f"поломку «{name}» вложить некуда: образец встретился в {CLIENT} {n} раз, а нужно ровно 1 — "
                      f"{anchor.strip()[:90]!r}")
    return text.replace(anchor, replacement)


def find_real_service() -> tuple:
    try:
        exe = mezo_wall.locate(SCRIPTS / CLIENT)
    except mezo_wall.WallError as e:
        return None, f"настоящей службы нет: {e}"
    return Path(exe), ""


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка переноса broadcast.py в тело feed-write службы")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: {CLIENT} (копии из {SCRIPTS}) и тело {BODY_NAME} службы ({SERVICE_DIR})")
    real_exe, real_why = find_real_service()
    print(f"   служба: {'настоящая — ' + str(real_exe) if real_exe else real_why + ' — случаи на ней НЕ ИЗМЕРЕНЫ'}")

    stand_root = mezo_stand.new("bite-feed-broadcast-")
    stand = Stand(stand_root, real_exe, real_why)
    try:
        service_edits = anchored_service()
        client_texts = {name: anchored_client(name) for name in CLIENT_BREAKS}
        stand.build_base()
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
        control = Run(stand, "control", {}, broken_exe, exe_is_copy=True)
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
        expected = SERVICE_BREAKS[name][3] if service_break else CLIENT_BREAKS[name][2]
        if service_break and broken_exe is None:
            skipped_breaks += 1
            skipped_break_names.append(f"поломка {name}")
            print(f"⚪ нарочная поломка «{name}»: ждали ровно {' '.join(sorted(expected))}")
            print(f"   пропущен: не проверено: НЕ ИЗМЕРЕНО — {real_why}")
            continue
        if service_break:
            run = Run(stand, f"break-{name}", {}, broken_exe, exe_is_copy=True, switch=name)
        else:
            run = Run(stand, f"break-{name}", {CLIENT: client_texts[name]}, real_exe)
        res = dict(results)
        for p in PARTS:
            if p.real or not service_break:
                res[p.case] = run_part(p, run)
        red = {c for c, (state, _d) in res.items() if state == "fail"}
        exact = red == expected
        side_said = ""
        if exact and name in SIDE_OF:
            # тот же случай проваливают две поломки — на экране и в базе; судится ещё и сторона провала
            shown = res[next(iter(expected))][1]
            on_screen, in_base = OUT_MARK in shown, BASE_MARK in shown
            exact = (on_screen and not in_base) if SIDE_OF[name] == "screen" else (in_base and not on_screen)
            seen = " и ".join(w for w, on in (("экран", on_screen), ("база", in_base)) if on) or "не названа"
            side_said = f" · сторона провала: {seen}, ждали только {'экран' if SIDE_OF[name] == 'screen' else 'базу'}"
        caught += exact
        print(f"{'✅' if exact else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(red)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}{side_said}")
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
