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
  контур ...... программы дерева находят его без MEZO_CONTAINER — и по базе в папке выше, и по файлу путей: программа, которой
                база не названа ключом --db, смотрит только в файл путей; база одна и лежит на своём месте, а не указатель на неё;
                это контур стенда, а не живой, и лежит он не в самом дереве; в каталогах его инструментов (.mezosync/scripts, vnext-tools) все программы дерева,
                той же версии; нет только сборщика контура init-group.py — не беда: себя он в контур не кладёт. Каталога нет целиком —
                это «⚠️»: приёмки, которым он нужен, откажут или провалятся ложно. Рядом — команда bash, которая каталог поправит;
  среда ....... TEMP, TMP, TMPDIR, HOME, USERPROFILE и MEZO_STAND_TEST_BIN ведут в отдельный каталог: он есть (каталог
                MEZO_STAND_TEST_BIN приёмки создают сами), лежит вне контуров и вне дерева, путь не длиннее 150 знаков, и это не
                домашняя и не временная папка машины. Корень диска и папка, внутри которой лежат они, дерево или контур стенда,
                тоже не годятся.
                MEZO_CONTAINER снята, MEZO_STAND_MAX_AGE_H — 0, MEZO_SCRIPTS_ROOT — scripts или vnext/prototype дерева,
                MEZO_LIVE_DB — база контура стенда (не задана — «⚠️»), MEZO_TEMPLATE и MEZO_PACK_ROOT не ведут в другое дерево пакета.
                Любой путь здесь — от корня диска: приёмки меняют рабочую папку, и другой увёл бы их в чужое место.
Место, названное иначе — через ссылку, а в Windows и другим регистром букв, — то же место.
Среда не та — последней строкой, после вывода о стенде, идёт готовая команда для bash, которая ставит её целиком. Её нет, пока не найден
годный контур и когда рядом со стендом нет годного места: стенд лежит внутри другого контура или путь вышел бы длиннее 150 знаков.
За первой бедой дерева, службы или контура остальное, в том числе в других шагах, может быть не названо: исправили — повторите проверку.
Живой контур узнаётся по меткам .mezosync/.hook-state/ran-*: их ставят hooks, когда в контуре работает чат. Контур, где hooks
пакета не стоят, так не узнать — тогда смотрите на напечатанный путь. Не узнаёт и папку среды, внутри которой лежат живой контур или
чужие файлы, — и программу контура, которой в дереве нет: ветка могла её убрать или переименовать.

--break — НАРОЧНАЯ ПОЛОМКА ПРИЁМЩИКА. Сперва тот же суд о стенде; негоден — поломка не ставится. Дальше программа:
  1. делает рядом с деревом полную копию: клон с историей, сборка службы, файл путей. Правок сверх commit в дереве быть не должно;
  2. ставит правку на копию и сличает строки приёмки длиной от 25 знаков с изменёнными файлами: число вхождений строки кода
     поменялось — правка задела образец поломки самой приёмки, и та отказалась бы мерить. Это отказ до запуска. Задетые
     образцы других приёмок только называются. Строка, стоящая внутри строкового литерала, — ожидаемый текст, а не образец; код в
     поле {…} f-строки и литерал вместе с кавычками — образец. Слова, которых до правки в файле не было, не считаются;
  3. гонит приёмку на копии, из каталога контура: сперва с правкой, потом без неё; пути дерева в ключах --run и в MEZO_* ведут в копию,
     путь не от корня считается от каталога контура, обратная черта читается как прямая. Печатает рядом строки, которые разошлись: не
     больше 40, от каждой 300 знаков. С правкой приёмка не судила (не «прошла» и не код 1) — второго прогона нет, напечатаны
     первые 40 непустых строк её вывода, от каждой 300 знаков; причина отказа бывает и ниже — тогда она в файле вывода.
     Выводы целиком лежат рядом с правкой: <правка>.after.txt — с ней, <правка>.before.txt — без неё; прежние стираются, как только стенд
     признан годным, — и тогда, когда сама проба дальше отказана. <правка> — имя файла без расширения: break.1 и break.2 пишут в одни файлы;
  4. убирает копию.
Отказ до запуска, например: файла правки нет или он пуст; правка не ложится на дерево; меняет одни окончания строк; меняет саму приёмку;
меняет исходники службы — копии нужна своя сборка, а программа её не делает; приёмок с таким именем в дереве нет или несколько: приёмка
вне дерева не годится, а названная полным путём внутри него гонится из копии.

КОДЫ. Без ключей: 0 — стенд годен · 2 — нет либо проверить не удалось. С --break: 0 — поломку заметила: без правки приёмка прошла, с правкой
провалила случай (код 1 и строки о провале, которых без правки не было, и ни в одной не сказано, что приёмка не поставила СВОЮ нарочную
поломку) · 1 — не заметила: прошла и с правкой · 2 — всё остальное: не доказано, причина напечатана (стенд негоден, отказ до запуска,
приёмка не прошла без правки, с правкой отказалась мерить, упала сама или оставила без проверки больше случаев, чем без правки, сбой
самой программы). «Прошла» — как её читает общий набор (bite-all.py: outside_ci_outcome).
Прерванный прогон может оставить рядом с деревом папку check-stand-…: удалите её сами. Два прогона приёмки и копия идут минуты.

