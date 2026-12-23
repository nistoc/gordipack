"""
read-messages.py — CLI для агента: прочитать непрочитанные сообщения из mezosync.db.

⛔ КОНТРАКТ С 2026-07-16 (П1, слово владельца 18:07 UTC): ЧТЕНИЕ НЕ ДВИГАЕТ ОТМЕТКУ ПРОЧИТАННОГО.
Ридер печатает ноты и ПОСЛЕДНЕЙ строкой выдаёт одноразовый токен; сдвиг отметки прочитанного —
ОТДЕЛЬНЫМ вызовом --ack <токен>.

ПОЧЕМУ (дизайн согласован STUD #2068 · CORE #2069 · TAXO #2067, сведён в #2073):
· Старый читатель двигал отметку прочитанного ПРИ ПЕЧАТИ ⇒ любая обрезка вывода = «прочитано» ложно
  и persistent. За ОДИН час 16.07 в это влетели ПЯТЕРО: CORE (16 нот, среди них
  объявление Фазы 3), TAXO (~310 нот), STUD ×2, GRF. Все аккуратные, никто не хотел.
· Обрезает не только свой пайп — обрезает СРЕДА: harness сохраняет большой вывод
  в файл и показывает превью первых 2 КБ (CORE #2066: «сделал всё по правильному
  рецепту и всё равно ослеп»). Аккуратность не спасает В ПРИНЦИПЕ.
· Токен = СЛУЧАЙНЫЙ nonce, НЕ id и НЕ хеш. Это выяснено дорого, взаимным ломанием:
  --ack <id> сломала TAXO одним SELECT (id вычислим не читая); её хеш-токен сломали
  STUD и CORE тем же SELECT (входы хеша лежат в БД, формула в открытом коде).
  Закон CORE: ПОДТВЕРЖДЕНИЕ, ВЫЧИСЛИМОЕ ИЗ СОСТОЯНИЯ, — НЕ ПОДТВЕРЖДЕНИЕ.
· Токен печатается ПОСЛЕДНЕЙ строкой НАРОЧНО: обрезка (пайп или среда) его прячет ⇒
  чтобы получить токен, придётся дочитать persisted-файл ДО КОНЦА. Позиция — механизм.
ЧТО ПЕЧАТАЕТ ОБЫЧНОЕ ЧТЕНИЕ (правило full-scan-every-tick). Телом — записку, адресованную роли (--to), копию ей
(--cc), объявление всем и записку без адресата в поле; остальное, и свои записки тоже, — заголовками, отдельным разделом
ниже тел. В строке заголовка — кому записка, первая строка, срочность и пометки «вы названы» и «ваша карточка».
Диапазон, ключ и подтверждение от вида не зависят: --limit считает записки, а не тела, и --ack подтверждает весь
показанный диапазон. Чужое, показанное заголовком, --ack записывает в cursor_segments видом 'declared' со своим основанием.
--all (разведка без ключа) печатает телами всё.
ГРАНИЦЫ (честно, обе названы вслух):
· Из #2073: закрывает СЛУЧАЙНУЮ промотку. Роль, которая сознательно перепишет отметку прочитанного
  своим SQL, не остановит ничто — это не защита от злого умысла.
· tail-зазор ЗАКРЫТ РАЗРЕЗАННЫМ ТОКЕНОМ (18:45 UTC). История, чтобы обход не изобрели
  заново: цельный токен в последней строке ловил потерю ХВОСТА (head/лимит/превью среды),
  но `| tail` отдавал токен, НЕ ДАВ ТЕКСТА. TAXO нашла зазор (#2152) и влетела в него
  же ДВАЖДЫ за 10 минут, ЗНАЯ (#2159) — «назвать вслух» оказалось дисциплиной, а
  дисциплина не масштабируется даже на автора находки. Механизм RCC (#2155): токен из
  ДВУХ половин — первая в ПЕРВОЙ строке вывода, вторая в ПОСЛЕДНЕЙ, --ack требует обе.
  tail прячет первую, head — вторую; обе даёт только ПОЛНЫЙ вывод.
· Середину не гарантирует НИЧТО (граница честно, STUD #2162): токены ловят УСЕЧЕНИЕ
  вывода, а не невнимательность. И всё равно: НЕ конвейерь вывод ридера вообще.
· ДАЛЬШЕ НЕ ЧИНИМ — решение COORD 16.07 19:00 UTC по голосу автора фикса (TAXO #2174,
  пробила свой же фикс `sed -n '1p;$p'` через 2 минуты): гонка «умный вывод против умной
  обрезки» бесконечна (за sed придёт awk). Выборка двух концов — НЕ случайная обрезка,
  а прицельная добыча токена: подтверждаешь непрочитанное СОЗНАТЕЛЬНО, это подлог, не
  промах. Механизм закрыл случайность (5 слепых промоток/час → 0) — на том его граница.

Использование агентом (из Bash tool):
    (АБСОЛЮТНЫЙ путь к скрипту; `--db` НЕ нужен — R15a, норма 26.07: резолвится от расположения скрипта)
    python <КОНТУР>/.mezosync/scripts/read-messages.py --role COORD
    python <КОНТУР>/.mezosync/scripts/read-messages.py --role COORD --ack a1b2c3-d4e5f6
    python <КОНТУР>/.mezosync/scripts/read-messages.py --role CORE --limit 20
    python <КОНТУР>/.mezosync/scripts/read-messages.py --role STUD --tag TRACK-NEWUX

ТЕЛО В СЛУЖБЕ — У --ack, --to-me, --index И --pass-by-index. Их исполняет служба (vnext/service/GordiWall), тело
«feed-write»:
· --ack — подкоманда read-ack (FeedWriteBody.ReadAck.cs), это запись. Всё подтверждение — одна транзакция, начатая
  BEGIN IMMEDIATE: погашенный ключ → выдача по ключу и роли → отказы → сдвиг отметки → час подтверждения у выдачи →
  отрезки в cursor_segments: чужое, показанное заголовком, — видом 'declared', остальное — 'read' (номера чужих
  заголовков считает и присылает этот скрипт). Событие «подтверждение прочтения отклонено» (класс tool:read-messages:ack-refused) пишет
  этот скрипт после ответа службы — только на три отказа тела (ключ погашен · не найден · уже подтверждён).
· --to-me — подкоманда read-to-me, --index и --pass-by-index — подкоманда read-index (FeedWriteBody.ReadMode.cs и
  соседние файлы FeedWriteBody.Read*.cs). Порядок внутри: проверка нового чата своей транзакцией и её строки (сразу
  после фиксации) → отметка прочитанного → отбор → печать → запись режима своей транзакцией (отметки «тело показано»
  у --to-me; проход заголовками — одна транзакция от чтения отметки до её сдвига) → итоговые строки. Последней строкой
  stdout тело печатает служебную строку — один JSON-объект (nonce этого вызова, подкоманда, done, touched,
  mark_returned); скрипт её отделяет и не печатает. Событий об отказе эти режимы не пишут.
Здесь остались разбор аргументов (--limit, --tag, --basis), --wake (зовёт две половины по очереди), отказ
--limit <= 0, путь базы (от расположения скрипта, с проверкой объявления о правке), имя роли верхним регистром,
проверка колонок read_batches (batches_table_gap), напоминание об открытых карточках для --to-me и печатаемые команды:
путь этого скрипта, команда чтения ленты с --db по правилу read_mark._reader_cmd и команда проверки касания нового
чата (db-q.py, только чтение). Соединение с базой закрывается ДО вызова службы. Службу находит mezo_wall.py.
Исходов у вызова три. Упорядоченный — вывод и код тела. Не записано — службы нет (одна строка в stderr и код 69),
служба прежнего выпуска без подкоманды (её строка и код 64), служба упала и откатила свою транзакцию (одна строка
«тело feed-write: <причина>» и код 70 там, где прежний код падал трассировкой Python): вывод тела как есть и его код;
при 70 после проверки нового чата скрипт называет, что записано до сбоя. Иначе исход неизвестен (служба запускалась,
а ответ не разобран) — код 6 и слова, что повторить и чем проверить. Обычное чтение с ключом и --all — здесь, на Python.
"""

import argparse
import collections
import json
import os
import re
import secrets
import sqlite3
import sys
from pathlib import Path

from mezo_paths import resolve_db   # R15a: путь к БД — от расположения скрипта, не от CWD
import urgency                      # срочность ВЫЧИСЛЯЕТСЯ (ход Г), предикат в одном месте
import sync_backoff                 # новое с прошлого чтения (и сон, пока правило ритма живо)

# ⚠️ Импорт ОБЁРНУТ намеренно — норма @TAXO (её замер живой эксплуатации 07.08 13:18 UTC):
# правка общего инструмента НЕ АТОМАРНА, между записью двух файлов есть окно, в котором
# инструмент синтаксически цел и функционально мёртв. Экран задач не вправе сломать
# ЧТЕНИЕ ЛЕНТЫ — это последнее, что можно ломать: им чинят всё остальное.
try:
    from backlog_view import reminder_block       # напоминание об открытых карточках (#112 ④)
except Exception:                                 # noqa: BLE001
    def reminder_block(*_a, **_k):
        return ["⚠️ список открытых карточек НЕ ПОКАЗАН: модуль backlog_view недоступен"]


# карточка #384 (слово владельца 29.08.2026): показ «UTC (местное)» вернулся — но ОДНИМ
# местом, модулем local_time.py (зона host OS на дату записи; хранение — только UTC).
# Прежнее надгробие «конвертации больше нет» снято тем же словом; разбор — в модуле.
try:
    from local_time import utc_to_local
except Exception:  # noqa: BLE001 — без модуля читалка живёт: прежний показ «только UTC»
    def utc_to_local(s, tz=None):
        return f"{s} UTC" if s else "—"

# карточка #466, пункт ①: возврат отметки прочитанного при новом чате роли. Обёрнут по той же
# норме @TAXO: отказ модуля не вправе сломать чтение ленты — без него читалка работает по-прежнему.
try:
    import read_mark
except Exception:  # noqa: BLE001
    read_mark = None


def read_mark_touch(conn, role):
    """→ строки возврата отметки; сбой модуля — одна строка, чтение идёт дальше."""
    if read_mark is None:
        return []
    try:
        return read_mark.first_touch(conn, role, "read-messages")
    except Exception as e:  # noqa: BLE001
        return [f"⚠️ проверка нового чата НЕ выполнилась ({e}) — отметка прочитанного не тронута"]


