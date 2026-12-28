# -*- coding: utf-8 -*-
"""Настоящий путь контура: установленная сегодня версия → новый выпуск → возврат. Служба настоящая. python real_way.py dec13|dec08|dec24|dec25 <новый commit>"""
import json, os, re, shutil, sqlite3, subprocess, sys, time
from pathlib import Path

W = Path(os.environ["GITHUB_WORKSPACE"]).resolve()
PACK, LOGS, WHAT, NEW = W / "pack", W / "logs", sys.argv[1], sys.argv[2]
LOGS.mkdir(exist_ok=True)
OLD = {"dec13": "1e3cf8913aec", "dec08": "26f5e73", "dec24": "947685a26dfe", "dec25": "364c8ec"}[WHAT]
BACK = WHAT == "dec25"            # версия уже умеет возвращаться
C = W / f"contour-{WHAT}"
M = C / ".mezosync"
T = M / "scripts"
DB = M / "mezosync.db"
SECOND = C / "vnext-tools"
env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
for k in ("MEZO_CONTAINER", "MEZO_DB", "MEZO_LIVE_DB", "MEZO_WALL_READY_BUILD"):
    env.pop(k, None)
n, bad = 0, []


def base():
    """Сама база: при отказе чтения она лежит за указателем."""
    moved = M / "wall" / "base" / "mezosync.db"
    return moved if moved.is_file() and moved.stat().st_size else DB


def hooks(label):
    """Какие строки hook пакета стоят в настройках контура."""
    p = C / ".claude" / "settings.json"
    said = json.loads(p.read_text(encoding="utf-8")).get("hooks", {}) if p.exists() else {}
    own = {event: sum("mezo_hooks" in json.dumps(x) or ".mezosync" in json.dumps(x) for x in rows) for event, rows in said.items()}
    print(f"   ⚙️ {label}: строки hook в settings.json: {own or 'нет'}")
    for rows in said.values():                          # строка, файла которой нет, остановила бы и команды, и сообщения
        for path in re.findall(r"vnext-tools/hook-[a-z-]+[.]py", json.dumps(rows)):
            print(f"   {'✅' if (C / path).is_file() else '🔴'} {label}: прежняя строка зовёт {path}")
            bad.extend([] if (C / path).is_file() else [f"{label}: строка hook без файла {path}"])
    return sum(own.values())


def probes(label):
    """Пробы из порядка обновления: каждая — код 0 и ничего не пишет."""
    run(f"{label}: проба записки", 0, sys.executable, T / "write-message.py", "--role", "CORE", "--to", "CORE", "--body", "проба", "--dry-run", role="CORE", show=2)
    run(f"{label}: лента заголовками", 0, sys.executable, T / "read-messages.py", "--role", "CORE", "--index", role="CORE", show=2)
    run(f"{label}: память подтверждена", 0, sys.executable, T / "save-phoenix.py", "--role", "CORE", "--section", "state", "--confirm", "--dry-run", role="CORE", show=2)
    run(f"{label}: улучшения", 0, sys.executable, T / "improve.py", "list", role="CORE", show=2)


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
    c = sqlite3.connect(f"file:{base().as_posix()}?mode=ro", uri=True)
    row = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    c.close()
    return row[0] if row else None


def state(label):
    cur = M / "wall" / "current.txt"
    c = sqlite3.connect(f"file:{base().as_posix()}?mode=ro", uri=True)
    trig = c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='trigger' AND sql LIKE '%gordi_wall_writes_only%'").fetchone()[0]
    steps = c.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
    c.close()
    print(f"   ⚙️ {label}: версия {meta('template_commit')} · час {meta('template_recorded_at')} · прежняя {str(meta('template_previous'))[:140]} · "
          f"сборка {cur.read_text().strip() if cur.exists() else 'нет'} · триггеров отказа {trig} · шагов схемы {steps}")


DRAFTS = ("feed", "feed-index", "phoenix-vnext", "write-message-vnext", "phoenix-machine-layer", "cursor-advance", "migrate-addressee",
          "migrate-addressee-vnext", "fix-phoenix-slashes", "bite-addressee", "bite-closure", "bite-cursor", "bite-phoenix")


def drafts():
    """Старые черновики и их приёмки, что лежат у контура."""
    return sorted(p for folder in (SECOND, T) for p in folder.glob("*.py") if p.stem in DRAFTS)


def told(label, text, piece, want=True):
    ok = (piece in text) is want
    bad.extend([] if ok else [f"{label}: {piece}"])
    print(f"{'✅' if ok else '🔴'} {label}: «{piece}» {'названо' if piece in text else 'не названо'}, ждали {'названо' if want else 'не названо'}")


