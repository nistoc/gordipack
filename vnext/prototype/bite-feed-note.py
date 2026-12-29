#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""bite-feed-note.py — приёмка переноса записи записки (scripts/write-message.py) в тело feed-write службы.

    python vnext/prototype/bite-feed-note.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-feed-note.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Тонкий клиент scripts/write-message.py и тело feed-write службы, подкоманда note
(vnext/service/GordiWall/FeedWriteBody.Note.cs). Скрипт проверяет, ставит подпись, собирает запрос и печатает; служба
пишет одной транзакцией и отвечает одной строкой JSON, по которой скрипт печатает. Судится обе стороны: что легло в
базу (строки таблиц) и что напечатал скрипт по ответу службы. База — своя, во временном каталоге mezo_stand: файл
схемы пакета (самый свежий schema/mezosync_v*.sql) и все шаги STEPS из scripts/schema_step_order.py, затем посев
(ниже); каждый случай пишет в свою копию. Испытуемое зовётся программой из КОПИИ каталога scripts пакета. Живой базы
приёмка не касается.

СЛУЖБА. Нужна собранная служба пакета для текущих исходников (mezo_wall.locate от scripts/write-message.py пакета).
Её нет — приёмка отказывает кодом 2 до первого случая и до заведения стенда: судить перенос записи без службы нечем,
а «принята» с пропусками здесь была бы ложью — каждый случай пишет через службу. Приёмка службу НЕ собирает.
Кроме настоящей службы, у клиента бывают ещё два вида:
  подставная ... рядом с копией scripts лежит wall-origin.txt, называющий интерпретатор Python; в каталоге случая —
                 файл «body»: пишет строку ленты по запросу и отвечает мусором вместо JSON (случай ⑩) либо
                 тем, что задано переменной FEED_FAKE_REPLY, — код 70 со строкой отказа и без неё (случай ⑮),
                 ответ холостого прогона вместе со строкой, записанной в живой файл базы (случай ⑯). Рядом лежит файл
                 «read»: чтение базы подставная служба передаёт настоящей;
  никакая ...... wall-origin.txt называет файл службы, которого нет: поиск службы отказывает (случай ⑪).

ПОСЕВ. Роли ALPHA (пишет), BETA, GAMMA — живые, с отметкой прочтения; у ALPHA отметка прочтения старая, а своих записок
нет: для признака «адресат не подавал признаков жизни» она спит. В ленте — корень треда (BETA) и ответ на него (GAMMA)
со строкой message_thread; в архиве по возрасту (messages_archive) — объявление под номером ARCHIVED_ID.

Случаи (строка итога на каждый, всего 18). Пишет роль ALPHA:
  ①  записка с --to BETA --cc GAMMA --tags — код 0; одна строка ленты (автор, приоритет, addressed_by=field, время строки
     = время подписи); адресаты to/cc в message_addressee; статус роли вторым шагом — «записка #N: первая строка»;
     скрипт напечатал число адресатов и «OK #N» с тегами строки
  ②  ответ на записку из архива с --resolves — resolved=1 у неё В АРХИВЕ; message_thread (N, цель, цель, answer, field);
     предупреждения «resolved НЕ проставлен» нет
  ③  ответ на ответ (лента) с --resolves — тред от корня (COALESCE по треду цели), resolved=1 у цели в ленте
  ④  --resolves на номер, которого нет нигде — код 0, записка легла, resolved не проставлен никому, предупреждение есть
  ⑤  --task — строка message_task (N, задача, field)
  ⑥  --reviewed двух писем — две строки bridge_reviewed (имя, ALPHA, N, время) и две строки «⚖️ разбор записан» по порядку
  ⑦  --poll без записки — статус роли записан, строк ленты нет, строка «[poll] … обновлён»
  ⑧  --ack, три исхода: объявление из архива — подтверждено; оно же ещё раз — «уже был проставлен ранее», строка одна;
     номер, которого нет, — «такой ноты нет», записка при этом легла
  ⑨  одна транзакция: в базе нет message_addressee, записка с --to, --reply-to и --task — код 70, строка потока ошибок
     начинается словами «записка НЕ записана», ни строки ленты, ни треда, ни задачи не прибавилось
  ⑩  исход неизвестен (подставная служба записала и ответила мусором) — код 6, слова «исход неизвестен — посмотри ленту»,
     записка в базе одна; повтор той же записки без --again — код 3 (проверка дубля), записка всё ещё одна
  ⑪  службы нет — код 69, ни одной новой строки, слова «записка НЕ записана; скажи владельцу живым словом»
  ⑫  холостой прогон — код 0, ни строки ленты, ни статуса роли; назван номер, который записка получила бы; строка
     холостого прогона и строка его завершения — по одной (служба печатает свои, скрипт их не повторяет)
  ⑬  записка самому себе (--to ALPHA), обычная отправка и холостой прогон — пишущий ни разу не назван молчащим адресатом
  ⑭  сбой второго шага (триггер базы отказывает статусу «записка #…») — код 0, записка легла, статуса нет, предупреждение
     «статус роли НЕ обновлён (<причина словами>) — записка записана», имени типа исключения в выводе нет
  ⑮  подставная служба ответила кодом 70. Первая строка её потока ошибок не начинается словами «записка НЕ
     записана», а строку ленты она записала — исход неизвестен: код 6, слова «исход неизвестен — посмотри ленту»,
     строка «служба: код 70», записка в базе одна, повтор без --again — код 3. Первая строка — «записка НЕ
     записана: …», строки ленты нет — отказ: код 70, строка службы как есть, записок не прибавилось
  ⑯  холостой прогон на подставной службе: адресатов скрипт проверяет ПОСЛЕ записи и по живому файлу. Адресат молчит —
     предупреждение «не подавал признаков жизни» есть; служба во время записи добавила в живой файл строку от имени
     адресата — предупреждения нет
  ⑰  разбор кода write-message.py, без запуска: в main вызов службы один, и прямо перед ним стоит закрытие
     соединения без условия — во время записи скрипт базу не держит
  ⑱  --task называет состояние карточки: чужая на проверке — «состояние карточки она не меняет — in_review» и команда
     смены с --foreign, своя открытая и карточка без владельца — «open» и команда без него; состояния в базе прежние, а
     команды, исполненные как напечатаны, их меняют, код 0. Карточки нет — «в базе нет», записка легла. Холостой прогон —
     «привязалась бы» в обоих случаях.
     Строка стоит выше числа адресатов: «OK #N» остаётся на прежнем месте от конца вывода

Нарочные поломки (BREAKS) — каждая обязана провалить ровно названные случаи:
  addressee-kind-swapped ..... служба: адресат «to» пишется как «cc» и наоборот                     → ①
  resolves-live-only ......... служба: цель --resolves ищется только в живой ленте                   → ②
  thread-no-coalesce ......... служба: тред ответа — сама цель, тред цели не читается                 → ③
  missing-resolves-claimed ... служба: цели нет нигде, а ответ говорит «resolved проставлен»          → ④
  task-skipped ............... служба: связь с задачей не пишется                                     → ⑤
  reviewed-wrong-role ........ служба: отметка разбора пишется без имени роли                         → ⑥
  poll-skipped ............... служба: статус по --poll не пишется                                    → ⑦
  ack-already-ignored ........ служба: повторное подтверждение не узнаётся                            → ⑧
  partial-commit ............. служба: при сбое записанное фиксируется, а не откатывается            → ⑨
  dry-writes-live ............ служба: холостой прогон пишет в живой файл                             → ⑫ ⑱
  status-failure-fatal ....... служба: сбой второго шага отменяет ответ (код 70)                      → ⑭
  unknown-read-as-failure .... write-message.py: исход неизвестен назван отказом (код 1)              → ⑩ ⑮
  no-service-code-1 .......... write-message.py: службы нет — код 1 вместо 69                         → ⑪
  dry-lines-twice ............ write-message.py: строки холостого прогона службы не отсеяны           → ⑫
  self-not-excluded .......... write-message.py: пишущий не исключён из проверки молчащих адресатов   → ⑬
  any-70-refused ............. write-message.py: любой код 70 принят за отказ службы                  → ⑮
  addressees-before-write .... write-message.py: молчащие адресаты посчитаны до записи                → ⑯
  dry-read-held .............. write-message.py: чтение закрывается только при настоящей отправке     → ⑰
  card-state-silent .......... write-message.py: строка о карточке из --task не печатается            → ⑱
  missing-card-as-usual ...... write-message.py: карточки нет, а сказано, что состояние не прочитано  → ⑱
  card-state-constant ........ write-message.py: состояние любой карточки названо «open»              → ⑱
  foreign-key-lost ........... write-message.py: в команде для чужой карточки нет --foreign           → ⑱
  card-base-lost ............. write-message.py: в команде нет --db — она меняет другую базу          → ⑱
  empty-owner-named .......... write-message.py: у карточки без владельца напечатан пустой --foreign  → ⑱

ПОЛОМКИ СЛУЖБЫ — ОДНОЙ СБОРКОЙ, как у bite-feed-broadcast.py: копию исходников с поломками собирает
mezo_stand.build_broken_service, копии клиента её подставляет mezo_stand.point_client_to. Все поломки службы вложены в
одну копию, и каждая включается своим значением переменной среды BITE_FEED_NOTE_BREAK (клиент передаёт среду службе).
Помощник BiteBroken первой правкой (SWITCH_EDITS) вкладывается в копию FeedWriteBody.Note.cs. Без переменной копия
обязана вести себя как чистая служба — это сверяет контрольный прогон всех случаев на ней («контроль», строкой без знака
исхода); не сошлось — провал приёмки. Поломки клиента правят копию write-message.py, служба при них — настоящая.
Образец поломки не нашёлся или нашёлся не один раз — «НЕ ЗАПУСТИЛАСЬ», код 2 (проверяется до прогона). Копия службы с
поломками не собралась — так же: это не «поймана» и не «прошла».

КОДЫ: 0 — все случаи и все поломки; 1 — нет; 2 — не смогла мерить (нет службы, нет образца, база не строится).

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS), без
признаков сессии и без BITE_FEED_NOTE_BREAK вызывающего; домашняя и временная папки — внутри каталога случая,
PYTHONIOENCODING=utf-8, MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER — каталог случая.

