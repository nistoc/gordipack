#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""guard-wall — служба установлена: есть текущая сборка, она цела, её отпечаток записан в meta.wall_digest;
и показано состояние отказа записи мимо службы (триггеры на таблицах mezo_wall.GUARD_TABLES).

    python <контур>/.mezosync/scripts/guard-wall.py                # проверка (без самопроверки службы)
    python <контур>/.mezosync/scripts/guard-wall.py --deep         # плюс самопроверка службы (дорогая)
    python <контур>/.mezosync/scripts/guard-wall.py --db <путь>    # другая база

ЗАЧЕМ. Тонкие клиенты (set-rule.py, owner-word.py) без службы не работают. Прежний установщик об этом не знает:
в уже живущем контуре первое обновление на выпуск со службой кладёт клиентов, а службу — нет (переход). Эта
проверка делает такой контур видимым сразу, а не при первом вызове клиента.

ЧТО ПРОВЕРЯЕТСЯ (если рядом со скриптом лежит mezo_wall.py; каталог сборок — <каталог базы>/wall):
  1) есть current.txt, и он называет каталог с исполняемым файлом;
  2) сборка цела (verify_folder: каждый файл на месте, sha256 совпал); с --deep — ещё и самопроверка службы;
  3) отпечаток сборки равен ключу meta.wall_digest (его пишут init-group.py и update-tools.py --apply).
Нет mezo_wall.py (контур прежнего выпуска) — «в этом выпуске службы нет», код 0.

ВТОРАЯ ЧАСТЬ СУДА — отказ записи мимо службы (mezo_wall.guard_state), четыре состояния:
  · «on» (все триггеры на месте, текст верный) — проверка прошла;
  · «previous» (стоит прежний набор — только rules и owner_words) — проверка ПРОШЛА, но печатает строку «⚠️ …» с перечнем
    незащищённых таблиц и той же командой: полный набор ставят ею, обновление пакета его не ставит;
  · «off» (триггеров нет) — проверка ПРОШЛА, но печатает строку «⚠️ отказ записи мимо службы НЕ включён» с точной
    командой включения; общий прогон пробрасывает строки на ⚠️ в свой вывод — это заметно, но не провал;
  · «broken» (чего-то не хватает, лишнее, или текст не тот) — проверка ПРОВАЛИЛАСЬ, код 1, названо, чего не хватает.
  · у таблицы rules должны стоять поле status и CHECK по нему (пересборка таблицы теряет CHECK, если новый CREATE без него):
    нет — провал со словами, чего нет; на месте — короткий хвост к строке итога; таблицы нет или база не читается — тоже
    провал (не измерено);
  · «не читается» — провал: состояние отказа не измерено, а «не смог посмотреть» не может называться «прошла».
ТРЕТЬЯ ЧАСТЬ — отказ чтения мимо службы (read-guard.py), одной строкой: «ℹ️ … выключен» или «ℹ️ … включён, указатель знает все таблицы»;
указатель отстал от схемы — «⚠️ …» с командой, проверка проходит; базы нет на прежнем месте или их две — код 1.
Если часть о службе провалилась, а отказ при этом включён, к словам провала дописано: писать нечем, и точная
команда снятия (шаг с --remove). Состояние читается из базы только на чтение. Исходы части о службе прежние.

КОДЫ: 0 — служба на месте или её в выпуске нет; 1 — провал (слова — что делать). Договор вывода: итог в
ПЕРВОЙ и в ПОСЛЕДНЕЙ строке (общий прогон guard-all.py берёт последнюю).
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

REDO = "запусти update-tools.py --apply ещё раз"


GUARD_STEP = "20261203-wall-write-guard.py"      # шаг схемы, который включает отказ записи мимо службы


