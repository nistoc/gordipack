# -*- coding: utf-8 -*-
r"""ПРИЁМКА ДВУХ ПРОГРАММ О ТОМ, КТО ОТКРЫВАЕТ БАЗУ МИМО СЛУЖБЫ: vnext/tools/guard-wall-readers.py и vnext/tools/count-db-opens.py.

ЧТО ПРОВЕРЯЕТ. Первая по тексту пакета сличает места открытия базы с перечнем wall-readers.txt, вторая считает открытия во время
работы команды. Приёмка строит во временной папке маленькие деревья-образцы и программы-образцы и гоняет на них обе; случай ① — на
самом пакете. Настоящей базы контура она не касается, служба ей не нужна.

СЛУЧАИ — в словаре CASES: ①–⑲ о проверке по тексту, ⑳–㉗ о счёте во время работы.
НАРОЧНЫЕ ПОЛОМКИ — в словаре BREAKS: каждая правит КОПИЮ программы, и на ней обязан провалиться ровно названный случай. Не
провалился, провалился другой или копия упала с трассировкой — поломка не поймана.

    python vnext/prototype/bite-wall-readers.py                   # все случаи и все поломки
    python vnext/prototype/bite-wall-readers.py --break <имя>     # все случаи и одна поломка

КОДЫ ВЫХОДА: 0 — случаи прошли, каждая поломка провалила ровно свой случай; 1 — нет; 2 — не запустилась.
"""
import argparse
import contextlib
import importlib.util
import io
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале

PACK = HERE.parent.parent
GUARD = PACK / "vnext" / "tools" / "guard-wall-readers.py"
OPENS = PACK / "scripts" / "db_opens.py"          # разбор кода, который проверка берёт у пакета
COUNTER = PACK / "vnext" / "tools" / "count-db-opens.py"
LIST = PACK / "vnext" / "tools" / "wall-readers.txt"

# имя: (файл, образец, замена, случай, который обязан провалиться)
BREAKS = {
    "summary-once": ("guard-wall-readers.py", "    print(summary)\n    return 1 if findings else 0", "    return 1 if findings else 0", "②"),
    "left-by-files": ("guard-wall-readers.py", "мест открытия {sum(places_of[MOVE])}", "мест открытия {len(places_of[MOVE])}", "②"),
    "import-as": ("db_opens.py", "modules |= {a.asname for a in n.names if a.asname and a.name in MODULES}", "pass", "③"),
    "from-import": ("db_opens.py", "if n.module in MODULES and a.name in OPENERS:", "if False:", "④"),
    "dryrun": ("db_opens.py", 'modules, functions, bindings = {"sqlite3", "dryrun"}', 'modules, functions, bindings = {"sqlite3"}', "⑤"),
    "assigned": ("db_opens.py", "for name, value in bindings:", "for name, value in ():", "⑥"),
    "handed-over": ("db_opens.py", "            lines.append(n.lineno)\n    return sorted(lines)", "            pass\n    return sorted(lines)", "⑦"),
    "cs-short-new": ("guard-wall-readers.py", r"|\bSqliteConnection\??\s+\w+\s*=\s*new\s*\(", "", "⑧"),
    "cs-comments": ("guard-wall-readers.py", "CS_OPEN.finditer(code)", "CS_OPEN.finditer(text)", "⑧"),
    "memory-counted": ("db_opens.py", "if not (isinstance(target, ast.Constant) and target.value == MEMORY):", "if True:", "⑨"),
    "any-connect": ("db_opens.py", "e.attr in OPENERS and is_module(e.value)", "e.attr in OPENERS", "⑨"),
    "judges-all": ("guard-wall-readers.py", " and is_judged(relpath.as_posix())", "", "⑩"),
    "unjudged-row": ("guard-wall-readers.py", "        if relpath not in opens:\n", "        if relpath not in opens:\n            continue\n        if False:\n", "⑩"),
    "unlisted": ("guard-wall-readers.py", "if found and relpath not in named:", "if False:", "⑪"),
    "grown": ("guard-wall-readers.py", "if len(found) > places:", "if False:", "⑫"),
    "shrunk": ("guard-wall-readers.py", "elif len(found) < places:", "elif False:", "⑬"),
    "gone": ("guard-wall-readers.py", "elif not found:", "elif False:", "⑭"),
    "no-file": ("guard-wall-readers.py", "if not (root / relpath).is_file():", "if False:", "⑮"),
    "twice": ("guard-wall-readers.py", "if relpath in named:", "if False:", "⑯"),
    "kind": ("guard-wall-readers.py", "if kind not in KINDS:", "if False:", "⑰"),
    "reason": ("guard-wall-readers.py", "elif kind != MOVE and not reason:", "elif False:", "⑱"),
    "refusal-as-finding": ("guard-wall-readers.py", "        return 2\n", "        return 1\n", "⑲"),
    "child-lost": ("count-db-opens.py", "sys.addaudithook(note_open)\n'''", "sys.addaudithook(note_open)\nos.environ.pop(\"PYTHONPATH\", None)\n'''", "⑳"),
    "db-ignored": ("count-db-opens.py", "if wanted is None or base == wanted:", "if True:", "㉑"),
    "db-as-typed": ("count-db-opens.py", "wanted = Path(a.db).resolve() if a.db else None", "wanted = Path(a.db) if a.db else None", "㉑"),
    "percent": ("count-db-opens.py", "text = unquote(address)", "text = address", "㉒"),
    "hook-raises": ("count-db-opens.py", '+ b"\\\\n")\n    except Exception:', '+ b"\\\\n")\n    except ZeroDivisionError:', "㉓"),
    "old-path-lost": ("count-db-opens.py", 'for x in (tmp, os.environ.get("PYTHONPATH")) if x', "for x in (tmp,) if x", "㉔"),
    "nobody-as-zero": ("count-db-opens.py", "if not processes:", "if False:", "㉕"),
    "no-such-db": ("count-db-opens.py", "if wanted and not wanted.is_file():", "if False:", "㉕"),
    "failed-as-done": ("count-db-opens.py", "return 1 if failed else 0", "return 0", "㉖"),
    "first-command": ("count-db-opens.py", 'if ln and not ln.startswith("#")]', 'if ln and not ln.startswith("#")][:1]', "㉗"),
}

