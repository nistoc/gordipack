#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""bite-feed-read-broadcasts.py — приёмка переноса показа и подтверждения объявлений (scripts/read-broadcasts.py) в службу.

    python vnext/prototype/bite-feed-read-broadcasts.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-feed-read-broadcasts.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Тонкий клиент scripts/read-broadcasts.py; тело feed-read службы — показ объявлений роли и состояние
подтверждений (vnext/service/GordiWall/FeedReadBody.cs); подкоманда broadcast-ack тела feed-write — подтверждение
(FeedWriteBody.Ack.cs); показ часа «UTC (местное)» (LocalTime.cs). База — своя, во временном каталоге mezo_stand:
самый свежий schema/mezosync_v*.sql и все шаги STEPS из scripts/schema_step_order.py; роли HELM, OMEGA, KEEL и RUDDER
посажены mezo_stand.seed_roles (живые, с отметкой прочитанного), затем RUDDER снята (roles.lifecycle='closed').
Каждый случай кладёт свои записки прямо в свою копию базы. Испытуемое зовётся программой из КОПИИ каталога scripts
пакета. Живой базы приёмка не касается.

СЛУЖБА. Настоящая — сборка пакета для текущих исходников (mezo_wall.locate от scripts/read-broadcasts.py пакета);
приёмка её НЕ собирает. Сборки нет — отказ мерить: строка «⛔ НЕ ЗАПУСТИЛАСЬ …» в поток ошибок и код 2
(mezo_stand.refuse); прочие случаи без настоящей службы не гоняются. Подставная служба — wall-origin.txt рядом с копией
scripts называет интерпретатор Python, а в каталоге случая лежит файл «body»: он дописывает полученный запрос в журнал
случая и отвечает тем, что задано переменной FEED_FAKE_REPLY (иначе ничего и код 0). На ней судится то, что клиент
делает сам: разбор неразобранного ответа (⑱ ㉖) и отказ до службы (⑳ ㉑).

Случаи (строка итога на каждый, всего 26). Читатель — HELM:
  ①  входящие, --role « helm »: объявление (ALL) — FYI; призыв с ALL и призыв без ALL — 🔔CTA; свои (автор «helm»),
     уже подтверждённые ролью, без тегов и со строчным ["all"] не показаны; подтверждение ДРУГОЙ роли не скрывает;
     строка с командой подтверждения — путь клиента до знака, роль HELM, номера призывов
  ②  записки из истории (messages_history) и из архива (messages_archive) видны так же, как живые
  ③  --all: подтверждённые показаны с пометкой « (уже ACK)», подтверждённый призыв — и в строке подтверждения
  ④  показать нечего — ровно строка «📭 [HELM] Нет непрочитанных broadcast'ов.»
  ⑤  одни объявления без призыва — строки с командой подтверждения нет
  ⑥  виды поля tags: словарь (ключ ALL; ключи CTA и ALL), строка JSON с ALL внутри, список с числом — показаны;
     текст не JSON, NULL, пустая строка, вложенный список, число JSON, словарь со строчным ключом all — не показаны
  ⑦  текст ровно 220 знаков, 120 из них вне BMP (в UTF-16 — пары суррогатов) — показан целиком
  ⑧  текст 221 знак — показаны первые 220
  ⑨  --status: строка «исключены …: RUDDER»; призыв из архива; «✅ ВСЕ» и «⏳ ждём: …»; автор себя не ждёт;
     подтверждение, записанное строчными, и подтверждение снятой роли
  ⑩  --status без призывов — ровно строка «✅ Нет CTA-broadcast'ов.»
  ⑪  --status на базе без таблицы roles — строка-справка; круг ожидаемых — роли из read_cursors как есть
  ⑫  показ и --status на базе без таблицы broadcast_acks — таблица заведена текстом прежнего скрипта до знака
  ⑬  подтверждение на базе без таблицы broadcast_acks — таблица заведена, строка записана
  ⑭  подтверждение объявления и призыва без ALL; повтор того же — тот же вывод, строк не прибавилось
  ⑮  подтверждение объявления из архива — записано
  ⑯  номер не объявления (живая записка и история) и номер, которого нет, — строки пропуска, ничего не записано
  ⑰  номер вне 64 бит после годного — строка подтверждения напечатана, «тело feed-write: OverflowError …» и код 70,
     записанное откачено
  ⑱  подставная служба ответила на подтверждение мусором — исход неизвестен: код 6, две строки, вывод пуст; запрос
     клиента — тело feed-write, подкоманда broadcast-ack, роль, номера и полный путь базы
  ⑲  службы нет — код 69 и одна строка во всех трёх режимах; таблица broadcast_acks не заведена
  ⑳  базы нет — код 1 и «ERR: БД не найдена: …» во всех трёх режимах, файл не создан, служба не звалась
  ㉑  --help — код 0 и справка; нечисловой номер — код 2 и строка argparse; служба не звалась
  ㉒  без роли и с пустой ролью: показ и подтверждение — код 1 и строка прежнего скрипта; ничего не записано
  ㉓  час на ЭТОЙ машине (пояс как есть) — каждая метка как у scripts/local_time.py в той же среде
  ㉔  час в поясе UTC (как в CI)
  ㉕  час в поясе +01:00 (переменная TZ)
  ㉖  подставная служба ответила на подтверждение кодом 70. Первая строка её потока ошибок не «тело feed-write:»
     или поток ошибок пуст — исход неизвестен: код 6, две строки, во второй «служба: код 70». Первая строка —
     «тело feed-write: …» — отказ: код 70, вывод и строка службы как есть
Метки часа ㉓–㉕: полдень, дробные секунды, разделитель T, пара по обе стороны местной полуночи (её час UTC находит
scripts/local_time.py в среде случая), пара по обе стороны полуночи UTC, пустая метка («—») и метка не дата. Ожидание
каждой метки — вывод scripts/local_time.py в той же среде, через обёртку прежнего скрипта (метка до минут).
В остальных случаях часть «(… местное)» и путь клиента в строке подтверждения (кроме ①) заменяются знаком «…» и в
ожидании, и в выводе: поломка часа и поломка пути проваливают ровно свои случаи.

Нарочные поломки — каждая обязана провалить ровно названные случаи:
  live-feed ............ показ и состояние читают живую таблицу messages, а не вид               → ② ⑨
  ack-live ............. номер подтверждения ищется в живой таблице, а не в виде                 → ⑮
  no-acks-table ........ читающее тело таблицу broadcast_acks не заводит                         → ⑫
  ack-no-table ......... подтверждение таблицу broadcast_acks не заводит                         → ⑬
  predicate-all-only ... предмет подтверждения — только объявление (ALL), призыв без ALL — нет   → ① ⑭
  own-shown ............ свои записки показываются                                               → ①
  acked-shown .......... подтверждённые ролью показываются и без --all                           → ①
  all-ignored .......... --all не действует                                                      → ③
  empty-as-list ........ пустой показ печатается заголовком списка                               → ④
  cta-prompt-always .... строка с командой подтверждения и без призывов                          → ⑤
  tags-list-only ....... теги читаются только из списка (словарь и строка JSON — мимо)           → ⑥
  cut-by-units ......... текст обрезается по единицам UTF-16, а не по знакам                     → ⑦
  body-width-221 ....... текст обрезается по 221 знаку                                            → ⑧
  closed-kept .......... снятые роли остаются в круге ожидаемых                                  → ⑨
  writer-expected ...... автор призыва ждёт подтверждения от себя                                → ⑨
  no-cta-as-list ....... без призывов печатается не строка «Нет CTA», а состояние                → ⑩
  roles-missing-crash .. нет таблицы roles — сбой вместо строки-справки                          → ⑪
  skip-recorded ........ номер не объявления всё же записывается                                 → ⑯
  ack-duplicate-fails .. повторное подтверждение падает (INSERT без OR IGNORE)                   → ⑭
  ack-commit-each ...... фиксация после каждого номера, а не один раз в конце                    → ⑰
  no-role-code-0 ....... показ без роли — строка отказа, но код 0                                → ㉒
  hour-shifted ......... показ часа сдвинут на 60 минут (ловится в любом поясе)                  → ㉓ ㉔ ㉕
  client-path-bare ..... клиент шлёт службе имя файла, а не полный путь                          → ①
  role-not-uppercased .. клиент не поднимает имя роли в верхний регистр                          → ①
  unknown-as-written ... неразобранный ответ подтверждения принят за записанный                  → ⑱ ㉖
  no-service-unknown ... «службы нет» у подтверждения прочитан как «исход неизвестен»            → ⑲
  missing-db-passed .... несуществующая база не отказывает в клиенте                            → ⑳
  parse-exit-1 ......... отказ разбора ключей выходит кодом 1, а не 2                            → ㉑
  any-70-refused ....... любой код 70 принят за отказ службы, и без её строки отказа             → ㉖
