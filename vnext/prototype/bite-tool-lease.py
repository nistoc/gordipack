#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-tool-lease — приёмка объявления о правке инструмента (карточка #204).

    python <КОНТУР>/vnext-tools/bite-tool-lease.py

Случаи (различающий = механизм обязан ответить ИНАЧЕ, а не одинаково):
  ① контроль: объявлений нет — ничего не изменилось, инструменты работают молча
  ② чужое объявление, ПИШУЩИЙ инструмент → ОТКАЗ, и в отказе имя, причина, чем спросить  РАЗЛИЧАЮЩИЙ
  ③ чужое объявление, ЧИТАЮЩИЙ инструмент → предупреждение, но РАБОТА ИДЁТ               РАЗЛИЧАЮЩИЙ
  ④ СВОЁ объявление → не мешает вовсе: иначе правящая роль не смогла бы отлаживать своё        РАЗЛИЧАЮЩИЙ
  ⑤ ПРОСРОЧЕННОЕ объявление → не мешает никому, забытое не держит контур                     РАЗЛИЧАЮЩИЙ
  ⑥ снятое объявление → не мешает; чужое снять НЕЛЬЗЯ                                    РАЗЛИЧАЮЩИЙ
  ⑦ объявление без причины / на сутки → ОТКАЗ при взятии                                 РАЗЛИЧАЮЩИЙ
  ⑧ объявление закрывает СВЯЗАННУЮ ГРУППУ: одна запись — несколько имён                          РАЗЛИЧАЮЩИЙ
  ⑨ установка новой версии НЕДЕЛИМА и между томами ОТКАЗЫВАЕТ                        РАЗЛИЧАЮЩИЙ
  ⑩ объявление на САМ инструмент объявлений снимается (не запирает себя)          РАЗЛИЧАЮЩИЙ
  ⑪ объявление живого контура НЕ мешает работе на КОПИИ базы (приёмкам)          РАЗЛИЧАЮЩИЙ
  Карточка 836 — `take` отказывает поверх чужого живого объявления (код 3), если не назван --alongside:
  ⑫ отказ: номер, роль, причина, срок, чем спросить, как взять рядом; лишних записей нет    РАЗЛИЧАЮЩИЙ
  ⑬ отказ записал ожидание, и снятие называет ждущего                                      РАЗЛИЧАЮЩИЙ
  ⑭ --alongside выдаёт второе объявление и пишет отдельную запись в журнал                 РАЗЛИЧАЮЩИЙ
  ⑮ --alongside с пустой причиной отказывает, ничего не записано                            РАЗЛИЧАЮЩИЙ
  ⑯–⑲ не мешают: своё · чужое просроченное · чужое снятое · чужое на другое имя            РАЗЛИЧАЮЩИЙ
  ⑳ частичное пересечение имён — отказ, общее имя названо                                   РАЗЛИЧАЮЩИЙ
  ㉑ слова-пометки не сравниваются, а имя за пометкой — сравнивается                         РАЗЛИЧАЮЩИЙ
  ㉒ имена через запятую накрывают каждое имя при взятии                                      РАЗЛИЧАЮЩИЙ
  ㉓ имена через запятую накрывают каждое имя при проверке пишущего инструмента               РАЗЛИЧАЮЩИЙ
  ㉔ два взятия одновременно: второе не проходит поверх первого                              РАЗЛИЧАЮЩИЙ
  ㉕ лишний --alongside без чужих объявлений: сказано, что не понадобился, записи нет        РАЗЛИЧАЮЩИЙ
  ㉖ ожидание записать нельзя: отказ при взятии говорит «НЕ записано», а не «записано»       РАЗЛИЧАЮЩИЙ
  ㉗ то же у отказа пишущему инструменту                                                     РАЗЛИЧАЮЩИЙ
  Нарочные поломки (П1–П15): случаи ⑫–㉗ гонятся заново, множество не прошедших обязано совпасть с записанным ожидаемым.
  Поломка ставится в копии lease.py стенда или в копии исходников службы (SERVICE_BREAKS): занятость при взятии судит
  служба. Собрать её здесь нечем — эти поломки не проверены, код 2: это не «поймана» и не «прошла».