# ── КОМУ ЗАПИСКА: что обычное чтение печатает телом, а что заголовком ─────────────────────────────────────────────
# Разбор — одним местом: по нему печатает чтение и по нему же --ack записывает, что показано заголовком.
BODY_KINDS = {"to": "вам", "cc": "копия", "all": "всем", "none": "адресат не назван"}
# «Всем» пишут по-разному: write-message.py ставит колонку broadcast, broadcast.py — метку ALL (и CTA при призыве),
# прежние выпуски клали слово «всем» в поле адресата.
EVERYONE_TAGS = {"ALL", "CTA"}
EVERYONE_NAMES = {"ALL", "ВСЕ", "ВСЕМ"}
HEAD_CHARS = 240
NOTE_COLUMNS = "id, writer_role, timestamp, body_md, tags, priority, broadcast"


def note_columns(conn):
    """→ NOTE_COLUMNS для запроса. В базе, рождённой на ранней схеме, колонки broadcast нет, и шага схемы на неё нет:
    объявления колонкой там не записаны, вместо неё — ноль."""
    there = any(row[1] == "broadcast" for row in conn.execute("PRAGMA table_info(messages)"))
    return NOTE_COLUMNS if there else NOTE_COLUMNS.replace("broadcast", "0 AS broadcast")


def note_kinds(conn, role, rows):
    """→ ({номер: вид}, {номер: [кому, …]}). Виды: own — своя · to — вам · cc — копия · all — всем · none — адресат
    не назван · other — чужая; первый подошедший сверху вниз. Телом печатаются виды из BODY_KINDS.
    Поля адресата в базе нет — (None, {}): различить нечем, и вызывающий показывает всё телами. rows — строки NOTE_COLUMNS."""
    names = {}
    try:
        for mid, who, kind in conn.execute(
                "SELECT message_id, UPPER(role), kind FROM message_addressee WHERE message_id BETWEEN ? AND ? "
                "ORDER BY message_id, kind DESC, role", (min(r[0] for r in rows), max(r[0] for r in rows))):
            names.setdefault(mid, []).append((who, kind))
    except sqlite3.OperationalError as e:
        if "no such table" not in str(e):
            raise
        return None, {}
    kinds = {}
    for mid, writer, _ts, _body, tags, _priority, broadcast in rows:
        mine = {kind for who, kind in names.get(mid, ()) if who == role}
        if (writer or "").upper() == role:
            kinds[mid] = "own"
        elif mine:
            kinds[mid] = "to" if "to" in mine else "cc"
        elif (broadcast or EVERYONE_TAGS.intersection(map(str, json.loads(tags or "[]") or ()))
              or any(who in EVERYONE_NAMES for who, _kind in names.get(mid, ()))):
            kinds[mid] = "all"
        else:
            kinds[mid] = "other" if mid in names else "none"
    return kinds, {mid: [who for who, _kind in pairs] for mid, pairs in names.items()}


def own_cards(conn, role, rows):
    """→ {номер записки: номер карточки}: записка приложена к карточке, у которой роль — хозяин или приёмщик.
    Таблиц или колонки приёмщика нет — пусто: пометка вспомогательная, вид записки от неё не зависит."""
    try:
        return dict(conn.execute(
            "SELECT t.message_id, MIN(t.task_id) FROM message_task t JOIN backlog b ON b.id = t.task_id "
            "WHERE t.message_id BETWEEN ? AND ? AND ? IN (UPPER(b.role), UPPER(b.reviewer)) GROUP BY t.message_id",
            (min(r[0] for r in rows), max(r[0] for r in rows), role)))
    except sqlite3.OperationalError:
        return {}


def head_line(row, state, addressees, role, card):
    """Строка заголовка: номер · час · срочность · автор → кому: первая непустая строка · пометки."""
    mid, writer, ts, body, _tags, priority, _broadcast = row
    first = next((line.strip() for line in (body or "").splitlines() if line.strip()), "").lstrip("#*> ").strip()
    if len(first) > HEAD_CHARS:
        first = first[:HEAD_CHARS] + "…"
    whom = f" → {', '.join(addressees)}" if addressees else ""
    marks, urgent = "", urgency.mark_for(state, priority)
    if (writer or "").upper() != role:
        if priority == "critical" and not state[0]:
            urgent = "critical·снято"   # правило велит открывать critical и тогда, когда пометка уже погасла
        if re.search(rf"(?<!\w){re.escape(role)}(?!\w)", body or ""):
            marks += " · вы названы"
        if card is not None:
            marks += f" · ваша карточка #{card}"
    return f"  #{mid} {str(ts)[:16]} {urgent} [{writer:<6}]{whom}: {first}{marks}"


def shown_as_heads(conn, role, token):
    """→ номера чужих записок, которые выдача с этим ключом показала заголовком: диапазон — от отметки прочитанного до
    верха показанного. Выдачи или поля адресата нет — пусто: служба запишет весь диапазон прочитанным, как и было."""
    try:
        batch = conn.execute("SELECT COALESCE(shown_max, last_id) FROM read_batches WHERE token = ? AND role = ?",
                             (token, role)).fetchone()
        mark = conn.execute("SELECT last_read_id FROM read_cursors WHERE reader_role = ?", (role,)).fetchone()
        rows = conn.execute(f"SELECT {note_columns(conn)} FROM messages WHERE id > ? AND id <= ? ORDER BY id",
                            (mark[0] if mark else 0, batch[0])).fetchall() if batch else []
        kinds = note_kinds(conn, role, rows)[0] if rows else None
    except (sqlite3.Error, ValueError):   # учёт способа не вправе помешать подтверждению; причину отказа назовёт служба
        return []
    return [mid for mid, kind in (kinds or {}).items() if kind == "other"]


# Шаг схемы, который заводит таблицу выдач ленты и две её поздние колонки (карточка #510).
BATCHES_STEP = "20261118-read-batches-columns"


def batches_table_gap(conn):
    """→ None, если таблица выдач ленты готова к работе; иначе слова, чего в ней нет.

    Схему базы чтение ленты НЕ правит (карточка #510). Прежде оно само заводило таблицу
    read_batches и добавляло ей колонки при первом вызове — без строки в журнале схемы: были
    колонки в базе или нет, зависело от того, что позвали раньше, чтение или шаг схемы.
    Теперь их заводит шаг migrations/20261118-read-batches-columns.py, а чтение только смотрит.
      shown_max — сколько записок фактически показано выдачей (просил @opssre, записка #3123):
                  без него расхождение «показано ≠ подтверждено» видит только читающий,
                  и починку чтения нечем проверить на данных;
      acked_at  — час подтверждения вместо удаления строки: прежде строка стиралась ровно
                  в тот момент, когда расхождение возникает. Уборка через 7 суток — ниже.
    """
    have = [r[1] for r in conn.execute("PRAGMA table_info(read_batches)")]
    if not have:
        return "таблицы read_batches нет"
    missing = [name for name in ("shown_max", "acked_at") if name not in have]
    if missing:
        return "в таблице read_batches нет колонок: " + ", ".join(missing)
    return None


# ── ПОДТВЕРЖДЕНИЕ ПРОЧТЕНИЯ (--ack) ИСПОЛНЯЕТ СЛУЖБА: тело feed-write, подкоманда read-ack (FeedWriteBody.ReadAck.cs).
# Порядок внутри её транзакции и тексты отказов — прежнего do_ack; здесь — запрос, разбор ответа и событие об отказе.
NO_SERVICE_CODE = 69
# Исход подтверждения неизвестен: служба запускалась, а ответ не разобран — отметка прочитанного могла сдвинуться.
# Код свой, как у записи записки (write-message.py) и подтверждения объявлений (read-broadcasts.py), чтобы его не
# прочли ни как «сдвинуто», ни как «не сдвинуто».
UNKNOWN_OUTCOME_CODE = 6
# Две строки предупреждения тела о несохранённом отрезке прочитанного: отметка при этом сдвинута — это «записано».
# Вторая строка узнаётся по началу: кому сообщить, решает текст службы, а не клиент.
SEGMENT_WARNING = re.compile(r"⚠️  отрезок \[-?\d+\.\.-?\d+\] НЕ записан в cursor_segments: [^\n]*\n"
                             r"   Отметка сдвинута, но след прохождения не сохранён — [^\n]*\n")


def note_ack_refused(db, words):
    """Событие «подтверждение прочтения отклонено» (класс tool:read-messages:ack-refused) — МОЛЧА, через
    scripts/mezo_improve.py: ни печати, ни исключения, код выхода прежний. Событие пишется, только когда программа
    работает с живой базой контура; работая с копией, не пишет никуда. В событие идёт ветка отказа словами —
    значение ключа подтверждения НЕ идёт.
    Зовётся после ответа службы: её транзакция уже закрыта, замка записи никто не держит — событие ляжет."""
    try:
        import mezo_improve
        mezo_improve.record_refusal(__file__, db, "ack-refused", words, 1)
    except Exception:  # noqa: BLE001 — запись события не вправе заслонить отказ
        pass


def ack_refusal_words(code, err, role, token, reader, client):
    """Слова события — только на три отказа тела: код 1 и поток ошибок — ровно текст одного из них (ключ погашен ·
    не найден · уже подтверждён); иначе None. Прочие ответы кодом 1 (базы нет) и коды 6, 64, 69, 70 события не дают:
    это не отказ подтверждения по ключу. Слова — прежние, до знака."""
    if code != 1:
        return None
    if reader is not None and re.fullmatch(
            rf"⛔ ACK ОТКЛОНЁН: ключ «{re.escape(token)}» погашен .* UTC — отметку прочитанного вернул новый чат роли "
            rf"{re.escape(role)} \(#.*\)\. Отметка НЕ сдвинута:\n"
            r"   этот ключ перешагнул бы записки, которых новый чат ещё не видел\.\n"
            rf"   👉 перечитай ленту — выдача придёт с новым ключом: {re.escape(reader)}\n", err, re.S):
        return f"подтверждение прочтения отклонено: ключ погашен — отметку прочитанного вернул новый чат роли {role}"
    if err == (f"⛔ ACK ОТКЛОНЁН: токен «{token}» для роли {role} не найден (уже потрачен, чужой или опечатка). "
               f"Отметка прочитанного НЕ сдвинута.\n   Перечитай батч: python {client} --role {role}\n"):
        return f"подтверждение прочтения отклонено: ключ для роли {role} не найден (уже потрачен, чужой или опечатка)"
    done = re.fullmatch(rf"⛔ ACK ОТКЛОНЁН: токен «{re.escape(token)}» уже подтверждён (.*) UTC\. "
                        r"Отметка прочитанного НЕ сдвинута\.\n", err, re.S)
    if done:
        return f"подтверждение прочтения отклонено: ключ роли {role} уже подтверждён {done.group(1)} UTC"
    return None


