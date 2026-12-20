# -*- coding: utf-8 -*-
r"""ПРИЁМКА ПРОВЕРКИ СБОРОК dotnet: vnext/tools/guard-dotnet-builds.py.

ЧТО ПРОВЕРЯЕТ. Проверка разбором кода требует: каждый вызов dotnet, который собирает, лежит в mezo_wall.py (пара
scripts/ и vnext/prototype/, обе копии одинаковы) либо в той же функции (на уровне модуля — выше по тексту того же
уровня) перед ним стоит вызов check_build_memory. Приёмка строит маленькие деревья-подделки пакета во временном каталоге
(tempfile.mkdtemp; дерево пакета не трогает) и гоняет проверку ключом --root в этом же процессе: по случаю с каждой
стороны каждой границы. Последний случай — НАСТОЯЩЕЕ дерево пакета, отдельным процессом, как в CI. Службу не зовёт,
dotnet не запускает. Имена в опытных файлах нейтральные: HELM, OMEGA, KEEL, RUDDER.

ГДЕ ЖИВЁТ. В vnext/tools, рядом с проверкой: это инструмент самого пакета, в контур он не ставится.

СЛУЧАИ (имя — как в наборах случаев реестра BREAKS ниже)
  str-list-unchecked · str-list-checked        список, первый элемент — строка "dotnet": без замера (находка) · с замером
  name-list-unchecked · name-list-checked      первый элемент — имя переменной dotnet, как в mezo_wall.py: находка · проходит
  attr-unchecked · wrapper-unchecked           атрибут cfg.dotnet_path · str(dotnet) — находки
  tuple-path-unchecked                         кортеж с путём к dotnet.exe — находка
  hint-strings                                 подсказки строкой, f-строкой и в docstring сборку не вызывают — проходит
  split-unchecked · shlex-unchecked            "dotnet build ….split()" · shlex.split("dotnet build …") — находки
  shell-string-unchecked · os-system-unchecked строка команды в subprocess.run(…, shell=True) · os.system(f"…") — находки
  concat-unchecked                             ["dotnet"] + ["build", …] — находка
  forms-checked                                все десять форм выше с замером перед ними — проходит, и в счёте все десять
  run-unchecked · run-no-build · publish-no-build
                                               dotnet run без --no-build (находка) · run и publish с --no-build (проходят)
  run-no-build-after-dashes                    --no-build после «--» — аргумент запускаемой программы, не dotnet: находка
  test-unchecked · publish-unchecked · pack-unchecked · msbuild-unchecked · watch-unchecked
                                               неявная сборка — находки
  dll-launch · list-sdks · names-tuple         прямой запуск dll · dotnet --list-sdks через переменную · кортеж имён
                                               программы — проходят
  check-after · check-other-function · nested-def-check
                                               замер ниже сборки · в другой функции · во вложенной функции — находки
  check-in-try                                 замер в try с отказом через except (форма трёх мест выпуска) — проходит
  module-checked · module-after · module-check-function-build
                                               уровень модуля: замер выше (проходит) · ниже (находка) · замер на уровне
                                               модуля, сборка в функции (находка)
  wall-pair-exempt · wall-pair-crlf            пара mezo_wall.py одинакова (и одинакова без учёта концов строк): сборка
                                               без замера в ней проходит, в счёте обе
  wall-pair-differs · wall-pair-missing · wall-name-elsewhere
                                               копии разошлись (находка) · второй копии нет (находка, и сборка в первой
                                               судится) · mezo_wall.py по другому пути не освобождён (находка)
  github-not-judged · nodot-judged · ps1-not-judged
                                               .github не судится · тот же файл в каталоге без точки — находка · .ps1 не
                                               судится
  syntax-error · no-py · not-pack-root         файл не разбирается · файлов .py нет · нет каталога scripts — код 2
  real-pack                                    настоящее дерево пакета — код 0 (отдельный процесс)

НАРОЧНЫЕ ПОЛОМКИ (реестр BREAKS: «список пар (образец, замена), набор случаев, что ломается»; копия текста проверки во
временном каталоге; образец обязан встретиться в файле-цели ровно ОДИН раз — иначе «НЕ ПРОВЕРЕНО» и код 2). Каждая
обязана провалить РОВНО названные случаи на деревьях-подделках (настоящее дерево под поломками не гоняется). Поломки: на
обе формы первого элемента (строка "dotnet" и имя переменной) и на атрибут; на run без --no-build и на неявные сборки;
на --no-build и на его место (до «--»); «каждый вызов dotnet — сборка»; «подкоманда не буквами — сборка»; на область замера и на порядок; на
освобождение mezo_wall.py, сличение копий и концы строк; на границу .github; на формы .split()/shlex.split, строку
команды и сложение списков; «поиск по тексту строк» вместо разбора; на код 2 у неразобранного файла и пустого дерева;
на код 1 у находок.

КОДЫ ВЫХОДА: 0 — всё прошло · 1 — есть провал · 2 — провалов нет, но поломка не легла (НЕ ПРОВЕРЕНО) или приёмка не
запустилась (нет проверки, имена случаев не сходятся).

    python vnext/tools/bite-dotnet-builds.py            # временный каталог убирается после прогона
    python vnext/tools/bite-dotnet-builds.py --keep     # временный каталог остаётся, путь напечатан
"""
import argparse
import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "prototype"))
import mezo_stand  # noqa: E402 — уборка временного каталога, которая называет, чего убрать не смогла
GUARD_NAME = "guard-dotnet-builds.py"
TOOL = HERE / GUARD_NAME
HELM = "vnext/prototype/helm.py"
CHECK = "mezo_wall.check_build_memory()"
FN_HEAD = ("import os\nimport shlex\nimport subprocess\nimport mezo_wall\n\n\n"
           "def helm(proj, dotnet, cfg, dll):\n")              # тело функции helm начинается со строки 8