ONE = "import sqlite3\nbase = sqlite3.connect('x')\n"
SAMPLE = {"scripts/reader.py": ONE + "other = sqlite3.connect('y')\n", "vnext/tools/keeper.py": ONE, "vnext/prototype/draft.py": ONE}
ROWS = ("scripts/reader.py · перенести · мест 2", "vnext/tools/keeper.py · остаётся · мест 1 · копия базы нужна и без службы",
        "vnext/prototype/draft.py · снять · мест 1 · черновик")


class Run:
    """Один прогон случаев: чьи тексты испытываются и где лежат его образцы."""

    def __init__(self, folder, guard=GUARD, counter=COUNTER):
        self.folder, self.guard, self.counter, self.trees = folder, guard, counter, 0
        folder.mkdir(parents=True)
        sys.modules.pop(OPENS.stem, None)            # у копии проверки свой разбор кода, а не тот, что загружен раньше
        spec = importlib.util.spec_from_file_location("wall_readers_under_test", guard)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)

    def judge(self, files=(), rows=ROWS):
        """Проверка по тексту на дереве-образце: SAMPLE с добавками files. (код, вывод)."""
        self.trees += 1
        root = self.folder / f"tree{self.trees}"
        for relpath, text in {**SAMPLE, **dict(files)}.items():
            put(root / relpath, text)
        if rows is not None:
            put(root / "vnext/tools/wall-readers.txt", "# образец перечня\n\n" + "".join(r + "\n" for r in rows))
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = self.module.main(["--root", str(root)])
        return code, said.getvalue()

    def form(self, relpath, text, places):
        """Форма открытия видна ровно N раз: с верным числом в перечне находок нет."""
        code, out = self.judge({relpath: text}, (*ROWS, f"{relpath} · перенести · мест {places}"))
        return code == 0, f"в перечне мест {places}; код {code} (ждём 0){'' if code == 0 else ': ' + finding(out)}"

    def finds(self, words, files=(), rows=ROWS):
        """На образце ровно одна находка, и в ней стоят слова words."""
        code, out = self.judge(files, rows)
        found = [ln for ln in out.splitlines() if ln.startswith("   · ")]
        ok = code == 1 and len(found) == 1 and all(w in found[0] for w in words)
        return ok, f"код {code} (ждём 1), находок {len(found)} (ждём 1): {finding(out)}"

    def count(self, *args, **env):
        """Счёт во время работы: (код, таблица, что напечатали команды)."""
        done = subprocess.run([sys.executable, "-X", "utf8", str(self.counter), *map(str, args)], capture_output=True,
                              stdin=subprocess.DEVNULL, timeout=300, env={**os.environ, **env})
        out, err = (x.decode("utf-8", "replace") for x in (done.stdout, done.stderr))
        if "Traceback" in err and f'{self.counter.name}", line' in err:
            raise RuntimeError(f"{self.counter.name} упала: {err.strip().splitlines()[-1]}")
        return done.returncode, out, err


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def finding(out):
    return next((ln.strip() for ln in out.splitlines() if ln.startswith(("   · ", "⛔"))), "находок нет")[:230]


