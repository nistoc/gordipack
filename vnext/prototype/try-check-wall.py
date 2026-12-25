# -*- coding: utf-8 -*-
"""Разовый запуск, в пакет не входит: разделы общей приёмки службы о чтении хранилища — на двух свежих контурах."""
import json, os, sqlite3, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand
PACK = Path(__file__).resolve().parents[2]
root = Path(mezo_stand.new("try-check-wall-"))
contours = []
for name in ("atlas", "atlas-stand"):
    made = root / name / ".mezosync"
    done = subprocess.run([sys.executable, str(PACK / "scripts/init-group.py"), "--name", name, "--path", str(made), "--domain", "data-platform",
                           "--roles", "coord", "core", "proto"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        print(done.stdout[-3000:], done.stderr[-3000:]); sys.exit("контур не собран")
    con = sqlite3.connect(made / "mezosync.db")      # init-group.py часа установки не пишет — его пишет обновление
    con.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('template_recorded_at', '2026-12-25 07:00 UTC')")
    con.commit(); con.close()
    contours.append({"id": name, "title": name, "storage": (made / "mezosync.db").as_posix(),
                     "tools": {"runtime": (made / "scripts").as_posix(), "vnext": (PACK / "vnext/prototype").as_posix()}})
manifest = root / "gordi-contours.json"
manifest.write_text(json.dumps({"manifest": "gordi-contours/1", "python": sys.executable, "limits": {"timeout_seconds": 120, "max_output_chars": 60000},
                                "contours": contours}, ensure_ascii=False, indent=1), encoding="utf-8")
bad = 0
built = subprocess.run(["dotnet", "build", str(PACK / "vnext/service/GordiWall"), "-c", "Release", "-o", str(root / "svc"), "--nologo"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")      # из git: в сборке стоит commit
if built.returncode:
    print(built.stdout[-3000:]); sys.exit("служба не собрана")
exe = root / "svc" / ("gordi-wall" + (".exe" if os.name == "nt" else ""))
for key in sys.argv[1:] or ["--only-e3p2", "--only-e3p4", "--only-e3p5"]:
    done = subprocess.run([sys.executable, str(PACK / "vnext/service/acceptance/check-wall.py"), "--contours", str(manifest), "--exe", str(exe),
                           "--out", str(root / key.strip("-"))], capture_output=True, text=True, encoding="utf-8", errors="replace") if key == "--all" else \
        subprocess.run([sys.executable, str(PACK / "vnext/service/acceptance/check-wall.py"), key, "--contours", str(manifest), "--exe", str(exe),
                        "--out", str(root / key.strip("-"))], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(f"═══ check-wall.py {key}: код {done.returncode}\n{done.stdout}\n{done.stderr[-3000:]}")
    bad = bad or done.returncode
sys.exit(bad)
