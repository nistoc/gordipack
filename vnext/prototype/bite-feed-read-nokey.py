#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""bite-feed-read-nokey.py — приёмка переноса режимов чтения ленты без ключа (--to-me, --index, --pass-by-index,
--wake) в службу.

    python vnext/prototype/bite-feed-read-nokey.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-feed-read-nokey.py --break <имя>    # случаи и одна нарочная поломка

В каждом прогоне (чистом, контрольном и под каждой поломкой) случаи Н4, Н6 и Н7 ждут замка записи по несколько
секунд; они идут в своих потоках рядом с остальными случаями прогона, чтобы ожидания не складывались. Исходы и
строки вывода от этого не зависят: печать — после прогона, в порядке перечня случаев.

ЧТО СУДИТСЯ. Тонкий клиент scripts/read-messages.py в режимах --to-me, --index, --pass-by-index и --wake и подкоманды
read-to-me и read-index тела feed-write службы (vnext/service/GordiWall/FeedWriteBody.Read{Mode,Touch,Index,ToMe}.cs,
FeedWriteBody.Urgency.cs, LocalTime.cs, PyText.cs). Обычное чтение (подкоманда read-feed, её судит
bite-feed-narrow-view.py) и save-phoenix.py (тело memory-write той же службы) здесь — соседи: случаи зовут их, чтобы
сверить, что касание нового чата при чтении и при записи памяти понимают друг друга. Функция read_mark.first_touch
(scripts/read_mark.py) — образец: инструменты её больше не зовут, с ней сверяет службу случай Н5. База — своя, во временном каталоге mezo_stand: самый свежий schema/mezosync_v*.sql и все шаги STEPS из
scripts/schema_step_order.py; роли HELM, OMEGA, KEEL и RUDDER посажены mezo_stand.seed_roles. Каждый случай кладёт
записки, отметки прочитанного, снимки, выдачи и реестр чатов прямо в свою копию базы. Испытуемое зовётся из КОПИИ
каталога scripts пакета. Живой базы приёмка не касается.

СЛУЖБЫ ТРИ. Настоящая — сборка пакета для текущих исходников (mezo_wall.locate от scripts/read-messages.py пакета);
приёмка её НЕ собирает: сборки нет — строка «⛔ НЕ ЗАПУСТИЛАСЬ …» в поток ошибок и код 2 (mezo_stand.refuse) до заведения
стенда. Копия исходников с правками приёмки (одна сборка mezo_stand.build_broken_service, подставляется клиенту
mezo_stand.point_client_to): в неё вложены подмена «сейчас» и подмена зоны, точки нарочного сбоя и все нарочные поломки
службы; каждая включается своей переменной среды (клиент передаёт среду службе), без переменных копия обязана вести себя
как настоящая служба — это сверяет контрольный прогон случаев настоящей службы на копии («контроль»). Подставная служба —
wall-origin.txt называет интерпретатор Python, файл «body» каталога случая пишет запрос в журнал и отвечает тем, что
задано переменной FEED_FAKE_REPLIES (список ответов по порядку вызовов; поле line — служебная строка с nonce запроса),
либо передаёт вызов настоящей службе с другой средой (FEED_PROXY_EXE, FEED_PROXY_CHAT).

ПРАВКИ КОПИИ ИСХОДНИКОВ, КРОМЕ ПОЛОМОК (их разница с исходниками печатается в начале прогона):
  · помощники в FeedWriteBody.ReadMode.cs: BiteBroken (переменная BITE_FEED_READ_NOKEY_BREAK), BiteFail (точка сбоя по
    BITE_FEED_READ_NOKEY_FAIL), BiteNow (BITE_FEED_READ_NOKEY_NOW, «ГГГГ-ММ-ДД ЧЧ:ММ:СС» UTC; нет — настоящее время),
    BiteZoneSet и BiteZone (BITE_FEED_READ_NOKEY_ZONE=bite: своя зона +2 ч, летом +3 ч — от последнего воскресенья
    марта 01:00 UTC до последнего воскресенья октября 01:00 UTC; базой зон системы не пользуется);
  · подмена «сейчас» — одно выражение Now() в FeedWriteBody.Urgency.cs; подмена зоны — одно выражение источника зоны
    в LocalTime.cs. Смещение на дату записки, возраст и округление остаются кодом службы;
  · точки сбоя: touch-before-commit (касание записано в транзакцию, фиксации ещё нет), touch-window (касание
    зафиксировано, строки окна ещё не собраны), to-me-before-marks (тела показаны, отметки «тело показано» не
    записаны), pass-before-lock (указатель показан, транзакции прохода ещё нет).
Каждое место правки обязано встретиться в своём файле ровно один раз (правки кладутся по очереди, как их кладёт
build_broken_service); иначе — «НЕ ЗАПУСТИЛАСЬ», код 2. Образцы правок копии клиента сверяются так же.

Случаи (строка итога на каждый, всего 42). Читатель — HELM, база в другом месте, если не сказано иное. «Возврат» —
стенд, где новый чат возвращает отметку прочитанного 6 → 3 по снимку и гасит одну открытую выдачу.
  Н1  номер чата только от клиента: служба запущена с другим номером и без номера, у клиента номер заглавными и
      с пробелами по краям — одна строка chat_seen с номером клиента строчными, один возврат, второй вызов без возврата
  Н2  тело коснулось первым (--index), затем обычное чтение и save-phoenix.py — второго возврата нет; таблицы
  Н3  запись памяти коснулась первой (save-phoenix.py), затем обычное чтение и --index — второго возврата нет
  Н4  два процесса одного нового чата разом под чужим замком записи — один возврат, одна строка журнала, без сбоя
  Н5  служба и образец на Python на одинаковых стендах, 10 ветвей — строки и таблицы совпадают
  Н6  проход под замком: держатель замка поднял отметку выше показанного — «уже дальше показанного», отметка его
  Н7  замок держат дольше предела ожидания — код 70 со строкой тела, «проход НЕ записан», отметка не тронута
  Н8  --wake с возвратом — указатель и рамка говорят «её вернула строка возврата»
  Н9  --wake: первая половина записала и не ответила — код 6, строка называет половину, команда проверки — один раз,
      рамка без «НЕ двинута»
  Н10 --wake: половины с кодами 6 и 70 — код процесса 6, итоговая строка называет обе
  Н11 --wake: половины с кодами 1 и 2 проглочены — код 0
  Н12 последняя строка тела той же формы с чужим nonce — исход неизвестен, код 6, вывод как есть
  Н13 строка той же формы в середине тела записки — печатается как есть
  Н14 сбой касания до фиксации — строк возврата нет, chat_seen нет, отметка не тронута
  Н15 --to-me: сбой после касания до отметок «тело показано» — код 70, строки возврата показаны, слова о касании и
      об отметках; второй вызов без возврата
  Н16 --pass-by-index: сбой после касания до прохода — код 70, «проход НЕ записан», отметка возвращена
  Н17 --wake: сбой касания после фиксации — строка «ЗАПИСАН», указатель и рамка говорят о возврате
  Н18 срочность при одном «сейчас»: таблица ожиданий и urgency.py совпадают с телом
  Н19 заголовок указателя режется по кодовым точкам: 131 и 97 знаков — режется, 96 — целиком
  Н20 местное время в шапках --to-me по дате записки (своя зона, июль и декабрь); номер чата в read_batch_voids тот
      же, что в chat_seen
  Н21–Н24 команда проверки касания: база в другом месте, база по умолчанию, номер из 64 знаков, номер из 65 знаков и
      номер с необычными знаками
  Н25–Н27 исход неизвестен: слова --to-me, прохода и указателя
  Н28 службы нет — код 69, база побайтно та же
  Н29 служба прежнего выпуска — код 64 как есть
  Н30 запрос клиента службе
  Н31 --index --tag --limit с обрезом
  Н32 --index --to-me --tag --limit и --to-me --tag --limit
  Н33 сломанная хронология в --to-me
  Н34 пустой --to-me при непрочитанных
  Н35 пустой --to-me у головы ленты
  Н36 основание прохода из 11 знаков (один из них вне основной плоскости) — отказ, код 2
  Н37 основание из 12 знаков, --pass-by-index без --index — проход записан
  Н38 проход вокруг прочитанных телами записок; известная неточность «-1 записок»
  Н39 роль без строки отметки прочитанного — код 1, роль не заведена
  Н40 --index --register — касания нет
  Н41 --all снят: --to-me --all — код 2, служба не звалась; запрос прежнего клиента с all=true служба исполняет, и
      отметок «тело показано» нет
  Н42 --to-me дважды — второй раз новых отметок 0

Нарочные поломки — каждая обязана провалить ровно названные в SERVICE_BREAKS и CLIENT_BREAKS случаи. Поломки службы —
правки копии исходников, включаются переменной BITE_FEED_READ_NOKEY_BREAK; поломки клиента — правки копии
read-messages.py.

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS), без
признаков сессии и без переменных приёмки вызывающего; домашняя и временная папки — внутри каталога случая,
PYTHONIOENCODING=utf-8, PYTHON_COLORS=0, MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER — каталог случая, MEZO_IMPROVE_TEST=1.

