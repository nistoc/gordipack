# -*- coding: utf-8 -*-
"""20261212-improve-events — СОБЫТИЯ КОНТУРА И ИХ КЛАССЫ СО СЧЁТЧИКОМ (план 16, этап 1).

ПРЕДМЕТ. Контур учится на своих сбоях только тогда, когда сбой где-то записан и сосчитан. До этого шага
события жили прозой — в записках ленты и в памяти ролей: «опять не хватило инструмента», «близкий промах»,
«сбой той же программы». Сколько раз случилось одно и то же, ответить было нечем, кроме перечитывания ленты.

ЧТО ДЕЛАЕТ ШАГ. Заводит три таблицы и один указатель:
  · improve_classes   — класс события: ключ, состояние (new · assessed · measured · verified · failed), счётчик
                        событий, час первого и последнего события, кто завёл;
  · improve_events    — само событие: час, кто записал, вид (failure · tool-gap · new-task · near-miss), источник
                        (role · tool · owner · contour), ключ класса, текст, и по желанию — программа, код выхода,
                        номер карточки, номер записки;
  · improve_class_log — журнал состояний класса: из какого в какое, кто и когда, пояснение;
  · указатель improve_events_class — события класса по часу.

КТО ПИШЕТ. Только служба пакета (тело `improve` в vnext/service/GordiWall/ImproveBody.cs) через тонкий клиент
scripts/improve.py и молчаливого помощника scripts/mezo_improve.py. Прямая SQL-запись в эти таблицы из файла .py
пакета — находка проверки vnext/tools/guard-wall-writers.py. Триггеров отказа записи мимо службы шаг НЕ ставит.

⚖️ ГРАНИЦЫ, НАЗВАННЫЕ ВСЛУХ:
  · шаг ничего не удаляет и ни одной существующей таблицы не трогает;
  · внешних ключей нет намеренно: что названные карточка и записка существуют, проверяет тело службы при записи
    (записка ищется и в архиве ленты, а внешний ключ на одну таблицу его бы не видел);
  · полнотекстового индекса нет: событий десятки и сотни, поиск по тексту обходится обычным отбором.

Повторный прогон: все объекты на месте — «уже сведено», код 0; часть на месте — отказ, код 1 (шаг не достраивает
половину прерванного прогона: какая половина верна, решает человек). --dry-run базу не трогает.
"""
import argparse
import io
import os
import sqlite3
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)
from schema_journal import record_step, verify  # noqa: E402

VERSION = "20261212-improve-events"

TABLES = ('improve_classes', 'improve_events', 'improve_class_log')
OBJECTS = TABLES + ('improve_events_class',)

