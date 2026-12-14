#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""guard-break-anchors — проверка по тексту: образец каждой нарочной поломки стоит в испытуемом файле ровно один раз.

    python vnext/tools/guard-break-anchors.py                   # дерево пакета (корень — каталог выше vnext/tools)
    python vnext/tools/guard-break-anchors.py --pack <корень>   # другое дерево (приёмка гоняет подделку)
    python vnext/tools/guard-break-anchors.py --table <файл>    # другой перечень
    python vnext/tools/guard-break-anchors.py --list            # распечатать состояния приёмок поимённо

ПРЕДМЕТ. Нарочная поломка приёмки находит место вставки по образцу — дословному куску кода испытуемого файла. Правка
файла меняет кусок: поломка перестаёт вкладываться, а приёмка без поломок проходит — снаружи всё выглядит исправным.
Проверка ловит это по тексту: приёмки НЕ запускаются и НЕ импортируются, исходник читается разбором (ast). Только чтение.

ЧТО ЧИТАЕТСЯ (закрытый набор правил; сомнительное решает перечень, а не догадка в коде)
  Признаки «у приёмки vnext/prototype/bite-*.py есть нарочные поломки» — SIGNS, их три: строка «--break» в исходнике ·
  присваивание уровня модуля с именем, содержащим BREAK или MUTANT · функция с именем на patch, break_, apply_break,
  mutat, broken, anchored.
  Реестр — присваивание уровня модуля с именем, содержащим BREAK или MUTANT, чьё значение вычисляется как литерал
  (строки, склейка «+», имена-константы модуля, кортежи, списки, словари; множество — набор случаев). Запись — значение
  словаря или элемент списка; реестр, который сам имеет форму записи, — одна запись. Образец в записи:
    Ч1 вложенный список, где КАЖДЫЙ элемент — пара строк «образец, замена»: пары одной поломки кладутся по порядку на
       копию текста, каждая считается в УЖЕ правленом тексте (так их кладёт сама приёмка);
    Ч2 запись-пара «образец, замена» (допустим третий элемент — набор случаев);
    Ч3 строка сразу за строкой-именем файла: «файл, образец[, замена…]»; за именем файла может стоять список пар (Ч1).
       Имя файла может нести приставку места «слово:» (service:Body.cs) — файлом считается часть за ней;
    Ч4 список, где КАЖДЫЙ элемент — тройка строк «файл, образец, замена» (запись сама или вложенный список): тройки
       одного файла кладутся на его копию по порядку, как пары Ч1.
  Запись из одних None и набора случаев — поломка без образца по объявлению. ЛЮБАЯ другая запись, из которой не
  прочитан ни один образец, — непрочитанная и входит в счёт: третьего состояния нет, молча запись не проходит. Новая
  форма записи поэтому даёт отказ по счёту «не-прочитано=», пока её не научатся читать или не объявят числом.
  Реестр, который не реестр поломок (карта «поломка → случаи», имя выбранной поломки), снимается полем «мимо=»:
  названное не читается, а всякий НОВЫЙ реестр приёмки читается сам. Невычислимый реестр, который ссылается только
  на другие реестры, — вспомогательный: образцов не несёт.
  Файл образца — имя из записи, иначе поле «файл=» строки перечня (путей несколько — образец обязан встретиться ровно
  один раз во всех них вместе). Имя разрешается: путь из перечня · scripts/<имя> (приёмка берёт копию scripts) ·
  единственный файл пакета с таким именем · иначе отказ «уточни путь в перечне». CRLF → LF перед счётом.

