#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""guard-dotnet-builds — проверка разбором кода: каждая сборка dotnet, которую Python пакета зовёт сам, меряет память перед собой.

    python vnext/tools/guard-dotnet-builds.py                       # рабочее дерево пакета
    python vnext/tools/guard-dotnet-builds.py --root <каталог>      # другой корень пакета (приёмка гоняет свои опытные деревья)

ПРЕДМЕТ. Сборка службы из исходников (scripts/mezo_wall.py, _build_from_sources) с выпуска 18.12 меряет память перед собой:
check_build_memory() отказывает, если свободной физической памяти или запаса выделения меньше порогов. Но Python пакета
может звать сборку dotnet и сам, мимо mezo_wall.py, — и тогда памяти никто не меряет. Эта проверка находит такие вызовы
разбором кода (модуль ast), до запуска.

ЧТО СУДИТСЯ. Файлы .py дерева пакета, вглубь от корня. Не судятся: каталоги с точкой в начале имени (.git, .github,
.githooks, .venv и любые другие), __pycache__, bin, obj, node_modules, wall-build, local.

ЧТО СЧИТАЕТСЯ ВЫЗОВОМ dotnet. Разбор по AST, не по тексту: строка-подсказка («подними: dotnet run --project …») сборку не
вызывает и находкой не бывает. Вызов — это:
  (а) список или кортеж-литерал, первый элемент которого — строка с именем dotnet или dotnet.exe (можно с путём перед
      именем) ЛИБО имя переменной или атрибута, в котором есть слово dotnet (так в mezo_wall.py: [dotnet, "build", …]);
      str(…) и os.fspath(…) от такого имени и сложение строк, начатое со слова dotnet, — тоже;
  (б) сложение таких литералов: ["dotnet"] + ["build", проект] судится как одна команда;
  (в) строка команды буквами (и f-строка: вставка — элемент, неизвестный буквами), разобранная на слова:
      "dotnet build ….split()", shlex.split("dotnet build …"), первый аргумент subprocess.run / call / check_call /
      check_output / Popen (с shell=True и без: на Windows строка исполняется и без shell), os.system и os.popen.

ЧТО СОБИРАЕТ. Подкоманда — первый элемент после dotnet, записанный буквами и не начатый с «-». Собирают: build, run, test,
publish, pack, msbuild, watch (run, test, publish, pack и watch собирают неявно, перед своим делом). run, test, publish и pack
с ключом --no-build не собирают; ключ считается, только если стоит до «--»: после «--» идут аргументы запускаемой
программы, а не dotnet. Не собирают и не судятся: вызов одними ключами самого dotnet (dotnet --list-sdks,
--info), прямой запуск собранного (["dotnet", str(dll), …] — подкоманда не буквами), прочие подкоманды (restore, new, tool).

ЗАМЕР ПЕРЕД СБОРКОЙ. Собирающий вызов законен, если (1) он лежит в mezo_wall.py — scripts/mezo_wall.py или его паре
vnext/prototype/mezo_wall.py, и обе копии есть и одинаковы (концы строк не в счёт, как у guard-pack-pairs.py); разошлись
копии или одной нет — находка, и освобождение не действует: обе судятся как прочие файлы; либо (2) в той же функции перед
ним по тексту стоит вызов check_build_memory (имя или атрибут: mezo_wall.check_build_memory(), wall.check_build_memory());
у сборки на уровне модуля — вызов на уровне модуля выше по тексту. Вызов во вложенной функции, в другой функции, на
уровне модуля для сборки внутри функции, ниже сборки — не засчитывается.

ГРАНИЦА, названная вслух. Судятся только файлы .py пакета. Каталог .github не судится: CI собирает на своих машинах, и
память у них — не наша забота. Файлы .ps1, .sh, .cmd, .yml, .csproj не судятся вовсе.

ЧЕГО ПРОВЕРКА НЕ ВИДИТ (честно):
  · команду, собранную из строки в переменной: cmd = "dotnet " + verb; subprocess.run(cmd.split()) — строка не литерал;
  · список, собранный по частям: cmd = ["dotnet"]; cmd.append("build") (или +=, extend) — литерал [dotnet] без подкоманды
    не собирает, а дописанное позже не видно;
  · подкоманду из переменной: ["dotnet", verb, …] — не буквами, судится как прямой запуск и пропускается;
  · строку команды в переменной при shell=True или в os.system(переменная);
  · сборку через обёртку: свою функцию run_dotnet("build"), cmd /c "dotnet build", pwsh -c …, msbuild.exe напрямую;
  · исполнится ли замер: вызов check_build_memory в ветви if, которая может не исполниться, или с отказом, проглоченным
    except, засчитывается по порядку текста. Обратная сторона строгости: замер через свою функцию-обёртку
    (def memory(): check_build_memory()) не засчитывается — проверка требует прямой вызов в той же функции.