⚖️ ГРАНИЦЫ. Случаи Н4 и Н6 зависят от времени: второй процесс обязан дойти до замка, пока его держат (4 с); не успел —
случай проваливается с названной причиной, а не проходит. Срочность в случаях настоящей службы не судится (записки
без пометки срочности): «сейчас» там настоящее. Местное время в шапках судится только своей зоной (Н20). Расхождение
версий Python на метке «24:00» (3.13 — ошибка, 3.14 и служба — полночь следующих суток) не судится.
"""
from __future__ import annotations

import argparse
import difflib
import importlib.util
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone, tzinfo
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
SWITCH_ENV = "BITE_FEED_READ_NOKEY_BREAK"   # какая поломка копии службы включена
FAIL_ENV = "BITE_FEED_READ_NOKEY_FAIL"      # какая точка нарочного сбоя копии службы включена
NOW_ENV = "BITE_FEED_READ_NOKEY_NOW"        # «сейчас» копии службы
ZONE_ENV = "BITE_FEED_READ_NOKEY_ZONE"      # своя зона копии службы
CHAT_ENV = "CLAUDE_CODE_SESSION_ID"
DROP_ENV = {CHAT_ENV, "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID", "CLAUDE_CODE_EXECPATH",
            SWITCH_ENV, FAIL_ENV, NOW_ENV, ZONE_ENV, "FEED_FAKE_REPLIES", "FEED_PROXY_EXE", "FEED_PROXY_CHAT"}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)

READER = "HELM"
GROUP = ("HELM", "OMEGA", "KEEL", "RUDDER")
# Выдачи заводятся часом раньше настоящего времени, а не постоянной датой: обычное чтение при выдаче ключа
# убирает выдачи старше 7 суток (FeedWriteBody.ReadFeed.cs, DropOldBatches), и постоянная дата через неделю после
# себя роняла бы случаи с обычным чтением (Н2, Н3) на любой машине: погашенная выдача исчезала до проверки.
_ISSUED_AT = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0) - timedelta(hours=1)
ISSUED = _ISSUED_AT.strftime("%Y-%m-%d %H:%M:%S")
ACKED = (_ISSUED_AT + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
SNAP_AT = "2026-06-20 12:00:00"
CHAT = "c0ffee00-1234-5678-9abc-def012345678"
CHAT_RAW = "  C0FFEE00-1234-5678-9ABC-DEF012345678 "     # тот же номер заглавными и с пробелами по краям
OTHER_CHAT = "feedface-0000-1111-2222-333344445555"
RETURNED = "↩ ОТМЕТКА ПРОЧИТАННОГО ВОЗВРАЩЕНА"
TOUCH_FAILED = "⚠️ проверка нового чата НЕ выполнилась"
CHECK_PREFIX = "   проверка касания нового чата (только чтение): "
NO_SERVICE_START = "служба не найдена или не запустилась: "
TO_ME_HALF = "ТЕЛА ОБРАЩЁННОГО ЛИЧНО К ТЕБЕ"
INDEX_HALF = "УКАЗАТЕЛЬ ПО ВСЕМУ ОСТАЛЬНОМУ ДОЛГУ"
NOTE_RETURNED = "этот указатель отметку прочитанного не сдвигал — её вернула строка возврата выше"
NOTE_UNMOVED = "отметка прочитанного НЕ сдвинута"
FRAME_RETURNED = ("  ⚖️ ЭТО ОБЗОР, А НЕ ЧТЕНИЕ ЛЕНТЫ. Вперёд отметка прочитанного не двинута (назад её",
                  "     вернула строка возврата в первой половине), ключа подтверждения НЕТ.")
PASS_AUTHORIZED = "owner:2026-08-12 11:07 UTC («да, со записью способа»)"
ODD_CHAT_NOTE = ("   номер чата в команду проверки не подставлен: в нём необычные знаки (допустимы 0-9, a-z и «-», "
                 "до 64 знаков) — команда отбирает строки по одной роли")
FAIL_LINE = "⚠️ проверка нового чата НЕ выполнилась (нарочный сбой приёмки: {point}) — отметка прочитанного не тронута"
WRITTEN_LINE = ("⚠️ возврат отметки прочитанного новым чатом ЗАПИСАН, но строки о нём собрать не удалось "
                "(нарочный сбой приёмки: touch-window) — отметка уже возвращена назад и повторно не придёт")
TOUCHED_NOTE = "   касание нового чата записано (строки выше) и повторно не придёт"
TO_ME_70_NOTE = ("   отметки «тело показано» НЕ записаны — следующий проход заголовками объявит эти записки "
                 "непрочитанными")
PASS_70_NOTE = "   проход заголовками НЕ записан — вперёд отметку прочитанного он не двигал"
NOTHING_70_NOTE = "   сбой до проверки нового чата — не записано ничего"
# Срочность при одном «сейчас»: «сейчас» копии службы и Python — один час
NOW_TEXT = "2026-12-20 12:00:00"
NOW = datetime(2026, 12, 20, 12, 0, 0)
# Местное время своей зоны — готовыми строками: июль (+3 ч, сутки сменились) и декабрь (+2 ч)
JULY_TS, JULY_SHOWN = "2026-07-10 22:30:00", "2026-07-10 22:30:00 UTC (11.07 01:30 местное)"
DEC_TS, DEC_SHOWN = "2026-12-05 21:45:00", "2026-12-05 21:45:00 UTC (23:45 местное)"

FAKE_BODY = r'''# -*- coding: utf-8 -*-
"""Подставная служба приёмки bite-feed-read-nokey.py: `python body <имя тела> --request <файл>`.
Дописывает запрос в журнал FEED_FAKE_LOG одной строкой JSON. Телу improve отвечает кодом 0. С FEED_PROXY_EXE передаёт
вызов этой службе: номер чата в её среде — FEED_PROXY_CHAT («-» — без номера). Иначе отвечает очередным элементом
списка FEED_FAKE_REPLIES (по числу прежних вызовов тела; поля code, out, err, необязательные sql — сначала исполняется
в базе запроса — и line — служебная строка с nonce и подкомандой запроса дописывается последней строкой stdout)."""
import json
import os
import sqlite3
import subprocess
import sys

args = sys.argv[1:]
request_path = args[args.index("--request") + 1]
with open(request_path, encoding="utf-8") as f:
    request = json.load(f)
log = os.environ.get("FEED_FAKE_LOG")
calls = 0
if log:
    if os.path.isfile(log):
        with open(log, encoding="utf-8") as f:
            calls = sum(1 for line in f if line.strip() and json.loads(line)["argv"] != ["improve"])
    with open(log, "a", encoding="utf-8") as out:
        out.write(json.dumps({"argv": args[:1], "request": request}, ensure_ascii=False) + "\n")
if args[:1] == ["improve"]:
    sys.exit(0)
proxy = os.environ.get("FEED_PROXY_EXE")
if proxy:
    env = dict(os.environ)
    env.pop("CLAUDE_CODE_SESSION_ID", None)
    chat = os.environ.get("FEED_PROXY_CHAT") or "-"
    if chat != "-":
        env["CLAUDE_CODE_SESSION_ID"] = chat
    done = subprocess.run([proxy, "body", args[0], "--request", request_path], capture_output=True, env=env,
                          stdin=subprocess.DEVNULL)
    sys.stdout.buffer.write(done.stdout)
    sys.stderr.buffer.write(done.stderr)
    sys.exit(done.returncode)
replies = json.loads(os.environ.get("FEED_FAKE_REPLIES") or "[]")
reply = replies[min(calls, len(replies) - 1)] if replies else {"code": 0}
if reply.get("sql"):
    con = sqlite3.connect(request["db"])
    con.executescript(reply["sql"])
    con.close()
out = reply.get("out", "")
if reply.get("line") is not None:
    out += json.dumps(dict(nonce=request["nonce"], cmd=request["cmd"], **reply["line"]), ensure_ascii=False) + "\n"
sys.stdout.buffer.write(out.encode("utf-8"))
sys.stderr.buffer.write(reply.get("err", "").encode("utf-8"))
sys.exit(reply["code"])
'''

RUNNER = r'''# -*- coding: utf-8 -*-
"""Касание на Python для приёмки bite-feed-read-nokey.py: `python runner.py <каталог scripts> <база> <роль>`.
Печатает строки read_mark.first_touch(conn, роль, "read-messages") — тот же источник, что пишет тело."""
import sqlite3
import sys

sys.path.insert(0, sys.argv[1])
import read_mark  # noqa: E402

conn = sqlite3.connect(sys.argv[2])
try:
    for line in read_mark.first_touch(conn, sys.argv[3], "read-messages"):
        print(line)
finally:
    conn.close()
'''

# ═══ ПРАВКИ КОПИИ ИСХОДНИКОВ СЛУЖБЫ ═════════════════════════════════════════════════════════════════════════
READMODE = "FeedWriteBody.ReadMode.cs"
READTOUCH = "FeedWriteBody.ReadTouch.cs"
READINDEX = "FeedWriteBody.ReadIndex.cs"
READTOME = "FeedWriteBody.ReadToMe.cs"
URGENCY = "FeedWriteBody.Urgency.cs"
LOCALTIME = "LocalTime.cs"
PYTEXT = "PyText.cs"
HELPER_ANCHOR = "internal static partial class FeedWriteBody\n{\n"
HELPER = r'''    // Правки приёмки bite-feed-read-nokey.py — только в её копии исходников; всё включается переменными среды.
    // Нарочная поломка: имя включённой поломки.
    internal static bool BiteBroken(string name) =>
        Environment.GetEnvironmentVariable("BITE_FEED_READ_NOKEY_BREAK") == name;

    // Точка нарочного сбоя: исключение, если переменная называет эту точку.
    internal static void BiteFail(string point)
    {
        if (Environment.GetEnvironmentVariable("BITE_FEED_READ_NOKEY_FAIL") == point)
            throw new InvalidOperationException("нарочный сбой приёмки: " + point);
    }

    // «Сейчас»: значение переменной (UTC, «ГГГГ-ММ-ДД ЧЧ:ММ:СС»), без неё — настоящее время.
    internal static DateTime BiteNow()
    {
        var text = Environment.GetEnvironmentVariable("BITE_FEED_READ_NOKEY_NOW");
        return string.IsNullOrEmpty(text)
            ? DateTime.UtcNow
            : DateTime.ParseExact(text, "yyyy-MM-dd HH:mm:ss", System.Globalization.CultureInfo.InvariantCulture,
                System.Globalization.DateTimeStyles.AssumeUniversal | System.Globalization.DateTimeStyles.AdjustToUniversal);
    }

    // Своя зона включена: переменная равна «bite».
    internal static bool BiteZoneSet() => Environment.GetEnvironmentVariable("BITE_FEED_READ_NOKEY_ZONE") == "bite";

    // Своя зона: +2 ч, летом +3 ч — от последнего воскресенья марта 01:00 UTC до последнего воскресенья октября 01:00 UTC.
    internal static bool BiteZone(DateTime utc, out (int Year, int Month, int Day, int Hour, int Minute) loc)
    {
        var summer = utc >= BiteLastSunday(utc.Year, 3) && utc < BiteLastSunday(utc.Year, 10);
        var local = utc.AddHours(summer ? 3 : 2);
        loc = (local.Year, local.Month, local.Day, local.Hour, local.Minute);
        return true;
    }

    private static DateTime BiteLastSunday(int year, int month)
    {
        var last = new DateTime(year, month, DateTime.DaysInMonth(year, month), 1, 0, 0, DateTimeKind.Utc);
        return last.AddDays(-(int)last.DayOfWeek);
    }

    // Поломка lines-before-commit: строка возврата уже напечатана до фиксации касания.
    internal static bool BiteEarlyPrinted;

'''


def fail_point(name: str, anchor: str, point: str, indent: str) -> tuple:
    """Точка нарочного сбоя перед образцом."""
    return name, anchor, f'{indent}BiteFail("{point}");\n' + anchor


# Подмены и точки сбоя: без переменных среды копия ведёт себя как настоящая служба
BASE_EDITS = [
    (READMODE, HELPER_ANCHOR, HELPER_ANCHOR + HELPER),
    (URGENCY, "    private static DateTime Now() => DateTime.UtcNow;\n",
     "    private static DateTime Now() => BiteNow();\n"),
    (LOCALTIME, "        OperatingSystem.IsWindows() ? CrtLocal(utc, out loc) : ZoneInfoLocal(utc, out loc);\n",
     "        FeedWriteBody.BiteZoneSet() ? FeedWriteBody.BiteZone(utc, out loc) : OperatingSystem.IsWindows() ? "
     "CrtLocal(utc, out loc) : ZoneInfoLocal(utc, out loc);\n"),
    fail_point(READTOUCH, "            KeepTouch(conn, a.Inside);\n        }\n        catch (Exception)\n", "touch-before-commit",
               "            "),
    fail_point(READTOUCH, "        var feed = conn.One(WindowInFeed, low, high)!;\n", "touch-window", "        "),
    fail_point(READTOME, "        if (fresh.Count > 0)\n        {\n            conn.Db.Exec(\"BEGIN IMMEDIATE\");\n",
               "to-me-before-marks", "        "),
    fail_point(READINDEX, "        // Одна транзакция с замком — до чтения отметки\n", "pass-before-lock", "        "),
]

EARLY_LINE = ('            if (BiteBroken("lines-before-commit") && lower)\n'
              '            {\n'
              '                new BodyOutput().Print($"{ReturnedPrefix} #{PyText.Show(cur)} → #{PyText.Show(fresh)}: это новый '
              'чат роли {role} "\n'
              '                    + $"(номер {PyText.Head(chat, 8)}…), а прежний подтверждал ленту после сохранения '
              'памяти ({PyText.Show(mark![2])} UTC).");\n'
              '                BiteEarlyPrinted = true;\n'
              '            }\n')
OFFSET_TODAY = ('        if (FeedWriteBody.BiteBroken("offset-today"))\n'
                '        {\n'
                '            var now = FeedWriteBody.BiteNow();\n'
                '            _ = TryLocal(now, out var today);\n'
                '            var shift = new DateTime(today.Year, today.Month, today.Day, today.Hour, today.Minute, 0)\n'
                '                        - new DateTime(now.Year, now.Month, now.Day, now.Hour, now.Minute, 0);\n'
                '            var moved = utc + shift;\n'
                '            loc = (moved.Year, moved.Month, moved.Day, moved.Hour, moved.Minute);\n'
                '        }\n')


def swap(name: str, anchor: str, replacement: str) -> tuple:
    return name, anchor, replacement


# Нарочные поломки службы: имя → (правки копии, ровно какие случаи обязаны провалиться)
SERVICE_BREAKS = {
    "chat-from-env": ([swap(READMODE, 'Req(r, "role_arg"), OptText(r, "chat"), Flag(r, "register"),',
                            'Req(r, "role_arg"), BiteBroken("chat-from-env") ? '
                            'Environment.GetEnvironmentVariable("CLAUDE_CODE_SESSION_ID") : OptText(r, "chat"), '
                            'Flag(r, "register"),')], {"Н1"}),
    "touch-source": ([swap(READTOUCH, '    private const string TouchSource = "read-messages";\n',
                           '    private static string TouchSource => BiteBroken("touch-source") ? "feed-write" : '
                           '"read-messages";\n')], {"Н1", "Н2", "Н5", "Н20"}),
    "chat-not-normalized": ([swap(READTOUCH, '        var value = PyText.Lower(PyText.Strip(raw ?? ""));\n',
                                  '        var value = BiteBroken("chat-not-normalized") ? raw ?? "" : '
                                  'PyText.Lower(PyText.Strip(raw ?? ""));\n')], {"Н1", "Н2", "Н3", "Н5", "Н20"}),
    "no-recheck": ([swap(READTOUCH, "            if (conn.One(ChatSeenRow, role, chat) is not null)\n            {\n",
                         '            if (!BiteBroken("no-recheck") && conn.One(ChatSeenRow, role, chat) is not null)\n'
                         "            {\n")], {"Н4"}),
    "pass-mark-outside": ([swap(READINDEX, '        conn.Db.Exec("BEGIN IMMEDIATE");\n'
                                           "        var cur = conn.One(CursorRow, a.Role);\n",
                                '        var early = BiteBroken("pass-mark-outside") ? conn.One(CursorRow, a.Role) : null;\n'
                                '        conn.Db.Exec("BEGIN IMMEDIATE");\n'
                                "        var cur = early ?? conn.One(CursorRow, a.Role);\n")], {"Н6"}),
    "wake-flag-not-set": ([swap(READMODE, '            ["mark_returned"] = markReturned,\n',
                                '            ["mark_returned"] = markReturned && !BiteBroken("wake-flag-not-set"),\n')],
                          {"Н8", "Н17"}),
    "urgency-any-digits": ([swap(URGENCY, "                while (j < line.Length && count < 5)\n",
                                 '                while (j < line.Length && (count < 5 || BiteBroken("urgency-any-digits")))\n'),
                            swap(URGENCY, "                if (count >= 3)\n",
                                 '                if (count >= (BiteBroken("urgency-any-digits") ? 1 : 3))\n')], {"Н18"}),
    "urgency-round-away": ([swap(PYTEXT, "            if (twice > divisor || (twice == divisor && !rounded.IsEven)) "
                                         "rounded += 1;\n",
                                 "            if (twice > divisor || (twice == divisor && (!rounded.IsEven "
                                 '|| FeedWriteBody.BiteBroken("urgency-round-away")))) rounded += 1;\n')], {"Н18"}),
    "urgency-own-reply": ([swap(URGENCY, '        foreach (var reply in conn.Execute(RepliesTo, row.Id, $"%#{row.Id}%", '
                                         "row.Writer))\n",
                                '        foreach (var reply in conn.Execute(RepliesTo, row.Id, $"%#{row.Id}%", '
                                'BiteBroken("urgency-own-reply") ? "" : row.Writer))\n')], {"Н18"}),
    "head-utf16": ([swap(READINDEX, "[{PyText.FormatWidth(row.Writer, 6)}] {PyText.Head(head, 96)}{why}\");",
                         "[{PyText.FormatWidth(row.Writer, 6)}] {(BiteBroken(\"head-utf16\") ? "
                         "head.Substring(0, Math.Min(96, head.Length)) : PyText.Head(head, 96))}{why}\");")], {"Н19"}),
    "offset-today": ([swap(LOCALTIME, '        if (!TryLocal(utc, out var loc)) return $"{txt} UTC";\n',
                           '        if (!TryLocal(utc, out var loc)) return $"{txt} UTC";\n' + OFFSET_TODAY)], {"Н20"}),
    "voids-chat-case": ([swap(READTOUCH, "                        conn.Execute(InsertVoid, batch[0], role, chat, cur, "
                                         "fresh, batch[1]);\n",
                              '                        conn.Execute(InsertVoid, batch[0], role, '
                              'BiteBroken("voids-chat-case") ? a.Chat : chat, cur, fresh, batch[1]);\n')],
                        {"Н2", "Н3", "Н5", "Н20"}),
    "lines-before-commit": ([swap(READTOUCH, '            BiteFail("touch-before-commit");\n',
                                  EARLY_LINE + '            BiteFail("touch-before-commit");\n'),
                             swap(READMODE, "                foreach (var line in touch.Lines) io.Print(line);\n",
                                  "                foreach (var line in touch.Lines.Skip(BiteEarlyPrinted && touch.Lines.Count > 0 "
                                  "&& touch.Lines[0].StartsWith(ReturnedPrefix, StringComparison.Ordinal) ? 1 : 0)) "
                                  "io.Print(line);\n")], {"Н3", "Н14"}),
    "fail-says-untouched": ([swap(READTOUCH, "        !committed\n",
                                  '        !committed || BiteBroken("fail-says-untouched")\n')], {"Н17"}),
    "cut-line-lost": ([swap(READINDEX, "        if (rows.Count < inScope)\n",
                            '        if (rows.Count < inScope && !BiteBroken("cut-line-lost"))\n')], {"Н31", "Н32"}),
    "tag-ignored": ([swap(READMODE, "        if (PyText.Truthy(a.Tag))\n",
                          '        if (PyText.Truthy(a.Tag) && !BiteBroken("tag-ignored"))\n')], {"Н31", "Н32"}),
    "chronology-silent": ([swap(READTOME, "        if (broken == 0) return null;\n",
                                '        if (broken == 0 || BiteBroken("chronology-silent")) return null;\n')], {"Н33"}),
    "unread-flipped": ([swap(READTOME, "            if (unread != 0)\n",
                             '            if ((unread != 0) != BiteBroken("unread-flipped"))\n')], {"Н34", "Н35"}),
    "basis-utf16": ([swap(READINDEX, "PyText.Length(PyText.Strip(a.Basis!)) < MinBasisLength)",
                          '(BiteBroken("basis-utf16") ? PyText.Strip(a.Basis!).Length : '
                          "PyText.Length(PyText.Strip(a.Basis!))) < MinBasisLength)")], {"Н36"}),
    "basis-off-by-one": ([swap(READINDEX, "))) < MinBasisLength)",
                               '))) < MinBasisLength + (BiteBroken("basis-off-by-one") ? 1 : 0))')], {"Н37"}),
    "personal-clamped": ([swap(READINDEX, "personal is { } p && p != 0 ? p - readIds.Count : personal;",
                               'personal is { } p && p != 0 ? (BiteBroken("personal-clamped") ? '
                               "Math.Max(0, p - readIds.Count) : p - readIds.Count) : personal;")], {"Н38"}),
    "declared-not-cut": ([swap(READINDEX, "        foreach (var mid in readIds.Append(top + 1))\n",
                               '        foreach (var mid in (BiteBroken("declared-not-cut") ? new List<long>() : readIds)'
                               ".Append(top + 1))\n")], {"Н38"}),
    "unknown-role-registers": ([swap(READMODE, "            if (!a.Register)\n",
                                     '            if (!a.Register && !BiteBroken("unknown-role-registers"))\n')], {"Н5", "Н39"}),
    "register-touches": ([swap(READMODE, "            var touch = a.Register ? TouchResult.None : TouchNewChat(conn, a);\n",
                               '            var touch = a.Register && !BiteBroken("register-touches") ? TouchResult.None '
                               ": TouchNewChat(conn, a);\n")], {"Н40"}),
    "to-me-all-writes": ([swap(READTOME, "        if (a.All)\n",
                               '        if (a.All && !BiteBroken("to-me-all-writes"))\n')], {"Н41"}),
    "marks-not-deduped": ([swap(READTOME, "        return shown.Where(id => !already.Contains(id)).ToList();\n",
                                '        return shown.Where(id => BiteBroken("marks-not-deduped") || '
                                "!already.Contains(id)).ToList();\n")], {"Н42"}),
}

# Нарочные поломки клиента: имя → (образец, замена, ровно какие случаи обязаны провалиться)
CLIENT_BREAKS = {
    "service-line-shape-only": (
        '    if (not isinstance(line, dict) or set(line) != keys or line["nonce"] != nonce\n'
        '            or line["cmd"] != cmd\n',
        "    if (not isinstance(line, dict) or set(line) != keys\n", {"Н12"}),
    "drop-shaped-lines": (
        "    return head + sep, line\n",
        "    return \"\".join(x for x in (head + sep).splitlines(True) if not x.startswith('{\"nonce\"')), line\n",
        {"Н13"}),
    "70-ignores-fields": (
        "            if line is None:\n",
        "            if True:\n", {"Н7", "Н15", "Н16"}),
    "wake-frame-by-flag": ("    if unknown:\n", "    if False:\n", {"Н9"}),
    "wake-total-zero": ("    return loud[0][1]\n", "    return 0\n", {"Н9", "Н10"}),
    "wake-last-code": ("    return loud[0][1]\n", "    return loud[-1][1]\n", {"Н10"}),
    "wake-6-swallowed": ("WAKE_LOUD_CODES = (UNKNOWN_OUTCOME_CODE, 64, NO_SERVICE_CODE, 70)",
                         "WAKE_LOUD_CODES = (64, NO_SERVICE_CODE, 70)", {"Н9", "Н10"}),
    "wake-swallows-nothing": ("WAKE_LOUD_CODES = (UNKNOWN_OUTCOME_CODE, 64, NO_SERVICE_CODE, 70)",
                              "WAKE_LOUD_CODES = (UNKNOWN_OUTCOME_CODE, 64, NO_SERVICE_CODE, 70, 1, 2)", {"Н11"}),
    "check-no-voids": ('           f"WHERE {voids}")\n', '           f"WHERE 0")\n', {"Н21", "Н22", "Н23", "Н24"}),
    "check-no-db": ("    return f'python {dbq}{db_part} \"{sql}\"'\n", "    return f'python {dbq} \"{sql}\"'\n",
                    {"Н21", "Н23", "Н24"}),
    "check-db-always": ("    if db_option is not None:\n        return db_option\n",
                        "    if db_option is not None:\n"
                        "        return db_option or f\" --db {Path(db).resolve().as_posix()}\"\n", {"Н22"}),
    "number-as-is": ("    if chat is not None and CHAT_NUMBER_FORM.fullmatch(chat):\n", "    if chat is not None:\n",
                     {"Н24"}),
    "number-form-strict": ('CHAT_NUMBER_FORM = re.compile(r"[0-9a-z-]{1,64}")',
                           'CHAT_NUMBER_FORM = re.compile(r"[0-9a-z-]{1,63}")', {"Н23"}),
    "to-me-6-words": ('            notes.append(f"⛔ исход неизвестен — отметки «тело показано» могли записаться. '
                      'Повтори отбор: "\n',
                      '            notes.append(f"⛔ исход неизвестен. Повтори отбор: "\n', {"Н25"}),
    "to-me-70-words": ('                    notes.append("   отметки «тело показано» НЕ записаны — следующий проход '
                       'заголовками объявит "\n',
                       '                    notes.append("   отметки «тело показано» не тронуты — следующий проход '
                       'заголовками объявит "\n', {"Н15"}),
    "pass-6-words": ('            notes.append(f"⛔ исход неизвестен — проход заголовками мог записаться. Проход НЕ '
                     'повторяй: посмотри "\n',
                     '            notes.append(f"⛔ исход неизвестен — повтори проход. Посмотри "\n', {"Н26"}),
    "index-6-words": ('            notes.append(f"⛔ исход неизвестен — указатель ничего не записывает, повтори его: '
                      '{base} --index{db_part}")\n',
                      '            notes.append(f"⛔ исход неизвестен — повтори: {base} --index{db_part}")\n', {"Н27"}),
    "no-service-touches": (
        "    conn = mezo_read.connect(db_path, __file__, timeout=5)\n",
        "    try:\n"
        "        conn = mezo_read.connect(db_path, __file__, timeout=5)\n"
        "    except SystemExit:\n"
        "        touched_db = sqlite3.connect(db_path)\n"
        "        touched_db.execute(\"INSERT INTO audit_log (actor_role, action, target, diff_md) "
        "VALUES ('HELM', 'x', 'x', 'x')\")\n"
        "        touched_db.commit()\n"
        "        touched_db.close()\n"
        "        raise\n", {"Н28"}),
    "64-as-unknown": ("    if code in (64, NO_SERVICE_CODE) or (code == 70 and err_lines",
                      "    if code in (NO_SERVICE_CODE,) or (code == 70 and err_lines", {"Н29"}),
    "limit-zero-passes": ("    if limit_explicit and args.limit <= 0:\n", "    if limit_explicit and args.limit < 0:\n",
                          {"Н30"}),
    "pass-without-index-ignored": ("    if args.pass_by_index:\n        args.index = True\n",
                                   "    if args.pass_by_index:\n        pass\n", {"Н37"}),
    "all-not-refused": ("    if args.all:\n", "    if False:\n", {"Н41"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

# ═══ СЛУЧАИ ПО ИМЕНАМ ═══════════════════════════════════════════════════════════════════════════════════════
CASE_NAMES = {
    "Н1": "номер чата только от клиента (служба с другим номером и без номера)",
    "Н2": "тело коснулось первым, затем обычное чтение и save-phoenix.py — второго возврата нет",
    "Н3": "запись памяти коснулась первой, затем обычное чтение и указатель — второго возврата нет",
    "Н4": "два процесса одного нового чата разом — один возврат",
    "Н5": "обе реализации касания на одинаковых стендах — строки и таблицы совпадают",
    "Н6": "проход под замком: отметка держателя выше показанного не понижается",
    "Н7": "замок дольше предела ожидания — «проход НЕ записан», код 70",
    "Н8": "--wake с возвратом — указатель и рамка называют возврат",
    "Н9": "--wake: исход первой половины неизвестен — код 6, рамка без «НЕ двинута»",
    "Н10": "--wake: половины с кодами 6 и 70 — код первой, обе названы",
    "Н11": "--wake: коды 1 и 2 половин проглочены",
    "Н12": "последняя строка той же формы с чужим nonce — исход неизвестен",
    "Н13": "строка той же формы в середине тела записки — как есть",
    "Н14": "сбой касания до фиксации — строк возврата нет",
    "Н15": "--to-me: сбой после касания — код 70, касание записано",
    "Н16": "--pass-by-index: сбой после касания — код 70, проход не записан",
    "Н17": "--wake: сбой касания после фиксации — «ЗАПИСАН»",
    "Н18": "срочность при одном «сейчас»",
    "Н19": "заголовок указателя — 96 кодовых точек",
    "Н20": "местное время в шапках по дате записки; номер чата в погашенных выдачах",
    "Н21": "команда проверки касания: база в другом месте",
    "Н22": "команда проверки касания: база по умолчанию",
    "Н23": "команда проверки касания: номер из 64 знаков подставлен",
    "Н24": "команда проверки касания: номер из 65 знаков и номер с необычными знаками не подставлены",
    "Н25": "исход неизвестен — слова --to-me",
    "Н26": "исход неизвестен — слова прохода",
    "Н27": "исход неизвестен — слова указателя",
    "Н28": "службы нет — код 69, база та же",
    "Н29": "служба прежнего выпуска — код 64 как есть",
    "Н30": "запрос клиента службе и ранний выход --limit 0",
    "Н31": "--index --tag --limit с обрезом",
    "Н32": "--index --to-me --tag --limit и --to-me --tag --limit",
    "Н33": "сломанная хронология в --to-me",
    "Н34": "пустой --to-me при непрочитанных",
    "Н35": "пустой --to-me у головы ленты",
    "Н36": "основание из 11 знаков — отказ",
    "Н37": "основание из 12 знаков, --pass-by-index без --index — проход",
    "Н38": "проход вокруг прочитанных телами; «-1 записок»",
    "Н39": "роль без отметки прочитанного — код 1",
    "Н40": "--index --register — касания нет",
    "Н41": "--to-me --all — отказ кодом 2; all=true прежнего клиента — отметок нет",
    "Н42": "--to-me дважды — новых отметок 0",
}


class Refused(Exception):
    """Приёмка не может мерить: нет файла схемы, образца правки, база не строится."""


@dataclass
class Ran:
    code: int
    out: str
    err: str


class Checks:
    """Проверки одного случая: каждая — имя и исход; случай пройден, когда прошли все."""

    def __init__(self):
        self.failed: list = []
        self.total = 0

    def ok(self, name: str, flag: bool, got=None) -> bool:
        self.total += 1
        if not flag:
            self.failed.append(name + ("" if got is None else f" (вышло {plain(repr(got))[:220]})"))
        return flag

    def eq(self, name: str, got, want) -> bool:
        self.total += 1
        if got != want:
            self.failed.append(f"{name}: ждали {plain(repr(want))[:200]}, вышло {plain(repr(got))[:200]}")
            return False
        return True

    def result(self) -> tuple:
        if self.failed:
            return False, f"не прошло {len(self.failed)} из {self.total}: " + " · ".join(self.failed)
        return True, f"проверок {self.total}, все прошли"


def plain(text: str) -> str:
    """Подробность для печати: значки исхода из чужого вывода заменены словами (их считает общий прогон приёмок)."""
    return str(text).replace("✅", "[да]").replace("🔴", "[нет]")


def run_py(script: Path, args, *, env: dict, cwd: Path, timeout: int = 120) -> Ran:
    cmd = [sys.executable, str(script), *map(str, args)]
    r = subprocess.run(cmd, env=env, cwd=str(cwd),  # env: caller — среду собирает приёмка (case_env): контур — каталог случая
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, timeout=timeout)
    return Ran(r.returncode, r.stdout or "", r.stderr or "")


def start_py(script: Path, args, *, env: dict, cwd: Path) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, str(script), *map(str, args)], env=env, cwd=str(cwd),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)


def finish_py(proc: subprocess.Popen, timeout: int = 60) -> Ran:
    out, err = proc.communicate(timeout=timeout)
    return Ran(proc.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace"))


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


def execute(db: Path, statements) -> None:
    """Правки копии базы одной транзакцией: строки SQL или пары (SQL, параметры)."""
    con = sqlite3.connect(str(db))
    try:
        with con:
            for s in statements:
                if isinstance(s, str):
                    con.execute(s)
                else:
                    con.execute(s[0], s[1])
    finally:
        con.close()


def mark_of(db: Path, role: str = READER):
    rows = read_rows(db, "SELECT last_read_id FROM read_cursors WHERE reader_role = ?", role)
    return rows[0][0] if rows else None


def count(db: Path, sql: str, *params) -> int:
    return read_rows(db, sql, *params)[0][0]


def touch_tables(db: Path) -> dict:
    """Таблицы касания без колонок времени (они свои у каждого прогона)."""
    return {
        "chat_seen": read_rows(db, "SELECT role, chat_id, cursor_before, cursor_after, mark_id, source FROM chat_seen "
                                   "ORDER BY role, chat_id"),
        "read_cursors": read_rows(db, "SELECT reader_role, last_read_id FROM read_cursors ORDER BY reader_role"),
        "read_batch_voids": read_rows(db, "SELECT token, role, chat_id, cursor_before, cursor_after, batch_last_id "
                                          "FROM read_batch_voids ORDER BY token"),
        "read_batches": read_rows(db, "SELECT token, role, last_id, shown_max, acked_at IS NULL FROM read_batches "
                                      "ORDER BY token"),
        "audit_log": read_rows(db, "SELECT actor_role, action, target, diff_md FROM audit_log ORDER BY id"),
    }


def lines_of(text: str) -> list:
    return text.split("\n")


def before_index(out: str) -> list:
    """Строки тела до шапки указателя «📇» — строки касания."""
    got = []
    for line in out.splitlines():
        if line.startswith("📇"):
            break
        got.append(line)
    return got


def shown_ids(out: str) -> list:
    """Номера записок, показанных телами (--to-me): строки «--- #N [...]»."""
    return [int(line[5:].split(" ", 1)[0]) for line in out.splitlines() if line.startswith("--- #")]


