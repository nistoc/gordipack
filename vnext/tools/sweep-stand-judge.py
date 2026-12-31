# -*- coding: utf-8 -*-
"""Перебор поломок в разборе текста программы vnext/tools/check-stand.py против случаев её приёмки bite-check-stand.py.

Меняет по одному месту в функциях разбора и в конце try_break — там, где по двум выводам решается исход, — и гонит случаи --break
до первого провала. «НЕ ЗАМЕЧЕНА» — случая нет либо место равносильно: читать глазами.
Вызов: python -X utf8 sweep-stand-judge.py <каталог дерева пакета> [потоков = 4] [--list] [--part i/n] [--text]
--text — только случаи-таблицы, без копий стенда: секунды вместо минут; оставшееся судят случаи --break.
--rest — всё, кроме разбора текста: суд о дереве, службе, контуре и среде, команды, копия, прогон. Сверх обычных видов поломок меняет вызов
на почти такой же: samefile → сличение написаний, resolve() → как есть, is_file → exists; убирает строку-вызов, пару словаря, имя перечня,
именованный аргумент, слово команды git, проход цикла. Те же виды стоят в конце списка и у разбора текста.
--plain — простые строки всей программы: присвоенное и возвращённое значение → None, True ↔ False, raise → ничего, вызов своей функции
от одного слова → само слово, .replace(…) → как есть, слово в строке-постоянной без первой буквы.
Поломка здесь может расширить удаление, поэтому --rest и --plain исполняются только на GitHub.
TEMP — короткая папка вне контуров, как у самой приёмки."""
import ast, importlib.util, itertools, os, sys, tempfile, threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
if os.name == "posix":       # поломка с бесконечным накоплением съедала память машины GitHub, и та гасила весь прогон
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
WORDS = [a for a in sys.argv[1:] if not a.startswith("--")]
PART = next((sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--part"), "1/1")
WORDS = [w for w in WORDS if w != PART]
TREE = Path(WORDS[0] if WORDS else Path(__file__).resolve().parents[2]).resolve()
THREADS = int(WORDS[1]) if len(WORDS) > 1 else 4
FILE = TREE / "vnext" / "tools" / "check-stand.py"
SOURCE = FILE.read_bytes().decode("utf-8").replace("\r\n", "\n")
FUNCTIONS = ("literal_spans", "is_expected_text", "touched_samples", "outcome", "fell_itself", "plain_line", "failed_cases", "differences")
NAMES = ("FAILED_LINE", "NOT_FAILED", "OWN_BREAK", "SHORTEST_SAMPLE", "SHOWN_LINES")
REST, PLAIN = "--rest" in sys.argv, "--plain" in sys.argv


def module(name: str, path: Path, argv: list):
    kept, sys.argv = sys.argv, argv
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        made = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(made)
        return made
    finally:
        sys.argv = kept


near = module("sweep_hook", Path(__file__).with_name("sweep-hook-judge.py"), ["x", str(TREE), "pipe_output"])


def twins(tree: ast.Module):
    """Вызов → почти такой же; строка-вызов, пара словаря, имя перечня → нет их."""
    def put(n, text):
        new = ast.parse(text, mode="eval").body
        return lambda: (setattr(n, "__class__", type(new)), n.__dict__.clear(), n.__dict__.update({**new.__dict__, "lineno": 1, "col_offset": 0}))
    types = {id(x) for n in ast.walk(tree) for part in (getattr(n, "returns", None), getattr(n, "annotation", None)) if part for x in ast.walk(part)}
    for n in ast.walk(tree):          # в подписях типов менять нечего: их никто не исполняет
        if id(n) in types:
            continue
        at = getattr(n, "lineno", 0)
        if isinstance(n, ast.Call):
            name, args = ast.unparse(n.func), [ast.unparse(a) for a in n.args]
            if name == "os.path.samefile":
                yield at, "samefile → normpath", put(n, f"os.path.normpath(str({args[0]})) == os.path.normpath(str({args[1]}))")
                yield at, "samefile → normcase", put(n, f"os.path.normcase(os.path.abspath({args[0]})) == os.path.normcase(os.path.abspath({args[1]}))")
            elif isinstance(n.func, ast.Attribute) and n.func.attr in ("resolve", "strip", "casefold", "lower", "as_posix") and not args:
                yield at, f"{ast.unparse(n)[:80]} → без {n.func.attr}()", put(n, ast.unparse(n.func.value))
            elif isinstance(n.func, ast.Attribute) and n.func.attr in ("is_file", "is_dir") and not args:
                yield at, f"{ast.unparse(n)[:80]} → exists()", put(n, ast.unparse(n.func.value) + ".exists()")
            elif isinstance(n.func, ast.Attribute) and n.func.attr == "rglob":
                yield at, "rglob → glob", put(n, f"{ast.unparse(n.func.value)}.glob({args[0]})")
            elif name in ("sorted", "shlex.quote", "at") and len(args) == 1:
                yield at, f"{ast.unparse(n)[:80]} → без {name}", put(n, args[0] if name != "at" else f"{args[0]}.as_posix()")
        elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
            yield at, f"строки нет: {ast.unparse(n)[:120]}", put(n.value, "None")
        elif isinstance(n, ast.Dict) and len(n.values) > 1:
            for i, key in enumerate(n.keys):
                yield at, f"пары нет: {ast.unparse(key) if key else '**' + ast.unparse(n.values[i])}", (lambda n=n, i=i: (n.keys.pop(i), n.values.pop(i)))
        elif isinstance(n, (ast.Tuple, ast.List)) and isinstance(n.ctx, ast.Load) and len(n.elts) > 1 and all(isinstance(e, (ast.Name, ast.Constant)) for e in n.elts):
            for i, part in enumerate(n.elts):
                yield at, f"перечень без {ast.unparse(part)}", (lambda n=n, i=i: n.elts.pop(i))


def less(tree: ast.Module):
    """Вызов без одного именованного аргумента (cwd, env, errors…); команда без одного слова; строка цикла — ни разу."""
    def drop(items, i):
        return lambda: items.__delitem__(i)
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            name = ast.unparse(n.func)
            for i, key in enumerate(n.keywords):
                if key.arg:
                    yield n.lineno, f"{name}: без {key.arg}={ast.unparse(key.value)[:60]}", drop(n.keywords, i)
            if name in ("git", "tree_git"):
                for i, word in enumerate(n.args):
                    if isinstance(word, ast.Constant):
                        yield n.lineno, f"{name}: без слова {word.value}", drop(n.args, i)
        elif isinstance(n, ast.List) and n.elts and isinstance(n.elts[0], ast.Constant) and n.elts[0].value == "git":
            for i, word in enumerate(n.elts[1:], 1):
                yield n.lineno, f"команда без {ast.unparse(word)[:60]}", drop(n.elts, i)
        elif isinstance(n, ast.For):
            yield n.lineno, f"цикл ни разу: {ast.unparse(n.iter)[:80]}", lambda n=n: setattr(n, "iter", ast.copy_location(ast.Tuple([], ast.Load()), n.iter))


def simple(tree: ast.Module):
    """Простые строки: значение присвоения и возврата, True и False, raise, своя функция от одного слова, .replace(…), строка-постоянная."""
    own = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}

    def none(n):
        many = len(n.targets[0].elts) if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Tuple) else 0
        return lambda: setattr(n, "value", ast.Tuple([ast.Constant(None) for _ in range(many)], ast.Load()) if many else ast.Constant(None))

    def instead(n, new):
        return lambda: (setattr(n, "__class__", type(new)), n.__dict__.update({**new.__dict__, "lineno": 1, "col_offset": 0}))
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) or isinstance(n, ast.Return) and n.value and ast.unparse(n.value) != "None":
            yield n.lineno, f"{ast.unparse(n)[:90]} → None", none(n)
        elif isinstance(n, ast.Raise):
            yield n.lineno, f"{ast.unparse(n)[:90]} → ничего", instead(n, ast.Pass())
        elif isinstance(n, ast.Constant) and isinstance(n.value, bool):
            yield n.lineno, f"{n.value} → {not n.value}", (lambda n=n: setattr(n, "value", not n.value))
        elif isinstance(n, ast.Call) and len(n.args) == 1 and not n.keywords and isinstance(n.func, ast.Name) and n.func.id in own:
            yield n.lineno, f"{ast.unparse(n)[:80]} → без {n.func.id}", instead(n, n.args[0])
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "replace" and len(n.args) == 2:
            yield n.lineno, f"{ast.unparse(n)[:80]} → без replace", instead(n, n.func.value)
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str) and n.value.value:
            yield n.lineno, f"{ast.unparse(n)[:80]}: без первой буквы", (lambda n=n: setattr(n.value, "value", n.value.value[1:]))


