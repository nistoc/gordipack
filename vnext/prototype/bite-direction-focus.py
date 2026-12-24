# -*- coding: utf-8 -*-
r"""ПРИЁМКА ступени А направления-фокуса — карточка #399 (слово владельца 29.08 14:39 UTC).

🎯 ПРЕДМЕТ: объявленное главное направление (ЕДИНСТВЕННЫЙ активный набор задач)
ограничивает взятие и заведение задач вне его — воротами инструмента, не дисциплиной.
Основание-замер 29.08: за 3 суток 71% новых карточек и 53% взятий — вне наборов,
при уже стоявших мягких механизмах (предупреждение при заведении, набор первым в списках).

Случаи:
  ① заведение БЕЗ набора при одном активном → карточка РОДИЛАСЬ ЗАМОРОЖЕННОЙ
    с условием разморозки в поле причины                                  РАЗЛИЧАЮЩИЙ
  ② встречный: заведение В набор → open, как прежде                       КОНТРОЛЬ
  ③ взятие карточки ВНЕ направления → ПРЕДУПРЕЖДЕНИЕ с живой долей,
    работа НЕ ломается (код 0)                                            РАЗЛИЧАЮЩИЙ
  ④ встречный: взятие карточки НАПРАВЛЕНИЯ → тихо                         КОНТРОЛЬ
  ⑤ лазейка --off-pool «причина» → событие в журнале, предупреждения нет  РАЗЛИЧАЮЩИЙ
  ⑥ встречный: --off-pool с ПУСТОЙ причиной → отказ                       КОНТРОЛЬ
  ⑦ граница: активных наборов ДВА → ворота НЕ судятся и говорят это
    вслух; заведение без набора рождает open (прежнее поведение)          КОНТРОЛЬ
  ⑧ перевод в in_progress вне направления → то же предупреждение          КОНТРОЛЬ
  ⑨ сводка роли при одном активном несёт строку НАПРАВЛЕНИЕ               КОНТРОЛЬ

Карточка #405 (замер @CHROME при приёмке #399: при двух наборах лазейка отвечала
«карточка в направлении» и молча теряла причину — обе половины сообщения врали):
  ⑩ наборов ДВА + --off-pool «причина» → причина ЗАПИСАНА событием,
    сообщение говорит «направления сейчас НЕТ», а не «в направлении»      РАЗЛИЧАЮЩИЙ
  ⑪ встречный: направление ЕСТЬ, карточка В нём + причина → прежнее
    «причина не нужна», событие НЕ пишется                                КОНТРОЛЬ
  ⑫ встречный-2: наборов два + ПУСТАЯ причина → отказ (един для всех
    состояний мира)                                                       КОНТРОЛЬ
  ⑬ ОБРАТНЫЙ ХОД: в копии инструмента запись события в ветке «направления
    нет» снята → случай ⑩ гаснет — краснеет ровно своя половина           РАЗЛИЧАЮЩИЙ
    Способ (этап Э4, карточка #806): взятие исполняет служба (тело «backlog-write» на C#,
    BacklogWriteBody.Claim.cs) — запись события убирается в КОПИИ её исходников, копия собирается
    и подставляется копии клиента (mezo_stand.build_broken_service, point_client_to). Якорь не
    нашёлся или копия не собралась — ⑬ «НЕ ЗАПУСТИЛАСЬ», это провал, а не «поймана».

⛔ Живой базы не касается: копия в песочнице; в копии второй активный набор ставится
на паузу, чтобы направление стало единственным (на живой это решает слово владельца).
"""
from __future__ import annotations

import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_target  # noqa: E402 — испытуемое через общий выбор копии (карточка #682)
import mezo_stand  # noqa: E402