def index_ids(out: str) -> list:
    return [int(line[3:].split(" ", 1)[0]) for line in out.splitlines() if line.startswith("  #")]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_steps() -> list:
    return list(load_module("schema_step_order_for_feed_read_nokey", SCRIPTS / "schema_step_order.py").STEPS)


def copy_scripts(dest: Path, changed: dict) -> Path:
    shutil.copytree(SCRIPTS, dest, ignore=shutil.ignore_patterns("__pycache__", "wall-origin.txt*"))
    for rel, text in changed.items():
        (dest / rel).write_text(text, encoding="utf-8", newline="\n")
    return dest


# Чтение базы у подставной службы: вопросы и ответы идут настоящей службе и обратно без изменений
FAKE_READ = "import subprocess, sys\nsys.exit(subprocess.run([{exe!r}, 'read']).returncode)\n"


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
class Stand:
    """Общее для всех прогонов: база, подставная служба и касание на Python для сверки."""

    def __init__(self, root: Path):
        self.root = root
        self.body = root / "body"
        self.body.write_text(FAKE_BODY, encoding="utf-8")
        self.read = root / "read"
        self.read.write_text(FAKE_READ.format(exe=str(find_real_service()[0])), encoding="utf-8")
        self.runner = root / "runner.py"
        self.runner.write_text(RUNNER, encoding="utf-8")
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
        for table in ("read_cursors", "read_batches", "read_batch_voids", "cursor_segments", "chat_seen",
                      "phoenix_read_marks", "message_addressee", "messages_archive", "role_sessions",
                      "role_sessions_history", "audit_log"):
            if not has_table(self.db, table):
                raise Refused(f"в базе из схемы и шагов пакета нет таблицы {table}")
        mezo_stand.seed_roles(self.db, GROUP)
        for table in ("messages", "read_batches", "read_batch_voids", "chat_seen", "phoenix_read_marks",
                      "cursor_segments", "message_addressee"):
            if count(self.db, f"SELECT COUNT(*) FROM {table}"):
                raise Refused(f"в свежей базе пакета уже есть строки {table} — ожидания случаев на них не рассчитаны")
        marks = dict(read_rows(self.db, "SELECT reader_role, last_read_id FROM read_cursors"))
        if any(marks.get(role) != 0 for role in GROUP):
            raise Refused(f"отметки прочитанного посаженных ролей не нулевые: {marks}")