⛔ Живого контура НЕ касается: копия базы и копия каталога инструментов во временном месте.
Среда каждого запуска испытуемого закреплена за стендом (mezo_stand.stand_env, карточка 837):
MEZO_CONTAINER вызывающего инструментам стенда не достаётся.
"""
from __future__ import annotations

import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале
import mezo_target  # noqa: E402 — какую копию испытываем, решается одним местом

LIVE_DB = mezo_paths.live_db()
LIVE_SCRIPTS = mezo_target.scripts_root()
CASES = DIFFER = 0


def case(title, ok, detail, differ=False):
    global CASES, DIFFER
    CASES += 1
    DIFFER += bool(differ)
    print(f"{'✅' if ok else '🔴'} {title}")
    print(f"   {detail}")
    return ok


STAND_ROOT = None    # корень стенда приёмки (над .mezosync); ставит main() сразу после mezo_stand.new


def _stand_root():
    """Корень стенда для среды запуска. До создания стенда запускать испытуемое нельзя."""
    if STAND_ROOT is None:
        raise AssertionError("запуск испытуемого до создания стенда: STAND_ROOT не поставлен")
    return STAND_ROOT


def _lease_keys(env, role, testmode=True):
    """Ключи механизма объявлений поверх готовой среды стенда — общие для run и _popen."""
    env.pop("MEZO_LEASE_BYPASS", None)
    # Приёмка работает на КОПИИ базы, а объявления действуют в живом контуре — без этой
    # договорённости испытывать механизм было бы не на чем. testmode=False нужен случаю ⑪,
    # который проверяет ровно обратное: что на копии объявление молчит.
    if testmode:
        env["MEZO_LEASE_TEST"] = "1"
    else:
        env.pop("MEZO_LEASE_TEST", None)
    if role:
        env["MEZO_ROLE"] = role
    else:
        env.pop("MEZO_ROLE", None)


def run(argv, role=None, cwd=None, testmode=True):
    # Среда закреплена за стендом (карточка 837): MEZO_CONTAINER вызывающего испытуемым не достаётся.
    # Раньше инструмент стенда наследовал его — с ключом живого контура --db направлял только базу.
    env = mezo_stand.stand_env(_stand_root())
    _lease_keys(env, role, testmode)
    r = subprocess.run([sys.executable, *argv], capture_output=True, text=True,
                       encoding="utf-8", timeout=120, env=env, cwd=cwd)
    return (r.stdout or "") + (r.stderr or ""), r.returncode


# Метки новых случаев (карточка 836): по ним поломки называют, какие случаи они обязаны уронить.
LABEL = {"T1": "⑫", "T2": "⑬", "T3": "⑭", "T4": "⑮", "T5a": "⑯", "T5b": "⑰", "T5c": "⑱",
         "T5d": "⑲", "T6": "⑳", "T7": "㉑", "T8a": "㉒", "T8b": "㉓", "T9": "㉔", "T10": "㉕",
         "T11": "㉖", "T12": "㉗"}


def _sql(db, query, args=()):
    c = sqlite3.connect(db)
    try:
        return c.execute(query, args).fetchall()
    finally:
        c.close()


def _count(db, query, args=()):
    return _sql(db, query, args)[0][0]


def _popen(argv, role=None):
    # Та же закреплённая среда, что у run: второй процесс случая ㉔ идёт в том же стенде.
    env = mezo_stand.stand_env(_stand_root())
    _lease_keys(env, role)
    return subprocess.Popen([sys.executable, *argv], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", env=env)


def new_cases(scripts, root, template_db, body, report):
    """Случаи карточки 836 на заданном каталоге инструментов. Возвращает множество НЕ прошедших.

    report(id, title, ok, detail) — печатает случай (основной прогон) или молчит (прогон под поломкой).
    Каждый случай берёт свою копию чистой базы: объявлений и ожиданий в ней нет.
    """
    lease = str(scripts / "lease.py")
    save = str(scripts / "save-phoenix.py")
    root.mkdir(parents=True, exist_ok=True)
    failed = set()
    counter = [0]

    def fresh():
        counter[0] += 1
        dbp = root / f"c{counter[0]}.db"
        shutil.copyfile(template_db, dbp)
        return dbp

    def take(dbp, role, tools, extra=(), reason=None, minutes="30"):
        return run([lease, "take", "--db", str(dbp), "--role", role, "--tools", tools,
                    "--reason", reason or f"проба {role}", "--minutes", minutes, *extra])

    def done(cid, title, ok, detail):
        if not ok:
            failed.add(cid)
        report(cid, title, ok, detail)

    def leases(dbp):
        return _count(dbp, "SELECT count(*) FROM tool_leases")

    def lease_id(out):
        return "".join(c for c in out.split("ОБЪЯВЛЕНО #")[1].split()[0] if c.isdigit())

    # ── T1 отказ
    db1 = fresh()
    out0, c0 = take(db1, "CORE", "x-tool.py", reason="правка x-tool для пробы")
    core_id = lease_id(out0)
    out, code = take(db1, "PROTO", "x-tool.py")
    n_leases = leases(db1)
    n_audit = _count(db1, "SELECT count(*) FROM audit_log WHERE action='lease_take' AND actor_role='PROTO'")
    done("T1", "чужое живое объявление на то же имя → отказ с номером, ролью, причиной, сроком, "
               "командой «спросить» и подсказкой --alongside; лишних записей нет",
         c0 == 0 and code == 3 and f"#{core_id}" in out and "CORE" in out
         and "правка x-tool для пробы" in out and "UTC" in out and "lease.py status" in out
         and "--alongside" in out and n_leases == 1 and n_audit == 0,
         f"код {code}, объявлений в таблице {n_leases}, записей lease_take от PROTO {n_audit}")

    # ── T2 ожидание записано, снятие называет ждущего
    waits = _sql(db1, "SELECT lease_id, role, tool FROM tool_lease_waits")
    out_r, code_r = run([lease, "release", "--db", str(db1), "--role", "CORE", "--id", core_id])
    done("T2", "отказ записал ожидание, а снятие объявления называет ждущего",
         waits == [(int(core_id), "PROTO", "x-tool.py")] and code_r == 0
         and "ТЕБЯ ЖДАЛИ" in out_r and "PROTO" in out_r,
         f"ожидания {waits}, снятие код {code_r}")

    # ── T3 сознательно рядом
    db3 = fresh()
    out0, c0 = take(db3, "CORE", "x-tool.py")
    core_id = lease_id(out0)
    out, code = take(db3, "PROTO", "x-tool.py", extra=("--alongside", "нужно вдвоём"))
    live = _count(db3, "SELECT count(*) FROM tool_leases WHERE released_at IS NULL")
    rows = _sql(db3, "SELECT diff_md FROM audit_log WHERE action='lease_take_alongside'")
    diff = rows[0][0] if rows else ""
    done("T3", "--alongside выдаёт второе объявление; в журнале отдельная запись с номером чужого "
               "и причиной",
         c0 == 0 and code == 0 and live == 2 and len(rows) == 1 and f"#{core_id}" in diff
         and "нужно вдвоём" in diff and "РЯДОМ" in out,
         f"код {code}, живых {live}, записей lease_take_alongside {len(rows)}")

    # ── T4 пустая причина
    db4 = fresh()
    take(db4, "CORE", "x-tool.py")
    before = leases(db4)
    out, code = take(db4, "PROTO", "x-tool.py", extra=("--alongside", "   "))
    after = leases(db4)
    done("T4", "--alongside с пустой причиной отказывает, в таблице ничего не прибавилось",
         code != 0 and before == after == 1,
         f"код {code}, объявлений было {before}, стало {after}")

    # ── T5 встречные: все четыре обязаны пройти
    dba = fresh()
    o1, c1 = take(dba, "PROTO", "x-tool.py")
    o2, c2 = take(dba, "PROTO", "x-tool.py")
    done("T5a", "своё живое объявление на то же имя не мешает взять ещё одно",
         c1 == 0 and c2 == 0 and leases(dba) == 2, f"коды {c1}, {c2}")

    dbb = fresh()
    o1, c1 = take(dbb, "CORE", "x-tool.py")
    cc = sqlite3.connect(dbb)
    cc.execute("UPDATE tool_leases SET until_utc = datetime('now', '-1 minute')")
    cc.commit()
    cc.close()
    o2, c2 = take(dbb, "PROTO", "x-tool.py")
    done("T5b", "чужое ПРОСРОЧЕННОЕ объявление не мешает",
         c1 == 0 and c2 == 0 and leases(dbb) == 2, f"коды {c1}, {c2}")

    dbc = fresh()
    o1, c1 = take(dbc, "CORE", "x-tool.py")
    o1r, c1r = run([lease, "release", "--db", str(dbc), "--role", "CORE", "--id", lease_id(o1)])
    o2, c2 = take(dbc, "PROTO", "x-tool.py")
    done("T5c", "чужое СНЯТОЕ объявление не мешает",
         c1 == 0 and c1r == 0 and c2 == 0 and leases(dbc) == 2, f"коды {c1}, {c1r}, {c2}")

    dbd = fresh()
    o1, c1 = take(dbd, "CORE", "x-tool.py")
    o2, c2 = take(dbd, "PROTO", "y-tool.py")
    done("T5d", "чужое объявление на ДРУГОЕ имя не мешает",
         c1 == 0 and c2 == 0 and leases(dbd) == 2, f"коды {c1}, {c2}")

    # ── T6 частичное пересечение
    db6 = fresh()
    take(db6, "CORE", "a.py b.py")
    out, code = take(db6, "PROTO", "b.py c.py")
    done("T6", "частичное пересечение имён → отказ, общим названо только b.py",
         code == 3 and "общие имена . b.py\n" in out and leases(db6) == 1,
         f"код {code}, объявлений {leases(db6)}")

    # ── T7 пометки
    db7 = fresh()
    take(db7, "CORE", "ПОДСАДКА repo/a.cs")
    o1, c1 = take(db7, "PROTO", "ПОДСАДКА repo/b.cs")
    o2, c2 = take(db7, "PROTO", "ПОДСАДКА repo/a.cs")
    done("T7", "общее слово-пометка не сталкивает (код 0), общее имя за пометкой — сталкивает (код 3)",
         c1 == 0 and c2 == 3, f"только пометка общая: код {c1}; общее имя: код {c2}")

    # ── T8 запятые
    db8 = fresh()
    take(db8, "CORE", "a.py,b.py")
    out, code = take(db8, "PROTO", "b.py")
    done("T8a", "объявление «a.py,b.py» без пробела накрывает b.py при взятии → отказ",
         code == 3 and leases(db8) == 1, f"код {code}")

    db8b = fresh()
    o1, c1 = take(db8b, "PROTO", "save-phoenix.py,read-phoenix.py")
    outw, codew = run([save, "--db", str(db8b), "--role", "PROTO", "--section", "state",
                       "--file", str(body), "--allow-shrink"], role="CORE")
    done("T8b", "объявление «save-phoenix.py,read-phoenix.py» накрывает пишущий инструмент → отказ "
                "чужой роли",
         c1 == 0 and codew == 3 and "В РАБОТЕ у роли PROTO" in outw, f"взятие {c1}, пишущий вызов {codew}")

    # ── T9 одновременность
    db9 = fresh()
    holder = sqlite3.connect(db9, timeout=10, isolation_level=None)
    holder.execute("BEGIN IMMEDIATE")
    holder.execute("INSERT INTO tool_leases (role, tools, reason, until_utc) "
                   "VALUES ('CORE', 'q.py', 'гонка', datetime('now', '+30 minutes'))")
    proc = _popen([lease, "take", "--db", str(db9), "--role", "PROTO", "--tools", "q.py",
                   "--reason", "проба PROTO", "--minutes", "30"])
    # Пауза обязана быть длиннее старта дочернего процесса и короче срока ожидания базы
    # в take (5 с): иначе вторая роль приходит уже после записи первой, и случай ничего не различает.
    time.sleep(2.5)
    holder.execute("COMMIT")
    holder.close()
    out9, _ = proc.communicate(timeout=60)
    code9 = proc.returncode
    done("T9", "два взятия одновременно: второе ждёт первое и после его записи получает отказ",
         code9 == 3 and leases(db9) == 1, f"код {code9}, объявлений {leases(db9)}")

    # ── T10 лишний флаг
    db10 = fresh()
    out, code = take(db10, "PROTO", "x-tool.py", extra=("--alongside", "на всякий случай"))
    n_al = _count(db10, "SELECT count(*) FROM audit_log WHERE action='lease_take_alongside'")
    done("T10", "--alongside без чужих объявлений: код 0, сказано «не понадобился», особой записи нет",
         code == 0 and "не понадобился" in out and n_al == 0,
         f"код {code}, записей lease_take_alongside {n_al}")

    # ── T11, T12 запись ожидания не удалась: отказ обязан сказать это, а не обещать «записано»
    def drop_waits(dbp):
        c = sqlite3.connect(dbp)
        c.execute("DROP TABLE tool_lease_waits")
        c.commit()
        c.close()

    db11 = fresh()
    o1, c1 = take(db11, "CORE", "x-tool.py")
    drop_waits(db11)
    out, code = take(db11, "PROTO", "x-tool.py")
    done("T11", "ожидание записать нельзя (таблицы ожиданий нет) → отказ при взятии тот же, но сказано "
                "«НЕ записано» и кому сказать самой, а слов «ожидание записано» нет",
         c1 == 0 and code == 3 and "Ожидание НЕ записано" in out and "роль CORE" in out
         and "ожидание записано" not in out,
         f"взятие {c1}, отказ код {code}")

    db12 = fresh()
    o1, c1 = take(db12, "PROTO", "save-phoenix.py")
    drop_waits(db12)
    outw, codew = run([save, "--db", str(db12), "--role", "PROTO", "--section", "state",
                       "--file", str(body), "--allow-shrink"], role="CORE")
    done("T12", "то же у отказа пишущему инструменту: «НЕ записано» вместо «ожидание записано»",
         c1 == 0 and codew == 3 and "Ожидание НЕ записано" in outw and "роль PROTO" in outw
         and "ожидание записано" not in outw,
         f"взятие {c1}, пишущий вызов {codew}")
    return failed


# Нарочные поломки lease.py: (номер, что ломает, якорь — ровно одна подстрока исходника, замена,
# ожидаемое множество случаев, которые обязаны провалиться). Множества записаны ДО прогона,
# по построению поломки: прогон обязан их подтвердить, а не подсказать. Каждый новый случай
# ⑫–㉗ входит хотя бы в одно множество — иначе слово «различающий» у него ничем не подтверждено.
BREAKS = [
    ("П1", "столкновения не проверяются: отказа нет вовсе",
     "alongside=a.alongside.strip() if a.alongside is not None else None)", 'alongside=(a.alongside or "без вопроса").strip())',
     {"T1", "T2", "T6", "T7", "T8a", "T9", "T11"}),
    ("П4", "пустая причина --alongside принимается",
     "if a.alongside is not None and not a.alongside.strip():", "if False:",
     {"T4"}),
    ("П6", "слова-пометки сравниваются как имена",
     'return re.search(r"[A-Za-z0-9]", word) is not None', "return True",
     {"T7"}),
    ("П7", "запятая не разделяет имена, когда объявление читает программа",
     r're.split(r"[\s,]+", tools or "")', r're.split(r"[\s]+", tools or "")',
     {"T8b"}),
    ("П8", "занятость судит программа отдельным чтением, а не отметка: проверка и вставка не одной транзакцией",
     "alongside=a.alongside.strip() if a.alongside is not None else None)",
     "alongside=a.alongside.strip() if a.alongside is not None else None if con.execute("
     "\"SELECT 1 FROM tool_leases WHERE released_at IS NULL AND until_utc > datetime('now')\").fetchone() else '')",
     {"T9"}),
    ("П9", "ожидание при отказе не записывается, а отказ считает его записанным",
     "wait_failed = _remember_wait(db, r[0], name, mine_role)", 'wait_failed = ""',
     {"T2", "T11"}),
    ("П13", "отказ при взятии говорит «ожидание записано», не глядя, удалась ли запись",
     "if wait_failed:", "if False:",
     {"T11"}),
    ("П14", "отказ пишущему инструменту говорит «ожидание записано», не глядя, удалась ли запись",
     "if wait_failed_why:", "if False:",
     {"T12"}),
]

# Поломки отметки lease-take в копии исходников службы (ReadSession.cs): поля те же и последним — номер сборки. Поломки одной
# сборки роняют разные случаи, поэтому ставятся вместе: прогон обязан не пройти ровно сумму их множеств.
SERVICE_BREAKS = [
    ("П2", "своя роль тоже считается чужой",
     "              AND upper(trim(role)) <> :role\n", "",
     {"T5a"}, 1),
    ("П3", "просроченные объявления считаются живыми (при взятии)",
     "              AND until_utc > datetime('now')\n", "",
     {"T5b"}, 1),
    ("П5", "запись lease_take_alongside не пишется",
     "'lease_take_alongside', \"", "'lease_take_other', \"",
     {"T3"}, 2),
    ("П10", "запись lease_take_alongside пишется и без чужого объявления",
     "WHERE who IS NOT NULL AND :alongside IS NOT NULL", "WHERE :alongside IS NOT NULL",
     {"T10"}, 1),
    ("П11", "снятые объявления считаются живыми (при взятии)",
     "            WHERE released_at IS NULL\n", "            WHERE 1\n",
     {"T5c"}, 1),
    ("П12", "общим считается любое названное имя, а не пересечение с чужим объявлением",
     "' ' || n.value || ' ') > 0) AS shared", "' ') > 0) AS shared",
     {"T5d", "T6", "T7"}, 1),
    ("П15", "запятая в чужом объявлении не разделяет имена при взятии",
     "replace(tools, ',', ' ')", "replace(tools, ',', ',')",
     {"T8a"}, 2),
]
BREAKS_TOTAL = len(BREAKS) + len(SERVICE_BREAKS)

# Подсказка к поломке, когда её множество не совпало: что проверить первым.
HINTS = {
    "П8": "если провалено пусто — второй процесс стартовал дольше паузы случая ㉔ (2,5 с): "
          "машина занята, повторите прогон; см. документ выпуска, раздел 6",
}


def run_breaks(scripts, root, template_db, body, report):
    """Ставит поломки по одной в lease.py стенда, гонит случаи заново, возвращает число совпавших."""
    path = scripts / "lease.py"
    # Байты, а не текст: чтение текстом меняет концы строк, и «возвращённый» файл уже не тот же.
    original = path.read_bytes().decode("utf-8")
    matched = 0
    try:
        for n, (num, what, anchor, replacement, expected) in enumerate(BREAKS, 1):
            found = original.count(anchor)
            if found != 1:
                report(num, what, False, f"поломка НЕ ПОСТАВЛЕНА: якорь найден {found} раз(а), нужен ровно один")
                continue
            path.write_bytes(original.replace(anchor, replacement).encode("utf-8"))
            try:
                got = new_cases(scripts, root / f"brk{n}", template_db, body, lambda *a: None)
            finally:
                path.write_bytes(original.encode("utf-8"))
            same = got == expected
            matched += bool(same)
            report(num, what, same,
                   f"провалены {sorted(got)}; ожидалось {sorted(expected)}"
                   + ("" if same else " — НЕ СОВПАЛО")
                   + (f"\n   👉 {HINTS[num]}" if not same and num in HINTS else ""))
    finally:
        path.write_bytes(original.encode("utf-8"))
    return matched


def run_service_breaks(scripts, root, template_db, body, report):
    """Поломки SERVICE_BREAKS: служба собирается из поломанной копии исходников и подставляется клиентам стенда.
    Возвращает (число совпавших, номера непроверенных)."""
    origin = scripts / "wall-origin.txt"
    address = origin.read_bytes()
    matched, unchecked = 0, []
    for n in sorted({b[-1] for b in SERVICE_BREAKS}):
        together = [b[:-1] for b in SERVICE_BREAKS if b[-1] == n]
        place = root / f"svc{n}"
        place.mkdir(parents=True)
        try:
            exe = mezo_stand.build_broken_service(
                LIVE_SCRIPTS / "lease.py", [("ReadSession.cs", anchor, repl) for _, _, anchor, repl, _ in together], place)
            mezo_stand.point_client_to(scripts, exe)
            got = new_cases(scripts, place / "cases", template_db, body, lambda *a: None)
        except mezo_stand.BrokenServiceRefused as e:
            unchecked += [num for num, *_ in together]
            print(f"⚠️ НЕ ПРОВЕРЕНЫ поломки службы {', '.join(num for num, *_ in together)}: {e}")
            continue
        finally:
            origin.write_bytes(address)
        extra = got - set().union(*(expected for *_, expected in together))
        for num, what, _, _, expected in together:
            same = expected <= got and not extra
            matched += same
            report(num, what, same, f"провалены {sorted(got & expected)}; ожидалось {sorted(expected)}"
                   + (f" — НЕ СОВПАЛО, лишние {sorted(extra)}" if extra else "" if same else " — НЕ СОВПАЛО"))
    return matched, unchecked


def main() -> int:
    global STAND_ROOT
    d = mezo_stand.new("bite-lease-")
    STAND_ROOT = d    # среда каждого запуска испытуемого закрепляется за этим стендом (run, _popen)
    # Стенд — НАСТОЯЩАЯ раскладка контура: .mezosync/scripts рядом с .mezosync/mezosync.db.
    # Иначе механизмы не находят корень и отказывают (громкая редакция помощника, 20.08).
    контур = d / ".mezosync"
    scripts = контур / "scripts"
    shutil.copytree(LIVE_SCRIPTS, scripts)
    # адрес службы испытуемого места: без него вызов backlog.py в случае ⑧ отвечал кодом 69
    # вместо работы под предупреждением
    refusal = mezo_stand.give_service(LIVE_SCRIPTS, scripts)
    if refusal:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {refusal}")
        print("   Это ОТКАЗ мерить, а не провал: код 2.")
        mezo_stand.release(d)
        return 2
    db = контур / "mezosync.db"
    mezo_stand.snapshot_db(LIVE_DB, db)
    LEASE = str(scripts / "lease.py")
    SAVE = str(scripts / "save-phoenix.py")          # пишущий
    READ = str(scripts / "read-phoenix.py")          # читающий
    # 🪤 ИЗОЛЯЦИЯ ОТ ЖИВЫХ ОБЪЯВЛЕНИЙ — найдено живым применением 17.08: копия базы приносит
    # объявления, действующие ПРЯМО СЕЙЧАС, и приёмка начинает зависеть от того, правит ли
    # кто-то что-то в эту минуту. Мой собственный случай «объявлений нет» падал не из-за
    # дефекта механизма, а из-за моей же работы в соседнем окне. ⇒ копия с чистого листа.
    _c = sqlite3.connect(db)
    _c.execute("DELETE FROM tool_leases")
    _c.commit()
    _c.close()
    body = d / "b.md"
    body.write_text("тело пробы объявления\n" + "x" * 400, encoding="utf-8")
    ok = True

    def write_try(role):
        return run([SAVE, "--db", str(db), "--role", "PROTO", "--section", "state",
                    "--file", str(body), "--allow-shrink"], role=role)

    def read_try(role):
        return run([READ, "--db", str(db), "--role", "PROTO", "--section", "state"], role=role)

    # ── ① КОНТРОЛЬ: объявлений нет ────────────────────────────────────────────────
    out_w, code_w = write_try("CORE")
    out_r, code_r = read_try("CORE")
    ok &= case("① контроль: объявлений нет — оба инструмента работают и молчат об объявлении",
               code_w == 0 and code_r == 0 and "В РАБОТЕ у роли" not in out_w + out_r,
               f"пишущий код {code_w}, читающий код {code_r} — без этого случая любая "
               f"провал ниже ничего не доказывает")

    # ── ② ЧУЖОЕ ОБЪЯВЛЕНИЕ, ПИШУЩИЙ ──────────────────────────────────────────────
    out, code = run([LEASE, "take", "--db", str(db), "--role", "PROTO",
                     "--tools", "save-phoenix.py read-phoenix.py",
                     "--reason", "проба приёмки объявления", "--minutes", "30"])
    lease_id = "".join(c for c in out.split("ОБЪЯВЛЕНО #")[1].split()[0] if c.isdigit())
    out_w, code_w = write_try("CORE")
    ok &= case("② чужое объявление + ПИШУЩИЙ → отказ с именем, причиной и командой «спросить»",
               code_w == 3 and "PROTO" in out_w and "проба приёмки объявления" in out_w
               and "lease.py status" in out_w and "MEZO_ROLE=PROTO" in out_w,
               f"код {code_w}; в отказе есть правящая роль, причина, чем спросить И как "
               f"назваться, если объявление своё (17.08 механизм отказал собственному "
               f"автору: роль не названа в окружении) — иначе это тупик, а не сообщение",
               differ=True)

    # ── ③ ЧУЖОЕ ОБЪЯВЛЕНИЕ, ЧИТАЮЩИЙ ─────────────────────────────────────────────
    out_r, code_r = read_try("CORE")
    ok &= case("③ чужое объявление + ЧИТАЮЩИЙ → предупреждение, но работа ИДЁТ",
               code_r == 0 and "В РАБОТЕ у роли" in out_r and "ЧИТАЮЩИЙ" in out_r,
               f"код {code_r} — отняв чтение, мы отняли бы у роли способ узнать о работах",
               differ=True)

    # ── ④ СВОЁ ОБЪЯВЛЕНИЕ ────────────────────────────────────────────────────────
    out_w, code_w = write_try("PROTO")
    ok &= case("④ СВОЁ объявление не мешает правящей роли",
               code_w == 0,
               f"код {code_w} — иначе правящая роль не смогла бы отлаживать то, о чём объявила, "
               f"и механизм стал бы бессмысленным", differ=True)

    # ── ⑤ ПРОСРОЧЕННОЕ ОБЪЯВЛЕНИЕ ────────────────────────────────────────────────────
    con = sqlite3.connect(db)
    con.execute("UPDATE tool_leases SET until_utc = datetime('now', '-1 minute') WHERE id=?",
                (lease_id,))
    con.commit()
    con.close()
    out_w, code_w = write_try("CORE")
    ok &= case("⑤ ПРОСРОЧЕННОЕ объявление не держит контур (гаснет само)",
               code_w == 0 and "В РАБОТЕ у роли" not in out_w,
               f"код {code_w} — забытое объявление не имеет права остановить работу: вечный "
               f"запрет учит обходить запреты", differ=True)

    # ── ⑥ СНЯТИЕ: чужую нельзя, свою можно ───────────────────────────────────
    con = sqlite3.connect(db)
    con.execute("UPDATE tool_leases SET until_utc = datetime('now', '+30 minutes') WHERE id=?",
                (lease_id,))
    con.commit()
    con.close()
    out_a, code_a = run([LEASE, "release", "--db", str(db), "--role", "CORE", "--id", lease_id])
    out_b, code_b = run([LEASE, "release", "--db", str(db), "--role", "PROTO", "--id", lease_id,
                         "--note", "проба снята"])
    out_w, code_w = write_try("CORE")
    ok &= case("⑥ чужое объявление снять НЕЛЬЗЯ, своё — можно, после снятия свободно",
               code_a != 0 and "ОТКАЗ" in out_a and code_b == 0 and code_w == 0,
               f"чужое снятие код {code_a}, своё {code_b}, работа после {code_w}", differ=True)

    # ── ⑦ ОБЪЯВЛЕНИЕ БЕЗ ПРИЧИНЫ И НА СУТКИ — ОТКАЗ ──────────────────────────────
    out_n, code_n = run([LEASE, "take", "--db", str(db), "--role", "PROTO",
                         "--tools", "backlog.py", "--minutes", "30"])
    out_l, code_l = run([LEASE, "take", "--db", str(db), "--role", "PROTO",
                         "--tools", "backlog.py", "--reason", "долгая работа",
                         "--minutes", "1440"])
    ok &= case("⑦ без причины и на сутки — ОТКАЗ при взятии",
               code_n != 0 and code_l != 0 and "1–480" in out_l,
               "объявление без причины неоспоримо, объявление на сутки — это запрет, а запрет обходят",
               differ=True)

    # ── ⑧ СВЯЗАННЫЕ ОДНИМ ОБЪЯВЛЕНИЕМ ─────────────────────────────────────────────
    out, _ = run([LEASE, "take", "--db", str(db), "--role", "PROTO",
                  "--tools", "save-phoenix.py read-phoenix.py backlog.py",
                  "--reason", "связанная тройка правится вместе", "--minutes", "10"])
    pid = "".join(c for c in out.split("ОБЪЯВЛЕНО #")[1].split()[0] if c.isdigit())
    o1, c1 = write_try("CORE")
    # ⚠️ --db у этого инструмента объявлен в ОБЩЕМ разборщике и потому идёт ДО подкоманды.
    # Первый заход приёмки дал код 2 (ошибка разбора) и был принят за отказ по объявлению —
    # ровно тот класс, который приёмки и ловят: неверная форма вызова маскируется
    # под срабатывание механизма.
    o2, c2 = run([str(scripts / "backlog.py"), "--db", str(db), "list", "--role", "PROTO"],
                 role="CORE")
    # ⚠️ Ожидание у двух членов группы РАЗНОЕ — и это не дыра, а карточка #391:
    # `backlog.py list` — ЧИТАЮЩАЯ подкоманда (список в самом инструменте), под чужим
    # объявлением она предупреждает и работает. Что группа НАКРЫВАЕТ backlog.py,
    # доказывает само предупреждение; пишущий член группы отказывает по-прежнему.
    # Границу подкоманд целиком судит bite-lease-read-subcommands.py.
    ok &= case("⑧ одно объявление закрывает связанную группу из нескольких имён",
               c1 == 3 and c2 == 0 and "В РАБОТЕ" in o2,
               f"пишущий член группы отказал ({c1}), читающая подкоманда предупреждена "
               f"и работает ({c2}) — объявлять связанные порознь значило бы дать зовущему "
               f"половину правды", differ=True)
    run([LEASE, "release", "--db", str(db), "--role", "PROTO", "--id", pid])

    # ── ⑨ УСТАНОВКА НЕДЕЛИМА ─────────────────────────────────────────────────
    INSTALL = str(scripts / "atomic-install.py")
    target = d / "target.py"
    target.write_text("# старая версия\n" + "o" * 200, encoding="utf-8")
    newer = d / "newer.py"
    newer.write_text("# НОВАЯ версия\n" + "n" * 300, encoding="utf-8")
    out_i, code_i = run([INSTALL, str(newer), str(target)])
    installed = target.read_text(encoding="utf-8")
    bak_ok = (d / "target.py.bak").exists()
    empty = d / "empty.py"
    empty.write_text("   \n", encoding="utf-8")
    out_e, code_e = run([INSTALL, str(empty), str(target)])
    ok &= case("⑨ установка одним ходом: новая версия целиком, откат рядом, пустая — отказ",
               code_i == 0 and installed.startswith("# НОВАЯ") and bak_ok
               and code_e != 0 and "ПУСТ" in out_e,
               f"установка код {code_i}, копия для отката {'есть' if bak_ok else 'НЕТ'}, "
               f"пустая версия код {code_e} — половины файла не существует по построению",
               differ=True)

    # ── ⑩ МЕХАНИЗМ НЕ ЗАПИРАЕТ САМ СЕБЯ ──────────────────────────────────────
    # 🪤 Найдено ЖИВЫМ ПРИМЕНЕНИЕМ 17.08: я объявил правку самого lease.py — и снять это
    # объявление стало нечем: команда снятия отказывала сама себе, объявление становилось
    # необратимым до истечения срока. Случай различающий: без исключения тут был бы код 3.
    out_s, code_s = run([LEASE, "take", "--db", str(db), "--role", "CORE",
                         "--tools", "lease.py save-phoenix.py",
                         "--reason", "правится сам инструмент объявлений", "--minutes", "20"])
    sid = "".join(c for c in out_s.split("ОБЪЯВЛЕНО #")[1].split()[0] if c.isdigit())
    _, code_st = run([LEASE, "status", "--db", str(db)])                 # роль не названа вовсе
    out_rel, code_rel = run([LEASE, "release", "--db", str(db), "--role", "CORE", "--id", sid])
    out_w, code_w = write_try("PROTO")     # соседний инструмент той же записи — закрыт был честно
    ok &= case("⑩ объявление на сам инструмент объявлений снимается: механизм не запирает себя",
               code_st == 0 and code_rel == 0 and code_w == 0,
               f"спросить {code_st}, снять {code_rel}, работа после снятия {code_w} — "
               f"единственный выход не имеет права закрываться изнутри", differ=True)

    # ── ⑪ ЖИВОЕ ОБЪЯВЛЕНИЕ НЕ КРАСИТ ПЕСОЧНИЦУ ────────────────────────────────
    # 🪤 Найдено ЖИВЫМ ПРИМЕНЕНИЕМ 17.08: пока я держал объявление на 13 инструментах,
    # ШЕСТЬ приёмок контура покраснели — каждая копирует живую базу, и объявление ехало
    # в копию. Механизм наказывал за собственное правильное применение.
    # ⚠️ 20.08: стенд стал воспроизводить РАСКЛАДКУ контура (иначе механизмы не находят
    # корень и отказывают). Побочное следствие: база стенда стала для помощника «живой»,
    # и копия перестала отличаться от неё. Поэтому работа ведётся на ВТОРОЙ копии рядом:
    # объявление берётся в «живой» базе стенда, а работа идёт на другой — ровно тот случай,
    # ради которого признак и заведён.
    db2 = контур / "copy2.db"
    shutil.copyfile(db, db2)
    run([LEASE, "take", "--db", str(db), "--role", "CORE", "--tools", "save-phoenix.py",
         "--reason", "правка в живом контуре, пока идут приёмки", "--minutes", "30"])
    out_sb, code_sb = run([SAVE, "--db", str(db2), "--role", "PROTO", "--section", "state",
                           "--file", str(body), "--allow-shrink"], role="STUD", testmode=False)
    ok &= case("⑪ объявление живого контура НЕ мешает работе на КОПИИ базы",
               code_sb == 0 and "В РАБОТЕ у роли" not in out_sb,
               f"код {code_sb} — иначе одна честная правка проваливает все приёмки контура, "
               f"и механизм обходят первым же, кому он помешал", differ=True)

    # ── карточка 836: отказ `take` поверх чужого живого объявления ─────────────────
    template = контур / "template836.db"
    shutil.copyfile(db, template)
    _t = sqlite3.connect(template)
    for _tbl in ("tool_leases", "tool_lease_waits"):
        _t.execute(f"DELETE FROM {_tbl}")
    _t.execute("DELETE FROM audit_log WHERE action LIKE 'lease_%'")
    _t.commit()
    _t.close()

    def report_case(cid, title, ok_, detail):
        return case(f"{LABEL[cid]} {title}", ok_, detail, differ=True)

    failed_new = new_cases(scripts, контур / "nc", template, body, report_case)
    ok &= not failed_new
    if failed_new:
        print(f"   не прошли новые случаи: {sorted(failed_new)}")

    def report_break(num, what, ok_, detail):
        return case(f"{num} нарочная поломка: {what} — приёмка её ловит ровно ожидаемыми случаями",
                    ok_, detail, differ=True)

    matched = run_breaks(scripts, контур / "nb", template, body, report_break)
    in_service, unchecked = run_service_breaks(scripts, контур / "ns", template, body, report_break)
    matched += in_service
    ok &= matched + len(unchecked) == BREAKS_TOTAL

    mezo_stand.release(d)  # уборка отложена до исхода прогона
    print()
    if ok and unchecked:
        print(f"⚠️ СЛУЧАИ ПРОШЛИ, НО ПРОВЕРЕНО НЕ ВСЁ: поломки службы {', '.join(unchecked)} собрать не удалось — "
              f"случаев {CASES}, поломки {matched} из {BREAKS_TOTAL}")
        return 2
    if ok:
        print(f"✅ ОБЪЯВЛЕНИЕ О ПРАВКЕ — ПРИНЯТО — случаев {CASES}, различающих {DIFFER}"
              f" · поломки {matched} из {BREAKS_TOTAL}")
        return 0
    print(f"🔴 НЕ ПРИНЯТА — случаев {CASES}, различающих {DIFFER} · поломки {matched} из {BREAKS_TOTAL}")
    return 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
