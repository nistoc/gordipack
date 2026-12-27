# -*- coding: utf-8 -*-
"""Повторы включения отказа чтения: кто держит базу, когда команда отвечает «файл держит другая программа». Исполняется внутри real_way.py."""
import ctypes
from ctypes import wintypes


def holders(path):
    """Процессы, у которых файл открыт (Windows, Restart Manager): (номер, имя)."""
    rm = ctypes.WinDLL("rstrtmgr")

    class Unique(ctypes.Structure):
        _fields_ = [("pid", wintypes.DWORD), ("start", wintypes.FILETIME)]

    class Info(ctypes.Structure):
        _fields_ = [("process", Unique), ("app", wintypes.WCHAR * 256), ("service", wintypes.WCHAR * 64), ("kind", ctypes.c_int),
                    ("status", wintypes.ULONG), ("session", wintypes.DWORD), ("restartable", wintypes.BOOL)]

    session, key = wintypes.DWORD(), ctypes.create_unicode_buffer(33)
    if rm.RmStartSession(ctypes.byref(session), 0, key):
        return [("?", "сеанс не открылся")]
    try:
        files = (wintypes.LPCWSTR * 1)(str(path))
        if rm.RmRegisterResources(session, 1, files, 0, None, 0, None):
            return [("?", "файл не принят")]
        need, count, why, rows = wintypes.UINT(), wintypes.UINT(32), wintypes.DWORD(), (Info * 32)()
        code = rm.RmGetList(session, ctypes.byref(need), ctypes.byref(count), rows, ctypes.byref(why))
        return [("?", f"код {code}")] if code else [(rows[i].process.pid, rows[i].app) for i in range(count.value)]
    finally:
        rm.RmEndSession(session)


def processes():
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python|Gordi|dotnet|sqlite' } | "
                        "ForEach-Object { \"$($_.ProcessId) <- $($_.ParentProcessId) $($_.CreationDate.ToUniversalTime().ToString('HH:mm:ss')) $($_.CommandLine)\" }"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip().splitlines()


def watch(label):
    print(f"   👀 {label}: {time.strftime('%H:%M:%S', time.gmtime())} UTC · база {holders(base())} · журнал {[holders(str(base()) + t) for t in ('-wal', '-shm') if Path(str(base()) + t).exists()]}")
    for line in processes():
        print("      ", line[:260])


print("── кто работает до повторов"); watch("до")
failed = 0
for k in range(1, int(os.environ["LOOP"]) + 1):
    work(f"повтор {k}")
    if k % 3 == 1:
        run(f"повтор {k}: общий прогон", None, sys.executable, T / "guard-all.py", "--full", show=1)
        held = holders(base())
        if held:
            watch(f"повтор {k}: сразу после общего прогона")
    run(f"повтор {k}: условия", 0, sys.executable, read, "--dry-run", show=1)
    # пока команда ждёт, смотрим, кто держит файл
    t0, seen = time.time(), []
    p = subprocess.Popen([sys.executable, str(read)], cwd=C, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    while p.poll() is None:
        now = [h for h in holders(DB) if h[0] != p.pid]
        if now and (not seen or seen[-1][1] != now):
            seen.append((round(time.time() - t0, 1), now, [x[:200] for x in processes()]))
        time.sleep(0.2)
    said = p.stdout.read().decode("utf-8", "replace")
    print(f"{'✅' if p.returncode == 0 else '🔴'} повтор {k}: отказ чтения включён: код {p.returncode}, {time.time() - t0:.1f} с")
    if p.returncode:
        failed += 1
        print("      ", "\n       ".join(said.strip().splitlines()[-4:])[:900])
        for when, now, rows in seen:
            print(f"       через {when} с держали {now}")
            print("          ", "\n           ".join(rows))
        watch("после отказа")
        run(f"повтор {k}: ещё раз", None, sys.executable, read, show=3)
    run(f"повтор {k}: снят", 0, sys.executable, read, "--remove", show=1)
print(f"ПОВТОРЫ: не включился {failed} из {os.environ['LOOP']}")
