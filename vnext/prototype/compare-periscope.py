# -*- coding: utf-8 -*-
"""Сличение (вне выпуска): прежний Перископ (коммит fc45944) и новый на одной базе — тела ответов и время."""
import importlib.util, os, re, shutil, sqlite3, statistics, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent
PACK = HERE.parents[1]
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("bite", HERE / "bite-periscope-read.py")
bite = importlib.util.module_from_spec(spec); spec.loader.exec_module(bite)
import mezo_stand, mezo_wall
Path(__file__).unlink()          # своей строки в перечнях пакета у этой программы нет
CLOCKS = re.compile(rb'"(nowUtc|lastRefreshUtc|lastChangeDetectedUtc|builtAtUtc)":"[^"]*"')
MORE = ["/tasks?status=open&role=STAND", "/tasks?status=all&track=none", "/tasks?track=all", "/tasks?status=dropped", "/tasks?missingCriterion=true&track=набор",
        "/tasks/grouped?role=STAND", "/tasks/grouped?role=НЕТ", "/tasks/2", "/tasks/700", "/tasks/99999", "/messages?limit=200", "/messages?limit=200&offset=200",
        "/messages?limit=0", "/messages?limit=9999", "/messages?offset=100000", "/messages?source=live&limit=5", "/messages?role=STAND&priority=normal&search=ё",
        "/messages?search=100%25", "/messages?search=a_b", "/messages?search=C:\\temp", "/messages?search='", "/messages/1", "/messages/900", "/messages/99999"]

def raw(p, path):
    url = f"http://127.0.0.1:{p.port}/api{urllib.parse.quote(path, safe='/?&=%')}"
    s = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=60) as r: code, body = r.status, r.read()
    except urllib.error.HTTPError as e: code, body = e.code, e.read()
    return code, CLOCKS.sub(b'"\\1":0', body), (time.perf_counter() - s) * 1000

root = mezo_stand.new("compare-")
subprocess.run(["git", "-C", str(PACK), "archive", "-o", str(root / "old.tar"), "fc45944", "src"], check=True)
shutil.unpack_archive(str(root / "old.tar"), str(root / "old"))
print(mezo_wall.check_build_memory())
b = subprocess.run(["dotnet", "build", "Gordi.Periscope.Api.csproj", "-c", "Release", "--nologo", "-v:q", "-nodeReuse:false"], cwd=root / "old/src/Gordi.Periscope.Api", capture_output=True, text=True)
print("прежний Перископ: сборка", b.returncode, "" if b.returncode == 0 else b.stdout[-3000:])
old = root / "old/src/Gordi.Periscope.Api/bin/Release/net10.0/Gordi.Viewer.Api.dll"
new = bite.build(root / "app")
stand = bite.Stand(root, mezo_wall.locate(__file__))
con = sqlite3.connect(stand.db)
con.executemany("INSERT INTO messages (writer_role, timestamp, body_md, tags, priority) VALUES (?, ?, ?, '[]', 'normal')",
                [("STAND" if i % 3 else "COORD", f"2026-11-{i % 28 + 1:02} 09:00:00", f"большая записка {i} " + "слово ё a_b " * 170) for i in range(5000)])
