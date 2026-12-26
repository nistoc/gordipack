# -*- coding: utf-8 -*-
# SURFACES: phoenix
"""guard-phoenix-volume.py — какие разделы памяти ролей велики и какой командой их разгрузить.

ЗАМЕР-ОСНОВАНИЕ (27.08): раздел «состояние» держал 340 КБ на девять ролей — свежее
тонет в старом, а роль при пробуждении платит за это местом в окне чтения.

⚖️ ОБЪЁМ — СВЕДЕНИЕ, А НЕ ПРОВАЛ. Правило memory-hot-and-archive называет число целью, а не запретом,
поэтому измеренная память — всегда код 0, большой раздел назван строкой «ℹ️». Прежде здесь был код 1 с
советом укоротить раздел, и роли резали слова, чтобы проверка замолчала: число сходилось, а право или
обязательство из памяти исчезало.
⚖️ СОВЕТ ОДИН: унести куски в архив. Перенос не теряет ни знака, архив ищется тем же поиском. Укорачивать
память ради числа эта программа не советует никогда.
Код 2 — мерить нечего или память не прочитана: это «не проверено», а не «в порядке».
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_read   # noqa: E402 — чтение базы через службу

LIMIT = 20_000          # знаков на раздел; порог назван ЧИСЛОМ и здесь, и в приёмке
ARCHIVE_TOOL = Path(__file__).resolve().with_name("memory-archive.py")   # лежит рядом и в пакете, и в контуре

# ── ПОРОГ РОЛИ — ИЗ ПРАВИЛА, А НЕ ЧИСЛОМ В КОДЕ (карточка 786) ───────────────────────────
# 🩸 ЗАМЕР @STUD (записка #6481): 199 792 знака на роль при цели правила около 28 000 и ноле
# раздутых разделов — проверка молчала полностью: она судит РАЗДЕЛ, а окно чтения платится за
# РОЛЬ (семь разделов подряд). Раздел 16 000 × шесть = 96 000, и признака нет ни одного.
# ⚖️ Число роли живёт в теле правила memory-hot-and-archive («роль около 28 000»), его хозяин —
# свод, а не этот файл: вписанное сюда число протухло бы молча при смене правила.
# Достаём ЗАПРОСОМ к таблице правил названным образцом ниже. Образец ловит только слова
# «роль около <число>»: «раздел около 4 000» его не касается, а «роль — около семи разделов»
# числа не несёт — это третий исход, а не молчаливое число по умолчанию.
ROLE_RULE_KEY = "memory-hot-and-archive"
ROLE_LIMIT_RE = re.compile(
    r"роль\s*[—–-]?\s*около\s+(\d{1,3}(?:[\s  ]\d{3})+|\d+)(?!\d)")


def role_limit(con):
    """(порог роли в знаках | None, причина). Причина непуста, только когда порога нет.

    Три исхода, и все три видны читающему: число найдено · правила нет (или оно не действует,
    или таблицы правил нет) · правило есть, но числа роли в нём нет. Беда чтения — тоже «не найден»."""
    try:
        row = con.execute("SELECT body FROM rules WHERE rule_key = ? AND status = 'active'",
                          (ROLE_RULE_KEY,)).fetchone()
    except sqlite3.Error as e:
        return None, f"таблица правил не читается ({e})"
    if not row or not row[0]:
        return None, f"действующего правила {ROLE_RULE_KEY} в базе нет"
    m = ROLE_LIMIT_RE.search(row[0])
    if not m:
        return None, f"в теле правила {ROLE_RULE_KEY} нет числа после слов «роль около»"
    return int(re.sub(r"\D", "", m.group(1))), ""


def move_command(role, section) -> str:
    """Готовая команда просмотра кусков раздела: путь — от места этого файла, с пробелом — в кавычках."""
    tool = ARCHIVE_TOOL.as_posix()
    tool = f'"{tool}"' if " " in tool else tool
    return f"python {tool} --role {role} --section {section} --preview"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=None)
    ap.add_argument("--limit", type=int, default=LIMIT)
    a = ap.parse_args()
    db = Path(a.db) if a.db else mezo_paths.live_db()
    try:
        con = mezo_read.connect(db, __file__, check=True)
        rows = con.execute("SELECT role, section, LENGTH(body) AS n FROM phoenix "
                           "ORDER BY n DESC").fetchall()
        rlimit, rwhy = role_limit(con)
        con.close()
    except sqlite3.Error as e:
        print(f"⛔ память не прочитана ({e}) — НЕ ПРОВЕРЕНО, это не «чисто»")
        return 2
    if not rows:
        print("⛔ в памяти НОЛЬ разделов — мерить нечего (это не «чисто»)")
        return 2
    fat = [(r, s, n) for r, s, n in rows if n > a.limit]
    total = sum(n for _r, _s, n in rows)
    print(f"разделов памяти: {len(rows)} · всего {total // 1024} КБ · "
          f"порог {a.limit} знаков на раздел · раздутых: {len(fat)}")
    for r, s, n in fat:
        print(f"ℹ️ [{r} · {s}] {n} знаков — унеси отработанные куски в архив: {move_command(r, s)}")
    # СУММА ПО РОЛИ (карточка 786): окно чтения платится за роль целиком. Тоже сведение: число
    # правила — цель, и общий прогон (guard-all) из-за него не проваливается.
    sums: dict = {}
    for r, _s, n in rows:
        cnt, tot, big = sums.get(r, (0, 0, 0))
        sums[r] = (cnt + 1, tot + n, big + (1 if n > a.limit else 0))
    if rlimit is None:
        print(f"ℹ️ порог роли в правиле не найден — сумма по роли НЕ судится ({rwhy})")
    else:
        over = sorted(((t, r, c, b) for r, (c, t, b) in sums.items() if t > rlimit), reverse=True)
        print(f"ℹ️ порог роли из правила {ROLE_RULE_KEY}: {rlimit} знаков на все разделы роли · "
              f"ролей выше него: {len(over)} из {len(sums)}")
        for t, r, c, b in over:
            print(f"ℹ️ [{r}] сумма по роли {t} знаков при пороге роли {rlimit} "
                  f"(в {t / rlimit:.1f} раза выше) · разделов {c}, раздутых {b} — окно чтения "
                  f"платится за роль целиком; это цель правила, а не запрет")
    if not fat:
        print("✅ раздутых разделов нет")
    else:
        # 🩸 04.09: «ошибка + код 1 + совет укоротить» читалась как ОТКАЗ ЗАПИСИ — роль четверо суток
        # резала слова, чтобы «влезть», хотя запись проходила всегда. Поэтому сказано прямо, что это
        # сведение, что делать и чего делать НЕ надо.
        print("ℹ️ Это сведение, а не провал и не запрет: сохранение проходит при любом объёме. Команда выше "
              "показывает куски, перенос — она же с --move <номера> вместо --preview; слова ради числа не режь.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
