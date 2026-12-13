# -*- coding: utf-8 -*-
"""20261213-improve-cost — ЦЕНА РАЗБОРА КЛАССА СОБЫТИЙ (план 16, этап 5 «Контроль и числа»).

ПРЕДМЕТ. Первая оценка класса (improve.py assess, этап 3) пишет строки журнала класса improve_class_log: из какого
состояния в какое, кто и когда. Во что обошёлся разбор класса — сколько tokens ушло на него, — записать было некуда:
считать цену механизма улучшений было не из чего.

ЧТО ДЕЛАЕТ ШАГ. Один столбец в improve_class_log:
  · cost_tokens — цена разбора в tokens, целое от 1; пусто — цена не записана (не ноль: «не знаю» и «ничего не
                  стоило» — разные ответы, поэтому ноль и отрицательное запрещены ограничением CHECK).
Цену пишет оценка с ключом --tokens N РОВНО в одну строку журнала — ту, которой оценка переводит класс в measured
(оценка с мерой) или в assessed (оценка «меру не вводим»).

КТО ПИШЕТ. Только служба пакета, тело `improve` (vnext/service/GordiWall/ImproveBody.Assess.cs), подкоманда assess.
Прямую SQL-запись в improve_class_log из файла .py пакета ловит проверка прямых писателей
vnext/tools/guard-wall-writers.py.

⚖️ ГРАНИЦЫ, НАЗВАННЫЕ ВСЛУХ:
  · шаг ничего не удаляет; у существующих строк журнала новое поле пусто — цены прежних оценок не восстанавливаются;
  · таблицы журнала нет (шаг 20261212-improve-events не применён) — отказ: столбец добавлять некуда;
  · ограничение CHECK судит только знак числа; верна ли цена, шаг не судит — её называет оценивающая роль.

Повторный прогон: столбец на месте — «уже сведено», код 0, база не меняется. --dry-run базу не трогает.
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

VERSION = "20261213-improve-cost"
TABLE = 'improve_class_log'
NEEDS_STEP = "20261212-improve-events"
COLUMN = 'cost_tokens'
DEFINITION = "INTEGER CHECK (cost_tokens IS NULL OR cost_tokens >= 1)"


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
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (TABLE,)).fetchone() is None:
        sys.exit(f'⛔ НЕ ЗАПУСТИЛСЯ: таблицы {TABLE} нет — сначала шаг {NEEDS_STEP} (порядок — STEPS в '
                 'scripts/schema_step_order.py). База не тронута.')
    existing = {r[1] for r in conn.execute(f"PRAGMA table_info({TABLE})")}

    # ⚡ ПОВТОРНЫЙ ПРОГОН НЕ ПОРТИТ ДАННЫХ И НЕ ВРЁТ: столбец на месте — делать нечего (столбец один, половины
    # прерванного прогона у шага не бывает: ALTER и запись журнала идут одной транзакцией)
    if COLUMN in existing:
        n_cost = conn.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE {COLUMN} IS NOT NULL").fetchone()[0]
        n_all = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
        print(f'✅ уже сведено — столбец {COLUMN} на месте: строк журнала {n_all}, с ценой {n_cost}. Делать нечего')
        return

    n_all = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    print(f'⚖️ Добавляем в {TABLE} столбец цены разбора (строк журнала {n_all}, у всех поле будет пусто):')
    print(f'   {COLUMN} — цена разбора в tokens, целое от 1; пусто — цена не записана; ноль и меньше запрещены.')
    print('   Пишет его только служба пакета (тело improve: assess --tokens N). Ничего не удаляется.')

    if a.dry_run:
        print('\n⟨ВХОЛОСТУЮ⟩ база не тронута. Чтобы применить, прогони без --dry-run.')
        return

    conn.isolation_level = None
    conn.execute("BEGIN")
    try:
        conn.execute(f"ALTER TABLE {TABLE} ADD COLUMN {COLUMN} {DEFINITION}")
        fp = record_step(conn, VERSION,
                         "цена разбора класса событий (план 16, этап 5): improve_class_log.cost_tokens (NULL — цена "
                         "не записана; целое от 1, CHECK). Пишет только тело improve службы пакета (assess --tokens)")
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
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({TABLE})")]
    print(f'контрольное чтение: {TABLE} — поля {cols}')


if __name__ == '__main__':
    main()
