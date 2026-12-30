#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""check-stand.py — годен ли стенд приёмки ветки, и ловит ли приёмка нарочную поломку приёмщика.

    python <стенд>/gp/vnext/tools/check-stand.py
    python <стенд>/gp/vnext/tools/check-stand.py --break <правка.diff> --run "<приёмка.py ключи>"

ЗАЧЕМ. Порядок приёмки — ACCEPTING-A-BRANCH.md в корне пакета. Стенд, собранный с ошибкой, даёт провал, который читается как
поломка ветки. Поэтому шаги порядка проверяет программа: первой командой шага 4, до первой приёмки.

БЕЗ КЛЮЧЕЙ — ГОДЕН ЛИ СТЕНД. Ничего не меняет. Судит дерево пакета, в котором лежит сама, по строке на шаг:
  дерево ...... клон с историей, а не выгрузка и не неполный клон; названы commit и правки сверх него;
  служба ...... собрана из нынешних исходников дерева и находится его программами;
  контур ...... программы дерева находят его без MEZO_CONTAINER; это контур стенда, а не живой; его инструменты
                (.mezosync/scripts, vnext-tools) — той же версии, что дерево;
  среда ....... TEMP, TMP, TMPDIR, HOME, USERPROFILE и MEZO_STAND_TEST_BIN ведут в отдельный каталог: он есть (каталог
                MEZO_STAND_TEST_BIN приёмки создают сами), лежит вне контуров и вне дерева, путь не длиннее 150 знаков, и это не
                домашняя и не временная папка машины. MEZO_CONTAINER снята, MEZO_STAND_MAX_AGE_H — 0, MEZO_SCRIPTS_ROOT —
                scripts или vnext/prototype дерева, MEZO_LIVE_DB — база контура стенда.
Среда не та — последней строкой идёт готовая команда, которая ставит её целиком.
Живой контур узнаётся по меткам .mezosync/.hook-state/ran-*: их ставят hooks, когда в контуре работает чат. Контур, где hooks
пакета не стоят, так не узнать — тогда смотрите на напечатанный путь.

--break — НАРОЧНАЯ ПОЛОМКА ПРИЁМЩИКА. Сперва тот же суд о стенде; негоден — поломка не ставится. Дальше программа:
  1. делает рядом с деревом полную копию: клон с историей, сборка службы, файл путей. Правок сверх commit в дереве быть не должно;
  2. ставит правку на копию и сличает строки приёмки длиной от 25 знаков с изменёнными файлами: число вхождений строки кода
     поменялось — правка задела образец поломки самой приёмки, и та отказалась бы мерить. Это отказ до запуска. Задетые
     образцы других приёмок только называются. Строка, стоящая внутри строкового литерала, — ожидаемый текст, а не образец;
  3. гонит приёмку на копии без правки и с правкой, из каталога контура, и печатает рядом строки, которые разошлись. Оба вывода
     целиком лежат рядом с правкой: <правка>.before.txt и <правка>.after.txt;
  4. убирает копию.
Отказ до запуска: правка не ложится на дерево; меняет саму приёмку; меняет исходники службы — копии нужна своя сборка, а
программа её не делает.

КОДЫ. Без ключей: 0 — стенд годен · 2 — нет. С --break: 0 — поломку заметила: без правки приёмка прошла, с правкой
провалила случай (код 1 и строка о провале, которой без правки не было) · 1 — не заметила: прошла и с правкой · 2 — не
доказано, причина названа (стенд негоден, отказ до запуска, приёмка не прошла без правки, с правкой отказалась мерить, упала
сама или оставила часть случаев без проверки). «Прошла» — как её читает общий набор (bite-all.py: outside_ci_outcome).
Прерванный прогон оставляет рядом с деревом папку check-stand-…: удалите её сами. Два прогона приёмки и копия идут минуты.

