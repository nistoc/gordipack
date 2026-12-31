"""Перебор поломок в чтении разделов и абзацев (check-owner-word-hour.py) и в готовой строке ответа (hooks/owner_answer.py).

Меняет по одному месту: в коде — сравнение, число, условие, часть «и»/«или», отбор, срез; в образце поиска — знак, группу, вариант.
judge — новые строки всех функций: прежний текст программы лежит рядом с перебором, main-check-owner-word-hour.txt;
regex — образцы HEADING, FENCED, BLANK, HEADER, SENTENCE_START, SENTENCE_CUT, SENTENCE_END, ZONE, MARK;
судят случаи приёмки bite-owner-word-hour.py, вызванные в своём процессе (случаи, которым нужен отдельный каталог программы или
служба, не участвуют — их число печатается). answer — новые строки всех функций (прежний текст — main-owner-answer.txt) и знаки SHELL_SIGNS; судят случаи приёмки
bite-owner-answer.py настоящими запусками. «НЕ ЗАМЕЧЕНА» — нужен случай либо место равносильно: читать каждое.
breaks — нарочные поломки самой приёмки против тех же случаев: провалились ли ровно свои.
Вызов: python sweep-hour-judge.py <каталог дерева пакета> judge | regex | answer | breaks [имена через запятую] [--part i/n] [--list] [--lines]
--lines — ничего не гонять, назвать новые строки кода, в которых поломок нет.
Среда: MEZO_SCRIPTS_ROOT = <дерево>/scripts; для answer нужна сборка службы в дереве."""
import ast, bisect, contextlib, difflib, importlib, io, json, os, re, shutil, signal, sys, time, types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
W, MODE = Path(sys.argv[1]).resolve(), sys.argv[2]
PART = next((tuple(map(int, sys.argv[i + 1].split("/"))) for i, a in enumerate(sys.argv) if a == "--part"), (1, 1))
os.environ.setdefault("MEZO_SCRIPTS_ROOT", str(W / "scripts"))
sys.path.insert(0, str(W / "vnext" / "prototype"))
OPS = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn,
       ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}


def sites(fn):
    """Места функции → (узел, поле, новое значение)."""
    for n in ast.walk(fn):
        if isinstance(n, ast.Constant) and type(n.value) is int:
            yield n, "value", n.value + 1
            yield n, "value", n.value - 1
        elif isinstance(n, ast.Compare):
            for i, o in enumerate(n.ops):
                if type(o) in OPS:
                    yield n, "ops", n.ops[:i] + [OPS[type(o)]()] + n.ops[i + 1:]
        elif isinstance(n, ast.BoolOp):
            yield n, "op", ast.Or() if isinstance(n.op, ast.And) else ast.And()
            for i in range(len(n.values)):
                yield n, "values", n.values[:i] + n.values[i + 1:]
        elif isinstance(n, (ast.If, ast.IfExp)):
            yield n, "test", ast.copy_location(ast.Constant(True), n.test)
            yield n, "test", ast.copy_location(ast.Constant(False), n.test)
        elif isinstance(n, ast.comprehension):
            for i in range(len(n.ifs)):
                yield n, "ifs", n.ifs[:i] + n.ifs[i + 1:]
        elif isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub)):
            yield n, "op", ast.Sub() if isinstance(n.op, ast.Add) else ast.Add()
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("strip", "lstrip", "rstrip", "replace") :
            yield n, "CALL", n.func.value
        elif isinstance(n, ast.Call) and ast.unparse(n.func) in ("hidden", "bisect.bisect_right", "re.sub", "' '.join"):          # почти то же
            kind = ast.unparse(n.func)
            if kind == "bisect.bisect_right":
                yield n.func, "attr", "bisect_left"
            elif kind != "' '.join":
                yield n, "CALL", n.args[0 if kind == "hidden" else 2]
            elif isinstance(n.args[0], ast.Call) and isinstance(n.args[0].func, ast.Attribute) and n.args[0].func.attr == "split":
                yield n, "CALL", n.args[0].func.value
        elif isinstance(n, ast.While):
            yield n, "test", ast.copy_location(ast.Constant(False), n.test)
        elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):          # строки-вызова нет
            yield n, "value", ast.copy_location(ast.Constant(None), n.value)
        elif isinstance(n, ast.Return) and n.value is not None:
            yield n, "value", ast.copy_location(ast.Constant(None), n.value)
        elif isinstance(n, ast.Continue):
            yield n, "CALL", ast.copy_location(ast.Pass(), n)
        elif isinstance(n, ast.For):          # цикл ни разу
            yield n, "iter", ast.copy_location(ast.Tuple([], ast.Load()), n.iter)
        elif isinstance(n, ast.Assign):          # присвоено не то
            many = len(n.targets[0].elts) if isinstance(n.targets[0], ast.Tuple) else 0
            yield n, "value", ast.copy_location(ast.Tuple([ast.Constant(None)] * many, ast.Load()) if many else ast.Constant(None), n.value)


