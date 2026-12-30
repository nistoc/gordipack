# -*- coding: utf-8 -*-
"""Перебор поломок в обработчиках hook, которые судят текст команды, против случаев их приёмок.

Меняет в коде по одному месту: сравнение, число, условие, часть «и»/«или», слово перечня, знак или группу образца поиска.
После каждой замены судит все случаи приёмки. «НЕ ЗАМЕЧЕНА» — случая нет либо место равносильно: читать глазами.
Случаи, которые зовут entry.py отдельным процессом, отвечают по целому обработчику: такую поломку перебор показать может зря.
Вызов: python -X utf8 sweep-hook-judge.py <каталог дерева пакета> pipe_output|python_stdin [потоков = 6] [номер места]"""
import ast, copy, importlib, json, os, re, subprocess, sys, tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
TREE, NAME = Path(sys.argv[1]).resolve(), sys.argv[2]
HANDLER, PROTO = TREE / "scripts" / "hooks" / f"{NAME}.py", TREE / "vnext" / "prototype"
BITE = {"pipe_output": "bite-pipe-hook", "python_stdin": "bite-python-stdin"}[NAME]
SOURCE = HANDLER.read_bytes().decode("utf-8").replace("\r\n", "\n")
OTHER = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In,
         ast.Is: ast.IsNot, ast.IsNot: ast.Is}
TOKEN = re.compile(r"\\.|\[\^?\]?(?:\\.|[^\]\\])*\]|.", re.S)


def shorter(p: str):
    """Образец без одного знака, без одной группы, без одной альтернативы."""
    spans = [m.span() for m in TOKEN.finditer(p)]
    seen, stack = {}, []
    for a, z in spans:
        seen.setdefault(p[:a] + p[z:], f"без {p[a:z]!r}: …{p[max(0, a - 14):a]}⟦{p[a:z]}⟧{p[z:z + 12]}…")
        if p[a:z] == "(":
            stack.append(a)
        elif p[a:z] == ")" and stack:
            start, end = stack.pop(), z
            while end < len(p) and p[end] in "?*+":
                end += 1
            seen.setdefault(p[:start] + p[end:], f"без группы {p[start:end][:70]}")
    for m in re.finditer(r"\|[^|()\[\]]+|(?<=[(:])[^|()\[\]?]+\|", p):
        seen.setdefault(p[:m.start()] + p[m.end():], f"без {m[0]}")
    seen.pop(p, None)
    return seen.items()


def sites(tree):
    """(что изменено, как изменить) — изменение делается на месте, дерево для каждого своё."""
    inside = {id(c) for n in ast.walk(tree) if isinstance(n, ast.Call) and ast.unparse(n.func) in ("re.compile", "re.sub", "re.match", "re.search", "re.fullmatch")
              for arg in n.args[:1] for c in ast.walk(arg) if isinstance(c, ast.Constant) and isinstance(c.value, str)}
    inside |= {id(c) for n in tree.body if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) in ("FOLDERS", "TEXT") for c in ast.walk(n.value)
               if isinstance(c, ast.Constant) and isinstance(c.value, str)}
    for n in ast.walk(tree):
        at = getattr(n, "lineno", 0)
        if isinstance(n, ast.Constant) and type(n.value) is int:
            for v in (n.value + 1, n.value - 1):
                yield at, f"{n.value} → {v}", (lambda n=n, v=v: setattr(n, "value", v))
        elif isinstance(n, ast.Constant) and id(n) in inside:
            for v, why in shorter(n.value):
                yield at, "образец " + why, (lambda n=n, v=v: setattr(n, "value", v))
        elif isinstance(n, ast.Compare):
            for i, o in enumerate(n.ops):
                if type(o) in OTHER:
                    yield at, f"{ast.unparse(n)}: {type(o).__name__} → {OTHER[type(o)].__name__}", (lambda n=n, i=i, o=o: n.ops.__setitem__(i, OTHER[type(o)]()))
        elif isinstance(n, ast.BoolOp):
            yield at, f"{ast.unparse(n)}: «и» ↔ «или»", (lambda n=n: setattr(n, "op", ast.Or() if isinstance(n.op, ast.And) else ast.And()))
            for i, part in enumerate(n.values):
                yield at, f"{ast.unparse(n)}: без «{ast.unparse(part)}»", (lambda n=n, i=i: n.values.pop(i))
        elif isinstance(n, (ast.If, ast.IfExp, ast.While)):
            for v in (True, False):
                if not (isinstance(n, ast.While) and v):
                    yield at, f"условие {ast.unparse(n.test)} → {v}", (lambda n=n, v=v: setattr(n, "test", ast.Constant(v)))
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            yield at, f"{ast.unparse(n)}: без «не»", (lambda n=n: (setattr(n, "op", ast.Not()), setattr(n, "operand", ast.UnaryOp(ast.Not(), n.operand))))
        elif isinstance(n, ast.comprehension):
            for i, part in enumerate(n.ifs):
                yield part.lineno, f"без условия «{ast.unparse(part)}»", (lambda n=n, i=i: n.ifs.pop(i))
        elif isinstance(n, (ast.Set, ast.Tuple)) and len(n.elts) > 1 and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in n.elts):
            for i, part in enumerate(n.elts):
                yield at, f"перечень без {part.value!r}", (lambda n=n, i=i: n.elts.pop(i))
        elif isinstance(n, (ast.Continue, ast.Break)):
            yield at, f"{type(n).__name__} → ничего", (lambda n=n: setattr(n, "__class__", ast.Pass))