def first(out):
    return out.splitlines()[0][:200] if out else "вывода нет"


# ── проверка по тексту ──────────────────────────────────────────────────────────────────────────────────────────

def live_tree(run):
    done = subprocess.run([sys.executable, "-X", "utf8", str(run.guard)], capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
    lines = (done.stdout + done.stderr).decode("utf-8", "replace").splitlines()
    ok = done.returncode == 0 and len(lines) == 2 and lines[0] == lines[1] and "ещё не перенесено: файлов " in lines[0]
    return ok, f"код {done.returncode}, строк вывода {len(lines)} (ждём 2 одинаковых): {finding(chr(10).join(lines)) if not ok else lines[0]}"


def clean_sample(run):
    code, out = run.judge()
    lines, left = out.splitlines(), "ещё не перенесено: файлов 1, мест открытия 2; остаётся по праву 1; снять 1"
    return code == 0 and len(lines) == 2 and lines[0] == lines[1] and left in out, f"код {code} (ждём 0), строк {len(lines)}: {first(out)}"


def not_a_base(run):
    text = ('"""Здесь рассказано, что sqlite3.connect(путь) открывает базу."""\nimport socket\nimport sqlite3\nimport mezo_read\n'
            '# sqlite3.connect("x") — только в пояснении\nHELP = "sqlite3.connect(путь)"\na = sqlite3.connect(":memory:")\n'
            'b = sqlite3.connect(database=":memory:")\nc = mezo_read.connect("x")\nd = socket.socket()\nd.connect(("127.0.0.1", 1))\n'
            '\n\ndef typed(con: sqlite3.Connection) -> sqlite3.Connection:\n    return con\n')
    code, out = run.judge({"scripts/talk.py": text})
    return code == 0, f"код {code} (ждём 0): {finding(out)}"


def out_of_scope(run):
    outside = ["scripts/migrations/20260101-step.py", "vnext/prototype/bite-x.py", "plugins/p/tests/test_x.py", "scripts/mezo_stand.py",
               "vnext/service/acceptance/check.py", "scripts/__pycache__/x.py", "other/x.py"]
    files = {**{x: ONE for x in outside}, "vnext/service/App/Db.cs": "var c = new SqliteConnection(s);\n"}
    code, out = run.judge(files)
    named, words = run.finds(("файл не судится", outside[0]), files, (*ROWS, f"{outside[0]} · перенести · мест 1"))
    return code == 0 and named, f"без строк в перечне: код {code} (ждём 0), {finding(out)}; со строкой о шаге схемы: {words}"


def no_reason(run):
    bad = [run.finds((f"у вида «{kind}» нет причины",), rows=[r.rsplit(" · ", 1)[0] if f" {kind} " in r else r for r in ROWS])
           for kind in ("остаётся", "снять")]
    return all(ok for ok, _d in bad), "; ".join(d for _ok, d in bad)


def not_started(run):
    empty = put(run.folder / "empty/vnext/tools/wall-readers.txt", "").parents[2]
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        no_tree = run.module.main(["--root", str(empty)])
    got = {"перечня нет": run.judge(rows=None), "строка без числа мест": run.judge(rows=(*ROWS, "scripts/x.py · перенести")),
           "файл не разобран": run.judge({"scripts/torn.py": "def (:\n"}), "дерева нет": (no_tree, said.getvalue())}
    return all(c == 2 and "НЕ ЗАПУСТИЛАСЬ" in o for c, o in got.values()), "; ".join(f"{k}: код {c} (ждём 2)" for k, (c, _o) in got.items())


# ── счёт во время работы ────────────────────────────────────────────────────────────────────────────────────────

def program(run, name, text):
    return put(run.folder / name, "import os, sqlite3, subprocess, sys\nfrom pathlib import Path\nHERE = Path(__file__).resolve().parent\n" + text)


def child_counted(run):
    child = program(run, "child.py", "for _ in range(2):\n    sqlite3.connect(HERE / 'a.db').close()\n")
    parent = program(run, "parent.py", "sqlite3.connect(HERE / 'a.db').close()\nsubprocess.run([sys.executable, str(HERE / 'child.py')])\n")
    code, out, _err = run.count(sys.executable, parent)
    base = (run.folder / "a.db").resolve()
    want = [f"2 · {child.resolve()} · {child.resolve()}:5 · {base}", f"1 · {parent.resolve()} · {parent.resolve()}:4 · {base}"]
    ok = code == 0 and all(w in out.splitlines() for w in want) and "открытий 3: программ 2, мест 2; процессов Python 2" in first(out)
    seen = [w in out.splitlines() for w in want]
    return ok, f"код {code} (ждём 0): {first(out)}; строки о дочерней и о вызвавшей: {seen}"


def other_base(run):
    prog = program(run, "two.py", "for name in (HERE / 'b.db', HERE / 'foreign.db', ':memory:'):\n    sqlite3.connect(name).close()\n")
    (run.folder / "sub").mkdir()
    code, out, _err = run.count("--db", run.folder / "sub" / ".." / "b.db", sys.executable, prog)
    return code == 0 and out.startswith("открытий 1 файла ") and "foreign.db" not in out, f"код {code} (ждём 0): {first(out)}"


def address_form(run):
    prog = program(run, "address.py", "from urllib.parse import quote\nbase = HERE / 'с пробелом #1.db'\nsqlite3.connect(base).close()\n"
                                      "for address in ('file:' + quote(base.as_posix(), safe='/:'), base.as_uri()):\n"
                                      "    sqlite3.connect(address + '?mode=ro', uri=True).close()\n")
    # --db — полным путём: что короткий путь сводится к полному, судит ㉑, а не этот случай
    code, out, err = run.count("--db", (run.folder / "с пробелом #1.db").resolve(), sys.executable, prog)
    return code == 0 and out.startswith("открытий 3 файла "), f"код {code} (ждём 0): {first(out)} {err.strip()[-200:]}"


def hook_is_harmless(run):
    prog = program(run, "harsh.py", "import shutil\nshutil.rmtree(Path(sys.modules['sitecustomize'].__file__).parent / 'journal')\n"
                                    "sqlite3.connect(HERE / 'c.db').close()\nprint('survived')\n")
    _code, out, err = run.count(sys.executable, prog)
    return "survived" in err, f"программа, у которой пропал журнал, {'дошла до конца' if 'survived' in err else 'упала: ' + (err.strip().splitlines() or ['вывода нет'])[-1][:90]}; {first(out)[:90]}"


def old_path_kept(run):
    put(run.folder / "lib" / "helper_of_mine.py", "WORD = 'found'\n")
    prog = program(run, "imports.py", "import helper_of_mine\nprint(helper_of_mine.WORD)\n")
    code, _out, err = run.count(sys.executable, prog, PYTHONPATH=str(run.folder / "lib"))
    return code == 0 and "found" in err, f"код {code} (ждём 0): модуль из прежнего PYTHONPATH {'подключён' if 'found' in err else 'НЕ найден'}"


def not_counted(run):
    prog = program(run, "plain.py", "sqlite3.connect(HERE / 'd.db').close()\n")
    got = {"процесс Python не попал в счёт": run.count(sys.executable, "-I", prog), "команды нет": run.count(),
           "команда не нашлась": run.count(run.folder / "no-such-program"),
           "файла --db нет": run.count("--db", run.folder / "no.db", sys.executable, prog)}
    return (all(c == 2 and "НЕ СОСЧИТАНО" in o for c, o, _e in got.values()),
            "; ".join(f"{k}: код {c} (ждём 2)" for k, (c, _o, _e) in got.items()))


def failed_command(run):
    prog = program(run, "fails.py", "sqlite3.connect(HERE / 'e.db').close()\nsys.exit(3)\n")
    code, out, _err = run.count(sys.executable, prog)
    return code == 1 and "кодом 3" in out and out.startswith("открытий 1:"), f"код {code} (ждём 1): {first(out)}"


def commands_file(run):
    prog = program(run, "each.py", "sqlite3.connect(HERE / sys.argv[1]).close()\n")
    listed = put(run.folder / "commands.txt", "# две команды\n\n" + "".join(
        f'"{Path(sys.executable).as_posix()}" "{prog.as_posix()}" {name}.db\n' for name in ("f", "g")))
    code, out, _err = run.count("--commands", listed)
    return code == 0 and "f.db" in out and "g.db" in out and out.startswith("открытий 2:"), f"код {code} (ждём 0): {first(out)}"


CASES = {
    "①": ("настоящий пакет: код 0, итог первой и последней строкой, остаток назван", live_tree),
    "②": ("образец без отступлений: код 0, в итоге числа по видам", clean_sample),
    "③": ("import sqlite3 as X — X.connect считается", lambda r: r.form("scripts/a.py", "import sqlite3 as _s\n_s.connect('x')\n", 1)),
    "④": ("from sqlite3 import connect [as Y] считается", lambda r: r.form(
        "scripts/b.py", "from sqlite3 import connect\nfrom sqlite3 import connect as go\nconnect('x')\ngo('y')\n", 2)),
    "⑤": ("dryrun.connect считается", lambda r: r.form("scripts/c.py", "import dryrun\ndryrun.connect('x', True)\n", 1)),
    "⑥": ("присвоенный псевдоним: считаются его вызовы, а не присваивание", lambda r: r.form(
        "scripts/d.py", "import sqlite3\nf = sqlite3.connect\ng = f\nf('x')\ng('y')\n", 2)),
    "⑦": ("функция открытия отдана дальше без вызова — одно место", lambda r: r.form(
        "scripts/e.py", "import functools\nimport sqlite3\nopen_db = functools.partial(sqlite3.connect, timeout=5)\n", 1)),
    "⑧": (".cs: new SqliteConnection(…) обеими записями; комментарий и строка — нет", lambda r: r.form(
        "src/App/Db.cs", 'var a = new SqliteConnection(s);\nSqliteConnection b = new(s);\n// new SqliteConnection(s)\n/* new SqliteConnection(s) */\n'
                         'var url = "http://x"; var t = "new SqliteConnection(s)";\n', 2)),
    "⑨": ("не база контура: «:memory:» буквами, клиент службы, сеть, пояснения, пометки типа", not_a_base),
    "⑩": ("вне суда: шаги схемы, приёмки, тесты, помощник стендов, служба; строка о таком файле — находка", out_of_scope),
    "⑪": ("файл открывает базу, а строки нет — находка", lambda r: r.finds(
        ("scripts/new.py открывает базу сам (мест 1, строки файла 2)", "в перечне его нет"), {"scripts/new.py": ONE})),
    "⑫": ("мест стало больше — находка", lambda r: r.finds(
        ("vnext/tools/keeper.py", "мест открытия базы стало больше: в перечне 1, в файле 2"), {"vnext/tools/keeper.py": SAMPLE["scripts/reader.py"]})),
    "⑬": ("мест стало меньше — перечень отстал", lambda r: r.finds(
        ("scripts/reader.py", "перечень отстал: в перечне мест 2, в файле 1", "Поправь число"), {"scripts/reader.py": ONE})),
    "⑭": ("открытий не осталось — вычеркни строку", lambda r: r.finds(
        ("scripts/reader.py", "перечень отстал", "вычеркни строку"), {"scripts/reader.py": "X = 1\n"})),
    "⑮": ("строка без файла — находка", lambda r: r.finds(("scripts/gone.py", "файла нет"), rows=(*ROWS, "scripts/gone.py · перенести · мест 1"))),
    "⑯": ("файл назван дважды — находка", lambda r: r.finds(("scripts/reader.py", "повтор"), rows=(*ROWS, ROWS[0]))),
    "⑰": ("вид неизвестен — находка", lambda r: r.finds(
        ("вид неизвестен: «потом»",), {"scripts/h.py": ONE}, (*ROWS, "scripts/h.py · потом · мест 1 · причина есть"))),
    "⑱": ("у «остаётся» и у «снять» нет причины — находка", no_reason),
    "⑲": ("нет перечня, дерева, числа мест или файл не разобран — код 2, а не «прошла»", not_started),
    "⑳": ("счёт видит открытия в дочернем процессе: программа, место, сколько раз", child_counted),
    "㉑": ("--db: чужая база и база в памяти не считаются, путь сличается полным", other_base),
    "㉒": ("адреса file:… и file:///… с %-последовательностями сводятся к тому же файлу", address_form),
    "㉓": ("беда внутри счёта не роняет программу, которую меряют", hook_is_harmless),
    "㉔": ("прежний PYTHONPATH остаётся", old_path_kept),
    "㉕": ("считать нечем — код 2, а не «открытий ноль»", not_counted),
    "㉖": ("команда кончилась не нулём — код 1 и её код назван", failed_command),
    "㉗": ("несколько команд из файла — в одной таблице", commands_file),
}
COUNTER_CASES = "⑳㉑㉒㉓㉔㉕㉖㉗"


def run_cases(run, names):
    """{случай: (прошёл, подробность)}; None вместо «прошёл» — программа упала."""
    results = {}
    for name in names:
        try:
            results[name] = CASES[name][1](run)
        except Exception as e:  # noqa: BLE001 — падение копии с поломкой — отдельный исход, а не конец приёмки
            results[name] = (None, f"трассировка: {e.__class__.__name__}: {e}")
    return results


def run_break(stand, name):
    """(поймана, подробность): копия программы с поломкой, случаи этой программы."""
    file, anchor, change, expected = BREAKS[name]
    tool = next(p for p in (GUARD, OPENS, COUNTER) if p.name == file)
    text = tool.read_text(encoding="utf-8")
    if text.count(anchor) != 1:
        return False, f"поломка не применилась: образец найден {text.count(anchor)} раз (ждём 1)"
    home = stand / f"tool-{name}"
    for source in (GUARD, OPENS, COUNTER):
        put(home / source.relative_to(PACK), text.replace(anchor, change) if source is tool else source.read_text(encoding="utf-8"))
    names = [c for c in CASES if (c in COUNTER_CASES) == (tool is COUNTER) and c != "①"]      # ① судит настоящий пакет
    results = run_cases(Run(stand / f"break-{name}", *(home / p.relative_to(PACK) for p in (GUARD, COUNTER))), names)
    fell = [c for c, (ok, _d) in results.items() if not ok]
    crashed = [c for c in fell if results[c][0] is None]
    detail = f"провалились {' '.join(fell) or 'никто'}, ждали ровно {expected}" + (f", упали с трассировкой {' '.join(crashed)}" if crashed else "")
    return fell == [expected] and not crashed, detail + "".join(f"\n   {c}: {results[c][1][:200]}" for c in fell)


def main():
    ap = argparse.ArgumentParser(description="Приёмка guard-wall-readers.py и count-db-opens.py")
    ap.add_argument("--break", dest="only", choices=sorted(BREAKS), help="прогнать одну нарочную поломку вместо всех")
    a = ap.parse_args()
    missing = [p.name for p in (GUARD, OPENS, COUNTER, LIST) if not p.is_file()]
    if missing:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {GUARD.parent} нет {', '.join(missing)} — мерить нечего")
    stand = mezo_stand.new("bite-wall-readers-")
    try:
        results = run_cases(Run(stand / "clean"), CASES)
        for name, (ok, detail) in results.items():
            print(f"{'✅' if ok else '🔴'} {name} {CASES[name][0]}\n   {plain(detail)}")
        names, caught = [a.only] if a.only else list(BREAKS), 0
        for name in names:
            ok, detail = run_break(stand, name)
            caught += ok
            print(f"{'✅' if ok else '🔴'} нарочная поломка «{name}»: {plain(detail)}")
    finally:
        mezo_stand.release(stand)  # уборка отложена до исхода прогона
    passed = sum(ok is True for ok, _d in results.values())
    good = passed == len(CASES) and caught == len(names)
    print(f"\n{'✅ ПРИНЯТО' if good else '🔴 НЕ ПРИНЯТО'} — случаев прошло {passed} из {len(CASES)}, нарочных поломок поймано {caught} из {len(names)}")
    return 0 if good else 1


def plain(text):
    """Знаки исхода из чужого вывода убраны: в этом выводе их считают."""
    return text.replace("✅ ", "").replace("🔴 ", "")


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
