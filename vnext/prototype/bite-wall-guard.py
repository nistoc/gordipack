# -*- coding: utf-8 -*-
r"""ПРИЁМКА ОТКАЗА ЗАПИСИ МИМО СЛУЖБЫ (шаг 8а, пункт 3 критерия карточки 806).

ЧТО ПРОВЕРЯЕТ. Таблицы rules и owner_words пишет служба. На каждой стоят по три триггера BEFORE INSERT / UPDATE / DELETE
(всего шесть), тело триггера зовёт gordi_wall_writes_only() и отказывает, если функция не вернула 1. Функцию регистрирует
только служба и поимённо названные писатели (mezo_wall.SANCTIONED_WRITERS). Это защита от СЛУЧАЙНОЙ записи, не от умысла.
Приёмка судит КОНТУР, собранный init-group.py из этого пакета, и включает отказ шагом схемы scripts/migrations/
20261203-wall-write-guard.py, вызванным так, как его вызывает рука.

СЛУЧАИ
  ① до включения: прямая запись SQL в rules и owner_words проходит; состояние «off»; guard-wall.py — код 0 и громкая
    строка «НЕ включён» с командой включения
  ② включение шагом: код 0, шесть триггеров, состояние «on»; повтор — «уже включён», sqlite_master не изменился
  ③ прямая запись обычным соединением: INSERT, UPDATE, DELETE на каждой из двух таблиц — шесть отказов «no such function:
    gordi_wall_writes_only», строки не изменились (счёт и отпечаток содержимого)
  ④ все шесть мест записи службы при ВКЛЮЧЁННОМ отказе, со сверкой изменившегося поля: set-rule — новое правило (INSERT) ·
    новая редакция того же ключа (UPDATE) · --skill-delivery · --revoke; owner-word — add (INSERT) · source (UPDATE).
    Рука, запись разговора и строки-мишени готовятся ДО включения
  ⑤ обычное соединение: SELECT проходит; PRAGMA integrity_check — ok; копия через backup() несёт шесть триггеров, и запись в
    копию отказывает
  ⑥ соединение, где функция возвращает 0: отказ с текстом из RAISE (все три действия на обеих таблицах)
  ⑦ register_writer: скрипт с именем из перечня пишет; скрипт с именем не из перечня — WallError, строки не изменены
  ⑧ включение отказывает и базу не меняет (0 триггеров), по одному условию: нет current.txt · повреждён файл сборки ·
    set-rule.py подменён скриптом с прямой записью · meta.wall_digest не равен отметке сборки · самопроверка службы не
    сходится при цельной по отметке папке (мусор вместо dll, его sha256 переписан в wall-build.json; слова называют
    самопроверку) · службы контура нет (нет current.txt), а рядом со скриптами годный wall-origin.txt на службу стенда
  ⑨ три состояния у guard-wall.py: шесть из шести — код 0; снят один триггер — код 1 и его имя; у одного триггера то же имя,
    но другой текст — код 1
  ⑩ пересборка таблицы обычным соединением проходит и уносит три триггера: состояние «broken», guard-wall.py — код 1
    (известная граница: проверка её называет)
  ⑪ --remove: 0 триггеров, прямая запись снова проходит, состояние «off»
  ⑫ trusted_schema: обычное соединение с PRAGMA trusted_schema=OFF и функцией через create_function получает «unsafe use…»;
    соединение через register_writer при том же исходном OFF пишет
  ⑬ contour_info службы называет то же число триггеров, что и Python, в трёх состояниях (0, 6, 5 из 6)
  ⑭ журнал схемы не видит триггеры отказа: schema_journal.verify сходится до включения, после и после снятия; guard-all.py
    контура после включения проходит ЦЕЛИКОМ (код 0); контроль 1: чужой триггер сдвигает отпечаток; контроль 2: лишний триггер
    с приставкой отказа отпечаток не сдвигает, но состояние «повреждён» и guard-wall.py — код 1
  ⑮ CHECK по статусу у таблицы rules: на целом контуре guard-wall.py и contour_info говорят «на месте»; после пересборки rules
    без CHECK (до включения отказа) guard-wall.py — код 1 со словом CHECK, contour_info — «НЕТ: …»

НАРОЧНЫЕ ПОЛОМКИ (каждая — в КОПИИ файла на стенде; якорь замены обязан найтись ровно один раз, иначе исход «поломка не
применилась», а не «поймана»; поломка считается пойманной, когда провалились ЕЁ случаи; остальные провалы называются
как следствие)
  П1 в guard_trigger_sql убрано условие WHERE … IS NOT 1                     → обязан провалиться ④
  П2 включение ставит только INSERT и UPDATE                                 → обязаны провалиться ② и ③
  П3 шаг не проверяет условия включения                                      → обязан провалиться ⑧
  П4 guard_state судит только имена, не текст                                → обязан провалиться ⑨
  П5 register_writer не сверяет имя с перечнем                               → обязан провалиться ⑦
  П6 (служба) в копии исходников у функции убран флаг INNOCUOUS              → установка обязана отказать на шаге 3
                                                                               самопроверки (нет dotnet — «НЕ ИЗМЕРЕНО»)
  П7 шаг судит службу без самопроверки (deep=True → deep=False)              → обязан провалиться ⑧; контрольный ⑨
  П8 guard-wall.py не роняет проверку при повреждённом отказе                → обязаны провалиться ⑨ и ⑩
  П9 register_writer не включает trusted_schema=ON                           → обязан провалиться ⑫; контрольный ⑦
  П10 --remove ничего не снимает (вызов disable_guard убран)                 → обязан провалиться ⑪; контрольный ②
  П12 в копии schema_journal.py убран отбор триггеров отказа из отпечатка            → обязан провалиться ⑭; контрольный ②
  П13 rules_status_check в копии всегда отвечает «ok»                                 → обязан провалиться ⑮; контрольный ①
  П11 (служба, со сборкой) в теле set-rule убрана регистрация функции; копия ставится в каталог wall клона ПОСЛЕ включения
      отказа исправной службой                                               → запись set-rule.py отказывает «no such function»,
                                                                               обязан провалиться ④ (нет dotnet — «НЕ ИЗМЕРЕНО»)

КОДЫ ВЫХОДА: 1 — есть провал; 2 — провалов нет, но что-то не измерено; 0 — всё измерено и прошло.
ГРАНИЦА. Пакет копируется с диска целиком (правки рабочего дерева, ещё не закоммиченные, тоже испытываются). Живого контура
приёмка не касается; от переменных MEZO_* вызывающего и от vnext/local/paths.json не зависит.

    python vnext/prototype/bite-wall-guard.py
"""
import hashlib
import importlib.util
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале

PACK = HERE.parent.parent
if not (PACK / "scripts" / "init-group.py").exists() or not (PACK / "scripts" / "migrations" / "20261203-wall-write-guard.py").exists():
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {PACK} нет scripts/init-group.py или шага 20261203-wall-write-guard.py — мерить нечем")
    sys.exit(2)

STEP = "20261203-wall-write-guard.py"
FN = "gordi_wall_writes_only"
NO_FN = f"no such function: {FN}"
TOTAL = 6

CASES = 0
CLONES = 0
FAILED = 0
UNMEASURED = []
CAUGHT = []          # (название поломки, поймана ли своим случаем, применилась ли)


class Rec:
    """Запись исходов случаев: печатает на основном стенде, молчит на стенде поломки."""

    def __init__(self, quiet=False):
        self.quiet = quiet
        self.results = {}
        self.notes = {}

    def case(self, num, title, ok, detail):
        global CASES, FAILED
        self.results[num] = bool(ok)
        if self.quiet:
            return ok
        CASES += 1
        FAILED += not ok
        print(f"{'✅' if ok else '🔴'} {num} {title}")
        print(f"   {detail}")
        return ok

    def unmeasured(self, num, title, why):
        UNMEASURED.append(num)
        self.results[num] = None
        if not self.quiet:
            print(f"➖ {num} {title}\n   НЕ ИЗМЕРЕНО: {why}")


