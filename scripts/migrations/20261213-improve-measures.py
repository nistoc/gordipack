# -*- coding: utf-8 -*-
"""20261213-improve-measures — МЕРЫ КЛАССОВ СОБЫТИЙ (план 16, этап 3 «Мера»).

ПРЕДМЕТ. Этап 1 завёл классы событий со счётчиком и состояниями (new · assessed · measured · verified · failed), но
переводить класс дальше «нового» было нечем: оценка жила прозой, а мера — обычной карточкой, у которой не записаны
ни класс, ни слой, ни срок проверки. Сколько классов с мерой и когда меру проверять, ответить было нечем.

ЧТО ДЕЛАЕТ ШАГ. Заводит одну таблицу и один указатель:
  · improve_measures       — мера класса: номер карточки-меры (один на меру), ключ класса, слой (containment ·
                             cause · detection · systemic), вид (text · check · tool), чья мера (pack · contour ·
                             plugin · role), срок проверки (UTC, вид «ГГГГ-ММ-ДД ЧЧ:ММ:СС»), час записи, кто записал;
  · improve_measures_class — указатель: меры класса.

КТО ПИШЕТ. Только служба пакета: тело `improve`, подкоманда assess (vnext/service/GordiWall/ImproveBody.Assess.cs)
через тонкий клиент scripts/improve.py. Значения слоя, вида и чьей меры служба проверяет сама и отказывает словами;
ограничения CHECK этой таблицы — вторая защита. Прямую SQL-запись в таблицу из файла .py пакета ловит проверка прямых
писателей vnext/tools/guard-wall-writers.py: такой файл обязан стоять в её перечне.

⚖️ ГРАНИЦЫ, НАЗВАННЫЕ ВСЛУХ:
  · шаг ничего не удаляет и ни одной существующей таблицы не трогает;
  · внешних ключей нет намеренно, как у таблиц этапа 1: что карточка и класс существуют, проверяет тело службы при
    записи, в той же транзакции;
  · срок проверки хранится текстом; ограничение CHECK судит только его вид (цифры и разделители), не то, что дата
    существует, — существование даты сверяет служба.

Повторный прогон: таблица и указатель на месте — «уже сведено», код 0, база не меняется; часть на месте — отказ,
код 1 (шаг не достраивает половину прерванного прогона: какая половина верна, решает человек). --dry-run базу не
трогает.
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

VERSION = "20261213-improve-measures"

TABLES = ('improve_measures',)
OBJECTS = TABLES + ('improve_measures_class',)

# Вид срока проверки: «ГГГГ-ММ-ДД ЧЧ:ММ:СС» — так его пишет служба (дата без часа хранится концом суток, 23:59:59)
DUE_SHAPE = "[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]"

QUERIES = (
    f"""CREATE TABLE improve_measures (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    backlog_id INTEGER NOT NULL UNIQUE,
    class_key  TEXT NOT NULL CHECK (length(trim(class_key)) > 0),
    layer      TEXT NOT NULL CHECK (layer IN ('containment','cause','detection','systemic')),
    kind       TEXT NOT NULL CHECK (kind IN ('text','check','tool')),
    owner      TEXT NOT NULL CHECK (owner IN ('pack','contour','plugin','role')),
    check_due  TEXT NOT NULL CHECK (check_due GLOB '{DUE_SHAPE}'),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_by TEXT NOT NULL)""",
    "CREATE INDEX improve_measures_class ON improve_measures (class_key)",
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
    # «часть на месте» — ОТКАЗ, а не достройка (тот же порядок, что у шага 20261212-improve-events).
    if existing == set(OBJECTS):
        n_measures = conn.execute("SELECT COUNT(*) FROM improve_measures").fetchone()[0]
        print(f'✅ уже сведено — таблица мер и указатель на месте: мер {n_measures}. Делать нечего')
        return
    if existing:
        sys.exit('⛔ НЕ ЗАПУСТИЛСЯ: часть объектов уже есть, часть — нет (похоже на '
                 f'прерванный прогон): на месте {sorted(existing)}, не хватает '
                 f'{sorted(set(OBJECTS) - existing)}. Разберись рукой, шаг не угадывает.')

    print('⚖️ Заводим таблицу мер классов событий и указатель:')
    print('   improve_measures       — мера: карточка-мера · класс · слой · вид · чья мера · срок проверки ·')
    print('                            час записи · кто записал;')
    print('   improve_measures_class — указатель: меры класса.')
    print('   Пишет в неё только служба пакета (тело improve, подкоманда assess). Ни одна существующая таблица')
    print('   не трогается, ничего не удаляется.')

    if a.dry_run:
        print('\n⟨ВХОЛОСТУЮ⟩ база не тронута. Чтобы применить, прогони без --dry-run.')
        return

    conn.isolation_level = None
    conn.execute("BEGIN")
    try:
        for query in QUERIES:
            conn.execute(query)
        fp = record_step(conn, VERSION,
                         "меры классов событий (план 16, этап 3): improve_measures — мера класса (backlog_id "
                         "карточки-меры, один на меру; class_key; слой containment/cause/detection/systemic; вид "
                         "text/check/tool; чья мера owner pack/contour/plugin/role; срок проверки check_due вида "
                         "ГГГГ-ММ-ДД ЧЧ:ММ:СС UTC; created_at, created_by); указатель improve_measures_class "
                         "(class_key). Пишет только тело improve службы пакета (assess); внешних ключей нет намеренно")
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
        "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='improve_measures' "
        "AND name NOT LIKE 'sqlite_%'"))
    print(f'                    указатели improve_measures {idx}')


if __name__ == '__main__':
    main()
