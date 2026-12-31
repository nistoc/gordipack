"""Один случай приёмки стенда много раз подряд: чем именно он иногда не проходит. Вызов: again-case.py <дерево> <случай> <раз> [потоков]."""
import importlib.util
import itertools
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(encoding="utf-8", errors="replace")
TREE = Path(sys.argv[1]).resolve()
KEY, TIMES, THREADS = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 1
sys.argv = ["x"]
spec = importlib.util.spec_from_file_location("bite_check_stand", TREE / "vnext" / "tools" / "bite-check-stand.py")
bite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bite)
root = Path(tempfile.mkdtemp(prefix="ag-"))
bite.build_base(root / "base")
program = bite.TARGET.read_text(encoding="utf-8")


def one(n: int) -> list:
    faults = bite.run_case(root, str(n), KEY, program)
    bite.mezo_stand.remove_tree(root / str(n))
    return faults


said = Counter()
with ThreadPoolExecutor(THREADS) as pool:
    for faults in pool.map(one, range(TIMES)):
        said[" ¦ ".join(map(str, faults))[:1500] or "прошёл"] += 1
for words, n in said.most_common():
    print(f"НЕ ПОЙМАНА {n} раз: {words}" if words != "прошёл" else f"ИТОГО прошёл {n} раз из {TIMES}")
sys.exit(0 if set(said) == {"прошёл"} else 1)
