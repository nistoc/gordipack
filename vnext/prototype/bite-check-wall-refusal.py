# -*- coding: utf-8 -*-
r"""bite-check-wall-refusal.py — приёмка: check-wall.py останавливается целиком, когда судить нечем, — замер памяти отказал
перед сборкой копии службы или стенд негоден.

ЧАСТЬ I — ЗАМЕР ПАМЯТИ. vnext/service/acceptance/check-wall.py в разделах «Э3-П2» и «Э3-П4» сам собирает копии службы —
по одной на каждую нарочную поломку в коде службы — и перед КАЖДОЙ сборкой зовёт check_build_memory() из scripts/mezo_wall.py своего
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

ЧАСТЬ II — СТЕНД. Общий прогон check-wall.py зовёт через службу программы из каталогов tools манифеста. Каждая ищет службу и
контур сама, от своего места. Не находит — случай проваливается при исправной службе, поэтому check-wall.py обязан отказать
до первого случая: код 2 и строка «ПРОВЕРЯТЬ НЕЧЕМ» на каждую беду. Дерево-подделка то же; рядом с испытуемым лежат настоящие
scripts/mezo_wall.py и scripts/mezo_paths.py, а программу, которая их спрашивает, испытуемый запускает по-настоящему. Дошёл ли
прогон до первого случая, видно по подставному классу Wall: он бросает исключение FirstCase.

СЛУЧАИ ЧАСТИ I («из 3» — раздел «Э3-П4», ключ --only-e3p4; «из 6» — раздел «Э3-П2», ключ --only-e3p2):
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
Во всех случаях части I сборка получает среду без переменных MEZO_*, а других программ, кроме сборки dotnet и git, испытуемый не
зовёт. Число сборок в серии раздела (3 и 6) приёмка сверяет с перечнями нарочных поломок испытуемого: разошлось — она не
запускается.

СЛУЧАИ ЧАСТИ II. Годный стенд — сборка службы в дереве, база контура в папке над ним; в каждом случае названо, чем стенд
отличается от него. Полный перечень с ожидаемыми словами — таблица STAND_CASES.
  отказ, код 2: ⑬ служба собрана вне дерева и названа ключом --exe; ⑭ нет ни базы над деревом, ни файла путей; ⑮ нет ни
     службы, ни контура — названы обе беды; ⑰ файл путей ведёт мимо базы; ⑱ базу называет только MEZO_CONTAINER; ⑲ программы
     учебного контура зовут службу из других исходников; ⑳ то же, когда у службы из --exe нет описания сборки; ㉔ программы
     живого контура службу не находят; ㉖ каталога программ нет; ㉗ программы каталога не запускаются; ㉛ ㉜ в каталоге нет
     программы, которую служба запускает по договору; ㉝ каталоги программ в манифесте не названы; ㊲ живого контура в
     манифесте нет; ㊳ ㊴ ㊵ у живого контура каталоги не названы, нет программы по договору, контур не находится; ㊶ рядом с
     программой нет mezo_wall.py, который она подключает; ㊸ две программы живого контура падают по одной причине — одна строка;
     ㊹ вместо каталогов учебного контура в манифесте стоит null;
  отказа нет: ⑫ стенд годен; ⑯ базу называет файл путей; ㉑ ㉒ своя служба учебного контура из тех же исходников (с описанием
     сборки у --exe и без него); ㉓ другая служба у живого контура; ㉕ контура не находит только каталог vnext; ㉘ программы до
     выпуска со службой; ㉙ негоден контур, который приёмка не зовёт; ㉚ ㉞ ㉟ ㊱ ключи --only-e3p4, -e3p1, -e3p2 и -e3p5; ㊷ с ключом --help
     одна программа отказала словами, без ошибки Python, другая напечатала слово с Error и вышла с кодом 0.

НАРОЧНЫЕ ПОЛОМКИ — копия check-wall.py с одной правкой, образец которой стоит в check-wall.py ровно один раз; каждая
проваливает ровно свои случаи. Поломка части I прогоняется по случаям части I, поломка части II — по случаям части II:
  partial-outcome ...... main печатает исход случаев, судившихся до отказа, вместо «не запустилась» → ① ② ③ ④ ⑤ ⑧ ⑨ ⑩;
  measure-first-only ... замер зовётся только перед первой сборкой серии → ② ③ ④ ⑤ ⑥ ⑦ ⑩ ⑪;
  refusal-code-one ..... отказ замера кончает прогон кодом 1 вместо 2 → ① ② ③ ④ ⑤ ⑧ ⑨ ⑩;
  started-plus-one ..... в словах отказа сборок начато на одну больше → ① ② ③ ④ ⑤ ⑧ ⑨ ⑩;
  started-minus-one .... в словах отказа сборок начато на одну меньше → ① ② ③ ④ ⑤ ⑧ ⑨ ⑩.
У четырёх поломок набор случаев один, поэтому у них судится ещё и причина: в каждом проваленном случае не сошлись
ровно названные проверки — у partial-outcome код, строка «не запустилась», отсутствие исхода и слова о начатых
сборках; у refusal-code-one только код; у started-plus-one и started-minus-one только слова о начатых сборках.
Поломки «замер после сборки» нет: строка замера и вызов сборки стоят в e3p2_build порознь, перенос — две правки.
Поломки части II — таблица STAND_BREAKS: стенд не спрошен · код 1 вместо 2 · названа только первая беда · ключи --only-*
спрашивают тоже · отказ о службе, о контуре, о чужой службе, о каталоге, о незапуске не слышен · контур спрошен у vnext ·
среда запустившего вместо среды службы · чужая служба живого контура — отказ · исходники дерева не сверяются без описания
сборки · спрошены все контуры манифеста · живой не спрошен · программы без mezo_wall.py спрошены · файл путей не назван ·
нехватка программы, вариант вызова и неназванный каталог не слышны · один из четырёх ключей --only-* спрашивает тоже · у живого
контура не слышны нехватка программы, неназванный каталог, ненайденный контур · живого контура нет в манифесте, а отказа нет ·
падение программы не слышно, названа одна из двух упавших, отказ словами или код 0 приняты за падение, программа запущена без
--help · null вместо каталога принят за каталог.

ГРАНИЦА. Замер памяти в общем прогоне без ключа раздела (девять сборок в серии) не судится: его случаи до сборок поднимают
службу. Из общего прогона здесь судится только то, что стоит до первого случая. Предел ожидания программы, которая спрашивает
каталог (180 с), не судится. Настоящие служба и программы контура не запускаются: найдёт ли её настоящий клиент, судят приёмки
поиска службы, а здесь — что check-wall.py задаёт тот же вопрос и слышит ответ.

КОДЫ: 0 — принята; 1 — не принята; 2 — не запустилась (образец поломки или подставного исходника службы стоит не ровно
один раз, число сборок в серии раздела не то).
"""
from __future__ import annotations

