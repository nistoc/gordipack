# -*- coding: utf-8 -*-
"""20261203-wall-write-guard — ОТКАЗ ЗАПИСИ В ТАБЛИЦЫ rules И owner_words МИМО СЛУЖБЫ (карточка 806, Э4).

ЗАМЫСЕЛ. Таблицы rules (свод правил) и owner_words (слова владельца) пишет служба: set-rule.py и owner-word.py —
тонкие клиенты, тело исполняет служба. Чтобы запись мимо службы не проходила случайно, на каждой из двух таблиц
ставятся по три триггера BEFORE INSERT / UPDATE / DELETE (всего шесть); тело триггера зовёт функцию
gordi_wall_writes_only() и отказывает, если она не вернула 1. Функцию регистрирует в своём соединении только служба
(и поимённо названные писатели — mezo_wall.SANCTIONED_WRITERS). Соединение без неё получает
«no such function: gordi_wall_writes_only», строки не меняются. Таблица audit_log под отказ не идёт.
ГРАНИЦА: это защита от СЛУЧАЙНОЙ записи, не от умысла; пересборка таблицы (новая таблица, копия строк, DROP, RENAME)
уносит триггеры, и проверка guard-wall.py называет это состоянием «повреждён».

ЧТО ДЕЛАЕТ ШАГ.
  без ключей      включает отказ: снимает прежние триггеры с приставкой gordi_wall_guard_ и ставит шесть одной
                  транзакцией. Уже включён — «уже включён», база не меняется. Повреждён — чинит (снять и поставить заново).
  --dry-run       говорит, что было бы сделано; базу не трогает.
  --remove        снимает отказ (условий не требует) и громко говорит, что запись мимо службы снова возможна.
  --db <путь>     база; по умолчанию — база своего контура (рядом с каталогом скриптов).

ПОЧЕМУ У ВКЛЮЧЕНИЯ ЕСТЬ УСЛОВИЯ. Запереть запись в контуре без исправной службы и без тонких клиентов значит отнять у
него запись правил и слов: единственный законный путь записи — служба — оказался бы недоступен, а прямой путь уже
заперт. Поэтому включение отказывает (код 1, в базе не изменено ничего), если
  (а) служба своего контура не найдена, не цела или её самопроверка не проходит. Службу ищем ТОЛЬКО в своём контуре
      (<каталог базы>/wall/current.txt): дерево пакета и wall-origin.txt не спрашиваются. Суд — guard-wall.judge_service
      с самопроверкой: current.txt, целость папки сборки, клиент из каталога скриптов видит именно эту службу,
      meta.wall_digest равен отпечатку из отметки сборки;
  (б) установленные set-rule.py и owner-word.py контура не тонкие клиенты. Признак тонкого клиента — разбор текста файла:
      есть вызов mezo_wall.run_body и нет ни импорта sqlite3, ни вызовов .connect / .executescript. Файл,
      подменённый скриптом с прямой записью, этот признак не проходит. set-rule.py обязан быть в каталоге скриптов;
      owner-word.py ищется в каталоге скриптов и во втором каталоге установки (ключ prototype_install_dir файла путей
      контура); не найден нигде — это сказано строкой, отказа нет (писать слова без клиента некому и нечем, кроме службы).
Условия проверяются и при --dry-run.

⚠️ ПЕРЕД ВКЛЮЧЕНИЕМ В КОНТУРЕ, ГДЕ ЕСТЬ ПИСАТЕЛИ ИЗ mezo_wall.SANCTIONED_WRITERS: они регистрируют функцию отказа
через mezo_wall.register_writer; пока писатель на неё не переведён, его запись после включения отказывает.

ШАГ НЕ СХЕМЫ: он входит в NOT_SCHEMA_STEPS (schema_step_order.py), сборкой контура не применяется и журнал схемы не
пишет — состояние живёт в самих триггерах и читается mezo_wall.guard_state. Отпечаток структуры (schema_journal.fingerprint)
этих триггеров не считает, поэтому после включения «журнал схемы» в guard-all.py сходится.

КОДЫ ВЫХОДА: 0 — включено / уже включено / снято / уже снято; 1 — включение отказано условием или не сошлось;
2 — не запустился (нет файла базы, не база, нет таблиц, нет mezo_wall.py).
"""
import argparse
import ast
import importlib.util
import io
import os
import sqlite3
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)

CLIENT_SET_RULE = "set-rule.py"
CLIENT_OWNER_WORD = "owner-word.py"
LOUD_REMOVED = "⚠️⚠️ ОТКАЗ ЗАПИСИ МИМО СЛУЖБЫ СНЯТ: запись в rules и owner_words мимо службы снова проходит"


def thin_client_verdict(path):
    """(тонкий ли клиент, причина). Признак — разбор текста: есть вызов run_body и нет ни импорта sqlite3,
    ни вызовов .connect / .executescript. Слова в докстроках и комментариях разбор не обманывают."""
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (OSError, SyntaxError, ValueError) as e:
        return False, f"файл не читается или не разбирается ({e.__class__.__name__})"
    has_run_body = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(a.name.split(".")[0] == "sqlite3" for a in node.names):
            return False, "импортирует sqlite3"
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "sqlite3":
            return False, "импортирует sqlite3"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in ("connect", "executescript"):
                return False, f"зовёт .{node.func.attr}( — пишет в базу сам"
            if node.func.attr == "run_body":
                has_run_body = True
    if not has_run_body:
        return False, "не зовёт mezo_wall.run_body — тела службе не отдаёт"
    return True, "тонкий клиент"


