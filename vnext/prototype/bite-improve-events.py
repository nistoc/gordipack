#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-improve-events.py — приёмка событий контура и их классов (план 16, этап 1).

    python vnext/prototype/bite-improve-events.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-improve-events.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Шаг схемы scripts/migrations/20261212-improve-events.py, тонкий клиент scripts/improve.py с телом
improve службы (vnext/service/GordiWall/ImproveBody.cs), молчаливый помощник записи scripts/mezo_improve.py и пять
мест отказа, которые он записывает: db-q.py (sql-error), read-messages.py (ack-refused), lease.py
(foreign-announcement — отказ живёт в процессе зовущего инструмента, здесь write-message.py), update-tools.py
(fetch-failed), save-phoenix.py (version-mismatch). Всё — на своей базе во временном каталоге mezo_stand: файл схемы
пакета (самый свежий schema/mezosync_v*.sql) и шаги STEPS из scripts/schema_step_order.py. Живой базы приёмка не
касается; программы зовутся из КОПИЙ каталога scripts пакета.

ТРИ СЛОЯ СЛУЖБЫ.
  настоящая ... сборка пакета для текущих исходников (mezo_wall.locate от scripts/improve.py пакета). Её нет — случаи
                и части случаев на ней печатают «НЕ ИЗМЕРЕНО» (третий исход, см. ниже). Приёмка службу НЕ собирает;
                нарочные поломки службы собирает mezo_stand.build_broken_service — только когда настоящая есть.
  подставная .. рядом с копией scripts лежит wall-origin.txt (законный путь mezo_wall.locate), называющий
                интерпретатор Python; в рабочем каталоге случая лежит файл «body» — подставное тело: дописывает
                полученный запрос в журнал случая, шумит в оба потока, ждёт и выходит названным кодом. Так видно, ЧТО
                помощник отдаёт телу improve и когда он молчит, — без сборки службы. Базу оно не открывает.
  службы нет .. копия scripts без wall-origin.txt вне дерева пакета: поиск службы отказывает.
Эталон «без записи события» — та же копия scripts, где mezo_improve.py заменён заглушкой (record_refusal ничего не
делает): код выхода и оба потока программы сличаются с ним после замены путей каталога и часа на метки (у
update-tools.py — и текста отказа git внутри его отказа, см. normalized).
ПОДТВЕРЖДЕНИЕ ПРОЧТЕНИЯ ДЕЛАЕТ СЛУЖБА (выпуск 20.12, ветка proto/feed-read-ack): отказ read-messages.py --ack даёт
тело feed-write (подкоманда read-ack), а событие пишет клиент после её ответа. Поэтому ⑦ read-messages меряется только
при настоящей службе: эталон — копия scripts с той же заглушкой помощника и адресом настоящей службы; у подставной
службы вызов тела feed-write подставное тело передаёт настоящей (переменная IMPROVE_FEED_EXE), а запрос improve, как
прежде, пишет в журнал. Без службы ⑦ read-messages и поломка read-messages-no-record — «НЕ ИЗМЕРЕНО». Так же ⑦
save-phoenix: сверку версии делает сам скрипт, но первое сохранение раздела, без которого сверять не с чем, пишет
служба (тело memory-write). И так же все случаи db-q.py (⑦ ⑨ ⑫ ⑭ ⑮ ⑯): строки ей отдаёт служба в режиме чтения
(gordi-wall read), и подставная служба чтение передаёт настоящей. ⑧ сличает
db-q.py и read-messages.py с эталоном без службы: у обоих код 69 и одна строка. Ожидания случаев не менялись.

Случаи (строка итога на каждый; у ⑦ — по строке на программу, всего 17):
  ① шаг схемы: применяется (три таблицы, указатель, строка журнала схемы); повтор отвечает «уже сведено», код 0,
     файл базы байт в байт тот же; --dry-run базу не трогает
  ② improve add пишет событие, заводит класс (состояние «новый», кто завёл) и строку журнала класса (пусто → new);
     второе событие того же класса строку журнала не добавляет
  ③ событие без класса (пустой и из пробелов) — код 1, слова «не назван класс», ни одной новой строки; запрос к телу
     без обязательного ключа — код 64, ни одной новой строки
  ④ счётчик класса равен COUNT(*) его событий после серии записей в три класса; второе событие класса — счётчик 2
  ⑤ list кратко (без строк событий) против --full (три последних под классом); --state new и --state assessed;
     show (заголовок, строки событий); несуществующий класс — код 1
  ⑥ add --dry-run базу не меняет: отпечаток файла и число строк до и после
  ⑦ пять мест отказа — по строке на программу: подставная служба получает РОВНО один запрос add с классом,
     программой, кодом, текстом, видом failure и источником tool, без ключа подтверждения, текста SQL и тела раздела;
     настоящая служба оставляет в базе РОВНО одно событие с теми же классом, программой и кодом (в живой базе
     контейнера — ни одного); код выхода и оба потока программы равны эталону. База — копия, MEZO_IMPROVE_TEST=1
     (у lease ещё MEZO_LEASE_TEST=1: объявление иначе действует только в живой базе; читает его служба, поэтому
     место отказа lease судится только при настоящей службе)
  ⑧ службы нет: у пяти программ код и оба потока равны эталону байт в байт, событий ноль; помощник напрямую —
     молчит и отвечает «не записано» сразу; подставная служба висит 30 с — помощник молча отвечает «не записано»
     через предел 10 с (окно приёмки 9–20 с)
  ⑨ база не живая и нет MEZO_IMPROVE_TEST — запроса нет (db-q целиком и помощник напрямую); MEZO_FORBID_LIVE=1 при живой
     базе — запроса нет даже с MEZO_IMPROVE_TEST (и при db=None); встречный: копия с MEZO_IMPROVE_TEST — запрос есть.
     Запрет — ровно значение «1», как в mezo_paths.live_db (этап 2 плана 16): случаи и прежде задавали «1», числа те же
  ⑩ живая база, названная через «..», другим регистром и коротким именем каталога (вида CONTAI~1), распознаётся как
     живая: запрос есть, его база — настоящий путь. Регистр и короткое имя — только на Windows; на Linux части
     печатают «не применимо» (путь другим регистром там — другой файл) и провалом не считаются; на томе Windows без
     коротких имён 8.3 — так же
  ⑪ отказ при явном ключе холостого прогона события не оставляет: save-phoenix --dry-run и write-message --dry-run под
     чужим объявлением (lease) — запроса нет; помощник напрямую при --dry-run и при сокращении --dry — нет;
     встречный: вызов как у update-tools в запуске-плане (без --apply, без --dry-run) — запрос есть
  ⑫ в тексте события db-q нет содержимого запроса: у ошибок near "…": syntax error и unrecognized token: "…" цитата
     заменена многоточием — у запросов, которые db-q отдала подставной службе, и у её функции event_text на настоящих
     текстах ошибок SQLite
  ⑬ статика: guard-wall-writers.py видит прямую SQL-запись в каждую из трёх таблиц событий (подложенное дерево; запись
     в чужую таблицу improve_notes — не находка), на дереве пакета находок нет; bite-wall-writers.py проходит
  ⑭ db-q: отказ, который сам назвал настоящие имена, события не оставляет — «no such column» с таблицей запроса,
     найденной в базе (напечатаны её столбцы), и «no such table» (напечатан перечень таблиц): запросов подставной
     службе 0, у настоящей событий 0; подсказка напечатана, код и оба потока равны эталону
  ⑮ db-q: «no such column» без таблицы в запросе (SELECT nope) — имён не названо, событие одно, как в ⑦
  ⑯ db-q: «no such column» у имени из WITH — напечатан перечень таблиц, столбцов не названо: событие одно, как в ⑦
  Случай ⑦ db-q зовёт ошибку без подсказки вовсе (SELECT abs() — «wrong number of arguments to function abs()»)

⚖️ ОТСТУПЛЕНИЯ ОТ ДОСЛОВНОГО ЗАДАНИЯ — ради правила «поломка проваливает РОВНО свой случай»:
  · «второе событие — счётчик 2» сверяет ④, а не ②: поломка приращения счётчика иначе провалила бы и ②;
  · сквозное «update-tools в запуске-плане событие оставляет» сверяет ⑦ update-tools (он и идёт планом); в ⑪ — тот же
    вызов помощника напрямую: удаление вызова записи в update-tools.py иначе провалило бы и ⑪;
  · ⑫ судит текст запросов, которые db-q отдала, и функцию event_text, а «запрос ровно один» — ⑦ db-q: удаление
    вызова в db-q.py иначе провалило бы и ⑫ (у запроса, которого нет, нет и текста);
  · ожидание с зависшей службой в ⑧ меряется на помощнике напрямую, а не через программу: иначе удаление вызова
    в той программе проваливало бы и ⑧.

