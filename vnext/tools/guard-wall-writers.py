#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""guard-wall-writers — проверка по тексту: кто в пакете пишет в таблицы rules, owner_words и improve_*, а мимо службы —
и в таблицы записок и карточек, назван поимённо.

    python vnext/tools/guard-wall-writers.py                       # рабочее дерево пакета
    python vnext/tools/guard-wall-writers.py --root <каталог>      # другой корень пакета (приёмка гоняет копию)

ПРЕДМЕТ. На таблицах rules и owner_words стоит отказ записи мимо службы (mezo_wall.py, шаг 20261203-wall-write-guard.py):
писать в них вправе служба и поимённо названные писатели. Новый файл с SQL-записью в эти таблицы, не названный в перечне,
получил бы отказ «no such function» только при первом настоящем запуске в контуре с включённым отказом — далеко от причины.
Эта проверка ловит его по тексту, до запуска.
Три таблицы событий контура (improve_classes, improve_events, improve_class_log, шаг 20261212-improve-events.py) и
таблицу мер improve_measures (шаг 20261213-improve-measures.py) пишет только тело improve службы пакета; отказа записи мимо
службы на них нет, поэтому прямая SQL-запись в них из файла .py ловится только здесь — по тому же перечню.

Записки и карточки (messages, messages_archive, messages_history, backlog, backlog_events) пишет служба; рабочая программа
scripts/*.py, которая пишет в них сама, обязана быть названным исключением — видом «мимо службы». Приёмки (bite-*.py) и
помощник стендов mezo_stand.py не судятся: их десятки, и пишут они в подставные базы.

ЧТО СУДИТСЯ (дерево пакета: rules, schema, scripts, templates, tests, vnext; без wall-build, bin, obj, local, __pycache__, .git):
  (1) файл .py со строкой-SQL записи в rules, owner_words, таблицу событий improve_* или improve_measures (INSERT [OR …] INTO · REPLACE INTO ·
      UPDATE · DELETE FROM, имя таблицы буквами) обязан стоять в перечне vnext/tools/wall-writers.txt — строка «путь · вид»; виды: «стенд» (приёмка сеет в
      подставную базу), «писатель перечня» (зовёт mezo_wall.register_writer), «память» (пишет в базу в памяти),
      «перенос» (пишет в ЧУЖУЮ базу по просьбе её владельца), «мимо службы» (рабочая программа пишет записки или карточки
      сама; про остальные таблицы этот вид ничего не разрешает). Файл вне перечня — находка. Строка перечня без такого файла или
      без такой записи в нём — тоже находка: перечень не должен отставать. Смотрятся строковые константы кода; комментарии и
      докстроки — нет (в них об этих записях только рассказывают);
  (2) места, где имя таблицы приходит из переменной, текстовый поиск не видит: они вписаны в перечень поимённо со словом
      «имя таблицы из переменной»; проверка сверяет, что названный файл существует;
  (3) имя функции gordi_wall_writes_only и вызов register_writer( встречаются (в файлах .py и .cs) только в названных местах:
      mezo_wall.py и двойник, три писателя перечня, шаг включения, guard-wall.py, mezo_stand.py и двойник, приёмки отказа, исходники
      службы; вне них — находка;
  (4) у «писателя перечня» в файле обязан быть вызов register_writer(; у вида «стенд» — не обязан. Набор имён «писателей перечня»
      обязан совпадать с mezo_wall.SANCTIONED_WRITERS.

ГРАНИЦА, названная вслух: судятся только файлы .py (и .cs для имени функции). Файлы .sql (rules/universal.sql и доменные) в rules
пишут не они, а сборщики через executescript: scripts/init-group.py — ДО включения отказа (шаг 7ж сборки — последнее действие) и
vnext/prototype/init-group-vnext.py, который отказ не включает вовсе. Оба названы в перечне видом «посев из .sql до включения
отказа». Дерево — и tests/: прямая правка rules в тесте тоже названа.

КОД ВЫХОДА. 0 — находок нет · 1 — есть находки · 2 — проверить не удалось (нет перечня, дерева, файл не разобран) — словами,
чего именно. Итог — ПЕРВОЙ и ПОСЛЕДНЕЙ строкой вывода.
"""
import argparse
import ast
import importlib.util
import io
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIST_NAME = "wall-writers.txt"
SKIP_DIRS = {"wall-build", "bin", "obj", "local", "__pycache__", ".git"}
TOP_DIRS = ("rules", "schema", "scripts", "templates", "tests", "vnext")
SEED_KIND = "посев из .sql до включения отказа"
VAR_KIND = "имя таблицы из переменной"
FEED_KIND = "мимо службы"
KINDS = ("стенд", "писатель перечня", "память", "перенос", FEED_KIND, VAR_KIND, SEED_KIND)
NO_TEXT_KINDS = (VAR_KIND, SEED_KIND)         # у этих видов SQL-записи в тексте файла нет: проверка требует только, чтобы файл был
FN_NAME = "gordi_wall_writes_only"
REGISTER_CALL = "register_writer("


def write_re(*tables):
    """SQL-запись в одну из таблиц; имя таблицы буквами, не часть более длинного имени (rules_fts, pack_rules)."""
    return re.compile(
        r"""(?:\bINSERT\s+(?:OR\s+\w+\s+)?INTO|\bREPLACE\s+INTO|\bUPDATE|\bDELETE\s+FROM)\s+["`\[]?(?:main\.)?"""
        rf"""(?:{"|".join(tables)})\b(?!_)""",
        re.IGNORECASE)


WRITE_RE = write_re("rules", "owner_words", "improve_classes", "improve_events", "improve_class_log", "improve_measures")
FEED_RE = write_re("messages", "messages_archive", "messages_history", "backlog", "backlog_events")
# места, где допустимы имя функции отказа и вызов register_writer( (шаблоны путей от корня пакета, / как разделитель)
FN_ALLOWED = (
    "scripts/mezo_wall.py", "vnext/prototype/mezo_wall.py",
    "scripts/remove-rows.py", "vnext/prototype/fix-relative-invocations.py", "scripts/migrations/20260904-rule-skill-delivery.py",
    "scripts/migrations/20261203-wall-write-guard.py", "scripts/guard-wall.py",
    "scripts/mezo_stand.py", "vnext/prototype/mezo_stand.py",
    "vnext/prototype/bite-wall-guard.py", "vnext/prototype/bite-wall-install.py", "vnext/prototype/bite-wall-writers.py",
    "vnext/tools/guard-wall-writers.py",
    "vnext/service/GordiWall/*.cs",
)


def say(line):
    print(line)


def tree_files(root, suffixes):
    for top in TOP_DIRS:
        base = root / top
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_file() and p.suffix in suffixes and not (set(p.relative_to(root).parts) & SKIP_DIRS):
                yield p


def rel(root, p):
    return p.relative_to(root).as_posix()


def code_strings(text):
    """Строковые константы кода без докстрок: (текст, номер строки). Разбор — ast; f-строка идёт кусками."""
    tree = ast.parse(text)
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
                    and isinstance(body[0].value.value, str):
                docs.add(id(body[0].value))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            yield node.value, node.lineno


def read_list(path):
    """[(путь, вид, номер строки)] из перечня; строки «# …» и пустые пропускаются. Разделитель — « · »."""
    items = []
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [x.strip() for x in line.split("·")]
        if len(parts) != 2 or parts[1] not in KINDS:
            raise ValueError(f"{path.name}:{n}: строка не «путь · вид» или вид не из списка {KINDS}: {raw!r}")
        items.append((parts[0], parts[1], n))
    return items


def writes_in(path, pattern=WRITE_RE):
    """Есть ли в файле .py строка-SQL записи: по умолчанию — в rules, owner_words или таблицу событий. Не разобрался — ValueError."""
    try:
        for text, _line in code_strings(path.read_text(encoding="utf-8")):
            if pattern.search(text):
                return True
    except (SyntaxError, UnicodeDecodeError) as e:
        raise ValueError(f"{path.as_posix()}: файл не разобран ({e.__class__.__name__})") from e
    return False


def feed_writers(root):
    """Рабочие программы scripts/*.py, которые пишут записки или карточки сами."""
    return {rel(root, p) for p in sorted((root / "scripts").glob("*.py"))
            if not p.name.startswith("bite-") and p.name != "mezo_stand.py" and writes_in(p, FEED_RE)}


def allowed_fn_place(relpath):
    from fnmatch import fnmatchcase
    return any(fnmatchcase(relpath, pat) for pat in FN_ALLOWED)


def sanctioned_names(root):
    """Ключи mezo_wall.SANCTIONED_WRITERS из mezo_wall.py пакета (None — модуля или перечня нет)."""
    path = root / "scripts" / "mezo_wall.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("mezo_wall_for_writers_guard", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    names = getattr(mod, "SANCTIONED_WRITERS", None)
    return set(names) if names is not None else None


def judge(root, list_path):
    """(находки, замечания). Исключение ValueError — проверить не удалось (код 2)."""
    findings = []
    items = read_list(list_path)
    listed = {}
    for relpath, kind, n in items:
        if relpath in listed and listed[relpath][0] != kind \
                and not ({FEED_KIND, *NO_TEXT_KINDS} & {kind, listed[relpath][0]}):
            findings.append(f"{LIST_NAME}:{n}: файл {relpath} назван в перечне с двумя разными видами")
        listed.setdefault(relpath, (kind, n))
    # (1) файлы с записью ↔ перечень
    writing = {}
    for p in tree_files(root, {".py"}):
        if writes_in(p):
            writing[rel(root, p)] = p
    kinds_of = {}
    for relpath, kind, _n in items:
        kinds_of.setdefault(relpath, set()).add(kind)
    for relpath in sorted(writing):
        real_kinds = kinds_of.get(relpath, set()) - {FEED_KIND, *NO_TEXT_KINDS}
        if not real_kinds:
            findings.append(f"файл с SQL-записью в rules, owner_words или таблицу событий improve_* вне перечня: {relpath} — впиши его в {LIST_NAME} с видом "
                            f"(стенд · писатель перечня · память · перенос) или перенеси запись в службу")
    feed = feed_writers(root)
    for relpath in sorted(feed):
        if FEED_KIND not in kinds_of.get(relpath, set()):
            findings.append(f"рабочая программа пишет записки или карточки мимо службы, а в перечне её нет: {relpath} — перенеси "
                            f"запись в службу или впиши файл в {LIST_NAME} с видом «{FEED_KIND}» и причиной строкой выше")
    for relpath, kind, n in items:
        path = root / relpath
        if kind in NO_TEXT_KINDS:
            if not path.is_file():
                findings.append(f"{LIST_NAME}:{n}: «{kind}» названо у файла, которого нет: {relpath}")
            continue
        if not path.is_file():
            findings.append(f"{LIST_NAME}:{n}: строка перечня без файла: {relpath} ({kind})")
        elif kind == FEED_KIND:
            if relpath not in feed and VAR_KIND not in kinds_of[relpath]:
                findings.append(f"{LIST_NAME}:{n}: в файле {relpath} нет SQL-записи в таблицы записок и карточек, а перечень "
                                f"называет его ({kind}) — перечень отстал")
        elif relpath not in writing and not (kinds_of.get(relpath, set()) & set(NO_TEXT_KINDS)):
            findings.append(f"{LIST_NAME}:{n}: в файле {relpath} нет SQL-записи в rules, owner_words или таблицу событий, а перечень называет его "
                            f"({kind}) — перечень отстал")
    # (3) имя функции и вызов register_writer(
    for p in tree_files(root, {".py", ".cs"}):
        relpath = rel(root, p)
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError as e:
            raise ValueError(f"{relpath}: файл не читается как UTF-8") from e
        if (FN_NAME in text or REGISTER_CALL in text) and not allowed_fn_place(relpath):
            what = FN_NAME if FN_NAME in text else REGISTER_CALL
            findings.append(f"«{what}» вне названных мест: {relpath}")
    # (4) писатель перечня зовёт register_writer(
    writers = {relpath for relpath, kind, _n in items if kind == "писатель перечня"}
    for relpath in sorted(writers):
        path = root / relpath
        if path.is_file() and REGISTER_CALL not in path.read_text(encoding="utf-8"):
            findings.append(f"писатель перечня {relpath} не зовёт mezo_wall.register_writer( — после включения отказа его запись откажет")
    names = sanctioned_names(root)
    if names is None:
        findings.append("в scripts/mezo_wall.py нет SANCTIONED_WRITERS — сверить писателей перечня не с чем")
    else:
        by_name = {Path(x).name for x in writers}
        if by_name != names:
            findings.append(f"писатели перечня и mezo_wall.SANCTIONED_WRITERS расходятся: только в {LIST_NAME} — "
                            f"{sorted(by_name - names) or 'нет'}; только в SANCTIONED_WRITERS — {sorted(names - by_name) or 'нет'}")
    return findings, len(set(writing) | feed), len(items)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Проверка по тексту: писатели в rules, owner_words и таблицы событий, а мимо службы — "
                                             "и в таблицы записок и карточек, названы в перечне wall-writers.txt",
                                 epilog="Код выхода: 0 — находок нет; 1 — есть находки; 2 — проверить не удалось.")
    ap.add_argument("--root", default=str(HERE.parent.parent), help="корень пакета (по умолчанию — каталог выше vnext/tools)")
    ap.add_argument("--list", dest="list_path", default=None, help=f"перечень (по умолчанию — {LIST_NAME} рядом с этой проверкой)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    root = Path(a.root).resolve()
    list_path = Path(a.list_path) if a.list_path else (root / "vnext" / "tools" / LIST_NAME)
    if not list_path.is_file():
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет перечня {list_path.as_posix()} — судить нечем")
        return 2
    if not (root / "scripts").is_dir():
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {root.as_posix()} нет каталога scripts — это не корень пакета")
        return 2
    try:
        findings, n_files, n_items = judge(root, list_path)
    except ValueError as e:
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}")
        return 2
    except (OSError, ImportError, AttributeError) as e:
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e.__class__.__name__}: {e}")
        return 2
    summary = (f"✅ писатели в rules, owner_words, таблицы событий, записок и карточек названы: файлов с записью {n_files}, строк перечня {n_items}, "
               f"находок нет" if not findings
               else f"🔴 писатели в rules, owner_words, таблицы событий, записок и карточек: находок {len(findings)} (файлов с записью {n_files}, "
                    f"строк перечня {n_items})")
    say(summary)
    for f in findings:
        say(f"   · {f}")
    say(summary)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
