# -*- coding: utf-8 -*-
"""Перебор поломок в разборе текста программы vnext/tools/check-stand.py против случаев её приёмки bite-check-stand.py.

Меняет по одному месту в функциях разбора и в конце try_break — там, где по двум выводам решается исход, — и гонит случаи --break
до первого провала. «НЕ ЗАМЕЧЕНА» — случая нет либо место равносильно: читать глазами.
Вызов: python -X utf8 sweep-stand-judge.py <каталог дерева пакета> [потоков = 4] [--list] [--part i/n] [--text]
--text — только случаи-таблицы, без копий стенда: секунды вместо минут; оставшееся судят случаи --break.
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
NAMES = ("FAILED_LINE", "NOT_FAILED", "OWN_BREAK", "SHORTEST_SAMPLE", "SHOWN_DIFFERENCES")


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


def places(tree: ast.Module) -> list:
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
    return [x for x in found if any(a <= x[0] <= z for a, z in spans)]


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
    bite = module("bite_check_stand", TREE / "vnext" / "tools" / "bite-check-stand.py", ["x"])
    root = Path(tempfile.mkdtemp(prefix="sw-"))
    bite.build_base(root / "base")
    count, lock = itertools.count(1), threading.Lock()
    order = [*bite.TEXT_CASES, *([] if "--text" in sys.argv else bite.BREAK_CASES)]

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
    numbers = [n for n in range(len(where)) if n % of == part - 1]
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
    print(f"ИТОГО {FILE.name}, разбор текста, доля {PART}: поломок {len(numbers)}, не замечено {left}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
