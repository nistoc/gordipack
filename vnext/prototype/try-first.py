# -*- coding: utf-8 -*-
"""Первая проба: собирается ли, что печатает старая служба на «read», отвечает ли Перископ на базе контура CI."""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.request, urllib.error, urllib.parse
from pathlib import Path
PACK = Path(__file__).resolve().parents[2]
WS = Path(os.environ["GITHUB_WORKSPACE"])
sys.path.insert(0, str(PACK / "scripts"))
import mezo_wall
box = Path(tempfile.mkdtemp(prefix="first-"))
src = box / "new"
shutil.copytree(PACK / "src" / "Gordi.Periscope.Api", src, ignore=shutil.ignore_patterns("bin", "obj"))
t = time.time()
b = subprocess.run(["dotnet", "build", "Gordi.Periscope.Api.csproj", "-c", "Release", "-m:1", "--nologo", "-v:q", "-nodeReuse:false", "-p:UseSharedCompilation=false"],
                   cwd=src, capture_output=True, text=True, encoding="utf-8", errors="replace", env=mezo_wall._dotnet_env())
print("сборка", b.returncode, round(time.time() - t), "с"); print(b.stdout[-6000:], b.stderr[-1500:])
out = src / "bin" / "Release" / "net10.0"
print(sorted(p.name for p in out.rglob("*") if p.is_file()))
# старая служба
old = box / "old"
old.mkdir()
tar = subprocess.run(["git", "-C", str(PACK), "archive", "4e9f4c8", "vnext/service"], capture_output=True)
print("archive", tar.returncode, tar.stderr[:300]); (box / "old.tar").write_bytes(tar.stdout)
shutil.unpack_archive(str(box / "old.tar"), str(old))
exe = None
try:
    built = box / "oldbuild"; built.mkdir()
    mezo_wall._build_from_sources(old / "vnext" / "service", None, built, print)
    exe = built / mezo_wall.EXE_NAME
    for cwd, env in ((built, {}), (box, {"GORDI_CONTRACT": str(old / "vnext/service/contract/gordi-contract.json")}),
                     (box, {"GORDI_CONTRACT": str(old / "vnext/service/contract/gordi-contract.json"), "GORDI_CONTOURS": str(old / "vnext/service/contour/gordi-contours.example.json")})):
        r = subprocess.run([str(exe), "read"], input=b'{"protocol": 1}\n', capture_output=True, cwd=cwd, env={**os.environ, **env}, timeout=60)
        print("старая служба на read:", env and list(env), "код", r.returncode, "вывод", r.stdout.decode()[:300], "ошибки", r.stderr.decode()[:500])
except Exception as e:
    print("старая служба не собралась:", e)
if b.returncode: sys.exit(1)
def serve(*args):
    p = subprocess.Popen(["dotnet", str(out / "Gordi.Viewer.Api.dll"), *args], stdout=open(box / "log.txt", "ab"), stderr=subprocess.STDOUT)
    return p
def get(port, path):
    s = time.perf_counter()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api{path}", timeout=60) as r: code, body = r.status, r.read()
    except urllib.error.HTTPError as e: code, body = e.code, e.read()
    except Exception as e: code, body = 0, repr(e).encode()
    return code, body.decode("utf-8", "replace"), round((time.perf_counter() - s) * 1000)
db = WS / ".mezosync" / "mezosync.db"
print(sorted(x.name for x in db.parent.iterdir()), (db.parent / "wall" / "current.txt").read_text())
p = serve("--db", str(db), "--port", "6177", "--refresh", "3")
for _ in range(60):
    code, body, ms = get(6177, "/health")
    if code == 200 and json.loads(body)["lastRefreshUtc"]: break
    time.sleep(0.5)
for path in ("/health", "/sources", "/overview", "/schema", "/roles", "/rules", "/pool", "/tracks", "/tasks", "/tasks/grouped", "/tasks/history", "/tasks/1", "/messages", "/messages/1", "/writers"):
    code, body, ms = get(6177, path); print(path, code, ms, "мс", body[:300].replace("\n", " "))
p.terminate(); p.wait()
if exe:
    p = serve("--db", str(db), "--port", "6178", "--wall", str(exe))
    time.sleep(6)
    for path in ("/health", "/overview", "/messages"):
        code, body, ms = get(6178, path); print("старая", path, code, ms, "мс", body[:900])
    p.terminate(); p.wait()
print((box / "log.txt").read_text(encoding="utf-8", errors="replace")[-5000:])
print("✅ конец")
