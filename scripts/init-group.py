"""
init-group.py — Создаёт новую группу агентов (mezosync.db) по шаблону.

Использование (роли контура называет ВЫЗОВ — флаг --roles обязателен, умолчания нет):
    python init-group.py --name "atlas" --path "<КОНТУР>\\.mezosync" --domain data-platform --roles <РОЛЬ1> <РОЛЬ2>
    python init-group.py --name "webapp" --path "C:\\projects\\app\\.mezosync" --domain frontend-spa --roles <РОЛЬ1>
Координатор контура — первая из --roles; другого называет флаг --coordinator <РОЛЬ> (она обязана быть среди --roles).
"""

import argparse
import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone
import sqlite3
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
# v3 (2026-08-08): схема СОБИРАЕТСЯ из живой базы (vnext/tools/gen-schema.py), а не пишется
# рукой. Повод — замер: рукописная v2 отстала от живой на ПЯТЬ сосудов (основание правил
# полями, возраст взгляда у памяти, имена адресатов, права роли, разгон сна), и заметить
# это было нечем. Контур, собранный из v2 в тот день, не получал НИЧЕГО из сделанного
# за смену и выглядел исправным: приёмки шаблона проверяют то, что в шаблоне ЕСТЬ.
# ⚖️ Рукописная схема — вторая копия правды, а вторая копия расходится молча.
# ⚡ 2026-08-10: ФАЙЛ СХЕМЫ ВЫБИРАЕТСЯ ЗАМЕРОМ ПО ДИСКУ — свежайший mezosync_v<N>.sql, —
#    а не впечатан. История класса в этом самом репо, третий заход подряд:
#    init-group-vnext ссылался на v1 при живой v2 (записано в его же шапке) · этот файл
#    держал «v3» в день объявления отметки версии v4. Впечатанный номер протухает В ДЕНЬ
#    следующей отметки — по построению, и молча: сборщик продолжает собирать вчерашний
#    контур, а приёмки шаблона проверяют то, что в шаблоне ЕСТЬ.


def _latest_schema() -> Path:
    cands = sorted((REPO_ROOT / "schema").glob("mezosync_v*.sql"),
                   key=lambda p: int("".join(ch for ch in p.stem.split("_v")[-1]
                                             if ch.isdigit()) or 0))
    if not cands:
        raise SystemExit("⛔ НЕ ЗАПУСТИЛАСЬ: в schema/ нет ни одного mezosync_v*.sql — "
                         "собери его из живой базы: python vnext/tools/gen-schema.py")
    return cands[-1]


SCHEMA_FILE = _latest_schema()
UNIVERSAL_RULES = REPO_ROOT / "rules" / "universal.sql"
DOMAIN_RULES_DIR = REPO_ROOT / "rules" / "domain-specific"
# Ключи meta, которые пишет эта программа: сведения о версиях пишет она, а не служба, — установка работает и тогда, когда службы
# ещё нет или она сломана. Тот же список — в vnext/tools/guard-wall-writers.py, расхождение — находка
MANIFEST_KEYS = ("group_name", "template_source", "template_commit", "template_copied_at", "template_files_sha", "pack_rule_sets",
                 "wall_digest", "template_hooks")


