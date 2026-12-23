# -*- coding: utf-8 -*-
"""
bite-r16.py — R16: «пока батч не подтверждён, ридер отдаёт ТОТ ЖЕ батч и ТЕ ЖЕ половинки».

⚠️ ПЕРЕПИСАН 2026-07-26 09:xx UTC по находке COORD (#2748) и собственному замеру.
   Прежняя версия была НЕГОДНА как регрессия и молча давала ложно-зелёное. Два дефекта,
   оба — один класс («укус не проверяет своё предусловие», мой же класс из #2693):

   ① BASELINE-ЛОЖЬ. Секция «ДО» брала `<песочница>/scripts/read-messages.py` — копию ЖИВОГО
      ридера. После врезки R16 в живой контур (COORD, `fc0e9dd`) bootstrap копирует уже
      ПОЧИНЕННЫЙ скрипт ⇒ раздел «ДО» печатал «(тот же)» там, где ожидался «(ДРУГОЙ)».
      Укус честно печатал наблюдение — и оно означало «baseline не является ДО», а читалось
      как «боль не воспроизводится». Демонстрация, выданная за тест.
   ② СЛЕПОТА К НАКОПЛЕННОМУ СОСТОЯНИЮ. Первой же строкой стоял
      `DELETE FROM read_batches WHERE role = ?` — «чистая исходная позиция». Ровно этим
      стиралось состояние, в котором живёт класс ошибок. Замер 2026-07-26 09:05 UTC:
          живая БД   — 60 открытых батчей, из них 58 ПРОТУХШИХ (last_id <= отметки прочитанного)
          песочница  — 59 открытых, 54 протухших   ⇒ снимок НЕ слеп, состояние в нём есть
          PROTO      — 3 открытых батча в живой, 0 в песочнице  ⇐ их стёр этот укус
      Именно на протухших батчах COORD поймал дефект первой версии R16 (перевыдала бы
      УКОРОЧЕННЫЙ старый диапазон = тихая потеря видимости). Укус этого показать не мог:
      он убирал предмет измерения до измерения.
      📌 Класс в карту: УКУС, НОРМАЛИЗУЮЩИЙ СОСТОЯНИЕ ПЕРЕД ЗАМЕРОМ, СЛЕП К ОШИБКАМ
         НАКОПЛЕННОГО СОСТОЯНИЯ. «Чистая исходная позиция» — не гигиена, а потеря условия.

⚠️ ДОПОЛНЕНО 2026-09-24 (находка PROTO ≈10:14 UTC): стенды строились из давней копии
   ~/.mezosync-sandbox, а отмотка отметки прочитанного писала прямо в неё. Чинено: один
   снимок живой базы за прогон, раскладка стенда как у контура, читающий по умолчанию —
   mezo_target.script, подпроцессы — со средой стенда (mezo_stand.stand_env); --sandbox снят.

РЕЖИМЫ РАЗВЕДЕНЫ НАРОЧНО (просьба COORD: «либо параметризовать ДО, либо назвать в шапке,
что это демонстрация, а не тест»). Здесь сделано и то и другое:

    verify  (по умолчанию) — РЕГРЕССИЯ на ЛЮБОЙ копии. Проверяет свойства целевого ридера,
                             ничего не знает про «до». Годится для чужого кода.
    demo    --baseline P    — ДЕМОНСТРАЦИЯ боли на явно указанной ДО-версии.
                             Предусловие проверяется: если P уже несёт R16 — rc=2, а не рассказ.

Стенды строятся из ОДНОГО снимка живой базы за весь прогон (накопленное состояние
сохраняется; 74 МБ не копируются на каждый стенд по отдельности). Живая база открывается
ТОЛЬКО НА ЧТЕНИЕ для этого снимка. Предусловие не выполнено — выход с кодом 2.

    python bite-r16.py                              # регрессия по испытуемому читающему (mezo_target)
    python bite-r16.py --target <путь к читающему>   # регрессия по чужой копии
    python bite-r16.py demo --baseline <до-версия read-messages.py>

СЛУЖБА. Выдачу и подтверждение прочтения делает служба: тело feed-write, подкоманды read-feed и read-ack. Копия читающего
на стенде находит её по адресу, который пишет mezo_stand.copy_tool от места читающего. Службы у испытуемого читающего нет —
код 2 (ПРИЁМКА НЕ ПОСТАВЛЕНА): без неё каждый вызов отвечает отказом, и мерить нечего. Самопроверка (selftest) портит
КОПИЮ исходников службы: все поломки MUTANTS вложены в одну сборку (mezo_stand.build_broken_service), каждую включает
переменная среды BITE_R16_BREAK; собрать нечем — тоже код 2.
"""
import argparse
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале
import mezo_target  # noqa: E402 — какая копия читающего испытывается по умолчанию
import mezo_paths  # noqa: E402 — путь живой базы для ОДНОГО снимка за весь прогон

ROLE = "PROTO"
SEED_NOTES = 45                 # P4 отматывает отметку прочитанного на 40 записок, P6 и P9 — на 30
SWITCH_ENV = "BITE_R16_BREAK"   # какая поломка копии службы включена (selftest)
BROKEN_EXE = None               # копия службы с поломками: стенды самопроверки получают её вместо настоящей


