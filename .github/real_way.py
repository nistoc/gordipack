# -*- coding: utf-8 -*-
"""Настоящий путь контура: установленная сегодня версия → новый выпуск → возврат. Служба настоящая. python real_way.py old|back <новый commit>"""
import json, os, re, shutil, sqlite3, subprocess, sys, time
from pathlib import Path

W = Path(os.environ["GITHUB_WORKSPACE"]).resolve()
PACK, LOGS, WHAT, NEW = W / "pack", W / "logs", sys.argv[1], sys.argv[2]
LOGS.mkdir(exist_ok=True)
OLD = {"old": "1e3cf8913aec", "back": "59fc5287b1514a8b372d33ce46db6dce8c59712c"}[WHAT]
C = W / f"contour-{WHAT}"
M = C / ".mezosync"
T = M / "scripts"
DB = M / "mezosync.db"
SECOND = C / "vnext-tools"
env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
for k in ("MEZO_CONTAINER", "MEZO_DB", "MEZO_LIVE_DB", "MEZO_WALL_READY_BUILD"):
    env.pop(k, None)
n, bad = 0, []


def run(label, want, *cmd, role=None, show=12):
    """Вызов с ожидаемым кодом; полный вывод — в logs, в журнал — хвост."""
    global n
    n += 1
    e = {**env, **({"MEZO_ROLE": role} if role else {})}
    t = time.time()
    r = subprocess.run([str(c) for c in cmd], cwd=C if C.exists() else W, env=e, capture_output=True, text=True, encoding="utf-8", errors="replace")
    text = r.stdout + r.stderr
    (LOGS / f"{WHAT}-{n:02d}.txt").write_text(f"{label}\n{' '.join(map(str, cmd))}\nкод {r.returncode}\n\n{text}", encoding="utf-8")
    want = want if isinstance(want, tuple) else (want,)
    ok = (want[0] is None or r.returncode in want) and "Traceback" not in text
    bad.extend([] if ok else [f"{n:02d} {label}"])
    print(f"{'✅' if ok else '🔴'} {n:02d} {label}: код {r.returncode}, ждали {want}, {time.time() - t:.0f} с")
    lines = [x for x in text.splitlines() if x.strip()]
    for x in lines[-(show if ok else 45):]:
        print("      ", x[:230])
    return r.returncode, text


def meta(key):
    c = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    row = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    c.close()
    return row[0] if row else None


def state(label):
    cur = M / "wall" / "current.txt"
    c = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    trig = c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='trigger' AND sql LIKE '%gordi_wall_writes_only%'").fetchone()[0]
    steps = c.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
    c.close()
    print(f"   ⚙️ {label}: версия {meta('template_commit')} · час {meta('template_recorded_at')} · прежняя {str(meta('template_previous'))[:140]} · "
          f"сборка {cur.read_text().strip() if cur.exists() else 'нет'} · триггеров отказа {trig} · шагов схемы {steps}")


mark = [0]


def work(label):
    """Обычная работа ролей: память, записка, чтение, карточка, правило — каждой своей командой."""
    mark[0] += 1
    k = mark[0]
    f = LOGS / f"mem-{WHAT}-{k}.md"
    f.write_text("".join(f"## Запись {i} пробы {k}\n\nСостояние {i} пробы {k}: проверяется путь обновления, строка для объёма раздела.\n\n" for i in range(6 + k)), encoding="utf-8")
    d = LOGS / f"done-{WHAT}-{k}.md"
    d.write_text("Проба кончается кодом 0.\n", encoding="utf-8")
    c = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    v = c.execute("SELECT MAX(id) FROM phoenix_history WHERE role='CORE' AND section='state'").fetchone()[0]
    c.close()
    seen = ["--expect-version", v] if v else []
    run(f"{label}: память", 0, sys.executable, T / "save-phoenix.py", "--role", "CORE", "--section", "state", "--file", f, "--actor", "CORE", *seen, role="CORE", show=4)
    run(f"{label}: записка", 0, sys.executable, T / "write-message.py", "--role", "CORE", "--to", "STUD", "--body", f"Проба {k}: путь обновления. {f.name}", role="CORE", show=3)
    run(f"{label}: чтение ленты", 0, sys.executable, T / "read-messages.py", "--role", "STUD", role="STUD", show=2)
    run(f"{label}: карточка", 0, sys.executable, T / "backlog.py", "add", "--role", "CORE", "--actor", "CORE", "--title", f"Проба {k}", "--body", "тело пробы",
        "--done-when-file", d, role="CORE", show=2)
    run(f"{label}: память прочитана", 0, sys.executable, T / "read-phoenix.py", "--role", "CORE", role="CORE", show=2)
    c = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    got = c.execute("SELECT body FROM phoenix WHERE role='CORE' AND section='state'").fetchone()
    note = c.execute("SELECT body_md FROM messages ORDER BY id DESC LIMIT 1").fetchone()
    card = c.execute("SELECT title FROM backlog ORDER BY id DESC LIMIT 1").fetchone()
    c.close()
    ok = bool(got and f"пробы {k}" in got[0] and note and f"Проба {k}:" in note[0] and card and card[0] == f"Проба {k}")
    if not ok:
        bad.append(f"{label}: в базе не то, что записано")
    print(f"{'✅' if ok else '🔴'} {label}: память, записка и карточка пробы {k} лежат в базе: {ok}")


