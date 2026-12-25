#!/usr/bin/env python
# SURFACES: template-docs
# -*- coding: utf-8 -*-
r"""ПРОВЕРКА: публичный образец не несёт путей ОДНОЙ КОНКРЕТНОЙ МАШИНЫ.

Повод — карточка #208. Образец раздают наружу; читающий его человек сидит на своей машине,
и строка `C:\guts\.atlas\...` для него не путь, а чужая раскладка диска. Хуже того, механизм
с таким путём внутри у него просто не работает: он ищет каталог, которого нет.

⚖️ ТРИ РОЛИ ОДНОЙ И ТОЙ ЖЕ СТРОКИ — их нельзя судить одинаково:
  🔴 в КОДЕ (строковый литерал, по которому механизм ходит) — механизм у чужого мёртв;
  🔴 в ИСПОЛНИМОМ ПРИМЕРЕ (строка-команда в шапке модуля или функции, в блоке команд
     дока) — читающий скопирует и получит отказ, а решит, что сломан механизм;
  🟡 в КОММЕНТАРИИ И ПРОЗЕ (прочие строки шапки тоже) — там путь чаще всего ПРЕДМЕТ УРОКА
     («вот на этом пути сломалось»), и стирать его значит стирать причину решения.
     Называем, но не красим.

⛔ Заполнители не трогаем: `<ваш контейнер>`, `C:\path\to\...`, `…` — они уже обезличены,
   и требовать от них чистоты значит требовать переписать верный текст ради нуля в замере.

ИСКЛЮЧЕНИЯ — ПОИМЁННО, В ДАННЫХ. Есть места, где путь машины и есть предмет: данные приёмки,
словарь имён. Они записаны в `vnext/prototype/machine-paths-allowed.tsv` ОСМАТРИВАЕМОГО дерева
(в пакете — рядом с этим файлом): файл, образец строки, причина. Из дерева, а не от места
проверки: установленная в контур копия судит пакет по его же перечню.
  · строка перечня снимает ОДНУ строку файла; образец подошёл к нескольким — не снята ни одна;
  · строка без причины — перечень не принят, код 2: исключение без довода неотличимо от забытого;
  · снятое печатается поимённо, образец без попадания — предупреждением.

Коды выхода: 0 — живых путей нет · 1 — есть · 2 — мерить нечем (нет дерева, перечень не разобран).

Зовут так (пример намеренно без пути одной машины — им же и меряемся):
    python <КОНТУР>/vnext-tools/guard-machine-paths.py            # образец
    python <КОНТУР>/vnext-tools/guard-machine-paths.py --root .   # любое дерево
"""
from __future__ import annotations

import argparse
import ast
import functools
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402 — пути машины выводятся, не впечатаны (#153)

# Абсолютный путь Windows или POSIX. Граница слева обязательна: без неё образец ловит
# «http://localhost» и «try:\n» — совпадения, к дискам отношения не имеющие.
MACHINE_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])(?:[A-Za-z]:[\\/]|/(?:home|Users)/)[^\s\"'`)\]]*")

# Уже обезличенное — не находка. Заполнитель честнее пустоты и его трогать нельзя.
PLACEHOLDER_RE = re.compile(r"<[^>]+>|\.\.\.|…|path[\\/]to|ВАШ|PATH_TO|%\w+%|\$\w+|\{\w*\}",
                            re.IGNORECASE)

def this_machine_roots() -> list[str]:
    r"""Каталоги, существующие ИМЕННО ЗДЕСЬ. Выводятся, а не впечатываются.

    ⚖️ Почему не «любой абсолютный путь»: в образце законно живут ПРИДУМАННЫЕ примеры
    вида `C:\projects\app\.mezosync` — они никуда не ведут и никого не обманывают, это
    форма вызова. Долг — путь, ведущий в МОЙ диск: он выглядит рабочим и у чужого
    человека молча не работает. Отличает их не вид строки, а происхождение.
    """
    roots = []
    for p in (mezo_paths.container_root(), mezo_paths.template_root(), Path.home()):
        roots.append(str(p))
        if p.parent != p:
            roots.append(str(p.parent))       # соседний контур на том же диске
    return sorted({k.replace("/", "\\").rstrip("\\").lower() for k in roots},
                  key=len, reverse=True)


ROOTS = this_machine_roots()


# Верхний каталог пути: диск и первый каталог; у домашних (Users, home) — ещё имя пользователя.
PATH_HEAD_RE = re.compile(r"^(?:([A-Za-z]:)[\\/]+((?:users)[\\/]+)?([^\\/]+)|/(home|Users)/+([^/]+))",
                          re.IGNORECASE)