class Run:
    """Один прогон: чистый, контрольный или с одной поломкой. real — служба случаев «настоящей службы» (в прогоне
    поломки службы — копия с поломками), copy — копия исходников с правками приёмки."""

    def __init__(self, stand: Stand, label: str, changed: dict, real_exe: Path, copy_exe: Path | None, *,
                 real_is_copy: bool = False, switch: str | None = None):
        self.stand = stand
        self.root = stand.root / "runs" / label
        self.root.mkdir(parents=True)
        self.changed = changed
        self.exes = {"real": real_exe, "copy": copy_exe}
        self.copies = {"real": real_is_copy, "copy": True}
        self.switch = switch
        self._dirs: dict = {}
        self._n = 0
        # случаи, ждущие замка записи, идут в своих потоках (run_parts): счётчик каталогов и копии scripts общие
        self._lock = threading.Lock()

    def exe(self, kind: str) -> Path:
        if self.exes.get(kind) is None:
            raise Refused(f"случаю нужна служба «{kind}», а её нет")
        return self.exes[kind]

    def _point(self, d: Path, kind: str) -> None:
        """real и copy — службы прогона; fake — подставная; none — службы нет."""
        if kind == "fake":
            mezo_wall.write_origin(d, sys.executable)
        elif kind == "none":
            # wall-origin.txt по форме годен, но называет файл, которого нет: поиск службы отказывает сразу и не
            # ищет дальше — от того, что лежит выше каталога стенда, исход не зависит
            absent = d.resolve() / "no-service" / mezo_wall.EXE_NAME
            (d / mezo_wall.ORIGIN_NAME).write_text(absent.as_posix() + "\n" + d.resolve().as_posix() + "\n",
                                                   encoding="utf-8", newline="\n")
        elif self.copies[kind]:
            mezo_stand.point_client_to(d, self.exe(kind))
        else:
            mezo_wall.write_origin(d, self.exe(kind))

    def scripts(self, kind: str) -> Path:
        """Копия scripts для базы в другом месте: рядом с ней (каталогом выше) базы нет."""
        with self._lock:
            if kind not in self._dirs:
                d = copy_scripts(self.root / f"scripts-{kind}", self.changed)
                self._point(d, kind)
                self._dirs[kind] = d
            return self._dirs[kind]

    def _next(self) -> int:
        """Очередной номер каталога случая в этом прогоне."""
        with self._lock:
            self._n += 1
            return self._n

    def home(self, kind: str, tag: str) -> tuple:
        """Копия scripts, у которой база по умолчанию — каталогом выше; база — свежая копия базы стенда."""
        top = self.root / f"{self._next():02d}-home-{tag}"
        d = top / "scripts"
        copy_scripts(d, self.changed)
        self._point(d, kind)
        db = top / "mezosync.db"
        shutil.copyfile(self.stand.db, db)
        shutil.copyfile(self.stand.body, top / "body")
        shutil.copyfile(self.stand.read, top / "read")
        return top, d, db

    def place(self, tag: str) -> Path:
        """Каталог случая: подставная служба (файлы body и read) и журнал её вызовов лежат в нём."""
        where = self.root / f"{self._next():02d}-{tag}"
        (where / "copy").mkdir(parents=True)
        shutil.copyfile(self.stand.body, where / "body")
        shutil.copyfile(self.stand.read, where / "read")
        return where

    def base(self, tag: str) -> tuple:
        """Каталог случая и база программы в нём (копия базы стенда) — база в другом месте."""
        where = self.place(tag)
        db = where / "copy" / "mezosync.db"
        shutil.copyfile(self.stand.db, db)
        return where, db

    def env(self, where: Path, **extra) -> dict:
        switch = {SWITCH_ENV: self.switch} if self.switch else {}
        return case_env(where, container=where, MEZO_IMPROVE_TEST="1", FEED_FAKE_LOG=where / "fake-log.jsonl",
                        **switch, **extra)

    def tool(self, where: Path, name: str, *args, kind: str = "real", scripts: Path | None = None, **extra_env) -> Ran:
        path = (scripts if scripts is not None else self.scripts(kind)) / name
        return run_py(path, list(args), env=self.env(where, **extra_env), cwd=where)

    def client(self, where: Path, *args, kind: str = "real", scripts: Path | None = None, **extra_env) -> Ran:
        return self.tool(where, CLIENT, *args, kind=kind, scripts=scripts, **extra_env)

    def start(self, where: Path, *args, kind: str = "real", **extra_env) -> subprocess.Popen:
        return start_py(self.scripts(kind) / CLIENT, list(args), env=self.env(where, **extra_env), cwd=where)


def fake_log(where: Path) -> list:
    log = where / "fake-log.jsonl"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def fake_requests(where: Path) -> list:
    return [c["request"] for c in fake_log(where) if c["argv"] == [WRITE_BODY]]


def replies(*items) -> str:
    """Ответы подставной службы по порядку вызовов тела feed-write: (код, вывод, поток ошибок, служебная строка)."""
    body = []
    for code, out, err, line in items:
        one = {"code": code, "out": out, "err": err}
        if line is not None:
            one["line"] = line
        body.append(one)
    return json.dumps(body, ensure_ascii=False)


def line_of(done: bool, touched: bool = False, returned: bool = False) -> dict:
    return {"done": done, "touched": touched, "mark_returned": returned}

# ═══ ПОСЕВ ══════════════════════════════════════════════════════════════════════════════════════════════════
BASIS = "основание прохода по заголовкам"
HOLD_SECONDS = 4.0      # сколько держатель держит замок записи в случаях Н4 и Н6 (предел ожидания службы — 5 с)


def stamp_of(nid: int) -> str:
    return (datetime(2026, 6, 1, 10) + timedelta(hours=nid)).strftime("%Y-%m-%d %H:%M:%S")


def note(nid: int, *, writer: str = "OMEGA", ts: str | None = None, body: str | None = None, tags: str = "[]",
         priority: str = "normal") -> tuple:
    return ("INSERT INTO messages (id, writer_role, timestamp, body_md, tags, priority) VALUES (?, ?, ?, ?, ?, ?)",
            (nid, writer, stamp_of(nid) if ts is None else ts, f"Записка {nid}" if body is None else body, tags,
             priority))


def to_me(nid: int, role: str = READER) -> tuple:
    return "INSERT INTO message_addressee (message_id, role, kind) VALUES (?, ?, 'to')", (nid, role)


def set_mark(mark: int, role: str = READER) -> tuple:
    return "UPDATE read_cursors SET last_read_id = ? WHERE reader_role = ?", (mark, role)


def snapshot(mark: int, role: str = READER) -> tuple:
    return "INSERT INTO phoenix_read_marks (role, at, read_mark, how) VALUES (?, ?, ?, 'save')", (role, SNAP_AT, mark)


def batch(token: str, last: int, acked: str | None = None, role: str = READER) -> tuple:
    return ("INSERT INTO read_batches (token, role, last_id, issued_at, shown_max, acked_at) VALUES (?, ?, ?, ?, ?, ?)",
            (token, role, last, ISSUED, last, acked))


def read_segment(nid: int, role: str = READER) -> tuple:
    return ("INSERT INTO cursor_segments (role, from_id, to_id, kind, basis, authorized, at) "
            "VALUES (?, ?, ?, 'read', 'тело показано отбором --to-me', 'self', ?)", (role, nid, nid, SNAP_AT))


def notes(*ids) -> list:
    return [note(i) for i in ids]


# Возврат: отметка 6, снимок 3, открытая выдача T1 до 6 — новый чат вернёт отметку 6 → 3 и погасит T1
RETURN_SEED = notes(*range(1, 9)) + [set_mark(6), snapshot(3), batch("T1", 6)]
VOIDED_ONE = "   погашено неподтверждённых выдач прежнего чата: 1 — их ключи отметку больше не сдвинут"
WINDOW_4_6 = "   записки #4…#6 придут снова — их читал прежний чат, этот их не видел"


def returned_line(before: int, after: int, chat: str = CHAT) -> str:
    return (f"{RETURNED} #{before} → #{after}: это новый чат роли {READER} (номер {chat[:8]}…), а прежний подтверждал "
            f"ленту после сохранения памяти ({SNAP_AT} UTC).")


def seeded(run: Run, tag: str, statements) -> tuple:
    where, db = run.base(tag)
    execute(db, statements)
    return where, db


def last_snapshot(db: Path) -> int:
    return read_rows(db, "SELECT id FROM phoenix_read_marks WHERE role = ? ORDER BY id DESC LIMIT 1", READER)[0][0]


def return_block(out: str) -> list:
    """Строки касания перед шапкой режима («📇» указателя или «⚖️ ОТБОР» отбора)."""
    got = []
    for line in out.splitlines():
        if line.startswith("📇") or line.startswith("⚖️ ОТБОР"):
            break
        got.append(line)
    return got


def no_return_lines(text: str) -> bool:
    return not any(line.startswith("↩") for line in text.splitlines())


def check_return_tables(c: Checks, db: Path, mark_id: int, chat: str = CHAT, source: str = "read-messages") -> None:
    """Таблицы после возврата 6 → 3 новым чатом с погашенной T1 — какая бы реализация ни касалась первой."""
    c.eq("chat_seen", read_rows(db, "SELECT role, chat_id, cursor_before, cursor_after, mark_id, source FROM chat_seen"),
         [(READER, chat, 6, 3, mark_id, source)])
    c.eq("read_batch_voids", read_rows(db, "SELECT token, role, chat_id, cursor_before, cursor_after, batch_last_id "
                                           "FROM read_batch_voids"), [("T1", READER, chat, 6, 3, 6)])
    c.eq("журнал возврата", read_rows(db, "SELECT actor_role, target, diff_md FROM audit_log "
                                          "WHERE action = 'read_mark_return'"),
         [(READER, f"read_cursors.{READER}", f"новый чат {chat} ({source}): отметка #6 → #3 по снимку "
                                             f"id={mark_id} ({SNAP_AT} UTC, save); погашено выдач: 1")])
    c.eq("выдача T1 погашена", read_rows(db, "SELECT acked_at IS NOT NULL FROM read_batches WHERE token = 'T1'"), [(1,)])
    c.eq("отметка прочитанного", mark_of(db), 3)


def declared(db: Path) -> list:
    return read_rows(db, "SELECT from_id, to_id FROM cursor_segments WHERE role = ? AND kind = 'declared' ORDER BY "
                         "from_id", READER)


def read_marks(db: Path) -> list:
    return read_rows(db, "SELECT from_id, to_id, basis FROM cursor_segments WHERE role = ? AND kind = 'read' ORDER BY "
                         "from_id", READER)


def client_of(scripts: Path) -> str:
    return (scripts / CLIENT).resolve().as_posix()


def db_part(db: Path) -> str:
    return f" --db {db.resolve().as_posix()}"


def check_cmd(scripts: Path, part: str, chat: str | None) -> str:
    """Команда проверки касания так, как её обязан напечатать клиент (правило Р4 — номер подставляется только
    строчными 0-9, a-z, «-» и не длиннее 64 знаков)."""
    dbq = (scripts.resolve() / "db-q.py").as_posix()
    ok = chat is not None and 1 <= len(chat) <= 64 and all(ch in "0123456789abcdefghijklmnopqrstuvwxyz-" for ch in chat)
    seen, voids = ((f"role = '{READER}' AND chat_id = '{chat}'", f"chat_id = '{chat}'") if ok
                   else (f"role = '{READER}'", f"role = '{READER}'"))
    sql = (f"SELECT 'chat_seen' AS src, cursor_before, cursor_after, first_at AS at FROM chat_seen WHERE {seen} "
           f"UNION ALL SELECT 'read_batch_voids', cursor_before, cursor_after, voided_at FROM read_batch_voids "
           f"WHERE {voids}")
    return f'python {dbq}{part} "{sql}"'


def old_index_line(nid, ts, writer, body, state, priority, urgency) -> str:
    """Строка указателя так, как её печатал прежний код Python."""
    head = next((x.strip() for x in (body or "").splitlines() if x.strip()), "")
    head = head.lstrip("#*> ").strip()
    mark = urgency.mark_for(state, priority)
    why = f"  ({state[1]})" if (not state[0] and state[1]) else ""
    return f"  #{nid} {ts[:16]} {mark} [{writer:6}] {head[:96]}{why}"


# Своя зона для Python — те же правила, что у копии службы
def bite_offset_hours(utc: datetime) -> int:
    def last_sunday(year: int, month: int) -> datetime:
        last = (datetime(year, month + 1, 1) - timedelta(days=1)) if month < 12 else datetime(year, 12, 31)
        return datetime(last.year, last.month, last.day, 1) - timedelta(days=(last.weekday() + 1) % 7)
    return 3 if last_sunday(utc.year, 3) <= utc < last_sunday(utc.year, 10) else 2


class BiteTz(tzinfo):
    def utcoffset(self, dt):
        return timedelta(hours=bite_offset_hours(dt.replace(tzinfo=None) - timedelta(hours=2)))

    def dst(self, dt):
        return timedelta(0)

    def tzname(self, dt):
        return "bite"

    def fromutc(self, dt):
        utc = dt.replace(tzinfo=None)
        return (utc + timedelta(hours=bite_offset_hours(utc))).replace(tzinfo=self)


# Срочность при «сейчас» = NOW: ожидаемое состояние каждой записки (горит, почему погашена)
def ago(hours: float) -> str:
    return (NOW - timedelta(seconds=round(hours * 3600))).strftime("%Y-%m-%d %H:%M:%S")