def fn(*body):
    """Файл helm.py: функция helm с телом body (строки без отступа)."""
    return FN_HEAD + "".join(f"    {line}\n" for line in body)


def at(index, path=HELM):
    """Ссылка «файл:строка» на строку index тела функции helm."""
    return f"{path}:{8 + index}"


def pack(files, scripts=True):
    """Дерево-подделка: {путь: текст или байты}; каталог scripts есть всегда, если не сказано иначе."""
    tree = dict(files)
    if scripts and not any(p.startswith("scripts/") for p in tree):
        tree["scripts/keel.py"] = "KEEL = 1\n"
    return tree


FORMS = [
    'subprocess.run(["dotnet", "build", "KEEL.csproj"])',
    'subprocess.run([dotnet, "build", "KEEL.csproj"])',
    'subprocess.run([cfg.dotnet_path, "build", proj])',
    'subprocess.run([str(dotnet), "build", proj])',
    'subprocess.run(("C:/tools/RUDDER/dotnet.exe", "build", proj))',
    'subprocess.run("dotnet build KEEL.csproj".split())',
    'subprocess.run(shlex.split("dotnet build KEEL.csproj"))',
    'subprocess.run("dotnet build KEEL.csproj", shell=True)',
    'os.system(f"dotnet build {proj}")',
    'subprocess.run(["dotnet"] + ["build", proj])',
]
HINTS = ('"""Подсказка: dotnet build KEEL.csproj, затем dotnet run --project OMEGA."""\n'
         "import subprocess\n\n\n"
         "def helm(proj):\n"
         '    print("подними: dotnet run --project OMEGA -- --db RUDDER.db")\n'
         '    print(f"собрать: dotnet build {proj}")\n'
         '    subprocess.run(["git", "status"])\n')
WALL = ("import shutil\nimport subprocess\n\n\n"
        "def build_from_sources():\n"
        '    dotnet = shutil.which("dotnet")\n'
        '    subprocess.run([dotnet, "build", "KEEL.csproj"])\n')      # сборка без замера — строка 7
