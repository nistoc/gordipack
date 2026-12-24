# -*- coding: utf-8 -*-
r"""
bite-off-pool.py — приёмка П① пула (план «Роли не забывают»): ворота «новое — в пул»
и статус «заморожена» с обязательным условием разморозки.

Случаи (на ПОДСТАВНОЙ базе, mezo_stand.empty_db; суд по подсаженным карточкам, живая база
только читается):
  ① активный пул есть (ЕДИНСТВЕННЫЙ), карточка заводится БЕЗ --track → рождается
    ЗАМОРОЖЕННОЙ с условием разморозки (карточка #399 ступень ③ поглотила прежнее
    предупреждение: при одном активном наборе оно заменено заморозкой)
  ② с --track → предупреждения НЕТ (тихо)
  ③ ВСТРЕЧНЫЙ: активного пула НЕТ вовсе → предупреждения НЕТ (вечно горящее слепит)
  ④ frozen БЕЗ условия разморозки → ОТКАЗ (код 1, слова про условие)
  ⑤ frozen С условием → принят; в list --status frozen виден 🧊 и само условие
  ⑥ frozen НЕ в открытых: обычный list его не несёт
  ⑦ ОБРАТНЫЙ ХОД: ворота frozen сняты в копии инструмента → ④ проходит молча (краснеет)
     Способ поломки (этап Э4, карточка #806): перевод состояния исполняет служба (тело «backlog-write»
     на C#, BacklogWriteBody.Status.cs), а backlog.py — тонкий клиент, править его текст бесполезно.
     Проверка условия снимается в КОПИИ исходников службы, копия собирается и подставляется копии
     клиента (mezo_stand.build_broken_service, point_client_to). Якорь не нашёлся или копия не
     собралась — ⑦ «НЕ ЗАПУСТИЛАСЬ», это провал, а не «поймана».
  ⑧ контроль: живая база прогоном не изменилась — по своим следам (роль ZZR, пул TRACK-ZZOFF),
     а не по размеру и времени файла: те меняет любая чужая запись (карточка #483)
"""
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_target  # noqa: E402 — испытуемое через общий выбор копии (карточка #682)

SCRIPTS = mezo_target.scripts_root()
LIVE_DB = mezo_paths.live_db()
sys.path.insert(0, str(SCRIPTS))
# mezo_stand — из каталога самой приёмки, той же версии пакета (Э6: empty_db есть только с этой
# версии; scripts/ живого контура до установки выпуска — прежней). Порядок поиска модулей для
# испытуемых инструментов прежний: вставка снимается сразу после импорта.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand  # noqa: E402
sys.path.pop(0)

OK = FAIL = 0


def case(name, cond, detail=""):
    global OK, FAIL
    print(("✅" if cond else "🔴"), name)
    if detail:
        print(f"   {detail}")
    OK, FAIL = OK + (1 if cond else 0), FAIL + (0 if cond else 1)


def run(script, *args, db):
    # ВОЗВРАТ (14.09, проверяющий на g4): `dict(os.environ, ...)` пропускал среду
    # ВЫЗЫВАЮЩЕГО как есть — ДВЕ беды разом.
    #   ⛔ ОПАСНО: если у вызывающего задан MEZO_CONTAINER ЖИВОГО контура, копия
    #     инструмента внутри стенда (случай ⑦, weak/) унаследовала бы ЕГО и могла
    #     принять себя за живой контур — стенд обязан быть заперт в СЕБЕ.
    #   ⛔ ЛОМАЕТСЯ: если у вызывающего MEZO_CONTAINER вовсе НЕ задан (обычная среда
    #     роли — контейнер находится маркером `.mezosync/mezosync.db` вверх по дереву
    #     или файлом local.paths, а не переменной), копия backlog.py в случае ⑦ лежит
    #     ВНЕ контейнера — в системном temp — и не находит ни маркера, ни local.paths:
    #     mezo_paths.container_root() падает SystemExit'ом ДО патченной строки ANCHOR.
    #     ⑦ путает эту чужую поломку со своей и молчит о снятых воротах — ту же беду
    #     словами по коду нашёл проверяющий (`os.environ` «как есть»).
    #   Лечится ЗАКРЕПЛЕНИЕМ контейнера ЗА СТЕНДОМ — готовым помощником
    #     mezo_stand.stand_env(stand): ставит MEZO_CONTAINER=str(stand) ЯВНО. При
    #     заданной переменной container_root() возвращает её БЕЗ проверки маркера
    #     (ветка env, mezo_paths.py) — падать нечему; а путь стенда никогда не
    #     совпадёт с живым контуром, поэтому lease.check() (сравнивает db с
    #     mezo_paths.live_db()) не спутает копию с живой базой и не станет её судить.
    env = mezo_stand.stand_env(stand, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, str(script), "--db", str(db), *args],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