# Каталоги, которые есть на ЛЮБОЙ машине Windows: путь в них — не раскладка одной машины
# (SYSTEMROOT в окружении стенда и подобное), и красить его значило бы обвинять верный текст.
SYSTEM_HEADS = {"windows", "program files", "program files (x86)", "programdata", "users",
                "users\\public", "users\\default", "users\\all users"}


@functools.lru_cache(maxsize=None)
def head_exists(head: str) -> bool:
    return Path(head).is_dir()


def path_head(piece: str) -> str | None:
    """Верхний каталог пути — диск и первый каталог (у домашних — и имя пользователя).
    None — не путь диска либо системный каталог, общий для всех машин."""
    m = PATH_HEAD_RE.match(piece.rstrip(".,;:»"))
    if not m:
        return None
    if not m.group(1):
        return f"/{m.group(4)}/{m.group(5)}"
    tail = re.sub(r"[\\/]+", r"\\", (m.group(2) or "") + m.group(3))
    if tail.lower() in SYSTEM_HEADS:
        return None
    return m.group(1) + "\\" + tail


# 🪤 Карточка #731 (замер PROTO, записка #6102). Прежде путь вёл на эту машину, только если
#    начинался с одного из ROOTS, а ROOTS выводятся из места, где лежит сама проверка: копия из
#    выгрузки в черновой папке находила образцом себя, и путь в настоящий каталог образца читался
#    придуманным — на одном дереве 13 живых против 20 у копии в образце. Существует ли каталог —
#    свойство машины, а не места проверки: второе условие ниже.
# 🪤 Там же: в исходнике Python путь пишется удвоенными слешами ("X:\\dir\\sub"), и сравнение
#    с корнем без сведения разделителей не узнавало его ни из какого места. Сводим.
def leads_to_this_machine(piece: str) -> bool:
    """Путь начинается с одного из корней этой машины (разделители сведены) либо его верхний
    каталог здесь существует."""
    norm = re.sub(r"[\\/]+", r"\\", piece).lower()
    if any(norm.startswith(k) for k in ROOTS):
        return True
    head = path_head(piece)
    return head is not None and head_exists(head)


WATCHED_SUFFIXES = {".py", ".md", ".sql", ".json", ".ps1", ".sh", ".yml", ".yaml",
           ".paths", ".txt", ".cfg", ".ini", ".toml", ".cs", ".csproj"}
# Файлы без расширения в имени (точка в начале — не расширение): в обходе диска их берём по имени.
WATCHED_NAMES = {".gitattributes", ".gitignore"}
# obj — каталог порождений сборки .NET (sourcelink, dgspec): их пишет компилятор, а не человек,
# и пути машины в них есть всегда. Каталог bin не пропускаем: имя двусмысленное.
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "obj"}
# В git-режиме белого списка нет — есть чёрный: бинарное не читаем, ОСТАЛЬНОЕ судим всё.
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".db", ".sqlite", ".pyc", ".exe",
            ".dll", ".zip", ".gz", ".7z", ".woff", ".woff2", ".ttf", ".pdf", ".bak"}
# Файл-КОНФИГ: путь в нём не проза и не пример — его ИСПОЛНЯЕТ механизм. Любая находка красная.
# .csproj — тоже конфиг: путь в нём (HintPath и подобное) исполняет сборка.
CONFIG_SUFFIXES = {".paths", ".cfg", ".ini", ".toml", ".json", ".yml", ".yaml", ".csproj"}


def inside_git_tree(root: Path) -> bool:
    """Лежит ли root в рабочем дереве git — в самом корне или глубже, в подкаталоге."""
    if (root / ".git").exists():
        return True
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0 and r.stdout.strip() == "true"


