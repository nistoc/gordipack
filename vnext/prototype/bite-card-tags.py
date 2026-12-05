#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: форма меток карточки проверяется на входе (карточка #447).

Предмет — разбор --tags в подкоманде add инструмента карточек: единственная форма
«a,b,c»; JSON и мусор отклоняются СО СЛОВОМ (не оборачиваются второй раз); пустые
метки отклоняются; пробел у запятой обрезается с предупреждением. Всё на СТЕНДЕ
из живой схемы; живая база не открывается на запись.

ПРОГНОЗЫ, НАЗВАННЫЕ ДО ПРОГОНОВ (судов 8, красных жду 0):
  ①  'a,b' ............. rc 0 · в базе ["a","b"] · предупреждения НЕТ (встречный ①)
  ②  '["a", "b"]' ...... ОТКАЗ со словом «похож на JSON» · карточка НЕ заведена
  ③  '[[[' ............. ОТКАЗ со словом · карточка НЕ заведена (мусор)
  ④  'a, b' ............ rc 0 · в базе ["a","b"] · СЛОВО «пробелы… обрезаны»
  ⑤  'один тег' ........ rc 0 · в базе ["один тег"] (пробел ВНУТРИ метки законен)
  ⑥  'a,,b' ............ ОТКАЗ со словом «пустая метка»
  ⑦  без --tags ........ rc 0 · в базе [] — отсутствие меток законно
  Р1 обратный ход ...... проверка JSON ослеплена → случай ② на копии ПАДАЕТ:
                         JSON снова принят и обёрнут второй раз — беда вернулась
                         Способ (этап Э4, карточка #806): форму меток судит служба (тело
                         «backlog-write» на C#, BacklogWriteBody.Add.cs) — проверка снимается
                         в КОПИИ её исходников, копия собирается и подставляется копии клиента
                         (mezo_stand.build_broken_service, point_client_to). Якорь не нашёлся
                         или копия не собралась — Р1 «НЕ ЗАПУСТИЛАСЬ», это провал, а не «поймана»

Зовут так:
    python <КОНТУР>/vnext-tools/bite-card-tags.py
⚠️ при живом объявлении о правке backlog.py зови с MEZO_ROLE=<твоя роль>.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_target  # noqa: E402

import mezo_stand

# ═══ Класс карточки #454 (TAXO): испытуемый механизм через ВЫБОР КОПИИ, не жёстко
# из живого. MEZO_SCRIPTS_ROOT действует; MEZO_FORBID_LIVE=1 без подмены — отказ
# «НЕ ЗАПУСТИЛАСЬ» до стенда.
# ⚖️ ГРАНИЦА: испытуемый — backlog.py; стенд и схема живой базы (mode=ro) — опыт.
BACKLOG = mezo_target.script("backlog.py")
print(f"⚖️ испытуется: {mezo_target.label()}")

ТАБЛИЦЫ = ("backlog", "backlog_events", "tracks", "roles", "role_rights",
           "role_skill", "rules", "role_status")


def чистая_база(путь: pathlib.Path) -> None:
    живая = sqlite3.connect(f"file:{mezo_paths.live_db().as_posix()}?mode=ro", uri=True)
    ддл = [r[0] for r in живая.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name IN "
        f"({','.join('?' * len(ТАБЛИЦЫ))})", ТАБЛИЦЫ)]
    живая.close()
    if len(ддл) != len(ТАБЛИЦЫ):
        raise SystemExit(f"ПРИЁМКА НЕ СОСТОЯЛАСЬ: {len(ддл)} таблиц из {len(ТАБЛИЦЫ)}")
    con = sqlite3.connect(str(путь))
    for s in ддл:
        con.execute(s)
    con.commit()
    con.close()


