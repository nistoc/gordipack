# -*- coding: utf-8 -*-
r"""bite-target-refusal-exit.py — приёмка: отказы mezo_target.py кончают процесс кодом 2 и печатают причину в поток ошибок.

ЧТО СУДИТСЯ. vnext/prototype/mezo_target.py — общее место, через которое приёмки берут испытуемый каталог
(scripts_root), механизм (script) и шаг схемы (migration). Четыре его отказа — «испытуемый каталог не назван»,
«… взят(о) ИЗ ЖИВОГО КОНТУРА», «в испытуемом каталоге нет …», «нет шага схемы …» — обязаны кончать процесс кодом 2
(отказ среды, «НЕ ЗАПУСТИЛАСЬ»), а причину печатать в поток ошибок. Код 1 оставлен провалу приёмки: по коду их
различает прогон приёмок вне CI (bite-all.py --outside-ci). Прежде отказы шли через sys.exit с текстом и выходили
кодом 1, и прогон называл не запустившуюся приёмку проваленной.

КАК. Испытуется КОПИЯ модуля, а не оригинал. Приёмка кладёт её во временный стенд (mezo_stand) рядом с подставным
mezo_paths.py и каждый случай гоняет отдельным процессом Python с ключом -I (ни PYTHONPATH, ни каталог запуска в
путь поиска модулей не идут): процесс импортирует копию и зовёт одну её функцию. Подставной mezo_paths отдаёт
«живой контур» — каталог стенда из переменной TARGET_PROBE_LIVE, а без неё None — и общего выбора испытуемого
(tested_scripts) не несёт: копия идёт своей веткой выбора, той, где стоит её собственный отказ. Дочерний процесс
сверяет, откуда взяты mezo_target и mezo_paths; взяты не из стенда — он выходит кодом 3, и приёмка не запускается.
К живому контуру машины приёмка не обращается: переменные MEZO_* вызывающего дочернему процессу не передаются,
MEZO_CONTAINER указывает на стенд.

СЛУЧАИ. Отказ — код 2, в потоке ошибок «НЕ ЗАПУСТИЛАСЬ» и своя причина, вывод пуст. Путь — код 0, напечатан
ожидаемый путь, поток ошибок пуст. У каждой границы — случай по обе стороны:
  ① каталог не назван, живого контура не видно (scripts_root) ...... отказ «испытуемый каталог не назван»;
  ② в названном каталоге нет механизма (script) ..................... отказ «в испытуемом каталоге нет …»;
  ③ рядом с названным каталогом нет шага схемы (migration) .......... отказ «нет шага схемы …»;
  ④ MEZO_FORBID_LIVE=1, названный каталог — живой (script) .......... отказ «ИЗ ЖИВОГО КОНТУРА»;
  ⑤ встречный к ②: механизм в названном каталоге есть ............... путь к нему;
  ⑥ встречный к ④: тот же вызов без MEZO_FORBID_LIVE ................ путь из живого каталога;
  ⑦ встречный к ③: шаг схемы рядом есть ............................. путь к нему;
  ⑧ встречный к ①: каталог не назван, живой контур виден ............ путь живого каталога;
  ⑨ тот же отказ, что ①, при подключённом помощнике стендов ......... исход объявлен и ему.

НАРОЧНЫЕ ПОЛОМКИ — копия mezo_target.py с одной правкой, образец которой стоит в модуле ровно один раз:
  П1 REFUSAL_EXIT = 1 вместо 2 ............................. проваливает ровно ① ② ③ ④ ⑨, и только по коду;
  П2 причина печатается в вывод, а не в поток ошибок ........ проваливает ровно ① ② ③ ④ ⑨, и только по тексту;
  П3 отказ «в испытуемом каталоге нет …» снова идёт через
     sys.exit с текстом ..................................... проваливает ровно ②, и только по коду;
  П4 исход помощнику стендов не объявляется ................. проваливает ровно ⑨, и только по тексту.
Проверки случая поделены на две стороны: код выхода и текст (поток ошибок и вывод). У П1 и П2 набор случаев один,
поэтому поломка считается пойманной, только когда совпали и набор, и сторона: в каждом проваленном случае не
сошлись проверки ровно её стороны. Поломка, не уронившая ничего или уронившая лишнее, — провал приёмки.

ГРАНИЦА. В настоящем пакете рядом с mezo_target.py лежит mezo_paths.py с tested_scripts, и выбор испытуемого делает
он — со своим отказом в mezo_paths.py, который здесь не судится. Здесь судятся только отказы самого mezo_target.py;
отказ ① у него стоит в ветке для mezo_paths без tested_scripts.

КОДЫ: 0 — принята; 1 — не принята; 2 — не запустилась (нет mezo_target.py, образец поломки стоит в нём не ровно
один раз, дочерний процесс взял модуль не из стенда).
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import mezo_stand

PACKAGE = Path(__file__).resolve().parents[2]
TARGET = Path(__file__).resolve().parent / "mezo_target.py"
LIVE_ENV = "TARGET_PROBE_LIVE"            # подставной «живой контур» дочернего процесса
STAND_ENV = "TARGET_PROBE_STAND"          # в дочернем процессе подключён подставной помощник стендов
DECLARED = "ИСХОД ОБЪЯВЛЕН"               # это печатает подставной помощник, когда его finish() позвали
TOOL = "probe-tool.py"                    # механизм, который ищет script()
STEP = "20261219-probe-step.py"           # шаг схемы, который ищет migration()
PROBE_BODY = "# подставной файл приёмки bite-target-refusal-exit.py\n"
NOT_STARTED = "НЕ ЗАПУСТИЛАСЬ"
SWAP_FAILED = "ПОДМЕНА НЕ ВСТАЛА"
SWAP_FAILED_CODE = 3
CHILD_TIMEOUT_S = 60
CODE, TEXT = "код", "текст"               # стороны проверок случая
SIDE_WORDS = {CODE: "по коду", TEXT: "по тексту"}

FAKE_PATHS = (
    "# -*- coding: utf-8 -*-\n"
    "# подставной mezo_paths.py приёмки bite-target-refusal-exit.py: «живой контур» — каталог из переменной\n"
    f"# {LIVE_ENV}, без неё — None; общего выбора испытуемого (tested_scripts) нет\n"
    "import os\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def live_scripts(script_file=None):\n"
    f"    value = os.environ.get({LIVE_ENV!r}, '')\n"
    "    return Path(value) if value else None\n"
)
# Дочерний процесс: копия модуля из каталога argv[1], функция argv[2] с аргументами argv[3:], её итог — в вывод.
# Модуль или его mezo_paths взяты не из этого каталога — код 3: испытан был бы не тот файл.
RUNNER = (
    "import os, sys, types\n"
    "from pathlib import Path\n"
    "sys.path.insert(0, sys.argv[1])\n"
    f"if os.environ.get({STAND_ENV!r}):\n"
    "    helper = types.ModuleType('mezo_stand')\n"
    f"    helper.finish = lambda code: print({DECLARED!r}, file=sys.stderr)\n"
    "    sys.modules['mezo_stand'] = helper\n"
    "import mezo_target\n"
    "home = Path(sys.argv[1]).resolve()\n"
    "for module in (mezo_target, mezo_target.mezo_paths):\n"
    "    if Path(module.__file__).resolve().parent != home:\n"
    f"        print({SWAP_FAILED!r} + ': ' + module.__name__ + ' взят из ' + module.__file__, file=sys.stderr)\n"
    f"        sys.exit({SWAP_FAILED_CODE})\n"
    "print(getattr(mezo_target, sys.argv[2])(*sys.argv[3:]))\n"
)

# случай → (заголовок, функция и её аргументы, MEZO_SCRIPTS_ROOT, живой контур виден, MEZO_FORBID_LIVE=1,
#           что лежит в названном каталоге, исход)
#   MEZO_SCRIPTS_ROOT: "named" — названный каталог стенда · "live" — подставной живой каталог · None — не задан;
#   исход: ("refusal", слова причины) — отказ · ("path", основание, части пути) — напечатан путь
CASES = {
    "①": ("каталог не назван, живого контура не видно: отказ", ("scripts_root",), None, False, False, (),
          ("refusal", "испытуемый каталог не назван")),
    "②": ("в названном каталоге нет механизма: отказ", ("script", TOOL), "named", False, False, (),
          ("refusal", f"в испытуемом каталоге нет {TOOL}")),
    "③": ("рядом с названным каталогом нет шага схемы: отказ", ("migration", STEP), "named", False, False, (),
          ("refusal", f"нет шага схемы {STEP}")),
    "④": ("MEZO_FORBID_LIVE=1, механизм берётся из живого каталога: отказ", ("script", TOOL), "live", True, True, (),
          ("refusal", "ИЗ ЖИВОГО КОНТУРА")),
    "⑤": ("встречный к ②: механизм в названном каталоге есть — напечатан путь к нему", ("script", TOOL), "named",
          False, False, ("tool",), ("path", "named", (TOOL,))),
    "⑥": ("встречный к ④: тот же вызов без MEZO_FORBID_LIVE — напечатан путь из живого каталога", ("script", TOOL),
          "live", True, False, (), ("path", "live", (TOOL,))),
    "⑦": ("встречный к ③: шаг схемы рядом есть — напечатан путь к нему", ("migration", STEP), "named", False, False,
          ("step",), ("path", "named", ("migrations", STEP))),
    "⑧": ("встречный к ①: каталог не назван, живой контур виден — напечатан живой каталог", ("scripts_root",), None,
          True, False, (), ("path", "live", ())),
    "⑨": ("отказ ① при подключённом помощнике стендов: исход объявлен и ему", ("scripts_root",), None, False, False,
          (), ("refusal", DECLARED)),
}
STAND_LOADED = {"⑨"}                      # случаи, где в дочернем процессе подключён помощник стендов

# Нарочные поломки: (файл, образец, замена, случаи, которые обязаны провалиться, — и только они, сторона провала,
# что ломает)
BREAKS = {
    "П1": ("mezo_target.py", "REFUSAL_EXIT = 2", "REFUSAL_EXIT = 1", {"①", "②", "③", "④", "⑨"}, CODE,
           "код отказа 1 вместо 2"),
    "П2": ("mezo_target.py", "print(reason, file=sys.stderr)", "print(reason, file=sys.stdout)",
           {"①", "②", "③", "④", "⑨"}, TEXT, "причина отказа печатается в вывод"),
    "П3": ("mezo_target.py", '_refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: в испытуемом каталоге нет {name}',
           'sys.exit(f"⛔ НЕ ЗАПУСТИЛАСЬ: в испытуемом каталоге нет {name}', {"②"}, CODE,
           "отказ «нет механизма» снова через sys.exit с текстом"),
    "П4": ("mezo_target.py", "        declare(REFUSAL_EXIT)\n", "        pass\n", {"⑨"}, TEXT,
           "исход помощнику стендов не объявлен"),
}


def short(text: str) -> str:
    """Текст одной строкой и не длиннее 160 знаков — для подробностей случая."""
    flat = " ⏎ ".join(line.strip() for line in text.strip().splitlines())
    return repr(flat[:160] + ("…" if len(flat) > 160 else ""))


def run_case(folder: Path, text: str, key: str, stand: Path) -> dict:
    """Один случай: свой каталог в стенде (копия модуля, подставной mezo_paths, названный и живой каталоги) и
    дочерний процесс, который зовёт функцию копии. → код, вывод, поток ошибок, пути названного и живого каталогов."""
    _title, call, root_kind, live_seen, forbid, named_has, _expect = CASES[key]
    module_dir, named, live = folder / "module", folder / "named", folder / "live"
    module_dir.mkdir(parents=True)
    named.mkdir()
    (live / "migrations").mkdir(parents=True)
    (module_dir / "mezo_target.py").write_text(text, encoding="utf-8")
    (module_dir / "mezo_paths.py").write_text(FAKE_PATHS, encoding="utf-8")
    (live / TOOL).write_text(PROBE_BODY, encoding="utf-8")
    (live / "migrations" / STEP).write_text(PROBE_BODY, encoding="utf-8")
    if "tool" in named_has:
        (named / TOOL).write_text(PROBE_BODY, encoding="utf-8")
    if "step" in named_has:
        (named / "migrations").mkdir()
        (named / "migrations" / STEP).write_text(PROBE_BODY, encoding="utf-8")
    # среда стенда: MEZO_CONTAINER — стенд; остальные MEZO_* вызывающего и подставной живой контур — снять
    env = mezo_stand.stand_env(stand)
    for name in [k for k in env if k.upper().startswith("MEZO_") and k.upper() != "MEZO_CONTAINER"]:
        env.pop(name)
    env.pop(LIVE_ENV, None)
    env.pop(STAND_ENV, None)
    if key in STAND_LOADED:
        env[STAND_ENV] = "1"
    if root_kind is not None:
        env["MEZO_SCRIPTS_ROOT"] = str(named if root_kind == "named" else live)
    if live_seen:
        env[LIVE_ENV] = str(live)
    if forbid:
        env["MEZO_FORBID_LIVE"] = "1"
    argv = [sys.executable, "-I", "-B", "-X", "utf8", "-c", RUNNER, str(module_dir), *call]
    try:
        r = subprocess.run(argv, cwd=str(folder), env=env, capture_output=True, timeout=CHILD_TIMEOUT_S)
        code = r.returncode
        out, err = r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        code, out, err = None, "", f"дочерний процесс не уложился в {CHILD_TIMEOUT_S} с"
    return {"code": code, "out": out, "err": err, "named": named, "live": live}


def judge(key: str, result: dict) -> tuple[bool, str, dict]:
    """Случай по итогу дочернего процесса → (прошёл, подробности, {сторона: [названия несошедшихся проверок]})."""
    expect = CASES[key][6]
    code, out, err = result["code"], result["out"], result["err"]
    checks = []                                        # (сторона, название проверки, сошлась ли)
    if expect[0] == "refusal":
        words = expect[1]
        checks.append((CODE, "код 2", code == 2))
        checks.append((TEXT, f"в потоке ошибок «{NOT_STARTED}» и причина «{words}»",
                       NOT_STARTED in err and words in err))
        checks.append((TEXT, "вывод пуст", not out.strip()))
    else:
        _kind, base, parts = expect
        wanted = str(Path(result[base], *parts))
        checks.append((CODE, "код 0", code == 0))
        checks.append((TEXT, "напечатан ожидаемый путь", out.strip() == wanted))
        checks.append((TEXT, "поток ошибок пуст", not err.strip()))
    checks.append((TEXT, "без трассировки", "Traceback" not in err))
    missed: dict = {}
    for side, name, good in checks:
        if not good:
            missed.setdefault(side, []).append(name)
    detail = f"код {code}"
    if missed:
        detail += " — НЕ СОШЛОСЬ: " + "; ".join(f"{side}: {', '.join(names)}" for side, names in missed.items())
        detail += f" · вывод: {short(out)} · поток ошибок: {short(err)}"
    return not missed, detail, missed


def run_cases(folder: Path, text: str, stand: Path) -> tuple[dict, list]:
    """Все случаи на одном тексте модуля → ({случай: (прошёл, подробности, несошедшееся по сторонам)},
    [подробности случаев, где дочерний процесс взял модуль не из стенда])."""
    verdicts, swapped = {}, []
    for n, key in enumerate(CASES, 1):
        result = run_case(folder / f"case-{n}", text, key, stand)
        if result["code"] == SWAP_FAILED_CODE and SWAP_FAILED in result["err"]:
            swapped.append(f"{key}: {short(result['err'])}")
        verdicts[key] = judge(key, result)
    return verdicts, swapped


def refuse_swapped(swapped: list) -> int:
    """Отказ приёмки: дочерний процесс испытал бы не копию из стенда."""
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: дочерний процесс взял модуль не из стенда — испытана была бы не копия: "
          f"{' | '.join(swapped[:3])}", file=sys.stderr)
    return mezo_stand.finish(2)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    began = time.monotonic()
    sys.dont_write_bytecode = True
    if not TARGET.is_file():
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: рядом с приёмкой нет испытуемого {TARGET.name}", file=sys.stderr)
        return mezo_stand.finish(2)
    source = TARGET.read_text(encoding="utf-8")
    for name, (file_name, anchor, _replacement, _must_fail, _side, _what) in BREAKS.items():
        found = source.count(anchor)
        if found != 1:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: образец поломки {name} стоит в {file_name} {found} раз, а нужен ровно один",
                  file=sys.stderr)
            return mezo_stand.finish(2)
    stand = mezo_stand.new("bite-target-refusal-exit-")
    print(f"приёмка кода выхода отказов mezo_target.py · испытуется копия "
          f"{TARGET.relative_to(PACKAGE).as_posix()} · стенд {stand.as_posix()}")

    clean, swapped = run_cases(stand / "clean", source, stand)
    if swapped:
        return refuse_swapped(swapped)
    passed = 0
    for key, (title, *_rest) in CASES.items():
        good, detail, _missed = clean[key]
        print(f"{'✅' if good else '🔴'} {key} {title}\n      {detail}")
        passed += good

    caught = 0
    index = 0
    for name, (file_name, anchor, replacement, must_fail, side, what) in BREAKS.items():
        index += 1
        text = source.replace(anchor, replacement)
        results, swapped = run_cases(stand / f"break-{index}", text, stand)
        if swapped:
            return refuse_swapped(swapped)
        failed = {key for key, (good, _detail, _missed) in results.items() if not good}
        off_side = sorted(key for key in failed if set(results[key][2]) != {side})
        same_cases = failed == set(must_fail)
        exact = same_cases and not off_side
        caught += exact
        line = (f"{'✅' if exact else '🔴'} поломка {name} ({what}, {file_name}) проваливает ровно "
                f"{' '.join(sorted(must_fail))}, и только {SIDE_WORDS[side]}")
        if not same_cases:
            line += f" — а провалила: {' '.join(sorted(failed)) or 'ничего'}"
        if off_side:
            first = off_side[0]
            line += (f" — сторона не та у {' '.join(off_side)}: у {first} не сошлось "
                     + "; ".join(f"{s}: {', '.join(n)}" for s, n in results[first][2].items()))
        print(line)

    accepted = passed == len(CASES) and caught == len(BREAKS)
    print(f"{'✅ ПРИНЯТА' if accepted else '🔴 НЕ ПРИНЯТА'} — случаев пройдено {passed} из {len(CASES)} · "
          f"нарочных поломок поймано ровно своими случаями и своей стороной {caught} из {len(BREAKS)} · "
          f"прогон {time.monotonic() - began:.1f} с")
    return mezo_stand.finish(0 if accepted else 1)


if __name__ == "__main__":
    sys.exit(main())