def files_to_judge(root: Path):
    """Что судим — и почему двумя ветвями (карточка #248: область у́же предмета).

    В git-репозитории судим ровно ПУБЛИКУЕМОЕ (`git ls-files`): local.paths и прочее
    из .gitignore наружу не уезжает и долгом образца НЕ является — прежний обход по
    диску обвинял законный локальный файл. И наоборот: файл ЛЮБОГО расширения,
    попавший в git, судится — белый список расширений пропускал `.paths` молча,
    и попади он в git, никто бы не узнал.
    Git-режим включается и когда --root — подкаталог дерева git (карточка по замеру двух
    приёмщиков: на подкаталоге клона обход по белому списку видел 5 файлов из 14).
    `git ls-files` из подкаталога отдаёт пути относительно него и только файлы под ним.
    Вне git (--root на живое дерево или копию без git) — прежний обход по белому списку."""
    note = "обход диска по белому списку расширений"
    if inside_git_tree(root):
        try:
            out = subprocess.run(["git", "-C", str(root), "ls-files"],
                                 capture_output=True, text=True, encoding="utf-8",
                                 timeout=60, check=True).stdout
            files = [root / f for f in out.splitlines()
                     if (root / f).is_file() and (root / f).suffix.lower() not in BINARY_SUFFIXES]
            if out.strip():
                return files, "публикуемое: git ls-files минус бинарные"
            # Каталог в дереве git, но ни один файл под ним не отслеживается: пустой перечень
            # прочитался бы как «чисто». Предупреждаем и судим обходом диска.
            print("⚠️ под --root нет ни одного отслеживаемого файла — перехожу к обходу диска")
            note = "обход диска по белому списку расширений: отслеживаемых файлов под --root нет"
        except (OSError, subprocess.SubprocessError) as e:
            print(f"⚠️ git ls-files не удался ({e}) — сужаюсь до обхода по расширениям")
    # Части пути судим ОТНОСИТЕЛЬНО root: каталог с именем из SKIP_DIRS выше root
    # (например, root сам лежит внутри obj или venv) читать не мешает.
    files = [p for p in sorted(root.rglob("*"))
             if p.is_file() and (p.suffix.lower() in WATCHED_SUFFIXES or p.name in WATCHED_NAMES)
             and not any(part in SKIP_DIRS for part in p.relative_to(root).parts)]
    return files, note


def code_lines(src: str) -> tuple[set[int], set[int]]:
    """(в коде, в docstring) — номера строк внутри строкового литерала.

    Комментарии в разбор не попадают вовсе: их номеров здесь не будет, и это ровно
    то различение, которое нужно. Файл, который не разбирается, судим как прозу —
    молча объявить его чистым было бы хуже.

    🪤 Карточка #732. Прежде docstring считался кодом целиком: на выгрузке 7395076 из 13 путей
    с удвоенными слешами 9 были прозой шапки — уроком, а не механизмом. Docstring — шапка
    модуля, класса или функции: её читают, а не исполняют, и судить её надо как текст .md —
    строка-команда в ней находка, прочее проза.
    """
    try:
        # Разбор чужих исходников печатает предупреждения про escape-последовательности
        # в ИХ строках. Читающий припишет их этой проверке и пойдёт искать несуществующий
        # дефект — глушим ЧУЖОЙ шум, свой остаётся.
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(src)
    except SyntaxError:
        return set(), set()
    doc_ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) \
                and node.body and isinstance(node.body[0], ast.Expr) \
                and isinstance(node.body[0].value, ast.Constant) \
                and isinstance(node.body[0].value.value, str):
            doc_ids.add(id(node.body[0].value))
    in_code: set[int] = set()
    in_doc: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            end = getattr(node, "end_lineno", node.lineno) or node.lineno
            (in_doc if id(node) in doc_ids else in_code).update(range(node.lineno, end + 1))
    return in_code, in_doc


# Начало исполнимой строки: то, что читающий скопирует и запустит. Перед командой может
# стоять окружение «ИМЯ=значение» — так звали memory-history-fold.py (карточка #732), и без
# этого строка-команда читалась прозой. Имя запускающего — с номером версии или окна
# (python3, python3.13, pythonw), а вызов PowerShell — через «& путь»: без них шапка с такой
# командой читалась прозой, хотя до карточки #732 судилась как код (замечание PROTO, записка #6120).
COMMAND_RE = re.compile(r"^\s*[$>]?\s*(?:[A-Za-z_]\w*=\S*\s+)*"
                        r"(?:&\s*\S|(?:python[\dw.]*|py|dotnet|npm|node|git|cd|powershell|pwsh|sh|bash"
                        r"|sqlite3|terraform|gcloud|docker)\b)")


def example_lines(src: str) -> set[int]:
    r"""Номера строк, которые читающий СКОПИРУЕТ И ЗАПУСТИТ.

    🪤 Не всякая строка в блоке — команда. Первая редакция красила блок целиком и
    обвинила таблицу замера («этот файл ЕСТЬ, этого НЕТ») — там путь и есть предмет
    записи, а исполнять его никто не собирается. Судим по началу строки: команда
    начинается с имени того, чем её запускают.
    """
    inside = False
    examples: set[int] = set()
    for i, line in enumerate(src.splitlines(), 1):
        if line.lstrip().startswith("```"):
            inside = not inside
            continue
        if inside and COMMAND_RE.match(line):
            examples.add(i)
    return examples