ЧЕГО НЕ ДЕЛАЕТ. Не собирает службу (нужен .NET SDK), не ставит вердикт, не трогает живой контур. Не видит: строк приёмки короче
25 знаков; образцов, собранных из частей во время прогона, и образцов в соседних файлах, которые приёмка подключает; испытуемого, которого
приёмка берёт из каталогов контура, а не из дерева, — правка до него не дойдёт, и исходом будет «не заметила» (у приёмки с live_scripts об этом
напечатана строка). Разошедшиеся строки сличаются без имён временных папок, часов, длительностей и номеров процессов: разница только в них
не показана. Строка о провале — это «🔴»,
«❌», «ПРОВАЛ» или «FAIL», приёмка с другим знаком получит «не доказано».
"""
from __future__ import annotations

import argparse
import ast
import contextlib
import difflib
import functools
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tokenize
from pathlib import Path

sys.dont_write_bytecode = True

TREE = Path(__file__).resolve().parents[2]
SCRIPTS, PROTOTYPE = TREE / "scripts", TREE / "vnext" / "prototype"
SERVICE_SOURCES = "vnext/service/GordiWall/"
PLACES = ("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "MEZO_STAND_TEST_BIN")
LONGEST_PLACE = 150        # дальше git и приёмки упираются в предел Windows: 260 знаков на весь путь
SHORTEST_SAMPLE = 25       # строка приёмки короче — не образец: такие встречаются в файле случайно
SHOWN_DIFFERENCES = 40     # разошедшихся строк на экране; целиком — в файлах вывода
GOOD, NOTE, BAD = "✅", "⚠️", "⛔"
FAILED_LINE = re.compile("🔴|❌|ПРОВАЛ|FAIL")


def git(*args, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd or TREE), *args], capture_output=True, encoding="utf-8", errors="replace")


def said(result: subprocess.CompletedProcess) -> str:
    """Слова программы одной строкой — для причины отказа."""
    text = (result.stderr or "").strip() or (result.stdout or "").strip() or f"код {result.returncode}"
    return " | ".join(line.strip() for line in text.splitlines() if line.strip())[:400]


@contextlib.contextmanager
def without_container():
    """Без MEZO_CONTAINER: набор приёмок и служба её снимают, и контур обязан найтись без неё."""
    kept = os.environ.pop("MEZO_CONTAINER", None)
    try:
        yield
    finally:
        if kept is not None:
            os.environ["MEZO_CONTAINER"] = kept


def few(names) -> str:
    names = list(names)
    return ", ".join(names[:3]) + (f" и ещё {len(names) - 3}" if len(names) > 3 else "")


@functools.lru_cache(maxsize=None)
def checked_out_with_crlf() -> bool:
    """Лежат ли файлы дерева с окончаниями CRLF при LF в git. Настройку core.autocrlf не спросить: HOME стенда — другой."""
    return any(line.startswith("i/lf") and " w/crlf" in line for line in git("ls-files", "--eol").stdout.splitlines())


def tree_git(*args) -> subprocess.CompletedProcess:
    """git над файлами дерева — с теми окончаниями строк, с какими они лежат; имена файлов как есть."""
    return git("-c", f"core.autocrlf={'true' if checked_out_with_crlf() else 'false'}", "-c", "core.quotepath=false", *args)


def changes_over_commit() -> tuple[list, list]:
    """Правки дерева сверх commit → (изменённые, не добавленные в git)."""
    lines = tree_git("status", "--porcelain").stdout.splitlines()
    return [x[3:] for x in lines if not x.startswith("??")], [x[3:] for x in lines if x.startswith("??")]


# ── Годен ли стенд ──

def judge_tree() -> list:
    top = git("rev-parse", "--show-toplevel")
    if top.returncode != 0 or not os.path.samefile(top.stdout.strip(), TREE):
        why = "" if top.returncode == 0 else f" ({said(top)})"
        return [(BAD, f"дерево {TREE.as_posix()} — не клон{why}: приёмкам нужна история → git clone --branch <ветка> <адрес> <папка>")]
    if git("rev-parse", "--is-shallow-repository").stdout.strip() == "true":
        return [(BAD, f"дерево {TREE.as_posix()} — неполный клон, истории в нём нет → git -C {TREE.as_posix()} fetch --unshallow")]
    head = git("rev-parse", "HEAD")
    if head.returncode != 0:
        return [(BAD, f"commit дерева не назван: {said(head)}")]
    out = [(GOOD, f"дерево: клон с историей, commit {head.stdout.strip()}, ветка {git('rev-parse', '--abbrev-ref', 'HEAD').stdout.strip()}")]
    changed, untracked = changes_over_commit()
    if changed:
        out.append((NOTE, f"сверх commit изменено файлов {len(changed)}: {few(changed)} — вердикт будет не о commit"))
    if untracked:
        out.append((NOTE, f"не добавлено в git файлов {len(untracked)}: {few(untracked)} — приёмки, которые берут файлы из git, их не увидят"))
    return out


def judge_service(mezo_wall) -> tuple[list, Path | None]:
    try:
        with without_container():
            exe = Path(mezo_wall.locate(SCRIPTS / "set-rule.py"))
    except mezo_wall.WallError as e:
        return [(BAD, f"служба: {e}")], None
    if TREE not in exe.resolve().parents:
        return [(BAD, f"служба: программы дерева находят её вне дерева — {exe.as_posix()} → уберите {SCRIPTS.as_posix()}/wall-origin.txt")], None
    return [(GOOD, f"служба: {exe.as_posix()} — из нынешних исходников дерева")], exe


def judge_contour(mezo_paths) -> tuple[list, Path | None]:
    script = SCRIPTS / "set-rule.py"
    with without_container():
        try:
            container = Path(mezo_paths.container_root(script)).resolve()
        except SystemExit:
            named = mezo_paths.local_path("container", script)
            why = "базы .mezosync/mezosync.db нет ни в одной папке выше дерева"
            why += (f", а файл путей {named.file.as_posix()} называет {named.path}, где базы тоже нет" if named.path
                    else f"; {named.words}")
            return [(BAD, f"контур не найден: {why} → база (шаг 2) и файл {TREE.as_posix()}/vnext/local/paths.json "
                          '(шаг 3): {"container": "<папка, внутри которой лежит .mezosync/mezosync.db>"}')], None
    where = container.as_posix()
    marks = sorted((container / ".mezosync" / ".hook-state").glob("ran-*"))
    if marks:
        return [(BAD, f"контур {where} — живой: в нём работают чаты (есть {marks[0].as_posix()}). Приёмки писали бы в его базу "
                      "→ клон и копия базы — в отдельную папку вне этого контура (шаги 1 и 2)")], container
    out = [(GOOD, f"контур стенда: {where}")]
    if container not in TREE.parents:
        out.append((NOTE, f"дерево лежит не внутри контура: bite-target-selection.py ⑧ ⑪ провалятся и на main → раскладка шага 2"))
    own = {}
    for folder in (SCRIPTS, PROTOTYPE):
        for path in folder.glob("*.py"):
            own.setdefault(path.name, []).append(path.read_bytes().replace(b"\r\n", b"\n"))
    for folder, source in ((container / ".mezosync" / "scripts", SCRIPTS), (container / "vnext-tools", PROTOTYPE)):
        if not folder.is_dir():
            out.append((NOTE, f"в контуре нет каталога {folder.as_posix()} — приёмки, которые берут из него программы, откажут → "
                              f"копия {source.as_posix()}"))
            continue
        other = sorted(p.name for p in folder.glob("*.py") if p.name in own and p.read_bytes().replace(b"\r\n", b"\n") not in own[p.name])
        if other:
            out.append((BAD, f"инструменты {folder.as_posix()} другой версии, чем дерево: {few(other)} → копия {source.as_posix()} заново"))
    return out, container


def machine_places() -> dict:
    """Домашняя и временные папки машины: приёмки в них писать не должны. → {папка: что это}."""
    if os.name == "nt":
        env = os.environ
        found = {env.get("HOMEDRIVE", "") + env.get("HOMEPATH", ""): "домашняя папка",
                 os.path.join(env.get("LOCALAPPDATA", ""), "Temp"): "временная папка",
                 os.path.join(env.get("SYSTEMROOT", ""), "Temp"): "временная папка"}
    else:
        import pwd
        found = {pwd.getpwuid(os.getuid()).pw_dir: "домашняя папка", "/tmp": "временная папка", "/var/tmp": "временная папка"}
    return {Path(p).resolve(): what for p, what in found.items() if p and os.path.isabs(p)}


def contour_over(folder: Path) -> Path | None:
    return next((p for p in (folder, *folder.parents) if (p / ".mezosync" / "mezosync.db").is_file()), None)


def place_fault(value: str, must_exist: bool) -> str | None:
    """Чем негоден каталог среды; None — годен."""
    if not value:
        return "не задана"
    if not os.path.isabs(value):
        return f"{value} — путь не от корня"
    folder = Path(value).resolve()
    if must_exist and not folder.is_dir():
        return f"{value} — такого каталога нет"
    over = contour_over(folder)
    if over is not None:
        return f"{value} — внутри контура {over.as_posix()}"
    if TREE in (folder, *folder.parents):
        return f"{value} — внутри дерева пакета"
    if folder in machine_places():
        return f"{value} — {machine_places()[folder]} этой машины"
    if len(value) > LONGEST_PLACE:
        return f"путь длиной {len(value)} знаков, а годятся не длиннее {LONGEST_PLACE}: {value}"
    return None


def same_file(a: str, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def judge_environment(container: Path | None) -> list:
    env, faults, notes = os.environ, [], []
    for name in PLACES:
        fault = place_fault(env.get(name, "").strip(), must_exist=name != "MEZO_STAND_TEST_BIN")
        if fault:
            faults.append(f"{name}: {fault}")
    if env.get("MEZO_CONTAINER"):
        faults.append(f"MEZO_CONTAINER: задана ({env['MEZO_CONTAINER']}) и уводит программы в названный ею контур")
    if env.get("MEZO_STAND_MAX_AGE_H", "").strip() != "0":
        faults.append(f"MEZO_STAND_MAX_AGE_H: {env.get('MEZO_STAND_MAX_AGE_H') or 'не задана'}, а нужен 0 — иначе прогон убирает чужие каталоги по сроку")
    tested = env.get("MEZO_SCRIPTS_ROOT", "").strip()
    if not any(same_file(tested, folder) for folder in (SCRIPTS, PROTOTYPE)):
        faults.append(f"MEZO_SCRIPTS_ROOT: {tested or 'не задана'}, а испытываются {SCRIPTS.as_posix()}")
    base = container / ".mezosync" / "mezosync.db" if container else None
    live = env.get("MEZO_LIVE_DB", "").strip()
    if live and base and not same_file(live, base):
        faults.append(f"MEZO_LIVE_DB: {live} — не база контура стенда {base.as_posix()}")
    elif not live:
        notes.append((NOTE, "среда: MEZO_LIVE_DB не задана — приёмки, которым нужна база, откажут кодом 2"))
    if not faults:
        return [(GOOD, f"среда: шесть мест — вне контуров, {env['TEMP']}")] + notes
    return [(BAD, f"среда: {fault}") for fault in faults] + notes + [(BAD, ready_environment(container, base))]


def ready_environment(container: Path | None, base: Path | None) -> str:
    """Готовая команда, которая ставит среду шага 4 целиком."""
    if base is None:
        return "готовая команда среды: появится, когда найдётся контур"
    beside = container if container in TREE.parents else TREE
    folder = Path(f"{beside.as_posix()}-t")
    fault = place_fault(str(folder), must_exist=False)
    if fault:
        return f"готовой команды среды нет: {fault} → стенд — в короткую папку вне контуров"
    place = shlex.quote(folder.as_posix())
    names = " ".join(f"{name}={place}" for name in PLACES[:-1])
    return (f"среда одной командой: unset MEZO_CONTAINER; mkdir -p {place} && export {names} MEZO_STAND_TEST_BIN={place}/bin "
            f"MEZO_STAND_MAX_AGE_H=0 MEZO_SCRIPTS_ROOT={shlex.quote(SCRIPTS.as_posix())} MEZO_LIVE_DB={shlex.quote(base.as_posix())}")


def judge_stand() -> tuple[bool, Path | None, Path | None]:
    """Суд о стенде с печатью → (годен, контур, служба)."""
    sys.path.insert(0, str(SCRIPTS))
    import mezo_paths
    import mezo_wall
    lines = judge_tree()
    service_lines, exe = judge_service(mezo_wall)
    contour_lines, container = judge_contour(mezo_paths)
    lines += service_lines + contour_lines + judge_environment(container)
    for mark, words in lines:
        print(f"{mark} {words}")
    bad = sum(mark == BAD for mark, _words in lines)
    print(f"СТЕНД НЕГОДЕН: строк с {BAD} — {bad}; приёмки не гоняйте, их провал был бы о стенде" if bad else "СТЕНД ГОДЕН")
    return not bad, container, exe


# ── Нарочная поломка приёмщика ──

class NotProven(Exception):
    """Поломку испытать нельзя или нечем; текст — причина."""


def find_bite(words: list) -> str:
    """Приёмка из --run → её путь от корня дерева."""
    if not words:
        raise NotProven("--run пуст: назовите приёмку")
    name = words[0].removeprefix(TREE.as_posix() + "/")
    places = [name] if "/" in name else [f"{folder}/{name}" for folder in
                                         ("vnext/prototype", "scripts", "vnext/tools", "vnext/service/acceptance")]
    found = [p for p in places if (TREE / p).is_file()]
    if len(found) != 1:
        raise NotProven(f"приёмки «{words[0]}» в дереве нет" if not found else f"«{words[0]}» — это и {' и '.join(found)}: назовите путь")
    return found[0]


def edited_files(patch: Path, bite: str) -> list:
    """Файлы, которые меняет правка; негодная для пробы правка — NotProven."""
    fits = tree_git("apply", "--check", str(patch))
    if fits.returncode != 0:
        raise NotProven(f"правка на дерево не ложится: {said(fits)}")
    files = [row.split("\t", 2)[2] for row in tree_git("apply", "--numstat", "-z", str(patch)).stdout.split("\0") if row.count("\t") == 2]
    if bite in files:
        raise NotProven(f"правка меняет саму приёмку {bite}: о ветке такой провал ничего не скажет")
    service = [f for f in files if f.startswith(SERVICE_SOURCES)]
    if service:
        raise NotProven(f"правка меняет исходники службы ({few(service)}): копии нужна своя сборка, а программа её не делает")
    return files


def copy_tree(target: Path, container: Path, exe: Path) -> None:
    """Полная копия дерева: клон со ссылками на ветки сервера и его адресом, сборка службы, файл путей."""
    crlf = "true" if checked_out_with_crlf() else "false"
    head = git("rev-parse", "HEAD").stdout.strip()
    steps = [["git", "clone", "-q", "--no-hardlinks", "-c", f"core.autocrlf={crlf}", str(TREE), str(target)],
             ["git", "-C", str(target), "fetch", "-q", str(TREE), "+refs/remotes/*:refs/remotes/*"]]
    origin = git("remote", "get-url", "origin")
    steps.append(["git", "-C", str(target), "remote", *(("set-url", "origin", origin.stdout.strip()) if origin.returncode == 0
                                                        else ("remove", "origin"))])
    for step in steps:
        done = subprocess.run(step, capture_output=True, encoding="utf-8", errors="replace")
        if done.returncode != 0:
            raise NotProven(f"копия дерева не сделана: {said(done)}")
    if git("rev-parse", "HEAD", cwd=target).stdout.strip() != head:
        raise NotProven(f"копия дерева стоит не на commit {head}")
    built = exe.parent.relative_to(TREE)
    shutil.copytree(exe.parent, target / built)
    (target / "vnext" / "local").mkdir(parents=True, exist_ok=True)
    (target / "vnext" / "local" / "paths.json").write_text(json.dumps({"container": container.as_posix()}, ensure_ascii=False), encoding="utf-8")


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def literal_spans(text: str) -> list:
    """Места строковых литералов в тексте на Python → [(начало, конец)]; не разбирается — пусто."""
    starts = [0]
    for line in text.split("\n"):
        starts.append(starts[-1] + len(line) + 1)
    spans, opened = [], []
    f_start, f_end = getattr(tokenize, "FSTRING_START", None), getattr(tokenize, "FSTRING_END", None)
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            begin, end = starts[token.start[0] - 1] + token.start[1], starts[token.end[0] - 1] + token.end[1]
            if token.type == tokenize.STRING:
                spans.append((begin, end))
            elif token.type == f_start:
                opened.append(begin)
            elif token.type == f_end:
                spans.append((opened.pop(), end))
    except (tokenize.TokenError, SyntaxError, IndexError):
        return []
    return spans


def is_expected_text(value: str, text: str, spans: list) -> bool:
    """Стоит ли строка в файле только внутри строковых литералов: тогда это текст, который приёмка ждёт, а не образец кода."""
    at, places = text.find(value), []
    while at >= 0:
        places.append((at, at + len(value)))
        at = text.find(value, at + 1)
    return bool(places) and all(any(a <= begin and end <= b for a, b in spans) for begin, end in places)


def touched_samples(texts: list, bite: str) -> dict:
    """Строки приёмок, чьё число вхождений в изменённые файлы поменялось. texts — [(файл, до, после)], bite — испытуемая приёмка.
    → {приёмка: [(строка приёмки, файл, было, стало, образец ли кода, начало строки)]}."""
    found = {}
    spans = {name: literal_spans(before) if name.endswith(".py") else [] for name, before, _after in texts}
    bites = {path for folder in (PROTOTYPE, SCRIPTS, TREE / "vnext" / "tools") for path in folder.glob("bite-*.py")}
    for path in sorted(bites | {TREE / bite}):
        source = read_text(path)
        try:
            nodes = list(ast.walk(ast.parse(source or "")))
        except SyntaxError:
            continue
        for node in nodes:
            value = node.value if isinstance(node, ast.Constant) else None
            if isinstance(value, bytes):
                value = value.decode("utf-8", errors="replace").replace("\r\n", "\n")
            if not isinstance(value, str) or len(value) < SHORTEST_SAMPLE:
                continue
            for name, before, after in texts:
                was, now = before.count(value), after.count(value)
                if was != now:
                    code = not is_expected_text(value, before, spans[name])
                    found.setdefault(path.relative_to(TREE).as_posix(), []).append((node.lineno, name, was, now, code, value[:60]))
    return found


def sample_words(rows: list) -> str:
    return "; ".join(f"строка {line}: в {name} было {was}, стало {now} — {value!r}" for line, name, was, now, _code, value in rows[:3])


def run_bite(copy: Path, bite: str, keys: list, container: Path, log: Path) -> tuple[int, str]:
    """Приёмка на копии; пути дерева в ключах и в MEZO_* ведут в копию. → (код, вывод)."""
    def moved(value: str) -> str:
        if value.startswith("--") and "=" in value:
            key, _, path = value.partition("=")
            return f"{key}={moved(path)}"
        place = Path(value).resolve() if os.path.isabs(value) else copy       # короткое имя Windows ведёт туда же
        return str(copy / place.relative_to(TREE)) if TREE in (place, *place.parents) else value

    env = {k: moved(v) if k.startswith("MEZO_") else v for k, v in os.environ.items()}
    env["PYTHONDONTWRITEBYTECODE"] = "1"         # иначе правка той же длины в ту же секунду исполнилась бы прежней
    done = subprocess.run([sys.executable, "-u", "-X", "utf8", str(copy / bite), *map(moved, keys)], cwd=container, env=env,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = done.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
    log.write_text(text, encoding="utf-8")
    return done.returncode, text


def outcome(code: int, text: str) -> str:
    """Исход приёмки словами общего набора: passed · partial (принята, часть случаев не проверена) · refused · dead."""
    spec = importlib.util.spec_from_file_location("bite_all_for_stand", PROTOTYPE / "bite-all.py")
    bite_all = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(PROTOTYPE))
    spec.loader.exec_module(bite_all)
    return bite_all.outside_ci_outcome(code, text)[0]


def fell_itself(bite: str, text: str) -> bool:
    """Упала ли сама приёмка: трассировка с начала строки, первый её шаг — файл приёмки."""
    steps = re.findall(r'^Traceback \(most recent call last\):\n  File "([^"]+)", line \d+, in <module>', text, re.MULTILINE)
    return any(Path(step).name == Path(bite).name for step in steps)


def plain_line(line: str) -> str:
    """Строка вывода без того, что меняется от прогона к прогону: имён временных папок, часов, длительностей, номеров процессов."""
    line = re.sub(r"([\w-]+-)[a-z0-9_]{8}(?=$|[\\/\s\"'»),:])", r"\1*", line)
    line = re.sub(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d(:\d\d)?(\.\d+)?|\b\d\d:\d\d:\d\d(\.\d+)?", "*", line)
    line = re.sub(r"\d+([.,]\d+)?\s?(мс|с|сек|мин|ms|s)\b", "*", line)
    return re.sub(r"\bpid\s?=?\s?\d+", "pid *", line)


def differences(before: str, after: str) -> list:
    """Разошедшиеся строки двух выводов → [(с правкой ли, строка)], по порядку вывода. Поровну строк в куске — парами:
    без правки и сразу с правкой; не поровну — сперва все строки без правки."""
    a, b = [[line for line in text.splitlines() if line.strip()] for text in (before, after)]
    out = []
    for kind, a1, a2, b1, b2 in difflib.SequenceMatcher(None, [plain_line(x) for x in a], [plain_line(x) for x in b], autojunk=False).get_opcodes():
        if kind != "equal":
            left, right = [(False, line) for line in a[a1:a2]], [(True, line) for line in b[b1:b2]]
            out += [row for pair in zip(left, right) for row in pair] if len(left) == len(right) else left + right
    return out


def try_break(patch: Path, words: list, container: Path, exe: Path) -> int:
    """Поломка приёмщика на полной копии → код исхода; испытать нельзя — NotProven."""
    if not patch.is_file():
        raise NotProven(f"файла правки {patch.as_posix()} нет")
    bite, keys = find_bite(words), words[1:]
    changed, untracked = changes_over_commit()
    if changed or untracked:
        raise NotProven(f"в дереве есть правки сверх commit ({few(changed + untracked)}): копия их не возьмёт")
    files = edited_files(patch, bite)
    import mezo_stand
    home = Path(tempfile.mkdtemp(prefix="check-stand-", dir=TREE.parent))
    try:
        copy = home / TREE.name
        copy_tree(copy, container, exe)
        put = git("apply", str(patch), cwd=copy)
        if put.returncode != 0:
            raise NotProven(f"правка на копию не ложится: {said(put)}")
        texts = [(name, read_text(TREE / name) or "", read_text(copy / name) or "") for name in files]
        touched = touched_samples(texts, bite)
        others = sorted(name for name, rows in touched.items() if name != bite and any(row[4] for row in rows))
        if others:
            print(f"{NOTE} правка задевает и образцы других приёмок — на такой копии они откажутся мерить: {few(others)}")
        own = [row for row in touched.get(bite, []) if row[4]]
        if own:
            raise NotProven(f"правка задела образцы поломок самой приёмки, и та отказалась бы мерить: {sample_words(own)} "
                            "→ оставьте эти строки как есть, а поломку поставьте новыми строками рядом")
        back = git("apply", "-R", str(patch), cwd=copy)
        if back.returncode != 0:
            raise NotProven(f"правка с копии не снимается: {said(back)}")
        outputs = [patch.with_suffix(f".{when}.txt") for when in ("before", "after")]
        code_before, before = run_bite(copy, bite, keys, container, outputs[0])
        print(f"   без правки: код {code_before} · {outputs[0].as_posix()}")
        outcome_before = outcome(code_before, before)
        if outcome_before not in ("passed", "partial"):
            raise NotProven(f"и без правки приёмка не прошла (код {code_before}) — сперва разберите этот провал")
        put = git("apply", str(patch), cwd=copy)
        if put.returncode != 0:
            raise NotProven(f"после прогона без правки она на копию не ложится: {said(put)}")
        code_after, after = run_bite(copy, bite, keys, container, outputs[1])
        print(f"   с правкой:  код {code_after} · {outputs[1].as_posix()}")
    finally:
        mezo_stand.remove_tree(home)
    rows = differences(before, after)
    print(f"Строк разошлось {len(rows)}" + (f", показано {SHOWN_DIFFERENCES}" if len(rows) > SHOWN_DIFFERENCES else ""))
    for edited, line in rows[:SHOWN_DIFFERENCES]:
        print(f"   {'с правкой: ' if edited else 'без правки:'} {line[:300]}")
    outcome_after = outcome(code_after, after)
    if outcome_after == "partial" and outcome_before == "passed":
        raise NotProven("с правкой приёмка принята, но часть случаев осталась без проверки: судила бы их — неизвестно")
    if outcome_after in ("passed", "partial"):
        if "live_scripts" in (read_text(TREE / bite) or "").lower():
            print(f"{NOTE} приёмка ищет программы и в каталогах контура (live_scripts): возьми она испытуемую оттуда, правка до неё не дошла бы → "
                  "посмотрите в её выводе, откуда испытуемая")
        print(f"ИТОГ: НЕ ЗАМЕТИЛА — приёмка {bite} прошла и с правкой")
        return 1
    if code_after != 1:
        touched_text = touched.get(bite)
        raise NotProven(f"с правкой приёмка не судила (код {code_after})" + (f"; её строки, задетые правкой: {sample_words(touched_text)}" if touched_text else ""))
    if fell_itself(bite, after):
        raise NotProven("с правкой упала сама приёмка (трассировка в её выводе), а не случай")
    if not any(edited and FAILED_LINE.search(line) for edited, line in rows):
        raise NotProven("с правкой код 1, но среди разошедшихся строк нет ни одной о провалившемся случае")
    print(f"ИТОГ: ПОЛОМКУ ЗАМЕТИЛА — без правки приёмка {bite} прошла, с правкой провалилась. Сверьте по строкам выше, что провал — "
          "от этой правки")
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Годен ли стенд приёмки ветки, и ловит ли приёмка нарочную поломку приёмщика.")
    parser.add_argument("--break", dest="patch", metavar="ПРАВКА.diff", help="нарочная поломка: файл git diff")
    parser.add_argument("--run", metavar="«ПРИЁМКА.py КЛЮЧИ»", help="приёмка, которая должна поломку заметить")
    args = parser.parse_args()
    if bool(args.patch) != bool(args.run):
        parser.error("--break и --run называются вместе")
    good, container, exe = judge_stand()
    if not args.patch:
        return 0 if good else 2
    try:
        if not good:
            raise NotProven("стенд негоден")
        return try_break(Path(args.patch).resolve(), shlex.split(args.run.replace("\\", "/")), container, exe)
    except NotProven as why:
        print(f"ИТОГ: НЕ ДОКАЗАНО — {why}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