def ask_hook(label, command, denied):
    """Команду Bash судит hook контура — ровно той строкой, что стоит в его настройках."""
    said = json.loads((C / ".claude" / "settings.json").read_text(encoding="utf-8"))["hooks"].get("PreToolUse", [])
    event = {"hook_event_name": "PreToolUse", "session_id": "proba", "cwd": str(C), "transcript_path": str(LOGS / "нет.jsonl"),
             "tool_name": "Bash", "tool_input": {"command": command}}
    out = ""
    for row in said:
        for hook in row["hooks"]:
            argv = [hook["command"], *(a.replace("${CLAUDE_PROJECT_DIR}", str(C)) for a in hook.get("args", []))]
            if len(argv) == 1:
                continue
            r = subprocess.run(argv, input=json.dumps(event), cwd=C, env={**env, "CLAUDE_PROJECT_DIR": str(C)}, capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            out += r.stdout + r.stderr
            bad.extend([] if r.returncode == 0 else [f"{label}: hook вышел с кодом {r.returncode}"])
    got = '"deny"' in out
    bad.extend([] if got is denied else [label])
    print(f"{'✅' if got is denied else '🔴'} {label}: {'отказ' if got else 'проходит'}, ждали {'отказ' if denied else 'проходит'} · {out[:260]}")


mark = [0]


def work(label):
    """Обычная работа ролей: память, записка, чтение, карточка, правило — каждой своей командой."""
    mark[0] += 1
    k = mark[0]
    f = LOGS / f"mem-{WHAT}-{k}.md"
    f.write_text("".join(f"## Запись {i} пробы {k}\n\nСостояние {i} пробы {k}: проверяется путь обновления, строка для объёма раздела.\n\n" for i in range(6 + k)), encoding="utf-8")
    d = LOGS / f"done-{WHAT}-{k}.md"
    d.write_text("Проба кончается кодом 0.\n", encoding="utf-8")
    c = sqlite3.connect(f"file:{base().as_posix()}?mode=ro", uri=True)
    v = c.execute("SELECT MAX(id) FROM phoenix_history WHERE role='CORE' AND section='state'").fetchone()[0]
    c.close()
    seen = ["--expect-version", v] if v else []
    run(f"{label}: память", 0, sys.executable, T / "save-phoenix.py", "--role", "CORE", "--section", "state", "--file", f, "--actor", "CORE", *seen, role="CORE", show=4)
    run(f"{label}: записка", 0, sys.executable, T / "write-message.py", "--role", "CORE", "--to", "STUD", "--body", f"Проба {k}: путь обновления. {f.name}", role="CORE", show=3)
    run(f"{label}: чтение ленты", 0, sys.executable, T / "read-messages.py", "--role", "STUD", role="STUD", show=2)
    run(f"{label}: карточка", 0, sys.executable, T / "backlog.py", "add", "--role", "CORE", "--actor", "CORE", "--title", f"Проба {k}", "--body", "тело пробы",
        "--done-when-file", d, role="CORE", show=2)
    run(f"{label}: память прочитана", 0, sys.executable, T / "read-phoenix.py", "--role", "CORE", role="CORE", show=2)
    c = sqlite3.connect(f"file:{base().as_posix()}?mode=ro", uri=True)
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
if not BACK:
    SECOND.mkdir()
    for p in (src / "vnext/prototype").glob("*"):
        if p.is_file():
            shutil.copy2(p, SECOND / p.name)
    paths = M / "local" / "paths.json"
    paths.parent.mkdir(exist_ok=True)
    said = json.loads(paths.read_text(encoding="utf-8")) if paths.exists() else {}
    paths.write_text(json.dumps({**said, "container": str(C), "prototype_install_dir": "vnext-tools"}, ensure_ascii=False, indent=1), encoding="utf-8")
    run("отпечатки второго каталога записаны", 0, sys.executable, T / "update-tools.py", "--source", src, "--record-only", show=4)
    settings = C / ".claude" / "settings.json"          # прежние строки hook — как у контура, который ставил их руками
    settings.parent.mkdir(exist_ok=True)
    was = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
    for event, name in (("PreToolUse", "hook-pipe-tool-output"), ("PostToolUse", "hook-shared-repo-guard"), ("UserPromptSubmit", "hook-unread-digest")):
        was.setdefault("hooks", {}).setdefault(event, []).append(
            {"hooks": [{"type": "command", "command": f'python "$CLAUDE_PROJECT_DIR/vnext-tools/{name}.py"'}]})
    settings.write_text(json.dumps(was, ensure_ascii=False, indent=2), encoding="utf-8")
state("до обновления")
hooks("до обновления")
work("до обновления")
UP = [sys.executable, T / "update-tools.py", "--source", PACK]
run("план обновления", 0, *UP, "--rev", NEW, show=15)
left = drafts()
print(f"   ⚙️ до обновления: старых черновиков и их приёмок у контура {len(left)}")
run("обновление", 0, *UP, "--rev", NEW, "--apply", show=25)
if drafts() != left:
    bad.append("обновление само тронуло старые черновики")
state("после обновления")
hooks("после обновления")
run("обновление второй раз", 0, *UP, "--rev", NEW, "--apply", show=12)
state("после второго раза")
if not BACK:
    known = {p.stem for p in (src / "scripts/migrations").glob("2026*.py")}   # свежая база прежней версии их уже содержит
    c = sqlite3.connect(f"file:{base().as_posix()}?mode=ro", uri=True)   # брошенное незакрытым держало бы базу до уборки памяти Python
    have = {r[0] for r in c.execute("SELECT version FROM schema_migrations")}
    c.close()
    for step in sorted((T / "migrations").glob("2026*.py")):
        if step.stem not in have | known and step.stem != "20261203-wall-write-guard":
            run(f"шаг схемы {step.stem}", 0, sys.executable, step, show=4)
    run("свод правил: план", None, sys.executable, T / "rules-from-pack.py", "--source", PACK, show=10)
if not hooks("перед работой"):
    bad.append("hook пакета в settings.json не встали")
work("после обновления")
probes("после обновления")
ask_hook("python без программы", "cd x && python -X utf8 - < /dev/null; echo ok", True)
ask_hook("python с программой", "python -X utf8 file.py; python - <<'EOF'\nprint(1)\nEOF", False)
run("сверка установки", 0, sys.executable, T / "verify-install.py", show=14)
run("счёт внутренних слов", 0, sys.executable, T / "clean-words.py", "check", "--record", "--role", "COORD", role="COORD", show=4)
run("копия базы", None, sys.executable, T / "backup-db.py", "--apply", role="COORD", show=6)
run("общий прогон", None, sys.executable, T / "guard-all.py", "--full", show=40)
guard, read = T / "migrations/20261203-wall-write-guard.py", T / "read-guard.py"
run("отказ записи: что будет", None, sys.executable, guard, "--dry-run", show=20)
run("отказ записи включён", 0, sys.executable, guard, show=12)
state("отказ записи включён")
work("с отказом записи")


def foreign(label, sql, write):
    r = subprocess.run([sys.executable, "-c", "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print(c.execute(sys.argv[2]).fetchall()); c.commit()", str(DB), sql],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(f"{'✅' if r.returncode else '🔴'} {label}: {r.stderr.strip().splitlines()[-1][:230] if r.stderr.strip() else 'ПРОШЛО'}")
    bad.extend([] if r.returncode else [label])


foreign("запись мимо службы отказана", "UPDATE phoenix SET body='x'", True)
_, words = run("отказ чтения: условия", 0, sys.executable, read, "--dry-run", show=12)
for p in drafts():
    if not p.stem.startswith("bite-"):
        told("отказ чтения называет черновик", words, p.name)
run("отказ чтения включён", 0, sys.executable, read, show=8)
state("оба отказа")
foreign("чтение мимо службы отказано", "SELECT count(*) FROM messages", False)
work("с обоими отказами")
probes("с обоими отказами")
run("копия базы при отказе чтения", None, sys.executable, T / "backup-db.py", "--apply", role="COORD", show=6)
run("обновление на ту же версию при отказе чтения", 0, *UP, "--rev", NEW, "--apply", show=8)
run("общий прогон при обоих отказах", None, sys.executable, T / "guard-all.py", "--full", show=25)
away = ["--back"] if BACK else ["--rev", OLD]
run("назад при включённом отказе чтения", 1, *UP, *away, "--apply", show=12)
state("назад отказано")
run("отказ чтения снят", 0, sys.executable, read, "--remove", show=5)
run("отказ записи снят", 0, sys.executable, guard, "--remove", show=5)
state("оба отказа сняты")
if drafts():
    for p in drafts():
        p.unlink()
    _, words = run("обновление после ручной уборки черновиков", 0, *UP, "--rev", NEW, "--apply", show=8)
    told("убранные черновики", words, "сняты с учёта")
    run("сверка установки без черновиков", 0, sys.executable, T / "verify-install.py", show=6)
if BACK:
    run("план возврата", 0, *UP, "--back", show=25)
    run("возврат", 0, *UP, "--back", "--apply", show=25)
    state("после возврата")
    hooks("после возврата")
    work("после возврата")
    run("общий прогон после возврата", None, sys.executable, T / "guard-all.py", "--full", show=25)
    run("снова вперёд", 0, *UP, "--back", "--apply", show=12)
    state("снова новая")
    hooks("снова новая")
    work("снова новая")
else:
    if WHAT == "dec08":                                 # прежний файл hook убрали руками: строка не должна вернуться
        (SECOND / "hook-unread-digest.py").unlink()
    run("назад ключом --rev", None, *UP, "--rev", OLD, "--apply", show=25)
    state("после --rev назад")
    hooks("после --rev назад")
    work("после --rev назад")
print("\nИТОГ:", "всё как ждали" if not bad else "НЕ ТАК: " + " · ".join(bad))
sys.exit(bool(bad))