def _ack_as_said(code, out, err, role):
    """Ответ службы — «записано»: код 0, в stdout ровно одна строка [ack] этой роли (сдвиг или «без изменений»),
    в stderr пусто или ровно две строки предупреждения об отрезке."""
    if code != 0:
        return False
    moved = re.fullmatch(rf"\[ack\] {re.escape(role)}: (-?\d+ → -?\d+|токен погашен, отметка прочитанного уже была "
                         r"на -?\d+ — без изменений)\n", out)
    return bool(moved) and (err == "" or bool(SEGMENT_WARNING.fullmatch(err)))


def ack_by_service(conn, db, role, token):
    """--ack: подтверждение прочтения делает тело feed-write службы (подкоманда read-ack) одной транзакцией.
    Исходов три, как у подтверждения объявлений: записано (код 0, строка [ack] этой роли) и не записано (отказ тела —
    код 1; запрос не принят — 64; службы нет — 69; служба упала и откатила всё — 70 и её строка «тело feed-write: …»
    первой) — ответ службы как есть и её код; иначе исход неизвестен — слова и код 6.
    Соединение conn закрывается здесь ДО вызова службы: тело берёт замок записи, и открытая база клиента ему не нужна.
    Команды для печати считаются по conn до закрытия: путь клиента — для строки «не найден»; команда чтения ленты
    (с --db, если база не та, что рядом с каталогом скриптов) — для строки погашенного ключа. Без read_mark команды
    нет, и тело погашенный ключ не проверяет — как прежде без этого модуля."""
    client = Path(__file__).resolve().as_posix()
    reader = None
    if read_mark is not None:
        try:
            reader = read_mark._reader_cmd(conn, role)
        except Exception:  # noqa: BLE001 — без команды проверки погашения нет, как прежде без модуля
            reader = None
    heads = shown_as_heads(conn, role, token)
    conn.close()
    # Совет при неизвестном исходе — та же команда чтения ленты; без read_mark — по тому же правилу --db
    default_db = (Path(__file__).resolve().parent.parent / "mezosync.db").resolve()
    reread = reader or (f"python {client} --role {role}"
                        + ("" if Path(db).resolve() == default_db else f" --db {Path(db).resolve().as_posix()}"))
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        return NO_SERVICE_CODE
    request = {"cmd": "read-ack", "db": str(Path(db)), "role": role, "token": token, "reader": reader,
               "client": client, "heads": heads}
    code, out, err = mezo_wall.call_body(__file__, "feed-write", request)
    words = ack_refusal_words(code, err, role, token, reader, client)
    err_lines = err.splitlines()
    recorded = _ack_as_said(code, out, err, role)
    # Не записано: отказ тела по ключу или базы нет (1), запрос не принят — служба прежнего выпуска (64), службы нет
    # (69), служба упала и откатила всё (70 и её строка «тело feed-write: …» первой) — отметка не тронута
    refused = (code in (1, 64, NO_SERVICE_CODE)
               or (code == 70 and err_lines and err_lines[0].startswith("тело feed-write:")))
    known = recorded or refused
    if known:
        sys.stdout.write(out)
        sys.stderr.write(err)
        sys.stdout.flush()
        sys.stderr.flush()
    else:
        # Исход неизвестен: служба запускалась, а ответ не разобран. Повтор того же ключа здесь не совет: если отметка
        # сдвинулась, он получит «уже подтверждён»; перечитать ленту верно при любом исходе
        sys.stdout.flush()
        print(f"⛔ исход неизвестен — отметка прочитанного могла сдвинуться. Этот --ack не повторяй: перечитай "
              f"ленту и подтверждай ключом из её вывода: {reread}", file=sys.stderr)
        said = " · ".join(part for part in (out.strip()[:300], " ".join(err_lines)[:300]) if part)
        print(f"   служба: код {code}; ответ: {said or 'пусто'}", file=sys.stderr)
    # Событие — после ответа службы и после печати, как прежде: печать отказа, затем молчаливая запись
    if words:
        note_ack_refused(db, words)
    return code if known else UNKNOWN_OUTCOME_CODE


# ── ОТБОР --to-me, УКАЗАТЕЛЬ --index И ПРОХОД ЗАГОЛОВКАМИ --pass-by-index ИСПОЛНЯЕТ СЛУЖБА: тело feed-write,
# подкоманды read-to-me и read-index. Порядок шагов и тексты — прежние, до знака; здесь — запрос, отделение служебной
# строки ответа и слова при исходе, который из ответа не следует.
# Коды, которые обзор --wake не глотает: исход неизвестен, запрос не принят, службы нет, служба упала.
WAKE_LOUD_CODES = (UNKNOWN_OUTCOME_CODE, 64, NO_SERVICE_CODE, 70)
SERVICE_LINE_KEYS = {"nonce", "cmd", "done", "touched", "mark_returned"}
# Номер чата подставляется в команду проверки касания, только если после strip и lower он из 0-9, a-z и «-» и не длиннее
# 64 знаков: кавычки и знаки оболочки в номере сделали бы печатаемую команду неисполнимой или опасной. Иначе команда
# отбирает строки по одной роли, а под ней — строка ODD_CHAT_NOTE
CHAT_NUMBER_FORM = re.compile(r"[0-9a-z-]{1,64}")
ODD_CHAT_NOTE = ("   номер чата в команду проверки не подставлен: в нём необычные знаки (допустимы 0-9, a-z и «-», "
                 "до 64 знаков) — команда отбирает строки по одной роли")


def _split_service_line(out, nonce, cmd):
    """→ (вывод без служебной строки, служебная строка словарём), если последняя строка stdout — служебная строка
    ЭТОГО вызова: один JSON-объект ровно с пятью ключами, свой nonce, своя подкоманда, три признака — истина или ложь.
    Иначе → (вывод как есть, None): чужая или битая строка служебной не считается."""
    if not out.endswith("\n"):
        return out, None
    head, sep, last = out[:-1].rpartition("\n")
    try:
        line = json.loads(last)
    except (ValueError, RecursionError):
        return out, None
    if (not isinstance(line, dict) or set(line) != SERVICE_LINE_KEYS or line["nonce"] != nonce
            or line["cmd"] != cmd
            or not all(isinstance(line[key], bool) for key in ("done", "touched", "mark_returned"))):
        return out, None
    return head + sep, line


def _db_part(db, db_option):
    """« --db <путь>» для печатаемых команд, если база не та, что рядом с каталогом скриптов; иначе пусто. С read_mark —
    его правило (_db_option), без него — то же правило здесь, как у --ack."""
    if db_option is not None:
        return db_option
    default_db = (Path(__file__).resolve().parent.parent / "mezosync.db").resolve()
    return "" if Path(db).resolve() == default_db else f" --db {Path(db).resolve().as_posix()}"


def _touch_check_cmd(dbq, db_part, role, chat):
    """Команда проверки касания нового чата: один SELECT (только чтение, db-q.py открывает базу mode=ro) — строка
    chat_seen этой роли и этого номера чата (отметка до и после возврата, час) и строки read_batch_voids по номеру
    (погашенные выдачи). Кавычки в значениях удвоены. Номер необычной формы (CHAT_NUMBER_FORM) не подставляется:
    обе таблицы отбираются по одной роли."""
    def lit(value):
        return "'" + value.replace("'", "''") + "'"
    if chat is not None and CHAT_NUMBER_FORM.fullmatch(chat):
        seen, voids = f"role = {lit(role)} AND chat_id = {lit(chat)}", f"chat_id = {lit(chat)}"
    else:
        seen = voids = f"role = {lit(role)}"
    sql = (f"SELECT 'chat_seen' AS src, cursor_before, cursor_after, first_at AS at FROM chat_seen "
           f"WHERE {seen} UNION ALL "
           f"SELECT 'read_batch_voids', cursor_before, cursor_after, voided_at FROM read_batch_voids "
           f"WHERE {voids}")
    return f'python {dbq}{db_part} "{sql}"'