КОД ВЫХОДА. 0 — находок нет · 1 — находки (файл:строка · что за вызов · чего нет) · 2 — не смогла мерить (нет корня
пакета, нет каталога scripts, файлов .py нет, файл не разбирается или не читается) — словами, чего именно.
Итог — ПЕРВОЙ и ПОСЛЕДНЕЙ строкой вывода.
"""
import argparse
import ast
import os
import shlex
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEMORY_CALL = "check_build_memory"
DOTNET_WORD = "dotnet"
DOTNET_EXE_NAMES = ("dotnet", "dotnet.exe")
BUILDING_VERBS = ("build", "run", "test", "publish", "pack", "msbuild", "watch")
NO_BUILD_VERBS = ("run", "test", "publish", "pack")
NO_BUILD_FLAG = "--no-build"
APP_ARGS_MARK = "--"             # после него в команде dotnet идут аргументы запускаемой программы
WALL_PAIR = ("scripts/mezo_wall.py", "vnext/prototype/mezo_wall.py")
SKIP_DIRS = {"__pycache__", "bin", "obj", "node_modules", "wall-build", "local"}
COMMAND_CALLS = ("run", "call", "check_call", "check_output", "Popen")   # subprocess.*: строка первым аргументом — команда
SHELL_CALLS = ("system", "popen")                                         # os.system, os.popen
WRAPPERS = ("str", "fspath")                                              # str(dotnet), os.fspath(dotnet)
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
UNKNOWN = "\x00"                 # элемент команды не буквами (вставка f-строки, имя, вызов, *args)


class CannotMeasure(Exception):
    """Мерить не удалось: код 2 и слова, чего именно не хватило."""


def say(line):
    print(line)


def call_name(func):
    """Имя вызываемого: run у subprocess.run, check_build_memory у mezo_wall.check_build_memory; иное — пустая строка."""
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def exe_name(text):
    """Имя программы без пути и кавычек, строчными: C:/x/dotnet.exe → dotnet.exe."""
    return text.replace("\\", "/").rsplit("/", 1)[-1].strip().strip("\"'").lower()


def is_dotnet(node):
    """Первый элемент списка-команды — dotnet: строка с именем dotnet / dotnet.exe, имя или атрибут со словом dotnet,
    str()/os.fspath() от них, сложение строк, начатое со слова dotnet."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str) and exe_name(node.value) in DOTNET_EXE_NAMES
    if isinstance(node, ast.Name):
        return DOTNET_WORD in node.id.lower()
    if isinstance(node, ast.Attribute):
        return DOTNET_WORD in node.attr.lower()
    if isinstance(node, ast.Call) and len(node.args) == 1 and call_name(node.func) in WRAPPERS:
        return is_dotnet(node.args[0])
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return is_dotnet(node.left)      # "dotnet" + суффикс
    return False


def is_dotnet_token(token):
    """Первое слово строки команды — dotnet / dotnet.exe (можно с путём)."""
    return UNKNOWN not in token and exe_name(token) in DOTNET_EXE_NAMES


def literal(node):
    """Элемент списка-команды буквами или UNKNOWN."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return UNKNOWN


def sequence_parts(node, used):
    """Список/кортеж-литерал или сложение таких → узлы элементов по порядку (часть не литерал — None: дальше не
    видно). Не последовательность — None. Узлы, вошедшие в сложение, отмечаются в used: судятся один раз, целиком."""
    if isinstance(node, (ast.List, ast.Tuple)):
        used.add(id(node))
        return list(node.elts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = sequence_parts(node.left, used)
        if left is None:
            return None
        used.add(id(node))
        right = sequence_parts(node.right, used)
        return left + (right if right is not None else [None])
    return None


def string_tokens(node):
    """Строка команды буквами → слова (вставка f-строки — UNKNOWN); не строка — None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        text = node.value
    elif isinstance(node, ast.JoinedStr):
        text = "".join(v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else UNKNOWN
                       for v in node.values)
    else:
        return None
    text = text.replace("\\", "/")
    try:
        words = shlex.split(text)
    except ValueError:
        words = text.split()
    return [UNKNOWN if UNKNOWN in w else w for w in words]