def text_of(tree):
    body = tree.body
    return body


def broken(number: int):
    tree = ast.parse(SOURCE)
    at, what, change = list(sites(tree))[number]
    change()
    return at, what, ast.unparse(ast.fix_missing_locations(tree))


def one(number: int):
    """В отдельном процессе: случаи приёмки на обработчике с одной поломкой; −1 — на целом."""
    sys.path.insert(0, str(PROTO))
    bite = importlib.import_module(BITE)
    bite.SHOW = False
    sys.path.insert(0, str(TREE / "scripts"))
    with tempfile.TemporaryDirectory(prefix="hs-") as d:
        d = Path(d)
        (d / "ok").mkdir(); (d / "bad").mkdir()
        shut = json.loads(os.environ.get("SWEEP_ENTRY", "{}"))
        real = bite.through_entry
        said = {}

        def entry(*args, **more):
            key = str(len(said))
            said[key] = shut[key] if key in shut else real(*args, **more)
            return said[key]
        bite.through_entry = entry
        at, what, text = (0, "целый", SOURCE) if number < 0 else broken(number)
        file = d / "bad" / HANDLER.name
        file.write_text(text, encoding="utf-8")
        args = [file, d / "bad"]
        if NAME == "python_stdin":
            args.append(json.loads(os.environ["SWEEP_TRUTH"]) if "SWEEP_TRUTH" in os.environ else bite.ask_bash(d / "ok"))
        try:
            failed = bite.judge(*args)
        except BaseException as e:
            failed = [f"упал {type(e).__name__}"]
        print(json.dumps({"failed": sorted(set(failed)), "entry": said, "truth": args[2] if len(args) > 2 else {}}, ensure_ascii=False))


def call(number: int, env: dict, limit: int = 90) -> dict:
    try:
        r = subprocess.run([sys.executable, "-X", "utf8", __file__, str(TREE), NAME, "1", str(number)], capture_output=True, text=True, encoding="utf-8", timeout=limit, env=env)
        return json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {"failed": ["упал: " + r.stderr.strip()[-80:]]}
    except subprocess.TimeoutExpired:
        return {"failed": ["завис"]}


def main():
    threads = int(sys.argv[3]) if len(sys.argv) > 3 else 6
    env = {**os.environ, "MEZO_SCRIPTS_ROOT": str(TREE / "scripts")}
    env.pop("MEZO_PIPE_GUARD", None)
    whole = call(-1, env)
    if whole["failed"]:
        sys.exit(f"⛔ на целом обработчике не прошли: {whole['failed']}")
    env["SWEEP_ENTRY"] = json.dumps(whole["entry"])
    if whole["truth"]:
        truth = Path(tempfile.mkdtemp(prefix="hs-truth-")) / "t.json"
        env["SWEEP_TRUTH"] = json.dumps(whole["truth"])
    places = [(at, what) for at, what, _ in sites(ast.parse(SOURCE))]
    left, by = [], Counter()
    with ThreadPoolExecutor(threads) as pool:
        for number, got in enumerate(pool.map(lambda k: call(k, env), range(len(places)))):
            failed = got["failed"]
            by.update(failed)
            if not failed:
                left.append(number)
                print(f"НЕ ЗАМЕЧЕНА {number}: строка {places[number][0]}: {places[number][1][:230]}", flush=True)
    print("чем замечены:", dict(by.most_common()))
    print(f"ИТОГО {HANDLER.name}: поломок {len(places)}, не замечено {len(left)}")


if __name__ == "__main__":
    one(int(sys.argv[4])) if len(sys.argv) > 4 else main()
