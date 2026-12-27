#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""guard-wall-readers — проверка по тексту: каждая программа пакета, которая открывает базу сама, названа в перечне поимённо.

    python vnext/tools/guard-wall-readers.py                       # рабочее дерево пакета
    python vnext/tools/guard-wall-readers.py --root <каталог>      # другой корень пакета (приёмка гоняет образцы)

ПРЕДМЕТ. Файл базы контура (.mezosync/mezosync.db) должна открывать только служба, а программы — спрашивать её через клиент
scripts/mezo_read.py. Перенос идёт по частям, и пока он идёт, проверка держит число: новая программа, которая открывает базу
сама, в CI не проходит, а перенесённую велят вычеркнуть. Итоговая строка называет, сколько ещё не перенесено.

ЧТО СЧИТАЕТСЯ МЕСТОМ ОТКРЫТИЯ (файлы читаются разбором кода, а не поиском слов: комментарии и строки не в счёт):
  · в .py — вызов sqlite3.connect или sqlite3.Connection под любым именем: import sqlite3 as X · from sqlite3 import connect
    [as Y] · присвоенный псевдоним f = sqlite3.connect. dryrun.connect — тоже: scripts/dryrun.py открывает базу и отдаёт
    соединение. Функция открытия, отданная дальше без вызова (partial, аргумент, поле), — одно место: кто её позовёт, не видно;
  · в .cs — new SqliteConnection(…).
  НЕ место: открытие ":memory:" буквами — это база в памяти, не файл контура; mezo_read.connect — чтение через службу;
  connect у любого другого объекта (сетевое соединение).

ГДЕ. Каталоги scripts, vnext, plugins, hooks, src, templates, rules, schema. Не судятся:
  · scripts/migrations — шаги схемы: они меняют саму базу, пока служба остановлена или ещё не обновлена;
  · приёмки bite-*.py, каталоги tests и acceptance, помощник mezo_stand.py — работают с подставными базами;
  · vnext/service — сама служба.

ПЕРЕЧЕНЬ vnext/tools/wall-readers.txt: «путь · вид · мест N», для видов «остаётся» и «снять» ещё « · причина»; виды — в его шапке.
НАХОДКИ: файл открывает базу, а строки нет · мест больше, чем в строке · мест меньше или ни одного (перечень отстал) · файла нет
  или он не судится · файл назван дважды · вид неизвестен · у «остаётся» или «снять» нет причины.

ГРАНИЦА. Не видны: имя из переменной (getattr(sqlite3, …), importlib.import_module), код внутри строки (python -c «…»), запуск
внешней программы sqlite3, другая библиотека SQLite, программы на прочих языках. Какую базу открывают, проверка не знает:
считается любая, кроме ":memory:" буквами. Области видимости имён не различаются — лишнее место возможно, пропущенное нет. Файл,
который читает переданным ему соединением и сам базу не открывает, в перечень не входит. Открытия во время работы считает
соседняя программа count-db-opens.py.

КОД ВЫХОДА. 0 — находок нет · 1 — есть находки · 2 — проверить не удалось (нет перечня или дерева, строка перечня не читается,
файл не разобран) — словами, чего именно. Итог — ПЕРВОЙ и ПОСЛЕДНЕЙ строкой вывода.
"""
import argparse
import ast
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIST_NAME = "wall-readers.txt"
SKIP_DIRS = {"wall-build", "bin", "obj", "local", "__pycache__", ".git"}
TOP_DIRS = ("scripts", "vnext", "plugins", "hooks", "src", "templates", "rules", "schema")
MOVE, STAYS, DROP = "перенести", "остаётся", "снять"
KINDS = (MOVE, STAYS, DROP)
MODULES = {"sqlite3", "sqlite3.dbapi2", "dryrun"}      # модули, чей connect открывает файл базы
OPENERS = {"connect", "Connection"}
MEMORY = ":memory:"
# в C# комментарии и строки убираются до поиска; порядок веток важен: строка раньше комментария («http://…» — не комментарий)
CS_TEXT = re.compile(r'"""[\s\S]*?"""|@"(?:""|[^"])*"|"(?:\\.|[^"\\\n])*"|' r"'(?:\\.|[^'\\\n])*'" r"|//[^\n]*|/\*[\s\S]*?\*/")
CS_OPEN = re.compile(r"\bnew\s+(?:\w+\.)*SqliteConnection\s*\(|\bSqliteConnection\??\s+\w+\s*=\s*new\s*\(")


def is_judged(relpath):
    parts = Path(relpath).parts
    return not (relpath.startswith(("scripts/migrations/", "vnext/service/")) or parts[-1].startswith("bite-")
                or parts[-1] == "mezo_stand.py" or {"tests", "acceptance"} & set(parts[:-1]))


def judged_files(root):
    for top in TOP_DIRS:
        for p in sorted((root / top).rglob("*")):
            relpath = p.relative_to(root)
            if p.suffix in (".py", ".cs") and p.is_file() and not set(relpath.parts) & SKIP_DIRS and is_judged(relpath.as_posix()):
                yield relpath.as_posix(), p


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


def file_opens(path):
    """Номера строк с открытием базы. Файл не разобран — ValueError."""
    try:
        text = path.read_text(encoding="utf-8-sig")
        if path.suffix == ".py":
            return python_opens(ast.parse(text))
    except (SyntaxError, ValueError) as e:
        raise ValueError(f"{path.as_posix()}: файл не разобран ({e.__class__.__name__})") from e
    code = CS_TEXT.sub(lambda m: " " + "\n" * m.group(0).count("\n"), text)
    return [code.count("\n", 0, m.start()) + 1 for m in CS_OPEN.finditer(code)]


def read_list(path):
    """[(путь, вид, мест, причина, номер строки)]; пустые строки и строки с «#» пропускаются."""
    items = []
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = [x.strip() for x in raw.split("·", 3)]
        places = re.fullmatch(r"мест (\d+)", parts[2]) if len(parts) > 2 else None
        if not places:
            raise ValueError(f"{path.name}:{n}: строка не вида «путь · вид · мест N»: {raw!r}")
        items.append((parts[0], parts[1], int(places.group(1)), parts[3] if len(parts) > 3 else "", n))
    return items