def mutants(src, names, only=None):
    """Каждое место → (имя функции, строка, было → стало, текст всей программы с поломкой)."""
    tree = ast.parse(src)
    class Swap(ast.NodeTransformer):
        def __init__(self, target, new): self.target, self.new = target, new
        def visit(self, node): return self.new if node is self.target else super().generic_visit(node)
    for fn in [x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name in names or isinstance(x, ast.Assign) and only and "re.compile" not in ast.unparse(x)]:
        for n, field, new in list(sites(fn)):
            line = getattr(n, "lineno", getattr(getattr(n, "iter", None), "lineno", 0))
            if only and line not in only:
                continue
            show = lambda: ast.unparse(n) if not isinstance(n, ast.comprehension) else "if " + " if ".join(map(ast.unparse, n.ifs))
            before = show()
            if field == "CALL":
                import copy
                spare = copy.deepcopy(tree); twin = next(b for a, b in zip(ast.walk(tree), ast.walk(spare)) if a is n)
                text = ast.unparse(ast.fix_missing_locations(Swap(twin, copy.deepcopy(new)).visit(spare))); after = ast.unparse(new)
            else:
                keep = getattr(n, field); setattr(n, field, new)
                try:
                    text, after = ast.unparse(ast.fix_missing_locations(tree)), show()
                except Exception:
                    text = None
                setattr(n, field, keep)
            if text:
                yield getattr(fn, "name", "") or ast.unparse(fn.targets[0]), line, before, after, text


def changed(src, main):
    """Строки программы, которых нет в прежней: их и обязан судить выпуск. Прежний текст — рядом с программой перебора."""
    old = Path(__file__).with_name(main).read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    return {n for tag, _a, _b, x, y in difflib.SequenceMatcher(None, old, src.split("\n"), autojunk=False).get_opcodes() if tag != "equal" for n in range(x + 1, y + 1)}


def not_broken(src, fresh, rows):
    """Новые строки кода, в которых перебор не поставил ни одной поломки. Пояснения, подписи функций и import не в счёт."""
    tree, code = ast.parse(src), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.stmt) and not isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom)) and not (
                isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)):
            code.add(n.lineno)
    code &= fresh
    # поломка в продолжении строки — поломка этой команды
    starts = sorted({n.lineno for n in ast.walk(tree) if isinstance(n, ast.stmt)})
    hit = {starts[bisect.bisect_right(starts, r[1]) - 1] for r in rows if r[1]}
    lines = src.split("\n")
    for n in sorted(code - hit): print(f"без поломок {n}: {lines[n - 1].strip()[:150]}")
    print(f"ИТОГО новых строк кода {len(code)}, без поломок {len(code - hit)}")


def in_time(survives, change, limit=60):
    """Зацикленная поломка — замеченная: через минуту случай прерван. В Windows сигнала нет — там не прерывается."""
    if not hasattr(signal, "SIGALRM"):
        return survives(change)
    def stop(*_): raise TimeoutError("не кончилось за минуту")
    signal.signal(signal.SIGALRM, stop); signal.setitimer(signal.ITIMER_REAL, limit, 5)
    try:
        return survives(change)
    except TimeoutError:
        return False
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def report(rows, survives, threads=1):
    rows = [r for i, r in enumerate(rows) if i % PART[1] == PART[0] - 1]
    if "--list" in sys.argv:
        for r in rows: print(r[0], r[1], r[2][:90], "→", r[3][:90])
        print("мест", len(rows)); return
    left = 0
    with ThreadPoolExecutor(threads) as ex:           # один поток — в главном: там зацикленную поломку прерывает сигнал
        for r, ok in zip(rows, map(lambda r: in_time(survives, r[-1]), rows) if threads == 1 else ex.map(lambda r: survives(r[-1]), rows)):
            if ok:
                left += 1; print(f"НЕ ЗАМЕЧЕНА {r[0]}:{r[1]}: {r[2][:120]}  →  {r[3][:120]}", flush=True)
    print(f"ИТОГО {MODE} часть {PART[0]}/{PART[1]}: поломок {len(rows)}, не замечено {left}, {time.time() - T0:.0f} с")