URGENCY_SEED = [
    note(101, ts=ago(11.9), priority="high"), note(102, ts=ago(12.0), priority="high"),
    note(103, ts=ago(12.1), priority="critical"), note(104, ts=ago(30.5), priority="high"),
    note(105, ts=ago(48.0), priority="high"), note(106, ts=ago(60.0), priority="high"),
    note(107, ts="вчера вечером", priority="high"),
    note(108, ts=ago(1), priority="high"), note(109, writer="KEEL", ts=ago(0.5), body="> #108 @OMEGA\nвзял"),
    note(110, ts=ago(1), priority="high"), note(111, writer="KEEL", ts=ago(0.5), body="#110 принято"),
    note(112, ts=ago(1), priority="high"), note(113, writer="OMEGA", ts=ago(0.5), body="#112 @OMEGA"),
    note(114, ts=ago(1), priority="high"), note(115, writer="KEEL", ts=ago(0.5), body="#114 @omega готово"),
    note(116, writer="HELM", ts=ago(1), priority="high"),
    note(123456, ts=ago(1), priority="high"), note(123457, writer="KEEL", ts=ago(0.5), body="#123456 @OMEGA"),
]
URGENCY_TABLE = {
    101: (True, None), 102: (True, None), 103: (False, "старше 12 ч (12 ч)"), 104: (False, "старше 12 ч (30 ч)"),
    105: (False, "старше 12 ч (48 ч)"), 106: (False, "старше 12 ч (2 сут)"), 107: (True, None), 108: (True, None),
    109: (False, None), 110: (True, None), 111: (False, None), 112: (True, None), 113: (False, None),
    114: (False, "отвечено в #115"), 115: (False, None), 116: (False, "своя нота"), 123456: (True, None),
    123457: (False, None),
}
URGENCY_BURNING = "   🔴 срочных СЕЙЧАС: 7 из 18 — считается на каждом чтении, порог 12 ч"


def urgency_module():
    return load_module("urgency_for_feed_read_nokey", SCRIPTS / "urgency.py")


def local_time_module():
    return load_module("local_time_for_feed_read_nokey", SCRIPTS / "local_time.py")


class Holder:
    """Чужой замок записи на базе случая: своё соединение, BEGIN IMMEDIATE и правки до отпускания."""

    def __init__(self, db: Path, statements=()):
        self.con = sqlite3.connect(str(db), isolation_level=None, timeout=10)
        self.open = True
        self.con.execute("BEGIN IMMEDIATE")
        for sql, params in statements:
            self.con.execute(sql, params)

    def release(self, commit: bool = False) -> None:
        if not self.open:
            return
        self.open = False
        try:
            self.con.execute("COMMIT" if commit else "ROLLBACK")
        finally:
            self.con.close()


def has_run(lines: list, seq) -> bool:
    """Строки seq стоят в lines подряд."""
    seq = list(seq)
    return any(lines[i:i + len(seq)] == seq for i in range(len(lines) - len(seq) + 1))