def cs_code_text(src: str) -> list[str]:
    """Строки исходника C#, в которых КОММЕНТАРИИ заменены пробелами, остальное — как есть.

    Число строк то же, что у src.splitlines(). Сканер по состояниям: код · `//` · `/* */` ·
    обычная строка с экранированием · дословная `@"…"` с удвоенной кавычкой · сырая `\"\"\"…\"\"\"` ·
    символ. Префиксы `$` и `@` — часть строки. `//` внутри строки комментария не начинает.
    Если файл кончился внутри строки или блочного комментария — не падаем, а судим его
    как код целиком: громче, а не тише."""
    out: list[str] = []
    i, n = 0, len(src)

    def blank(text: str) -> str:
        return "".join(c if c in "\r\n" else " " for c in text)

    while i < n:
        c = src[i]
        if src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(blank(src[i:j]))
            i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            if j < 0:
                return src.splitlines()
            out.append(blank(src[i:j + 2]))
            i = j + 2
        elif c == '"':
            if src.startswith('"""', i):
                q = len(src[i:]) - len(src[i:].lstrip('"'))
                j = src.find('"' * q, i + q)
                if j < 0:
                    return src.splitlines()
                end = j + q
            else:
                verbatim = i > 0 and "@" in src[max(0, i - 2):i] and src[i - 1] in "@$"
                j = i + 1
                while True:
                    if j >= n or (not verbatim and src[j] == "\n"):
                        return src.splitlines()
                    if not verbatim and src[j] == "\\":
                        j += 2
                    elif verbatim and src.startswith('""', j):
                        j += 2
                    elif src[j] == '"':
                        break
                    else:
                        j += 1
                end = j + 1
            out.append(src[i:end])
            i = end
        elif c == "'":
            j = i + 1
            if j < n and src[j] == "\\":
                j += 2
            else:
                j += 1
            while j < n and src[j] not in "'\n":
                j += 1
            end = j + 1 if j < n and src[j] == "'" else i + 1
            out.append(src[i:end])
            i = end
        else:
            out.append(c)
            i += 1
    return "".join(out).splitlines()


def judge_file(path: Path):
    """(красные, жёлтые) — списки (строка, номер, текст, почему)."""
    src = path.read_text(encoding="utf-8", errors="ignore")
    cs_code = cs_code_text(src) if path.suffix.lower() == ".cs" else []
    code, docs = code_lines(src) if path.suffix == ".py" else (set(), set())
    examples = example_lines(src) if path.suffix == ".md" else set()
    reds, yellows = [], []
    for n, line in enumerate(src.splitlines(), 1):
        for m in MACHINE_PATH_RE.finditer(line):
            # Закрывающий тег XML (`…x.dll</HintPath>`) прилипает к пути и читался заполнителем
            # `<…>`: путь в .csproj молча считался обезличенным. Отрезаем всё с `</`.
            piece = m.group(0).split("</", 1)[0]
            if PLACEHOLDER_RE.search(piece) or not leads_to_this_machine(piece):
                continue
            if path.suffix.lower() in CONFIG_SUFFIXES:
                reds.append((n, line.strip()[:120],
                                "рабочий конфиг: путь исполняет механизм, не читатель"))
            elif path.suffix.lower() == ".cs" and n <= len(cs_code) and any(
                    not PLACEHOLDER_RE.search(q.group(0)) and leads_to_this_machine(q.group(0))
                    for q in MACHINE_PATH_RE.finditer(cs_code[n - 1])):
                reds.append((n, line.strip()[:120], "в коде C#: у чужого служба не заработает"))
            elif path.suffix == ".py" and n in code:
                reds.append((n, line.strip()[:120], "в коде: у чужого механизм мёртв"))
            elif path.suffix == ".py" and n in docs and COMMAND_RE.match(line):
                reds.append((n, line.strip()[:120],
                                "исполнимый пример в docstring: скопируют и получат отказ"))
            elif path.suffix == ".md" and n in examples:
                reds.append((n, line.strip()[:120],
                                "исполнимый пример: скопируют и получат отказ"))
            else:
                yellows.append((n, line.strip()[:120], "проза или комментарий — чаще урок"))
            break
    return reds, yellows


ALLOWED_FILE = "vnext/prototype/machine-paths-allowed.tsv"
ALLOWED_FIELDS = ("файл", "образец строки", "причина")


class AllowedListError(Exception):
    """Перечень исключений не разобран: судить по нему нельзя."""