Нарочные поломки (BREAKS) — каждая правит КОПИЮ файла (образец обязан встретиться ровно один раз) и обязана провалить
ровно названный случай; перезапускаются только части случаев, исполняющие сломанный файл, остальные берутся из
чистого прогона:
  class-not-required ...... ImproveBody.cs: убрана проверка «класс назван»            → ③  (сборка копии службы)
  counter-not-bumped ...... ImproveBody.cs: убрано приращение счётчика класса         → ④  (сборка копии службы)
  db-q-no-record .......... db-q.py: вызов записи события убран                       → ⑦ db-q ⑮ ⑯
  db-q-hint-always-named .. db-q.py: подсказка всегда отвечает «имена названы»        → ⑦ db-q ⑮ ⑯
  db-q-hinted-recorded .... db-q.py: событие пишется и при названных именах           → ⑭
  read-messages-no-record . read-messages.py: вызов записи убран                      → ⑦ read-messages
  lease-no-record ......... lease.py: вызов записи убран                              → ⑦ lease
  update-tools-no-record .. update-tools.py: вызов записи убран                       → ⑦ update-tools
  save-phoenix-no-record .. save-phoenix.py: вызов записи убран                       → ⑦ save-phoenix
  helper-speaks ........... mezo_improve.py: при отказе записи печатает причину в stderr → ⑧
  no-live-check ........... mezo_improve.py: база не живая — всё равно пишет          → ⑨
  no-forbid-check ......... mezo_improve.py: MEZO_FORBID_LIVE не смотрится            → ⑨
  no-dry-check ............ mezo_improve.py: ключ холостого прогона не смотрится      → ⑪
  step-no-already ......... шаг схемы: проверка «уже сведено» убрана                  → ①
⚠️ class-not-required ловится СЛОВАМИ: без проверки «класс назван» пустой ключ всё равно отвергает следующая
проверка — формы ключа (тот же код 1, ни одной строки, но слова «не по форме»). Защита двойная; ③ судит, что
отказ дан своими словами, — иначе поломка проходила бы незамеченной.
Образец не нашёлся или нашёлся не один раз — «НЕ ЗАПУСТИЛАСЬ», код 2 (проверяется до прогона, и без службы тоже).
Копия службы с поломкой не собралась — так же: это не «поймана» и не «прошла».

ТРЕТИЙ ИСХОД. Случаю (или части), которому нужна настоящая служба, при её отсутствии — «⚪ … пропущен: не
проверено: НЕ ИЗМЕРЕНО …»; поломки службы — так же. Всё прочее прошло — итог «✅ ПРИНЯТА — пройдено N, не проверено
M; код 2», пропуск объявлен mezo_stand.accepted_with_skips (обычай bite-tool-brevity.py). Там, где служба собрана
(CI), пропусков нет: код 0 — все случаи и все поломки; 1 — нет; 2 — не смогла мерить или часть не проверена.

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS) и без
признаков сессии, домашняя и временная папки — внутри каталога случая, MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER —
каталог случая. Иначе MEZO_ROLE, MEZO_FORBID_LIVE или MEZO_IMPROVE_TEST вызывающего меняли бы ответ.

