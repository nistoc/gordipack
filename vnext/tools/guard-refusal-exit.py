#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""guard-refusal-exit — проверка разбором кода: отказ среды в приёмке выходит кодом 2, а не выходом с текстом (код 1).

    python vnext/tools/guard-refusal-exit.py                       # рабочее дерево пакета
    python vnext/tools/guard-refusal-exit.py --root <каталог>      # другой корень пакета (приёмка гоняет свои опытные деревья)

ПРЕДМЕТ. Прогон приёмок вне CI (vnext/prototype/bite-all.py --outside-ci) судит по коду выхода: 2 — среда отказала и
приёмка не шла, 1 — приёмка не прошла. Выход с текстом — sys.exit("…НЕ ЗАПУСТИЛАСЬ…") или raise SystemExit("…") —
печатает текст в stderr и выходит кодом 1: отказ среды читается как провал. Отказ пишется так: mezo_stand.refuse(причина)
(stderr и код 2), а где mezo_stand ещё не подключён — print(причина, file=sys.stderr) и sys.exit(2). Проверка находит
новые выходы с текстом и приметой отказа разбором кода (модуль ast), ничего не запуская.
Вторая половина предмета — исход стенда. sys.exit(2) мимо помощника стендов при поднятом стенде печатает «исход прогона
не объявлен (падение или прерывание)», хотя приёмка отказалась мерить нарочно. Помощник узнаёт исход от finish(2).

ЧТО СУДИТСЯ. Приёмки bite-*.py в scripts/, vnext/prototype/ и vnext/tools/ (только сами каталоги, без вложенных), обе
копии mezo_stand.py (scripts/ и vnext/prototype/) и vnext/prototype/mezo_target.py. Прочие файлы не судятся.

ЧТО НАХОДКА. Вызов sys.exit(…), exit(…) или SystemExit(…) (с raise и без), первый аргумент которого несёт текст буквами с
приметой «НЕ ЗАПУСТИЛ» или «НЕ ЗАПУЩЕН». Текст буквами — это строка; f-строка (её буквенные части: вставка буквами не
считается); сложение «+» (буквы с любой стороны); оператор «%» (левая часть); "…".format(…) (строка, у которой зовут
format). Текст без приметы — например «ПРИЁМКА НЕ СОСТОЯЛАСЬ» — не судится: это провал самой приёмки, ему код 1 и нужен.
И такой же вызов с числом 2, стоящий НИЖЕ строки import mezo_stand: пишется mezo_stand.refuse(причина) либо
sys.exit(mezo_stand.finish(2)). Поднят ли стенд к этой строке, проверка не судит: без стенда finish(2) ничего не печатает,
поэтому правило одно и освобождений у него нет. Выше подключения и в файле без него sys.exit(2) законен.

ОСВОБОЖДЕНИЕ. Выход с текстом, который ловит свой обработчик и ждёт в e.code именно ТЕКСТ, переводить на код 2 нельзя:
обработчик сломается. Такой выход несёт комментарий «# выход текстом оставлен: <причина>» — на строке прямо над вызовом
(в строке только комментарий) или на одной из строк самого вызова. Без причины, через строку, в хвосте строки с другим
кодом — не освобождение, а находка (с пометкой, что не так с комментарием). Освобождённые печатаются строками «✓».

ЧЕГО ПРОВЕРКА НЕ ВИДИТ (честно):
  · текст в переменной: msg = "…НЕ ЗАПУСТИЛАСЬ…"; sys.exit(msg) — аргумент не буквами;
  · текст из вызова: sys.exit("".join(части)), sys.exit(str(e)), t-строку;
  · выход через свою обёртку (def die(t): sys.exit(t)), quit(…), os._exit, raise от готового исключения;
  · код 2 не числом: return 2 из main, который уходит в sys.exit(main()) мимо finish, или число в переменной;
  · примету другими словами (строчными буквами, «ОТКАЗ МЕРИТЬ»): смысл текста проверка не читает, только примету;
  · исполнится ли выход и правда ли его ловит обработчик, ждущий текст: освобождение ставит и подписывает человек.