stand = mezo_stand.new("off-pool-")
db = stand / "mezosync.db"
# свои следы на стенде: по ним ⑧ судит, не попали ли записи в живую базу (карточка #483)
MARKS = ['ZZR', 'TRACK-ZZOFF']
live_before = mezo_stand.traces(LIVE_DB, MARKS)
# подставная база (Э6, карточка #680): схема живой без строк, строки сажает приёмка
mezo_stand.empty_db(LIVE_DB, db)
con = sqlite3.connect(str(db))
con.execute("UPDATE tracks SET status='paused' WHERE status='active'")
con.execute("INSERT INTO tracks (track_id, title, status) VALUES "
            "('TRACK-ZZOFF','пул приёмки','active')")
try:
    con.execute("DELETE FROM leases")
except sqlite3.OperationalError:
    pass
con.commit()
con.close()

BK = SCRIPTS / "backlog.py"

# ① без --track при активном пуле → предупреждение
rc, out = run(BK, "add", "--role", "ZZR", "--actor", "ZZR",
              "--title", "проба вне пула", "--body", "тело",
              "--done-when", "критерий", db=db)
case("① без --track при ЕДИНСТВЕННОМ активном пуле → карточка ЗАМОРОЖЕННАЯ (#399)",
     rc == 0 and "ЗАМОРОЖЕННОЙ" in out and "frozen" in out)

# ② с --track → тихо
rc, out2 = run(BK, "add", "--role", "ZZR", "--actor", "ZZR",
               "--title", "проба в пуле", "--body", "тело",
               "--done-when", "критерий", "--track", "TRACK-ZZOFF", db=db)
case("② с --track → предупреждения нет", rc == 0 and "новое — только в пул" not in out2)

# ③ встречный: активного пула нет
con = sqlite3.connect(str(db))
con.execute("UPDATE tracks SET status='paused' WHERE track_id='TRACK-ZZOFF'")
con.commit()
con.close()
rc, out3 = run(BK, "add", "--role", "ZZR", "--actor", "ZZR",
               "--title", "проба без пула вовсе", "--body", "тело",
               "--done-when", "критерий", db=db)
case("③ активного пула нет → предупреждения нет (вечно горящее слепит)",
     rc == 0 and "новое — только в пул" not in out3)
con = sqlite3.connect(str(db))
con.execute("UPDATE tracks SET status='active' WHERE track_id='TRACK-ZZOFF'")
zzid = con.execute("SELECT id FROM backlog WHERE title='проба вне пула'").fetchone()[0]
con.commit()
con.close()

# ④ frozen без условия → отказ
rc, out4 = run(BK, "status", str(zzid), "frozen", "--actor", "ZZR", db=db)
case("④ frozen БЕЗ условия разморозки → отказ", rc == 1 and "УСЛОВИЯ РАЗМОРОЗКИ" in out4)

# ⑤ frozen с условием → принят, условие на витрине
rc, _ = run(BK, "status", str(zzid), "frozen", "--actor", "ZZR",
            "--note", "условие разморозки: пул закрыт", db=db)
rc5, out5 = run(BK, "list", "--role", "ZZR", "--status", "frozen", db=db)
case("⑤ frozen с условием → принят; 🧊 и условие видны в list --status frozen",
     rc == 0 and rc5 == 0 and "🧊" in out5 and "условие разморозки: пул закрыт" in out5)