⚖️ ГРАНИЦЫ: конкурентная запись двух «первых» событий одного класса, занятая база при записи события, отказ службы
кодом 70 и маска учётных данных в тексте здесь не проверяются; случай ⑩ с коротким именем в CI не идёт (задание
windows приёмок на службе не гоняет) — его меряет запуск на Windows с подставной службой.
"""
from __future__ import annotations

import argparse
import hashlib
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
GUARD_WRITERS = PACK / "vnext" / "tools" / "guard-wall-writers.py"
BITE_WRITERS = HERE / "bite-wall-writers.py"
STEP = "20261212-improve-events"
STEP_FILE = f"migrations/{STEP}.py"
STEP_OBJECTS = ("improve_classes", "improve_events", "improve_class_log", "improve_events_class")
TABLES = ("improve_classes", "improve_events", "improve_class_log")
SERVICE_TAG = "service"
FIVE = ("db-q.py", "read-messages.py", "lease.py", "update-tools.py", "save-phoenix.py")
HELPER = "mezo_improve.py"
LIMIT_WINDOW_S = (9.0, 20.0)          # окно ответа помощника при зависшей службе: предел помощника — 10 с
FAST_S = 5.0                          # «сразу»: службы нет — помощник отвечает быстрее этого
DROP_ENV = {"CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID",
            "CLAUDE_CODE_EXECPATH"}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)

STUB_HELPER = '''# -*- coding: utf-8 -*-
"""Эталон приёмки bite-improve-events.py: помощник записи события, который не делает ничего."""


def record_refusal(script_file, db, place, text, exit_code, *, program=None):
    return False
'''

FAKE_BODY = '''# -*- coding: utf-8 -*-
"""Подставное тело службы приёмки bite-improve-events.py: `python body improve --request <файл>`.
Дописывает запрос в журнал IMPROVE_FAKE_LOG одной строкой JSON, шумит в оба потока, ждёт IMPROVE_FAKE_SLEEP секунд
и выходит кодом IMPROVE_FAKE_CODE. Базу не открывает. Вызов другого тела передаёт настоящей службе (IMPROVE_FEED_EXE);
её нет — отвечает кодом 69, «службы нет»: чужой запрос в журнал improve не попадает."""
import json
import os
import sys
import time

args = sys.argv[1:]
feed = os.environ.get("IMPROVE_FEED_EXE")
if args[:1] != ["improve"]:
    # не тело improve (подтверждение прочтения — feed-write, память роли — memory-write) исполняет настоящая служба
    if not feed:
        sys.exit(69)
    import subprocess
    sys.exit(subprocess.run([feed, "body", *args]).returncode)
with open(args[args.index("--request") + 1], encoding="utf-8") as f:
    request = json.load(f)
log = os.environ.get("IMPROVE_FAKE_LOG")
if log:
    with open(log, "a", encoding="utf-8") as out:
        out.write(json.dumps({"argv": args[:2], "request": request}, ensure_ascii=False) + "\\n")
print("подставная служба: шум в поток вывода", flush=True)
print("подставная служба: шум в поток ошибок", file=sys.stderr, flush=True)
time.sleep(float(os.environ.get("IMPROVE_FAKE_SLEEP", "0")))
sys.exit(int(os.environ.get("IMPROVE_FAKE_CODE", "0")))
'''

FAKE_READ = '''# -*- coding: utf-8 -*-
"""Режим чтения у подставной службы приёмки bite-improve-events.py: разговор целиком ведёт настоящая (IMPROVE_FEED_EXE)."""
import os
import subprocess
import sys

feed = os.environ.get("IMPROVE_FEED_EXE")
sys.exit(subprocess.run([feed, "read"]).returncode if feed else 69)
'''

DRIVER = '''# -*- coding: utf-8 -*-
"""Приёмка bite-improve-events.py: помощник записи напрямую. python driver.py <каталог scripts> <настройка.json>"""
import json
import sys
import time

sys.path.insert(0, sys.argv[1])
with open(sys.argv[2], encoding="utf-8") as f:
    cfg = json.load(f)
sys.argv = cfg["argv"]
import mezo_improve
started = time.monotonic()
ret = mezo_improve.record_refusal(cfg["script"], cfg["db"], cfg["place"], cfg["text"], cfg["code"], **cfg["kw"])
with open(cfg["out"], "w", encoding="utf-8") as f:
    json.dump({"ret": ret, "took": time.monotonic() - started}, f)
'''

EVENT_TEXT_PROBE = '''# -*- coding: utf-8 -*-
"""Приёмка bite-improve-events.py: функция event_text у db-q.py на настоящих текстах ошибок SQLite.
python probe.py <db-q.py> <запросы JSON>"""
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]).parent))
spec = importlib.util.spec_from_file_location("db_q_probe", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
con = sqlite3.connect(":memory:")
result = []
for sql in json.loads(sys.argv[2]):
    try:
        con.execute(sql)
        result.append(None)
    except sqlite3.Error as e:
        result.append([str(e), mod.event_text(str(e))])
print(json.dumps(result, ensure_ascii=False))
'''

# Подложенный файл для ⑬: запись собирается из частей при записи файла (verb, table, tail)
PLANT_TEMPLATE = 'import sqlite3\n\ncon = sqlite3.connect("x.db")\ncon.execute("{verb} {table} {tail}")\n'
PLANTS = {
    "scripts/plant_classes.py": ("UPDATE", "improve_classes", "SET state = 'new'"),
    "scripts/plant_events.py": ("INSERT INTO", "improve_events", "(body_md) VALUES ('x')"),
    "scripts/plant_log.py": ("DELETE FROM", "improve_class_log", "WHERE id = 1"),
}
PLANT_FOREIGN = ("scripts/plant_other.py", ("INSERT INTO", "improve_notes", "(x) VALUES (1)"))

# ═══ НАРОЧНЫЕ ПОЛОМКИ: имя → (файл: «service:<имя .cs>» или путь в scripts, образец, замена, случаи) ═══════════
BREAKS = {
    "class-not-required": (
        "service:ImproveBody.cs",
        '        if (key.Length == 0)\n'
        '            throw CardsCommon.Die(io, "⛔ событие НЕ записано — не назван класс: --class <ключ>");\n',
        "", {"③"}),
    "counter-not-bumped": (
        "service:ImproveBody.cs", "events_count = events_count + 1, last_at = ?", "last_at = ?", {"④"}),
    "db-q-no-record": (
        "db-q.py", '        mezo_improve.record_refusal(__file__, db, "sql-error", event_text(err), 1)\n',
        "        pass  # нарочная поломка: вызов записи события убран\n", {"⑦ db-q", "⑮", "⑯"}),
    "db-q-hint-always-named": (
        "db-q.py", "    return named\n",
        "    return True  # нарочная поломка: подсказка всегда отвечает «имена названы»\n", {"⑦ db-q", "⑮", "⑯"}),
    "db-q-hinted-recorded": (
        "db-q.py", "        if not named:",
        "        if True:  # нарочная поломка: событие пишется и при названных именах ·", {"⑭"}),
    "read-messages-no-record": (
        "read-messages.py", '        mezo_improve.record_refusal(__file__, db, "ack-refused", words, 1)\n',
        "        pass  # нарочная поломка: вызов записи события убран\n", {"⑦ read-messages"}),
    "lease-no-record": (
        "lease.py",
        '        mezo_improve.record_refusal(script_file, db, "foreign-announcement",\n'
        '                                    f"инструмент {tool} закрыт объявлением #{lease_id} роли {role}", 3,\n'
        '                                    program="lease")\n',
        "        pass  # нарочная поломка: вызов записи события убран\n", {"⑦ lease"}),
    "update-tools-no-record": (
        "update-tools.py",
        '                mezo_improve.record_refusal(__file__, db, "fetch-failed", e.code.split(NEWLINE, 1)[0], 1)\n',
        "                pass  # нарочная поломка: вызов записи события убран\n", {"⑦ update-tools"}),
    "save-phoenix-no-record": (
        "save-phoenix.py", '        mezo_improve.record_refusal(__file__, db, "version-mismatch", text, 1)\n',
        "        pass  # нарочная поломка: вызов записи события убран\n", {"⑦ save-phoenix"}),
    "helper-speaks": (
        HELPER, "    except BaseException:  # noqa: BLE001 — ⛔ молчит всегда",
        '    except BaseException as _e:  # noqa: BLE001 — нарочная поломка: печатает причину\n'
        '        print(f"событие не записано: {_e}", file=sys.stderr)  #', {"⑧"}),
    "no-live-check": (
        HELPER, "    return target if os.environ.get(TEST_ENV) else None\n",
        "    return target  # нарочная поломка: база не живая — всё равно пишет\n", {"⑨"}),
    "no-forbid-check": (
        HELPER, "        return None if forbid else target\n",
        "        return target  # нарочная поломка: MEZO_FORBID_LIVE не смотрится\n", {"⑨"}),
    "no-dry-check": (
        HELPER, "    if _called_dry():\n        return False\n", "", {"⑪"}),
    "step-no-already": (
        STEP_FILE, "    if existing == set(OBJECTS):\n",
        "    if False:  # нарочная поломка: проверка «уже сведено» убрана\n", {"①"}),
}

CASE_NAMES = {
    "①": "шаг схемы: применяется; повтор — «уже сведено», файл базы тот же; --dry-run базу не трогает",
    "②": "improve add: событие, класс (новый) и строка журнала класса; второе событие класса журнал не дописывает",
    "③": "событие без класса — код 1, ни одной новой строки; запрос без обязательного ключа — код 64",
    "④": "счётчик класса равен числу его событий после серии записей; второе событие класса — счётчик 2",
    "⑤": "list кратко и --full, отбор по состоянию, show; несуществующий класс — код 1",
    "⑥": "add --dry-run базу не меняет: отпечаток файла до и после",
    "⑦ db-q": "место sql-error: одно событие с классом, программой и кодом; потоки и код — как у эталона",
    "⑦ read-messages": "место ack-refused: одно событие; потоки и код — как у эталона",
    "⑦ lease": "место foreign-announcement (зовущий — write-message): одно событие; потоки и код — как у эталона",
    "⑦ update-tools": "место fetch-failed в запуске-плане: одно событие; потоки и код — как у эталона",
    "⑦ save-phoenix": "место version-mismatch: одно событие; потоки и код — как у эталона",
    "⑧": "службы нет: код и потоки пяти программ равны эталону, событий ноль; зависшая служба — молча, за ≈10 с",
    "⑨": "база не живая без MEZO_IMPROVE_TEST — события нет; MEZO_FORBID_LIVE при живой базе — нет и с ним",
    "⑩": "живая база через «..», другим регистром и коротким именем каталога — распознана как живая",
    "⑪": "отказ с явным ключом холостого прогона события не оставляет; вызов как у плана update-tools — оставляет",
    "⑫": "в тексте события db-q нет содержимого запроса: цитата в ошибке SQLite заменена многоточием",
    "⑬": "статика: проверка пишущих видит запись в таблицы событий; на пакете находок нет; bite-wall-writers проходит",
    "⑭": "db-q: отказ, назвавший настоящие имена (столбцы таблицы запроса · перечень таблиц), события не оставляет",
    "⑮": "db-q: «no such column» без таблицы в запросе — имён не названо, событие одно",
    "⑯": "db-q: «no such column» у имени из WITH — столбцов не названо, событие одно",
}


class Refused(Exception):
    """Приёмка не может мерить: нет файла схемы, шага, образца поломки, база не строится."""


@dataclass
class Ran:
    code: int
    out: str
    err: str
    took: float


def plain(text: str) -> str:
    """Подробность для печати: значки исхода из чужого вывода заменены словами (их считает общий прогон приёмок)."""
    return str(text).replace("✅", "[да]").replace("🔴", "[нет]")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_py(script: Path, args, *, env: dict, cwd: Path, timeout: int = 120) -> Ran:
    started = time.monotonic()
    cmd = [sys.executable, str(script), *map(str, args)]
    r = subprocess.run(cmd, env=env, cwd=str(cwd),  # env: caller — среду собирает приёмка (case_env): контур — каталог случая
                       capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                       timeout=timeout)
    return Ran(r.returncode, r.stdout or "", r.stderr or "", time.monotonic() - started)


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


def table_counts(db: Path) -> tuple:
    return tuple(read_rows(db, f"SELECT COUNT(*) FROM {t}")[0][0] for t in TABLES)


def events_of(db: Path) -> list:
    return read_rows(db, "SELECT actor_role, kind, source, class_key, body_md, tool, exit_code FROM improve_events "
                         "ORDER BY id")


def requests_in(log: Path) -> list:
    if not log.is_file():
        return []
    return [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]


GIT_REFUSAL = re.compile(r"(⛔ НЕ ЗАБРАЛОСЬ из [^\n]*:\n   ).*?(\n   Это НЕ «обновлений нет»)", re.S)


def normalized(text: str, marks) -> str:
    """Пути каталога scripts и каталога случая — метками; час и имя временного клона — тоже: иначе эталон и
    испытуемый различались бы только местом и секундами. Текст отказа git внутри отказа update-tools.py — меткой:
    программа обрезает его на 400 знаках посреди пути каталога случая, а на Windows длина пути меняет и сам ответ
    git. Свои строки программы (первая строка отказа и «Это НЕ …») сличаются как есть; печать помощника, будь она,
    стоит до отказа, а не внутри. Путь заменяется только целиком и за один проход: на Linux каталог двумя выше
    scripts — просто /tmp, и замена по кускам нашла бы его внутри пути <каталог случая>/tmp/…"""
    text = GIT_REFUSAL.sub(r"\1<ОТКАЗ GIT>\2", text)
    forms = {}
    for path, mark in marks:
        for p in (path, path.resolve()):
            forms.setdefault(str(p), mark)
            forms.setdefault(p.as_posix(), mark)
    whole = "|".join(re.escape(s) for s in sorted(forms, key=len, reverse=True))
    text = re.sub(rf"(?<!\w)(?:{whole})(?!\w)", lambda m: forms[m[0]], text)
    text = re.sub(r"gordi-src-[A-Za-z0-9_]+", "gordi-src-<…>", text)
    return re.sub(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d(?::\d\d)?", "<ЧАС>", text)


def places(scripts: Path, container: Path) -> list:
    """Каталоги прогона и их метки. Каталог двумя выше scripts — тоже: в нём refs_check.py ищет проверку ссылок и
    называет место, где не нашёл. Без службы write-message.py доходит до неё и под чужим объявлением."""
    return [(scripts, "<SCRIPTS>"), (container, "<CONTAINER>"), (scripts.parent.parent, "<ДВУМЯ ВЫШЕ SCRIPTS>")]


def first_difference(a: str, b: str) -> str:
    la, lb = a.splitlines(), b.splitlines()
    for i in range(max(len(la), len(lb))):
        x = la[i] if i < len(la) else "<нет строки>"
        y = lb[i] if i < len(lb) else "<нет строки>"
        if x != y:
            return f"строка {i + 1}: эталон «{x[:140]}» · испытуемый «{y[:140]}»"
    return "различий в строках нет"


def same_as_reference(ref: tuple, got: tuple) -> tuple[bool, str]:
    """ref, got — (код, stdout, stderr) после замены путей на метки."""
    if ref == got:
        return True, "код и оба потока равны эталону"
    if ref[0] != got[0]:
        return False, f"код {got[0]}, у эталона {ref[0]}"
    where = "stdout" if ref[1] != got[1] else "stderr"
    i = 1 if where == "stdout" else 2
    return False, f"{where} не равен эталону — {first_difference(ref[i], got[i])}"


# ═══ ПРОГРАММЫ СЛУЧАЕВ ⑦ ⑧ ════════════════════════════════════════════════════════════════════════════════
def seed_none(db: Path, container: Path) -> None:
    pass


def seed_roles(db: Path, container: Path) -> None:
    con = sqlite3.connect(str(db))
    con.executemany("INSERT INTO roles (role, lifecycle, in_roster) VALUES (?, 'alive', 1)", [("ALPHA",), ("BETA",)])
    con.commit()
    con.close()


def seed_lease(db: Path, container: Path) -> None:
    seed_roles(db, container)
    con = sqlite3.connect(str(db))
    con.execute("INSERT INTO tool_leases (role, tools, reason, taken_at, until_utc) "
                "VALUES ('BETA', 'write-message.py', 'проба стенда', '2026-12-12 09:00:00', '2099-01-01 00:00:00')")
    con.commit()
    con.close()


def seed_source(db: Path, container: Path) -> None:
    con = sqlite3.connect(str(db))
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('template_source', ?)",
                (str(container / "no-such-source"),))
    con.commit()
    con.close()


SAVE_FIRST = ["--role", "ALPHA", "--section", "state", "--body", "первое тело раздела"]


@dataclass
class Program:
    key: str                  # строка случая ⑦
    file: str                 # файл с местом отказа (метка поломки)
    run: str                  # программа, которую зовём
    seed: object
    args: list
    pre: list
    class_key: str
    tool: str
    code: int
    actor: str
    text: object              # строка или функция от каталога случая
    env: dict
    feed: bool = False        # без настоящей службы (тело feed-write, memory-write или чтение) до отказа не дойти: ⑦ — только при ней


PROGRAMS = [
    Program("⑦ db-q", "db-q.py", "db-q.py", seed_none, ["SELECT abs()"], [], "tool:db-q:sql-error",
            "db-q.py", 1, "tool:db-q.py", "wrong number of arguments to function abs()", {}, feed=True),
    Program("⑦ read-messages", "read-messages.py", "read-messages.py", seed_roles,
            ["--role", "ALPHA", "--ack", "zzzz-yyyy"], [], "tool:read-messages:ack-refused", "read-messages.py", 1,
            "ALPHA",
            "подтверждение прочтения отклонено: ключ для роли ALPHA не найден (уже потрачен, чужой или опечатка)",
            {}, feed=True),
    Program("⑦ lease", "lease.py", "write-message.py", seed_lease, ["--role", "ALPHA", "--body", "проба записки"], [],
            "tool:lease:foreign-announcement", "write-message.py", 3, "ALPHA",
            "инструмент write-message.py закрыт объявлением #1 роли BETA", {"MEZO_LEASE_TEST": "1"}, feed=True),
    Program("⑦ update-tools", "update-tools.py", "update-tools.py", seed_source, [], [],
            "tool:update-tools:fetch-failed", "update-tools.py", 1, "tool:update-tools.py",
            lambda c: f"⛔ НЕ ЗАБРАЛОСЬ из {c / 'no-such-source'}:", {}),
    Program("⑦ save-phoenix", "save-phoenix.py", "save-phoenix.py", seed_roles,
            ["--role", "ALPHA", "--section", "state", "--body", "вторая правка раздела", "--expect-version", "999"],
            [SAVE_FIRST], "tool:save-phoenix:version-mismatch", "save-phoenix.py", 1, "ALPHA",
            "сверка --expect-version не сошлась: раздел ALPHA/state, названа версия id=999, новейшая id=1", {},
            feed=True),
]
PROGRAM_BY_KEY = {p.key: p for p in PROGRAMS}


def db_q_variant(key: str, sql: str, text: str) -> Program:
    """Программа ⑦ db-q с другим запросом; ключ свой — по нему хранится эталон."""
    p = PROGRAM_BY_KEY["⑦ db-q"]
    return Program(key, p.file, p.run, p.seed, [sql], [], p.class_key, p.tool, p.code, p.actor, text, {}, p.feed)


# ⑭ отказ назвал настоящие имена — события нет: (метка части, программа, слова подсказки в stderr)
HINTED = [
    ("столбцы", db_q_variant("⑭ столбцы", "SELECT nope FROM roles", ""), "настоящие колонки roles: "),
    ("таблицы", db_q_variant("⑭ таблицы", "SELECT * FROM no_such_table", ""), "таблицы базы: "),
]
# ⑮ ⑯ «no such column», которому подсказка настоящих имён не назвала, — событие одно, как у ⑦
UNHINTED = [
    db_q_variant("⑮", "SELECT nope", "no such column: nope"),
    db_q_variant("⑯", "WITH x AS (SELECT 1 AS a) SELECT nope FROM x", "no such column: nope"),
]
# Чего в запросе быть не должно: ключ подтверждения, текст SQL, тела раздела и записки
SECRET_LIKE = ("zzzz-yyyy", "SELECT", "nope FROM", "первое тело", "вторая правка", "проба записки")


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
class Stand:
    """Общее для всех прогонов: базы, эталонная копия scripts, подставное тело, помощники."""

    def __init__(self, root: Path, real_exe: Path | None, real_why: str):
        self.root = root
        self.real_exe = real_exe
        self.real_why = real_why
        self.body = root / "body"
        self.body.write_text(FAKE_BODY, encoding="utf-8")
        self.read = root / "read"
        self.read.write_text(FAKE_READ, encoding="utf-8")
        self.driver = root / "driver.py"
        self.driver.write_text(DRIVER, encoding="utf-8")
        self.probe = root / "probe.py"
        self.probe.write_text(EVENT_TEXT_PROBE, encoding="utf-8")
        self.pre_db = root / "base" / "pre-step.db"
        self.full_db = root / "base" / "full.db"
        self.ref_scripts = root / "scripts-reference"
        self.ref_feed_scripts = root / "scripts-reference-feed"   # эталон с адресом настоящей службы
        self.ref_cache: dict = {}

    def build_bases(self) -> None:
        """База «файл схемы + шаги STEPS до шага этапа» (на ней судится ①) и база «все шаги STEPS» (остальные
        случаи): копия первой, на которой шаги пакета от шага этапа и дальше применены по порядку."""
        schemas = sorted(SCHEMA_DIR.glob("mezosync_v*.sql"),
                         key=lambda p: int("".join(ch for ch in p.stem.split("_v")[-1] if ch.isdigit()) or 0))
        if not schemas:
            raise Refused(f"в {SCHEMA_DIR} нет ни одного mezosync_v*.sql — базу строить не из чего")
        steps = load_steps()
        if STEP not in steps:
            raise Refused(f"шага {STEP} нет в STEPS scripts/schema_step_order.py — порядок шагов отстал от шага")
        at = steps.index(STEP)
        self.pre_db.parent.mkdir()
        con = sqlite3.connect(str(self.pre_db))
        con.executescript(schemas[-1].read_text(encoding="utf-8"))
        con.commit()
        con.close()
        env = case_env(self.root / "base-env", container=None)
        for n, step in enumerate(steps):
            if n == at:
                shutil.copyfile(self.pre_db, self.full_db)
            target = self.full_db if n >= at else self.pre_db
            r = run_py(SCRIPTS / "migrations" / f"{step}.py", ["--db", target], env=env, cwd=self.root)
            if r.code != 0:
                last = ((r.err or r.out).strip().splitlines() or ["—"])[-1]
                raise Refused(f"шаг {step} пакета на своей базе ответил кодом {r.code}: {plain(last)[:200]}")
        missing = [o for o in STEP_OBJECTS
                   if not read_rows(self.full_db, "SELECT 1 FROM sqlite_master WHERE name = ?", o)]
        if missing:
            raise Refused(f"после шага пакета в базе нет {', '.join(missing)}")

    def build_reference(self) -> None:
        copy_scripts(self.ref_scripts, {})
        (self.ref_scripts / HELPER).write_text(STUB_HELPER, encoding="utf-8")
        if self.real_exe is not None:
            copy_scripts(self.ref_feed_scripts, {})
            (self.ref_feed_scripts / HELPER).write_text(STUB_HELPER, encoding="utf-8")
            mezo_wall.write_origin(self.ref_feed_scripts, self.real_exe)


def load_steps() -> list:
    import importlib.util
    spec = importlib.util.spec_from_file_location("schema_step_order_for_bite", SCRIPTS / "schema_step_order.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.STEPS)


def copy_scripts(dest: Path, broken: dict) -> Path:
    shutil.copytree(SCRIPTS, dest, ignore=shutil.ignore_patterns("__pycache__", "wall-origin.txt*"))
    for rel, text in broken.items():
        (dest / rel).write_text(text, encoding="utf-8", newline="\n")
    return dest


class Run:
    """Один прогон: чистый или с одной поломкой. Копии scripts делаются по требованию."""

    def __init__(self, stand: Stand, label: str, broken: dict, exe: Path | None, exe_is_broken: bool = False):
        self.stand = stand
        self.root = stand.root / "runs" / label
        self.root.mkdir(parents=True)
        self.broken = broken
        self.exe = exe
        self.exe_is_broken = exe_is_broken
        self._dirs: dict = {}
        self._n = 0

    def scripts(self, kind: str) -> Path | None:
        """fake — подставная служба; bare — службы нет; real — настоящая (None, если её нет); step — для шага."""
        if kind in self._dirs:
            return self._dirs[kind]
        if kind == "real" and self.exe is None:
            return None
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

    def place(self, tag: str) -> Path:
        self._n += 1
        p = self.root / f"{self._n:02d}-{tag}"
        p.mkdir()
        return p

    def container(self, tag: str, *, seed=seed_none, copy: bool = True, body: bool = True,
                  name: str = "c") -> tuple[Path, Path, Path]:
        """Каталог случая: живая база контейнера (.mezosync/mezosync.db) и, если copy, отдельная копия — база
        программы. Возвращает (каталог, база программы, живая база)."""
        where = self.place(tag)
        container = where / name
        (container / ".mezosync").mkdir(parents=True)
        live = container / ".mezosync" / "mezosync.db"
        shutil.copyfile(self.stand.full_db, live)
        db = live
        if copy:
            db = container / "copy" / "mezosync.db"
            db.parent.mkdir()
            shutil.copyfile(self.stand.full_db, db)
        seed(db, container)
        if body:
            shutil.copyfile(self.stand.body, container / "body")
            shutil.copyfile(self.stand.read, container / "read")
        return container, db, live

    def call_program(self, kind: str, prog: Program, *, dry: bool = False, tag: str = "",
                     **extra_env) -> tuple:
        """Позвать программу prog из копии scripts вида kind на копии базы. Вернуть (итог, база, живая база,
        запросы подставной службы, каталог scripts, каталог случая)."""
        refs = {"ref": self.stand.ref_scripts, "ref-feed": self.stand.ref_feed_scripts}
        scripts = refs[kind] if kind in refs else self.scripts(kind)
        container, db, live = self.container(f"{tag or kind}-{prog.run[:-3]}", seed=prog.seed)
        log = container / "fake-log.jsonl"
        if kind == "fake" and prog.feed and self.stand.real_exe is not None:
            extra_env = {"IMPROVE_FEED_EXE": self.stand.real_exe, **extra_env}
        env = case_env(container, container=container, MEZO_IMPROVE_TEST="1", IMPROVE_FAKE_LOG=log,
                       **prog.env, **extra_env)
        for pre in prog.pre:
            run_py(scripts / prog.run, [*pre, "--db", db], env=env, cwd=container)
        args = [*prog.args, *(["--dry-run"] if dry else []), "--db", db]
        r = run_py(scripts / prog.run, args, env=env, cwd=container)
        return r, db, live, requests_in(log), scripts, container

    def reference(self, prog: Program, feed: bool = False) -> tuple:
        """Эталон без записи события (заглушка помощника): (код, stdout, stderr) после замены путей на метки.
        feed — эталон с адресом настоящей службы (отказ программы даёт её тело feed-write)."""
        key = (prog.key, feed)
        if key not in self.stand.ref_cache:
            kind = "ref-feed" if feed else "ref"
            r, _db, _live, _req, scripts, container = Run.call_program(self, kind, prog, tag="reference")
            marks = places(scripts, container)
            self.stand.ref_cache[key] = (r.code, normalized(r.out, marks), normalized(r.err, marks))
        return self.stand.ref_cache[key]

    def driver(self, kind: str, *, db: str, argv, script: str = "db-q.py", place: str = "sql-error",
               text: str = "no such column: x", code: int = 1, container_env: bool = True, live_name: str = "c",
               **extra_env) -> tuple[dict, list, Ran, dict]:
        """Помощник напрямую из копии scripts вида kind. db — live · copy · none · dots · upper · short."""
        scripts = self.scripts(kind)
        container, copy_db, live = self.container(f"helper-{kind}", name=live_name)
        log = container / "fake-log.jsonl"
        paths = {"live": live, "copy": copy_db}
        if db == "none":
            target = None
        elif db == "dots":
            target = str(container / ".mezosync" / ".." / ".mezosync" / "mezosync.db")
        elif db == "upper":
            target = str(live).upper()
        elif db == "short":
            target = short_path(live)
            if target is None:   # коротких имён нет — звать помощника не с чем
                return {"ret": None, "took": None}, [], Ran(0, "", "", 0.0), {"live": live, "target": None}
        else:
            target = str(paths[db])
        out = container / "result.json"
        cfg = {"argv": list(argv), "script": str(scripts / script), "db": target, "place": place, "text": text,
               "code": code, "kw": {}, "out": str(out)}
        cfg_path = container / "cfg.json"
        cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
        env = case_env(container, container=container if container_env else None, IMPROVE_FAKE_LOG=log, **extra_env)
        r = run_py(self.stand.driver, [scripts, cfg_path], env=env, cwd=container, timeout=90)
        try:
            res = json.loads(out.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            res = {"ret": None, "took": None}
        return res, requests_in(log), r, {"live": live, "copy": copy_db, "target": target}


def short_path(path: Path) -> str | None:
    """Короткое имя 8.3 пути на Windows; None — не Windows или коротких имён на томе нет."""
    if os.name != "nt":
        return None
    import ctypes
    buf = ctypes.create_unicode_buffer(1024)
    n = ctypes.windll.kernel32.GetShortPathNameW(str(path), buf, 1024)
    if not n or n >= 1024 or buf.value == str(path):
        return None
    return buf.value


# ═══ ЧАСТИ СЛУЧАЕВ: каждая → (True / False / None «не измерено», подробность) ═══════════════════════════════
def part_step(run: Run) -> tuple:
    scripts = run.scripts("step")
    step = scripts / STEP_FILE
    where = run.place("step")
    env = case_env(where, container=None)
    notes, ok = [], True
    db1 = where / "apply.db"
    shutil.copyfile(run.stand.pre_db, db1)
    r1 = run_py(step, ["--db", db1], env=env, cwd=where)
    have = {o for o in STEP_OBJECTS if read_rows(db1, "SELECT 1 FROM sqlite_master WHERE name = ?", o)}
    journal = read_rows(db1, "SELECT COUNT(*) FROM schema_migrations WHERE version = ?", STEP)[0][0]
    good = r1.code == 0 and "ПРИМЕНЕНО" in r1.out and have == set(STEP_OBJECTS) and journal == 1
    ok &= good
    notes.append(f"применение: код {r1.code}, объектов {len(have)} из {len(STEP_OBJECTS)}, строк журнала {journal}")
    before = sha256(db1)
    r2 = run_py(step, ["--db", db1], env=env, cwd=where)
    good = r2.code == 0 and "уже сведено" in r2.out and sha256(db1) == before
    ok &= good
    notes.append(f"повтор: код {r2.code}, «уже сведено» {'есть' if 'уже сведено' in r2.out else 'НЕТ'}, файл "
                 f"{'тот же' if sha256(db1) == before else 'ИЗМЕНИЛСЯ'}"
                 + ("" if good else f" — {plain((r2.err or r2.out).strip()[-160:])}"))
    db2 = where / "dry.db"
    shutil.copyfile(run.stand.pre_db, db2)
    before = sha256(db2)
    r3 = run_py(step, ["--db", db2, "--dry-run"], env=env, cwd=where)
    have = {o for o in STEP_OBJECTS if read_rows(db2, "SELECT 1 FROM sqlite_master WHERE name = ?", o)}
    good = r3.code == 0 and "ВХОЛОСТУЮ" in r3.out and sha256(db2) == before and not have
    ok &= good
    notes.append(f"--dry-run: код {r3.code}, файл {'тот же' if sha256(db2) == before else 'ИЗМЕНИЛСЯ'}, "
                 f"объектов {len(have)}")
    return ok, " · ".join(notes)


def improve(run: Run, container: Path, db: Path, *args) -> Ran:
    scripts = run.scripts("real")
    env = case_env(container, container=container)
    return run_py(scripts / "improve.py", ["--db", db, *args], env=env, cwd=container)


def add_args(actor: str, class_key: str, text: str, *more) -> list:
    return ["add", "--actor", actor, "--kind", "failure", "--class", class_key, "--text", text, *more]


def part_add(run: Run) -> tuple:
    container, db, _live = run.container("add", copy=False, body=False)
    key = "tool:demo:first"
    r1 = improve(run, container, db, *add_args("alpha", key, "первое событие", "--source", "tool", "--tool",
                                               "demo.py", "--exit-code", "5"))
    ev = events_of(db)
    cls = read_rows(db, "SELECT state, created_by FROM improve_classes WHERE class_key = ?", key)
    log = read_rows(db, "SELECT from_state, to_state, actor_role FROM improve_class_log WHERE class_key = ?", key)
    first = (r1.code == 0 and "класс заведён" in r1.out
             and ev == [("ALPHA", "failure", "tool", key, "первое событие", "demo.py", 5)]
             and cls == [("new", "ALPHA")] and log == [(None, "new", "ALPHA")])
    r2 = improve(run, container, db, "add", "--actor", "beta", "--kind", "near-miss", "--class", key, "--text",
                 "второе событие")
    ev2 = events_of(db)
    log2 = read_rows(db, "SELECT COUNT(*) FROM improve_class_log WHERE class_key = ?", key)[0][0]
    second = (r2.code == 0 and "класс заведён" not in r2.out and len(ev2) == 2
              and ev2[1][:5] == ("BETA", "near-miss", "role", key, "второе событие") and log2 == 1)
    detail = (f"первое: код {r1.code}, событий {len(ev)}, класс {cls}, журнал класса {log} · второе: код {r2.code}, "
              f"событий {len(ev2)}, строк журнала класса {log2}")
    if not (first and second):
        detail += f" · stderr: {plain((r1.err + r2.err).strip()[-200:])}"
    return first and second, detail


def part_no_class(run: Run) -> tuple:
    container, db, _live = run.container("no-class", copy=False, body=False)
    before = table_counts(db)
    notes, ok = [], True
    for key in ("", "   "):
        r = improve(run, container, db, *add_args("alpha", key, "событие без класса"))
        good = r.code == 1 and "не назван класс" in r.err and table_counts(db) == before
        ok &= good
        notes.append(f"класс «{key}»: код {r.code}, строк {table_counts(db)}"
                     + ("" if good else f" — {plain(r.err.strip()[-160:])}"))
    request = {"cmd": "add", "db": str(db), "dry_run": False, "actor": "ALPHA", "source": "role",
               "class_key": "tool:demo:x", "text": "x", "text_file": None, "tool": None, "exit_code": None,
               "card": None, "note": None}
    req = container / "request-without-kind.json"
    req.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
    started = time.monotonic()
    r = subprocess.run([str(run.exe), "body", "improve", "--request", str(req)], capture_output=True,
                       stdin=subprocess.DEVNULL, env=case_env(container, container=container), cwd=str(container),
                       timeout=60)
    err = r.stderr.decode("utf-8", errors="replace")
    good = r.returncode == 64 and "kind" in err and table_counts(db) == before
    ok &= good
    notes.append(f"запрос без ключа «kind»: код {r.returncode} за {time.monotonic() - started:.1f} с"
                 + ("" if good else f" — {plain(err.strip()[-160:])}"))
    return ok, " · ".join(notes)


def part_counter(run: Run) -> tuple:
    container, db, _live = run.container("counter", copy=False, body=False)
    plan = [("alpha", "tool:demo:a"), ("beta", "tool:demo:b"), ("alpha", "tool:demo:a"), ("beta", "tool:demo:b"),
            ("gamma", "tool:demo:c"), ("alpha", "tool:demo:a")]
    codes, second_b = [], None
    for n, (actor, key) in enumerate(plan, 1):
        r = improve(run, container, db, *add_args(actor, key, f"событие серии {n}"))
        codes.append(r.code)
        if n == 4:
            second_b = read_rows(db, "SELECT events_count FROM improve_classes WHERE class_key = ?", key)
    want = {"tool:demo:a": 3, "tool:demo:b": 2, "tool:demo:c": 1}
    got = {k: (c, read_rows(db, "SELECT COUNT(*) FROM improve_events WHERE class_key = ?", k)[0][0])
           for k, c in read_rows(db, "SELECT class_key, events_count FROM improve_classes")}
    ok = (set(codes) == {0} and second_b == [(2,)]
          and got == {k: (n, n) for k, n in want.items()})
    return ok, (f"коды {codes} · после второго события класса b счётчик {second_b} · "
                f"(счётчик, строк) по классам {got}")


def part_list_show(run: Run) -> tuple:
    container, db, _live = run.container("list-show", copy=False, body=False)
    codes = [improve(run, container, db, *add_args("alpha", "tool:demo:a", f"событие {n}")).code for n in range(4)]
    codes.append(improve(run, container, db, *add_args("beta", "tool:demo:b", "одно событие")).code)
    notes, ok = [f"посев: коды {codes}"], set(codes) == {0}

    def class_lines(text):
        return {k for k in ("tool:demo:a", "tool:demo:b") if any(f"«{k}»" in ln for ln in text.splitlines())}

    def event_lines(text, prefix):
        return sum(1 for ln in text.splitlines() if ln.startswith(prefix))

    short = improve(run, container, db, "list")
    good = (short.code == 0 and short.out.startswith("📋 КЛАССЫ СОБЫТИЙ: 2") and class_lines(short.out) ==
            {"tool:demo:a", "tool:demo:b"} and event_lines(short.out, "      #") == 0)
    ok &= good
    notes.append(f"list: код {short.code}, классов в строках {len(class_lines(short.out))}, строк событий "
                 f"{event_lines(short.out, '      #')}")
    full = improve(run, container, db, "list", "--full")
    good = (full.code == 0 and class_lines(full.out) == {"tool:demo:a", "tool:demo:b"}
            and event_lines(full.out, "      #") == 4)
    ok &= good
    notes.append(f"list --full: код {full.code}, строк событий {event_lines(full.out, '      #')} (ждали 3 + 1)")
    new = improve(run, container, db, "list", "--state", "new")
    good = (new.code == 0 and class_lines(new.out) == {"tool:demo:a", "tool:demo:b"}
            and "отбор: состояние «новый»" in new.out)
    ok &= good
    notes.append(f"--state new: код {new.code}, классов {len(class_lines(new.out))}")
    other = improve(run, container, db, "list", "--state", "assessed")
    good = other.code == 0 and "В СОСТОЯНИИ «оценён» НЕТ" in other.out and "всего классов 2" in other.out
    ok &= good
    notes.append(f"--state assessed: код {other.code}, «нет в этом состоянии» {'да' if good else 'НЕТ'}")
    show = improve(run, container, db, "show", "tool:demo:a")
    head = show.out.splitlines()[:1]
    good = (show.code == 0 and head and "КЛАСС «tool:demo:a»" in head[0] and "состояние: новый" in head[0]
            and event_lines(show.out, "  #") == 4)
    ok &= good
    notes.append(f"show: код {show.code}, строк событий {event_lines(show.out, '  #')}")
    nope = improve(run, container, db, "show", "tool:demo:nope")
    good = nope.code == 1 and "класса «tool:demo:nope» нет" in nope.err
    ok &= good
    notes.append(f"show несуществующего: код {nope.code}")
    return ok, " · ".join(notes)


def part_dry_add(run: Run) -> tuple:
    container, db, _live = run.container("dry-add", copy=False, body=False)
    seeded = improve(run, container, db, *add_args("alpha", "tool:demo:a", "строка до холостого прогона"))
    before, rows = sha256(db), table_counts(db)
    r = improve(run, container, db, *add_args("alpha", "tool:demo:dry", "холостое событие"), "--dry-run")
    ok = (seeded.code == 0 and r.code == 0 and "ХОЛОСТОЙ ПРОГОН" in r.err and sha256(db) == before
          and table_counts(db) == rows)
    return ok, (f"посев: код {seeded.code} · холостой: код {r.code}, файл "
                f"{'тот же' if sha256(db) == before else 'ИЗМЕНИЛСЯ'}, строк {table_counts(db)} (до — {rows})")


def program_text(prog: Program, container: Path) -> str:
    return prog.text(container) if callable(prog.text) else prog.text


def part_program_fake(run: Run, prog: Program) -> tuple:
    ref = run.reference(prog, feed=prog.feed)
    r, db, _live, reqs, scripts, container = run.call_program("fake", prog)
    marks = places(scripts, container)
    same, why = same_as_reference(ref, (r.code, normalized(r.out, marks), normalized(r.err, marks)))
    text = program_text(prog, container)
    problems = []
    if len(reqs) != 1:
        problems.append(f"запросов {len(reqs)}, а нужен ровно один")
    else:
        q, argv = reqs[0]["request"], reqs[0]["argv"]
        want = {"cmd": "add", "dry_run": False, "kind": "failure", "source": "tool", "class_key": prog.class_key,
                "tool": prog.tool, "exit_code": prog.code, "actor": prog.actor, "text": text, "card": None,
                "note": None, "text_file": None}
        bad = {k: q.get(k) for k, v in want.items() if q.get(k) != v}
        if argv != ["improve", "--request"]:
            problems.append(f"зовётся не тело improve: {argv}")
        if bad:
            problems.append(f"поля не те: {bad}")
        if Path(q.get("db") or "").resolve() != db.resolve():
            problems.append(f"база запроса {q.get('db')} — не база программы")
        dump = json.dumps(q, ensure_ascii=False)
        leaked = [s for s in SECRET_LIKE if s in dump]
        if leaked:
            problems.append(f"в запросе лишнее: {leaked}")
    ok = same and not problems
    return ok, (f"код {r.code}, запросов {len(reqs)}; {why}"
                + ("" if not problems else " · " + "; ".join(problems)))


def part_program_real(run: Run, prog: Program) -> tuple:
    ref = run.reference(prog, feed=prog.feed)
    r, db, live, _reqs, scripts, container = run.call_program("real", prog)
    marks = places(scripts, container)
    same, why = same_as_reference(ref, (r.code, normalized(r.out, marks), normalized(r.err, marks)))
    rows = events_of(db)
    in_live = read_rows(live, "SELECT COUNT(*) FROM improve_events")[0][0]
    want = (prog.actor, "failure", "tool", prog.class_key, program_text(prog, container), prog.tool, prog.code)
    ok = same and rows == [want] and in_live == 0
    detail = f"код {r.code}, событий в базе программы {len(rows)}, в живой {in_live}; {why}"
    if rows != [want]:
        detail += f" · события {plain(rows)[:300]}, ждали {plain([want])[:300]}"
    return ok, detail


def part_hinted(run: Run, kind: str, prog: Program, said: str) -> tuple:
    """⑭ отказ, назвавший настоящие имена: подсказка напечатана, код и потоки — как у эталона, события нет."""
    ref = run.reference(prog, feed=prog.feed)
    r, db, live, reqs, scripts, container = run.call_program(kind, prog)
    marks = places(scripts, container)
    same, why = same_as_reference(ref, (r.code, normalized(r.out, marks), normalized(r.err, marks)))
    shown = said in r.err
    if kind == "fake":
        left, what = len(reqs), "запросов подставной службе"
    else:
        left = len(events_of(db)) + read_rows(live, "SELECT COUNT(*) FROM improve_events")[0][0]
        what = "событий в базе программы и в живой"
    ok = same and r.code == 1 and shown and left == 0
    return ok, f"код {r.code}, подсказка {'напечатана' if shown else 'НЕ напечатана'}, {what} {left}; {why}"


def part_no_service_programs(run: Run) -> tuple:
    notes, ok = [], True
    for prog in PROGRAMS:
        ref = run.reference(prog)
        r, db, _live, _reqs, scripts, container = run.call_program("bare", prog)
        marks = places(scripts, container)
        same, why = same_as_reference(ref, (r.code, normalized(r.out, marks), normalized(r.err, marks)))
        events = read_rows(db, "SELECT COUNT(*) FROM improve_events")[0][0]
        good = same and events == 0
        ok &= good
        notes.append(f"{prog.run}: код {r.code}, событий {events}" + ("" if good else f" — {why}"))
    return ok, " · ".join(notes)


def verdict_line(out: str) -> str:
    """Строка исхода чужой проверки: последняя со значком или словом итога (хвост вывода бывает служебным)."""
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    marked = [ln for ln in lines if any(s in ln for s in ("✅", "🔴", "⛔", "ИТОГ", "ПРИНЯТ", "находок"))]
    return (marked or lines or ["—"])[-1]


def helper_silent(r: Ran) -> bool:
    return r.code == 0 and r.out == "" and r.err == ""


def part_hang(run: Run) -> tuple:
    res, reqs, r, _p = run.driver("fake", db="copy", argv=["db-q.py"], MEZO_IMPROVE_TEST="1", IMPROVE_FAKE_SLEEP="30")
    took = res.get("took")
    ok = (res.get("ret") is False and took is not None and LIMIT_WINDOW_S[0] <= took <= LIMIT_WINDOW_S[1]
          and helper_silent(r) and len(reqs) == 1)
    return ok, (f"ответ {res.get('ret')} за {took if took is None else round(took, 1)} с, "
                f"служба позвана {len(reqs)} раз, вывод помощника {len(r.out) + len(r.err)} знаков"
                + ("" if helper_silent(r) else f" — {plain((r.out + r.err).strip()[-160:])}"))


def part_no_service_helper(run: Run) -> tuple:
    res, _reqs, r, _p = run.driver("bare", db="copy", argv=["db-q.py"], MEZO_IMPROVE_TEST="1")
    took = res.get("took")
    ok = res.get("ret") is False and took is not None and took < FAST_S and helper_silent(r)
    return ok, (f"ответ {res.get('ret')} за {took if took is None else round(took, 1)} с, "
                f"вывод {len(r.out) + len(r.err)} знаков"
                + ("" if helper_silent(r) else f" — {plain((r.out + r.err).strip()[-160:])}"))


def part_not_live_program(run: Run) -> tuple:
    prog = PROGRAM_BY_KEY["⑦ db-q"]
    scripts = run.scripts("fake")
    container, db, _live = run.container("not-live-db-q", seed=prog.seed)
    log = container / "fake-log.jsonl"
    env = case_env(container, container=container, IMPROVE_FAKE_LOG=log, IMPROVE_FEED_EXE=run.stand.real_exe)
    r = run_py(scripts / prog.run, [*prog.args, "--db", db], env=env, cwd=container)
    reqs = requests_in(log)
    return r.code == 1 and not reqs, f"без MEZO_IMPROVE_TEST: код {r.code}, запросов {len(reqs)}"


def part_live_rules(run: Run) -> tuple:
    checks = [
        ("копия без MEZO_IMPROVE_TEST", dict(db="copy"), False),
        ("живая + MEZO_FORBID_LIVE + MEZO_IMPROVE_TEST", dict(db="live", MEZO_FORBID_LIVE="1", MEZO_IMPROVE_TEST="1"),
         False),
        ("db=None + MEZO_FORBID_LIVE", dict(db="none", MEZO_FORBID_LIVE="1"), False),
        ("встречный: копия + MEZO_IMPROVE_TEST", dict(db="copy", MEZO_IMPROVE_TEST="1"), True),
    ]
    notes, ok = [], True
    for label, kw, writes in checks:
        res, reqs, r, _p = run.driver("fake", argv=["db-q.py"], **kw)
        good = res.get("ret") is writes and len(reqs) == (1 if writes else 0) and helper_silent(r)
        ok &= good
        notes.append(f"{label}: {'запрос есть' if reqs else 'запроса нет'}" + ("" if good else " — НЕ ТАК"))
    return ok, " · ".join(notes)


def part_live_forms(run: Run) -> tuple:
    notes, ok = [], True
    forms = [("та же живая (встречный)", "live"), ("через «..»", "dots"), ("другим регистром", "upper"),
             ("коротким именем каталога", "short")]
    for label, form in forms:
        if form in ("upper", "short") and os.name != "nt":
            notes.append(f"{label}: не применимо — не Windows"
                         + (" (путь другим регистром здесь называет другой файл)" if form == "upper" else ""))
            continue
        res, reqs, r, p = run.driver("fake", db=form, argv=["db-q.py"], live_name="container-with-a-long-name")
        if form == "short" and p["target"] is None:
            notes.append(f"{label}: не применимо — на томе нет коротких имён 8.3")
            continue
        good = (res.get("ret") is True and len(reqs) == 1 and helper_silent(r)
                and Path(reqs[0]["request"]["db"]).resolve() == p["live"].resolve())
        ok &= good
        notes.append(f"{label}: {'живая, запрос есть' if good else 'НЕ распознана: запросов ' + str(len(reqs))}"
                     + (f" ({p['target']})" if form == "short" else ""))
    return ok, " · ".join(notes)


def part_dry_programs(run: Run) -> tuple:
    notes, ok = [], True
    for prog in (PROGRAM_BY_KEY["⑦ save-phoenix"], PROGRAM_BY_KEY["⑦ lease"]):
        r, _db, _live, reqs, _s, _c = run.call_program("fake", prog, dry=True, tag="dry")
        good = r.code == prog.code and not reqs
        ok &= good
        notes.append(f"{prog.run} --dry-run: код {r.code}, запросов {len(reqs)}")
    return ok, " · ".join(notes)


def part_dry_helper(run: Run) -> tuple:
    checks = [("--dry-run", ["db-q.py", "--dry-run"], False), ("сокращение --dry", ["save-phoenix.py", "--dry"], False),
              ("встречный: вызов как у плана update-tools", ["update-tools.py"], True)]
    notes, ok = [], True
    for label, argv, writes in checks:
        res, reqs, r, _p = run.driver("fake", db="copy", argv=argv, script=argv[0], MEZO_IMPROVE_TEST="1")
        good = res.get("ret") is writes and len(reqs) == (1 if writes else 0) and helper_silent(r)
        ok &= good
        notes.append(f"{label}: {'запрос есть' if reqs else 'запроса нет'}" + ("" if good else " — НЕ ТАК"))
    return ok, " · ".join(notes)


QUOTING = [("SELECT FROM WHERE", 'near "…": syntax error', ("FROM", "WHERE")),
           ("SELECT 'abc FROM roles", 'unrecognized token: "…"', ("abc", "roles"))]


def part_masked_requests(run: Run) -> tuple:
    prog = PROGRAM_BY_KEY["⑦ db-q"]
    notes, ok = [], True
    for sql, want, fragments in QUOTING:
        variant = db_q_variant(prog.key, sql, want)
        r, _db, _live, reqs, _s, _c = run.call_program("fake", variant, tag="quote")
        texts = [q["request"].get("text") for q in reqs]
        good = r.code == 1 and all(t == want for t in texts) and not any(f in (t or "") for t in texts
                                                                           for f in fragments)
        ok &= good
        notes.append(f"{want}: запросов {len(texts)}" + ("" if good else f", тексты {texts}"))
    return ok, " · ".join(notes)


def part_masked_function(run: Run) -> tuple:
    scripts = run.scripts("fake")
    where = run.place("event-text")
    r = run_py(run.stand.probe, [scripts / "db-q.py", json.dumps([s for s, _w, _f in QUOTING])],
               env=case_env(where, container=None), cwd=where)
    try:
        got = json.loads(r.out)
    except ValueError:
        return False, f"функция event_text не опрошена: код {r.code}, {plain(r.err.strip()[-160:])}"
    notes, ok = [], True
    for (sql, want, fragments), item in zip(QUOTING, got):
        good = item is not None and item[1] == want and not any(f in item[1] for f in fragments)
        ok &= good
        notes.append(f"«{item[0] if item else '—'}» → «{item[1] if item else '—'}»")
    return ok, "event_text: " + " · ".join(notes)


def part_guard_planted(run: Run) -> tuple:
    where = run.place("writers-tree")
    tree = where / "tree"
    (tree / "scripts").mkdir(parents=True)
    (tree / "vnext" / "tools").mkdir(parents=True)
    shutil.copyfile(SCRIPTS / "mezo_wall.py", tree / "scripts" / "mezo_wall.py")
    (tree / "vnext" / "tools" / "wall-writers.txt").write_text("# пустой перечень приёмки\n", encoding="utf-8")
    for rel, (verb, table, tail) in [*PLANTS.items(), PLANT_FOREIGN]:
        (tree / rel).write_text(PLANT_TEMPLATE.format(verb=verb, table=table, tail=tail), encoding="utf-8")
    r = run_py(GUARD_WRITERS, ["--root", tree], env=case_env(where, container=None), cwd=where)
    found = [ln for ln in r.out.splitlines() if "в перечне его нет" in ln]
    named = {rel for rel in PLANTS if any(rel in ln for ln in found)}
    foreign = any(PLANT_FOREIGN[0] in ln for ln in r.out.splitlines())
    ok = r.code == 1 and named == set(PLANTS) and not foreign
    return ok, (f"код {r.code}, названы {len(named)} из {len(PLANTS)} файлов с записью в таблицы "
                f"событий, запись в improve_notes {'НАЗВАНА' if foreign else 'не названа'}")


def part_guard_pack(run: Run) -> tuple:
    where = run.place("writers-pack")
    r = run_py(GUARD_WRITERS, [], env=case_env(where, container=None), cwd=where)
    return r.code == 0, f"guard-wall-writers.py: код {r.code} · {plain(verdict_line(r.out)[:160])}"


def part_bite_writers(run: Run) -> tuple:
    where = run.place("bite-writers")
    r = run_py(BITE_WRITERS, [], env=case_env(where, container=None), cwd=where, timeout=600)
    return r.code == 0, f"код {r.code} · {plain(verdict_line(r.out)[:160])}"


@dataclass
class Part:
    case: str
    label: str
    tags: frozenset
    real: bool
    func: object


def _parts() -> list:
    s = SERVICE_TAG
    parts = [
        Part("①", "шаг", frozenset({STEP_FILE}), False, part_step),
        Part("②", "add", frozenset({s}), True, part_add),
        Part("③", "без класса", frozenset({s}), True, part_no_class),
        Part("④", "счётчик", frozenset({s}), True, part_counter),
        Part("⑤", "list и show", frozenset({s}), True, part_list_show),
        Part("⑥", "add --dry-run", frozenset({s}), True, part_dry_add),
    ]
    for prog in PROGRAMS:
        parts.append(Part(prog.key, "подставная служба", frozenset({HELPER, prog.file}), prog.feed,
                          lambda run, p=prog: part_program_fake(run, p)))
        parts.append(Part(prog.key, "настоящая служба", frozenset({HELPER, prog.file, s}), True,
                          lambda run, p=prog: part_program_real(run, p)))
    parts += [
        Part("⑧", "пять программ", frozenset({HELPER, *FIVE}), False, part_no_service_programs),
        Part("⑧", "помощник без службы", frozenset({HELPER}), False, part_no_service_helper),
        Part("⑧", "зависшая служба", frozenset({HELPER}), False, part_hang),
        Part("⑨", "db-q на копии", frozenset({HELPER, "db-q.py"}), True, part_not_live_program),
        Part("⑨", "помощник", frozenset({HELPER}), False, part_live_rules),
        Part("⑩", "формы пути", frozenset({HELPER}), False, part_live_forms),
        Part("⑪", "программы", frozenset({HELPER, "save-phoenix.py", "lease.py"}), True, part_dry_programs),
        Part("⑪", "помощник", frozenset({HELPER}), False, part_dry_helper),
        Part("⑫", "запросы", frozenset({HELPER, "db-q.py"}), True, part_masked_requests),
        Part("⑫", "функция", frozenset({"db-q.py"}), False, part_masked_function),
        Part("⑬", "подложенное дерево", frozenset(), False, part_guard_planted),
        Part("⑬", "пакет", frozenset(), False, part_guard_pack),
        Part("⑬", "bite-wall-writers", frozenset(), False, part_bite_writers),
    ]
    for label, prog, said in HINTED:
        parts.append(Part("⑭", f"{label}, подставная служба", frozenset({HELPER, prog.file}), prog.feed,
                          lambda run, p=prog, w=said: part_hinted(run, "fake", p, w)))
        parts.append(Part("⑭", f"{label}, настоящая служба", frozenset({HELPER, prog.file, s}), True,
                          lambda run, p=prog, w=said: part_hinted(run, "real", p, w)))
    for prog in UNHINTED:
        parts.append(Part(prog.key, "подставная служба", frozenset({HELPER, prog.file}), prog.feed,
                          lambda run, p=prog: part_program_fake(run, p)))
        parts.append(Part(prog.key, "настоящая служба", frozenset({HELPER, prog.file, s}), True,
                          lambda run, p=prog: part_program_real(run, p)))
    return parts


PARTS = _parts()


def run_part(part: Part, run: Run) -> tuple:
    """(исход «pass» · «fail» · «skip», подробность)."""
    if part.real and run.exe is None:
        return "skip", f"НЕ ИЗМЕРЕНО — {run.stand.real_why}"
    try:
        ok, detail = part.func(run)
    except mezo_stand.BrokenServiceRefused:
        raise
    except Exception as e:  # noqa: BLE001 — сбой самой части называется провалом части, а не трассой
        return "fail", f"сбой части: {e.__class__.__name__}: {plain(str(e))[:200]}"
    return ("pass" if ok else "fail"), detail


def case_outcome(case: str, results: dict) -> tuple:
    mine = [(p.label, results[(p.case, p.label)]) for p in PARTS if p.case == case]
    states = {state for _l, (state, _d) in mine}
    state = "fail" if "fail" in states else "skip" if "skip" in states else "pass"
    return state, mine


def print_case(case: str, state: str, mine: list) -> None:
    mark = {"pass": "✅", "fail": "🔴", "skip": "⚪"}[state]
    print(f"{mark} {case} {CASE_NAMES[case]}")
    if state == "skip":
        why = "; ".join(f"{label}: {d}" for label, (st, d) in mine if st == "skip")
        print(f"   пропущен: не проверено: {plain(why)}")
    for label, (st, detail) in mine:
        if state == "skip" and st == "skip":
            continue
        print(f"   {label}: {plain(detail)}")


def anchored(name: str) -> tuple:
    """(цель, исправленный текст) поломки; образец не один — Refused."""
    target, anchor, replacement, _cases = BREAKS[name]
    if target.startswith("service:"):
        path = SERVICE_DIR / target.split(":", 1)[1]
        text = path.read_bytes().decode("utf-8").replace("\r\n", "\n") if path.is_file() else ""
    else:
        path = SCRIPTS / target
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
    n = text.count(anchor)
    if n != 1:
        raise Refused(f"поломку «{name}» вложить некуда: образец встретился в {path.name} {n} раз, а нужно ровно 1 — "
                      f"{anchor.strip().splitlines()[0][:90]!r}")
    return target, text.replace(anchor, replacement)


def find_real_service() -> tuple:
    try:
        exe = mezo_wall.locate(SCRIPTS / "improve.py")
    except mezo_wall.WallError as e:
        return None, f"настоящей службы нет: {e}"
    return Path(exe), ""


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка событий контура и их классов (план 16, этап 1)")
    ap.add_argument("--break", dest="break_name", choices=sorted(BREAKS),
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else list(BREAKS)
    print(f"⚖️ испытуется: шаг {STEP_FILE}, improve.py и тело improve службы, {HELPER}, пять программ — копии из "
          f"{SCRIPTS}")
    real_exe, real_why = find_real_service()
    print(f"   служба: {'настоящая — ' + str(real_exe) if real_exe else real_why + ' — случаи на ней НЕ ИЗМЕРЕНЫ'}")

    stand_root = mezo_stand.new("bite-improve-events-")
    stand = Stand(stand_root, real_exe, real_why)
    try:
        edits = {name: anchored(name) for name in names}
        stand.build_bases()
        stand.build_reference()
    except Refused as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)

    clean = Run(stand, "clean", {}, real_exe)
    results = {(p.case, p.label): run_part(p, clean) for p in PARTS}
    outcomes = {}
    for case in CASE_NAMES:
        state, mine = case_outcome(case, results)
        outcomes[case] = state
        if not a.break_name:
            print_case(case, state, mine)
    print()

    caught = refused_breaks = skipped_breaks = 0
    caught_lines, skipped_break_names = [], []
    for name in names:
        target, text = edits[name]
        expected = BREAKS[name][3]
        service_break = target.startswith("service:")
        tag = SERVICE_TAG if service_break else target
        # до отказа программы с feed без службы не дойти: и клиентскую поломку мерить тогда нечем
        feed_break = target in {p.file for p in PROGRAMS if p.feed}
        if (service_break or feed_break) and real_exe is None:
            skipped_breaks += 1
            skipped_break_names.append(f"поломка {name}")
            print(f"⚪ нарочная поломка «{name}»: ждали ровно {' '.join(sorted(expected))}")
            print(f"   пропущен: не проверено: НЕ ИЗМЕРЕНО — {real_why}")
            continue
        label = f"break-{name}"
        try:
            if service_break:
                folder = stand.root / "runs" / f"{label}-service"
                exe = mezo_stand.build_broken_service(SCRIPTS / "improve.py", [
                    (target.split(":", 1)[1], BREAKS[name][1], BREAKS[name][2])], folder)
                run = Run(stand, label, {}, exe, exe_is_broken=True)
            else:
                run = Run(stand, label, {target: text}, real_exe)
            res = dict(results)
            for p in PARTS:
                if tag in p.tags:
                    res[(p.case, p.label)] = run_part(p, run)
        except mezo_stand.BrokenServiceRefused as e:
            refused_breaks += 1
            print(f"⛔ нарочная поломка «{name}» не построена: {plain(str(e))[:300]}. Это не «поймана» и не "
                  f"«прошла».")
            continue
        red = {c for c in CASE_NAMES if case_outcome(c, res)[0] == "fail"}
        exact = red == expected
        caught += exact
        print(f"{'✅' if exact else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(red)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}")
        for case in sorted(red | expected):
            for label_, (st, detail) in case_outcome(case, res)[1]:
                if st == "fail" or case in expected:
                    print(f"   {case} · {label_}: {plain(detail)}")
        if exact:
            caught_lines.append(f"   поломка «{name}» поймана случаем {' '.join(sorted(expected))}")

    cases_total = len(CASE_NAMES)
    passed = sum(1 for s in outcomes.values() if s == "pass")
    failed = [c for c, s in outcomes.items() if s == "fail"]
    skipped = [c for c, s in outcomes.items() if s == "skip"]
    measured_breaks = len(names) - skipped_breaks - refused_breaks
    print()
    for line in caught_lines:
        print(line)
    if failed or caught != measured_breaks:
        print(f"🔴 НЕ ПРИНЯТА — ИТОГ: случаев пройдено {passed} из {cases_total}"
              + (f", провалено {len(failed)} ({' '.join(failed)})" if failed else "")
              + f" · нарочных поломок провалили ровно свой случай {caught} из {measured_breaks}")
        return mezo_stand.finish(1)
    if refused_breaks:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: нарочных поломок службы не построено {refused_breaks} — мерить ими нечем. "
              f"Случаев пройдено {passed} из {cases_total}. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)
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
    sys.exit(main())
