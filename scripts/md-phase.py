r"""
md-phase.py — фаза перехода md → база в ЭТОМ контуре: показать и записать (признак meta.md_phase).

ЗАЧЕМ (issue #37 пакета, 2026-10-28). Шапка read-phoenix.py выбирала блок про md по одному
НАЛИЧИЮ правила md-to-sqlite-phased-cutover и всегда печатала «источник правды — БД» и «при
расхождении верь БД». Контур-потребитель с этим правилом на Фазе 1 (двойная запись, md главный)
получал в одном выводе состояние Фазы 4 — противоположное своему. Теперь фаза — явный признак
в таблице meta: шапка read-phoenix.py читает его (функция md_phase() там же), а пишет его
только этот инструмент. Что значит каждая фаза в контуре — в самом правиле; инструмент значений
не толкует, он хранит число и показывает, что из него напечатает шапка.

Базу читает и пишет служба контура (mezo_read.py, отметки md-phase и md-phase-clear): строка meta и строка журнала правок
ложатся одной транзакцией. Холостой прогон отметку не зовёт вовсе.

ЗАПУСК:
    python <КОНТУР>/.mezosync/scripts/md-phase.py                         # показать
    python <КОНТУР>/.mezosync/scripts/md-phase.py --set 4 --actor COORD   # записать фазу 1–4
    python <КОНТУР>/.mezosync/scripts/md-phase.py --clear --actor COORD   # убрать признак
    --dry-run — выполнить всё и НЕ сохранить.

Запись — строкой в meta и строкой в audit_log (action md_phase_set или md_phase_clear,
target meta.md_phase, diff «было → стало»). Рука — флаг --actor или MEZO_ROLE; умолчания нет:
фаза меняет первый экран каждой роли, и запись без имени в журнале правок не объяснить.

КОДЫ: 0 — показано или записано (в том числе «уже записано, менять нечего») · 1 — базы нет по
пути (--db или рядом со скриптом): отказ общего разбора пути или открытия файла, файл не создаётся ·
2 — отказ словами, база не тронута: фаза не из 1–4 · правила перехода в базе нет или оно снято
(фаза без правила шапке не нужна, и запись учила бы, что переход идёт) · рука не названа · нет
таблицы meta · 69 — службы контура нет или она отказала, причина в потоке ошибок.
"""

import argparse
import atexit
import importlib.util
import os
import sqlite3
import sys
from pathlib import Path

from mezo_paths import resolve_db   # R15a: путь к БД — от расположения скрипта, не от CWD
import dryrun
import mezo_read

HERE = Path(__file__).resolve().parent

# Признак и его толкование для шапки — ИЗ read-phoenix.py, а не переписаны здесь: два места
# с одним и тем же разбором разъехались бы молча при первой правке. main() у него под
# `if __name__ == "__main__"`, импорт только заводит имена (тот же приём, что в find-phoenix.py).
_spec = importlib.util.spec_from_file_location("_md_phase_read_phoenix", HERE / "read-phoenix.py")
_read_phoenix = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_read_phoenix)
MD_RULE = _read_phoenix.MD_RULE
MD_PHASE_KEY = _read_phoenix.MD_PHASE_KEY
PHASES = ("1", "2", "3", "4")


def refuse(text: str):
    # код 2, а не 1: sys.exit(строка) выходит единицей, и отказ сливался бы с поломкой
    print(f"⛔ ЗАПИСЬ НЕ СДЕЛАНА — {text}\n   База не тронута.", file=sys.stderr)
    sys.exit(2)


def rule_state(conn) -> str:
    """'active' · 'нет' · иное значение status (снято) — у ЭТОЙ базы, не из памяти."""
    try:
        row = conn.execute("SELECT status FROM rules WHERE rule_key = ?", (MD_RULE,)).fetchone()
    except sqlite3.OperationalError:
        return "нет"
    if not row:
        return "нет"
    return row[0] or "active"


