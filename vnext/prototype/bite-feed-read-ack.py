#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""bite-feed-read-ack.py — приёмка переноса подтверждения прочтения ленты (read-messages.py --ack) в службу.

    python vnext/prototype/bite-feed-read-ack.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-feed-read-ack.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Режим --ack тонкого клиента scripts/read-messages.py и подкоманда read-ack тела feed-write службы
(vnext/service/GordiWall/FeedWriteBody.ReadAck.cs). Остальные режимы здесь не судятся: обычное чтение —
bite-feed-narrow-view.py (она берёт отсюда устройство стенда), чтение без ключа — bite-feed-read-nokey.py.
База — своя, во временном каталоге mezo_stand: самый свежий schema/mezosync_v*.sql и все шаги STEPS из
scripts/schema_step_order.py; роли HELM, OMEGA, KEEL и RUDDER посажены mezo_stand.seed_roles (живые, отметка
прочитанного с нуля). Каждый случай кладёт отметку прочитанного, выдачи (read_batches) и погашенные ключи
(read_batch_voids) прямо в свою копию базы. Испытуемое зовётся программой из КОПИИ каталога scripts пакета. Живой базы
приёмка не касается.
Две раскладки базы: «в другом месте» — копия в каталоге случая, клиент зовётся с --db; «по умолчанию» — база лежит
каталогом выше копии scripts, клиент зовётся без --db. Печатаемые команды сравниваются строкой целиком на обеих.

СЛУЖБА. Настоящая — сборка пакета для текущих исходников (mezo_wall.locate от scripts/read-messages.py пакета);
приёмка её НЕ собирает. Сборки нет — отказ мерить: строка «⛔ НЕ ЗАПУСТИЛАСЬ …» в поток ошибок и код 2
(mezo_stand.refuse) до заведения стенда; ни один случай без настоящей службы не гоняется. Подставная служба —
wall-origin.txt рядом с копией scripts называет интерпретатор Python, а в каталоге случая лежит файл «body»: он
дописывает полученный запрос в журнал случая; телу improve (запись события) отвечает кодом 0 и больше ничего не делает;
телу feed-write отвечает тем, что задано переменной FEED_FAKE_REPLY, а поле sql ответа сначала исполняет в базе
запроса (служба «записала и ответила мусором»). На подставной судится то, что клиент делает сам: событие об отказе,
разбор ответа, исход неизвестен, отказ до службы и запрос службе.

Случаи (строка итога на каждый, всего 23). Читатель — HELM, база в другом месте, если не сказано иное:
  ①  показано меньше края выдачи (отметка 10, край 30, показано 20) — «[ack] HELM: 10 → 20», отрезок [11..20],
     выдача отмечена
  ②  показанное не записано (край 25) — отметка по краю: «10 → 25», отрезок [11..25]
  ③  старая выдача после новой (отметка 40, выдача на 30) — «уже была на 40 — без изменений», код 0, отметка 40,
     выдача отмечена, отрезка нет
  ④  граница «новая = прежняя» (отметка 20, выдача на 20) — «уже была на 20 — без изменений», отрезка нет
  ⑤  граница «новая = прежняя + 1» (отметка 20, выдача на 21) — «20 → 21», отрезок [21..21]
  ⑥  погашенный ключ: у выдачи час подтверждения стоит (номер чата — текст) и не стоит (номера нет) — код 1, три
     строки целиком, команда чтения ленты с --db; отметка не сдвинута, выдача не отмечена, отрезка нет; событие
  ⑦  таблицы cursor_segments нет — код 0, строка [ack], две строки предупреждения «no such table: cursor_segments»;
     отметка сдвинута, выдача отмечена
  ⑧  ключ уже подтверждён — код 1, строка отказа с часом; отметка не сдвинута; событие теми же словами
  ⑨  подставная служба: код 1 и каждый из трёх отказов — событие теми словами, что прежде; код 1 и иной текст
     («БД не найдена») — события нет; ответ службы — как есть
  ⑩  подставная служба: коды 64, 69 и 70 с текстом отказа, код 0 и мусор — события нет; 64 и 69 как есть,
     остальные — исход неизвестен, код 6; рядом — код 1 с тем же текстом: событие есть
  ⑪  подставная служба: код 70 без строки отказа службы (чужая первая строка, поток пуст) — код 6 и две строки
     с советом перечитать ленту; со строкой «тело feed-write: …» — код 70 как есть; событий нет, рядом — есть
  ⑫  подставная служба записала (поле sql) и ответила мусором — код 6, отметка сдвинута, события нет, рядом — есть;
     запрос клиента — тело feed-write, подкоманда read-ack, база, роль, ключ, команда чтения ленты с --db, путь
     клиента, номера показанного заголовком (здесь пусто)
  ⑬  ключ не найден, база по умолчанию — две строки целиком, путь клиента без --db
  ⑭  ключ не найден (ключ чужой роли), база в другом месте — две строки целиком, путь клиента без --db; событие
  ⑮  погашенный ключ, база по умолчанию — три строки целиком, команда чтения ленты без --db
  ⑯  таблица read_batches без колонок shown_max и acked_at — код 2, четыре прежние строки, база побайтно та же,
     служба не звалась
  ⑰  службы нет — код 69 и одна строка, база побайтно та же
  ⑱  служба прежнего выпуска (подкоманды read-ack нет) — код 64 и её строка как есть; события нет, рядом — есть
  ⑲  роль строчными (--role helm) — подтверждено как HELM
  ⑳  пустой ключ (--ack "") — «не найден» с пустым ключом, код 1
  ㉑  у роли нет строки в read_cursors (KEEL) — «[ack] KEEL: 0 → 5», отрезок [1..5], строка отметки не появилась
  ㉒  подставная служба, база по умолчанию: запрос без --db в команде чтения ленты; ответ «записано» с двумя
     строками предупреждения об отрезке — как есть, код 0
  ㉓  чтение и подтверждение подряд, без посева выдачи: чужие записки показаны заголовками — отрезки 'declared' с
     основанием, свои и адресованные — 'read', края отрезков встык; повторное чтение пусто

Нарочные поломки — каждая обязана провалить ровно названные случаи:
  last-id-only ......... отметка — край выдачи, а не показанное                                    → ①
  no-max ............... новая отметка — показанное, без «только вперёд»                           → ③
  unchanged-line-lost .. «без изменений» не печатается: «40 → 40»                                   → ③ ④
  segment-strict ....... отрезок пишется, только если отметка выросла больше чем на один            → ⑤
  void-skipped ......... проверка погашенного ключа пропущена                                       → ⑥ ⑮
  segment-fatal ........ сбой записи отрезка рушит всю запись                                       → ⑦
  body-own-path ........ тело печатает путь своего каталога, а не присланный клиентом              → ⑥ ⑬ ⑭ ⑮ ⑳
  edge-ignored ......... показанное не записано, а край выдачи не берётся                          → ②
  no-row-from-one ...... у роли нет строки отметки — счёт с единицы, а не с нуля                   → ㉑
  heads-as-read ........ показанное заголовком пишется прочитанным                                 → ㉓
  last-head-lost ....... отрезок, на котором кончается диапазон, не пишется, если он — заголовок   → ㉓
  event-on-70 .......... событие пишется и на код 70 с текстом отказа                               → ⑩
  event-dropped ........ событие об отказе не пишется                                               → ⑥ ⑧ ⑨ ⑩ ⑪ ⑫ ⑭ ⑱
  70-bare-refused ...... код 70 без строки отказа службы принят за отказ                            → ⑩ ⑪
  unknown-as-written ... неразобранный ответ принят за известный исход                              → ⑩ ⑪ ⑫
  gap-skipped-on-ack ... проверка колонок read_batches пропущена на пути --ack                      → ⑯
  no-service-unknown ... ответ «службы нет» на подтверждение прочитан как «исход неизвестен»        → ⑩
  no-service-other-code  без службы — код обычного отказа вместо 69                                 → ⑰
  role-not-uppercased .. клиент не поднимает имя роли в верхний регистр                             → ⑲
  empty-key-reads ...... пустой ключ уводит в чтение ленты                                          → ⑳
  warning-as-unknown ... «записано» с предупреждением об отрезке принято за неразобранный ответ    → ⑦ ㉒
