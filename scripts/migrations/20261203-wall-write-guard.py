# -*- coding: utf-8 -*-
"""20261203-wall-write-guard — ОТКАЗ ЗАПИСИ МИМО СЛУЖБЫ в таблицы с текстами контура (карточка 806, Э4).

ЗАМЫСЕЛ. Правила, слова владельца, память ролей, ленту, карточки и права пишет служба; скрипты — её клиенты. Чтобы запись мимо
службы не проходила случайно, на каждой таблице из mezo_wall.GUARD_TABLES ставятся три триггера: BEFORE INSERT / UPDATE /
DELETE. Триггер зовёт функцию gordi_wall_writes_only('<таблица>') и отказывает, если она не вернула 1. Функцию регистрирует в
своём соединении только служба и поимённо названные писатели (mezo_wall.SANCTIONED_WRITERS), каждый — для своих таблиц.
Соединение без неё получает «no such function: gordi_wall_writes_only», строки не меняются. Какие таблицы вне отказа и почему —
mezo_wall.GUARD_FREE_TABLES.
ГРАНИЦА: это защита от СЛУЧАЙНОЙ записи, не от умысла.

ЧТО ДЕЛАЕТ ШАГ.
  без ключей      включает отказ: снимает прежние триггеры с приставкой gordi_wall_guard_ и ставит полный набор одной
                  транзакцией. Уже включён — «уже включён», база не меняется. Повреждён — чинит. Стоит прежний набор (только
                  rules и owner_words) — заменяет полным: само обновление пакета набор не расширяет, это делают этой командой.
  --dry-run       говорит, что было бы сделано; базу не трогает.
  --remove        снимает отказ (условий не требует, работает и на базе без новых таблиц) и громко говорит, что запись мимо
                  службы снова возможна.
  --db <путь>     база; по умолчанию — база своего контура (рядом с каталогом скриптов).

ПОЧЕМУ У ВКЛЮЧЕНИЯ ЕСТЬ УСЛОВИЯ. Запереть запись в контуре без исправной службы или со старыми скриптами значит отнять у него
запись. Поэтому включение отказывает (код 1, в базе не изменено ничего), если
  (а) служба своего контура не найдена, не цела или её самопроверка не проходит. Службу ищем ТОЛЬКО в своём контуре
      (<каталог базы>/wall/current.txt): дерево пакета и wall-origin.txt не спрашиваются. Суд — guard-wall.judge_service
      с самопроверкой: current.txt, целость папки сборки, клиент из каталога скриптов видит именно эту службу,
      meta.wall_digest равен отпечатку из отметки сборки;
  (б) хотя бы один клиент из CLIENTS пишет в таблицы под отказом сам. Признак — разбор текста файла: в нём и в модулях контура,
      которые он подключает (по цепочке), нет запроса на запись в такую таблицу или в таблицу, чьё имя взято из переменной;
      сам файл открывает базу только на чтение (mode=ro) и отдаёт запись службе. Чего признак не видит: запись из программы,
      которую клиент запускает отдельным процессом, и запрос, собранный из кусков. Каждый клиент ищется в каталоге скриптов и
      во втором каталоге установки; судится каждая найденная копия. Нет клиента из REQUIRED — отказ; нет прочих — строка;
  (в) в журнале базы нет шага схемы из schema_step_order.STEPS: часть прошлых шагов пишет в эти таблицы, и пропущенный шаг после
      включения остановился бы на первой строке.
Условия проверяются и при --dry-run. Программы самого контура (не из пакета), которые пишут в эти таблицы, шаг называет строкой:
после включения их запись откажет.

ШАГ НЕ СХЕМЫ: он входит в NOT_SCHEMA_STEPS (schema_step_order.py), сборкой контура как шаг схемы не применяется и журнал схемы не
пишет — состояние живёт в самих триггерах и читается mezo_wall.guard_state. Отпечаток структуры (schema_journal.fingerprint)
этих триггеров не считает, поэтому после включения «журнал схемы» в guard-all.py сходится.

КОДЫ ВЫХОДА: 0 — включено / уже включено / снято / уже снято; 1 — включение отказано условием или не сошлось;
2 — не запустился (нет файла базы, не база, нет таблиц, нет mezo_wall.py).
"""
import argparse
import ast
import importlib.util
import io
import json
import os
import re
import sqlite3
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)
import mezo_paths  # noqa: E402