WALL_CHECKED = ("import shutil\nimport subprocess\n\n\n"
                "def build_from_sources():\n"
                "    check_build_memory()\n"
                '    dotnet = shutil.which("dotnet")\n'
                '    subprocess.run([dotnet, "build", "KEEL.csproj"])\n')
MODULE = "import subprocess\nimport mezo_wall\n\n"
NO_FINDINGS = "находок нет"

CASES = [
    # ── формы вызова dotnet ──
    ("str-list-unchecked", "список, первый элемент — строка \"dotnet\", build без замера — находка",
     pack({HELM: fn(FORMS[0])}), 1, [at(0), "dotnet build", "первый элемент — строка"]),
    ("str-list-checked", "тот же вызов, перед ним в той же функции check_build_memory — проходит",
     pack({HELM: fn(CHECK, FORMS[0])}), 0, [NO_FINDINGS]),
    ("name-list-unchecked", "первый элемент — имя переменной dotnet (как в mezo_wall.py) — находка",
     pack({HELM: fn(FORMS[1])}), 1, [at(0), "первый элемент — имя с dotnet"]),
    ("name-list-checked", "тот же вызов с замером перед ним — проходит",
     pack({HELM: fn(CHECK, FORMS[1])}), 0, [NO_FINDINGS]),
    ("attr-unchecked", "первый элемент — атрибут cfg.dotnet_path — находка",
     pack({HELM: fn(FORMS[2])}), 1, [at(0)]),
    ("wrapper-unchecked", "первый элемент — str(dotnet) — находка",
     pack({HELM: fn(FORMS[3])}), 1, [at(0)]),
    ("tuple-path-unchecked", "кортеж, первый элемент — путь к dotnet.exe — находка",
     pack({HELM: fn(FORMS[4])}), 1, [at(0), "кортеж"]),
    ("hint-strings", "подсказки строкой, f-строкой и в docstring сборку не вызывают — проходит",
     pack({HELM: HINTS}), 0, [NO_FINDINGS]),
    ("split-unchecked", "\"dotnet build ….split()\" — находка",
     pack({HELM: fn(FORMS[5])}), 1, [at(0), "строка.split()"]),
    ("shlex-unchecked", "shlex.split(\"dotnet build …\") — находка",
     pack({HELM: fn(FORMS[6])}), 1, [at(0), "shlex.split(строка)"]),
    ("shell-string-unchecked", "строка команды в subprocess.run(…, shell=True) — находка",
     pack({HELM: fn(FORMS[7])}), 1, [at(0), "строка команды в run(…)"]),
    ("os-system-unchecked", "f-строка команды в os.system — находка",
     pack({HELM: fn(FORMS[8])}), 1, [at(0), "строка команды в system(…)"]),
    ("concat-unchecked", "сложение списков [\"dotnet\"] + [\"build\", …] — находка",
     pack({HELM: fn(FORMS[9])}), 1, [at(0), "сложение списков"]),
    ("forms-checked", "все десять форм с замером перед ними — проходит, и все десять в счёте",
     pack({HELM: fn(CHECK, *FORMS)}), 0, [NO_FINDINGS, "с замером перед собой 10,"]),
    # ── что собирает ──
    ("run-unchecked", "dotnet run без --no-build — находка",
     pack({HELM: fn('subprocess.run(["dotnet", "run", "--project", "HELM"])')}), 1, [at(0), "dotnet run без --no-build"]),
    ("run-no-build", "dotnet run --no-build (как bite-tasks-by-track.py) — проходит",
     pack({HELM: fn('subprocess.Popen(["dotnet", "run", "--no-build", "--project", str(proj), "--", "--port", "5"])')}),
     0, [NO_FINDINGS]),
    ("run-no-build-after-dashes", "--no-build после «--» (аргумент запускаемой программы, не dotnet) — находка",
     pack({HELM: fn('subprocess.run(["dotnet", "run", "--project", "HELM", "--", "--no-build"])')}), 1,
     [at(0), "dotnet run без --no-build"]),
    ("publish-no-build", "dotnet publish --no-build — проходит",
     pack({HELM: fn('subprocess.run(["dotnet", "publish", "KEEL.csproj", "--no-build"])')}), 0, [NO_FINDINGS]),
    ("test-unchecked", "dotnet test собирает неявно — находка",
     pack({HELM: fn('subprocess.run(["dotnet", "test", "OMEGA.sln"])')}), 1, [at(0), "dotnet test"]),
    ("publish-unchecked", "dotnet publish собирает неявно — находка",
     pack({HELM: fn('subprocess.run(["dotnet", "publish", "KEEL.csproj"])')}), 1, [at(0), "dotnet publish"]),
    ("pack-unchecked", "dotnet pack собирает неявно — находка",
     pack({HELM: fn('subprocess.run(["dotnet", "pack", "KEEL.csproj"])')}), 1, [at(0), "dotnet pack"]),
    ("msbuild-unchecked", "dotnet msbuild собирает — находка",
     pack({HELM: fn('subprocess.run(["dotnet", "msbuild", "KEEL.csproj"])')}), 1, [at(0), "dotnet msbuild"]),
    ("watch-unchecked", "dotnet watch собирает — находка",
     pack({HELM: fn('subprocess.run(["dotnet", "watch", "run"])')}), 1, [at(0), "dotnet watch"]),
    ("dll-launch", "прямой запуск dll [\"dotnet\", str(dll), …] (как bite-periscope-steps-births.py) — проходит",
     pack({HELM: fn('subprocess.Popen(["dotnet", str(dll), "--db", "RUDDER.db"])')}), 0, [NO_FINDINGS]),
    ("list-sdks", "dotnet --list-sdks через переменную (как mezo_wall.py) — проходит",
     pack({HELM: fn('subprocess.run([dotnet, "--list-sdks"])')}), 0, [NO_FINDINGS]),
    ("names-tuple", "кортеж имён программы (\"dotnet\", \"dotnet.exe\", \"dotnet.cmd\") — не сборка, проходит",
     pack({HELM: 'NAMES = ("dotnet", "dotnet.exe", "dotnet.cmd")\n'}), 0, [NO_FINDINGS]),
    # ── где стоит замер ──
    ("check-after", "замер ниже сборки в той же функции — находка",
     pack({HELM: fn(FORMS[0], CHECK)}), 1, [at(0), "НИЖЕ"]),
    ("check-other-function", "замер в другой функции выше по файлу — находка",
     pack({HELM: MODULE + "\ndef keel():\n    " + CHECK + "\n\n\ndef helm(proj):\n"
           '    subprocess.run(["dotnet", "build", proj])\n'}), 1, [f"{HELM}:10", "в функции «helm» нет вызова"]),
    ("nested-def-check", "замер во вложенной функции (она не исполняется) — находка",
     pack({HELM: fn("def omega():", "    " + CHECK, 'subprocess.run(["dotnet", "build", proj])')}), 1, [at(2)]),
    ("check-in-try", "замер в try, отказ через except (форма трёх мест выпуска) — проходит",
     pack({HELM: fn("try:", "    print(" + CHECK + ")", "except mezo_wall.WallError as e:", "    return 2",
                    'subprocess.run(["dotnet", "build", proj])')}), 0, [NO_FINDINGS, "с замером перед собой 1,"]),
    ("module-checked", "уровень модуля: замер выше сборки — проходит",
     pack({HELM: MODULE + "print(" + CHECK + ")\n" + FORMS[0] + "\n"}), 0, [NO_FINDINGS, "с замером перед собой 1,"]),
    ("module-after", "уровень модуля: замер ниже сборки — находка",
     pack({HELM: MODULE + FORMS[0] + "\n" + CHECK + "\n"}), 1, [f"{HELM}:4", "на уровне модуля", "НИЖЕ"]),
    ("module-check-function-build", "замер на уровне модуля, сборка в функции — находка",
     pack({HELM: MODULE + CHECK + "\n\n\ndef helm(proj):\n" + '    subprocess.run(["dotnet", "build", proj])\n'}), 1,
     [f"{HELM}:8"]),
    # ── mezo_wall.py ──
    ("wall-pair-exempt", "пара mezo_wall.py одинакова: сборка без замера в ней проходит",
     pack({"scripts/mezo_wall.py": WALL, "vnext/prototype/mezo_wall.py": WALL}), 0, [NO_FINDINGS, "в mezo_wall.py 2"]),
    ("wall-pair-crlf", "копии различаются только концами строк — пара одинакова, проходит",
     pack({"scripts/mezo_wall.py": WALL.replace("\n", "\r\n").encode("utf-8"), "vnext/prototype/mezo_wall.py": WALL}),
     0, [NO_FINDINGS, "в mezo_wall.py 2"]),
    ("wall-pair-differs", "копии mezo_wall.py разошлись — находка",
     pack({"scripts/mezo_wall.py": WALL_CHECKED, "vnext/prototype/mezo_wall.py": WALL_CHECKED + "# KEEL\n"}), 1,
     ["разошлись"]),
    ("wall-pair-missing", "второй копии нет: находка, и сборка в первой судится как в прочих файлах",
     pack({"scripts/mezo_wall.py": WALL}), 1, ["пары нет", "scripts/mezo_wall.py:7"]),
    ("wall-name-elsewhere", "mezo_wall.py по другому пути не освобождён — находка",
     pack({"vnext/tools/mezo_wall.py": WALL}), 1, ["vnext/tools/mezo_wall.py:7"]),
    # ── граница ──
    ("github-not-judged", "файл в .github не судится — проходит",
     pack({".github/scripts/ci_build.py": fn(FORMS[0])}), 0, [NO_FINDINGS]),
    ("nodot-judged", "тот же файл в каталоге без точки — находка",
     pack({"github/scripts/ci_build.py": fn(FORMS[0])}), 1, [at(0, "github/scripts/ci_build.py")]),
    ("ps1-not-judged", "файл .ps1 со сборкой не судится — проходит",
     pack({"tools/build.ps1": "dotnet build KEEL.csproj\n"}), 0, [NO_FINDINGS]),
    # ── не смогла мерить ──
    ("syntax-error", "файл не разбирается — код 2",
     pack({HELM: "def helm(:\n"}), 2, ["не разбирается", HELM]),
    ("no-py", "файлов .py нет — код 2",
     pack({"scripts/README.md": "KEEL\n"}), 2, ["нет ни одного файла .py"]),
    ("not-pack-root", "нет каталога scripts — код 2",
     pack({HELM: fn(FORMS[0])}, scripts=False), 2, ["нет каталога scripts"]),
]
FINDING_CASES = {name for name, _t, _tree, want, _w in CASES if want == 1}