QUERIES = (
    """CREATE TABLE improve_classes (
    class_key    TEXT PRIMARY KEY CHECK (length(trim(class_key)) > 0),
    state        TEXT NOT NULL DEFAULT 'new' CHECK (state IN ('new','assessed','measured','verified','failed')),
    events_count INTEGER NOT NULL DEFAULT 0,
    first_at     TEXT NOT NULL DEFAULT (datetime('now')),
    last_at      TEXT NOT NULL DEFAULT (datetime('now')),
    created_by   TEXT NOT NULL)""",
    """CREATE TABLE improve_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    at         TEXT NOT NULL DEFAULT (datetime('now')),
    actor_role TEXT NOT NULL,
    kind       TEXT NOT NULL CHECK (kind IN ('failure','tool-gap','new-task','near-miss')),
    source     TEXT NOT NULL CHECK (source IN ('role','tool','owner','contour')),
    class_key  TEXT NOT NULL CHECK (length(trim(class_key)) > 0),
    body_md    TEXT NOT NULL,
    tool       TEXT, exit_code INTEGER, backlog_id INTEGER, message_id INTEGER)""",
    "CREATE INDEX improve_events_class ON improve_events (class_key, at)",
    """CREATE TABLE improve_class_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    class_key  TEXT NOT NULL,
    at         TEXT NOT NULL DEFAULT (datetime('now')),
    actor_role TEXT NOT NULL,
    from_state TEXT, to_state TEXT NOT NULL, note TEXT DEFAULT '')""",
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.path.join(os.path.dirname(SCRIPTS), 'mezosync.db'))
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    db = os.path.abspath(a.db)
    print('=' * 78)
    print(f'{VERSION}{"  ⟨ВХОЛОСТУЮ — база не меняется⟩" if a.dry_run else ""}')
    print(f'📂 БАЗА: {db}')
    print('=' * 78)
    if not os.path.isfile(db):
        sys.exit(f'⛔ НЕ ЗАПУСТИЛСЯ: БД не найдена: {db}')

    conn = sqlite3.connect(db)
    existing = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('table','index') AND name IN "
        f"({','.join('?' * len(OBJECTS))})", OBJECTS)}

    # ⚡ ПОВТОРНЫЙ ПРОГОН НЕ ПОРТИТ ДАННЫХ И НЕ ВРЁТ: «всё на месте» — довод делать нечего,
    # «часть на месте» — ОТКАЗ, а не достройка (тот же порядок, что у шага 20261114-owner-words).
    if existing == set(OBJECTS):
        n_classes = conn.execute("SELECT COUNT(*) FROM improve_classes").fetchone()[0]
        n_events = conn.execute("SELECT COUNT(*) FROM improve_events").fetchone()[0]
        print(f'✅ уже сведено — три таблицы событий и указатель на месте: классов {n_classes}, '
              f'событий {n_events}. Делать нечего')
        return
    if existing:
        sys.exit('⛔ НЕ ЗАПУСТИЛСЯ: часть объектов уже есть, часть — нет (похоже на '
                 f'прерванный прогон): на месте {sorted(existing)}, не хватает '
                 f'{sorted(set(OBJECTS) - existing)}. Разберись рукой, шаг не угадывает.')

    print('⚖️ Заводим три таблицы событий контура и указатель:')
    print('   improve_classes   — класс: ключ · состояние · счётчик событий · первое и последнее · кто завёл;')
    print('   improve_events    — событие: час · кто · вид · источник · класс · текст · программа и код выхода ·')
    print('                       карточка · записка;')
    print('   improve_class_log — журнал состояний класса;')
    print('   improve_events_class — указатель: события класса по часу.')
    print('   Пишет в них только служба пакета (тело improve). Ни одна существующая таблица не трогается,')
    print('   ничего не удаляется.')

    if a.dry_run:
        print('\n⟨ВХОЛОСТУЮ⟩ база не тронута. Чтобы применить, прогони без --dry-run.')
        return

    conn.isolation_level = None
    conn.execute("BEGIN")
    try:
        for query in QUERIES:
            conn.execute(query)
        fp = record_step(conn, VERSION,
                         "события контура и их классы (план 16, этап 1): improve_classes — класс "
                         "(class_key, состояние new/assessed/measured/verified/failed, счётчик events_count, "
                         "first_at, last_at, created_by); improve_events — событие (час, actor_role, вид "
                         "failure/tool-gap/new-task/near-miss, источник role/tool/owner/contour, class_key, "
                         "body_md, по желанию tool, exit_code, backlog_id, message_id); improve_class_log — "
                         "журнал состояний класса; указатель improve_events_class (class_key, at). Пишет "
                         "только тело improve службы пакета; внешних ключей и полнотекстового индекса нет "
                         "намеренно")
        conn.execute("COMMIT")
    except sqlite3.Error as e:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        sys.exit(f'🔴 ОТКАТ по ошибке базы: {e}')

    print(f'\n✅ ПРИМЕНЕНО. отпечаток схемы: {fp}')
    ok, why = verify(conn)
    print(f'{"✅" if ok else "🔴"} проверка журнала: {why}')
    print('целостность:', conn.execute("PRAGMA integrity_check").fetchone()[0])
    for table in TABLES:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
        print(f'контрольное чтение: {table} — поля {cols}')
    idx = sorted(r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='improve_events' "
        "AND name NOT LIKE 'sqlite_%'"))
    print(f'                    указатели improve_events {idx}')


if __name__ == '__main__':
    main()