ПЕРЕЧЕНЬ vnext/tools/break-anchors.tsv (табуляция; «#» — комментарий). Строка состояния у приёмки ровно одна:
  check  приёмка [файл=путь[,путь]] [мимо=ИМЯ,…] [не-прочитано=N] — образцы сверяет эта проверка;
  ci     приёмка причина — образцы всех поломок сверяет сам прогон приёмки без ключа, и она стоит в ci.yml;
  skip   приёмка причина — не покрыта (функции, лямбды, иная форма записи);
  rotten приёмка поломка до ГГГГ-ММ-ДД причина — образец устарел, ещё не починен (только у check). Срок в прошлом
         проверку не роняет: строка печатается со словами «СРОК ВЫШЕЛ» и входит в итог отдельным числом.
ОТКАЗ (код 1; строка называет приёмку, поломку и файл): образец найден не ровно один раз без строки rotten · образец
пустой · приёмка с признаками вне перечня · две строки состояния · перечень называет приёмку, файл, реестр или поломку,
которых нет · у check ноль образцов или непрочитанных не столько, сколько «не-прочитано=» (по умолчанию 0) · skip у
читаемой · ci у приёмки не из строк run: ci.yml · имя файла в нескольких местах без уточнения · rotten снова находится,
без срока или не у приёмки в check · перечня нет, строк check ноль, образцов ноль. Код 2 — нет каталога пакета.
ГРАНИЦА, названная вслух: судятся приёмки vnext/prototype/bite-*.py; приёмки в scripts/ и vnext/tools/ — нет.
ЧЕГО ПРОВЕРКА НЕ ВИДИТ: строка ci держится на чтении приёмки человеком — перенесёт приёмка сверку образцов под ключ
--break, проверка этого не заметит; строка skip не сверяет ничего; образцы непрочитанных записей не сверяются — их
число стоит в итоговой строке («записей не прочитано N»), а реестр из «мимо=» не читается вовсе; судится «образец на
месте», а не «поломка проваливает ровно свои случаи» — второе по-прежнему видно только прогоном приёмки с ключом.
"""
import argparse
import ast
import builtins
import datetime as dt
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLE_NAME = "break-anchors.tsv"
SIGNS = ("строка «--break» в исходнике",
         "присваивание уровня модуля с именем, содержащим BREAK или MUTANT",
         "функция с именем на patch, break_, apply_break, mutat, broken, anchored")
BREAK_KEY = "--break"
REGISTRY_RE = re.compile(r"BREAK|MUTANT")
FUNC_PREFIXES = ("patch", "break_", "apply_break", "mutat", "broken", "anchored")
FILE_RE = re.compile(r"^[\w\-./\\]+\.(?:py|cs|sql|md|txt|json|yml|yaml|sh|ps1|toml|csproj|tsv|js|mjs|html)$")
CODE_RE = re.compile(r"\n|^[ \t]|[=(){}\[\]:.,\"'#<>/\\]")     # «похоже на код»: перевод строки, отступ, знак кода
DATE_RE = re.compile(r"^до (\d{4}-\d{2}-\d{2})$")
RUN_RE = re.compile(r"^(\s*)(?:-\s+)?run:\s*(.*)$")
SKIP_DIRS = {".git", "__pycache__", "bin", "obj", "node_modules", "wall-build", ".venv"}
PLACE_RE = re.compile(r"^\w+:(?=[^/\\])")                      # приставка места перед именем файла: «service:Body.cs»
CHECK_FIELDS = ("файл", "мимо", "не-прочитано")
UNRESOLVED = object()     # невычислимый кусок: вызов, лямбда, f-строка, включение
CASES = object()          # набор случаев {"R1", …}: не образец и не файл


def fold(node, env):
    """Вычислить литерал: строки, склейка «+», имена-константы модуля, кортежи, списки, словари; иначе UNRESOLVED."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = fold(node.left, env), fold(node.right, env)
        return a + b if isinstance(a, (str, list, tuple)) and type(a) is type(b) else UNRESOLVED
    if isinstance(node, ast.Name):
        return env.get(node.id, UNRESOLVED)
    if isinstance(node, (ast.Tuple, ast.List)):
        items = [UNRESOLVED if isinstance(e, ast.Starred) else fold(e, env) for e in node.elts]
        return tuple(items) if isinstance(node, ast.Tuple) else items
    if isinstance(node, ast.Set):
        return CASES
    if isinstance(node, ast.Dict) and all(k is not None for k in node.keys):    # {**ДРУГОЙ} — включение, не литерал
        keys = [fold(k, env) for k in node.keys]
        return {k if isinstance(k, str) else f"[{i + 1}]": fold(v, env) for i, (k, v) in enumerate(zip(keys, node.values))}
    return UNRESOLVED


def file_part(value):
    """Имя файла из строки записи: само имя либо часть за приставкой места «слово:» (service:Body.cs); иначе None."""
    if not isinstance(value, str) or " " in value:
        return None
    name = PLACE_RE.sub("", value, count=1)
    return name if FILE_RE.match(name) else None


def names_file(value):
    return file_part(value) is not None


def looks_like_anchor(value):
    """Первая строка пары: не имя файла и похожа на код (пустая тоже — её отвергнет сверка)."""
    return isinstance(value, str) and not names_file(value) and (not value.strip() or bool(CODE_RE.search(value)))


def is_pair(items):
    """Ч2: (образец, замена) или (образец, замена, набор случаев)."""
    return (isinstance(items, (list, tuple)) and len(items) in (2, 3) and (len(items) == 2 or items[2] is CASES)
            and looks_like_anchor(items[0]) and isinstance(items[1], str))


def is_pair_list(items):
    """Ч1: непустой список, где КАЖДЫЙ элемент — пара из двух строк."""
    return (isinstance(items, (list, tuple)) and bool(items)
            and all(isinstance(p, (list, tuple)) and len(p) == 2 and looks_like_anchor(p[0]) and isinstance(p[1], str)
                    for p in items))


def is_triple_list(items):
    """Ч4: непустой список, где КАЖДЫЙ элемент — тройка строк «файл, образец, замена»."""
    return (isinstance(items, (list, tuple)) and bool(items)
            and all(isinstance(t, (list, tuple)) and len(t) == 3 and names_file(t[0]) and isinstance(t[1], str)
                    and not names_file(t[1]) and isinstance(t[2], str) for t in items))


def triple_groups(items):
    """Тройки — по файлам, порядок сохранён: пары одного файла кладутся на его копию по очереди."""
    groups = {}
    for name, old, new in items:
        groups.setdefault(file_part(name), []).append((old, new))
    return list(groups.items())


def declared_none(items):
    return isinstance(items, (list, tuple)) and None in items and all(x is None or x is CASES for x in items)


def anchors_of(items):
    """Образцы записи по правилам Ч1–Ч4: [(файл или None, [(образец, замена), …])]; пусто — образец не прочитан."""
    if is_pair(items):
        return [(None, [(items[0], items[1])])]
    if is_pair_list(items):                         # Ч1: запись — сам список пар одной поломки
        return [(None, [tuple(p) for p in items])]
    if is_triple_list(items):                       # Ч4: запись — сам список троек
        return triple_groups(items)
    at = next((i for i, x in enumerate(items) if names_file(x)), None)
    file_name = file_part(items[at]) if at is not None else None
    groups = []
    if at is not None and at + 1 < len(items) and isinstance(items[at + 1], str) and not names_file(items[at + 1]):
        new = items[at + 2] if at + 2 < len(items) and isinstance(items[at + 2], str) else None
        groups.append((file_name, [(items[at + 1], new)]))
    for x in items:
        if is_pair_list(x):
            groups.append((file_name, [tuple(p) for p in x]))
        elif is_triple_list(x):
            groups += triple_groups(x)
    return groups


def read_record(rec):
    """('none' | 'read' | 'unread', образцы). Третьего не дано: запись без образца и без объявления — в счёт."""
    if declared_none(rec):
        return "none", []
    groups = anchors_of(list(rec)) if isinstance(rec, (list, tuple)) else []
    return ("read", groups) if groups else ("unread", [])


def records_of(name, value):
    if isinstance(value, dict):
        return list(value.items())
    if (isinstance(value, (list, tuple)) and value and not is_pair(value) and not declared_none(value)
            and not any(names_file(x) for x in value)):
        return [(f"{name}[{i + 1}]", v) for i, v in enumerate(value)]
    return [(name, value)]


def refs_only_registries(node, registries):
    """Невычислимое выражение ссылается только на другие реестры (встроенные имена и свои переменные не в счёт)."""
    bound = {n.arg for n in ast.walk(node) if isinstance(n, ast.arg)}
    for comp in (n for n in ast.walk(node) if isinstance(n, ast.comprehension)):
        bound |= {t.id for t in ast.walk(comp.target) if isinstance(t, ast.Name)}
    used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    return all(x in registries for x in used - bound - set(dir(builtins)))


def read_acceptance(path, aside=()):
    """Признаки, реестры и записи приёмки; aside — реестры, которые перечень велит не читать (поле «мимо=»)."""
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    env, regs = {}, []
    out = {"groups": [], "unread": [], "none": []}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets, value = [t.id for t in node.targets if isinstance(t, ast.Name)], node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None and isinstance(node.target, ast.Name):
            targets, value = [node.target.id], node.value
        else:
            continue
        folded = fold(value, env)
        for name in targets:
            if folded is not UNRESOLVED:
                env[name] = folded
            if not REGISTRY_RE.search(name):
                continue
            regs.append(name)
            if name in aside:
                continue
            if folded is UNRESOLVED:
                if not refs_only_registries(value, set(regs) - {name}):
                    out["unread"].append(name)
                continue
            for label, rec in records_of(name, folded):
                kind, groups = read_record(rec)
                if kind in ("none", "unread"):
                    out[kind].append(label)
                out["groups"] += [(label, f, pairs) for f, pairs in groups]
    funcs = [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
             and n.name.startswith(FUNC_PREFIXES)]
    out["signs"] = (BREAK_KEY in src, bool(regs), bool(funcs))
    out["regs"] = regs
    return out


def ci_runs(pack):
    """Текст всех строк run: из .github/workflows/ci.yml (блоки «run: |» — целиком); None — файла нет."""
    path = pack / ".github" / "workflows" / "ci.yml"
    if not path.is_file():
        return None
    lines, out, i = path.read_text(encoding="utf-8").splitlines(), [], 0
    while i < len(lines):
        m = RUN_RE.match(lines[i])
        i += 1
        if not m:
            continue
        if m.group(2).strip()[:1] in ("|", ">"):
            while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > len(m.group(1))):
                out.append(lines[i])
                i += 1
        else:
            out.append(m.group(2))
    return "\n".join(out)