def stored_value(conn):
    """Значение meta.md_phase как оно лежит в базе; None — строки нет; False — таблицы meta нет."""
    try:
        got = conn.execute("SELECT value FROM meta WHERE key = ?", (MD_PHASE_KEY,)).fetchone()
    except sqlite3.OperationalError:
        return False
    return got[0] if got else None


def header_line(conn) -> str:
    """Что шапка read-phoenix.py напечатает о md — её же строки из phase_parts(), а не пересказ.

    🪤 Здесь стоял свой словарь «фаза → строка»: вторая копия текста шапки. Сегодня она была
    верна, но правка блока в read-phoenix.py оставила бы показ прежним молча — ни один случай
    приёмки их не связывал (замечание приёмки PR 55). Берутся две первые строки блока о md и
    первая фраза строки о расхождении — ровно то, что роль увидит в шапке.
    """
    phase, _why = _read_phoenix.md_phase(conn)
    if phase is None:
        state = rule_state(conn)
        if state == "нет":
            return "строки про md нет: правила перехода в этой базе нет, фаза шапке не нужна"
        return f"строки про md нет: правило перехода снято (status = {state})"
    parts = _read_phoenix.phase_parts(conn)
    md = [ln.strip() for ln in parts["md"].replace("{s}", HERE.as_posix()).splitlines() if ln.strip()]
    trust = " ".join(parts["trust"].split())
    stops = [i for i in (trust.find(". "), trust.find(": ")) if i > 0]
    if stops:
        trust = trust[:min(stops)].rstrip(".:") + "."
    return "\n      ".join(md[:2] + [trust])


def pick_actor(flag) -> str:
    name = (flag or "").strip() or (os.environ.get("MEZO_ROLE") or "").strip()
    if not name:
        refuse("не названа рука: от чьего имени запись попадёт в журнал правок.\n"
               "   Назови её флагом --actor <РОЛЬ> или переменной среды MEZO_ROLE=<РОЛЬ>.")
    return name.upper()


def show(conn, db):
    state = rule_state(conn)
    value = stored_value(conn)
    rule_text = {"active": "действует", "нет": "в базе нет"}.get(state, f"снято (status = {state})")
    if value is False:
        value_text = "таблицы meta в базе нет"
    elif value is None:
        value_text = "не записан"
    else:
        value_text = str(value)
    print(f"📝 фаза перехода md → база (признак meta.{MD_PHASE_KEY}) · база: {db}")
    print(f"   правило {MD_RULE} ... {rule_text}")
    print(f"   признак meta.{MD_PHASE_KEY} ... {value_text}")
    print(f"   шапка read-phoenix.py печатает: {header_line(conn)}")
    # 🪤 условие стояло на самом значении (нет строки · нет таблицы · пусто) и молчало при «abc»,
    # хотя шапка в том же состоянии говорит «ФАЗА НЕ ЗАПИСАНА» и даёт команду записи (замечание
    # приёмки PR 55). Судит тот же разбор, что и шапка: фаза не понята — значит, записать.
    phase, _why = _read_phoenix.md_phase(conn)
    if state == "active" and phase == "unknown":
        if value is False:
            print("   ⚠️ записать фазу некуда: таблицы meta в базе нет (база не по схеме пакета?)")
        else:
            print(f"   👉 записать: python {HERE.as_posix()}/md-phase.py --set <1–4> --actor <РОЛЬ>")


class AsWritten:
    """База, в которой признак фазы уже такой, каким его сделала бы запись: холостой прогон печатает по ней ту же шапку."""

    def __init__(self, conn, value):
        self.conn, self.value = conn, value

    def execute(self, sql, params=()):
        if params == (MD_PHASE_KEY,):
            return self.conn.execute("SELECT :value WHERE :value IS NOT NULL", {"value": self.value})
        return self.conn.execute(sql, params)