import concurrent.futures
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
CONTRACT_TEXT = json.dumps({"common_args": [{"name": "contour", "selects": "contour"}], "tools": [
    {"name": "probe_read", "exec": {"dir": "runtime", "script": "set-rule.py"}},
    {"name": "probe_write", "variants": {"compact": {"exec": {"dir": "vnext", "script": "memory-records.py"}}}}]}) + "\n"
CONTRACT_PROGRAMS = ("set-rule.py", "memory-records.py")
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
WORKERS = 4                                   # поломок прогоняется разом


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


# ═══ ЧАСТЬ II. Негодный стенд общего прогона ═══
REAL_PATHS = PACKAGE / "scripts" / "mezo_paths.py"
NOT_READY = "⛔ ПРОВЕРЯТЬ НЕЧЕМ:"
NOT_A_FAILURE = "Ни один случай не запускался"
OTHER_DIGEST = "0123456789abcdef" * 4         # отпечаток службы, собранной из других исходников
GOOD = {"service": True, "base": "above", "exe": "tree", "stamp": True, "tools": "tree", "live": "tree", "extra": {}, "flag": None,
        "wall": "real", "lost": None, "talk": False}

BAD = {"service": False, "exe": "outside", "base": None}        # ни службы, ни контура

# случай → (заголовок, чем стенд отличается от годного, [слова каждой строки отказа]; пустой перечень — прогон дошёл до первого случая)
#   service — сборка службы лежит в дереве · base — где база контура: above — в папке над деревом, file — её называет файл путей,
#   env — её называет только MEZO_CONTAINER, None — нигде, wrong — файл путей есть и ведёт мимо базы · exe — что в --exe: tree — сборка
#   дерева, outside — такая же сборка вне дерева · stamp — рядом с ней есть описание сборки · tools — каталоги учебного контура: tree — дерева,
#   other — установленного контура, чья служба собрана из других исходников, same — то же, но из тех же исходников, split — runtime
#   установленного контура, vnext дерева, gone — runtime нет на диске, unnamed — каталоги не названы, short — в установленном контуре нет
#   программы договора, homeless — нет базы, sick — обе программы подключают файл, которого нет, null — вместо каталогов стоит null ·
#   live — то же у живого контура, None — его нет в манифесте · extra — ещё контуры манифеста · talk — программы дерева печатают ошибку,
#   но не падают ·
#   wall — scripts/mezo_wall.py дерева: real — настоящий, broken — не разбирается, None — файла нет, called — файла нет, а программа его
#   зовёт · lost — какой программы нет в дереве
STAND_CASES = {
    "⑫": ("стенд годен: служба в дереве, база в папке над ним — отказа нет, прогон дошёл до первого случая", {}, []),
    "⑬": ("служба собрана вне дерева и названа ключом --exe: программы её не находят — отказ у каждого из двух каталогов",
          {"service": False, "exe": "outside"},
          [("pack/scripts (", "atlas-stand: runtime", "не находят службу", "mezo_wall.py build", "outside/"),
           ("pack/vnext/prototype (", "atlas-stand: vnext", "не находят службу", "mezo_wall.py build")]),
    "⑭": ("базы над деревом нет, файла путей нет — отказ, названы оба способа", {"base": None},
          [("pack/scripts (", "не находят контур", "нет ни в одной папке выше.", "pack/vnext/local/paths.json", '{"container":')]),
    "⑮": ("нет ни службы, ни контура — названы обе беды сразу, а не первая", {"service": False, "exe": "outside", "base": None},
          [("pack/scripts (", "не находят службу"), ("pack/scripts (", "не находят контур"),
           ("pack/vnext/prototype (", "не находят службу")]),
    "⑯": ("базу называет файл путей дерева — отказа нет", {"base": "file"}, []),
    "⑰": ("файл путей есть, но ведёт мимо базы — отказ называет, куда он ведёт", {"base": "wrong"},
          [("pack/scripts (", "не находят контур", "файл путей: container=", "no-such-place")]),
    "⑱": ("базу называет только MEZO_CONTAINER запустившего — отказ: служба эту переменную снимает", {"base": "env"},
          [("pack/scripts (", "не находят контур", "MEZO_CONTAINER не поможет")]),
    "⑲": ("программы учебного контура зовут службу из других исходников — отказ с обоими путями и каталогами дерева",
          {"tools": "other"},
          [("installed-stand/.mezosync/scripts (", "зовут другую службу", "исходники у них разные", "pack/scripts и ")]),
    "⑳": ("то же, а у службы из --exe описания сборки нет: сверяются исходники дерева", {"tools": "other", "stamp": False},
          [("installed-stand/.mezosync/scripts (", "зовут другую службу")]),
    "㉑": ("у учебного контура своя служба, но из тех же исходников — отказа нет", {"tools": "same"}, []),
    "㉒": ("то же, а у службы из --exe описания сборки нет — отказа нет", {"tools": "same", "stamp": False}, []),
    "㉓": ("другая служба у программ ЖИВОГО контура — отказа нет: его зовут только на чтение", {"live": "other"}, []),
    "㉔": ("программы живого контура службу не находят — отказ", {"live": "bare"},
          [("installed-live/.mezosync/scripts (", "atlas: runtime", "не находят службу", "update-tools.py --apply")]),
    "㉕": ("контура не находит только второй каталог (vnext) — отказа нет: его программам хватает названной базы",
          {"tools": "split", "live": "split", "base": None}, []),
    "㉖": ("каталога программ нет на диске — отказ", {"tools": "gone"}, [("gone/scripts (", "такого каталога нет")]),
    "㉗": ("программы каталога не запускаются — отказ с причиной", {"wall": "broken"},
          [("pack/scripts (", "не запускаются", "SyntaxError")]),
    "㉘": ("программы до выпуска со службой (mezo_wall.py рядом нет) — о службе их не спрашивают, отказа нет", {"wall": None}, []),
    "㉙": ("негоден контур, который приёмка не зовёт, — отказа нет", {"extra": {"someone": "gone"}}, []),
    "㉚": ("ключ --only-e3p4 на негодном стенде — отказа нет",
          {**BAD, "flag": "--only-e3p4"}, []),
    "㉛": ("в каталоге runtime нет программы из договора — отказ", {"lost": "set-rule.py"},
          [("pack/scripts (", "atlas-stand: runtime", "нет программ, которые служба запускает по договору: set-rule.py")]),
    "㉜": ("в каталоге vnext нет программы, которую договор зовёт из варианта вызова, — отказ", {"lost": "memory-records.py"},
          [("pack/vnext/prototype (", "atlas-stand: vnext", "нет программ, которые служба запускает по договору: memory-records.py")]),
    "㉝": ("каталоги программ у учебного контура не названы — отказ на каждый", {"tools": "unnamed"},
          [("контур «atlas-stand»", "каталог программ runtime не назван", "set-rule.py"),
           ("контур «atlas-stand»", "каталог программ vnext не назван", "memory-records.py")]),
    "㉞": ("ключ --only-e3p1 на том же негодном стенде — отказа нет", {**BAD, "flag": "--only-e3p1"}, []),
    "㉟": ("ключ --only-e3p2 на том же негодном стенде — отказа нет", {**BAD, "flag": "--only-e3p2"}, []),
    "㊱": ("ключ --only-e3p5 на том же негодном стенде — отказа нет", {**BAD, "flag": "--only-e3p5"}, []),
    "㊲": ("живого контура в манифесте нет — отказ, образец манифеста назван", {"live": None},
          [("в манифесте нет контура «atlas»", "contour/gordi-contours.example.json")]),
    "㊳": ("каталоги программ у живого контура не названы — отказ на каждый", {"live": "unnamed"},
          [("контур «atlas»", "каталог программ runtime не назван"), ("контур «atlas»", "каталог программ vnext не назван")]),
    "㊴": ("в каталоге живого контура нет программы из договора — отказ", {"live": "short"},
          [("installed-live/.mezosync/scripts (", "atlas: runtime", "нет программ, которые служба запускает по договору: set-rule.py")]),
    "㊵": ("у живого контура нет базы: программы не находят ни его, ни службы — отказ на каждое", {"base": "file", "live": "homeless"},
          [("installed-live/.mezosync/scripts (", "atlas: runtime", "не находят службу"),
           ("installed-live/.mezosync/scripts (", "atlas: runtime", "не находят контур")]),
    "㊶": ("рядом с программой, которая зовёт службу, нет mezo_wall.py — отказ", {"wall": "called"},
          [("pack/scripts (", "atlas-stand: runtime", "--help не запускаются: set-rule.py — ModuleNotFoundError", "mezo_wall")]),
    "㊷": ("программа отказала словами, другая напечатала «Error» с кодом 0 — это не падение, отказа нет", {"talk": True}, []),
    "㊸": ("две программы живого контура падают по одной причине — отказ одной строкой, названы обе", {"live": "sick"},
          [("installed-live/.mezosync/scripts (", "atlas: runtime", "--help не запускаются: memory-records.py, set-rule.py — ModuleNotFoundError", "mezo_absent")]),
    "㊹": ("вместо каталогов учебного контура в манифесте null — отказ на каждый, как у неназванных", {"tools": "null"},
          [("контур «atlas-stand»", "каталог программ runtime не назван"), ("контур «atlas-stand»", "каталог программ vnext не назван")]),
}
STAND_REFUSALS = {key for key, case in STAND_CASES.items() if case[2]}

