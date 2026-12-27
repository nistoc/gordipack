"""
stats.py — снимок статистики mezosync.db для COORD (периодический сбор).

Использование:
    python <КОНТУР>/.mezosync/scripts/stats.py
    python <КОНТУР>/.mezosync/scripts/stats.py --since-min 50   # активность за окно
    python <КОНТУР>/.mezosync/scripts/stats.py --json           # машинный вывод
    python <КОНТУР>/.mezosync/scripts/stats.py --record         # + записать снимок в stats_log

Ничего не мутирует в messages/rules/phoenix. С --record добавляет строку в
служебную таблицу stats_log (создаётся при первом вызове) — чтобы видеть динамику.
Базу читает и пишет служба контура (mezo_read.py, отметка stats); службы нет — код 69 и причина.
"""

import argparse
import datetime
import json
import sqlite3
import sys
from pathlib import Path

import mezo_read
from mezo_paths import resolve_db   # R15a: путь к БД — от расположения скрипта, не от CWD


# карточка #384 (слово владельца 29.08.2026): показ «UTC (местное)» вернулся — ОДНИМ
# местом, модулем local_time.py (зона host OS на дату записи; хранение — только UTC).
# NB для преемника: здесь стояло надгробие с разбором ДВУХ ошибок гарда, из-за которых
# прежняя конвертация пережила запрет («грeп с head-12» и «фильтр выбросил искомое») —
# разбор целиком живёт в шапке guard-utc.py, он и есть причина, почему гард — скрипт.
try:
    from local_time import utc_to_local
except Exception:  # noqa: BLE001 — без модуля счётчики живут: прежний показ «только UTC»
    def utc_to_local(s, tz=None):
        return f"{s} UTC" if s else "—"


def main():
    p = argparse.ArgumentParser(description="Снимок статистики mezosync.db")
        # R15a довезён 27.07 (замер PROTO #2867: справка не может обещать то, чего
    # механизм не умеет). Проверка готовности — ПРОГОН из чужого каталога.

    p.add_argument("--db", default=None, help="Путь к mezosync.db (по умолчанию — рядом со скриптом)")
    p.add_argument("--since-min", type=int, default=50, help="Окно активности, минут")
    p.add_argument("--json", action="store_true", help="Машинный JSON вместо таблицы")
    p.add_argument("--record", action="store_true", help="Записать снимок в stats_log")
    args = p.parse_args()
    args.db = str(resolve_db(args.db, __file__))   # R15a: от расположения скрипта

    db_path = Path(args.db)
    if not db_path.exists():
        print(f"ERR: БД не найдена: {db_path}", file=sys.stderr)
        sys.exit(1)

    conn = mezo_read.connect(db_path, __file__)
    s = collect(conn, args.since_min)

    if args.record:
        conn.mark("stats", snapshot=json.dumps(s, ensure_ascii=False))

    conn.close()

    if args.json:
        print(json.dumps(s, ensure_ascii=False, indent=2))
    else:
        _print_human(s, args.since_min)


def _q1(conn, sql, params=()):
    try:
        row = conn.execute(sql, params).fetchone()
        return row[0] if row else None
    except sqlite3.OperationalError:
        return None


def _rows(read):
    """Строки именованного запроса; таблицы в этой базе нет — пусто."""
    try:
        return read().fetchall()
    except sqlite3.OperationalError:
        return []