⚖️ ГРАНИЦЫ: не судится, откуда служба берёт время строки ленты (из запроса или своё): оба стоят в одной секунде, и
различить их нечем — случай ① сверяет только, что время строки совпадает с подписью; отказ службы старше клиента
(код 64 на подкоманду note) и база, занятая дольше пяти секунд, здесь не воспроизводятся.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shlex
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
CLIENT = "write-message.py"
BODY_NAME = "feed-write"
SWITCH_ENV = "BITE_FEED_NOTE_BREAK"   # какая поломка копии службы включена
DROP_ENV = {"CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID",
            "CLAUDE_CODE_EXECPATH", SWITCH_ENV}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)

ROLE, PEER, THIRD = "ALPHA", "BETA", "GAMMA"
ARCHIVED_ID = 900001          # объявление в архиве по возрасту (в живой ленте номера до него не дорастут)
MISSING_ID = 900009           # номера нет ни в ленте, ни в архиве, ни в ретро-импорте
TASK_ID = 77
POLL_TEXT = "занята приёмкой записи"
LETTERS = ("letter-a.md", "letter-b.md")
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
LOST = "записка НЕ записана"
UNKNOWN_LINE = "исход неизвестен — посмотри ленту; повтор без --again поймает проверка дубля (код 3)"
FOREIGN_70 = "сбой вне тела: ответ оборван"   # код 70 без строки отказа: легла ли записка, неизвестно
REFUSAL_70 = LOST + ": база занята"            # строка отказа службы: от вызова в базе ничего нет
NO_SERVICE_WORDS = "записка НЕ записана; скажи владельцу живым словом"
SLEEP_HEAD = "АДРЕСАТ НЕ ПОДАВАЛ ПРИЗНАКОВ ЖИЗНИ"
DRY_HEAD = "⟨ХОЛОСТОЙ ПРОГОН⟩ база НЕ изменится"
DRY_FINISH_HEAD = "⟨ХОЛОСТОЙ ПРОГОН ЗАВЕРШЁН⟩"
STATUS_REFUSAL = "нарочный отказ статуса"

FAKE_BODY = '''# -*- coding: utf-8 -*-
"""Подставное тело службы приёмки bite-feed-note.py: `python body <имя тела> --request <файл>`.
Дописывает запрос в журнал FEED_FAKE_LOG, пишет строку ленты так, как её написала бы служба, и отвечает мусором вместо
одной строки JSON: исход для клиента неизвестен, а записка в базе есть. Задана переменная
FEED_FAKE_REPLY (JSON: code, out, err, write — писать ли строку ленты, без поля — да, и sql — команды для живого
файла базы, исполняются до ответа) — отвечает ею."""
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
reply = json.loads(os.environ.get("FEED_FAKE_REPLY") or "null")
note = request.get("note")
if note is not None and not request.get("dry_run") and (reply is None or reply.get("write", True)):
    con = sqlite3.connect(request["db"])
    con.execute("INSERT INTO messages (writer_role, body_md, tags, priority, timestamp) VALUES (?, ?, ?, ?, ?)",
                (request["role"], note["body"], note["tags"], note["priority"], note["timestamp"]))
    con.commit()
    con.close()
for statement in (reply or {}).get("sql", []):
    con = sqlite3.connect(request["db"])
    con.execute(statement)
    con.commit()
    con.close()
if reply is not None:
    sys.stdout.buffer.write(reply.get("out", "").encode("utf-8"))
    sys.stderr.buffer.write(reply.get("err", "").encode("utf-8"))
    sys.exit(reply["code"])
print('{"id": ')
sys.exit(0)
'''

# Чтение базы у подставной службы: вопросы и ответы идут настоящей службе и обратно без изменений
FAKE_READ = "import subprocess, sys\nsys.exit(subprocess.run([{exe!r}, 'read']).returncode)\n"

