# -*- coding: utf-8 -*-
"""read_mark.py — ВОЗВРАТ ОТМЕТКИ ПРОЧИТАННОГО ПРИ НОВОМ ЧАТЕ РОЛИ (карточка #466, пункт ①).

БЕДА. Роль сохраняет память (раздел state), потом читает ленту и подтверждает прочитанное.
Чат закрылся — новый чат роли получает память, в которой прочитанного после сохранения НЕТ,
а отметка прочитанного уже стоит за ним. Эти записки новый чат не увидит никогда.

ЧТО С ЭТИМ ДЕЛАЕТСЯ. И то и другое пишет служба (vnext/service/GordiWall):
  снимок    — сохраняя state своей рукой, роль той же транзакцией запоминает отметку прочитанного
              (таблица phoenix_read_marks; FeedWriteBody.ReadSnapshot.cs, тело memory-write);
  возврат   — когда НОВЫЙ чат роли впервые читает ленту или пишет память, отметка опускается до
              последнего снимка, а неподтверждённые выдачи прежнего чата выше новой отметки ГАСНУТ
              (таблица read_batch_voids): их ключи больше не сдвинут отметку через возвращённое
              окно (FeedWriteBody.ReadTouch.cs, тела feed-write и memory-write).
ЧТО ОСТАЛОСЬ В МОДУЛЕ.
  forecast()    — только печать для машинного слоя памяти: «при первом чтении отметка вернётся»;
  first_touch() — возврат на Python. Инструменты его не зовут: с ним, как с образцом, сверяет службу
                  приёмка bite-feed-read-nokey.py (случай Н5).
Отказ подтверждения погашенным ключом печатает служба (тело feed-write, подкоманда read-ack —
vnext/service/GordiWall/FeedWriteBody.ReadAck.cs); команду чтения ленты для него считает здесь
_reader_cmd(), и read-messages.py присылает её службе готовой строкой.

КАК УЗНАЁТСЯ НОВЫЙ ЧАТ. Номер чата — переменная CLAUDE_CODE_SESSION_ID (её ставит приложение,
она же role_sessions.transcript_id; помощники чата несут тот же номер). Новый чат = пары
(роль, номер) нет в chat_seen, и номер не записан за другой ролью. Номера нет — возврата нет.

⚖️ ПОЧЕМУ ГАШЕНИЕ, А НЕ ОТКАЗ ПО ЧАСУ (третий круг, комментарий карточки 2026-10-31 10:08 UTC).
Второй круг отклонял ключ, выданный раньше последнего возврата, — перевыдача R16 отдавала
тот же ключ снова, и отметка запиралась до 7 суток. Погашенная выдача получает acked_at,
выходит из замка ux_batch_race и из перевыдачи — следующее чтение выдаёт НОВЫЙ ключ.
Цена — прежний чат, если ещё жив, перечитает окно; запирания нет по построению.

⛔ Модуль НЕ создаёт таблиц: их заводит шаг схемы migrations/20261031-read-mark-at-save.py.
Нет таблиц — функции молчат и ничего не трогают (forecast говорит, что шаг не сведён).
"""
import os
import sqlite3
from pathlib import Path

import mezo_paths

CHAT_ENV = "CLAUDE_CODE_SESSION_ID"
STEP = "20261031-read-mark-at-save"
TABLES = ("phoenix_read_marks", "chat_seen", "read_batch_voids")
# решение владельца 2026-10-03 13:33 UTC («принять как есть» со строкой о --wake)
BIG_WINDOW_NOTES = 50
BIG_WINDOW_BYTES = 200 * 1024

HERE = Path(__file__).resolve().parent


def chat_id():
    """→ номер чата в нижнем регистре или None."""
    value = (os.environ.get(CHAT_ENV) or "").strip().lower()
    return value or None


def _tables(conn):
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def tables_ready(conn):
    have = _tables(conn)
    return all(t in have for t in TABLES)


def owners_of_chat(conn, chat):
    """→ роли, за которыми записан чат (по алфавиту), или пустой список.

    Решение ② первого круга: текущие записи role_sessions решают; история — только последняя
    запись номера и только когда в role_sessions его нет (чат, переведённый к другой роли,
    не остаётся «чужим» навсегда). Номер сравнивается без регистра и без пробелов по краям —
    так же, как его берёт посев шага (находка противника 31.10, M3)."""
    try:
        rows = conn.execute("SELECT DISTINCT upper(role) FROM role_sessions "
                            "WHERE lower(trim(transcript_id)) = ? ORDER BY 1", (chat,)).fetchall()
        if rows:
            return [r[0] for r in rows]
        row = conn.execute("SELECT role FROM role_sessions_history WHERE lower(trim(transcript_id)) = ? "
                           "ORDER BY id DESC LIMIT 1", (chat,)).fetchone()
        return [row[0].upper()] if row else []
    except sqlite3.OperationalError:     # контур без колонки transcript_id или без истории
        return []


