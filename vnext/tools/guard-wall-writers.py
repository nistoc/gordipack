#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""guard-wall-writers — проверка по тексту: кто в пакете пишет мимо службы в таблицы, которые пишет только она, назван поимённо.

    python vnext/tools/guard-wall-writers.py                       # рабочее дерево пакета
    python vnext/tools/guard-wall-writers.py --root <каталог>      # другой корень пакета (приёмка гоняет копию)

ПРЕДМЕТ. На таблицах из mezo_wall.GUARD_TABLES стоит отказ записи мимо службы (шаг 20261203-wall-write-guard.py): писать в них вправе
служба и писатели из mezo_wall.SANCTIONED_WRITERS, каждый — в свои таблицы. Новый файл с SQL-записью в них получил бы отказ только при
первом настоящем запуске в контуре с включённым отказом — далеко от причины. Эта проверка ловит его по тексту, до запуска.
Таблицы из mezo_wall.SERVICE_ONLY_TABLES (события и меры improve_*, навыки ролей и другие) пишет только служба, а отказа на них нет —
прямая запись в них ловится только здесь.

ЧТО СУДИТСЯ (дерево пакета: rules, schema, scripts, templates, tests, vnext; без wall-build, bin, obj, local, __pycache__, .git):
  (1) файл .py со строкой-SQL записи (INSERT [OR …] INTO · REPLACE INTO · UPDATE · DELETE FROM, имя таблицы буквами) обязан стоять в
      перечне vnext/tools/wall-writers.txt — строка «путь · вид». В таблицы rules, owner_words и improve_* судятся все файлы; в
      остальные таблицы обоих перечней — только программы: приёмки (bite-*.py), их помощник mezo_stand.py и каталоги tests и acceptance
      пишут в подставные базы, их десятки. Файл вне перечня — находка; строка перечня без файла или без записи в нём — тоже: перечень
      не должен отставать. Смотрятся строковые константы кода; комментарии и описания (docstring) — нет;
  (2) места, где имя таблицы приходит из переменной, поиск по тексту не видит: они вписаны поимённо видом «имя таблицы из переменной»;
  (3) имя функции gordi_wall_writes_only и вызов register_writer( встречаются (в файлах .py и .cs) только у писателей перечня и в
      местах из FN_ALLOWED; вне их — находка;
  (4) у «писателя перечня» есть вызов register_writer(, имена таких писателей совпадают с mezo_wall.SANCTIONED_WRITERS, а таблицы под
      отказом, в которые он пишет по тексту, ему там разрешены;
  (5) манифест контура (таблица meta) и журнал схемы (schema_migrations) пишут не через службу, поэтому здесь названа каждая
      программа, а у пишущей сведения о версиях — и каждый ключ (MANIFEST_PROGRAMS). Ключ в ней может прийти из переменной, поэтому
      запись стоит только в функции, которая сверяет ключ со списком MANIFEST_KEYS своей программы, а список — тот же, что здесь.
      Судятся программы, которые получает контур (scripts, vnext/prototype); шаги схемы (scripts/migrations) и прототипы — нет.

ГРАНИЦА: судятся только .py (и .cs для имени функции). Файлы .sql (rules/universal.sql и доменные) в rules пишут не они, а сборщики
через executescript, до включения отказа; оба сборщика названы видом «посев из .sql до включения отказа».

КОД ВЫХОДА. 0 — находок нет · 1 — есть находки · 2 — проверить не удалось (нет перечня, дерева, списков в mezo_wall.py, файл не
разобран) — словами, чего именно. Итог — ПЕРВОЙ и ПОСЛЕДНЕЙ строкой вывода.
"""
import argparse
import ast
import importlib.util
import re
import sys
from fnmatch import fnmatchcase
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIST_NAME = "wall-writers.txt"
SKIP_DIRS = {"wall-build", "bin", "obj", "local", "__pycache__", ".git"}
TOP_DIRS = ("rules", "schema", "scripts", "templates", "tests", "vnext")
WRITER_KIND = "писатель перечня"
VAR_KIND = "имя таблицы из переменной"
SEED_KIND = "посев из .sql до включения отказа"
KINDS = ("стенд", WRITER_KIND, "до включения отказа", "прототип", "память", "перенос", VAR_KIND, SEED_KIND)
NO_TEXT_KINDS = {VAR_KIND, SEED_KIND}         # у этих видов SQL-записи в тексте файла нет: проверка требует только, чтобы файл был
JUDGED_EVERYWHERE = ("rules", "owner_words", "improve_classes", "improve_events", "improve_class_log", "improve_measures")
FN_NAME = "gordi_wall_writes_only"
REGISTER_CALL = "register_writer("
# манифест: программа → ключи meta, которые ей можно писать
MANIFEST_PROGRAMS = {
    "scripts/update-tools.py": ("template_commit", "template_source", "template_recorded_at", "template_files_sha",
                                "template_closure", "template_previous", "wall_digest"),
    "scripts/init-group.py": ("group_name", "template_source", "template_commit", "template_copied_at", "template_files_sha",
                              "pack_rule_sets", "wall_digest"),
    "scripts/rules-from-pack.py": ("pack_rules_base", "pack_rules_skipped"),
}
# пишут в meta не о версиях: программа → её ключ
META_OTHER = {"scripts/clean-words.py": "words_clean — ответ владельца о чистке слов", "scripts/md-phase.py": "md_phase — фаза перехода",
              "vnext/prototype/migrate-live.py": "schema_version — разовый перенос старой базы, у которой журнала схемы нет"}
JOURNAL_PROGRAMS = ("scripts/schema_journal.py", "scripts/init-group.py", "vnext/prototype/migrate-live.py")
KEYS_NAME = "MANIFEST_KEYS"
# места, где имя функции отказа и вызов register_writer( допустимы, кроме самих писателей (шаблоны путей от корня пакета)
FN_ALLOWED = (
    "scripts/mezo_wall.py", "vnext/prototype/mezo_wall.py",
    "scripts/migrations/20261203-wall-write-guard.py", "scripts/guard-wall.py",
    "scripts/mezo_stand.py", "vnext/prototype/mezo_stand.py",
    "vnext/prototype/bite-wall-guard.py", "vnext/prototype/bite-wall-install.py", "vnext/prototype/bite-wall-writers.py",
    "vnext/tools/guard-wall-writers.py",
    "vnext/service/GordiWall/*.cs",
)


def write_re(tables):
    """SQL-запись в одну из таблиц; имя таблицы буквами, не часть более длинного имени (rules_fts, pack_rules)."""
    return re.compile(
        r"""(?:\bINSERT\s+(?:OR\s+\w+\s+)?INTO|\bREPLACE\s+INTO|\bUPDATE(?:\s+OR\s+\w+)?|\bDELETE\s+FROM)\s+["`\[]?(?:main\.)?"""
        rf"""({"|".join(tables)})\b(?!_)""",
        re.IGNORECASE)


def rel(root, p):
    return p.relative_to(root).as_posix()


def tree_files(root, suffixes):
    for top in TOP_DIRS:
        for p in sorted((root / top).rglob("*")):
            if p.is_file() and p.suffix in suffixes and not (set(p.relative_to(root).parts) & SKIP_DIRS):
                yield p


def is_program(relpath):
    """Рабочая программа, а не приёмка, помощник стендов или набор тестов."""
    parts = Path(relpath).parts
    return not (parts[-1].startswith("bite-") or parts[-1] == "mezo_stand.py" or {"tests", "acceptance"} & set(parts[:-1]))


def code_strings(tree):
    """Строковые константы кода без описаний (docstring); f-строка идёт кусками."""
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def written_tables(path, pattern):
    """Таблицы из образца, в которые файл .py пишет по тексту. Не разобрался — ValueError."""
    try:
        texts = code_strings(ast.parse(path.read_text(encoding="utf-8")))
    except (SyntaxError, UnicodeDecodeError) as e:
        raise ValueError(f"{path.as_posix()}: файл не разобран ({e.__class__.__name__})") from e
    return {m.group(1).lower() for text in texts for m in pattern.finditer(text)}


def declared_keys(tree):
    """MANIFEST_KEYS программы кортежем строк; имя внутри списка раскрывается по константам модуля. None — списка нет или в нём
    есть то, что по тексту не раскрыть."""
    constants = {n.targets[0].id: n.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
    value = constants.get(KEYS_NAME)
    keys = [constants.get(e.id) if isinstance(e, ast.Name) else e for e in getattr(value, "elts", [None])]
    return tuple(k.value for k in keys) if all(isinstance(k, ast.Constant) for k in keys) else None


def judge_manifest(root, prototypes):
    """(5): находки о программах, которые пишут в meta и schema_migrations."""
    findings = []
    meta, journal = write_re(("meta",)), write_re(("schema_migrations",))
    for p in tree_files(root, {".py"}):
        relpath = rel(root, p)
        if not is_program(relpath) or not relpath.startswith(("scripts/", "vnext/prototype/")) \
                or relpath.startswith("scripts/migrations/") or relpath in prototypes:
            continue
        if written_tables(p, journal) and relpath not in JOURNAL_PROGRAMS:
            findings.append(f"{relpath} пишет в журнал схемы schema_migrations: строку шага пишет schema_journal.py")
        if not written_tables(p, meta) or relpath in META_OTHER:
            continue
        if relpath not in MANIFEST_PROGRAMS:
            findings.append(f"{relpath} пишет в meta, а среди писателей манифеста его нет: назови программу и её ключи в {Path(__file__).name}")
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"))
        keys = declared_keys(tree)
        if set(keys or ()) != set(MANIFEST_PROGRAMS[relpath]):
            findings.append(f"{relpath}: ключи {KEYS_NAME} — {', '.join(sorted(keys)) if keys else 'списка нет'}, а разрешены "
                            f"{', '.join(sorted(MANIFEST_PROGRAMS[relpath]))}")
        checked = [f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)
                   and any(isinstance(n, ast.Name) and n.id == KEYS_NAME for n in ast.walk(f))]
        inside = {id(n) for f in checked for n in ast.walk(f)}
        loose = [n.lineno for n in ast.walk(tree)
                 if isinstance(n, ast.Constant) and isinstance(n.value, str) and meta.search(n.value) and id(n) not in inside]
        if loose:
            findings.append(f"{relpath}: запись в meta без сверки с {KEYS_NAME}, строки {', '.join(map(str, loose))}")
    return findings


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


def wall_lists(root):
    """(таблицы под отказом, таблицы только службы без отказа, перечень писателей) из mezo_wall.py судимого дерева."""
    path = root / "scripts" / "mezo_wall.py"
    if not path.is_file():
        raise ValueError(f"нет {path.as_posix()} — таблицы под отказом и перечень писателей взять неоткуда")
    spec = importlib.util.spec_from_file_location("mezo_wall_for_writers_guard", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return tuple(mod.GUARD_TABLES), tuple(mod.SERVICE_ONLY_TABLES), dict(mod.SANCTIONED_WRITERS)


def judge(root, list_path):
    """(находки, файлов с записью, строк перечня). ValueError — проверить не удалось (код 2)."""
    findings = []
    items = read_list(list_path)
    refused, service_only, sanctioned = wall_lists(root)
    everywhere, programs = write_re(JUDGED_EVERYWHERE), write_re(refused + service_only)
    kinds_of = {}
    for relpath, kind, _n in items:
        kinds_of.setdefault(relpath, set()).add(kind)
    # (1) файлы с записью ↔ перечень
    writing = {}
    for p in tree_files(root, {".py"}):
        relpath = rel(root, p)
        tables = written_tables(p, everywhere)
        if is_program(relpath):
            tables |= written_tables(p, programs)
        if tables:
            writing[relpath] = tables
    for relpath, tables in sorted(writing.items()):
        if not kinds_of.get(relpath, set()) - NO_TEXT_KINDS:
            findings.append(f"{relpath} пишет мимо службы в {', '.join(sorted(tables))}, а в перечне его нет: перенеси запись в службу "
                            f"или впиши файл в {LIST_NAME} с видом ({' · '.join(k for k in KINDS if k not in NO_TEXT_KINDS)})")
    for relpath, kinds in sorted(kinds_of.items()):
        if len(kinds - NO_TEXT_KINDS) > 1:
            findings.append(f"файл {relpath} назван в перечне с разными видами: {', '.join(sorted(kinds - NO_TEXT_KINDS))}")
    for relpath, kind, n in items:
        if not (root / relpath).is_file():
            findings.append(f"{LIST_NAME}:{n}: строка перечня без файла: {relpath} ({kind})")
        elif relpath not in writing and not kinds_of[relpath] & NO_TEXT_KINDS:
            findings.append(f"{LIST_NAME}:{n}: в файле {relpath} судимой записи нет, а перечень называет его ({kind}) — перечень отстал")
    # (3) имя функции и вызов register_writer(
    writers = {relpath for relpath, kinds in kinds_of.items() if WRITER_KIND in kinds}
    for p in tree_files(root, {".py", ".cs"}):
        relpath = rel(root, p)
        text = p.read_text(encoding="utf-8")
        if (FN_NAME in text or REGISTER_CALL in text) and relpath not in writers \
                and not any(fnmatchcase(relpath, place) for place in FN_ALLOWED):
            findings.append(f"«{FN_NAME if FN_NAME in text else REGISTER_CALL}» вне названных мест: {relpath}")
    # (4) писатели перечня ↔ SANCTIONED_WRITERS
    for relpath in sorted(writers):
        path = root / relpath
        if not path.is_file():
            continue
        if REGISTER_CALL not in path.read_text(encoding="utf-8"):
            findings.append(f"писатель перечня {relpath} не зовёт mezo_wall.register_writer( — после включения отказа его запись откажет")
        foreign = writing.get(relpath, set()) & set(refused) - set(sanctioned.get(path.name, refused))
        if foreign:
            findings.append(f"писатель перечня {relpath} пишет в {', '.join(sorted(foreign))}, а в SANCTIONED_WRITERS эта таблица ему "
                            f"не разрешена — запись откажет")
    by_name = {Path(x).name for x in writers}
    if by_name != set(sanctioned):
        findings.append(f"писатели перечня и mezo_wall.SANCTIONED_WRITERS расходятся: только в {LIST_NAME} — "
                        f"{sorted(by_name - set(sanctioned)) or 'нет'}; только в SANCTIONED_WRITERS — {sorted(set(sanctioned) - by_name) or 'нет'}")
    findings += judge_manifest(root, {relpath for relpath, kinds in kinds_of.items() if "прототип" in kinds})
    return findings, len(writing), len(items)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Проверка по тексту: файлы, пишущие мимо службы в таблицы, которые пишет только она, "
                                             "названы в перечне wall-writers.txt",
                                 epilog="Код выхода: 0 — находок нет; 1 — есть находки; 2 — проверить не удалось.")
    ap.add_argument("--root", default=str(HERE.parent.parent), help="корень пакета (по умолчанию — каталог выше vnext/tools)")
    ap.add_argument("--list", dest="list_path", default=None, help=f"перечень (по умолчанию — {LIST_NAME} рядом с этой проверкой)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    root = Path(a.root).resolve()
    list_path = Path(a.list_path) if a.list_path else (root / "vnext" / "tools" / LIST_NAME)
    if not list_path.is_file():
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет перечня {list_path.as_posix()} — судить нечем")
        return 2
    try:
        findings, n_files, n_items = judge(root, list_path)
    except (ValueError, OSError, ImportError, AttributeError) as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e.__class__.__name__}: {e}")
        return 2
    counts = f"файлов с записью {n_files}, строк перечня {n_items}"
    summary = (f"🔴 писатели мимо службы: находок {len(findings)} ({counts})" if findings
               else f"✅ писатели мимо службы названы: {counts}, находок нет")
    print(summary)
    for f in findings:
        print(f"   · {f}")
    print(summary)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