def _load_guard_wall():
    path = os.path.join(SCRIPTS, "guard-wall.py")
    if not os.path.isfile(path):
        return None
    spec = importlib.util.spec_from_file_location("guard_wall_for_step", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_conditions(db):
    """Список причин отказа включения (пустой — условия выполнены) и список замечаний без отказа."""
    problems, notes = [], []
    gw = _load_guard_wall()
    if gw is None:
        return [f"рядом со скриптами нет guard-wall.py ({SCRIPTS}): службу этого контура судить нечем"], notes
    # (а) служба своего контура: суд с самопроверкой, только <каталог базы>/wall
    outcome, words = gw.judge_service(SCRIPTS, db, deep=True)
    if outcome != "ok":
        problems.append(f"служба контура не годна ({outcome}): {words}")
    # (б) тонкие клиенты
    set_rule = os.path.join(SCRIPTS, CLIENT_SET_RULE)
    if not os.path.isfile(set_rule):
        problems.append(f"в каталоге скриптов нет {CLIENT_SET_RULE}: писать правила в контуре некому")
    else:
        thin, why = thin_client_verdict(set_rule)
        if not thin:
            problems.append(f"{set_rule.replace(os.sep, '/')} не тонкий клиент: {why}")
    owners = [os.path.join(SCRIPTS, CLIENT_OWNER_WORD)]
    try:
        import mezo_paths
        res = mezo_paths.local_path("prototype_install_dir", mezo_dir=os.path.dirname(os.path.abspath(db)))
        if res.path is not None:
            owners.append(os.path.join(str(res.path), CLIENT_OWNER_WORD))
    except Exception:   # noqa: BLE001 — второй каталог необязателен; без него ищем только среди скриптов
        pass
    found = [p for p in owners if os.path.isfile(p)]
    for p in found:
        thin, why = thin_client_verdict(p)
        if not thin:
            problems.append(f"{p.replace(os.sep, '/')} не тонкий клиент: {why}")
    if not found:
        notes.append(f"{CLIENT_OWNER_WORD} в контуре не найден ни среди скриптов, ни во втором каталоге: слова владельца "
                     f"пишутся только телом службы, когда клиент будет поставлен")
    return problems, notes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="отказ записи в rules и owner_words мимо службы")
    ap.add_argument("--db", default=os.path.join(os.path.dirname(SCRIPTS), "mezosync.db"),
                    help="база (по умолчанию — база своего контура)")
    ap.add_argument("--dry-run", action="store_true", help="только сказать, что было бы сделано")
    ap.add_argument("--remove", action="store_true", help="снять отказ (условий не требует)")
    a = ap.parse_args(argv)

    if not os.path.isfile(a.db) or os.path.getsize(a.db) == 0:
        print(f"⛔ не запустился: нет файла базы {a.db}")
        return 2
    try:
        import mezo_wall
    except ImportError as e:
        print(f"⛔ не запустился: нет mezo_wall.py рядом со скриптами ({e})")
        return 2
    if not hasattr(mezo_wall, "guard_state"):
        print("⛔ не запустился: этот mezo_wall.py не знает отказа записи (старый выпуск)")
        return 2
    conn = sqlite3.connect(a.db)
    try:
        have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = [t for t in mezo_wall.GUARD_TABLES if t not in have]
        if missing:
            print(f"⛔ не запустился: в базе нет таблиц {', '.join(missing)}")
            return 2
        state, found, words = mezo_wall.guard_state(conn)

        if a.remove:
            if state == "off":
                print("✅ уже снят: триггеров отказа нет, ничего не изменено")
                return 0
            if a.dry_run:
                print(f"✅ холостой прогон: было бы снято триггеров {len(found)}; база не тронута")
                return 0
            mezo_wall.disable_guard(conn)
            after = mezo_wall.guard_state(conn)[0]
            if after != "off":
                print(f"⛔ снятие не сошлось: состояние после — {after}")
                return 1
            print(LOUD_REMOVED)
            return 0

        if state == "on":
            print("✅ уже включён: " + words)
            return 0
        problems, notes = check_conditions(a.db)
        for n in notes:
            print(f"ℹ️ {n}")
        if problems:
            for p in problems:
                print(f"⛔ условие включения не выполнено: {p}")
            print("⛔ включение отказано: условий не выполнено — " + str(len(problems)) + "; в базе не изменено ничего")
            return 1
        if state == "broken":
            print(f"ℹ️ найдено повреждённое состояние ({words}) — снимаю и ставлю заново")
        if a.dry_run:
            print("✅ холостой прогон: условия выполнены; было бы поставлено шесть триггеров "
                  f"({'починка повреждённого' if state == 'broken' else 'новая установка'}); база не тронута")
            return 0
        mezo_wall.enable_guard(conn)
        after, _found, after_words = mezo_wall.guard_state(conn)
        if after != "on":
            print(f"⛔ включение не сошлось: {after_words}")
            return 1
        # слова состояния уже начинаются с «отказ записи мимо службы включён» — второй раз их не повторяем
        print("✅ " + after_words)
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
