# -*- coding: utf-8 -*-
"""Разовый замер, в пакет не входит: прежние db-q.py и find-phoenix.py против новых на одной базе — вывод и время вызова."""
import os, shutil, sqlite3, statistics, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand
PACK = Path(__file__).resolve().parents[2]
OLD_REV = "fc4594468c704b7645b7a413bb47bc1fefc06ed4"
RUNS = 25
root = Path(mezo_stand.new("bench-read-"))
source = Path(os.environ["GITHUB_WORKSPACE"]) / ".mezosync" / "mezosync.db"
box = root / "box" / ".mezosync"; box.mkdir(parents=True)
db = box / "mezosync.db"
mezo_stand.snapshot_db(source, db)
con = sqlite3.connect(db)
words = "карточка записка память служба чтение раздел роль правило сверка установка проверка запрос ответ база".split()
for i in range(3000):
    text = " ".join(words[(i * k + k) % len(words)] for k in range(1, 60)) + f"\nстрока {i} «кавычки» 🙂"
    con.execute("INSERT INTO messages (writer_role, body_md) VALUES (?, ?)", ("CORE", text))
    if i < 200:
        con.execute("INSERT INTO backlog (role, title, body_md, status, priority, created_by) VALUES ('CORE', ?, ?, 'open', 'normal', 'CORE')", (f"задача {i}", text))
con.commit(); con.close()
shutil.copytree(PACK / "vnext/prototype", root / "box" / "vnext-tools", ignore=shutil.ignore_patterns("__pycache__"))   # раскладка контура: find-phoenix.py берёт там memory-archive.py
sides = {}
for side in ("old", "new"):
    folder = root / side / "scripts"
    shutil.copytree(PACK / "scripts", folder, ignore=shutil.ignore_patterns("__pycache__"))
    if side == "old":
        for name in ("read-phoenix.py", "save-phoenix.py", "mezo_memory.py", "mezo_hints.py", "mezo_paths.py", "lease.py", "backlog_view.py", "machine_layer.py", "rule_status.py"):
            data = subprocess.run(["git", "-C", str(PACK), "show", f"{OLD_REV}:scripts/{name}"], capture_output=True, check=True).stdout
            (folder / name).write_bytes(data)
        (folder / "mezo_read.py").unlink()
    mezo_stand.give_service(PACK / "scripts", folder)
    sides[side] = folder
env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | {"MEZO_CONTAINER": str(root / "box"), "PYTHONUTF8": "1", "MEZO_ROLE": "CORE"}
def call(side, name, *args):
    began = time.perf_counter()
    done = subprocess.run([sys.executable, str(sides[side] / name), "--db", str(db), *args], capture_output=True, text=True, encoding="utf-8", env=env)
    return time.perf_counter() - began, done
memory = root / "state.md"
memory.write_text("## Сейчас\n" + "\n".join(f"### запись {n}\n" + " ".join(words) * 4 + "\n" for n in range(28)), encoding="utf-8")
for tag in ("первая", "вторая"):
    memory.write_text(memory.read_text(encoding="utf-8") + f"\n## Дальше\nверсия {tag}\n", encoding="utf-8")
    done = call("new", "save-phoenix.py", "--role", "CORE", "--section", "state", "--file", str(memory), "--actor", "CORE")[1]
    if done.returncode: sys.exit("память не посажена: " + done.stdout[-800:] + done.stderr[-800:])
PLAIN = (("read-phoenix.py", ("--role", "CORE")), ("read-phoenix.py", ("--role", "CORE", "--section", "state")), ("read-phoenix.py", ("--list",)),
         ("save-phoenix.py", ("--role", "CORE", "--section", "state", "--read")), ("save-phoenix.py", ("--role", "CORE", "--section", "state", "--history")),
         ("lease.py", ("status",)), ("backlog.py", ("list", "--role", "CORE")), ("role-brief.py", ("--role", "CORE")))
import re
def clean(done, side):
    said = [x.replace(str(sides[side]), "<скрипты>").replace(sides[side].as_posix(), "<скрипты>") for x in (done.stdout, done.stderr)]
    return (done.returncode, *(re.sub(r"\b\d+ (?:сек|с|мин)\b", "<время>", x) for x in said))
same = other = 0
for name, args in PLAIN:
    call("old", name, *args)                                   # подсказка, которую показывают один раз, достаётся не замеру
    a, b = call("old", name, *args)[1], call("new", name, *args)[1]
    if "Traceback" in a.stderr or "Traceback" in b.stderr:
        sys.exit(f"замер негоден: {name} упала — {(a.stderr + b.stderr)[-1500:]}")
    x, y = clean(a, "old"), clean(b, "new")
    print(f"  {name} {' '.join(args)} · коды {a.returncode} {b.returncode} · знаков {len(a.stdout)} {len(b.stdout)} · {(b.stdout.strip() or b.stderr.strip() or '<молчит>').splitlines()[0][:100]}")
    if x == y:
        same += 1
        continue
    other += 1
    for p, q in zip(x[1:], y[1:]):
        pl, ql = p.splitlines(), q.splitlines()
        for u, v in zip(pl, ql):
            if u != v:
                print("   было :", u[:300]); print("   стало:", v[:300]); break
        if len(pl) != len(ql): print("   строк было", len(pl), "стало", len(ql))
print(f"ИТОГ: ответов равных {same}, иных {other}")
for name, args in PLAIN:
    took = {"old": [], "new": []}
    for _ in range(RUNS):
        for side in took: took[side].append(call(side, name, *args)[0])
    a, b = (statistics.median(took[s]) * 1000 for s in ("old", "new"))
    print(f"ИТОГ: {name} {' '.join(args)[:50]}: медиана {RUNS} вызовов было {a:.0f} мс, стало {b:.0f} мс, разница {b - a:+.0f} мс")
sys.exit(0)