# ⑥ frozen не в открытых
_, out6 = run(BK, "list", "--role", "ZZR", db=db)
case("⑥ открытый list замороженную НЕ несёт", f"#{zzid} " not in out6)

# ⑦ обратный ход: ворота сняты в копии
# ПРИЧИНА ПЕРЕМЕРЕНА ПО КОДУ (не прежняя догадка «копии не хватает файла» — та была
# верна классом, но не названа строкой): ручной список из пяти имён ниже НЕ входил
# в транзитивных соседей backlog.py. backlog.py строка 52 — `import mezo_hints`
# — БЕЗУСЛОВНЫЙ (не в try/except, в отличие от `local_time` и `import lease` внутри
# mezo_paths.resolve_db, которые поломку соседа переживают). Файла mezo_hints.py
# в списке не было ⇒ копия падала ИМПОРТОМ РАНЬШЕ, чем доходила до строки ANCHOR:
# `ModuleNotFoundError: No module named 'mezo_hints'` (перемерено прямым импортом
# копии 14.09). ⑦ поэтому не судил снятое условие вовсе — молчал о падении импорта:
# rc7=1, а «УСЛОВИЯ РАЗМОРОЗКИ» отсутствовало в выводе НЕ ПОТОМУ, что ворота
# обойдены, а потому, что до них не дошло. Чинится копированием ЧЕРЕЗ
# mezo_stand.copy_tool (карточка #572): она берёт соседей ТРАНЗИТИВНО замером
# (ast.walk по import/from-import), а не именами руками — тем самым классом
# «поодиночке не работают 43 из 60 в .mezosync/scripts», который этот помощник
# и закрывает.
# ЭТАП Э4 (карточка #806): проверка «заморозить без условия нельзя» переехала в службу
# (BacklogWriteBody.Status.cs), правка текста клиента её больше не снимает. Снимается она в копии
# исходников службы: условие отказа сравнивает новое состояние со словом, которого среди состояний нет,
# и потому не срабатывает никогда (постоянное «ложь» сборка службы не пропускает: недостижимый код
# у неё — ошибка). Копии клиента на стенде подставляется собранная поломанная служба.
GATE_OFF = [("BacklogWriteBody.Status.cs",
             'if (newStatus == "frozen" && PyText.Strip(note).Length == 0)',
             'if (newStatus == "поломка: проверка условия снята" && PyText.Strip(note).Length == 0)')]
weak = stand / "weak"
copied_backlog = mezo_stand.copy_tool(BK, weak)
con = sqlite3.connect(str(db))
zzid2 = con.execute("SELECT id FROM backlog WHERE title='проба в пуле'").fetchone()[0]
con.close()
try:
    weak_exe = mezo_stand.build_broken_service(BK, GATE_OFF, stand / "wall-weak")
    mezo_stand.point_client_to(weak, weak_exe)
except mezo_stand.BrokenServiceRefused as e:
    print(f"🔴 ⑦ НЕ ЗАПУСТИЛАСЬ — ОБРАТНЫЙ ХОД (проверка условия разморозки): {e}. "
          "Это НЕ «защита цела» и НЕ «поймана».")
    FAIL += 1
else:
    rc7, out7 = run(copied_backlog, "status", str(zzid2), "frozen", "--actor", "ZZR", db=db)
    case("⑦ обратный ход: проверка условия снята → заморозка без условия ПРОХОДИТ (④ проваливается)",
         rc7 == 0 and "УСЛОВИЯ РАЗМОРОЗКИ" not in out7)

live_after = mezo_stand.traces(LIVE_DB, MARKS)
case("⑧ живая база прогоном не изменилась (своих следов в ней не прибавилось)",
     live_before == live_after, f"до {live_before or 'нет'} · после {live_after or 'нет'}")

print(f"\nИТОГ: {OK}/{OK + FAIL}")
raise SystemExit(mezo_stand.finish(0 if FAIL == 0 else 1))
