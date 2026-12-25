# -*- coding: utf-8 -*-
"""Шаги задания Python из ci.yml, выбранные по номерам: каждый исполняется, даже если прежний провалился. Только для пробной ветки."""
import os, re, subprocess, sys, time
from pathlib import Path
import yaml
ws, temp = os.environ["GITHUB_WORKSPACE"], os.environ["RUNNER_TEMP"]
jobs = yaml.safe_load(Path(ws, "pack/.github/workflows/ci.yml").read_text(encoding="utf-8"))["jobs"]
steps = [j for j in jobs.values() if "Python" in str(j.get("name"))][0]["steps"]
fill = lambda s: s.replace("${{ github.workspace }}", ws).replace("${{ runner.temp }}", temp)
logs = Path(ws, "logs"); logs.mkdir(exist_ok=True)
bad = 0
for n in map(int, sys.argv[1].split(",")):
    step = steps[n]
    text = fill(step["run"])
    assert "${{" not in text, text
    env = {**os.environ, **{k: fill(str(v)) for k, v in (step.get("env") or {}).items()}}
    start = time.time()
    try:
        done = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", text], cwd=Path(ws, step.get("working-directory", ".")), env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=2400)
        code, out = done.returncode, done.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        code, out = 124, (e.stdout or b"").decode("utf-8", "replace")
    Path(logs, f"step-{n:02d}.txt").write_text(step.get("name", "") + "\n" + out, encoding="utf-8")
    print(f"── шаг {n} {step.get('name')}: код {code}, секунд {time.time() - start:.0f}, 🔴 {out.count('🔴')}", flush=True)
    if code:
        bad = 1
        print("\n".join([l[:400] for l in out.splitlines() if "🔴" in l][:40] + ["…"] + [l[:400] for l in out.splitlines()[-25:]]), flush=True)
print("── конец шагов", flush=True)
sys.exit(bad)
