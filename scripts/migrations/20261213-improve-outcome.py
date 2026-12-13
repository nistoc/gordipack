# -*- coding: utf-8 -*-
"""20261213-improve-outcome — ИСХОД МЕРЫ КЛАССА СОБЫТИЙ (план 16, этап 4 «Закрытие по доказательству»).

ПРЕДМЕТ. Этап 3 завёл меры классов (таблица improve_measures): карточка-мера, слой, вид, срок проверки. Чем мера
кончилась — удержала она класс или нет — записать было некуда: класс так и оставался «мера внесена», а позднее
событие того же класса ничего не меняло.

ЧТО ДЕЛАЕТ ШАГ. Три столбца в improve_measures:
  · outcome      — исход меры: пусто (ещё не решён) · verified (удержала) · failed (не удержала); CHECK;
  · outcome_at   — час исхода, UTC, вид «ГГГГ-ММ-ДД ЧЧ:ММ:СС»;
  · outcome_note — чем исход решён: «event: N» (событие класса после меры), «window» (окно меры text прошло без
                   сбоя; близкие промахи окна — «window; near-miss: N, M»), «accepted: N» (событие «принято» карточки
                   от роли, не владеющей ею).

КТО ПИШЕТ. Только служба пакета, тело `improve` (vnext/service/GordiWall/ImproveBody.cs и ImproveBody.Settle.cs):
подкоманда add — исход failed, когда сбой класса пришёл после меры; подкоманда settle — сверка мер. Прямую
SQL-запись в improve_measures из файла .py пакета ловит проверка прямых писателей vnext/tools/guard-wall-writers.py.

⚖️ ГРАНИЦЫ, НАЗВАННЫЕ ВСЛУХ:
  · шаг ничего не удаляет; у существующих строк мер три новых поля пусты — исход им решит сверка (settle);
  · таблицы мер нет (шаг 20261213-improve-measures не применён) — отказ: столбцы добавлять некуда;
  · вид часа исхода ограничением CHECK не судится: его пишет служба, час берёт у базы.

Повторный прогон: все три столбца на месте — «уже сведено», код 0, база не меняется; часть на месте — отказ, код 1
(шаг не достраивает половину прерванного прогона: какая половина верна, решает человек). --dry-run базу не трогает.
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

VERSION = "20261213-improve-outcome"
TABLE = 'improve_measures'
NEEDS_STEP = "20261213-improve-measures"

# Столбец → определение; порядок — порядок добавления
COLUMNS = (
    ('outcome', "TEXT CHECK (outcome IS NULL OR outcome IN ('verified','failed'))"),
    ('outcome_at', "TEXT"),
    ('outcome_note', "TEXT"),
)
NAMES = tuple(name for name, _ in COLUMNS)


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
    existing = {r[1] for r in conn.execute(f"PRAGMA table_info({TABLE})")} & set(NAMES)

    # ⚡ ПОВТОРНЫЙ ПРОГОН НЕ ПОРТИТ ДАННЫХ И НЕ ВРЁТ: «всё на месте» — довод делать нечего,
    # «часть на месте» — ОТКАЗ, а не достройка (тот же порядок, что у шага 20261213-improve-measures).
    if existing == set(NAMES):
        n_done = conn.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE outcome IS NOT NULL").fetchone()[0]
        n_all = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
        print(f'✅ уже сведено — три столбца исхода на месте: мер {n_all}, с исходом {n_done}. Делать нечего')
        return
    if existing:
        sys.exit('⛔ НЕ ЗАПУСТИЛСЯ: часть столбцов уже есть, часть — нет (похоже на прерванный прогон): '
                 f'на месте {sorted(existing)}, не хватает {sorted(set(NAMES) - existing)}. '
                 'Разберись рукой, шаг не угадывает.')

    n_all = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    print(f'⚖️ Добавляем в {TABLE} три столбца исхода меры (строк мер {n_all}, у всех поля будут пусты):')
    print('   outcome      — исход: пусто · verified (удержала) · failed (не удержала);')
    print('   outcome_at   — час исхода, UTC;')
    print('   outcome_note — чем решён: event: N · window · accepted: N.')
    print('   Пишет их только служба пакета (тело improve: add и settle). Ничего не удаляется.')

    if a.dry_run:
        print('\n⟨ВХОЛОСТУЮ⟩ база не тронута. Чтобы применить, прогони без --dry-run.')
        return

    conn.isolation_level = None
    conn.execute("BEGIN")
    try:
        for name, definition in COLUMNS:
            conn.execute(f"ALTER TABLE {TABLE} ADD COLUMN {name} {definition}")
        fp = record_step(conn, VERSION,
                         "исход меры класса событий (план 16, этап 4): improve_measures.outcome (NULL, verified "
                         "или failed; CHECK), outcome_at (час исхода UTC), outcome_note (event: N · window · "
                         "accepted: N). Пишет только тело improve службы пакета (add и settle)")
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