Последние семь — правки копии read-broadcasts.py; остальные — копии исходников службы.

ПОЛОМКИ СЛУЖБЫ — ОДНОЙ СБОРКОЙ. Копию исходников с поломками собирает mezo_stand.build_broken_service, копии клиента её
подставляет mezo_stand.point_client_to. Все поломки службы вложены в одну копию, и каждая включается своим значением
переменной среды BITE_FEED_READ_BREAK (клиент передаёт среду службе): сборка одна. Помощник BiteBroken первой правкой
(SWITCH_EDITS) вкладывается в копию FeedReadBody.cs. Без переменной копия обязана вести себя как чистая служба — это
сверяет контрольный прогон всех случаев на ней («контроль»); не сошлось — провал приёмки.
Образцы всех поломок сверяются до прогона, и без службы тоже, — правки по очереди, как их кладёт build_broken_service:
образец не нашёлся или нашёлся не один раз — «НЕ ЗАПУСТИЛАСЬ», код 2. Копия службы с поломками не собралась — так же.

ПОЯСА. Перед случаями приёмка спрашивает scripts/local_time.py (Python в подпроцессе) о метке 2026-06-15 12:00 под
переменной TZ поясов ㉔ и ㉕: обязано выйти «(12:00 местное)» и «(13:00 местное)». Иначе пояс на этой машине
переменной не задаётся — отказ мерить, код 2. Значения TZ: на Windows — в формате библиотеки C («UTC0», «XXX-1»: смещение
пишется как UTC минус местное), иначе — имена IANA («Etc/UTC», «Etc/GMT-1»: у Etc/GMT знак тоже обратный).

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS), без
признаков сессии и без BITE_FEED_READ_BREAK вызывающего; домашняя и временная папки — внутри каталога случая,
PYTHONIOENCODING=utf-8, PYTHON_COLORS=0 (справка argparse без цвета), MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER — каталог
случая. TZ вызывающего сохраняется (㉓).