def call_command(node):
    """Вызов, исполняющий строку команды или разбирающий её на слова → (форма, слова) либо None."""
    name = call_name(node.func)
    if isinstance(node.func, ast.Attribute) and node.func.attr == "split":
        if isinstance(node.func.value, ast.Name) and node.func.value.id == "shlex":
            source, form = (node.args[0] if node.args else None), "shlex.split(строка)"
        else:
            source, form = node.func.value, "строка.split()"
    elif name in COMMAND_CALLS + SHELL_CALLS:
        given = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg in ("args", "cmd", "command")), None)
        source, form = given, f"строка команды в {name}(…)"
    else:
        return None
    words = string_tokens(source) if source is not None else None
    if not words or not is_dotnet_token(words[0]):
        return None
    return form, words[1:]


def head_kind(head):
    if isinstance(head, ast.Constant):
        return "строка"
    if isinstance(head, ast.BinOp):
        return "сложение строк"
    return "имя с dotnet"


def dotnet_commands(tree):
    """Все вызовы dotnet в файле → [(узел, форма, слова после dotnet)]."""
    found, used = [], set()
    for node in ast.walk(tree):      # обход в ширину: сложение встречается раньше своих частей
        if id(node) in used:
            continue
        parts = sequence_parts(node, used) if isinstance(node, (ast.List, ast.Tuple, ast.BinOp)) else None
        if parts:
            head = parts[0]
            if head is not None and is_dotnet(head):
                form = ("сложение списков" if isinstance(node, ast.BinOp) else "список" if isinstance(node, ast.List)
                        else "кортеж") + ": первый элемент — " + head_kind(head)
                found.append((node, form, [literal(p) if p is not None else UNKNOWN for p in parts[1:]]))
            continue
        if isinstance(node, ast.Call):
            hit = call_command(node)
            if hit:
                found.append((node, hit[0], hit[1]))
    return found


def verb_of(items):
    """Подкоманда dotnet по словам после него → (вид, подкоманда, остальное); вид: verb · unknown · options."""
    for i, item in enumerate(items):
        if item == UNKNOWN:
            return "unknown", None, items[i + 1:]
        if item.startswith("-"):
            continue                 # ключ самого dotnet (--list-sdks, --info, -d): подкоманды ещё нет
        return "verb", item.lower(), items[i + 1:]
    return "options", None, []


def building_verb(items):
    """Собирает ли команда dotnet с этими словами → подкоманда-сборка или None."""
    kind, verb, rest = verb_of(items)
    if kind != "verb":
        return None                  # одни ключи dotnet (--list-sdks) или подкоманда не буквами (str(dll))
    if verb not in BUILDING_VERBS:
        return None                  # прямой запуск app.dll, restore, new, tool …
    own = rest[:rest.index(APP_ARGS_MARK)] if APP_ARGS_MARK in rest else rest    # слова самой команды dotnet
    if verb in NO_BUILD_VERBS and NO_BUILD_FLAG in own:
        return None                  # dotnet run --no-build: запуск собранного раньше, сборки нет
    return verb


def position(node):
    return node.lineno, node.col_offset


def scope_of(node, parents):
    """Ближайшая область исполнения узла: функция, lambda, класс или модуль."""
    cur = parents.get(id(node))
    while cur is not None and not isinstance(cur, SCOPES + (ast.Module,)):
        cur = parents.get(id(cur))
    return cur


def scope_calls(scope):
    """Вызовы check_build_memory, исполняемые в самой области: без вложенных def, lambda и class."""
    calls, stack = [], list(ast.iter_child_nodes(scope))
    while stack:
        n = stack.pop()
        if isinstance(n, SCOPES):
            continue
        if isinstance(n, ast.Call) and call_name(n.func) == MEMORY_CALL:
            calls.append(n)
        stack.extend(ast.iter_child_nodes(n))
    return calls


def scope_title(scope):
    if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return f"в функции «{scope.name}»"
    if isinstance(scope, ast.ClassDef):
        return f"в теле класса «{scope.name}»"
    if isinstance(scope, ast.Lambda):
        return "в lambda"
    return "на уровне модуля"


def snippet(text, node):
    seg = ast.get_source_segment(text, node) or ""
    seg = " ".join(seg.split())
    return seg if len(seg) <= 90 else seg[:87] + "…"


def wall_pair(root):
    """Освобождение mezo_wall.py → (освобождённые пути, находка или None). Держится, только пока обе копии есть и
    одинаковы; концы строк не в счёт (на Windows git кладёт текст на диск с CRLF)."""
    paths = [root / p for p in WALL_PAIR]
    present = [p.is_file() for p in paths]
    if not any(present):
        return set(), None
    if not all(present):
        have = [p for p, ok in zip(WALL_PAIR, present) if ok]
        return set(), (f"{have[0]}: пары нет ({[p for p in WALL_PAIR if p not in have][0]} отсутствует) — освобождение "
                       f"mezo_wall.py не действует, файл судится как прочие")
    left, right = (p.read_bytes().replace(b"\r\n", b"\n") for p in paths)
    if left != right:
        return set(), (f"{WALL_PAIR[0]} и {WALL_PAIR[1]}: копии разошлись — освобождение mezo_wall.py не действует, "
                       f"обе судятся как прочие файлы; сведи копии (guard-pack-pairs.py назовёт различие)")
    return set(WALL_PAIR), None