def foreign_owners(conn, chat, role):
    """→ (чужие роли чата, записан ли чат и за этой ролью).

    Номер, записанный за двумя ролями сразу, — чужой для обеих: «номер не записан за другой
    ролью» — часть определения нового чата. Прежде брался первый попавшийся ряд реестра, и исход
    зависел от порядка строк (находка противника 31.10, R3)."""
    owners = owners_of_chat(conn, chat)
    return [o for o in owners if o != role], role in owners


def _shared_lines(chat, role, foreign, what):
    return [f"⚠️ {what}: номер чата {chat[:8]}… записан в реестре чатов и за {role}, и за "
            f"{', '.join(foreign)} — такой чат чужой для каждой из них. Оставь номер за одной ролью"]


# Три чтения ниже — текстом SQL, а не именованным запросом: их зовёт first_touch, а он пишет и идёт соединением sqlite3.
def _seen(conn, role, chat):
    return conn.execute("SELECT 1 FROM chat_seen WHERE role = ? AND chat_id = ?",
                        (role, chat)).fetchone() is not None


def _cursor(conn, role):
    row = conn.execute("SELECT last_read_id FROM read_cursors WHERE reader_role = ?",
                       (role,)).fetchone()
    return row[0] if row else None


def latest_mark(conn, role):
    """→ (id, read_mark, at, how) последнего снимка роли или None."""
    return conn.execute("SELECT id, read_mark, at, how FROM phoenix_read_marks WHERE role = ? "
                        "ORDER BY id DESC LIMIT 1", (role,)).fetchone()


def window(conn, low, high):
    """→ (записок в ленте, байт в ленте, записок уже в архиве) для окна (low, high]."""
    n, size = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(length(CAST(body_md AS BLOB))), 0) FROM messages "
        "WHERE id > ? AND id <= ?", (low, high)).fetchone()
    try:
        archived = conn.execute("SELECT COUNT(*) FROM messages_archive WHERE id > ? AND id <= ?",
                                (low, high)).fetchone()[0]
    except sqlite3.OperationalError:
        archived = 0
    return n, size, archived


def _db_option(conn):
    """«--db <путь>» для печатаемых команд, если база не та, что рядом со скриптами."""
    try:
        path = Path(conn.execute("PRAGMA database_list").fetchone()[2]).resolve()
        path = mezo_paths.pointer_of(path) or path     # база за указателем: в командах её называют прежним адресом
    except (sqlite3.Error, TypeError, OSError):
        return ""
    default = (HERE.parent / "mezosync.db").resolve()
    return "" if path == default else f" --db {path.as_posix()}"


def _reader_cmd(conn, role, extra=""):
    return f"python {(HERE / 'read-messages.py').as_posix()} --role {role}{extra}{_db_option(conn)}"


def _window_lines(conn, role, low, high):
    n, size, archived = window(conn, low, high)
    lines = []
    if n:
        tail = " (кроме ушедших в архив — строка ниже)" if archived else ""
        lines.append(f"   записки #{low + 1}…#{high} придут снова{tail} — их читал прежний чат, этот их не видел")
    if not n and not archived:
        # окно ушло из ленты мимо архива (строки удалены): обещать «придут снова» было бы неправдой
        lines.append(f"   ⚠️ записок окна #{low + 1}…#{high} нет ни в ленте, ни в архиве — показать нечего; "
                     f"отметка всё равно на #{low}")
    if archived:
        dbq = (HERE / "db-q.py").as_posix()
        lines.append(f"   📦 из окна уже в архиве: {archived} — лента их не покажет, читать запросом:\n"
                     f"      python {dbq}{_db_option(conn)} \"SELECT id, writer_role, timestamp, body_md "
                     f"FROM messages_archive WHERE id > {low} AND id <= {high} ORDER BY id\"")
    if n > BIG_WINDOW_NOTES or size > BIG_WINDOW_BYTES:
        lines.append(f"   ⚠️ окно большое: {n} записок, {size // 1024} КБ — начни с обзора: "
                     f"{_reader_cmd(conn, role, ' --wake')}")
    return lines