ONLY_LINE = "    if not (args.only_e3p1 or args.only_e3p2 or args.only_e3p4 or args.only_e3p5):\n"
STAND_BREAKS = {
    "stand-not-asked": ("check-wall.py", "        faults = stand_faults(manifest, args.exe, read_json(args.contract))\n",
                        "        faults = []  # нарочная поломка: стенд не спрошен\n", STAND_REFUSALS),
    "stand-code-one": ("check-wall.py", "не провал службы.\")\n            return 2\n", "не провал службы.\")\n            return 1\n",
                       STAND_REFUSALS),
    "stand-first-only": ("check-wall.py", "        for words in faults:\n", "        for words in faults[:1]:\n", {"⑬", "⑮", "㉝", "㊳", "㊵", "㊹"}),
    "stand-asked-always": ("check-wall.py", ONLY_LINE, "    if True:\n", {"㉚", "㉞", "㉟", "㊱"}),
    "stand-asked-e3p4": ("check-wall.py", ONLY_LINE,
                         "    if not (args.only_e3p1 or args.only_e3p2 or args.only_e3p5):\n", {"㉚"}),
    "stand-asked-e3p1": ("check-wall.py", ONLY_LINE,
                         "    if not (args.only_e3p2 or args.only_e3p4 or args.only_e3p5):\n", {"㉞"}),
    "stand-asked-e3p2": ("check-wall.py", ONLY_LINE,
                         "    if not (args.only_e3p1 or args.only_e3p4 or args.only_e3p5):\n", {"㉟"}),
    "stand-asked-e3p5": ("check-wall.py", ONLY_LINE,
                         "    if not (args.only_e3p1 or args.only_e3p2 or args.only_e3p4):\n", {"㊱"}),
    "programs-deaf": ("check-wall.py", "        if absent:\n", "        if False:\n", {"㉛", "㉜", "㊴"}),
    "programs-live-deaf": ("check-wall.py", "        if absent:\n", "        if absent and is_stand:\n", {"㊴"}),
    "variants-deaf": ("check-wall.py", "            rest.extend(item.values())\n", "", {"㉜", "㉝", "㊳", "㊸", "㊹"}),
    "unnamed-folder-deaf": ("check-wall.py", "            for kind in sorted(set(programs) - set(named_folders(contour))):\n",
                            "            for kind in ():\n", {"㉝", "㊳", "㊹"}),
    "unnamed-live-deaf": ("check-wall.py", "        if contour.get(\"id\") in (CONTOUR_LIVE, CONTOUR_STAND):\n",
                          "        if contour.get(\"id\") == CONTOUR_STAND:\n", {"㊳"}),
    "no-live-deaf": ("check-wall.py", "    if all(contour.get(\"id\") != CONTOUR_LIVE for contour in manifest.get(\"contours\", [])):\n",
                     "    if False:\n", {"㊲"}),
    "service-deaf": ("check-wall.py", "        if answer[\"no_service\"]:\n", "        if False:\n", {"⑬", "⑮", "㉔", "㊵"}),
    "contour-deaf": ("check-wall.py", "        if answer[\"no_contour\"]:\n", "        if False:\n", {"⑭", "⑮", "⑰", "⑱", "㊵"}),
    "contour-live-deaf": ("check-wall.py", "        if answer[\"no_contour\"]:\n", "        if answer[\"no_contour\"] and is_stand:\n", {"㊵"}),
    "contour-asked-of-vnext": ("check-wall.py", "            row[1] = row[1] or kind == \"runtime\"\n", "            row[1] = True\n",
                               {"⑭", "⑮", "⑰", "⑱", "㉕"}),
    "caller-environment": ("check-wall.py", "env=clean_env(), timeout=STAND_PROBE_LIMIT_S)",
                           "env=dict(os.environ), timeout=STAND_PROBE_LIMIT_S)", {"⑱"}),
    "other-service-deaf": ("check-wall.py", "        if seen and is_stand and seen != (judged or tree_digest()):\n", "        if False:\n",
                           {"⑲", "⑳"}),
    "other-service-live": ("check-wall.py", "        if seen and is_stand and seen != (judged or tree_digest()):\n",
                           "        if seen and seen != (judged or tree_digest()):\n", {"㉓"}),
    "no-stamp-no-tree": ("check-wall.py", "seen != (judged or tree_digest()):\n", "seen != judged:\n", {"㉒"}),
    "every-contour": ("check-wall.py", "        if contour.get(\"id\") not in (CONTOUR_LIVE, CONTOUR_STAND):\n", "        if False:\n",
                      {"㉙"}),
    "live-not-asked": ("check-wall.py", "        if contour.get(\"id\") not in (CONTOUR_LIVE, CONTOUR_STAND):\n",
                       "        if contour.get(\"id\") != CONTOUR_STAND:\n", {"㉔", "㊴", "㊵", "㊸"}),
    "missing-folder-deaf": ("check-wall.py", "            faults.append(\"%s: такого каталога нет\" % where)\n", "", {"㉖"}),
    "dead-program-deaf": ("check-wall.py",
                          "            faults.append(\"%s: программы оттуда не запускаются — %s\" % (where, said or \"код %d\" % code))\n",
                          "", {"㉗"}),
    "old-tools-asked": ("check-wall.py", "if os.path.exists(os.path.join(folder, \"mezo_wall.py\")):\n", "if True:\n", {"㉘", "㊶"}),
    "fallen-program-deaf": ("check-wall.py", "    if asked.returncode and last", "    if False and last", {"㊶", "㊸"}),
    "fallen-by-code-zero": ("check-wall.py", "    if asked.returncode and last", "    if last", {"㊷"}),
    "refused-is-fallen": ("check-wall.py", "last.split(\":\")[0].endswith(\"Error\"):", "last:", {"㉛", "㉜", "㊴", "㊷"}),
    "program-run-for-real": ("check-wall.py", "os.path.join(folder, name), \"--help\"]", "os.path.join(folder, name)]", {"㊷"}),
    "fallen-first-only": ("check-wall.py", "% (where, \", \".join(names), reason))", "% (where, names[0], reason))", {"㊸"}),
    "null-is-folder": ("check-wall.py", "(contour.get(\"tools\") or {}).items() if folder}", "(contour.get(\"tools\") or {}).items()}", {"㊹"}),
    "wrong-file-silent": ("check-wall.py", "            why += \"; \" + line.strip().rstrip(\".\")\n", "            pass\n", {"⑰"}),
}