КОД ВЫХОДА. 0 — находок нет · 1 — находки (файл:строка · вызов · текст) · 2 — не смогла мерить (нет корня пакета, нет
каталога scripts, в области ни одного файла, файл не разбирается или не читается) — словами, чего именно.
Итог — ПЕРВОЙ и ПОСЛЕДНЕЙ строкой вывода.
"""
import argparse
import ast
import io
import sys
import tokenize
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
MARKS = ("НЕ ЗАПУСТИЛ", "НЕ ЗАПУЩЕН")
BITE_DIRS = ("scripts", "vnext/prototype", "vnext/tools")
BITE_GLOB = "bite-*.py"
EXTRA_FILES = ("scripts/mezo_stand.py", "vnext/prototype/mezo_stand.py", "vnext/prototype/mezo_target.py")
KEEP_MARK = "выход текстом оставлен:"
STAND_MODULE = "mezo_stand"
REFUSAL_CODE = 2
SLOT = "{…}"                     # вставка f-строки или часть сложения не буквами


class CannotMeasure(Exception):
    """Мерить не удалось: код 2 и слова, чего именно не хватило."""


def say(line):
    print(line)


def exit_kind(call):
    """Вид выхода у вызова: sys.exit, exit, SystemExit; иное — None."""
    func = call.func
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "sys":
        return "sys.exit" if func.attr == "exit" else None
    if isinstance(func, ast.Name) and func.id == "exit":
        return "exit"
    if isinstance(func, ast.Name) and func.id == "SystemExit":
        return "SystemExit"
    return None


def static_text(node):
    """Текст буквами у аргумента выхода; не буквами вовсе — None. Часть не буквами — SLOT."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else None
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else SLOT for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = static_text(node.left), static_text(node.right)
        if left is None and right is None:
            return None
        return (SLOT if left is None else left) + (SLOT if right is None else right)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return static_text(node.left)            # "…%s…" % значения
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return static_text(node.func.value)      # "…{}…".format(значения)
    return None


def stand_import_line(tree):
    """Строка первого подключения помощника стендов в файле; не подключён — None."""
    rows = [node.lineno for node in ast.walk(tree)
            if (isinstance(node, ast.Import) and any(a.name == STAND_MODULE for a in node.names))
            or (isinstance(node, ast.ImportFrom) and node.module == STAND_MODULE)]
    return min(rows, default=None)


def past_the_stand(call, stand_line):
    """Выход числом 2 ниже подключения помощника стендов: исход стенда останется необъявленным."""
    code = call.args[0]
    return (stand_line is not None and call.lineno > stand_line
            and isinstance(code, ast.Constant) and type(code.value) is int and code.value == REFUSAL_CODE)


def has_mark(text):
    return any(mark in text for mark in MARKS)


def keep_comments(text, rel):
    """{строка: (в строке только комментарий, причина)} — комментарии освобождения файла."""
    found = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT and KEEP_MARK in tok.string:
                alone = not tok.line[:tok.start[1]].strip()
                found[tok.start[0]] = (alone, tok.string.split(KEEP_MARK, 1)[1].strip())
    except (tokenize.TokenError, SyntaxError) as e:
        raise CannotMeasure(f"{rel}: файл не делится на знаки ({e.__class__.__name__}) — судить его нельзя") from e
    return found


def keep_verdict(call, comments):
    """(освобождён ли, пометка): комментарий на строке вызова или в одиночной строке прямо над ним, с причиной."""
    rows = [r for r in range(call.lineno, call.end_lineno + 1) if r in comments]
    above = comments.get(call.lineno - 1)
    if not rows and above is not None and above[0]:
        rows = [call.lineno - 1]
    if rows:
        reason = comments[rows[0]][1]
        if any(ch.isalpha() for ch in reason):
            return True, reason
        return False, "комментарий освобождения без причины"
    if above is not None:
        return False, "комментарий освобождения в хвосте строки с другим кодом"
    return False, ""