def places(tree: ast.Module) -> list:
    if PLAIN:
        start = next(n.lineno for n in tree.body if isinstance(n, ast.Expr) and "dont_write" in ast.unparse(n) or isinstance(n, ast.Assign))
        return [x for x in simple(tree) if x[0] >= start]
    spans = []
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name in FUNCTIONS or isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) in NAMES:
            spans.append((n.lineno, n.end_lineno))
        elif isinstance(n, ast.FunctionDef) and n.name == "try_break":
            spans.append((next(s.lineno for s in n.body if isinstance(s, ast.Assign) and ast.unparse(s.targets[0]) == "rows"), n.end_lineno))
    found = list(near.sites(tree))
    for n in ast.walk(tree):          # re.findall перебор hook-обработчиков не знает
        if isinstance(n, ast.Call) and ast.unparse(n.func) == "re.findall":
            found += [(n.lineno, "образец " + why, (lambda c=n.args[0], v=v: setattr(c, "value", v))) for v, why in near.shorter(n.args[0].value)]
    if not REST:
        # новые виды — в конце: прежние номера не сдвигаются
        return [x for x in [*found, *twins(tree), *less(tree)] if any(a <= x[0] <= z for a, z in spans)]
    first = next(n.lineno for n in tree.body if isinstance(n, ast.Assign))
    return [x for x in [*found, *twins(tree), *less(tree)] if x[0] >= first and not any(a <= x[0] <= z for a, z in spans)]