def judge(root, items):
    """(находки, остаток словами). ValueError — проверить не удалось (код 2)."""
    opens = {relpath: file_opens(p) for relpath, p in judged_files(root)}
    if not opens:
        raise ValueError(f"в {root.as_posix()} нет ни одного судимого файла .py или .cs — это не дерево пакета")
    findings, named = [], {}
    for relpath, kind, places, reason, n in items:
        where = f"{LIST_NAME}:{n}: {relpath}"
        if relpath in named:
            findings.append(f"{where} — повтор: файл уже назван строкой {named[relpath][1]}")
            continue
        named[relpath] = (kind, n)
        if kind not in KINDS:
            findings.append(f"{where} — вид неизвестен: «{kind}»; есть {' · '.join(KINDS)}")
        elif kind != MOVE and not reason:
            findings.append(f"{where} — у вида «{kind}» нет причины: допиши её четвёртым полем")
        if not (root / relpath).is_file():
            findings.append(f"{where} — файла нет: вычеркни строку")
            continue
        if relpath not in opens:
            findings.append(f"{where} — файл не судится (приёмка, шаг схемы, служба или чужой каталог): вычеркни строку")
            continue
        found = opens[relpath]
        at = f"строки файла {', '.join(map(str, found))}"
        if len(found) > places:
            findings.append(f"{where} — мест открытия базы стало больше: в перечне {places}, в файле {len(found)} ({at}). Читай через "
                            f"клиент службы scripts/mezo_read.py, а не открывай сам")
        elif not found:
            findings.append(f"{where} — перечень отстал: файл базу больше не открывает, вычеркни строку")
        elif len(found) < places:
            findings.append(f"{where} — перечень отстал: в перечне мест {places}, в файле {len(found)} ({at}). Поправь число")
    for relpath, found in opens.items():
        if found and relpath not in named:
            findings.append(f"{relpath} открывает базу сам (мест {len(found)}, строки файла {', '.join(map(str, found))}), а в перечне его "
                            f"нет: читай через клиент службы scripts/mezo_read.py; если открывать он вправе — впиши в {LIST_NAME} "
                            f"строку вида «{STAYS}» с причиной")
    places_of = {k: [len(opens[r]) for r, (kind, _n) in named.items() if kind == k and opens.get(r)] for k in KINDS}
    left = (f"ещё не перенесено: файлов {len(places_of[MOVE])}, мест открытия {sum(places_of[MOVE])}; "
            f"остаётся по праву {len(places_of[STAYS])}; снять {len(places_of[DROP])}")
    return findings, left


def main(argv=None):
    ap = argparse.ArgumentParser(description="Проверка по тексту: программы пакета, которые открывают базу сами, названы в перечне "
                                             "wall-readers.txt",
                                 epilog="Код выхода: 0 — находок нет; 1 — есть находки; 2 — проверить не удалось.")
    ap.add_argument("--root", default=str(HERE.parent.parent), help="корень пакета (по умолчанию — каталог выше vnext/tools)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    root = Path(a.root).resolve()
    list_path = root / "vnext" / "tools" / LIST_NAME
    try:
        findings, left = judge(root, read_list(list_path))
    except (ValueError, OSError) as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e.__class__.__name__}: {e}")
        return 2
    summary = f"🔴 базу открывают мимо службы: находок {len(findings)} · {left}" if findings else f"✅ кто открывает базу сам, назван · {left}"
    print(summary)
    for f in findings:
        print(f"   · {f}")
    print(summary)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