# клиенты службы, которые пишут в таблицы под отказом; REQUIRED — без них писать в контуре некому
REQUIRED = ("set-rule.py", "save-phoenix.py", "write-message.py", "backlog.py", "track.py", "role-rights.py")
CLIENTS = REQUIRED + ("owner-word.py", "memory-archive.py", "memory-records.py", "broadcast.py", "set-registry.py", "improve.py")
LOUD_REMOVED = "⚠️⚠️ ОТКАЗ ЗАПИСИ МИМО СЛУЖБЫ СНЯТ: запись правил, памяти, ленты и карточек мимо службы снова проходит"

VARIABLE = "\x00"      # на месте подставленного значения: имени таблицы в тексте запроса нет
WRITE_SQL = re.compile(r"\b(?:INSERT\s+(?:OR\s+\w+\s+)?INTO|REPLACE\s+INTO|UPDATE(?:\s+OR\s+\w+)?|DELETE\s+FROM)\s+"
                       r"[\"`\[]?(?:main\.)?(\w+|\x00)", re.IGNORECASE)
GIVES_TO_SERVICE = ("run_body", "call_body")


def _parse(path):
    """(дерево, текст) файла либо (None, причина)."""
    try:
        with open(path, encoding="utf-8") as h:
            text = h.read()
        return ast.parse(text), text
    except (OSError, SyntaxError, ValueError) as e:
        return None, f"файл не читается или не разбирается ({e.__class__.__name__})"


def _sql_writes(tree, tables):
    """Запросы на запись в таблицы под отказом: [(строка, таблица или None — имя взято из переменной)]. Описания (docstring)
    не судятся."""
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    pieces = {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.JoinedStr):
            sql = "".join(v.value if isinstance(v, ast.Constant) else VARIABLE for v in n.values)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and id(n) not in pieces:
            sql = n.value
        else:
            continue
        for m in WRITE_SQL.finditer(sql):
            name = m.group(1).lower()
            if name == VARIABLE or name in tables:
                out.append((n.lineno, None if name == VARIABLE else name))
    return out