def py_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name.endswith(".py"):
                yield Path(dirpath) / name


def judge_file(root, path, exempt):
    """(находки, вызовов dotnet, сборок с замером, сборок в mezo_wall.py, строки о сборках с замером)."""
    rel = path.relative_to(root).as_posix()
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise CannotMeasure(f"{rel}: файл не читается как UTF-8 ({e.__class__.__name__}) — судить его нельзя") from e
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text, filename=rel)
    except SyntaxError as e:
        raise CannotMeasure(f"{rel}: файл не разбирается (SyntaxError, строка {e.lineno}) — судить его нельзя") from e
    findings, ok_lines, n_ok, n_exempt = [], [], 0, 0
    commands = dotnet_commands(tree)
    if not commands:
        return findings, 0, 0, 0, ok_lines
    parents = {id(child): parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    for node, form, items in commands:
        verb = building_verb(items)
        if verb is None:
            continue
        what = f"dotnet {verb}" + (" без --no-build" if verb in NO_BUILD_VERBS else "")
        where = f"{rel}:{node.lineno}"
        if rel in exempt:
            n_exempt += 1
            ok_lines.append(f"{where} · {what} · в mezo_wall.py (пара одинакова)")
            continue
        scope = scope_of(node, parents)
        calls = scope_calls(scope)
        before = [c for c in calls if position(c) < position(node)]
        if before:
            n_ok += 1
            ok_lines.append(f"{where} · {what} · замер check_build_memory выше, строка {max(position(c) for c in before)[0]}")
            continue
        after = [c for c in calls if position(c) >= position(node)]
        why = (f"вызов check_build_memory {scope_title(scope)} стоит НИЖЕ (строка {after[0].lineno}), а не перед сборкой"
               if after else f"перед ним {scope_title(scope)} нет вызова check_build_memory")
        findings.append(f"{where} · {what} · {form}: {snippet(text, node)} · {why}")
    return findings, len(commands), n_ok, n_exempt, ok_lines


def judge(root):
    """(находки, файлов, вызовов dotnet, сборок с замером, сборок в mezo_wall.py, строки о сборках с замером)."""
    exempt, pair_finding = wall_pair(root)
    findings = [pair_finding] if pair_finding else []
    files = list(py_files(root))
    if not files:
        raise CannotMeasure(f"в {root.as_posix()} нет ни одного файла .py — судить нечего")
    n_calls = n_ok = n_exempt = 0
    ok_lines = []
    for path in files:
        f, calls, ok, ex, lines = judge_file(root, path, exempt)
        findings += f
        n_calls += calls
        n_ok += ok
        n_exempt += ex
        ok_lines += lines
    return findings, len(files), n_calls, n_ok, n_exempt, ok_lines


def main(argv=None):
    ap = argparse.ArgumentParser(description="Проверка разбором кода: каждая сборка dotnet из Python пакета меряет память "
                                             "перед собой (check_build_memory) или лежит в mezo_wall.py",
                                 epilog="Код выхода: 0 — находок нет; 1 — есть находки; 2 — не смогла мерить.")
    ap.add_argument("--root", default=str(HERE.parent.parent), help="корень пакета (по умолчанию — каталог выше vnext/tools)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    root = Path(a.root).resolve()
    if not root.is_dir():
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: корня пакета нет — {root.as_posix()}")
        return 2
    if not (root / "scripts").is_dir():
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {root.as_posix()} нет каталога scripts — это не корень пакета")
        return 2
    try:
        findings, n_files, n_calls, n_ok, n_exempt, ok_lines = judge(root)
    except CannotMeasure as e:
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}")
        return 2
    except (OSError, RecursionError) as e:
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e.__class__.__name__}: {e}")
        return 2
    counts = (f"файлов .py {n_files}, списков, кортежей и строк команды с dotnet первым {n_calls}, из них собирают: "
              f"с замером перед собой {n_ok}, в mezo_wall.py {n_exempt}")
    summary = (f"✅ сборки dotnet из Python пакета меряют память перед собой: {counts}, находок нет" if not findings
               else f"❌ сборки dotnet из Python пакета: находок {len(findings)} ({counts})")
    say(summary)
    for line in ok_lines:
        say(f"   ✓ {line}")
    for f in findings:
        say(f"   · {f}")
    say(summary)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