con.commit(); con.close()
ci = Path(os.environ["GITHUB_WORKSPACE"]) / ".mezosync" / "mezosync.db"
questions = [q for qs in bite.ROUTES.values() for q, _ in qs] + [q for q, _ in bite.VALUES] + MORE
questions = list(dict.fromkeys(questions))
total = different = 0
for name, db in (("стенд, 5025 записок и 700 карточек", stand.db), ("база другого устройства", stand.loose), ("свежий контур CI", ci), ("файл не база", stand.alien)):
    with bite.Periscope(old, root / "old.log", db) as a, bite.Periscope(new, root / "new.log", db) as z:
        bad, words = [], 0
        for q in questions:
            x, y = raw(a, q), raw(z, q)
            if x[0] >= 500 and y[0] == 503:
                words += 1          # отказ базы: прежний молчал кодом 500 или говорил словами своей библиотеки
                if name != "файл не база": print("  отказ", q, x[0], x[1].decode()[-200:], "→", y[0], y[1].decode()[-200:])
            elif x[:2] != y[:2]:
                i = next((i for i, (m, n) in enumerate(zip(x[1], y[1])) if m != n), min(len(x[1]), len(y[1])))
                bad.append(f"  {q}: {x[0]}/{y[0]} · прежний …{x[1][max(0, i-60):i+160].decode('utf-8', 'replace')} · новый …{y[1][max(0, i-60):i+160].decode('utf-8', 'replace')}")
        if db != stand.alien: total += len(questions); different += len(bad)
        print(f"— {name}: вопросов {len(questions)}, разных тел {len(bad)}, отказов у обоих {words}" + "".join("\n" + b for b in bad))
        if db != stand.db: continue
        print("медиана 15, мс: адрес · прежний · новый")
        for q in ["/health", "/sources", "/overview", "/schema", "/roles", "/rules", "/pool", "/tracks", "/tasks", "/tasks/grouped", "/tasks/history", "/tasks/1", "/messages", "/messages?limit=200", "/messages?search=100%25", "/messages/1", "/writers"]:
            t = {0: [], 1: []}
            for _ in range(15):
                for i, p in enumerate((a, z)): t[i].append(raw(p, q)[2])
            print(f"  {q} · {statistics.median(t[0]):.0f} · {statistics.median(t[1]):.0f}")
        t = {0: [], 1: []}
        for _ in range(15):
            for i, p in enumerate((a, z)):
                s = time.perf_counter(); con = sqlite3.connect(stand.db); con.execute("UPDATE meta SET value = ? WHERE key='group_name'", (str(s),)); con.commit(); con.close()
                said = p.ask("/refresh", {}); t[i].append((time.perf_counter() - s) * 1000)
                assert said[0] == 200 and p.ask("/overview")[1]["groupName"] == str(s), said
        print(f"  пересборка снимка (POST /refresh) · {statistics.median(t[0]):.0f} · {statistics.median(t[1]):.0f}")
print(f"ИТОГ сличения: вопросов {total}, разных тел {different}")
# настоящая старая служба
subprocess.run(["git", "-C", str(PACK), "archive", "-o", str(root / "s.tar"), "4e9f4c8", "vnext/service"], check=True)
shutil.unpack_archive(str(root / "s.tar"), str(root / "s")); (root / "sb").mkdir()
mezo_wall._build_from_sources(root / "s/vnext/service", None, root / "sb", print)
with bite.Periscope(new, root / "new.log", stand.db, "--wall", root / "sb" / mezo_wall.EXE_NAME) as p:
    print("на старой службе 4e9f4c8:", p.ask("/health")); print(p.ask("/overview")); print(p.ask("/messages"))
# прежние проверки против нового Перископа
with bite.Periscope(new, root / "new.log", stand.db) as p:
    r = subprocess.run([sys.executable, str(HERE / "check-viewer-readonly.py"), "--api", f"http://127.0.0.1:{p.port}", "--expect-db", str(stand.db)], capture_output=True, text=True, encoding="utf-8")
    print("check-viewer-readonly.py: код", r.returncode); print(r.stdout[-1500:], r.stderr[-500:])
home = root / "seeded" / ".mezosync"; home.mkdir(parents=True); bite.seed(home / "mezosync.db")
r = subprocess.run([sys.executable, str(HERE / "bite-periscope-steps-births.py")], capture_output=True, text=True, encoding="utf-8", env={**os.environ, "MEZO_CONTAINER": str(root / "seeded"), "MEZO_TEMPLATE": str(PACK)})
print("bite-periscope-steps-births.py на базе с карточками: код", r.returncode); print(r.stdout[-3500:], r.stderr[-500:])
sys.exit(mezo_stand.finish(1 if different else 0))