src = W / f"src-{WHAT}"
run("клон прежней версии", 0, "git", "clone", "-q", str(PACK), str(src))
run("прежняя версия", 0, "git", "-C", src, "checkout", "-q", OLD)
run("контур прежней версии", 0, sys.executable, src / "scripts/init-group.py", "--name", "real", "--path", M, "--domain", "data-platform", "--roles", "coord", "core", "stud", "taxo", show=6)
if WHAT == "old":
    SECOND.mkdir()
    for p in (src / "vnext/prototype").glob("*"):
        if p.is_file():
            shutil.copy2(p, SECOND / p.name)
    paths = M / "local" / "paths.json"
    paths.parent.mkdir(exist_ok=True)
    said = json.loads(paths.read_text(encoding="utf-8")) if paths.exists() else {}
    paths.write_text(json.dumps({**said, "container": str(C), "prototype_install_dir": "vnext-tools"}, ensure_ascii=False, indent=1), encoding="utf-8")
    run("отпечатки второго каталога записаны", 0, sys.executable, T / "update-tools.py", "--source", src, "--record-only", show=4)
state("до обновления")
work("до обновления")
UP = [sys.executable, T / "update-tools.py", "--source", PACK]
run("план обновления", 0, *UP, "--rev", NEW, show=15)
run("обновление", 0, *UP, "--rev", NEW, "--apply", show=25)
state("после обновления")
if WHAT == "old":
    run("обновление второй раз", 0, *UP, "--rev", NEW, "--apply", show=12)
    state("после второго раза")
    known = {p.stem for p in (src / "scripts/migrations").glob("2026*.py")}   # свежая база прежней версии их уже содержит
    have = {r[0] for r in sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True).execute("SELECT version FROM schema_migrations")}
    for step in sorted((T / "migrations").glob("2026*.py")):
        if step.stem not in have | known and step.stem != "20261203-wall-write-guard":
            run(f"шаг схемы {step.stem}", 0, sys.executable, step, show=4)
    run("свод правил: план", None, sys.executable, T / "rules-from-pack.py", "--source", PACK, show=10)
work("после обновления")
run("общий прогон", None, sys.executable, T / "guard-all.py", "--full", show=40)
guard = T / "migrations/20261203-wall-write-guard.py"
run("отказ: что будет", None, sys.executable, guard, "--dry-run", show=20)
run("отказ включён", 0, sys.executable, guard, show=12)
state("отказ включён")
work("с отказом")
r = subprocess.run([sys.executable, "-c", "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute(\"UPDATE phoenix SET body='x'\"); c.commit()", str(DB)], capture_output=True, text=True, encoding="utf-8")
print(f"{'✅' if r.returncode else '🔴'} запись мимо службы отказана: {r.stderr.strip().splitlines()[-1][:230] if r.stderr.strip() else 'НЕТ'}")
bad.extend([] if r.returncode else ["запись мимо службы прошла"])
if WHAT == "back":
    run("возврат при включённом отказе", 1, *UP, "--back", "--apply", show=10)
    state("возврат отказан")
else:
    run("возврат без записанной версии", 2, *UP, "--back", "--apply", show=8)
run("отказ снят", 0, sys.executable, guard, "--remove", show=5)
state("отказ снят")
if WHAT == "back":
    run("план возврата", 0, *UP, "--back", show=25)
    run("возврат", 0, *UP, "--back", "--apply", show=25)
    state("после возврата")
    work("после возврата")
    run("общий прогон после возврата", None, sys.executable, T / "guard-all.py", "--full", show=25)
    run("снова вперёд", 0, *UP, "--back", "--apply", show=12)
    state("снова новая")
    work("снова новая")
else:
    run("назад ключом --rev", None, *UP, "--rev", OLD, "--apply", show=25)
    state("после --rev назад")
    work("после --rev назад")
print("\nИТОГ:", "всё как ждали" if not bad else "НЕ ТАК: " + " · ".join(bad))
sys.exit(bool(bad))