def read_table(path, fail):
    """{приёмка: [строки состояния]}, [строки rotten]."""
    states, rotten = {}, []
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        cells = [c.strip() for c in raw.split("\t")]
        kind, acc, where = cells[0], (cells[1] if len(cells) > 1 else ""), f"{TABLE_NAME}:{n}"
        row = {"state": kind, "line": n, "acc": acc}
        if not acc:
            fail("—", "—", where, "у строки перечня нет имени приёмки")
        elif kind in ("ci", "skip"):
            if len(cells) < 3 or not cells[2]:
                fail(acc, "—", where, f"у строки {kind} нет причины")
            states.setdefault(acc, []).append(row)
        elif kind == "check":
            row["fields"] = {}
            for c in cells[2:]:
                key, eq, val = c.partition("=")
                if not eq or key not in CHECK_FIELDS or key in row["fields"] or not val:
                    fail(acc, "—", where, f"поле строки check не читается: {c!r} (поля: {', '.join(CHECK_FIELDS)})")
                elif key == "не-прочитано" and not val.isdigit():
                    fail(acc, "—", where, f"«не-прочитано=» — не число: {val!r}")
                else:
                    row["fields"][key] = val
            states.setdefault(acc, []).append(row)
        elif kind == "rotten":
            row["brk"] = cells[2] if len(cells) > 2 else ""
            dates = [m.group(1) for m in (DATE_RE.match(c) for c in cells[3:]) if m]
            row["until"] = None
            try:
                row["until"] = dt.date.fromisoformat(dates[0]) if dates else None
            except ValueError:
                pass
            if not row["brk"]:
                fail(acc, "—", where, "у строки rotten нет имени поломки")
            if row["until"] is None:
                fail(acc, row["brk"] or "—", where, "у строки rotten нет поля срока в виде «до ГГГГ-ММ-ДД»")
            if len([c for c in cells[3:] if c and not DATE_RE.match(c)]) < 1:
                fail(acc, row["brk"] or "—", where, "у строки rotten нет причины")
            rotten.append(row)
        else:
            fail(acc, "—", where, f"состояние {kind!r} не из check · ci · skip · rotten")
    return states, rotten