def write(conn, dry, value, actor):
    """Записать фазу (None — убрать признак). Возврат: (номер строки журнала правок, база для показа шапки)."""
    if dry:
        row = conn.execute("SELECT coalesce(max(id), 0) + 1 FROM audit_log").fetchone()[0]
        return row, AsWritten(conn, value)
    done = conn.mark("md-phase-clear", actor=actor) if value is None else conn.mark("md-phase", actor=actor, value=value)
    return done["results"][0][0][0], conn


def set_phase(conn, raw, actor_flag, dry):
    value = (raw or "").strip()
    if value not in PHASES:
        refuse(f"фаза «{raw}» не из 1, 2, 3, 4.")
    state = rule_state(conn)
    if state != "active":
        why = "в базе нет" if state == "нет" else f"снято (status = {state})"
        refuse(f"правило {MD_RULE} {why}: фаза без правила шапке не нужна, а запись учила бы,\n"
               "   что переход идёт. Сначала правило (set-rule.py), потом фаза.")
    old = stored_value(conn)
    if old is False:
        refuse("таблицы meta в базе нет — признак хранить негде (база не по схеме пакета?).")
    actor = pick_actor(actor_flag)
    if old is not None and str(old).strip() == value:
        print(f"✅ уже записано: meta.{MD_PHASE_KEY} = {value} — менять нечего, журнал правок не тронут")
        print(f"   шапка read-phoenix.py печатает: {header_line(conn)}")
        return
    was = "—" if old is None else str(old)
    row, conn = write(conn, dry, value, actor)
    print(f"✅ записано: meta.{MD_PHASE_KEY} = {value} (было: {was}) · рука: {actor} · "
          f"строка журнала правок {row}")
    print(f"   шапка read-phoenix.py печатает: {header_line(conn)}")
    print("   Текст шапки сменился — каждая роль увидит её целиком при следующем чтении своей памяти.")


def clear_phase(conn, actor_flag, dry):
    old = stored_value(conn)
    if old is False:
        refuse("таблицы meta в базе нет — убирать нечего и негде.")
    if old is None:
        print(f"✅ признака meta.{MD_PHASE_KEY} в базе нет — убирать нечего, журнал правок не тронут")
        return
    actor = pick_actor(actor_flag)
    row, conn = write(conn, dry, None, actor)
    print(f"✅ убрано: meta.{MD_PHASE_KEY} (было: {old}) · рука: {actor} · строка журнала правок {row}")
    print(f"   шапка read-phoenix.py печатает: {header_line(conn)}")


def main():
    ap = argparse.ArgumentParser(
        description="Фаза перехода md → база в этом контуре (признак meta.md_phase): показать, "
                    "записать, убрать. Её читает шапка read-phoenix.py.")
    ap.add_argument("--db", default=None, help="путь к mezosync.db (по умолчанию — рядом со скриптом)")
    what = ap.add_mutually_exclusive_group()
    what.add_argument("--set", dest="set_to", metavar="ФАЗА", help="записать фазу: 1, 2, 3 или 4")
    what.add_argument("--clear", action="store_true", help="убрать признак фазы")
    ap.add_argument("--actor", default=None, help="кто пишет (для --set и --clear); иначе MEZO_ROLE")
    dryrun.add_argument(ap)
    args = ap.parse_args()

    db = str(resolve_db(args.db, __file__))
    dry = args.dry_run and (args.set_to is not None or args.clear)
    if dry:
        print(dryrun.BANNER, file=sys.stderr)
    try:
        conn = mezo_read.connect(db, __file__)
    except sqlite3.OperationalError:
        sys.exit(f"ERR: БД не найдена: {db}")
    if dry:
        atexit.register(dryrun._finish, conn)
    if args.set_to is not None:
        set_phase(conn, args.set_to, args.actor, dry)
    elif args.clear:
        clear_phase(conn, args.actor, dry)
    else:
        show(conn, db)


if __name__ == "__main__":
    main()
