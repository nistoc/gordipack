# -*- coding: utf-8 -*-
"""20261219-improve-cost-kind — СЛОВО О ЦЕНЕ РАЗБОРА У КАЖДОЙ ОЦЕНКИ КЛАССА (план 16, выпуск 19.12).

ПРЕДМЕТ. С шага 20261213-improve-cost оценка класса (improve.py assess) пишет цену разбора в столбец cost_tokens
журнала класса improve_class_log — но только когда роль назвала ключ --tokens. Пустое поле значило сразу два ответа:
«разбор сделан своей рукой, помощников не было» и «о цене забыли». Различить их было не из чего, и мерка цены пилота
не могла сказать, сколько оценок прошло без слова о цене.

ЧТО ДЕЛАЕТ ШАГ. Один столбец в improve_class_log:
  · cost_kind — какое слово о цене сказано при оценке:
      'tokens'   — цена числом: tokens помощников (subagent, workflow); cost_tokens обязан нести число;
      'own-hand' — разбор своей рукой, помощников не было; cost_tokens обязан быть пуст;
      пусто      — строка до этого шага или строка, которой оценка класс не переводит.
Ограничение CHECK держит согласие вида и числа: 'own-hand' с числом и 'tokens' без числа база не примет.
Цена — это tokens помощников. Работа своей рукой в цену не входит и не меряется; это не ноль.

КТО ПИШЕТ. Только служба пакета, тело `improve` (vnext/service/GordiWall/ImproveBody.Assess.cs), подкоманда assess:
ровно в одну строку журнала — ту, которой оценка переводит класс в measured (оценка с мерой) или в assessed (оценка
«меру не вводим»). Прямую SQL-запись в improve_class_log из файла .py пакета ловит проверка прямых писателей
vnext/tools/guard-wall-writers.py.

⚠️ ПОРЯДОК. С обновлённой службой оценка без этого шага отказывает при любом ключе: шаг применяется до первой оценки
после обновления инструментов. Час его применения (schema_migrations.applied_at) — граница для программы порогов
пилота: строки журнала раньше него идут отдельной строкой «до меры».

⚖️ ГРАНИЦЫ, НАЗВАННЫЕ ВСЛУХ:
  · шаг ничего не удаляет; у существующих строк журнала новое поле пусто — задним числом вид цены не восстанавливается;
  · таблицы журнала нет (шаг 20261212-improve-events не применён) или в ней нет столбца cost_tokens (шаг
    20261213-improve-cost не применён) — отказ: ограничению нового столбца не на что опереться;
  · ограничение CHECK судит согласие вида и числа, а не правду: ложное «своей рукой» шаг и служба не видят.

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

VERSION = "20261219-improve-cost-kind"
TABLE = 'improve_class_log'
TABLE_STEP = "20261212-improve-events"
COST_STEP = "20261213-improve-cost"
COST_COLUMN = 'cost_tokens'
COLUMN = 'cost_kind'
DEFINITION = ("TEXT CHECK (cost_kind IS NULL OR (cost_kind = 'tokens' AND cost_tokens IS NOT NULL) "
              "OR (cost_kind = 'own-hand' AND cost_tokens IS NULL))")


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
        sys.exit(f'⛔ НЕ ЗАПУСТИЛСЯ: таблицы {TABLE} нет — сначала шаги {TABLE_STEP} и {COST_STEP} (порядок — STEPS в '
                 'scripts/schema_step_order.py). База не тронута.')
    existing = {r[1] for r in conn.execute(f"PRAGMA table_info({TABLE})")}
    if COST_COLUMN not in existing:
        sys.exit(f'⛔ НЕ ЗАПУСТИЛСЯ: в {TABLE} нет столбца {COST_COLUMN} — сначала шаг {COST_STEP} (порядок — STEPS в '
                 'scripts/schema_step_order.py). База не тронута.')

    # ⚡ ПОВТОРНЫЙ ПРОГОН НЕ ПОРТИТ ДАННЫХ И НЕ ВРЁТ: столбец на месте — делать нечего (столбец один, половины
    # прерванного прогона у шага не бывает: ALTER и запись журнала идут одной транзакцией)
    if COLUMN in existing:
        counts = dict(conn.execute(f"SELECT {COLUMN}, COUNT(*) FROM {TABLE} WHERE {COLUMN} IS NOT NULL "
                                   f"GROUP BY {COLUMN}").fetchall())
        n_all = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
        print(f'✅ уже сведено — столбец {COLUMN} на месте: строк журнала {n_all}, цена числом '
              f'{counts.get("tokens", 0)}, своей рукой {counts.get("own-hand", 0)}. Делать нечего')
        return

    n_all = conn.execute(f"SELECT COUNT(*) FROM {TABLE}").fetchone()[0]
    n_cost = conn.execute(f"SELECT COUNT(*) FROM {TABLE} WHERE {COST_COLUMN} IS NOT NULL").fetchone()[0]
    print(f'⚖️ Добавляем в {TABLE} столбец вида цены разбора (строк журнала {n_all}, из них с ценой числом {n_cost}; '
          'у всех поле будет пусто):')
    print(f"   {COLUMN} — 'tokens' (цена числом в {COST_COLUMN}) или 'own-hand' (своей рукой, {COST_COLUMN} пуст);")
    print('   пусто — строка до этого шага. Прежние строки задним числом не заполняются. Ничего не удаляется.')
    print('   Пишет его только служба пакета (тело improve: assess --tokens N либо --own-hand).')
    print('   ⚠️ С обновлённой службой оценка без этого шага отказывает: применяйте до первой оценки.')

    if a.dry_run:
        print('\n⟨ВХОЛОСТУЮ⟩ база не тронута. Чтобы применить, прогони без --dry-run.')
        return

    conn.isolation_level = None
    conn.execute("BEGIN")
    try:
        conn.execute(f"ALTER TABLE {TABLE} ADD COLUMN {COLUMN} {DEFINITION}")
        fp = record_step(conn, VERSION,
                         "вид цены разбора класса событий (план 16, выпуск 19.12): improve_class_log.cost_kind — "
                         "'tokens' с числом в cost_tokens либо 'own-hand' с пустым cost_tokens (CHECK); пусто — строка "
                         "до шага. Пишет только тело improve службы пакета (assess --tokens N либо --own-hand)")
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