def put_manifest(conn, pairs) -> None:
    """Записать пары «ключ, значение» в meta. Ключ не из MANIFEST_KEYS — ошибка программы, такая пара не пишется."""
    for key, value in pairs:
        if key not in MANIFEST_KEYS:
            raise KeyError(f"ключ {key} не объявлен в MANIFEST_KEYS этой программы")
        conn.execute("INSERT INTO meta (key, value) VALUES (?, ?) "
                     "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
# Роль-координатор нового контура (имя берётся из ВЫЗОВА: первая из --roles либо флаг
# --coordinator; в коде имени нет): ей кладётся заготовка coordinator.md, и она же
# называется координатором СТРУКТУРНО — словом «координатор» в roles.lifecycle_reason.
# Так координатора ищет gordi-issue.py (писатель канала заявок соседям): по слову в причине
# ровно одной живой роли, литерал имени ему запрещён (карточка #645). До 26.09 сборка
# писала причину без этого слова, и свежий контур отвечал «координатор НЕ ОПРЕДЕЛЁН
# ОДНОЗНАЧНО» на первую же заявку (карточка #659, группа F).
# ⛔ До 05.10 имя координатора и список ролей по умолчанию были впечатаны в этот файл:
# контур с другими ролями получал бы чужое имя и «координатора нет». Теперь имя — данные
# вызова, а умолчания у списка ролей нет (карточка #677, этап Э3, работа Р2).


def main():
    parser = argparse.ArgumentParser(description="Инициализация новой группы агентов Горди")
    parser.add_argument("--name", required=True, help="Имя группы (например: atlas, webapp)")
    parser.add_argument("--path", required=True, help="Путь к директории .mezosync")
    parser.add_argument("--domain", default=None,
                        help="Доменный пресет правил (data-platform, frontend-spa)")
    # ⛔ Умолчания у списка ролей НЕТ: имя роли — данные контура, а нового контура данных
    # ещё нет. nargs="*" (а не "+") — чтобы голый `--roles` без значений тоже дошёл до нашего
    # отказа словами, а не до английского текста argparse.
    parser.add_argument("--roles", nargs="*", default=None,
                        help="Роли контура, которым завести отметку прочитанного и запись "
                             "в реестре ролей — ОБЯЗАТЕЛЬНО (регистр приводится к верхнему); "
                             "по умолчанию ролей нет")
    parser.add_argument("--coordinator", default=None,
                        help="Какая из --roles — координатор контура; по умолчанию первая "
                             "из --roles")
    args = parser.parse_args()

    # Отказы ДО любой записи на диск (в том числе до создания каталога и базы): они не
    # зависят ни от схемы, ни от диска. Пример вызова строится от расположения этого файла,
    # чтобы его можно было скопировать как есть.
    roles = list(dict.fromkeys(r.strip().upper() for r in (args.roles or []) if r.strip()))
    if not roles:
        print("⛔ НЕ ЗАВЕДЁН: не названы роли контура (флаг --roles обязателен).\n"
              "   Роли берутся из данных контура, а у нового контура данных ещё нет —\n"
              "   угадывать за тебя имя роли инструмент не будет. База не создана.\n"
              "   Пример вызова:\n"
              f"      python {Path(__file__).resolve().as_posix()} --name <имя контура> "
              "--path <каталог .mezosync> --roles <РОЛЬ1> <РОЛЬ2>")
        sys.exit(2)
    if args.coordinator is not None:
        coordinator = args.coordinator.strip().upper()
        if coordinator not in roles:
            print(f"⛔ НЕ ЗАВЕДЁН: координатор «{coordinator or args.coordinator}» не назван среди "
                  f"--roles ({', '.join(roles)}).\n"
                  "   Координатором может быть только одна из заводимых ролей. База не создана.\n"
                  "   Пример вызова:\n"
                  f"      python {Path(__file__).resolve().as_posix()} --name <имя контура> "
                  f"--path <каталог .mezosync> --roles {' '.join(roles)} "
                  f"--coordinator {roles[0]}")
            sys.exit(2)
        coordinator_how = "по флагу --coordinator"
    else:
        coordinator = roles[0]
        coordinator_how = "первая из --roles; другой — флаг --coordinator"

    # ВОЗВРАТ PROTO (карточка #608, повторная приёмка Н1): --path резолвится в
    # АБСОЛЮТНЫЙ путь СРАЗУ, до первого использования. Раньше относительный --path
    # уходил в rules-from-pack.py НОВОГО контура (шаг 7б″) как есть, а тот инструмент
    # резолвит относительный --db от СВОЕГО корня (mezo_paths.resolve_db, случай
    # «относительный путь — от корня мезосинка, не от CWD вызывающего») — то есть от
    # корня ЕЩЁ НЕ СОБРАННОГО контура, а не от каталога, откуда позвали init-group.py.
    # Путь удваивался (…\m2\.mezosync\m2\.mezosync\mezosync.db), опора не находила базу
    # и не записывалась, зеркало правил — тем же путём — не собиралось. Резолвим ЗДЕСЬ:
    # все производные (mezosync_dir, db_path, tools_dir, …) дальше уже абсолютны и от
    # текущего каталога не зависят.
    mezosync_dir = Path(args.path).resolve()
    mezosync_dir.mkdir(parents=True, exist_ok=True)
    db_path = mezosync_dir / "mezosync.db"

    # ВОЗВРАТ PROTO (карточка #608, повторная приёмка, п.2): «🎉 Группа готова» — ОДИН
    # голос про исход, а не два (тот же класс, что уже лечили у пробы шага 8, — но шаг
    # 7в печатал ⛔ и НЕ останавливал сборку, и «🎉» всё равно доезжала следом). Копим
    # такие отказы здесь; в конце — если список не пуст, последней строкой идёт «⚠️ …
    # с отказами», а не «🎉». Код выхода это НЕ меняет: вызывающие могут опираться на
    # него, а список — для человека, читающего вывод.
    soft_failures: list[str] = []

    # Отказ чтения мимо службы (read-guard.py): сама база тогда лежит не здесь, и новая рядом с ней стала бы второй
    import mezo_paths
    astray = mezo_paths.astray(db_path)
    if astray or mezo_paths.is_pointer(db_path):
        print("⛔ НЕ ЗАВЕДЁН: здесь уже живёт контур, " + (astray[1] if astray else f"и отказ чтения мимо службы в нём включён. Сначала "
              f"снять его: python \"{(mezosync_dir / 'scripts' / 'read-guard.py').as_posix()}\" --remove"))
        sys.exit(2)

    if db_path.exists():
        print(f"⚠️  БД уже существует: {db_path}")
        # Без терминала (stdin закрыт: CI, вызов из другого скрипта или агента) input() бросает
        # EOFError — прежде это был Traceback и код 1. Нет ответа — значит «нет»: базу не трогаем
        # (находка тестов PR #44).
        try:
            resp = input("Перезаписать? (y/N): ").strip().lower()
        except EOFError:
            print()
            resp = ""
        if resp != "y":
            print("Отмена.")
            sys.exit(0)
        db_path.unlink()

    print(f"📦 Создаю {db_path}...")
    conn = sqlite3.connect(str(db_path))

    # 1. Схема
    schema_sql = SCHEMA_FILE.read_text(encoding="utf-8")
    conn.executescript(schema_sql)
    # 🪤 Здесь стояло «Схема v2 применена» — ВПЕЧАТАННЫМ ЧИСЛОМ. 2026-08-08 сборку перевели
    # на v3, и надпись стала врать: она печатала имя, которого у механизма больше нет,
    # и печатала уверенно. Поймано в первую же минуту — но только потому, что я не поверил
    # надписи и спросил базу.
    # ⇒ Имя берётся из ФАЙЛА, а не пишется рядом: пересказ имени — это вторая копия.
    print(f"  ✅ Схема применена: {SCHEMA_FILE.name}")

    # 1а. Режим журнала — WAL (карточка #661, 26.09). Файлы схемы v3 и новее собираются из
    # живой базы и прагму режима не несут: она была только в рукописных v1/v2, и с 08.08 каждый
    # свежий контур рождался в режиме журнала отката — читатель с открытой транзакцией держал
    # писателя до «database is locked». Режим хранится в самом файле базы, поэтому ставится один
    # раз здесь, сразу после схемы, и ответ базы ЧИТАЕТСЯ: без чтения «переключил» было бы
    # пересказом, а не фактом. Не переключилось (сетевой диск и т.п.) — сборка идёт дальше,
    # но говорит об этом вслух и попадает в отказы.
    journal = str((conn.execute("PRAGMA journal_mode=WAL").fetchone() or ["?"])[0]).lower()
    if journal == "wal":
        print("  ✅ Режим журнала: wal — читатели не держат писателя")
    else:
        soft_failures.append(f"режим журнала «{journal}», а не wal")
        print(f"  ⚠️  Режим журнала НЕ переключён: база ответила «{journal}», а не «wal» — записи "
              "будут ждать читателей; переключить: PRAGMA journal_mode=WAL")

    # 2. Имя группы
    # 🪤 БЫЛО «UPDATE … WHERE key='group_name'» — а строки в свежей базе НЕТ: схема заводит
    # пустую таблицу meta. Обновление нуля строк проходит без ошибки, и контур рождался
    # БЕЗЫМЯННЫМ. Вскрылось 18.08 при связывании со вторым проектом: связь записалась как
    # «atlas ↔ unknown», хотя сборка отчиталась об успехе — имени просто негде было взяться.
    # ⚖️ Поэтому не только вставка, но и ЧТЕНИЕ ОБРАТНО: успех сборки судится по базе.
    put_manifest(conn, [("group_name", args.name)])
    got = conn.execute("SELECT value FROM meta WHERE key = 'group_name'").fetchone()
    if not got or got[0] != args.name:
        sys.exit(f"⛔ СБОРКА ОСТАНОВЛЕНА: имя группы не записалось (в базе {got}). "
                 f"Безымянный контур выглядит исправным, но всякая связь с ним "
                 f"и всякий отчёт назовут его «unknown».")
    print(f"  ✅ Имя группы: {got[0]} (спрошено У БАЗЫ, не по факту вставки)")

    # ── ОТКУДА СОБРАН КОНТУР. 🪤 Вопрос владельца 19.08 09:22 UTC: «откуда tapas берёт
    # инструментарий?» — и ответить на него было НЕЧЕМ. Контур получал копию файлов и не
    # хранил ни источника, ни версии: спросить его самого было невозможно, ответ жил только
    # в голове того, кто собирал. Это ровно тот класс, который мы лечим у ролей («не хранить
    # то, что машина соберёт сама» имеет и обратную сторону: происхождение машина НЕ соберёт).
    # ⚠️ ОТДЕЛЬНОЕ ИМЯ: ниже в этой же функции есть СВОЙ `import subprocess`, и он делает
    # имя локальным для ВСЕЙ функции — обращение до него падает «переменная не связана».
    # Поймано первым прогоном сборки: контур не собрался вовсе.
    import subprocess as _git
    src = _git.run(["git", "-C", str(REPO_ROOT), "remote", "get-url", "origin"],
                         capture_output=True, text=True)
    rev = _git.run(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
                         capture_output=True, text=True)
    # Подпись ниже — не адрес и не путь. update-tools.py узнаёт её по образцу EXPORT_LABEL и
    # отказывает кодом 2, называя --source (карточка #668). Меняешь текст подписи — меняй образец;
    # что они сходятся, держит приёмка bite-export-source.py.
    origin = (src.stdout or "").strip() or f"локальный каталог {REPO_ROOT} (не репозиторий)"
    commit = (rev.stdout or "").strip()[:12] or "версия неизвестна"
    put_manifest(conn, [("template_source", origin), ("template_commit", commit),
                        ("template_copied_at", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))])
    conn.commit()
    print(f"  ✅ Происхождение записано: {origin} · версия {commit}")
    if not (src.stdout or "").strip():
        print("     ⚠️ ИСТОЧНИК — КАТАЛОГ НА ЭТОЙ МАШИНЕ, а не общий репозиторий: по такой записи",
              "update-tools.py не забирает — откажет и назовёт --source. Назови источник один раз:",
              "update-tools.py --source <адрес или путь репозитория пакета> --record-source --apply")

    # 3. Универсальные правила
    rules_sql = UNIVERSAL_RULES.read_text(encoding="utf-8")
    conn.executescript(rules_sql)
    print("  ✅ Универсальные правила загружены")

    # 4. Доменные правила
    domain_loaded = False
    if args.domain:
        domain_file = DOMAIN_RULES_DIR / f"{args.domain}.sql"
        if domain_file.exists():
            domain_sql = domain_file.read_text(encoding="utf-8")
            conn.executescript(domain_sql)
            print(f"  ✅ Доменные правила [{args.domain}] загружены")
            domain_loaded = True
        else:
            print(f"  ⚠️  Доменный пресет '{args.domain}' не найден, пропускаю")

    # 4б. НАБОРЫ ПРАВИЛ ПАКЕТА, КОТОРЫЕ КОНТУР РЕАЛЬНО ЗАГРУЗИЛ (карточка #608, шаг 3,
    # возврат PROTO): без этой записи rules-from-pack.py сверяет контур со ВСЕМИ наборами
    # пакета разом, хотя контур взял только часть, — и на КАЖДОМ обновлении печатает шум
    # вместо нуля (чужие наборы читались как «новое», перекрытое доменом universal-описание —
    # как «опоры нет»). Порядок в списке — порядок загрузки: доменное идёт ВТОРЫМ и в
    # rules-from-pack.py считается победившим при повторении ключа, ровно как оно и
    # побеждает здесь, в живой таблице rules (INSERT OR REPLACE, домен грузится СЛЕДОМ).
    pack_rule_sets = ["universal"] + ([args.domain] if domain_loaded else [])
    put_manifest(conn, [("pack_rule_sets", json.dumps(pack_rule_sets, ensure_ascii=False))])
    print(f"  ✅ Наборы правил пакета записаны: {', '.join(pack_rule_sets)}")

    # 5. Отметки прочитанного для ролей — ИМЯ РОЛИ В ВЕРХНЕМ РЕГИСТРЕ.
    # 🪤 НАЙДЕНО ЗАПУСКОМ СВЕЖЕГО КОНТУРА 10.08 01:09 UTC (#145): сборка заводила отметку
    # «coord», а читалка регистрозависима и отвечала «роль COORD не в реестре (есть:
    # coord, proto)». То есть контур из шаблона рождался СЛОМАННЫМ: первая же команда
    # первой роли падала, и падала с подсказкой «заведи явно --register» — то есть звала
    # завести ВТОРУЮ роль-двойника поверх существующей.
    # ⚖️ Класс тот же, что у нас с токенами ролей: одно имя, два регистра, две правды.
    # (список roles уже приведён к ВЕРХНЕМУ регистру в начале main(), до первой записи)
    # 🪤 НАЙДЕНО СОСЕДОМ (контур dominal, заявка 2026-09-26 00:34 UTC): сборка заводила
    # роли ТОЛЬКО как читателей (read_cursors), а строку в реестре ролей (roles) — нет.
    # Словарь адресатов write-message.py строится из реестра ⇒ у новорождённого контура
    # он был пуст, и записка с --to <РОЛЬ> отказывалась ВСЕМ ролям, включая единственную
    # заведённую. Прототип init-group-vnext.py реестр заполнял — расхождение двух сборщиков.
    # Роль сборки — живая по построению: её завёл тот, кто собирал контур.
    ROLE_REGISTRY_SQL = ("INSERT OR IGNORE INTO roles (role, lifecycle, lifecycle_at, "
                         "lifecycle_by, lifecycle_reason, in_roster) VALUES (?, 'alive', "
                         "datetime('now'), 'init-group.py', ?, 1)")
    for role in roles:
        conn.execute(
            "INSERT OR IGNORE INTO read_cursors (reader_role, last_read_id) VALUES (?, 0)",
            (role,)
        )
        # причина роли-координатора несёт слово «координатор» — см. комментарий у main()
        reason = ("координатор контура; заведена сборкой контура (--roles)"
                  if role == coordinator else "заведена сборкой контура (--roles)")
        conn.execute(ROLE_REGISTRY_SQL, (role, reason))
    print(f"  ✅ Отметки прочитанного: {', '.join(roles)}")
    print(f"  ✅ Реестр ролей: {', '.join(roles)} — живые, законные адресаты записок")
    print(f"     координатор — {coordinator} ({coordinator_how})")

    # 6. ЖУРНАЛ ШАГОВ — контур обязан знать СВОЮ версию (#145, замер 10.08 01:07 UTC).
    # 🪤 Свежесобранный контур отвечал `schema_version → (None, 0, 0)`: сосуды на месте,
    # а истории нет. Версия у нас ВЫЧИСЛЯЕТСЯ из журнала (шаг 006, ровно потому, что
    # хранимый номер врал две версии подряд) — и сборка молча оставляла её пустой.
    # ⇒ Контур, не знающий своей версии, нечем ни проверить, ни обновить: шаг схемы не
    # знает, накатывать ли ему себя. Отпечаток берётся от ФАЙЛА схемы, а не пишется рукой.
    # 🪤 ПЕРВАЯ РЕДАКЦИЯ ПИСАЛА В КОЛОНКУ `step`, КОТОРОЙ НЕТ (колонка зовётся `version`).
    # INSERT прошёл, надпись «Журнал шагов ✅» напечаталась — а версия осталась пустой,
    # и контур по-прежнему не знал себя. Имена колонок я УГАДАЛ вместо того, чтобы
    # спросить схему: ровно тот класс, что мы лечим у чисел, только про имена.
    # 🪤 ВТОРАЯ ОШИБКА ЗДЕСЬ ЖЕ: я считал отпечаток от ТЕКСТА ФАЙЛА схемы, а проверка
    # журнала считает его от СТРУКТУРЫ БАЗЫ. Свежесобранный контур немедленно краснел
    # «схему меняли мимо журнала» — проверка была права, врал мой отпечаток.
    # ⇒ Беру ГОТОВУЮ функцию журнала, а не пишу вторую: две меры одного — две правды,
    # и расходятся они молча (ровно то, чем занята вся эта карточка).
    sys.path.insert(0, str(SCRIPT_DIR))
    from schema_journal import fingerprint as _fp, record_step as _record_step
    import schema_step_order
    fp = _fp(conn)
    # версия берётся ИЗ ИМЕНИ ФАЙЛА схемы (mezosync_v3.sql → v3), а не пишется рядом;
    # VIEW schema_version ищет вехи по образцу 'v[0-9]*' — форма обязана совпасть
    milestone = "v" + "".join(ch for ch in SCHEMA_FILE.stem.split("_v")[-1] if ch.isdigit())
    # 6а. СТРОКИ ШАГОВ, ВШИТЫХ В БАЗОВУЮ СХЕМУ (schema_step_order.BASE_STEPS), — ДО строки вехи:
    # schema_version берёт версию по последней записи-вехе, а «сверх отметки» считает записи
    # ПОСЛЕ неё. 🪤 Найдено 2026-10-27 (описание PR #45): контур из v6 нёс в журнале одну 'v6',
    # а контур из v5, обновлённый теми же шагами, — 'v5', одиннадцать шагов и 'v6'; приёмка
    # bite-messages-archive.py краснела случаем ⓪ на каждом новом контуре.
    # ⚖️ Пишет ГОТОВАЯ функция журнала с backdated=True — пометкой «записано задним числом»:
    # отпечаток снят при сборке, а не в час шага. Автор — сборщик, а не MEZO_ROLE вызывающего.
    # ⛔ Список, который не кончается вехой ЭТОЙ схемы, не пишется вовсе: строки чужой базы
    # хуже их отсутствия. Громкое предупреждение и «с отказами».
    base_steps = tuple(getattr(schema_step_order, "BASE_STEPS", ()))
    if base_steps and schema_step_order.journal_version(base_steps[-1]) == milestone:
        for step in base_steps[:-1]:
            _record_step(conn, schema_step_order.journal_version(step),
                         f"шаг вшит в базовую схему {SCHEMA_FILE.name}: структура пришла файлом "
                         "схемы при сборке контура, сам шаг здесь не запускался",
                         backdated=True, by="tool:init-group.py")
    else:
        print(f"  ⚠️ schema_step_order.BASE_STEPS не кончается вехой {milestone} базовой схемы "
              f"{SCHEMA_FILE.name} (последний: {base_steps[-1] if base_steps else 'список пуст'}) — "
              "строки вшитых шагов в журнал НЕ записаны")
        soft_failures.append(f"журнал вшитых в {SCHEMA_FILE.name} шагов не записан: "
                             "schema_step_order.BASE_STEPS не кончается её вехой")
    conn.execute("INSERT OR IGNORE INTO schema_migrations (version, applied_at, note,"
                 " fingerprint) VALUES (?, datetime('now'), ?, ?)",
                 (milestone, f"сборка из шаблона gordipack ({SCHEMA_FILE.name})", fp))
    got = conn.execute("SELECT version, steps_total FROM schema_version").fetchone()
    if not got or not got[0]:
        print("  ⛔ ЖУРНАЛ НЕ ПРИНЯЛ ВЕХУ: контур не знает своей версии — это НЕ «готово»")
        sys.exit(2)
    before_milestone = conn.execute(
        "SELECT COUNT(*) FROM schema_migrations WHERE rowid < "
        "(SELECT rowid FROM schema_migrations WHERE version=?)", (milestone,)).fetchone()[0]
    print(f"  ✅ Журнал шагов: веха {got[0]} · отпечаток {fp} · строк до вехи (вшитое в схему) "
          f"{before_milestone} (спрошено У БАЗЫ, не по факту вставки)")

    conn.commit()
    conn.close()

    # 7. ИНСТРУМЕНТЫ — БЕЗ НИХ КОНТУР НЕ КОНТУР, А ФАЙЛ БАЗЫ (#145).
    # 🪤 До 10.08 сборка клала ОДИН mezosync.db и печатала «группа готова». Роль в таком
    # контуре не могла вызвать НИЧЕГО: ни прочесть ленту, ни сохранить память. Приёмки
    # шаблона этого не видели, потому что гоняли скрипты ИЗ ШАБЛОНА по свежей базе — то
    # есть проверяли не то, что получает потребитель. Третий оборот класса «испытываем
    # не то, что чиним» за двое суток, и самый дорогой: он про ПЕРВЫЙ ЧАС чужой команды.
    tools_dir = mezosync_dir / "scripts"
    tools_dir.mkdir(exist_ok=True)
    copied = 0
    # ⚖️ БЛИЗНЕЦ update-tools.py BUILDER_ONLY — меняешь список в одном месте, правь и другой:
    # иначе план обновления снова предложит контуру то, что сборка нарочно не кладёт.
    BUILDER_ONLY = ("init-group.py",)
    for src in sorted(SCRIPT_DIR.glob("*.py")):
        if src.name in BUILDER_ONLY:          # сборщик живёт в шаблоне, а не в контуре
            continue
        (tools_dir / src.name).write_bytes(src.read_bytes())
        copied += 1
    migr_src = SCRIPT_DIR / "migrations"
    if migr_src.is_dir():
        (tools_dir / "migrations").mkdir(exist_ok=True)
        for m in sorted(migr_src.glob("*.py")):
            (tools_dir / "migrations" / m.name).write_bytes(m.read_bytes())
    # Обработчики событий Claude Code: строки настроек, которые ведут сюда, ставит шаг 7з
    (tools_dir / "hooks").mkdir(exist_ok=True)
    for h in sorted((SCRIPT_DIR / "hooks").glob("*.py")):
        (tools_dir / "hooks" / h.name).write_bytes(h.read_bytes())

    # 7б. ЗВЕНЬЯ ИЗ vnext/prototype, КОТОРЫЕ СКРИПТЫ ЗОВУТ ПО ИМЕНИ — СПИСОК БЕРЁТСЯ
    # ЗАМЕРОМ ПО КОДУ, А НЕ ПИШЕТСЯ РУКОЙ. Рукописный список устаревает молча: механизм
    # добавят, имя дописать забудут — и он останется невидим для сборки, выглядя готовым
    # (этим контур уже платил, находка @COORD 10.08).
    # 🪤 Найдено запуском свежего контура: write-message честно печатал «проверка ссылок
    # НЕ ВЫПОЛНЕНА» — механизм деградировал ГРОМКО и тем спас; кладём звено, чтобы
    # деградации не было вовсе.
    # ⚡ ЕДИНИЦА ПЕРЕНОСА — ЗАМЫКАНИЕ, А НЕ ФАЙЛ. Звено тянет то, что зовёт и импортирует;
    # иначе потребитель получает половину связки. 🪤 Найдено запуском: звено проверки меток
    # приехало и упало `ModuleNotFoundError: mention` — его модуль-различитель не назван
    # ни в одном скрипте, поэтому в список замером не попал. Список, замкнутый наполовину,
    # хуже пустого: он выглядит собранным.
    proto_dir = REPO_ROOT / "vnext" / "prototype"
    linked = 0
    if proto_dir.is_dir():
        want = set()
        # 🪤 13.09: шаг схемы 20260904-rule-skill-delivery зовёт сборщик подсказок по имени, а шаги
        # схемы сюда не просматривались — свежий контур не доходил до вехи v6 (замер помощника PROTO).
        for s in [*SCRIPT_DIR.glob("*.py"), *SCRIPT_DIR.glob("migrations/*.py")]:
            want |= set(re.findall(r'"([a-z0-9_.-]+\.py)"',
                                   s.read_text(encoding="utf-8", errors="replace")))
        # 🪤 КАРТОЧКА #678 (Э4 Ш1 «б»): ИМЯ ШАГА СХЕМЫ ЗВЕНОМ НЕ СЧИТАЕТСЯ. Имя «20260907-phoenix-
        # records-fts.py» стоит в кавычках в find-phoenix.py (путь к шагу схемы в migrations/), и
        # одноимённый файл из vnext/prototype клался ПЛОСКО рядом со скриптами — двойник шага схемы.
        # ⚖️ БЛИЗНЕЦ update-tools.py (closure_of_prototype_links): меняешь здесь — меняй там.
        schema_step_names = {m.name for m in SCRIPT_DIR.glob("migrations/*.py")}
        seen = set()
        while want:
            name = want.pop()
            if name in seen:
                continue
            seen.add(name)
            if name in schema_step_names:
                continue                  # имя шага схемы, а не звено
            src = proto_dir / name
            if not src.exists():
                continue
            if not (tools_dir / name).exists():
                (tools_dir / name).write_bytes(src.read_bytes())
                linked += 1
            body = src.read_text(encoding="utf-8", errors="replace")
            want |= set(re.findall(r'"([a-z0-9_.-]+\.py)"', body))
            want |= {m + ".py" for m in re.findall(r"^\s*import\s+([a-z_][a-z0-9_]*)",
                                                   body, re.M)}
    print(f"  ✅ Инструменты: {copied} скриптов + {linked} звеньев (замером) → {tools_dir}")

    # 7в. СЛУЖБА. Тонкие клиенты (set-rule.py, owner-word.py, backlog.py, track.py, set-registry.py) без неё не
    # работают, поэтому она ставится СРАЗУ ПОСЛЕ копирования скриптов и ДО первого вызова любого из них. Сборку
    # служба берёт готовую из пакета (vnext/service/wall-build/<отпечаток>/) либо собирает dotnet SDK 10; запасного
    # тела на Python нет. Пакет без исходников службы даёт контур, который проба собранного (шаг 8) не примет:
    # она зовёт backlog.py.
    service_dir = REPO_ROOT / "vnext" / "service"
    wall_installed = False                    # поставлена ли служба: без неё отказ записи (шаг 7ж) включать нечем
    if (service_dir / "GordiWall" / "GordiWall.csproj").is_file():
        import mezo_wall
        wall_dir = mezosync_dir / "wall"
        try:
            # commit не называем: источник здесь — рабочее дерево как есть (REPO_ROOT), оно может отличаться от
            # любого коммита; готовая сборка из дерева поэтому годится без сверки commit
            wall_exe = mezo_wall.install(service_dir, wall_dir, commit=None)
            # служба поставлена — спрашиваем так, как спросит клиент: поставленное не туда, где ищут, не годится
            mezo_wall.client_sees(tools_dir, wall_exe)
        except mezo_wall.WallError as e:
            sys.exit(f"⛔ СБОРКА ОСТАНОВЛЕНА: служба не поставлена: {e}\n"
                     f"     Нужен dotnet SDK {mezo_wall.SDK_MAJOR} (или готовая сборка в {service_dir / 'wall-build'}). "
                     f"Контур собран НЕ ДО КОНЦА: скрипты лежат, службы нет — пользоваться им нельзя.")
        wall_digest = mezo_wall.source_digest(service_dir)
        _wc = sqlite3.connect(str(mezosync_dir / "mezosync.db"))
        put_manifest(_wc, [("wall_digest", wall_digest)])
        _wc.commit()
        _wc.close()
        print(f"  ✅ Служба: отпечаток {wall_digest[:mezo_wall.DIGEST_SHORT]} → {wall_dir}")
        wall_installed = True
    else:
        print("  ⚠️ Служба: в пакете нет vnext/service/GordiWall — пропущено (тонкие клиенты работать не будут, "
              "и проба собранного контура в конце сборки его не примет)")

    # 6б. ШАГИ СХЕМЫ СВЕРХ БАЗОВОЙ ОТМЕТКИ (карточка #633). 🪤 НАЙДЕНО COORD 2026-09-14 при
    # приёмке карточки #632: сборка кладёт базу ИЗ ФАЙЛА СХЕМЫ и на этом останавливается —
    # шаги migrations/, накатанные на эталонном контуре ПОСЛЕ базовой отметки, свежий контур
    # не получал вовсе: таблиц памяти (архив, записи, индекс поиска) в нём не было, и поиск
    # по памяти отказывал первой же роли трижды подряд.
    # ⚖️ ПОРЯДОК — ЯВНЫЙ СПИСОК (schema_step_order.py), НЕ АЛФАВИТ ИМЁН ФАЙЛОВ: по алфавиту
    # …phoenix-records-autoincrement встаёт раньше …phoenix-records, от которого зависит.
    # Список — порядок, в котором шаги применены в живом контуре Atlas (замер 2026-09-15).
    # ⚡ Зовём КОПИИ шагов из tools_dir/migrations (то, что реально приехало ЭТОМУ контуру),
    # не шаблонные SCRIPT_DIR/migrations — тот же приём, что у опоры правил пакета (7б″):
    # потребитель получает то, что получил, а не то, что запущено из шаблона.
    import subprocess as _sp_mig
    import schema_step_order
    migr_dir = tools_dir / "migrations"
    on_disk = {p.stem for p in migr_dir.glob("*.py")} if migr_dir.is_dir() else set()
    listed = set(schema_step_order.STEPS)
    # ⚖️ СРАВНЕНИЕ — ТОЛЬКО СРЕДИ ФАЙЛОВ ПОСЛЕ БАЗОВОЙ ВЕХИ. migrations/ хранит ВСЮ историю
    # шагов, включая те, что давно влиты в САМ ФАЙЛ СХЕМЫ статикой CREATE TABLE (schema_
    # step_order.STEPS их сознательно не перечисляет — см. докстроку модуля). Без этой
    # отсечки сверка звала бы «отставшим» весь хвост допотопных файлов на каждой сборке.
    # Веха базовой схемы — из имени SCHEMA_FILE ('mezosync_v5.sql' → 'v5'); её дата — из
    # одноимённого файла шага-вехи в migrations/ ('20260828-milestone-v5.py' → '20260828').
    base_milestone = "v" + "".join(ch for ch in SCHEMA_FILE.stem.split("_v")[-1] if ch.isdigit())
    base_milestone_files = sorted(migr_dir.glob(f"*-milestone-{base_milestone}.py")) if migr_dir.is_dir() else []
    base_date = base_milestone_files[0].name[:8] if base_milestone_files else None
    on_disk_since_base = {s for s in on_disk
                          if base_date is None or not (len(s) >= 8 and s[:8].isdigit()) or s[:8] > base_date}
    # ⛔ ФАЙЛ ШАГА В migrations/ (ПОСЛЕ БАЗОВОЙ ВЕХИ), КОТОРОГО НЕТ В СПИСКЕ (и наоборот), —
    # ГРОМКОЕ ПРЕДУПРЕЖДЕНИЕ С ИМЕНЕМ: список, отставший молча, хуже пустого — он выглядит
    # полным до первой проверки.
    # Шаги не-схемы (schema_step_order.NOT_SCHEMA_STEPS) лежат в migrations/ законно: журнал схемы они не пишут и
    # в список шагов схемы не входят. Сборка зовёт из них отдельно ТОЛЬКО включение отказа записи мимо службы — самым
    # последним действием (шаг 7ж); остальные зовут рукой по документу выпуска. getattr — для списка шагов из пакета,
    # где этого перечня ещё нет.
    not_schema = set(getattr(schema_step_order, "NOT_SCHEMA_STEPS", ())) & on_disk_since_base
    extra_on_disk = sorted(on_disk_since_base - listed - not_schema)
    missing_on_disk = sorted(listed - on_disk)
    if not_schema:
        print(f"  ℹ️ Шаги не-схемы (журнал схемы они не пишут; отказ записи мимо службы сборка включает сама "
              f"последним действием, шаг 7ж, остальные зовут рукой по документу выпуска): {', '.join(sorted(not_schema))}")
    if extra_on_disk:
        print(f"  ⚠️ В migrations/ ЕСТЬ файлы, которых НЕТ в schema_step_order.STEPS: "
              f"{', '.join(extra_on_disk)} — список отстал, они применены НЕ БУДУТ")
        soft_failures.append(f"schema_step_order.py отстал от migrations/: "
                             f"{', '.join(extra_on_disk)}")
    if missing_on_disk:
        print(f"  ⚠️ В schema_step_order.STEPS есть шаги, которых НЕТ в migrations/: "
              f"{', '.join(missing_on_disk)} — список забежал вперёд файлов")
        soft_failures.append(f"schema_step_order.py называет шаги без файла: "
                             f"{', '.join(missing_on_disk)}")

    considered = [s for s in schema_step_order.STEPS if s in on_disk]
    step_conn = sqlite3.connect(str(db_path))
    already_have = {r[0] for r in step_conn.execute("SELECT version FROM schema_migrations")}
    step_conn.close()
    applied_now = 0
    # ⚖️ MEZO_ROLE НЕ ВЫСТАВЛЯЕМ подпроцессу шага нарочно: если бы мы передали среду СБОРЩИКА
    # как есть, а вызывающий init-group.py процесс сам был бы позван с MEZO_ROLE=<чужая роль>,
    # автор в журнале схемы (schema_journal._who) записал бы ЧУЖУЮ роль исполнителем шага,
    # которого она не применяла. Явно снимаем переменную — автором ляжет tool:<имя файла шага>.
    step_env = dict(os.environ)
    step_env.pop("MEZO_ROLE", None)
    for step in considered:
        journal_name = schema_step_order.journal_version(step)
        if journal_name in already_have:
            continue                          # уже в журнале — список применяет, чего НЕТ
        step_file = migr_dir / f"{step}.py"
        r = _sp_mig.run([sys.executable, str(step_file), "--db", str(db_path)],
                        capture_output=True, text=True, timeout=120, env=step_env)
        step_out = ((r.stdout or "") + (r.stderr or "")).strip()
        last_line = next((ln for ln in step_out.splitlines()[::-1] if ln.strip()), "")
        if r.returncode != 0:
            sys.exit(f"⛔ СБОРКА ОСТАНОВЛЕНА: шаг схемы «{step}» отказал (код {r.returncode}):\n"
                     f"     {last_line[:300]}\n"
                     f"     Дальнейшие шаги схемы НЕ применялись — без молчаливого "
                     f"продолжения. Прогони шаг сам для полного вывода: python {step_file} "
                     f"--db {db_path}")
        applied_now += 1
        print(f"  ✅ шаг схемы «{step}»: {last_line[:150]}")
    step_conn = sqlite3.connect(str(db_path))
    ver_row = step_conn.execute("SELECT version, steps_after_milestone FROM schema_version").fetchone()
    step_conn.close()
    ver_name = ver_row[0] if ver_row and ver_row[0] else "?"
    ver_after = ver_row[1] if ver_row else "?"
    print(f"  ✅ шаги схемы: применено {applied_now} из {len(considered)} · версия схемы "
          f"{ver_name} · сверх отметки {ver_after}")

    # 6в. РЕШЕНИЕ О ДОСТАВКЕ ПРАВИЛ ДО ПОДСКАЗОК (rules.skill_delivery) — карточка #696.
    # При базе v5 значения ставил шаг 20260904-rule-skill-delivery ('yes' правилам, названным
    # в пакетах сборщика). С базой v6 колонка приходит статикой, шаг не зовётся, и без этого
    # блока свежий контур рождался с 56 правилами «не решено» (замер 2026-10-10 22:48 UTC).
    # Зовём тот же шаг в режиме данных отдельным процессом — как шаги выше: состав пакетов
    # знает один файл. Режим ставит 'yes' только пустым полям; при базе v5 их уже нет — тогда
    # он ничего не меняет.
    rsd = migr_dir / "20260904-rule-skill-delivery.py"
    if rsd.is_file():
        # 🩹 ДОГОН М4 (находка OPSSRE, записка #5840; Э6, карточка #680): блок судил шаг ТОЛЬКО
        # по коду выхода, а шаг печатал план как сделанное — сборка говорила «✅ доставка …
        # проставлено yes: 56», а в базе оставалось «не решено: 65». Теперь слова шага
        # сличаются с базой: число 'yes' у живых правил до и после шага, разница обязана
        # равняться числу, которое шаг назвал проставленным, и плану.
        def _yes_count():
            c = sqlite3.connect(str(db_path))
            try:
                if "skill_delivery" not in {row[1] for row in c.execute("PRAGMA table_info(rules)")}:
                    return None
                return c.execute("SELECT COUNT(*) FROM rules WHERE status='active' "
                                 "AND skill_delivery='yes'").fetchone()[0]
            finally:
                c.close()
        yes_before = _yes_count()
        r = _sp_mig.run([sys.executable, str(rsd), "--db", str(db_path), "--fill-undecided"],
                        capture_output=True, text=True, timeout=120, env=step_env)
        rsd_out = ((r.stdout or "") + (r.stderr or "")).strip()
        rsd_last = next((ln for ln in rsd_out.splitlines()[::-1] if ln.strip()), "")
        if r.returncode != 0:
            sys.exit(f"⛔ СБОРКА ОСТАНОВЛЕНА: решение о доставке правил не проставлено "
                     f"(код {r.returncode}):\n     {rsd_last[:300]}\n"
                     f"     Прогони сам для полного вывода: python {rsd} --db {db_path} --fill-undecided")
        yes_after = _yes_count()
        said = re.search(r"проставлено yes: (\d+) из (\d+)", rsd_out)
        delta = (yes_after - yes_before) if yes_before is not None and yes_after is not None else None
        if not said or int(said.group(1)) != int(said.group(2)) or delta != int(said.group(1)):
            told = f"{said.group(1)} из {said.group(2)} по плану" if said else "строки «проставлено yes: N из M» нет"
            sys.exit(f"⛔ СБОРКА ОСТАНОВЛЕНА: шаг доставки правил вышел с кодом 0, но его слова "
                     f"с базой не сходятся — шаг сказал: {told}; в базе 'yes' у живых правил "
                     f"было {yes_before}, стало {yes_after}.\n     {rsd_last[:300]}\n"
                     f"     Прогони сам для полного вывода: python {rsd} --db {db_path} --fill-undecided")
        print(f"  ✅ доставка правил до подсказок: {rsd_last[:150]} · по базе 'yes' {yes_before} → {yes_after}")
    else:
        # ⚠️ Не молчим: без шага решения о доставке не проставлены, и правила свежего контура
        # всплывут «не решено» только при первой сборке навыков — далеко от причины.
        print(f"  ⚠️ шага {rsd.name} нет в {migr_dir} — решение о доставке правил до подсказок "
              f"НЕ проставлено: правила останутся «не решено»")
        soft_failures.append(f"доставка правил до подсказок не проставлена: нет {rsd.name}")

    # 7б′. ОТПЕЧАТКИ ПОЛОЖЕННОГО — «с чем сравнивать потом». Без них обновлятор не может
    # отличить «файл правил ты» от «файл правил источник» и вынужден либо затирать чужую
    # работу молча, либо отказываться обновлять вовсе. Первое мы обещали не делать (и год
    # обещали неправдой — код обещание не исполнял, нашёл сосед 19.08); второе делает
    # свежесобранный контур неспособным принять первое же обновление.
    # ⇒ Отпечаток снимается ЗДЕСЬ, где мы точно знаем: файлы только что положены нами
    # и никем не правлены. Позже такой уверенности нет ни у кого.
    # ⚖️ Отпечаток берётся от СОДЕРЖИМОГО, а не от байтов: у файлов, переехавших между
    # машинами, разные окончания строк, и побайтовый отпечаток объявил бы правленым всё
    # (правило `bytes-are-not-content`, оплачено ложным обвинением соседа 19.08).
    import hashlib as _h

    def _fingerprint(data: bytes) -> str:
        return _h.sha256(data.replace(b"\r\n", b"\n").rstrip()).hexdigest()[:12]

    fingerprints = {f.name: _fingerprint(f.read_bytes())
              for f in sorted(tools_dir.glob("*.py"))}
    # 🪤 КАРТОЧКА #678 (Э4 Ш1 «в»): шаги схемы — тем же ключом «migrations/<имя>», что кладёт
    # update-tools.py --apply. Без этого у свежесобранного контура шаги схемы стояли без
    # отпечатка, и любое их изменение в пакете обновление читало как «❓ различить нечем».
    for f in sorted(migr_dir.glob("*.py")):
        fingerprints[f"migrations/{f.name}"] = _fingerprint(f.read_bytes())
    for f in sorted((tools_dir / "hooks").glob("*.py")):
        fingerprints[f"hooks/{f.name}"] = _fingerprint(f.read_bytes())
    # ⚠️ СВОЁ СОЕДИНЕНИЕ, А НЕ `conn`: к этому шагу прежнее соединение уже закрыто выше по
    # ходу сборки. Первая редакция звала закрытое и роняла сборку ЦЕЛИКОМ — а приёмка
    # объявляла контур собранным, потому что смотрела на существование файла базы, а не
    # на исход запуска. Файл к тому моменту уже есть: он рождается на первом шаге.
    _c = sqlite3.connect(str(db_path))
    put_manifest(_c, [("template_files_sha", json.dumps(fingerprints, ensure_ascii=False))])
    _c.commit()
    _c.close()
    print(f"  ✅ Отпечатки установки: {len(fingerprints)} файлов — по ним обновление отличит "
          f"твою правку от свежести источника")

    # 7б″. ОПОРА ПРАВИЛ ПАКЕТА (карточка #608, шаг 3) — контур узнаёт, от какой версии
    # правил пакета он начал жить, СРАЗУ при рождении, а не при первом чужом напоминании.
    # ⚖️ Зовём rules-from-pack.py НОВОГО контура (он уже лежит в tools_dir — положен шагом 7
    # выше), а не свой из SCRIPT_DIR: тот же приём, что у пробы в шаге 8 — потребитель
    # получает то, что реально приехало ЕМУ, а не то, что запущено из шаблона.
    # ⛔ Пакет БЕЗ rules/pack-rules.db (шаблон старее этой возможности, либо она ещё не
    # собрана) — это НЕ отказ сборки: строка говорится вслух, и сборка идёт дальше.
    rfp_tool = tools_dir / "rules-from-pack.py"
    if not rfp_tool.exists():
        print("  ℹ️ опора правил пакета не записана: rules-from-pack.py ещё не приехал в "
              "шаблон (появится следующим обновлением)")
    elif not (REPO_ROOT / "rules" / "pack-rules.db").exists():
        print("  ℹ️ опора правил пакета не записана: в пакете нет базы правил")
    else:
        import subprocess as _sp_rfp
        rfp_env = dict(os.environ)
        rfp_env.pop("MEZO_CONTAINER", None)   # среда НОВОГО контура, не вызывающего сборку
        r = _sp_rfp.run(
            [sys.executable, str(rfp_tool), "--db", str(db_path), "--source", str(REPO_ROOT),
             "--record-base", "--apply", "--actor", "init-group.py"],
            capture_output=True, text=True, timeout=120, env=rfp_env)
        out_rfp = ((r.stdout or "") + (r.stderr or "")).strip()
        last_line = next((ln for ln in out_rfp.splitlines()[::-1] if ln.strip()), "")
        if r.returncode != 0:
            print(f"  ⚠️ опора правил пакета: rules-from-pack.py отказал (код {r.returncode}) — "
                  f"{last_line[:200]}")
            # ВОЗВРАТ PROTO (карточка #608, доводка по Н1, 10:41 UTC): этот отказ тоже
            # шёл МИМО soft_failures — контур без опоры на КАЖДОМ следующем обновлении
            # напишет «опоры нет» по всем правилам, это отказ шага, не мелочь. Ветки ℹ️
            # выше (инструмента ещё нет / в пакете нет базы правил) — НЕ отказ, их не трогаем.
            soft_failures.append(f"опора правил пакета не записана — rules-from-pack.py, "
                                 f"код {r.returncode}")
        else:
            # last_line уже несёт свою метку («✅ опора сверена ...») — своей рядом не дублируем
            print(f"  опора правил пакета: {last_line[:200]}")

    # 7в. ЗЕРКАЛО ПРАВИЛ — собирается СРАЗУ, а не при первой правке (#145).
    # 🪤 Свежий контур краснел «правил в базе 35, а файла НЕТ»: механизм пересборки есть
    # (#108/#110), но у нового контура ему нечего было пересобирать — первый читатель
    # видел красное там, где ничего не сломано. Красное на пустом месте учит пролистывать.
    import subprocess as _sp
    exporter = tools_dir / "export-rules.py"
    if exporter.exists():
        gen = mezosync_dir / "generated"
        gen.mkdir(exist_ok=True)
        r = _sp.run([sys.executable, str(exporter), "--db", str(db_path),
                     "--out", str(gen / "sync.rules.md"), "--apply"],
                    capture_output=True, text=True, timeout=60)
        made = (gen / "sync.rules.md").exists()
        if made:
            print(f"  ✅ Зеркало правил: {gen / 'sync.rules.md'}")
        else:
            err_lines = (r.stderr or r.stdout).strip().splitlines()
            reason = err_lines[-1][:80] if err_lines else "(без сообщения)"
            print(f"  ⛔ Зеркало правил: НЕ СОБРАНО — {reason}")
            soft_failures.append(f"зеркало правил не собрано — {reason}")

    # 7г. ЗАГОТОВКА ПАМЯТИ РОЛИ — контур рождается С ПАМЯТЬЮ, а не пустым (#145).
    # 🪤 Свежий контур краснел трижды об одном: «в phoenix нет ничего», «отметка
    # прочитанного без памяти — воскресший мертвец/фантом». Проверки правы: отметка
    # прочитанного без сохранённой памяти в ЖИВОМ
    # контуре и правда призрак. Но у НОВОРОЖДЁННОГО контура это норма — и первый экран
    # первой роли встречал её тремя красными, ни одно из которых она не создавала.
    # ⇒ Кладём заготовку из templates/: роль получает launcher и §identity, проверки молчат
    # по делу, а не по слепоте. Текст заготовки — из ФАЙЛА шаблона, не сочиняется здесь.
    tpl_dir = REPO_ROOT / "templates"
    # Заготовки едут В КОНТУР целиком: роль и владелец читают их у себя, а не в чужом
    # каталоге автора шаблона — того может не быть на машине вовсе.
    if tpl_dir.is_dir():
        dest = mezosync_dir / "templates"
        dest.mkdir(parents=True, exist_ok=True)
        for src in tpl_dir.glob("*.md"):
            shutil.copy2(src, dest / src.name)
        print(f"  ✅ Заготовки запуска: {len(list(dest.glob('*.md')))} файлов → {dest}")
    seeded = 0
    if tpl_dir.is_dir():
        conn2 = sqlite3.connect(str(db_path))
        cols = [c[1] for c in conn2.execute("PRAGMA table_info(phoenix)")]
        # Поля истории спрашиваем У БАЗЫ, а не перечисляем: схема ещё будет меняться,
        # и впечатанный перечень отстанет молча.
        history_cols = [c[1] for c in conn2.execute("PRAGMA table_info(phoenix_history)")]
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        for role in roles:
            tpl = tpl_dir / ("coordinator.md" if role == coordinator else "repo-dev.md")
            if not tpl.exists():
                continue
            head = [
                f"# {role} — ЗАГОТОВКА, положена сборкой из шаблона",
                "",
                "⚠️ Это НЕ память роли, а её ПУСТАЯ ФОРМА: роль обязана заменить её",
                "собственным словом при первом же сохранении. Пока текст ниже — общий",
                "шаблон роли, а не то, что знает именно эта роль в этом контуре.",
                "",
            ]
            body = "\n".join(head) + tpl.read_text(encoding="utf-8")[:4000]
            row = {"role": role, "section": "identity", "body": body}
            use = [c for c in cols if c in row]
            conn2.execute(f"INSERT OR IGNORE INTO phoenix ({', '.join(use)})"
                          f" VALUES ({', '.join('?' * len(use))})", [row[c] for c in use])
            # ⚡ ВЕРСИЯ КЛАДЁТСЯ ВМЕСТЕ С ТЕЛОМ, А НЕ ПРИ ПЕРВОМ СОХРАНЕНИИ РОЛИ.
            # 🩸 Замер 24.08 23:19 UTC (рождение свежего контура): 2 секции памяти засеяно,
            # версий ноль. Защита памяти держится на инварианте «у каждой секции есть
            # версия, равная её телу» — а рождение нарушало его СРАЗУ и не рукой роли.
            # ⚖️ Довод тот же, которым засеяна сама история при шаге схемы: без посева
            # первое же сохранение прошло бы без защиты. Здесь — то же, но у новорождённого.
            # ⛔ Тихо, если таблицы нет: контур мог родиться по схеме, которая её ещё
            # не знает. Рождение не вправе упасть из-за отсутствующей защиты.
            if history_cols:
                hrow = {"role": role, "section": "identity", "body": body,
                        "body_chars": len(body), "saved_at": now_utc,
                        "actor": "init-group", "reason": "seed", "prev_chars": None}
                huse = [c for c in history_cols if c in hrow]
                conn2.execute(
                    f"INSERT INTO phoenix_history ({', '.join(huse)})"
                    f" VALUES ({', '.join('?' * len(huse))})", [hrow[c] for c in huse])
            seeded += 1
        conn2.commit()
        conn2.close()
    print(f"  ✅ Заготовка памяти: {seeded} ролям (§identity из templates/)")

    # 7д. КАТАЛОГ КООРДИНАЦИИ И МОСТ СОСЕДЕЙ — КОНТУР РОЖДАЕТСЯ С МЕСТОМ ДЛЯ НИХ (#248).
    # 🪤 Третий раз тот же класс в этом файле, и лечение то же: проверка ищет каталог,
    # у новорождённого его нет — и первый экран первой роли встречает отказом, которого
    # она не создавала. Первые два раза так рождались «правил 35, а файла нет»
    # и «в phoenix нет ничего».
    # 🩸 Оплачено соседним контуром: их проверка ПЯТЬ СУТОК печатала ✅ про каталог, которого
    # у них не было вовсе. Чиним обе половины: проверка перестала выдавать пустоту за чистоту,
    # а сборка перестала рождать контур без места для координации. Одна половина без другой
    # даёт либо молчание, либо вечно-красное.
    # ⚖️ Мост нужен с ПЕРВОГО дня отдельно: пока папки нет, сосед не может ничего положить,
    # и «некуда написать» выглядит для контура как «нам не пишут».
    for dir_name, purpose in (("coordination", "замороженные каналы и общие выборки"),
                       ("bridges", "переписка с соседними контурами")):
        (mezosync_dir.parent / dir_name).mkdir(parents=True, exist_ok=True)
        print(f"  ✅ Каталог {dir_name}: {mezosync_dir.parent / dir_name} — {purpose}")

    # 7е. ПРИЛОЖЕНИЯ ПРАВИЛ — КОНТУР РОЖДАЕТСЯ С НИМИ, А НЕ СО ССЫЛКОЙ В ПУСТОТУ (карточка
    # #652 этап 2, задача #651; записка #5337, находка COORD). 13 правил свода сократили
    # текст и вынесли разбор случаев в rules/annex/<ключ>.md; сам текст правила (уже
    # положенный шагом 3 выше, из universal.sql) кончается строкой «…— приложение:
    # set-rule.py --key X --annex». Без этого шага ссылка у СВЕЖЕГО контура вела бы
    # в пустоту — приложений он не видел никогда, ни разу не брав --adopt по этим ключам
    # (ровно та беда у соседей, ради которой заведена вся задача #651).
    # ⚖️ МЕСТО — mezo_paths.annex_dir(): та же функция, что найдёт --annex у уже
    # положенного шагом 7 выше set-rule.py — не вторая раскладка рядом с первой.
    annex_src_dir = REPO_ROOT / "rules" / "annex"
    if annex_src_dir.is_dir():
        import mezo_paths
        annex_dst_dir = mezo_paths.annex_dir(str(db_path))
        annex_dst_dir.mkdir(parents=True, exist_ok=True)
        annexed = 0
        for src in sorted(annex_src_dir.glob("*.md")):
            (annex_dst_dir / src.name).write_bytes(src.read_bytes())
            annexed += 1
        print(f"  ✅ Приложения правил: {annexed} файлов → {annex_dst_dir}")
    else:
        print("  ℹ️ приложения правил не записаны: в пакете нет rules/annex/ "
              "(шаблон старее этой возможности, либо она ещё не собрана)")

    # 7ж. ОТКАЗ ЗАПИСИ МИМО СЛУЖБЫ — ПОСЛЕДНЕЕ ДЕЙСТВИЕ СБОРКИ (карточка 806, шаг 8б). До этого места сама сборка пишет
    # в rules прямым SQL и подпроцессами (посев правил, шаг 6в --fill-undecided, rules-from-pack, приложения): включить
    # отказ раньше значило бы сломать сборку. Звать надо шаг НОВОГО контура (он судит службу и клиентов ЭТОГО контура),
    # а не шаг пакета; среда — как у прочих шагов (без MEZO_ROLE).
    guard_enabled = False
    wall_step = migr_dir / "20261203-wall-write-guard.py"
    if wall_step.is_file() and wall_installed:
        rg = _sp_mig.run([sys.executable, str(wall_step), "--db", str(db_path)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, env=step_env)
        rg_out = ((rg.stdout or "") + (rg.stderr or "")).strip()
        rg_last = next((ln for ln in rg_out.splitlines()[::-1] if ln.strip()), "")
        if rg.returncode == 2:
            # Код 2 шага — «не запустился»: судить ему было нечего (например, в базе нет таблицы owner_words — контур
            # собран по схеме без шагов схемы). Рождение не вправе упасть из-за отсутствующей защиты (тот же довод, что
            # у bite-birth-memory-version ②): отказ НЕ включён, сборка говорит это громко и кончает «с отказами».
            # Код 1 — шаг судил и ОТКАЗАЛ (служба не годна, клиент не тонкий, включение не сошлось): это остановка.
            print(f"  ⚠️ шаг {wall_step.name} не запустился — отказ записи мимо службы НЕ включён: {rg_last[:200]}")
            soft_failures.append(f"отказ записи мимо службы не включён: шаг не запустился — {rg_last[:120]}")
        elif rg.returncode != 0:
            sys.exit(f"⛔ СБОРКА ОСТАНОВЛЕНА: отказ записи мимо службы не включён (код {rg.returncode}):\n"
                     f"     {rg_last[:300]}\n"
                     f"     Прогони сам для полного вывода: python {wall_step} --db {db_path}")
        else:
            guard_enabled = True
            rg_shown = rg_last.lstrip("✅ ").strip()
            if rg_shown.startswith("отказ записи мимо службы "):
                rg_shown = rg_shown[len("отказ записи мимо службы "):]
            print(f"  ✅ отказ записи мимо службы: {rg_shown[:150]}")
    elif not wall_step.is_file():
        print(f"  ⚠️ шага {wall_step.name} нет в {migr_dir} — отказ записи мимо службы НЕ включён: "
              f"прямая запись в правила, память, ленту и карточки в этом контуре проходит")
        soft_failures.append(f"отказ записи мимо службы не включён: нет {wall_step.name}")
    else:
        print("  ⚠️ службы в контуре нет — отказ записи мимо службы НЕ включён (отказывать записи, когда единственный "
              "законный путь недоступен, нельзя)")
        soft_failures.append("отказ записи мимо службы не включён: служба не поставлена")

    # 7з. HOOK КОНТУРА: строки в <контур>/.claude/settings.json. До этого шага их вписывали руками по образцу, и контур, где
    # об этом забыли, выглядел собранным. Файл может быть уже занят: чужие строки остаются, прежний файл сохраняется копией.
    # Беда с настройками сборку не роняет — контур без hook работает, но говорит об этом итогом.
    import mezo_hooks
    if mezosync_dir.name != mezo_hooks.MEZO_NAME:
        print(f"  ℹ️ hook контура не поставлены: каталог зовётся «{mezosync_dir.name}», а строки hook ведут в {mezo_hooks.MEZO_NAME}")
    else:
        try:
            hooks_plan = mezo_hooks.plan(tools_dir, tools_dir / "hooks", None)
            if hooks_plan.changed:
                keep = mezosync_dir / "released" / datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%SZ") / "settings.json"
                if mezo_hooks.write(hooks_plan, keep):
                    hooks_plan.words.append(f"прежний файл настроек сохранён: {keep}")
            _hc = sqlite3.connect(str(db_path))
            put_manifest(_hc, [(mezo_hooks.RECORD_KEY, json.dumps(hooks_plan.record, ensure_ascii=False))])
            _hc.commit()
            _hc.close()
            print(f"  ✅ Hook контура: событий {len(hooks_plan.record['put'])} → {hooks_plan.path}")
            for line in hooks_plan.words:
                print(f"     {line}")
        except (mezo_hooks.SettingsRefused, OSError) as e:
            print(f"  ⚠️ hook контура НЕ поставлены: {e}")
            soft_failures.append(f"hook контура не поставлены: {e}")

    # 8. ПРОБА СОБРАННОГО — «ГОТОВА» ГОВОРИТ ЗАПУСК, А НЕ СБОРЩИК (#145).
    # 🪤 Три дефекта подряд нашлись ТОЛЬКО потому, что я вызвал инструменты свежего
    # контура руками: отметка прочитанного в нижнем регистре (первая же команда падала), пустая версия
    # схемы, звено, зовущее mezo_paths.live_db — метода, которого в ШАБЛОННОМ mezo_paths
    # нет (два файла с одним именем и разной начинкой: 145 строк против 81).
    # ⇒ Сборка, которая не пробует собранное, печатает «готово» про непроверенное.
    import subprocess
    # Четвёртая проба — записка, адресованная роли сборки, холостым прогоном: словарь
    # адресатов читается из реестра ролей, и пустой реестр отказывает всем (заявка dominal
    # 26.09.2026). Отказ адресата — код 5, он и красит пробу; база при этом не меняется.
    probes = [("read-messages.py", ["--role", roles[0]]),
              ("read-phoenix.py", ["--role", roles[0]]),
              ("backlog.py", ["list", "--role", roles[0]]),
              ("write-message.py", ["--role", roles[0], "--to", roles[0], "--dry-run",
                                    "--body", "проба сборки: роль сборки — законный адресат"])]
    broken = []
    for name, argv in probes:
        p = tools_dir / name
        if not p.exists():
            broken.append(f"{name} — НЕ ПОЛОЖЕН вовсе")
            continue
        r = subprocess.run([sys.executable, str(p), *argv],
                           capture_output=True, text=True, timeout=60)
        err = (r.stderr or "")
        if r.returncode not in (0, 1) or "Traceback" in err or "Error" in err:
            first = next((ln for ln in err.splitlines()[::-1] if ln.strip()), "")
            broken.append(f"{name} — {first[:90]}")
    # звенья: падение при импорте видно только запуском, и оно тихое
    for name in sorted(p.name for p in tools_dir.glob("check-*.py")):
        r = subprocess.run([sys.executable, str(tools_dir / name), "--help"],
                           capture_output=True, text=True, timeout=60)
        if "AttributeError" in (r.stderr or "") or "ImportError" in (r.stderr or ""):
            first = next((ln for ln in r.stderr.splitlines()[::-1] if ln.strip()), "")
            broken.append(f"{name} — {first[:90]}")
    if guard_enabled:
        # собранное судит проверка контура: отказ записи включён, и она сама это говорит (код 0 и слово «включён»)
        gw = tools_dir / "guard-wall.py"
        if not gw.exists():
            broken.append("guard-wall.py — НЕ ПОЛОЖЕН вовсе (отказ записи включён, судить его нечем)")
        else:
            rgw_env = dict(step_env, PYTHONUTF8="1")        # вывод проверки читается как UTF-8, а не в кодировке консоли
            rgw = subprocess.run([sys.executable, str(gw), "--db", str(db_path)], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=120, env=rgw_env)
            if rgw.returncode != 0 or "включён" not in (rgw.stdout or "") or "НЕ включён" in (rgw.stdout or ""):
                first = next((ln for ln in (rgw.stdout or "").splitlines()[::-1] if ln.strip()), "")
                broken.append(f"guard-wall.py — код {rgw.returncode}, отказ записи мимо службы не «включён»: {first[:90]}")
    if broken:
        # ⚖️ ОДИН ГОЛОС, А НЕ ДВА. Первая редакция печатала «⛔ НЕ ЦЕЛ», а следом всё
        # равно «🎉 Группа готова» — ровно тот дефект, что контур лечил 09.08 у аварийного
        # выхода: три источника говорили разное, и читатель верил последнему.
        print(f"\n⛔ СБОРКА НЕ ПРИНЯТА: собранный контур НЕ ЦЕЛ — не работают {len(broken)}:")
        for b in broken:
            print(f"     · {b}")
        print(f"   База и инструменты лежат в {mezosync_dir} — но потребитель получил бы")
        print("   падение на первой команде. Это НЕ «готово»; чини шаблон и собери заново.")
        sys.exit(1)
    print(f"  ✅ Проба запуском: {len(probes)} главных инструментов отвечают")

    # ВОЗВРАТ PROTO (карточка #608, повторная приёмка, п.2): если за прогон был хоть
    # один ⛔ (источники — soft_failures выше), последней СТРОКОЙ ИТОГА идёт честное
    # «⚠️ … с отказами», а НЕ «🎉» — та же беда «два голоса про один исход», которую уже
    # лечили у пробы шага 8, только здесь исход был не fatal и сборка НЕ падала. Код
    # выхода НЕ меняется.
    # ВОЗВРАТ PROTO (карточка #608, доводка по Н1, 10:41 UTC): при отказах строка ИТОГА
    # раньше обрывала функцию (return) сразу за собой — роль теряла подсказки «ПРОВЕРЬ
    # ЗАПУСКОМ» и «следующий шаг», которые идут дальше по коду. Меняется ТОЛЬКО первая
    # строка итога (🎉 vs ⚠️); подсказки ниже печатаются в ОБОИХ исходах — контур собран
    # и с ним всё равно работают, отказ шага не отменяет первую команду роли.
    if soft_failures:
        print(f"\n⚠️ Группа «{args.name}» собрана с отказами: {'; '.join(soft_failures)}")
    else:
        print(f"\n🎉 Группа «{args.name}» готова: {db_path}")
    print("   ⚖️ ПРОВЕРЬ ЗАПУСКОМ, А НЕ ГЛАЗАМИ:")
    print(f"     python {tools_dir / 'read-messages.py'} --role {roles[0]}")
    # 🪤 ПОСЛЕДНЯЯ СТРОКА СБОРКИ НАЗЫВАЛА ФАЙЛ, КОТОРОГО НЕТ: «templates/coord.md» —
    # при том, что заготовка зовётся coordinator.md и лежала ТОЛЬКО в шаблоне, а не в
    # собранном контуре. Найдено 18.08 при запуске второго проекта: владелец пошёл бы
    # по указанному пути и не нашёл ничего. ⇒ заготовки кладутся В КОНТУР, а имя файла
    # в подсказке БЕРЁТСЯ ЗАМЕРОМ ПО ДИСКУ. Нет файла — так и сказано, без выдумки.
    first = roles[0]
    wanted = "coordinator.md" if first == coordinator else "repo-dev.md"
    landed = mezosync_dir / "templates" / wanted
    if landed.exists():
        print(f"   Следующий шаг: запустить {first} текстом заготовки {landed}")
    else:
        print(f"   ⚠️ Заготовки запуска в контуре НЕТ (ждали {landed}) — роль придётся"
              f" заводить своим текстом; это не «готово по умолчанию».")
    # Внутренние слова в базе: счёт и роль, которая спросит владельца. На исход сборки не влияет.
    counter = tools_dir / "clean-words.py"
    if counter.exists():
        r = subprocess.run([sys.executable, str(counter), "check", "--summary", "--record", "--db", str(db_path),
                            "--role", coordinator or first],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={k: v for k, v in step_env.items() if k != "MEZO_CONTAINER"})   # среда НОВОГО контура
        print((r.stdout + r.stderr).strip())


if __name__ == "__main__":
    main()
