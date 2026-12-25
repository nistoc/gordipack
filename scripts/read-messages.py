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
--all (разведка телами по всей ленте) снят: отказ кодом 2 и готовая команда db-q.py.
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

ТЕЛО В СЛУЖБЕ — У ВСЕХ РЕЖИМОВ. Их исполняет служба (vnext/service/GordiWall), тело «feed-write»:
· обычное чтение — подкоманда read-feed (FeedWriteBody.ReadFeed.cs). Проверка нового чата — своей транзакцией, как у
  соседних режимов; выдача — одна транзакция BEGIN IMMEDIATE: отметка прочитанного → отбор → чистка выдач старше семи
  суток → неподтверждённая выдача → ключ → весь текст вывода. Печать — после фиксации: код 70 значит «ключа не было».
  Конец вывода со второй половиной ключа приходит полем tail служебной строки: этот скрипт печатает вывод, свою строку о
  новом с прошлого чтения (sync_backoff) и последним — tail.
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
  mark_returned; у read-feed ещё tail); скрипт её отделяет и не печатает. Событий об отказе чтение не пишет.
Здесь остались разбор аргументов (--limit, --tag, --basis), --wake (зовёт две половины по очереди), отказы
--limit <= 0 и --all, путь базы (от расположения скрипта, с проверкой объявления о правке), имя роли верхним регистром,
проверка колонок read_batches (batches_table_gap), номера чужих записок, показанных заголовком, для --ack (note_kinds),
напоминание об открытых карточках и печатаемые команды: путь этого скрипта, команда чтения ленты с --db по правилу
read_mark._reader_cmd и команда проверки касания нового чата (db-q.py, только чтение). Соединение с базой закрывается ДО
вызова службы. Службу находит mezo_wall.py.
Исходов у вызова три. Упорядоченный — вывод и код тела. Не записано — службы нет (одна строка в stderr и код 69),
служба прежнего выпуска без подкоманды (её строка и код 64), служба упала и откатила свою транзакцию (одна строка
«тело feed-write: <причина>» и код 70 там, где прежний код падал трассировкой Python): вывод тела как есть и его код;
при 70 после проверки нового чата скрипт называет, что записано до сбоя. Иначе исход неизвестен (служба запускалась,
а ответ не разобран) — код 6 и слова, что повторить и чем проверить.
"""

import argparse
import json
import os
import re
import secrets
import sqlite3
import sys
from pathlib import Path

from mezo_paths import resolve_db   # R15a: путь к БД — от расположения скрипта, не от CWD
import mezo_read                    # чтение базы — через службу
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


# Отметку прочитанного новому чату роли возвращает служба; модуль даёт номер чата и команды для её строк. Обёрнут по той
# же норме: отказ модуля не вправе сломать чтение ленты — без него чтение идёт без проверки нового чата.
try:
    import read_mark
except Exception:  # noqa: BLE001
    read_mark = None


# ── КОМУ ЗАПИСКА: по виду --ack называет службе, что показано заголовком ──────────────────────────────────────────
# Печатает записки служба (KindOf в FeedWriteBody.ReadFeed.cs): правило здесь и там обязано совпадать, его сверяет
# приёмка bite-feed-narrow-view.py, случай ⑨.
# «Всем» пишут по-разному: write-message.py ставит колонку broadcast, broadcast.py — метку ALL (и CTA при призыве),
# прежние выпуски клали слово «всем» в поле адресата.
EVERYONE_TAGS = {"ALL", "CTA"}
EVERYONE_NAMES = {"ALL", "ВСЕ", "ВСЕМ"}
NOTE_COLUMNS = "id, writer_role, tags, broadcast"


def note_columns(conn):
    """→ NOTE_COLUMNS для запроса. В базе, рождённой на ранней схеме, колонки broadcast нет, и шага схемы на неё нет:
    объявления колонкой там не записаны, вместо неё — ноль."""
    there = any(row[1] == "broadcast" for row in conn.execute("PRAGMA table_info(messages)"))
    return NOTE_COLUMNS if there else NOTE_COLUMNS.replace("broadcast", "0 AS broadcast")


def note_kinds(conn, role, rows):
    """→ {номер: вид}. Виды: own — своя · to — вам · cc — копия · all — всем · none — адресат не назван · other — чужая;
    первый подошедший сверху вниз. Заголовками печатаются own и other, остальные — телами.
    Поля адресата в базе нет — None: различить нечем, и показано всё телами. rows — строки NOTE_COLUMNS."""
    names = {}
    try:
        for mid, who, kind in conn.execute(
                "SELECT message_id, UPPER(role), kind FROM message_addressee WHERE message_id BETWEEN ? AND ? "
                "ORDER BY message_id, kind DESC, role", (min(r[0] for r in rows), max(r[0] for r in rows))):
            names.setdefault(mid, []).append((who, kind))
    except sqlite3.OperationalError as e:
        if "no such table" not in str(e):
            raise
        return None
    kinds = {}
    for mid, writer, tags, broadcast in rows:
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
    return kinds


def shown_as_heads(conn, role, token):
    """→ номера чужих записок, которые выдача с этим ключом показала заголовком: диапазон — от отметки прочитанного до
    верха показанного. Выдачи или поля адресата нет — пусто: служба запишет весь диапазон прочитанным, как и было."""
    try:
        batch = conn.execute("SELECT COALESCE(shown_max, last_id) FROM read_batches WHERE token = ? AND role = ?",
                             (token, role)).fetchone()
        mark = conn.execute("SELECT last_read_id FROM read_cursors WHERE reader_role = ?", (role,)).fetchone()
        rows = conn.execute(f"SELECT {note_columns(conn)} FROM messages WHERE id > ? AND id <= ? ORDER BY id",
                            (mark[0] if mark else 0, batch[0])).fetchall() if batch else []
        kinds = note_kinds(conn, role, rows) if rows else None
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
                  в тот момент, когда расхождение возникает. Уборка через 7 суток — при выдаче
                  ключа, у службы.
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
FEED_LIMIT = 50           # записок в одной выдаче обычного чтения без --limit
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


# ── ЧТЕНИЕ ИСПОЛНЯЕТ СЛУЖБА: тело feed-write, подкоманды read-feed (обычное чтение), read-to-me (--to-me) и read-index
# (--index, --pass-by-index). Здесь — запрос, отделение служебной строки ответа и слова при исходе, который из ответа
# не следует.
# Коды, которые обзор --wake не глотает: исход неизвестен, запрос не принят, службы нет, служба упала.
WAKE_LOUD_CODES = (UNKNOWN_OUTCOME_CODE, 64, NO_SERVICE_CODE, 70)
SERVICE_LINE_KEYS = {"nonce", "cmd", "done", "touched", "mark_returned"}
FEED_LINE_KEYS = SERVICE_LINE_KEYS | {"tail"}       # tail — конец вывода обычного чтения, со второй половиной ключа
# Номер чата подставляется в команду проверки касания, только если после strip и lower он из 0-9, a-z и «-» и не длиннее
# 64 знаков: кавычки и знаки оболочки в номере сделали бы печатаемую команду неисполнимой или опасной. Иначе команда
# отбирает строки по одной роли, а под ней — строка ODD_CHAT_NOTE
CHAT_NUMBER_FORM = re.compile(r"[0-9a-z-]{1,64}")
ODD_CHAT_NOTE = ("   номер чата в команду проверки не подставлен: в нём необычные знаки (допустимы 0-9, a-z и «-», "
                 "до 64 знаков) — команда отбирает строки по одной роли")


def _split_service_line(out, nonce, cmd):
    """→ (вывод без служебной строки, служебная строка словарём), если последняя строка stdout — служебная строка
    ЭТОГО вызова: один JSON-объект ровно со своим перечнем ключей, свой nonce, своя подкоманда, три признака — истина
    или ложь, tail у обычного чтения — строка.
    Иначе → (вывод как есть, None): чужая или битая строка служебной не считается."""
    if not out.endswith("\n"):
        return out, None
    head, sep, last = out[:-1].rpartition("\n")
    try:
        line = json.loads(last)
    except (ValueError, RecursionError):
        return out, None
    keys = FEED_LINE_KEYS if cmd == "read-feed" else SERVICE_LINE_KEYS
    if (not isinstance(line, dict) or set(line) != keys or line["nonce"] != nonce
            or line["cmd"] != cmd
            or not all(isinstance(line[key], bool) for key in ("done", "touched", "mark_returned"))
            or not isinstance(line.get("tail", ""), str)):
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
    """Чтение ленты делает тело feed-write службы: обычное — подкоманда read-feed (она одна выдаёт ключ подтверждения),
    --to-me — read-to-me, --index и --pass-by-index — read-index.
    Поля запроса считаются по conn до закрытия: номер чата (как есть, из среды; без read_mark — нет), путь этого
    скрипта, путь читалки и db-q.py рядом с read_mark и « --db <путь>» по правилу read_mark._db_option. Соединение
    закрывается ДО вызова службы: тело берёт замок записи.
    Исходов три. Упорядоченный — код 0, 1 или 2 и своя служебная строка с done: вывод без неё и код тела; у обычного
    чтения за выводом — строка о новом с прошлого чтения и конец вывода со второй половиной ключа, последним. Не
    записано — 64, 69, или 70 со строкой «тело feed-write: …» первой: вывод тела как есть и его код, а при 70 — что
    записано до сбоя и команда проверки касания. Иначе исход неизвестен — слова по режиму и код 6.
    wake_half — общее состояние обзора --wake: вернул ли отметку новый чат в первой половине (уходит во вторую полем
    mark_returned) и команда проверки касания — обзор печатает её один раз в конце."""
    cmd = "read-index" if args.index else "read-to-me" if args.to_me else "read-feed"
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
    if cmd == "read-feed":              # у обычного чтения эти команды печатаются и без номера чата
        db_option = _db_part(args.db, db_option)
        dbq = dbq or (Path(__file__).resolve().parent / "db-q.py").as_posix()
    nonce = secrets.token_hex(16)
    request = {"cmd": cmd, "db": str(Path(args.db)), "role": role, "role_arg": args.role, "chat": chat,
               "register": args.register, "all": args.all, "tag": args.tag, "limit": str(args.limit),
               "client": client, "reader_script": reader_script, "db_option": db_option, "dbq": dbq,
               "mark_returned": bool(wake_half and wake_half["mark_returned"]), "nonce": nonce}
    if args.index:
        request.update({"to_me": args.to_me, "pass": args.pass_by_index, "basis": args.basis})
    else:
        # Напоминание об открытых карточках печатается под записками; считается здесь, своим соединением только для чтения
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
        if cmd == "read-feed" and code == 0:
            print(sync_backoff.reader_line(args.db, role))
            if line["tail"]:
                print(line["tail"])     # вторая половина ключа — последней строкой вывода, как обещает первая
        sys.stderr.write(err)
        sys.stdout.flush()
        sys.stderr.flush()
        return code

    if code in (64, NO_SERVICE_CODE) or (code == 70 and err_lines and err_lines[0].startswith("тело feed-write:")):
        sys.stdout.write(shown)
        sys.stderr.write(err)
        sys.stdout.flush()
        if code == 64 and cmd == "read-feed":
            notes.append("   лента не прочитана, отметка прочитанного не тронута. Обычная причина — служба старше "
                         "скриптов: поставь службу этого выпуска")
        if code == 70:
            if line is None:
                notes.append("   сбой до проверки нового чата — не записано ничего")
            else:
                if line["touched"]:
                    notes.append("   касание нового чата записано (строки выше) и повторно не придёт")
                if cmd == "read-feed":
                    notes.append("   ключ подтверждения НЕ выдан — повтори ту же команду")
                elif cmd == "read-to-me":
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
        if cmd == "read-feed":
            same = (" --register" if args.register else "") + (f' --tag "{args.tag}"' if args.tag else "") \
                + (f" --limit {args.limit}" if args.limit != FEED_LIMIT else "")
            notes.append(f"⛔ исход неизвестен — ключ подтверждения мог быть выдан. Повтори ту же команду — "
                         f"неподтверждённая выдача вернётся с тем же ключом: {base}{same}{db_part}")
        elif cmd == "read-to-me":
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
    parser.add_argument("--all", action="store_true",
                        help="снят: отказ кодом 2 и готовая команда db-q.py — искать в ленте запросом")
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
        args.limit = -1 if args.index else FEED_LIMIT

    # R15a: резолв от расположения СКРИПТА. Абсолютный --db как есть, относительный — от корня
    # мезосинка (а не от CWD), пустой — дефолт. Несуществующий даёт ГРОМКУЮ ошибку внутри
    # resolve_db, с названной причиной (прежнее «ERR: БД не найдена» молчало о том, что виноват CWD).
    args.db = str(resolve_db(args.db, __file__))
    db_path = Path(args.db)

    if args.all:
        dbq = (Path(__file__).resolve().parent / "db-q.py").as_posix()
        print("⛔ --all снят: искать по всей ленте — запросом, а не чтением. Лента не читалась, отметка прочитанного "
              "не тронута.")
        print(f"   👉 python {dbq}{_db_part(args.db, None)} \"SELECT id, timestamp, writer_role, substr(body_md, 1, 200) "
              f"AS head FROM messages_all ORDER BY id DESC LIMIT 50\"")
        sys.exit(2)

    # Регистр роли нормализуется ЗДЕСЬ: reader_role — PRIMARY KEY без COLLATE NOCASE,
    # и «--role eye» до 16.07 молча заводил ВТОРУЮ отметку прочитанного с нуля (EYE #2063,
    # 8 мёртвых lowercase-строк в read_cursors были именно этим).
    role = args.role.upper()

    conn = mezo_read.connect(db_path, __file__, timeout=5)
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

    # Читает служба (read_by_service выше); соединение закрывается внутри до её вызова. wake_half — общее состояние
    # половин обзора --wake
    sys.exit(read_by_service(conn, args, role, wake_half))


if __name__ == "__main__":
    main()