class FirstCase(Exception):
    """Прогон дошёл до первого случая: испытуемый поднимает службу."""


def write_base(folder: Path) -> None:
    """База контура в folder/.mezosync — непустой файл: поиску контура нужно только это."""
    (folder / ".mezosync").mkdir(parents=True, exist_ok=True)
    (folder / ".mezosync" / "mezosync.db").write_bytes(b"SQLite format 3\x00")


def write_build(folder: Path, exe_name: str, digest: str, stamp: bool = True) -> Path:
    """Подставная сборка службы: исполняемый файл и описание с отпечатком исходников. → путь к исполняемому файлу."""
    folder.mkdir(parents=True)
    (folder / exe_name).write_bytes(b"")
    if stamp:
        (folder / "wall-build.json").write_text(json.dumps({"digest": digest, "files": {exe_name: ""}}), encoding="utf-8")
    return folder / exe_name


def installed_contour(folder: Path, wall, digest: str | None) -> Path:
    """Установленный контур: база, инструменты и — когда назван отпечаток — служба. → каталог инструментов."""
    write_base(folder)
    scripts = folder / ".mezosync" / "scripts"
    scripts.mkdir()
    for source in (REAL_WALL, REAL_PATHS):
        shutil.copyfile(source, scripts / source.name)
    for name in CONTRACT_PROGRAMS:
        (scripts / name).write_text("", encoding="utf-8")
    if digest is not None:
        name = digest[:wall.DIGEST_SHORT]
        write_build(folder / ".mezosync" / "wall" / name, wall.EXE_NAME, digest)
        (folder / ".mezosync" / "wall" / wall.CURRENT_NAME).write_text(name + "\n", encoding="utf-8")
    return scripts