def run(args, env, cwd, timeout=600):
    """(код, весь вывод одной строкой). Вывод читается как UTF-8."""
    done = subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], capture_output=True, env=env,
                          cwd=str(cwd), timeout=timeout, stdin=subprocess.DEVNULL)
    return done.returncode, (done.stdout + done.stderr).decode("utf-8", "replace")


def make_pack(dst: Path) -> Path:
    """Плоская копия пакета с диска: без .git, bin/obj, __pycache__, местных путей; готовая сборка службы — с собой."""
    skip = ["__pycache__", "pack-rules.db", ".git", "bin", "obj", "local", ".h8a-out"]
    for name in ("rules", "schema", "scripts", "templates", "vnext"):
        if (PACK / name).is_dir():
            shutil.copytree(PACK / name, dst / name, ignore=shutil.ignore_patterns(*skip))
    return dst


class World:
    """Контур на стенде: каталог .mezosync, база, скрипты, среда запуска, снимки состояний базы."""

    def __init__(self, mez: Path):
        self.mez = mez
        self.db = mez / "mezosync.db"
        self.scripts = mez / "scripts"
        self.env = mezo_stand.stand_env(mez.parent, PYTHONUTF8="1")
        self.snaps = {}

    def py(self, name):
        return self.scripts / name

    def step(self, *extra):
        return run([self.scripts / "migrations" / STEP, "--db", self.db, *extra], self.env, self.mez)

    def snap(self, name):
        out = self.mez.parent / f"snap-{name}.db"
        if out.exists():
            out.unlink()
        src = sqlite3.connect(self.db)
        dst = sqlite3.connect(out)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        self.snaps[name] = out

    def restore(self, name):
        src = sqlite3.connect(self.snaps[name])
        dst = sqlite3.connect(self.db)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()

    def wall(self):
        """Модуль mezo_wall ЭТОГО контура (его копия в скриптах — на ней и ломаются поломки)."""
        path = self.scripts / "mezo_wall.py"
        spec = importlib.util.spec_from_file_location(f"mezo_wall_of_{abs(hash(str(path)))}", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        return mod

    def state(self):
        con = sqlite3.connect(f"file:{self.db}?mode=ro", uri=True)
        try:
            return self.wall().guard_state(con)
        finally:
            con.close()


def triggers(db):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return sorted(r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger' AND name GLOB 'gordi_wall_guard_*'"))
    finally:
        con.close()


def master(db):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return con.execute("SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name").fetchall()
    finally:
        con.close()


def fingerprint(db, table):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = con.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
    finally:
        con.close()
    return len(rows), hashlib.sha256(repr(rows).encode("utf-8")).hexdigest()[:12]


def prints(db):
    return {t: fingerprint(db, t) for t in ("rules", "owner_words")}


def raw(db, sql, params=(), register=None, pre=()):
    """Выполнить один запрос обычным соединением. ('ok', строк изменено) или ('err', текст ошибки)."""
    con = sqlite3.connect(db)
    try:
        for p in pre:
            con.execute(p)
        if register is not None:
            con.create_function(FN, 0, register)
        try:
            cur = con.execute(sql, params)
            con.commit()
            return "ok", cur.rowcount
        except sqlite3.Error as e:
            con.rollback()
            return "err", str(e)
    finally:
        con.close()


# Шесть действий: по три на таблицу. Строка rules/owner_words «zz-guard-probe» заведена посевом до включения.
def six_ops(tag):
    return [
        ("rules INSERT", "INSERT INTO rules (rule_key, body, locked_by) VALUES (?, 'тело', 'coord')", (f"zz-{tag}",)),
        ("rules UPDATE", "UPDATE rules SET body = 'правка' WHERE rule_key = 'zz-guard-probe'", ()),
        ("rules DELETE", "DELETE FROM rules WHERE rule_key = 'zz-guard-probe'", ()),
        ("owner_words INSERT", "INSERT INTO owner_words (said_at, chat, text_verbatim, verified_by, heard_by, noted_at) "
                               "VALUES ('2026-12-03 00:00:00 UTC', 'ОПЫТ', ?, 'опыт', 'ОПЫТ', '2026-12-03 00:00:00 UTC')", (f"слово {tag}",)),
        ("owner_words UPDATE", "UPDATE owner_words SET note = 'правка' WHERE text_verbatim = 'проба посева'", ()),
        ("owner_words DELETE", "DELETE FROM owner_words WHERE text_verbatim = 'проба посева'", ()),
    ]


def seed(db):
    con = sqlite3.connect(db)
    try:
        con.execute("INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-guard-probe', 'проба посева', 'coord')")
        con.execute("INSERT INTO owner_words (said_at, chat, text_verbatim, verified_by, heard_by, noted_at) "
                    "VALUES ('2026-12-03 00:00:00 UTC', 'ОПЫТ', 'проба посева', 'опыт', 'ОПЫТ', '2026-12-03 00:00:00 UTC')")
        con.commit()
    finally:
        con.close()


def build_contour(pack: Path, root: Path, env):
    root.mkdir(parents=True, exist_ok=True)
    mez = root / ".mezosync"
    rc, out = run([pack / "scripts" / "init-group.py", "--name", "ci", "--path", mez, "--domain", "data-platform",
                   "--roles", "coord", "core", "stud", "taxo"], env, root)
    return rc, out, mez


def clone(src: World, dst_root: Path) -> World:
    """Копия контура целиком: база, скрипты и служба (каталог wall) — всё внутри .mezosync."""
    global CLONES
    CLONES += 1
    dst_root = dst_root.parent / f"{dst_root.name}-{CLONES}"
    dst_root.mkdir(parents=True, exist_ok=True)
    mez = dst_root / ".mezosync"
    shutil.copytree(src.mez, mez)
    return World(mez)


def edit_copy(path: Path, old: str, new: str):
    """Правка КОПИИ файла; якорь обязан найтись ровно один раз. Возвращает None при успехе, иначе слова."""
    text = path.read_text(encoding="utf-8")
    n = text.count(old)
    if n != 1:
        return f"якорь найден {n} раз (ждали 1) в {path.name}"
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
    return None


# ─────────────────────────────── случаи ───────────────────────────────

def case1(w, rec):
    """① до включения."""
    seed(w.db)                       # посев — это и есть прямая запись в обе таблицы
    n_rules, n_words = fingerprint(w.db, "rules")[0], fingerprint(w.db, "owner_words")[0]
    st = w.state()[0]
    ok_ins = all(raw(w.db, sql, p)[0] == "ok" for _, sql, p in six_ops("до")[:1] + six_ops("до")[3:4])
    rc, out = run([w.py("guard-wall.py"), "--db", w.db], w.env, w.mez)
    loud = "НЕ включён" in out and STEP in out and "--db" in out
    w.snap("off")
    rec.case("①", "до включения: прямая запись проходит, состояние «off», guard-wall.py — код 0 и громкая строка с командой",
             ok_ins and st == "off" and rc == 0 and loud and n_rules >= 1 and n_words >= 1,
             f"прямая вставка в rules и owner_words: {'прошла' if ok_ins else 'ОТКАЗАЛА'}; состояние {st}; "
             f"guard-wall.py: код {rc} (ждём 0), громкая строка с командой: {'есть' if loud else 'НЕТ'}")


def case2(w, rec):
    """② включение шагом."""
    w.restore("off")
    rc, out = w.step()
    after = triggers(w.db)
    st = w.state()[0]
    m1 = master(w.db)
    rc2, out2 = w.step()
    m2 = master(w.db)
    w.snap("on")
    rec.case("②", "включение шагом: код 0, шесть триггеров, «on»; повтор — «уже включён», sqlite_master не изменился",
             rc == 0 and len(after) == TOTAL and st == "on" and rc2 == 0 and "уже включён" in out2 and m1 == m2,
             f"включение: код {rc}, триггеров {len(after)} (ждём {TOTAL}), состояние {st}; повтор: код {rc2}, "
             f"«уже включён» {'есть' if 'уже включён' in out2 else 'НЕТ'}, sqlite_master "
             f"{'не изменился' if m1 == m2 else 'ИЗМЕНИЛСЯ'}")


def case3(w, rec):
    """③ прямая запись обычным соединением."""
    w.restore("on")
    before = prints(w.db)
    errs = []
    for name, sql, p in six_ops("прямо"):
        kind, msg = raw(w.db, sql, p)
        errs.append((name, kind == "err" and NO_FN in msg))
    after = prints(w.db)
    refused = sum(1 for _, ok in errs if ok)
    rec.case("③", "прямая запись обычным соединением: шесть отказов «no such function», строки не изменились",
             refused == 6 and before == after,
             f"отказов с нужным текстом {refused} из 6 {[n for n, ok in errs if not ok] or ''}; строки до и после "
             f"{'равны' if before == after else 'РАЗНЫЕ'} {before} → {after}")


def owner_world(w, tmp: Path):
    """Подставной домашний каталог с записью разговора и роль STUD, чтобы owner-word.py add сверил слово."""
    home = tmp / "home"
    chats = home / ".claude" / "projects" / "C--guts--atlas"
    chats.mkdir(parents=True, exist_ok=True)
    tid = "5a5a5a5a-1111-2222-3333-444444444444"
    rec = {"type": "user", "timestamp": "2026-12-03T10:00:00.000Z", "message": {"content": "проба слова владельца берёза"},
           "origin": {"kind": "human"}}
    (chats / f"{tid}.jsonl").write_text(json.dumps(rec, ensure_ascii=False) + "\n", encoding="utf-8")
    con = sqlite3.connect(w.db)
    try:
        if not con.execute("SELECT 1 FROM role_sessions WHERE role='STUD'").fetchone():
            con.execute("INSERT INTO role_sessions (role, address, noted_by, source, transcript_id) VALUES (?,?,?,?,?)",
                        ("STUD", "стенд STUD", "ОПЫТ", "self", tid))
            con.commit()
    finally:
        con.close()
    env = dict(w.env, USERPROFILE=str(home), HOME=str(home))
    return env


def case4(w, rec, tmp, swap=None):
    """④ все шесть мест записи службы при ВКЛЮЧЁННОМ отказе, каждое со сверкой изменившегося поля.
    Всё, что путям нужно (рука, запись разговора, строки-мишени), готовится ДО включения отказа обычным соединением.
    swap — действие между включением и записями (поломка П11 ставит здесь испорченную службу)."""
    w.restore("off")
    env = owner_world(w, tmp)
    con = sqlite3.connect(w.db)
    try:
        con.execute("INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-guard-deliv', 'тело для доставки', 'coord')")
        con.execute("INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-guard-revoke', 'тело для снятия', 'coord')")
        con.execute("INSERT INTO owner_words (said_at, chat, text_verbatim, verified_by, heard_by, noted_at) "
                    "VALUES ('2026-12-03 10:00:00 UTC', 'STUD', 'проба источника осина', 'опыт', 'ОПЫТ', '2026-12-03 10:00:00 UTC')")
        con.commit()
    finally:
        con.close()
    # запись разговора для слова-мишени source: тот же файл, вторая реплика
    chats = Path(env["USERPROFILE"]) / ".claude" / "projects" / "C--guts--atlas"
    tf = next(chats.glob("*.jsonl"))
    with open(tf, "a", encoding="utf-8") as h:
        h.write(json.dumps({"type": "user", "timestamp": "2026-12-03T10:00:00.000Z", "message": {"content": "проба источника осина"},
                            "origin": {"kind": "human"}}, ensure_ascii=False) + "\n")
    rc0, out0 = w.step()
    if rc0 != 0 or w.state()[0] != "on":
        rec.case("④", "шесть мест записи службы при включённом отказе", False, f"отказ не включился (код {rc0}): {out0.strip()[-200:]}")
        return
    if swap is not None:
        swap()
    w.snap("on-owner")
    finder = w.py("find-owner-word.py")
    if not finder.is_file():
        finder = PACK / "vnext" / "prototype" / "find-owner-word.py"
    base_args = ["--db", w.db]
    sr = lambda *a: run([w.py("set-rule.py"), *base_args, *a], env, w.mez)
    ow = lambda *a: run([w.py("owner-word.py"), *base_args, "--finder", finder, *a], env, w.mez)
    meta = ["--locked-by", "coord", "--actor", "COORD", "--basis", "приёмка отказа записи мимо службы",
            "--authorized-by", "приёмка", "--source-ref", "bite-wall-guard", "--expiry-kind", "forever"]

    def row(sql, p=()):
        c = sqlite3.connect(f"file:{w.db}?mode=ro", uri=True)
        try:
            return c.execute(sql, p).fetchone()
        finally:
            c.close()

    paths = []        # (имя, прошло ли, подробности)

    def path(name, good, detail, out=""):
        paths.append((name, good, detail))
        rec.notes[name] = out

    # 1. set-rule: новое правило (INSERT)
    rc, out = sr("--key", "zz-guard-new", "--body", "тело нового правила приёмки", *meta, "--apply")
    r = row("SELECT body, version FROM rules WHERE rule_key='zz-guard-new'")
    path("set-rule INSERT", rc == 0 and r is not None and r[0] == "тело нового правила приёмки",
         f"код {rc}, тело {'записано' if r and r[0] == 'тело нового правила приёмки' else 'НЕ записано'}"
         + ("" if rc == 0 else f"; вывод: {out.strip()[-160:]}"), out)
    v1 = r[1] if r else None
    # 2. set-rule: новая редакция того же ключа (UPDATE)
    rc, out = sr("--key", "zz-guard-new", "--body", "тело второй редакции приёмки", *meta, "--apply")
    r = row("SELECT body, version FROM rules WHERE rule_key='zz-guard-new'")
    path("set-rule UPDATE (редакция)", rc == 0 and r is not None and r[0] == "тело второй редакции приёмки" and r[1] != v1,
         f"код {rc}, тело {'сменилось' if r and r[0] == 'тело второй редакции приёмки' else 'НЕ сменилось'}, версия {v1} → {r[1] if r else None}"
         + ("" if rc == 0 else f"; вывод: {out.strip()[-160:]}"), out)
    # 3. set-rule: --skill-delivery (UPDATE)
    rc, out = sr("--key", "zz-guard-deliv", "--skill-delivery", "yes", "--actor", "COORD", "--apply")
    r = row("SELECT skill_delivery FROM rules WHERE rule_key='zz-guard-deliv'")
    path("set-rule --skill-delivery", rc == 0 and r is not None and r[0] == "yes",
         f"код {rc}, skill_delivery {r[0] if r else None!r} (ждём 'yes')" + ("" if rc == 0 else f"; вывод: {out.strip()[-160:]}"), out)
    # 4. set-rule: --revoke (UPDATE)
    rc, out = sr("--key", "zz-guard-revoke", "--revoke", "--reason", "приёмка снятия", "--revoked-by", "coord",
                 "--actor", "COORD", "--apply")
    r = row("SELECT status, revoked_by, revoked_reason FROM rules WHERE rule_key='zz-guard-revoke'")
    path("set-rule --revoke", rc == 0 and r is not None and r[0] == "revoked" and r[1] == "coord" and "приёмка снятия" in (r[2] or ""),
         f"код {rc}, статус {r[0] if r else None!r}, снял {r[1] if r else None!r}" + ("" if rc == 0 else f"; вывод: {out.strip()[-160:]}"), out)
    # 5. owner-word: add (INSERT)
    n0 = row("SELECT count(*) FROM owner_words")[0]
    rc, out = ow("add", "--said-at", "2026-12-03 10:00:00 UTC", "--chat", "STUD", "--text", "проба слова владельца берёза", "--heard-by", "ОПЫТ")
    n1 = row("SELECT count(*) FROM owner_words")[0]
    r = row("SELECT text_verbatim FROM owner_words WHERE text_verbatim='проба слова владельца берёза'")
    path("owner-word add", rc == 0 and n1 == n0 + 1 and r is not None,
         f"код {rc}, слов {n0} → {n1}, текст {'записан' if r else 'НЕ записан'}" + ("" if rc == 0 else f"; вывод: {out.strip()[-160:]}"), out)
    # 6. owner-word: source (UPDATE)
    rc, out = ow("source", "--apply")
    r = row("SELECT source_file, source_line FROM owner_words WHERE text_verbatim='проба источника осина'")
    # код выхода source ненулевой, пока у других слов таблицы адрес не найден (в стенде они есть), — судит изменившееся поле и итог «записано адресов 1»
    wrote = "записано адресов 1 из 1" in out
    path("owner-word source", wrote and r is not None and bool(r[0]) and r[1] is not None,
         f"код {rc} (ненулевой — у посева другого слова адреса нет), source_file {'записан' if r and r[0] else 'НЕ записан'}, "
         f"source_line {r[1] if r else None!r}, итог «записано адресов 1 из 1» {'есть' if wrote else 'НЕТ'}"
         + ("" if wrote else f"; вывод: {out.strip()[-160:]}"), out)
    bad = [n for n, g, _ in paths if not g]
    rec.case("④", "все шесть мест записи службы при включённом отказе проходят, изменившееся поле сверено",
             not bad, "; ".join(f"{n}: {'ок' if g else 'ПЛОХО'} ({d})" for n, g, d in paths))


def case5(w, rec, tmp):
    """⑤ обычное соединение читает; копия через backup() несёт триггеры."""
    w.restore("on")
    con = sqlite3.connect(w.db)
    try:
        n = con.execute("SELECT count(*) FROM rules").fetchone()[0]
        m = con.execute("SELECT count(*) FROM owner_words").fetchone()[0]
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        copy = tmp / "копия-backup.db"
        if copy.exists():
            copy.unlink()
        dst = sqlite3.connect(copy)
        con.backup(dst)
        dst.close()
    finally:
        con.close()
    names = triggers(copy)
    kind, msg = raw(copy, "INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-copy', 'x', 'coord')")
    rec.case("⑤", "обычное соединение: SELECT проходит, integrity_check — ok, копия backup() несёт шесть триггеров, запись в копию отказывает",
             n >= 1 and m >= 1 and integrity == "ok" and len(names) == TOTAL and kind == "err" and NO_FN in msg,
             f"SELECT: rules {n}, owner_words {m}; integrity_check: {integrity}; в копии триггеров {len(names)} (ждём {TOTAL}); "
             f"запись в копию: {kind} «{msg[:70]}»")


def case6(w, rec):
    """⑥ функция возвращает 0: отказ с текстом из RAISE."""
    w.restore("on")
    before = prints(w.db)
    bad = []
    for name, sql, p in six_ops("ноль"):
        kind, msg = raw(w.db, sql, p, register=lambda: 0)
        table = name.split()[0]
        if not (kind == "err" and f"запись в таблицу {table} мимо службы запрещена" in msg):
            bad.append(f"{name}: {kind} {msg[:50]}")
    after = prints(w.db)
    rec.case("⑥", "функция зарегистрирована и возвращает 0: все шесть действий отказывают текстом из RAISE",
             not bad and before == after,
             f"не отказали с текстом RAISE: {bad or 'нет'}; строки {'не изменились' if before == after else 'ИЗМЕНИЛИСЬ'}")


STUB = r'''# -*- coding: utf-8 -*-
import sqlite3, sys
sys.path.insert(0, {scripts!r})
import mezo_wall
conn = sqlite3.connect({db!r})
if len(sys.argv) > 1 and sys.argv[1] == "off":
    conn.execute("PRAGMA trusted_schema=OFF")
try:
    mezo_wall.register_writer(conn)
except mezo_wall.WallError as e:
    print("WALLERROR: " + str(e))
    sys.exit(3)
conn.execute("INSERT INTO rules (rule_key, body, locked_by) VALUES (?, 'тело', 'coord')", ("zz-" + sys.argv[-1],))
conn.execute("INSERT INTO owner_words (said_at, chat, text_verbatim, verified_by, heard_by, noted_at) "
             "VALUES ('2026-12-03 00:00:00 UTC', 'ОПЫТ', ?, 'опыт', 'ОПЫТ', '2026-12-03 00:00:00 UTC')", ("слово " + sys.argv[-1],))
conn.commit()
print("ЗАПИСАНО")
'''


def stub(w, tmp, name, sub):
    d = tmp / "stubs" / sub
    d.mkdir(parents=True, exist_ok=True)
    path = d / name
    path.write_text(STUB.format(scripts=str(w.scripts), db=str(w.db)), encoding="utf-8")
    return path


def case7(w, rec, tmp):
    """⑦ register_writer: имя из перечня — пишет, имя вне перечня — WallError."""
    w.restore("on")
    before = prints(w.db)
    ok_path = stub(w, tmp, "remove-rows.py", "ok7")
    rc1, out1 = run([ok_path, "семь"], w.env, w.mez)
    mid = prints(w.db)
    bad_path = stub(w, tmp, "чужой-писатель.py", "bad7")
    rc2, out2 = run([bad_path, "восемь"], w.env, w.mez)
    after = prints(w.db)
    rec.case("⑦", "register_writer: скрипт с именем из перечня пишет; с именем не из перечня — WallError, строки не изменены",
             rc1 == 0 and "ЗАПИСАНО" in out1 and mid["rules"][0] == before["rules"][0] + 1
             and mid["owner_words"][0] == before["owner_words"][0] + 1
             and rc2 == 3 and "WALLERROR" in out2 and "SANCTIONED_WRITERS" in out2 and after == mid,
             f"из перечня: код {rc1}, rules {before['rules'][0]}→{mid['rules'][0]}; вне перечня: код {rc2} (ждём 3), "
             f"WallError {'есть' if 'WALLERROR' in out2 else 'НЕТ'}, строки {'не изменены' if after == mid else 'ИЗМЕНЕНЫ'}")


def case8(w, rec, tmp):
    """⑧ включение отказывает по одному условию и базу не меняет."""
    results = []

    def one(label, mutate, words, also=()):
        c = clone(w, tmp / f"c8-{label}")
        # база клона — копия базы исходного контура в состоянии «off» (её восстановили перед клонированием)
        mutate(c)
        before = master(c.db)
        rc, out = c.step()
        after = triggers(c.db)
        same = master(c.db) == before
        miss = [x for x in also if x not in out]
        good = rc == 1 and not after and same and words in out and not miss
        results.append((label, good, f"код {rc}, триггеров {len(after)}, sqlite_master {'равен' if same else 'ИЗМЕНИЛСЯ'}, "
                                      f"слова «{words}» {'есть' if words in out else 'НЕТ'}"
                                      + (f", слова {list(also)}: {'есть' if not miss else 'НЕТ ' + str(miss)}" if also else "")))

    # у исходного контура база сейчас может быть в любом состоянии: клонам даём состояние «off» из снимка
    w.restore("off")

    def no_current(c):
        (c.mez / "wall" / "current.txt").rename(c.mez / "wall" / "current.parked")

    def corrupt(c):
        name = (c.mez / "wall" / "current.txt").read_text(encoding="utf-8").strip()
        with open(c.mez / "wall" / name / "gordi-wall.dll", "ab") as h:
            h.write(b"\0")

    def fake_client(c):
        (c.scripts / "set-rule.py").write_text(
            "import sqlite3, sys\nconn = sqlite3.connect(sys.argv[1])\n"
            "conn.execute(\"INSERT INTO rules (rule_key, body, locked_by) VALUES ('x', 'y', 'coord')\")\nconn.commit()\n",
            encoding="utf-8")

    def wrong_digest(c):
        con = sqlite3.connect(c.db)
        con.execute("UPDATE meta SET value = 'beef' || substr(value, 5) WHERE key = 'wall_digest'")
        con.commit()
        con.close()

    def garbage_dll(c):
        # мусор вместо gordi-wall.dll И его новый sha256 в отметке сборки: verify_folder проходит, запуск — нет
        folder = c.mez / "wall" / (c.mez / "wall" / "current.txt").read_text(encoding="utf-8").strip()
        (folder / "gordi-wall.dll").write_bytes(b"MZ-not-a-dotnet-library\n" * 40)
        stamp = json.loads((folder / "wall-build.json").read_text(encoding="utf-8"))
        stamp["files"]["gordi-wall.dll"] = hashlib.sha256((folder / "gordi-wall.dll").read_bytes()).hexdigest()
        (folder / "wall-build.json").write_text(json.dumps(stamp, ensure_ascii=False, indent=1), encoding="utf-8")

    def origin_only(c):
        # службы в контуре нет (нет current.txt), но рядом со скриптами лежит годный wall-origin.txt на исправную службу стенда
        base_wall = w.wall()
        exe = base_wall._from_current(w.mez / "wall", "основной стенд")
        (c.mez / "wall" / "current.txt").rename(c.mez / "wall" / "current.parked")
        c.wall().write_origin(c.scripts, exe)

    one("нет-current", no_current, "служба контура не годна")
    one("файл-сборки", corrupt, "служба контура не годна")
    one("клиент-подменён", fake_client, "не тонкий клиент")
    one("отпечаток", wrong_digest, "служба контура не годна")
    one("самопроверка", garbage_dll, "служба контура не годна", also=("самопроверка",))
    one("служба-не-своего-контура", origin_only, "служба контура не годна")
    rec.case("⑧", "включение отказывает и базу не меняет — по одному условию: нет current.txt · файл сборки · клиент подменён · отпечаток · "
                  "самопроверка не сходится при цельной по отметке папке · служба только по wall-origin.txt, без current.txt",
             all(g for _, g, _ in results), "; ".join(f"{lbl}: {'ок' if g else 'ПЛОХО'} ({d})" for lbl, g, d in results))


def case9(w, rec, tmp):
    """⑨ три состояния у guard-wall.py."""
    w.restore("on")
    rc0, out0 = run([w.py("guard-wall.py"), "--db", w.db], w.env, w.mez)
    raw(w.db, "DROP TRIGGER gordi_wall_guard_rules_update")
    rc1, out1 = run([w.py("guard-wall.py"), "--db", w.db], w.env, w.mez)
    w.restore("on")
    # то же имя, другой текст: триггер, который отказывает при условии «0», то есть никогда
    con = sqlite3.connect(w.db)
    con.execute("DROP TRIGGER gordi_wall_guard_owner_words_delete")
    con.execute("CREATE TRIGGER gordi_wall_guard_owner_words_delete BEFORE DELETE ON owner_words BEGIN "
                "SELECT RAISE(ABORT, 'другой текст') WHERE 0; END")
    con.commit()
    con.close()
    rc2, out2 = run([w.py("guard-wall.py"), "--db", w.db], w.env, w.mez)
    rec.case("⑨", "три состояния guard-wall.py: шесть из шести — 0; снят один — 1 и его имя; то же имя, другой текст — 1",
             rc0 == 0 and rc1 == 1 and "gordi_wall_guard_rules_update" in out1
             and rc2 == 1 and "gordi_wall_guard_owner_words_delete" in out2,
             f"шесть из шести: код {rc0} (ждём 0); снят rules_update: код {rc1} (ждём 1), имя {'есть' if 'rules_update' in out1 else 'НЕТ'}; "
             f"другой текст: код {rc2} (ждём 1), имя {'есть' if 'owner_words_delete' in out2 else 'НЕТ'}")


def case10(w, rec):
    """⑩ пересборка таблицы уносит триггеры."""
    w.restore("on")
    con = sqlite3.connect(w.db)
    try:
        con.executescript("CREATE TABLE owner_words_new AS SELECT * FROM owner_words; DROP TABLE owner_words; "
                          "ALTER TABLE owner_words_new RENAME TO owner_words;")
        con.commit()
        done = True
    except sqlite3.Error as e:
        done = False
        why = str(e)
    finally:
        con.close()
    left = triggers(w.db)
    st = w.state()[0]
    rc, out = run([w.py("guard-wall.py"), "--db", w.db], w.env, w.mez)
    rec.case("⑩", "пересборка таблицы обычным соединением проходит и уносит три триггера: «broken», guard-wall.py — код 1",
             done and len(left) == 3 and st == "broken" and rc == 1,
             f"пересборка {'прошла' if done else 'ОТКАЗАЛА ' + why}; триггеров осталось {len(left)} (ждём 3); состояние {st}; "
             f"guard-wall.py: код {rc} (ждём 1)")


def case11(w, rec):
    """⑪ --remove."""
    w.restore("on")
    rc, out = w.step("--remove")
    left = triggers(w.db)
    kind, _ = raw(w.db, "INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-после-снятия', 'x', 'coord')")
    st = w.state()[0]
    rec.case("⑪", "--remove: 0 триггеров, громкая строка, прямая запись снова проходит, состояние «off»",
             rc == 0 and not left and kind == "ok" and st == "off" and "СНЯТ" in out,
             f"код {rc}; триггеров {len(left)}; прямая вставка: {kind}; состояние {st}; громкая строка: {'есть' if 'СНЯТ' in out else 'НЕТ'}")


def case12(w, rec, tmp):
    """⑫ trusted_schema."""
    w.restore("on")
    kind, msg = raw(w.db, "INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-12a', 'x', 'coord')",
                    register=lambda: 1, pre=("PRAGMA trusted_schema=OFF",))
    path = stub(w, tmp, "remove-rows.py", "ok12")
    before = prints(w.db)
    rc, out = run([path, "off", "двенадцать"], w.env, w.mez)
    after = prints(w.db)
    rec.case("⑫", "trusted_schema=OFF: функция через create_function — «unsafe use»; через register_writer при том же OFF — запись проходит",
             kind == "err" and "unsafe use" in msg and rc == 0 and "ЗАПИСАНО" in out and after["rules"][0] == before["rules"][0] + 1,
             f"create_function при OFF: {kind} «{msg[:60]}»; register_writer при OFF: код {rc}, rules {before['rules'][0]}→{after['rules'][0]}")


def contour_info_field(w, tmp, pack, field_name):
    """Значение поля details.judge.<field_name> из ответа contour_info службы этого контура. (значение, None) или (None, причина)."""
    wall = w.wall()
    try:
        exe = wall._from_current(w.mez / "wall", "стенд")
    except wall.WallError as e:
        return None, f"службы нет: {e}"
    contract = pack / "vnext" / "service" / "contract" / "gordi-contract.json"
    if not contract.is_file():
        return None, f"нет договора {contract.as_posix()}"
    manifest = tmp / "contours-13.json"
    manifest.write_text(json.dumps({"manifest": "gordi-contours/1", "python": sys.executable, "limits": {"timeout_seconds": 120},
                                    "contours": [{"id": "stand13", "title": "стенд", "storage": str(w.db),
                                                  "tools": {"runtime": str(w.scripts), "vnext": str(w.scripts)}}]},
                                   ensure_ascii=False), encoding="utf-8")
    done = subprocess.run([str(exe), "run", "contour_info", "--contour", "stand13", "--json", "--contract", str(contract),
                           "--contours", str(manifest)], capture_output=True, env=dict(w.env), stdin=subprocess.DEVNULL, timeout=180)
    text = done.stdout.decode("utf-8", "replace")
    try:
        doc = json.loads(text)
        field = doc["details"]["judge"][field_name]
    except (ValueError, KeyError, TypeError):
        return None, f"ответ не разобран (код {done.returncode}): {(text + done.stderr.decode('utf-8', 'replace'))[-200:]}"
    value = field.get("value")
    if value is None:
        return None, f"поле не заполнено: {field.get('reason')}"
    return str(value), None


def contour_info_number(w, tmp, pack):
    """Число триггеров из ответа contour_info службы этого контура. (число, значение) или (None, причина)."""
    value, why = contour_info_field(w, tmp, pack, "write_guard")
    if value is None:
        return None, why
    m = re.search(r"(\d+) из (\d+)", value)
    return (int(m.group(1)) if m else None), value


def case13(w, rec, tmp, pack):
    """⑬ contour_info службы и Python называют одно число."""
    rows = []
    for label, setup, words in (("0", lambda: w.restore("off"), "НЕ включён"),
                                ("6", lambda: w.restore("on"), "включён"),
                                ("5", lambda: (w.restore("on"), raw(w.db, "DROP TRIGGER gordi_wall_guard_rules_delete")), "повреждён")):
        setup()
        py_count = len(w.state()[1])
        got, value = contour_info_number(w, tmp, pack)
        rows.append((label, py_count, got, value, words))
    if any(g is None for _, _, g, _, _ in rows):
        rec.unmeasured("⑬", "contour_info службы называет то же число триггеров, что и Python (0, 6, 5 из 6)",
                       "; ".join(f"{lbl}: {val}" for lbl, _, g, val, _ in rows if g is None))
        return
    good = all(py == got and str(py) == lbl and words in val for lbl, py, got, val, words in rows)
    rec.case("⑬", "contour_info службы называет то же число триггеров, что и Python, в трёх состояниях (0, 6, 5 из 6)", good,
             "; ".join(f"{lbl}: Python {py}, служба {got}, слова «{val}»" for lbl, py, got, val, _ in rows))


def case14(w, rec, tmp):
    """⑭ журнал схемы не видит триггеры отказа: verify сходится до включения, после и после снятия; guard-all.py после включения
    проходит ЦЕЛИКОМ; посторонний триггер отпечаток сдвигает; лишний триггер с приставкой отказа не сдвигает, но это «повреждён»."""
    spec = importlib.util.spec_from_file_location(f"sj_of_{abs(hash(str(w.scripts)))}", w.scripts / "schema_journal.py")
    sj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sj)

    def verify():
        con = sqlite3.connect(f"file:{w.db}?mode=ro", uri=True)
        try:
            return sj.verify(con)[0]
        finally:
            con.close()

    w.restore("pristine")        # свежий контур без посевных строк: иначе «зеркало правил» краснеет само по себе
    v_before = verify()
    rc_step, _ = w.step()
    v_after = verify()
    rc_all, out_all = run([w.py("guard-all.py")], w.env, w.mez)
    last = out_all.strip().splitlines()[-1] if out_all.strip() else ""
    journal_line = next((l for l in out_all.splitlines() if "журнал схемы" in l and ("⛔" in l or "✅" in l or "ПРОВАЛ" in l)), "")
    # контроль 1: посторонний триггер с другим именем сдвигает отпечаток
    raw(w.db, "CREATE TRIGGER zz_foreign_trigger BEFORE INSERT ON rules BEGIN SELECT 1; END")
    v_foreign = verify()
    raw(w.db, "DROP TRIGGER zz_foreign_trigger")
    # контроль 2: лишний триггер с приставкой отказа отпечаток не сдвигает, но состояние «повреждён», guard-wall.py проваливается
    raw(w.db, "CREATE TRIGGER gordi_wall_guard_extra BEFORE INSERT ON owner_words BEGIN SELECT 1; END")
    v_extra = verify()
    st_extra = w.state()[0]
    rc_extra, _ = run([w.py("guard-wall.py"), "--db", w.db], w.env, w.mez)
    raw(w.db, "DROP TRIGGER gordi_wall_guard_extra")
    rc_rm, _ = w.step("--remove")
    v_removed = verify()
    rec.case("⑭", "журнал схемы не видит триггеры отказа: verify сходится до включения, после и после снятия; guard-all.py после включения — код 0; "
                  "чужой триггер сдвигает отпечаток; лишний с приставкой — нет, но «повреждён»",
             v_before and rc_step == 0 and v_after and rc_all == 0 and not v_foreign and v_extra and st_extra == "broken"
             and rc_extra == 1 and rc_rm == 0 and v_removed,
             f"verify до включения {v_before}, после {v_after}, после снятия {v_removed}; guard-all.py после включения: код {rc_all} (ждём 0), "
             f"итог «{last}», строка журнала «{journal_line[:140]}»; чужой триггер: verify {v_foreign} (ждём False); "
             f"лишний gordi_wall_guard_extra: verify {v_extra} (ждём True), состояние {st_extra} (ждём broken), guard-wall.py код {rc_extra} (ждём 1)")


def case15(w, rec, tmp, pack):
    """⑮ CHECK по статусу: пересборка rules без CHECK (до включения отказа) — guard-wall.py проваливается и называет CHECK,
    contour_info отвечает «НЕТ: …»; на целом контуре оба говорят «на месте»."""
    w.restore("off")
    rc_ok, out_ok = run([w.py("guard-wall.py"), "--db", w.db], w.env, w.mez)
    info_ok, why_ok = contour_info_field(w, tmp, pack, "rules_status")
    con = sqlite3.connect(w.db)
    try:
        sql = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='rules'").fetchone()[0]
        cut, n = re.subn(r"\s*CHECK\s*\(\s*status\s+IN\s*\([^)]*\)\s*\)", "", sql, count=1, flags=re.I)
        if n != 1:
            rec.unmeasured("⑮", "CHECK по статусу", "в CREATE TABLE rules не нашёлся CHECK (status IN (...)) для вырезания")
            return
        con.executescript("DROP TABLE IF EXISTS rules_new;\n" + re.sub(r"CREATE TABLE\s+\"?rules\"?", "CREATE TABLE rules_new", cut, count=1, flags=re.I)
                          + ";\nINSERT INTO rules_new SELECT * FROM rules;\nDROP TABLE rules;\nALTER TABLE rules_new RENAME TO rules;")
        con.commit()
    except sqlite3.Error as e:
        rec.unmeasured("⑮", "CHECK по статусу", f"пересборка rules не удалась: {e}")
        return
    finally:
        con.close()
    rc_bad, out_bad = run([w.py("guard-wall.py"), "--db", w.db], w.env, w.mez)
    info_bad, why_bad = contour_info_field(w, tmp, pack, "rules_status")
    good_ctrl = rc_ok == 0 and "на месте" in out_ok and info_ok is not None and "на месте" in info_ok
    good_bad = rc_bad == 1 and "CHECK" in out_bad and info_bad is not None and info_bad.startswith("НЕТ") and "CHECK" in info_bad
    if info_ok is None or info_bad is None:
        rec.unmeasured("⑮", "CHECK по статусу", f"contour_info не ответил: {why_ok or why_bad}")
        return
    rec.case("⑮", "CHECK по статусу: на целом контуре guard-wall.py и contour_info говорят «на месте»; после пересборки rules без CHECK "
                  "guard-wall.py — код 1 со словом CHECK, contour_info — «НЕТ: …»",
             good_ctrl and good_bad,
             f"целый: guard-wall.py код {rc_ok}, contour_info «{info_ok}»; пересобранный: guard-wall.py код {rc_bad} «{out_bad.strip().splitlines()[0][:150]}», "
             f"contour_info «{info_bad}»")


# ─────────────────────────────── нарочные поломки ───────────────────────────────

def run_break(name, designated, controls, tmp, base, pack_world, edit, runner_cases, fresh=None):
    """Клон контура → правка копии файла → выбранные случаи. Печатает один исход поломки."""
    global FAILED
    root = tmp / f"break-{name}"
    if fresh is not None:                 # свежий контур вместо клона: «зеркало правил» не должно краснеть от следов прежних случаев
        rcf, outf, mezf = build_contour(fresh[0], root, fresh[1])
        w = World(mezf)
        w.snap("pristine")
    else:
        w = clone(base, root)
        w.snaps["pristine"] = base.snaps["pristine"]
        w.restore("pristine")             # поломка испытывается с той же исходной базы, что и основной стенд
    bad = edit(w)
    if bad:
        CAUGHT.append((name, False, False))
        FAILED += 1
        print(f"🔴 {name} поломка не применилась: {bad}")
        return
    rec = Rec(quiet=True)
    runner_cases(w, rec)
    failed = sorted(k for k, v in rec.results.items() if v is False)
    caught = all(rec.results.get(d) is False for d in designated)
    held = [c for c in controls if rec.results.get(c) is True]
    extra = [f for f in failed if f not in designated]
    CAUGHT.append((name, caught, True))
    print(f"{'✅' if caught else '🔴'} {name} ЛОВИТСЯ СВОИМИ СЛУЧАЯМИ {'+'.join(designated)}")
    print(f"   провалились: {failed or 'ни один'} (ждали {designated}); контрольные случаи, оставшиеся целыми: {held or 'нет'}; "
          f"провалы-следствия: {extra or 'нет'}")


def break_p6(tmp):
    """П6: у функции убран флаг INNOCUOUS в копии исходников службы; установка обязана отказать на шаге 3 самопроверки."""
    global FAILED
    sys.path.insert(0, str(PACK / "scripts"))
    spec = importlib.util.spec_from_file_location("mezo_wall_p6", PACK / "scripts" / "mezo_wall.py")
    wall = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = wall
    spec.loader.exec_module(wall)
    try:
        wall.find_dotnet_sdk()
    except wall.WallError as e:
        UNMEASURED.append("П6")
        print(f"➖ П6 НЕ ИЗМЕРЕНО: {e}")
        return
    src = tmp / "p6" / "service"
    (src / "GordiWall").mkdir(parents=True)
    for p in (PACK / "vnext" / "service" / "GordiWall").glob("*.cs"):
        shutil.copyfile(p, src / "GordiWall" / p.name)
    shutil.copyfile(PACK / "vnext" / "service" / "GordiWall" / "GordiWall.csproj", src / "GordiWall" / "GordiWall.csproj")
    # контроль: нетронутая копия исходников устанавливается (иначе отказ ниже ничего не доказывает)
    try:
        wall.install(src, tmp / "p6" / "wall-ok", log=lambda s: None)
        control = True
    except wall.WallError as e:
        control = False
        control_why = str(e)[:200]
    bad = edit_copy(src / "GordiWall" / "Sqlite.cs", "RegisterIntFunction(WritesOnlyFunctionName, () => 1, FlagUtf8 | FlagInnocuous);",
                    "RegisterIntFunction(WritesOnlyFunctionName, () => 1, FlagUtf8);")
    if bad:
        CAUGHT.append(("П6", False, False))
        FAILED += 1
        print(f"🔴 П6 поломка не применилась: {bad}")
        return
    try:
        wall.install(src, tmp / "p6" / "wall-broken", log=lambda s: None)
        refused, text = False, ""
    except wall.WallError as e:
        refused, text = True, str(e)
    caught = control and refused and "шаг 3" in text
    CAUGHT.append(("П6", caught, True))
    print(f"{'✅' if caught else '🔴'} П6 ЛОВИТСЯ САМОПРОВЕРКОЙ СЛУЖБЫ (шаг 3)")
    print(f"   нетронутая копия исходников: {'установилась' if control else 'НЕ установилась ' + control_why}; "
          f"копия без флага: установка {'отказала' if refused else 'ПРОШЛА'}; причина называет шаг 3: {'шаг 3' in text}; «{text[:160]}»")


def break_p11(tmp, base):
    """П11: в копии исходников службы убрана регистрация функции в теле set-rule; копия собирается и ставится в каталог wall
    клона контура ПОСЛЕ включения отказа исправной службой; запись set-rule.py обязана отказать «no such function» → ④."""
    global FAILED
    spec = importlib.util.spec_from_file_location("mezo_wall_p11", PACK / "scripts" / "mezo_wall.py")
    wall = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = wall
    spec.loader.exec_module(wall)
    try:
        wall.find_dotnet_sdk()
    except wall.WallError as e:
        UNMEASURED.append("П11")
        print(f"➖ П11 НЕ ИЗМЕРЕНО: {e}")
        return
    src = tmp / "p11" / "service"
    (src / "GordiWall").mkdir(parents=True)
    for p in (PACK / "vnext" / "service" / "GordiWall").glob("*.cs"):
        shutil.copyfile(p, src / "GordiWall" / p.name)
    shutil.copyfile(PACK / "vnext" / "service" / "GordiWall" / "GordiWall.csproj", src / "GordiWall" / "GordiWall.csproj")
    bad = edit_copy(src / "GordiWall" / "SetRuleBody.cs", "if (a.Apply) conn.RegisterWritesOnlyFunction();", "")
    if bad:
        CAUGHT.append(("П11", False, False))
        FAILED += 1
        print(f"🔴 П11 поломка не применилась: {bad}")
        return
    w = clone(base, tmp / "break-П11")
    w.snaps["pristine"] = base.snaps["pristine"]
    w.restore("pristine")
    state = {"built": None}

    def swap():
        try:
            wall.install(src, w.mez / "wall", log=lambda s_: None)
            state["built"] = True
        except wall.WallError as e:
            state["built"] = str(e)[:300]

    rec = Rec(quiet=True)
    case1(w, Rec(quiet=True))          # посев и снимок «off», от которого начинает ④
    case4(w, rec, tmp, swap=swap)
    if state["built"] is None:
        CAUGHT.append(("П11", False, False))
        FAILED += 1
        print("🔴 П11 испорченная служба не ставилась: отказ не включился до подмены службы")
        return
    if state["built"] is not True:
        CAUGHT.append(("П11", False, False))
        FAILED += 1
        print(f"🔴 П11 испорченная копия службы не собралась или не встала: {state['built']}")
        return
    out = rec.notes.get("set-rule INSERT", "")
    caught = rec.results.get("④") is False and NO_FN in out
    CAUGHT.append(("П11", caught, True))
    print(f"{'✅' if caught else '🔴'} П11 ЛОВИТСЯ СЛУЧАЕМ ④ (служба без регистрации функции в set-rule)")
    print(f"   ④ провалился: {rec.results.get('④') is False}; в выводе set-rule «{NO_FN}»: {'есть' if NO_FN in out else 'НЕТ'}; "
          f"вывод: «{out.strip()[-200:]}»")


def main() -> int:
    global FAILED
    tmp = mezo_stand.new("bite-wall-guard-")
    env = mezo_stand.stand_env(tmp, PYTHONUTF8="1")
    try:
        t0 = time.monotonic()
        pack = make_pack(tmp / "pack")
        print(f"пакет скопирован за {time.monotonic() - t0:.1f} с")
        rc, out, mez = build_contour(pack, tmp / "c-main", env)
        if rc != 0:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: контур не собрался (код {rc}): {out.strip()[-300:]}")
            return 2
        w = World(mez)
        w.snap("pristine")
        rec = Rec()
        case1(w, rec)
        case2(w, rec)
        case3(w, rec)
        case4(w, rec, tmp)
        case5(w, rec, tmp)
        case6(w, rec)
        case7(w, rec, tmp)
        case8(w, rec, tmp)
        case9(w, rec, tmp)
        case10(w, rec)
        case11(w, rec)
        case12(w, rec, tmp)
        case13(w, rec, tmp, pack)
        rc14, out14, mez14 = build_contour(pack, tmp / "c-14", env)     # свежий контур: посевные строки прежних случаев «зеркало правил» краснят
        if rc14 != 0:
            rec.unmeasured("⑭", "журнал схемы", f"свежий контур не собрался (код {rc14})")
        else:
            w14 = World(mez14)
            w14.snap("pristine")
            case14(w14, rec, tmp)
        case15(w, rec, tmp, pack)

        # ── нарочные поломки (каждая на своей копии контура)
        def setup(w2, rec2):
            case1(w2, rec2)
            case2(w2, rec2)

        def p1(w2):
            return edit_copy(w2.scripts / "mezo_wall.py", " WHERE {GUARD_FUNCTION}() IS NOT 1; END\")", "; END\")")

        def p1_run(w2, r):
            setup(w2, r)
            case3(w2, r)
            case4(w2, r, tmp)
            case6(w2, r)
            case7(w2, r, tmp)

        def p2(w2):
            return edit_copy(w2.scripts / "mezo_wall.py", "        for sql in guard_expected().values():\n            conn.execute(sql)",
                             "        for sql in guard_expected().values():\n            if \" BEFORE DELETE \" in sql:\n                continue\n            conn.execute(sql)")

        def p2_run(w2, r):
            setup(w2, r)
            case3(w2, r)

        def p3(w2):
            return edit_copy(w2.scripts / "migrations" / STEP, "problems, notes = check_conditions(a.db)", "problems, notes = [], []")

        def p3_run(w2, r):
            setup(w2, r)
            case8(w2, r, tmp)
            case9(w2, r, tmp)

        def p4(w2):
            return edit_copy(w2.scripts / "mezo_wall.py", "_norm_sql(have[n]) != _norm_sql(want[n])]", "False]")

        def p4_run(w2, r):
            setup(w2, r)
            case3(w2, r)
            case9(w2, r, tmp)

        def p5(w2):
            return edit_copy(w2.scripts / "mezo_wall.py", "if caller not in SANCTIONED_WRITERS:", "if False:")

        def p5_run(w2, r):
            setup(w2, r)
            case7(w2, r, tmp)
            case12(w2, r, tmp)

        def p7(w2):
            return edit_copy(w2.scripts / "migrations" / STEP, "gw.judge_service(SCRIPTS, db, deep=True)", "gw.judge_service(SCRIPTS, db, deep=False)")

        def p7_run(w2, r):
            setup(w2, r)
            case8(w2, r, tmp)
            case9(w2, r, tmp)

        def p8(w2):
            return edit_copy(w2.scripts / "guard-wall.py", '    if g_out == "broken":\n        fails.append(g_words)\n',
                             '    if g_out == "broken":\n        pass\n')

        def p8_run(w2, r):
            setup(w2, r)
            case9(w2, r, tmp)
            case10(w2, r)

        def p9(w2):
            return edit_copy(w2.scripts / "mezo_wall.py", '    conn.execute("PRAGMA trusted_schema=ON")\n', "    pass\n")

        def p9_run(w2, r):
            setup(w2, r)
            case7(w2, r, tmp)
            case12(w2, r, tmp)

        def p10(w2):
            return edit_copy(w2.scripts / "migrations" / STEP, "mezo_wall.disable_guard(conn)", "pass")

        def p10_run(w2, r):
            setup(w2, r)
            case11(w2, r)

        def p12(w2):
            return edit_copy(w2.scripts / "schema_journal.py", " AND NOT (type='trigger' AND name GLOB ?) ORDER BY type, name\",\n        (GUARD_TRIGGER_GLOB,))", " ORDER BY type, name\")")

        def p12_run(w2, r):
            case14(w2, r, tmp)

        def p13(w2):
            return edit_copy(w2.scripts / "mezo_wall.py",
                             "    row = conn.execute(\"SELECT sql FROM sqlite_master WHERE type='table' AND name='rules'\").fetchone()\n    if row is None:\n        return \"absent\"",
                             "    return \"ok\", \"поле статуса и CHECK по нему у таблицы rules на месте\"\n    row = conn.execute(\"SELECT sql FROM sqlite_master WHERE type='table' AND name='rules'\").fetchone()\n    if row is None:\n        return \"absent\"")

        def p13_run(w2, r):
            setup(w2, r)
            case15(w2, r, tmp, pack)

        run_break("П1", ["④"], ["③", "⑥"], tmp, w, w, p1, p1_run)
        run_break("П2", ["②", "③"], [], tmp, w, w, p2, p2_run)
        run_break("П3", ["⑧"], ["⑨"], tmp, w, w, p3, p3_run)
        run_break("П4", ["⑨"], ["③"], tmp, w, w, p4, p4_run)
        run_break("П5", ["⑦"], ["⑫"], tmp, w, w, p5, p5_run)
        run_break("П12", ["⑭"], [], tmp, w, w, p12, p12_run, fresh=(pack, env))
        run_break("П13", ["⑮"], ["①"], tmp, w, w, p13, p13_run)
        run_break("П7", ["⑧"], ["⑨"], tmp, w, w, p7, p7_run)
        run_break("П8", ["⑨", "⑩"], [], tmp, w, w, p8, p8_run)
        run_break("П9", ["⑫"], ["⑦"], tmp, w, w, p9, p9_run)
        run_break("П10", ["⑪"], ["②"], tmp, w, w, p10, p10_run)
        break_p6(tmp)
        break_p11(tmp, w)
    finally:
        mezo_stand.release(tmp)  # уборка отложена до исхода прогона

    caught = sum(1 for _, c, applied in CAUGHT if c)
    applied = sum(1 for _, _, a in CAUGHT if a)
    ok = FAILED == 0 and caught == len(CAUGHT)
    measured = CASES
    print()
    word = ("✅ ОТКАЗ ЗАПИСИ МИМО СЛУЖБЫ ПРИНЯТ" if ok and not UNMEASURED
            else "🔴 ОТКАЗ ЗАПИСИ МИМО СЛУЖБЫ НЕ ПРИНЯТ" if not ok else "➖ ОТКАЗ ЗАПИСИ МИМО СЛУЖБЫ: провалов нет, но не всё измерено")
    print(f"{word} — случаев {measured}, нарочных поломок поймано своим случаем {caught} из {len(CAUGHT)} "
          f"(применилось {applied}); не измерено: {', '.join(UNMEASURED) or 'ничего'}")
    if not ok:
        return 1
    return 2 if UNMEASURED else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