BREAKS = {
    "head-string-missed": (
        [("        return isinstance(node.value, str) and exe_name(node.value) in DOTNET_EXE_NAMES\n",
          "        return False  # нарочная поломка: строка \"dotnet\" первым элементом не видна\n")],
        {"str-list-unchecked", "tuple-path-unchecked", "concat-unchecked", "forms-checked", "run-unchecked",
         "run-no-build-after-dashes",
         "test-unchecked", "publish-unchecked", "pack-unchecked", "msbuild-unchecked", "watch-unchecked", "check-after",
         "check-other-function", "nested-def-check", "module-after", "module-check-function-build", "nodot-judged",
         "check-in-try", "module-checked"},
        "строка \"dotnet\" первым элементом не видна"),
    "head-name-missed": (
        [("        return DOTNET_WORD in node.id.lower()\n",
          "        return False  # нарочная поломка: имя переменной с dotnet первым элементом не видно\n")],
        {"name-list-unchecked", "wrapper-unchecked", "forms-checked", "wall-pair-exempt", "wall-pair-crlf",
         "wall-pair-missing", "wall-name-elsewhere"},
        "имя переменной с dotnet первым элементом не видно"),
    "head-attr-missed": (
        [("        return DOTNET_WORD in node.attr.lower()\n",
          "        return False  # нарочная поломка: атрибут с dotnet первым элементом не виден\n")],
        {"attr-unchecked", "forms-checked"},
        "атрибут с dotnet не виден"),
    "run-not-building": (
        [('BUILDING_VERBS = ("build", "run", "test", "publish", "pack", "msbuild", "watch")\n',
          'BUILDING_VERBS = ("build", "test", "publish", "pack", "msbuild", "watch")  # нарочная поломка: run не собирает\n')],
        {"run-unchecked", "run-no-build-after-dashes"},
        "dotnet run не считается сборкой"),
    "implicit-not-building": (
        [('BUILDING_VERBS = ("build", "run", "test", "publish", "pack", "msbuild", "watch")\n',
          'BUILDING_VERBS = ("build", "run")  # нарочная поломка: неявные сборки не в счёте\n')],
        {"test-unchecked", "publish-unchecked", "pack-unchecked", "msbuild-unchecked", "watch-unchecked"},
        "test, publish, pack, msbuild, watch не считаются сборкой"),
    "no-build-ignored": (
        [("    if verb in NO_BUILD_VERBS and NO_BUILD_FLAG in own:\n",
          "    if False:  # нарочная поломка: --no-build не читается\n")],
        {"run-no-build", "publish-no-build"},
        "--no-build не читается"),
    "app-args-counted": (
        [("    own = rest[:rest.index(APP_ARGS_MARK)] if APP_ARGS_MARK in rest else rest    # слова самой команды dotnet\n",
          "    own = rest  # нарочная поломка: --no-build после «--» засчитывается\n")],
        {"run-no-build-after-dashes"},
        "--no-build после «--» засчитывается как ключ dotnet"),
    "every-dotnet-builds": (
        [("    kind, verb, rest = verb_of(items)\n",
          "    kind, verb, rest = verb_of(items)\n    return verb or \"build\"  # нарочная поломка: каждый вызов dotnet — сборка\n")],
        {"run-no-build", "publish-no-build", "dll-launch", "list-sdks", "names-tuple"},
        "каждый вызов dotnet судится как сборка"),
    "unknown-verb-builds": (
        [("            return \"unknown\", None, items[i + 1:]\n",
          "            return \"verb\", \"build\", items[i + 1:]  # нарочная поломка: подкоманда не буквами — сборка\n")],
        {"dll-launch"},
        "подкоманда не буквами судится как сборка"),
    "scope-whole-file": (
        [("        calls = scope_calls(scope)\n",
          "        calls = [c for c in ast.walk(tree) if isinstance(c, ast.Call) and call_name(c.func) == MEMORY_CALL]"
          "  # нарочная поломка: замер ищется во всём файле\n")],
        {"check-other-function", "nested-def-check", "module-check-function-build"},
        "замер засчитывается из любого места файла"),
    "order-ignored": (
        [("        before = [c for c in calls if position(c) < position(node)]\n",
          "        before = calls  # нарочная поломка: порядок не в счёт\n")],
        {"check-after", "module-after"},
        "замер ниже сборки засчитывается"),
    "wall-not-exempt": (
        [("    return set(WALL_PAIR), None\n",
          "    return set(), None  # нарочная поломка: mezo_wall.py не освобождён\n")],
        {"wall-pair-exempt", "wall-pair-crlf"},
        "mezo_wall.py не освобождён"),
    "wall-divergence-ignored": (
        [("    if left != right:\n",
          "    if False:  # нарочная поломка: расхождение копий не замечается\n")],
        {"wall-pair-differs"},
        "расхождение копий mezo_wall.py не замечается"),
    "wall-line-ends-counted": (
        [('    left, right = (p.read_bytes().replace(b"\\r\\n", b"\\n") for p in paths)\n',
          "    left, right = (p.read_bytes() for p in paths)  # нарочная поломка: концы строк в счёт\n")],
        {"wall-pair-crlf"},
        "концы строк копий в счёт"),
    "dot-dirs-judged": (
        [('        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS)\n',
          "        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)  # нарочная поломка: .github судится\n")],
        {"github-not-judged"},
        "каталоги с точкой (.github) судятся"),
    "split-forms-missed": (
        [('    if isinstance(node.func, ast.Attribute) and node.func.attr == "split":\n',
          "    if False:  # нарочная поломка: .split() и shlex.split не видны\n")],
        {"split-unchecked", "shlex-unchecked", "forms-checked"},
        ".split() и shlex.split не видны"),
    "command-strings-missed": (
        [("    elif name in COMMAND_CALLS + SHELL_CALLS:\n",
          "    elif False:  # нарочная поломка: строка команды в subprocess.* и os.system не видна\n")],
        {"shell-string-unchecked", "os-system-unchecked", "forms-checked"},
        "строка команды в subprocess.* и os.system не видна"),
    "concat-missed": (
        [("    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):\n        left = sequence_parts(node.left, used)\n",
          "    if False:  # нарочная поломка: сложение списков не видно\n        left = sequence_parts(node.left, used)\n")],
        {"concat-unchecked", "forms-checked"},
        "сложение списков не видно"),
    "text-search": (
        [("        if isinstance(node, ast.Call):\n            hit = call_command(node)\n",
          "        if isinstance(node, ast.Constant) and isinstance(node.value, str) and (\"dotnet build\" in node.value\n"
          "                                                                         or \"dotnet run\" in node.value):\n"
          "            found.append((node, \"строка текста\", [\"build\"]))  # нарочная поломка: поиск по тексту строк\n"
          "        if isinstance(node, ast.Call):\n            hit = call_command(node)\n")],
        {"hint-strings", "forms-checked"},
        "строки ищутся по тексту, а не разбором вызова"),
    "syntax-error-skipped": (
        [('        raise CannotMeasure(f"{rel}: файл не разбирается (SyntaxError, строка {e.lineno}) — судить его нельзя") from e\n',
          "        return [], 0, 0, 0, []  # нарочная поломка: неразобранный файл молча пропускается\n")],
        {"syntax-error"},
        "неразобранный файл молча пропускается"),
    "empty-tree-passes": (
        [("    if not files:\n",
          "    if False:  # нарочная поломка: пустое дерево — «находок нет»\n")],
        {"no-py"},
        "дерево без файлов .py проходит"),
    "findings-code-zero": (
        [("    return 1 if findings else 0\n",
          "    return 0  # нарочная поломка: находки печатаются, а код 0\n")],
        FINDING_CASES,
        "находки печатаются, а код 0 (проваливает все случаи с находками)"),
}