def run_stand_case(folder: Path, text: str, key: str, sources: dict) -> dict:
    """Один прогон копии испытуемого на стенде случая → код, вывод, дошёл ли до первого случая, сбой."""
    how = {**GOOD, **STAND_CASES[key][1]}
    subject = make_pack(folder, text, "real", sources)
    service = subject.parent.parent
    pack = service.parent.parent
    scripts, prototype = pack / "scripts", pack / "vnext" / "prototype"
    prototype.mkdir()
    for target in (scripts, prototype):
        shutil.copyfile(REAL_WALL, target / REAL_WALL.name)
        shutil.copyfile(REAL_PATHS, target / REAL_PATHS.name)
    for target, name in zip((scripts, prototype), CONTRACT_PROGRAMS):
        if name != how["lost"]:
            (target / name).write_text("", encoding="utf-8")
    wall = load_subject(REAL_WALL)
    digest = wall.source_digest(service)
    if how["wall"] in (None, "called"):
        (scripts / REAL_WALL.name).unlink()
        if how["wall"] == "called":
            (scripts / CONTRACT_PROGRAMS[0]).write_text("import mezo_wall\n", encoding="utf-8")
    if how["talk"]:
        (scripts / CONTRACT_PROGRAMS[0]).write_text("raise SystemExit('отказ: базы нет')\n", encoding="utf-8")
        (prototype / CONTRACT_PROGRAMS[1]).write_text("import sys\nprint('ValueError: пример в справке', file=sys.stderr)\n"
                                                      "if sys.argv[1:] != ['--help']:\n    raise ValueError\n", encoding="utf-8")
    elif how["wall"] == "broken":
        (scripts / REAL_WALL.name).write_text("def broken(:\n", encoding="utf-8")
    in_tree = service / "wall-build" / digest[:wall.DIGEST_SHORT]
    built = write_build(in_tree if how["exe"] == "tree" else folder / "outside" / in_tree.name, wall.EXE_NAME, digest, how["stamp"])
    if how["service"] and how["exe"] != "tree":
        write_build(in_tree, wall.EXE_NAME, digest)
    if how["base"] == "above":
        write_base(folder)
    elif how["base"] is not None:
        write_base(folder / "elsewhere")
    if how["base"] in ("file", "wrong"):
        (pack / "vnext" / "local").mkdir()
        (pack / "vnext" / "local" / "paths.json").write_text(json.dumps(
            {"container": str(folder / ("elsewhere" if how["base"] == "file" else "no-such-place"))}), encoding="utf-8")

    def tools(kind: str, name: str) -> dict:
        """Каталоги программ контура манифеста для вида kind (см. STAND_CASES)."""
        if kind == "tree":
            return {"runtime": str(scripts), "vnext": str(prototype)}
        if kind in ("unnamed", "null"):
            return {} if kind == "unnamed" else {"runtime": None, "vnext": None}
        if kind == "gone":
            return {"runtime": str(folder / "gone" / "scripts"), "vnext": str(prototype)}
        own = installed_contour(folder / f"installed-{name}", wall, {"other": OTHER_DIGEST, "bare": None}.get(kind, digest))
        if kind == "short":
            (own / CONTRACT_PROGRAMS[0]).unlink()
        elif kind == "sick":
            for program in CONTRACT_PROGRAMS:
                (own / program).write_text("import mezo_absent\n", encoding="utf-8")
        elif kind == "homeless":
            (own.parent / "mezosync.db").unlink()
        return {"runtime": str(own), "vnext": str(prototype if kind == "split" else own)}

    module = load_subject(subject)
    storage = folder / "stand.db"
    storage.write_bytes(b"")
    listed = [{"id": module.CONTOUR_STAND, "storage": str(storage), "tools": tools(how["tools"], "stand")}]
    if how["live"]:
        listed.append({"id": module.CONTOUR_LIVE, "storage": str(storage), "tools": tools(how["live"], "live")})
    listed += [{"id": name, "storage": str(storage), "tools": tools(kind, name)} for name, kind in how["extra"].items()]
    manifest = folder / "contours.json"
    manifest.write_text(json.dumps({"contours": listed}), encoding="utf-8")
    stamp = max(p.stat().st_mtime for p in (service / "GordiWall").rglob("*") if p.is_file()) + 60
    os.utime(built, (stamp, stamp))

    def fake_run(cmd, *args, **kwargs):
        """Спрашивает каталоги настоящий python; остальных программ — службы, сборки, git — в этой части нет."""
        if str(cmd[0]) == sys.executable:
            return subprocess.run(cmd, *args, **kwargs)
        return types.SimpleNamespace(returncode=1, stdout="", stderr="")

    def first_case(*_args, **_kwargs):
        raise FirstCase

    module.subprocess = types.SimpleNamespace(run=fake_run, TimeoutExpired=subprocess.TimeoutExpired,
                                              SubprocessError=subprocess.SubprocessError, PIPE=subprocess.PIPE,
                                              DEVNULL=subprocess.DEVNULL)
    module.Wall = first_case
    for section in ("e3p1", "e3p2", "e3p4", "e3p5"):
        setattr(module, f"cases_{section}", first_case)
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("MEZO_")}
    if how["base"] == "env":
        os.environ["MEZO_CONTAINER"] = str(folder / "elsewhere")
    saved_argv = sys.argv
    sys.argv = [str(subject), "--contours", str(manifest), "--exe", str(built), "--out", str(folder / "out"),
                "--contract", str(service / "contract" / "gordi-contract.json")] + ([how["flag"]] if how["flag"] else [])
    out, code, crash, reached = io.StringIO(), None, None, False
    try:
        with contextlib.redirect_stdout(out):
            code = module.main()
    except FirstCase:
        reached = True
    except SystemExit as e:
        code = e.code
    except Exception as e:  # noqa: BLE001 — сбой испытуемого есть провал случая, а не остановка приёмки
        crash = f"{type(e).__name__}: {e}"
    finally:
        sys.argv = saved_argv
        os.environ.pop("MEZO_CONTAINER", None)
        os.environ.update(saved)
    return {"code": code, "out": out.getvalue(), "reached": reached, "crash": crash}


