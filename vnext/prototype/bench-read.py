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
    con.execute("INSERT INTO phoenix_records (role, section, subject, body, body_chars, ord, created_by) VALUES ('CORE','state',?,?,?,?,'CORE')",
                (f"предмет {i} {words[i % 14]}", text, len(text), i)) if i < 800 else None
con.commit(); con.close()
shutil.copytree(PACK / "vnext/prototype", root / "box" / "vnext-tools", ignore=shutil.ignore_patterns("__pycache__"))   # раскладка контура: find-phoenix.py берёт там memory-archive.py
sides = {}
for side in ("old", "new"):
    folder = root / side / "scripts"
    shutil.copytree(PACK / "scripts", folder, ignore=shutil.ignore_patterns("__pycache__"))
    if side == "old":
        for name in ("db-q.py", "find-phoenix.py", "mezo_paths.py"):
            data = subprocess.run(["git", "-C", str(PACK), "show", f"{OLD_REV}:scripts/{name}"], capture_output=True, check=True).stdout
            (folder / name).write_bytes(data)
        (folder / "mezo_read.py").unlink()
    mezo_stand.give_service(PACK / "scripts", folder)
    sides[side] = folder
env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"} | {"MEZO_CONTAINER": str(root / "box"), "PYTHONUTF8": "1"}
def call(side, name, *args):
    began = time.perf_counter()
    done = subprocess.run([sys.executable, str(sides[side] / name), "--db", str(db), *args], capture_output=True, text=True, encoding="utf-8", env=env)
    return time.perf_counter() - began, done
QUERIES = ["SELECT 1", "SELECT id, writer_role, length(body_md) FROM messages ORDER BY id LIMIT 50", "SELECT * FROM rules ORDER BY rule_key",
           "SELECT role, count(*) FROM phoenix_records GROUP BY role", "SELECT id, subject, body FROM phoenix_records ORDER BY id DESC LIMIT 20",
           "SELECT name, sql FROM sqlite_master ORDER BY name", "SELECT нет FROM messages", "DELETE FROM messages", "SELECT 1; SELECT 2",
           "SELECT avg(id), max(timestamp) FROM messages", "SELECT * FROM нет_таблицы"]
SEARCH = [("карточка",), ("КАРТОЧКА",), ("карточка записка",), ("предмет 77",), ("небывальщина",), ("запис",), ("правило", "--limit", "5")]
same = other = 0
for name, sets in (("db-q.py", [(q,) for q in QUERIES] + [(q, "--limit", "100000") for q in QUERIES[1:6]]),
                   ("find-phoenix.py", [("--role", "CORE", *s) for s in SEARCH])):
    for args in sets:
        a, b = call("old", name, *args)[1], call("new", name, *args)[1]
        def clean(done, side): return (done.returncode, *(x.replace(str(sides[side]), "<скрипты>") for x in (done.stdout, done.stderr)))
        x, y = clean(a, "old"), clean(b, "new")
        if name == "find-phoenix.py":
            import re
            x, y = (tuple(re.sub(r"[\d.,]+ с\b", "<время> с", v) if isinstance(v, str) else v for v in w) for w in (x, y))
        said = (a.stdout.strip() or a.stderr.strip() or "<молчит>").splitlines()
        print(f"  {name} {' '.join(args)[:60]} · код {a.returncode} · знаков {len(a.stdout)} · {said[0][:90]} … {said[-1][:90]}")
        if "Traceback" in a.stderr or "Traceback" in b.stderr:
            sys.exit(f"замер негоден: программа упала — {(a.stderr + b.stderr)[-1500:]}")
        if x == y: same += 1
        else:
            other += 1
            print("РАЗНОЕ", name, args, "коды", x[0], y[0])
            for p, q in zip(x[1:], y[1:]):
                if p != q:
                    pl, ql = p.splitlines(), q.splitlines()
                    n = next((i for i, (u, v) in enumerate(zip(pl, ql)) if u != v), min(len(pl), len(ql)))
                    print("   было :", (pl[n:n+1] or ["<нет строки>"])[0][:300]); print("   стало:", (ql[n:n+1] or ["<нет строки>"])[0][:300])
print(f"ИТОГ: ответов равных {same}, иных {other}")
for name, args in (("db-q.py", ("SELECT 1",)), ("db-q.py", (QUERIES[2], "--limit", "100000")), ("find-phoenix.py", ("--role", "CORE", "карточка"))):
    took = {"old": [], "new": []}
    for _ in range(RUNS):
        for side in took: took[side].append(call(side, name, *args)[0])
    a, b = (statistics.median(took[s]) * 1000 for s in ("old", "new"))
    print(f"ИТОГ: {name} {args[-1][:40]}: медиана {RUNS} вызовов было {a:.0f} мс, стало {b:.0f} мс, разница {b - a:+.0f} мс")
sys.exit(0)
