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
}
SCHEMA_STEP = re.compile(r"\d{8}-")                    # шаг схемы: указатель он узнаёт сам и называет команду (schema_journal.py)
# Старые черновики: в работе контура не участвуют, поэтому включению отказа чтения не мешают — просто получат его
DRAFTS = {"feed", "feed-index", "phoenix-vnext", "write-message-vnext", "phoenix-machine-layer", "cursor-advance",
          "migrate-addressee", "migrate-addressee-vnext", "fix-phoenix-slashes"}


def python_opens(tree):
    """Номера строк, где код открывает базу."""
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

    lines, called = [], set()
    for n in nodes:
        if isinstance(n, ast.Call) and is_opener(n.func):
            called.add(id(n.func))
            target = n.args[0] if n.args else next((k.value for k in n.keywords if k.arg in ("database", "db")), None)
            if not (isinstance(target, ast.Constant) and target.value == MEMORY):
                lines.append(n.lineno)
    for n in nodes:                                    # функция открытия отдана дальше; имя класса Connection — обычная пометка типа
        if isinstance(n, (ast.Name, ast.Attribute)) and isinstance(n.ctx, ast.Load) and is_opener(n) \
                and id(n) not in called | aliased and "Connection" not in (getattr(n, "id", ""), getattr(n, "attr", "")):
            lines.append(n.lineno)
    return sorted(lines)


def keeps_old_address(name, text):
    """Номера строк, где программа открывает базу контура по прежнему адресу. Пусто — не открывает вовсе, открывает другой файл,
    берёт путь у mezo_paths.real_db или это шаг схемы."""
    named = name.removesuffix(".py") in OTHER_FILES or SCHEMA_STEP.match(name) or "real_db" in text
    return [] if named else python_opens(ast.parse(text))