def first_touch(conn, role, source):
    """Проверка нового чата роли. → строки для печати (пустой список — ничего не случилось).

    Образец для приёмок: инструменты касаются чата через службу (FeedWriteBody.ReadTouch.cs), строки и
    таблицы у неё те же — их сверяет приёмка bite-feed-read-nokey.py с source="read-messages". Своему
    новому чату строка chat_seen пишется ВСЕГДА, даже без снимка: без неё сохранение памяти не запишет
    снимок никогда (находка 5 второго круга)."""
    chat = chat_id()
    if chat is None or not tables_ready(conn):
        return []
    role = role.upper()
    if _seen(conn, role, chat):
        return []
    foreign, mine_too = foreign_owners(conn, chat, role)
    if foreign:                        # чужой чат: ни возврата, ни строки chat_seen
        return _shared_lines(chat, role, foreign, "отметка прочитанного не возвращается") if mine_too else []
    if conn.in_transaction:
        conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        # повторная проверка под замком: параллельные вызовы одного чата дают один возврат
        if _seen(conn, role, chat):
            conn.rollback()
            return []
        cur = _cursor(conn, role)
        if cur is None:                # роль не заведена — заводит только --register
            conn.rollback()
            return []
        mark = latest_mark(conn, role)
        new = min(cur, mark[1]) if mark else cur
        voided = 0
        if new < cur:
            conn.execute("UPDATE read_cursors SET last_read_id = ?, updated_at = datetime('now') "
                         "WHERE reader_role = ?", (new, role))
            if "read_batches" in _tables(conn):
                open_batches = conn.execute(
                    "SELECT token, last_id FROM read_batches WHERE role = ? AND acked_at IS NULL "
                    "AND last_id > ?", (role, new)).fetchall()
                for token, last_id in open_batches:
                    conn.execute("INSERT OR IGNORE INTO read_batch_voids (token, role, chat_id, "
                                 "cursor_before, cursor_after, batch_last_id) VALUES (?,?,?,?,?,?)",
                                 (token, role, chat, cur, new, last_id))
                    conn.execute("UPDATE read_batches SET acked_at = datetime('now') "
                                 "WHERE token = ?", (token,))
                voided = len(open_batches)
            conn.execute("INSERT INTO audit_log (actor_role, action, target, diff_md) "
                         "VALUES (?, 'read_mark_return', ?, ?)",
                         (role, f"read_cursors.{role}",
                          f"новый чат {chat} ({source}): отметка #{cur} → #{new} по снимку "
                          f"id={mark[0]} ({mark[2]} UTC, {mark[3]}); погашено выдач: {voided}"))
        conn.execute("INSERT INTO chat_seen (role, chat_id, cursor_before, cursor_after, mark_id, "
                     "source) VALUES (?,?,?,?,?,?)",
                     (role, chat, cur, new, mark[0] if mark else None, source))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    if mark is None:
        return [f"↩ новый чат роли {role} (номер {chat[:8]}…): снимка отметки прочитанного ещё нет — "
                f"он появится с первым сохранением раздела state"]
    if new == cur:
        return [f"↩ новый чат роли {role} (номер {chat[:8]}…): возвращать нечего — после сохранения "
                f"памяти ({mark[2]} UTC) прежний чат ленту дальше #{cur} не подтверждал"]
    lines = [f"↩ ОТМЕТКА ПРОЧИТАННОГО ВОЗВРАЩЕНА #{cur} → #{new}: это новый чат роли {role} "
             f"(номер {chat[:8]}…), а прежний подтверждал ленту после сохранения памяти "
             f"({mark[2]} UTC)."]
    if voided:
        lines.append(f"   погашено неподтверждённых выдач прежнего чата: {voided} — их ключи "
                     f"отметку больше не сдвинут")
    lines += _window_lines(conn, role, new, cur)
    if source != "read-messages":
        lines.append(f"   👉 прочитай ленту: {_reader_cmd(conn, role)}")
    return lines


def forecast(conn, role):
    """→ строки для машинного слоя памяти. Только чтение; при пустом прогнозе — пустой список."""
    role = role.upper()
    chat = chat_id()
    if not tables_ready(conn):
        return ([f"   ⚠️ возврат отметки прочитанного при новом чате НЕ работает: шаг схемы "
                 f"{STEP} не сведён"] if chat else [])
    mark = conn.named("memory-read-mark", role=role).fetchone()
    cur = next((read for _role, read, _at in conn.named("feed-marks", role=role)), None)
    if mark is None or cur is None or mark[1] >= cur:
        return []
    if chat is None:
        return [f"   ⚠️ номер чата неизвестен (нет {CHAT_ENV}): при новом чате отметка "
                f"прочитанного #{cur} НЕ вернётся к снимку #{mark[1]}"]
    if conn.named("feed-chat-seen", role=role, chat=chat).fetchone():
        return []
    foreign, _ = foreign_owners(conn, chat, role)
    if foreign:
        return []
    counted = {source: (n, size) for source, n, size in conn.named("feed-size", after=mark[1], upto=cur)}
    (n, size), (archived, _) = counted.get("live", (0, 0)), counted.get("archive", (0, 0))
    lines = [f"   ↩ это новый чат роли: при первом чтении ленты или записи памяти отметка вернётся "
             f"#{cur} → #{mark[1]} ({n} записок, {size // 1024} КБ"
             + (f", ещё {archived} в архиве" if archived else "") + ")"]
    if n > BIG_WINDOW_NOTES or size > BIG_WINDOW_BYTES:
        lines.append(f"      окно большое — начни с обзора: {_reader_cmd(conn, role, ' --wake')}")
    return lines