def _modules_of(tree):
    """Имена файлов, которые программа подключает: import, from … import и загрузка по пути (spec_from_file_location) — у неё
    берутся имена *.py из той же функции."""
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names.update(a.name.split(".")[0] + ".py" for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            names.add(n.module.split(".")[0] + ".py")
    for scope in [tree] + [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        body = [n for part in scope.body if scope is not tree or not isinstance(part, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                for n in ast.walk(part)]
        if any(isinstance(n, ast.Attribute) and n.attr == "spec_from_file_location" for n in body):
            names.update(n.value for n in body if isinstance(n, ast.Constant) and isinstance(n.value, str)
                         and re.fullmatch(r"[\w-]+\.py", n.value))
    return names


def client_verdict(path, folders, tables):
    """(клиент ли службы, причина): сам файл и модули контура, которые он подключает, в таблицы под отказом не пишут; файл открывает
    базу только на чтение и отдаёт запись службе."""
    tree, text = _parse(path)
    if tree is None:
        return False, text
    gives = False
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):
            continue
        source = ast.get_source_segment(text, n) or ""
        if n.func.attr == "executescript":
            return False, f"строка {n.lineno}: зовёт .executescript( — пишет в базу сам"
        # mezo_read.connect — чтение через службу: записать таким соединением нельзя
        if n.func.attr == "connect" and "mode=ro" not in source and ":memory:" not in source and not source.startswith("mezo_read.connect("):
            return False, f"строка {n.lineno}: открывает базу не только на чтение"
        if n.func.attr in GIVES_TO_SERVICE or source.startswith("mezo_memory.write("):
            gives = True
    if not gives:
        return False, "запись службе не отдаёт"
    seen, queue = set(), [(path, tree)]
    while queue:
        file, tree = queue.pop()
        for line, table in _sql_writes(tree, tables):
            where = "" if file == path else f"подключает {os.path.basename(file)}, а там "
            return False, f"{where}строка {line}: пишет в {table or 'таблицу, чьё имя берёт из переменной'}"
        for name in sorted(_modules_of(tree) - seen):
            seen.add(name)
            module = next((os.path.join(d, name) for d in [os.path.dirname(file), *folders] if os.path.isfile(os.path.join(d, name))), None)
            if module is None:
                continue
            loaded, words = _parse(module)
            if loaded is None:
                return False, f"подключает {name}: {words}"
            queue.append((module, loaded))
    return True, "клиент службы"


def _load_guard_wall():
    path = os.path.join(SCRIPTS, "guard-wall.py")
    if not os.path.isfile(path):
        return None
    spec = importlib.util.spec_from_file_location("guard_wall_for_step", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def install_folders(db):
    """Каталоги, где лежат инструменты контура: рабочие скрипты и второй каталог установки, если он назван в файле путей."""
    folders = [SCRIPTS]
    try:
        res = mezo_paths.local_path("prototype_install_dir", mezo_dir=os.path.dirname(os.path.abspath(db)))
        if res.path is not None and os.path.isdir(str(res.path)):
            folders.append(str(res.path))
    except Exception:   # noqa: BLE001 — второй каталог необязателен; без него ищем только среди скриптов
        pass
    return folders


def missing_schema_steps(conn):
    """Шаги схемы пакета, которых нет в журнале этой базы."""
    import schema_step_order
    try:
        done = {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}
    except sqlite3.OperationalError:
        done = set()
    return [s for s in schema_step_order.STEPS if schema_step_order.journal_version(s) not in done]


def own_programs(conn, folders, tables):
    """Программы самого контура (в отпечатках установки пакета их нет, приёмки не в счёт), пишущие в таблицы под отказом."""
    row = conn.execute("SELECT value FROM meta WHERE key='template_files_sha'").fetchone()
    try:
        shipped = {os.path.basename(k) for k in json.loads(row[0])} if row else set()
    except ValueError:
        shipped = set()
    if not shipped:
        return []          # отпечатков нет — своё от поставленного не отличить
    out = []
    for folder in folders:
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".py") or name.startswith("bite-") or name in shipped:
                continue
            tree, _ = _parse(os.path.join(folder, name))
            hit = sorted({t for _, t in _sql_writes(tree, tables) if t}) if tree else []
            if hit:
                out.append(f"{name} ({', '.join(hit)})")
    return out


def check_conditions(db):
    """Список причин отказа включения (пустой — условия выполнены) и список замечаний без отказа."""
    import mezo_wall
    problems, notes = [], []
    gw = _load_guard_wall()
    if gw is None:
        return [f"рядом со скриптами нет guard-wall.py ({SCRIPTS}): службу этого контура судить нечем"], notes
    # (а) служба своего контура: суд с самопроверкой, только <каталог базы>/wall
    outcome, words = gw.judge_service(SCRIPTS, db, deep=True)
    if outcome != "ok":
        problems.append(f"служба контура не годна ({outcome}): {words}")
    # (б) клиенты службы: каждая найденная копия
    folders, tables = install_folders(db), set(mezo_wall.GUARD_TABLES)
    absent = []
    for name in CLIENTS:
        found = [p for p in (os.path.join(d, name) for d in folders) if os.path.isfile(p)]
        if not found:
            if name in REQUIRED:
                problems.append(f"в контуре нет {name}: писать этим путём некому")
            else:
                absent.append(name)
        for p in found:
            good, why = client_verdict(p, folders, tables)
            if not good:
                problems.append(f"{p.replace(os.sep, '/')} — не клиент службы: {why}")
    if absent:
        notes.append(f"в контуре не найдены {', '.join(absent)}: их запись пойдёт, когда они будут поставлены")
    conn = sqlite3.connect(mezo_paths.file_uri(mezo_paths.real_db(db)), uri=True)
    try:
        # (в) шаги схемы
        steps = missing_schema_steps(conn)
        if steps:
            problems.append(f"не применены шаги схемы {', '.join(steps)}: сначала применить их")
        own = own_programs(conn, folders, tables)
    finally:
        conn.close()
    if own:
        notes.append(f"свои программы контура пишут мимо службы, после включения их запись откажет: {', '.join(own)}")
    return problems, notes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="отказ записи в таблицы контура мимо службы")
    ap.add_argument("--db", default=os.path.join(os.path.dirname(SCRIPTS), "mezosync.db"),
                    help="база (по умолчанию — база своего контура)")
    ap.add_argument("--dry-run", action="store_true", help="только сказать, что было бы сделано")
    ap.add_argument("--remove", action="store_true", help="снять отказ (условий не требует)")
    a = ap.parse_args(argv)

    trouble = mezo_paths.astray(a.db)                  # раньше вопроса о файле: при обрыве включения отказа чтения его на прежнем месте нет
    if trouble:
        print(f"⛔ не запустился: {trouble[1]}")
        return 2
    if not os.path.isfile(a.db) or os.path.getsize(a.db) == 0:
        print(f"⛔ не запустился: нет файла базы {a.db}")
        return 2
    try:
        import mezo_wall
    except ImportError as e:
        print(f"⛔ не запустился: нет mezo_wall.py рядом со скриптами ({e})")
        return 2
    if not hasattr(mezo_wall, "guard_state"):
        print("⛔ не запустился: этот mezo_wall.py не знает отказа записи (старый выпуск)")
        return 2
    conn = sqlite3.connect(mezo_paths.real_db(a.db))
    try:
        try:
            state, found, words = mezo_wall.guard_state(conn)
        except sqlite3.DatabaseError as e:
            print(f"⛔ не запустился: {a.db} — не база SQLite или не читается ({e})")
            return 2

        if a.remove:
            if state == "off":
                print("✅ уже снят: триггеров отказа нет, ничего не изменено")
                return 0
            if a.dry_run:
                print(f"✅ холостой прогон: было бы снято триггеров {len(found)}; база не тронута")
                return 0
            mezo_wall.disable_guard(conn)
            after = mezo_wall.guard_state(conn)[0]
            if after != "off":
                print(f"⛔ снятие не сошлось: состояние после — {after}")
                return 1
            print(LOUD_REMOVED)
            return 0

        if state == "on":
            print("✅ уже включён: " + words)
            return 0
        have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = [t for t in mezo_wall.GUARD_TABLES if t not in have]
        if missing:
            print(f"⛔ не запустился: в базе нет таблиц {', '.join(missing)}")
            return 2
        problems, notes = check_conditions(a.db)
        for n in notes:
            print(f"ℹ️ {n}")
        if problems:
            for p in problems:
                print(f"⛔ условие включения не выполнено: {p}")
            print("⛔ включение отказано: условий не выполнено — " + str(len(problems)) + "; в базе не изменено ничего")
            return 1
        if state == "broken":
            print(f"ℹ️ найдено повреждённое состояние ({words}) — снимаю и ставлю заново")
        if state == "previous":
            print(f"ℹ️ {words}; заменяю полным набором")
        if a.dry_run:
            kind = {"broken": "починка повреждённого", "previous": "замена прежнего набора"}.get(state, "новая установка")
            print(f"✅ холостой прогон: условия выполнены; было бы поставлено триггеров {len(mezo_wall.guard_expected())} "
                  f"({kind}); база не тронута")
            return 0
        mezo_wall.enable_guard(conn)
        after, _found, after_words = mezo_wall.guard_state(conn)
        if after != "on":
            print(f"⛔ включение не сошлось: {after_words}")
            return 1
        # слова состояния уже начинаются с «отказ записи мимо службы включён» — второй раз их не повторяем
        print("✅ " + after_words)
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