def one_line(text):
    text = " ".join(text.replace("\n", " ⏎ ").split())
    return text if len(text) <= 140 else text[:137] + "…"


def scope_files(root):
    files = []
    for d in BITE_DIRS:
        files += sorted(p for p in (root / d).glob(BITE_GLOB) if p.is_file())
    for rel in EXTRA_FILES:
        if (root / rel).is_file():
            files.append(root / rel)
    return files


def judge_file(root, path):
    """(находки, выходов с текстом, освобождённые строки)."""
    rel = path.relative_to(root).as_posix()
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise CannotMeasure(f"{rel}: файл не читается как UTF-8 ({e.__class__.__name__}) — судить его нельзя") from e
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text, filename=rel)
    except SyntaxError as e:
        raise CannotMeasure(f"{rel}: файл не разбирается (SyntaxError, строка {e.lineno}) — судить его нельзя") from e
    comments = keep_comments(text, rel)
    stand_line = stand_import_line(tree)
    findings, kept, n_text = [], [], 0
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and node.args):
            continue
        kind = exit_kind(node)
        if kind is None:
            continue
        if past_the_stand(node, stand_line):
            findings.append((node.lineno, f"{rel}:{node.lineno} · {kind}({REFUSAL_CODE}) мимо помощника стендов · пиши "
                                          f"{STAND_MODULE}.refuse(причина) либо sys.exit({STAND_MODULE}.finish({REFUSAL_CODE}))"))
            continue
        said = static_text(node.args[0])
        if said is None:
            continue
        n_text += 1
        if not has_mark(said):
            continue
        where = f"{rel}:{node.lineno}"
        ok, note = keep_verdict(node, comments)
        if ok:
            kept.append(f"{where} · {kind}(…) · выход текстом оставлен: {note}")
            continue
        findings.append((node.lineno, f"{where} · {kind}(…) · {one_line(said)}" + (f" · {note}" if note else "")))
    return [f for _line, f in sorted(findings)], n_text, kept


def judge(root):
    """(находки, файлов, выходов с текстом, освобождённые строки)."""
    files = scope_files(root)
    if not files:
        raise CannotMeasure(f"в {root.as_posix()} нет ни одного файла из области проверки (bite-*.py в "
                            f"{', '.join(BITE_DIRS)}; mezo_stand.py; mezo_target.py) — судить нечего")
    findings, kept, n_text = [], [], 0
    for path in files:
        f, n, k = judge_file(root, path)
        findings += f
        n_text += n
        kept += k
    return findings, len(files), n_text, kept


def main(argv=None):
    ap = argparse.ArgumentParser(description="Проверка разбором кода: отказ среды в приёмках пакета выходит кодом 2, "
                                             "а не выходом с текстом и приметой «НЕ ЗАПУСТИЛ» / «НЕ ЗАПУЩЕН» (код 1)",
                                 epilog="Код выхода: 0 — находок нет; 1 — есть находки; 2 — не смогла мерить.")
    ap.add_argument("--root", default=str(HERE.parent.parent), help="корень пакета (по умолчанию — каталог выше vnext/tools)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    root = Path(a.root).resolve()
    if not root.is_dir():
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: корня пакета нет — {root.as_posix()}")
        return 2
    if not (root / "scripts").is_dir():
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {root.as_posix()} нет каталога scripts — это не корень пакета")
        return 2
    try:
        findings, n_files, n_text, kept = judge(root)
    except CannotMeasure as e:
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}")
        return 2
    except (OSError, RecursionError) as e:
        say(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e.__class__.__name__}: {e}")
        return 2
    counts = f"файлов {n_files}, выходов с текстом буквами {n_text}, из них оставлены текстом с причиной {len(kept)}"
    summary = (f"✅ отказ среды в приёмках выходит кодом 2: {counts}, находок нет" if not findings
               else f"❌ отказ среды идёт мимо общего пути: находок {len(findings)} ({counts})")
    say(summary)
    for line in kept:
        say(f"   ✓ {line}")
    for f in findings:
        say(f"   · {f}")
    say(summary)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