def broken(number: int) -> str:
    tree = ast.parse(SOURCE)
    places(tree)[number][2]()
    return ast.unparse(ast.fix_missing_locations(tree))


def main() -> int:
    where = [(at, what) for at, what, _ in places(ast.parse(SOURCE))]
    if "--list" in sys.argv:
        for number, (at, what) in enumerate(where):
            print(number, at, what[:200])
        print(len(where))
        return 0
    if (REST or PLAIN) and not os.environ.get("GITHUB_ACTIONS"):
        print("⛔ --rest и --plain исполняются только на GitHub: поломка может расширить удаление")
        return 2
    bite = module("bite_check_stand", TREE / "vnext" / "tools" / "bite-check-stand.py", ["x"])
    root = Path(tempfile.mkdtemp(prefix="sw-")).resolve()
    bite.build_base(root / "base")
    count, lock = itertools.count(1), threading.Lock()
    order = [*bite.TEXT_CASES, *bite.STAND_CASES, *bite.BREAK_CASES] if PLAIN else [*bite.STAND_CASES, *bite.BREAK_CASES] if REST else [*bite.TEXT_CASES, *([] if "--text" in sys.argv else bite.BREAK_CASES)]

    def failed_first(program: str, whole: bool = False) -> list:
        with lock:
            keys = list(order)
        out = []
        for key in keys:
            folder = str(next(count))
            faults = bite.run_case(root, folder, key, program)
            bite.mezo_stand.remove_tree(root / folder)
            if faults:
                out.append(key)
                if not whole:
                    with lock:           # что поймало сейчас, поймает и соседнюю поломку — в начало
                        order.remove(key)
                        order.insert(0, key)
                    break
        return out

    said = failed_first(ast.unparse(ast.parse(SOURCE)), whole=True)
    if said:
        print(f"⛔ на целом файле не прошли: {said}")
        return 2
    part, of = map(int, PART.split("/"))
    chosen = [int(n) for n in sys.argv[sys.argv.index("--only") + 1].split(",")] if "--only" in sys.argv else range(len(where))
    numbers = [n for i, n in enumerate(chosen) if i % of == part - 1]
    by, left = Counter(), 0

    def one(number: int) -> list:
        try:
            return failed_first(broken(number))
        except SyntaxError as e:
            return [f"не разбирается: {e}"]
    with ThreadPoolExecutor(THREADS) as pool:
        for number, failed in zip(numbers, pool.map(one, numbers)):
            by.update(failed)
            if not failed:
                left += 1
                print(f"НЕ ЗАМЕЧЕНА {number}: строка {where[number][0]}: {where[number][1][:230]}", flush=True)
    print("чем замечены:", dict(by.most_common()))
    print(f"ИТОГО {FILE.name}, {'простые строки' if PLAIN else 'всё, кроме разбора текста' if REST else 'разбор текста'}, доля {PART}: поломок {len(numbers)}, не замечено {left}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