ЧЕГО НЕ ДЕЛАЕТ. Не собирает службу (нужен .NET SDK) и не запускает её: сборку, которая не стартует, не узнает. Не ставит вердикт, не
трогает живой контур, не меряет путь самого дерева, не ограничивает прогон приёмки по времени. Домашнюю папку Windows берёт из
HOMEDRIVE и HOMEPATH. Содержимого базы не проверяет: непустой файл на её месте принимает за базу, прежней схемы не узнаёт. Не видит:
  - строк приёмки короче 25 знаков; образцов в файле, который правка переименовала; образцов, собранных из частей во время прогона, и
    образцов в соседних файлах, которые приёмка подключает; образца, который сам стоит внутри литерала, — куска сообщения, SQL, регулярного выражения или вложенной программы: от
    ожидаемого текста его не отличить, и отказ скажет уже приёмка;
  - образцов с одиночным знаком возврата каретки; пути дерева, который стоит внутри более длинного слова (-tпуть, @путь, имя:путь) или в
    одном значении с другим путём либо начат с \\?\, — в копию такой не переводится;
  - места среды с пробелом в конце имени: в Windows каталог внутри него не создать; места среды, начатого с \\?\: домашней папкой,
    временной, контуром, деревом или папкой над ними его не признаёт;
  - испытуемого, которого приёмка берёт из каталогов контура, а не из дерева: правка до него не дойдёт, и исходом будет «не заметила»
    (у приёмки с live_scripts об этом напечатана строка);
  - что файл, у которого сменилось одно время, не тронут, если он лежит в git с CRLF и у него атрибуты -diff и ident: назовёт его
    правкой, и --break откажет;
  - что без проверки осталось больше случаев, если приёмка не назвала их числом («не проверено N», «пропущено N»): обе приняты с пропуском
    либо с правкой код 0.