def load_allowed(path: Path) -> list[tuple[str, ...]]:
    """Строки перечня: (файл, образец строки, причина). Все три поля обязательны."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise AllowedListError(f"{path} не прочитан: {e}") from e
    entries = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        fields = [f.strip() for f in line.split("\t")]
        absent = [name for name, value in zip(ALLOWED_FIELDS, fields + [""] * 3) if not value]
        if absent:
            raise AllowedListError(f"{path}, строка {n}: не названо — {', '.join(absent)}")
        if len(fields) > len(ALLOWED_FIELDS):
            raise AllowedListError(f"{path}, строка {n}: полей {len(fields)}, а нужно три через "
                                   f"табуляцию — {', '.join(ALLOWED_FIELDS)}")
        entries.append(tuple(fields))
    return entries


def apply_allowed(reds, allowed, root: Path):
    """(остались находками, сняты перечнем, замечания к самому перечню).

    Число строк, подошедших образцу, считается по всему файлу, а не по находкам: находки зависят
    от каталогов этой машины, а годность перечня — нет."""
    excused, notes = {}, []
    for rel, sample, reason in allowed:
        path = root / rel
        if not path.is_file():
            notes.append(f"{rel}: файла в дереве нет — строка перечня устарела")
            continue
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        hits = [n for n, line in enumerate(lines, 1) if sample in line]
        if len(hits) == 1:
            excused[path, hits[0]] = reason
        elif hits:
            notes.append(f"{rel}: образец «{sample}» подошёл к строкам {', '.join(map(str, hits))} — "
                         "не снята ни одна, уточни образец")
        else:
            notes.append(f"{rel}: образец «{sample}» не встретился — строка перечня устарела")
    kept = [x for x in reds if (x[0], x[1]) not in excused]
    removed = [(p, n, excused[p, n]) for p, n, *_ in reds if (p, n) in excused]
    return kept, removed, notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", help="дерево, которое смотрим (по умолчанию — публичный образец)")
    ap.add_argument("--verbose", action="store_true", help="показывать целиком и предупреждения")
    a = ap.parse_args()

    root = Path(a.root).resolve() if a.root else mezo_paths.template_root()
    if not root.is_dir():
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: смотреть нечего — {root}")
        return 2
    allowed_path = root / ALLOWED_FILE
    try:
        allowed = load_allowed(allowed_path) if allowed_path.is_file() else []
    except AllowedListError as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: перечень исключений не принят — {e}")
        return 2

    files, source_note = files_to_judge(root)
    all_reds, all_yellows = [], []
    for p in files:
        reds_here, yellows_here = judge_file(p)
        all_reds += [(p, *x) for x in reds_here]
        all_yellows += [(p, *x) for x in yellows_here]
    all_reds, removed, notes = apply_allowed(all_reds, allowed, root)

    print("=" * 84)
    print(f"ПУТИ ОДНОЙ МАШИНЫ В ОБРАЗЦЕ — смотрено: {root}")
    print(f"  файлов {len(files)} ({source_note}) · 🔴 живых {len(all_reds)} "
          f"· 🟡 в прозе {len(all_yellows)}")
    print(f"  снято поимённо {len(removed)} — перечень {ALLOWED_FILE}, строк {len(allowed)}"
          if allowed_path.is_file() else f"  перечня исключений в дереве нет ({ALLOWED_FILE})")
    print("=" * 84)

    for p, n, reason in removed:
        print(f"➖ {p.relative_to(root)}:{n}  (снято перечнем: {reason})")
    for note in notes:
        print(f"⚠️ перечень исключений · {note}")
    for p, n, text, reason in all_reds:
        print(f"🔴 {p.relative_to(root)}:{n}  ({reason})")
        print(f"     {text}")
    if all_yellows:
        shown = all_yellows if a.verbose else all_yellows[:5]
        for p, n, text, reason in shown:
            print(f"🟡 {p.relative_to(root)}:{n}  ({reason})")
        more = len(all_yellows) - len(shown)
        if more:
            print(f"   …ещё {more} в прозе — смотреть с --verbose")

    print("-" * 84)
    if all_reds:
        print(f"⛔ ЖИВЫХ ПУТЕЙ ОДНОЙ МАШИНЫ: {len(all_reds)} — у чужого человека это "
              "не заработает, и он решит, что сломан механизм.")
    else:
        print("✅ живых путей одной машины нет.")
    if all_yellows:
        print(f"🟡 В прозе и комментариях: {len(all_yellows)}. Это НЕ долг сам по себе — "
              "в уроке путь и есть предмет. Разбирать поимённо, а не гуртом.")
    return 1 if all_reds else 0


if __name__ == "__main__":
    sys.exit(main())
