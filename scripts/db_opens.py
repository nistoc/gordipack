# -*- coding: utf-8 -*-
"""db_opens — где программа сама открывает файл базы: разбор кода Python, а не поиск слов.

Один разбор на двоих. Проверка пакета vnext/tools/guard-wall-readers.py держит по нему перечень программ, которые открывают базу мимо
службы; команда контура read-guard.py по нему же решает, можно ли включить отказ чтения: программа, которая открывает файл по прежнему
адресу, после включения остановилась бы. Что считается местом открытия и чего разбор не видит — в шапке той проверки.
"""
import ast
import re

MODULES = {"sqlite3", "sqlite3.dbapi2", "dryrun"}      # модули, чей connect открывает файл базы
OPENERS = {"connect", "Connection"}
MEMORY = ":memory:"
REAL = {"real_db", "_real_db"}                         # mezo_paths.real_db: где лежит сама база

# Программы здесь названы без «.py»: имя файла в кавычках установщик принял бы за вызов и положил бы программу контуру.
# Открывают сами, но не базу контура: отказ чтения их не касается
_OWN = "своя подставная база самопроверки"
OTHER_FILES = {
    "dryrun": "открывает то, что ему назвали: путь даёт вызывающая программа",
    "guard-all": "ищет рядом с базой посторонние пустые файлы баз",
    "guard-phoenix-time": _OWN,
    "guard-role-standard": _OWN,
    "guard-section-lag": _OWN,
    "guard-stale-commands": _OWN,
    "guard-seed-rules": "временная база, в которую разбирается посев правил",
    "init-group": "собирает новый контур: отказ чтения в нём выключен",
    "init-group-vnext": "собирает новую базу",
    "rules-from-pack": "открывает базу правил пакета",
    "scratch-folders": "открывает файлы баз в черновых папках: ищет копии",
    "build-pack-rules-db": "строит базу правил пакета",
    "read-guard": "переносит сам файл базы и ставит указатель",
}
# То же для одного места: программа → «функция: путь в вызове». Остальные места программы судятся
_STAND, _COPY = "подставная база стенда", "копия базы"
OTHER_PLACES = {
    "backup-db": {"restore_and_check: str(verify_db)": "временная база: в неё разворачивается готовая выгрузка"},
    "clean-words": {"copy_base: path": _COPY, "make_backup: str(out)": _COPY, "alone: plans_dir(a.base) / 'plan.lock'": "файл-замок плана"},
    "mezo_paths": {"is_pointer: file_uri(path) + '&immutable=1'": "спрашивает, указатель ли на прежнем месте"},
    "mezo_stand": {"strip_wall_guard: str(db)": _STAND, "arm_wall_guard: str(db)": _STAND, "seed_roles: str(db)": _STAND,
                   "snapshot_db: str(dst)": _STAND, "empty_db: str(dst)": _STAND, "traces_counter_cases: str(judge_db)": _STAND},
    "schema_journal": {"precheck: file_path": "указатель по этому адресу отвергнут строкой выше"},
    "sandbox-bootstrap": {"snapshot: str(dest)": _COPY, "verify: mezo_paths.file_uri(dest)": _COPY},
    "bootstrap": {"snapshot: str(dest)": _COPY, "verify: mezo_paths.file_uri(dest)": _COPY, "apply_migrations: str(dest)": _COPY},
}
SCHEMA_STEP = re.compile(r"\d{8}-")                    # шаг схемы: указатель он узнаёт сам и называет команду (schema_journal.py)
# Старые черновики: пакет их больше не присылает, но в контуре они могли остаться от прежней версии — файлов обновление не удаляет.
# В работе контура не участвуют, поэтому включению отказа чтения не мешают — просто получат его
DRAFTS = {"feed", "feed-index", "phoenix-vnext", "write-message-vnext", "phoenix-machine-layer", "cursor-advance",
          "migrate-addressee", "migrate-addressee-vnext", "fix-phoenix-slashes"}


def python_opens(tree):
    """Номера строк, где код открывает базу."""
    return sorted(line for line, _path in _opens(tree))