def judge_stand(key: str, result: dict) -> tuple[bool, str, list]:
    """Случай части II по выводу → (прошёл, подробности, названия несошедшихся проверок)."""
    wanted = STAND_CASES[key][2]
    lines = result["out"].replace("\\", "/").splitlines()
    refusals = [line for line in lines if line.startswith(NOT_READY)]
    checks = {"без сбоя испытуемого": result["crash"] is None}
    if wanted:
        checks["код 2"] = result["code"] == 2
        checks["до первого случая не дошёл"] = not result["reached"]
        checks[f"строк отказа {len(wanted)}"] = len(refusals) == len(wanted)
        for number, words in enumerate(wanted, 1):
            fits = [line for line in refusals if all(word in line for word in words)]
            checks[f"строка {number}: {' · '.join(words)}"] = len(fits) == 1
        checks["сказано, что это не провал службы"] = any(NOT_A_FAILURE in line for line in lines)
    else:
        checks["дошёл до первого случая"] = result["reached"]
        checks["строк отказа нет"] = not refusals
    missed = [name for name, good in checks.items() if not good]
    detail = f"код {result['code']} · строк отказа {len(refusals)} · до первого случая {'дошёл' if result['reached'] else 'не дошёл'}"
    if missed:
        detail += f" — НЕ СОШЛОСЬ: {'; '.join(missed)}" + (f"; сбой: {result['crash']}" if result["crash"] else "")
        detail += "".join(f"\n        {line[:400]}" for line in refusals)
    return not missed, detail, missed