SCRIPTS = mezo_target.scripts_root()
BACKLOG = str(SCRIPTS / "backlog.py")
BRIEF = str(SCRIPTS / "role-brief.py")
TRACK = str(SCRIPTS / "track.py")
LIVE_DB = mezo_paths.live_db()
# Подставные имена наборов (карточка #667: пустой новый контур не несёт НИ ОДНОГО
# набора — ни этого, ни TRACK-NEWUX, на которые приёмка раньше полагалась как на ЖИВЫЕ,
# уже стоящие в контуре. Теперь приёмка заводит оба сама, настоящим инструментом
# track.py, на своей копии — см. main()).
DIRECTION = "BITE-FOCUS-PRIMARY"
SECOND_TRACK = "BITE-FOCUS-SECOND"

CASES = DIFFER = 0


def case(title, verdict, detail, differ=False):
    global CASES, DIFFER
    CASES += 1
    DIFFER += bool(differ)
    print(f"{'✅' if verdict else '🔴'} {title}")
    print(f"   {detail}")
    return verdict


def run(tool, db, *args, extra_env=None):
    # среда стенда (карточка #613): MEZO_CONTAINER — корень стенда (каталог копии базы), номер
    # чата испытуемому не передаётся. Прежде backlog.py, role-brief.py и track.py получали среду
    # вызывающего: --db вёл в копию, а то, что инструмент ищет по корню контура, — в живой контур.
    env = mezo_stand.stand_env(pathlib.Path(db).parent, MEZO_ROLE="PROTO", MEZO_LEASE_TEST="")
    if extra_env:
        env.update(extra_env)
    p = subprocess.run([sys.executable, tool, "--db", str(db), *args],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main() -> int:
    ok = True
    stand = mezo_stand.new("bite-focus-")
    db = stand / "copy.db"
    mezo_stand.empty_db(LIVE_DB, db)
    con = sqlite3.connect(db)
    # Прочие активные (если копия несла живые наборы) — на паузу: направление в копии
    # задают ТОЛЬКО подставные наборы, заведённые ниже.
    con.execute("UPDATE tracks SET status='paused' WHERE status='active'")
    # Живые объявления о правке приезжают в копию вместе с базой (оплачено в
    # bite-lease-read-subcommands): гасим, чтобы стенд судил ворота фокуса, а не их.
    con.execute("UPDATE tool_leases SET released_at=datetime('now') "
                "WHERE released_at IS NULL")
    con.commit()
    con.close()

    # ═══ КАРТОЧКА #667: подставные наборы приёмка заводит САМА ═══════════════════════
    # Пустой новый контур не несёт ни TRACK-ROLES-REMEMBER, ни TRACK-NEWUX — раньше
    # случаи ①③⑤⑦⑧⑨⑪ молча опирались на то, что эти наборы уже стоят в контуре
    # активными (замер карточки #667: на пустом контуре 7 из 13 случаев красились НЕ
    # трассой, а честным разбором — ворота фокуса целы, подставных данных для них
    # просто не было). Заводим ДВА — настоящим инструментом (track.py open), именами,
    # которых ни у одного живого набора нет: DIRECTION становится ЕДИНСТВЕННЫМ активным
    # (ворота фокуса целятся на него), SECOND_TRACK рождается и тут же уходит на паузу —
    # активным он станет только в случае ⑦ (граница «активных ДВА»), как раньше
    # TRACK-NEWUX.
    for track_id in (DIRECTION, SECOND_TRACK):
        rc, out = run(TRACK, db, "open", "--id", track_id, "--actor", "PROTO",
                      "--title", f"приёмка #667 bite-direction-focus: подставной набор {track_id}")
        if rc != 0:
            raise SystemExit(f"ПРИЁМКА НЕ СОСТОЯЛАСЬ: не завёлся подставной набор "
                             f"{track_id} на копии:\n{out}")
    con = sqlite3.connect(db)
    con.execute("UPDATE tracks SET status='paused' WHERE track_id=?", (SECOND_TRACK,))
    con.commit()
    con.close()

    # ① заведение без набора → карточка замороженная, условие разморозки в причине.
    rc, out = run(BACKLOG, db, "add", "--role", "PROTO", "--actor", "PROTO",
                  "--title", "стендовая заявка вне направления",
                  "--body", "тело стендовой заявки для приёмки ступени А",
                  "--done-when", "стендовый критерий: не судится")
    bid1 = out.split("backlog #")[1].split(" ")[0] if "backlog #" in out else None
    con = sqlite3.connect(db)
    st, reason = con.execute("SELECT status, blocked_reason FROM backlog WHERE id=?",
                             (bid1,)).fetchone() if bid1 else (None, None)
    con.close()
    ok &= case("① заведение БЕЗ набора → карточка РОДИЛАСЬ ЗАМОРОЖЕННОЙ с условием",
               rc == 0 and st == "frozen" and "ЗАМОРОЖЕННОЙ" in out
               and reason and "разморозка" in reason,
               f"статус {st}, условие: {str(reason)[:70]}", differ=True)

    # ② встречный: заведение В набор → open.
    rc, out = run(BACKLOG, db, "add", "--role", "PROTO", "--actor", "PROTO",
                  "--track", DIRECTION,
                  "--title", "стендовая карточка направления",
                  "--body", "тело стендовой карточки направления",
                  "--done-when", "стендовый критерий: не судится")
    bid2 = out.split("backlog #")[1].split(" ")[0] if "backlog #" in out else None
    con = sqlite3.connect(db)
    st2 = con.execute("SELECT status FROM backlog WHERE id=?", (bid2,)).fetchone()[0]
    con.close()
    ok &= case("② встречный: заведение В набор → open, как прежде",
               rc == 0 and st2 == "open" and "ЗАМОРОЖ" not in out,
               f"статус {st2} — направление не наказывает своих")

    # ③ взятие карточки вне направления (замороженную ①) → предупреждение с долей, код 0.
    rc, out = run(BACKLOG, db, "claim", bid1, "--actor", "PROTO",
                  "--note", "стендовое взятие вне направления")
    ok &= case("③ взятие ВНЕ направления → ПРЕДУПРЕЖДЕНИЕ с долей, работа не сломана",
               rc == 0 and "ВНЕ направления" in out and "из" in out and "ВЗЯТО В РАБОТУ" in out,
               "ступень А предупреждает и меряет, а не запрещает", differ=True)

    # ④ встречный: взятие карточки направления → тихо.
    rc, out = run(BACKLOG, db, "claim", bid2, "--actor", "PROTO",
                  "--note", "стендовое взятие в направлении")
    ok &= case("④ встречный: взятие карточки НАПРАВЛЕНИЯ → без предупреждения",
               rc == 0 and "ВНЕ направления" not in out,
               "тишина на своём — предупреждение не выгорает")

    # ⑤ лазейка: причина вслух → событие off_pool, предупреждения нет.
    rc, out = run(BACKLOG, db, "claim", bid1, "--actor", "PROTO",
                  "--note", "стендовое взятие с причиной",
                  "--off-pool", "слово владельца: стендовая причина")
    con = sqlite3.connect(db)
    ev = con.execute("SELECT COUNT(*) FROM backlog_events WHERE backlog_id=? "
                     "AND event_type='off_pool'", (bid1,)).fetchone()[0]
    con.close()
    ok &= case("⑤ лазейка --off-pool с причиной → событие в журнале, предупреждения нет",
               rc == 0 and ev == 1 and "причиной вслух" in out and "⚠️ карточка ВНЕ" not in out,
               f"событий off_pool: {ev} — причина видна задним числом поимённо", differ=True)

    # ⑥ встречный: пустая причина → отказ.
    rc, out = run(BACKLOG, db, "claim", bid1, "--actor", "PROTO",
                  "--note", "стендовое взятие", "--off-pool", "  ")
    ok &= case("⑥ встречный: --off-pool с ПУСТОЙ причиной → отказ",
               rc != 0 and "ПРИЧИНУ" in out,
               "пустая причина неотличима от её отсутствия")

    # ⑦ граница: активных ДВА → ворота молчат и говорят это вслух.
    con = sqlite3.connect(db)
    con.execute("UPDATE tracks SET status='active' WHERE track_id=?", (SECOND_TRACK,))
    con.commit()
    con.close()
    rc, out = run(BACKLOG, db, "add", "--role", "PROTO", "--actor", "PROTO",
                  "--title", "стендовая заявка при двух активных",
                  "--body", "тело стендовой заявки при двух активных",
                  "--done-when", "стендовый критерий: не судится")
    bid3 = out.split("backlog #")[1].split(" ")[0] if "backlog #" in out else None
    con = sqlite3.connect(db)
    st3 = con.execute("SELECT status FROM backlog WHERE id=?", (bid3,)).fetchone()[0]
    con.close()
    rc2, out2 = run(BACKLOG, db, "claim", bid3, "--actor", "PROTO",
                    "--note", "стендовое взятие при двух активных")
    ok &= case("⑦ граница: активных ДВА → фокус не судится, и это сказано вслух",
               st3 == "open" and "фокус не судится" in out
               and rc2 == 0 and "ВНЕ направления" not in out2,
               "судить «вне направления» при двух направлениях значит объявлять ошибкой всё")
    con = sqlite3.connect(db)
    con.execute("UPDATE tracks SET status='paused' WHERE track_id=?", (SECOND_TRACK,))
    con.commit()
    con.close()

    # ⑧ перевод в in_progress вне направления → предупреждение.
    con = sqlite3.connect(db)
    con.execute("UPDATE backlog SET status='open' WHERE id=?", (bid3,))
    con.commit()
    con.close()
    rc, out = run(BACKLOG, db, "status", bid3, "in_progress", "--actor", "PROTO",
                  "--note", "стендовый перевод в работу")
    ok &= case("⑧ перевод в in_progress вне направления → то же предупреждение",
               rc == 0 and "ВНЕ направления" in out,
               "второй вход в работу закрыт тем же предупреждением, что claim")

    # ⑨ сводка роли при одном активном несёт строку направления.
    rc, out = run(BRIEF, db, "--role", "PROTO")
    ok &= case("⑨ сводка роли называет НАПРАВЛЕНИЕ первой строкой секции набора",
               rc == 0 and "НАПРАВЛЕНИЕ КОНТУРА" in out and DIRECTION in out,
               "роль узнаёт направление из живой сводки, а не из чьей-то памяти")

    # ── Карточка #405: три состояния мира в лазейке ─────────────────────────────
    # ⑩ наборов ДВА: причина не теряется и сообщение не врёт.
    con = sqlite3.connect(db)
    con.execute("UPDATE tracks SET status='active' WHERE track_id=?", (SECOND_TRACK,))
    con.commit()
    con.close()
    rc, out = run(BACKLOG, db, "claim", bid3, "--actor", "PROTO",
                  "--note", "стендовое взятие при двух наборах с причиной",
                  "--off-pool", "законная стендовая причина при двух наборах")
    con = sqlite3.connect(db)
    ev3 = con.execute("SELECT COUNT(*) FROM backlog_events WHERE backlog_id=? "
                      "AND event_type='off_pool'", (bid3,)).fetchone()[0]
    con.close()
    ok &= case("⑩ наборов ДВА + причина → ЗАПИСАНА, сообщение говорит «направления НЕТ»",
               rc == 0 and ev3 == 1 and "направления сейчас НЕТ" in out
               and "карточка в направлении" not in out,
               "летопись «кто брал вне направления и почему» не несёт дыру за период "
               "двух наборов", differ=True)

    # ⑫ встречный-2: пустая причина при двух наборах → отказ (тот же, что при одном).
    rc, out = run(BACKLOG, db, "claim", bid3, "--actor", "PROTO",
                  "--note", "стендовое взятие", "--off-pool", " ")
    ok &= case("⑫ встречный-2: наборов два + ПУСТАЯ причина → отказ",
               rc != 0 and "ПРИЧИНУ" in out,
               "отказ на пустую причину един для всех состояний мира")
    con = sqlite3.connect(db)
    con.execute("UPDATE tracks SET status='paused' WHERE track_id=?", (SECOND_TRACK,))
    con.commit()
    con.close()

    # ⑪ встречный: направление есть, карточка В нём + причина → прежнее сообщение.
    rc, out = run(BACKLOG, db, "claim", bid2, "--actor", "PROTO",
                  "--note", "стендовое взятие своей карточки с лишней причиной",
                  "--off-pool", "лишняя причина")
    con = sqlite3.connect(db)
    ev2 = con.execute("SELECT COUNT(*) FROM backlog_events WHERE backlog_id=? "
                      "AND event_type='off_pool'", (bid2,)).fetchone()[0]
    con.close()
    ok &= case("⑪ встречный: карточка В направлении + причина → «не нужна», события нет",
               rc == 0 and ev2 == 0 and "причина --off-pool не нужна" in out,
               "журнал «вне направления» обязан значить ровно это")

    # ⑬ ОБРАТНЫЙ ХОД: копия инструмента без записи события в ветке «направления нет».
    # Этап Э4 (карточка #806): взятие исполняет служба (BacklogWriteBody.Claim.cs), backlog.py — тонкий
    # клиент, правка его текста ничего не ломает. Запись события убирается в КОПИИ исходников службы,
    # копия собирается и подставляется копии клиента (файл wall-origin.txt рядом с ней).
    broken_dir = stand / "broken"
    broken_dir.mkdir()
    broken_tool = broken_dir / pathlib.Path(BACKLOG).name
    shutil.copyfile(BACKLOG, broken_tool)
    try:
        broken_exe = mezo_stand.build_broken_service(
            BACKLOG,
            [("BacklogWriteBody.Claim.cs",
              '                Event(cards, id, actor, "off_pool", PyText.Strip(off));\n'
              '                io.Print("📝 направления сейчас НЕТ',
              '                io.Print("📝 направления сейчас НЕТ')],
            broken_dir / "wall")
        mezo_stand.point_client_to(broken_dir, broken_exe)
    except mezo_stand.BrokenServiceRefused as e:
        print(f"🔴 ⑬ НЕ ЗАПУСТИЛАСЬ — ОБРАТНЫЙ ХОД (запись события снята): {e}. "
              "Это НЕ «защита цела» и НЕ «поймана».")
        print()
        print(f"🔴 НЕ ПРИНЯТО — случаев {CASES}, различающих {DIFFER}; обратный ход ⑬ не запустился")
        return 1
    con = sqlite3.connect(db)
    con.execute("UPDATE tracks SET status='active' WHERE track_id=?", (SECOND_TRACK,))
    con.execute("DELETE FROM backlog_events WHERE backlog_id=? AND event_type='off_pool'",
                (bid3,))
    con.commit()
    con.close()
    # Копия живёт в песочнице — соседей (mezo_paths, dryrun) ей даёт PYTHONPATH.
    rc, out = run(str(broken_tool), db, "claim", bid3, "--actor", "PROTO",
                  "--note", "стендовое взятие на сломанной копии",
                  "--off-pool", "причина, которой суждено потеряться",
                  extra_env={"PYTHONPATH": str(SCRIPTS)})
    con = sqlite3.connect(db)
    ev_br = con.execute("SELECT COUNT(*) FROM backlog_events WHERE backlog_id=? "
                        "AND event_type='off_pool'", (bid3,)).fetchone()[0]
    con.execute("UPDATE tracks SET status='paused' WHERE track_id=?", (SECOND_TRACK,))
    con.commit()
    con.close()
    ok &= case("⑬ ОБРАТНЫЙ ХОД: запись события снята в копии → случай ⑩ гаснет",
               rc == 0 and ev_br == 0,
               "проваливается ровно своя половина: разница двух прогонов и есть починка",
               differ=True)

    print()
    print(f"{'✅ СТУПЕНЬ А НАПРАВЛЕНИЯ-ФОКУСА ПРИНЯТА' if ok else '🔴 НЕ ПРИНЯТО'} — "
          f"случаев {CASES}, различающих {DIFFER}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