def collect(conn, since_min):
    group = next((value for (value,) in _rows(lambda: conn.named("meta-value", key="group_name"))), None) or "?"
    # ⚡ Вся лента, с архивом: статистика меряет контур ЗА ВСЁ ВРЕМЯ, и перенос старых записок в архив
    # не должен показывать «лента усохла» (карточка #538 шаг ③).
    authors = _rows(lambda: conn.named("feed-authors-all"))
    total_msg = sum(notes for _role, notes, *_ in authors)
    roles = len(_rows(lambda: conn.named("feed-authors-live")))
    rules = len(_rows(lambda: conn.named("rule-list")))

    recent = sum(n for (n,) in _rows(lambda: conn.named("feed-recent-count", minutes=int(since_min))))

    # per-role: всего сообщений + время последней ноты (liveness)
    per_role = {role: {"messages": cnt, "last": last} for role, cnt, last in authors}

    # ошибки двойной записи — по всей ленте: незакрытая не гаснет от возраста (карточка #538 шаг ③).
    # ⚡ Поле resolved — шестое в строке запроса
    resolved = [row[5] for row in _rows(lambda: conn.named("feed-write-errors"))]
    dwerr_open, dwerr_total = sum(not done for done in resolved), len(resolved)

    # phoenix — сохранённая память ролей
    phoenix_cnt = _q1(conn, "SELECT COUNT(*) FROM phoenix") or 0

    # отметки прочитанного — отставание ролей
    max_id = next((last or 0 for (last,) in _rows(lambda: conn.named("feed-last-live", not_by=None))), 0)
    cursors = {}
    for name, last, _at in _rows(lambda: conn.named("feed-marks", role=None)):
        # В read_cursors живут ДУБЛИ ПО РЕГИСТРУ: живые 'COORD'/'ING'… и мёртвые
        # 'coord'/'ing'… (last_read_id=0, реликт инициализации 2026-07-11 20:59).
        # SQLite сортирует BINARY ⇒ uppercase раньше lowercase ('C'=67 < 'c'=99), и при
        # слиянии через {k.upper(): v} мёртвый ноль ПЕРЕЗАТИРАЛ живой курсор ⇒ у всех
        # behind = max_id − 0. Метрика, по которой решают о продвижении фазы, показывала
        # ОБРАТНОЕ истине: скрывала и тех, кто уже перешёл, и тех, кто отстал.
        # Нашёл ING (#2029) живым фактом: догнал курсор до 0 — метрика не заметила.
        # ЛЕЧИМ КОРЕНЬ, А НЕ ДАННЫЕ (его же довод): удалить дубли — дисциплина, они
        # вернутся при следующей инициализации и метрика снова тихо соврёт. Складываем
        # по регистр-независимому ключу и берём МАКСИМУМ: ноль-дубль проигрывает
        # живой строке, а не затирает её.
        cursors[name.upper()] = max(last, cursors.get(name.upper(), last))
    cursors = {role: {"read": read, "behind": max_id - read} for role, read in sorted(cursors.items())}

    return {
        "group": group,
        "totals": {"messages": total_msg, "roles": roles, "rules": rules, "phoenix": phoenix_cnt},
        "recent_messages": recent,
        "per_role": per_role,
        "dwerr": {"open": dwerr_open, "total": dwerr_total},
        "cursors": cursors,
    }


def _print_human(s, since_min):
    t = s["totals"]
    print(f"📊 Группа: {s['group']}")
    print(f"   Сообщений: {t['messages']}  ·  Ролей: {t['roles']}  ·  Правил: {t['rules']}  ·  Phoenix: {t['phoenix']}")
    print(f"   Новых за {since_min} мин: {s['recent_messages']}")
    d = s["dwerr"]
    mark = "⚠️" if d["open"] else "✅"
    print(f"   Ошибки DWERR: {mark} open={d['open']} / total={d['total']}")
    print()
    print(f"   {'Роль':<8} {'Сообщ':>6} {'Отставание':>11}  Последняя нота")
    print("   " + "-" * 56)
    # writer_role бывает в верхнем регистре, reader_role — в нижнем; сливаем по UPPER.
    per_role = {k.upper(): v for k, v in s["per_role"].items()}
    cursors = {k.upper(): v for k, v in s["cursors"].items()}
    for r in sorted(set(per_role) | set(cursors)):
        pr = per_role.get(r, {})
        cur = cursors.get(r, {})
        msgs = pr.get("messages", 0)
        last = utc_to_local(pr.get("last"))
        behind = cur.get("behind", "—")
        print(f"   {r:<8} {msgs:>6} {str(behind):>11}  {last}")
    print("   (метки БД хранятся в UTC; в скобках — местное время машины запуска, карточка #384)")


if __name__ == "__main__":
    main()
