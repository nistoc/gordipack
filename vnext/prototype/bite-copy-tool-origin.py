#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-copy-tool-origin.py — приёмка ключа service_address у mezo_stand.copy_tool и случая А приёмки
bite-update-tools-rev.py. Лёгкая: ей не нужны ни служба, ни dotnet, ни контур.

ПРЕДМЕТ. copy_tool(tool, dest) кладёт в dest файл wall-origin.txt — адрес службы, найденной от ИСХОДНОГО места
инструмента, — если рядом с инструментом едет mezo_wall.py. Стенду, который ставит свою службу, этот адрес вреден:
поиск службы читает его первым, раньше признака контура, и клиенты стенда идут в чужую службу. Ключ
service_address=False снимает запись адреса; умолчание (True) и прежнее поведение не меняются.

СЛУЧАИ (подставной инструмент HELM.py и подставной mezo_wall.py лежат в каталоге приёмки):
  (1) рядом с HELM.py лежит mezo_wall.py — с умолчанием wall-origin.txt пишется и называет службу, которую нашёл
      подставной поиск (файл OMEGA-service рядом с исходным местом);
  (2) то же с service_address=False — файла адреса нет, а инструмент и его сосед скопированы;
  (3) соседа mezo_wall.py нет — файла адреса нет ни с умолчанием, ни с service_address=False;
  (4) bite-update-tools-rev.py --origin-case (там это случай А: копия испытуемого update-tools.py в scripts стенда
      со своей службой не уносит адрес чужой) — код 0 и строка случая А со знаком ✅;
  (5) разбором кода bite-update-tools-rev.py: ни один вызов copy_tool с назначением <…> / "scripts" не стоит
      мимо общей функции copy_to_stand_scripts, а внутри неё такой вызов один. Случай А зовёт ту же функцию,
      что make_contour, и возврата make_contour к прежнему прямому вызову сам не увидит — это видит (5), на
      любой машине. Слепое место: назначение, переданное переменной, а не выражением <…> / "scripts".

НАРОЧНЫЕ ПОЛОМКИ (реестр BREAKS; образец обязан встретиться в своём файле ровно один раз, иначе поломка не
поставлена и считается слепой):
  П1 в копии mezo_stand.py ключ service_address не читается — проваливает ровно (2);
  П2 в копии mezo_stand.py умолчание сменено на False — проваливает ровно (1);
  П3 в копии bite-update-tools-rev.py вызов копирования в scripts стенда снова без service_address=False —
     проваливает ровно (4): код 1 и строка случая А со знаком 🔴;
  П4 в копии bite-update-tools-rev.py приёмка сама кладёт в scripts стенда адрес постороннего файла —
     проваливает ровно (4) так же;
  П5 в копии bite-update-tools-rev.py копия испытуемого в make_contour снова идёт прежним прямым вызовом
     mezo_stand.copy_tool, мимо общей функции, — проваливает ровно (5); (4) при этом проходит.
Поломки mezo_stand.py судятся на случаях (1)–(3): копия модуля грузится в этот же процесс. Поломки
bite-update-tools-rev.py судятся на (4) и (5): для (4) копия приёмки идёт отдельным процессом рядом с целыми соседями
(mezo_paths.py, mezo_stand.py, mezo_target.py этого каталога). Провал случая (4) засчитывается поломке, только
когда он провален проверкой — кодом 1 со строкой случая А; иной код или нет строки — «случай упал», и поломка
считается непойманной: её поймал бы любой сбой. Случай (5) судится в этом же процессе по тексту копии.

ИСПЫТУЕТСЯ: mezo_stand.py и bite-update-tools-rev.py из каталога этой приёмки (mezo_stand.py — двойник
scripts/mezo_stand.py, равенство судит vnext/tools/guard-pack-pairs.py); для (4) — update-tools.py через
mezo_target (MEZO_SCRIPTS_ROOT или контур).

    python vnext/prototype/bite-copy-tool-origin.py