T0 = time.time()
if MODE == "answer":
    b = importlib.import_module("bite-owner-answer")
    src = (W / "scripts" / "hooks" / "owner_answer.py").read_bytes().decode("utf-8").replace("\r\n", "\n")
    exe = Path(b.mezo_wall.locate(b.kit.SCRIPTS / b.kit.CLIENT))
    stand = b.kit.Stand(b.mezo_stand.new("sweep-hour-").resolve(), exe, ""); stand.build_bases(); b.mezo_stand.seed_roles(stand.full_db, [b.OWNER, b.OTHER])
    count = iter(range(10 ** 6)); JUDGES = ["⑳", "⑲", "⑱", "⑤", "⑫"]
    def survives(text):
        run = b.Run(stand, f"m{next(count)}", {b.HANDLER: text}, exe)
        for case in JUDGES:
            try: ok, why = b.judge(run, case)
            except Exception as e: ok, why = False, repr(e)
            if not ok: LAST[:] = [case, why]; return False
        return True
    LAST = []
    if not survives(src): print("без поломок НЕ ПРОХОДИТ, мерить нечем:", *LAST); b.mezo_stand.finish(2); sys.exit(2)
    print("без поломок: проходит", f"{time.time() - T0:.0f} с", flush=True)
    fresh = changed(src, "main-owner-answer.txt")
    names = [x.name for x in ast.parse(src).body if isinstance(x, ast.FunctionDef)]
    rows, head = list(mutants(src, names, fresh)), "SHELL_SIGNS = re.compile(r'["
    if "--lines" in sys.argv: not_broken(src, fresh, rows); b.mezo_stand.finish(0); sys.exit(0)
    start = src.index(head) + len(head); stop = src.index("]')", start)
    for m in re.finditer(r"\\.|.", src[start:stop]):
        rows.append(("SHELL_SIGNS", 0, f"без {m[0]}", "", src[:start + m.start()] + src[start + m.end():]))
    report(rows, survives, 3)
    b.mezo_stand.finish(0); sys.exit(0)

b = importlib.import_module("bite-owner-word-hour")
SRC = (W / "vnext" / "prototype" / b.JUDGE).read_bytes().decode("utf-8").replace("\r\n", "\n")
class Skip(BaseException): pass
class Kept(io.BytesIO):
    """Искатель слов при загрузке оборачивает stdout.buffer заново; закрытие обёртки не должно терять напечатанное."""
    def close(self): pass
mod = types.ModuleType("judge_copy"); mod.__file__ = str(W / "vnext" / "prototype" / b.JUDGE); sys.modules["judge_copy"] = mod
def load(text): exec(compile(text, mod.__file__, "exec"), mod.__dict__); mod.subprocess = types.SimpleNamespace(Popen=Popen, TimeoutExpired=TimeoutError, DEVNULL=None)
class Popen:
    """Вместо читающего процесса — тот же вызов здесь."""
    def __init__(self, cmd, **k):
        self.code = 1; keep = sys.argv; sys.argv = ["x", *cmd[2:]]
        try: self.code = mod.main()
        except Exception as e: k["stderr"].write(str(e).encode("utf-8"))
        finally: sys.argv = keep
    def wait(self, timeout=None): return self.code
    def kill(self): pass
def check(run, where, *args, folder=None, contour=str(b.CONTOUR)):
    if folder: raise Skip
    keep, argv, cwd = dict(os.environ), sys.argv, os.getcwd(); kept = Kept(), Kept()
    out, err = (io.TextIOWrapper(k, encoding="utf-8", write_through=True) for k in kept)
    os.environ.clear(); os.environ.update({k: str(v) for k, v in run.env(where, MEZO_CONTAINER=contour).items()})
    import tempfile; tempfile.tempdir = None
    mod.load_finder.cache_clear()         # искатель помнит домашнюю папку прежнего случая
    sys.argv = ["x", *map(str, args)]; os.chdir(where)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try: code = mod.main()
            except SystemExit as e: code = e.code
            except Exception as e: code = 2; print(f"⚠️ час слова владельца не проверен: проверка упала — {e.__class__.__name__}: {e}")
    finally:
        sys.argv = argv; os.chdir(cwd); os.environ.clear(); os.environ.update(keep); tempfile.tempdir = None
    said = [k.getvalue().decode("utf-8").replace("\r\n", "\n") for k in kept]
    return types.SimpleNamespace(code=code, out=said[0], err=said[1], returncode=code)
def place(run, tag):
    where = run.root / f"judge-{tag}"; shutil.rmtree(where, ignore_errors=True); where.mkdir(); return where