def run(script, args, root, cwd=None):
    """Подпроцесс — ВСЕГДА со средой стенда (mezo_stand.stand_env(root)): без неё испытуемый
    инструмент наследует MEZO_CONTAINER вызывающего и рискует уйти в чужой контур
    (карточка #613, проверяет check-acceptance-env.py)."""
    p = subprocess.run([sys.executable, str(script), *args], cwd=cwd,
                       env=mezo_stand.stand_env(root),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def halves(text):
    """Половинки разрезанного токена: первая — в первой строке, вторая — в последней."""
    # \w, а НЕ [0-9a-f]: настоящие токены шестнадцатеричны, но метки стендов — нет, и
    # узкий класс давал «свойство не поставлено» там, где ридер честно ответил.
    # Парсер, знающий об измеряемом больше, чем нужно, врёт про непонятный ему ответ.
    h1 = re.search(r"ПЕРВАЯ половина (\w+)", text)
    h2 = re.search(r"ack <первая>-(\w+)", text)
    return (h1.group(1) if h1 else None, h2.group(1) if h2 else None)


def die(reason, *details):
    """rc=2 — предусловие не выполнено. Укус, который не смог поставить опыт,
    обязан сказать это, а не напечатать наблюдение, читаемое как результат."""
    print(f"⛔ ПРИЁМКА НЕ ПОСТАВЛЕНА: {reason}")
    for d in details:
        print("   ·", d)
    sys.exit(mezo_stand.finish(2))


def state(db, role):
    """Контекст замера — печатаем ВСЕГДА. Накопленное состояние это условие опыта,
    а не грязь: именно в нём жил дефект, найденный COORD на живой БД."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    row = con.execute("SELECT last_read_id FROM read_cursors WHERE reader_role=?",
                      (role,)).fetchone()
    cur = row[0] if row else None
    total = con.execute("SELECT COUNT(*) FROM read_batches WHERE role=?", (role,)).fetchone()[0]
    stale = con.execute("SELECT COUNT(*) FROM read_batches WHERE role=? AND last_id<=?",
                        (role, cur or 0)).fetchone()[0]
    head = con.execute("SELECT MAX(id) FROM messages").fetchone()[0]
    unread = con.execute("SELECT COUNT(*) FROM messages WHERE id>?", (cur or 0,)).fetchone()[0]
    con.close()
    return cur, total, stale, head, unread


def sample_db(root):
    """ОДИН снимок живой базы на весь прогон (находка PROTO 24.09): 74 МБ не снимаем
    девять раз — стенды свойств берут копию уже снятого образца, см. workbench()."""
    db = mezo_stand.snapshot_db(mezo_paths.live_db(), root / "mezosync.db")
    # Роль приёмки сеем в СНЯТЫЙ ОБРАЗЕЦ: на свежем контуре её в составе нет. Уже посаженная роль не меняется
    mezo_stand.seed_roles(db, [ROLE])
    seed_feed(db)
    return db


def seed_feed(db):
    """На свежем контуре лента пуста — стендам не из чего строиться. Записок в снятом образце меньше SEED_NOTES —
    досеять до этого числа чужие; живая база не тронута."""
    con = sqlite3.connect(str(db))
    with con:
        have = con.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
        for i in range(have, SEED_NOTES):
            con.execute("INSERT INTO messages (writer_role, timestamp, body_md, tags, priority) "
                        "VALUES ('COORD', datetime('now'), ?, '[]', 'normal')", (f"посев приёмки bite-r16: записка {i + 1}",))
    con.close()
    if have < SEED_NOTES:
        print(f"⚠️ записок в ленте {have} — В СНЯТЫЙ ОБРАЗЕЦ досеяно чужих: {SEED_NOTES - have}; живая база не тронута")


def workbench(sample):
    """Стенд одного свойства: копия УЖЕ СНЯТОГО образца (не живой базы — см. sample_db) в
    раскладке контура: <корень>/.mezosync/mezosync.db. Та же раскладка, что у настоящего
    контура, — тогда поиск контейнера по расположению читающего сходится с MEZO_CONTAINER,
    который стенду ставит mezo_stand.stand_env (см. with_reader и run)."""
    tmp = mezo_stand.new("bite-r16-")
    (tmp / ".mezosync").mkdir(parents=True, exist_ok=True)
    shutil.copy2(sample, tmp / ".mezosync" / "mezosync.db")
    return tmp


def with_reader(target, tmp):
    """Читающий уезжает в стенд ВМЕСТЕ со всеми соседями-модулями — mezo_stand.copy_tool
    (транзитивный разбор импортов, без ручного перечня), в <корень>/.mezosync/scripts/ —
    той же раскладке, что у workbench() даёт базе."""
    reader = mezo_stand.copy_tool(target, tmp / ".mezosync" / "scripts")
    if BROKEN_EXE is not None:
        mezo_stand.point_client_to(tmp / ".mezosync" / "scripts", BROKEN_EXE)
    return reader


def require_service(target):
    """Выдачу и подтверждение делает служба места читающего; её нет — опыт не поставлен (код 2). Нет mezo_wall.py
    рядом с читающим — выпуск до службы: всё в самом читающем, искать нечего."""
    wall_py = target.parent / "mezo_wall.py"
    if not wall_py.is_file():
        return
    import importlib.util
    spec = importlib.util.spec_from_file_location("mezo_wall_for_r16", wall_py)
    wall = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = wall
    spec.loader.exec_module(wall)
    try:
        wall.locate(target)
    except wall.WallError as e:
        die("чтение ленты делает служба, а у испытуемого читающего её нет",
            str(e), "без службы каждый вызов отвечает кодом 69 — мерить нечего")


def read_twice(reader, db, root, limit=3):
    _, o1 = run(reader, ["--db", str(db), "--role", ROLE, "--limit", str(limit)], root)
    _, o2 = run(reader, ["--db", str(db), "--role", ROLE, "--limit", str(limit)], root)
    return (o1, halves(o1)), (o2, halves(o2))


def readable(out, where):
    """Опыт поставлен? Возвращаем bool, а НЕ убиваем прогон: одно непоставленное свойство
    не должно скрывать три измеренных. Непоставленное ≠ выполненное — общий вердикт
    зелёным от этого не станет (см. all(v is True ...))."""
    if halves(out) == (None, None):
        print(f"⚠️ {where}: ридер не выдал токена — свойство НЕ ПОСТАВЛЕНО")
        for line in out.strip().splitlines()[:3]:
            print("     ", line)
        return False
    return True


def require_readable(out, where):
    """Как readable(), но для demo: без токена сравнивать «до/после» не на чем — это отказ
    демонстрации (rc=2), а не измеренное свойство."""
    if not readable(out, where):
        die(f"{where}: ридер не выдал токена — демонстрацию показать не на чем")


# ──────────────────────────────────────────────────────────────────────────────
def stale_batch_id(cur):
    """last_id «протухшего» батча для P3: на пять записок ниже отметки, но не ниже записки 1."""
    return max(cur - 5, 1)


def prepare_sample(sample):
    """Довести СНЯТЫЙ ОБРАЗЕЦ до состояния, на котором опыты ставятся; живая база не трогается.

    Возвращает (отметка, открытых батчей, из них протухших, голова, непрочитано). Чего подготовить нельзя —
    отказ кодом 2 (die): это «опыт не поставлен», а не «свойство нарушено»."""
    cur, total, stale, head, unread = state(sample, ROLE)
    if cur is None:
        die(f"роли {ROLE} нет в read_cursors снятого образца")
    if head is None:
        die("в образце пустая лента (ни одной записки) — стендам не из чего строиться")
    if unread < 1:
        # ⚠️ ПРИЁМКА НЕ ИМЕЕТ ПРАВА ЗАВИСЕТЬ ОТ МОМЕНТА СНИМКА (найдено 2026-08-09):
        # если роль в этот час дочитала ленту до головы — долга нет, и прежний код
        # отказывался ставиться. То есть приёмка требовала, чтобы МИР оказался удобным.
        # Различающий случай — предмет приёмки, ей его и готовить: отматываем курсор
        # В ОБРАЗЦЕ (копии, снятой этим прогоном) — не в живой базе.
        if head < 5:
            die(f"в образце почти пустая лента (голова #{head}) — стендам не из чего строиться")
        back = min(40, head - 1)
        con = sqlite3.connect(str(sample))
        con.execute("UPDATE read_cursors SET last_read_id = ? WHERE reader_role = ?",
                    (head - back, ROLE))
        con.commit()
        con.close()
        cur, total, stale, head, unread = state(sample, ROLE)
        print(f"⚠️ долга у {ROLE} не было — отметка прочитанного отмотана В СНЯТОМ ОБРАЗЦЕ на "
              f"{back} назад (→ {cur}); живая база не тронута — стенды берут копию уже "
              f"отмотанного образца")
    elif cur < 1:
        # Отметка 0 — свежий контур: роль ещё ничего не подтверждала. «Протухший» батч P3 обязан лежать не выше
        # отметки (иначе он живой, и перевыдать его — верное поведение) и не ниже записки 1; при отметке 0 такого
        # места нет, и P3 проваливался ложно. Условие опыта готовит сама приёмка: отметка поднимается до 1
        # В ОБРАЗЦЕ (копии, снятой этим прогоном) — не в живой базе.
        if head < 5:
            die(f"в образце почти пустая лента (голова #{head}) при отметке {cur} — стендам не из чего строиться")
        con = sqlite3.connect(str(sample))
        con.execute("UPDATE read_cursors SET last_read_id = 1 WHERE reader_role = ?", (ROLE,))
        con.commit()
        con.close()
        cur, total, stale, head, unread = state(sample, ROLE)
        print(f"⚠️ отметка прочитанного у {ROLE} была 0 — В СНЯТОМ ОБРАЗЦЕ поднята до {cur}: «протухшему» батчу P3 "
              f"нужно место не выше отметки; живая база не тронута — стенды берут копию уже поднятого образца")
    if stale_batch_id(cur) > cur:
        die(f"отметка прочитанного {cur}: «протухший» батч P3 поставить некуда — last_id {stale_batch_id(cur)} "
            "выше отметки, такой батч живой, и перевыдать его — верное поведение")
    return cur, total, stale, head, unread


def verify(target, sample):
    """РЕГРЕССИЯ: проверяем СВОЙСТВА целевого ридера. Про «до» ничего не знаем и не спрашиваем.

    ⚠️ Каждое свойство ставится на СВОЁМ стенде (своя копия снятого образца). Иначе P2
    тратит непрочитанные ноты и P3 нечем ставить — а проверка, которая не поставилась
    из-за предыдущей проверки, это связанность опытов, а не результат."""
    cur, total, stale, head, unread = prepare_sample(sample)
    print(f"[регрессия R16] цель: {target}")
    print(f"   состояние роли {ROLE}: отметка {cur} · голова #{head} · непрочитано {unread} · "
          f"открытых батчей {total} (из них ПРОТУХШИХ {stale}) — НЕ стираем\n")

    verdicts = []
    stands = []

    # P1 — идемпотентная выдача
    tmp1 = workbench(sample); stands.append(tmp1)
    db1, r1 = tmp1 / ".mezosync" / "mezosync.db", with_reader(target, tmp1)
    (o1, t1), (_, t2) = read_twice(r1, db1, tmp1)
    ok1 = (t1 == t2 and None not in t1) if readable(o1, "P1") else None
    print(f"P1 идемпотентная выдача: вызов1 {t1[0]}-{t1[1]} · вызов2 {t2[0]}-{t2[1]} "
          f"→ {'✅ тот же' if ok1 else '🔴 РАЗНЫЕ (R16 нет)' if ok1 is False else '⚠️ не поставлено'}")
    verdicts.append(ok1)

    # P2 — гашение одноразовое (свой стенд: ack двигает курсор)
    tmp2 = workbench(sample); stands.append(tmp2)
    db2, r2 = tmp2 / ".mezosync" / "mezosync.db", with_reader(target, tmp2)
    _, o2 = run(r2, ["--db", str(db2), "--role", ROLE, "--limit", "3"], tmp2)
    if readable(o2, "P2"):
        tok = halves(o2)
        rc_a, _ = run(r2, ["--db", str(db2), "--role", ROLE, "--ack", f"{tok[0]}-{tok[1]}"], tmp2)
        rc_b, _ = run(r2, ["--db", str(db2), "--role", ROLE, "--ack", f"{tok[0]}-{tok[1]}"], tmp2)
        ok2 = rc_a == 0 and rc_b != 0
        print(f"P2 гашение одноразовое: ack rc={rc_a} · повтор rc={rc_b} "
              f"→ {'✅ второй отклонён' if ok2 else '🔴 токен переиспользуем'}")
    else:
        ok2 = None
        print("P2 гашение одноразовое: ⚠️ не поставлено")
    verdicts.append(ok2)

    # P3 — протухший батч НЕ перевыдаётся. Регрессия на находку COORD (#2748), которую
    # прежняя версия укуса показать не могла: она стирала read_batches перед замером.
    tmp3 = workbench(sample); stands.append(tmp3)
    db3, r3 = tmp3 / ".mezosync" / "mezosync.db", with_reader(target, tmp3)
    con = sqlite3.connect(str(db3))
    con.execute("DELETE FROM read_batches WHERE role=? AND last_id>?", (ROLE, cur))
    con.execute("INSERT OR REPLACE INTO read_batches (token, role, last_id, issued_at) "
                "VALUES (?,?,?, datetime('now'))", ("dead01-dead02", ROLE, stale_batch_id(cur)))
    con.commit()
    con.close()
    print(f"   [P3 подготовка] в стенд добавлен ПРОТУХШИЙ батч last_id={stale_batch_id(cur)} "
          f"при отметке {cur} — условие опыта, названное вслух")
    _, o3 = run(r3, ["--db", str(db3), "--role", ROLE, "--limit", "3"], tmp3)
    t3 = halves(o3)
    m = re.search(r"#(\d+)…#(\d+)", o3)
    span = f"{m.group(1)}…{m.group(2)}" if m else "?"
    ok3 = (t3 != ("dead01", "dead02") and (not m or int(m.group(2)) > cur)) \
        if readable(o3, "P3") else None
    print(f"P3 протухший батч не перевыдан: токен {t3[0]}-{t3[1]} · диапазон #{span} "
          f"→ {'✅ выдан новый, новее отметки' if ok3 else '🔴 ПЕРЕВЫДАН ДРЕВНИЙ (тихая потеря видимости)' if ok3 is False else '⚠️ не поставлено'}")
    verdicts.append(ok3)

    # P4 — из двух АКТУАЛЬНЫХ открытых батчей перевыдаётся САМЫЙ ПОЛНЫЙ, а не самый
    # свежий по времени. Найдено 2026-07-26 09:11 UTC, когда мутант M2 не покраснел:
    # выборка идёт `ORDER BY issued_at DESC`, то есть по ВРЕМЕНИ ВЫДАЧИ. Замер на стенде:
    # отметка прочитанного 2713, непрочитано 40, открыты батчи A(last_id 2753, 09:00) и B(2723, 09:05) —
    # ридер отдал 10 нот из 40 И БЕЗ предупреждения «упёрлось в лимит» (rest_count считается
    # до урезания батча). Роль решила бы, что новых нот десять.
    # ⚠️ ГРАНИЦА, названная честно: в живой БД на момент находки таких ролей 0 — R16 сам
    # почти не даёт появиться второму актуальному батчу (повторный вызов перевыдаёт первый).
    # Это замечание к КОНСТРУКЦИИ, а не тревога о работающем контуре.
    tmp4 = workbench(sample); stands.append(tmp4)
    db4, r4 = tmp4 / ".mezosync" / "mezosync.db", with_reader(target, tmp4)
    con = sqlite3.connect(str(db4))
    hd = con.execute("SELECT MAX(id) FROM messages").fetchone()[0]
    back = hd - 40
    ids = [r[0] for r in con.execute("SELECT id FROM messages WHERE id>? ORDER BY id", (back,))]
    if len(ids) < 12:
        die("на стенде мало нот для P4", f"нужно >=12 после {back}, есть {len(ids)}")
    con.execute("UPDATE read_cursors SET last_read_id=? WHERE reader_role=?", (back, ROLE))
    con.execute("DELETE FROM read_batches WHERE role=?", (ROLE,))
    # Часы выдачи — от «сейчас»: неподтверждённые выдачи старше 7 суток читающий стирает до выбора, и с прежней
    # постоянной датой обе строки исчезали — свойство выполнялось на новом ключе, ничего не испытав
    con.executemany(
        "INSERT INTO read_batches (token, role, last_id, issued_at) VALUES (?,?,?, datetime('now', ?))",
        [("full01-full02", ROLE, ids[-1], "-2 hours"),
         ("shrt01-shrt02", ROLE, ids[9], "-1 hours")])
    con.commit()
    con.close()
    print(f"   [P4 подготовка] отметка отмотана на {back} (непрочитано {len(ids)}); открыты ДВА "
          f"актуальных батча: ПОЛНЫЙ last_id={ids[-1]} (выдан 2 ч назад) и КОРОТКИЙ last_id={ids[9]} (1 ч назад)")
    _, o4 = run(r4, ["--db", str(db4), "--role", ROLE, "--limit", "50"], tmp4)
    t4 = halves(o4)
    m4 = re.search(r"#(\d+)…#(\d+)", o4)
    shown = int(m4.group(2)) - back if m4 else -1
    warned = "УПЁРСЯ В ЛИМИТ" in o4
    ok4 = (t4 == ("full01", "full02")) if readable(o4, "P4") else None
    print(f"P4 перевыдаётся самый ПОЛНЫЙ батч: токен {t4[0]}-{t4[1]} · показано {shown} "
          f"из {len(ids)} нот · предупреждение об укорочении {'есть' if warned else 'НЕТ'} "
          f"→ {'✅' if ok4 else '🔴 отдан КОРОТКИЙ (выбор по времени выдачи, не по полноте)' if t4[0] == 'shrt01' else '🔴 ключ НОВЫЙ — ни одна из двух выдач не перевыдана' if ok4 is False else '⚠️ не поставлено'}")
    verdicts.append(ok4)

    # ── P5…P8: свойства, которые @TAXO назвала НЕПРОВЕРЕННЫМИ (#2752, #2759).
    # Она честно пометила, что про приход новых нот знает ИЗ КОДА, а не из замера.
    # Отвечаем не словом, а опытом.
    print("\n── свойства, названные непроверенными (@TAXO #2759)")

    # P5 — пустой батч: читать нечего ⇒ токен не выдаётся и батч не заводится
    tmp5 = workbench(sample); stands.append(tmp5)
    db5, r5 = tmp5 / ".mezosync" / "mezosync.db", with_reader(target, tmp5)
    con = sqlite3.connect(str(db5))
    hd5, = con.execute("SELECT MAX(id) FROM messages").fetchone()
    con.execute("UPDATE read_cursors SET last_read_id=? WHERE reader_role=?", (hd5, ROLE))
    con.execute("DELETE FROM read_batches WHERE role=?", (ROLE,))
    con.commit()
    con.close()
    _, o5 = run(r5, ["--db", str(db5), "--role", ROLE, "--limit", "5"], tmp5)
    con = sqlite3.connect(f"file:{db5}?mode=ro", uri=True)
    n5, = con.execute("SELECT COUNT(*) FROM read_batches WHERE role=?", (ROLE,)).fetchone()
    con.close()
    ok5 = halves(o5) == (None, None) and n5 == 0
    print(f"P5 пустой батч: токена нет · батчей заведено {n5} "
          f"→ {'✅ ничего не выдано и не записано' if ok5 else '🔴 выдан токен/батч на пустоте'}")
    verdicts.append(ok5)

    # P6 — смена --limit между вызовами: перевыдача не зависит от лимита
    tmp6 = workbench(sample); stands.append(tmp6)
    db6, r6 = tmp6 / ".mezosync" / "mezosync.db", with_reader(target, tmp6)
    con = sqlite3.connect(str(db6))
    hd6, = con.execute("SELECT MAX(id) FROM messages").fetchone()
    con.execute("UPDATE read_cursors SET last_read_id=? WHERE reader_role=?", (hd6 - 30, ROLE))
    con.execute("DELETE FROM read_batches WHERE role=?", (ROLE,))
    con.commit()
    con.close()
    _, a6 = run(r6, ["--db", str(db6), "--role", ROLE, "--limit", "3"], tmp6)
    _, b6 = run(r6, ["--db", str(db6), "--role", ROLE, "--limit", "30"], tmp6)
    span_a = re.search(r"#(\d+)…#(\d+)", a6)
    span_b = re.search(r"#(\d+)…#(\d+)", b6)
    ok6 = (halves(a6) == halves(b6)) and (span_a and span_b and span_a.group(0) == span_b.group(0))
    print(f"P6 смена --limit между вызовами: limit3 {span_a.group(0) if span_a else '?'} · "
          f"limit30 {span_b.group(0) if span_b else '?'} · токен "
          f"{'тот же' if halves(a6) == halves(b6) else 'РАЗНЫЙ'} "
          f"→ {'✅ лимит не рвёт перевыдачу' if ok6 else '🔴 больший лимит порождает другой батч'}")
    verdicts.append(ok6)

    # P7 — два ПАРАЛЛЕЛЬНЫХ вызова из разных процессов: батч должен быть один
    tmp7 = workbench(sample); stands.append(tmp7)
    db7, r7 = tmp7 / ".mezosync" / "mezosync.db", with_reader(target, tmp7)
    con = sqlite3.connect(str(db7))
    hd7, = con.execute("SELECT MAX(id) FROM messages").fetchone()
    con.execute("UPDATE read_cursors SET last_read_id=? WHERE reader_role=?", (hd7 - 20, ROLE))
    con.execute("DELETE FROM read_batches WHERE role=?", (ROLE,))
    con.commit()
    con.close()
    procs = [subprocess.Popen(
        [sys.executable, str(r7), "--db", str(db7), "--role", ROLE, "--limit", "5"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace", env=mezo_stand.stand_env(tmp7)) for _ in range(2)]
    outs = [p.communicate()[0] for p in procs]
    con = sqlite3.connect(f"file:{db7}?mode=ro", uri=True)
    n7, = con.execute("SELECT COUNT(*) FROM read_batches WHERE role=?", (ROLE,)).fetchone()
    con.close()
    ok7 = n7 == 1 and halves(outs[0]) == halves(outs[1])
    print(f"P7 два ПАРАЛЛЕЛЬНЫХ вызова: батчей в БД {n7} · токены "
          f"{'совпали' if halves(outs[0]) == halves(outs[1]) else 'РАЗОШЛИСЬ'} "
          f"→ {'✅ гонка не плодит батчи' if ok7 else '🔴 параллельные вызовы разъезжаются'}")
    verdicts.append(ok7)

    # P8 — НОВЫЕ ноты, пришедшие между чтениями, в перевыданный батч не входят.
    # @TAXO знала это из кода (:259-264) и честно пометила как непроверенное. Меряем.
    tmp8 = workbench(sample); stands.append(tmp8)
    db8, r8 = tmp8 / ".mezosync" / "mezosync.db", with_reader(target, tmp8)
    con = sqlite3.connect(str(db8))
    hd8, = con.execute("SELECT MAX(id) FROM messages").fetchone()
    con.execute("UPDATE read_cursors SET last_read_id=? WHERE reader_role=?", (hd8 - 6, ROLE))
    con.execute("DELETE FROM read_batches WHERE role=?", (ROLE,))
    con.commit()
    con.close()
    _, a8 = run(r8, ["--db", str(db8), "--role", ROLE, "--limit", "10"], tmp8)
    con = sqlite3.connect(str(db8))
    con.execute("INSERT INTO messages (writer_role, timestamp, body_md, tags, priority, resolved) "
                "VALUES ('COORD', datetime('now'), 'нота, пришедшая МЕЖДУ чтениями', NULL, 'normal', 0)")
    con.commit()
    new_id, = con.execute("SELECT MAX(id) FROM messages").fetchone()
    con.close()
    _, b8 = run(r8, ["--db", str(db8), "--role", ROLE, "--limit", "10"], tmp8)
    sp_a = re.search(r"#(\d+)…#(\d+)", a8)
    sp_b = re.search(r"#(\d+)…#(\d+)", b8)
    ok8 = (halves(a8) == halves(b8)) and sp_b and int(sp_b.group(2)) < new_id
    print(f"P8 новая нота между чтениями (#{new_id}): было {sp_a.group(0) if sp_a else '?'} · "
          f"стало {sp_b.group(0) if sp_b else '?'} · токен "
          f"{'тот же' if halves(a8) == halves(b8) else 'РАЗНЫЙ'} "
          f"→ {'✅ новое НЕ втягивается, ждёт следующего батча' if ok8 else '🔴 набор нот батча поехал под ack'}")
    verdicts.append(ok8)

    # P9 — САМОЕ ЧАСТОЕ: разведка малым лимитом → совет инструмента → полный вызов.
    # Ридер сам печатает «Нужен весь хвост сразу — --limit K». Роль выполняет совет,
    # а перевыдача отдаёт ПРЕЖНИЙ короткий батч — и предупреждение об остатке при этом
    # ИСЧЕЗАЕТ (остаток считается от полной выборки ДО урезания: там хвоста уже нет).
    # ⇒ ответ выглядит как «всё прочитано». Это тихая потеря видимости по ШТАТНОМУ пути,
    # а не по редкому: «маленький вызов → полный → ack полного» — самый частый паттерн
    # контура (@STUD #2698). Свойство: после перевыдачи остаток обязан быть НАЗВАН.
    tmp9 = workbench(sample); stands.append(tmp9)
    db9, r9 = tmp9 / ".mezosync" / "mezosync.db", with_reader(target, tmp9)
    con = sqlite3.connect(str(db9))
    hd9, = con.execute("SELECT MAX(id) FROM messages").fetchone()
    con.execute("UPDATE read_cursors SET last_read_id=? WHERE reader_role=?", (hd9 - 30, ROLE))
    con.execute("DELETE FROM read_batches WHERE role=?", (ROLE,))
    con.commit()
    con.close()
    # ⚠️ РЕФАЙНМЕНТ 2026-07-27 (заявка COORD #2862, врезка `83e8882`). Ридер развёл подачу на две
    # ветки, и P9 стал ЛОЖНО-КРАСНЫМ: остаток теперь назван ЧЕСТНЕЕ прежнего («БАТЧ ПЕРЕВЫДАН
    # (R16) … За ним ещё 7 нот»), а укус краснел — потому что искал остаток ОДНОЙ строчной
    # формой `за ним ещё`. Тест знал ТИПОГРАФИКУ ответа, а не его СМЫСЛ, — мой же класс
    # «проверка знает форму, а не смысл». Текст под тест НЕ подгонялся (COORD прав: тест не
    # диктует формулировку) — расширен тест. Три правки: (а) регистронезависимо, (б) «ПЕРЕВЫДАН»
    # и форма у самой команды ack («за этим батчем ещё N») — валидные способы назвать остаток,
    # (в) при перевыдаче совет `--limit K` НЕ печатается НАМЕРЕННО: до ack он бесполезен, любой
    # лимит вернёт тот же батч. ⇒ этот совет в перевыдаче — теперь ДЕФЕКТ подачи, а не норма.
    _, a9 = run(r9, ["--db", str(db9), "--role", ROLE, "--limit", "3"], tmp9)
    hint = re.search(r"Нужен весь хвост сразу — --limit (\d+)", a9)
    advised = hint.group(1) if hint else "30"
    _, b9 = run(r9, ["--db", str(db9), "--role", ROLE, "--limit", advised], tmp9)
    # записок в выдаче — по первой строке: чужие и свои печатаются заголовками, без «--- #»
    shown9 = re.search(r"\[begin-of-batch\] (\d+) нот", b9)
    got = int(shown9.group(1)) if shown9 else 0
    named = bool(re.search(r"за ним ещё \d+ нот|за этим батчем ещё \d+ нот|УПЁРСЯ В ЛИМИТ"
                          r"|ПЕРЕВЫДАН", b9, re.I))
    reissued = bool(re.search(r"ПЕРЕВЫДАН", b9, re.I))
    # роль зовут к ack — единственное, что РАБОТАЕТ в этом состоянии
    points_to_ack = bool(re.search(r"ack", b9, re.I)) and reissued
    useless = reissued and bool(re.search(r"Нужен весь хвост сразу — --limit", b9))
    full = got >= int(advised)
    ok9 = (full or (named and (points_to_ack or not reissued))) and not useless
    how = ("выдал весь хвост" if full else
           "перевыдал прежний батч, остаток назван, зовёт к ack" if reissued and ok9 else
           "остаток назван" if named and ok9 else
           "СОВЕТУЕТ --limit в перевыдаче — совет бесполезен до ack" if useless else
           "МОЛЧАЛИВЫЙ короткий ответ")
    print(f"P9 совет инструмента исполним: советовал --limit {advised} → выдал {got} нот · "
          f"{how} → {'✅' if ok9 else '🔴 роль выполнила совет и осталась без пути дальше'}")
    verdicts.append(ok9)

    # Судьбу стендов решает mezo_stand.finish() по исходу ВСЕГО прогона, а не этот вызов:
    # прежняя строка «оставлены для разбора» печаталась и при успехе, за ней следовало
    # «убрано временных каталогов» — вывод противоречил сам себе (правка PROTO 24.09).
    print("\n   стенды свойств (при успехе всего прогона убираются, при провале остаются для разбора):")
    for s in stands:
        print("   ·", s)
    names = ("P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9")
    ok = all(v is True for v in verdicts)
    done = sum(1 for v in verdicts if v is True)
    unset = [n for n, v in zip(names, verdicts) if v is None]
    print(f"\n{'✅ R16 ДЕРЖИТСЯ' if ok else '🔴 R16 ДЕРЖИТСЯ НЕ ЦЕЛИКОМ'} — {len(names)} свойств, "
          f"выполнено {done}/{len(names)}"
          + (f" · НЕ ПОСТАВЛЕНО: {', '.join(unset)}" if unset else ""))
    verify.last = dict(zip(names, verdicts))
    return 0 if ok else 1


# ──────────────────────────────────────────────────────────────────────────────
# МУТАНТЫ — доказательство, что зелёное здесь что-то значит.
# Укус, который не умеет краснеть, — украшение. Прежняя версия этого укуса была
# зелёной на пропатченном baseline и читалась как «боль не воспроизводится»;
# лечим не обещанием, а проверкой: портим ридер известным способом и требуем красного.
READFEED = "FeedWriteBody.ReadFeed.cs"
# Помощник: поломка включена переменной среды; без неё копия службы ведёт себя как настоящая
SWITCH_EDIT = (READFEED, "internal static partial class FeedWriteBody\n{\n",
               "internal static partial class FeedWriteBody\n{\n"
               "    private static bool BiteBroken(string name) => Environment.GetEnvironmentVariable(\"BITE_R16_BREAK\") "
               "== name;\n\n")
MUTANTS = {
    # M1 — снять R16 целиком: перевыдачи нет, каждый вызов рождает новый токен. Опор у свойства P1 три, и снять надо
    # все: поиск неподтверждённой выдачи, поиск выдачи с тем же верхом и запрет базы на вторую такую строку
    # (ux_batch_race: UNIQUE(role, last_id) WHERE acked_at IS NULL; снимается INSERT OR REPLACE).
    "M1-нет-перевыдачи": ([
        (READFEED, "        var issued = conn.One(OpenIssue, a.Role, mark);\n",
         '        var issued = BiteBroken("M1-нет-перевыдачи") ? null : conn.One(OpenIssue, a.Role, mark);\n'),
        (READFEED, "        if (token is null)\n",
         '        if (BiteBroken("M1-нет-перевыдачи")) token = null;\n        if (token is null)\n'),
        (READFEED, "            conn.Execute(InsertBatch, token,",
         '            conn.Execute(BiteBroken("M1-нет-перевыдачи") ? InsertBatch.Replace("INSERT", "INSERT OR REPLACE") '
         ": InsertBatch, token,"),
    ], "P1"),
    # M2 — ПЕРВАЯ версия R16 у COORD: перевыдаём открытый батч БЕЗ проверки «новее отметки». Именно это дало бы
    # укороченный древний диапазон = тихую потерю видимости. Замены две: второй раз читающий защищён правилом
    # «прежний батч вне окна выборки ⇒ выдаём новый»; пока снята одна защита, P3 честно держится на другой.
    "M2-перевыдаёт-протухший": ([
        (READFEED, "conn.One(OpenIssue, a.Role, mark)",
         'conn.One(OpenIssue, a.Role, BiteBroken("M2-перевыдаёт-протухший") ? mark - 100000 : mark)'),
        (READFEED, "            if (kept.Count == 0) issued = null;\n",
         '            if (kept.Count == 0 && BiteBroken("M2-перевыдаёт-протухший")) { }\n'
         "            else if (kept.Count == 0) issued = null;\n"),
    ], "P3"),
    # M3 — ОТКАТ ПОДАЧИ к дефекту, который COORD починил `83e8882`: ветка перевыдачи снята, и роль снова получает
    # «упёрся в лимит» + совет `--limit N`, БЕСПОЛЕЗНЫЙ до ack (любой лимит вернёт тот же батч). Механика при этом
    # честна — врёт ОДНА ветка подачи. P9 проваливается по признаку `useless`.
    "M3-совет-бесполезен-в-перевыдаче": ([
        (READFEED, "            text.Add(held\n                ? $\"⚠️  БАТЧ ПЕРЕВЫДАН (R16)",
         "            text.Add(held && !BiteBroken(\"M3-совет-бесполезен-в-перевыдаче\")\n"
         "                ? $\"⚠️  БАТЧ ПЕРЕВЫДАН (R16)"),
    ], "P9"),
    # M4 — из двух неподтверждённых выдач берётся последняя по часу, а не самая полная (дефект, найденный 26.07)
    "M4-выбор-по-времени": ([
        (READFEED, "conn.One(OpenIssue, ",
         'conn.One(BiteBroken("M4-выбор-по-времени") ? OpenIssue.Replace("last_id DESC, issued_at DESC", "issued_at DESC") '
         ": OpenIssue, "),
    ], "P4"),
}


def selftest(target, sample):
    """Проверяем ЧУВСТВИТЕЛЬНОСТЬ приёмки: на испорченной копии службы она обязана провалиться,
    и провалиться ИМЕННО тем свойством, которое сломано.

    Сперва — прогон БЕЗ поломки (с 18.12.2026). Суд ниже («код не 0 и ожидаемое свойство ложно»)
    на прогоне, где не выполняется ни одно свойство, верен сам собой: такая самопроверка
    печатала бы «ПРОЙДЕНА», не испытав ничего. Не прошёл — код 1 и «самопроверка невозможна»."""
    print(f"{'='*72}\n[прогон без поломки] обязан пройти — иначе судить поломки не на чем\n{'='*72}")
    if verify(target, sample) != 0:
        print(f"\n{'='*72}\n🔴 ПРИЁМКА НЕ ПРОХОДИТ БЕЗ ПОЛОМКИ — самопроверка невозможна: "
              "на таком прогоне каждая нарочная поломка выглядела бы пойманной")
        return 1
    global BROKEN_EXE
    edits = [SWITCH_EDIT, *(edit for changes, _expect in MUTANTS.values() for edit in changes)]
    try:
        BROKEN_EXE = mezo_stand.build_broken_service(target, edits, mezo_stand.new("bite-r16-mutants-"))
    except mezo_stand.BrokenServiceRefused as e:
        die("копия службы с нарочными поломками не построена", str(e))
    all_ok = True
    for name, (_changes, expect) in MUTANTS.items():
        print(f"\n{'='*72}\n[нарочная поломка {name}] ожидаем 🔴 по {expect}\n{'='*72}")
        os.environ[SWITCH_ENV] = name          # среду стенда mezo_stand.stand_env собирает из своей
        rc = verify(target, sample)
        del os.environ[SWITCH_ENV]
        got = getattr(verify, "last", {})
        good = rc != 0 and got.get(expect) is False
        all_ok &= good
        print(f"\n⇒ поломка {name}: rc={rc}, {expect}={'🔴' if got.get(expect) is False else '✅'} "
              f"— {'✅ приёмка ЧУВСТВИТЕЛЬНА' if good else '🔴 ПРИЁМКА СЛЕПА: порча не поймана'}")
    # ⚠️ число мутантов СЧИТАЕТСЯ, а не пишется словом: до 2026-07-27 здесь стояло «обе
    # известные порчи», и с приходом M3 строка стала врать в момент расширения самопроверки.
    print(f"\n{'='*72}\n{'✅ САМОПРОВЕРКА ПРОЙДЕНА' if all_ok else '🔴 САМОПРОВЕРКА ПРОВАЛЕНА'} "
          f"— приёмка {'ловит' if all_ok else 'НЕ ловит'} все {len(MUTANTS)} известные порчи "
          f"({', '.join(MUTANTS)})")
    return 0 if all_ok else 1


# ──────────────────────────────────────────────────────────────────────────────
def demo(baseline, target, sample):
    """ДЕМОНСТРАЦИЯ боли. Не тест: показывает «до» и «после» рядом.
    Предусловие «baseline действительно ДО» ПРОВЕРЯЕТСЯ — иначе rc=2."""
    tmp = workbench(sample)
    db = tmp / ".mezosync" / "mezosync.db"
    base = with_reader(baseline, tmp)
    cur, total, stale, head, unread = state(db, ROLE)
    if unread < 2:
        die(f"в образце нечего читать роли {ROLE} (непрочитанных {unread})")
    print(f"[демонстрация R16] baseline: {baseline}")
    print(f"   состояние {ROLE}: отметка {cur} · непрочитано {unread} · "
          f"открытых батчей {total} (протухших {stale})\n")

    (o1, t1), (o2, t2) = read_twice(base, db, tmp)
    require_readable(o1, "baseline")
    if t1 == t2:
        die("указанный baseline УЖЕ несёт R16 — это не «до»-версия",
            f"два вызова дали один токен {t1[0]}-{t1[1]}",
            "возьми версию ДО применения, напр.: git show <коммит-до>:scripts/read-messages.py",
            "или гоняй регрессию вместо демонстрации: bite-r16.py verify")

    print("── ДО (baseline): два вызова подряд")
    print(f"   вызов 1 → {t1[0]}-{t1[1]}")
    print(f"   вызов 2 → {t2[0]}-{t2[1]}   (ДРУГОЙ — прежний батч обесценен)")
    rc, out = run(base, ["--db", str(db), "--role", ROLE, "--ack", f"{t1[0]}-{t2[1]}"], tmp)
    print(f"   ack СКЛЕЙКОЙ из разных вызовов → rc={rc}: {out.strip().splitlines()[0]}")
    print("   ⇒ роль всё делала аккуратно; половинки просто пришли из разных выводов.\n")

    tmp2 = workbench(sample)
    db2, tgt = tmp2 / ".mezosync" / "mezosync.db", with_reader(target, tmp2)
    (p1, c1), (p2, c2) = read_twice(tgt, db2, tmp2)
    require_readable(p1, "target")
    print("── ПОСЛЕ (целевой ридер): два вызова подряд")
    print(f"   вызов 1 → {c1[0]}-{c1[1]}")
    print(f"   вызов 2 → {c2[0]}-{c2[1]}   {'(ТОТ ЖЕ ✅)' if c1 == c2 else '(другой 🔴)'}")
    print("\n📌 Это ДЕМОНСТРАЦИЯ, а не приёмка. Приёмка — `bite-r16.py verify`.")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", default="verify",
                    choices=["verify", "demo", "selftest"])
    ap.add_argument("--target", default=None,
                    help="проверяемый читающий (по умолчанию — mezo_target.script('read-messages.py'))")
    ap.add_argument("--baseline", default=None, help="ДО-версия читающего (только для demo)")
    a = ap.parse_args()
    # --sandbox снят 2026-09-24: раньше указывал на ~/.mezosync-sandbox как на источник
    # стендов, и это и была находка PROTO (давняя копия, устаревшая схема). Источник
    # стендов теперь один — снимок живой базы (sample_db), у него нет смысла в отдельном
    # флаге: подменить его значило бы вернуть тот же класс беды под другим именем.

    target = Path(a.target).resolve() if a.target else mezo_target.script("read-messages.py")
    if not target.exists():
        die(f"нет целевого читающего: {target}")
    print(f"испытан: {mezo_target.label()}")
    if a.mode in ("verify", "selftest"):
        require_service(target)

    sample_root = mezo_stand.new("bite-r16-sample-")
    sample = sample_db(sample_root)

    if a.mode == "verify":
        return verify(target, sample)
    if a.mode == "selftest":
        return selftest(target, sample)
    if not a.baseline:
        die("demo требует --baseline <ДО-версия read-messages.py>",
            "именно этого не хватало прежней версии приёмки: точка отсчёта бралась молча "
            "из песочницы и после вставки оказывался уже почищенным (COORD #2748)")
    bp = Path(a.baseline).resolve()
    if not bp.exists():
        die(f"нет baseline: {bp}")
    return demo(bp, target, sample)


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main() or 0))