Коды: 0 — все случаи прошли и все поломки пойманы · 1 — провален случай или поломка не поймана · 2 — отказ среды
(мерить нечем: нет испытуемого, случай А отказался мерить).
"""
import ast
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — из каталога приёмки: испытуется именно он
import mezo_target  # noqa: E402 — испытуемый update-tools.py для случая (4)

HELPER = HERE / "mezo_stand.py"
REV = HERE / "bite-update-tools-rev.py"
ORIGIN_KEY = "--origin-case"
ORIGIN_LINE = "А стенд не получает чужой адрес службы"
CASES = ("(1)", "(2)", "(3)", "(4)", "(5)")
IN_PROCESS = ("(1)", "(2)", "(3)")
ON_REV = ("(4)", "(5)")
SHARED_COPY = "copy_to_stand_scripts"
CHILD_LIMIT_S = 300

FAKE_WALL = (
    "# Подставной модуль службы приёмки bite-copy-tool-origin.py: поиск называет файл OMEGA-service рядом с\n"
    "# исходным местом инструмента, запись адреса пишет две строки, как настоящий mezo_wall.write_origin.\n"
    "from pathlib import Path\n"
    "\n"
    "ORIGIN_NAME = \"wall-origin.txt\"\n"
    "\n"
    "\n"
    "def locate(script_file):\n"
    "    return Path(script_file).resolve().parent / \"OMEGA-service\"\n"
    "\n"
    "\n"
    "def write_origin(target_dir, exe):\n"
    "    target = Path(target_dir).resolve()\n"
    "    path = target / ORIGIN_NAME\n"
    "    path.write_text(Path(exe).resolve().as_posix() + \"\\n\" + target.as_posix() + \"\\n\", encoding=\"utf-8\")\n"
    "    return path\n"
)
HELM_WITH_WALL = "import mezo_wall  # noqa: F401 — сосед едет вместе с копией\n\nprint(\"HELM\")\n"
HELM_WITHOUT_WALL = "import json  # noqa: F401\n\nprint(\"HELM\")\n"

BREAKS = [
    # (метка, что сломано, файл, образец, замена, набор провалов)
    ("П1", "ключ service_address не читается", "mezo_stand.py",
     "    if not service_address:\n", "    if False:\n", {"(2)"}),
    ("П2", "умолчание сменено на False", "mezo_stand.py",
     "def copy_tool(tool, dest, *, service_address=True) -> Path:\n",
     "def copy_tool(tool, dest, *, service_address=False) -> Path:\n", {"(1)"}),
    ("П3", "вызов копирования в scripts стенда снова без service_address=False", "bite-update-tools-rev.py",
     "    copied = mezo_stand.copy_tool(tool, scripts_dir, service_address=False)\n",
     "    copied = mezo_stand.copy_tool(tool, scripts_dir)\n", {"(4)"}),
    ("П4", "приёмка сама кладёт в scripts стенда адрес постороннего файла", "bite-update-tools-rev.py",
     "    return copied\n",
     "    (pathlib.Path(scripts_dir) / \"wall-origin.txt\").write_text(\n"
     "        copied.resolve().as_posix() + \"\\n\" + pathlib.Path(scripts_dir).resolve().as_posix() + \"\\n\",\n"
     "        encoding=\"utf-8\")\n"
     "    return copied\n", {"(4)"}),
    ("П5", "копия в scripts стенда снова идёт прежним прямым вызовом, мимо общей функции", "bite-update-tools-rev.py",
     "    copy_to_stand_scripts(under_test, db_dir / \"scripts\")",
     "    mezo_stand.copy_tool(under_test, db_dir / \"scripts\")", {"(5)"}),
]


def fake_tool(root: Path, tag: str, with_wall: bool) -> Path:
    """Подставной инструмент HELM.py; with_wall — рядом лежат подставной mezo_wall.py и файл службы OMEGA."""
    src = root / tag
    src.mkdir(parents=True)
    (src / "HELM.py").write_text(HELM_WITH_WALL if with_wall else HELM_WITHOUT_WALL, encoding="utf-8")
    if with_wall:
        (src / "mezo_wall.py").write_text(FAKE_WALL, encoding="utf-8")
        (src / "OMEGA-service").write_text("подставная служба исходного места\n", encoding="utf-8")
    return src / "HELM.py"


def case1(m, root: Path):
    tool = fake_tool(root, "c1-src", True)
    dest = root / "c1-dest"
    m.copy_tool(tool, dest)
    origin = dest / "wall-origin.txt"
    if not origin.is_file():
        return False, "файла адреса нет — умолчание его не написало"
    lines = origin.read_text(encoding="utf-8").splitlines()
    want = (tool.parent / "OMEGA-service").resolve().as_posix()
    return (len(lines) == 2 and lines[0] == want,
            f"wall-origin.txt называет {lines[0] if lines else '(пусто)'} · ждали {want} · строк {len(lines)}")


def case2(m, root: Path):
    tool = fake_tool(root, "c2-src", True)
    dest = root / "c2-dest"
    m.copy_tool(tool, dest, service_address=False)
    copied = (dest / "HELM.py").is_file() and (dest / "mezo_wall.py").is_file()
    absent = not (dest / "wall-origin.txt").exists()
    return (copied and absent,
            f"инструмент и сосед скопированы: {copied} · файла адреса нет: {absent}")


def case3(m, root: Path):
    tool = fake_tool(root, "c3-src", False)
    plain, off = root / "c3-default", root / "c3-off"
    m.copy_tool(tool, plain)
    m.copy_tool(tool, off, service_address=False)
    copied = (plain / "HELM.py").is_file() and (off / "HELM.py").is_file()
    written = [d.name for d in (plain, off) if (d / "wall-origin.txt").exists()]
    return (copied and not written,
            f"инструмент скопирован в оба места: {copied} · файл адреса есть в: {', '.join(written) or 'нигде'}")


def run_in_process(m, root: Path) -> dict:
    results = {}
    for number, fn in (("(1)", case1), ("(2)", case2), ("(3)", case3)):
        try:
            results[number] = fn(m, root)
        except Exception as e:  # noqa: BLE001 — упавший случай есть провал, а не падение приёмки
            results[number] = (False, f"случай упал: {type(e).__name__}: {e}")
    return results


def case4(rev: Path, scripts_root: Path, root: Path):
    """→ (True — код 0 и ✅ · False — код 1 и 🔴 · None — отказ среды кодом 2, подробность).
    Иной код или нет строки случая А — провал с пометкой «случай упал»."""
    p = subprocess.run([sys.executable, str(rev), ORIGIN_KEY], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=CHILD_LIMIT_S,
                       env=mezo_stand.stand_env(root, PYTHONIOENCODING="utf-8", MEZO_SCRIPTS_ROOT=str(scripts_root)))
    out = (p.stdout or "") + (p.stderr or "")
    line = next((ln for ln in out.splitlines() if ln.startswith(("✅ " + ORIGIN_LINE, "🔴 " + ORIGIN_LINE))), "")
    tail = " | ".join(out.strip().splitlines()[-3:])[:600]
    if p.returncode == 2:
        return None, f"код 2 (отказ среды): {tail}"
    said = line[1:].strip()[:120]                     # без знака: знаки ✅ и 🔴 в выводе — только у строк случаев
    if p.returncode == 0 and line.startswith("✅"):
        return True, f"код 0 · случай А прошёл: «{said}»"
    if p.returncode == 1 and line.startswith("🔴"):
        return False, f"код 1 · случай А провален: «{said}»"
    return False, f"случай упал: код {p.returncode}, строка случая А: {said[:80] or 'нет'} · {tail}"


def case5(rev: Path):
    """Разбором кода: копии в каталог scripts стенда идут только через общую функцию SHARED_COPY.
    → (прошёл ли, подробность); текст не читается или не разбирается — провал с пометкой «случай упал»."""
    try:
        tree = ast.parse(rev.read_text(encoding="utf-8"))
    except (OSError, SyntaxError) as e:
        return False, f"случай упал: {type(e).__name__}: {e}"
    past, shared = [], []

    def to_scripts(node) -> bool:
        return (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)
                and isinstance(node.right, ast.Constant) and node.right.value == "scripts")

    def walk(node, inside: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.Call):
                name = child.func.attr if isinstance(child.func, ast.Attribute) else getattr(child.func, "id", "")
                if name == "copy_tool" and inside:
                    shared.append(child.lineno)
                elif name == "copy_tool" and len(child.args) >= 2 and to_scripts(child.args[1]):
                    past.append(child.lineno)
            walk(child, inside or (isinstance(child, ast.FunctionDef) and child.name == SHARED_COPY))

    walk(tree, False)
    return (not past and len(shared) == 1,
            f"вызовов copy_tool в каталог scripts мимо {SHARED_COPY}: {len(past)}"
            + (f" (строки {', '.join(map(str, past))})" if past else "")
            + f" · вызовов copy_tool внутри {SHARED_COPY}: {len(shared)}")


def place_break(root: Path, tag: str, file_name: str, needle: str, replacement: str):
    """Копия файла с одной нарочной поломкой. mezo_stand.py — модуль в этот процесс; bite-update-tools-rev.py —
    файл рядом с целыми соседями. → (модуль или путь, None) либо (None, причина)."""
    folder = root / "copies" / tag
    if file_name == "mezo_stand.py":
        text = HELPER.read_text(encoding="utf-8")
    else:
        text = mezo_stand.copy_tool(REV, folder, service_address=False).read_text(encoding="utf-8")
    places = text.count(needle)
    if places != 1:
        return None, f"место поломки встречается {places} раз вместо одного — поломка не поставлена"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / file_name
    path.write_text(text.replace(needle, replacement), encoding="utf-8")
    if file_name != "mezo_stand.py":
        return path, None
    spec = importlib.util.spec_from_file_location(f"mezo_stand_origin_{tag}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module, None


def main() -> int:
    root = Path(os.path.realpath(mezo_stand.new("bite-copy-origin-")))
    mezo_target.script("update-tools.py")             # нет испытуемого — отказ среды кодом 2 словами mezo_target
    scripts_root = mezo_target.scripts_root()
    print(f"каталог приёмки: {root}\nпомощник под испытанием: {HELPER}\nприёмка со случаем А: {REV}\n"
          f"испытуемый update-tools.py: {mezo_target.label()}\n", flush=True)

    intact = run_in_process(mezo_stand, root / "intact")
    intact["(4)"] = case4(REV, scripts_root, root)
    if intact["(4)"][0] is None:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: случай (4): {REV.name} {ORIGIN_KEY} отказался мерить — "
                          f"{intact['(4)'][1]}")
    intact["(5)"] = case5(REV)
    failed = [n for n in CASES if not intact[n][0]]
    for n in CASES:
        print(f"{'✅' if intact[n][0] else '🔴'} {n} · {intact[n][1]}", flush=True)

    print("\nНарочные поломки (в копиях):", flush=True)
    blind = []
    for tag, what, file_name, needle, replacement, expect in BREAKS:
        placed, why = place_break(root, tag, file_name, needle, replacement)
        if placed is None:
            blind.append(tag)
            print(f"🔴 {tag} ({what}, {file_name}): {why}", flush=True)
            continue
        if file_name == "mezo_stand.py":
            judged = IN_PROCESS
            got = run_in_process(placed, root / f"break-{tag}")
        else:
            judged = ON_REV
            got = {"(4)": case4(placed, scripts_root, root), "(5)": case5(placed)}
        fell = {n for n in judged if got[n][0] is not True}
        crashed = [n for n in judged if n in fell and (got[n][0] is None or got[n][1].startswith("случай упал"))]
        on = " ".join(judged)
        if fell == expect and not crashed:
            print(f"✅ {tag} ({what}): из случаев {on} провалились ровно {' '.join(sorted(fell))}", flush=True)
            continue
        blind.append(tag)
        if fell == expect:
            print(f"🔴 {tag} ({what}): провалились ровно свои случаи, но {' '.join(crashed)} — не своей проверкой",
                  flush=True)
        else:
            print(f"🔴 {tag} ({what}): из случаев {on} ждали провала {' '.join(sorted(expect))}, провалились "
                  f"{' '.join(sorted(fell)) or 'ничего'}", flush=True)
        for n in judged:
            if (n in fell) != (n in expect) or n in crashed:
                print(f"      {n}: {got[n][1]}", flush=True)

    code = 1 if failed or blind else 0
    print(f"\n{'✅' if code == 0 else '🔴'} ИТОГ: случаев прошло {len(CASES) - len(failed)} из {len(CASES)} · "
          f"провалено: {' '.join(failed) or 'нет'} · поломок поймано {len(BREAKS) - len(blind)} из {len(BREAKS)}"
          + (f" · не пойманы: {' '.join(blind)}" if blind else ""))
    return code


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