def finish_or_kill(proc: subprocess.Popen, timeout: int = 60) -> Ran | None:
    """Исход процесса; не кончился за timeout — снять его и вернуть None (случай называет это причиной провала)."""
    try:
        return finish_py(proc, timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        finish_py(proc)
        return None


def returned_count(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.startswith(RETURNED))


def solo_seconds(run: Run, tag: str, statements) -> float:
    """Сколько идёт один вызов указателя на такой же базе без замка (без номера чата): мера, успеет ли процесс дойти до
    замка, пока его держат."""
    where, db = seeded(run, tag, statements)
    started = time.monotonic()
    r = run.client(where, "--role", READER, "--index", "--db", db)
    took = time.monotonic() - started
    return took if r.code == 0 else float("inf")


def session(role: str, chat: str) -> tuple:
    return ("INSERT INTO role_sessions (role, address, noted_by, transcript_id) VALUES (?, ?, ?, ?)",
            (role, f"stand-{role.lower()}", role, chat))


def session_history(role: str, chat: str) -> tuple:
    return ("INSERT INTO role_sessions_history (role, address, noted_at, noted_by, source, transcript_id) "
            "VALUES (?, ?, ?, ?, 'self', ?)", (role, f"stand-{role.lower()}", SNAP_AT, role, chat))


def archived(nid: int) -> tuple:
    return ("INSERT INTO messages_archive (id, writer_role, timestamp, body_md, moved_by, rule) "
            "VALUES (?, 'OMEGA', ?, ?, 'KEEL', 'приёмка')", (nid, stamp_of(nid), f"Записка {nid}"))


# Стенды сверки двух реализаций касания (Н5): имя ветви → (посев, код указателя)
TOUCH_STANDS = {
    "снимка нет": (notes(*range(1, 9)) + [set_mark(6)], 0),
    "возвращать нечего": (notes(*range(1, 9)) + [set_mark(6), snapshot(6)], 0),
    "погашенные выдачи": (notes(*range(1, 9)) + [set_mark(6), snapshot(3), batch("T1", 6), batch("T2", 5),
                                                  batch("T3", 4, ACKED), batch("T4", 2)], 0),
    "чужой чат": (RETURN_SEED + [session("OMEGA", CHAT)], 0),
    "две роли": (RETURN_SEED + [session(READER, CHAT), session("OMEGA", CHAT)], 0),
    "номер только в истории": (RETURN_SEED + [session_history("OMEGA", CHAT)], 0),
    "окно в архиве": (RETURN_SEED + ["DELETE FROM messages WHERE id = 5", archived(5)], 0),
    "окна нет": (RETURN_SEED + ["DELETE FROM messages WHERE id BETWEEN 4 AND 6"], 0),
    "большое окно": (notes(*range(1, 61)) + [set_mark(60), snapshot(3)], 0),
    "роли нет среди читателей": (RETURN_SEED + [("DELETE FROM read_cursors WHERE reader_role = ?", (READER,))], 1),
}


# ═══ СЛУЧАИ ═════════════════════════════════════════════════════════════════════════════════════════════════
def case_chat_from_client(run: Run) -> tuple:
    """Н1: служба запущена с другим номером чата в среде, потом без номера; номер у клиента — заглавными и с пробелами."""
    c = Checks()
    where, db = seeded(run, "n1", RETURN_SEED)
    mark_id = last_snapshot(db)
    proxy = run.exe("real")
    first = run.client(where, "--role", READER, "--index", "--db", db, kind="fake", **{CHAT_ENV: CHAT_RAW},
                       FEED_PROXY_EXE=proxy, FEED_PROXY_CHAT=OTHER_CHAT)
    c.eq("код первого вызова", first.code, 0)
    c.eq("строк возврата в первом вызове", returned_count(first.out), 1)
    second = run.client(where, "--role", READER, "--index", "--db", db, kind="fake", **{CHAT_ENV: CHAT_RAW},
                        FEED_PROXY_EXE=proxy, FEED_PROXY_CHAT="-")
    c.eq("код второго вызова", second.code, 0)
    c.ok("второй вызов без строк «↩»", no_return_lines(second.out), second.out[:200])
    c.eq("chat_seen", read_rows(db, "SELECT role, chat_id, cursor_before, cursor_after, mark_id, source FROM chat_seen"),
         [(READER, CHAT, 6, 3, mark_id, "read-messages")])
    return c.result()


def case_body_first(run: Run) -> tuple:
    """Н2: тело коснулось первым (--index), затем обычное чтение и save-phoenix.py."""
    c = Checks()
    where, db = seeded(run, "n2", RETURN_SEED)
    mark_id = last_snapshot(db)
    chat = {CHAT_ENV: CHAT_RAW}
    first = run.client(where, "--role", READER, "--index", "--db", db, **chat)
    c.eq("код указателя", first.code, 0)
    c.eq("строки касания указателя", return_block(first.out), [returned_line(6, 3), VOIDED_ONE, WINDOW_4_6])
    second = run.client(where, "--role", READER, "--db", db, **chat)
    c.eq("код обычного чтения", second.code, 0)
    c.ok("обычное чтение без строк «↩»", no_return_lines(second.out), second.out[:300])
    third = run.tool(where, "save-phoenix.py", "--db", db, "--role", READER, "--section", "state", "--body",
                     "память HELM: раздел state стенда", **chat)
    c.eq("код save-phoenix.py", third.code, 0)
    c.ok("save-phoenix.py без строк «↩»", no_return_lines(third.out + third.err), (third.out + third.err)[:300])
    check_return_tables(c, db, mark_id)
    return c.result()


def case_memory_first(run: Run) -> tuple:
    """Н3: запись памяти коснулась первой (save-phoenix.py), затем обычное чтение и --index."""
    c = Checks()
    where, db = seeded(run, "n3", RETURN_SEED)
    mark_id = last_snapshot(db)
    chat = {CHAT_ENV: CHAT_RAW}
    first = run.tool(where, "save-phoenix.py", "--db", db, "--role", READER, "--section", "state", "--body",
                     "память HELM: раздел state стенда", **chat)
    c.eq("код save-phoenix.py", first.code, 0)
    c.eq("строк возврата в save-phoenix.py", returned_count(first.out), 1)
    second = run.client(where, "--role", READER, "--db", db, **chat)
    c.eq("код обычного чтения", second.code, 0)
    c.ok("обычное чтение без строк «↩»", no_return_lines(second.out), second.out[:300])
    third = run.client(where, "--role", READER, "--index", "--db", db, **chat)
    c.eq("код указателя", third.code, 0)
    c.ok("указатель без строк «↩»", no_return_lines(third.out), third.out[:300])
    c.ok("шапка указателя: отметка не сдвинута",
         any(line.startswith("📇") and NOTE_UNMOVED in line for line in third.out.splitlines()), third.out[:300])
    check_return_tables(c, db, mark_id, source="save-phoenix")
    return c.result()


def case_two_processes(run: Run) -> tuple:
    """Н4: два процесса одного нового чата разом под чужим замком записи."""
    c = Checks()
    solo = solo_seconds(run, "n4-solo", RETURN_SEED)
    if not c.ok(f"один вызов указателя короче {HOLD_SECONDS - 1:.0f} с (иначе процесс может не дойти до замка, "
                "пока его держат)", solo < HOLD_SECONDS - 1, round(solo, 1)):
        return c.result()
    where, db = seeded(run, "n4", RETURN_SEED)
    holder = Holder(db)
    procs = []
    try:
        procs = [run.start(where, "--role", READER, "--index", "--db", db, **{CHAT_ENV: CHAT}) for _ in range(2)]
        time.sleep(HOLD_SECONDS)
        alive = sum(1 for p in procs if p.poll() is None)
    finally:
        holder.release()
    done = [finish_or_kill(p) for p in procs]
    c.eq("процессов, ждавших замка", alive, 2)
    if not c.ok("оба процесса завершились за 60 с после отпускания замка", None not in done):
        return c.result()
    c.eq("коды", [d.code for d in done], [0, 0])
    c.eq("строк возврата на оба процесса", sum(returned_count(d.out) for d in done), 1)
    c.ok("без строки сбоя касания", not any(TOUCH_FAILED in d.out for d in done),
         " · ".join(d.out[:200] for d in done))
    c.eq("строк chat_seen", count(db, "SELECT COUNT(*) FROM chat_seen"), 1)
    c.eq("строк журнала возврата", count(db, "SELECT COUNT(*) FROM audit_log WHERE action = 'read_mark_return'"), 1)
    c.eq("отметка прочитанного", mark_of(db), 3)
    return c.result()


def case_same_lines(run: Run) -> tuple:
    """Н5: обе реализации касания на одинаковых стендах — строки и таблицы совпадают."""
    c = Checks()
    for n, (label, (statements, code)) in enumerate(TOUCH_STANDS.items(), 1):
        where, db = seeded(run, f"n5-{n}", statements)
        seed = where / "seed.db"
        shutil.copyfile(db, seed)
        chat = {CHAT_ENV: CHAT_RAW}
        body = run.client(where, "--role", READER, "--index", "--db", db, **chat)
        c.eq(f"{label}: код указателя", body.code, code)
        body_lines, body_tables = before_index(body.out), touch_tables(db)
        shutil.copyfile(seed, db)
        py = run_py(run.stand.runner, [run.scripts("real"), db, READER], env=run.env(where, **chat), cwd=where)
        c.eq(f"{label}: код касания на Python", py.code, 0)
        c.eq(f"{label}: строки", body_lines, py.out.splitlines())
        c.eq(f"{label}: таблицы", body_tables, touch_tables(db))
    return c.result()


def case_pass_under_lock(run: Run) -> tuple:
    """Н6: держатель замка поднял отметку выше показанного — проход её не понижает."""
    c = Checks()
    statements = notes(*range(1, 11))
    solo = solo_seconds(run, "n6-solo", statements)
    if not c.ok(f"один вызов указателя короче {HOLD_SECONDS - 1:.0f} с (иначе проход может не дойти до замка, "
                "пока его держат)", solo < HOLD_SECONDS - 1, round(solo, 1)):
        return c.result()
    where, db = seeded(run, "n6", statements)
    holder = Holder(db, [set_mark(15)])
    try:
        proc = run.start(where, "--role", READER, "--index", "--pass-by-index", "--basis", BASIS, "--db", db)
        time.sleep(HOLD_SECONDS)
        alive = proc.poll() is None
        holder.release(commit=True)
    finally:
        holder.release()
    r = finish_or_kill(proc)
    c.ok("проход ждал замка", alive)
    if not c.ok("проход завершился за 60 с после отпускания замка", r is not None):
        return c.result()
    lines = r.out.splitlines()
    c.eq("код", r.code, 0)
    c.ok("шапка: 10 записок из 10", any(line.startswith(f"📇 УКАЗАТЕЛЬ для {READER}: 10 записок из 10 ")
                                         for line in lines), r.out[:200])
    c.ok("«уже дальше показанного»", "⛔ Отметка прочитанного уже дальше показанного — проходить нечего." in lines,
         r.out[-300:])
    c.eq("отметка прочитанного", mark_of(db), 15)
    c.eq("объявленные отрезки", declared(db), [])
    return c.result()


def case_lock_timeout(run: Run) -> tuple:
    """Н7: замок записи держат дольше предела ожидания службы."""
    c = Checks()
    where, db = seeded(run, "n7", notes(*range(1, 6)))
    holder = Holder(db)
    try:
        proc = run.start(where, "--role", READER, "--index", "--pass-by-index", "--basis", BASIS, "--db", db)
        r = finish_or_kill(proc, timeout=40)
    finally:
        holder.release()
    if not c.ok("проход завершился за 40 с, пока замок держат", r is not None):
        return c.result()
    errs = r.err.splitlines()
    c.eq("код", r.code, 70)
    c.ok("первая строка ошибок — строка тела", bool(errs) and errs[0].startswith("тело feed-write: "), errs[:1])
    c.ok("«проход заголовками НЕ записан»", PASS_70_NOTE in errs, r.err[-300:])
    c.eq("отметка прочитанного", mark_of(db), 0)
    c.eq("объявленные отрезки", declared(db), [])
    return c.result()


def case_wake_returned(run: Run) -> tuple:
    """Н8: --wake с возвратом."""
    c = Checks()
    where, db = seeded(run, "n8", RETURN_SEED)
    r = run.client(where, "--role", READER, "--wake", "--db", db, **{CHAT_ENV: CHAT})
    lines = r.out.splitlines()
    c.eq("код", r.code, 0)
    c.eq("строк возврата", returned_count(r.out), 1)
    c.ok("шапка указателя называет возврат", any(line.startswith("📇") and NOTE_RETURNED in line for line in lines),
         [line for line in lines if line.startswith("📇")])
    c.ok("рамка называет возврат", has_run(lines, FRAME_RETURNED), r.out[-500:])
    return c.result()


def case_wake_unknown(run: Run) -> tuple:
    """Н9: первая половина обзора записала и не ответила служебной строкой."""
    c = Checks()
    where, db = run.base("n9")
    r = run.client(where, "--role", READER, "--wake", "--db", db, kind="fake", **{CHAT_ENV: CHAT},
                   FEED_FAKE_REPLIES=replies((0, returned_line(6, 3) + "\n", "", None),
                                             (0, "📇 указатель подставной службы\n", "", line_of(True))))
    errs, lines = r.err.splitlines(), r.out.splitlines()
    c.eq("код", r.code, 6)
    c.ok("строка половины", f"⛔ половина обзора «{TO_ME_HALF}» завершилась кодом 6 — обзор продолжается; код процесса — "
                            "первый такой код по порядку половин" in errs, r.err[:300])
    c.ok("итоговая строка", f"⛔ обзор завершается кодом 6 — первым по порядку половин: «{TO_ME_HALF}» — код 6" in errs,
         r.err[-300:])
    c.eq("строк с командой проверки", sum(1 for line in errs if line.startswith(CHECK_PREFIX)), 1)
    c.ok("рамка: исход половины неизвестен",
         f"  ⚖️ ЭТО ОБЗОР, А НЕ ЧТЕНИЕ ЛЕНТЫ. Исход половины «{TO_ME_HALF}» неизвестен:" in lines, r.out[-400:])
    c.ok("рамка без «НЕ двинута»", "НЕ двинута" not in r.out, r.out[-400:])
    return c.result()


def case_wake_6_and_70(run: Run) -> tuple:
    """Н10: половины обзора с кодами 6 и 70."""
    c = Checks()
    where, db = run.base("n10")
    r = run.client(where, "--role", READER, "--wake", "--db", db, kind="fake",
                   FEED_FAKE_REPLIES=replies((0, "", "", None), (70, "", "тело feed-write: сбой\n", line_of(False))))
    c.eq("код", r.code, 6)
    c.ok("итоговая строка называет обе половины",
         f"⛔ обзор завершается кодом 6 — первым по порядку половин: «{TO_ME_HALF}» — код 6; «{INDEX_HALF}» — код 70"
         in r.err.splitlines(), r.err[-400:])
    return c.result()


def case_wake_swallowed(run: Run) -> tuple:
    """Н11: половины обзора с кодами 1 и 2 проглочены."""
    c = Checks()
    where, db = run.base("n11")
    r = run.client(where, "--role", READER, "--wake", "--db", db, kind="fake",
                   FEED_FAKE_REPLIES=replies((1, "", "ERR: подставной отказ\n", line_of(True)),
                                             (2, "", "", line_of(True))))
    lines = r.out.splitlines()
    c.eq("код", r.code, 0)
    for code in (1, 2):
        c.ok(f"строка о коде {code}", f"⚠️ эта половина обзора завершилась кодом {code} — вторая половина всё равно "
                                     "будет показана" in lines, r.out[-400:])
    c.ok("без итоговой строки «обзор завершается»", "⛔ обзор завершается" not in r.err, r.err[-300:])
    return c.result()


def case_foreign_nonce(run: Run) -> tuple:
    """Н12: последняя строка вывода той же формы с чужим nonce."""
    c = Checks()
    where, db = run.base("n12")
    foreign = json.dumps({"nonce": "0" * 32, "cmd": "read-index", "done": True, "touched": False,
                          "mark_returned": False})
    out = "📇 указатель подставной службы\n" + foreign + "\n"
    r = run.client(where, "--role", READER, "--index", "--db", db, kind="fake",
                   FEED_FAKE_REPLIES=replies((0, out, "", None)))
    c.eq("код", r.code, 6)
    c.eq("вывод как есть", r.out, out)
    return c.result()


def case_shaped_line_in_body(run: Run) -> tuple:
    """Н13: строка той же формы в середине тела записки."""
    c = Checks()
    shaped = json.dumps({"nonce": "f" * 32, "cmd": "read-to-me", "done": True, "touched": False,
                         "mark_returned": False})
    where, db = seeded(run, "n13", [note(1, body=f"Записка с образцом строки\n{shaped}\nконец"), to_me(1)])
    r = run.client(where, "--role", READER, "--to-me", "--db", db)
    c.eq("код", r.code, 0)
    c.ok("строка той же формы напечатана как есть", shaped in r.out.splitlines(), r.out[:400])
    return c.result()


def case_fail_before_commit(run: Run) -> tuple:
    """Н14: сбой касания до фиксации."""
    c = Checks()
    where, db = seeded(run, "n14", RETURN_SEED)
    r = run.client(where, "--role", READER, "--index", "--db", db, kind="copy",
                   **{CHAT_ENV: CHAT, FAIL_ENV: "touch-before-commit"})
    lines = r.out.splitlines()
    c.eq("код", r.code, 0)
    c.eq("первая строка", lines[:1], [FAIL_LINE.format(point="touch-before-commit")])
    c.eq("строк возврата", returned_count(r.out), 0)
    c.eq("строк chat_seen", count(db, "SELECT COUNT(*) FROM chat_seen"), 0)
    c.eq("отметка прочитанного", mark_of(db), 6)
    c.eq("выдача T1 открыта", read_rows(db, "SELECT acked_at IS NULL FROM read_batches WHERE token = 'T1'"), [(1,)])
    c.eq("строк read_batch_voids", count(db, "SELECT COUNT(*) FROM read_batch_voids"), 0)
    return c.result()


def case_to_me_fail_after_touch(run: Run) -> tuple:
    """Н15: --to-me, сбой после касания до отметок «тело показано»."""
    c = Checks()
    where, db = seeded(run, "n15", RETURN_SEED + [to_me(4), to_me(5)])
    r = run.client(where, "--role", READER, "--to-me", "--db", db, kind="copy",
                   **{CHAT_ENV: CHAT, FAIL_ENV: "to-me-before-marks"})
    errs = r.err.splitlines()
    c.eq("код", r.code, 70)
    c.eq("строк возврата", returned_count(r.out), 1)
    c.ok("«касание записано»", TOUCHED_NOTE in errs, r.err[-400:])
    c.ok("«отметки НЕ записаны»", TO_ME_70_NOTE in errs, r.err[-400:])
    c.ok("команда проверки касания", any(line.startswith(CHECK_PREFIX) for line in errs), r.err[-400:])
    c.eq("строк chat_seen", count(db, "SELECT COUNT(*) FROM chat_seen"), 1)
    c.eq("отметки «тело показано»", read_marks(db), [])
    again = run.client(where, "--role", READER, "--to-me", "--db", db, kind="copy", **{CHAT_ENV: CHAT})
    c.eq("код второго вызова", again.code, 0)
    c.ok("второй вызов без строк «↩»", no_return_lines(again.out), again.out[:300])
    return c.result()


def case_pass_fail_after_touch(run: Run) -> tuple:
    """Н16: --pass-by-index, сбой после касания до транзакции прохода."""
    c = Checks()
    where, db = seeded(run, "n16", RETURN_SEED)
    r = run.client(where, "--role", READER, "--index", "--pass-by-index", "--basis", BASIS, "--db", db, kind="copy",
                   **{CHAT_ENV: CHAT, FAIL_ENV: "pass-before-lock"})
    errs = r.err.splitlines()
    c.eq("код", r.code, 70)
    c.eq("строк возврата", returned_count(r.out), 1)
    c.ok("«проход НЕ записан»", PASS_70_NOTE in errs, r.err[-400:])
    c.ok("«касание записано»", TOUCHED_NOTE in errs, r.err[-400:])
    c.eq("отметка прочитанного", mark_of(db), 3)
    c.eq("объявленные отрезки", declared(db), [])
    c.eq("строк chat_seen", count(db, "SELECT COUNT(*) FROM chat_seen"), 1)
    return c.result()


def case_wake_fail_after_commit(run: Run) -> tuple:
    """Н17: --wake, сбой касания после фиксации (строки окна)."""
    c = Checks()
    where, db = seeded(run, "n17", RETURN_SEED)
    r = run.client(where, "--role", READER, "--wake", "--db", db, kind="copy",
                   **{CHAT_ENV: CHAT, FAIL_ENV: "touch-window"})
    lines = r.out.splitlines()
    c.eq("код", r.code, 0)
    c.ok("строка «ЗАПИСАН»", WRITTEN_LINE in lines, r.out[:400])
    c.ok("без «НЕ выполнилась»", TOUCH_FAILED not in r.out, r.out[:400])
    c.ok("шапка указателя называет возврат", any(line.startswith("📇") and NOTE_RETURNED in line for line in lines),
         [line for line in lines if line.startswith("📇")])
    c.ok("рамка называет возврат", has_run(lines, FRAME_RETURNED), r.out[-500:])
    c.eq("строк chat_seen", count(db, "SELECT COUNT(*) FROM chat_seen"), 1)
    c.eq("отметка прочитанного", mark_of(db), 3)
    return c.result()


def case_urgency(run: Run) -> tuple:
    """Н18: срочность при одном «сейчас» — таблица ожиданий, urgency.py и тело."""
    c = Checks()
    where, db = seeded(run, "n18", URGENCY_SEED)
    r = run.client(where, "--role", READER, "--index", "--db", db, kind="copy", **{NOW_ENV: NOW_TEXT})
    c.eq("код", r.code, 0)
    urgency = urgency_module()
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        rows = con.execute("SELECT id, writer_role, timestamp, body_md, tags, priority FROM messages WHERE id > 0 "
                           "ORDER BY timestamp ASC, id ASC").fetchall()
        states = urgency.annotate(con, rows, now=NOW, reader=READER)
    finally:
        con.close()
    c.eq("состояния urgency.py", states, URGENCY_TABLE)
    want = [old_index_line(row[0], row[2], row[1], row[3], states[row[0]], row[5], urgency) for row in rows]
    lines = r.out.splitlines()
    c.eq("строки указателя", [line for line in lines if line.startswith("  #")], want)
    c.ok("строка срочных", URGENCY_BURNING in lines, [line for line in lines if "срочных" in line])
    return c.result()


def case_head_code_points(run: Run) -> tuple:
    """Н19: заголовок указателя — 96 кодовых точек."""
    c = Checks()
    # Обе стороны границы: 96 знаков ровно — печатается целиком, 97 и 131 — режется; знак вне основной плоскости — один
    bodies = {1: "Заголовок 🔴" + "x" * 120, 2: "Заголовок 🔴" + "x" * 85, 3: "Заголовок 🔴" + "x" * 86}
    c.eq("длины заголовков в знаках", [len(body) for body in bodies.values()], [131, 96, 97])
    where, db = seeded(run, "n19", [note(nid, body=body) for nid, body in bodies.items()])
    r = run.client(where, "--role", READER, "--index", "--db", db)
    c.eq("код", r.code, 0)
    urgency = urgency_module()
    want = [old_index_line(nid, stamp_of(nid), "OMEGA", body, (False, None), "normal", urgency)
            for nid, body in bodies.items()]
    c.eq("строки указателя", [line for line in r.out.splitlines() if line.startswith("  #")], want)
    return c.result()


def case_local_time(run: Run) -> tuple:
    """Н20: местное время в шапках --to-me по дате записки; номер чата в погашенных выдачах."""
    c = Checks()
    statements = notes(*range(1, 7)) + [note(7, ts=JULY_TS), note(8, ts=DEC_TS), to_me(7), to_me(8), set_mark(6),
                                        snapshot(3), batch("T1", 6)]
    where, db = seeded(run, "n20", statements)
    r = run.client(where, "--role", READER, "--to-me", "--db", db, kind="copy",
                   **{CHAT_ENV: CHAT_RAW, NOW_ENV: NOW_TEXT, ZONE_ENV: "bite"})
    lines = r.out.splitlines()
    c.eq("код", r.code, 0)
    c.eq("шапка июльской записки", [line for line in lines if line.startswith("--- #7 ")],
         [f"--- #7 [OMEGA] {JULY_SHOWN} "])
    c.eq("шапка декабрьской записки", [line for line in lines if line.startswith("--- #8 ")],
         [f"--- #8 [OMEGA] {DEC_SHOWN} "])
    local_time = local_time_module()
    c.eq("local_time.utc_to_local, июль", local_time.utc_to_local(JULY_TS, tz=BiteTz()), JULY_SHOWN)
    c.eq("local_time.utc_to_local, декабрь", local_time.utc_to_local(DEC_TS, tz=BiteTz()), DEC_SHOWN)
    c.eq("строки касания", return_block(r.out), [returned_line(6, 3), VOIDED_ONE, WINDOW_4_6])
    c.eq("номер чата в chat_seen и read_batch_voids",
         read_rows(db, "SELECT chat_id FROM chat_seen") + read_rows(db, "SELECT chat_id FROM read_batch_voids"),
         [(CHAT,), (CHAT,)])
    return c.result()


def unknown_with_chat(run: Run, tag: str, chat: str, *, home: bool = False) -> tuple:
    """Указатель через подставную службу, ответ без служебной строки: (вывод, ожидаемая команда проверки)."""
    if home:
        where, scripts, db = run.home("fake", tag)
        r = run.tool(where, CLIENT, "--role", READER, "--index", scripts=scripts, **{CHAT_ENV: chat},
                     FEED_FAKE_REPLIES=replies((0, "", "", None)))
        part = ""
    else:
        where, db = run.base(tag)
        scripts = run.scripts("fake")
        r = run.client(where, "--role", READER, "--index", "--db", db, kind="fake", **{CHAT_ENV: chat},
                       FEED_FAKE_REPLIES=replies((0, "", "", None)))
        part = db_part(db)
    return r, CHECK_PREFIX + check_cmd(scripts, part, chat.strip().lower())


def case_check_elsewhere(run: Run) -> tuple:
    """Н21: команда проверки касания — база в другом месте."""
    c = Checks()
    r, want = unknown_with_chat(run, "n21", CHAT)
    c.eq("код", r.code, 6)
    c.ok("команда проверки", want in r.err.splitlines(), r.err[-500:])
    return c.result()


def case_check_default(run: Run) -> tuple:
    """Н22: команда проверки касания — база по умолчанию (рядом с каталогом скриптов)."""
    c = Checks()
    r, want = unknown_with_chat(run, "n22", CHAT, home=True)
    c.eq("код", r.code, 6)
    c.ok("команда проверки без --db", want in r.err.splitlines(), r.err[-500:])
    return c.result()


def case_check_64(run: Run) -> tuple:
    """Н23: номер чата из 64 знаков подставлен."""
    c = Checks()
    chat = ("0123456789abcdef-" * 4)[:64]
    r, want = unknown_with_chat(run, "n23", chat)
    c.eq("код", r.code, 6)
    c.ok("команда проверки с номером", want in r.err.splitlines(), r.err[-500:])
    c.ok("без строки о необычном номере", ODD_CHAT_NOTE not in r.err.splitlines(), r.err[-300:])
    return c.result()


def case_check_odd(run: Run) -> tuple:
    """Н24: номер из 65 знаков и номер с кавычкой не подставлены."""
    c = Checks()
    for n, chat in enumerate(("a" * 65, "abc'def"), 1):
        r, want = unknown_with_chat(run, f"n24-{n}", chat)
        c.eq(f"номер {n}: код", r.code, 6)
        c.ok(f"номер {n}: команда по одной роли и строка о необычном номере",
             has_run(r.err.splitlines(), [want, ODD_CHAT_NOTE]), r.err[-500:])
    return c.result()


def unknown_words(run: Run, tag: str, *mode) -> tuple:
    where, db = run.base(tag)
    r = run.client(where, "--role", READER, *mode, "--db", db, kind="fake",
                   FEED_FAKE_REPLIES=replies((0, "", "", None)))
    return r, f"python {client_of(run.scripts('fake'))} --role {READER}", db_part(db)


def case_words_to_me(run: Run) -> tuple:
    """Н25: исход неизвестен — слова --to-me."""
    c = Checks()
    r, base, part = unknown_words(run, "n25", "--to-me")
    errs = r.err.splitlines()
    c.eq("код", r.code, 6)
    c.ok("слова", f"⛔ исход неизвестен — отметки «тело показано» могли записаться. Повтори отбор: {base} --to-me{part}"
         in errs, r.err[-400:])
    c.ok("ответ службы", "   служба: код 0; ответ: пусто" in errs, r.err[-200:])
    return c.result()


def case_words_pass(run: Run) -> tuple:
    """Н26: исход неизвестен — слова прохода."""
    c = Checks()
    r, base, part = unknown_words(run, "n26", "--index", "--pass-by-index", "--basis", BASIS)
    errs = r.err.splitlines()
    c.eq("код", r.code, 6)
    c.ok("слова", f"⛔ исход неизвестен — проход заголовками мог записаться. Проход НЕ повторяй: посмотри указатель "
                  f"{base} --index{part} — если он начинается выше верхней показанной записки, проход записан." in errs,
         r.err[-400:])
    c.ok("ответ службы", "   служба: код 0; ответ: пусто" in errs, r.err[-200:])
    return c.result()


def case_words_index(run: Run) -> tuple:
    """Н27: исход неизвестен — слова указателя."""
    c = Checks()
    r, base, part = unknown_words(run, "n27", "--index")
    errs = r.err.splitlines()
    c.eq("код", r.code, 6)
    c.ok("слова", f"⛔ исход неизвестен — указатель ничего не записывает, повтори его: {base} --index{part}" in errs,
         r.err[-400:])
    c.ok("ответ службы", "   служба: код 0; ответ: пусто" in errs, r.err[-200:])
    return c.result()


def case_no_service(run: Run) -> tuple:
    """Н28: службы нет — код 69, база побайтно та же."""
    c = Checks()
    where, db = run.base("n28")
    before = db.read_bytes()
    for label, mode in (("--to-me", ["--to-me"]), ("--index", ["--index"]),
                        ("--pass-by-index", ["--index", "--pass-by-index", "--basis", BASIS])):
        r = run.client(where, "--role", READER, *mode, "--db", db, kind="none")
        c.eq(f"{label}: код", r.code, 69)
        c.ok(f"{label}: причина", r.err.startswith(NO_SERVICE_START), r.err[:200])
    c.ok("база побайтно та же", db.read_bytes() == before)
    return c.result()


def case_old_service(run: Run) -> tuple:
    """Н29: служба прежнего выпуска — код 64 как есть."""
    c = Checks()
    where, db = run.base("n29")
    err = "служба прежнего выпуска: подкоманды read-index нет\n"
    r = run.client(where, "--role", READER, "--index", "--db", db, kind="fake",
                   FEED_FAKE_REPLIES=replies((64, "", err, None)))
    c.eq("код", r.code, 64)
    c.eq("поток ошибок как есть", r.err, err)
    return c.result()


def case_request(run: Run) -> tuple:
    """Н30: запрос клиента службе; --limit 0 отклоняется до вызова службы."""
    c = Checks()
    where, db = run.base("n30")
    scripts = run.scripts("fake")
    reply = replies((0, "", "", line_of(True)), (0, "", "", line_of(True)))
    index = run.client(where, "--role", "helm", "--index", "--db", db, kind="fake", **{CHAT_ENV: CHAT},
                       FEED_FAKE_REPLIES=reply)
    to_me = run.client(where, "--role", READER, "--to-me", "--db", db, kind="fake", **{CHAT_ENV: CHAT},
                       FEED_FAKE_REPLIES=reply)
    c.eq("коды", [index.code, to_me.code], [0, 0])
    requests = fake_requests(where)
    if not c.eq("вызовов тела", len(requests), 2):
        return c.result()
    common = {"cmd", "db", "role", "role_arg", "chat", "register", "all", "tag", "limit", "client", "reader_script",
              "db_option", "dbq", "mark_returned", "nonce"}
    here = scripts.resolve()
    same = {"chat": CHAT, "register": False, "all": False, "tag": None, "client": client_of(scripts),
            "reader_script": (here / CLIENT).as_posix(), "db_option": db_part(db), "dbq": (here / "db-q.py").as_posix(),
            "mark_returned": False}
    first, second = requests
    c.eq("ключи запроса указателя", sorted(first), sorted(common | {"to_me", "pass", "basis"}))
    c.eq("поля запроса указателя", {k: first.get(k) for k in [*same, "cmd", "role", "role_arg", "limit", "to_me",
                                                                 "pass", "basis"]},
         {**same, "cmd": "read-index", "role": READER, "role_arg": "helm", "limit": "-1", "to_me": False,
          "pass": False, "basis": None})
    c.eq("ключи запроса отбора", sorted(second), sorted(common | {"reminder"}))
    c.eq("поля запроса отбора", {k: second.get(k) for k in [*same, "cmd", "role", "role_arg", "limit"]},
         {**same, "cmd": "read-to-me", "role": READER, "role_arg": READER, "limit": "50"})
    c.ok("напоминание — список строк", isinstance(second.get("reminder"), list)
         and all(isinstance(x, str) for x in second.get("reminder") or []), second.get("reminder"))
    for label, req in (("указателя", first), ("отбора", second)):
        c.ok(f"база запроса {label}", Path(str(req.get("db"))).resolve() == db.resolve(), req.get("db"))
        nonce = str(req.get("nonce"))
        c.ok(f"nonce запроса {label}", len(nonce) == 32 and all(ch in "0123456789abcdef" for ch in nonce), nonce)
    zero = run.client(where, "--role", READER, "--index", "--limit", "0", "--db", db, kind="fake",
                      FEED_FAKE_REPLIES=reply)
    c.eq("--limit 0: код", zero.code, 2)
    c.eq("--limit 0: вызовов тела всего", len(fake_requests(where)), 2)
    return c.result()


def case_index_tag_limit(run: Run) -> tuple:
    """Н31: --index --tag --limit с обрезом."""
    c = Checks()
    tagged = '["T-A"]'
    where, db = seeded(run, "n31", [note(i, tags=tagged if i % 2 == 0 else "[]") for i in range(1, 9)])
    r = run.client(where, "--role", READER, "--index", "--tag", "T-A", "--limit", "2", "--db", db)
    lines = r.out.splitlines()
    c.eq("код", r.code, 0)
    c.ok("шапка: 2 из 4", any(line.startswith(f"📇 УКАЗАТЕЛЬ для {READER}: 2 записок из 4 ") for line in lines),
         r.out[:200])
    c.ok("строки обреза", has_run(lines, [
        "   🔴 ПОКАЗАНЫ НЕ ВСЕ: обрезано на --limit 2, за краем ещё 2 записок.",
        "   👉 весь указатель сразу: тот же вызов БЕЗ --limit (или --limit 4). Заголовки дёшевы — в 30–46 раз дешевле "
        "тел."]), r.out[:500])
    c.eq("показанные записки", index_ids(r.out), [2, 4])
    c.ok("срочность по показанным", "   🔴 срочных СЕЙЧАС: 0 из 2 ПОКАЗАННЫХ (за краем ещё 2 — о них эта строка не "
                                   "говорит НИЧЕГО) — считается на каждом чтении, порог 12 ч" in lines, r.out[-500:])
    return c.result()


def case_to_me_tag_limit(run: Run) -> tuple:
    """Н32: --index --to-me --tag --limit и --to-me --tag --limit."""
    c = Checks()
    tagged = '["T-A"]'
    statements = [note(i, tags=tagged if i in (2, 4) else "[]") for i in range(1, 7)] + [to_me(1), to_me(2), to_me(4)]
    where, db = seeded(run, "n32", statements)
    index = run.client(where, "--role", READER, "--index", "--to-me", "--tag", "T-A", "--limit", "1", "--db", db)
    lines = index.out.splitlines()
    c.eq("указатель: код", index.code, 0)
    c.ok("указатель: шапка 1 из 2",
         any(line.startswith(f"📇 УКАЗАТЕЛЬ для {READER}: 1 записок из 2 ") for line in lines), index.out[:200])
    c.ok("указатель: строка обреза", "   🔴 ПОКАЗАНЫ НЕ ВСЕ: обрезано на --limit 1, за краем ещё 1 записок." in lines,
         index.out[:400])
    bodies = run.client(where, "--role", READER, "--to-me", "--tag", "T-A", "--limit", "1", "--db", db)
    c.eq("отбор: код", bodies.code, 0)
    c.eq("отбор: показанные записки", shown_ids(bodies.out), [2])
    return c.result()


def case_chronology(run: Run) -> tuple:
    """Н33: сломанная хронология в --to-me."""
    c = Checks()
    where, db = seeded(run, "n33", notes(1, 2, 3, 4) + [note(5, ts="2026-06-01 13:30:00"), note(6), to_me(6)])
    r = run.client(where, "--role", READER, "--to-me", "--db", db)
    c.eq("код", r.code, 0)
    c.ok("строка о хронологии", any(line.startswith("⚠️  ВНИМАНИЕ: хронология id сломана (1 разрывов)")
                                    for line in r.out.splitlines()), r.out[:400])
    return c.result()


def case_to_me_empty_unread(run: Run) -> tuple:
    """Н34: пустой --to-me при непрочитанных."""
    c = Checks()
    where, db = seeded(run, "n34", notes(1, 2, 3))
    r = run.client(where, "--role", READER, "--to-me", "--db", db)
    c.eq("код", r.code, 0)
    c.ok("строки пустого отбора", has_run(r.out.splitlines(), [
        f"[{READER}] Обращённого ЛИЧНО к тебе среди непрочитанных НЕТ (cursor=0)",
        "   ⚠️ В ЛЕНТЕ непрочитанных: 3 — лента не дочитана: копии, объявления всем и заголовки остального "
        "покажет обычное чтение.",
        f"   👉 читать: python {client_of(run.scripts('real'))} --role {READER}"]), r.out[-500:])
    return c.result()


def case_to_me_empty_head(run: Run) -> tuple:
    """Н35: пустой --to-me у головы ленты."""
    c = Checks()
    where, db = seeded(run, "n35", notes(1, 2, 3) + [set_mark(3)])
    r = run.client(where, "--role", READER, "--to-me", "--db", db)
    c.eq("код", r.code, 0)
    c.ok("строки пустого отбора", has_run(r.out.splitlines(), [
        f"[{READER}] Обращённого ЛИЧНО к тебе среди непрочитанных НЕТ (cursor=3)",
        "   ✅ И в самой ленте непрочитанного нет — отметка прочитанного у головы."]), plain(r.out[-500:]))
    return c.result()


def case_basis_11(run: Run) -> tuple:
    """Н36: основание из 11 кодовых точек (одна вне основной плоскости) — отказ."""
    c = Checks()
    where, db = seeded(run, "n36", notes(*range(1, 6)))
    r = run.client(where, "--role", READER, "--index", "--pass-by-index", "--basis", "основание 🔴", "--db", db)
    c.eq("код", r.code, 2)
    c.ok("отказ", "⛔ --pass-by-index ОТКЛОНЁН: нужен --basis «чем обосновано» (не короче 12 знаков)."
         in r.out.splitlines(), r.out[-400:])
    c.eq("отметка прочитанного", mark_of(db), 0)
    c.eq("объявленные отрезки", declared(db), [])
    return c.result()


def case_basis_12(run: Run) -> tuple:
    """Н37: основание из 12 знаков, --pass-by-index без --index — проход записан."""
    c = Checks()
    where, db = seeded(run, "n37", notes(*range(1, 6)))
    r = run.client(where, "--role", READER, "--pass-by-index", "--basis", "основание 12", "--db", db)
    lines = r.out.splitlines()
    c.eq("код", r.code, 0)
    c.ok("строки прохода", has_run(lines, ["📄 ПРОЙДЕНО УКАЗАТЕЛЕМ: [1..5] — 5 записок. Отметка прочитанного 0 → 5.",
                                           "   основание: основание 12"]), r.out[-500:])
    c.eq("объявленные отрезки", read_rows(db, "SELECT from_id, to_id, authorized FROM cursor_segments WHERE role = ? "
                                              "AND kind = 'declared'", READER), [(1, 5, PASS_AUTHORIZED)])
    c.eq("отметка прочитанного", mark_of(db), 5)
    return c.result()


def case_pass_around_read(run: Run) -> tuple:
    """Н38: проход вокруг прочитанных телами записок; известная неточность «-1 записок»."""
    c = Checks()
    where, db = seeded(run, "n38", notes(*range(1, 6)) + [to_me(2), read_segment(2), read_segment(3)])
    r = run.client(where, "--role", READER, "--index", "--pass-by-index", "--basis", BASIS, "--db", db)
    lines = r.out.splitlines()
    c.eq("код", r.code, 0)
    c.ok("отрезок разрезан на 2 части", any("Прочитаны ТЕЛАМИ ранее (отбор --to-me): 2 " in line and "(2 шт.)" in line
                                            for line in lines), plain(r.out[-600:]))
    c.ok("«Среди них -1 записок»", any(line.startswith("   ⚠️ Среди них -1 записок") for line in lines),
         plain(r.out[-600:]))
    c.eq("объявленные отрезки", declared(db), [(1, 1), (4, 5)])
    return c.result()


def case_unknown_role(run: Run) -> tuple:
    """Н39: роль без строки отметки прочитанного — код 1, роль не заведена."""
    c = Checks()
    where, db = seeded(run, "n39", notes(1, 2))
    known = ", ".join(role for (role,) in read_rows(db, "SELECT reader_role FROM read_cursors ORDER BY reader_role"))
    r = run.client(where, "--role", "TILLER", "--index", "--db", db)
    c.eq("код", r.code, 1)
    c.ok("строка отказа", f"ERR: роли TILLER нет среди читателей (есть: {known}).\n     Новая роль? Заведи явно: "
                          "--register. Опечатка? Поправь --role." in r.err, r.err[:300])
    c.eq("строк TILLER в read_cursors", count(db, "SELECT COUNT(*) FROM read_cursors WHERE reader_role = 'TILLER'"), 0)
    return c.result()


def case_register_no_touch(run: Run) -> tuple:
    """Н40: --index --register — касания нет."""
    c = Checks()
    where, db = seeded(run, "n40", RETURN_SEED)
    r = run.client(where, "--role", READER, "--index", "--register", "--db", db, **{CHAT_ENV: CHAT})
    c.eq("код", r.code, 0)
    c.ok("без строк «↩»", no_return_lines(r.out), r.out[:300])
    c.eq("строк chat_seen", count(db, "SELECT COUNT(*) FROM chat_seen"), 0)
    c.eq("отметка прочитанного", mark_of(db), 6)
    return c.result()


def case_to_me_all(run: Run) -> tuple:
    """Н41: --all снят у клиента; клиент прежнего выпуска шлёт all=true — служба показывает, отметок не пишет."""
    c = Checks()
    where, db = seeded(run, "n41", notes(1, 2, 3) + [to_me(2)])
    r = run.client(where, "--role", READER, "--to-me", "--all", "--db", db)
    c.eq("код клиента", r.code, 2)
    c.ok("отказ клиента", r.out.startswith("⛔ --all снят: "), r.out[:300])
    request = {"cmd": "read-to-me", "db": str(db), "role": READER, "role_arg": READER, "chat": None, "register": False,
               "all": True, "tag": None, "limit": "50", "client": "read-messages.py", "reader_script": None,
               "db_option": None, "dbq": None, "mark_returned": False, "nonce": "0", "reminder": []}
    path = where / "request.json"
    path.write_text(json.dumps(request), encoding="utf-8")
    done = subprocess.run([str(run.exe("real")), "body", WRITE_BODY, "--request", str(path)], capture_output=True,
                          env=run.env(where), stdin=subprocess.DEVNULL, timeout=60)
    out = done.stdout.decode("utf-8", errors="replace")
    c.eq("код службы на all=true", done.returncode, 0)
    c.ok("строка разведки", "[--all] разведка без отметки прочитанного: 1 нот, токен не выдан" in out.splitlines(),
         out[-300:])
    c.eq("отметки «тело показано»", read_marks(db), [])
    return c.result()


def case_to_me_twice(run: Run) -> tuple:
    """Н42: --to-me дважды — второй раз новых отметок 0."""
    c = Checks()
    where, db = seeded(run, "n42", notes(1, 2, 3) + [to_me(1), to_me(2)])
    written = ("📝 ЗАПИСАНО: тела показаны — записок 2, новых отметок {n}. Отметка прочитанного НЕ двинута.")
    for n in (2, 0):
        r = run.client(where, "--role", READER, "--to-me", "--db", db)
        c.eq(f"код (новых {n})", r.code, 0)
        c.ok(f"строка записи: новых отметок {n}", written.format(n=n) in r.out.splitlines(), r.out[-300:])
    return c.result()


# ═══ ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════════════
@dataclass
class Part:
    """Случай и служба, которая ему нужна: real — настоящая (в контроле и в прогоне поломки службы — копия с
    правками приёмки), copy — копия с правками приёмки, fake — подставная, none — никакой."""
    case: str
    kind: str
    func: object


PARTS = [
    Part("Н1", "real", case_chat_from_client), Part("Н2", "real", case_body_first),
    Part("Н3", "real", case_memory_first), Part("Н4", "real", case_two_processes), Part("Н5", "real", case_same_lines),
    Part("Н6", "real", case_pass_under_lock), Part("Н7", "real", case_lock_timeout),
    Part("Н8", "real", case_wake_returned), Part("Н9", "fake", case_wake_unknown), Part("Н10", "fake", case_wake_6_and_70),
    Part("Н11", "fake", case_wake_swallowed), Part("Н12", "fake", case_foreign_nonce),
    Part("Н13", "real", case_shaped_line_in_body), Part("Н14", "copy", case_fail_before_commit),
    Part("Н15", "copy", case_to_me_fail_after_touch), Part("Н16", "copy", case_pass_fail_after_touch),
    Part("Н17", "copy", case_wake_fail_after_commit), Part("Н18", "copy", case_urgency),
    Part("Н19", "real", case_head_code_points), Part("Н20", "copy", case_local_time),
    Part("Н21", "fake", case_check_elsewhere), Part("Н22", "fake", case_check_default), Part("Н23", "fake", case_check_64),
    Part("Н24", "fake", case_check_odd), Part("Н25", "fake", case_words_to_me), Part("Н26", "fake", case_words_pass),
    Part("Н27", "fake", case_words_index), Part("Н28", "none", case_no_service), Part("Н29", "fake", case_old_service),
    Part("Н30", "fake", case_request), Part("Н31", "real", case_index_tag_limit), Part("Н32", "real", case_to_me_tag_limit),
    Part("Н33", "real", case_chronology), Part("Н34", "real", case_to_me_empty_unread),
    Part("Н35", "real", case_to_me_empty_head), Part("Н36", "real", case_basis_11), Part("Н37", "real", case_basis_12),
    Part("Н38", "real", case_pass_around_read), Part("Н39", "real", case_unknown_role),
    Part("Н40", "real", case_register_no_touch), Part("Н41", "real", case_to_me_all),
    Part("Н42", "real", case_to_me_twice),
]
SERVICE_KINDS = ("real", "copy")
# Случаи, которые в каждом прогоне ждут замка записи по несколько секунд (Н4 и Н6 — пока держатель держит замок
# HOLD_SECONDS, Н7 — предел ожидания службы). Они идут в своих потоках рядом с остальными: ожидания перестают
# складываться, а сам случай не меняется — у каждого свой каталог и своя база.
WAITING_CASES = ("Н4", "Н6", "Н7")


def run_part(part: Part, run: Run) -> tuple:
    """(исход «pass» · «fail», подробность)."""
    try:
        ok, detail = part.func(run)
    except mezo_stand.BrokenServiceRefused as e:
        # копию службы не удалось подставить клиенту: мерить нечем, это не провал случая
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {plain(str(e))[:300]}. Это не «провал» и не «принята».")
    except Exception as e:  # noqa: BLE001 — сбой самого случая называется его провалом, а не трассой
        return "fail", f"сбой случая: {e.__class__.__name__}: {plain(str(e))[:200]}"
    return ("pass" if ok else "fail"), detail


def run_parts(parts: list, run: Run) -> dict:
    """Случаи одного прогона: {случай: (исход, подробность)}. Случаи WAITING_CASES — в своих потоках, остальные — по
    очереди в этом. Отказ среды (код 2) из потока поднимается здесь же, при сборе исходов."""
    waiting = [p for p in parts if p.case in WAITING_CASES]
    res = {}
    with ThreadPoolExecutor(max_workers=max(len(waiting), 1)) as pool:
        futures = [(p.case, pool.submit(run_part, p, run)) for p in waiting]
        for p in parts:
            if p.case not in WAITING_CASES:
                res[p.case] = run_part(p, run)
        for case, future in futures:
            res[case] = future.result()
    return res


def print_case(case: str, state_name: str, detail: str) -> None:
    print(f"{'✅' if state_name == 'pass' else '🔴'} {case} {CASE_NAMES[case]}")
    print(f"   {plain(detail)}")


def source_text(name: str) -> str:
    path = SERVICE_DIR / name
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n") if path.is_file() else ""


def anchored_service() -> list:
    """Правки копии исходников службы — по очереди, как их кладёт build_broken_service: подмены и точки сбоя, затем все
    поломки. Образец не один — Refused."""
    edits = list(BASE_EDITS) + [e for service_edits, _cases in SERVICE_BREAKS.values() for e in service_edits]
    texts: dict = {}
    for name, anchor, replacement in edits:
        if name not in texts:
            texts[name] = source_text(name)
        n = texts[name].count(anchor)
        if n != 1:
            raise Refused(f"правку службы вложить некуда: образец встретился в {name} {n} раз, а нужно ровно 1 — "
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


def base_diff() -> list:
    """Разница копии исходников с исходниками по правкам BASE_EDITS — подмены «сейчас» и зоны, помощники, точки сбоя."""
    before: dict = {}
    after: dict = {}
    for name, anchor, replacement in BASE_EDITS:
        if name not in before:
            before[name] = after[name] = source_text(name)
        after[name] = after[name].replace(anchor, replacement, 1)
    lines = []
    for name in before:
        lines += difflib.unified_diff(before[name].splitlines(), after[name].splitlines(), f"{name} (исходник)",
                                      f"{name} (копия приёмки)", n=0, lineterm="")
    return lines


def find_real_service() -> tuple:
    try:
        exe = mezo_wall.locate(SCRIPTS / CLIENT)
    except mezo_wall.WallError as e:
        return None, f"настоящей службы нет: {e}"
    return Path(exe), ""


def uncaught_cases() -> list:
    """Случаи, которые не проваливает ни одна нарочная поломка по замыслу (считается по SERVICE_BREAKS и CLIENT_BREAKS)."""
    expected = set()
    for _edits, cases in SERVICE_BREAKS.values():
        expected |= cases
    for _anchor, _replacement, cases in CLIENT_BREAKS.values():
        expected |= cases
    return [p.case for p in PARTS if p.case not in expected]


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка переноса режимов чтения ленты без ключа (--to-me, --index, "
                                             "--pass-by-index, --wake) в подкоманды read-to-me и read-index тела "
                                             "feed-write службы")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: {CLIENT} --to-me, --index, --pass-by-index, --wake (копии из {SCRIPTS}), подкоманды "
          f"read-to-me и read-index тела {WRITE_BODY} службы ({SERVICE_DIR})")
    try:
        service_edits = anchored_service()
        client_texts = {name: anchored_client(name) for name in CLIENT_BREAKS}
    except Refused as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
    print(f"   образцы правок: {len(BASE_EDITS)} подмен и точек сбоя, {len(service_edits) - len(BASE_EDITS)} правок "
          f"поломок службы и {len(client_texts)} поломок клиента — каждый найден ровно один раз")
    uncaught = uncaught_cases()
    print(f"   случаев, которые не проваливает ни одна поломка по замыслу: {' '.join(uncaught) if uncaught else 'нет'}")
    print("   разница копии исходников с исходниками (без поломок):")
    for line in base_diff():
        print(f"      {plain(line)}")
    real_exe, real_why = find_real_service()
    if real_exe is None:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {real_why}. Приёмка службу не собирает: сборка — "
                          "python scripts/mezo_wall.py build. Это не «провал» и не «принята».")
    print(f"   служба: настоящая — {real_exe}")

    stand = Stand(mezo_stand.new("bite-feed-read-nokey-"))
    try:
        stand.build_base()
    except Refused as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
    # Копия исходников с подменами, точками сбоя и всеми поломками — одна сборка
    try:
        copy_exe = mezo_stand.build_broken_service(SCRIPTS / CLIENT, service_edits,
                                                   stand.root / "runs" / "broken-service")
    except mezo_stand.BrokenServiceRefused as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: копия службы с правками приёмки не построена: {plain(str(e))[:300]}. "
                          "Это не «провал» и не «принята».")
    print(f"   служба: копия с правками приёмки — {copy_exe}")

    clean = Run(stand, "clean", {}, real_exe, copy_exe)
    results = run_parts([p for p in PARTS if p.kind != "copy"], clean)
    # Контроль: копия без переключателей обязана вести себя как настоящая служба; случаи копии судятся здесь
    control = Run(stand, "control", {}, copy_exe, copy_exe, real_is_copy=True)
    control_failed = []
    control_states = run_parts([p for p in PARTS if p.kind in SERVICE_KINDS], control)
    for p in PARTS:
        if p.kind in SERVICE_KINDS:
            state = control_states[p.case]
            if p.kind == "copy":
                results[p.case] = state
            elif state[0] != "pass":
                control_failed.append(p.case)
                print(f"🔴 контроль: копия без переключателей провалила {p.case} — {plain(state[1])}")
    if not control_failed:
        print("   контроль: копия службы без переключателей прошла все случаи настоящей службы")
    if not a.break_name:
        for p in PARTS:
            print_case(p.case, *results[p.case])
    print()

    caught = 0
    caught_lines = []
    for name in names:
        service_break = name in SERVICE_BREAKS
        expected = SERVICE_BREAKS[name][1] if service_break else CLIENT_BREAKS[name][2]
        if service_break:
            run = Run(stand, f"break-{name}", {}, copy_exe, copy_exe, real_is_copy=True, switch=name)
        else:
            run = Run(stand, f"break-{name}", {CLIENT: client_texts[name]}, real_exe, copy_exe)
        res = dict(results)
        res.update(run_parts([p for p in PARTS if p.kind in SERVICE_KINDS or not service_break], run))
        red = {case for case, (state_name, _d) in res.items() if state_name == "fail"}
        exact = red == expected
        caught += exact
        print(f"{'✅' if exact else '🔴'} нарочная поломка «{name}»: провалились "
              f"{' '.join(p.case for p in PARTS if p.case in red) or 'никто'} · ждали ровно "
              f"{' '.join(p.case for p in PARTS if p.case in expected)}")
        for p in PARTS:
            if p.case in red | expected:
                state_name, detail = res[p.case]
                if state_name == "fail" or p.case in expected:
                    print(f"   {p.case}: {plain(detail)}")
        if exact:
            caught_lines.append(f"   поломка «{name}» поймана случаями {' '.join(p.case for p in PARTS if p.case in expected)}")

    cases_total = len(PARTS)
    passed = sum(1 for state_name, _d in results.values() if state_name == "pass")
    failed = [p.case for p in PARTS if results[p.case][0] == "fail"]
    print()
    for line in caught_lines:
        print(line)
    if failed or control_failed or caught != len(names) or uncaught:
        print(f"🔴 НЕ ПРИНЯТА — ИТОГ: случаев пройдено {passed} из {cases_total}"
              + (f", провалено {len(failed)} ({' '.join(failed)})" if failed else "")
              + (f" · контроль копии провалил {' '.join(control_failed)}" if control_failed else "")
              + (f" · случаи без поломки: {' '.join(uncaught)}" if uncaught else "")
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
