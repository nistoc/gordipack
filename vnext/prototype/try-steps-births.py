# -*- coding: utf-8 -*-
"""Разовый запуск, в пакет не входит: приёмка линии шагов на контуре, где есть карточки и шаги (в новом контуре их нет)."""
import os, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths
MEZO = Path(mezo_paths.live_db()).parent
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


def tool(name, *args):
    done = subprocess.run([sys.executable, str(MEZO / "scripts" / name), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=ENV)
    if done.returncode:
        print(done.stdout[-3000:], done.stderr[-3000:]); sys.exit(f"контур не наполнен: {name} {args[0]} — код {done.returncode}")


body, done_when = MEZO.parent / "card.md", MEZO.parent / "done.md"
body.write_text("Карточка пробного контура.", encoding="utf-8"); done_when.write_text("Случаи приёмки прошли.", encoding="utf-8")
for n in (1, 2, 3):
    tool("backlog.py", "add", "--role", "CORE", "--actor", "CORE", "--title", f"Проба {n}", "--body-file", body, "--done-when-file", done_when)
tool("backlog.py", "claim", 1, "--actor", "CORE", "--minutes", 30, "--note", "взято")
tool("backlog.py", "comment", 2, "--actor", "CORE", "--body-file", body)
sys.exit(subprocess.run([sys.executable, str(Path(__file__).with_name("bite-periscope-steps-births.py"))], env=ENV).returncode)