# ═══ НАРОЧНЫЕ ПОЛОМКИ ══════════════════════════════════════════════════════════════════════════════════════
# Правка копии исходников, без которой поломки службы не включить: помощник BiteBroken в FeedWriteBody.Note.cs.
# Каждая правка — (файл в GordiWall, образец, замена); образец обязан встретиться в файле ровно один раз.
NOTE = "FeedWriteBody.Note.cs"
LINE_ANCHOR = '    private static string Line(string text) => text.Replace("\\r", " ").Replace("\\n", " ");\n'
SWITCH_EDITS = [
    (NOTE, LINE_ANCHOR, LINE_ANCHOR
     + "\n    /// <summary>Нарочная поломка приёмки bite-feed-note.py: включена, когда переменная среды равна её имени."
       "</summary>\n"
     + f'    private static bool BiteBroken(string name) => Environment.GetEnvironmentVariable("{SWITCH_ENV}") == name;\n'),
]
# Поломка службы: имя → (файл в GordiWall, образец, замена, случаи). Все вкладываются в ОДНУ копию исходников; каждая
# действует, только когда BITE_FEED_NOTE_BREAK равна её имени.
SERVICE_BREAKS = {
    "addressee-kind-swapped": (
        NOTE, "                            conn.Execute(InsertAddressee, noteId, name, kind);\n",
        "                            conn.Execute(InsertAddressee, noteId, name,\n"
        "                                         BiteBroken(\"addressee-kind-swapped\") ? (kind == \"to\" ? \"cc\" : \"to\") : kind);\n",
        {"①"}),
    "resolves-live-only": (
        NOTE, "                        if (FindNote(conn, target) is { } source)\n",
        "                        if (FindNote(conn, target) is { } source\n"
        "                            && !(BiteBroken(\"resolves-live-only\") && source.Table != \"messages\"))\n",
        {"②"}),
    "thread-no-coalesce": (
        NOTE, "                        conn.Execute(InsertThread, noteId, replyTo, replyTo, replyTo, \"answer\", \"field\");\n",
        "                        conn.Execute(InsertThread, noteId, replyTo, BiteBroken(\"thread-no-coalesce\") ? -1L : replyTo,\n"
        "                                     replyTo, \"answer\", \"field\");\n",
        {"③"}),
    "missing-resolves-claimed": (
        NOTE, "                        else resolves = \"missing\";\n",
        "                        else resolves = BiteBroken(\"missing-resolves-claimed\") ? \"set\" : \"missing\";\n",
        {"④"}),
    "task-skipped": (
        NOTE, "                        conn.Execute(InsertTask, noteId, taskId, \"field\");\n",
        "                        if (!BiteBroken(\"task-skipped\")) conn.Execute(InsertTask, noteId, taskId, \"field\");\n",
        {"⑤"}),
    "reviewed-wrong-role": (
        NOTE, "                        conn.Execute(InsertReviewed, name, a.Role, noteId);\n",
        "                        conn.Execute(InsertReviewed, name, BiteBroken(\"reviewed-wrong-role\") ? \"\" : a.Role, noteId);\n",
        {"⑥"}),
    "poll-skipped": (
        NOTE, "                    conn.Execute(UpsertPoll, a.Role, poll);\n",
        "                    if (!BiteBroken(\"poll-skipped\")) conn.Execute(UpsertPoll, a.Role, poll);\n",
        {"⑦"}),
    "ack-already-ignored": (
        NOTE, "                    else if (conn.One(AckSeen, ackId, a.Role) is not null) ack = \"already\";\n",
        "                    else if (!BiteBroken(\"ack-already-ignored\") && conn.One(AckSeen, ackId, a.Role) is not null)\n"
        "                        ack = \"already\";\n",
        {"⑧"}),
    "partial-commit": (
        NOTE, "                try { conn.Rollback(); } catch (SqliteException) { }\n"
              "                return Refuse(io, lost, step, e);\n",
        "                try { if (BiteBroken(\"partial-commit\")) conn.Commit(); else conn.Rollback(); }\n"
        "                catch (SqliteException) { }\n"
        "                return Refuse(io, lost, step, e);\n",
        {"⑨"}),
    "dry-writes-live": (
        NOTE, "            conn = CardsCommon.Conn(io, a.Db, dry: a.DryRun, writes: true);\n",
        "            conn = CardsCommon.Conn(io, a.Db, dry: a.DryRun && !BiteBroken(\"dry-writes-live\"), writes: true);\n",
        {"⑫", "⑱"}),
    "status-failure-fatal": (
        NOTE, "                    status = \"failed\";\n",
        "                    if (BiteBroken(\"status-failure-fatal\")) return Refuse(io, lost, \"статус роли\", e);\n"
        "                    status = \"failed\";\n",
        {"⑭"}),
}
# Поломка клиента: правится копия write-message.py, служба — настоящая
CLIENT_BREAKS = {
    "unknown-read-as-failure": (
        "    sys.exit(UNKNOWN_OUTCOME_CODE)\n",
        "    sys.exit(1)  # нарочная поломка: исход неизвестен назван отказом\n", {"⑩", "⑮"}),
    "no-service-code-1": (
        "    sys.exit(NO_SERVICE_CODE)\n",
        "    sys.exit(1)  # нарочная поломка: службы нет, а код — общий отказ\n", {"⑪"}),
    "dry-lines-twice": (
        "                 if not (dry and (line == dryrun.BANNER or line.startswith(DRY_FINISH_HEAD)))]\n",
        "                 if True]  # нарочная поломка: строки холостого прогона службы не отсеяны\n", {"⑫"}),
    "self-not-excluded": (
        "    _named = [r for r in (_to_names or []) + (_cc_names or []) if r != args.role]\n",
        "    _named = (_to_names or []) + (_cc_names or [])  # нарочная поломка: пишущий не исключён\n", {"⑬"}),
    "any-70-refused": (
        "    elif code in (1, 64) or (code == 70 and err_lines and err_lines[0].startswith(lost)):\n",
        "    elif code in (1, 64) or code == 70:  # нарочная поломка: любой код 70 принят за отказ службы\n", {"⑮"}),
    "addressees-before-write": (
        "    conn.close()\n    _answer = _write_by_service(_request)\n",
        "    early = sleeping_addressees(conn, [r for r in _to_names or [] if r != args.role])\n"
        "    globals()['sleeping_addressees'] = lambda *_: early  # нарочная поломка: адресаты посмотрены до записи\n"
        "    conn.close()\n    _answer = _write_by_service(_request)\n", {"⑯"}),
    "dry-read-held": (
        "    conn.close()\n    _answer = _write_by_service(_request)\n",
        "    if not args.dry_run:  # нарочная поломка: чтение закрывается только при настоящей отправке\n"
        "        conn.close()\n    _answer = _write_by_service(_request)\n", {"⑰"}),
    "card-state-silent": (
        "    if msg_id is not None and _card_line:\n",
        "    if False:  # нарочная поломка: строка о карточке не печатается\n", {"⑱"}),
    "missing-card-as-usual": (
        "    if why:\n        return f\"⚠️ карточка #",
        "    if why or card is None:  # нарочная поломка: «карточки нет» сказано как «не прочитано»\n        return f\"⚠️ карточка #",
        {"⑱"}),
    "card-state-constant": (
        "    state, owner = card\n",
        "    state, owner = \"open\", card[1]  # нарочная поломка: состояние не из базы\n", {"⑱"}),
    "foreign-key-lost": (
        "f\" --foreign {owner}\" if (owner or role)",
        "\"\" if (owner or role)", {"⑱"}),
    "card-base-lost": (
        """ --db "{Path(db).resolve().as_posix()}" '""",
        """ '""", {"⑱"}),
    "empty-owner-named": (
        "if (owner or role).upper() != role.upper()",
        "if (owner or \"\").upper() != role.upper()", {"⑱"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

CASE_NAMES = {
    "①": "записка с адресатами и тегами — строка ленты, адресаты, статус роли вторым шагом, «OK #N»",
    "②": "ответ на записку из архива с --resolves — resolved в архиве, тред от цели",
    "③": "ответ на ответ с --resolves — тред от корня (COALESCE), resolved у цели в ленте",
    "④": "--resolves на номер, которого нет, — записка легла, resolved никому, предупреждение",
    "⑤": "--task — связь записки с задачей",
    "⑥": "--reviewed двух писем — две отметки разбора и две строки «разбор записан»",
    "⑦": "--poll без записки — статус роли записан, строк ленты нет",
    "⑧": "--ack: подтверждено · уже было · такой ноты нет",
    "⑨": "одна транзакция: нет message_addressee — код 70, «записка НЕ записана», ничего не прибавилось",
    "⑩": "исход неизвестен — код 6, записка одна; повтор без --again — код 3",
    "⑪": "службы нет — код 69, ничего не записано, «скажи владельцу живым словом»",
    "⑫": "холостой прогон — ничего не записано, номер назван, строки холостого прогона по одной",
    "⑬": "записка самому себе — пишущий не назван молчащим ни в обычной отправке, ни в холостом прогоне",
    "⑭": "сбой второго шага — код 0, записка легла, причина словами, а не именем типа",
    "⑮": "код 70 без строки отказа службы — исход неизвестен, код 6; со строкой отказа — код 70 как есть",
    "⑯": "холостой прогон: адресаты проверены после записи и по живому файлу",
    "⑰": "разбор кода: перед вызовом службы соединение закрывается без условия",
    "⑱": "--task называет состояние карточки и говорит, что записка его не меняет; карточки нет — предупреждение",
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
    return f" · вывод: {plain(text[-300:])}" if text else ""


def run_py(script: Path, args, *, env: dict, cwd: Path, timeout: int = 180) -> Ran:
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


def count(db: Path, table: str) -> int:
    return read_rows(db, f"SELECT COUNT(*) FROM {table}")[0][0]


def last_id(db: Path) -> int:
    return read_rows(db, "SELECT COALESCE(MAX(id), 0) FROM messages")[0][0]


def next_id(db: Path) -> int:
    """Номер, который получила бы следующая строка ленты (AUTOINCREMENT: больший из счётчика и наибольшего номера)."""
    seq = read_rows(db, "SELECT COALESCE(MAX(seq), 0) FROM sqlite_sequence WHERE name = 'messages'")[0][0]
    return max(seq, last_id(db)) + 1


def new_rows(db: Path, after: int) -> list:
    return read_rows(db, "SELECT id, writer_role, body_md, tags, priority, timestamp, addressed_by, broadcast "
                         "FROM messages WHERE id > ? ORDER BY id", after)


def status_of(db: Path, role: str) -> list:
    return read_rows(db, "SELECT status, updated_at FROM role_status WHERE role = ?", role)


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
class Stand:
    """Общее для всех прогонов: база с посевом и подставное тело."""

    def __init__(self, root: Path, real_exe: Path):
        self.root = root
        self.real_exe = real_exe
        self.body = root / "body"
        self.body.write_text(FAKE_BODY, encoding="utf-8")
        self.read = root / "read"
        self.read.write_text(FAKE_READ.format(exe=str(real_exe)), encoding="utf-8")
        self.db = root / "base" / "full.db"
        self.root_id = self.answer_id = 0

    def build_base(self) -> None:
        """База «файл схемы + все шаги STEPS»: шаги пакета применены по порядку своими программами; затем посев."""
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
        need = ("messages", "messages_archive", "message_thread", "message_task", "message_addressee",
                "bridge_reviewed", "role_status", "broadcast_acks", "roles", "read_cursors")
        have = {row[0] for row in read_rows(self.db, "SELECT name FROM sqlite_master WHERE type = 'table'")}
        lacking = [t for t in need if t not in have]
        if lacking:
            raise Refused(f"в базе из схемы и шагов пакета нет таблиц: {', '.join(lacking)} — записке писать некуда")
        self.seed()

    def seed(self) -> None:
        try:
            mezo_stand.seed_roles(self.db, [ROLE, PEER, THIRD])
        except SystemExit as e:
            raise Refused(f"роли на свою базу не легли: {e}") from e
        con = sqlite3.connect(str(self.db))
        try:
            # ALPHA спит: отметка прочтения старая, своих записок нет (случай ⑬ различает только так)
            con.execute("UPDATE read_cursors SET updated_at = '2000-01-01 00:00:00' WHERE reader_role = ?", (ROLE,))
            self.root_id = con.execute(
                "INSERT INTO messages (writer_role, body_md, timestamp) VALUES (?, ?, datetime('now', '-2 hours'))",
                (PEER, "корень треда приёмки")).lastrowid
            self.answer_id = con.execute(
                "INSERT INTO messages (writer_role, body_md, timestamp) VALUES (?, ?, datetime('now', '-1 hours'))",
                (THIRD, "ответ на корень треда")).lastrowid
            con.execute("INSERT INTO message_thread (message_id, reply_to, thread_id, kind, linked_by) "
                        "VALUES (?, ?, ?, 'answer', 'field')", (self.answer_id, self.root_id, self.root_id))
            con.execute("INSERT INTO messages_archive (id, writer_role, timestamp, body_md, broadcast, moved_by, rule) "
                        "VALUES (?, ?, datetime('now', '-60 days'), ?, 1, 'bite-feed-note.py', 'посев приёмки')",
                        (ARCHIVED_ID, PEER, "объявление, унесённое в архив"))
            con.commit()
        finally:
            con.close()


def load_steps() -> list:
    import importlib.util
    spec = importlib.util.spec_from_file_location("schema_step_order_for_feed_note", SCRIPTS / "schema_step_order.py")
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
        """real — настоящая служба (или копия с поломками); garbage — подставная; none — службы нет."""
        if kind in self._dirs:
            return self._dirs[kind]
        d = copy_scripts(self.root / f"scripts-{kind}", self.changed)
        if kind == "garbage":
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

    def base(self, tag: str) -> tuple[Path, Path]:
        """Каталог случая и база программы в нём (копия базы стенда)."""
        self._n += 1
        where = self.root / f"{self._n:02d}-{tag}"
        (where / "copy").mkdir(parents=True)
        db = where / "copy" / "mezosync.db"
        shutil.copyfile(self.stand.db, db)
        shutil.copyfile(self.stand.body, where / "body")
        shutil.copyfile(self.stand.read, where / "read")
        return where, db

    def env(self, where: Path, **extra) -> dict:
        switch = {SWITCH_ENV: self.switch} if self.switch else {}
        return case_env(where, container=where, **switch, **extra)

    def write(self, where: Path, db: Path, *args, kind: str = "real", **extra_env) -> Ran:
        """write-message.py ролью ALPHA в базу db; args — остальные ключи."""
        return run_py(self.scripts(kind) / CLIENT, ["--db", db, "--role", ROLE, *args],
                      env=self.env(where, **extra_env), cwd=where)


def said(flag: bool) -> str:
    return "да" if flag else "НЕТ"


def judged(r: Ran, checks: dict, facts: str = "") -> tuple:
    """(True / False, подробность): все проверки случая сошлись; несошедшиеся названы поимённо."""
    bad = [name for name, ok in checks.items() if not ok]
    detail = f"код {r.code}" + (f" · {facts}" if facts else "")
    if bad:
        return False, detail + " · не сошлось: " + "; ".join(bad) + tail(r)
    return True, detail + " · сошлось: " + ", ".join(checks)


def ok_line(n: int, tags: str) -> str:
    return f"OK #{n} [{ROLE}] tags={tags} priority=normal"


def one_note(r: Ran, db: Path, before: int) -> tuple:
    """Ровно одна новая строка ленты — (строка, None); иначе (None, отказ случая)."""
    rows = new_rows(db, before)
    if len(rows) != 1:
        return None, (False, f"код {r.code}, новых строк ленты {len(rows)} (ждали 1){tail(r)}")
    return rows[0], None


# ═══ СЛУЧАИ: каждый → (True / False, подробность) ═══════════════════════════════════════════════════════════
def case_note(run: Run) -> tuple:
    where, db = run.base("note")
    before = last_id(db)
    title = "проба записки: строка ленты и адресаты"
    r = run.write(where, db, "--body", title, "--to", PEER, "--cc", THIRD, "--tags", "проба")
    row, refused = one_note(r, db, before)
    if refused:
        return refused
    n, writer, body, tags, priority, stamp, addressed_by, broadcast = row
    addressees = set(read_rows(db, "SELECT role, kind, linked_by FROM message_addressee WHERE message_id = ?", n))
    status = status_of(db, ROLE)
    return judged(r, {
        "код 0": r.code == 0,
        "строка ленты (автор, приоритет, addressed_by, не всем)": (writer, priority, addressed_by, broadcast)
        == (ROLE, "normal", "field", 0),
        "тело и тег": body.startswith(title) and "проба" in json.loads(tags or "[]"),
        "время строки — время подписи": bool(STAMP.match(stamp or ""))
        and body.rstrip().endswith(f"— {ROLE} {stamp[:16]} UTC"),
        "адресаты to и cc": addressees == {(PEER, "to", "field"), (THIRD, "cc", "field")},
        "статус роли вторым шагом": len(status) == 1 and status[0][0] == f"записка #{n}: {title}"
        and bool(STAMP.match(status[0][1] or "")),
        "вывод: число адресатов": "адресатов: 2 — to 1 · cc 1" in r.out,
        "вывод: OK #N": ok_line(n, tags) in r.out,
        "без предупреждения о статусе": "статус роли НЕ обновлён" not in r.err,
    }, f"строка #{n}, адресатов {len(addressees)}, статус {status[0][0] if status else 'нет'!r}")


def case_resolves_archive(run: Run) -> tuple:
    where, db = run.base("resolves-archive")
    before = last_id(db)
    r = run.write(where, db, "--body", "проба: снимаю объявление из архива", "--to", PEER,
                  "--reply-to", ARCHIVED_ID, "--resolves")
    row, refused = one_note(r, db, before)
    if refused:
        return refused
    n = row[0]
    resolved = read_rows(db, "SELECT resolved FROM messages_archive WHERE id = ?", ARCHIVED_ID)
    thread = read_rows(db, "SELECT reply_to, thread_id, kind, linked_by FROM message_thread WHERE message_id = ?", n)
    return judged(r, {
        "код 0": r.code == 0,
        "resolved у цели в архиве": resolved == [(1,)],
        "тред от цели": thread == [(ARCHIVED_ID, ARCHIVED_ID, "answer", "field")],
        "без предупреждения «resolved НЕ проставлен»": "resolved НЕ проставлен" not in r.err,
        "вывод: OK #N": ok_line(n, row[3]) in r.out,
    }, f"resolved в архиве {resolved}, тред {thread}")


def case_resolves_chain(run: Run) -> tuple:
    where, db = run.base("resolves-chain")
    st = run.stand
    before = last_id(db)
    r = run.write(where, db, "--body", "проба: ответ на ответ", "--to", PEER, "--reply-to", st.answer_id, "--resolves")
    row, refused = one_note(r, db, before)
    if refused:
        return refused
    n = row[0]
    resolved = read_rows(db, "SELECT resolved FROM messages WHERE id = ?", st.answer_id)
    thread = read_rows(db, "SELECT reply_to, thread_id, kind, linked_by FROM message_thread WHERE message_id = ?", n)
    return judged(r, {
        "код 0": r.code == 0,
        "тред от корня": thread == [(st.answer_id, st.root_id, "answer", "field")],
        "resolved у цели в ленте": resolved == [(1,)],
        "без предупреждения «resolved НЕ проставлен»": "resolved НЕ проставлен" not in r.err,
    }, f"тред {thread} (корень {st.root_id}), resolved у цели {resolved}")


def case_resolves_missing(run: Run) -> tuple:
    where, db = run.base("resolves-missing")
    before = last_id(db)
    r = run.write(where, db, "--body", "проба: снимаю то, чего нет", "--to", PEER, "--reply-to", MISSING_ID, "--resolves")
    row, refused = one_note(r, db, before)
    if refused:
        return refused
    marked = (read_rows(db, "SELECT COUNT(*) FROM messages WHERE resolved = 1")[0][0]
              + read_rows(db, "SELECT COUNT(*) FROM messages_archive WHERE resolved = 1")[0][0])
    warning = f"--resolves: записки #{MISSING_ID} нет ни в ленте, ни в архиве — resolved НЕ проставлен"
    return judged(r, {
        "код 0": r.code == 0,
        "resolved не проставлен никому": marked == 0,
        "предупреждение названо": warning in r.err,
        "вывод: OK #N": ok_line(row[0], row[3]) in r.out,
    }, f"строк с resolved=1: {marked}, предупреждение {said(warning in r.err)}")


def case_task(run: Run) -> tuple:
    where, db = run.base("task")
    before = last_id(db)
    r = run.write(where, db, "--body", "проба: связь с задачей", "--to", PEER, "--task", TASK_ID)
    row, refused = one_note(r, db, before)
    if refused:
        return refused
    links = read_rows(db, "SELECT task_id, linked_by FROM message_task WHERE message_id = ?", row[0])
    return judged(r, {
        "код 0": r.code == 0,
        "связь с задачей": links == [(TASK_ID, "field")],
        "вывод: OK #N": ok_line(row[0], row[3]) in r.out,
    }, f"связи {links}")


def case_reviewed(run: Run) -> tuple:
    where, db = run.base("reviewed")
    before = last_id(db)
    r = run.write(where, db, "--body", "проба: разобрал два письма", "--to", PEER, "--reviewed", ",".join(LETTERS))
    row, refused = one_note(r, db, before)
    if refused:
        return refused
    n = row[0]
    marks = read_rows(db, "SELECT file_name, role, note_id, at FROM bridge_reviewed ORDER BY file_name")
    lines = [f"⚖️ разбор записан: {name} — прочёл {ROLE}, нота #{n}" for name in LETTERS]
    at = [r.out.find(line) for line in lines]
    return judged(r, {
        "код 0": r.code == 0,
        "две отметки разбора": [(f, role, note) for f, role, note, _at in marks] == [(name, ROLE, n) for name in LETTERS],
        "время отметок": all(STAMP.match(m[3] or "") for m in marks),
        "вывод: обе строки по порядку": all(i >= 0 for i in at) and at == sorted(at),
    }, f"отметок {len(marks)}, строк вывода {sum(i >= 0 for i in at)}")


def case_poll(run: Run) -> tuple:
    where, db = run.base("poll")
    before = last_id(db)
    r = run.write(where, db, "--poll", POLL_TEXT)
    status = status_of(db, ROLE)
    return judged(r, {
        "код 0": r.code == 0,
        "статус роли записан": len(status) == 1 and status[0][0] == POLL_TEXT and bool(STAMP.match(status[0][1] or "")),
        "строк ленты не прибавилось": last_id(db) == before,
        "вывод: heartbeat обновлён": f"[poll] {ROLE}: heartbeat обновлён ({len(POLL_TEXT)} симв.)" in r.out,
    }, f"статус {status[0][0] if status else 'нет'!r}")


def case_ack(run: Run) -> tuple:
    where, db = run.base("ack")
    before = last_id(db)
    r1 = run.write(where, db, "--body", "проба: подтверждаю объявление", "--to", PEER, "--ack", ARCHIVED_ID)
    r2 = run.write(where, db, "--body", "проба: подтверждаю объявление ещё раз", "--to", PEER, "--ack", ARCHIVED_ID)
    r3 = run.write(where, db, "--body", "проба: подтверждаю то, чего нет", "--to", PEER, "--ack", MISSING_ID)
    acks = read_rows(db, "SELECT message_id, acked_at FROM broadcast_acks WHERE role = ? ORDER BY message_id", ROLE)
    notes = len(new_rows(db, before))
    last = Ran(r3.code, r1.out + r2.out + r3.out, r1.err + r2.err + r3.err)
    return judged(last, {
        "коды 0 0 0": (r1.code, r2.code, r3.code) == (0, 0, 0),
        "три записки легли": notes == 3,
        "подтверждение одно и из архива": [m for m, _at in acks] == [ARCHIVED_ID]
        and all(STAMP.match(at or "") for _m, at in acks),
        "вывод: подтверждено": f"[ack] broadcast #{ARCHIVED_ID} подтверждён ролью {ROLE}" in r1.out,
        "вывод: уже было": f"[ack] #{ARCHIVED_ID}: уже был проставлен ранее — без изменений" in r2.out,
        "вывод: такой ноты нет": f"⚠️ ACK #{MISSING_ID}: такой ноты нет — ACK НЕ проставлен, нота записана" in r3.err,
    }, f"коды {r1.code} {r2.code} {r3.code}, записок {notes}, подтверждений {len(acks)}")


def case_one_transaction(run: Run) -> tuple:
    where, db = run.base("no-addressee")
    con = sqlite3.connect(str(db))
    try:
        con.execute("DROP TABLE message_addressee")
        con.commit()
    finally:
        con.close()
    st = run.stand
    before = (last_id(db), count(db, "message_thread"), count(db, "message_task"))
    r = run.write(where, db, "--body", "проба: адресатам некуда лечь", "--to", PEER, "--reply-to", st.root_id,
                  "--task", TASK_ID)
    after = (last_id(db), count(db, "message_thread"), count(db, "message_task"))
    first = [line for line in r.err.splitlines() if line.startswith(LOST)]
    return judged(r, {
        "код 70": r.code == 70,
        "строка начинается «записка НЕ записана»": bool(first),
        "ни строки ленты, ни треда, ни задачи": after == before,
        "без трассировки": "Traceback" not in r.err,
    }, f"строк ленты/треда/задач до {before}, после {after}")


def fake_log(where: Path) -> list:
    log = where / "fake-log.jsonl"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def case_unknown(run: Run) -> tuple:
    where, db = run.base("unknown")
    log = where / "fake-log.jsonl"
    before = last_id(db)
    body = "проба: ответ службы оборван"
    r1 = run.write(where, db, "--body", body, "--to", PEER, kind="garbage", FEED_FAKE_LOG=log)
    after_first = len(new_rows(db, before))
    r2 = run.write(where, db, "--body", body, "--to", PEER, kind="garbage", FEED_FAKE_LOG=log)
    calls = fake_log(where)
    both = Ran(r2.code, r1.out + r2.out, r1.err + r2.err)
    return judged(both, {
        "код 6": r1.code == 6,
        "слова «исход неизвестен»": UNKNOWN_LINE in r1.err,
        "записка в базе одна": after_first == 1,
        "повтор без --again — код 3": r2.code == 3,
        "после повтора записка всё ещё одна": len(new_rows(db, before)) == 1,
        "записать службу просили один раз, отказ повтору посчитан": [c.get("argv") for c in calls] == [[BODY_NAME]] * 2
        and [c.get("request", {}).get("cmd") for c in calls] == ["note", "refusal"],
    }, f"коды {r1.code} и {r2.code}, записок {len(new_rows(db, before))}, вызовов службы {len(calls)}")


def case_code_70(run: Run) -> tuple:
    """Код 70 — отказ, только когда первая строка службы начинается словами «записка НЕ записана»; иначе исход
    неизвестен: записка могла лечь."""
    where, db = run.base("code-70")
    before = last_id(db)
    body = "проба: служба ответила кодом 70"
    foreign = json.dumps({"code": 70, "out": "", "err": FOREIGN_70 + "\n", "write": True}, ensure_ascii=False)
    refusal = json.dumps({"code": 70, "out": "", "err": REFUSAL_70 + "\n", "write": False}, ensure_ascii=False)
    r1 = run.write(where, db, "--body", body, "--to", PEER, kind="garbage", FEED_FAKE_REPLY=foreign)
    after_first = len(new_rows(db, before))
    r2 = run.write(where, db, "--body", body, "--to", PEER, kind="garbage", FEED_FAKE_REPLY=foreign)
    r3 = run.write(where, db, "--body", body + " — вторая записка", "--to", PEER, kind="garbage",
                   FEED_FAKE_REPLY=refusal)
    every = Ran(r3.code, r1.out + r2.out + r3.out, r1.err + r2.err + r3.err)
    as_is = REFUSAL_70 in r3.err and "исход неизвестен" not in r3.err
    return judged(every, {
        "чужая первая строка — код 6": r1.code == 6,
        "слова «исход неизвестен»": UNKNOWN_LINE in r1.err,
        "строка «служба: код 70»": f"служба: код 70; ответ: {FOREIGN_70}" in r1.err,
        "записка в базе одна": after_first == 1,
        "повтор без --again — код 3": r2.code == 3,
        "строка отказа службы — код 70": r3.code == 70,
        "строка отказа как есть, слов «исход неизвестен» нет": as_is,
        "после отказа записок не прибавилось": len(new_rows(db, before)) == 1,
    }, f"коды {r1.code}, {r2.code} и {r3.code}, записок {len(new_rows(db, before))}")


SLEEPING_HEAD = "АДРЕСАТ НЕ ПОДАВАЛ ПРИЗНАКОВ ЖИЗНИ"


def case_addressees_after_write(run: Run) -> tuple:
    """Адресатов холостой прогон проверяет после записи и по живому файлу. Видно это по строке, которую подставная
    служба пишет в живой файл от имени адресата во время вызова: молчавший до вызова адресат после него не молчит."""
    where, db = run.base("dry-copy")
    con = sqlite3.connect(db)
    con.execute("DELETE FROM read_cursors WHERE reader_role = ?", (PEER,))
    con.execute("UPDATE messages SET timestamp = '2000-01-01 00:00:00' WHERE writer_role = ?", (PEER,))
    con.commit()
    con.close()
    before = last_id(db)
    answer = json.dumps({"dry_run": True, "id": next_id(db), "reviewed": [], "addressees": 1, "resolves": None,
                         "ack": None, "status": "set"}, ensure_ascii=False) + "\n"
    wake = ("INSERT INTO messages (writer_role, body_md, tags, priority, timestamp) "
            f"VALUES ('{PEER}', 'проба: адресат подал признак жизни', '[]', 'normal', datetime('now'))")
    quiet = json.dumps({"code": 0, "out": answer, "err": "", "write": False}, ensure_ascii=False)
    woke = json.dumps({"code": 0, "out": answer, "err": "", "write": False, "sql": [wake]}, ensure_ascii=False)
    r1 = run.write(where, db, "--body", "проба: холостой прогон, адресат молчит", "--to", PEER, "--dry-run",
                   kind="garbage", FEED_FAKE_REPLY=quiet)
    r2 = run.write(where, db, "--body", "проба: холостой прогон, адресат подал признак жизни", "--to", PEER,
                   "--dry-run", kind="garbage", FEED_FAKE_REPLY=woke)
    both = Ran(r2.code, r1.out + r2.out, r1.err + r2.err)
    finals = [sum(line.startswith(DRY_FINISH_HEAD) for line in (r.out + r.err).splitlines()) for r in (r1, r2)]
    return judged(both, {
        "оба кода 0": r1.code == 0 and r2.code == 0,
        "адресат молчит — предупреждение есть": SLEEPING_HEAD in r1.out + r1.err,
        "служба записала строку адресата в живой файл — предупреждения нет": SLEEPING_HEAD not in r2.out + r2.err,
        "в живом файле одна новая строка — её записала служба": len(new_rows(db, before)) == 1,
        "строка завершения холостого прогона — по одной в каждом вызове": finals == [1, 1],
    }, f"коды {r1.code} и {r2.code}, новых строк в живом файле {len(new_rows(db, before))}, строк завершения {finals}")


def case_read_closed_by_code(run: Run) -> tuple:
    """Разбор кода испытуемого клиента: в main вызов службы один, и прямо перед ним стоит закрытие соединения без
    условия. Ловит правку «закрывать чтение только при настоящей отправке»: вывод при ней прежний, а база во время
    записи открыта ещё и на чтение."""
    source = (run.scripts("garbage") / CLIENT).read_text(encoding="utf-8")
    main = next(node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name == "main")
    before = []
    for node in ast.walk(main):
        for field in ("body", "orelse", "finalbody"):
            block = getattr(node, field, None)
            if not isinstance(block, list):
                continue
            for i, stmt in enumerate(block):
                call = stmt.value if isinstance(stmt, ast.Assign) else None
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "_write_by_service":
                    before.append(ast.unparse(block[i - 1]) if i else "")
    return judged(Ran(0, "", ""), {
        "вызов службы в main один": len(before) == 1,
        "перед вызовом службы — закрытие соединения без условия": before == ["conn.close()"],
    }, f"перед вызовом службы стоит: {plain(' / '.join(text.splitlines()[0] for text in before if text) or 'ничего')}")


def case_no_service(run: Run) -> tuple:
    where, db = run.base("no-service")
    before = (last_id(db), len(status_of(db, ROLE)))
    r = run.write(where, db, "--body", "проба: службы нет", "--to", PEER, kind="none")
    after = (last_id(db), len(status_of(db, ROLE)))
    return judged(r, {
        "код 69": r.code == 69,
        "ничего не записано": after == before,
        "слова «скажи владельцу живым словом»": NO_SERVICE_WORDS in r.err,
        "без трассировки": "Traceback" not in r.err,
    }, f"строк ленты и статусов до {before}, после {after}")


def case_dry(run: Run) -> tuple:
    where, db = run.base("dry")
    before, expect = last_id(db), next_id(db)
    r = run.write(where, db, "--body", "проба: холостой прогон", "--to", PEER, "--dry-run")
    text = r.out + r.err
    heads = sum(line.startswith(DRY_HEAD) for line in text.splitlines())
    finals = sum(line.startswith(DRY_FINISH_HEAD) for line in text.splitlines())
    return judged(r, {
        "код 0": r.code == 0,
        "строк ленты не прибавилось": last_id(db) == before,
        "статуса роли нет": not status_of(db, ROLE),
        "номер назван": f"в копии получила бы номер {expect} " in r.out,
        "строка холостого прогона одна": heads == 1,
        "строка завершения одна": finals == 1,
    }, f"строк холостого прогона {heads}, завершения {finals}, ждали номер {expect}")


def case_self(run: Run) -> tuple:
    where1, db1 = run.base("self")
    r1 = run.write(where1, db1, "--body", "проба: записка самой себе", "--to", ROLE)
    where2, db2 = run.base("self-dry")
    r2 = run.write(where2, db2, "--body", "проба: записка самой себе, холостой прогон", "--to", ROLE, "--dry-run")
    both = Ran(r2.code, r1.out + r2.out, r1.err + r2.err)
    return judged(both, {
        "коды 0 и 0": (r1.code, r2.code) == (0, 0),
        "обычная отправка: пишущий не назван молчащим": SLEEP_HEAD not in r1.out,
        "холостой прогон: пишущий не назван молчащим": SLEEP_HEAD not in r2.out,
    }, f"коды {r1.code} и {r2.code}")


def case_status_failure(run: Run) -> tuple:
    where, db = run.base("status-failure")
    con = sqlite3.connect(str(db))
    try:
        con.execute("CREATE TRIGGER bite_feed_note_status BEFORE INSERT ON role_status "
                    "WHEN NEW.status LIKE 'записка #%' "
                    f"BEGIN SELECT RAISE(ABORT, '{STATUS_REFUSAL}'); END")
        con.commit()
    finally:
        con.close()
    before = last_id(db)
    r = run.write(where, db, "--body", "проба: статусу не дают лечь", "--to", PEER)
    row, refused = one_note(r, db, before)
    if refused:
        return refused
    warning = f"⚠️ статус роли НЕ обновлён ({STATUS_REFUSAL}) — записка записана"
    return judged(r, {
        "код 0": r.code == 0,
        "статуса роли нет": not status_of(db, ROLE),
        "причина словами": warning in r.err,
        "без имени типа исключения": "Exception" not in r.out + r.err,
        "вывод: OK #N": ok_line(row[0], row[3]) in r.out,
    }, f"предупреждение {said(warning in r.err)}")


def card_command(line: str) -> list:
    """Команда смены состояния, как её скопирует роль: слово в слово, только на месте «<СОСТОЯНИЕ>» — in_progress."""
    return shlex.split(line.partition(" Сменить: python ")[2].replace("<СОСТОЯНИЕ>", "in_progress"))


def case_card_state(run: Run) -> tuple:
    where, db = run.base("card-state")
    own, stray = TASK_ID + 1, TASK_ID + 2
    con = sqlite3.connect(str(db))
    try:
        con.executemany("INSERT INTO backlog (id, role, title, status) VALUES (?, ?, 'карточка приёмки', ?)",
                        [(TASK_ID, PEER, "in_review"), (own, ROLE, "open"), (stray, "", "open")])
        con.commit()
    finally:
        con.close()
    before = last_id(db)
    r = run.write(where, db, "--body", "проба: карточка чужая", "--to", PEER, "--task", TASK_ID)
    mine = run.write(where, db, "--body", "проба: карточка своя", "--to", PEER, "--task", own)
    nobody = run.write(where, db, "--body", "проба: карточка без владельца", "--to", PEER, "--task", stray)
    miss = run.write(where, db, "--body", "проба: карточки нет", "--to", PEER, "--task", MISSING_ID)
    dry = run.write(where, db, "--body", "проба: холостой прогон", "--to", PEER, "--task", TASK_ID, "--dry-run")
    dry_miss = run.write(where, db, "--body", "проба: холостой прогон без карточки", "--to", PEER, "--task", MISSING_ID, "--dry-run")
    added, states = new_rows(db, before), read_rows(db, "SELECT status FROM backlog ORDER BY id")
    lines = r.out.splitlines()
    at = next((i for i, line in enumerate(lines) if line.startswith(f"карточка #{TASK_ID}: записка привязана, ")), -1)
    theirs = lines[at] if at >= 0 else ""
    ours, none = (next((line for line in x.out.splitlines() if line.startswith(f"карточка #{n}: записка привязана, ")), "")
                  for x, n in ((mine, own), (nobody, stray)))
    # ключ --db случай от себя не подставляет: он обязан стоять в самой строке
    moved = [run_py(Path(words[0]), words[1:], env=run.env(where), cwd=where) for words in map(card_command, (theirs, ours, none)) if words]
    ran = (r, mine, nobody, miss, dry, dry_miss)
    return judged(Ran(miss.code, "".join(x.out for x in ran), "".join(x.err for x in (*ran, *moved))), {
        "коды записок 0": all(x.code == 0 for x in ran),
        "чужая карточка: состояние и команда": theirs.endswith(
            f' — in_review. Сменить: python "{run.scripts("real").resolve().as_posix()}/backlog.py" --db "{db.resolve().as_posix()}" '
            f"status {TASK_ID} <СОСТОЯНИЕ> --actor {ROLE} --foreign {PEER}"),
        "своя карточка: состояние и команда": " состояние карточки она не меняет — open. " in ours
                                              and ours.endswith(f" status {own} <СОСТОЯНИЕ> --actor {ROLE}"),
        "карточка без владельца: --foreign нет": none.endswith(f" status {stray} <СОСТОЯНИЕ> --actor {ROLE}"),
        "строка сразу над числом адресатов": at >= 0 and lines[at + 1].startswith("адресатов: "),
        "записки состояний не сменили": states == [("in_review",), ("open",), ("open",)],
        "карточки нет: предупреждение": f"⚠️ карточки #{MISSING_ID} в базе нет — проверь номер в --task; записка привязана" in miss.out,
        "холостой прогон: «привязалась бы»": f"карточка #{TASK_ID}: записка привязалась бы, " in dry.out
                                             and f"⚠️ карточки #{MISSING_ID} в базе нет — проверь номер в --task; записка привязалась бы" in dry_miss.out,
        "записок легло четыре": len(added) == 4,
        "команды из вывода меняют состояние": [x.code for x in moved] == [0, 0, 0]
                                              and read_rows(db, "SELECT status FROM backlog ORDER BY id") == [("in_progress",)] * 3,
    }, f"записок прибавилось {len(added)}, коды команд смены {[x.code for x in moved]}")


@dataclass
class Part:
    case: str
    real: bool       # True — случай идёт через настоящую службу (или её копию с поломками)
    func: object


PARTS = [Part("①", True, case_note), Part("②", True, case_resolves_archive), Part("③", True, case_resolves_chain),
         Part("④", True, case_resolves_missing), Part("⑤", True, case_task), Part("⑥", True, case_reviewed),
         Part("⑦", True, case_poll), Part("⑧", True, case_ack), Part("⑨", True, case_one_transaction),
         Part("⑩", False, case_unknown), Part("⑪", False, case_no_service), Part("⑫", True, case_dry),
         Part("⑬", True, case_self), Part("⑭", True, case_status_failure), Part("⑮", False, case_code_70),
         Part("⑯", False, case_addressees_after_write), Part("⑰", False, case_read_closed_by_code),
         Part("⑱", True, case_card_state)]


def run_part(part: Part, run: Run) -> tuple:
    """(исход «pass» · «fail», подробность)."""
    try:
        ok, detail = part.func(run)
    except mezo_stand.BrokenServiceRefused:
        raise
    except Exception as e:  # noqa: BLE001 — сбой самого случая называется его провалом, а не трассой
        return "fail", f"сбой случая: {e.__class__.__name__}: {plain(str(e))[:200]}"
    return ("pass" if ok else "fail"), detail


def print_case(case: str, state: str, detail: str) -> None:
    print(f"{'✅' if state == 'pass' else '🔴'} {case} {CASE_NAMES[case]}")
    print(f"   {plain(detail)}")


def anchored_service() -> list:
    """Правки копии исходников службы: помощник, затем все поломки. Образец не один — Refused."""
    edits = list(SWITCH_EDITS) + [(f, anchor, repl) for f, anchor, repl, _cases in SERVICE_BREAKS.values()]
    texts: dict = {}
    for name, anchor, repl in edits:
        path = SERVICE_DIR / name
        if name not in texts:
            texts[name] = path.read_bytes().decode("utf-8").replace("\r\n", "\n") if path.is_file() else ""
        n = texts[name].count(anchor)
        if n != 1:
            raise Refused(f"поломку службы вложить некуда: образец встретился в {name} {n} раз, а нужно ровно 1 — "
                          f"{anchor.strip().splitlines()[0][:90]!r}")
        # правки ложатся по очереди, как их положит build_broken_service: следующий образец ищется уже в правленом
        texts[name] = texts[name].replace(anchor, repl)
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
    ap = argparse.ArgumentParser(description="приёмка переноса записи записки в тело feed-write службы")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: {CLIENT} (копии из {SCRIPTS}) и тело {BODY_NAME} службы, подкоманда note ({SERVICE_DIR})")
    real_exe, real_why = find_real_service()
    if real_exe is None:
        # До первого случая и до стенда: каждый случай пишет через службу, мерить без неё нечего
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {plain(real_why)}. Приёмка службу не собирает; без собранной службы перенос записи "
              "судить нечем. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)
    print(f"   служба: настоящая — {real_exe}")
    try:
        service_edits = anchored_service()
        client_texts = {name: anchored_client(name) for name in CLIENT_BREAKS}
    except Refused as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)

    stand = Stand(mezo_stand.new("bite-feed-note-"), real_exe)
    try:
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
    if any(n in SERVICE_BREAKS for n in names):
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

    caught = 0
    caught_lines = []
    for name in names:
        service_break = name in SERVICE_BREAKS
        expected = SERVICE_BREAKS[name][3] if service_break else CLIENT_BREAKS[name][2]
        if service_break:
            run = Run(stand, f"break-{name}", {}, broken_exe, exe_is_copy=True, switch=name)
        else:
            run = Run(stand, f"break-{name}", {CLIENT: client_texts[name]}, real_exe)
        res = dict(results)
        for p in PARTS:
            # случаи без настоящей службы (⑩ ⑪) поломки службы не задевают — у них свой ответ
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