Первые одиннадцать — правки копии исходников службы; остальные — правки копии read-messages.py.

ПОЛОМКИ СЛУЖБЫ — ОДНОЙ СБОРКОЙ. Копию исходников с поломками собирает mezo_stand.build_broken_service, копии клиента её
подставляет mezo_stand.point_client_to. Все поломки службы вложены в одну копию, и каждая включается своим значением
переменной среды BITE_FEED_READ_ACK_BREAK (клиент передаёт среду службе): сборка одна. Помощники BiteBroken и
BiteOwnScript первой правкой (SWITCH_EDITS) вкладываются в копию FeedWriteBody.ReadAck.cs. Без переменной копия обязана
вести себя как чистая служба — это сверяет контрольный прогон случаев настоящей службы на ней («контроль»); не сошлось —
провал приёмки. Образцы всех поломок сверяются до прогона, и без службы тоже, — правки по очереди, как их кладёт
build_broken_service: образец не нашёлся или нашёлся не один раз — «НЕ ЗАПУСТИЛАСЬ», код 2. Копия службы с поломками
не собралась — так же.

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS), без
признаков сессии и без BITE_FEED_READ_ACK_BREAK вызывающего; домашняя и временная папки — внутри каталога случая,
PYTHONIOENCODING=utf-8, PYTHON_COLORS=0, MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER — каталог случая, MEZO_IMPROVE_TEST=1
(событие пишется в копию базы случая, а не никуда).

⚖️ ГРАНИЦЫ: из мест, где прежний скрипт падал трассировкой, а служба отвечает «тело feed-write: причина» и кодом 70,
ни одно не проверяется настоящей службой: база занята дольше пяти секунд, нет таблицы read_cursors или read_batches,
нет колонок запросов, отметка или край выдачи не целое, файл не база, --db на каталог, сбой записи отметки или
фиксации. Разбор такого ответа клиентом судится на подставной службе (⑪). Замок записи (BEGIN IMMEDIATE) против
возврата отметки новым чатом роли эта приёмка не судит. Тело без команды чтения ленты (у клиента не подключился
scripts/read_mark.py) не проверяется.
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
CLIENT = "read-messages.py"
WRITE_BODY = "feed-write"
SWITCH_ENV = "BITE_FEED_READ_ACK_BREAK"   # какая поломка копии службы включена
DROP_ENV = {"CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID",
            "CLAUDE_CODE_EXECPATH", SWITCH_ENV}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)

READER = "HELM"
GROUP = ("HELM", "OMEGA", "KEEL", "RUDDER")
ISSUED = "2026-06-15 09:00:00"
ACKED = "2026-06-15 10:00:00"
VOIDED = "2026-06-15 11:00:00"
CHAT = "c0ffee00-1234-5678-9abc-def012345678"
CHAT_SHOWN = "номер c0ffee00…"
NO_CHAT_SHOWN = "номер неизвестен"
EVENT_CLASS = "tool:read-messages:ack-refused"
NO_SERVICE_START = "служба не найдена или не запустилась: "
REFUSAL_70 = "тело feed-write: database is locked\n"   # строка отказа службы: от вызова в базе ничего нет
FOREIGN_70 = "сбой вне тела: ответ оборван\n"           # код 70 без строки отказа: что легло в базу, неизвестно
# Служба прежнего выпуска: запрос read-ack не узнан ни note, ни broadcast-ack — разбор broadcast требует ключ «body»
# раньше, чем сверяет подкоманду (FeedWriteBody.Parse), поэтому отказ называет ключ, а не подкоманду
OLD_SERVICE_64 = "тело feed-write: в запросе нужен ключ «body» (строка)\n"
BATCHES_STEP = "20261118-read-batches-columns"
# Таблица выдач, какой она была до шага колонок: без shown_max и acked_at
OLD_BATCHES_SQL = ["DROP TABLE read_batches",
                   "CREATE TABLE read_batches (token TEXT PRIMARY KEY, role TEXT NOT NULL, last_id INTEGER NOT NULL, "
                   "issued_at TEXT NOT NULL DEFAULT (datetime('now')))",
                   f"INSERT INTO read_batches (token, role, last_id, issued_at) VALUES ('K16', 'HELM', 20, '{ISSUED}')"]

