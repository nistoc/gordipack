# -*- coding: utf-8 -*-
r"""ПРИЁМКА ПРОВЕРКИ ОТКАЗОВ СРЕДЫ: vnext/tools/guard-refusal-exit.py.

ЧТО ПРОВЕРЯЕТ. Проверка разбором кода находит в приёмках bite-*.py (scripts/, vnext/prototype/, vnext/tools/), в обеих
копиях mezo_stand.py и в vnext/prototype/mezo_target.py вызовы sys.exit(…), exit(…) и SystemExit(…), первый аргумент
которых несёт текст буквами с приметой «НЕ ЗАПУСТИЛ» / «НЕ ЗАПУЩЕН»: такой выход печатает отказ среды кодом 1, и прогон
приёмок читает его как провал. Освобождение — комментарий «# выход текстом оставлен: <причина>» над вызовом или на его
строках. Приёмка строит маленькие деревья-подделки пакета во временном каталоге (tempfile.mkdtemp; дерево пакета не
трогает) и гоняет проверку ключом --root в этом же процессе: по случаю с каждой стороны каждой границы. Последний случай —
НАСТОЯЩЕЕ дерево пакета, отдельным процессом, как в CI. Опытные файлы не исполняются. Имена в них нейтральные: HELM,
OMEGA, KEEL, RUDDER.

ГДЕ ЖИВЁТ. В vnext/tools, рядом с проверкой: это инструмент самого пакета, в контур он не ставится.

СЛУЧАИ (имя — как в наборах случаев реестра BREAKS ниже)
  sys-exit-literal · raise-literal · systemexit-no-raise · bare-exit
                                     sys.exit("…") · raise SystemExit("…") · SystemExit("…") без raise · exit("…") с
                                     приметой — находки
  second-mark                        вторая примета «НЕ ЗАПУЩЕН» — находка
  fstring · concat-left · concat-right · percent · format
                                     f-строка · «+» с приметой слева и справа · оператор «%» · "…".format(…) — находки
  refuse-silent · finish-2-silent    mezo_stand.refuse("…") · print("…", file=sys.stderr) и sys.exit(mezo_stand.finish(2)) — проходят
  print-exit-2-silent · above-import-silent
                                     print("…", file=sys.stderr) и sys.exit(2) в файле без mezo_stand · выше его
                                     подключения — проходят
  direct-exit-2 · direct-raise-2     sys.exit(2) · raise SystemExit(2) ниже import mezo_stand — находки
  other-code-silent                  sys.exit(0), sys.exit(1), sys.exit(True) ниже import mezo_stand — проходят
  unmarked-silent                    текст без приметы (ПРИЁМКА НЕ СОСТОЯЛАСЬ, провал) — проходит, оба выхода в счёте
  variable-silent                    текст в переменной — проходит (граница, названная в проверке)
  other-calls-silent                 runner.exit(…), sys.stderr.write(…), raise RuntimeError(…) с приметой — проходят
  outside-scope-silent               примета в файле не bite-*.py, в другом каталоге, во вложенном каталоге — проходит
  dir-scripts · dir-tools            приёмка в scripts/ и в vnext/tools/ — находки
  stand-pair-judged · target-judged  обе копии mezo_stand.py · mezo_target.py — находки
  keep-above · keep-inline           освобождение строкой над вызовом и на строке вызова — проходят, строка «✓»
  keep-no-reason · keep-far · keep-code-tail
                                     освобождение без причины · через пустую строку · в хвосте строки с кодом — находки
  syntax-error · no-scope · not-pack-root
                                     файл не разбирается · в области ни одного файла · нет каталога scripts — код 2
  real-pack                          настоящее дерево пакета — код 0 (отдельный процесс)

НАРОЧНЫЕ ПОЛОМКИ (реестр BREAKS: «список пар (образец, замена), набор случаев, что ломается»; копия текста проверки во
временном каталоге; образец обязан встретиться в файле-цели ровно ОДИН раз — иначе «НЕ ПРОВЕРЕНО» и код 2). Каждая
обязана провалить РОВНО названные случаи на деревьях-подделках (настоящее дерево под поломками не гоняется). Поломки: на
каждый вид выхода (sys.exit, SystemExit, exit) и на вторую примету; на каждую форму текста (f-строка, «+», правая часть
«+», «%», format); на область (vnext/tools, scripts, пара mezo_stand.py, mezo_target.py, «любой .py», вложенные каталоги);
на освобождение (не читается, без причины, в хвосте строки с кодом, через строку, на строках вызова); «любой вызов с
приметой — находка»; «текст без приметы — находка»; на код 2 у неразобранного файла, пустой области и чужого корня; на
код 1 у находок.
Строки в перечень vnext/tools/break-anchors.tsv не вносятся: guard-break-anchors.py судит только приёмки
vnext/prototype/bite-*.py (его граница названа вслух), а образцы этой приёмки сверяет она сама — «ровно один раз».

КОДЫ ВЫХОДА: 0 — всё прошло · 1 — есть провал · 2 — провалов нет, но поломка не легла (НЕ ПРОВЕРЕНО) или приёмка не
запустилась (нет проверки, имена случаев не сходятся).

    python vnext/tools/bite-refusal-exit.py            # временный каталог убирается после прогона
    python vnext/tools/bite-refusal-exit.py --keep     # временный каталог остаётся, путь напечатан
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
GUARD_NAME = "guard-refusal-exit.py"
TOOL = HERE / GUARD_NAME
HELM = "vnext/prototype/bite-helm.py"
FN_HEAD = ("import os\nimport sys\nimport mezo_stand\n\n\n"
           "def main(name, prefix, runner):\n")             # тело функции main начинается со строки 7
FN_HEAD_BARE = FN_HEAD.replace("import mezo_stand\n", "import re\n")   # то же без помощника стендов
NO_FINDINGS = "находок нет"
PAST = "мимо помощника стендов"
REFUSAL = '"⛔ НЕ ЗАПУСТИЛАСЬ: нет KEEL"'
KEEP = "# выход текстом оставлен: обработчик OMEGA ждёт в e.code текст"


def fn(*body):
    """Файл приёмки-подделки: функция main с телом body (строки без отступа; пустая строка — пустая)."""
    return FN_HEAD + "".join(f"    {line}\n" if line else "\n" for line in body)


def at(index, path=HELM):
    """Ссылка «файл:строка» на строку index тела функции main."""
    return f"{path}:{7 + index}"


def pack(files, scripts=True):
    """Дерево-подделка: {путь: текст}; каталог scripts есть всегда, если не сказано иначе."""
    tree = dict(files)
    if scripts and not any(p.startswith("scripts/") for p in tree):
        tree["scripts/keel.py"] = "KEEL = 1\n"
    return tree


CASES = [
    # ── виды выхода ──
    ("sys-exit-literal", "sys.exit со строкой с приметой — находка",
     pack({HELM: fn(f"sys.exit({REFUSAL})")}), 1, [at(0), "· sys.exit(…) ·", "нет KEEL"]),
    ("raise-literal", "raise SystemExit со строкой с приметой — находка",
     pack({HELM: fn('raise SystemExit("⛔ НЕ ЗАПУСТИЛАСЬ: нет OMEGA")')}), 1, [at(0), "· SystemExit(…) ·", "нет OMEGA"]),
    ("systemexit-no-raise", "SystemExit(…) без raise (исключение про запас) — находка",
     pack({HELM: fn('refusal = SystemExit("⛔ НЕ ЗАПУСТИЛАСЬ: нет HELM")', "raise refusal")}), 1,
     [at(0), "· SystemExit(…) ·", "нет HELM"]),
    ("bare-exit", "exit(…) со строкой с приметой — находка",
     pack({HELM: fn('exit("⛔ НЕ ЗАПУСТИЛАСЬ: нет RUDDER")')}), 1, [at(0), "· exit(…) ·", "нет RUDDER"]),
    ("second-mark", "вторая примета «НЕ ЗАПУЩЕН» — находка",
     pack({HELM: fn('sys.exit("⛔ KEEL НЕ ЗАПУЩЕН — стенд не собран")')}), 1, [at(0), "KEEL НЕ ЗАПУЩЕН"]),
    # ── формы текста ──
    ("fstring", "f-строка с приметой — находка, вставка печатается знаком {…}",
     pack({HELM: fn('sys.exit(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет {name}")')}), 1, [at(0), "нет {…}"]),
    ("concat-left", "сложение «+», примета слева — находка",
     pack({HELM: fn('sys.exit("⛔ НЕ ЗАПУСТИЛАСЬ: нет " + name)')}), 1, [at(0), "НЕ ЗАПУСТИЛАСЬ: нет"]),
    ("concat-right", "сложение «+», примета справа — находка",
     pack({HELM: fn('raise SystemExit(prefix + " — HELM НЕ ЗАПУСТИЛАСЬ")')}), 1, [at(0), "{…} — HELM НЕ ЗАПУСТИЛАСЬ"]),
    ("percent", "оператор «%» — находка",
     pack({HELM: fn('sys.exit("⛔ НЕ ЗАПУСТИЛАСЬ: нет %s" % name)')}), 1, [at(0), "нет %s"]),
    ("format", "\"…\".format(…) — находка",
     pack({HELM: fn('sys.exit("⛔ НЕ ЗАПУСТИЛАСЬ: нет {}".format(name))')}), 1, [at(0), "нет {}"]),
    # ── то, что находкой не бывает ──
    ("refuse-silent", "mezo_stand.refuse с приметой — проходит",
     pack({HELM: fn(f"mezo_stand.refuse({REFUSAL})")}), 0, [NO_FINDINGS]),
    ("finish-2-silent", "print(…, file=sys.stderr) и sys.exit(mezo_stand.finish(2)) — проходит",
     pack({HELM: fn(f"print({REFUSAL}, file=sys.stderr)", "sys.exit(mezo_stand.finish(2))")}), 0, [NO_FINDINGS]),
    ("print-exit-2-silent", "print(…, file=sys.stderr) и sys.exit(2) в файле без mezo_stand — проходит",
     pack({HELM: FN_HEAD_BARE + f"    print({REFUSAL}, file=sys.stderr)\n    sys.exit(2)\n"}), 0, [NO_FINDINGS]),
    ("above-import-silent", "sys.exit(2) выше import mezo_stand — проходит: помощника ещё нет",
     pack({HELM: "import sys\nif len(sys.argv) > 9:\n    sys.exit(2)\nimport mezo_stand\n"}), 0, [NO_FINDINGS]),
    ("direct-exit-2", "sys.exit(2) ниже import mezo_stand — находка",
     pack({HELM: fn(f"print({REFUSAL}, file=sys.stderr)", "sys.exit(2)")}), 1, [at(1), "sys.exit(2) " + PAST]),
    ("direct-raise-2", "raise SystemExit(2) ниже import mezo_stand — находка",
     pack({HELM: fn("raise SystemExit(2)")}), 1, [at(0), "SystemExit(2) " + PAST]),
    ("other-code-silent", "sys.exit(0), sys.exit(1), sys.exit(True) — проходят",
     pack({HELM: fn("if name:", "    sys.exit(0)", "if prefix:", "    sys.exit(True)", "sys.exit(1)")}), 0, [NO_FINDINGS]),
    ("unmarked-silent", "выходы с текстом без приметы — проходят, оба в счёте",
     pack({HELM: fn('sys.exit("⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: KEEL")', 'raise SystemExit(f"🔴 провал {name}")')}), 0,
     [NO_FINDINGS, "выходов с текстом буквами 2"]),
    ("variable-silent", "текст с приметой в переменной — проходит (граница проверки)",
     pack({HELM: fn(f"text = {REFUSAL}", "sys.exit(text)")}), 0, [NO_FINDINGS]),
    ("other-calls-silent", "runner.exit, sys.stderr.write, RuntimeError с приметой — проходят",
     pack({HELM: fn(f"runner.exit({REFUSAL})", f"sys.stderr.write({REFUSAL})", f"raise RuntimeError({REFUSAL})")}), 0,
     [NO_FINDINGS]),
    # ── область ──
    ("outside-scope-silent", "примета вне области: не bite-*.py, другой каталог, вложенный каталог — проходит",
     pack({"vnext/prototype/bite-omega.py": "def main():\n    return 0\n",
           "vnext/prototype/helm-tool.py": fn(f"sys.exit({REFUSAL})"),
           "vnext/other/bite-helm.py": fn(f"sys.exit({REFUSAL})"),
           "vnext/prototype/nested/bite-helm.py": fn(f"sys.exit({REFUSAL})"),
           "scripts/keel.py": fn(f"sys.exit({REFUSAL})")}), 0, [NO_FINDINGS, "файлов 1,"]),
    ("dir-scripts", "приёмка в scripts/ — находка",
     pack({"scripts/bite-keel.py": fn(f"sys.exit({REFUSAL})")}), 1, [at(0, "scripts/bite-keel.py")]),
    ("dir-tools", "приёмка в vnext/tools/ — находка",
     pack({"vnext/tools/bite-keel.py": fn(f"sys.exit({REFUSAL})")}), 1, [at(0, "vnext/tools/bite-keel.py")]),
    ("stand-pair-judged", "обе копии mezo_stand.py — находки",
     pack({"scripts/mezo_stand.py": fn(f"sys.exit({REFUSAL})"),
           "vnext/prototype/mezo_stand.py": fn(f"sys.exit({REFUSAL})")}), 1,
     [at(0, "scripts/mezo_stand.py"), at(0, "vnext/prototype/mezo_stand.py")]),
    ("target-judged", "vnext/prototype/mezo_target.py — находка",
     pack({"vnext/prototype/mezo_target.py": fn(f"sys.exit({REFUSAL})")}), 1, [at(0, "vnext/prototype/mezo_target.py")]),
    # ── освобождение ──
    ("keep-above", "комментарий освобождения строкой прямо над вызовом — проходит, строка «✓»",
     pack({HELM: fn(KEEP, f"sys.exit({REFUSAL})")}), 0,
     [NO_FINDINGS, f"✓ {at(1)}", "обработчик OMEGA", "оставлены текстом с причиной 1"]),
    ("keep-inline", "комментарий освобождения на строке вызова — проходит, строка «✓»",
     pack({HELM: fn('sys.exit("⛔ НЕ ЗАПУСТИЛАСЬ: KEEL ждут "', f'         "текстом")  {KEEP}')}), 0,
     [NO_FINDINGS, f"✓ {at(0)}", "оставлены текстом с причиной 1"]),
    ("keep-no-reason", "комментарий освобождения без причины — находка",
     pack({HELM: fn("# выход текстом оставлен:", f"sys.exit({REFUSAL})")}), 1, [at(1), "без причины"]),
    ("keep-far", "комментарий освобождения через пустую строку — находка",
     pack({HELM: fn(KEEP, "", f"sys.exit({REFUSAL})")}), 1, [at(2)]),
    ("keep-code-tail", "комментарий освобождения в хвосте строки с другим кодом — находка",
     pack({HELM: fn(f"name = name.strip()  {KEEP}", f"sys.exit({REFUSAL})")}), 1, [at(1), "в хвосте строки"]),
    # ── отказ мерить ──
    ("syntax-error", "файл области не разбирается — код 2",
     pack({HELM: fn("sys.exit(")}), 2, ["не разбирается"]),
    ("no-scope", "в области ни одного файла — код 2",
     pack({"vnext/prototype/helm-tool.py": fn(f"sys.exit({REFUSAL})")}), 2, ["судить нечего"]),
    ("not-pack-root", "нет каталога scripts — код 2",
     pack({HELM: fn(f"sys.exit({REFUSAL})")}, scripts=False), 2, ["нет каталога scripts"]),
]
FINDING_CASES = {name for name, _t, _tree, want, _w in CASES if want == 1}

BREAKS = {
    "sys-exit-missed": (
        [('        return "sys.exit" if func.attr == "exit" else None\n',
          "        return None  # нарочная поломка: sys.exit не виден\n")],
        {"sys-exit-literal", "second-mark", "fstring", "concat-left", "percent", "format", "unmarked-silent",
         "dir-scripts", "dir-tools", "stand-pair-judged", "target-judged", "keep-above", "keep-inline",
         "keep-no-reason", "keep-far", "keep-code-tail", "direct-exit-2"},
        "sys.exit не виден"),
    "systemexit-missed": (
        [('    if isinstance(func, ast.Name) and func.id == "SystemExit":\n',
          "    if False:  # нарочная поломка: SystemExit не виден\n")],
        {"raise-literal", "systemexit-no-raise", "concat-right", "unmarked-silent", "direct-raise-2"},
        "SystemExit не виден"),
    "bare-exit-missed": (
        [('    if isinstance(func, ast.Name) and func.id == "exit":\n',
          "    if False:  # нарочная поломка: exit(…) не виден\n")],
        {"bare-exit"},
        "exit(…) не виден"),
    "second-mark-missed": (
        [('MARKS = ("НЕ ЗАПУСТИЛ", "НЕ ЗАПУЩЕН")\n',
          'MARKS = ("НЕ ЗАПУСТИЛ",)  # нарочная поломка: «НЕ ЗАПУЩЕН» не примета\n')],
        {"second-mark"},
        "«НЕ ЗАПУЩЕН» не примета"),
    "fstring-missed": (
        [("    if isinstance(node, ast.JoinedStr):\n",
          "    if False:  # нарочная поломка: f-строка не читается\n")],
        {"fstring", "unmarked-silent"},
        "f-строка не читается"),
    "concat-missed": (
        [("    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):\n",
          "    if False:  # нарочная поломка: сложение «+» не читается\n")],
        {"concat-left", "concat-right"},
        "сложение «+» не читается"),
    "concat-right-missed": (
        [("        return (SLOT if left is None else left) + (SLOT if right is None else right)\n",
          "        return left  # нарочная поломка: правая часть сложения не читается\n")],
        {"concat-right"},
        "правая часть сложения не читается"),
    "percent-missed": (
        [("    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):\n",
          "    if False:  # нарочная поломка: оператор «%» не читается\n")],
        {"percent"},
        "оператор «%» не читается"),
    "format-missed": (
        [('    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":\n',
          "    if False:  # нарочная поломка: .format не читается\n")],
        {"format"},
        ".format не читается"),
    "tools-dir-missed": (
        [('BITE_DIRS = ("scripts", "vnext/prototype", "vnext/tools")\n',
          'BITE_DIRS = ("scripts", "vnext/prototype")  # нарочная поломка: vnext/tools не судится\n')],
        {"dir-tools"},
        "приёмки vnext/tools не судятся"),
    "scripts-dir-missed": (
        [('BITE_DIRS = ("scripts", "vnext/prototype", "vnext/tools")\n',
          'BITE_DIRS = ("vnext/prototype", "vnext/tools")  # нарочная поломка: scripts не судится\n')],
        {"dir-scripts"},
        "приёмки scripts не судятся"),
    "stand-pair-missed": (
        [('EXTRA_FILES = ("scripts/mezo_stand.py", "vnext/prototype/mezo_stand.py", "vnext/prototype/mezo_target.py")\n',
          'EXTRA_FILES = ("vnext/prototype/mezo_target.py",)  # нарочная поломка: mezo_stand.py не судится\n')],
        {"stand-pair-judged"},
        "копии mezo_stand.py не судятся"),
    "target-missed": (
        [('EXTRA_FILES = ("scripts/mezo_stand.py", "vnext/prototype/mezo_stand.py", "vnext/prototype/mezo_target.py")\n',
          'EXTRA_FILES = ("scripts/mezo_stand.py", "vnext/prototype/mezo_stand.py")  # нарочная поломка: mezo_target\n')],
        {"target-judged"},
        "mezo_target.py не судится"),
    "any-py-judged": (
        [('BITE_GLOB = "bite-*.py"\n',
          'BITE_GLOB = "*.py"  # нарочная поломка: судится любой файл .py\n')],
        {"outside-scope-silent", "no-scope"},
        "судится любой файл .py каталогов области"),
    "nested-dirs-judged": (
        [("        files += sorted(p for p in (root / d).glob(BITE_GLOB) if p.is_file())\n",
          "        files += sorted(p for p in (root / d).rglob(BITE_GLOB) if p.is_file())  # нарочная поломка: вглубь\n")],
        {"outside-scope-silent"},
        "судятся и вложенные каталоги"),
    "keep-unread": (
        [("    comments = keep_comments(text, rel)\n",
          "    comments = {}  # нарочная поломка: освобождение не читается\n")],
        {"keep-above", "keep-inline", "keep-no-reason", "keep-code-tail"},
        "комментарий освобождения не читается"),
    "keep-without-reason": (
        [("        if any(ch.isalpha() for ch in reason):\n",
          "        if True:  # нарочная поломка: причина не нужна\n")],
        {"keep-no-reason"},
        "освобождение без причины засчитано"),
    "keep-tail-accepted": (
        [("    if not rows and above is not None and above[0]:\n",
          "    if not rows and above is not None:  # нарочная поломка: хвост строки с кодом засчитан\n")],
        {"keep-code-tail"},
        "освобождение в хвосте строки с кодом засчитано"),
    "keep-far-accepted": (
        [("    above = comments.get(call.lineno - 1)\n",
          "    above = comments.get(call.lineno - 1) or comments.get(call.lineno - 2)  # нарочная поломка: через строку\n")],
        {"keep-far"},
        "освобождение через строку засчитано"),
    "keep-inline-missed": (
        [("    rows = [r for r in range(call.lineno, call.end_lineno + 1) if r in comments]\n",
          "    rows = []  # нарочная поломка: строки самого вызова не читаются\n")],
        {"keep-inline"},
        "освобождение на строке вызова не читается"),
    "every-call-judged": (
        [("        kind = exit_kind(node)\n",
          '        kind = exit_kind(node) or "вызов"  # нарочная поломка: любой вызов с приметой — находка\n')],
        {"refuse-silent", "finish-2-silent", "print-exit-2-silent", "other-calls-silent"},
        "любой вызов с приметой — находка"),
    "past-stand-missed": (
        [("        if past_the_stand(node, stand_line):\n",
          "        if False:  # нарочная поломка: выход числом 2 мимо помощника не находка\n")],
        {"direct-exit-2", "direct-raise-2"},
        "выход числом 2 мимо помощника стендов не находка"),
    "past-stand-everywhere": (
        [("    return (stand_line is not None and call.lineno > stand_line\n",
          "    return (True  # нарочная поломка: где подключён помощник, не спрошено\n")],
        {"print-exit-2-silent", "above-import-silent"},
        "sys.exit(2) судится и там, где помощника стендов нет"),
    "any-code-judged": (
        [("type(code.value) is int and code.value == REFUSAL_CODE)\n",
          "isinstance(code.value, int))  # нарочная поломка: судится любое число\n")],
        {"other-code-silent"},
        "судится выход с любым числом"),
    "unmarked-judged": (
        [("        if not has_mark(said):\n",
          "        if False:  # нарочная поломка: текст без приметы — находка\n")],
        {"unmarked-silent"},
        "текст без приметы — находка"),
    "syntax-error-skipped": (
        [('        raise CannotMeasure(f"{rel}: файл не разбирается (SyntaxError, строка {e.lineno}) — судить его нельзя") from e\n',
          "        return [], 0, []  # нарочная поломка: неразобранный файл молча пропускается\n")],
        {"syntax-error"},
        "неразобранный файл молча пропускается"),
    "empty-scope-passes": (
        [("    if not files:\n",
          "    if False:  # нарочная поломка: пустая область — «находок нет»\n")],
        {"no-scope"},
        "пустая область проходит"),
    "foreign-root-judged": (
        [('    if not (root / "scripts").is_dir():\n',
          "    if False:  # нарочная поломка: корень без scripts судится\n")],
        {"not-pack-root"},
        "корень без каталога scripts судится"),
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
        p.write_bytes(body.encode("utf-8"))
    root.mkdir(parents=True, exist_ok=True)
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
    ap = argparse.ArgumentParser(description="Приёмка проверки guard-refusal-exit.py: случаи на деревьях-подделках и "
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
    tmp = Path(tempfile.mkdtemp(prefix="bite-refusal-exit-"))
    failed, unchecked, caught = 0, 0, 0
    try:
        roots = {name: build(tmp / "packs" / name, tree) for name, _t, tree, _w, _s in CASES}
        clean = judge_cases(load(TOOL, "guard_refusal_exit_clean"), roots)
        for name, title, _tree, want, words in CASES:
            ok, code_, missing = clean[name]
            failed += not ok
            print(f"{'✅' if ok else '❌'} {name} {title}\n   код {code_} (ждали {want})"
                  + (f"; нет слов: {missing}" if missing else f"; слова на месте: {words}"))

        # настоящее дерево пакета — отдельным процессом, как в CI
        done = subprocess.run([sys.executable, "-X", "utf8", str(TOOL)], capture_output=True, stdin=subprocess.DEVNULL,
                              timeout=300)
        out = (done.stdout + done.stderr).decode("utf-8", "replace").strip().splitlines()
        ok = done.returncode == 0 and bool(out) and out[-1].startswith("✅ отказ среды")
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
                got = judge_cases(load(copy, "guard_refusal_break_" + name.replace("-", "_")), roots)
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
    word = ("✅ ПРИЁМКА ПРОВЕРКИ ОТКАЗОВ СРЕДЫ ПРИНЯТА" if ok else "❌ ПРИЁМКА ПРОВЕРКИ ОТКАЗОВ СРЕДЫ НЕ ПРИНЯТА" if failed
            else "⛔ ПРИЁМКА ПРОВЕРКИ ОТКАЗОВ СРЕДЫ: провалов нет, но НЕ ПРОВЕРЕНО поломок " + str(unchecked))
    print(f"\n{word} — случаев {total}, нарочных поломок поймано {caught} из {len(BREAKS)}")
    return 1 if failed else 2 if unchecked else 0


if __name__ == "__main__":
    sys.exit(main())
