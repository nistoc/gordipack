#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-memory-write.py — приёмка записи памяти ролей через службу контура (тело memory-write).

    python vnext/prototype/bite-memory-write.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-memory-write.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Служба vnext/service/GordiWall/MemoryWriteBody*.cs — запросом напрямую, а где важны слова для роли, — через
клиентов: save-phoenix.py (и write-message.py --save-state), memory-archive.py, memory-records.py и их общую часть
mezo_memory.py. База, копии программ и среда случая — устройством bite-card-close-answer.py. Живой базы приёмка не касается.
Настоящей службы нет — отказ, код 2.

Случаи — в CASE_NAMES (строка итога на каждый), нарочные поломки и случаи, которые каждая обязана провалить, —
в SERVICE_BREAKS и CLIENT_BREAKS. Поломки службы вложены в ОДНУ копию исходников и включаются переменной среды
BITE_MEMORY_WRITE_BREAK; без неё копия обязана пройти все случаи (контроль). Поломки клиентов — заменой в копии программ.
Под поломкой службы повторяются все случаи, кроме судящих слова клиента (ONLY_CLIENT); под поломкой клиента — все, где
зовут хотя бы одного клиента (CLIENT_CASES).

ЧУЖАЯ ЗАПИСЬ ПОСРЕДИ ВЫЗОВА. Клиенту подставлена программа RACE_BODY: она пишет в базу чужую правку и только потом зовёт
настоящую службу. Так между чтением клиента и записью службы всегда стоит чужая запись — без ожиданий и без удачи.
Случай ㉔ судит другое — запись, которая ещё идёт: приёмка сама держит базу, зовёт службу и только потом фиксирует чужое.

СБОЙ ДИСКА (случай ㉕). После него SQLite сама откатывает всю транзакцию, и продолжать запись нельзя. В копию службы добавлена
функция SQL, отвечающая кодом сбоя диска; её зовёт база случая — оттуда, где служба читает реестр чатов и пишет записи. Откат
при этом настоящий, его делает SQLite. Такая копия нужна и чистому прогону, поэтому её сборка идёт всегда.