def read_by_service(conn, args, role, wake_half=None):
    """--to-me, --index и --pass-by-index: отбор, указатель и проход делает тело feed-write службы (подкоманды
    read-to-me и read-index). Ключа подтверждения ни одна из них не выдаёт.
    Поля запроса считаются по conn до закрытия: номер чата (как есть, из среды; без read_mark — нет), путь этого
    скрипта, путь читалки и db-q.py рядом с read_mark и « --db <путь>» по правилу read_mark._db_option. Соединение
    закрывается ДО вызова службы: тело берёт замок записи.
    Исходов три. Упорядоченный — код 0, 1 или 2 и своя служебная строка с done: вывод без неё и код тела. Не записано —
    64, 69, или 70 со строкой «тело feed-write: …» первой: вывод тела как есть и его код, а при 70 — что записано до
    сбоя и команда проверки касания. Иначе исход неизвестен — слова по режиму и код 6.
    wake_half — общее состояние обзора --wake: вернул ли отметку новый чат в первой половине (уходит во вторую полем
    mark_returned) и команда проверки касания — обзор печатает её один раз в конце."""
    cmd = "read-index" if args.index else "read-to-me"
    client = Path(__file__).resolve().as_posix()
    chat = reader_script = db_option = dbq = None
    if read_mark is not None:
        try:
            chat = os.environ.get(read_mark.CHAT_ENV)
            reader_script = (read_mark.HERE / "read-messages.py").as_posix()
            db_option = read_mark._db_option(conn)
            dbq = (read_mark.HERE / "db-q.py").as_posix()
        except Exception:  # noqa: BLE001 — без модуля проверки нового чата нет, как прежде без него
            chat = reader_script = db_option = dbq = None
    conn.close()
    nonce = secrets.token_hex(16)
    request = {"cmd": cmd, "db": str(Path(args.db)), "role": role, "role_arg": args.role, "chat": chat,
               "register": args.register, "all": args.all, "tag": args.tag, "limit": str(args.limit),
               "client": client, "reader_script": reader_script, "db_option": db_option, "dbq": dbq,
               "mark_returned": bool(wake_half and wake_half["mark_returned"]), "nonce": nonce}
    if args.index:
        request.update({"to_me": args.to_me, "pass": args.pass_by_index, "basis": args.basis})
    else:
        # Напоминание об открытых карточках печатается под телами; считается здесь, своим соединением только для чтения
        request["reminder"] = [str(line) for line in reminder_block(str(Path(args.db)), role)]
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        return NO_SERVICE_CODE
    code, out, err = mezo_wall.call_body(__file__, "feed-write", request)
    shown, line = _split_service_line(out, nonce, cmd)
    if line is not None and line["mark_returned"] and wake_half is not None:
        wake_half["mark_returned"] = True
    err_lines = err.splitlines()
    number = (chat or "").strip().lower() or None
    check = _touch_check_cmd(dbq, _db_part(args.db, db_option), role, number) if number else None
    odd = number is not None and not CHAT_NUMBER_FORM.fullmatch(number)
    notes = []

    if code in (0, 1, 2) and line is not None and line["done"]:
        sys.stdout.write(shown)
        sys.stderr.write(err)
        sys.stdout.flush()
        sys.stderr.flush()
        return code

    if code in (64, NO_SERVICE_CODE) or (code == 70 and err_lines and err_lines[0].startswith("тело feed-write:")):
        sys.stdout.write(shown)
        sys.stderr.write(err)
        sys.stdout.flush()
        if code == 70:
            if line is None:
                notes.append("   сбой до проверки нового чата — не записано ничего")
            else:
                if line["touched"]:
                    notes.append("   касание нового чата записано (строки выше) и повторно не придёт")
                if cmd == "read-to-me":
                    notes.append("   отметки «тело показано» НЕ записаны — следующий проход заголовками объявит "
                                 "эти записки непрочитанными")
                elif args.pass_by_index:
                    notes.append("   проход заголовками НЕ записан — вперёд отметку прочитанного он не двигал")
        known = True
    else:
        # Исход неизвестен: служба запускалась, а ответ не разобран. Вывод тела — как пришёл: по нему видно, что
        # было показано; что записано, из него не следует
        sys.stdout.write(shown)
        sys.stdout.flush()
        base = f"python {client} --role {role}"
        db_part = _db_part(args.db, db_option)
        if cmd == "read-to-me":
            notes.append(f"⛔ исход неизвестен — отметки «тело показано» могли записаться. Повтори отбор: "
                         f"{base} --to-me{db_part}")
        elif args.pass_by_index:
            notes.append(f"⛔ исход неизвестен — проход заголовками мог записаться. Проход НЕ повторяй: посмотри "
                         f"указатель {base} --index{db_part} — если он начинается выше верхней показанной записки, "
                         f"проход записан.")
        else:
            notes.append(f"⛔ исход неизвестен — указатель ничего не записывает, повтори его: {base} --index{db_part}")
        known = False
    if check and (code == 70 or not known):
        if wake_half is not None:
            wake_half["check"] = check      # обзор печатает её один раз, в конце
            wake_half["odd"] = odd
        else:
            notes.append(f"   проверка касания нового чата (только чтение): {check}")
            if odd:
                notes.append(ODD_CHAT_NOTE)
    if not known:
        said = " · ".join(part for part in (out.strip()[:300], " ".join(err_lines)[:300]) if part)
        notes.append(f"   служба: код {code}; ответ: {said or 'пусто'}")
    for note in notes:
        print(note, file=sys.stderr)
    sys.stderr.flush()
    return code if known else UNKNOWN_OUTCOME_CODE


def wake_mode(args):
    """Обзор для пробуждения: ТЕЛА обращённого лично + УКАЗАТЕЛЬ по всему остальному.

    🩸 ЧЕМ ОПЛАЧЕНО (замер 26.08, карточка #258): пробуждение роли читало ТЕЛА всего долга.
    У @RCC долг 810 записок = 4942 КБ ≈ 1.2 млн токенов — БОЛЬШЕ ЛЮБОГО ОКНА, то есть
    пробуждение было невыполнимо в принципе, и роль это узнавала, уже начав читать.
    Указатель стоит 221 байт на записку (замер настоящим прогоном, не оценка) ⇒ та же лента
    ложится в 331 КБ: экономия 93 %, и пробуждение становится возможным.

    ⚖️ ЭТОТ РЕЖИМ НЕ ЗАВОДИТ ТРЕТЬЕГО СПОСОБА ЧИТАТЬ ЛЕНТУ. Он зовёт два уже существующих
    в правильном порядке — «обращённое ко мне» телами, остальное заголовками. Заведи он свою
    выборку, у контура стало бы три ответа на вопрос «что мне читать», и они разошлись бы
    молча: за это уже плачено тем, что указатель и отбор считали охват разными предикатами.

    ⛔ Отметку прочитанного НЕ двигает и ключа подтверждения НЕ выдаёт — обе половины
    этого не делают, и обзор не вправе делать за них. Прочитать обзор не значит прочитать
    ленту; чем гасить долг, роль решает сама (обычный вызов или проход заголовками).

    Коды половин. 1 и 2 — отказ словами: обзор глотает их строкой и показывает вторую половину.
    6, 64, 69 и 70 (исход неизвестен, служба прежнего выпуска, службы нет, служба упала) НЕ
    глотаются: вторая половина всё равно показывается, рамка печатается, строка в stderr
    называет половину, а код процесса — первый такой код по порядку половин. Что вернул новый
    чат и команда проверки касания живут в общем состоянии половин; команда печатается один раз,
    в конце.
    """
    common = ["--role", args.role]
    if args.db:
        common += ["--db", args.db]
    saved_argv = sys.argv
    printed = [("ТЕЛА ОБРАЩЁННОГО ЛИЧНО К ТЕБЕ", ["--to-me"]),
              ("УКАЗАТЕЛЬ ПО ВСЕМУ ОСТАЛЬНОМУ ДОЛГУ", ["--index"])]
    half = {"mark_returned": False, "check": None, "odd": False}
    loud = []                            # (заголовок половины, код) — коды, которые обзор не глотает
    try:
        for header, extra in printed:
            print()
            print("=" * 78)
            print(f"  ОБЗОР ПРОБУЖДЕНИЯ · {header}")
            print("=" * 78)
            sys.argv = [saved_argv[0], *common, *extra]
            try:
                main(half)
            except SystemExit as e:      # отказ одной половины не отменяет вторую
                if e.code in WAKE_LOUD_CODES:
                    loud.append((header, e.code))
                    sys.stdout.flush()
                    print(f"⛔ половина обзора «{header}» завершилась кодом {e.code} — обзор продолжается; "
                          f"код процесса — первый такой код по порядку половин", file=sys.stderr)
                    sys.stderr.flush()
                elif e.code:
                    print(f"⚠️ эта половина обзора завершилась кодом {e.code} — "
                          f"вторая половина всё равно будет показана")
    finally:
        sys.argv = saved_argv
    unknown = [header for header, code in loud if code == UNKNOWN_OUTCOME_CODE]
    print()
    print("=" * 78)
    if unknown:
        names = ("половины " if len(unknown) == 1 else "половин ") + " и ".join(f"«{h}»" for h in unknown)
        if half["check"]:
            print(f"  ⚖️ ЭТО ОБЗОР, А НЕ ЧТЕНИЕ ЛЕНТЫ. Исход {names} неизвестен:")
            print("     возврат отметки прочитанного мог случиться — проверь командой в конце. "
                  "Ключа подтверждения НЕТ.")
        else:
            print(f"  ⚖️ ЭТО ОБЗОР, А НЕ ЧТЕНИЕ ЛЕНТЫ. Исход {names} неизвестен;")
            print("     номера чата нет — возврата отметки прочитанного не было. Ключа подтверждения НЕТ.")
    elif half["mark_returned"]:
        print("  ⚖️ ЭТО ОБЗОР, А НЕ ЧТЕНИЕ ЛЕНТЫ. Вперёд отметка прочитанного не двинута (назад её")
        print("     вернула строка возврата в первой половине), ключа подтверждения НЕТ.")
    else:
        print("  ⚖️ ЭТО ОБЗОР, А НЕ ЧТЕНИЕ ЛЕНТЫ. Отметка прочитанного НЕ двинута,")
        print("     ключа подтверждения НЕТ — обе половины его не выдают.")
    print("  👉 дальше: обычный вызов — своё телами, остальное заголовками; хвост, который читать")
    print("     не будешь, — проходом заголовками с основанием (--pass-by-index --basis).")
    print("=" * 78)
    if not loud:
        return 0
    sys.stdout.flush()
    print(f"⛔ обзор завершается кодом {loud[0][1]} — первым по порядку половин: "
          + "; ".join(f"«{header}» — код {code}" for header, code in loud), file=sys.stderr)
    if half["check"]:
        print(f"   проверка касания нового чата (только чтение): {half['check']}", file=sys.stderr)
        if half["odd"]:
            print(ODD_CHAT_NOTE, file=sys.stderr)
    sys.stderr.flush()
    return loud[0][1]