def _opens(tree):
    """[(номер строки, выражение с путём)]; выражения нет — функция открытия отдана дальше."""
    nodes = list(ast.walk(tree))
    modules, functions, bindings = {"sqlite3", "dryrun"}, set(), []
    for n in nodes:
        if isinstance(n, ast.Import):
            modules |= {a.asname for a in n.names if a.asname and a.name in MODULES}
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                if n.module in MODULES and a.name in OPENERS:
                    functions.add(a.asname or a.name)
                elif n.module in MODULES and a.name == "*":
                    functions |= OPENERS
                elif a.name in ("sqlite3", "dryrun", "dbapi2"):
                    modules.add(a.asname or a.name)
        elif isinstance(n, ast.Assign):
            bindings += [(t.id, n.value) for t in n.targets if isinstance(t, ast.Name)]
        elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and isinstance(n.target, ast.Name):
            bindings.append((n.target.id, n.value))

    def is_module(e):
        return (isinstance(e, ast.Name) and e.id in modules) or (isinstance(e, ast.Attribute) and e.attr in ("sqlite3", "dryrun", "dbapi2"))

    def is_opener(e):
        return (isinstance(e, ast.Name) and e.id in functions) or (isinstance(e, ast.Attribute) and e.attr in OPENERS and is_module(e.value))

    aliased, grown = set(), True
    while grown:                                       # псевдоним псевдонима: круг, пока находятся новые имена
        grown = False
        for name, value in bindings:
            for known, fits in ((functions, is_opener), (modules, is_module)):
                if value is not None and fits(value):
                    aliased.add(id(value))
                    grown |= name not in known
                    known.add(name)

    places, called = [], set()
    for n in nodes:
        if isinstance(n, ast.Call) and is_opener(n.func):
            called.add(id(n.func))
            target = n.args[0] if n.args else next((k.value for k in n.keywords if k.arg in ("database", "db")), None)
            if not (isinstance(target, ast.Constant) and target.value == MEMORY):
                places.append((n.lineno, target))
    for n in nodes:                                    # функция открытия отдана дальше; имя класса Connection — обычная пометка типа
        if isinstance(n, (ast.Name, ast.Attribute)) and isinstance(n.ctx, ast.Load) and is_opener(n) \
                and id(n) not in called | aliased and "Connection" not in (getattr(n, "id", ""), getattr(n, "attr", "")):
            places.append((n.lineno, None))
    return places


def keeps_old_address(name, text):
    """Номера строк, где программа открывает базу контура по прежнему адресу. Пусто — не открывает вовсе, открывает другой файл,
    путь в вызове получен от mezo_paths.real_db или это шаг схемы. Судится каждое место открытия, а не слово в тексте программы."""
    stem = name.removesuffix(".py")
    if stem in OTHER_FILES or SCHEMA_STEP.match(name):
        return []
    tree = ast.parse(text)
    comes_from_real_db, function_at = _origins(tree)
    return sorted(line for line, path in _opens(tree) if not (path is not None and (
        comes_from_real_db(path, line)
        or f"{getattr(function_at(line), 'name', None)}: {ast.unparse(path)}" in OTHER_PLACES.get(stem, ()))))


def _origins(tree):
    """(вопрос «путь получен от real_db?» о выражении в строке, вопрос «какая функция вокруг строки?»). Имя прослеживается до последнего
    присваивания выше по той же функции, параметр — до всех вызовов функции в этом файле."""
    nodes = list(ast.walk(tree))
    functions = [n for n in nodes if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    calls = [n for n in nodes if isinstance(n, ast.Call)]
    bound = []                                         # (имя, выражение, строка)
    for n in nodes:
        for target in n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AnnAssign, ast.NamedExpr)) else []:
            several = isinstance(target, ast.Tuple) and isinstance(n.value, ast.Tuple) and len(target.elts) == len(n.value.elts)
            for one, value in zip(target.elts, n.value.elts) if several else [(target, n.value)]:
                if value is not None:
                    bound.append((ast.unparse(one), value, n.lineno))

    def function_at(line):
        return max((f for f in functions if f.lineno <= line <= f.end_lineno), key=lambda f: f.lineno, default=None)

    def called_name(call):
        return getattr(call.func, "attr", getattr(call.func, "id", None))

    def passed(function, name):
        """Что передают в параметр name все вызовы функции; не передали хоть раз — None среди значений."""
        names = [a.arg for a in function.args.posonlyargs + function.args.args]
        for call in calls:
            if called_name(call) == function.name:
                by_name = next((k.value for k in call.keywords if k.arg == name), None)
                at = names.index(name) if name in names else len(call.args)
                yield (call.args[at] if at < len(call.args) else by_name), call.lineno

    def comes(expression, line, seen=()):
        if expression is None or (id(expression), line) in seen:
            return False
        seen = (*seen, (id(expression), line))
        inside = function_at(line)
        for n in ast.walk(expression):
            if isinstance(n, ast.Call) and called_name(n) in REAL:
                return True
            if not isinstance(n, (ast.Name, ast.Attribute)):
                continue
            name = ast.unparse(n)
            here = [(value, at) for one, value, at in bound if one == name and at < line and function_at(at) is inside]
            if here:
                value, at = max(here, key=lambda x: x[1])
                if comes(value, at, seen):
                    return True
            elif inside and name in [a.arg for a in inside.args.posonlyargs + inside.args.args + inside.args.kwonlyargs]:
                given = list(passed(inside, name))
                if given and all(comes(value, at, seen) for value, at in given):
                    return True
            elif inside and any(comes(value, at, seen) for one, value, at in bound if one == name and function_at(at) is None):
                return True
        return False

    return comes, function_at