⚖️ ГРАНИЦЫ: из мест, где прежний скрипт падал трассировкой, а служба отвечает «тело <имя>: причина» и кодом 70,
проверяется одно — номер вне 64 бит (⑰); база занята дольше пяти секунд, --db на каталог или на файл не базы, нет
вида messages_all или таблицы read_cursors, поле записки не текст, текст не UTF-8, теги глубже 400 уровней — не
проверяются. Ветку «другие местные сутки» показа часа (дата в скобках) видно только в поясе не UTC: её судят ㉕ и
пара у полуночи UTC, отдельной поломки у неё нет. Ответ кодом 64 от службы прежнего выпуска, у которой подкоманды
broadcast-ack ещё нет, не проверяется.
"""
from __future__ import annotations

import argparse
import json
import os
import re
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
CLIENT = "read-broadcasts.py"
READ_BODY = "feed-read"
WRITE_BODY = "feed-write"
SWITCH_ENV = "BITE_FEED_READ_BREAK"   # какая поломка копии службы включена
DROP_ENV = {"CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID",
            "CLAUDE_CODE_EXECPATH", SWITCH_ENV}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)

READER = "HELM"
CLOSED_ROLE = "RUDDER"
GROUP = ("HELM", "OMEGA", "KEEL", CLOSED_ROLE)
STRANGER = "MAST"   # автор записки, которого нет среди ролей группы: круг ожидаемых от него не зависит

if os.name == "nt":
    # формат TZ библиотеки C Windows: имя и смещение «UTC минус местное» — XXX-1 это +01:00
    ZONE_UTC, ZONE_PLUS1 = "UTC0", "XXX-1"
else:
    # имена IANA; у Etc/GMT знак обратный: Etc/GMT-1 это +01:00
    ZONE_UTC, ZONE_PLUS1 = "Etc/UTC", "Etc/GMT-1"
HOUR_ZONES = {"㉓": None, "㉔": ZONE_UTC, "㉕": ZONE_PLUS1}
NOON = "2026-06-15 12:00:00"
NOON_SHOWN = {ZONE_UTC: "2026-06-15 12:00 UTC (12:00 местное)", ZONE_PLUS1: "2026-06-15 12:00 UTC (13:00 местное)"}

# Таблица подтверждений — текстом ensure_acks_table прежнего скрипта до знака: с ним сверяется sqlite_master
ACKS_TABLE_SQL = """
        CREATE TABLE IF NOT EXISTS broadcast_acks (
            message_id INTEGER NOT NULL,
            role       TEXT NOT NULL,
            acked_at   TEXT NOT NULL DEFAULT (datetime('now')),
            PRIMARY KEY (message_id, role)
        )
    """
EMPTY_LINE = "📭 [HELM] Нет непрочитанных broadcast'ов.\n"
NO_CTA_LINE = "✅ Нет CTA-broadcast'ов.\n"
EXCLUDED_LINE = "исключены из круга ожидаемых (roles.lifecycle='closed'): RUDDER"
NO_ROLES_LINE = "ℹ️ таблицы roles нет — снятых ролей узнать неоткуда, круг как прежде"
NO_ROLE_INBOX = "ERR: инбокс требует --role (или используй --status)\n"
NO_ROLE_ACK = "ERR: --ack требует --role\n"
OVERFLOW_LINE = "тело feed-write: OverflowError: Python int too large to convert to SQLite INTEGER\n"
NO_SERVICE_START = "служба не найдена или не запустилась: "
MISSING_START = "ERR: БД не найдена: "
UNKNOWN_HEAD = ("⛔ исход неизвестен — посмотри подтверждения: read-broadcasts.py --role HELM --all "
                "(подтверждённые помечены «уже ACK»); повтор --ack безвреден: второй строки он не пишет\n")
UNKNOWN_LINES = UNKNOWN_HEAD + "   служба: код 0; ответ: мусор\n"
REFUSAL_70 = "тело feed-write: database is locked\n"   # строка отказа службы: от вызова в базе ничего нет
FOREIGN_70 = "сбой вне тела: ответ оборван\n"           # код 70 без строки отказа: что легло в базу, неизвестно
HELP_PARTS = ("Читать/подтверждать broadcast-объявления", "--db DB", "--role ROLE", "--ack ID [ID ...]", "--status",
              "--all")
BAD_ID_PART = "argument --ack: invalid int value: 'abc'"

FAKE_BODY = '''# -*- coding: utf-8 -*-
"""Подставное тело службы приёмки bite-feed-read-broadcasts.py: `python body <имя тела> --request <файл>`.
Дописывает запрос в журнал FEED_FAKE_LOG одной строкой JSON и отвечает тем, что задано в FEED_FAKE_REPLY (JSON с
полями code, out, err); не задано — ничего и код 0. Базу не открывает."""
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
reply = json.loads(os.environ.get("FEED_FAKE_REPLY") or '{"code": 0, "out": "", "err": ""}')
sys.stdout.buffer.write(reply["out"].encode("utf-8"))
sys.stderr.buffer.write(reply["err"].encode("utf-8"))
sys.exit(reply["code"])
'''

ZONE_PROBE = '''# -*- coding: utf-8 -*-
"""Помощник приёмки bite-feed-read-broadcasts.py: показ часа по scripts/local_time.py в среде вызова.
    python zone.py <каталог scripts> stamps    — из stdin список меток JSON, в stdout список показов JSON
    python zone.py <каталог scripts> midnight  — метки UTC минуты до местной полуночи 16.06.2026 и самой полуночи"""
import json
import sys
from datetime import datetime, timedelta

sys.path.insert(0, sys.argv[1])
from local_time import utc_to_local

if sys.argv[2] == "stamps":
    stamps = json.loads(sys.stdin.read())
    # обёртка прежнего скрипта: метка до минут ([:16]) — ширина строки, а не пояс
    print(json.dumps([utc_to_local(s[:16] if s else s) for s in stamps], ensure_ascii=False))
    sys.exit(0)
day = datetime(2026, 6, 16)
for quarter in range(-56, 57):
    at = day - timedelta(minutes=15 * quarter)
    shown = utc_to_local(at.strftime("%Y-%m-%d %H:%M"))
    if shown.endswith("(16.06 00:00 местное)") or (at.date() == day.date() and shown.endswith("(00:00 местное)")):
        print(json.dumps([(at - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S"),
                          at.strftime("%Y-%m-%d %H:%M:%S")]))
        sys.exit(0)
print("местная полночь 16.06.2026 не найдена ни при одном смещении от -14:00 до +14:00 с шагом 15 минут",
      file=sys.stderr)
sys.exit(1)
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ ══════════════════════════════════════════════════════════════════════════════════════
# Правки копии исходников: (файл в GordiWall, образец, замена). Кладутся по очереди, как у build_broken_service:
# образец каждой правки обязан встретиться ровно один раз в тексте, уже правленом предыдущими.
READ = "FeedReadBody.cs"
ACK = "FeedWriteBody.Ack.cs"
TIME = "LocalTime.cs"
HELPER_ANCHOR = "internal static class FeedReadBody\n{\n"
HELPER = ('    /// <summary>Нарочная поломка приёмки bite-feed-read-broadcasts.py: включена переменной среды.</summary>\n'
          '    internal static bool BiteBroken(string name) =>\n'
          '        Environment.GetEnvironmentVariable("BITE_FEED_READ_BREAK") == name;\n'
          '\n')
SWITCH_EDITS = [(READ, HELPER_ANCHOR, HELPER_ANCHOR + HELPER)]
# Поломка службы: имя → (правки, случаи). Все вкладываются в ОДНУ копию исходников; каждая действует, только когда
# BITE_FEED_READ_BREAK равна её имени.
SERVICE_BREAKS = {
    "live-feed": ([
        (READ, "        var rows = conn.Execute(InboxRows);\n",
         "        var rows = conn.Execute(BiteBroken(\"live-feed\") ? InboxRows.Replace(\"messages_all\", \"messages\")"
         " : InboxRows);\n"),
        (READ, "        foreach (var r in conn.Execute(StatusRows))\n",
         "        foreach (var r in conn.Execute(BiteBroken(\"live-feed\") ? StatusRows.Replace(\"messages_all\", "
         "\"messages\") : StatusRows))\n"),
    ], {"②", "⑨"}),
    "ack-live": ([
        (ACK, "            var row = conn.One(AckSource, mid);\n",
         "            var row = conn.One(FeedReadBody.BiteBroken(\"ack-live\") ? AckSource.Replace(\"messages_all\", "
         "\"messages\") : AckSource, mid);\n"),
    ], {"⑮"}),
    "no-acks-table": ([
        (READ, "            EnsureAcksTable(conn);\n            command(conn);\n",
         "            if (!BiteBroken(\"no-acks-table\")) EnsureAcksTable(conn);\n            command(conn);\n"),
    ], {"⑫"}),
    "ack-no-table": ([
        (ACK, "        FeedReadBody.EnsureAcksTable(conn);\n",
         "        if (!FeedReadBody.BiteBroken(\"ack-no-table\")) FeedReadBody.EnsureAcksTable(conn);\n"),
    ], {"⑬"}),
    "predicate-all-only": ([
        (READ, "    internal static bool IsAckable(object? tags) => IsBroadcast(tags) || IsCta(tags);\n",
         "    internal static bool IsAckable(object? tags) =>\n"
         "        IsBroadcast(tags) || (!BiteBroken(\"predicate-all-only\") && IsCta(tags));\n"),
    ], {"①", "⑭"}),
    "own-shown": ([
        (READ, "            if (UpperOf(r[1]) == PyText.Upper(me)) continue;   // свои не показываем\n",
         "            if (UpperOf(r[1]) == PyText.Upper(me) && !BiteBroken(\"own-shown\")) continue;\n"),
    ], {"①"}),
    "acked-shown": ([
        (READ, "            if (!showAll && acked.Contains(r[0])) continue;\n",
         "            if (!showAll && acked.Contains(r[0]) && !BiteBroken(\"acked-shown\")) continue;\n"),
    ], {"①"}),
    "all-ignored": ([
        (READ, "                var showAll = Flag(request, \"all\");\n",
         "                var showAll = Flag(request, \"all\") && !BiteBroken(\"all-ignored\");\n"),
    ], {"③"}),
    "empty-as-list": ([
        (READ, "        if (shown.Count == 0)\n",
         "        if (shown.Count == 0 && !BiteBroken(\"empty-as-list\"))\n"),
    ], {"④"}),
    "cta-prompt-always": ([
        (READ, "        if (ctaIds.Count > 0)\n",
         "        if (ctaIds.Count > 0 || BiteBroken(\"cta-prompt-always\"))\n"),
    ], {"⑤"}),
    "tags-list-only": ([
        (READ, "            BacklogReadBody.PyDict dict => dict.Values.ContainsKey(tag),\n",
         "            BacklogReadBody.PyDict dict => !BiteBroken(\"tags-list-only\") && dict.Values.ContainsKey(tag),\n"),
        (READ, "            string s => s.Contains(tag, StringComparison.Ordinal),\n",
         "            string s => !BiteBroken(\"tags-list-only\") && s.Contains(tag, StringComparison.Ordinal),\n"),
    ], {"⑥"}),
    "cut-by-units": ([
        (READ, "        body is string s ? PyText.Head(s, BodyWidth) : throw NotSubscriptable(body);\n",
         "        body is string s\n"
         "            ? (BiteBroken(\"cut-by-units\") ? s.Substring(0, Math.Min(s.Length, BodyWidth)) : PyText.Head(s, BodyWidth))\n"
         "            : throw NotSubscriptable(body);\n"),
    ], {"⑦"}),
    "body-width-221": ([
        (READ, "    private const int BodyWidth = 220;\n",
         "    private static int BodyWidth => BiteBroken(\"body-width-221\") ? 221 : 220;\n"),
    ], {"⑧"}),
    "closed-kept": ([
        (READ, "            roles = new HashSet<string>(rolesAll.Where(x => !closed.Contains(x)), StringComparer.Ordinal);\n",
         "            roles = BiteBroken(\"closed-kept\")\n"
         "                ? rolesAll\n"
         "                : new HashSet<string>(rolesAll.Where(x => !closed.Contains(x)), StringComparer.Ordinal);\n"),
    ], {"⑨"}),
    "writer-expected": ([
        (READ, "            expected.Remove(UpperOf(r[1]));   // автор себя не подтверждает\n",
         "            if (!BiteBroken(\"writer-expected\")) expected.Remove(UpperOf(r[1]));\n"),
    ], {"⑨"}),
    "no-cta-as-list": ([
        (READ, "        if (ctas.Count == 0)\n",
         "        if (ctas.Count == 0 && !BiteBroken(\"no-cta-as-list\"))\n"),
    ], {"⑩"}),
    "roles-missing-crash": ([
        (READ, "        catch (Exception e) when ((e is SqliteException se && CardsCommon.IsOperationalError(se)) "
               "|| e is DecoderFallbackException)\n",
         "        catch (Exception e) when (!BiteBroken(\"roles-missing-crash\")\n"
         "                                  && ((e is SqliteException se && CardsCommon.IsOperationalError(se)) "
         "|| e is DecoderFallbackException))\n"),
    ], {"⑪"}),
    "skip-recorded": ([
        (ACK, "                io.Print($\"  ⚠️ #{PyText.Show(mid)} не broadcast — пропуск\");\n",
         "                io.Print($\"  ⚠️ #{PyText.Show(mid)} не broadcast — пропуск\");\n"
         "                if (FeedReadBody.BiteBroken(\"skip-recorded\")) conn.Execute(InsertBroadcastAck, mid, role);\n"),
    ], {"⑯"}),
    "ack-duplicate-fails": ([
        (ACK, "            conn.Execute(InsertBroadcastAck, mid, role);\n",
         "            conn.Execute(FeedReadBody.BiteBroken(\"ack-duplicate-fails\")\n"
         "                ? InsertBroadcastAck.Replace(\"OR IGNORE \", \"\") : InsertBroadcastAck, mid, role);\n"),
    ], {"⑭"}),
    "ack-commit-each": ([
        (ACK, "            io.Print($\"  ✅ #{PyText.Show(mid)} ACK от {role}\");\n",
         "            io.Print($\"  ✅ #{PyText.Show(mid)} ACK от {role}\");\n"
         "            if (FeedReadBody.BiteBroken(\"ack-commit-each\")) conn.Commit();\n"),
    ], {"⑰"}),
    "no-role-code-0": ([
        (READ, "        if (!PyText.Truthy(role)) throw CardsCommon.Die(io, \"ERR: инбокс требует --role (или используй "
               "--status)\");\n",
         "        if (!PyText.Truthy(role))\n"
         "        {\n"
         "            if (BiteBroken(\"no-role-code-0\"))\n"
         "            {\n"
         "                io.PrintErr(\"ERR: инбокс требует --role (или используй --status)\");\n"
         "                return;\n"
         "            }\n"
         "            throw CardsCommon.Die(io, \"ERR: инбокс требует --role (или используй --status)\");\n"
         "        }\n"),
    ], {"㉒"}),
    "hour-shifted": ([
        (TIME, "        var utc = new DateTime(dt.Year, dt.Month, dt.Day, dt.Hour, dt.Minute, dt.Second, "
               "DateTimeKind.Utc);\n",
         "        var utc = new DateTime(dt.Year, dt.Month, dt.Day, dt.Hour, dt.Minute, dt.Second, "
         "DateTimeKind.Utc);\n"
         "        if (FeedReadBody.BiteBroken(\"hour-shifted\")) utc = utc.AddMinutes(60);\n"),
    ], {"㉓", "㉔", "㉕"}),
}
# Поломка клиента: правится копия read-broadcasts.py, служба — настоящая (или подставная в своих случаях)
CLIENT_BREAKS = {
    "client-path-bare": (
        "client=Path(__file__).resolve().as_posix())\n",
        "client=Path(__file__).name)  # нарочная поломка: имя файла вместо полного пути\n", {"①"}),
    "role-not-uppercased": (
        "        args.role = args.role.strip().upper()\n",
        "        args.role = args.role.strip()  # нарочная поломка: регистр роли не поднят\n", {"①"}),
    "unknown-as-written": (
        "    if recorded or refused:\n",
        "    if True:  # нарочная поломка: неразобранный ответ принят за записанный\n", {"⑱", "㉖"}),
    "no-service-unknown": (
        "    refused = (code in (1, 64, NO_SERVICE_CODE)\n",
        "    refused = (code in (1, 64)\n", {"⑲"}),
    "missing-db-passed": (
        "    args.db = str(resolve_db(args.db, __file__))",
        "    args.db = str(resolve_db(args.db, __file__, must_exist=False))", {"⑳"}),
    "parse-exit-1": (
        "    args = p.parse_args()\n",
        "    try:\n"
        "        args = p.parse_args()\n"
        "    except SystemExit as e:  # нарочная поломка: отказ разбора кодом 1\n"
        "        raise SystemExit(1 if e.code == 2 else e.code) from None\n", {"㉑"}),
    "any-70-refused": (
        "               or (code == 70 and err_lines and err_lines[0].startswith(\"тело feed-write:\")))\n",
        "               or code == 70)  # нарочная поломка: любой код 70 принят за отказ службы\n", {"㉖"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

CASE_NAMES = {
    "①": "входящие: FYI и призывы (с ALL и без); свои, подтверждённые, без тегов, строчные скрыты; команда подтверждения",
    "②": "записки из истории и из архива видны во входящих",
    "③": "--all — подтверждённые с пометкой «уже ACK»",
    "④": "показать нечего — ровно строка «Нет непрочитанных»",
    "⑤": "без призывов строки с командой подтверждения нет",
    "⑥": "виды поля tags: словарь, строка JSON, список с числом; не JSON, NULL, пусто, вложенный, число, all — скрыты",
    "⑦": "текст ровно 220 знаков (120 вне BMP) — целиком",
    "⑧": "текст 221 знак — первые 220",
    "⑨": "--status: исключена снятая роль, призыв из архива, «ВСЕ» и «ждём», автор себя не ждёт",
    "⑩": "--status без призывов — ровно строка «Нет CTA»",
    "⑪": "--status без таблицы roles — строка-справка, круг из read_cursors как есть",
    "⑫": "показ и --status на базе без broadcast_acks — таблица заведена текстом прежнего скрипта",
    "⑬": "подтверждение на базе без broadcast_acks — таблица заведена, строка записана",
    "⑭": "подтверждение объявления и призыва без ALL; повтор — тот же вывод, строк не прибавилось",
    "⑮": "подтверждение объявления из архива — записано",
    "⑯": "не объявление и номер, которого нет, — строки пропуска, ничего не записано",
    "⑰": "номер вне 64 бит — код 70, напечатанное осталось, записанное откачено",
    "⑱": "неразобранный ответ подтверждения — исход неизвестен, код 6 и две строки; запрос клиента службе",
    "⑲": "службы нет — код 69 и одна строка во всех трёх режимах, таблица не заведена",
    "⑳": "базы нет — код 1 и «БД не найдена» во всех трёх режимах, служба не звалась",
    "㉑": "--help — код 0; нечисловой номер — код 2; служба не звалась",
    "㉒": "без роли и с пустой ролью: показ и подтверждение — код 1 и строка прежнего скрипта",
    "㉓": "час на этой машине — как у scripts/local_time.py",
    "㉔": "час в поясе UTC — как у scripts/local_time.py",
    "㉕": "час в поясе +01:00 — как у scripts/local_time.py",
    "㉖": "код 70 без строки отказа службы — исход неизвестен, код 6; со строкой отказа — код 70 как есть",
}

HOURS_MARK = re.compile(r" UTC \([^()\n]*местное\)")
PROMPT_PATH = re.compile(r"(?m)^(⚠️ Есть CTA — подтверди: python ).*?( --role )")


class Refused(Exception):
    """Приёмка не может мерить: нет файла схемы, образца поломки, пояс не задаётся, база не строится."""


@dataclass
class Ran:
    code: int
    out: str
    err: str


@dataclass
class Note:
    """Записка случая: номер, автор, метка часа, текст, теги (текст, None или целое — как лягут в столбец), место."""
    mid: int
    writer: str
    ts: str
    body: str
    tags: object
    place: str = "live"


def plain(text: str) -> str:
    """Подробность для печати: значки исхода из чужого вывода заменены словами (их считает общий прогон приёмок)."""
    return str(text).replace("✅", "[да]").replace("🔴", "[нет]")


def run_py(script: Path, args, *, env: dict, cwd: Path, stdin_text: str | None = None, timeout: int = 120) -> Ran:
    cmd = [sys.executable, str(script), *map(str, args)]
    r = subprocess.run(cmd, env=env, cwd=str(cwd),  # env: caller — среду собирает приёмка (case_env): контур — каталог случая
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       input=stdin_text, stdin=None if stdin_text is not None else subprocess.DEVNULL, timeout=timeout)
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
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PYTHON_COLORS="0",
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


def ack_rows(db: Path) -> list:
    return read_rows(db, "SELECT message_id, role FROM broadcast_acks ORDER BY message_id, role")


def acks_table_sql(db: Path) -> str | None:
    rows = read_rows(db, "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'broadcast_acks'")
    return rows[0][0] if rows else None


def reference_acks_sql() -> str:
    """Текст таблицы в sqlite_master, каким его оставляет прежний скрипт: та же библиотека, тот же запрос."""
    con = sqlite3.connect(":memory:")
    try:
        con.execute(ACKS_TABLE_SQL)
        return con.execute("SELECT sql FROM sqlite_master WHERE name = 'broadcast_acks'").fetchone()[0]
    finally:
        con.close()


def seed(db: Path, notes=(), acks=(), sql=()) -> None:
    """Записки случая, строки подтверждений и правки базы — прямо в копию базы, одной транзакцией."""
    con = sqlite3.connect(str(db))
    try:
        with con:
            for n in notes:
                if n.place == "archive":
                    con.execute("INSERT INTO messages_archive (id, writer_role, timestamp, body_md, tags, priority, "
                                "moved_by, rule) VALUES (?, ?, ?, ?, ?, 'normal', 'bite-feed-read-broadcasts', "
                                "'проба приёмки')", (n.mid, n.writer, n.ts, n.body, n.tags))
                else:
                    table = "messages_history" if n.place == "history" else "messages"
                    con.execute(f"INSERT INTO {table} (id, writer_role, timestamp, body_md, tags, priority) "
                                "VALUES (?, ?, ?, ?, ?, 'normal')", (n.mid, n.writer, n.ts, n.body, n.tags))
            con.executemany("INSERT INTO broadcast_acks (message_id, role) VALUES (?, ?)", list(acks))
            for statement in sql:
                con.execute(statement)
    finally:
        con.close()


def at(minute: int) -> str:
    return f"2026-06-15 10:{minute:02d}:00"


def masked_stamp(ts: str) -> str:
    """Показ метки в случаях не о часе: часть «(… местное)» заменена знаком «…» (так же маскируется и вывод)."""
    return f"{ts[:16]} UTC (…)"


def mask_hours(text: str) -> str:
    return HOURS_MARK.sub(" UTC (…)", text)


def mask_path(text: str) -> str:
    return PROMPT_PATH.sub(r"\1…\2", text)


def entry(n: Note, mark: str, *, seen: str = "", shown_ts: str | None = None) -> list:
    return [f"  #{n.mid} [{n.writer}] {masked_stamp(n.ts) if shown_ts is None else shown_ts} {mark}{seen}",
            f"    {n.body[:220]}", ""]


def inbox_out(entries: list, cta_ids: list, client: str = "…") -> str:
    lines = [f"📣 [{READER}] Broadcast'ов: {len(entries)}", ""]
    for e in entries:
        lines += e
    if cta_ids:
        lines.append(f"⚠️ Есть CTA — подтверди: python {client} --role {READER} --ack {' '.join(map(str, cta_ids))}")
    return "\n".join(lines) + "\n"


def status_line(n: Note, acked: str, state: str) -> str:
    return f"📣 CTA #{n.mid} [{n.writer}] {masked_stamp(n.ts)} — ACK: {acked} · {state}"


def first_diff(want: str, got: str) -> str:
    """Первая несовпавшая строка вывода — для подробности провала."""
    w, g = want.split("\n"), got.split("\n")
    for i in range(max(len(w), len(g))):
        a = w[i] if i < len(w) else "<нет строки>"
        b = g[i] if i < len(g) else "<нет строки>"
        if a != b:
            return f" · строка {i + 1}: ждали {plain(a)[:160]!r}, вышло {plain(b)[:160]!r}"
    return ""


def verdict(r: Ran, want_out: str, *, got_out: str | None = None, code: int = 0, err: str = "") -> tuple:
    """Код, поток ошибок и вывод — до знака (got_out — вывод после маски)."""
    got = r.out if got_out is None else got_out
    ok = r.code == code and r.err == err and got == want_out
    if ok:
        return True, f"код {r.code}, вывод совпал до знака ({len(want_out.splitlines())} строк), поток ошибок как ждали"
    detail = f"код {r.code} (ждали {code})" + first_diff(want_out, got)
    if r.err != err:
        detail += f" · поток ошибок {plain(r.err)[:200]!r} (ждали {plain(err)[:120]!r})"
    return False, detail


def said(flag: bool) -> str:
    return "да" if flag else "НЕТ"


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
class Stand:
    """Общее для всех прогонов: база, подставное тело, помощник часа и ожидания часа по поясам."""

    def __init__(self, root: Path, real_exe: Path):
        self.root = root
        self.real_exe = real_exe
        self.body = root / "body"
        self.body.write_text(FAKE_BODY, encoding="utf-8")
        self.zone_probe = root / "zone.py"
        self.zone_probe.write_text(ZONE_PROBE, encoding="utf-8")
        self.db = root / "base" / "full.db"
        self.hours: dict = {}     # случай часа → (записки, показ каждой метки)
        self.acks_sql = reference_acks_sql()

    def build_base(self) -> None:
        """База «файл схемы + все шаги STEPS» и роли группы; RUDDER снята."""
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
        for table in ("messages", "messages_history", "messages_archive", "broadcast_acks", "read_cursors", "roles"):
            if not read_rows(self.db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", table):
                raise Refused(f"в базе из схемы и шагов пакета нет таблицы {table}")
        if not read_rows(self.db, "SELECT 1 FROM sqlite_master WHERE type = 'view' AND name = 'messages_all'"):
            raise Refused("в базе из схемы и шагов пакета нет вида messages_all")
        mezo_stand.seed_roles(self.db, GROUP)
        seed(self.db, sql=[f"UPDATE roles SET lifecycle = 'closed' WHERE role = '{CLOSED_ROLE}'"])
        if read_rows(self.db, "SELECT COUNT(*) FROM broadcast_acks")[0][0]:
            raise Refused("в свежей базе пакета уже есть строки broadcast_acks — ожидания случаев на них не рассчитаны")

    def _probe(self, tz: str | None, mode: str, stdin_text: str | None = None) -> list:
        extra = {"TZ": tz} if tz is not None else {}
        where = self.root / "zone-env"
        r = run_py(self.zone_probe, [SCRIPTS, mode], env=case_env(where, container=None, **extra), cwd=self.root,
                   stdin_text=stdin_text)
        if r.code != 0:
            raise Refused(f"помощник часа ({mode}, TZ={tz or 'как есть'}) ответил кодом {r.code}: "
                          f"{plain((r.err or r.out).strip())[:200]}")
        try:
            return json.loads(r.out)
        except ValueError as e:
            raise Refused(f"помощник часа ({mode}) ответил не JSON: {plain(r.out.strip())[:200]}") from e

    def plan_hours(self) -> None:
        """Записки случаев часа и показ каждой метки по scripts/local_time.py в среде своего пояса."""
        for case, tz in HOUR_ZONES.items():
            before, midnight = self._probe(tz, "midnight")
            stamps = [NOON, "2026-06-15 12:34:56.789", "2026-06-15T08:15:00", before, midnight,
                      "2026-06-15 23:59:00", "2026-06-16 00:00:00", "", "вчера"]
            shown = self._probe(tz, "stamps", json.dumps(stamps, ensure_ascii=False))
            if len(shown) != len(stamps):
                raise Refused(f"помощник часа вернул {len(shown)} показов на {len(stamps)} меток")
            if tz is not None and shown[0] != NOON_SHOWN[tz]:
                raise Refused(f"пояс TZ={tz} на этой машине переменной не задаётся: scripts/local_time.py показал "
                              f"{shown[0]!r}, ждали {NOON_SHOWN[tz]!r}")
            notes = [Note(2301 + i, "OMEGA", ts, f"метка часа {i + 1}", '["ALL", "CTA"]' if i == 0 else '["ALL"]')
                     for i, ts in enumerate(stamps)]
            self.hours[case] = (notes, dict(zip(stamps, shown)))


def load_steps() -> list:
    import importlib.util
    spec = importlib.util.spec_from_file_location("schema_step_order_for_feed_read", SCRIPTS / "schema_step_order.py")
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

    def __init__(self, stand: Stand, label: str, changed: dict, exe: Path, *, exe_is_copy: bool = False,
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
        """real — настоящая служба (или копия с поломками); fake — подставная; none — службы нет."""
        if kind in self._dirs:
            return self._dirs[kind]
        d = copy_scripts(self.root / f"scripts-{kind}", self.changed)
        if kind == "fake":
            mezo_wall.write_origin(d, sys.executable)
        elif kind == "none":
            # wall-origin.txt по форме годен, но называет файл, которого нет: поиск службы отказывает сразу и не
            # ищет дальше — от того, что лежит выше каталога стенда, исход не зависит
            absent = d.resolve() / "no-service" / mezo_wall.EXE_NAME
            (d / mezo_wall.ORIGIN_NAME).write_text(absent.as_posix() + "\n" + d.resolve().as_posix() + "\n",
                                                   encoding="utf-8", newline="\n")
        elif self.exe_is_copy:
            mezo_stand.point_client_to(d, self.exe)
        else:
            mezo_wall.write_origin(d, self.exe)
        self._dirs[kind] = d
        return d

    def client_path(self, kind: str = "real") -> str:
        """Путь клиента так, как его печатает строка с командой подтверждения."""
        return (self.scripts(kind) / CLIENT).resolve().as_posix()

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

    def client(self, where: Path, *args, kind: str = "real", **extra_env) -> Ran:
        return run_py(self.scripts(kind) / CLIENT, list(args), env=self.env(where, **extra_env), cwd=where)


def fake_log(where: Path) -> list:
    log = where / "fake-log.jsonl"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def inbox_case(run: Run, tag: str, notes: list, *args, acks=(), sql=()) -> tuple:
    """Показ входящих HELM на своей копии базы: (вывод программы, база)."""
    where, db = run.base(tag)
    seed(db, notes, acks, sql)
    return run.client(where, "--db", db, "--role", READER, *args), db


# ═══ СЛУЧАИ: каждый → (True / False, подробность) ═══════════════════════════════════════════════════════════
def case_inbox(run: Run) -> tuple:
    notes = [Note(101, "OMEGA", at(1), "объявление для всех", '["ALL"]'),
             Note(102, "KEEL", at(2), "призыв подтвердить", '["ALL", "CTA"]'),
             Note(103, "OMEGA", at(3), "призыв без ALL", '["CTA"]'),
             Note(104, "helm", at(4), "своё объявление", '["ALL", "CTA"]'),
             Note(105, "KEEL", at(5), "уже подтверждённое", '["ALL"]'),
             Note(106, "OMEGA", at(6), "без тегов", "[]"),
             Note(107, "OMEGA", at(7), "строчные теги", '["all"]')]
    where, db = run.base("inbox")
    seed(db, notes, acks=[(105, READER), (101, "OMEGA")])
    r = run.client(where, "--db", db, "--role", " helm ")
    want = inbox_out([entry(notes[0], "FYI"), entry(notes[1], "🔔CTA"), entry(notes[2], "🔔CTA")], [102, 103],
                     run.client_path())
    return verdict(r, want, got_out=mask_hours(r.out))


def case_archive(run: Run) -> tuple:
    notes = [Note(201, "OMEGA", at(1), "из истории", '["ALL"]', "history"),
             Note(202, "KEEL", at(2), "призыв из архива", '["ALL", "CTA"]', "archive"),
             Note(203, "OMEGA", at(3), "живое", '["ALL"]')]
    r, _db = inbox_case(run, "archive", notes)
    want = inbox_out([entry(notes[0], "FYI"), entry(notes[1], "🔔CTA"), entry(notes[2], "FYI")], [202])
    return verdict(r, want, got_out=mask_path(mask_hours(r.out)))


def case_all(run: Run) -> tuple:
    notes = [Note(301, "OMEGA", at(1), "подтверждённое объявление", '["ALL"]'),
             Note(302, "KEEL", at(2), "подтверждённый призыв", '["ALL", "CTA"]'),
             Note(303, "OMEGA", at(3), "новое объявление", '["ALL"]')]
    r, _db = inbox_case(run, "all", notes, "--all", acks=[(301, READER), (302, READER)])
    want = inbox_out([entry(notes[0], "FYI", seen=" (уже ACK)"), entry(notes[1], "🔔CTA", seen=" (уже ACK)"),
                      entry(notes[2], "FYI")], [302])
    return verdict(r, want, got_out=mask_path(mask_hours(r.out)))


def case_empty(run: Run) -> tuple:
    notes = [Note(401, "OMEGA", at(1), "не объявление", '["F-1"]'),
             Note(402, "OMEGA", at(2), "без тегов", "[]")]
    r, _db = inbox_case(run, "empty", notes)
    return verdict(r, EMPTY_LINE)


def case_fyi_only(run: Run) -> tuple:
    notes = [Note(501, "OMEGA", at(1), "объявление", '["ALL"]'),
             Note(502, "KEEL", at(2), "объявление с тегом", '["ALL", "release"]')]
    r, _db = inbox_case(run, "fyi-only", notes)
    want = inbox_out([entry(notes[0], "FYI"), entry(notes[1], "FYI")], [])
    return verdict(r, want, got_out=mask_path(mask_hours(r.out)))


def case_tag_kinds(run: Run) -> tuple:
    notes = [Note(601, "OMEGA", at(1), "словарь с ключом ALL", '{"ALL": 1}'),
             Note(602, "OMEGA", at(2), "строка JSON с ALL внутри", '"xALLx"'),
             Note(603, "OMEGA", at(3), "список с числом", '[1, "ALL"]'),
             Note(604, "OMEGA", at(4), "текст не JSON", "ALL"),
             Note(605, "OMEGA", at(5), "NULL", None),
             Note(606, "OMEGA", at(6), "пустая строка", ""),
             Note(607, "KEEL", at(7), "словарь с ключами CTA и ALL", '{"CTA": true, "ALL": 0}'),
             Note(608, "OMEGA", at(8), "вложенный список", '[["ALL"]]'),
             Note(609, "OMEGA", at(9), "число JSON", "123"),
             Note(610, "OMEGA", at(10), "словарь со строчным ключом", '{"all": 1}')]
    r, _db = inbox_case(run, "tag-kinds", notes)
    want = inbox_out([entry(notes[0], "FYI"), entry(notes[1], "FYI"), entry(notes[2], "FYI"),
                      entry(notes[6], "🔔CTA")], [607])
    return verdict(r, want, got_out=mask_path(mask_hours(r.out)))


def case_width_220(run: Run) -> tuple:
    body = "а" * 100 + "\U0001f600" * 120
    notes = [Note(701, "OMEGA", at(1), body, '["ALL", "CTA"]')]
    r, _db = inbox_case(run, "width-220", notes)
    want = inbox_out([entry(notes[0], "🔔CTA")], [701])
    return verdict(r, want, got_out=mask_path(mask_hours(r.out)))


def case_width_221(run: Run) -> tuple:
    body = "б" * 220 + "Я"
    notes = [Note(801, "OMEGA", at(1), body, '["ALL", "CTA"]')]
    r, _db = inbox_case(run, "width-221", notes)
    want = inbox_out([entry(notes[0], "🔔CTA")], [801])
    return verdict(r, want, got_out=mask_path(mask_hours(r.out)))


def status_case(run: Run, tag: str, notes: list, acks=(), sql=()) -> Ran:
    where, db = run.base(tag)
    seed(db, notes, acks, sql)
    return run.client(where, "--db", db, "--status")


def case_status(run: Run) -> tuple:
    notes = [Note(901, "OMEGA", at(1), "призыв подтверждён всеми", '["ALL", "CTA"]'),
             Note(902, "KEEL", at(2), "призыв из архива", '["CTA"]', "archive"),
             Note(903, READER, at(3), "объявление без призыва", '["ALL"]'),
             Note(904, "OMEGA", at(4), "призыв, подтверждённый строчными и снятой ролью", '["ALL", "CTA"]')]
    r = status_case(run, "status", notes, acks=[(901, READER), (901, "KEEL"), (904, "keel"), (904, CLOSED_ROLE)])
    want = "\n".join([EXCLUDED_LINE,
                      status_line(notes[0], "HELM, KEEL", "✅ ВСЕ"),
                      status_line(notes[1], "—", "⏳ ждём: HELM, OMEGA"),
                      status_line(notes[3], "KEEL, RUDDER", "⏳ ждём: HELM")]) + "\n"
    return verdict(r, want, got_out=mask_hours(r.out))


def case_no_cta(run: Run) -> tuple:
    r = status_case(run, "no-cta", [Note(1001, "OMEGA", at(1), "объявление", '["ALL"]')])
    return verdict(r, NO_CTA_LINE)


def case_no_roles(run: Run) -> tuple:
    notes = [Note(1101, STRANGER, at(1), "призыв", '["ALL", "CTA"]')]
    r = status_case(run, "no-roles", notes, acks=[(1101, "KEEL")],
                    sql=["DROP TABLE roles", "DELETE FROM read_cursors WHERE reader_role = 'OMEGA'"])
    want = NO_ROLES_LINE + "\n" + status_line(notes[0], "KEEL", "⏳ ждём: HELM, RUDDER") + "\n"
    return verdict(r, want, got_out=mask_hours(r.out))


FRESH_SQL = ["DROP TABLE broadcast_acks"]


def case_fresh_read(run: Run) -> tuple:
    notes = [Note(1201, STRANGER, at(1), "призыв на свежей базе", '["ALL", "CTA"]')]
    fresh = FRESH_SQL + [f"DELETE FROM read_cursors WHERE reader_role = '{CLOSED_ROLE}'"]
    r1, db1 = inbox_case(run, "fresh-inbox", notes, sql=fresh)
    ok1, d1 = verdict(r1, inbox_out([entry(notes[0], "🔔CTA")], [1201]), got_out=mask_path(mask_hours(r1.out)))
    where, db2 = run.base("fresh-status")
    seed(db2, notes, sql=fresh)
    r2 = run.client(where, "--db", db2, "--status")
    ok2, d2 = verdict(r2, status_line(notes[0], "—", "⏳ ждём: HELM, KEEL, OMEGA") + "\n", got_out=mask_hours(r2.out))
    t1, t2 = acks_table_sql(db1), acks_table_sql(db2)
    same1, same2 = t1 == run.stand.acks_sql, t2 == run.stand.acks_sql
    ok = ok1 and ok2 and same1 and same2
    return ok, (f"показ: {d1} · состояние: {d2} · таблица заведена текстом прежнего скрипта: показом {said(same1)}, "
                f"состоянием {said(same2)}" + ("" if t1 or t2 else " (таблицы нет)"))


def ack_case(run: Run, tag: str, notes: list, *ids, sql=(), times: int = 1) -> tuple:
    """Подтверждение ролью HELM на своей копии базы, times раз подряд: (выводы программы, база)."""
    where, db = run.base(tag)
    seed(db, notes, sql=sql)
    runs = [run.client(where, "--db", db, "--role", READER, "--ack", *ids) for _ in range(times)]
    return runs, db


def ack_line(mid: int) -> str:
    return f"  ✅ #{mid} ACK от {READER}"


def skip_line(mid: int) -> str:
    return f"  ⚠️ #{mid} не broadcast — пропуск"


def rows_said(rows: list, want: list) -> str:
    return f" · строки broadcast_acks {rows!r}" + ("" if rows == want else f" (ждали {want!r})")


def case_fresh_ack(run: Run) -> tuple:
    (r,), db = ack_case(run, "fresh-ack", [Note(1301, "OMEGA", at(1), "объявление", '["ALL"]')], 1301, sql=FRESH_SQL)
    ok, detail = verdict(r, ack_line(1301) + "\n")
    same = acks_table_sql(db) == run.stand.acks_sql
    rows = ack_rows(db) if acks_table_sql(db) else []
    return (ok and same and rows == [(1301, READER)],
            f"{detail} · таблица заведена текстом прежнего скрипта: {said(same)}{rows_said(rows, [(1301, READER)])}")


def case_ack_twice(run: Run) -> tuple:
    notes = [Note(1401, "OMEGA", at(1), "объявление", '["ALL"]'),
             Note(1402, "KEEL", at(2), "призыв без ALL", '["CTA"]')]
    (r1, r2), db = ack_case(run, "ack-twice", notes, 1401, 1402, times=2)
    want = ack_line(1401) + "\n" + ack_line(1402) + "\n"
    ok1, d1 = verdict(r1, want)
    ok2, d2 = verdict(r2, want)
    rows = ack_rows(db)
    want_rows = [(1401, READER), (1402, READER)]
    return ok1 and ok2 and rows == want_rows, f"первый: {d1} · повтор: {d2}{rows_said(rows, want_rows)}"


def case_ack_archive(run: Run) -> tuple:
    notes = [Note(1501, "OMEGA", at(1), "объявление из архива", '["ALL", "CTA"]', "archive")]
    (r,), db = ack_case(run, "ack-archive", notes, 1501)
    ok, detail = verdict(r, ack_line(1501) + "\n")
    rows = ack_rows(db)
    return ok and rows == [(1501, READER)], detail + rows_said(rows, [(1501, READER)])


def case_ack_skip(run: Run) -> tuple:
    notes = [Note(1601, "OMEGA", at(1), "не объявление", '["F-1"]'),
             Note(1602, "KEEL", at(2), "не объявление в истории", '["release"]', "history")]
    (r,), db = ack_case(run, "ack-skip", notes, 1601, 1602, 999999)
    ok, detail = verdict(r, "\n".join(skip_line(m) for m in (1601, 1602, 999999)) + "\n")
    rows = ack_rows(db)
    return ok and rows == [], detail + rows_said(rows, [])


def case_ack_overflow(run: Run) -> tuple:
    (r,), db = ack_case(run, "ack-overflow", [Note(1701, "OMEGA", at(1), "объявление", '["ALL"]')],
                        1701, 2 ** 63)
    ok, detail = verdict(r, ack_line(1701) + "\n", code=70, err=OVERFLOW_LINE)
    rows = ack_rows(db)
    return ok and rows == [], detail + rows_said(rows, [])


def case_unknown(run: Run) -> tuple:
    where, db = run.base("unknown")
    log = where / "fake-log.jsonl"
    reply = json.dumps({"code": 0, "out": "мусор\n", "err": ""}, ensure_ascii=False)
    r = run.client(where, "--db", db, "--role", READER, "--ack", 1801, kind="fake", FEED_FAKE_LOG=log,
                   FEED_FAKE_REPLY=reply)
    ok_out, detail = verdict(r, "", code=6, err=UNKNOWN_LINES)
    calls = fake_log(where)
    request = calls[0]["request"] if len(calls) == 1 else {}
    argv = calls[0]["argv"] if len(calls) == 1 else []
    want_request = {"db": str(db.resolve()), "role": READER, "cmd": "broadcast-ack", "ids": [1801]}
    asked = argv == [WRITE_BODY] and request == want_request
    return ok_out and asked, (f"{detail} · вызовов службы {len(calls)}, тело {argv}, запрос как ждали: {said(asked)}"
                              + ("" if asked else f" ({plain(json.dumps(request, ensure_ascii=False))[:240]})"))


def case_code_70(run: Run) -> tuple:
    """Код 70 — отказ, только когда первая строка потока ошибок службы — её строка отказа; иначе исход неизвестен."""
    where, db = run.base("code-70")
    acked = ack_line(1801) + "\n"
    unknown = UNKNOWN_HEAD + "   служба: код 70; ответ: "
    replies = (("чужая первая строка", acked, FOREIGN_70, 6, "", unknown + f"{acked.strip()} · {FOREIGN_70.strip()}\n"),
               ("поток ошибок пуст", "", "", 6, "", unknown + "пусто\n"),
               ("строка отказа службы", acked, REFUSAL_70, 70, acked, REFUSAL_70))
    parts, ok = [], True
    for label, out, err, code, want_out, want_err in replies:
        reply = json.dumps({"code": 70, "out": out, "err": err}, ensure_ascii=False)
        r = run.client(where, "--db", db, "--role", READER, "--ack", 1801, kind="fake", FEED_FAKE_REPLY=reply)
        good, detail = verdict(r, want_out, code=code, err=want_err)
        ok = ok and good
        parts.append(f"{label} — {detail}")
    return ok, " · ".join(parts)


MODES = (("показ", ("--role", READER)), ("состояние", ("--status",)), ("подтверждение", ("--role", READER, "--ack", 1901)))


def case_no_service(run: Run) -> tuple:
    where, db = run.base("no-service")
    seed(db, sql=FRESH_SQL)
    parts, ok = [], True
    for label, args in MODES:
        r = run.client(where, "--db", db, *args, kind="none")
        lines = r.err.splitlines()
        good = (r.code == 69 and r.out == "" and len(lines) == 1 and lines[0].startswith(NO_SERVICE_START)
                and r.err.endswith("\n"))
        ok = ok and good
        parts.append(f"{label}: код {r.code}, строк ошибки {len(lines)}" + ("" if good else f" {plain(r.err)[:160]!r}"))
    absent = acks_table_sql(db) is None
    return ok and absent, " · ".join(parts) + f" · таблица broadcast_acks не заведена: {said(absent)}"


def case_missing_db(run: Run) -> tuple:
    where, db = run.base("missing-db")
    absent = db.parent / "absent.db"
    log = where / "fake-log.jsonl"
    parts, ok = [], True
    for label, args in MODES:
        r = run.client(where, "--db", absent, *args, kind="fake", FEED_FAKE_LOG=log)
        good = r.code == 1 and r.err.startswith(MISSING_START) and r.out == ""
        ok = ok and good
        parts.append(f"{label}: код {r.code}" + ("" if good else f" {plain(r.err or r.out)[:160]!r}"))
    calls = fake_log(where)
    ok = ok and not absent.exists() and not calls
    return ok, " · ".join(parts) + f" · файл создан: {said(absent.exists())}, вызовов службы {len(calls)}"


def case_parse(run: Run) -> tuple:
    where, db = run.base("parse")
    log = where / "fake-log.jsonl"
    r1 = run.client(where, "--help", kind="fake", FEED_FAKE_LOG=log)
    missing = [part for part in HELP_PARTS if part not in r1.out]
    ok1 = r1.code == 0 and r1.err == "" and not missing
    r2 = run.client(where, "--db", db, "--role", READER, "--ack", "abc", kind="fake", FEED_FAKE_LOG=log)
    ok2 = r2.code == 2 and r2.out == "" and BAD_ID_PART in r2.err
    calls = fake_log(where)
    return ok1 and ok2 and not calls, (
        f"--help: код {r1.code}, в справке нет {missing or 'ничего'} · нечисловой номер: код {r2.code}, строка "
        f"argparse: {said(BAD_ID_PART in r2.err)} · вызовов службы {len(calls)}"
        + ("" if ok2 else f" · поток ошибок {plain(r2.err)[-200:]!r}"))


def case_no_role(run: Run) -> tuple:
    where, db = run.base("no-role")
    seed(db, [Note(2201, "OMEGA", at(1), "объявление", '["ALL"]')])
    runs = (("показ без --role", (), NO_ROLE_INBOX), ("показ с пустой ролью", ("--role", ""), NO_ROLE_INBOX),
            ("подтверждение без --role", ("--ack", 2201), NO_ROLE_ACK))
    parts, ok = [], True
    for label, args, err in runs:
        r = run.client(where, "--db", db, *args)
        good, detail = verdict(r, "", code=1, err=err)
        ok = ok and good
        parts.append(f"{label}: {detail}")
    rows = ack_rows(db)
    return ok and rows == [], " · ".join(parts) + rows_said(rows, [])


def hour_case(case: str):
    def check(run: Run) -> tuple:
        notes, shown = run.stand.hours[case]
        tz = HOUR_ZONES[case]
        where, db = run.base(f"hour-{case}")
        seed(db, notes)
        extra = {"TZ": tz} if tz is not None else {}
        r = run.client(where, "--db", db, "--role", READER, **extra)
        ordered = sorted(notes, key=lambda n: (n.ts, n.mid))
        want = inbox_out([entry(n, "🔔CTA" if n.mid == 2301 else "FYI", shown_ts=shown[n.ts]) for n in ordered],
                         [2301])
        ok, detail = verdict(r, want, got_out=mask_path(r.out))
        return ok, f"пояс {tz or 'этой машины'}: {detail}"
    return check


@dataclass
class Part:
    case: str
    real: bool
    func: object


PARTS = [Part("①", True, case_inbox), Part("②", True, case_archive), Part("③", True, case_all),
         Part("④", True, case_empty), Part("⑤", True, case_fyi_only), Part("⑥", True, case_tag_kinds),
         Part("⑦", True, case_width_220), Part("⑧", True, case_width_221), Part("⑨", True, case_status),
         Part("⑩", True, case_no_cta), Part("⑪", True, case_no_roles), Part("⑫", True, case_fresh_read),
         Part("⑬", True, case_fresh_ack), Part("⑭", True, case_ack_twice), Part("⑮", True, case_ack_archive),
         Part("⑯", True, case_ack_skip), Part("⑰", True, case_ack_overflow), Part("⑱", False, case_unknown),
         Part("⑲", False, case_no_service), Part("⑳", False, case_missing_db), Part("㉑", False, case_parse),
         Part("㉒", True, case_no_role)] + [Part(c, True, hour_case(c)) for c in HOUR_ZONES]
PARTS.append(Part("㉖", False, case_code_70))   # после случаев часа: номера прежних случаев не сдвинуты


def run_part(part: Part, run: Run) -> tuple:
    """(исход «pass» · «fail», подробность)."""
    try:
        ok, detail = part.func(run)
    except mezo_stand.BrokenServiceRefused as e:
        # копию службы с поломками не удалось подставить клиенту: мерить нечем, это не провал случая
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {plain(str(e))[:300]}. Это не «провал» и не «принята».")
    except Exception as e:  # noqa: BLE001 — сбой самого случая называется его провалом, а не трассой
        return "fail", f"сбой случая: {e.__class__.__name__}: {plain(str(e))[:200]}"
    return ("pass" if ok else "fail"), detail


def print_case(case: str, state: str, detail: str) -> None:
    print(f"{'✅' if state == 'pass' else '🔴'} {case} {CASE_NAMES[case]}")
    print(f"   {plain(detail)}")


def anchored_service() -> list:
    """Правки копии исходников службы — по очереди, как их кладёт build_broken_service. Образец не один — Refused."""
    edits = list(SWITCH_EDITS) + [e for service_edits, _cases in SERVICE_BREAKS.values() for e in service_edits]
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


def anchored_client(name: str) -> str:
    anchor, replacement, _cases = CLIENT_BREAKS[name]
    path = SCRIPTS / CLIENT
    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n") if path.is_file() else ""
    n = text.count(anchor)
    if n != 1:
        raise Refused(f"поломку «{name}» вложить некуда: образец встретился в {CLIENT} {n} раз, а нужно ровно 1 — "
                      f"{anchor.strip().splitlines()[0][:90]!r}")
    return text.replace(anchor, replacement)


def find_real_service() -> tuple:
    try:
        exe = mezo_wall.locate(SCRIPTS / CLIENT)
    except mezo_wall.WallError as e:
        return None, f"настоящей службы нет: {e}"
    return Path(exe), ""


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка переноса read-broadcasts.py в тела feed-read и feed-write службы")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: {CLIENT} (копии из {SCRIPTS}), тела {READ_BODY} и {WRITE_BODY} службы ({SERVICE_DIR})")
    try:
        service_edits = anchored_service()
        client_texts = {name: anchored_client(name) for name in CLIENT_BREAKS}
    except Refused as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
    print(f"   образцы поломок: {len(service_edits)} правок службы и {len(client_texts)} правок клиента — "
          "каждый найден ровно один раз")
    real_exe, real_why = find_real_service()
    if real_exe is None:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {real_why}. Приёмка службу не собирает: сборка — "
                          "python scripts/mezo_wall.py build. Это не «провал» и не «принята».")
    print(f"   служба: настоящая — {real_exe}")

    stand = Stand(mezo_stand.new("bite-feed-read-broadcasts-"), real_exe)
    try:
        stand.build_base()
        stand.plan_hours()
    except Refused as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")

    clean = Run(stand, "clean", {}, real_exe)
    results = {p.case: run_part(p, clean) for p in PARTS}
    if not a.break_name:
        for p in PARTS:
            print_case(p.case, *results[p.case])
    print()

    # Копия службы со всеми поломками — одна сборка; без переключателя она обязана вести себя как чистая
    broken_exe, control_failed = None, []
    if any(n in SERVICE_BREAKS for n in names):
        try:
            broken_exe = mezo_stand.build_broken_service(SCRIPTS / CLIENT, service_edits,
                                                         stand.root / "runs" / "broken-service")
        except mezo_stand.BrokenServiceRefused as e:
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: копия службы с нарочными поломками не построена: "
                              f"{plain(str(e))[:300]}. Это не «поймана» и не «прошла».")
        control = Run(stand, "control", {}, broken_exe, exe_is_copy=True)
        for p in PARTS:
            if p.real:
                state, detail = run_part(p, control)
                if state != "pass":
                    control_failed.append(p.case)
                    print(f"🔴 контроль: копия с поломками без переключателя провалила {p.case} — {plain(detail)}")
        if not control_failed:
            print("   контроль: копия службы с поломками без переключателя прошла все случаи, как чистая служба")

    caught = 0
    caught_lines = []
    for name in names:
        service_break = name in SERVICE_BREAKS
        expected = SERVICE_BREAKS[name][1] if service_break else CLIENT_BREAKS[name][2]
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
    print()
    for line in caught_lines:
        print(line)
    if failed or control_failed or caught != len(names):
        print(f"🔴 НЕ ПРИНЯТА — ИТОГ: случаев пройдено {passed} из {cases_total}"
              + (f", провалено {len(failed)} ({' '.join(failed)})" if failed else "")
              + (f" · контроль копии с поломками провалил {' '.join(control_failed)}" if control_failed else "")
              + f" · нарочных поломок провалили ровно свои случаи {caught} из {len(names)}")
        return mezo_stand.finish(1)
    print(f"✅ ПРИНЯТА — ИТОГ: случаев пройдено {passed} из {cases_total} · нарочных поломок провалили ровно свои "
          f"случаи {caught} из {len(names)}")
    return mezo_stand.finish(0)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