⚖️ ГРАНИЦЫ: занятость базы дольше предела ожидания и сбой после фиксации не воспроизводятся (как клиент читает ответ о них,
судит случай ⑲ на подставной службе); скорость не меряется.
"""
from __future__ import annotations

import argparse
import datetime
import importlib
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_memory  # noqa: E402 — чтение раздела и его отпечатка — тем же кодом, что у клиентов
import mezo_stand  # noqa: E402
import mezo_wall  # noqa: E402

kit = importlib.import_module("bite-card-close-answer")   # база, копии scripts и среда случая — одним устройством
records_tool = importlib.import_module("memory-records")  # куски раздела для запроса — тем же кодом, что у клиентов
SWITCH_ENV = "BITE_MEMORY_WRITE_BREAK"
kit.SWITCH_ENV = SWITCH_ENV
kit.DROP_ENV = kit.DROP_ENV | {SWITCH_ENV}
OWNER, OTHER, THIRD = kit.OWNER, kit.OTHER, kit.THIRD      # ALPHA — чья память, BETA — чужая рука
OLD_SUBJECT, NEW_SUBJECT = next(iter(records_tool.OLD_SUBJECT_NAMES.items()))

SECTION = "state"
RIVAL_AT = "2026-01-02 03:04:05"      # час чужой записи: отказ обязан его назвать
OLD_AT = "2026-01-01 08:00:00"
# По этим словам отказа служба отвечает чату исходом «расхождение», а не общим «тело отказало»
MISMATCH_MARKS = next(tool for tool in json.loads((kit.SERVICE_DIR.parent / "contract" / "gordi-contract.json").read_text(
    encoding="utf-8"))["tools"] if tool["name"] == "memory_write")["variants"]["save"]["exec"]["mismatch_when"]
CHAT = "5f0c1d2e-0000-4000-8000-00000000c0de"
LOCK_HELD = 2      # секунд чужой записи в ㉔: службе хватает начать и упереться в занятую базу
SERVICE_WAITS = 5  # секунд служба ждёт занятую базу (Sqlite.cs, BusyTimeoutMs), дальше отвечает сбоем — и она права
LOCK_TRIES = 3     # столько раз ㉔ ставится заново, если базу продержали дольше предела: диск машины задержал запись
RIGHTS = "## Права\n\nмерж — после приёмки\n\n"
PLAN = "## План\n\nшаг первый\n\n"
NEW_PLAN = "## План\n\nшаг второй\n\n"
LESSON = "## Урок\n\nсверяй до записи\n"
TWIN = "## Повтор\n\nодно и то же\n\n"
DATED = "## Срок\n\nсверка 25.12\n\n"      # дата без года: её год клиент угадывает по дню вызова
TEXT = RIGHTS + PLAN + LESSON
NEW_TEXT = RIGHTS + NEW_PLAN + LESSON
RIVAL_TEXT = TEXT + "\n## Чужое\n\nправка другого чата\n"
DISK = "bite_disk_failure"      # функция SQL в копии службы: ответ — код сбоя диска
# Реестр чатов отказывает при чтении, записи раздела — при добавлении
DISK_ON_CHATS = ["DROP TABLE role_sessions",
                 f"CREATE VIEW role_sessions AS SELECT role, {DISK}() AS transcript_id FROM roles"]
DISK_ON_RECORDS = [f"CREATE TRIGGER bite_disk BEFORE INSERT ON phoenix_records BEGIN SELECT {DISK}(); END"]

# Чужая запись между чтением клиента и записью службы
RACE_BODY = '''# -*- coding: utf-8 -*-
import json, os, sqlite3, subprocess, sys
if sys.argv[1] == "memory-write":
    con = sqlite3.connect(os.environ["MEMORY_DB"])
    for sql, params in json.loads(os.environ["MEMORY_RIVAL"]):
        con.execute(sql, params)
    con.commit()
    con.close()
sys.exit(subprocess.run([*json.loads(os.environ["MEMORY_REAL_SERVICE"]), *sys.argv[1:]]).returncode)
'''

# Служба, отвечающая тем, что ей велено
SAID_BODY = '''# -*- coding: utf-8 -*-
import json, os, sys
code, out, err = json.loads(os.environ["MEMORY_SAID"])
sys.stdout.buffer.write(out.encode("utf-8"))
sys.stderr.buffer.write(err.encode("utf-8"))
sys.exit(code)
'''

# Служба, чей ответ о записи памяти не разобрать; остальное делает настоящая
GARBLED_BODY = '''# -*- coding: utf-8 -*-
import json, os, subprocess, sys
if sys.argv[1] == "memory-write":
    print("ответ не разобрать")
    sys.exit(0)
sys.exit(subprocess.run([*json.loads(os.environ["MEMORY_REAL_SERVICE"]), *sys.argv[1:]]).returncode)
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ: имя → (файл, образец, замена, случаи) ══════════════════════════════════════════════
MAIN = "MemoryWriteBody.cs"
SAVE = "MemoryWriteBody.Save.cs"
RECORDS = "MemoryWriteBody.Records.cs"
ARCHIVE = "MemoryWriteBody.Archive.cs"
CARDS = "CardsCommon.cs"
SQLITE = "Sqlite.cs"
SWITCH_HELPER = (
    MAIN, "internal static partial class MemoryWriteBody\n{\n",
    "internal static partial class MemoryWriteBody\n{\n"
    "    internal static bool BiteBroken(string name) =>\n"
    f"        Environment.GetEnvironmentVariable(\"{SWITCH_ENV}\") == name;\n\n")
NATIVE_INT = ("    [DllImport(Lib, CallingConvention = CallingConvention.Cdecl)] public static extern void "
              "sqlite3_result_int64(IntPtr ctx, long v);\n")
WRITES_ONLY = "    public void RegisterWritesOnlyFunction()\n    {\n"
# Не поломка: в копию службы добавлена функция SQL, которая отвечает кодом сбоя диска (10)
DISK_EDITS = [
    (SQLITE, NATIVE_INT, NATIVE_INT + NATIVE_INT.replace("sqlite3_result_int64(IntPtr ctx, long v)",
                                                         "sqlite3_result_error_code(IntPtr ctx, int code)")),
    (SQLITE, WRITES_ONLY,
     WRITES_ONLY + f"        Register(\"{DISK}\", 0, FlagUtf8 | FlagInnocuous,\n"
     "                 (ctx, _, _) => SqliteNative.sqlite3_result_error_code(ctx, 10));\n"),
]
SERVICE_BREAKS = {
    "seen-not-checked": (
        MAIN, "        if (!string.Equals(Sha(body), seen.BodySha, StringComparison.Ordinal) || version != seen.Version)\n",
        "        if (!BiteBroken(\"seen-not-checked\")\n"
        "            && (!string.Equals(Sha(body), seen.BodySha, StringComparison.Ordinal)\n"
        "                || (version != seen.Version && !BiteBroken(\"version-not-checked\"))))\n", {"⑧", "⑨", "⑩", "⑪", "㉔"}),
    "version-not-checked": (None, None, None, {"⑧"}),        # живёт в замене seen-not-checked: одно место кода
    "winner-not-named": (
        MAIN, "$\"последняя версия id={v}, сохранена {last![1]} UTC (сохранил {last[2]})\"",
        "(BiteBroken(\"winner-not-named\") ? \"версия уже другая\"\n"
        "                    : $\"последняя версия id={v}, сохранена {last![1]} UTC (сохранил {last[2]})\")", {"⑧", "⑨", "⑩", "㉔"}),
    "read-version-not-named": (
        MAIN, "$\"версии id={s}\"", "(BiteBroken(\"read-version-not-named\") ? \"прежнего текста\" : $\"версии id={s}\")",
        {"⑧", "⑨", "⑩", "㉔"}),
    "lock-not-taken": (
        MAIN, "conn.Db.Exec(\"BEGIN IMMEDIATE\")",
        "conn.Db.Exec(BiteBroken(\"lock-not-taken\") ? \"BEGIN\" : \"BEGIN IMMEDIATE\")", {"㉔"}),
    "foreign-hand-allowed": (
        MAIN, "        if (string.Equals(who.Actor, who.Role, StringComparison.Ordinal)) return;\n",
        "        if (BiteBroken(\"foreign-hand-allowed\") || string.Equals(who.Actor, who.Role, StringComparison.Ordinal)) return;\n",
        {"㉑"}),
    "snapshot-before-touch": (
        SAVE, "            var touched = Touch(conn, p, who, a.Touch, a.Chat);\n            var at = Now(conn);\n\n",
        "            if (BiteBroken(\"snapshot-before-touch\"))\n            {\n"
        "                Snapshot(conn, p, a.Chat, who.Actor, a.Snapshot, Now(conn));\n"
        "                a = a with { Snapshot = null };\n            }\n"
        "            var touched = Touch(conn, p, who, a.Touch, a.Chat);\n            var at = Now(conn);\n\n", {"⑪"}),
    "touch-survives-refusal": (
        SAVE, "            var (before, savedAt) = CheckSeen(io, conn, who, a.Section, a.Seen, lost);\n",
        "            if (BiteBroken(\"touch-survives-refusal\"))\n            {\n"
        "                Touch(conn, p, who, a.Touch, a.Chat);\n                conn.Commit();\n                Begin(conn, p);\n"
        "            }\n            var (before, savedAt) = CheckSeen(io, conn, who, a.Section, a.Seen, lost);\n", {"⑪"}),
    "look-renews-text-age": (
        SAVE, "            if (looked) conn.Execute(UpdateLook, at, who.Role, a.Section);\n",
        "            if (looked) conn.Execute(BiteBroken(\"look-renews-text-age\")\n"
        "                ? UpdateLook.Replace(\"confirmed_at = ?\", \"confirmed_at = ?1, saved_at = ?1\", StringComparison.Ordinal)\n"
        "                : UpdateLook, at, who.Role, a.Section);\n", {"②"}),
    "versions-not-archived": (
        SAVE, "                    conn.Execute(MoveVersions, who.Actor,",
        "                    if (!BiteBroken(\"versions-not-archived\")) conn.Execute(MoveVersions, who.Actor,", {"⑭"}),
    "longest-version-lost": (
        SAVE, "                    conn.Execute(DropMovedVersions, who.Role,",
        "                    conn.Execute(BiteBroken(\"longest-version-lost\")\n"
        "                        ? DropMovedVersions.Replace(\"body_chars DESC\", \"body_chars\", StringComparison.Ordinal)\n"
        "                        : DropMovedVersions, who.Role,", {"⑭"}),
    "save-in-parts": (
        SAVE, "            p.Step = \"журнал\";\n            conn.Execute(InsertAudit, who.Actor, \"save_phoenix\",",
        "            if (BiteBroken(\"save-in-parts\"))\n            {\n                conn.Commit();\n                Begin(conn, p);\n"
        "            }\n            p.Step = \"журнал\";\n            conn.Execute(InsertAudit, who.Actor, \"save_phoenix\",",
        {"⑯", "㉕"}),
    "empty-text-saved": (
        SAVE, "        if (PyText.Strip(a.Body).Length == 0) throw",
        "        if (PyText.Strip(a.Body).Length == 0 && !BiteBroken(\"empty-text-saved\")) throw", {"⑰"}),
    "chars-not-counted": (
        ARCHIVE, "            if (total != PyText.Length(before))\n",
        "            if (total != PyText.Length(before) && !BiteBroken(\"chars-not-counted\"))\n", {"③"}),
    "archive-in-parts": (
        ARCHIVE, "                p.Step = \"версия раздела\";\n",
        "                if (BiteBroken(\"archive-in-parts\"))\n                {\n                    conn.Commit();\n"
        "                    Begin(conn, p);\n                }\n                p.Step = \"версия раздела\";\n", {"⑯"}),
    "archive-hours-differ": (
        ARCHIVE, "(long)PyText.Length(rest), at, who.Actor, reason,",
        "(long)PyText.Length(rest),\n                             BiteBroken(\"archive-hours-differ\") ? \"2001-01-01 00:00:00\" : at, "
        "who.Actor, reason,", {"③"}),
    "records-failure-loses-text": (
        RECORDS, "            conn.RollbackTo(\"memory_records\");\n",
        "            if (BiteBroken(\"records-failure-loses-text\")) conn.Rollback();\n"
        "            else conn.RollbackTo(\"memory_records\");\n", {"⑦"}),
    "pieces-not-checked": (
        RECORDS, "        if (!string.Equals(joined, body, StringComparison.Ordinal))\n",
        "        if (!string.Equals(joined, body, StringComparison.Ordinal) && !BiteBroken(\"pieces-not-checked\"))\n", {"④"}),
    "records-rebuilt-anew": (
        RECORDS, "            if (free.TryGetValue(piece.Body, out var queue)",
        "            if (!BiteBroken(\"records-rebuilt-anew\") && free.TryGetValue(piece.Body, out var queue)", {"①", "②", "⑫", "㉓"}),
    "twins-order-lost": (
        RECORDS, "\" FROM phoenix_records WHERE role=? AND section=? ORDER BY ord, id\"",
        "\" FROM phoenix_records WHERE role=? AND section=? ORDER BY \"\n"
        "            + (BiteBroken(\"twins-order-lost\") ? \"ord DESC\" : \"ord, id\")", {"⑫"}),
    "twin-fields-empty": (
        RECORDS, "            var twin = same.GetValueOrDefault(piece.Body);\n",
        "            var twin = BiteBroken(\"twin-fields-empty\") ? null : same.GetValueOrDefault(piece.Body);\n", {"⑫"}),
    "filled-twin-dropped": (
        RECORDS, "twins.OrderBy(x => HandFields(x, layered) == NoHandFields ? 1 : 0)",
        "twins.OrderBy(x => !BiteBroken(\"filled-twin-dropped\") && HandFields(x, layered) == NoHandFields ? 1 : 0)", {"⑫"}),
    "twin-fields-not-compared": (
        RECORDS, "Equals(x[\"body\"], row[\"body\"]) && HandFields(x, layered) == fields)",
        "Equals(x[\"body\"], row[\"body\"])\n"
        "                    && (BiteBroken(\"twin-fields-not-compared\") || HandFields(x, layered) == fields))", {"⑫"}),
    "old-hour-kept": (
        RECORDS, "            ? guess\n            : row[\"happened_at\"];\n",
        "            ? (BiteBroken(\"old-hour-kept\") ? row[\"happened_at\"] : guess)\n            : row[\"happened_at\"];\n", {"㉓"}),
    "later-year-taken": (
        RECORDS, "string.CompareOrdinal(guess, 0, written, 0, 4) <= 0",
        "(BiteBroken(\"later-year-taken\") || string.CompareOrdinal(guess, 0, written, 0, 4) <= 0)", {"㉓"}),
    "subject-guessed-again": (
        RECORDS, "                var subject = Renamed(row[\"subject\"], part);\n",
        "                var subject = BiteBroken(\"subject-guessed-again\") ? piece.Subject : Renamed(row[\"subject\"], part);\n",
        {"⑬"}),
    "old-name-kept": (
        RECORDS, "        subject is string name && part.Renamed",
        "        !BiteBroken(\"old-name-kept\") && subject is string name && part.Renamed", {"⑬"}),
    "fields-wiped": (
        RECORDS, "conn => conn.Execute(FieldsUpdate, source,",
        "conn => conn.Execute(BiteBroken(\"fields-wiped\")\n"
        "                             ? FieldsUpdate.Replace(\"COALESCE(?, source)\", \"?\", StringComparison.Ordinal)\n"
        "                             : FieldsUpdate, source,", {"⑤"}),
    "stranger-record-revoked": (
        RECORDS, "conn => conn.Execute(RevokeUpdate, Now(conn),",
        "conn => conn.Execute(BiteBroken(\"stranger-record-revoked\")\n"
        "            ? RevokeUpdate.Replace(\"role=?\", \"? IS NOT NULL\", StringComparison.Ordinal) : RevokeUpdate, Now(conn),", {"⑤"}),
    "layer-half-moved": (
        RECORDS, "                if (conn.RowCount != 1)\n",
        "                if (conn.RowCount != 1 && !BiteBroken(\"layer-half-moved\"))\n", {"⑥"}),
    "no-table-as-failure": (
        RECORDS, "        if (!HasTable(conn, \"phoenix_records\")) return",
        "        if (!BiteBroken(\"no-table-as-failure\") && !HasTable(conn, \"phoenix_records\")) return", {"⑱"}),
    "disk-failure-swallowed": (
        CARDS, "        !e.TransactionLost && (e.Code",
        "        (MemoryWriteBody.BiteBroken(\"disk-failure-swallowed\") || MemoryWriteBody.BiteBroken(\"write-goes-on\")\n"
        "         || !e.TransactionLost) && (e.Code", {"㉕"}),
    # сбой проглочен и точка возврата ставится без транзакции: отметка прочитанного сдвигается под отказом
    "write-goes-on": (
        CARDS, "        if (!InTransaction)\n            throw new InvalidOperationException(\"транзакция записи оборвалась, точку",
        "        if (!InTransaction && !MemoryWriteBody.BiteBroken(\"write-goes-on\"))\n"
        "            throw new InvalidOperationException(\"транзакция записи оборвалась, точку", {"㉕"}),
    "disk-failure-as-part": (
        SAVE, " => e is not CardsExit && conn.InTransaction;\n",
        " =>\n        e is not CardsExit && (BiteBroken(\"disk-failure-as-part\") || conn.InTransaction);\n", {"㉕"}),
}
CLIENT_BREAKS = {
    "records-failure-silent": (
        "mezo_memory.py", "    if records[\"state\"] == \"failed\":\n        return [", "    if records[\"state\"] == \"failed\":\n"
        "        return [] if True else [", {"⑦", "㉒"}),
    "answer-not-checked": (
        "mezo_memory.py", "    return answer if _answer_ok(answer, request) else None\n", "    return answer\n", {"⑲"}),
    "unknown-as-refusal": (
        "mezo_memory.py", "    elif code in (1, 64) or (code == 70 and said and said[0].startswith(lost)):\n",
        "    elif code in (1, 64, 70):\n", {"⑲"}),
    "lost-fields-silent": (
        "mezo_memory.py", "        + [f\"   {lost_line(r)}\" for r in lost]\n", "        + []\n", {"⑳"}),
    "kept-twin-named-lost": (
        "mezo_memory.py", "            and not r[\"twin_kept\"]]\n", "            ]\n", {"⑳"}),
    "versions-kept-silently": (
        "save-phoenix.py", "    elif answer[\"archived\"] is None:\n", "    elif False:\n", {"⑱"}),
    "archive-of-versions-forgotten": (
        "save-phoenix.py", "    if \"history-archive\" in mezo_memory.parts(conn):\n", "    if False:\n", {"⑮"}),
    "failure-line-not-passed-on": (
        "write-message.py", "splitlines():\n            print(f\"  {line}\")\n",
        "splitlines():\n            if \"НЕ ПЕРЕСОБРАНЫ\" not in line:\n                print(f\"  {line}\")\n", {"㉒"}),
    "unknown-as-not-saved": (
        "write-message.py", "            if out.returncode == UNKNOWN_SAVE_CODE:\n", "            if False:\n", {"㉒"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

CASE_NAMES = {
    "①": "сохранение: текст, версия, журнал и записи — одним часом; записи с прежним текстом сохранили номер; холостой прогон "
         "базы не меняет",
    "②": "взгляд без правки: час взгляда новый, час текста и версии прежние; отставшие записи догнали текст",
    "③": "перенос в архив: куски, укороченный текст и версия — одним часом; знаки не сошлись — отказ, база та же",
    "④": "записи заново: по тексту раздела; куски, не складывающиеся в текст, — отказ, база та же",
    "⑤": "поля одной записи: не названное не тронуто; снятие хранит текст; чужая и несуществующая запись — «не сделано»",
    "⑥": "слой: названные записи переходят все или ни одна",
    "⑦": "сбой записей не отменяет сохранения, взгляда и переноса: сделанное записано, записи прежние; у сохранения напечатана "
         "команда — и она работает",
    "⑧": "чужая запись посреди сохранения: отказ с номером и часом чужой версии, база не тронута; правка с возвратом и правка "
         "без версии тоже замечены",
    "⑨": "чужая запись посреди отметки взгляда: тот же отказ",
    "⑩": "чужая запись посреди переноса в архив и посреди разбора на записи: тот же отказ",
    "⑪": "новый чат: отказ не трогает отметку прочитанного; удачное сохранение возвращает её, и снимок равен возвращённой",
    "⑫": "одинаковые куски держат свои поля по порядку, лишнему достаются поля его двойника; кусков стало меньше — остаётся "
         "запись с полями, а о каждой удалённой сказано, осталась ли такая же",
    "⑬": "предмет, названный рукой, остаётся; прежнее имя предмета меняется на нынешнее",
    "⑭": "версии: в истории последние десять и самая длинная, прочие — в архиве под своими номерами",
    "⑮": "клиент: --history говорит о версиях в архиве, --restore возвращает версию оттуда",
    "⑯": "сбой посреди записи: код 70, шаг назван, база та же — у сохранения, взгляда и переноса",
    "⑰": "негодный запрос: код 64, база та же",
    "⑱": "контур без поздних таблиц: память пишется, о том, чего нет, сказано",
    "⑲": "клиент различает «не записано» и «исход неизвестен» — у трёх программ",
    "⑳": "клиент называет записи, потерявшие поля, — и не называет ту, чей двойник с теми же полями остался",
    "㉑": "чужая рука: сохранить раздел можно, и версия помнит её; переносить в архив и править записи — нет",
    "㉒": "память, сохранённая вместе с запиской: сбой записей не отменяет ни того, ни другого, и строка о нём с командой "
         "доходит до вывода write-message.py; исход сохранения неизвестен — так и сказано, а не «не сохранена»",
    "㉓": "час события у записи с прежним текстом: догадка по дате без года пересчитывается, пока её год не позже года записи",
    "㉔": "чужая запись ещё идёт: служба ждёт её конца и отказывает — у сохранения, взгляда, переноса и разбора на записи",
    "㉕": "диск отказал посреди сохранения — при проверке нового чата, снимке отметки и сведении записей: код 70, причина "
         "названа, база та же, отметка прочитанного не сдвинута",
}
ONLY_CLIENT = "⑮⑲⑳㉒"
# Случаи, где зовут хотя бы одного клиента: под поломкой клиента повторяются они, прочим она не видна
CLIENT_CASES = "⑦⑧⑨⑩⑪⑮⑱⑲⑳㉒"


# ═══ ЗАПРОСЫ К СЛУЖБЕ И КЛИЕНТЫ ═════════════════════════════════════════════════════════════════════════════
class Run(kit.Run):
    """В копии scripts лежат и программы памяти из vnext/prototype: save-phoenix.py ищет их в своей папке."""

    copy_exe: Path | None = None      # копия службы с функцией сбоя диска; без переключателя она работает как настоящая

    def base(self, tag: str, **keys) -> tuple[Path, Path]:
        """Каталог случая; подставная служба подменяет запись, а читает через настоящую: её зовут «<exe> read»."""
        where, db = super().base(tag, **keys)
        (where / "read").write_text(f"import subprocess, sys\nsys.exit(subprocess.run([{str(self.exe)!r}, 'read']).returncode)\n",
                                    encoding="utf-8")
        return where, db

    def scripts(self, kind: str) -> Path:
        fresh = kind not in self._dirs
        folder = super().scripts(kind)
        if fresh:
            put_memory_tools(folder)
        return folder


def put_memory_tools(folder: Path) -> None:
    for name in ("memory-archive.py", "memory-records.py", "guard-phoenix-volume.py", "guard-memory-facts.py",
                 "guard-memory-section-refs.py", "check-dangling-refs.py"):
        shutil.copyfile(HERE / name, folder / name)


@dataclass
class Answer:
    code: int
    data: dict
    out: str
    err: str


def at_section(db: Path, role: str = OWNER) -> tuple:
    """→ (текст раздела, что прочитано) — тем же кодом, что у клиентов."""
    conn = mezo_memory.open_to_read(db)
    try:
        return mezo_memory.read_section(conn, role, SECTION)
    finally:
        conn.close()


NO_CHAT = {"touch": False, "chat": None, "reader_script": None, "db_option": None, "dbq": None, "snapshot": None}


def request_of(db: Path, cmd: str, **keys) -> dict:
    """Годный запрос подкоманды; keys — что в нём названо иначе."""
    role = keys.get("role", OWNER)
    body, seen = at_section(db, role)
    text = keys.get("body", body)
    common = {"cmd": cmd, "db": str(db), "dry_run": False, "role": role, "actor": role}
    section = {"section": SECTION, "seen": seen,
               "records": records_tool.request_part(text) if isinstance(text, str) else None}
    own = {
        "save": {**section, **NO_CHAT, "body": text, "reason": "save", "keep_versions": 10,
                 "archive_rule": "проба: сверх десяти", "audit_diff": "проба"},
        "look": {**section, **NO_CHAT, "how": "confirm", "audit_diff": "взгляд пробы"},
        "archive-move": {**section, "body": text, "reason": "archive-move", "moved": []},
        "records": section,
        "record-fields": {"id": 1, "source": None, "expiry_cond": None, "subject": None},
        "record-revoke": {"id": 1, "note": "снято пробой"},
        "record-layer": {"ids": [1], "layer": "warm", "from": "hot"},
    }
    return {**common, **own.get(cmd, section), **keys}


def ask(run: Run, db: Path, request: dict, exe: Path | None = None) -> Answer:
    where = db.parent.parent
    path = where / "request.json"
    path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([*service_command(run, exe), "memory-write", "--request", str(path)],
                       env=run.env(where), cwd=str(where),  # env: caller — среду собирает приёмка (case_env)
                       capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                       timeout=120)
    data = json.loads(r.stdout) if r.returncode == 0 else {}
    return Answer(r.returncode, data, r.stdout or "", r.stderr or "")


def service_command(run: Run, exe: Path | None = None) -> list:
    return [str(exe or run.exe), "body"]


def do(run: Run, db: Path, cmd: str, **keys) -> Answer:
    return ask(run, db, request_of(db, cmd, **keys))


def seat(run: Run, tag: str, text: str = TEXT) -> tuple[Path, Path]:
    """Каталог случая и база, где раздел уже сохранён через службу."""
    where, db = run.base(tag)
    r = do(run, db, "save", body=text)
    if r.code != 0:
        raise RuntimeError(f"раздел не посажен: код {r.code} · {r.err.strip()[:200]}")
    return where, db


def client(run: Run, where: Path, db: Path, tool: str, *args, kind: str = "real", **env):
    return kit.run_py(run.scripts(kind) / tool, ["--db", db, "--role", OWNER, "--section", SECTION, *args],
                      env=run.env(where, MEZO_ROLE=OWNER, **env), cwd=where)


def rival(text: str = RIVAL_TEXT, *, version: bool = True) -> list:
    """Чужая запись раздела: [запрос, поля] — текст и (version) его версия."""
    done = [["UPDATE phoenix SET body=?, saved_at=? WHERE role=? AND section=?", [text, RIVAL_AT, OWNER, SECTION]]]
    if version:
        done.append(["INSERT INTO phoenix_history (role, section, body, body_chars, saved_at, actor, reason, prev_chars) "
                     "VALUES (?, ?, ?, ?, ?, ?, 'save', NULL)", [OWNER, SECTION, text, len(text), RIVAL_AT, OTHER]])
    return done


def write_all(db: Path, statements: list) -> None:
    con = sqlite3.connect(str(db))
    for sql, params in statements:
        con.execute(sql, params)
    con.commit()
    con.close()


def raced(run: Run, where: Path, db: Path, tool: str, *args, **env) -> tuple:
    """Позвать клиента так, что чужая запись легла между его чтением и записью службы. → (исход, номер чужой версии,
    осталась ли база такой, какой её сделала чужая запись)."""
    twin = where / "twin.db"
    shutil.copyfile(db, twin)
    write_all(twin, rival())
    (where / "body").write_text(RACE_BODY, encoding="utf-8")
    r = client(run, where, db, tool, *args, kind="fake", MEMORY_DB=db, MEMORY_RIVAL=json.dumps(rival()),
               MEMORY_REAL_SERVICE=json.dumps(service_command(run)), **env)
    number = kit.read_rows(twin, "SELECT MAX(id) FROM phoenix_history")[0][0]
    return r, number, kit.fingerprint(db) == kit.fingerprint(twin)


# ═══ ЧТО ЛЕЖИТ В БАЗЕ ═══════════════════════════════════════════════════════════════════════════════════════
def text_row(db: Path) -> tuple:
    return kit.read_rows(db, "SELECT body, saved_at, confirmed_at FROM phoenix WHERE role=? AND section=?", OWNER, SECTION)[0]


def versions(db: Path, table: str = "phoenix_history") -> list:
    return kit.read_rows(db, f"SELECT id, body, saved_at, actor, reason, prev_chars FROM {table} WHERE role=? AND section=? "
                             "ORDER BY id", OWNER, SECTION)


def records(db: Path, field: str = "body") -> list:
    """Поле каждой записи раздела — по порядку записей."""
    return [r[0] for r in kit.read_rows(db, f"SELECT {field} FROM phoenix_records WHERE role=? AND section=? ORDER BY ord",
                                        OWNER, SECTION)]


def journal(db: Path, action: str) -> int:
    return kit.read_rows(db, "SELECT COUNT(*) FROM audit_log WHERE action=?", action)[0][0]


def told(checks: list, *runs) -> tuple:
    """(True / False, подробность): checks — [(что, верно ли)]; при провале — концы вывода программ."""
    bad = [name for name, ok in checks if not ok]
    if not bad:
        return True, f"сверено {len(checks)}: " + "; ".join(name for name, _ok in checks)[:300]
    return False, "не сошлось: " + "; ".join(bad) + "".join(kit.tail(r) for r in runs)


# ═══ СЛУЧАИ ═════════════════════════════════════════════════════════════════════════════════════════════════
def case_save(run) -> tuple:
    _where, db = run.base("save")
    before = kit.fingerprint(db)
    dry = do(run, db, "save", body=TEXT, dry_run=True)
    dry_same = kit.fingerprint(db) == before
    first = do(run, db, "save", body=TEXT)
    ids = records(db, "id")
    second = do(run, db, "save", body=NEW_TEXT)
    at = second.data.get("saved_at")
    last = versions(db)[-1:]
    return told([
        ("холостой прогон: ответ полный, база та же", dry.code == 0 and dry_same
         and dry.data["stored"] == {"chars": len(TEXT), "sha256": mezo_memory.text_sha(TEXT)} and dry.data["records"]["total"] == 3),
        ("первое сохранение", first.code == 0 and first.data["records"]["before"] == 0 and len(ids) == 3),
        ("текст, час текста и час взгляда", text_row(db) == (NEW_TEXT, at, at)),
        ("версия с тем же часом, рукой и прежним размером", last == [(second.data.get("version"), NEW_TEXT, at, OWNER, "save", len(TEXT))]),
        (f"строк журнала {journal(db, 'save_phoenix')}", journal(db, "save_phoenix") == 2),
        ("записи складываются в текст", "".join(records(db)) == NEW_TEXT),
        ("номера у прежнего текста те же", len(ids) == 3 and [records(db, "id")[n] for n in (0, 2)] == [ids[0], ids[2]]),
        ("удалённая запись названа целиком", [x["body"] for x in second.data.get("records", {}).get("removed", [])] == [PLAN]),
    ], dry, first, second)


def case_look(run) -> tuple:
    _where, db = seat(run, "look")
    kit.write_rows(db, "UPDATE phoenix SET saved_at=?, confirmed_at=NULL", OLD_AT)
    kit.write_rows(db, "DELETE FROM phoenix_records WHERE body=?", PLAN)
    r = do(run, db, "look")
    seen_once = text_row(db)
    again = do(run, db, "look", how="same-body", audit_diff=None)
    synced = r.data.get("records", {})
    return told([
        ("час взгляда записан, час текста прежний", r.code == 0 and seen_once == (TEXT, OLD_AT, r.data["at"])),
        ("новых версий нет", len(versions(db)) == 1),
        ("отставшая запись догнала", (synced.get("kept"), synced.get("added")) == (2, 1) and "".join(records(db)) == TEXT),
        ("журнал — только у взгляда по просьбе", again.code == 0 and journal(db, "confirm_phoenix") == 1),
    ], r, again)


def case_archive(run) -> tuple:
    _where, db = seat(run, "archive")
    kit.write_rows(db, "UPDATE phoenix SET saved_at=?, confirmed_at=?", OLD_AT, OLD_AT)
    before = kit.fingerprint(db)
    piece = {"topic": "План", "body": PLAN}
    short = do(run, db, "archive-move", body=RIGHTS, moved=[piece])
    same = kit.fingerprint(db) == before
    r = do(run, db, "archive-move", body=RIGHTS + LESSON, moved=[piece])
    at = r.data.get("saved_at")
    moved = kit.read_rows(db, "SELECT topic, body, body_chars, moved_at, moved_by, origin_saved_at FROM phoenix_archive")
    return told([
        ("знаки не сошлись — отказ, база та же", short.code == 1 and "Знаки не сошлись" in short.err and same),
        ("кусок в архиве помнит час своего текста", moved == [("План", PLAN, len(PLAN), at, OWNER, OLD_AT)]),
        ("раздел укорочен, час взгляда прежний", text_row(db) == (RIGHTS + LESSON, at, OLD_AT)),
        ("версия с тем же часом", [v[1:5] for v in versions(db)[-1:]] == [(RIGHTS + LESSON, at, OWNER, "archive-move")]),
        ("записи сведены с укороченным текстом", "".join(records(db)) == RIGHTS + LESSON),
        ("итог архива", (r.data.get("archive_pieces"), r.data.get("archive_chars")) == (1, len(PLAN))),
    ], short, r)


def case_records(run) -> tuple:
    _where, db = seat(run, "records")
    kit.write_rows(db, "DELETE FROM phoenix_records")
    before = kit.fingerprint(db)
    wrong = do(run, db, "records", records=records_tool.request_part(NEW_TEXT))
    same = kit.fingerprint(db) == before
    r = do(run, db, "records")
    return told([
        ("чужие тексту куски — отказ, база та же", wrong.code == 70 and "куски не складываются" in wrong.err and same),
        ("разобрано по тексту раздела", r.code == 0 and (r.data["before"], r.data["added"]) == (0, 3) and "".join(records(db)) == TEXT),
        ("новых версий нет", len(versions(db)) == 1),
    ], wrong, r)


def case_fields(run) -> tuple:
    _where, db = seat(run, "fields")
    theirs = do(run, db, "save", role=OTHER, body=TEXT)
    first, second = records(db, "id")[:2]
    stranger = kit.read_rows(db, "SELECT MIN(id) FROM phoenix_records WHERE role=?", OTHER)[0][0]
    named = do(run, db, "record-fields", id=first, source="чат пробы", expiry_cond="когда закроют")
    renamed = do(run, db, "record-fields", id=first, subject="предмет рукой")
    row = kit.read_rows(db, "SELECT source, expiry_cond, subject, body FROM phoenix_records WHERE id=?", first)[0]
    gone = do(run, db, "record-revoke", id=second, note="заменено")
    revoked = kit.read_rows(db, "SELECT alive, revoked_note, revoked_at IS NOT NULL, body FROM phoenix_records WHERE id=?", second)[0]
    before = kit.fingerprint(db)
    alien, nobody = do(run, db, "record-revoke", id=stranger, note="чужая"), do(run, db, "record-revoke", id=10 ** 6, note="нет такой")
    return told([
        ("названные поля легли, прочие не тронуты", theirs.code == named.code == renamed.code == 0
         and row == ("чат пробы", "когда закроют", "предмет рукой", RIGHTS)),
        ("снятая запись хранит текст", gone.data.get("changed") == 1 and revoked == ("revoked", "заменено", 1, PLAN)),
        ("чужая — не сделано, хозяин назван", (alien.data.get("changed"), alien.data.get("owner")) == (0, OTHER)),
        ("нет такой — не сделано", (nobody.data.get("changed"), nobody.data.get("owner", "")) == (0, None)),
        ("база от обоих та же", kit.fingerprint(db) == before),
    ], named, renamed, gone, alien, nobody)


def case_layer(run) -> tuple:
    _where, db = seat(run, "layer")
    first, second, third = records(db, "id")
    kit.write_rows(db, "UPDATE phoenix_records SET layer='permanent' WHERE id=?", second)
    before = kit.fingerprint(db)
    mixed = do(run, db, "record-layer", ids=[first, second])
    same = kit.fingerprint(db) == before
    r = do(run, db, "record-layer", ids=[first, third])
    hands = kit.read_rows(db, "SELECT layer_moved_at, layer_moved_by FROM phoenix_records WHERE id IN (?, ?)", first, third)
    return told([
        ("одна не в том слое — отказ, база та же", mixed.code == 1 and f"запись #{second}" in mixed.err and same),
        ("названные перенесены", r.code == 0 and records(db, "layer") == ["warm", "permanent", "warm"]),
        ("час и рука переноса", hands == [(r.data.get("at"), OWNER)] * 2),
    ], mixed, r)


REFUSE_RECORDS = ("CREATE TRIGGER bite_no_records BEFORE INSERT ON phoenix_records "
                  "BEGIN SELECT RAISE(ABORT, 'нарочный отказ записей'); END")
FAILURE_LINE = re.compile(r"записи раздела НЕ ПЕРЕСОБРАНЫ: .*нарочный отказ записей.* пересобери рукой: python (\S+) (.+)")


def case_records_failure(run) -> tuple:
    where, db = seat(run, "records-failure")
    kept = kit.read_rows(db, "SELECT id, body FROM phoenix_records ORDER BY id")
    kit.write_rows(db, REFUSE_RECORDS)
    r = client(run, where, db, "save-phoenix.py", "--body", NEW_TEXT)
    written, count = text_row(db)[0] == NEW_TEXT, len(versions(db))
    records_same = kit.read_rows(db, "SELECT id, body FROM phoenix_records ORDER BY id") == kept
    said = FAILURE_LINE.search(r.out)
    kit.write_rows(db, "DROP TRIGGER bite_no_records")
    fixed = (kit.run_py(Path(said[1]), shlex.split(said[2]), env=run.env(where, MEZO_ROLE=OWNER), cwd=where) if said else r)
    others = []
    for cmd, keys in (("look", {}), ("archive-move", {"body": RIGHTS + LESSON, "moved": [{"topic": "План", "body": PLAN}]})):
        _where, other = seat(run, f"records-failure-{cmd}")
        kit.write_rows(other, "UPDATE phoenix SET confirmed_at=NULL")
        kit.write_rows(other, "DELETE FROM phoenix_records WHERE body=?", LESSON)      # отставшая: службе есть что вставить
        kit.write_rows(other, REFUSE_RECORDS)
        others.append((other, do(run, other, cmd, **keys)))
    (looked_db, looked), (moved_db, moved) = others
    states = [x.data.get("records", {}).get("state") for x in (looked, moved)]
    return told([
        (f"взгляд и перенос: коды {looked.code} и {moved.code}, записи — {states}",
         looked.code == moved.code == 0 and states == ["failed", "failed"]),
        ("час взгляда записан", text_row(looked_db)[2] is not None and text_row(looked_db)[2] == looked.data.get("at")),
        ("кусок в архиве, текст укорочен", text_row(moved_db)[0] == RIGHTS + LESSON
         and kit.read_rows(moved_db, "SELECT body FROM phoenix_archive") == [(PLAN,)]),
        ("записи у обоих прежние", records(looked_db) == records(moved_db) == [RIGHTS, PLAN]),
        (f"код {r.code}, текст записан", r.code == 0 and written), (f"версий {count}", count == 2),
        ("записи прежние", records_same), ("сбой назван, команда напечатана", bool(said)),
        ("команда пересобрала записи", bool(said) and fixed.code == 0 and "".join(records(db)) == NEW_TEXT),
    ], r, fixed, looked, moved)


def refused(r, number: int, untouched: bool, lost: str) -> list:
    """Отказ из-за чужой записи: код 1, что НЕ записано, номер, час и рука чужой версии; база — какой её оставили."""
    return [(f"код {r.code}, «{lost}»", r.code == 1 and f"{lost}: раздел {OWNER}/{SECTION} изменён другим вызовом" in r.err),
            (f"названа версия {number}, её час и рука",
             f"последняя версия id={number}, сохранена {RIVAL_AT} UTC (сохранил {OTHER})" in r.err),
            ("по словам отказа служба ответит «расхождение»", any(mark in r.err for mark in MISMATCH_MARKS)),
            ("база не тронута", untouched)]


def case_race_save(run) -> tuple:
    where, db = seat(run, "race-save")
    r, number, untouched = raced(run, where, db, "save-phoenix.py", "--body", NEW_TEXT)
    checks = refused(r, number, untouched, mezo_memory.LOST["save"])
    late = []
    for name, statements in (("правка с возвратом замечена", rival() + rival(TEXT)),
                             ("правка без версии замечена", rival(version=False))):
        _where, other = seat(run, "race-seen")
        request = request_of(other, "save", body=NEW_TEXT)
        write_all(other, statements)
        before = kit.fingerprint(other)
        late.append(ask(run, other, request))
        checks.append((name, late[-1].code == 1 and kit.fingerprint(other) == before))
    checks.append(("у правки без версии назван час", f"текст сохранён {RIVAL_AT} UTC, новой версии у него нет" in late[1].err))
    return told(checks, r, *late)


def case_race_look(run) -> tuple:
    where, db = seat(run, "race-look")
    r, number, untouched = raced(run, where, db, "save-phoenix.py", "--confirm")
    return told(refused(r, number, untouched, mezo_memory.LOST["look"]), r)


def case_race_archive(run) -> tuple:
    where, db = seat(run, "race-archive")
    r, number, untouched = raced(run, where, db, "memory-archive.py", "--move", 2)
    _where, other = seat(run, "race-records")
    request = request_of(other, "records")
    write_all(other, rival())
    before = kit.fingerprint(other)
    parsed = ask(run, other, request)
    return told(refused(r, number, untouched, mezo_memory.LOST["archive-move"])
                + refused(parsed, versions(other)[-1][0], kit.fingerprint(other) == before, mezo_memory.LOST["records"]), r, parsed)


def case_new_chat(run) -> tuple:
    where, db = seat(run, "new-chat")
    kit.write_rows(db, "UPDATE read_cursors SET last_read_id=30 WHERE reader_role=?", OWNER)
    kit.write_rows(db, "INSERT INTO phoenix_read_marks (role, at, read_mark, how, actor) VALUES (?, ?, 10, 'save', ?)",
                   OWNER, OLD_AT, OWNER)
    r, _number, untouched = raced(run, where, db, "save-phoenix.py", "--body", NEW_TEXT, CLAUDE_CODE_SESSION_ID=CHAT)
    done = client(run, where, db, "save-phoenix.py", "--body", NEW_TEXT, CLAUDE_CODE_SESSION_ID=CHAT)
    mark = kit.read_rows(db, "SELECT last_read_id FROM read_cursors WHERE reader_role=?", OWNER)[0][0]
    chat = kit.read_rows(db, "SELECT role, cursor_before, cursor_after, source FROM chat_seen")
    snapshots = kit.read_rows(db, "SELECT read_mark, how, chat_id FROM phoenix_read_marks ORDER BY id")
    return told([
        ("отказ: отметка, чат и журнал не тронуты", r.code == 1 and untouched), ("отказ о возврате молчит", "→ #10" not in r.out),
        (f"сохранение вернуло отметку: {mark}", done.code == 0 and mark == 10 and "#30 → #10" in done.out),
        ("чат записан", chat == [(OWNER, 30, 10, "save-phoenix")]),
        ("снимок равен возвращённой отметке", snapshots[1:] == [(10, "save", CHAT)]
         and "запомнена отметка прочитанного #10" in done.out),
    ], r, done)


def case_twins(run) -> tuple:
    _where, db = seat(run, "twins", TWIN + PLAN + TWIN)
    ids = records(db, "id")
    for number, source in zip(ids, ("первый", "между", "второй"), strict=True):
        kit.write_rows(db, "UPDATE phoenix_records SET source=? WHERE id=?", source, number)
    r = do(run, db, "save", body=TWIN + NEW_PLAN + TWIN)
    after, same_ids = records(db, "source"), records(db, "id")
    more = do(run, db, "save", body=TWIN + NEW_PLAN + TWIN + TWIN)
    grown = records(db, "source")
    less = do(run, db, "save", body=TWIN + NEW_PLAN)
    dropped = less.data.get("records", {}).get("removed", [])
    _where, other = seat(run, "twins-filled", TWIN + PLAN + TWIN)      # поля — только у второго из двойников
    filled = records(other, "id")[2]
    kit.write_rows(other, "UPDATE phoenix_records SET source='рукой', expiry_cond='до пробы', alive='revoked', "
                          "revoked_note='снято' WHERE id=?", filled)
    fewer = do(run, other, "save", body=TWIN + NEW_PLAN)
    stayed = kit.read_rows(other, "SELECT id, source, expiry_cond, alive, revoked_note FROM phoenix_records WHERE body=?", TWIN)
    return told([
        (f"из двойников осталась запись с полями: {stayed}",
         fewer.code == 0 and stayed == [(filled, "рукой", "до пробы", "revoked", "снято")]),
        ("о каждой удалённой сказано, осталась ли такая же", [x.get("twin_kept") for x in dropped] == [False, True]),
        (f"поля по порядку: {after}", r.code == 0 and after == ["первый", None, "второй"]),
        ("номера прежние", [same_ids[0], same_ids[2]] == [ids[0], ids[2]]),
        (f"лишнему — поля двойника: {grown}", more.code == 0 and grown == ["первый", None, "второй", "первый"]),
        ("убраны последние, и они названы", records(db, "source") == ["первый", None]
         and [x["source"] for x in dropped] == ["второй", "первый"]),
    ], r, more, less, fewer)


def case_subject(run) -> tuple:
    _where, db = seat(run, "subject")
    first, second = records(db, "id")[:2]
    kit.write_rows(db, "UPDATE phoenix_records SET subject='предмет рукой' WHERE id=?", first)
    kit.write_rows(db, "UPDATE phoenix_records SET subject=? WHERE id=?", OLD_SUBJECT, second)
    r = do(run, db, "save", body=TEXT + "\nещё строка\n")
    names = records(db, "subject")
    return told([("названный рукой остался", r.code == 0 and names[0] == "предмет рукой"),
                 ("прежнее имя заменено нынешним", names[1] == NEW_SUBJECT)], r)


def old_versions(db: Path) -> list:
    """Двенадцать прежних версий раздела, самая длинная — вторая. → их номера."""
    kit.write_rows(db, "DELETE FROM phoenix_history")
    for n in range(12):
        body = f"версия {n}" + ("" if n != 1 else " длинная" * 200)
        kit.write_rows(db, "INSERT INTO phoenix_history (role, section, body, body_chars, saved_at, actor, reason) "
                           "VALUES (?, ?, ?, ?, ?, ?, 'save')", OWNER, SECTION, body, len(body), OLD_AT, OWNER)
    return [v[0] for v in versions(db)]


def case_versions(run) -> tuple:
    _where, db = seat(run, "versions")
    ids = old_versions(db)
    r = do(run, db, "save", body=NEW_TEXT)
    left, moved = [v[0] for v in versions(db)], versions(db, "phoenix_history_archive")
    return told([
        ("в истории последние десять и самая длинная", left == [ids[1], *ids[3:], r.data.get("version")]),
        ("прочие в архиве под своими номерами", [v[:2] for v in moved] == [(ids[0], "версия 0"), (ids[2], "версия 2")]),
        (f"ответ: унесено {r.data.get('archived')}", r.data.get("archived") == 2),
    ], r)


def case_restore(run) -> tuple:
    where, db = seat(run, "restore")
    ids = old_versions(db)
    do(run, db, "save", body=NEW_TEXT)
    listed = client(run, where, db, "save-phoenix.py", "--history")
    r = client(run, where, db, "save-phoenix.py", "--restore", ids[2])
    return told([("--history назвал версии в архиве", listed.code == 0 and "ещё 2 версий в архиве истории" in listed.out),
                 ("версия из архива возвращена", r.code == 0 and text_row(db)[0] == "версия 2"),
                 ("в истории сказано, что это возврат", versions(db)[-1][4] == f"restore {ids[2]}")], listed, r)


def case_broken_midway(run) -> tuple:
    checks, seen = [], []
    for cmd, table, step, keys in (
            ("save", "audit_log", "журнал", {"body": NEW_TEXT}), ("look", "audit_log", "журнал", {}),
            ("archive-move", "phoenix_history", "версия раздела",
             {"body": RIGHTS + LESSON, "moved": [{"topic": "План", "body": PLAN}]})):
        _where, db = seat(run, f"midway-{cmd}")
        kit.write_rows(db, f"CREATE TRIGGER bite_stop BEFORE INSERT ON {table} "
                           "BEGIN SELECT RAISE(ABORT, 'нарочный отказ посреди записи'); END")
        before = kit.fingerprint(db)
        r = do(run, db, cmd, **keys)
        seen.append(r)
        line = f"{mezo_memory.LOST[cmd]} — сбой на шаге «{step}»: "
        checks += [(f"{cmd}: код {r.code}, шаг назван", r.code == 70 and r.err.startswith(line) and "нарочный отказ" in r.err),
                   (f"{cmd}: база та же", kit.fingerprint(db) == before)]
    return told(checks, *seen)


def case_bad_requests(run) -> tuple:
    _where, db = seat(run, "bad")
    before = kit.fingerprint(db)
    save, no_seen = request_of(db, "save", body=NEW_TEXT), request_of(db, "save", body=NEW_TEXT)
    del no_seen["seen"]
    bad = [
        ("нет прочитанного", no_seen), ("подкоманды такой нет", {**save, "cmd": "merge"}),
        ("куски без прежних имён", {**save, "records": {"pieces": []}}), ("куски не названы вовсе", {**save, "records": 1}),
        ("версий держать ноль", {**save, "keep_versions": 0}), ("снимок с чужим именем", {**save, "snapshot": "seed"}),
        ("текст пуст", {**save, "body": " \n", "records": None}), ("чат без команд подсказок", {**save, "chat": CHAT}),
        ("взгляд без вида", request_of(db, "look", how=None)), ("переносить нечего", request_of(db, "archive-move", moved=[])),
        ("слоя такого нет", request_of(db, "record-layer", layer="cold")), ("номер не целое", request_of(db, "record-layer", ids=["1"])),
        ("полей не названо", request_of(db, "record-fields")),
    ]
    codes = [(name, ask(run, db, request).code) for name, request in bad]
    return told([(f"{name}: код {code}", code == 64) for name, code in codes]
                + [("база та же", kit.fingerprint(db) == before)])


def case_poor_base(run) -> tuple:
    where, db = seat(run, "poor")
    con = sqlite3.connect(str(db))
    for (view,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'view'").fetchall():
        con.execute(f'DROP VIEW "{view}"')
    con.execute("DROP TABLE phoenix_history_archive")
    con.commit()
    kept = client(run, where, db, "save-phoenix.py", "--body", TEXT + "\nещё строка\n")
    count = len(versions(db))
    for name in ("phoenix_records_fts", "phoenix_records", "phoenix_history", "phoenix_read_marks", "chat_seen",
                 "read_batch_voids"):
        con.execute(f"DROP TABLE {name}")
    con.execute("ALTER TABLE phoenix DROP COLUMN confirmed_at")
    con.commit()
    con.close()

    def body() -> str:
        return kit.read_rows(db, "SELECT body FROM phoenix")[0][0]

    r = client(run, where, db, "save-phoenix.py", "--body", NEW_TEXT, CLAUDE_CODE_SESSION_ID=CHAT)
    saved = body() == NEW_TEXT
    looked = do(run, db, "look")
    moved = do(run, db, "archive-move", body=RIGHTS + LESSON, moved=[{"topic": "План", "body": NEW_PLAN}])
    return told([
        (f"архива версий нет: версий {count}, сказано, что история не чистится",
         kept.code == 0 and count == 2 and "ИСТОРИЯ НЕ ЧИСТИТСЯ" in kept.err),
        ("текст записан", r.code == 0 and saved), ("сказано, что истории нет", "ИСТОРИИ НЕТ" in r.err),
        ("сказано, что записей нет", "слой записей памяти не заведён" in r.out),
        ("взгляду лечь некуда", looked.code == 0 and looked.data["looked"] is False and looked.data["records"]["state"] == "no-table"),
        ("перенос без версии", moved.code == 0 and moved.data["version"] is None and body() == RIGHTS + LESSON),
    ], kept, r, looked, moved)


def case_outcomes(run) -> tuple:
    where, db = seat(run, "outcomes")
    (where / "body").write_text(SAID_BODY, encoding="utf-8")
    first = records(db, "id")[0]
    lost = mezo_memory.LOST["save"]
    clients = {"save-phoenix.py": ("--body", NEW_TEXT), "memory-archive.py": ("--move", 2),
               "memory-records.py": ("--revoke", first, "--why", "проба")}
    other_total = {"dry_run": False, "saved_at": OLD_AT, "version": 2, "archived": 0, "looked": True, "touch": [], "mark": [],
                   "records": {"state": "done", "before": 3, "total": 9, "kept": 9, "added": 0, "removed": []},
                   "stored": {"chars": len(NEW_TEXT), "sha256": mezo_memory.text_sha(NEW_TEXT)}}
    rows = [
        *((f"{tool}: ответ не разобран", tool, (0, "не JSON\n", ""), 7, "исход неизвестен") for tool in clients),
        ("ответ о другом числе записей", "save-phoenix.py", (0, json.dumps(other_total) + "\n", ""), 7, "исход неизвестен"),
        ("сбой после фиксации", "save-phoenix.py", (70, "", "запись состоялась, но ответ о ней собрать не удалось\n"), 7,
         "исход неизвестен"),
        ("сбой до фиксации", "save-phoenix.py", (70, "", f"{lost} — сбой на шаге «журнал»: проба\n"), 70, f"⛔ {lost} — сбой"),
        ("отказ", "save-phoenix.py", (1, "", f"{lost}: проба\n"), 1, f"⛔ {lost}: проба"),
        ("служба старше клиента", "save-phoenix.py", (64, "", "такого тела нет\n"), 64, "служба не приняла запрос"),
        ("службы не стало к записи", "save-phoenix.py", (69, "", "служба не найдена\n"), 69, "скажи владельцу"),
    ]
    checks, seen = [], []
    for name, tool, said, code, words in rows:
        r = client(run, where, db, tool, *clients[tool], kind="fake", MEMORY_SAID=json.dumps(said))
        seen.append(r)
        checks.append((f"{name}: код {r.code}", r.code == code and words in r.err and "Traceback" not in r.err))
    alone = kit.copy_scripts(run.root / f"no-service-{len(run._dirs)}", run.broken)
    put_memory_tools(alone)
    for tool in clients:
        r = kit.run_py(alone / tool, ["--db", db, "--role", OWNER, "--section", SECTION, *clients[tool]],
                       env=run.env(where, MEZO_ROLE=OWNER), cwd=where)
        seen.append(r)
        checks.append((f"{tool}: службы нет — код {r.code} уже на чтении", r.code == 69 and "служба не найдена" in r.err))
    checks.append(("база та же, что до вызовов", text_row(db)[0] == TEXT and len(versions(db)) == 1))
    return told(checks, *seen)


def case_lost_fields(run) -> tuple:
    where, db = seat(run, "lost-fields")
    kit.write_rows(db, "UPDATE phoenix_records SET source='чат пробы', layer='warm' WHERE body=?", PLAN)
    r = client(run, where, db, "save-phoenix.py", "--body", NEW_TEXT)
    where, other = seat(run, "lost-twins", TWIN + PLAN + TWIN + TWIN)
    for number, source in zip(records(other, "id"), ("первый", None, "второй", "первый"), strict=True):
        kit.write_rows(other, "UPDATE phoenix_records SET source=? WHERE id=?", source, number)
    twins = client(run, where, other, "save-phoenix.py", "--body", TWIN + PLAN)
    return told([("итог записей", r.code == 0 and "сохранили номер 2 · новых 1 · удалено 1 · осиротевших полей 1" in r.out),
                 ("запись названа первой строкой и слоем", "🔸 «## План»  [слой был: warm]" in r.out),
                 ("из двух удалённых двойников назван один", twins.code == 0 and twins.out.count("🔸 «## Повтор»") == 1
                  and "сохранили номер 2 · новых 0 · удалено 2 · осиротевших полей 1" in twins.out)], r, twins)


def case_foreign_hand(run) -> tuple:
    _where, db = seat(run, "foreign-hand")
    first = records(db, "id")[0]
    before = kit.fingerprint(db)
    tries = [do(run, db, cmd, actor=OTHER, **keys) for cmd, keys in (
        ("archive-move", {"body": RIGHTS + LESSON, "moved": [{"topic": "План", "body": PLAN}]}), ("records", {}),
        ("record-fields", {"id": first, "source": "чужое"}), ("record-revoke", {"id": first}), ("record-layer", {"ids": [first]}))]
    same = kit.fingerprint(db) == before
    r = do(run, db, "save", actor=OTHER, body=NEW_TEXT)
    return told([(f"коды {[t.code for t in tries]}", all(t.code == 1 and "роль разбирает только свою" in t.err for t in tries)),
                 ("база та же", same),
                 ("сохранение чужой рукой: версия её помнит", r.code == 0 and versions(db)[-1][3] == OTHER)], *tries, r)


def case_with_note(run) -> tuple:
    where, db = seat(run, "with-note")
    kit.write_rows(db, REFUSE_RECORDS)
    text = where / "state.md"
    text.write_text(NEW_TEXT, encoding="utf-8", newline="\n")
    r = kit.run_py(run.scripts("real") / "write-message.py",
                   ["--db", db, "--role", OWNER, "--to", OTHER, "--body", "проба: память вместе с запиской", "--save-state", text],
                   env=run.env(where, MEZO_ROLE=OWNER), cwd=where)
    notes = kit.read_rows(db, "SELECT COUNT(*) FROM messages WHERE writer_role=?", OWNER)[0][0]
    where, other = seat(run, "with-note-unknown")
    (where / "body").write_text(GARBLED_BODY, encoding="utf-8")
    text = where / "state.md"
    text.write_text(NEW_TEXT, encoding="utf-8", newline="\n")
    vague = kit.run_py(run.scripts("fake") / "write-message.py",
                       ["--db", other, "--role", OWNER, "--to", OTHER, "--body", "проба: исход неизвестен", "--save-state", text],
                       env=run.env(where, MEZO_ROLE=OWNER, MEMORY_REAL_SERVICE=json.dumps(service_command(run))), cwd=where)
    written = kit.read_rows(other, "SELECT COUNT(*) FROM messages WHERE writer_role=?", OWNER)[0][0]
    return told([(f"код {r.code}, записок {notes}", r.code == 0 and notes == 1),
                 ("текст памяти записан", text_row(db)[0] == NEW_TEXT),
                 ("строка о сбое записей с командой — в выводе", bool(FAILURE_LINE.search(r.out))),
                 (f"исход неизвестен: код {vague.code}, записок {written}", vague.code == 4 and written == 1),
                 ("так и сказано, и велено прочитать раздел", "СОХРАНЕНА ЛИ ПАМЯТЬ, НЕИЗВЕСТНО: §state" in vague.err
                  and "прочитай раздел" in vague.err),
                 ("«не сохранена» не сказано", "НЕ СОХРАНЕНА" not in vague.err.upper())], r, vague)


def case_hour(run) -> tuple:
    where, db = run.base("hour")
    year = int(kit.read_rows(db, "SELECT strftime('%Y', 'now')")[0][0])
    text = DATED + PLAN

    def told_on(cmd: str, day: datetime.date) -> Answer:
        return do(run, db, cmd, body=text, records=records_tool.request_part(text, day)) if cmd == "save" \
            else do(run, db, cmd, records=records_tool.request_part(text, day))

    seen, hours = [], []
    for cmd, day in (("save", datetime.date(year, 12, 24)), ("look", datetime.date(year, 12, 25)),
                     ("look", datetime.date(year + 1, 12, 26))):
        seen.append(told_on(cmd, day))
        hours.append(records(db, "happened_at"))
    return told([
        (f"коды {[r.code for r in seen]}", all(r.code == 0 for r in seen)),
        (f"накануне — прошлый год: {hours[0]}", hours[0] == [f"{year - 1}-12-25", None]),
        (f"в самый день — нынешний: {hours[1]}", hours[1] == [f"{year}-12-25", None]),
        (f"через год — прежний: {hours[2]}", hours[2] == [f"{year}-12-25", None]),
    ], *seen)


def case_lock(run) -> tuple:
    for attempt in range(1, LOCK_TRIES + 1):
        (ok, detail), held = lock_once(run, attempt)
        if ok or held <= SERVICE_WAITS:
            return ok, detail
    return False, f"базу {LOCK_TRIES} раза подряд держали дольше предела службы ({held:.1f} с > {SERVICE_WAITS} с) · {detail}"


def lock_once(run, attempt: int) -> tuple:
    """Одна постановка ㉔ → (исход, сколько секунд дольше всех держали базу, считая от вызова службы)."""
    rows = []
    for cmd, keys in (("save", {"body": NEW_TEXT}), ("look", {}), ("records", {}),
                      ("archive-move", {"body": RIGHTS + LESSON, "moved": [{"topic": "План", "body": PLAN}]})):
        where, db = seat(run, f"lock{attempt}-{cmd}")
        request = request_of(db, cmd, **keys)
        twin = where / "twin.db"
        shutil.copyfile(db, twin)
        write_all(twin, rival())
        rows.append((cmd, db, twin, request))
    holders = []
    for _cmd, db, _twin, _request in rows:
        holder = sqlite3.connect(str(db), isolation_level=None)
        holder.execute("BEGIN IMMEDIATE")
        holders.append(holder)
    with ThreadPoolExecutor(len(rows)) as pool:
        called = time.monotonic()
        calls = [pool.submit(ask, run, db, request) for _cmd, db, _twin, request in rows]
        time.sleep(LOCK_HELD)
        waited = [not call.done() for call in calls]
        for holder in holders:
            for sql, params in rival():
                holder.execute(sql, params)
            holder.execute("COMMIT")
            holder.close()
        held = time.monotonic() - called
        answers = [call.result() for call in calls]
    checks = [(f"до конца чужой записи ответов нет: {waited}", all(waited))]
    for (cmd, db, twin, _request), r in zip(rows, answers, strict=True):
        number = kit.read_rows(twin, "SELECT MAX(id) FROM phoenix_history")[0][0]
        checks += [(f"{cmd}: {name}", ok) for name, ok in refused(
            r, number, kit.fingerprint(db) == kit.fingerprint(twin), mezo_memory.LOST[cmd])]
    return told(checks, *answers), held


def case_disk(run) -> tuple:
    chat = {"chat": CHAT, "reader_script": "read-messages.py", "db_option": "", "dbq": "db-q.py"}
    checks, seen = [], []
    for tag, step, failure, keys in (
            ("chat", "проверка нового чата", DISK_ON_CHATS, {**chat, "touch": True}),
            ("mark", "снимок отметки прочитанного", DISK_ON_CHATS, {**chat, "snapshot": "save"}),
            ("records", "записи раздела", DISK_ON_RECORDS, {})):
        _where, db = seat(run, f"disk-{tag}")
        write_all(db, [
            ["UPDATE read_cursors SET last_read_id=30 WHERE reader_role=?", [OWNER]],
            ["INSERT INTO phoenix_read_marks (role, at, read_mark, how, actor) VALUES (?, ?, 10, 'save', ?)",
             [OWNER, OLD_AT, OWNER]], *([sql, []] for sql in failure)])
        before = kit.fingerprint(db)
        r = ask(run, db, request_of(db, "save", body=NEW_TEXT, **keys), Run.copy_exe)
        seen.append(r)
        line = f"{mezo_memory.LOST['save']} — сбой на шаге «{step}»: "
        checks += [(f"{step}: код {r.code}, шаг и причина названы",
                    r.code == 70 and r.err.startswith(line) and "disk I/O error" in r.err),
                   (f"{step}: база та же", kit.fingerprint(db) == before)]
    return told(checks, *seen)


CASES = dict(zip(CASE_NAMES, (
    case_save, case_look, case_archive, case_records, case_fields, case_layer, case_records_failure, case_race_save,
    case_race_look, case_race_archive, case_new_chat, case_twins, case_subject, case_versions, case_restore, case_broken_midway,
    case_bad_requests, case_poor_base, case_outcomes, case_lost_fields, case_foreign_hand,
    case_with_note, case_hour, case_lock, case_disk),
    strict=True))


# ═══ ПРОГОН И СУД ═══════════════════════════════════════════════════════════════════════════════════════════
def run_all(run, only: str | None = None) -> dict:
    """Случай → (прошёл ли, подробность); сбой самого случая — его провал, а не трасса."""
    results = {}
    for case, func in CASES.items():
        if only is not None and case not in only:
            continue
        try:
            results[case] = func(run)
        except Exception as e:  # noqa: BLE001
            results[case] = False, f"сбой случая: {e.__class__.__name__}: {str(e)[:200]}"
    return results


def anchored(folder: Path, breaks: dict) -> None:
    """Образец каждой поломки обязан встретиться в своём файле ровно один раз — иначе ломать нечего."""
    for name, (file, anchor, _replacement, _cases) in breaks.items():
        if file is None:
            continue
        n = (folder / file).read_bytes().decode("utf-8").replace("\r\n", "\n").count(anchor)
        if n != 1:
            raise kit.Refused(f"поломку «{name}» вложить некуда: образец встретился в {file} {n} раз, а нужно ровно 1 — "
                              f"{anchor.strip()[:90]!r}")


def broken_run(stand, name: str, real_exe: Path, broken_exe: Path):
    if name in SERVICE_BREAKS:
        return Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
    file, anchor, replacement, _cases = CLIENT_BREAKS[name]
    text = (kit.SCRIPTS / file).read_bytes().decode("utf-8").replace("\r\n", "\n")
    return Run(stand, f"break-{name}", {file: text.replace(anchor, replacement)}, real_exe)


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка записи памяти ролей через службу контура")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: MemoryWriteBody*.cs службы ({kit.SERVICE_DIR}) и клиенты save-phoenix.py, memory-archive.py, "
          "memory-records.py, write-message.py")
    try:
        real_exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
    except mezo_wall.WallError as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: настоящей службы нет: {e}. Это не «провал» и не «принята».")
    try:
        extra = {f"вставка в копию {n}": (*edit, set()) for n, edit in enumerate([SWITCH_HELPER, *DISK_EDITS])}
        anchored(kit.SERVICE_DIR, {**extra, **SERVICE_BREAKS})
        anchored(kit.SCRIPTS, CLIENT_BREAKS)
        stand = kit.Stand(mezo_stand.new("bite-memory-write-"), real_exe, "")
        stand.build_bases()
        mezo_stand.seed_roles(stand.full_db, [OWNER, OTHER, THIRD])
        edits = [SWITCH_HELPER, *DISK_EDITS] + [b[:3] for b in SERVICE_BREAKS.values() if b[0]]
        broken_exe = mezo_stand.build_broken_service(kit.SCRIPTS / kit.CLIENT, edits, stand.root / "broken-service")
    except (kit.Refused, mezo_stand.BrokenServiceRefused) as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kit.plain(str(e))[:400]}. Это не «провал» и не «принята».")

    Run.copy_exe = broken_exe
    results = run_all(Run(stand, "clean", {}, real_exe))
    for case, (ok, detail) in results.items():
        print(f"{'✅' if ok else '🔴'} {case} {CASE_NAMES[case]}\n   {kit.plain(detail)}")
    failed = [case for case, (ok, _d) in results.items() if not ok]
    if any(name in SERVICE_BREAKS for name in names):
        control = run_all(Run(stand, "control", {}, broken_exe, exe_is_broken=True))
        off = [case for case, (ok, _d) in control.items() if not ok]
        print(f"\n   контроль: копия службы с поломками без переключателя — {'провалила ' + ' '.join(off) if off else 'как чистая'}")
        for case in off:
            print(f"   {case}: {kit.plain(control[case][1])}")
        failed += [f"контроль-{case}" for case in off]

    caught = 0
    judged = "".join(case for case in CASES if case not in ONLY_CLIENT)
    for name in names:
        expected = (SERVICE_BREAKS.get(name) or CLIENT_BREAKS.get(name))[3]
        broken = run_all(broken_run(stand, name, real_exe, broken_exe),
                         CLIENT_CASES if name in CLIENT_BREAKS else judged)
        fell = {case for case, (ok, _d) in broken.items() if not ok}
        caught += fell == expected
        print(f"{'✅' if fell == expected else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(fell)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}")
        if fell != expected:
            for case in sorted(fell | expected):
                print(f"   {case}: {kit.plain(broken[case][1])}")
        elif fell:      # чем именно поймана: провал по посторонней причине виден читателю
            case = min(fell)
            print(f"   {case}: {kit.plain(broken[case][1])[:200]}")

    good = not failed and caught == len(names)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено "
          f"{sum(ok for ok, _d in results.values())} из {len(CASES)}" + (f", провалено {' '.join(failed)}" if failed else "")
          + f" · нарочных поломок провалили ровно свои случаи {caught} из {len(names)}")
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