def parsed(run, rows):
    """Таблица разбора — тем же кодом, но здесь, без отдельного процесса."""
    space = {"m": mod}; exec(b.WAYS, space); return json.loads(json.dumps([space["ways"][way](text) for way, text in rows]))
b.check, b.place, b.parsed = check, place, parsed
exe = Path(b.mezo_wall.locate(b.kit.SCRIPTS / b.kit.CLIENT))
stand = b.kit.Stand(b.mezo_stand.new("sweep-hour-"), exe, ""); run = b.kit.Run(stand, "one", {}, exe)
def one(case):
    try: ok, why = b.CASES[case](run)
    except Skip: return None, "нужен отдельный каталог"
    except Exception as e: return False, f"{type(e).__name__}: {e}"
    return ok, why
load(SRC); good, slow = [], {}
for case in [c for c in b.CASES if c not in b.WRITER_CASES]:
    t = time.time(); ok, why = one(case); slow[case] = time.time() - t
    if ok: good.append(case)
    else: print("не участвует", case, why[:160].replace("\n", " "))
FIRST = [c for c in "㊾㊻㊼㊽⑫⑭⑯㉝" if c in good]; ORDER = FIRST + sorted((c for c in good if c not in FIRST and slow[c] < 3), key=slow.get)
print(f"случаев в суде {len(ORDER)} из {len(slow)}: {''.join(ORDER)} · круг {sum(slow[c] for c in ORDER):.1f} с", flush=True)
def alive():
    return all(one(c)[0] for c in ORDER)
if MODE == "breaks":
    want, bad = [n for n in b.BREAKS if b.BREAKS[n][0] == b.JUDGE and (len(sys.argv) < 4 or sys.argv[3].startswith("--") or n in sys.argv[3].split(","))][PART[0] - 1::PART[1]], 0
    for name in want:
        _f, old, new, expected = b.BREAKS[name]
        assert SRC.count(old) == 1, (name, SRC.count(old))
        load(SRC.replace(old, new)); fell = {c for c in ORDER if not one(c)[0]}
        if fell != expected & set(ORDER):
            bad += 1; print("🔴", name, "провалились", "".join(sorted(fell)), "ждали", "".join(sorted(expected)), flush=True)
    print(f"ИТОГО поломок приёмки {len(want)}, не своими случаями {bad}, {time.time() - T0:.0f} с")
elif MODE == "judge":
    def survives(text):
        try: load(text)
        except Exception: return False          # программа с поломкой не загрузилась — такую приёмка не пропустит
        return alive()
    fresh = changed(SRC, "main-check-owner-word-hour.txt")
    rows = list(mutants(SRC, [x.name for x in ast.parse(SRC).body if isinstance(x, ast.FunctionDef)], fresh))
    if "--lines" in sys.argv: not_broken(SRC, fresh, rows); b.mezo_stand.finish(0); sys.exit(0)
    report(rows, survives)
else:
    rows = []
    for name in ("HEADING", "FENCED", "BLANK", "HEADER", "SENTENCE_START", "SENTENCE_CUT", "SENTENCE_END", "ZONE", "MARK"):
        orig = getattr(mod, name); p = orig.pattern; vs = {}; stack = []; inside = False
        # конец предложения записан в _ENDED один раз: его поломки судит SENTENCE_CUT, у SENTENCE_END — только своё
        ended = p.find(mod._ENDED) if name == "SENTENCE_END" else -1; shared = range(ended, ended + len(mod._ENDED)) if ended >= 0 else range(0)
        toks = [m.span() for m in re.finditer(r"\\.|.", p, re.S)]
        for a, z in toks:
            c = p[a:z]
            if a in shared: continue
            vs.setdefault(p[:a] + p[z:], f"без {c!r} на {a}: …{p[max(0, a - 14):a]}⟦{c}⟧{p[z:z + 10]}…")
            if inside: inside = c != "]"; continue
            if c == "[": inside = True
            elif c == "(": stack.append(a)
            elif c == ")":
                s0, q = stack.pop(), z
                while q < len(p) and p[q] in "?*+": q += 1
                vs.setdefault(p[:s0] + p[q:], f"без группы {p[s0:q]}")
            elif c.isdigit(): vs.setdefault(p[:a] + str(int(c) + 1) + p[z:], f"{c} → {int(c) + 1} на {a}")
        for v, why in vs.items():
            with contextlib.suppress(re.error): rows.append((name, 0, why, "", (name, re.compile(v, orig.flags))))
    def survives(change):
        load(SRC); setattr(mod, *change); return alive()
    report(rows, survives)
b.mezo_stand.finish(0)