def зов(инструмент: pathlib.Path, *args: str, окружение=None) -> tuple[int, str]:
    env = dict(os.environ)
    if окружение:
        env.update(окружение)
    p = subprocess.run([sys.executable, str(инструмент), *args],
                       capture_output=True, text=True, encoding="utf-8",
                       timeout=60, env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def weaken(client, folder, edits):
    """Копия клиента, которой подставлена служба с нарочной поломкой. Вернуть путь копии.

    Этап Э4 (карточка #806): тело инструмента карточек исполняет служба на C#, backlog.py — тонкий
    клиент, правка его текста ничего не ломает. Поломка делается в КОПИИ исходников службы:
    edits — список (файл в GordiWall, якорь, замена), якорь обязан встретиться ровно один раз.
    Копия собирается и подставляется копии клиента в folder (файл wall-origin.txt рядом с ней);
    соседей клиент по-прежнему берёт по PYTHONPATH из каталога испытуемого.
    Якорь не нашёлся или копия не собралась — mezo_stand.BrokenServiceRefused."""
    folder.mkdir()
    copy = folder / client.name
    shutil.copyfile(client, copy)
    exe = mezo_stand.build_broken_service(client, edits, folder / "wall")
    mezo_stand.point_client_to(folder, exe)
    return copy


def main() -> int:
    d = mezo_stand.new("card-tags-")
    db = d / "stand.db"
    чистая_база(db)
    провалы: list[str] = []
    судов = 0

    def суд(имя, условие, след=""):
        nonlocal судов
        судов += 1
        print(f"{'✅' if условие else '🔴'} {имя}")
        if not условие:
            провалы.append(имя)
            if след:
                print(f"   след: {след[:400]}")

    def добавить(теги, инструмент=BACKLOG, окружение=None):
        args = ["--db", str(db), "add", "--role", "STUB1", "--title", "проба меток",
                "--body", "т", "--done-when", "к"]
        if теги is not None:
            args += ["--tags", теги]
        return зов(инструмент, *args, окружение=окружение)

    def последние_метки():
        con = sqlite3.connect(str(db))
        row = con.execute("SELECT tags FROM backlog ORDER BY id DESC LIMIT 1").fetchone()
        con.close()
        return json.loads(row[0]) if row else None

    def счёт():
        con = sqlite3.connect(str(db))
        n = con.execute("SELECT COUNT(*) FROM backlog").fetchone()[0]
        con.close()
        return n

    # ── ① обычные метки: как раньше, без слова ─────────────────────────────────
    rc, out = добавить("a,b")
    суд("① 'a,b': принято, в базе [\"a\",\"b\"], предупреждения нет",
        rc == 0 and последние_метки() == ["a", "b"] and "обрезаны" not in out, out)

    # ── ② JSON: отказ со словом, карточка НЕ заведена ──────────────────────────
    было = счёт()
    rc, out = добавить('["a", "b"]')
    суд("② JSON-форма: ОТКАЗ со словом «похож на JSON», карточка не заведена",
        rc != 0 and "похож на JSON" in out and "a,b,c" in out and счёт() == было, out)

    # ── ③ мусор '[[[': отказ со словом ─────────────────────────────────────────
    было = счёт()
    rc, out = добавить("[[[")
    суд("③ мусор '[[[': ОТКАЗ со словом, карточка не заведена",
        rc != 0 and "похож на JSON" in out and счёт() == было, out)

    # ── ④ пробел у запятой: принято, обрезано, СО СЛОВОМ ───────────────────────
    rc, out = добавить("a, b")
    суд("④ 'a, b': принято, пробел обрезан, слово «обрезаны» напечатано",
        rc == 0 and последние_метки() == ["a", "b"] and "обрезаны" in out, out)

    # ── ⑤ пробел ВНУТРИ метки законен ──────────────────────────────────────────
    rc, out = добавить("один тег")
    суд("⑤ 'один тег': принято одной меткой, слова нет",
        rc == 0 and последние_метки() == ["один тег"] and "обрезаны" not in out, out)

    # ── ⑥ пустая метка между запятыми: отказ со словом ─────────────────────────
    было = счёт()
    rc, out = добавить("a,,b")
    суд("⑥ 'a,,b': ОТКАЗ со словом «пустая метка», карточка не заведена",
        rc != 0 and "пустая метка" in out and счёт() == было, out)

    # ── ⑦ без --tags: законно, метки пустые ────────────────────────────────────
    rc, out = добавить(None)
    суд("⑦ без --tags: принято, в базе []",
        rc == 0 and последние_метки() == [], out)

    # ── Р1 обратный ход: проверка JSON ослеплена — порча возвращается ──────────
    # Этап Э4 (карточка #806): форму меток судит служба (BacklogWriteBody.Add.cs, ParseTags). Условие
    # отказа заменяется на такое, что не выполняется никогда, но не постоянно: постоянное «ложь»
    # сборка службы не пропускает (недостижимый код у неё — ошибка).
    try:
        к_р1 = weaken(BACKLOG, d / "weak-r1", [(
            "BacklogWriteBody.Add.cs",
            "if (raw[0] is '[' or '{')",
            "if (raw.Length < 0)")])
    except mezo_stand.BrokenServiceRefused as e:
        к_р1 = None
        судов += 1
        провалы.append("Р1 не запустилась")
        print(f"🔴 Р1 НЕ ЗАПУСТИЛАСЬ — ОБРАТНЫЙ ХОД (проверка ослеплена): {e}. "
              "Это НЕ «защита цела» и НЕ «поймана».")
    if к_р1 is not None:
        rc, out = добавить('["a", "b"]', инструмент=к_р1,
                           окружение={"PYTHONPATH": str(BACKLOG.parent)})
        метки_р1 = последние_метки()
        суд("Р1 проверка ослеплена: JSON снова принят и обёрнут — беда карточки #447 вернулась",
            rc == 0 and метки_р1 and метки_р1[0].startswith("["),
            f"rc={rc} метки={метки_р1}")

    print("-" * 76)
    if провалы:
        print(f"🔴 ПРИЁМКА: {судов - len(провалы)} из {судов}, провалено: "
              + " · ".join(провалы))
        return 1
    print(f"✅ ПРИЁМКА: {судов} из {судов} — форма меток судится на входе, отказ говорит "
          f"словом, обратный ход возвращает порчу")
    return 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