Разошедшиеся строки сличаются без имён временных папок, часов, длительностей и номеров процессов — их перечень в plain_line; разница только
в них не показана, а другое изменчивое покажется разницей: например, имя папки без единой цифры. Обратное тоже бывает: любое слово из восьми
строчных латинских букв, цифр и подчёркиваний, где есть цифра, после дефиса, подчёркивания, точки или tmp (left0001) принимается за временную папку. Пустые строки не сличаются.
Провал случая — это строка с «🔴», «❌», «ПРОВАЛ» или «FAIL»; приёмка с другим знаком получит «не доказано». «ПРОВАЛОВ: 0», итог «НЕ ПРИНЯТА»,
счёт «поломок поймано N из M» и строка, которая начинается с «✅», — не провал случая. Прошедшая строка, где «✅» не первый, а знак провала
есть, сойдёт за провал, если она сменилась; а провал, в чьей строке между первым знаком и «НЕ ПРИНЯТ» стоят только слова заглавными
буквами, — за итог; итог со строчными буквами между ними («🔴 Приёмка НЕ ПРИНЯТА») или в «ёлочках» — за провал случая. Слова, которыми
приёмка говорит о своей непоставленной поломке, собраны по нынешним приёмкам пакета (OWN_BREAK) и ищутся в самой
строке о провале и в строках с отступом под ней. Нашлись хоть у одного провала — «не доказано», даже если рядом провалился и случай:
читайте напечатанную строку. Слова узнаются по началу: провал со словами «не построчный», «не поставщика», как и случай, который приводит счёт
поломок в прямых кавычках или без них, получит «не доказано». Незнакомые слова сойдут за провал случая. Трассировку верхнего уровня, которую напечатала
сама приёмка или программа с её именем, принимает за падение приёмки.
"""
from __future__ import annotations

import argparse
import ast
import contextlib
import difflib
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
import traceback
from pathlib import Path

sys.dont_write_bytecode = True

TREE = Path(__file__).resolve().parents[2]
SCRIPTS, PROTOTYPE = TREE / "scripts", TREE / "vnext" / "prototype"
SERVICE_SOURCES = "vnext/service/GordiWall/"
PLACES = ("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "MEZO_STAND_TEST_BIN")
OTHER_PACK = ("MEZO_TEMPLATE", "MEZO_PACK_ROOT")     # ими приёмку уводят в другое дерево пакета
LONGEST_PLACE = 150        # дальше git и приёмки упираются в предел Windows: 260 знаков на весь путь
SHORTEST_SAMPLE = 25       # строка приёмки короче — не образец: такие встречаются в файле случайно
SHOWN_LINES = 40           # строк вывода приёмки на экране; целиком — в файлах рядом с правкой
GOOD, NOTE, BAD = "✅", "⚠️", "⛔"
CLONE = "git clone --branch <ветка> <адрес> <папка>"
FAILED_LINE = re.compile("🔴|❌|ПРОВАЛ(?!ОВ:? 0)|FAIL")
# Прошедший случай, счёт поломок или итог приёмки: перед «НЕ ПРИНЯТ» от первого знака либо от начала строки нет строчной русской буквы и открытой «
NOT_FAILED = re.compile("^\\s*✅|^([^🔴❌⛔«]*[🔴❌⛔])?([^а-яё«]|«[^»а-яё]*»)*НЕ ПРИНЯТ|^([^«]|«[^»]*»)*(?i:поломок пойм)")
# слова о том, что приёмка не поставила СВОЮ нарочную поломку, — это не провал случая
OWN_BREAK = re.compile(r"(?i)\b(не (постав(?!лено:? 0\b)|постро|примен|л[её]г(л|\b)|налож|собрала?с|ставилас|запустил[аи]?с)|(образец|якор).*\b(най|встре(?!чн)))")


def git(*args, cwd=None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd or TREE), *args], capture_output=True, encoding="utf-8", errors="replace")


def said(result: subprocess.CompletedProcess) -> str:
    """Слова git одной строкой — для причины отказа."""
    return f"код {result.returncode}: {' | '.join(result.stderr.splitlines())[:400]}"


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


def checked_out_with_crlf() -> bool:
    """Лежат ли файлы дерева с окончаниями CRLF при LF в git. Настройку core.autocrlf не спросить: HOME стенда — другой."""
    return any(line.startswith("i/lf") and " w/crlf" in line for line in git("ls-files", "--eol").stdout.splitlines())


def tree_git(*args) -> subprocess.CompletedProcess:
    """git над файлами дерева: лежат они с CRLF или с LF — текст один и тот же; имена файлов как есть."""
    return git("-c", "core.autocrlf=true", "-c", "core.quotepath=false", *args)


def changes_over_commit() -> tuple[list, list]:
    """Правки дерева сверх commit → (изменённые, не добавленные в git). Судится содержимое, а не ответ git status: тот зовёт изменённым и
    файл, который git apply -R вернул к прежнему тексту с другими окончаниями строк. А git status и git diff переписали бы индекс дерева."""
    changed = []
    for line in tree_git("diff-index", "--numstat", "HEAD").stdout.splitlines():
        added, _deleted, name = line.split("\t")
        # у двоичного файла вместо числа строк — «-», и назван он даже тогда, когда сменилось одно время файла; так же назван и текст, который
        # .gitattributes велит не сличать, а он может лежать в git и с CRLF
        now = [tree_git("hash-object", *raw, "--", name).stdout for raw in ((), ("--no-filters",))]
        if added != "-" or tree_git("rev-parse", f"HEAD:{name}").stdout not in now:
            changed.append(name)
    return changed, tree_git("ls-files", "--others", "--exclude-standard").stdout.splitlines()


# ── Годен ли стенд ──

def judge_tree() -> list:
    inside = git("rev-parse", "--show-prefix")          # путь от корня репозитория; в самом корне — пусто
    if inside.returncode != 0 or inside.stdout.strip():
        why = "" if inside.returncode == 0 else f" ({said(inside)})"
        return [(BAD, f"дерево {TREE.as_posix()} — не клон{why}: приёмкам нужна история → {CLONE}")]
    if git("rev-parse", "--is-shallow-repository").stdout.strip() == "true":
        return [(BAD, f"дерево {TREE.as_posix()} — неполный клон, истории в нём нет → git -C {at(TREE)} fetch --unshallow")]
    head = git("rev-parse", "HEAD")
    if head.returncode != 0:
        return [(BAD, f"commit дерева не назван: {said(head)} → клон заново: {CLONE}")]
    out = [(GOOD, f"дерево: клон с историей, commit {head.stdout.strip()}, ветка {git('rev-parse', '--abbrev-ref', 'HEAD').stdout.strip()}")]
    changed, untracked = changes_over_commit()
    if changed:
        out.append((NOTE, f"сверх commit изменено файлов {len(changed)}: {few(changed)} — вердикт будет не о commit"))
    if untracked:
        out.append((NOTE, f"не добавлено в git файлов {len(untracked)}: {few(untracked)} — приёмки, которые берут файлы из git, их не увидят"))
    return out


def drop_origin(mezo_wall, folder: Path) -> str | None:
    """Файл с адресом службы лежит рядом с программами каталога и главнее поиска → что с ним сделать; None — файла нет."""
    origin = folder / mezo_wall.ORIGIN_NAME
    return f"уберите {origin.as_posix()}" if origin.exists() else None


def judge_service(mezo_wall) -> tuple[list, Path | None]:
    for folder in (PROTOTYPE, SCRIPTS):
        try:
            with without_container():
                exe = Path(mezo_wall.locate(folder / "set-rule.py"))
        except mezo_wall.WallError as e:
            fix = drop_origin(mezo_wall, folder)
            return [(BAD, f"служба: {e}" + (f" → {fix}" if fix else ""))], None
        if TREE not in exe.resolve().parents:
            return [(BAD, f"служба: программы {folder.as_posix()} находят её вне дерева — {exe.as_posix()} → уберите "
                          f"{folder.as_posix()}/{mezo_wall.ORIGIN_NAME}")], None
    return [(GOOD, f"служба: {exe.as_posix()} — из нынешних исходников дерева")], exe


def judge_contour_service(mezo_wall, container: Path, exe: Path) -> list:
    """Службу программы контура ищут у себя. Нет её там — откажут только они, поэтому стенд годен."""
    folder = container / ".mezosync" / "scripts"
    if not folder.exists():
        return []
    fix = drop_origin(mezo_wall, folder) or f"python {at(SCRIPTS / 'mezo_wall.py')} build --dest {at(container / '.mezosync' / 'wall')}"
    try:
        with without_container():
            own = Path(mezo_wall.locate(folder / "set-rule.py"))
    except mezo_wall.WallError as e:
        return [(NOTE, f"программы {folder.as_posix()} службы не находят и ответят кодом 69 — {str(e).split(';')[0]} → {fix}")]
    if own.parent.name != exe.parent.name:
        return [(NOTE, f"программы {folder.as_posix()} зовут службу из других исходников, чем дерево: {own.as_posix()} → {fix}")]
    return []


def at(path: Path) -> str:
    """Путь для команды bash."""
    return shlex.quote(path.as_posix())


def programs(folder: Path) -> dict:
    """Программы каталога с подкаталогами → {имя от каталога: текст без различия в окончаниях строк}."""
    return {p.relative_to(folder).as_posix(): p.read_bytes().replace(b"\r\n", b"\n") for p in folder.rglob("*.py")}


def builder_only() -> set:
    """Программы scripts, которых init-group.py в контур не кладёт. Перечень — из него самого: третьей копии здесь нет. Читается одно
    присвоение кортежа; сменится запись — откажет bite-fresh-circuit.py: она сличает перечень с тем, чего init-group.py не положил."""
    nodes = ast.walk(ast.parse((SCRIPTS / "init-group.py").read_text(encoding="utf-8")))
    return next(set(ast.literal_eval(node.value)) for node in nodes
                if isinstance(node, ast.Assign) and any(getattr(name, "id", None) == "BUILDER_ONLY" for name in node.targets))


def copying(source: Path, folder: Path, here: dict, names: list) -> str:
    """Команда bash, после которой названные программы каталога контура — как в дереве. source копируется целиком, с подкаталогами;
    чего в нём нет — поимённо из второго каталога."""
    whole = [f"cp -r {at(source)}/. {at(folder)}"] if not names or any(name in here[source] for name in names) else []
    second = next(place for place in here if place != source)
    return " && ".join(whole + [f"cp {at(second / name)} {at(folder / name)}" for name in names if name not in here[source]])


def about_paths_file(mezo_paths, named) -> str:
    """Что не так с файлом путей, по которому контур не нашёлся."""
    if named.outcome == mezo_paths.LOCAL_NO_FILE:
        return "файла путей нет"
    return f"файл путей {named.file.as_posix()} называет {named.path.as_posix()}, где базы нет" if named.path else named.words


def judge_paths_file(mezo_paths, container: Path) -> list:
    """База в папке выше видна не всем: программа, которой не назван --db, ищет её по файлу путей."""
    for folder in (SCRIPTS, PROTOTYPE):
        script = folder / "set-rule.py"
        put = f"→ {TREE.as_posix()}/vnext/local/paths.json (шаг 3): " + json.dumps({"container": container.as_posix()}, ensure_ascii=False)
        named = mezo_paths.local_path("container", script)
        with without_container():
            try:
                root = Path(mezo_paths.mezo_root(script))
            except SystemExit:
                return [(BAD, f"файл путей: без ключа --db программы {folder.as_posix()} базы не найдут — {about_paths_file(mezo_paths, named)} {put}")]
        if not same_file(str(root), container / ".mezosync"):
            return [(BAD, f"файл путей {named.file.as_posix()} ведёт в другой контур, {root.as_posix()}: программы без ключа --db писали бы туда {put}")]
    return []


def not_a_stand(mezo_paths, container: Path) -> list:
    """Живой ли это контур и сама ли база на своём месте → строка о беде; пусто — стенд. О живом — первым: его базу советовать нельзя."""
    where = container.as_posix()
    mark = next((container / ".mezosync" / ".hook-state").glob("ran-*"), None)
    if mark:
        return [(BAD, f"контур {where} — живой: в нём работают чаты (есть {mark.as_posix()}). Приёмки писали бы в его базу "
                      "→ клон и копия базы — в отдельную папку вне этого контура (шаги 1 и 2)")]
    if container.is_relative_to(TREE):                  # любое слово в ключах приёмки сошло бы за путь дерева
        return [(BAD, f"контур {where} лежит в самом дереве пакета → база — в папке над деревом (шаг 2)")]
    base = container / ".mezosync" / "mezosync.db"
    moved = mezo_paths.astray(base)
    if moved or mezo_paths.is_pointer(base):
        why = moved[1] if moved else "в контуре включён отказ чтения мимо службы, и здесь лежит указатель"
        return [(BAD, f"контур {where}: на месте базы — не та единственная база, какая нужна стенду: {why} → стенд соберите заново в пустой "
                      "папке, база — копией средствами sqlite или свежим контуром (шаг 2)")]
    return []


def judge_contour(mezo_paths) -> tuple[list, Path | None]:
    script = SCRIPTS / "set-rule.py"
    with without_container():
        try:
            container = Path(mezo_paths.container_root(script)).resolve()
        except SystemExit:
            named = mezo_paths.local_path("container", script)
            for folder in (*TREE.parents, *([named.path] if named.path else [])):
                if mezo_paths.astray(folder / ".mezosync" / "mezosync.db"):      # на такой базе поиск обрывается отказом
                    return not_a_stand(mezo_paths, folder), None
            empty = next((p for p in TREE.parents if (p / ".mezosync" / "mezosync.db").is_file()), None)
            why = (f"база {empty.as_posix()}/.mezosync/mezosync.db пуста, 0 байт" if empty
                   else "базы .mezosync/mezosync.db нет ни в одной папке выше дерева")
            return [(BAD, f"контур не найден: {why}; {about_paths_file(mezo_paths, named)} → база (шаг 2) и файл {TREE.as_posix()}/vnext/local/paths.json "
                          '(шаг 3): {"container": "<папка, внутри которой лежит .mezosync/mezosync.db>"}')], None
    wrong = not_a_stand(mezo_paths, container)
    if wrong:
        return wrong, None      # советы о службе и среде назвали бы его базу и каталоги
    out = [(GOOD, f"контур стенда: {container.as_posix()}")] + judge_paths_file(mezo_paths, container)
    if container not in TREE.parents:
        out.append((NOTE, f"дерево лежит не внутри контура: bite-target-selection.py ⑧ ⑪ провалятся и на main → раскладка шага 2"))
    return out + judge_tools(container), container


def judge_tools(container: Path) -> list:
    """Программы каталогов инструментов контура — против программ дерева."""
    out = []
    here = {folder: programs(folder) for folder in (SCRIPTS, PROTOTYPE)}
    first = programs(container / ".mezosync" / "scripts")
    for folder, source in ((container / ".mezosync" / "scripts", SCRIPTS), (container / "vnext-tools", PROTOTYPE)):
        if not folder.exists():
            out.append((NOTE, f"в контуре нет каталога {folder.as_posix()} — приёмки, которые берут из него программы, откажут или провалятся ложно → "
                              + copying(source, folder, here, [])))
            continue
        found = programs(folder)
        same = {name: [own[name] for own in here.values() if name in own] for name in found}
        other = sorted(name for name, text in found.items() if same[name] and text not in same[name])
        # новые программы vnext/prototype обновление кладёт в scripts, а сборщика контура в нём нет
        absent = sorted(set(here[source]) - set(found) - (set(first) if source == PROTOTYPE else builder_only()))
        if other:
            out.append((BAD, f"инструменты {folder.as_posix()} другой версии, чем дерево: {few(other)} → " + copying(source, folder, here, other)))
        if absent:
            out.append((BAD, f"в {folder.as_posix()} нет программ дерева: {few(absent)} → " + copying(source, folder, here, absent)))
    return out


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
    return {Path(p).resolve(): what for p, what in found.items() if os.path.isabs(p)}


def contour_over(folder: Path) -> Path | None:
    return next((p for p in (folder, *folder.parents) if (p / ".mezosync" / "mezosync.db").is_file()), None)


def place_fault(value: str, must_exist: bool, container: Path | None = None) -> str | None:
    """Чем негоден каталог среды; None — годен. Приёмки в нём создают и удаляют, поэтому ничего чужого в нём лежать не должно."""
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
    if folder == folder.parent:
        return f"{value} — корень диска"
    machine = {place: f"{what} этой машины" for place, what in machine_places().items()}
    if folder in machine:
        return f"{value} — {machine[folder]}"
    for place, what in {TREE: "дерево пакета", container: "контур стенда", **machine}.items():
        if place and folder in place.parents:
            return f"{value} — в этой папке лежит {what}"
    if len(value) > LONGEST_PLACE:
        return f"путь длиной {len(value)} знаков, а годятся не длиннее {LONGEST_PLACE}: {value}"
    return None


def same_file(a: str, b: Path) -> bool:
    try:
        return os.path.isabs(a) and os.path.samefile(a, b)
    except OSError:
        return False


def judge_environment(container: Path | None) -> list:
    env, faults, notes = os.environ, [], []
    for name in PLACES:
        fault = place_fault(env.get(name, ""), must_exist=name != "MEZO_STAND_TEST_BIN", container=container)
        if fault:
            faults.append(f"{name}: {fault}")
    if env.get("MEZO_CONTAINER"):
        faults.append(f"MEZO_CONTAINER: задана ({env['MEZO_CONTAINER']}) и уводит программы в названный ею контур")
    if env.get("MEZO_STAND_MAX_AGE_H") != "0":
        faults.append(f"MEZO_STAND_MAX_AGE_H: {env.get('MEZO_STAND_MAX_AGE_H') or 'не задана'}, а нужен 0 — иначе прогон убирает чужие каталоги по сроку")
    for name in OTHER_PACK:
        value = env.get(name)
        if value and not same_file(value, TREE):
            faults.append(f"{name}: задана ({value}) и уводит приёмки в другое дерево пакета")
    tested = env.get("MEZO_SCRIPTS_ROOT", "")
    if not any(same_file(tested, folder) for folder in (SCRIPTS, PROTOTYPE)):
        faults.append(f"MEZO_SCRIPTS_ROOT: {tested or 'не задана'}, а испытываются {SCRIPTS.as_posix()}")
    base = container / ".mezosync" / "mezosync.db" if container else None
    live = env.get("MEZO_LIVE_DB")
    if live and base and not same_file(live, base):
        faults.append(f"MEZO_LIVE_DB: {live} — не база контура стенда {base.as_posix()}")
    elif not live:
        notes.append((NOTE, "среда: MEZO_LIVE_DB не задана — приёмки, которым нужна база, откажут кодом 2"))
    if not faults:
        return [(GOOD, f"среда: шесть мест — вне контуров, {env['TEMP']}")] + notes
    return [(BAD, f"среда: {fault}") for fault in faults] + notes


def ready_environment(container: Path | None) -> tuple[str, str | None]:
    """Готовая команда bash, которая ставит среду шага 4 целиком, → (последние строки вывода, почему команды нет)."""
    if container is None:
        return "Готовая команда среды появится, когда найдётся годный контур.", None
    folder = Path(f"{container.as_posix()}-t")
    fault = place_fault(folder.as_posix(), must_exist=False) or place_fault(f"{folder.as_posix()}/bin", must_exist=False)
    if fault:
        return "", f"готовой команды среды нет: {fault} → стенд — в короткую папку вне контуров"
    place = shlex.quote(folder.as_posix())
    names = " ".join(f"{name}={place}" for name in PLACES[:-1])
    base = f"{container.as_posix()}/.mezosync/mezosync.db"
    return (f"Среда одной командой, для bash; потом повторите проверку в той же оболочке:\n"
            f"unset MEZO_CONTAINER {' '.join(OTHER_PACK)}; mkdir -p {place} && export {names} MEZO_STAND_TEST_BIN={place}/bin "
            f"MEZO_STAND_MAX_AGE_H=0 MEZO_SCRIPTS_ROOT={shlex.quote(SCRIPTS.as_posix())} MEZO_LIVE_DB={shlex.quote(base)}"), None


def judge_stand() -> tuple[bool, Path | None, Path | None]:
    """Суд о стенде с печатью → (годен, контур, служба)."""
    sys.path.insert(0, str(SCRIPTS))
    import mezo_paths
    import mezo_wall
    lines = judge_tree()
    service_lines, exe = judge_service(mezo_wall)
    contour_lines, container = judge_contour(mezo_paths)
    environment = judge_environment(container)
    lines += service_lines + contour_lines + (judge_contour_service(mezo_wall, container, exe) if container and exe else []) + environment
    last, no_command = ready_environment(container) if any(mark == BAD for mark, _words in environment) else ("", None)
    lines += [(BAD, no_command)] if no_command else []
    for mark, words in lines:
        print(f"{mark} {words}")
    bad = sum(mark == BAD for mark, _words in lines)
    print(f"СТЕНД НЕГОДЕН: строк с {BAD} — {bad}; приёмки не гоняйте, их провал был бы о стенде" if bad else "СТЕНД ГОДЕН")
    if last:
        print(last)
    return not bad, container, exe


# ── Нарочная поломка приёмщика ──

class NotProven(Exception):
    """Поломку испытать нельзя или нечем; текст — причина."""


def find_bite(words: list) -> str:
    """Приёмка из --run → её путь от корня дерева."""
    if not words:
        raise NotProven("--run пуст: назовите приёмку")
    name = words[0]
    folders = ("",) if "/" in name else ("vnext/prototype", "scripts", "vnext/tools", "vnext/service/acceptance")
    places = [(TREE / folder / name).resolve() for folder in folders]       # как бы имя ни было написано: гнать её будут из копии
    found = [place.relative_to(TREE).as_posix() for place in places if place.is_file() and TREE in place.parents]
    if len(found) != 1:
        raise NotProven(f"приёмки «{name}» в дереве нет" if not found else f"«{name}» — это и {' и '.join(found)}: назовите путь")
    return found.pop()


def checked(result: subprocess.CompletedProcess, what: str) -> None:
    """Вызов git не удался — NotProven с его словами."""
    if result.returncode != 0:
        raise NotProven(f"{what}: {said(result)}")


def edited_files(patch: Path) -> list:
    """Файлы, названные в правке; не ложится на дерево — NotProven."""
    checked(tree_git("apply", "--check", str(patch)), "правка на дерево не ложится")
    return [row.split("\t")[2] for row in tree_git("apply", "--numstat", "-z", str(patch)).stdout.split("\0") if row.count("\t") == 2]


def really_changed(copy: Path, files: list, bite: str) -> list:
    """Из названных в правке — файлы, где сменились не только окончания строк: git с другой настройкой core.autocrlf кладёт в правку
    и нетронутые файлы. Негодная для пробы правка — NotProven."""
    def content(path: Path) -> bytes | None:
        return path.read_bytes().replace(b"\r\n", b"\n") if path.exists() else None

    files = [name for name in files if content(TREE / name) != content(copy / name)]
    if not files:
        raise NotProven("правка ничего не меняет, кроме окончаний строк")
    if bite in files:
        raise NotProven(f"правка меняет саму приёмку {bite}: о ветке такой провал ничего не скажет")
    service = [f for f in files if f.startswith(SERVICE_SOURCES)]
    if service:
        raise NotProven(f"правка меняет исходники службы ({few(service)}): копии нужна своя сборка, а программа её не делает")
    return files


def copy_tree(target: Path, container: Path, exe: Path) -> None:
    """Полная копия дерева: клон со ссылками на ветки сервера и его адресом, сборка службы, файл путей."""
    crlf, not_made = "true" if checked_out_with_crlf() else "false", "копия дерева не сделана"
    checked(git("clone", "--no-hardlinks", "-c", f"core.autocrlf={crlf}", str(TREE), str(target)), not_made)
    checked(git("fetch", str(TREE), "+refs/remotes/*:refs/remotes/*", cwd=target), not_made)
    origin = git("remote", "get-url", "origin")
    address = ("set-url", "origin", origin.stdout.strip()) if origin.returncode == 0 else ("remove", "origin")
    checked(git("remote", *address, cwd=target), not_made)
    shutil.copytree(exe.parent, target / exe.parent.relative_to(TREE))
    (target / "vnext" / "local").mkdir()
    (target / "vnext" / "local" / "paths.json").write_text(json.dumps({"container": container.as_posix()}))


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def literal_spans(text: str) -> list:
    """Где в тексте на Python стоит содержимое строковых литералов — без кавычек, приставки и полей {…} f-строки, там код →
    [(начало, конец)]; не разбирается — пусто."""
    starts = [0]
    for line in text.split("\n"):
        starts.append(starts[-1] + len(line) + 1)
    spans, opened = [], []             # opened — начатые f-строки: [откуда идёт текст, сколько скобок поля открыто]
    f_start, f_end = ([getattr(tokenize, kind + side, None) for kind in ("FSTRING_", "TSTRING_")] for side in ("START", "END"))
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            begin, end = starts[token.start[0] - 1] + token.start[1], starts[token.end[0] - 1] + token.end[1]
            if token.type == tokenize.STRING:
                spans.append((begin + re.search("[\"']", token.string).start() + 1, end - 1))
            elif token.type in f_start:
                opened.append([end, 0])
            elif token.type in f_end:
                spans.append((opened.pop()[0], begin))
            elif opened and token.type == tokenize.OP and token.string == "{":
                if not opened[-1][1]:
                    spans.append((opened[-1][0], begin))
                opened[-1][1] += 1
            elif opened and token.type == tokenize.OP and token.string == "}":
                opened[-1] = [end, opened[-1][1] - 1]
    except (tokenize.TokenError, SyntaxError, IndexError):
        return []
    return spans


def is_expected_text(value: str, text: str, spans: list) -> bool:
    """Стоит ли строка в файле только внутри строковых литералов: тогда это текст, который приёмка ждёт, а не образец кода."""
    places = [found.start() for found in re.finditer(f"(?={re.escape(value)})", text)]
    return bool(places) and all(any(a <= at and at + len(value) <= b for a, b in spans) for at in places)


def touched_samples(texts: list, bite: str) -> dict:
    """Строки приёмок, которые стояли в изменённых файлах, а число их вхождений поменялось. texts — [(файл, до, после)], bite — испытуемая приёмка.
    → {приёмка: [(строка приёмки, файл, было, стало, образец ли кода, начало строки)]}."""
    found = {}
    spans = {name: literal_spans(before) if name.endswith(".py") else [] for name, before, _after in texts}
    bites = {path for folder in (PROTOTYPE, SCRIPTS, TREE / "vnext" / "tools") for path in folder.glob("bite-*.py")}
    for path in bites | {TREE / bite}:
        source = read_text(path)
        try:
            nodes = list(ast.walk(ast.parse(source or "")))
        except SyntaxError:
            nodes = []
        for node in nodes:
            value = node.value if isinstance(node, ast.Constant) else None
            if isinstance(value, bytes):
                value = value.decode("utf-8", errors="replace")
            if not isinstance(value, str) or len(value) < SHORTEST_SAMPLE:
                continue
            value = value.replace("\r\n", "\n")         # тексты файлов прочитаны без CRLF
            for name, before, after in texts:
                was, now = before.count(value), after.count(value)
                if was and was != now:
                    code = not is_expected_text(value, before, spans[name])
                    found.setdefault(path.relative_to(TREE).as_posix(), []).append((node.lineno, name, was, now, code, value[:60]))
    return found


def sample_words(rows: list) -> str:
    return few(f"строка {line}: в {name} было {was}, стало {now} — {value!r}" for line, name, was, now, _code, value in rows)


def run_bite(copy: Path, bite: str, keys: list, container: Path, log: Path) -> tuple[int, str]:
    """Приёмка на копии; пути дерева в ключах и в MEZO_* ведут в копию. → (код, вывод)."""
    def moved(value: str) -> str:
        key, equals, path = value.partition("=")
        # «=» после имени ключа, а не в имени папки: «--tool=a/../gp» и целиком — путь дерева, а ключ пропал бы
        inner = moved(path) if equals and key == Path(key).name else path
        if inner != path:
            return f"{key}={inner}"
        place = (container / value).resolve()          # короткое имя Windows ведёт туда же
        return str(copy / place.relative_to(TREE)) if TREE in (place, *place.parents) else value

    env = {k: moved(v) if k.startswith("MEZO_") else v for k, v in os.environ.items()}
    env["PYTHONDONTWRITEBYTECODE"] = "1"         # иначе правка той же длины в ту же секунду исполнилась бы прежней
    done = subprocess.run([sys.executable, "-u", "-X", "utf8", str(copy / bite), *map(moved, keys)], cwd=container, env=env,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = done.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
    log.write_text(text, encoding="utf-8")
    return done.returncode, text


def outcome(code: int, text: str) -> tuple[str, int]:
    """Исход приёмки словами общего набора — passed · partial (принята, часть случаев не проверена) · refused · dead — и сколько случаев
    она сама назвала непроверенными."""
    spec = importlib.util.spec_from_file_location("bite_all_for_stand", PROTOTYPE / "bite-all.py")
    bite_all = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bite_all)
    return bite_all.outside_ci_outcome(code, text)[0], bite_all.own_skip_number(text)


def fell_itself(bite: str, text: str) -> bool:
    """Упала ли сама приёмка: трассировка без отступа — или группа исключений, — первый её шаг — файл приёмки."""
    steps = re.findall(r'[^ ] ?Traceback \(most recent call last\):\n[ |]+File "([^"]+)", line \d+, in <module>',
                       "\n" + re.sub(r"\x1b\[[\d;]*m", "", text))
    return any(Path(step).name == Path(bite).name for step in steps)


def plain_line(line: str) -> str:
    """Строка вывода без того, что меняется от прогона к прогону: имён временных папок, часов, длительностей, номеров процессов."""
    line = re.sub(r"([-_.]|tmp)(?=[a-z_]*\d)[a-z0-9_]{8}(?![a-z0-9_])", r"\1*", line)
    line = re.sub(r"(\d{4}-\d\d-\d\d[ T]|\d\d\.\d\d(\.\d{4})? )?(?<![\d:])\d{1,2}:\d\d(:\d\d)?(\.\d+)?(?![\d:])|\d{4}-?\d\d-?\d\d-\d{6}", "*", line)
    line = re.sub(r"\d+([.,]\d+)?(e-?\d+)?\s?(мс|с(?!\s+(\w|«|--))|сек(унд\w*)?|мин(ут\w*)?|ч|ms|s)\b", "*", line)
    return re.sub(r"(?i)(pid|(?<!код )процесса?|номер потомка)[\s:=]*\d+", "pid *", line)


def failed_cases(before: str, after: str) -> list:
    """Случаи, проваленные с правкой: строка со знаком провала, какой без правки не было, и строки с отступом под ней. Итог приёмки — не случай."""
    known, lines, out = {plain_line(line) for line in before.splitlines()}, after.splitlines(), []
    depths = [len(line) - len(line.lstrip()) for line in lines]
    for i, line in enumerate(lines):
        if FAILED_LINE.search(line) and not NOT_FAILED.search(line) and plain_line(line) not in known:
            end = next((k for k in range(i + 1, len(lines)) if depths[k] <= depths[i] and lines[k].strip()), len(lines))
            out.append("\n".join(lines[i:end]))
    return out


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


def try_break(patch: Path, run: str, container: Path, exe: Path) -> int:
    """Поломка приёмщика на полной копии → код исхода; испытать нельзя — NotProven."""
    outputs = {when: patch.with_suffix(f".{when}.txt") for when in ("before", "after")}
    for path in outputs.values():
        path.unlink(missing_ok=True)             # вывод прежней пробы этой же правки читался бы как нынешний, и при отказе тоже
    if not patch.exists():
        raise NotProven(f"файла правки {patch.as_posix()} нет")
    if not patch.read_bytes():
        raise NotProven(f"файл правки {patch.as_posix()} пуст: поломки в дереве не было → внесите её и снимите в файл заново")
    try:
        words = shlex.split(run.replace("\\", "/"))
    except ValueError as e:
        raise NotProven(f"--run не разбирается на слова: {e}") from e
    bite, keys = find_bite(words), words[1:]
    changed, untracked = changes_over_commit()
    if changed or untracked:
        raise NotProven(f"в дереве есть правки сверх commit ({few(changed + untracked)}): копия их не возьмёт")
    files = edited_files(patch)
    import mezo_stand
    home = Path(tempfile.mkdtemp(prefix="check-stand-", dir=TREE.parent))
    try:
        copy = home / TREE.name
        print(f"Копия дерева: {copy.as_posix()}")
        copy_tree(copy, container, exe)
        checked(git("apply", str(patch), cwd=copy), "правка на копию не ложится")
        files = really_changed(copy, files, bite)
        texts = [(name, read_text(TREE / name) or "", read_text(copy / name) or "") for name in files]
        touched = touched_samples(texts, bite)
        others = sorted(name for name, rows in touched.items() if name != bite and any(row[4] for row in rows))
        if others:
            print(f"{NOTE} правка задевает и образцы других приёмок — на такой копии они откажутся мерить: {few(others)}")
        own = [row for row in touched.get(bite, []) if row[4]]
        if own:
            raise NotProven(f"правка задела образцы поломок самой приёмки, и та отказалась бы мерить: {sample_words(own)} "
                            "→ оставьте эти строки как есть, а поломку поставьте новыми строками рядом")
        code_after, after = run_bite(copy, bite, keys, container, outputs["after"])
        print(f"   с правкой:  код {code_after} · {outputs['after'].as_posix()}")
        outcome_after, skipped_after = outcome(code_after, after)
        if outcome_after not in ("passed", "partial") and code_after != 1:
            for line in [line for line in after.splitlines() if line.strip()][:SHOWN_LINES]:
                print(f"   с правкой:  {line[:300]}")
            touched_text = touched.get(bite)
            raise NotProven(f"с правкой приёмка не судила (код {code_after})" + (f"; её строки, задетые правкой: {sample_words(touched_text)}"
                            if touched_text else "") + ". Без правки её не гоняли; отказ может быть и не от правки — запустите приёмку на дереве без неё")
        checked(git("apply", "-R", str(patch), cwd=copy), "правка с копии не снимается")
        code_before, before = run_bite(copy, bite, keys, container, outputs["before"])
        print(f"   без правки: код {code_before} · {outputs['before'].as_posix()}")
        outcome_before, skipped_before = outcome(code_before, before)
        if outcome_before not in ("passed", "partial"):
            raise NotProven(f"и без правки приёмка не прошла (код {code_before}) — сперва разберите этот провал")
    finally:
        mezo_stand.remove_tree(home)
    rows = differences(before, after)
    print(f"Строк разошлось {len(rows)}" + (f", показано {SHOWN_LINES}" if len(rows) > SHOWN_LINES else ""))
    for edited, line in rows[:SHOWN_LINES]:
        print(f"   {'с правкой: ' if edited else 'без правки:'} {line[:300]}")
    if outcome_after in ("passed", "partial") and (skipped_after > skipped_before or (outcome_before, outcome_after) == ("passed", "partial")):
        raise NotProven(f"с правкой приёмка принята, но без проверки осталось случаев {skipped_after or 'больше'}, а без правки — {skipped_before}: "
                        "заметила бы она поломку в них — неизвестно")
    if outcome_after in ("passed", "partial"):
        if "live_scripts" in read_text(TREE / bite).lower():
            print(f"{NOTE} приёмка ищет программы и в каталогах контура (live_scripts): возьми она испытуемую оттуда, правка до неё не дошла бы → "
                  "посмотрите в её выводе, откуда испытуемая")
        print(f"ИТОГ: НЕ ЗАМЕТИЛА — приёмка {bite} прошла и с правкой")
        return 1
    if fell_itself(bite, after):
        raise NotProven("с правкой упала сама приёмка (трассировка в её выводе), а не случай")
    fell = failed_cases(before, after)
    if not fell:
        raise NotProven("с правкой код 1, но среди разошедшихся строк нет ни одной о провалившемся случае")
    not_set = next((case for case in fell if OWN_BREAK.search(case)), None)
    if not_set:         # и строки рядом с ней могут быть о том же: итог приёмка печатает своими словами
        raise NotProven(f"с правкой код 1, но приёмка не поставила свою нарочную поломку, и её провалы ничего не доказывают: {not_set.strip()[:200]}")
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
    not_done = "ИТОГ: НЕ ДОКАЗАНО" if args.patch else "СТЕНД НЕ ПРОВЕРЕН"
    try:
        good, container, exe = judge_stand()
        if not args.patch:
            return 0 if good else 2
        if not good:
            raise NotProven("стенд негоден")
        return try_break(Path(args.patch).resolve(), args.run, container, exe)
    except NotProven as why:
        print(f"{not_done} — {why}")
    except Exception as e:  # noqa: BLE001 — код 1 значил бы «не заметила», а это сбой самой программы
        traceback.print_exc()
        print(f"{not_done} — сбой самой программы: {type(e).__name__}: {e}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