FAKE_BODY = '''# -*- coding: utf-8 -*-
"""Подставная служба приёмки bite-feed-read-ack.py: `python body <имя тела> --request <файл>`.
Дописывает запрос в журнал FEED_FAKE_LOG одной строкой JSON. Телу improve отвечает кодом 0 и больше ничего не делает.
Остальным — тем, что задано в FEED_FAKE_REPLY (JSON с полями code, out, err и необязательным sql; не задано — ничего и
код 0); sql сначала исполняется в базе запроса."""
import json
import os
import sqlite3
import sys

args = sys.argv[1:]
with open(args[args.index("--request") + 1], encoding="utf-8") as f:
    request = json.load(f)
log = os.environ.get("FEED_FAKE_LOG")
if log:
    with open(log, "a", encoding="utf-8") as out:
        out.write(json.dumps({"argv": args[:1], "request": request}, ensure_ascii=False) + "\\n")
if args[:1] == ["improve"]:
    sys.exit(0)
reply = json.loads(os.environ.get("FEED_FAKE_REPLY") or '{"code": 0, "out": "", "err": ""}')
if reply.get("sql"):
    con = sqlite3.connect(request["db"])
    con.executescript(reply["sql"])
    con.close()
sys.stdout.buffer.write(reply["out"].encode("utf-8"))
sys.stderr.buffer.write(reply["err"].encode("utf-8"))
sys.exit(reply["code"])
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ ══════════════════════════════════════════════════════════════════════════════════════
# Правки копии исходников: (файл в GordiWall, образец, замена). Кладутся по очереди, как у build_broken_service:
# образец каждой правки обязан встретиться ровно один раз в тексте, уже правленом предыдущими.
READACK = "FeedWriteBody.ReadAck.cs"
HELPER_ANCHOR = "internal static partial class FeedWriteBody\n{\n"
HELPER = ('    /// <summary>Нарочная поломка приёмки bite-feed-read-ack.py: включена переменной среды.</summary>\n'
          '    internal static bool BiteBroken(string name) =>\n'
          '        Environment.GetEnvironmentVariable("BITE_FEED_READ_ACK_BREAK") == name;\n'
          '\n'
          '    /// <summary>Путь «своего» скрипта рядом со службой — для поломки body-own-path.</summary>\n'
          '    internal static string BiteOwnScript() =>\n'
          '        Path.Combine(AppContext.BaseDirectory, "read-messages.py").Replace(\'\\\\\', \'/\');\n'
          '\n')
SWITCH_EDITS = [(READACK, HELPER_ANCHOR, HELPER_ANCHOR + HELPER)]
# Поломка службы: имя → (правки, случаи). Все вкладываются в ОДНУ копию исходников; каждая действует, только когда
# переменная BITE_FEED_READ_ACK_BREAK равна её имени
SERVICE_BREAKS = {
    "last-id-only": ([
        (READACK, "        var top = row[1] ?? row[0];\n",
         "        var top = BiteBroken(\"last-id-only\") ? row[0] : (row[1] ?? row[0]);\n"),
    ], {"①"}),
    "no-max": ([
        (READACK, "        var next = Math.Max(before, shown);\n",
         "        var next = BiteBroken(\"no-max\") ? shown : Math.Max(before, shown);\n"),
    ], {"③"}),
    "unchanged-line-lost": ([
        (READACK, "        io.Print(next == before\n",
         "        io.Print(next == before && !BiteBroken(\"unchanged-line-lost\")\n"),
    ], {"③", "④"}),
    "segment-strict": ([
        (READACK, "        if (next > before)\n",
         "        if (BiteBroken(\"segment-strict\") ? next > before + 1 : next > before)\n"),
    ], {"⑤"}),
    "void-skipped": ([
        (READACK, "        var refusal = a.Reader is null ? null : VoidRefusal(conn, a);\n",
         "        var refusal = a.Reader is null || BiteBroken(\"void-skipped\") ? null : VoidRefusal(conn, a);\n"),
    ], {"⑥", "⑮"}),
    "segment-fatal": ([
        (READACK, "                io.PrintErr(\"   Отметка сдвинута, но след прохождения не сохранён — скажи @PROTO.\");\n",
         "                io.PrintErr(\"   Отметка сдвинута, но след прохождения не сохранён — скажи @PROTO.\");\n"
         "                if (BiteBroken(\"segment-fatal\")) throw;\n"),
    ], {"⑦"}),
    "body-own-path": ([
        (READACK, "            var client = a.Client;\n",
         "            var client = BiteBroken(\"body-own-path\") ? BiteOwnScript() : a.Client;\n"),
        (READACK, "        var reader = a.Reader;\n",
         "        var reader = BiteBroken(\"body-own-path\") ? $\"python {BiteOwnScript()} --role {a.Role}\" : a.Reader;\n"),
    ], {"⑥", "⑬", "⑭", "⑮", "⑳"}),
    "edge-ignored": ([
        (READACK, "        if (top is not long shown || prev is not long before)\n",
         "        if (BiteBroken(\"edge-ignored\") && row[1] is null) top = null;\n"
         "        if (top is not long shown || prev is not long before)\n"),
    ], {"②"}),
    "no-row-from-one": ([
        (READACK, "        var prev = cursor is null ? 0L : cursor[0];\n",
         "        var prev = cursor is null ? (BiteBroken(\"no-row-from-one\") ? 1L : 0L) : cursor[0];\n"),
    ], {"㉑"}),
    "heads-as-read": ([
        (READACK, "                    if (byHead) conn.Execute(",
         "                    if (byHead && !BiteBroken(\"heads-as-read\")) conn.Execute("),
    ], {"㉓"}),
    "last-head-lost": ([
        (READACK, "            yield return (start, id, passed.Contains(id));\n",
         "            if (id < high || !passed.Contains(id) || !BiteBroken(\"last-head-lost\"))\n"
         "                yield return (start, id, passed.Contains(id));\n"),
    ], {"㉓"}),
}
# Поломка клиента: правится копия read-messages.py, служба — настоящая (или подставная в своих случаях)
CLIENT_BREAKS = {
    "event-on-70": (
        "    if code != 1:\n        return None\n",
        "    if code not in (1, 70):  # нарочная поломка: событие и на код 70\n        return None\n", {"⑩"}),
    "event-dropped": (
        "        note_ack_refused(db, words)\n",
        "        pass  # нарочная поломка: событие об отказе не пишется\n",
        {"⑥", "⑧", "⑨", "⑩", "⑪", "⑫", "⑭", "⑱"}),
    "70-bare-refused": (
        "               or (code == 70 and err_lines and err_lines[0].startswith(\"тело feed-write:\")))\n",
        "               or code == 70)  # нарочная поломка: любой код 70 принят за отказ службы\n", {"⑩", "⑪"}),
    "unknown-as-written": (
        "    known = recorded or refused\n",
        "    known = True  # нарочная поломка: неразобранный ответ принят за известный исход\n", {"⑩", "⑪", "⑫"}),
    "gap-skipped-on-ack": (
        "    gap = batches_table_gap(conn)\n",
        "    gap = batches_table_gap(conn) if args.ack is None else None  # нарочная поломка\n", {"⑯"}),
    "no-service-unknown": (
        "    refused = (code in (1, 64, NO_SERVICE_CODE)\n",
        "    refused = (code in (1, 64)\n", {"⑩"}),
    "no-service-other-code": (
        "    conn = mezo_read.connect(db_path, __file__, timeout=5)\n",
        "    try:\n        conn = mezo_read.connect(db_path, __file__, timeout=5)\n"
        "    except SystemExit:  # нарочная поломка: причина напечатана, а код — как у обычного отказа\n        sys.exit(1)\n",
        {"⑰"}),
    "role-not-uppercased": (
        "    role = args.role.upper()\n",
        "    role = args.role  # нарочная поломка: регистр роли не поднят\n", {"⑲"}),
    "empty-key-reads": (
        "    if args.ack is not None:\n",
        "    if args.ack:  # нарочная поломка: пустой ключ уводит в чтение ленты\n", {"⑳"}),
    "warning-as-unknown": (
        "    return bool(moved) and (err == \"\" or bool(SEGMENT_WARNING.fullmatch(err)))\n",
        "    return bool(moved) and err == \"\"  # нарочная поломка: предупреждение об отрезке — неразобранный ответ\n",
        {"⑦", "㉒"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

CASE_NAMES = {
    "①": "показано меньше края выдачи — отметка по показанному, отрезок, выдача отмечена",
    "②": "показанное не записано — отметка по краю выдачи",
    "③": "старая выдача после новой — «уже была на N — без изменений», код 0",
    "④": "граница «новая = прежняя» — без изменений, отрезка нет",
    "⑤": "граница «новая = прежняя + 1» — сдвиг и отрезок из одной записки",
    "⑥": "погашенный ключ, база в другом месте — три строки с --db, ничего не сдвинуто, событие",
    "⑦": "таблицы cursor_segments нет — отметка сдвинута, две строки предупреждения, код 0",
    "⑧": "ключ уже подтверждён — строка с часом, код 1, событие",
    "⑨": "три отказа кодом 1 — событие теми же словами; иной текст кодом 1 — события нет",
    "⑩": "коды 64, 69, 70 и 0 с мусором — события нет; рядом код 1 — событие есть",
    "⑪": "код 70 без строки отказа службы — исход неизвестен, код 6; со строкой — код 70",
    "⑫": "служба записала и ответила мусором — код 6, отметка сдвинута, события нет; запрос клиента",
    "⑬": "ключ не найден, база по умолчанию — две строки, путь клиента",
    "⑭": "ключ не найден, база в другом месте — две строки, путь клиента без --db, событие",
    "⑮": "погашенный ключ, база по умолчанию — команда чтения ленты без --db",
    "⑯": "read_batches без колонок — код 2, четыре строки, база не тронута",
    "⑰": "службы нет — код 69, одна строка, база не тронута",
    "⑱": "служба прежнего выпуска — код 64 как есть, события нет",
    "⑲": "роль строчными — подтверждено как HELM",
    "⑳": "пустой ключ — «не найден», код 1",
    "㉑": "у роли нет строки отметки — «0 → 5», строка не появилась",
    "㉒": "база по умолчанию на подставной службе — запрос без --db; «записано» с предупреждением как есть",
    "㉓": "показанное заголовком — отрезки 'declared', остальное — 'read'; повторное чтение пусто",
}


class Refused(Exception):
    """Приёмка не может мерить: нет файла схемы, образца поломки, база не строится."""


@dataclass
class Ran:
    code: int
    out: str
    err: str


@dataclass
class State:
    """Что в базе после вызова: отметки ролей, час подтверждения выдач, отрезки (None — таблицы нет), события."""
    cursors: dict
    batches: dict
    segments: list | None
    events: list


def plain(text: str) -> str:
    """Подробность для печати: значки исхода из чужого вывода заменены словами (их считает общий прогон приёмок)."""
    return str(text).replace("✅", "[да]").replace("🔴", "[нет]")


def run_py(script: Path, args, *, env: dict, cwd: Path, timeout: int = 120) -> Ran:
    cmd = [sys.executable, str(script), *map(str, args)]
    r = subprocess.run(cmd, env=env, cwd=str(cwd),  # env: caller — среду собирает приёмка (case_env): контур — каталог случая
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, timeout=timeout)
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


def has_table(db: Path, name: str) -> bool:
    return bool(read_rows(db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", name))


def state(db: Path) -> State:
    segments = (read_rows(db, "SELECT role, from_id, to_id, kind FROM cursor_segments ORDER BY id")
                if has_table(db, "cursor_segments") else None)
    return State(dict(read_rows(db, "SELECT reader_role, last_read_id FROM read_cursors")),
                 dict(read_rows(db, "SELECT token, acked_at FROM read_batches")), segments,
                 read_rows(db, "SELECT class_key, body_md, tool, exit_code FROM improve_events ORDER BY id"))


def seed(db: Path, *, cursors=(), batches=(), voids=(), sql=()) -> None:
    """Отметки, выдачи (ключ, роль, край, показано, час подтверждения), погашенные ключи (ключ, роль, час, номер чата,
    отметка до, отметка после, край выдачи) и правки базы — прямо в копию базы, одной транзакцией."""
    con = sqlite3.connect(str(db))
    try:
        with con:
            for statement in sql:
                con.execute(statement)
            for role, mark in cursors:
                con.execute("UPDATE read_cursors SET last_read_id = ? WHERE reader_role = ?", (mark, role))
            for token, role, last, shown, acked in batches:
                con.execute("INSERT INTO read_batches (token, role, last_id, issued_at, shown_max, acked_at) "
                            "VALUES (?, ?, ?, ?, ?, ?)", (token, role, last, ISSUED, shown, acked))
            for v in voids:
                con.execute("INSERT INTO read_batch_voids (token, role, voided_at, chat_id, cursor_before, "
                            "cursor_after, batch_last_id) VALUES (?, ?, ?, ?, ?, ?, ?)", v)
    finally:
        con.close()


def drop_segments_sql(db: Path) -> list:
    """Таблицы cursor_segments нет: сперва виды, которые читают её, затем она сама."""
    views = [r[0] for r in read_rows(db, "SELECT name FROM sqlite_master WHERE type = 'view' "
                                         "AND sql LIKE '%cursor_segments%'")]
    return [f'DROP VIEW "{v}"' for v in views] + ["DROP TABLE cursor_segments"]


# ═══ ПЕЧАТАЕМОЕ — ПРЕЖНИЕ СТРОКИ ДО ЗНАКА ═══════════════════════════════════════════════════════════════════
def moved_line(role: str, before: int, after: int) -> str:
    return f"[ack] {role}: {before} → {after}\n"


def same_line(role: str, at: int) -> str:
    return f"[ack] {role}: токен погашен, отметка прочитанного уже была на {at} — без изменений\n"


def missing_lines(token: str, role: str, client: str) -> str:
    return (f"⛔ ACK ОТКЛОНЁН: токен «{token}» для роли {role} не найден (уже потрачен, чужой или опечатка). "
            f"Отметка прочитанного НЕ сдвинута.\n   Перечитай батч: python {client} --role {role}\n")


def done_line(token: str, at: str) -> str:
    return f"⛔ ACK ОТКЛОНЁН: токен «{token}» уже подтверждён {at} UTC. Отметка прочитанного НЕ сдвинута.\n"


def void_lines(token: str, role: str, before: int, after: int, who: str, reader: str) -> str:
    return (f"⛔ ACK ОТКЛОНЁН: ключ «{token}» погашен {VOIDED} UTC — отметку прочитанного вернул новый чат роли {role} "
            f"(#{before} → #{after}, {who}). Отметка НЕ сдвинута:\n"
            "   этот ключ перешагнул бы записки, которых новый чат ещё не видел.\n"
            f"   👉 перечитай ленту — выдача придёт с новым ключом: {reader}\n")


def segment_warning(low: int, high: int) -> str:
    return (f"⚠️  отрезок [{low}..{high}] НЕ записан в cursor_segments: no such table: cursor_segments\n"
            "   Отметка сдвинута, но след прохождения не сохранён — скажи @PROTO.\n")


def unknown_lines(reread: str, code: int, said_text: str) -> str:
    return ("⛔ исход неизвестен — отметка прочитанного могла сдвинуться. Этот --ack не повторяй: перечитай "
            f"ленту и подтверждай ключом из её вывода: {reread}\n   служба: код {code}; ответ: {said_text}\n")


def gap_lines(scripts: Path, db: Path) -> str:
    step = (scripts.resolve() / "migrations" / f"{BATCHES_STEP}.py").as_posix()
    return ("⛔ НЕ ЗАПУСТИЛОСЬ: в таблице read_batches нет колонок: shown_max, acked_at.\n"
            "   Чтение ленты схему базы не правит — это делает шаг схемы, он же записывает себя в журнал:\n"
            f"   python {step} --db {db.resolve().as_posix()}\n"
            "   После шага повтори вызов. Лента не читалась, отметка прочитанного не тронута.\n")


def event(words: str) -> tuple:
    return (EVENT_CLASS, words, CLIENT, 1)


def void_words(role: str) -> str:
    return f"подтверждение прочтения отклонено: ключ погашен — отметку прочитанного вернул новый чат роли {role}"


def missing_words(role: str) -> str:
    return f"подтверждение прочтения отклонено: ключ для роли {role} не найден (уже потрачен, чужой или опечатка)"


def done_words(role: str, at: str) -> str:
    return f"подтверждение прочтения отклонено: ключ роли {role} уже подтверждён {at} UTC"


def first_diff(want: str, got: str) -> str:
    """Первая несовпавшая строка вывода — для подробности провала."""
    w, g = want.split("\n"), got.split("\n")
    for i in range(max(len(w), len(g))):
        a = w[i] if i < len(w) else "<нет строки>"
        b = g[i] if i < len(g) else "<нет строки>"
        if a != b:
            return f" · строка {i + 1}: ждали {plain(a)[:160]!r}, вышло {plain(b)[:160]!r}"
    return ""


def verdict(r: Ran, want_out: str, *, code: int = 0, err: str = "") -> tuple:
    """Код, вывод и поток ошибок — до знака."""
    ok = r.code == code and r.err == err and r.out == want_out
    if ok:
        return True, f"код {r.code}, вывод и поток ошибок совпали до знака"
    detail = f"код {r.code} (ждали {code})" + first_diff(want_out, r.out)
    if r.err != err:
        detail += f" · поток ошибок: {first_diff(err, r.err).lstrip(' ·') or repr(plain(r.err)[:200])}"
    return False, detail


def said(flag: bool) -> str:
    return "да" if flag else "НЕТ"


# Чтение базы у подставной службы: вопросы и ответы идут службе прогона и обратно без изменений. У прогона с поломкой службы это
# копия с поломкой: иначе поломка именованного запроса не дошла бы до случаев с подставной службой и осталась бы непойманной
FAKE_READ = "import subprocess, sys\nsys.exit(subprocess.run([{exe!r}, 'read']).returncode)\n"


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
class Stand:
    """Общее для всех прогонов: база и подставная служба."""

    def __init__(self, root: Path, real_exe: Path | None):
        self.root = root
        self.real_exe = real_exe
        self.body = root / "body"
        self.body.write_text(FAKE_BODY, encoding="utf-8")
        self.db = root / "base" / "full.db"

    def build_base(self) -> None:
        """База «файл схемы + все шаги STEPS» и роли группы."""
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
        for table in ("read_cursors", "read_batches", "read_batch_voids", "cursor_segments", "improve_events", "roles"):
            if not has_table(self.db, table):
                raise Refused(f"в базе из схемы и шагов пакета нет таблицы {table}")
        columns = {r[1] for r in read_rows(self.db, "PRAGMA table_info(read_batches)")}
        if not {"shown_max", "acked_at"} <= columns:
            raise Refused("в базе из схемы и шагов пакета у read_batches нет колонок shown_max и acked_at")
        mezo_stand.seed_roles(self.db, GROUP)
        for table in ("read_batches", "read_batch_voids", "improve_events"):
            if read_rows(self.db, f"SELECT COUNT(*) FROM {table}")[0][0]:
                raise Refused(f"в свежей базе пакета уже есть строки {table} — ожидания случаев на них не рассчитаны")
        marks = dict(read_rows(self.db, "SELECT reader_role, last_read_id FROM read_cursors"))
        if any(marks.get(role) != 0 for role in GROUP):
            raise Refused(f"отметки прочитанного посаженных ролей не нулевые: {marks}")


def load_steps() -> list:
    import importlib.util
    spec = importlib.util.spec_from_file_location("schema_step_order_for_feed_read_ack",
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

    def _point(self, d: Path, kind: str) -> None:
        """real — настоящая служба (или копия с поломками); fake — подставная; none — службы нет."""
        if kind == "fake":
            mezo_wall.write_origin(d, sys.executable)
        elif kind == "none":
            # wall-origin.txt по форме годен, но называет файл, которого нет: поиск службы отказывает сразу и не
            # ищет дальше — от того, что лежит выше каталога стенда, исход не зависит
            absent = d.resolve() / "no-service" / mezo_wall.EXE_NAME
            (d / mezo_wall.ORIGIN_NAME).write_text(absent.as_posix() + "\n" + d.resolve().as_posix() + "\n",
                                                   encoding="utf-8", newline="\n")
        elif self.exe is None:
            raise Refused("случаю нужна настоящая служба, а её нет")
        elif self.exe_is_copy:
            mezo_stand.point_client_to(d, self.exe)
        else:
            mezo_wall.write_origin(d, self.exe)

    def scripts(self, kind: str) -> Path:
        """Копия scripts для базы в другом месте: рядом с ней (каталогом выше) базы нет."""
        if kind not in self._dirs:
            d = copy_scripts(self.root / f"scripts-{kind}", self.changed)
            self._point(d, kind)
            self._dirs[kind] = d
        return self._dirs[kind]

    def home(self, kind: str) -> tuple[Path, Path]:
        """Копия scripts, у которой база по умолчанию — каталогом выше; база — свежая копия базы стенда."""
        top = self.root / f"home-{kind}"
        d = top / "scripts"
        if not d.is_dir():
            copy_scripts(d, self.changed)
            self._point(d, kind)
        db = top / "mezosync.db"
        shutil.copyfile(self.stand.db, db)
        return d, db

    def client_path(self, scripts: Path) -> str:
        """Путь клиента так, как его печатают строки «не найден» и команда чтения ленты."""
        return (scripts / CLIENT).resolve().as_posix()

    def reader(self, scripts: Path, db: Path | None = None) -> str:
        """Команда чтения ленты: --db — только у базы в другом месте."""
        return (f"python {self.client_path(scripts)} --role {READER}"
                + ("" if db is None else f" --db {db.resolve().as_posix()}"))

    def place(self, tag: str) -> Path:
        """Каталог случая: подставная служба (файлы body и read) и журнал её вызовов лежат в нём."""
        self._n += 1
        where = self.root / f"{self._n:02d}-{tag}"
        (where / "copy").mkdir(parents=True)
        shutil.copyfile(self.stand.body, where / "body")
        (where / "read").write_text(FAKE_READ.format(exe=str(self.exe or self.stand.real_exe)), encoding="utf-8")
        return where

    def base(self, tag: str) -> tuple[Path, Path]:
        """Каталог случая и база программы в нём (копия базы стенда) — база в другом месте."""
        where = self.place(tag)
        db = where / "copy" / "mezosync.db"
        shutil.copyfile(self.stand.db, db)
        return where, db

    def env(self, where: Path, **extra) -> dict:
        switch = {SWITCH_ENV: self.switch} if self.switch else {}
        return case_env(where, container=where, MEZO_IMPROVE_TEST="1", FEED_FAKE_LOG=where / "fake-log.jsonl",
                        **switch, **extra)

    def client(self, where: Path, *args, kind: str = "real", scripts: Path | None = None, **extra_env) -> Ran:
        tool = (scripts if scripts is not None else self.scripts(kind)) / CLIENT
        return run_py(tool, list(args), env=self.env(where, **extra_env), cwd=where)


def fake_log(where: Path) -> list:
    log = where / "fake-log.jsonl"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def fake_events(where: Path) -> list:
    """События, которые клиент отдал подставной службе (тело improve)."""
    return [(c["request"].get("class_key"), c["request"].get("text"), c["request"].get("tool"),
             c["request"].get("exit_code")) for c in fake_log(where) if c["argv"] == ["improve"]]


def reply(code: int, out: str = "", err: str = "", sql: str | None = None) -> str:
    body = {"code": code, "out": out, "err": err}
    if sql:
        body["sql"] = sql
    return json.dumps(body, ensure_ascii=False)


# ═══ СЛУЧАИ: каждый → (True / False, подробность) ═══════════════════════════════════════════════════════════
def judge(r: Ran, before: State, after: State, *, out: str = "", err: str = "", code: int = 0, role: str = READER,
          cursor, acked: dict, segments: list | None, events: list | None) -> tuple:
    """Вывод до знака; отметка роли; какие выдачи отмечены (True — час подтверждения появился, False — не изменился);
    новые отрезки (None — не сверять); новые события (None — не сверять)."""
    ok, detail = verdict(r, out, code=code, err=err)
    got_cursor = after.cursors.get(role)
    marks_ok = all((before.batches.get(t) is None and after.batches.get(t) is not None) if want
                   else after.batches.get(t) == before.batches.get(t) for t, want in acked.items())
    new_segments = (after.segments[len(before.segments):]
                    if before.segments is not None and after.segments is not None else None)
    segments_ok = segments is None or new_segments == segments
    new_events = after.events[len(before.events):]
    events_ok = events is None or new_events == events
    good = ok and got_cursor == cursor and marks_ok and segments_ok and events_ok
    detail += (f" · отметка {role}: {got_cursor} (ждали {cursor}) · выдачи как ждали: {said(marks_ok)}"
               + ("" if segments is None else f" · новые отрезки {new_segments} (ждали {segments})")
               + ("" if events is None else f" · новых событий {len(new_events)} (ждали {len(events)})"
                  + ("" if events_ok else f": {plain(new_events)[:200]}")))
    return good, detail


def real_ack(run: Run, tag: str, token: str, *, role_arg: str = READER, default: bool = False, **seeded) -> tuple:
    """Подтверждение на настоящей службе: (вызов, до, после, каталог scripts, база)."""
    if default:
        where = run.place(tag)
        scripts, db = run.home("real")
        args = ["--role", role_arg, "--ack", token]
    else:
        where, db = run.base(tag)
        scripts = run.scripts("real")
        args = ["--db", db, "--role", role_arg, "--ack", token]
    seed(db, **seeded)
    before = state(db)
    r = run.client(where, *args, scripts=scripts)
    return r, before, state(db), scripts, db


def case_shown_below_last(run: Run) -> tuple:
    r, before, after, _s, _db = real_ack(run, "shown-below-last", "K1", cursors=[(READER, 10)],
                                         batches=[("K1", READER, 30, 20, None)])
    return judge(r, before, after, out=moved_line(READER, 10, 20), cursor=20, acked={"K1": True},
                 segments=[(READER, 11, 20, "read")], events=[])


def case_shown_null(run: Run) -> tuple:
    r, before, after, _s, _db = real_ack(run, "shown-null", "K2", cursors=[(READER, 10)],
                                         batches=[("K2", READER, 25, None, None)])
    return judge(r, before, after, out=moved_line(READER, 10, 25), cursor=25, acked={"K2": True},
                 segments=[(READER, 11, 25, "read")], events=[])


def case_old_batch(run: Run) -> tuple:
    r, before, after, _s, _db = real_ack(run, "old-batch", "K3old", cursors=[(READER, 40)],
                                         batches=[("K3old", READER, 30, 30, None), ("K3new", READER, 40, 40, ACKED)])
    return judge(r, before, after, out=same_line(READER, 40), cursor=40, acked={"K3old": True, "K3new": False},
                 segments=[], events=[])


def case_equal(run: Run) -> tuple:
    r, before, after, _s, _db = real_ack(run, "equal", "K4", cursors=[(READER, 20)],
                                         batches=[("K4", READER, 20, 20, None)])
    return judge(r, before, after, out=same_line(READER, 20), cursor=20, acked={"K4": True}, segments=[], events=[])


def case_plus_one(run: Run) -> tuple:
    r, before, after, _s, _db = real_ack(run, "plus-one", "K5", cursors=[(READER, 20)],
                                         batches=[("K5", READER, 21, 21, None)])
    return judge(r, before, after, out=moved_line(READER, 20, 21), cursor=21, acked={"K5": True},
                 segments=[(READER, 21, 21, "read")], events=[])


def case_void(run: Run) -> tuple:
    """Два погашенных ключа: у выдачи первого час подтверждения стоит (без проверки погашения вышло бы «уже
    подтверждён»), у второго — нет (без проверки отметка сдвинулась бы)."""
    where, db = run.base("void")
    scripts = run.scripts("real")
    seed(db, cursors=[(READER, 10)], batches=[("K6a", READER, 30, 30, ACKED), ("K6b", READER, 50, 50, None)],
         voids=[("K6a", READER, VOIDED, CHAT, 30, 10, 30), ("K6b", READER, VOIDED, None, 30, 10, 50)])
    parts, ok = [], True
    for token, who in (("K6a", CHAT_SHOWN), ("K6b", NO_CHAT_SHOWN)):
        before = state(db)
        r = run.client(where, "--db", db, "--role", READER, "--ack", token, scripts=scripts)
        good, detail = judge(r, before, state(db), code=1,
                             err=void_lines(token, READER, 30, 10, who, run.reader(scripts, db)), cursor=10,
                             acked={token: False}, segments=[], events=[event(void_words(READER))])
        ok = ok and good
        parts.append(f"{token}: {detail}")
    return ok, " · ".join(parts)


def case_no_segments(run: Run) -> tuple:
    where, db = run.base("no-segments")
    seed(db, sql=drop_segments_sql(db), cursors=[(READER, 10)], batches=[("K7", READER, 20, 20, None)])
    before = state(db)
    r = run.client(where, "--db", db, "--role", READER, "--ack", "K7")
    table_back = has_table(db, "cursor_segments")
    good, detail = judge(r, before, state(db), out=moved_line(READER, 10, 20), err=segment_warning(11, 20),
                         cursor=20, acked={"K7": True}, segments=None, events=[])
    return good and not table_back, detail + f" · таблица cursor_segments появилась: {said(table_back)}"


def case_already(run: Run) -> tuple:
    r, before, after, _s, _db = real_ack(run, "already", "K8", cursors=[(READER, 10)],
                                         batches=[("K8", READER, 30, 30, ACKED)])
    return judge(r, before, after, code=1, err=done_line("K8", ACKED), cursor=10, acked={"K8": False}, segments=[],
                 events=[event(done_words(READER, ACKED))])


def fake_calls(run: Run, where: Path, db: Path, token: str, replies) -> tuple:
    """Вызовы на подставной службе подряд в одном каталоге: (подпись, ответ службы, код, вывод, поток ошибок,
    ждём событие словами или None). Новые события после каждого вызова сверяются отдельно."""
    parts, ok = [], True
    for label, answer, code, want_out, want_err, words in replies:
        seen = len(fake_events(where))
        r = run.client(where, "--db", db, "--role", READER, "--ack", token, kind="fake", FEED_FAKE_REPLY=answer)
        good, detail = verdict(r, want_out, code=code, err=want_err)
        got = fake_events(where)[seen:]
        want = [] if words is None else [event(words)]
        good = good and got == want
        ok = ok and good
        parts.append(f"{label}: {detail} · событий {len(got)} (ждали {len(want)})"
                     + ("" if got == want else f" {plain(got)[:200]}"))
    return ok, " · ".join(parts)


def control_call(where_label: str, client: str, token: str) -> tuple:
    """Положительная проверка на том же стенде: код 1 и «не найден» — событие есть."""
    text = missing_lines(token, READER, client)
    return (f"рядом код 1 ({where_label})", reply(1, err=text), 1, "", text, missing_words(READER))


def case_refusal_events(run: Run) -> tuple:
    where, db = run.base("refusal-events")
    scripts = run.scripts("fake")
    client = run.client_path(scripts)
    missing_db = f"ERR: БД не найдена: {(where / 'absent.db').as_posix()}\n"
    texts = (("ключ погашен", void_lines("K9", READER, 30, 10, CHAT_SHOWN, run.reader(scripts, db)),
              void_words(READER)),
             ("не найден", missing_lines("K9", READER, client), missing_words(READER)),
             ("уже подтверждён", done_line("K9", ACKED), done_words(READER, ACKED)),
             ("базы нет", missing_db, None))
    return fake_calls(run, where, db, "K9", [(label, reply(1, err=text), 1, "", text, words)
                                             for label, text, words in texts])


def case_no_event_codes(run: Run) -> tuple:
    where, db = run.base("no-event-codes")
    scripts = run.scripts("fake")
    client = run.client_path(scripts)
    reread = run.reader(scripts, db)
    text = missing_lines("K10", READER, client)
    joined = " ".join(text.splitlines())[:300]
    replies = [("код 64", reply(64, err=text), 64, "", text, None),
               ("код 69", reply(69, err=text), 69, "", text, None),
               ("код 70", reply(70, err=text), 6, "", unknown_lines(reread, 70, joined), None),
               ("код 0 и мусор", reply(0, out="мусор\n"), 6, "", unknown_lines(reread, 0, "мусор"), None),
               control_call("тот же текст", client, "K10")]
    return fake_calls(run, where, db, "K10", replies)


def case_code_70(run: Run) -> tuple:
    where, db = run.base("code-70")
    scripts = run.scripts("fake")
    reread = run.reader(scripts, db)
    replies = [("чужая первая строка", reply(70, err=FOREIGN_70), 6, "",
                unknown_lines(reread, 70, FOREIGN_70.strip()), None),
               ("поток ошибок пуст", reply(70), 6, "", unknown_lines(reread, 70, "пусто"), None),
               ("строка отказа службы", reply(70, err=REFUSAL_70), 70, "", REFUSAL_70, None),
               control_call("после кода 70", run.client_path(scripts), "K11")]
    return fake_calls(run, where, db, "K11", replies)


def case_written_then_garbage(run: Run) -> tuple:
    where, db = run.base("written-then-garbage")
    scripts = run.scripts("fake")
    client = run.client_path(scripts)
    reread = run.reader(scripts, db)
    seed(db, cursors=[(READER, 10)], batches=[("K12", READER, 30, 20, None)])
    written = (f"UPDATE read_cursors SET last_read_id = 20 WHERE reader_role = '{READER}'; "
               "UPDATE read_batches SET acked_at = datetime('now') WHERE token = 'K12';")
    ok, detail = fake_calls(run, where, db, "K12", [
        ("записано и мусор", reply(0, out="мусор\n", sql=written), 6, "", unknown_lines(reread, 0, "мусор"), None),
        control_call("после мусора", client, "K12")])
    mark = state(db).cursors.get(READER)
    calls = [c for c in fake_log(where) if c["argv"] == [WRITE_BODY]]
    want_request = {"cmd": "read-ack", "db": str(db.resolve()), "role": READER, "token": "K12", "reader": reread,
                    "client": client, "heads": []}
    asked = bool(calls) and calls[0]["request"] == want_request
    return ok and mark == 20 and asked, (
        f"{detail} · отметка после записи службы: {mark} (ждали 20) · запрос как ждали: {said(asked)}"
        + ("" if asked else f" ({plain(json.dumps(calls[0]['request'] if calls else {}, ensure_ascii=False))[:300]})"))


def case_missing_default(run: Run) -> tuple:
    r, before, after, scripts, _db = real_ack(run, "missing-default", "K13", default=True, cursors=[(READER, 10)])
    return judge(r, before, after, code=1, err=missing_lines("K13", READER, run.client_path(scripts)), cursor=10,
                 acked={}, segments=[], events=None)


def case_missing_elsewhere(run: Run) -> tuple:
    r, before, after, scripts, _db = real_ack(run, "missing-elsewhere", "K14", cursors=[(READER, 10)],
                                              batches=[("K14", "OMEGA", 20, 20, None)])
    return judge(r, before, after, code=1, err=missing_lines("K14", READER, run.client_path(scripts)), cursor=10,
                 acked={"K14": False}, segments=[], events=[event(missing_words(READER))])


def case_void_default(run: Run) -> tuple:
    r, before, after, scripts, _db = real_ack(run, "void-default", "K15", default=True, cursors=[(READER, 10)],
                                              batches=[("K15", READER, 30, 30, ACKED)],
                                              voids=[("K15", READER, VOIDED, CHAT, 30, 10, 30)])
    return judge(r, before, after, code=1, err=void_lines("K15", READER, 30, 10, CHAT_SHOWN, run.reader(scripts)),
                 cursor=10, acked={"K15": False}, segments=[], events=None)


def case_no_batch_columns(run: Run) -> tuple:
    where, db = run.base("no-batch-columns")
    seed(db, sql=OLD_BATCHES_SQL)
    scripts = run.scripts("fake")
    bytes_before = db.read_bytes()
    r = run.client(where, "--db", db, "--role", READER, "--ack", "K16", kind="fake")
    ok, detail = verdict(r, gap_lines(scripts, db), code=2)
    same = db.read_bytes() == bytes_before
    calls = fake_log(where)
    return ok and same and not calls, f"{detail} · база побайтно та же: {said(same)} · вызовов службы {len(calls)}"


def case_no_service(run: Run) -> tuple:
    where, db = run.base("no-service")
    seed(db, cursors=[(READER, 10)], batches=[("K17", READER, 20, 20, None)])
    bytes_before = db.read_bytes()
    r = run.client(where, "--db", db, "--role", READER, "--ack", "K17", kind="none")
    lines = r.err.splitlines()
    good = (r.code == 69 and r.out == "" and len(lines) == 1 and lines[0].startswith(NO_SERVICE_START)
            and r.err.endswith("\n"))
    same = db.read_bytes() == bytes_before
    return good and same, (f"код {r.code} (ждали 69), строк ошибки {len(lines)}"
                           + ("" if good else f" {plain(r.err or r.out)[:160]!r}")
                           + f" · база побайтно та же: {said(same)}")


def case_old_service(run: Run) -> tuple:
    where, db = run.base("old-service")
    scripts = run.scripts("fake")
    return fake_calls(run, where, db, "K18", [
        ("код 64 без подкоманды", reply(64, err=OLD_SERVICE_64), 64, "", OLD_SERVICE_64, None),
        control_call("после кода 64", run.client_path(scripts), "K18")])


def case_lower_role(run: Run) -> tuple:
    r, before, after, _s, _db = real_ack(run, "lower-role", "K19", role_arg=READER.lower(), cursors=[(READER, 10)],
                                         batches=[("K19", READER, 20, 20, None)])
    return judge(r, before, after, out=moved_line(READER, 10, 20), cursor=20, acked={"K19": True},
                 segments=[(READER, 11, 20, "read")], events=None)


def case_empty_key(run: Run) -> tuple:
    r, before, after, scripts, _db = real_ack(run, "empty-key", "", cursors=[(READER, 10)],
                                              batches=[("K20", READER, 20, 20, None)])
    return judge(r, before, after, code=1, err=missing_lines("", READER, run.client_path(scripts)), cursor=10,
                 acked={"K20": False}, segments=[], events=None)


def case_no_cursor_row(run: Run) -> tuple:
    r, before, after, _s, _db = real_ack(run, "no-cursor-row", "K21", role_arg="KEEL",
                                         sql=["DELETE FROM read_cursors WHERE reader_role = 'KEEL'"],
                                         batches=[("K21", "KEEL", 5, 5, None)])
    absent = "KEEL" not in after.cursors
    good, detail = judge(r, before, after, out=moved_line("KEEL", 0, 5), role="KEEL", cursor=None,
                         acked={"K21": True}, segments=[("KEEL", 1, 5, "read")], events=None)
    return good and absent, detail + f" · строки отметки KEEL нет: {said(absent)}"


def case_request_default(run: Run) -> tuple:
    where = run.place("request-default")
    scripts, db = run.home("fake")
    client = run.client_path(scripts)
    out = moved_line(READER, 10, 20)
    err = ("⚠️  отрезок [11..20] НЕ записан в cursor_segments: database is locked\n"
           "   Отметка сдвинута, но след прохождения не сохранён — скажи @PROTO.\n")
    r = run.client(where, "--role", READER, "--ack", "K22", scripts=scripts, FEED_FAKE_REPLY=reply(0, out, err))
    ok, detail = verdict(r, out, err=err)
    calls = [c for c in fake_log(where) if c["argv"] == [WRITE_BODY]]
    want_request = {"cmd": "read-ack", "db": str(db.resolve()), "role": READER, "token": "K22",
                    "reader": run.reader(scripts), "client": client, "heads": []}
    asked = len(calls) == 1 and calls[0]["request"] == want_request
    return ok and asked, (f"{detail} · вызовов тела {len(calls)}, запрос как ждали: {said(asked)}"
                          + ("" if asked else
                             f" ({plain(json.dumps(calls[0]['request'] if calls else {}, ensure_ascii=False))[:300]})"))


def case_heads_declared(run: Run) -> tuple:
    """Лента из восьми записок: 1 вам · 2 и 3 чужие · 4 своя · 5 копия · 6 чужая · 7 всем · 8 чужая."""
    where, db = run.base("heads-declared")
    whom = {1: ("OMEGA", [(READER, "to")]), 2: ("OMEGA", [("KEEL", "to")]), 3: ("KEEL", [("OMEGA", "to")]),
            4: (READER, [("KEEL", "to")]), 5: ("KEEL", [("OMEGA", "to"), (READER, "cc")]),
            6: ("RUDDER", [("KEEL", "to")]), 7: ("OMEGA", []), 8: ("OMEGA", [("RUDDER", "to")])}
    con = sqlite3.connect(str(db))
    with con:
        for mid, (writer, names) in whom.items():
            con.execute("INSERT INTO messages (id, writer_role, timestamp, body_md, tags, priority, resolved, broadcast) "
                        "VALUES (?, ?, ?, ?, '[]', 'normal', 0, ?)",
                        (mid, writer, f"2026-06-15 09:0{mid}:00", f"записка {mid}", int(mid == 7)))
            con.executemany("INSERT INTO message_addressee (message_id, role, kind, linked_by) "
                            "VALUES (?, ?, ?, 'field')", [(mid, who, kind) for who, kind in names])
    con.close()
    shown = run.client(where, "--db", db, "--role", READER)
    halves = (re.search(r"ПЕРВАЯ половина ([0-9a-f]{6})", shown.out),
              re.search(r"--ack\s+<первая>-([0-9a-f]{6})", shown.out))
    if not all(halves):
        return False, f"чтение не дало ключа: код {shown.code}, {plain(shown.err or shown.out)[-200:]}"
    r = run.client(where, "--db", db, "--role", READER, "--ack", "-".join(h[1] for h in halves))
    ok, detail = verdict(r, moved_line(READER, 0, 8))
    got = read_rows(db, "SELECT from_id, to_id, kind, basis IS NOT NULL AND authorized IS NOT NULL FROM cursor_segments "
                        "WHERE role = ? ORDER BY from_id", READER)
    want = [(1, 1, "read", 0), (2, 3, "declared", 1), (4, 5, "read", 0), (6, 6, "declared", 1), (7, 7, "read", 0),
            (8, 8, "declared", 1)]
    again = run.client(where, "--db", db, "--role", READER)
    empty = again.code == 0 and "[begin-of-batch]" not in again.out
    return ok and got == want and empty, (f"{detail} · отрезки {got}" + ("" if got == want else f" (ждали {want})")
                                          + f" · повторное чтение пусто: {said(empty)}")


@dataclass
class Part:
    case: str
    real: bool
    func: object


PARTS = [Part("①", True, case_shown_below_last), Part("②", True, case_shown_null), Part("③", True, case_old_batch),
         Part("④", True, case_equal), Part("⑤", True, case_plus_one), Part("⑥", True, case_void),
         Part("⑦", True, case_no_segments), Part("⑧", True, case_already), Part("⑨", False, case_refusal_events),
         Part("⑩", False, case_no_event_codes), Part("⑪", False, case_code_70),
         Part("⑫", False, case_written_then_garbage), Part("⑬", True, case_missing_default),
         Part("⑭", True, case_missing_elsewhere), Part("⑮", True, case_void_default),
         Part("⑯", False, case_no_batch_columns), Part("⑰", False, case_no_service),
         Part("⑱", False, case_old_service), Part("⑲", True, case_lower_role), Part("⑳", True, case_empty_key),
         Part("㉑", True, case_no_cursor_row), Part("㉒", False, case_request_default),
         Part("㉓", True, case_heads_declared)]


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


def print_case(case: str, state_name: str, detail: str) -> None:
    print(f"{'✅' if state_name == 'pass' else '🔴'} {case} {CASE_NAMES[case]}")
    print(f"   {plain(detail)}")


def anchored_service(switch_edits: list, breaks: dict) -> list:
    """Правки копии исходников службы — по очереди, как их кладёт build_broken_service. Образец не один — Refused."""
    edits = list(switch_edits) + [e for service_edits, _cases in breaks.values() for e in service_edits]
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


def anchored_client(name: str, breaks: dict) -> str:
    anchor, replacement, _cases = breaks[name]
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
    ap = argparse.ArgumentParser(description="приёмка переноса read-messages.py --ack в подкоманду read-ack тела "
                                             "feed-write службы")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: {CLIENT} --ack (копии из {SCRIPTS}), подкоманда read-ack тела {WRITE_BODY} службы "
          f"({SERVICE_DIR})")
    try:
        service_edits = anchored_service(SWITCH_EDITS, SERVICE_BREAKS)
        client_texts = {name: anchored_client(name, CLIENT_BREAKS) for name in CLIENT_BREAKS}
    except Refused as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
    print(f"   образцы поломок: {len(service_edits)} правок службы и {len(client_texts)} правок клиента — "
          "каждый найден ровно один раз")
    real_exe, real_why = find_real_service()
    if real_exe is None:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {real_why}. Приёмка службу не собирает: сборка — "
                          "python scripts/mezo_wall.py build. Это не «провал» и не «принята».")
    print(f"   служба: настоящая — {real_exe}")

    stand = Stand(mezo_stand.new("bite-feed-read-ack-"), real_exe)
    try:
        stand.build_base()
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
                state_name, detail = run_part(p, control)
                if state_name != "pass":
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
        red = {c for c, (state_name, _d) in res.items() if state_name == "fail"}
        exact = red == expected
        caught += exact
        print(f"{'✅' if exact else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(red)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}")
        for case in sorted(red | expected):
            state_name, detail = res[case]
            if state_name == "fail" or case in expected:
                print(f"   {case}: {plain(detail)}")
        if exact:
            caught_lines.append(f"   поломка «{name}» поймана случаем {' '.join(sorted(expected))}")

    cases_total = len(PARTS)
    passed = sum(1 for state_name, _d in results.values() if state_name == "pass")
    failed = [c for c, (state_name, _d) in results.items() if state_name == "fail"]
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