def contour_above(folder: Path) -> Path | None:
    """База контура в папке выше стенда: с ней случаи «контура нет» нашли бы её. → каталог контура или None."""
    return next((p for p in folder.resolve().parents if (p / ".mezosync" / "mezosync.db").is_file()), None)


def run_cases(folder: Path, text: str, sources: dict, part: dict) -> dict:
    """Случаи части (CASES или STAND_CASES) на одном испытуемом → {случай: (прошёл, подробности, несошедшиеся проверки)}."""
    run, verdict = (run_subject, judge) if part is CASES else (run_stand_case, judge_stand)
    return {key: verdict(key, run(folder / f"c{n}", text, key, sources)) for n, key in enumerate(part, 1)}


def run_broken(folder: Path, text: str, sources: dict, first_part: bool) -> dict:
    """Случаи своей части на одной поломке — в отдельном процессе: испытуемый меняет среду и вывод процесса."""
    sys.dont_write_bytecode = True
    return run_cases(folder, text, sources, CASES if first_part else STAND_CASES)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    began = time.monotonic()
    sys.dont_write_bytecode = True
    root = mezo_stand.new("bite-check-wall-refusal-")
    source = TARGET.read_text(encoding="utf-8")
    print(f"приёмка отказов check-wall.py судить: замер памяти и негодный стенд · испытуемый "
          f"{TARGET.relative_to(PACKAGE).as_posix()} · стенд {root.as_posix()}")

    above = contour_above(root)
    if above is not None:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: временная папка лежит внутри контура {above.as_posix()} — случаи «контура нет» нашли бы его "
              f"базу. Назовите в TEMP и TMP папку вне контуров", file=sys.stderr)
        return mezo_stand.finish(2)
    for name, (file_name, anchor, _replacement, _must_fail) in {**BREAKS, **STAND_BREAKS}.items():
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

    passed = 0
    for part in (CASES, STAND_CASES):
        clean = run_cases(root / f"clean-{len(part)}", source, sources, part)
        for key, (title, *_rest) in part.items():
            good, detail, _missed = clean[key]
            print(f"{'✅' if good else '❌'} {key} {title}\n      {detail}")
            passed += good

    caught = 0
    breaks = {**BREAKS, **STAND_BREAKS}
    with concurrent.futures.ProcessPoolExecutor(max_workers=WORKERS) as pool:      # у каждой поломки свой процесс и своя папка
        jobs = {name: pool.submit(run_broken, root / f"b{number}", source.replace(anchor, replacement), sources, name in BREAKS)
                for number, (name, (_file_name, anchor, replacement, _must_fail)) in enumerate(breaks.items(), 1)}
        broken_results = {name: job.result() for name, job in jobs.items()}
    for name, (_file_name, _anchor, _replacement, must_fail) in breaks.items():
        results = broken_results[name]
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

    cases = len(CASES) + len(STAND_CASES)
    accepted = passed == cases and caught == len(breaks)
    print(f"{'✅ ПРИНЯТА' if accepted else '❌ НЕ ПРИНЯТА'} — случаев пройдено {passed} из {cases} · "
          f"нарочных поломок поймано ровно своими случаями и своей причиной {caught} из {len(breaks)} · "
          f"прогон {time.monotonic() - began:.1f} с")
    return mezo_stand.finish(0 if accepted else 1)


if __name__ == "__main__":
    sys.exit(main())