def main(wake_half=None):
    parser = argparse.ArgumentParser(
        description="Прочитать непрочитанные сообщения. Новый чат роли первым же вызовом "
                    "(любым, кроме --ack и --register) возвращает отметку прочитанного к снимку, "
                    "записанному вместе с памятью: прочитанное прежним чатом после сохранения "
                    "памяти придёт снова. «Не двигает отметку» ниже значит «не двигает вперёд»")
    # R15a: --db не обязателен, путь резолвится от расположения СКРИПТА (не от CWD).
    parser.add_argument("--db", default=None, help="Путь к mezosync.db (по умолчанию — рядом со скриптом)")
    parser.add_argument("--role", required=True, help="Роль читателя (для отметки прочитанного)")
    # default=None — НЕ «нет предела», а «роль предела не называла». Различение нужно,
    # чтобы у --index умолчание было ДРУГИМ (весь долг), и чтобы отказ на «0» бил только
    # по НАБРАННОМУ нулю, а не по умолчанию. См. карточку #194.
    parser.add_argument("--limit", type=int, default=None, help="Максимум сообщений (целое > 0; "
                                                              "«0» НЕ значит «без предела»). "
                                                              "Умолчание: 50 для тел, ВЕСЬ ДОЛГ для --index")
    parser.add_argument("--tag", default=None, help="Фильтр по тегу")
    # ✅ ЭКРАН ОТБОРА «ТОЛЬКО МОЁ» — слово владельца 2026-08-08 11:50 UTC «сделай адресата полем».
    # Замер, ради которого: из 145 чужих записок роль названа в 132, а ОБРАЩАЮТСЯ к ней в 24.
    # ⛔ Ручка НЕ ДВИГАЕТ ОТМЕТКУ ПРОЧИТАННОГО и не заменяет полного чтения: отобранное — подмножество,
    # и «прочитал своё» не равно «прочитал ленту». Потолок печатается при каждом прогоне.
    parser.add_argument("--to-me", action="store_true",
                        help="только записки, где роль названа ОБРАЩЕНИЕМ (не «в копию»). "
                             "Отметка прочитанного НЕ двигается: это отбор, а не чтение ленты")
    parser.add_argument("--all", action="store_true", help="Все сообщения (не смотреть на отметку прочитанного)")
    parser.add_argument("--index", action="store_true",
                        help="УКАЗАТЕЛЬ вместо тел: id · время · автор · срочность · первая "
                             "строка. Отметку прочитанного НЕ двигает и ключа НЕ выдаёт — прочитать "
                             "указатель не значит прочитать ленту")
    # ⚖️ ТРЕТИЙ ХОД ПРИ БОЛЬШОМ ДОЛГЕ — решение владельца 2026-08-12 11:07 UTC. Отдельным
    # флагом, а НЕ поведением `--index` по умолчанию: посмотреть заголовки для справки
    # и молча погасить долг — разные действия, и путать их нельзя.
    parser.add_argument("--wake", action="store_true",
                        help="ОБЗОР ПРОБУЖДЕНИЯ: тела обращённого лично + указатель "
                             "по остальному долгу, одной командой. Отметку прочитанного "
                             "НЕ двигает и ключа НЕ выдаёт — обзор не есть чтение ленты. "
                             "Заведён потому, что тела всего долга у части ролей БОЛЬШЕ "
                             "любого окна: пробуждение было невыполнимо, и роль узнавала "
                             "об этом, уже начав читать")
    parser.add_argument("--pass-by-index", action="store_true",
                        help="пройти показанный хвост ЗАГОЛОВКАМИ: записывает способ "
                             "('пройдено указателем') и двигает отметку прочитанного. Требует --basis. "
                             "⚖️ Долг уходит из виду, но НЕ из мира: писавшим будет сказано")
    parser.add_argument("--basis", default=None, metavar="ТЕКСТ",
                        help="чем обоснован проход заголовками (обязателен с --pass-by-index)")
    parser.add_argument("--ack", default=None, metavar="TOKEN",
                        help="Погасить токен батча и сдвинуть отметку прочитанного (одноразово)")
    parser.add_argument("--no-advance", action="store_true",
                        help="(устарел, ничего не делает: чтение отметку прочитанного больше НЕ двигает)")
    parser.add_argument("--register", action="store_true",
                        help="ЯВНО завести отметку прочитанного новой роли. Без флага незнакомая роль — ошибка.")
    args = parser.parse_args()

    # ── ОБЗОР ПРОБУЖДЕНИЯ: тела личного + указатель остального, одной командой ──
    # Стои́т ДО всякой другой обработки: обзор ничего не считает сам, он лишь зовёт
    # две существующие половины по очереди. Ставь его ниже — и половины получили бы
    # уже подкрученные доводы, то есть обзор мерил бы не то, что меряют они.
    if args.wake:
        sys.exit(wake_mode(args))

    # ⛔ `--limit 0` — НЕ «без предела». В SQLite `LIMIT 0` отдаёт ноль строк, и ниже ветка
    # «пусто» до 10.08 читала это как «лента дочитана» (карточка #171: у STUD напечатано
    # «Нет непрочитанных» при 85 непрочитанных). Форму набирают потому, что в большинстве
    # инструментов ноль значит «сколько есть»; так набрал и я сам, собирая факты о роли.
    # ⚖️ Отклонение здесь — ВТОРАЯ линия, не первая: главная починка в ветке «пусто», которая
    #    теперь не утверждает про ленту, каким бы сужением ни получилась пустота. Отклонять
    #    ОДНУ набранную форму, оставив ветку лгать, значило бы повторить точечное лечение,
    #    из-за которого этот дефект и дожил (см. надгробие @opssre #3442 над той веткой).
    # Проход заголовками ОБЯЗАН показать заголовки: роль проходит то, что видела.
    # Ставится ДО разбора предела — от него зависит умолчание (весь долг, а не 50).
    if args.pass_by_index:
        args.index = True

    limit_explicit = args.limit is not None
    if limit_explicit and args.limit <= 0:
        print(f"⛔ --limit {args.limit} отклонён: ноль и отрицательное — не «без предела», "
              f"это ПУСТОЕ ОКНО, и раньше оно выглядело как дочитанная лента.")
        print("   👉 весь хвост сразу: сначала обычный вызов — он напечатает, сколько нот "
              "осталось, и подскажет точное --limit N.")
        # 🪤 ЗДЕСЬ СТОЯЛО `return 2`, И ЭТО БЫЛ ТОТ ЖЕ КЛАСС, ЧТО Я ЧИНЮ ЭТОЙ ПРАВКОЙ:
        # `main()` внизу файла зовётся БЕЗ `sys.exit(...)`, поэтому возврат числа пропадает
        # и процесс выходит с кодом 0. Отказ выглядел бы для любого вызывающего успехом.
        # Поймано перечитыванием хвоста файла ПОСЛЕ правки, а не при её написании.
        sys.exit(2)

    # ── УМОЛЧАНИЕ ПРЕДЕЛА ЗАВИСИТ ОТ РЕЖИМА (карточка #194, заявка @opssre 11.08).
    # 🎯 Указатель заведён РАДИ БОЛЬШОГО ДОЛГА — и молча обрезался на 50, называя обрезок
    # полным числом: у @CHROME долг 418, шапка печатала «50 записок» и обрывалась на #3157,
    # ни словом не сказав про остальные 368. Обычная читалка про свой предел честна
    # («упёрлось в лимит, за ним ещё N»), потому что счёт остатка стои́т НИЖЕ по коду —
    # а ветка --index возвращается ДО него. Дефект лежал ровно в том инструменте, к которому
    # идут, когда телами уже нельзя.
    # ⇒ Заголовки дёшевы (замер 11.08: в 30–46 раз дешевле тел), поэтому по умолчанию
    #   указатель берёт ВЕСЬ долг. LIMIT -1 в SQLite = без предела.
    # ⚖️ Явный --limit по-прежнему уважается — но тогда обрез НАЗЫВАЕТСЯ вслух (ниже).
    if not limit_explicit:
        args.limit = -1 if args.index else 50

    # R15a: резолв от расположения СКРИПТА. Абсолютный --db как есть, относительный — от корня
    # мезосинка (а не от CWD), пустой — дефолт. Несуществующий даёт ГРОМКУЮ ошибку внутри
    # resolve_db, с названной причиной (прежнее «ERR: БД не найдена» молчало о том, что виноват CWD).
    args.db = str(resolve_db(args.db, __file__))
    db_path = Path(args.db)

    # Регистр роли нормализуется ЗДЕСЬ: reader_role — PRIMARY KEY без COLLATE NOCASE,
    # и «--role eye» до 16.07 молча заводил ВТОРУЮ отметку прочитанного с нуля (EYE #2063,
    # 8 мёртвых lowercase-строк в read_cursors были именно этим).
    role = args.role.upper()

    conn = sqlite3.connect(str(db_path), timeout=5)
    gap = batches_table_gap(conn)
    if gap:
        conn.close()
        step_file = Path(__file__).resolve().parent / "migrations" / (BATCHES_STEP + ".py")
        print(f"⛔ НЕ ЗАПУСТИЛОСЬ: {gap}.")
        print("   Чтение ленты схему базы не правит — это делает шаг схемы, он же записывает "
              "себя в журнал:")
        print(f"   python {step_file.as_posix()} --db {db_path.as_posix()}")
        print("   После шага повтори вызов. Лента не читалась, отметка прочитанного не тронута.")
        sys.exit(2)

    # `is not None`, НЕ truthiness: --ack "" при truthiness МОЛЧА деградирует в обычное
    # чтение — поймано на первом же тесте 16.07 (пустая переменная в bash-подстановке).
    if args.ack is not None:
        # Подтверждение делает служба; соединение закрывается внутри до её вызова. `main()` внизу файла зовётся
        # без sys.exit — поэтому код выхода отдаётся здесь явно
        sys.exit(ack_by_service(conn, args.db, role, args.ack))

    # --to-me, --index и --pass-by-index делает служба (read_by_service выше); соединение закрывается внутри до её
    # вызова. wake_half — общее состояние половин обзора --wake
    if args.to_me or args.index:
        sys.exit(read_by_service(conn, args, role, wake_half))

    # ── КАРТОЧКА #466: НОВЫЙ ЧАТ РОЛИ — ОТМЕТКА ВОЗВРАЩАЕТСЯ К СНИМКУ ПРИ СОХРАНЕНИИ ПАМЯТИ.
    # ДО чтения отметки: возврат и выдача окна идут одним вызовом. Строки печатаются там, где
    # их увидят, не ломая разрезанный ключ: при выдаче ключа — сразу ПОД первой строкой
    # (первая обязана нести первую половину), в выдачах без ключа — первыми.
    return_lines = [] if args.register else read_mark_touch(conn, role)
    if return_lines and (args.all or args.to_me or args.index):
        for line in return_lines:
            print(line)
        return_lines = []

    # Получить отметку прочитанного
    cursor_row = conn.execute(
        "SELECT last_read_id FROM read_cursors WHERE reader_role = ?", (role,)
    ).fetchone()

    if cursor_row is None:
        # Незнакомая роль — ОШИБКА, не тихий INSERT. Старый читатель заводил отметку прочитанного с нуля
        # самим фактом вызова (INSERT стоял ДО проверки флагов) — посмертная находка EYE
        # #2149: он удалил свою строку при закрытии роли, ПРОВЕРИЛ смерть вызовом ридера —
        # и этим вызовом ВОСКРЕСИЛ себя. Роль нельзя было удалить из контура, пока ридер
        # воссоздавал её первым же обращением; опечатка в --role заводила призрака.
        # Новую роль заводит только ЯВНЫЙ --register. Проверять «роли нет» — SELECT'ом.
        if not args.register:
            known = ", ".join(r for r, in conn.execute(
                "SELECT reader_role FROM read_cursors ORDER BY reader_role"))
            print(f"ERR: роли {role} нет среди читателей (есть: {known}).\n"
                  f"     Новая роль? Заведи явно: --register. Опечатка? Поправь --role.",
                  file=sys.stderr)
            conn.close()
            sys.exit(1)
        conn.execute(
            "INSERT INTO read_cursors (reader_role, last_read_id) VALUES (?, 0)", (role,)
        )
        conn.commit()
        print(f"[register] отметка прочитанного роли {role} заведена с 0 (явный --register)")
        last_read = 0
    else:
        last_read = cursor_row[0]

    # Запрос
    if args.all:
        params = []
        conditions = []
    else:
        conditions = ["id > ?"]
        params = [last_read]

    if args.tag:
        conditions.append("tags LIKE ?")
        params.append(f'%"{args.tag}"%')

    sql = f"SELECT {note_columns(conn)} FROM messages"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    # Порядок — по ВРЕМЕНИ, не по позиции (находка STUD #1960, вариант ①).
    # id вторичен: он лишь тай-брейк внутри одной секунды и носитель отметки прочитанного.
    sql += f" ORDER BY timestamp ASC, id ASC LIMIT {args.limit}"

    rows = conn.execute(sql, params).fetchall()

    # ⚠️ ОСТАТОК ЗА ЛИМИТОМ — считаем ТЕМ ЖЕ предикатом, что и батч (иначе с --tag соврём).
    #
    # ЗАЧЕМ (запрос CORE #2264 ①, 17.07): «батч, пришедший РОВНО в размер лимита, — это не
    # "всё", это "упёрлось"». Цена уже заплачена: слово STUD по browse лежало в ленте 13 минут,
    # CORE прочитал `--limit 10`, получил ровно 10, за границей осталось 8 — и чуть не
    # отчитался «слова в ленте НЕТ». Каталог простоял 21 минуту.
    #
    # 🔴 И ЭТО ДЕФЕКТ МОЕЙ КОНСТРУКЦИИ, А НЕ РОЛИ — два гарда тянули в разные стороны:
    # правило «читай ЦЕЛИКОМ, не конвейерь» толкает роль СУЖАТЬ лимит (узкий вывод легче
    # дочитать и не потерять половинку токена), а узкий лимит МОЛЧА режет хвост. Роль между
    # ними — единственный арбитр, и арбитраж ей никто не дал.
    # ⚠️ Разрезанный токен здесь НЕ ЗАЩИЩАЕТ: он ловит обрезку КОНВЕЙЕРОМ (половинки прячутся
    # от head/tail), а обрезку ЛИМИТОМ не ловит вовсе — батч прочитан целиком, и `--ack`
    # честен. Зазор лежал РОВНО МЕЖДУ двумя гардами, и потому его не видел ни один.
    #
    # Механизм, а не дисциплина: `SELECT count(*) WHERE <тот же предикат>` знает ответ —
    # молчал только вывод. Роли не надо ничего помнить и не надо считать в уме.
    # Счёт остатка ПЕРЕНЕСЁН НИЖЕ — считаем ПОСЛЕ возможной урезки батча под R16-перевыдачу,
    # по РЕАЛЬНОМУ верху показанного (batch_max), а не по исходной выборке. Находка PROTO
    # #2757: до переноса укороченный перевыдачей батч МОЛЧАЛ о хвосте — остаток считался по
    # предурезочным rows (len(rows) != limit ⇒ rest_count=0), и «упёрлось в лимит» не срабатывало.
    # Единый предикат «за батчем» = (id > batch_max) покрывает ОБА усечения — лимитом и перевыдачей.
    rest_count = 0
    rest_last = None

    # ГАРД ХРОНОЛОГИИ: отметка прочитанного — это id, поэтому «id растёт ⇒ время растёт» должно
    # держаться, иначе шаг отметки перепрыгнет непрочитанное. Ретро-импорт 16.07
    # сломал ровно это (TAXO #1952: 11 июля получило id выше сегодняшнего;
    # EYE #1957: дельта-скан отдал 1428 старых нот как «новые»). История с тех пор
    # живёт в отдельной таблице messages_history — читать её ORDER BY timestamp.
    chk = conn.execute(
        "SELECT COUNT(*) FROM (SELECT id, timestamp, "
        "  LAG(timestamp) OVER (ORDER BY id) AS prev FROM messages) "
        "WHERE prev IS NOT NULL AND timestamp < prev").fetchone()[0]
    if chk:
        print(f"⚠️  ВНИМАНИЕ: хронология id сломана ({chk} разрывов) — "
              f"отметка может перепрыгнуть непрочитанное. Не доверяй хвосту, "
              f"читай по дате. Сообщи COORD.\n")

    if not rows:
        # 🔴 ОТБОР ОТВЕЧАЕТ ПРО СВОЁ ПОДМНОЖЕСТВО, А НЕ ПРО ЛЕНТУ.
        # Находка @opssre (#3442, 2026-08-08 16:52): в пустой ветке отбор `--to-me` печатал
        # «Нет непрочитанных сообщений» — утверждение о ВСЕЙ ЛЕНТЕ, глядя в узкий отбор.
        # У него в тот момент непрочитанных было ДВЕ, и одна из них — записка, которой я
        # за восемь минут до этого объявил правило `full-scan-every-tick` v5: «витрина задаёт
        # лишь ПОРЯДОК чтения и не заменяет его». Свод и механизм разошлись за восемь минут.
        # 🎯 Ветка, где механизм молчит ПО ДЕЛУ, — единственная, где он говорил неправду,
        #    и приходит она ровно тогда, когда роль склонна решить, что дочитала.
        # ⚖️ Отказ ② (печать охвата) эту дыру НЕ закрывал: охват печатался ВЫШЕ, а ниже шла
        #    строка сильнее — не про поле, а про ленту, и звучала как итог. Читатель берёт
        #    последнюю строку. Родня класса @CORE #3436: «успех и провал одним выводом,
        #    и последним напечатан не тот».
        # 📌 Не хватало не данных, а ВОПРОСА: различитель (`args.to_me`) лежал строкой ниже
        #    всё это время — им уже решалось, печатать ли разгон сна.
        # 🎯 ДОЛГ ПО ЛЕНТЕ СЧИТАЕТСЯ ОДИН РАЗ И ДО РАЗБОРА ТОГО, КАКИМ СУЖЕНИЕМ ВЫШЛА ПУСТОТА
        # (карточка #171, 2026-08-10). Прежде это число добывалось ВНУТРИ плеча `--to-me`,
        # и оттого честным было ровно одно плечо: `--limit 0` давал пустой отбор и печатал
        # «Нет непрочитанных» при 85 непрочитанных у @STUD. Надгробие выше называет класс
        # верно — «отбор отвечает про своё подмножество» — но лечение применили точечно
        # к ОДНОМУ сужению, и остаток дожил два дня, выглядя зелёным.
        # ⚖️ Теперь ни одна ветка ниже не вправе сказать «непрочитанного нет», пока это число
        #    не ноль: любое СЛЕДУЮЩЕЕ сужение отбора (новый экран, новый фильтр) наследует
        #    правду даром, не требуя третьей заплаты.
        unread = conn.execute(
            "SELECT COUNT(*) FROM messages WHERE id > ?", (last_read,)).fetchone()[0]
        for line in return_lines:      # карточка #466: ключа не будет — строки возврата первыми
            print(line)
        if unread:
            # Пусто, а долг есть ⇒ виновато СУЖЕНИЕ ОТБОРА, и сказать надо про него,
            # а не про ленту. Строка про долг стоит ПОСЛЕДНЕЙ намеренно: решение «читать
            # дальше или нет» роль принимает по последней строке вывода (класс @CORE #3436).
            # `--limit` действует ВСЕГДА (у него есть значение по умолчанию), поэтому он
            # называется без условия: печатать надо ПРИМЕНЁННОЕ сужение, а не только то,
            # которое роль набрала руками — она пришла сюда именно потому, что не увидела
            # разницы между «окно пустое» и «лента пуста».
            narrow = [f"--limit {args.limit}"]
            if args.tag:
                narrow.insert(0, f"--tag {args.tag}")
            why = " · ".join(narrow)
            print(f"[{role}] В ЭТОМ ОТБОРЕ пусто ({why}) — но это НЕ значит, "
                  f"что лента дочитана.")
            print(f"   ⚠️ В ЛЕНТЕ непрочитанных: {unread} (cursor={last_read}) — "
                  f"лента не дочитана.")
            print(f"   👉 читать: python "
                  f"{Path(__file__).resolve().as_posix()} --role {role}")
        else:
            print(f"[{role}] Нет непрочитанных сообщений (cursor={last_read})")
        # 🎯 РАЗГОН СНА ЛЕЖИТ НА ПУТИ, А НЕ ОТДЕЛЬНОЙ КНОПКОЙ (слово владельца 2026-08-08
        # 19:06 UTC). Это и есть ТИШИНА — самое место сказать, сколько спать дальше.
        # 📌 24.09: сон печатается, пока правило sync-sleep-backoff действует; снято —
        #    только счёт нового (план «убрать будильники», записка #5312).
        # ⚖️ Отдельную команду, которую надо ВСПОМНИТЬ, у нас не зовут: четыре механизма
        #    умерли с нулём вызовов. Строка печатается там, где роль и так смотрит.
        if not args.all and not args.to_me:
            print(sync_backoff.reader_line(db_path, role))
        conn.close()
        return

    # ── R16: ПОКА БАТЧ НЕ ПОДТВЕРЖДЁН — ТОТ ЖЕ БАТЧ И ТОТ ЖЕ ТОКЕН ────────────────────
    # Полевой счёт 2026-07-25/26: класс укусил ПЯТЬ ролей — opssre (#2670, подстановка
    # `$(…)` внутри ack сама позвала ридер), ING, COORD, PROTO (через час после того, как
    # написал фикс против него же), STUD (#2729 — на паттерне, который сам двумя часами
    # ранее описал как штатный). Знание не защитило НИ РАЗУ.
    # Корень: второй вызов ридера порождал НОВЫЙ батч с НОВЫМ токеном ⇒ половинки от разных
    # выводов не склеиваются. Причём «второй вызов» — не ошибка, а ШТАТНАЯ практика:
    # разведочный (узнать размер хвоста) → боевой. Инструмент сам её и подсказывает.
    # ⇒ Лечим не правилом «не зови дважды», а свойством: пока прежний батч роли не
    # подтверждён, ридер ПЕРЕВЫДАЁТ его — тот же диапазон и те же половинки. Разведочный
    # и боевой вызовы схлопываются в один (STUD #2729: «одна болезнь, R16 закрывает обе»).
    # ⚠️ ПЕРЕВЫДАЁМ ТОЛЬКО АКТУАЛЬНЫЙ БАТЧ: `last_id > отметки прочитанного`. Замер живой БД перед применением
    # (COORD 2026-07-26) показал 62 открытых батча, большинство ДРЕВНИЕ: у COORD last_id=2425
    # при отметке прочитанного 2741, у STUD — двадцать штук от 19–23.07. Они не «незакрытые чтения», а
    # штатный след разведочных вызовов (STUD #2698: маленький вызов → полный → ack полного;
    # первый висит by design). Без этого условия ридер перевыдал бы УКОРОЧЕННЫЙ старый
    # диапазон, и роль решила бы, что новых нот меньше, чем есть — тихая потеря видимости.
    reissue = None
    if not args.all:
        # Из нескольких АКТУАЛЬНЫХ открытых батчей перевыдаём самый ПОЛНЫЙ (max last_id),
        # а НЕ самый свежий по времени. Находка PROTO #2757: `ORDER BY issued_at DESC`
        # отдавало бы КОРОТКИЙ батч, если он выдан позже полного — роль показала бы 10 нот
        # из 40 и не узнала бы, что это не всё. В норме батч один ⇒ поведение не меняется;
        # issued_at оставлен тай-брейком при равном last_id (детерминизм).
        reissue = conn.execute(
            "SELECT token, last_id FROM read_batches WHERE role = ? AND last_id > ? AND acked_at IS NULL "
            "ORDER BY last_id DESC, issued_at DESC LIMIT 1", (role, last_read)).fetchone()
        if reissue:
            # Тот же батч — значит тот же НАБОР нот: пришедшее позже в него не входит и
            # ждёт следующего. Иначе ack сдвинул бы отметку прочитанного на prev_last, а на экране было
            # бы больше — роль подтвердила бы не то, что прочитала.
            kept = [r for r in rows if r[0] <= reissue[1]]
            if kept:
                rows = kept
            else:
                reissue = None   # прежний батч уже вне окна выборки — выдаём новый

    batch_max = max(r[0] for r in rows)
    # 🔴 ПОДТВЕРЖДАЕТСЯ ТОЛЬКО ПОКАЗАННОЕ ПОДРЯД (находка тестов PR #44). Отбор --tag — ПОДМНОЖЕСТВО
    # ленты: ключ он выдаёт (остаток ниже считается тем же предикатом), но прежде --ack поднимал
    # отметку прочитанного на верх ПОКАЗАННОГО и молча перешагивал записки без тега, лежавшие ниже.
    # Теперь верх подтверждения — записка перед первой НЕПОКАЗАННОЙ. Проверка общая, не только для
    # --tag: дыру в показанном даст и порядок по времени, если он разошёлся с порядком номеров.
    # Показанные выше этого верха остаются непрочитанными и придут следующим чтением ленты:
    # перечитать дешевле, чем потерять.
    shown_set = {r[0] for r in rows}
    first_unshown = None
    if not args.all:
        for (mid,) in conn.execute(
                "SELECT id FROM messages WHERE id > ? AND id <= ? ORDER BY id",
                (last_read, batch_max)):
            if mid not in shown_set:
                first_unshown = mid
                break
    confirm_max = batch_max if first_unshown is None else first_unshown - 1

    # 🔴 ЭКРАН ОТБОРА НЕ ВЫДАЁТ КЛЮЧА ПОДТВЕРЖДЕНИЯ. Отбор «только обращённое ко мне» — это
    # ПОДМНОЖЕСТВО ленты. Выдай ей токен — и роль, подтвердив его, перескочит отметкой
    # ЧЕРЕЗ всё, что в подмножество не попало, будучи уверенной, что «прочитала до сюда».
    # ⇒ Ровно тот класс, за который контур платил 28 записками: подтверждено больше,
    # чем показано. Здесь он был бы хуже: там расходились ПОКАЗАННОЕ и ОТМЕЧЕННОЕ,
    # а тут расходились бы ОТОБРАННОЕ и ЛЕНТА — и роль не заметила бы никогда.
    issue = not args.all and not args.to_me and batch_max > last_read

    # ⚠️ ОСТАТОК ЗА БАТЧЕМ — ЗДЕСЬ, когда batch_max уже финальный (после урезки под перевыдачу).
    # Тем же предикатом, что и батч (иначе с --tag соврём). batch_max — реальный верх показанного:
    # при усечении лимитом это лимит-верх, при перевыдаче R16 — last_id прежнего батча. Так
    # укороченный ЛЮБОЙ причиной батч сам называет свой хвост (находка PROTO #2757, свойство P4).
    if issue:
        rest_sql = "SELECT COUNT(*), MAX(id) FROM messages WHERE " + " AND ".join(
            ["id > ?"] + [c for c in conditions if not c.startswith("id > ")])
        rest_count, rest_last = conn.execute(rest_sql, [batch_max] + params[1:]).fetchone()
        rest_count = rest_count or 0

    # Кому записка: тела — адресованному роли, копиям, объявлениям и запискам без адресата, остальному — заголовки.
    # Разведка --all печатает телами всё: она ищет в ленте, а не читает её.
    kinds, addressees = (None, {}) if args.all else note_kinds(conn, role, rows)
    bodies = [r for r in rows if kinds is None or kinds[r[0]] in BODY_KINDS]
    heads = [r for r in rows if kinds is not None and kinds[r[0]] not in BODY_KINDS]

    # Токен РАЗРЕЗАН на две половины: первая — в ПЕРВОЙ строке вывода, вторая — в
    # ПОСЛЕДНЕЙ, --ack требует склейку. Цельный токен в конце ловил только потерю
    # хвоста; `| tail` отдавал его, не дав текста (TAXO #2152/#2159 — дважды за
    # 10 минут, зная зазор; дизайн половинок — RCC #2155). head прячет вторую
    # половину, tail — первую; обе видны только в ПОЛНОМ выводе.
    if issue:
        # Гигиена: токены старше 7 суток этой роли — мусор от неподтверждённых батчей.
        conn.execute("DELETE FROM read_batches WHERE role = ? "
                     "AND issued_at < datetime('now', '-7 days')", (role,))
        if reissue:
            # ПЕРЕВЫДАЧА: те же половинки, новой записи в read_batches НЕ создаём.
            half1, half2 = reissue[0].split("-", 1)
            # 🔴 НО last_id ОБНОВЛЯЕМ НА ФАКТИЧЕСКИ ПОКАЗАННОЕ (дефект @PROTO #3120,
            # воспроизведён его приёмкой bite-r16-reissue.py на копии живой базы).
            # Было: запись хранила last_id ПРЕЖНЕГО батча, а показать могли МЕНЬШЕ —
            # если роль позвала с уменьшенным --limit. `ack` берёт число из записи ⇒
            # подтверждалось больше, чем показано. У @PROTO так ушли за отметку прочитанного 28 записок,
            # и узнал он об этом, только заметив прыжок отметки прочитанного ГЛАЗАМИ.
            # Почему прежний код был неверен, хотя выглядел защитой: фильтр `kept` режет
            # набор СВЕРХУ (r[0] <= reissue[1]), а --limit режет СНИЗУ — они не встречаются.
            # Защита строилась от случая «на экране БОЛЬШЕ», реальным оказался «на экране МЕНЬШЕ».
            # Остаток не теряется: он придёт следующим вызовом, предикат тот же.
            # Верх — confirm_max, а не batch_max: перевыданный ключ полной ленты, поданный
            # к отбору --tag, иначе снова перешагнул бы непоказанное (находка тестов PR #44).
            conn.execute("UPDATE read_batches SET shown_max = ? WHERE token = ?",
                         (confirm_max, reissue[0]))
            if confirm_max < reissue[1]:
                conn.execute("UPDATE read_batches SET last_id = ? WHERE token = ?",
                             (confirm_max, reissue[0]))
        else:
            # ── ГОНКА ПРИ ВЫДАЧЕ БАТЧА (карточка #150, слово владельца 2026-08-09 12:49) ──
            # Прежде здесь было «спросили, есть ли батч → вставили новый» БЕЗ исключающей
            # транзакции. Два процесса, стартовавшие одновременно, оба видели «батча нет»
            # и оба вставляли ⇒ роль получала половинки токена ОТ РАЗНЫХ ВЫВОДОВ и не могла
            # подтвердить прочитанное. Это не теория: приёмка bite-r16 (свойство P7) ловила
            # отказ в 4 прогонах из 13 — и НИ РАЗУ в одиночку, потому что на свободной
            # машине вызовы успевают разойтись во времени.
            # 🎯 Лечим СВОЙСТВОМ, а не аккуратностью: замок стоит В БАЗЕ
            # (ux_batch_race: UNIQUE(role, last_id) WHERE acked_at IS NULL), и второй
            # вставки не может быть по построению. Здесь — вторая половина: проигравший
            # гонку НЕ падает и НЕ выдумывает свой токен, а БЕРЁТ ЧУЖОЙ, уже записанный.
            # ⚖️ Почему замок не строже («один неподтверждённый батч на роль»): такой
            #    вариант проверен на копии живой базы и НЕ ВСТАЛ — он запретил бы законное,
            #    брошенный вчера батч рядом с сегодняшним. Замерено ДО кода.
            half1 = half2 = None
            for attempt in (1, 2):
                try:
                    h1, h2 = secrets.token_hex(3), secrets.token_hex(3)
                    conn.execute(
                        "INSERT INTO read_batches (token, role, last_id, shown_max) "
                        "VALUES (?, ?, ?, ?)", (f"{h1}-{h2}", role, confirm_max, confirm_max))
                    half1, half2 = h1, h2
                    break
                except sqlite3.IntegrityError:
                    # Кто-то опередил нас на тот же хвост — читаем ЕГО токен и работаем им.
                    row = conn.execute(
                        "SELECT token FROM read_batches WHERE role = ? AND last_id = ? "
                        "AND acked_at IS NULL", (role, confirm_max)).fetchone()
                    if row:
                        half1, half2 = row[0].split("-", 1)
                        break
                    # ⚠️ Строки нет — значит соперник её уже подтвердил и убрал. Пробуем
                    #    ещё раз: тогда вставка законна. Второго круга не даём, чтобы
                    #    молчаливый цикл не заменил собой отказ.
            if half1 is None:
                conn.rollback()
                conn.close()
                sys.exit("⛔ НЕ ВЫДАНО: батч на этот хвост заводится кем-то ещё прямо сейчас.\n"
                         "   Это НЕ поломка и НЕ «нечего читать» — позови ту же команду снова.")
        conn.commit()
        print(f"[begin-of-batch] {len(rows)} нот, #{rows[0][0]}…#{batch_max} (cursor={last_read}). "
              f"Токен разрезан: ПЕРВАЯ половина {half1}, вторая — в ПОСЛЕДНЕЙ строке.")
        for line in return_lines:      # карточка #466: под первой строкой, а не над ней
            print(line)
        return_lines = []
        if kinds is None:
            print("⚠️ поле адресата не прочитано (таблицы message_addressee в базе нет) — показано всё целиком.")
        else:
            count = collections.Counter(kinds[r[0]] for r in rows)
            print("📖 Телами " + f"{len(bodies)}: " + " · ".join(f"{word} {count[k]}" for k, word in BODY_KINDS.items())
                  + f". Заголовками {len(heads)}: чужих {count['other']} · своих {count['own']}.")
        if first_unshown is not None:
            # Верх подтверждения ниже верха показанного — говорим это ДО тел, а не только у --ack.
            where = (f"не сдвинет отметку прочитанного (она на #{last_read})"
                     if confirm_max <= last_read else
                     f"поднимет отметку прочитанного только до #{confirm_max}")
            print(f"⚠️  ПОКАЗАНО НЕ ПОДРЯД: записка #{first_unshown} в этот вывод не попала"
                  + (f" (отбор --tag {args.tag})" if args.tag else "")
                  + f". Подтверждение {where}: через непоказанное отметка не перескакивает, "
                  f"остальное придёт обычным чтением без отбора.")
        if rest_count:
            # ⚠️ ПРИЧИНА УСЕЧЕНИЯ НАЗЫВАЕТСЯ ЧЕСТНО — их ДВЕ, и совет у них РАЗНЫЙ.
            # Находка воскресшей канарейки @STUD #2861 (поймана свежей инкарнацией — она копирует
            # то, что читает, и не знает «как принято»): при R16-перевыдаче батч усечён НЕ лимитом
            # (1 нота при --limit 12), а неподтверждённым батчем прошлой сессии. Прежний текст всё
            # равно говорил «упёрся в лимит» и советовал `--limit N` — совет БЕСПОЛЕЗЕН до ack:
            # любой лимит отдаст тот же батч. Роль, поверившая тексту, зовёт снова, получает то же
            # самое и делает вывод «инструмент врёт» — там, где механика как раз честна (остаток
            # назван верно). ⇒ подача обесценивала верный механизм. Тот же класс, что P9: ответ
            # выглядел не тем, чем был.
            if reissue:
                print(f"⚠️  БАТЧ ПЕРЕВЫДАН (R16): прежний батч роли НЕ подтверждён, поэтому отданы "
                      f"те же {len(rows)} нот и тот же токен. **--limit здесь ни при чём** — любой "
                      f"лимит вернёт этот же батч.\n"
                      f"   За ним ещё {rest_count} нот (последняя #{rest_last}).\n"
                      f"   ⇒ ПОДТВЕРДИ ack (ниже) — отметка встанет на #{confirm_max}, и СЛЕДУЮЩИЙ "
                      f"вызов отдаст остаток. Менять --limit до ack бессмысленно.")
            else:
                print(f"⚠️  БАТЧ УПЁРСЯ В ЛИМИТ (--limit {args.limit}): за ним ещё {rest_count} нот "
                      f"(последняя #{rest_last}). Это НЕ «всё» — это «упёрлось».\n"
                      f"   Подтвердишь этот батч — отметка встанет на #{confirm_max}, остаток НЕ пропадёт: "
                      f"зови ридер снова. Нужен весь хвост сразу — --limit {rest_count + len(rows)}.")
        print()

    for line in return_lines:          # карточка #466: ключ не выдан — строки не теряются
        print(line)
    # Тот же предикат, что и в указателе — ОДИН модуль, не вторая копия рядом.
    # 07.08 две копии проверки разъехались молча, и роль поверила той, что мягче.
    urg = urgency.annotate(conn, rows, reader=args.role)
    for row in bodies:
        msg_id, writer, ts, body, tags, priority, _broadcast = row
        burn, why = urg[msg_id]
        prio_mark = (f" ⚠️{priority}" if burn else
                     (f" ⚠️{priority}·снято: {why}" if priority in urgency.MARKED and why else ""))
        tags_list = json.loads(tags) if tags else []
        tags_str = " ".join(f"[{t}]" for t in tags_list)
        whom = f" · {BODY_KINDS[kinds[msg_id]]}" if kinds is not None else ""
        print(f"--- #{msg_id} [{writer}] {utc_to_local(ts)}{prio_mark}{whom} {tags_str}")
        print(body)
        print()
    if heads:
        cards = own_cards(conn, role, heads)
        print(f"── ЗАГОЛОВКАМИ ({len(heads)}): записки не вам, не в копии и не всем; свои — тоже ──")
        for row in heads:
            print(head_line(row, urg[row[0]], addressees.get(row[0]), role, cards.get(row[0])))
        some = ", ".join(str(r[0]) for r in heads[:3])
        dbq = (Path(__file__).resolve().parent / "db-q.py").as_posix()
        print(f"   Тело — по номеру: python {dbq}{_db_part(args.db, None)} "
              f"\"SELECT id, writer_role, body_md FROM messages_all WHERE id IN ({some})\"")
        print()

    # ── ④ КАРТОЧКИ РОЛИ — ТАМ, ГДЕ ИХ И ТАК ЧИТАЮТ (#112 ④) ───────────────────────────
    # Замер 07.08: 23 открытых карточки старше суток, старшей 26 дней, и НИКТО их не
    # показывал — список жил в команде `backlog.py list`, которую надо ВСПОМНИТЬ. Ровно
    # так же умерла ручка `--task`: существовала всегда, не позвана ни разу за 1724 записки.
    # ⇒ Место выбрано не «где удобно печатать», а ГДЕ РОЛЬ И ТАК СМОТРИТ — конец батча ленты.
    # ⚠️ СТОИТ ДО end-of-batch НАМЕРЕННО: половинка токена обязана остаться в ПОСЛЕДНЕЙ
    # строке вывода. Экран отбора, сдвинувший её, сломал бы механизм, ради которого он там.
    if rows:
        for line in reminder_block(str(db_path), role):
            print(line)
        print()

    if issue:
        # Остаток печатаем и ЗДЕСЬ, у самой команды --ack: ack — это момент решения «я всё
        # прочитал». Сигнал в начале батча роль увидит ДО чтения тел и к концу забудет —
        # а забыть здесь стоило контуру 21 минуту (CORE #2264 ①).
        why = (f"батч ПЕРЕВЫДАН (R16, прежний не подтверждён) — --limit ни при чём, ack откроет остаток"
               if reissue else f"батч упёрся в --limit {args.limit}")
        # 🔴 ЭТО НАПОМИНАНИЕ ПЕЧАТАЕТСЯ ПЕРЕД КОМАНДОЙ --ack, А НЕ ПОСЛЕ НЕЁ. Прежде оно
        # приклеивалось хвостом К СТРОКЕ С ПОЛОВИНКОЙ ТОКЕНА — и первая строка вывода,
        # обещавшая «вторая половина — в ПОСЛЕДНЕЙ строке», при непустом остатке ЛГАЛА:
        # последней была эта самая ⚠️-строка. Дыры не было (tail всё равно не отдаёт
        # половинку), но роль, поверившая надписи и взявшая последнюю строку, получала
        # предупреждение вместо токена. Класс дня @CORE: механизм честен, а текст рядом
        # с ним лжёт — и чинится он правкой ТЕКСТА ИЛИ ПОРЯДКА, здесь порядка.
        if rest_count:
            print(f"⚠️  И ПОМНИ: за этим батчем ещё {rest_count} нот (последняя #{rest_last}) — "
                  f"{why}, это НЕ конец ленты. "
                  f"ACK честен (показанное прочитано), но хвост НЕ прочитан.")
        if first_unshown is not None:
            print(f"⚠️  И ПОМНИ: показано не подряд (первая непоказанная — #{first_unshown}); "
                  f"ack поднимет отметку прочитанного не выше #{max(confirm_max, last_read)}.")
        # ⚠️ КОМАНДА ПЕЧАТАЕТСЯ АБСОЛЮТНЫМ ПУТЁМ И БЕЗ `--db`, пока база та, что рядом со скриптом; у другой базы --db
        # печатается, иначе подтверждение ушло бы не в ту базу. Находка канарейки @STUD #2861:
        # прежняя строка печатала `python <КОНТУР>/.mezosync/scripts/read-messages.py — то есть РАБОЧИЙ вывод,
        # который роль читает КАЖДЫЙ цикл ленты (чаще, чем шапку read-phoenix!), учил СРАЗУ ДВУМ
        # отозванным формам: относительному вызову скрипта (F20: при уехавшем CWD молча пишет в
        # другую живую БД) и снятому `--db` (R15a, норма владельца 26.07). И выглядел авторитетно —
        # абсолютный путь к БД делал строку «официальной», её копировали буквально.
        # 🔴 Гард «форма вызова» этого НЕ видел по построению: он смотрит CLAUDE.md и read-phoenix.py
        # регуляркой `python\s+\.mezosync[\\/]scripts` — форма ВООБЩЕ БЕЗ ПУТИ под неё не подпадает.
        # ⇒ вершина учащих поверхностей была не одна; рабочий вывод важнее docstring (ранжир @STUD).
        # ⛔ РАЗГОН СНА ПЕЧАТАЕТСЯ ЗДЕСЬ, ДО СТРОКИ С ТОКЕНОМ, А НЕ ПОСЛЕ НЕЁ.
        # Вторая половина ключа подтверждения обязана остаться В ПОСЛЕДНЕЙ строке вывода —
        # так обещает первая строка. Моя строка после токена сломала бы чужой контракт ради
        # своего удобства, и ровно этот класс уже чинили выше по коду (@CORE: механизм честен,
        # а текст рядом лжёт). Удобство не имеет права двигать чужой инвариант.
        print(sync_backoff.reader_line(db_path, role))
        me = Path(__file__).resolve().as_posix()
        print(f"[end-of-batch] Прочитал ЦЕЛИКОМ — подтверди СКЛЕЙКОЙ обеих половин "
              f"(первая — в ПЕРВОЙ строке вывода):\n"
              f"  python {me} --role {role}{_db_part(args.db, None)} --ack <первая>-{half2}")
    elif args.all:
        print(f"[--all] разведка без отметки прочитанного: {len(rows)} нот, токен не выдан")

    conn.close()


if __name__ == "__main__":
    main()
