#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ПРИЁМКА: устаревание карточки требует ПРИЧИНЫ, причина видна В СПИСКЕ, цепочка связей — в show.

ПОВОД (карточка #86 ⑤⑥, замер 2026-08-14 09:34 UTC). Ворота «done без критерия» стояли,
а `dropped` проходил МОЛЧА — и подсказка отказа done сама направляла в эту дверь
(«Отменяешь? Это dropped — там критерий не нужен»). Слово владельца 07.08: объявлять
устаревшими — С ОБЪЯСНЕНИЕМ. Вторая половина: show печатал только ближайшего родителя,
потомков не печатал вовсе — «связи читаются одним запросом» не держалось.

⚖️ С ДВУХ СТОРОН СРАЗУ:
  · dropped БЕЗ причины — отказ, статус в базе не двигается;
  · dropped С причиной — проходит, и причина видна в СПИСКЕ, не только в истории;
  · старые dropped без причины печатают «НЕ ЗАПИСАНА» — честность, не молчание;
  · соседние ворота (done без критерия) и свободные переходы (blocked) НЕ сломаны.

⚠️ ЖИВАЯ БАЗА НЕ МУТИРУЕТСЯ: испытывается КОПИЯ. Скрипт — живой, через mezo_target.

НАРОЧНЫЕ ПОЛОМКИ (--selftest) — этап Э4, карточка #806. Тело backlog.py исполняет служба на C#
(тела «backlog-read» и «backlog-write»), сам скрипт — тонкий клиент: правка его текста ничего не
ломает, и живой скрипт самопроверка больше не переписывает. Каждая поломка делается в КОПИИ
исходников службы, копия собирается и подставляется копии клиента (mezo_stand.build_broken_service,
point_client_to); случаи гонятся на этой копии клиента. Якорь не нашёлся, копия не собралась или
клиент с поломкой не завёл пробную карточку — поломка «НЕ ЗАПУСТИЛАСЬ» и считается выжившей, а не
пойманной.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import mezo_paths
import mezo_stand  # подставная база — ТОЛЬКО через empty_db (Э6, карточка #680; до него — snapshot_db, #505/#659)
import mezo_target

BACKLOG = mezo_target.script("backlog.py")
LIVE_DB = mezo_paths.live_db()

CASES: list[tuple[str, bool, str]] = []
# Среда запуска испытуемого: None — как у вызывающего. Самопроверка ставит свою на время прогона по
# копии клиента: копия лежит вне контейнера и находит его только по переменной MEZO_CONTAINER.
RUN_ENV: dict | None = None


def case(name: str, ok: bool, detail: str = "") -> None:
    CASES.append((name, ok, detail))
    print(("✅ " if ok else "🔴 ") + name + (f"\n     {detail}" if detail else ""))


def run(db: Path, *args: str) -> tuple[int, str]:
    r = subprocess.run([sys.executable, str(BACKLOG), "--db", str(db), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=RUN_ENV)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def status_of(db: Path, cid: int) -> str:
    con = sqlite3.connect(db)
    row = con.execute("SELECT status FROM backlog WHERE id=?", (cid,)).fetchone()
    con.close()
    return row[0] if row else "—"


def main() -> int:
    CASES.clear()
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "copy.db"
        mezo_stand.empty_db(LIVE_DB, db)

        # Фикстурная карточка — своя, а не живой номер: живые номера закрываются этапами
        # и приёмка, впечатавшая номер, начала бы падать от чужой работы.
        rc, out = run(db, "add", "--role", "PROTO", "--title", "ЗОНД: устаревание с причиной",
                      "--body", "фикстура приёмки", "--done-when", "прогон этой же приёмки")
        m = re.search(r"backlog #(\d+)", out)
        if not m:
            print(f"🔴 НЕ ЗАПУСТИЛАСЬ: фикстурная карточка не завелась\n{out[:400]}")
            return 2
        cid = int(m.group(1))

        # ① БЕЗ причины — отказ, статус не двигается.
        rc, out = run(db, "status", str(cid), "dropped", "--actor", "PROTO")
        case("① dropped БЕЗ причины — ОТКАЗ", rc != 0 and "ПРИЧИНЫ НЕТ" in out,
             f"rc={rc}")
        case("①b статус в базе НЕ сдвинулся (отказ — не только текст)",
             status_of(db, cid) == "open", f"статус: {status_of(db, cid)}")

        # ② С причиной — проходит.
        rc, out = run(db, "status", str(cid), "dropped", "--actor", "PROTO",
                      "--note", "ЗОНД-ПРИЧИНА: предмет заменён прогоном приёмки")
        case("② dropped С причиной — проходит", rc == 0 and status_of(db, cid) == "dropped")

        # ③ Причина видна В СПИСКЕ, не только в истории.
        rc, out = run(db, "list", "--role", "PROTO", "--status", "dropped")
        case("③ причина напечатана в СПИСКЕ", "ЗОНД-ПРИЧИНА" in out)

        # ④ Старый dropped без причины честно говорит «НЕ ЗАПИСАНА».
        con = sqlite3.connect(db)
        con.execute("INSERT INTO backlog (role, title, status) "
                    "VALUES ('PROTO', 'ЗОНД: старое устаревание без причины', 'dropped')")
        con.commit(); con.close()
        rc, out = run(db, "list", "--role", "PROTO", "--status", "dropped")
        case("④ старый dropped без причины печатает «НЕ ЗАПИСАНА», а не молчит",
             "НЕ ЗАПИСАНА" in out)

        # ⑤ Соседние ворота НЕ сломаны: done без критерия по-прежнему отказ.
        con = sqlite3.connect(db)
        cur = con.execute("INSERT INTO backlog (role, title, status) "
                          "VALUES ('PROTO', 'ЗОНД: без критерия', 'open')")
        bare = cur.lastrowid
        con.commit(); con.close()
        rc, out = run(db, "status", str(bare), "done", "--actor", "PROTO")
        case("⑤ сосед цел: done без критерия — отказ по-прежнему",
             rc != 0 and "КРИТЕРИЯ ПРИЁМКИ НЕТ" in out)

        # ⑥ Свободный переход цел: blocked без note проходит (границу не расширили молча).
        rc, out = run(db, "status", str(bare), "blocked", "--actor", "PROTO")
        case("⑥ сосед цел: blocked БЕЗ note по-прежнему проходит", rc == 0)

        # ⑦ Цепочка связей в show: предки ЦЕПОЧКОЙ, потомки строкой.
        con = sqlite3.connect(db)
        g = con.execute("INSERT INTO backlog (role, title, status) VALUES ('PROTO','ЗОНД-дед','open')").lastrowid
        p = con.execute("INSERT INTO backlog (role, title, status, parent_id) VALUES ('PROTO','ЗОНД-отец','open',?)", (g,)).lastrowid
        c = con.execute("INSERT INTO backlog (role, title, status, parent_id) VALUES ('PROTO','ЗОНД-сын','open',?)", (p,)).lastrowid
        con.commit(); con.close()
        rc, out = run(db, "show", str(c))
        case("⑦ show печатает предков ЦЕПОЧКОЙ (отец → дед)",
             f"родитель: #{p} → #{g}" in out)
        rc, out = run(db, "show", str(p))
        case("⑦b show печатает потомков", f"потомки: #{c}" in out)

        # ⑧ Подпись списка называет ФАКТИЧЕСКИЙ состав (карточка #188) — обе стороны:
        #    смесь статусов названа по числам, единственный статус — как прежде.
        con = sqlite3.connect(db)
        con.execute("UPDATE backlog SET status='blocked', blocked_reason='ЗОНД' WHERE id=?", (c,))
        con.commit(); con.close()
        rc, out = run(db, "list", "--role", "PROTO", "--only-mine")
        head = out.splitlines()[0] if out else ""
        case("⑧ подпись при смеси статусов называет состав по числам",
             "open " in head and "blocked " in head and "status=open" not in head, head[:100])
        rc, out = run(db, "list", "--role", "PROTO", "--status", "blocked", "--only-mine")
        head = out.splitlines()[0] if out else ""
        case("⑧b подпись при ЕДИНСТВЕННОМ статусе — как прежде (не врёт в другую сторону)",
             "status=blocked" in head, head[:100])

        # ⑨ Отбор «старше N суток» (карточка #86 ⑧): свежее скрыто, и подпись это говорит.
        rc, out = run(db, "list", "--role", "PROTO", "--only-mine", "--older-than-days", "1")
        case("⑨ свежая фикстурная карточка скрыта отбором «старше суток»",
             f"#{cid} " not in out and f"#{c} " not in out)
        case("⑨b подпись сама говорит «свежие скрыты»", "свежие скрыты" in out)

    bad = [n for n, ok, _ in CASES if not ok]
    print("-" * 78)
    if bad:
        print(f"🔴 НЕ ПРИНЯТО — не держатся: {', '.join(bad)}")
        return 1
    print(f"✅ ПРИНЯТО — случаев {len(CASES)}")
    return 0


# ══ НАРОЧНЫЕ ПОЛОМКИ службы (в копии её исходников). Не вставшая = ВЫЖИВШАЯ. ══
# Каждая — список правок (файл в GordiWall, якорь, замена); якорь обязан встретиться ровно один раз.
# Условие заменяется на такое, которое не выполняется никогда, но не постоянно: постоянное «ложь»
# сборка службы не пропускает (недостижимый код у неё — ошибка).
MUTANTS = {
    "M1-требование-причины-dropped-снято": [(
        "BacklogWriteBody.Status.cs",
        'if (newStatus == "dropped" && PyText.Strip(note).Length == 0)',
        'if (newStatus == "поломка: проверка причины снята" && PyText.Strip(note).Length == 0)')],
    "M2-причина-ушла-из-списка": [(
        "BacklogReadBody.cs",
        'if (status == "dropped")',
        'if (status == "поломка: причина не печатается")')],
    "M3-потомки-не-печатаются": [(
        "BacklogReadBody.Show.cs",
        'if (children.Count > 0)',
        'if (children.Count < 0)')],
    "M4-подпись-снова-врёт-составом": [(
        "BacklogReadBody.cs",
        'var summaryLine = statusCounts.Count > 1',
        'var summaryLine = statusCounts.Count < 0')],
    "M5-старше-суток-не-фильтрует": [(
        "BacklogReadBody.cs",
        'if (a.OlderThanDays is not null)',
        'if (a.OlderThanDays is not null && a.OlderThanDays.Length < 0)')],
}


def selftest() -> int:
    global BACKLOG, RUN_ENV
    print("═══ чистый прогон ═══")
    if main() != 0:
        print("🔴 ПРИЁМКА ПРОВАЛИЛАСЬ НА ЧИСТОМ — самопроверка невозможна")
        return 1
    survived = 0
    healthy = BACKLOG
    # Копии клиента лежат на стенде, вне контейнера: контейнер им называет переменная среды
    # (тот же приём, что у поломок bite-brief-views.py).
    env = dict(os.environ, MEZO_CONTAINER=str(mezo_paths.container_root(__file__)))
    stand = mezo_stand.new("dropped-reason-selftest-")
    for number, (name, edits) in enumerate(MUTANTS.items(), 1):
        work = stand / f"m{number}"
        try:
            client = mezo_stand.copy_tool(healthy, work / "client")
            exe = mezo_stand.build_broken_service(healthy, edits, work / "wall")
            mezo_stand.point_client_to(work / "client", exe)
        except mezo_stand.BrokenServiceRefused as e:
            print(f"⚠️ {name}: НЕ ЗАПУСТИЛАСЬ — {e}. Нарочная поломка НЕ ВСТАЛА, считаю ВЫЖИВШИМ")
            survived += 1
            continue
        BACKLOG, RUN_ENV = client, env
        try:
            print(f"═══ нарочная поломка {name} ═══")
            code = main()
        finally:
            BACKLOG, RUN_ENV = healthy, None
        if code == 2:
            # Клиент с поломанной службой не завёл даже пробную карточку: это отказ запуска копии,
            # а не провал случая — «поймал» тут было бы ложным.
            print(f"⚠️ {name}: НЕ ЗАПУСТИЛАСЬ — копия клиента с поломанной службой не завела пробную "
                  "карточку. Считаю ВЫЖИВШИМ")
            survived += 1
            continue
        caught = code != 0
        print(f"{'✅ поймал' if caught else '🔴 НЕ ПОЙМАЛ'}: {name}")
        survived += 0 if caught else 1
    mezo_stand.release(stand)
    print(f"\nИТОГ: {len(MUTANTS)-survived}/{len(MUTANTS)} нарочных поломок поймано")
    return 1 if survived else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    if ap.parse_args().selftest:
        sys.exit(mezo_stand.finish(selftest()))
    sys.exit(mezo_stand.finish(main()))
