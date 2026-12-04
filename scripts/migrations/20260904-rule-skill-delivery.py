# -*- coding: utf-8 -*-
"""20260904-rule-skill-delivery — ДОСТАВКА ПРАВИЛА ДО ПОДСКАЗОК РОЛЕЙ ПОЛЕМ (карточка #526).

ПОВОД — находка COORD 2026-09-04 10:31 UTC, на своей же правке, замером по часам:
он завёл правило, ТЕМ ЖЕ ходом пересобрал подсказки ролей, проверка свежести ответила
«✅ все навыки собраны по нынешнему своду» — а правила нет НИ В ОДНОЙ подсказке.

    10:31:19  правило заведено, свод принял
    10:31:29  подсказки пересобраны: «навыков 10 · ЗАПИСАНО», отставших 0
    10:31:41  сплошной поиск по подсказкам: нового правила там НЕТ

⚡ КОРЕНЬ: состав пакетов задан РУКАМИ, списком ключей внутри сборщика. Правило,
не названное в списке, не попадает никуда — и у НЕВКЛЮЧЕНИЯ НЕТ ПРИЗНАКА: «решили
не брать» и «забыли взять» выглядят одинаково, их просто нет в списке.

🩸 И признаю авторство слепоты: сборщик и проверку писала PROTO, и слепы они в одном
месте ПО ЕЁ ЗАМЫСЛУ — «состав задан руками, это не данные, а замысел» записано в шапке
сборщика как достоинство, и этим с состава снята всякая проверка. Сильный довод закрыл
вопрос «а что ЕЩЁ под него попадает» — под него попало «забыли».

ЧТО ДЕЛАЕТ
  ① добавляет в `rules` колонку `skill_delivery` — решение о доставке правила до ролей:
        'yes'  — правило обязано быть в каком-то пакете подсказок
        'no'   — не переезжает намеренно (постоянный запрет · данные · продуктовое)
        NULL   — НЕ РЕШЕНО. Это и есть починка: молчание перестаёт быть ответом
  ② проставляет 'yes' правилам, которые УЖЕ названы в пакетах сборщика — состав берётся
     ИМПОРТОМ из самого сборщика, а не копией списка: две копии разъехались бы молча,
     и это ровно тот класс, который шаг чинит;
  ③ записывает себя в журнал схемы (та же транзакция).

⛔ ЧЕГО ШАГ НЕ ДЕЛАЕТ НАМЕРЕННО: не проставляет 'no' никому. Решение «не переезжает»
   требует замысла по каждому правилу, а замысел рукой шага — это та же слепота,
   только записанная в базу. Правила без решения остаются NULL и краснеют поимённо
   в общем прогоне, пока их не разберёт рука.

⚖️ ПОЧЕМУ ПО УМОЛЧАНИЮ «НЕ РЕШЕНО», А НЕ 'no': значение по умолчанию 'no' сделало бы
   новое правило молча недоставляемым — то есть сохранило бы сегодняшнюю беду под видом
   починки. Пустота, которая КРАСНЕЕТ, — единственная форма, при которой забывчивость
   отличима от решения.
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
try:
    import mezo_wall  # noqa: E402  отказ записи мимо службы (шаг 8б)
except ImportError:   # прежний выпуск без mezo_wall.py: отказа записи там нет вовсе
    mezo_wall = None


def register_guard_writer(conn):
    """Шаг из перечня писателей мимо службы: зарегистрировать функцию отказа записи в своём соединении. Звать только
    на пути записи (после холостого выхода). Нет mezo_wall.py или register_writer — как прежде, без слов."""
    if mezo_wall is not None and hasattr(mezo_wall, "register_writer"):
        mezo_wall.register_writer(conn)

VERSION = "20260904-rule-skill-delivery"


def package_rule_keys(container):
    """Ключи правил, названные в пакетах сборщика. ИМПОРТОМ, не копией.

    ⚖️ Если сборщика нет или он не читается — шаг НЕ ДОГАДЫВАЕТСЯ и не проставляет
    ничего: пустой состав молча оставил бы все правила «не решёнными», и роль увидела
    бы 64 красных вместо 27, не понимая почему. Отказ говорит, чего не хватило.
    """
    # 🪤 13.09 (перед обновлением tapas): у контура, собранного из пакета, звенья образца лежат
    # РЯДОМ СО СКРИПТАМИ, а не в <контейнер>/vnext-tools — шаг отказывал, и веха v6 не
    # достигалась штатным прогоном (замер помощника на свежем контуре). Ищем в тех же четырёх
    # местах, что tool() в guard-all.py. Имя — в ДВОЙНЫХ кавычках намеренно: по ним сборка
    # контура (init-group.py) находит звенья, которые надо положить потребителю.
    name = "rules-to-skills.py"
    mezosync_dir = os.path.dirname(SCRIPTS)
    places = [os.path.join(container, 'vnext-tools'),
             SCRIPTS,
             os.path.join(mezosync_dir, 'vnext', 'prototype'),
             os.path.join(container, 'vnext', 'prototype')]
    tools = next((m for m in places if os.path.isfile(os.path.join(m, name))), None)
    if tools is None:
        return None, ('сборщика нет ни в одном из мест: ' + ' · '.join(places)
                      + f'. Возьми {name} из пакета (vnext/prototype) и положи рядом со скриптами')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    try:
        import importlib.util
        path = os.path.join(tools, name)
        spec = importlib.util.spec_from_file_location('rules_to_skills', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        keys = set()
        for pkg_name, package in mod.ПАКЕТЫ.items():
            keys.update(package['правила'])
        return keys, None
    except Exception as e:                                   # noqa: BLE001
        return None, f'сборщик не прочитан: {type(e).__name__}: {e}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=os.path.join(os.path.dirname(SCRIPTS), 'mezosync.db'))
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--fill-undecided', action='store_true',
                    help="колонка уже есть (база v6 и новее): проставить 'yes' только ПУСТЫМ полям "
                         "живых правил, названных в пакетах; журнал схемы не трогать")
    a = ap.parse_args()

    db = os.path.abspath(a.db)
    print('=' * 78)
    print(f'{VERSION}{"  ⟨ВХОЛОСТУЮ — база не меняется⟩" if a.dry_run else ""}')
    print(f'📂 БАЗА: {db}')
    print('=' * 78)
    if not os.path.isfile(db):
        sys.exit(f'⛔ НЕ ЗАПУСТИЛСЯ: БД не найдена: {db}\n'
                 '   Путь передан --db абсолютным — корень не участвовал, проверь путь.')

    conn = sqlite3.connect(db)
    have = {r[1] for r in conn.execute("PRAGMA table_info(rules)")}
    if 'skill_delivery' in have and not a.fill_undecided:
        print('✅ уже сведено (колонка skill_delivery на месте) — делать нечего')
        return
    if a.fill_undecided:
        fill_undecided(conn, db, a.dry_run)
        return

    # ── состав пакетов: ИМПОРТОМ из сборщика ──
    container = os.path.dirname(os.path.dirname(SCRIPTS))
    in_packages, why_not = package_rule_keys(container)
    if in_packages is None:
        sys.exit(f'⛔ НЕ ЗАПУСТИЛСЯ: состав пакетов взять неоткуда — {why_not}.\n'
                 '   Шаг НЕ проставляет решения наугад: пустой состав оставил бы все\n'
                 '   правила «не решёнными» и дал бы красное, которого никто не поймёт.')

    active = {r[0] for r in conn.execute("SELECT rule_key FROM rules WHERE status='active'")}
    all_keys = {r[0] for r in conn.execute("SELECT rule_key FROM rules")}
    active_in_packages = in_packages & active
    ghosts = in_packages - all_keys
    revoked_in_packages = (in_packages & all_keys) - active
    undecided = active - in_packages

    print(f'правил в своде: {len(all_keys)} · живых: {len(active)}')
    print(f'названы в пакетах подсказок: {len(in_packages)} '
          f'(из них живых: {len(active_in_packages)})')
    print(f'⇒ получат «да»: {len(active_in_packages)}')
    print(f'⇒ останутся НЕ РЕШЕНО (и будут краснеть): {len(undecided)}')
    if ghosts:
        print(f'🔴 в пакете названы, а в своде их НЕТ: {sorted(ghosts)}')
    if revoked_in_packages:
        print(f'⛔ в пакете названы СНЯТЫЕ правила: {sorted(revoked_in_packages)}')
    print()
    print('НЕ РЕШЕНО — поимённо, чтобы разбирали по списку, а не по числу:')
    print('─' * 78)
    for k in sorted(undecided):
        print(f'   ⚪ {k}')
    print('─' * 78)

    if a.dry_run:
        print('\n⟨ВХОЛОСТУЮ⟩ база не тронута. Чтобы применить, прогони без --dry-run.')
        return

    register_guard_writer(conn)
    conn.execute("BEGIN")
    # ⚖️ Без CHECK в ADD COLUMN намеренно: SQLite не проверяет его на уже существующих
    # строках, то есть контракт был бы объявлен и не исполнен — хуже, чем не объявлен.
    # Допустимые значения стережёт инструмент правки правил и общий прогон.
    conn.execute("ALTER TABLE rules ADD COLUMN skill_delivery TEXT")
    for k in sorted(active_in_packages):
        conn.execute("UPDATE rules SET skill_delivery='yes', updated_at=updated_at "
                     "WHERE rule_key=?", (k,))
    fp = record_step(conn, VERSION,
                     "rules: доставка правила до подсказок ролей ПОЛЕМ (yes/no/НЕ РЕШЕНО). "
                     f"'yes' проставлен {len(active_in_packages)} правилам, уже названным "
                     "в пакетах (состав взят импортом из сборщика, не копией); остальные "
                     f"{len(undecided)} остаются НЕ РЕШЕНЫ и краснеют поимённо. "
                     "Карточка #526, находка COORD 04.09 10:31 UTC")
    conn.commit()
    print(f'\n✅ ВРЕЗАНО. отпечаток схемы: {fp}')
    ok, why = verify(conn)
    print(f'{"✅" if ok else "🔴"} проверка журнала: {why}')
    print('целостность:', conn.execute("PRAGMA integrity_check").fetchone()[0])
    summary = conn.execute(
        "SELECT COALESCE(skill_delivery,'не решено'), COUNT(*) FROM rules "
        "WHERE status='active' GROUP BY 1 ORDER BY 2 DESC").fetchall()
    print('контрольное чтение поля:', ' · '.join(f'{v}: {n}' for v, n in summary))


def fill_undecided(conn, db, dry_run):
    """Режим --fill-undecided: данные шага без схемной половины (карточка #696).

    🪤 ПОВОД. С базовой схемой v6 колонка skill_delivery приходит в свежий контур статикой
    из schema/mezosync_v6.sql, и шаг выше отвечает «уже сведено», НЕ проставляя значений:
    свежий контур рождался с 56 правилами «не решено» вместо 'yes' (замер COORD 2026-10-10
    22:48 UTC — два свежих контура из v5 и из v6, сличение данных). Сборка контура
    (init-group.py) зовёт этот режим после шагов схемы.
    ⚖️ Ставит 'yes' ТОЛЬКО пустым полям: решение, уже принятое рукой ('yes' или 'no'),
    не перетирается. Состав — той же функцией package_rule_keys, не копией списка.
    В журнал схемы не пишет: схема не меняется, меняются данные.
    """
    if 'skill_delivery' not in {r[1] for r in conn.execute("PRAGMA table_info(rules)")}:
        sys.exit('⛔ НЕ ЗАПУСТИЛСЯ: --fill-undecided — для базы, где колонка skill_delivery уже есть; '
                 'здесь её нет — прогони шаг без флага')
    container = os.path.dirname(os.path.dirname(SCRIPTS))
    in_packages, why_not = package_rule_keys(container)
    if in_packages is None:
        sys.exit(f'⛔ НЕ ЗАПУСТИЛСЯ: состав пакетов взять неоткуда — {why_not}')
    empty = {r[0] for r in conn.execute(
        "SELECT rule_key FROM rules WHERE status='active' AND skill_delivery IS NULL")}
    to_yes = sorted(empty & in_packages)
    print(f'пустых полей у живых правил: {len(empty)} · из них названы в пакетах: {len(to_yes)}')
    if dry_run:
        print('⟨ВХОЛОСТУЮ⟩ база не тронута.')
        return
    # 🩹 ДОГОН М4 (находка OPSSRE, записка #5840; Э6, карточка #680): прежде строка «проставлено
    # yes: N» печатала длину ПЛАНА, а не число задетых строк. UPDATE с ложным условием
    # не задевал ничего, шаг выходил с кодом 0 и «✅ проставлено yes: 56», а контрольное
    # чтение рядом честно печатало «не решено: 65» — две строки с «✅» говорили противоположное.
    # ⇒ Считаем задетые строки, и при расхождении с планом откатываем и выходим кодом 1:
    # частичная доставка хуже никакой — её не видно в строке итога.
    register_guard_writer(conn)
    conn.execute("BEGIN")
    done = 0
    for k in to_yes:
        cur = conn.execute("UPDATE rules SET skill_delivery='yes', updated_at=updated_at "
                           "WHERE rule_key=? AND skill_delivery IS NULL", (k,))
        done += cur.rowcount
    if done != len(to_yes):
        conn.rollback()
        print(f'🔴 проставлено yes: {done} из {len(to_yes)} по плану — изменение откачено, база не тронута. '
              'Значит, запрос правки задел не те строки, которые выбрал отбор выше; прогони с --dry-run '
              'и сличи список')
        sys.exit(1)
    conn.commit()
    summary = conn.execute(
        "SELECT COALESCE(skill_delivery,'не решено'), COUNT(*) FROM rules "
        "WHERE status='active' GROUP BY 1 ORDER BY 2 DESC").fetchall()
    print(f'✅ проставлено yes: {done} из {len(to_yes)} по плану · контрольное чтение поля: '
          + ' · '.join(f'{v}: {n}' for v, n in summary))


if __name__ == '__main__':
    main()