class Files:
    """Тексты файлов пакета (CRLF → LF) и разрешение имени файла из записи."""

    def __init__(self, pack):
        self.pack, self.texts, self.index = pack, {}, {}
        for root, dirs, files in os.walk(pack):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in files:
                self.index.setdefault(f, []).append(Path(root, f).relative_to(pack).as_posix())

    def resolve(self, name, pinned):
        """([пути от корня], None) или (None, причина отказа). Запись без имени файла берёт ВСЕ пути «файл=»:
        образец обязан встретиться ровно один раз во всех них вместе (так считает приёмка, правящая два файла)."""
        if name is None:
            if pinned:
                return pinned, None
            return None, "запись не называет файл, а «файл=» в перечне нет — уточни путь в перечне"
        tail = name.replace("\\", "/")
        tail = tail[2:] if tail.startswith("./") else tail
        for p in pinned:
            if p == tail or p.endswith("/" + tail):
                return [p], None
        if (self.pack / "scripts" / tail).is_file():
            return ["scripts/" + tail], None
        found = [p for p in self.index.get(tail.rsplit("/", 1)[-1], []) if p == tail or p.endswith("/" + tail)]
        if len(found) == 1:
            return found, None
        if not found:
            return None, f"файла {name} нет в пакете — уточни путь в перечне"
        return None, f"файл {name} лежит в {len(found)} местах ({', '.join(sorted(found)[:3])}) — уточни путь в перечне"

    def text(self, rel):
        if rel not in self.texts:
            try:
                self.texts[rel] = (self.pack / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
            except (OSError, UnicodeDecodeError):
                self.texts[rel] = None
        return self.texts[rel]


def judge(pack, table_path):
    """(отказы, строки rotten, строки --list, числа итога, приёмок с признаками)."""
    fails, notes, listing = [], [], []
    stat = {"check": 0, "ci": 0, "skip": 0, "rotten": 0, "expired": 0, "checked": 0, "none": 0, "unread": 0}

    def fail(acc, brk, where, why):
        fails.append(f"ОТКАЗ {acc} · поломка {brk} · {where} — {why}")

    bites = pack / "vnext" / "prototype"
    parsed = {}
    for p in sorted(bites.glob("bite-*.py")):
        try:
            parsed[p.name] = read_acceptance(p)
        except (SyntaxError, UnicodeDecodeError, ValueError) as e:
            fail(p.name, "—", f"vnext/prototype/{p.name}", f"приёмка не разобрана ({e.__class__.__name__})")
    signed = [n for n, r in parsed.items() if any(r["signs"])]
    if not table_path.is_file():
        fail("—", "—", table_path.as_posix(), "перечня нет — сверять не по чему")
        return fails, notes, listing, stat, len(signed)
    states, rotten = read_table(table_path, fail)
    files, runs = Files(pack), ci_runs(pack)
    today = dt.datetime.now(dt.timezone.utc).date()
    for acc in sorted(set(states) | {r["acc"] for r in rotten if r["acc"]}):
        if not (bites / acc).is_file():
            fail(acc, "—", TABLE_NAME, "строка перечня называет приёмку, которой нет в vnext/prototype")
    for acc in signed:
        if acc not in states:
            listing.append(f"  —      {acc}  (вне перечня)")
            fail(acc, "—", f"vnext/prototype/{acc}", "приёмка с признаками поломок не стоит в перечне")
    for acc, rows in sorted(states.items()):
        if len(rows) > 1:
            fail(acc, "—", TABLE_NAME + ":" + ",".join(str(r["line"]) for r in rows),
                 "у приёмки две строки состояния (" + " и ".join(r["state"] for r in rows) + ")")
        if acc not in parsed:
            continue
        row, path = rows[0], bites / acc
        stat[row["state"]] += 1
        if row["state"] == "ci":
            if runs is None or not re.search(r"(?<![\w.-])" + re.escape(acc) + r"(?![\w.-])", runs):
                fail(acc, "—", ".github/workflows/ci.yml", "строка ci, а приёмки нет среди запусков run: в ci.yml")
            listing.append(f"  ci     {acc}")
            continue
        if row["state"] == "skip":
            got = parsed[acc]
            if got["groups"]:
                fail(acc, got["groups"][0][0], f"vnext/prototype/{acc}",
                     f"строка skip, а проверка читает из приёмки образцов {sum(len(g[2]) for g in got['groups'])}")
            listing.append(f"  skip   {acc}  (образцов читается {sum(len(g[2]) for g in got['groups'])}, "
                           f"непрочитанных записей {len(got['unread'])})")
            continue
        fields = row.get("fields", {})
        pinned = [x.strip() for x in fields.get("файл", "").split(",") if x.strip()]
        for p in pinned:
            if not (pack / p).is_file():
                fail(acc, "—", f"{TABLE_NAME}:{row['line']}", f"«файл=» называет файл, которого нет: {p}")
        aside = [x.strip() for x in fields.get("мимо", "").split(",") if x.strip()]
        for reg in aside:
            if reg not in parsed[acc]["regs"]:
                fail(acc, reg, f"{TABLE_NAME}:{row['line']}", "«мимо=» называет реестр, которого нет в приёмке")
        got = read_acceptance(path, set(aside))
        stat["none"] += len(got["none"])
        stat["unread"] += len(got["unread"])
        want_unread = int(fields.get("не-прочитано", "0"))
        if not got["groups"]:
            fail(acc, "—", f"vnext/prototype/{acc}", "строка check, а не прочитано ни одного образца")
        if len(got["unread"]) != want_unread:
            fail(acc, ",".join(got["unread"][:4]) or "—", f"vnext/prototype/{acc}",
                 f"не прочитано записей {len(got['unread'])}, а перечень объявляет «не-прочитано={want_unread}»")
        counts = {}                                  # поломка → [(файл, № пары, всего пар, найдено, образец)]
        for label, file_name, pairs in got["groups"]:
            rels, why = files.resolve(file_name, pinned)
            if rels is None:
                fail(acc, label, file_name or "файл не назван", why)
                continue
            texts, where = {r: files.text(r) for r in rels}, ",".join(rels)
            if None in texts.values():
                fail(acc, label, where, "файл не читается как UTF-8")
                continue
            for i, (old, new) in enumerate(pairs, 1):
                if not old.strip():
                    fail(acc, label, where, "образец пустой или из одних пробелов")
                    counts.setdefault(label, []).append((where, i, len(pairs), None, old))
                    continue
                found = sum(t.count(old) for t in texts.values())
                stat["checked"] += 1
                counts.setdefault(label, []).append((where, i, len(pairs), found, old))
                if isinstance(new, str):         # следующая пара той же поломки ищется в уже правленом тексте
                    texts = {r: t.replace(old, new) for r, t in texts.items()}
        listing.append(f"  check  {acc}  образцов {sum(len(v) for v in counts.values())} · "
                       f"не прочитано {len(got['unread'])} · без образца {len(got['none'])}")
        mine = {r["brk"]: r for r in rotten if r["acc"] == acc}
        for brk, r in mine.items():
            if brk not in counts:
                fail(acc, brk, f"{TABLE_NAME}:{r['line']}", "строка rotten называет поломку, которой нет в реестре")
            elif all(c[3] == 1 for c in counts[brk]):
                fail(acc, brk, counts[brk][0][0], "строка rotten устарела — образец снова находится ровно один раз, "
                                                  "убери её")
            else:
                late = r["until"] is not None and r["until"] < today
                stat["rotten"] += 1
                stat["expired"] += late
                notes.append(f"rotten {acc} · поломка {brk} · {counts[brk][0][0]} — образец найден "
                             f"{'/'.join(str(c[3]) for c in counts[brk])} раз; до {r['until']}"
                             + (" · СРОК ВЫШЕЛ" if late else ""))
        for brk, found in counts.items():
            for rel, i, total, n, old in ([] if brk in mine else found):
                if n is not None and n != 1:
                    step = f"пара {i} из {total}, счёт в тексте после пар 1–{i - 1}; " if i > 1 else ""
                    fail(acc, brk, rel, f"{step}образец найден {n} раз (ждали ровно 1): {old.strip()[:70]!r}")
    for r in rotten:
        if r["acc"] and (r["acc"] not in states or states[r["acc"]][0]["state"] != "check"):
            fail(r["acc"], r["brk"] or "—", f"{TABLE_NAME}:{r['line']}", "строка rotten — только у приёмки в check")
    if not stat["check"]:
        fail("—", "—", TABLE_NAME, "строк check ноль — сверять нечего")
    if not stat["checked"]:
        fail("—", "—", TABLE_NAME, "образцов сверено ноль — успехом это не считается")
    return fails, notes, listing, stat, len(signed)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Образец каждой нарочной поломки стоит в испытуемом файле ровно один раз",
                                 epilog="Код выхода: 0 — всё сошлось; 1 — есть отказы; 2 — нет каталога пакета.")
    ap.add_argument("--pack", default=str(HERE.parent.parent), help="корень пакета (по умолчанию — выше vnext/tools)")
    ap.add_argument("--table", default=None, help=f"перечень (по умолчанию — vnext/tools/{TABLE_NAME} пакета)")
    ap.add_argument("--list", action="store_true", dest="show", help="распечатать состояния приёмок поимённо")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    pack = Path(a.pack).resolve()
    print(f"проверка образцов нарочных поломок · признаков поломок {len(SIGNS)}: " + " · ".join(SIGNS))
    if not (pack / "vnext" / "prototype").is_dir():
        print(f"⛔ НЕ НА ЧЕМ МЕРИТЬ: нет каталога пакета {(pack / 'vnext' / 'prototype').as_posix()}")
        return 2
    table = Path(a.table) if a.table else pack / "vnext" / "tools" / TABLE_NAME
    fails, notes, listing, s, n_signed = judge(pack, table)
    for line in (listing if a.show else []) + notes + fails:
        print(line)
    summary = (f"приёмок с признаками {n_signed} · check {s['check']} · ci {s['ci']} · skip {s['skip']} · "
               f"rotten {s['rotten']} (срок вышел {s['expired']}) · образцов сверено {s['checked']} · "
               f"записей не прочитано {s['unread']} · поломок без образца по объявлению {s['none']}")
    print(("✅ ОБРАЗЦЫ СОШЛИСЬ — " if not fails else f"🔴 ОТКАЗОВ {len(fails)} — ") + summary)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