def _load(path: Path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_") + "_judged", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _load_wall(scripts_dir: Path):
    return _load(scripts_dir / "mezo_wall.py")


def _open(db) -> sqlite3.Connection:
    import mezo_paths
    return sqlite3.connect(mezo_paths.file_uri(mezo_paths.real_db(db)), uri=True)


def enable_command(scripts_dir, db) -> str:
    """Точная команда включения отказа: абсолютный путь шага ЭТОГО контура и база."""
    step = (Path(scripts_dir).resolve() / "migrations" / GUARD_STEP).as_posix()
    return f'python "{step}" --db "{Path(db).resolve().as_posix()}"'


def remove_command(scripts_dir, db) -> str:
    """Точная команда снятия отказа: шаг ЭТОГО контура с --remove."""
    return enable_command(scripts_dir, db) + " --remove"


def judge_guard(scripts_dir, db) -> tuple[str, str]:
    """(исход, слова) для отказа записи мимо службы: «ok» (включён) · «off» (не включён) и «previous» (прежний набор) — проверка проходит ·
    «broken» (повреждён) · «absent» (в выпуске mezo_wall.py без отказа записи) · «unread» (база не читается)."""
    scripts_dir, db = Path(scripts_dir), Path(db)
    if not (scripts_dir / "mezo_wall.py").is_file():
        return "absent", "в этом выпуске службы нет — отказ записи не проверяется"
    wall = _load_wall(scripts_dir)
    if not hasattr(wall, "guard_state"):
        return "absent", "в этом выпуске отказа записи мимо службы нет — проверять нечего"
    try:
        con = _open(db)
        try:
            state, _found, words = wall.guard_state(con)
        finally:
            con.close()
    except sqlite3.Error as e:
        return "unread", f"отказ записи мимо службы: база не читается ({e.__class__.__name__}: {e})"
    if state == "on":
        return "ok", words
    if state == "off":
        return "off", f"⚠️ отказ записи мимо службы НЕ включён (запись правил, памяти, ленты и карточек мимо службы проходит). Включить: {enable_command(scripts_dir, db)}"
    if state == "previous":
        return "previous", f"⚠️ {words}. Защитить все: {enable_command(scripts_dir, db)}"
    return "broken", f"{words}; чинить: {enable_command(scripts_dir, db)}"


def judge_reading(scripts_dir, db) -> tuple[str, str]:
    """(исход, слова) для отказа чтения мимо службы: «off» и «on» — всё на месте · «stale» — указатель отстал от схемы · «fail» — база не
    на своём месте, не читается или их две · «absent» — в этом выпуске такого отказа нет."""
    path = Path(scripts_dir) / "read-guard.py"
    if not path.is_file():
        return "absent", ""
    guard = _load(path)
    try:
        state, words = guard.state_of(db)
    except (OSError, sqlite3.Error) as e:
        return "fail", f"отказ чтения мимо службы не проверен: база не читается ({e})"
    if state == "stale":
        words += f". Обновить: {guard.command(db)}"
    return (state if state in ("off", "on", "stale") else "fail"), words


def judge(scripts_dir, db, deep: bool = False) -> tuple[str, str]:
    """(исход, слова): исход — «ok» · «absent» (в выпуске службы нет) · «fail». Часть о службе судит judge_service,
    вторая часть — состояние отказа записи (judge_guard): «не включён» проверку не роняет, «повреждён» — роняет."""
    outcome, words = judge_service(scripts_dir, db, deep)
    if outcome == "fail":
        # самое опасное состояние: службы нет или она негодна, а отказ записи мимо службы ВКЛЮЧЁН — писать нечем.
        g_out, _g_words = judge_guard(scripts_dir, db)
        if g_out in ("ok", "previous"):
            words = (f"{words}; при этом отказ записи мимо службы ВКЛЮЧЁН, писать в контуре сейчас нечем; "
                     f"снять: {remove_command(scripts_dir, db)}")
        return outcome, words
    if outcome != "ok":
        return outcome, words
    g_out, g_words = judge_guard(scripts_dir, db)
    r_out, r_words = judge_rules_status(scripts_dir, db)
    fails = []
    if g_out == "broken":
        fails.append(g_words)
    if g_out == "unread":
        fails.append(f"{g_words}; состояние отказа записи мимо службы НЕ измерено, поэтому проверка не может сказать «прошла»")
    if r_out in ("missing", "absent", "unread"):
        fails.append(r_words)
    if fails:
        return "fail", "; ".join(fails)
    tail = ""
    if g_out == "ok":
        tail += f"; {g_words}"
    if r_out == "ok":
        tail += f"; {r_words}"
    if g_out in ("off", "previous"):
        return "ok", f"{words}{tail}" + chr(10) + g_words
    return "ok", f"{words}{tail}"


def judge_rules_status(scripts_dir, db) -> tuple[str, str]:
    """(исход, слова) для поля статуса и CHECK по нему у таблицы rules: «ok» · «missing» · «absent» (таблицы нет) ·
    «unread» (база не читается) · «skip» (в выпуске mezo_wall.py такой проверки нет — не судим)."""
    scripts_dir, db = Path(scripts_dir), Path(db)
    wall = _load_wall(scripts_dir)
    if not hasattr(wall, "rules_status_check"):
        return "skip", ""
    try:
        con = _open(db)
        try:
            out, words = wall.rules_status_check(con)
        finally:
            con.close()
    except sqlite3.Error as e:
        return "unread", f"поле статуса и CHECK у таблицы rules НЕ измерены: база не читается ({e.__class__.__name__}: {e})"
    if out == "absent":
        return "absent", f"{words}: поле статуса и CHECK по нему не измерены, проверка не может сказать «прошла»"
    return out, words


def judge_service(scripts_dir, db, deep: bool = False) -> tuple[str, str]:
    """Часть суда о службе: «ok» · «absent» (в выпуске службы нет) · «fail»."""
    scripts_dir, db = Path(scripts_dir), Path(db)
    if not (scripts_dir / "mezo_wall.py").is_file():
        return "absent", "в этом выпуске службы нет (mezo_wall.py рядом нет) — проверять нечего"
    wall = _load_wall(scripts_dir)
    wall_dir = db.resolve().parent / "wall"
    try:
        exe = wall._from_current(wall_dir, "контур")
    except wall.WallError as e:
        return "fail", f"служба не установлена — {REDO} ({e})"
    try:
        stamp = wall.verify_folder(exe.parent)
        if deep:
            wall.self_check(exe)
    except wall.WallError as e:
        return "fail", f"сборка службы не цела: {e}; {REDO}"
    # глазами клиента: служба, поставленная не туда, где её ищут скрипты этого каталога, для них отсутствует.
    # Скрипты в дереве пакета ищут сборку своего дерева, а не службу контура, — там сличать нечего.
    if wall.tree_service_dir(scripts_dir) is None:
        try:
            wall.client_sees(scripts_dir, exe)
        except wall.WallError as e:
            return "fail", str(e)
    try:
        con = _open(db)
        try:
            row = con.execute("SELECT value FROM meta WHERE key='wall_digest'").fetchone()
        finally:
            con.close()
    except sqlite3.Error as e:
        return "fail", f"база не читается ({e.__class__.__name__}: {e})"
    if row is None or not row[0]:
        return "fail", (f"служба стоит (сборка {exe.parent.name}), но в meta нет ключа wall_digest — запиши его: "
                        f"{REDO} (он пишет ключ и при ненужных файлах)")
    if row[0] != stamp["digest"]:
        return "fail", (f"отпечаток сборки {stamp['digest'][:wall.DIGEST_SHORT]} не равен meta.wall_digest "
                        f"{str(row[0])[:wall.DIGEST_SHORT]}; {REDO}")
    return "ok", (f"служба стоит: сборка {exe.parent.name}, файлов {len(stamp['files'])}, отпечаток равен "
                  f"meta.wall_digest" + (", самопроверка сошлась" if deep else ""))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="служба установлена")
    ap.add_argument("--db", default=None)
    ap.add_argument("--deep", action="store_true", help="плюс самопроверка службы")
    a = ap.parse_args(argv)
    if a.db:
        db = Path(a.db)
    else:
        import mezo_paths
        db = Path(mezo_paths.default_db(__file__))
    reading, reading_words = judge_reading(HERE, db)
    if reading == "fail":
        print(f"⛔ {reading_words}")
        return 1
    outcome, words = judge(HERE, db, a.deep)
    mark = "⛔" if outcome == "fail" else "✅"
    # слова могут нести вторую строку («⚠️ …» — отказ записи не включён): итог — первая строка, предупреждение — между
    head, _, warn = words.partition("\n")
    line = f"{mark} {head}"
    print(line)                  # итог в первой строке
    if warn:
        print(warn)              # строка на ⚠️: общий прогон пробрасывает её в свой вывод
    if reading_words:
        print(f"{'⚠️' if reading == 'stale' else 'ℹ️'} {reading_words}")
    print(line)                  # и в последней: общий прогон берёт последнюю
    return 1 if outcome == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
