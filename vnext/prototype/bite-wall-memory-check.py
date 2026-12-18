# -*- coding: utf-8 -*-
r"""bite-wall-memory-check.py — приёмка проверки памяти перед сборкой службы (scripts/mezo_wall.py).

ЧТО СУДИТСЯ. Сборка службы из исходников (mezo_wall.install → _build_from_sources) первой строкой меряет память
машины и при нехватке отказывает, не запустив dotnet ни разу — даже «dotnet --list-sdks». Настоящая сборка здесь
не идёт: вместо dotnet в PATH стоит подставная программа. Она записывает каждый свой вызов в файл, на
«--list-sdks» отвечает версией SDK 10, а на «build» выходит кодом 7. Поэтому у прогона испытуемого два исхода,
и оба видны по файлу вызовов:
    отказ ............ код 1, файл вызовов пуст, текст отказа — о памяти;
    сборка начата .... код 1, в файле вызовов «--list-sdks» и «build …», текст отказа — «сборка не удалась (код 7)».
Замер подменяется переменными MEZO_WALL_TEST_SYSTEM, MEZO_WALL_TEST_FREE_RAM_GB и MEZO_WALL_TEST_COMMIT_ROOM_GB;
случай ⑩ идёт без подмены — на настоящем замере этой машины.

СЛУЧАИ:
  ① свободной памяти меньше порога — отказ с числом, порогом и словами «умолчание пакета»;
  ② запаса выделения памяти меньше порога — отказ;
  ③ замер не удался (свободная память; запас выделения) — отказ со словами «не измерен…»;
  ④ памяти хватает — сборка начата, строка «память перед сборкой» называет оба числа и оба порога;
  ⑤ порог из переменной контура судится по обе стороны и назван в строке и в отказе — у обоих порогов;
  ⑥ порог — не число или отрицательное число: отказ с именем переменной;
  ⑦ порог 0 выключает только свою проверку: строка называет какую, вторая проверка судит по-прежнему;
  ⑧ Linux: запас выделения не судится, и строка говорит об этом; свободная память судится;
  ⑨ система без замера: отказ; порог 0 в одной переменной не спасает, 0 в обеих — сборка начата;
  ⑩ настоящий замер этой машины: при пороге 100000 ГБ — отказ с измеренным числом, при пороге 0.001 ГБ —
     сборка начата.

НАРОЧНЫЕ ПОЛОМКИ — заменой текста в копии испытуемого; каждая проваливает ровно свои случаи:
  check-not-called ............. проверка не зовётся → все десять;
  check-after-dotnet ........... проверка стоит после «dotnet --list-sdks» → все, кроме ④;
  unmeasured-is-enough ......... «не измерено» считается «хватает» → ③ ⑨;
  threshold-variable-ignored ... переменная порога не читается → ⑤ ⑥ ⑦ ⑨ ⑩;
  zero-switches-off-both ....... порог 0 в одной переменной выключает обе проверки → ⑦ ⑨;
  linux-room-judged ............ на Linux запас выделения судится → ⑧;
  threshold-source-unnamed ..... у порога из переменной названо «умолчание пакета» → ⑤.

КОДЫ: 0 — принята; 1 — не принята; 2 — не запустилась (система без замера памяти или образец поломки не найден).
Ни контура, ни службы, ни настоящего dotnet приёмке не нужно.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import mezo_stand

PACKAGE = Path(__file__).resolve().parents[2]
TARGET = PACKAGE / "scripts" / "mezo_wall.py"

FREE, ROOM = "MEZO_WALL_MIN_FREE_RAM_GB", "MEZO_WALL_MIN_COMMIT_ROOM_GB"
T_SYSTEM, T_FREE, T_ROOM = "MEZO_WALL_TEST_SYSTEM", "MEZO_WALL_TEST_FREE_RAM_GB", "MEZO_WALL_TEST_COMMIT_ROOM_GB"
BUILD_FAILED = "сборка не удалась (код 7)"
REFUSED, STARTED = "отказ", "сборка начата"

FAKE_DOTNET = (
    "import sys\n"
    "with open(sys.argv[1], 'a', encoding='utf-8') as f:\n"
    "    f.write(' '.join(sys.argv[2:]) + '\\n')\n"
    "if sys.argv[2:3] == ['--list-sdks']:\n"
    "    print('10.0.100 [fake]')\n"
    "    sys.exit(0)\n"
    "sys.exit(7)\n"
)


def win(free: str, room: str, **more) -> dict:
    """Среда прогона: система Windows, оба замера подменены."""
    return {T_SYSTEM: "windows", T_FREE: free, T_ROOM: room, **more}


# случай → (название, стороны); сторона — (ожидаемый исход, среда прогона, слова: в stderr у отказа, в stdout у сборки)
CASES = {
    "①": ("свободной памяти меньше порога — отказ, dotnet не вызван", [
        (REFUSED, win("0.5", "50"), ["свободно 0.50 ГБ при пороге 1 ГБ (умолчание пакета)",
                                     "запас выделения 50.00 ГБ при пороге 2 ГБ (умолчание пакета)"]),
    ]),
    "②": ("запаса выделения меньше порога — отказ, dotnet не вызван", [
        (REFUSED, win("50", "1.5"), ["запас выделения 1.50 ГБ при пороге 2 ГБ (умолчание пакета)"]),
    ]),
    "③": ("замер не удался — отказ, dotnet не вызван", [
        (REFUSED, win("сбой", "50"), ["свободная память не измерена"]),
        (REFUSED, win("50", "сбой"), ["запас выделения не измерен"]),
    ]),
    "④": ("памяти хватает — сборка начата, строка называет числа и пороги", [
        (STARTED, win("50", "50"), ["память перед сборкой: свободно 50.00 ГБ при пороге 1 ГБ (умолчание пакета)",
                                    "запас выделения 50.00 ГБ при пороге 2 ГБ (умолчание пакета)"]),
    ]),
    "⑤": ("порог из переменной контура судится по обе стороны и назван", [
        (REFUSED, win("3", "50", **{FREE: "4"}), [f"свободно 3.00 ГБ при пороге 4 ГБ (переменная {FREE})"]),
        (STARTED, win("0.5", "50", **{FREE: "0.25"}), [f"свободно 0.50 ГБ при пороге 0.25 ГБ (переменная {FREE})"]),
        (REFUSED, win("50", "3", **{ROOM: "4"}), [f"запас выделения 3.00 ГБ при пороге 4 ГБ (переменная {ROOM})"]),
        (STARTED, win("50", "1.5", **{ROOM: "1"}), [f"запас выделения 1.50 ГБ при пороге 1 ГБ (переменная {ROOM})"]),
    ]),
    "⑥": ("порог — не число или отрицательное число: отказ с именем переменной", [
        (REFUSED, win("50", "50", **{FREE: "много"}), [f"порог памяти {FREE}='много' не годится"]),
        (REFUSED, win("50", "50", **{ROOM: "-1"}), [f"порог памяти {ROOM}='-1' не годится"]),
    ]),
    "⑦": ("порог 0 выключает только свою проверку, и строка называет какую", [
        (STARTED, win("0.1", "50", **{FREE: "0"}), [f"проверка свободной памяти выключена настройкой ({FREE}=0)",
                                                    "запас выделения 50.00 ГБ при пороге 2 ГБ"]),
        (REFUSED, win("0.1", "1", **{FREE: "0"}), [f"проверка свободной памяти выключена настройкой ({FREE}=0)",
                                                   "запас выделения 1.00 ГБ при пороге 2 ГБ"]),
        (STARTED, win("50", "0.1", **{ROOM: "0"}), [f"проверка запаса выделения выключена настройкой ({ROOM}=0)",
                                                    "свободно 50.00 ГБ при пороге 1 ГБ"]),
        (REFUSED, win("0.5", "0.1", **{ROOM: "0"}), [f"проверка запаса выделения выключена настройкой ({ROOM}=0)",
                                                     "свободно 0.50 ГБ при пороге 1 ГБ"]),
    ]),
    "⑧": ("Linux: запас выделения не судится, свободная память судится", [
        (STARTED, {T_SYSTEM: "linux", T_FREE: "50", T_ROOM: "0.1"}, ["запас выделения на Linux не судится",
                                                                     "свободно 50.00 ГБ при пороге 1 ГБ"]),
        (REFUSED, {T_SYSTEM: "linux", T_FREE: "0.5", T_ROOM: "50"}, ["свободно 0.50 ГБ при пороге 1 ГБ",
                                                                     "запас выделения на Linux не судится"]),
    ]),
    "⑨": ("система без замера: отказ; порог 0 в обеих переменных — сборка начата", [
        (REFUSED, {T_SYSTEM: "other"}, ["свободная память не измерена (для этой системы замера нет)",
                                        "запас выделения не измерен (для этой системы замера нет)"]),
        (REFUSED, {T_SYSTEM: "other", FREE: "0"}, ["запас выделения не измерен"]),
        (STARTED, {T_SYSTEM: "other", FREE: "0", ROOM: "0"}, [f"({FREE}=0)", f"({ROOM}=0)"]),
    ]),
}
REAL_CASE = "⑩"
REAL_TITLE = "настоящий замер этой машины: порог 100000 ГБ — отказ с числом, порог 0.001 ГБ — сборка начата"
ALL_CASES = set(CASES) | {REAL_CASE}

# поломка → (испытуемый файл, образец, замена, случаи, которые она обязана провалить)
BREAKS = {
    "check-not-called": (
        "mezo_wall.py", "    memory_line = check_build_memory()\n",
        "    memory_line = \"нарочная поломка: проверка памяти не зовётся\"\n", ALL_CASES),
    "check-after-dotnet": (
        "mezo_wall.py", "    memory_line = check_build_memory()\n    dotnet, sdk = find_dotnet_sdk()\n",
        "    dotnet, sdk = find_dotnet_sdk()\n    memory_line = check_build_memory()  # нарочная поломка\n",
        ALL_CASES - {"④"}),
    "unmeasured-is-enough": (
        "mezo_wall.py", "            short = True\n",
        "            pass  # нарочная поломка: «не измерено» считается «хватает»\n", {"③", "⑨"}),
    "threshold-variable-ignored": (
        "mezo_wall.py", "    given = os.environ.get(name, \"\").strip()\n",
        "    given = \"\"  # нарочная поломка: переменная порога не читается\n", {"⑤", "⑥", "⑦", "⑨", "⑩"}),
    "zero-switches-off-both": (
        "mezo_wall.py", "        if limit == 0:\n",
        "        if free_min == 0 or room_min == 0:  # нарочная поломка: порог 0 выключает обе проверки\n",
        {"⑦", "⑨"}),
    "linux-room-judged": (
        "mezo_wall.py", "        return free, (\"не судится\", None, \"на Linux не судится\")\n",
        "        return free, fake_room or (\"не судится\", None, \"на Linux не судится\")  # нарочная поломка\n",
        {"⑧"}),
    "threshold-source-unnamed": (
        "mezo_wall.py", "    return value, f\"переменная {name}\"\n",
        "    return value, \"умолчание пакета\"  # нарочная поломка: переменная порога не названа\n", {"⑤"}),
}


class Stand:
    """Каталог прогона: подставные исходники службы, подставной dotnet и файл его вызовов."""

    def __init__(self, root: Path):
        self.root = root
        self.calls = root / "dotnet-calls.txt"
        self.bin = root / "bin"
        service = root / "service" / "GordiWall"
        service.mkdir(parents=True)
        (service / "GordiWall.csproj").write_text("<Project />\n", encoding="utf-8", newline="\n")
        (service / "Program.cs").write_text("// подставные исходники приёмки\n", encoding="utf-8", newline="\n")
        self.bin.mkdir()
        body = self.bin / "fake_dotnet.py"
        body.write_text(FAKE_DOTNET, encoding="utf-8", newline="\n")
        if os.name == "nt":
            (self.bin / "dotnet.cmd").write_text(f'@"{sys.executable}" "{body}" "{self.calls}" %*\n',
                                                 encoding="utf-8", newline="\n")
        else:
            script = self.bin / "dotnet"
            script.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{body}" "{self.calls}" "$@"\n',
                              encoding="utf-8", newline="\n")
            script.chmod(0o755)

    def run(self, tool: Path, extra: dict) -> tuple[int, str, str, list[str]]:
        """Один прогон «mezo_wall.py build» на подставных исходниках → (код, stdout, stderr, вызовы dotnet)."""
        if self.calls.exists():
            self.calls.unlink()
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("MEZO_")}
        env.update(PATH=str(self.bin) + os.pathsep + os.environ.get("PATH", ""), PYTHONIOENCODING="utf-8",
                   PYTHONUTF8="1")
        env.update(extra)
        done = subprocess.run([sys.executable, str(tool), "build", "--source", str(self.root / "service"),
                               "--dest", str(self.root / "dest")], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=env, timeout=120, stdin=subprocess.DEVNULL)
        seen = self.calls.read_text(encoding="utf-8").splitlines() if self.calls.exists() else []
        return done.returncode, done.stdout, done.stderr, seen


def judge(expected: str, result, words) -> tuple[bool, str]:
    """Сторона случая: исход прогона тот, что ожидался, и слова стоят в его тексте."""
    code, out, err, calls = result
    if expected == REFUSED:
        good = code == 1 and not calls and BUILD_FAILED not in err and all(w in err for w in words)
    else:
        good = (code == 1 and len(calls) == 2 and calls[0] == "--list-sdks" and calls[1].startswith("build ")
                and BUILD_FAILED in err and all(w in out for w in words))
    detail = f"{expected}: код {code}, вызовов dotnet {len(calls)}"
    if not good:
        detail += f" — НЕ ТО; stdout: {out.strip()[:260]!r}; stderr: {err.strip()[:420]!r}"
    return good, detail


def run_cases(stand: Stand, tool: Path) -> dict:
    """Все случаи на одном испытуемом → {случай: (прошёл, подробности)}."""
    verdicts = {}
    for key, (_title, sides) in CASES.items():
        results = [judge(expected, stand.run(tool, env), words) for expected, env, words in sides]
        verdicts[key] = (all(good for good, _ in results), " · ".join(detail for _, detail in results))
    # ⑩ — без подмены замера: числа этой машины
    high = stand.run(tool, {FREE: "100000", ROOM: "100000"})
    high_good, high_detail = judge(REFUSED, high, [])
    measured = re.search(r"свободно \d+\.\d\d ГБ при пороге 100000 ГБ", high[2]) is not None
    low_good, low_detail = judge(STARTED, stand.run(tool, {FREE: "0.001", ROOM: "0.001"}),
                                 ["память перед сборкой: свободно "])
    verdicts[REAL_CASE] = (high_good and measured and low_good,
                           f"{high_detail}, число в отказе {'есть' if measured else 'НЕТ'} · {low_detail}")
    return verdicts


def main() -> int:
    if not (os.name == "nt" or sys.platform.startswith("linux")):
        print("⛔ НЕ ЗАПУСТИЛАСЬ: настоящий замер памяти есть только на Windows и Linux, случай ⑩ мерить нечем",
              file=sys.stderr)
        return 2
    root = mezo_stand.new("bite-wall-memory-")
    stand = Stand(root)
    source = TARGET.read_text(encoding="utf-8")

    print(f"приёмка проверки памяти перед сборкой службы · испытуемый {TARGET.relative_to(PACKAGE).as_posix()}")
    clean = run_cases(stand, TARGET)
    passed = 0
    for key in sorted(ALL_CASES):
        good, detail = clean[key]
        title = REAL_TITLE if key == REAL_CASE else CASES[key][0]
        print(f"{'✅' if good else '❌'} {key} {title}\n      {detail}")
        passed += good

    caught = 0
    for name, (file_name, anchor, replacement, must_fail) in BREAKS.items():
        if source.count(anchor) != 1:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: образец поломки «{name}» стоит в {file_name} {source.count(anchor)} раз, "
                  f"а нужен ровно один", file=sys.stderr)
            return mezo_stand.finish(2)
        folder = root / f"broken-{name}"
        folder.mkdir()
        broken = folder / file_name
        broken.write_text(source.replace(anchor, replacement), encoding="utf-8", newline="\n")
        failed = {key for key, (good, _) in run_cases(stand, broken).items() if not good}
        exact = failed == set(must_fail)
        caught += exact
        print(f"{'✅' if exact else '❌'} поломка «{name}» проваливает ровно "
              f"{' '.join(sorted(must_fail))}" + ("" if exact else f" — а провалила: {' '.join(sorted(failed)) or 'ничего'}"))

    accepted = passed == len(ALL_CASES) and caught == len(BREAKS)
    print(f"{'✅ ПРИНЯТА' if accepted else '❌ НЕ ПРИНЯТА'} — случаев пройдено {passed} из {len(ALL_CASES)} · "
          f"нарочных поломок поймано ровно своими случаями {caught} из {len(BREAKS)}")
    return mezo_stand.finish(0 if accepted else 1)


if __name__ == "__main__":
    sys.exit(main())
