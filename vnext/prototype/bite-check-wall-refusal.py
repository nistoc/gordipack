# -*- coding: utf-8 -*-
r"""bite-check-wall-refusal.py — приёмка: отказ замера памяти перед сборкой копии службы останавливает check-wall.py целиком.

ЧТО СУДИТСЯ. vnext/service/acceptance/check-wall.py в разделах «Э3-П2» и «Э3-П4» сам собирает копии службы — по одной на
каждую нарочную поломку в коде службы — и перед КАЖДОЙ сборкой зовёт check_build_memory() из scripts/mezo_wall.py своего
дерева. Отказ замера перед сборкой №N обязан кончить прогон исходом «не запустилась» с кодом 2: сборок начато N−1, а
случаи, судившиеся до отказа, в исход не идут. Испытуемый — check-wall.py как есть. Приёмка кладёт его копию в
дерево-подделку пакета на стенде, грузит в своём процессе и подменяет три вещи:
  · запуск программ — сборка dotnet пишется строкой в файл событий и ничего не собирает (отвечает кодом 1), git не
    отвечает;
  · случаи разделов и случай на живом контуре — отвечают «прошёл», службу не поднимают;
  · scripts/mezo_wall.py дерева-подделки — подставной модуль пишет каждый свой вызов в тот же файл событий и отказывает
    на вызове с названным номером; в случаях ⑩ и ⑪ стоит настоящий модуль пакета, а замер подменён переменными
    MEZO_WALL_TEST_*.
Ни службы, ни контура, ни dotnet приёмке не нужно.

СЛУЧАИ («из 3» — раздел «Э3-П4», ключ --only-e3p4; «из 6» — раздел «Э3-П2», ключ --only-e3p2):
  ① отказ замера на сборке №1 из 3 — код 2, строка «⛔ ПРИЁМКА НЕ ЗАПУСТИЛАСЬ» с «№1 из 3» и «До неё сборок начато: 0»,
     сборок 0, замеров 1, исхода случаев нет;
  ② отказ на №2 из 3 — код 2; сборок ровно 1, замеров ровно 2, замер стоит перед каждой сборкой; исхода случаев,
     судившихся до отказа, нет; в словах — «№2 из 3» и «До неё сборок начато: 1»;
  ③ отказ на №3 из 3, последней сборке серии, — то же при N=3;
  ④ отказ на №4 из 6 — то же в другом разделе;
  ⑤ отказ на №6 из 6, последней сборке серии, — то же;
  ⑥ замер не отказывает ни разу, 3 сборки — «не запустилась» нет, исход раздела напечатан целиком (строка итога и все
     случаи); замеров столько же, сколько сборок, и каждый — перед своей сборкой; первая строка журнала сборки — её замер;
  ⑦ то же на 6 сборках;
  ⑧ файла scripts/mezo_wall.py нет — отказ на сборке №1 со словами «взять неоткуда», код 2, сборок 0;
  ⑨ в scripts/mezo_wall.py нет check_build_memory — отказ на сборке №1 со словами «нет check_build_memory», код 2, сборок 0;
  ⑩ настоящий модуль: после первой сборки свободной памяти становится 0.10 ГБ — отказ на №2 из 3, в словах число и порог
     из переменной MEZO_WALL_MIN_FREE_RAM_GB, код 2, сборок 1;
  ⑪ настоящий модуль, памяти хватает — у каждой из трёх сборок напечатана строка замера с числом и порогом из переменной,
     она же — первая строка журнала сборки.
Во всех случаях сборка получает среду без переменных MEZO_*, а других программ, кроме сборки dotnet и git, испытуемый не
зовёт. Число сборок в серии раздела (3 и 6) приёмка сверяет с перечнями нарочных поломок испытуемого: разошлось — она не
запускается.

НАРОЧНЫЕ ПОЛОМКИ — копия check-wall.py с одной правкой, образец которой стоит в check-wall.py ровно один раз; каждая
проваливает ровно свои случаи:
  partial-outcome ...... main печатает исход случаев, судившихся до отказа, вместо «не запустилась» → ① ② ③ ④ ⑤ ⑧ ⑨ ⑩;
  measure-first-only ... замер зовётся только перед первой сборкой серии → ② ③ ④ ⑤ ⑥ ⑦ ⑩ ⑪;
  refusal-code-one ..... отказ замера кончает прогон кодом 1 вместо 2 → ① ② ③ ④ ⑤ ⑧ ⑨ ⑩;
  started-plus-one ..... в словах отказа сборок начато на одну больше → ① ② ③ ④ ⑤ ⑧ ⑨ ⑩;
  started-minus-one .... в словах отказа сборок начато на одну меньше → ① ② ③ ④ ⑤ ⑧ ⑨ ⑩.
У четырёх поломок набор случаев один, поэтому у них судится ещё и причина: в каждом проваленном случае не сошлись
ровно названные проверки — у partial-outcome код, строка «не запустилась», отсутствие исхода и слова о начатых
сборках; у refusal-code-one только код; у started-plus-one и started-minus-one только слова о начатых сборках.
Поломки «замер после сборки» нет: строка замера и вызов сборки стоят в e3p2_build порознь, перенос — две правки.

ГРАНИЦА. Общий прогон без ключа раздела (девять сборок в серии) не судится: его случаи до сборок поднимают службу.

КОДЫ: 0 — принята; 1 — не принята; 2 — не запустилась (образец поломки или подставного исходника службы стоит не ровно
один раз, число сборок в серии раздела не то).
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import time
import types
from pathlib import Path

import mezo_stand

PACKAGE = Path(__file__).resolve().parents[2]
TARGET = PACKAGE / "vnext" / "service" / "acceptance" / "check-wall.py"
REAL_WALL = PACKAGE / "scripts" / "mezo_wall.py"

T_SYSTEM, T_FREE, T_ROOM = "MEZO_WALL_TEST_SYSTEM", "MEZO_WALL_TEST_FREE_RAM_GB", "MEZO_WALL_TEST_COMMIT_ROOM_GB"
MIN_FREE = "MEZO_WALL_MIN_FREE_RAM_GB"
EVENTS_ENV, REFUSE_AT_ENV = "REFUSAL_PROBE_EVENTS", "REFUSAL_PROBE_REFUSE_AT"
BUILD_TOOL_NAMES = ("dotnet", "dotnet.exe")
GIT_NAMES = ("git", "git.exe")
NOT_STARTED = "⛔ ПРИЁМКА НЕ ЗАПУСТИЛАСЬ:"
OUTCOME_MARKS = ("✅ ", "🔴 ", "⏸ ", "── случаи")          # строки исхода раздела: случаи, итог, заголовок перечня
SECTION_TOTALS = ("✅ РАЗДЕЛ", "🔴 ПРОВАЛИЛОСЬ", "⏸ РАЗДЕЛ")   # строка итога раздела
ROW_RE = re.compile(r"^(?:✅|🔴) \d+-(\S+) ")                  # строка случая в исходе: знак, «номер-ключ», заголовок
TOTAL_RE = re.compile(r"(\d+) из (\d+) прошло\)")
STARTED_RE = re.compile(r"До неё сборок начато: (-?\d+)\.")
MEMORY_LINE_RE = re.compile(r"^   сборка копии службы №(\d+) из (\d+) \([^)]*\): (.*)$")
REAL_ENV = {T_SYSTEM: "windows", T_FREE: "50", T_ROOM: "50", MIN_FREE: "4"}
REAL_FREE_OK = f"свободно 50.00 ГБ при пороге 4 ГБ (переменная {MIN_FREE})"
REAL_FREE_LOW = f"свободно 0.10 ГБ при пороге 4 ГБ (переменная {MIN_FREE})"
LOW_FREE_GB = "0.1"
NOTHING_TO_MEASURE = "мерить память нечем"

# раздел → (ключ раздела у испытуемого, перечень нарочных поломок в коде службы, сборок в серии)
SECTIONS = {"e3p4": ("--only-e3p4", "E3P4_BREAKS", 3), "e3p2": ("--only-e3p2", "E3P2_BREAKS", 6)}

# случай → (заголовок, раздел, модуль замера, отказ на сборке № или None, среда прогона, слова в строке отказа)
#   модуль замера: fake — подставной, считает вызовы · missing — файла нет · no-check — нет check_build_memory ·
#   real — настоящий scripts/mezo_wall.py пакета (замер подменён переменными)
CASES = {
    "①": ("отказ замера на сборке №1 из 3: «не запустилась», код 2, сборок 0", "e3p4", "fake", 1, {},
          ["подставной отказ замера на вызове 1"]),
    "②": ("отказ на сборке №2 из 3: сборок 1, замеров 2, исхода судившихся случаев нет, код 2", "e3p4", "fake", 2, {},
          ["подставной отказ замера на вызове 2"]),
    "③": ("отказ на сборке №3 из 3, последней в серии: сборок 2, замеров 3, код 2", "e3p4", "fake", 3, {},
          ["подставной отказ замера на вызове 3"]),
    "④": ("отказ на сборке №4 из 6: сборок 3, замеров 4, код 2", "e3p2", "fake", 4, {},
          ["подставной отказ замера на вызове 4"]),
    "⑤": ("отказ на сборке №6 из 6, последней в серии: сборок 5, замеров 6, код 2", "e3p2", "fake", 6, {},
          ["подставной отказ замера на вызове 6"]),
    "⑥": ("замер не отказывает, 3 сборки: исход целиком, замер перед каждой сборкой и первой строкой её журнала",
          "e3p4", "fake", None, {}, []),
    "⑦": ("замер не отказывает, 6 сборок: исход целиком, замер перед каждой сборкой и первой строкой её журнала",
          "e3p2", "fake", None, {}, []),
    "⑧": ("файла scripts/mezo_wall.py нет: отказ на сборке №1, код 2, сборок 0", "e3p4", "missing", 1, {},
          [NOTHING_TO_MEASURE, "взять неоткуда"]),
    "⑨": ("в scripts/mezo_wall.py нет check_build_memory: отказ на сборке №1, код 2, сборок 0", "e3p4", "no-check", 1, {},
          [NOTHING_TO_MEASURE, "нет check_build_memory"]),
    "⑩": ("настоящий модуль: после первой сборки памяти мало — отказ на №2 из 3 с числом и порогом, код 2", "e3p4", "real",
          2, REAL_ENV, [REAL_FREE_LOW]),
    "⑪": ("настоящий модуль, памяти хватает: строка замера с числом у каждой из трёх сборок и в её журнале", "e3p4",
          "real", None, REAL_ENV, []),
}
REFUSAL_CASES = {key for key, case in CASES.items() if case[3] is not None}

# Нарочные поломки: (файл, образец, замена, случаи, которые обязаны провалиться, — и только они)
REFUSAL_PRINT = '        print("⛔ ПРИЁМКА НЕ ЗАПУСТИЛАСЬ: %s" % e)\n        return 2\n'
PARTIAL_OUTCOME = (
    "        # нарочная поломка: вместо «не запустилась» — исход случаев, судившихся до отказа\n"
    "        tb, judged = e.__traceback__, None\n"
    "        while tb is not None:\n"
    "            judged = judged or next((x for x in tb.tb_frame.f_locals.values()\n"
    "                                     if isinstance(x, Verdict) and x.rows), None)\n"
    "            tb = tb.tb_next\n"
    "        judged = judged or Verdict()\n"
    "        judged.print_all()\n"
    "        return section_verdict(\"до отказа замера\", \"—\", judged, False)\n"
)
BREAKS = {
    "partial-outcome": ("check-wall.py", REFUSAL_PRINT, PARTIAL_OUTCOME, REFUSAL_CASES),
    "measure-first-only": (
        "check-wall.py", "        memory_line = wall.check_build_memory()\n",
        "        memory_line = wall.check_build_memory() if number == 1 else "
        "\"память перед сборкой: не мерилась (нарочная поломка)\"\n",
        {"②", "③", "④", "⑤", "⑥", "⑦", "⑩", "⑪"}),
    "refusal-code-one": (
        "check-wall.py", REFUSAL_PRINT,
        '        print("⛔ ПРИЁМКА НЕ ЗАПУСТИЛАСЬ: %s" % e)\n        return 1  # нарочная поломка: код 1 вместо 2\n',
        REFUSAL_CASES),
    "started-plus-one": ("check-wall.py", "label, why, number - 1))", "label, why, number))", REFUSAL_CASES),
    "started-minus-one": ("check-wall.py", "label, why, number - 1))", "label, why, number - 2))", REFUSAL_CASES),
}

# Причина провала: начала названий проверок случая (см. judge), которые обязаны не сойтись, — эти и только эти, в каждом
# проваленном случае. Набор случаев у четырёх поломок один, и без причины приёмка не отличила бы одну от другой.
# Поломки без строки здесь судятся только набором случаев: у measure-first-only он свой, а причина у случаев разная.
MUST_MISS = {
    "partial-outcome": ("код 2", "строка «не запустилась»", "исхода случаев нет", "в словах «сборок начато"),
    "refusal-code-one": ("код 2",),
    "started-plus-one": ("в словах «сборок начато",),
    "started-minus-one": ("в словах «сборок начато",),
}

SOURCE_HEAD = "// подставной исходник службы приёмки bite-check-wall-refusal.py: образцы нарочных поломок испытуемого\n"
CONTRACT_TEXT = json.dumps({"common_args": [{"name": "contour", "selects": "contour"}], "tools": []}) + "\n"
FAKE_WALL_HEAD = (
    "# -*- coding: utf-8 -*-\n"
    "# подставной scripts/mezo_wall.py приёмки bite-check-wall-refusal.py\n"
    "import os\n"
    "\n"
    "\n"
    "class WallError(Exception):\n"
    "    pass\n"
)
FAKE_WALL_CHECK = (
    "\n"
    "\n"
    "def check_build_memory():\n"
    f"    path = os.environ[{EVENTS_ENV!r}]\n"
    "    with open(path, encoding='utf-8') as f:\n"
    "        number = sum(1 for line in f if line.startswith('замер ')) + 1\n"
    "    with open(path, 'a', encoding='utf-8') as f:\n"
    "        f.write('замер %d\\n' % number)\n"
    f"    if str(number) == os.environ.get({REFUSE_AT_ENV!r}, ''):\n"
    "        raise WallError('подставной отказ замера на вызове %d' % number)\n"
    "    return 'память перед сборкой: подставной замер №%d' % number\n"
)

_serial = itertools.count(1)


def load_subject(path: Path):
    """Копия испытуемого — свежим модулем: счёт сборок серии (BUILD_SERIES) у каждого прогона свой."""
    spec = importlib.util.spec_from_file_location(f"check_wall_under_test_{next(_serial)}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def service_sources(module) -> tuple[dict, str]:
    """Подставные исходники службы: в каждом файле — образцы правок обоих разделов испытуемого, каждый ровно один раз.
    → ({путь от каталога службы: текст}, замечание; непустое — образец встал не ровно один раз)."""
    anchors: dict = {}
    for _key, _what, rel_file, anchor, _new, _expected in module.E3P2_BREAKS:
        anchors.setdefault(rel_file, {})[anchor] = None
    for _key, _what, rel_file, edits, _expected in module.E3P4_BREAKS:
        for anchor, _new in edits:
            anchors.setdefault(rel_file, {})[anchor] = None
    texts = {rel: SOURCE_HEAD + "\n".join(found) + "\n" for rel, found in anchors.items()}
    for rel, found in anchors.items():
        for anchor in found:
            if texts[rel].count(anchor) != 1:
                return {}, f"образец {anchor.strip()[:60]!r} стоит в подставном {rel} {texts[rel].count(anchor)} раз"
    return texts, ""


def make_pack(folder: Path, text: str, kind: str, sources: dict) -> Path:
    """Дерево-подделка пакета: копия испытуемого, подставные исходники, договор, пример контуров и scripts/mezo_wall.py
    нужного вида. → путь к копии испытуемого."""
    service = folder / "pack" / "vnext" / "service"
    (service / "acceptance").mkdir(parents=True)
    subject = service / "acceptance" / "check-wall.py"
    subject.write_text(text, encoding="utf-8", newline="\n")
    for rel_file, body in sources.items():
        target = service / rel_file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8", newline="\n")
    (service / "GordiWall" / "GordiWall.csproj").write_text("<Project />\n", encoding="utf-8", newline="\n")
    (service / "contract").mkdir()
    (service / "contract" / "gordi-contract.json").write_text(CONTRACT_TEXT, encoding="utf-8", newline="\n")
    (service / "contour").mkdir()
    (service / "contour" / "gordi-contours.example.json").write_text('{"contours": []}\n', encoding="utf-8", newline="\n")
    scripts = folder / "pack" / "scripts"
    scripts.mkdir()
    if kind == "fake":
        (scripts / "mezo_wall.py").write_text(FAKE_WALL_HEAD + FAKE_WALL_CHECK, encoding="utf-8", newline="\n")
    elif kind == "no-check":
        (scripts / "mezo_wall.py").write_text(FAKE_WALL_HEAD, encoding="utf-8", newline="\n")
    elif kind == "real":
        shutil.copyfile(REAL_WALL, scripts / "mezo_wall.py")
    return subject


def passing_case(_ctx):
    """Подмена случая раздела: службу не поднимает и отвечает «прошёл»."""
    return True, "подставной случай: служба не поднималась"


def read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def run_subject(folder: Path, text: str, key: str, sources: dict) -> dict:
    """Один прогон копии испытуемого в своём процессе с подменами → код, вывод, события, журналы сборок, утечки."""
    _title, section, kind, refuse_at, extra_env, _words = CASES[key]
    flag, registry, _series = SECTIONS[section]
    subject = make_pack(folder, text, kind, sources)
    events = folder / "events.txt"
    events.write_text("", encoding="utf-8")
    storage = folder / "stand.db"
    storage.write_bytes(b"")
    exe = folder / "gordi-wall.exe"
    exe.write_bytes(b"")
    service = subject.parent.parent
    stamp = max(p.stat().st_mtime for p in (service / "GordiWall").rglob("*") if p.is_file()) + 60
    os.utime(exe, (stamp, stamp))      # сборка не старше исходников: иначе испытуемый судит её как прогон «до»
    module = load_subject(subject)
    manifest = folder / "contours.json"
    manifest.write_text(json.dumps({"contours": [{"id": module.CONTOUR_STAND, "storage": str(storage)}]}),
                        encoding="utf-8")
    seen = {"leaked": [], "foreign": []}

    def fake_run(cmd, *_args, **kwargs):
        """Подмена subprocess.run испытуемого: сборка dotnet пишется событием и ничего не собирает; git не отвечает."""
        argv = [str(x) for x in cmd] if isinstance(cmd, (list, tuple)) else [str(cmd)]
        tool = os.path.basename(argv[0]).lower() if argv else ""
        if tool in BUILD_TOOL_NAMES and argv[1:2] == ["build"]:
            seen["leaked"] += [k for k in (kwargs.get("env") or {}) if k.upper().startswith("MEZO_")]
            with open(events, "a", encoding="utf-8") as f:
                f.write("сборка\n")
            built = read_lines(events).count("сборка")
            if kind == "real" and refuse_at is not None and built == refuse_at - 1:
                os.environ[T_FREE] = LOW_FREE_GB      # к следующему замеру свободной памяти мало
            return types.SimpleNamespace(returncode=1, stdout="подставная сборка: ничего не собрано\n", stderr="")
        if tool not in GIT_NAMES:
            seen["foreign"].append(" ".join(argv)[:120])
        return types.SimpleNamespace(returncode=1, stdout="", stderr="")

    module.subprocess = types.SimpleNamespace(run=fake_run, TimeoutExpired=subprocess.TimeoutExpired,
                                              SubprocessError=subprocess.SubprocessError, PIPE=subprocess.PIPE,
                                              DEVNULL=subprocess.DEVNULL)
    module.E3P2_CASES = [(k, t, passing_case) for k, t, _fn in module.E3P2_CASES]
    module.E3P4_CASES = [(k, t, passing_case) for k, t, _fn in module.E3P4_CASES]
    module.e3p2_m8_live = lambda _ctx, _contours: (True, "подставной случай: живой контур не трогается", None)

    names = {k for k in os.environ if k.startswith("MEZO_WALL_")} | {EVENTS_ENV, REFUSE_AT_ENV, *REAL_ENV}
    saved_env = {k: os.environ.get(k) for k in names}
    for k in names:
        os.environ.pop(k, None)
    os.environ.update({EVENTS_ENV: str(events), REFUSE_AT_ENV: str(refuse_at or 0), **extra_env})
    saved_argv = sys.argv
    sys.argv = [str(subject), "--contours", str(manifest), "--exe", str(exe),
                "--contract", str(service / "contract" / "gordi-contract.json"), "--out", str(folder / "out"), flag]
    sys.modules.pop(module.BUILD_MEMORY_MODULE, None)
    out = io.StringIO()
    code, crash = None, None
    try:
        with contextlib.redirect_stdout(out):
            code = module.main()
    except SystemExit as e:
        code = e.code
    except Exception as e:  # noqa: BLE001 — сбой испытуемого есть провал случая, а не остановка приёмки
        crash = f"{type(e).__name__}: {e}"
    finally:
        sys.argv = saved_argv
        sys.modules.pop(module.BUILD_MEMORY_MODULE, None)
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    logs = [(read_lines(p) or [""])[0] for p in sorted((folder / "out").rglob("build.txt"))]
    return {"code": code, "crash": crash, "out": out.getvalue(), "events": read_lines(events), "logs": logs,
            "break_keys": [entry[0] for entry in getattr(module, registry)], **seen}


def expected_events(count: int, refused: bool) -> list[str]:
    """Порядок событий: «замер k», затем «сборка» — k = 1…count; при отказе последний замер остаётся без сборки."""
    events = []
    for k in range(1, count + 1):
        events.append(f"замер {k}")
        if not (refused and k == count):
            events.append("сборка")
    return events


def judge(key: str, result: dict) -> tuple[bool, str, list]:
    """Случай по выводу и событиям прогона → (прошёл, подробности, названия несошедшихся проверок)."""
    _title, section, kind, refuse_at, _env, words = CASES[key]
    series = SECTIONS[section][2]
    lines = result["out"].splitlines()
    events = result["events"]
    measures = [e for e in events if e.startswith("замер ")]
    builds = [e for e in events if e == "сборка"]
    refused = [line for line in lines if line.startswith(NOT_STARTED)]
    checks = {}
    if refuse_at is not None:
        words_line = refused[0] if len(refused) == 1 else ""
        started = STARTED_RE.search(words_line)
        checks["код 2"] = result["code"] == 2
        checks["строка «не запустилась» с номером и словами отказа"] = (
            bool(words_line) and f"№{refuse_at} из {series} " in words_line and all(w in words_line for w in words))
        checks["исхода случаев нет"] = not any(line.startswith(OUTCOME_MARKS) for line in lines)
        checks[f"в словах «сборок начато: {refuse_at - 1}»"] = (
            started is not None and int(started.group(1)) == refuse_at - 1)
        checks[f"сборок {refuse_at - 1}"] = len(builds) == refuse_at - 1
        if kind == "fake":
            checks[f"замеров {refuse_at}"] = len(measures) == refuse_at
            checks["замер перед каждой сборкой"] = events == expected_events(refuse_at, True)
        elif kind in ("missing", "no-check"):
            checks["замеров 0"] = not measures
    else:
        totals = [TOTAL_RE.search(line) for line in lines if line.startswith(SECTION_TOTALS)]
        rows = [m.group(1) for m in map(ROW_RE.match, lines) if m]
        checks["код 1 (подставная сборка не собирает)"] = result["code"] == 1
        checks["«не запустилась» нет"] = not refused
        checks["исход раздела целиком"] = (
            len(totals) == 1 and totals[0] is not None and int(totals[0].group(2)) == len(rows)
            and all(k in rows for k in result["break_keys"]))
        checks[f"сборок {series}"] = len(builds) == series
        if kind == "fake":
            checks[f"замеров {series}"] = len(measures) == series
            checks["замер перед каждой сборкой"] = events == expected_events(series, False)
            checks["журнал сборки начат её замером"] = result["logs"] == [
                f"память перед сборкой: подставной замер №{k}" for k in range(1, series + 1)]
        else:
            memory = [m for m in map(MEMORY_LINE_RE.match, lines) if m]
            checks[f"строка замера с числом у каждой из {series} сборок"] = (
                [int(m.group(1)) for m in memory] == list(range(1, series + 1))
                and all(m.group(2) == str(series) and REAL_FREE_OK in m.group(3) for m in memory))
            checks["журнал сборки начат её замером"] = (
                len(result["logs"]) == series
                and all(log.startswith("память перед сборкой: ") and REAL_FREE_OK in log for log in result["logs"]))
    checks["среда сборки без MEZO_*"] = not result["leaked"]
    checks["других программ нет"] = not result["foreign"]
    checks["без сбоя испытуемого"] = result["crash"] is None
    missed = [name for name, good in checks.items() if not good]
    detail = (f"код {result['code']} · сборок {len(builds)} · "
              f"замеров {len(measures) if kind == 'fake' else '—'}")
    if missed:
        tail = " | ".join(line.strip()[:160] for line in lines[-3:])
        detail += f" — НЕ СОШЛОСЬ: {'; '.join(missed)}"
        detail += f"; сбой: {result['crash']}" if result["crash"] else ""
        detail += f"; чужие вызовы: {result['foreign'][:2]}" if result["foreign"] else ""
        detail += f"; конец вывода: {tail}"
    return not missed, detail, missed


def only_missed(missed: list, wanted: tuple) -> bool:
    """Не сошлись ровно названные проверки: каждая из wanted есть среди missed, и других там нет."""
    return len(missed) == len(wanted) and all(any(name.startswith(w) for name in missed) for w in wanted)


def run_cases(folder: Path, text: str, sources: dict) -> dict:
    """Все случаи на одном испытуемом → {случай: (прошёл, подробности, названия несошедшихся проверок)}."""
    return {key: judge(key, run_subject(folder / f"case-{n}", text, key, sources))
            for n, key in enumerate(CASES, 1)}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    began = time.monotonic()
    sys.dont_write_bytecode = True
    root = mezo_stand.new("bite-check-wall-refusal-")
    source = TARGET.read_text(encoding="utf-8")
    print(f"приёмка остановки check-wall.py на отказе замера памяти · испытуемый "
          f"{TARGET.relative_to(PACKAGE).as_posix()} · стенд {root.as_posix()}")

    for name, (file_name, anchor, _replacement, _must_fail) in BREAKS.items():
        if source.count(anchor) != 1:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: образец поломки «{name}» стоит в {file_name} {source.count(anchor)} раз, "
                  f"а нужен ровно один", file=sys.stderr)
            return mezo_stand.finish(2)
    registries = root / "registries"
    registries.mkdir()
    (registries / "check-wall.py").write_text(source, encoding="utf-8", newline="\n")
    module = load_subject(registries / "check-wall.py")
    for section, (_flag, registry, series) in SECTIONS.items():
        if len(getattr(module, registry)) != series:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в перечне {registry} испытуемого {len(getattr(module, registry))} поломок, "
                  f"а приёмка ждёт {series} сборок в серии раздела {section} — случаи и заголовок пересчитать",
                  file=sys.stderr)
            return mezo_stand.finish(2)
    sources, why = service_sources(module)
    if why:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {why}", file=sys.stderr)
        return mezo_stand.finish(2)

    clean = run_cases(root / "clean", source, sources)
    passed = 0
    for key, (title, *_rest) in CASES.items():
        good, detail, _missed = clean[key]
        print(f"{'✅' if good else '❌'} {key} {title}\n      {detail}")
        passed += good

    caught = 0
    for name, (file_name, anchor, replacement, must_fail) in BREAKS.items():
        broken = source.replace(anchor, replacement)
        results = run_cases(root / f"broken-{name}", broken, sources)
        failed = {key for key, (good, _detail, _missed) in results.items() if not good}
        wanted = MUST_MISS.get(name)
        off_reason = sorted(key for key in failed if wanted is not None and not only_missed(results[key][2], wanted))
        same_cases = failed == set(must_fail)
        exact = same_cases and not off_reason
        caught += exact
        print(f"{'✅' if exact else '❌'} поломка «{name}» проваливает ровно {' '.join(sorted(must_fail))}"
              + (f" и только проверками: {'; '.join(wanted)}" if wanted else "")
              + ("" if same_cases else f" — а провалила: {' '.join(sorted(failed)) or 'ничего'}")
              + (f" — причина не та у {' '.join(off_reason)}: не сошлось {'; '.join(results[off_reason[0]][2])}"
                 if off_reason else ""))

    accepted = passed == len(CASES) and caught == len(BREAKS)
    print(f"{'✅ ПРИНЯТА' if accepted else '❌ НЕ ПРИНЯТА'} — случаев пройдено {passed} из {len(CASES)} · "
          f"нарочных поломок поймано ровно своими случаями и своей причиной {caught} из {len(BREAKS)} · "
          f"прогон {time.monotonic() - began:.1f} с")
    return mezo_stand.finish(0 if accepted else 1)


if __name__ == "__main__":
    sys.exit(main())