def build(root: Path, tree: dict) -> Path:
    for rel, body in tree.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body if isinstance(body, bytes) else body.encode("utf-8"))
    return root


def load(path: Path, name: str):
    spec_ = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(mod)
    return mod


def run_guard(mod, root: Path):
    """Проверка (или её поломанная копия) с ключом --root в этом же процессе: (код, вывод)."""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            code_ = mod.main(["--root", str(root)])
    except SystemExit as e:
        code_ = e.code if isinstance(e.code, int) else 2
    except Exception as e:                       # поломанная копия упала — это тоже «случай не прошёл»
        code_ = f"сбой {e.__class__.__name__}: {e}"
    return code_, buf.getvalue()


def judge_cases(mod, roots: dict) -> dict:
    """{имя случая: (прошёл ли, код, недостающие слова)}."""
    out = {}
    for name, _title, _tree, want, words in CASES:
        code_, text = run_guard(mod, roots[name])
        missing = [w for w in words if w not in text]
        out[name] = (code_ == want and not missing, code_, missing)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Приёмка проверки guard-dotnet-builds.py: случаи на деревьях-подделках и "
                                             "нарочные поломки в копиях её текста",
                                 epilog="Код выхода: 0 — всё прошло; 1 — есть провал; 2 — НЕ ПРОВЕРЕНО или не запустилась.")
    ap.add_argument("--keep", action="store_true", help="не убирать временный каталог (путь печатается)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not TOOL.is_file():
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет проверки {TOOL.as_posix()} — мерить нечем")
        return 2
    names = [c[0] for c in CASES]
    twice = sorted({n for n in names if names.count(n) > 1})
    strange = sorted({c for _p, cases, _w in BREAKS.values() for c in cases} - set(names))
    if twice or strange:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: имена случаев дважды {twice} · поломки называют случаи, которых нет {strange}")
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="bite-dotnet-builds-"))
    failed, unchecked, caught = 0, 0, 0
    try:
        roots = {name: build(tmp / "packs" / name, tree) for name, _t, tree, _w, _s in CASES}
        clean = judge_cases(load(TOOL, "guard_dotnet_builds_clean"), roots)
        for name, title, _tree, want, words in CASES:
            ok, code_, missing = clean[name]
            failed += not ok
            print(f"{'✅' if ok else '❌'} {name} {title}\n   код {code_} (ждали {want})"
                  + (f"; нет слов: {missing}" if missing else f"; слова на месте: {words}"))

        # настоящее дерево пакета — отдельным процессом, как в CI
        done = subprocess.run([sys.executable, "-X", "utf8", str(TOOL)], capture_output=True, stdin=subprocess.DEVNULL,
                              timeout=300)
        out = (done.stdout + done.stderr).decode("utf-8", "replace").strip().splitlines()
        ok = done.returncode == 0 and bool(out) and out[-1].startswith("✅ сборки dotnet")
        failed += not ok
        print(f"{'✅' if ok else '❌'} real-pack настоящее дерево пакета — код 0\n   код {done.returncode}; "
              f"итог: {out[-1].lstrip('✅❌ ') if out else 'вывода нет'}")
        if not ok:
            print("\n".join("   " + line for line in out[-15:]))

        # нарочные поломки — в копиях текста проверки; каждая обязана провалить ровно названные случаи
        src = TOOL.read_text(encoding="utf-8").replace("\r\n", "\n")
        for name, (pairs, cases, what) in BREAKS.items():
            text = src
            for old, new in pairs:
                n = text.count(old)
                if n != 1:
                    print(f"⛔ {name} НЕ ПРОВЕРЕНО: образец поломки найден {n} раз (ждали 1): {old.strip()[:70]!r}")
                    unchecked += 1
                    break
                text = text.replace(old, new)
            else:
                copy = tmp / "breaks" / name / GUARD_NAME
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_text(text, encoding="utf-8", newline="\n")
                got = judge_cases(load(copy, "guard_dotnet_break_" + name.replace("-", "_")), roots)
                fell = {c for c, (ok, _code, _m) in got.items() if not ok}
                exact = fell == cases
                caught += exact
                failed += not exact
                print(f"{'✅' if exact else '❌'} {name} ({what}) проваливает ровно: {', '.join(sorted(cases))}"
                      + ("" if exact else f"\n   а провалились: {', '.join(sorted(fell)) or 'ни одного'}"))
    finally:
        if a.keep:
            print(f"временный каталог оставлен: {tmp.as_posix()}")
        else:
            mezo_stand.remove_tree(tmp)    # только свой каталог из tempfile.mkdtemp; не убрался — скажет
    total = len(CASES) + 1
    ok = failed == 0 and unchecked == 0
    word = ("✅ ПРИЁМКА ПРОВЕРКИ СБОРОК dotnet ПРИНЯТА" if ok else "❌ ПРИЁМКА ПРОВЕРКИ СБОРОК dotnet НЕ ПРИНЯТА" if failed
            else "⛔ ПРИЁМКА ПРОВЕРКИ СБОРОК dotnet: провалов нет, но НЕ ПРОВЕРЕНО поломок " + str(unchecked))
    print(f"\n{word} — случаев {total}, нарочных поломок поймано {caught} из {len(BREAKS)}")
    return 1 if failed else 2 if unchecked else 0


if __name__ == "__main__":
    sys.exit(main())
