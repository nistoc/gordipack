# -*- coding: utf-8 -*-
r"""ПРИЁМКА ОТКАЗА ЗАПИСИ МИМО СЛУЖБЫ (шаг 8а, пункт 3 критерия карточки 806).

ЧТО ПРОВЕРЯЕТ. Девятнадцать таблиц контура — правила, слова владельца, записки, карточки, наборы задач, память ролей, права — пишет
служба. На каждой стоят три триггера BEFORE INSERT / UPDATE / DELETE (всего 57), тело триггера зовёт gordi_wall_writes_only('<таблица>')
и отказывает, если функция не вернула 1. Функцию регистрирует служба и поимённо названные писатели (mezo_wall.SANCTIONED_WRITERS),
каждый — на свои таблицы. Это защита от СЛУЧАЙНОЙ записи, не от умысла. Приёмка судит КОНТУР, собранный init-group.py из этого пакета,
и включает отказ шагом scripts/migrations/20261203-wall-write-guard.py, вызванным так, как его вызывает рука.

СЛУЧАИ
  Отказ и законная запись
  ① до включения: прямая запись SQL в rules и owner_words проходит; состояние «off»; guard-wall.py — код 0 и громкая
    строка «НЕ включён» с командой включения
  ② включение шагом: код 0, 57 триггеров, состояние «on»; повтор — «уже включён», sqlite_master не изменился
  ③ прямая запись обычным соединением: INSERT, UPDATE, DELETE на каждой из 19 таблиц — отказ «no such function:
    gordi_wall_writes_only», строки не изменились (счёт и отпечаток содержимого)
  ④ все шесть мест записи службы в rules и owner_words при ВКЛЮЧЁННОМ отказе, со сверкой изменившегося поля: set-rule — новое
    правило (INSERT) · новая редакция того же ключа (UPDATE) · --skill-delivery · --revoke; owner-word — add (INSERT) ·
    source (UPDATE). Рука, запись разговора и строки-мишени готовятся ДО включения
  ㉕ команды остальных таблиц при включённом отказе: карточка, пометка и проверка карточки, набор задач и вердикт, записка, ответ с
    номером карточки, объявление всем, сохранение памяти, перенос раздела в архив, снятие записи памяти, право роли. Судятся
    строки: в каждой из 15 таблиц, куда пишет служба, они изменились
  ⑤ обычное соединение: SELECT проходит; PRAGMA integrity_check — ok; копия через backup() несёт все триггеры, и запись в
    копию отказывает
  ⑥ соединение, где функция возвращает 0: отказ с текстом из RAISE — он называет таблицу и команду, которой в неё пишут
  ⑫ trusted_schema: обычное соединение с PRAGMA trusted_schema=OFF и функцией через create_function получает «unsafe use…»;
    соединение через register_writer при том же исходном OFF пишет

  Писатели мимо службы
  ⑦ register_writer: скрипт с именем из перечня пишет; скрипт с именем не из перечня — WallError, строки не изменены
  ㉖ каждому файлу перечня открыты только его таблицы (права переписаны в приёмку рукой: расширенное право проваливает случай);
    check-errors.py, messages-fold.py и memory-history-fold.py при включённом отказе пишут — ровно в свои таблицы
  ⑱ remove-rows.py при включённом отказе снимает строку из rules и из owner_words; ⑲ fix-relative-invocations.py --apply
    переписывает тело правила; ⑳ шаг доставки правил --fill-undecided проставляет пустое поле
  ㉔ share-rules.py: перенос по умолчанию — каталог с командами set-rule.py получателя, применяется у получателя с отказом; --invited к базе с
    отказом — отказ словами, ничего не записано (и при двух правилах); контроль — сосед без отказа принимает

  Включение и состояние
  ⑧ включение отказывает и базу не меняет (0 триггеров), по одному условию: нет current.txt · повреждён файл сборки ·
    set-rule.py подменён скриптом с прямой записью · пишет модуль, который клиент подключает (вставка в messages внутри lease.py) ·
    клиента нет (backlog.py) · в журнале схемы нет шага пакета · meta.wall_digest не равен отметке сборки · самопроверка службы не
    сходится при цельной по отметке папке (мусор вместо dll, его sha256 переписан в wall-build.json; слова называют
    самопроверку) · службы контура нет (нет current.txt), а рядом со скриптами годный wall-origin.txt на службу стенда
  ⑨ guard-wall.py: все триггеры на месте — код 0; снят один — код 1 и его имя; у одного триггера то же имя, но другой текст — код 1
  ⑩ пересборка таблицы обычным соединением проходит и уносит три триггера: состояние «broken», guard-wall.py — код 1
    (известная граница: проверка её называет)
  ⑪ --remove: 0 триггеров, прямая запись снова проходит, состояние «off»
  ⑬ contour_info службы называет то же число триггеров, что и Python, в трёх состояниях (0, 57 и 56 из 57)
  ㉗ прежний набор (шесть триггеров на rules и owner_words, функция без аргумента) назван прежним, а не повреждённым: guard-wall.py — код 0
    и команда «Защитить все»; set-rule.py и писатель из перечня пишут; шаг включения заменяет его полным
  ㉘ каждая таблица базы названа ровно в одном перечне: под отказом либо вне его с причиной. Новая таблица, о которой не решили,
    проваливает случай, а не остаётся без защиты молча
  ⑯ сборка контура включает отказ ПОСЛЕДНИМ действием: свежий контур несёт «включён», guard-wall.py — код 0 и слово «включён»; шаг, отказавший по
    условию, останавливает сборку словами «СБОРКА ОСТАНОВЛЕНА: отказ записи мимо службы не включён»

  Соседние программы
  ⑭ журнал схемы не видит триггеры отказа: schema_journal.verify сходится до включения, после и после снятия; guard-all.py
    контура после включения проходит ЦЕЛИКОМ (код 0); контроль 1: чужой триггер сдвигает отпечаток; контроль 2: лишний триггер
    с приставкой отказа отпечаток не сдвигает, но состояние «повреждён» и guard-wall.py — код 1
  ⑮ CHECK по статусу у таблицы rules: на целом контуре guard-wall.py и contour_info говорят «на месте»; после пересборки rules
    без CHECK (до включения отказа) guard-wall.py — код 1 со словом CHECK, contour_info — «НЕТ: …»
  ⑰ копии базы для стендов (mezo_stand): snapshot_db и empty_db по умолчанию без триггеров отказа и со строкой (одной на процесс), с
    keep_wall_guard=True — все на месте, источник не меняется; strip_wall_guard и arm_wall_guard — только на стенде, вне его отказ, база не тронута
  ㉑ schema_journal.record_step спрашивает состояние отказа: шаг-подделка, пересобравший rules или messages без триггеров, получает отказ с их
    именами и откат; вернувший триггеры сам (mezo_wall.guard_triggers_of) — проходит; потерявший CHECK статуса — отказ. Граница (шаг, унёсший
    триггеры всех таблиц разом, неотличим от «не включён») названа в докстроке record_step
  ㉒ vnext/tools/gen-schema.py исключает триггеры отказа из текста схемы (вывод — в каталог стенда, schema/ дерева не трогается)
  ㉓ backup-db.py: база с включённым отказом — копия снимается, проверка разворотом проходит, в развёрнутой базе отказ включён

НАРОЧНЫЕ ПОЛОМКИ (каждая — в КОПИИ файла на стенде; якорь замены обязан найтись ровно один раз, иначе исход «поломка не
применилась», а не «поймана»; поломка считается пойманной, когда провалились ЕЁ случаи; остальные провалы называются
как следствие)
  П1  в guard_trigger_sql убрано условие WHERE … IS NOT 1                    → обязан провалиться ④
  П2  включение ставит только INSERT и UPDATE                                → ② и ③
  П3  шаг не проверяет условия включения                                     → ⑧; контрольный ⑨
  П4  guard_state судит только имена, не текст                               → ⑨; контрольный ③
  П5  register_writer не сверяет имя с перечнем                              → ⑦; контрольный ⑫
  П6  (служба) в копии исходников у функции убран флаг INNOCUOUS             → установка обязана отказать на шаге 3 самопроверки
                                                                               (нет dotnet — «НЕ ИЗМЕРЕНО»)
  П7  шаг судит службу без самопроверки (deep=True → deep=False)             → ⑧; контрольный ⑨
  П8  guard-wall.py не роняет проверку при повреждённом отказе               → ⑨ и ⑩
  П9  register_writer не включает trusted_schema=ON                          → ⑫; контрольный ⑦
  П10 --remove ничего не снимает (вызов disable_guard убран)                 → ⑪; контрольный ②
  П11 (служба, со сборкой) убрана регистрация функции у тела set-rule и у общего соединения карточек, записок и памяти; копия
      ставится в каталог wall клона ПОСЛЕ включения отказа исправной службой → ④ и ㉕ словами «no such function» (нет dotnet —
                                                                               «НЕ ИЗМЕРЕНО»)
  П12 в копии schema_journal.py убран отбор триггеров отказа из отпечатка    → ⑭
  П13 rules_status_check в копии всегда отвечает «ok»                        → ⑮; контрольный ①
  П14 копия mezo_stand.py не говорит строку о снятых триггерах               → ⑰
  П15 в копии mezo_stand.py strip/arm не проверяют, что база на стенде       → ⑰
  П16 в копии remove-rows.py убран вызов register_writer                     → ⑱ словами «no such function»
  П17 то же в копии fix-relative-invocations.py                              → ⑲
  П18 то же в копии шага доставки правил                                     → ⑳
  П19 в копии schema_journal.py record_step не спрашивает состояние          → ㉑
  П20 в копии gen-schema.py убрано исключение триггеров                      → ㉒
  П21 в копии share-rules.py убран перехват отказа записи у соседа           → ㉔
  П22 в копии init-group.py шаг 7ж пропущен (отказ не включён)               → ⑯
  П23 таблица выпала из перечня под отказом                                  → ㉘
  П24 в копии messages-fold.py убран вызов register_writer                   → ㉖ словами «no such function»
  П25 guard_state не знает прежнего набора                                   → ㉗
  П26 шаг не заглядывает в модули, которые клиент подключает                 → ⑧; контрольный ⑨
  П27 писателю из перечня открыты все таблицы                                → ㉖; контрольный ⑦
  ГРАНИЦА: у случая ㉓ (восстановление из выгрузки backup-db.py) нарочной поломки нет — в самом инструменте нечего ломать: порядок строк даёт iterdump
  (до включения отказа свежий контур приёмка приводит к «off» вызовом mezo_stand.strip_wall_guard: сборка теперь включает отказ сама)

КОДЫ ВЫХОДА: 1 — есть провал; 2 — провалов нет, но что-то не измерено; 0 — всё измерено и прошло.
ГРАНИЦА. Пакет копируется с диска целиком (правки рабочего дерева, ещё не закоммиченные, тоже испытываются). Живого контура
приёмка не касается; от переменных MEZO_* вызывающего и от vnext/local/paths.json не зависит.

    python vnext/prototype/bite-wall-guard.py
"""
import hashlib
import importlib.util
import json
import re
import shlex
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
import mezo_wall  # noqa: E402 — перечень таблиц под отказом; состояние контура судит ЕГО копия (World.wall)

PACK = HERE.parent.parent
if not (PACK / "scripts" / "init-group.py").exists() or not (PACK / "scripts" / "migrations" / "20261203-wall-write-guard.py").exists():
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {PACK} нет scripts/init-group.py или шага 20261203-wall-write-guard.py — мерить нечем")
    sys.exit(mezo_stand.finish(2))

STEP = "20261203-wall-write-guard.py"
FN = "gordi_wall_writes_only"
NO_FN = f"no such function: {FN}"
GUARD_TABLES = mezo_wall.GUARD_TABLES      # таблицы под отказом
TOTAL = 57           # триггеров: по три (вставка, правка, удаление) на каждую из 19 таблиц; число написано рукой — ㉘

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
    return {t: fingerprint(db, t) for t in GUARD_TABLES}


def changed(before, after):
    """Таблицы, строки которых изменились; печатается вместо снимка всех таблиц."""
    return [t for t in before if before[t] != after.get(t)]


def raw(db, sql, params=(), register=None, pre=()):
    """Выполнить один запрос обычным соединением. ('ok', строк изменено) или ('err', текст ошибки)."""
    con = sqlite3.connect(db)
    try:
        for p in pre:
            con.execute(p)
        if register is not None:
            con.create_function(FN, 1, register)
        try:
            cur = con.execute(sql, params)
            con.commit()
            return "ok", cur.rowcount
        except sqlite3.Error as e:
            con.rollback()
            return "err", str(e)
    finally:
        con.close()


# Шесть действий с настоящими строками: по три на таблицу. Строка rules/owner_words «zz-guard-probe» заведена посевом до включения.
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


def every_op(db):
    """По три действия на каждую таблицу под отказом. Отказ «no such function» приходит при разборе запроса, до строк:
    таблица без строк отказывает так же, и значения полей не нужны."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        first = {t: con.execute(f"PRAGMA table_info({t})").fetchone()[1] for t in GUARD_TABLES}
    finally:
        con.close()
    return [op for t in GUARD_TABLES for op in (
        (f"{t} INSERT", f"INSERT INTO {t} DEFAULT VALUES"),
        (f"{t} UPDATE", f"UPDATE {t} SET {first[t]} = {first[t]}"),
        (f"{t} DELETE", f"DELETE FROM {t}"))]


def seed(db):
    con = sqlite3.connect(db)
    try:
        con.execute("INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-guard-probe', 'проба посева', 'coord')")
        con.execute("INSERT INTO owner_words (said_at, chat, text_verbatim, verified_by, heard_by, noted_at) "
                    "VALUES ('2026-12-03 00:00:00 UTC', 'ОПЫТ', 'проба посева', 'опыт', 'ОПЫТ', '2026-12-03 00:00:00 UTC')")
        con.commit()
    finally:
        con.close()


FRESH = {}           # каталог .mezosync свежего контура → (состояние отказа сразу после сборки, код и вывод guard-wall.py, вывод сборки)


def build_contour(pack: Path, root: Path, env, keep=False):
    """Контур, собранный init-group.py из пакета. Сборка с шага 8б включает отказ записи мимо службы ПОСЛЕДНИМ действием; почти все
    случаи этой приёмки начинаются с «до включения» (посев прямой записью), поэтому отказ на базе стенда снимается
    (mezo_stand.strip_wall_guard), а то, что сборка включила его сама, запоминается в FRESH для случая ⑯. keep=True — не снимать."""
    root.mkdir(parents=True, exist_ok=True)
    mez = root / ".mezosync"
    rc, out = run([pack / "scripts" / "init-group.py", "--name", "ci", "--path", mez, "--domain", "data-platform",
                   "--roles", "coord", "core", "stud", "taxo"], env, root)
    if rc == 0:
        world = World(mez)
        rc_gw, out_gw = run([world.py("guard-wall.py"), "--db", world.db], env, mez)
        FRESH[str(mez)] = (world.state()[0], rc_gw, out_gw, out)
        if not keep:
            mezo_stand.strip_wall_guard(world.db)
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
    rec.case("②", "включение шагом: код 0, 57 триггеров, «on»; повтор — «уже включён», sqlite_master не изменился",
             rc == 0 and len(after) == TOTAL and st == "on" and rc2 == 0 and "уже включён" in out2 and m1 == m2,
             f"включение: код {rc}, триггеров {len(after)} (ждём {TOTAL}), состояние {st}; повтор: код {rc2}, "
             f"«уже включён» {'есть' if 'уже включён' in out2 else 'НЕТ'}, sqlite_master "
             f"{'не изменился' if m1 == m2 else 'ИЗМЕНИЛСЯ'}")


def case3(w, rec):
    """③ прямая запись обычным соединением."""
    w.restore("on")
    before = prints(w.db)
    passed = []
    ops = every_op(w.db)
    for name, sql in ops:
        kind, msg = raw(w.db, sql)
        if not (kind == "err" and NO_FN in msg):
            passed.append(f"{name}: {kind} {str(msg)[:50]}")
    after = prints(w.db)
    rec.case("③", "прямая запись обычным соединением: вставка, правка и удаление на каждой из 19 таблиц — отказ «no such function», "
                  "строки не изменились",
             len(ops) == TOTAL and not passed and before == after,
             f"действий {len(ops)} (ждём {TOTAL}), не отказали с нужным текстом: {passed or 'нет'}; строки до и после "
             f"{'равны' if before == after else 'РАЗНЫЕ: ' + ', '.join(changed(before, after))}")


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
    rec.case("⑤", "обычное соединение: SELECT проходит, integrity_check — ok, копия backup() несёт все триггеры, запись в копию отказывает",
             n >= 1 and m >= 1 and integrity == "ok" and len(names) == TOTAL and kind == "err" and NO_FN in msg,
             f"SELECT: rules {n}, owner_words {m}; integrity_check: {integrity}; в копии триггеров {len(names)} (ждём {TOTAL}); "
             f"запись в копию: {kind} «{msg[:70]}»")


def case6(w, rec):
    """⑥ функция возвращает 0: отказ с текстом из RAISE."""
    w.restore("on")
    before = prints(w.db)
    bad = []
    # RAISE срабатывает на затронутой строке: правка и удаление судятся там, где строка посеяна, вставка — на каждой таблице
    ops = six_ops("ноль") + [(name, sql, ()) for name, sql in every_op(w.db) if name.endswith(" INSERT")]
    for name, sql, p in ops:
        kind, msg = raw(w.db, sql, p, register=lambda table: 0)
        table = name.split()[0]
        if not (kind == "err" and f"запись в таблицу {table} мимо службы запрещена: пишите через {mezo_wall.GUARD_LEGAL_PATH[table]}" in msg):
            bad.append(f"{name}: {kind} {str(msg)[:50]}")
    after = prints(w.db)
    rec.case("⑥", "функция зарегистрирована и возвращает 0: отказ текстом из RAISE, он называет таблицу и команду, которой в неё пишут",
             not bad and before == after,
             f"действий {len(ops)}; не отказали с текстом RAISE: {bad or 'нет'}; строки "
             f"{'не изменились' if before == after else 'ИЗМЕНИЛИСЬ: ' + ', '.join(changed(before, after))}")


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
    missed = "20261114-owner-words"          # шаг схемы из schema_step_order.STEPS, строка о котором пропадает из журнала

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

    def writing_module(c):
        # клиент чист, а пишет мимо службы модуль, который он подключает: правило зовёт lease.py
        with open(c.scripts / "lease.py", "a", encoding="utf-8", newline="\n") as h:
            h.write("\n\ndef past_the_service(conn):\n    conn.execute(\"INSERT INTO messages (writer_role, body_md) VALUES ('CORE', 'x')\")\n")

    def no_client(c):
        (c.scripts / "backlog.py").rename(c.mez / "backlog.parked")

    def missing_step(c):
        con = sqlite3.connect(c.db)
        con.execute("DELETE FROM schema_migrations WHERE version = ?", (missed,))
        con.commit()
        con.close()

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
    one("клиент-подменён", fake_client, "не клиент службы")
    one("модуль-клиента", writing_module, "lease.py", also=("пишет в messages",))
    one("клиента-нет", no_client, "в контуре нет backlog.py")
    one("шаг-схемы", missing_step, "не применены шаги схемы", also=(missed,))
    one("отпечаток", wrong_digest, "служба контура не годна")
    one("самопроверка", garbage_dll, "служба контура не годна", also=("самопроверка",))
    one("служба-не-своего-контура", origin_only, "служба контура не годна")
    rec.case("⑧", "включение отказывает и базу не меняет — по одному условию: нет current.txt · файл сборки · клиент подменён · пишет модуль, "
                  "который клиент подключает · клиента нет · шаг схемы не применён · отпечаток · самопроверка не сходится при цельной "
                  "по отметке папке · служба только по wall-origin.txt, без current.txt",
             all(g for _, g, _ in results), "; ".join(f"{lbl}: {'ок' if g else 'ПЛОХО'} ({d})" for lbl, g, d in results))


def case9(w, rec, tmp):
    """⑨ целый отказ, снятый триггер и чужой текст у guard-wall.py."""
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
    rec.case("⑨", "guard-wall.py: все триггеры на месте — 0; снят один — 1 и его имя; то же имя, другой текст — 1",
             rc0 == 0 and rc1 == 1 and "gordi_wall_guard_rules_update" in out1
             and rc2 == 1 and "gordi_wall_guard_owner_words_delete" in out2,
             f"все на месте: код {rc0} (ждём 0); снят rules_update: код {rc1} (ждём 1), имя {'есть' if 'rules_update' in out1 else 'НЕТ'}; "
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
             done and len(left) == TOTAL - 3 and st == "broken" and rc == 1,
             f"пересборка {'прошла' if done else 'ОТКАЗАЛА ' + why}; триггеров осталось {len(left)} (ждём {TOTAL - 3}); состояние {st}; "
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
                    register=lambda table: 1, pre=("PRAGMA trusted_schema=OFF",))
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
                                ("57", lambda: w.restore("on"), "включён"),
                                ("56", lambda: (w.restore("on"), raw(w.db, "DROP TRIGGER gordi_wall_guard_rules_delete")), "повреждён")):
        setup()
        py_count = len(w.state()[1])
        got, value = contour_info_number(w, tmp, pack)
        rows.append((label, py_count, got, value, words))
    if any(g is None for _, _, g, _, _ in rows):
        rec.unmeasured("⑬", "contour_info службы называет то же число триггеров, что и Python (0, 57 и 56 из 57)",
                       "; ".join(f"{lbl}: {val}" for lbl, _, g, val, _ in rows if g is None))
        return
    good = all(py == got and str(py) == lbl and words in val for lbl, py, got, val, words in rows)
    rec.case("⑬", "contour_info службы называет то же число триггеров, что и Python, в трёх состояниях (0, 57 и 56 из 57)", good,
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


# ─────────────────────────────── случаи шага 8б (⑯–㉔) ───────────────────────────────

def fresh_build_ok(fresh) -> bool:
    """Первая половина случая ⑯: свежая сборка включила отказ — строка сборки есть, состояние «on», guard-wall.py отвечает
    кодом 0 и словом «включён». Вынесена, чтобы нарочная поломка П22 судилась ТЕМ ЖЕ признаком, что и сам случай."""
    state, rc_gw, out_gw, build_out = fresh
    return ("отказ записи мимо службы: " in build_out and state == "on" and rc_gw == 0
            and "включён" in out_gw and "НЕ включён" not in out_gw)


def case16(rec, tmp, pack, env, fresh):
    """⑯ сборка контура включает отказ записи ПОСЛЕДНИМ действием: свежий контур несёт «включён», проверка контура даёт код 0
    и слово «включён»; шаг включения, отказавший по условию, останавливает сборку словами, а не «🎉»."""
    state, rc_gw, out_gw, build_out = fresh
    good_build = fresh_build_ok(fresh)
    # сборка из копии пакета, где шаг включения отказывает по условию
    bad_pack = tmp / "pack-16"
    shutil.copytree(pack, bad_pack)
    bad = edit_copy(bad_pack / "scripts" / "migrations" / STEP, "problems, notes = check_conditions(a.db)",
                    "problems, notes = ['подставное условие приёмки'], []")
    if bad:
        rec.case("⑯", "сборка включает отказ последним действием", False, f"копия шага не подготовилась: {bad}")
        return
    rc2, out2, _ = build_contour(bad_pack, tmp / "c-16", env, keep=True)
    stops = rc2 != 0 and "СБОРКА ОСТАНОВЛЕНА: отказ записи мимо службы не включён" in out2 and "🎉" not in out2
    rec.case("⑯", "сборка включает отказ последним действием: свежий контур — «включён» и guard-wall.py код 0; шаг, отказавший по условию, "
                  "останавливает сборку словами",
             good_build and stops,
             f"свежий контур: состояние {state}, строка сборки «отказ записи мимо службы:» {'есть' if 'отказ записи мимо службы: ' in build_out else 'НЕТ'}, "
             f"guard-wall.py код {rc_gw} (ждём 0), слово «включён» {'есть' if 'включён' in out_gw and 'НЕ включён' not in out_gw else 'НЕТ'}; "
             f"сборка с отказавшим шагом: код {rc2} (ждём не 0), слова об остановке {'есть' if 'СБОРКА ОСТАНОВЛЕНА: отказ записи мимо службы не включён' in out2 else 'НЕТ'}, "
             f"«🎉» {'есть' if '🎉' in out2 else 'нет'}")


DRIVER_STAND = r'''# -*- coding: utf-8 -*-
import hashlib, json, pathlib, shutil, sqlite3, sys, tempfile
sys.path.insert(0, sys.argv[1])
import mezo_stand
src = pathlib.Path(sys.argv[2])


def trig(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return len(c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name GLOB 'gordi_wall_guard_*'").fetchall())
    finally:
        c.close()


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


res = {}
stand = mezo_stand.new("bite-wallstand-")
before = sha(src)
res["src_before"] = trig(src)
a = stand / "a.db"; mezo_stand.snapshot_db(src, a); res["snap_default"] = trig(a)
b = stand / "b.db"; mezo_stand.snapshot_db(src, b, keep_wall_guard=True); res["snap_keep"] = trig(b)
c = stand / "c.db"; mezo_stand.empty_db(src, c); res["empty_default"] = trig(c)
d = stand / "d.db"; mezo_stand.empty_db(src, d, keep_wall_guard=True); res["empty_keep"] = trig(d)
res["src_unchanged"] = sha(src) == before and trig(src) == res["src_before"]
mezo_stand.arm_wall_guard(a); res["arm"] = trig(a)
mezo_stand.strip_wall_guard(a); res["strip"] = trig(a)
out = pathlib.Path(tempfile.mkdtemp(prefix="bite-outside-"))
try:
    o1 = out / "o1.db"; shutil.copyfile(b, o1)       # триггеры на месте, лежит вне стенда
    o2 = out / "o2.db"; shutil.copyfile(c, o2)       # триггеров нет, лежит вне стенда
    h1, h2 = sha(o1), sha(o2)
    for name, fn, db in (("strip", mezo_stand.strip_wall_guard, o1), ("arm", mezo_stand.arm_wall_guard, o2)):
        try:
            fn(db)
            res["outside_" + name] = "прошло"
        except SystemExit:
            res["outside_" + name] = "отказ"
    res["outside_untouched"] = sha(o1) == h1 and sha(o2) == h2 and trig(o1) == res["snap_keep"] and trig(o2) == 0
finally:
    shutil.rmtree(out, ignore_errors=True)
print("RESULT " + json.dumps(res, ensure_ascii=False))
sys.exit(mezo_stand.finish(0))
'''


def case17(w, rec, tmp, stand_dir=None):
    """⑰ копии базы для стендов: по умолчанию БЕЗ триггеров отказа (одна строка на процесс), с keep_wall_guard=True — все на месте;
    источник не меняется; strip_wall_guard и arm_wall_guard — только на стенде, вне него отказ и база не тронута."""
    src = w.snaps["on"]
    drv = tmp / "driver-17.py"
    drv.write_text(DRIVER_STAND, encoding="utf-8")
    rc, out = run([drv, str(stand_dir or w.scripts), str(src)], w.env, w.mez)
    m = re.search(r"^RESULT (.*)$", out, re.M)
    if not m:
        rec.case("⑰", "копии базы для стендов и снятие/постановка отказа на стенде", False, f"драйвер не ответил (код {rc}): {out.strip()[-300:]}")
        return
    r = json.loads(m.group(1))
    said = out.count("триггеров отказа записи мимо службы снято")
    good = (rc == 0 and r["src_before"] == TOTAL and r["snap_default"] == 0 and r["snap_keep"] == TOTAL and r["empty_default"] == 0
            and r["empty_keep"] == TOTAL and r["src_unchanged"] and said == 1 and r["arm"] == TOTAL and r["strip"] == 0
            and r["outside_strip"] == "отказ" and r["outside_arm"] == "отказ" and r["outside_untouched"])
    rec.notes["stand"] = out
    rec.case("⑰", "копии базы для стендов: по умолчанию без триггеров отказа (строка одна на процесс), с keep_wall_guard=True — все на месте, источник цел; "
                  "strip и arm — только на стенде, вне его отказ и база не тронута",
             good, f"код {rc}; источник {r['src_before']} триггеров; snapshot_db по умолчанию {r['snap_default']} (ждём 0), с параметром {r['snap_keep']} (ждём {TOTAL}); "
                   f"empty_db по умолчанию {r['empty_default']}, с параметром {r['empty_keep']}; источник не изменился: {r['src_unchanged']}; "
                   f"строк о снятии {said} (ждём 1); arm {r['arm']} (ждём {TOTAL}), strip {r['strip']} (ждём 0); вне стенда: strip — {r['outside_strip']}, "
                   f"arm — {r['outside_arm']}, базы не тронуты: {r['outside_untouched']}")


def writer_world(w, tmp, seed_sql, params=()):
    """База «off» из снимка, посев прямой записью, включение отказа шагом; возвращает False, если не включился."""
    w.restore("off")
    con = sqlite3.connect(w.db)
    try:
        for sql, p in seed_sql:
            con.execute(sql, p)
        con.commit()
    finally:
        con.close()
    rc, out = w.step()
    return rc == 0 and w.state()[0] == "on", f"код {rc}: {out.strip()[-160:]}"


def rowq(db, sql, p=()):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return c.execute(sql, p).fetchone()
    finally:
        c.close()


def case18(w, rec, tmp):
    """⑱ remove-rows.py при включённом отказе: снятие строки из rules и из owner_words проходит (писатель перечня)."""
    seeds = [("INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-rm-probe', 'тело', 'coord')", ()),
             ("INSERT INTO owner_words (said_at, chat, text_verbatim, verified_by, heard_by, noted_at) VALUES "
              "('2026-12-03 00:00:00 UTC', 'ОПЫТ', 'zz-rm-word', 'опыт', 'ОПЫТ', '2026-12-03 00:00:00 UTC')", ())]
    ok, why = writer_world(w, tmp, seeds)
    if not ok:
        rec.case("⑱", "remove-rows.py при включённом отказе", False, f"отказ не включился: {why}")
        return
    results = []
    for table, where, param in (("rules", "rule_key = ?", "zz-rm-probe"), ("owner_words", "text_verbatim = ?", "zz-rm-word")):
        n0 = rowq(w.db, f"SELECT count(*) FROM {table}")[0]
        a0 = rowq(w.db, "SELECT count(*) FROM audit_log")[0]
        rc, out = run([w.py("remove-rows.py"), "--db", w.db, "--table", table, "--where", where, "--param", param,
                       "--actor", "COORD", "--basis", "приёмка отказа записи мимо службы", "--apply"], w.env, w.mez)
        n1 = rowq(w.db, f"SELECT count(*) FROM {table}")[0]
        a1 = rowq(w.db, "SELECT count(*) FROM audit_log")[0]
        results.append((table, rc == 0 and n1 == n0 - 1 and a1 == a0 + 1, f"код {rc}, строк {n0}→{n1}, audit_log {a0}→{a1}"
                        + ("" if rc == 0 else f"; вывод: {out.strip()[-200:]}"), out))
        rec.notes["remove-rows " + table] = out
    rec.case("⑱", "remove-rows.py при включённом отказе: снятие строки из rules и из owner_words проходит, след в audit_log есть",
             all(g for _, g, _, _ in results), "; ".join(f"{t}: {'ок' if g else 'ПЛОХО'} ({d})" for t, g, d, _ in results))


def case19(w, rec, tmp):
    """⑲ fix-relative-invocations.py --apply при включённом отказе: тело правила с относительным вызовом переписано."""
    body = "вызов .mezosync/scripts/set-rule.py внутри текста"
    ok, why = writer_world(w, tmp, [("INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-rel-probe', ?, 'coord')", (body,))])
    if not ok:
        rec.case("⑲", "fix-relative-invocations.py при включённом отказе", False, f"отказ не включился: {why}")
        return
    tool = getattr(w, "fixrel", None) or PACK / "vnext" / "prototype" / "fix-relative-invocations.py"
    rc, out = run([tool, "--db", w.db, "--prefix", "C:/стенд-префикс", "--apply", "--i-know-its-live"], w.env, w.mez)
    new = rowq(w.db, "SELECT body FROM rules WHERE rule_key='zz-rel-probe'")
    rec.notes["fix-relative"] = out
    rec.case("⑲", "fix-relative-invocations.py --apply при включённом отказе: тело правила с относительным вызовом переписано",
             rc == 0 and new is not None and "C:/стенд-префикс/.mezosync/scripts/set-rule.py" in new[0],
             f"код {rc}, тело {'переписано' if new and 'C:/стенд-префикс/' in new[0] else 'НЕ переписано'}"
             + ("" if rc == 0 else f"; вывод: {out.strip()[-200:]}"))


def case20(w, rec, tmp):
    """⑳ шаг доставки правил (--fill-undecided) при включённом отказе: пустое поле у правила из пакетов проставлено."""
    ok, why = writer_world(w, tmp, [("UPDATE rules SET skill_delivery=NULL WHERE rule_key = (SELECT rule_key FROM rules "
                                     "WHERE status='active' AND skill_delivery='yes' ORDER BY rule_key LIMIT 1)", ())])
    if not ok:
        rec.case("⑳", "шаг доставки правил при включённом отказе", False, f"отказ не включился: {why}")
        return
    empty0 = rowq(w.db, "SELECT count(*) FROM rules WHERE status='active' AND skill_delivery IS NULL")[0]
    rc, out = run([w.py("migrations") / "20260904-rule-skill-delivery.py", "--db", w.db, "--fill-undecided"], w.env, w.mez)
    empty1 = rowq(w.db, "SELECT count(*) FROM rules WHERE status='active' AND skill_delivery IS NULL")[0]
    rec.notes["skill-delivery"] = out
    rec.case("⑳", "шаг доставки правил (--fill-undecided) при включённом отказе: пустое поле правила из пакетов проставлено",
             rc == 0 and "проставлено yes: 1 из 1" in out and empty1 == empty0 - 1,
             f"код {rc}, «проставлено yes: 1 из 1» {'есть' if 'проставлено yes: 1 из 1' in out else 'НЕТ'}, пустых полей {empty0}→{empty1}"
             + ("" if rc == 0 else f"; вывод: {out.strip()[-200:]}"))


STEP_FAKE = r'''# -*- coding: utf-8 -*-
import re, sqlite3, sys
sys.path.insert(0, sys.argv[1])
import mezo_wall, schema_journal
db, mode, table = sys.argv[2:5]
conn = sqlite3.connect(db, isolation_level=None)
conn.execute("PRAGMA legacy_alter_table=ON")          # иначе RENAME спотыкается о представление messages_all
conn.execute("BEGIN")
sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()[0]
if mode == "nocheck":
    sql, n = re.subn(r"\s*CHECK\s*\(\s*status\s+IN\s*\([^)]*\)\s*\)", "", sql, count=1, flags=re.I)
    assert n == 1, "CHECK не вырезался"
kept = mezo_wall.guard_triggers_of(conn, table)          # тексты триггеров берутся ДО удаления таблицы
conn.execute(re.sub(rf"CREATE TABLE\s+\"?{table}\"?", f"CREATE TABLE {table}_new", sql, count=1, flags=re.I))
conn.execute(f"INSERT INTO {table}_new SELECT * FROM {table}")
conn.execute(f"DROP TABLE {table}")
conn.execute(f"ALTER TABLE {table}_new RENAME TO {table}")
if mode in ("good", "nocheck"):
    for text in kept:
        conn.execute(text)
try:
    schema_journal.record_step(conn, "zz-fake-step", "шаг-подделка приёмки")
except RuntimeError as e:
    conn.execute("ROLLBACK")
    print("RAISED: " + str(e))
    sys.exit(3)
conn.execute("COMMIT")
print("RECORDED")
'''


def case21(w, rec, tmp):
    """㉑ состояние отказа после шага схемы: шаг, пересобравший таблицу без триггеров (rules, затем messages), получает отказ record_step,
    откат возвращает таблицу и триггеры прежними; шаг, вернувший триггеры сам (mezo_wall.guard_triggers_of), проходит; шаг, потерявший
    CHECK статуса, получает отказ."""
    drv = tmp / "step-fake-21.py"
    drv.write_text(STEP_FAKE, encoding="utf-8")
    w.restore("on")
    before_master, before_print = master(w.db), prints(w.db)

    def untouched():
        return master(w.db) == before_master and prints(w.db) == before_print and len(triggers(w.db)) == TOTAL

    def step(mode, table):
        return run([drv, str(w.scripts), str(w.db), mode, table], w.env, w.mez)

    rc_bad, out_bad = step("bad", "rules")
    same = untouched()
    rc_msg, out_msg = step("bad", "messages")
    same_msg, named = untouched(), all(f"gordi_wall_guard_messages_{e}" in out_msg for e in ("insert", "update", "delete"))
    rc_chk, out_chk = step("nocheck", "rules")
    same_chk = untouched()
    rc_ok, out_ok = step("good", "rules")
    rc_ok2, out_ok2 = step("good", "messages")
    after_ok = len(triggers(w.db))
    st = w.state()[0]
    rec.notes["fake-bad"] = out_bad
    rec.case("㉑", "record_step спрашивает состояние отказа: шаг, потерявший триггеры таблицы (rules, messages), — отказ с их именами и полный откат; "
                   "шаг, вернувший триггеры, проходит; шаг, потерявший CHECK статуса, — отказ",
             rc_bad == 3 and "ПОВРЕЖДЁННЫМ" in out_bad and same and rc_msg == 3 and "ПОВРЕЖДЁННЫМ" in out_msg and named and same_msg
             and rc_chk == 3 and "CHECK" in out_chk and same_chk
             and rc_ok == 0 and "RECORDED" in out_ok and rc_ok2 == 0 and "RECORDED" in out_ok2 and after_ok == TOTAL and st == "on",
             f"rules без триггеров: код {rc_bad} (ждём 3), слова «ПОВРЕЖДЁННЫМ» {'есть' if 'ПОВРЕЖДЁННЫМ' in out_bad else 'НЕТ'}, после отката база "
             f"{'прежняя' if same else 'ИЗМЕНИЛАСЬ'}; messages без триггеров: код {rc_msg}, имена трёх триггеров {'есть' if named else 'НЕТ'}, база "
             f"{'прежняя' if same_msg else 'ИЗМЕНИЛАСЬ'}; шаг без CHECK: код {rc_chk}, слово CHECK {'есть' if 'CHECK' in out_chk else 'НЕТ'}, база "
             f"{'прежняя' if same_chk else 'ИЗМЕНИЛАСЬ'}; шаг, вернувший триггеры: коды {rc_ok} и {rc_ok2} (ждём 0), триггеров {after_ok}, состояние {st}"
             + ("" if rc_ok2 == 0 else f"; вывод: {out_ok2.strip()[-200:]}"))


def case22(w, rec, tmp, pack, tool=None):
    """㉒ gen-schema.py: база стенда с включённым отказом — в собранном тексте схемы нет «gordi_wall_guard_», остальные триггеры на месте,
    исключение названо строкой. Файлы schema/ рабочего дерева не переписываются: вывод — в каталог стенда."""
    w.restore("on")
    out_dir = tmp / f"schema-22-{abs(hash(str(tool)))}"
    out_dir.mkdir(parents=True, exist_ok=True)
    tool = tool or (pack / "vnext" / "tools" / "gen-schema.py")
    rc, out = run([tool, "--db", w.db, "--out-dir", out_dir], w.env, w.mez)
    files = list(out_dir.glob("mezosync_*.sql"))
    text = files[0].read_text(encoding="utf-8") if files else ""
    con = sqlite3.connect(f"file:{w.db}?mode=ro", uri=True)
    try:
        others = con.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger' AND name NOT GLOB 'gordi_wall_guard_*'").fetchone()[0]
    finally:
        con.close()
    in_text = len(re.findall(r"^CREATE TRIGGER ", text, re.M))
    rec.notes["gen-schema"] = out
    rec.case("㉒", "gen-schema.py: при включённом отказе в тексте схемы нет «gordi_wall_guard_», прочие триггеры на месте, исключение названо строкой",
             rc == 0 and len(files) == 1 and "gordi_wall_guard_" not in text and in_text == others and others >= 1 and "исключены триггеры отказа" in out,
             f"код {rc}; файлов схемы {len(files)}; «gordi_wall_guard_» в тексте {'ЕСТЬ' if 'gordi_wall_guard_' in text else 'нет'}; прочих триггеров в базе {others}, "
             f"в тексте {in_text}; строка об исключении {'есть' if 'исключены триггеры отказа' in out else 'НЕТ'}"
             + ("" if rc == 0 else f"; вывод: {out.strip()[-200:]}"))


def case23(w, rec, tmp):
    """㉓ резервная копия backup-db.py: база с включённым отказом — копия снимается, проверка разворотом проходит, в развёрнутой базе отказ включён
    и текст каждого триггера верный."""
    w.restore("on")
    dump = tmp / "bk-23" / "mezosync.dump.sql"
    dump.parent.mkdir(parents=True, exist_ok=True)
    rc, out = run([w.py("backup-db.py"), "--db", w.db, "--out", dump, "--apply"], w.env, w.mez)
    restored = tmp / "bk-23" / "restored.db"
    if restored.exists():
        restored.unlink()
    state, n_rules = None, None
    if dump.is_file():
        con = sqlite3.connect(restored)
        try:
            con.executescript(dump.read_text(encoding="utf-8"))
            state = w.wall().guard_state(con)[0]
            n_rules = con.execute("SELECT count(*) FROM rules").fetchone()[0]
        finally:
            con.close()
    rec.case("㉓", "backup-db.py: база с включённым отказом — копия снимается, проверка разворотом проходит, в развёрнутой базе отказ включён",
             rc == 0 and "копия разворачивается" in out and state == "on" and n_rules == fingerprint(w.db, "rules")[0],
             f"код {rc}; «копия разворачивается» {'есть' if 'копия разворачивается' in out else 'НЕТ'}; в развёрнутой копии состояние {state}, "
             f"правил {n_rules}" + ("" if rc == 0 else f"; вывод: {out.strip()[-200:]}"))


def case24(w, rec, tmp):
    """㉔ share-rules.py: перенос по умолчанию — каталог с командами set-rule.py получателя, применяется у получателя с включённым отказом,
    правило появляется; --invited к базе с включённым отказом — отказ словами, строк не прибавилось, код не 0, в базе соседа ничего;
    при двух правилах (первое ляжет в транзакцию, второе откажет) — тоже ничего; контроль: --invited к соседу без отказа пишет."""
    w.restore("off")
    # донор: новое правило zz-share-new (появится) и новая редакция существующего (обновится)
    con = sqlite3.connect(w.db)
    try:
        key = con.execute("SELECT rule_key FROM rules WHERE status='active' ORDER BY rule_key LIMIT 1").fetchone()[0]
        con.execute("INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-share-new', 'тело нового правила для переноса', 'coord')")
        con.execute("INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-share-new2', 'второе новое правило', 'coord')")
        con.execute("UPDATE rules SET body = body || ' — правка донора' WHERE rule_key = ?", (key,))
        con.commit()
    finally:
        con.close()
    neighbours = {}
    for label in ("guard", "partial", "plain"):
        n = clone(w, tmp / f"c24-{label}")
        for rk in ("zz-share-new", "zz-share-new2"):          # у соседа новых правил ещё нет
            raw(n.db, "DELETE FROM rules WHERE rule_key = ?", (rk,))
        con = sqlite3.connect(n.db)
        try:
            con.execute("DELETE FROM cross_links")
            con.commit()
        finally:
            con.close()
        neighbours[label] = n
    for label, n in neighbours.items():
        con = sqlite3.connect(w.db)
        try:
            con.execute("DELETE FROM cross_links WHERE target_group = ?", (f"sosed-{label}",))
            con.execute("INSERT INTO cross_links (source_group, target_group, target_db_path) VALUES ('ci', ?, ?)",
                        (f"sosed-{label}", str(n.db)))
            con.commit()
        finally:
            con.close()
    rc_en, out_en = neighbours["guard"].step()                 # у соседа-1 отказ включён целиком
    # соседу-2 оставляем один триггер UPDATE: первая запись (новое правило) пройдёт, вторая (обновление) откажет
    # сперва отказ включается шагом (клон взят из состояния «off»: снимать было бы нечего), потом снимаются два триггера;
    # число триггеров до и после проверяется, чтобы пустая подготовка не прошла молча
    rc_pen, _out_pen = neighbours["partial"].step()
    n_before = len(triggers(neighbours["partial"].db))
    for t in ("gordi_wall_guard_rules_insert", "gordi_wall_guard_rules_delete"):
        res_drop = raw(neighbours["partial"].db, f"DROP TRIGGER {t}")
        if res_drop[0] != "ok":
            rec.case("㉔", "share-rules.py", False, f"подготовка соседа-2: снять {t} не вышло: {res_drop[1]}")
            return
    n_after = len(triggers(neighbours["partial"].db))
    if not (rc_pen == 0 and n_before == TOTAL and n_after == TOTAL - 2):
        rec.case("㉔", "share-rules.py", False, f"подготовка соседа-2 не сошлась: код включения {rc_pen}, триггеров до {n_before} "
                                              f"(ждём {TOTAL}), после {n_after} (ждём {TOTAL - 2})")
        return
    snap_partial = prints(neighbours["partial"].db)
    share = lambda *a: run([w.py("share-rules.py"), "--db", w.db, *a], w.env, w.mez)

    # A. перенос по умолчанию — каталог, применяется у соседа-1 (отказ включён) его set-rule.py
    out_dir = tmp / "share-out-24"
    rc_a, out_a = share("--to", "sosed-guard", "--keys", f"zz-share-new,{key}", "--apply", "--out", out_dir)
    apply_txt = out_dir / "APPLY.txt"
    cmds = [ln for ln in apply_txt.read_text(encoding="utf-8").splitlines() if ln.startswith("python ")] if apply_txt.is_file() else []
    # SQL в переносе: файлов *.sql нет и в командах APPLY.txt нет «INSERT INTO rules» (шапка APPLY.txt говорит про sqlite3 словами — не в счёт)
    no_sql = (out_dir.is_dir() and not list(out_dir.glob("*.sql")) and apply_txt.is_file()
              and "INSERT INTO rules" not in apply_txt.read_text(encoding="utf-8"))
    applied = []
    for line in cmds:
        parts = [t.strip('"') for t in shlex.split(line.replace("<РОЛЬ>", "COORD"), posix=False)]
        parts[0] = sys.executable
        rc_c, out_c = run(parts[1:], neighbours["guard"].env, neighbours["guard"].mez)
        applied.append((rc_c, out_c))
    got_new = rowq(neighbours["guard"].db, "SELECT body FROM rules WHERE rule_key='zz-share-new'")
    got_old = rowq(neighbours["guard"].db, f"SELECT body FROM rules WHERE rule_key = ?", (key,))
    ok_a = (rc_a == 0 and len(cmds) == 2 and no_sql and all(rc == 0 for rc, _ in applied) and got_new is not None
            and got_new[0].startswith("📦 ПЕРЕНЕСЕНО") and got_old is not None and "правка донора" in got_old[0])
    rec.notes["share A"] = out_a + "\n".join(o for _, o in applied)

    snap_guard = prints(neighbours["guard"].db)          # после применения переноса: от этого состояния «ничего не изменилось»
    # B. --invited к соседу-1: отказ словами, ничего не изменилось
    rc_b, out_b = share("--to", "sosed-guard", "--keys", "zz-share-new2", "--apply", "--invited", "проба приёмки")
    ok_b = (rc_b != 0 and "включён отказ записи мимо службы" in out_b and "Traceback" not in out_b
            and prints(neighbours["guard"].db) == snap_guard
            and rowq(neighbours["guard"].db, "SELECT count(*) FROM rules WHERE rule_key='zz-share-new2'")[0] == 0)
    # C. два правила: первое (новое) ляжет, второе (обновление) откажет — у соседа-2 не остаётся ничего
    rc_c2, out_c2 = share("--to", "sosed-partial", "--keys", f"zz-share-new2,{key}", "--apply", "--invited", "проба приёмки")
    ok_c = (rc_c2 != 0 and "Traceback" not in out_c2 and prints(neighbours["partial"].db) == snap_partial
            and rowq(neighbours["partial"].db, "SELECT count(*) FROM rules WHERE rule_key='zz-share-new2'")[0] == 0)
    # D. контроль: сосед без отказа — прямая запись по просьбе проходит
    rc_d, out_d = share("--to", "sosed-plain", "--keys", "zz-share-new2", "--apply", "--invited", "проба приёмки")
    ok_d = rc_d == 0 and rowq(neighbours["plain"].db, "SELECT count(*) FROM rules WHERE rule_key='zz-share-new2'")[0] == 1
    rec.case("㉔", "share-rules.py: перенос по умолчанию применяется у получателя с отказом через его set-rule.py; --invited к базе с отказом — отказ "
                   "словами и ничего не записано (в том числе при двух правилах); сосед без отказа — запись проходит",
             rc_en == 0 and ok_a and ok_b and ok_c and ok_d,
             f"отказ у соседа включён: код {rc_en}; перенос: код {rc_a}, команд в APPLY.txt {len(cmds)} (ждём 2), SQL в каталоге "
             f"{'нет' if no_sql else 'ЕСТЬ'}, применено кодами {[c for c, _ in applied]}, новое правило {'появилось' if got_new else 'НЕТ'}, "
             f"редакция {'принята' if got_old and 'правка донора' in got_old[0] else 'НЕТ'}; --invited к соседу с отказом: код {rc_b}, слова "
             f"{'есть' if 'включён отказ записи мимо службы' in out_b else 'НЕТ'}, ничего не записано: {ok_b}; два правила: код {rc_c2}, у соседа ничего: {ok_c}; "
             f"контроль без отказа: код {rc_d}, правило записано: {ok_d}")


# Таблицы под отказом, в которые пишет служба (в messages_archive и messages_history пишут только программы из перечня), кроме
# двух, которые судит ④.
CLIENT_TABLES = tuple(t for t in GUARD_TABLES if t not in ("rules", "owner_words", "messages_archive", "messages_history"))
MEMORY_TEXT = "# state\n\n## Первое дело\n\nтекст первого дела\n\n## Второе дело\n\nтекст второго дела\n"


def put_tools(w, pack, *names):
    """Программы из vnext/prototype — рядом со скриптами контура (так их кладёт второй каталог установки); что уже лежит, не трогается."""
    for name in names:
        if not w.py(name).is_file():
            shutil.copyfile(pack / "vnext" / "prototype" / name, w.py(name))


def case25(w, rec, tmp, pack, swap=None):
    """㉕ законные пути остальных таблиц: команды-клиенты службы пишут при включённом отказе. Судится не вывод, а строки: у каждой
    таблицы, в которую пишет служба, снимок до и после обязан различаться. swap — как у ④: действие между включением и записями."""
    title = "законные команды пишут при включённом отказе: карточки, проверки карточек, наборы задач, записки, память, права"
    versions = [("INSERT INTO phoenix_history (role, section, body, body_chars, saved_at, actor, reason) VALUES ('CORE', 'state', ?, ?, ?, 'CORE', 'save')",
                 (f"прежняя версия {n}", len(f"прежняя версия {n}"), f"2026-10-{n:02d} 09:00:00")) for n in range(1, 13)]
    ready, why = writer_world(w, tmp, versions)          # двенадцать версий: одно сохранение уносит лишние в архив истории
    if not ready:
        rec.case("㉕", title, False, f"отказ не включился: {why}")
        return
    if swap is not None:
        swap()
    put_tools(w, pack, "memory-archive.py", "memory-records.py")
    text = tmp / "memory-25.md"
    text.write_text(MEMORY_TEXT, encoding="utf-8", newline="\n")
    done_when = tmp / "done-when-25.md"
    done_when.write_text("карточка пробы видна в списке\n", encoding="utf-8", newline="\n")
    before = prints(w.db)
    failed, said = [], []

    def call(name, *args, **extra):
        rc, out = run([w.py(name), "--db", w.db, *args], dict(w.env, **extra), w.mez)
        said.append(out)
        if rc != 0:
            failed.append(f"{name} {args[0]}: код {rc} «{out.strip()[-160:]}»")

    def newest(table):
        return rowq(w.db, f"SELECT max(id) FROM {table}")[0]

    call("backlog.py", "add", "--role", "CORE", "--actor", "COORD", "--title", "проба законной записи", "--body", "тело пробы",
         "--done-when-file", done_when)
    card = newest("backlog")
    call("backlog.py", "comment", card, "--actor", "CORE", "--body", "пометка пробы")
    call("set-registry.py", "test", "--backlog-id", card, "--title", "проба", "--method", "запрос", "--actor", "COORD", "--apply")
    call("track.py", "open", "--id", "TRACK-PROBE", "--title", "Набор пробы", "--actor", "COORD")
    call("track.py", "verdict", "--id", "TRACK-PROBE", "--role", "CORE", "--kind", "process", "--verdict", "чисто")
    call("write-message.py", "--role", "COORD", "--to", "CORE", "--body", "вопрос пробы")
    question = newest("messages")
    call("write-message.py", "--role", "CORE", "--to", "COORD", "--reply-to", question, "--task", card, "--body", "ответ пробы")
    call("broadcast.py", "--role", "COORD", "--body", "объявление пробы")
    call("save-phoenix.py", "--role", "CORE", "--section", "state", "--file", text, "--actor", "CORE", "--allow-shrink")
    call("memory-archive.py", "--role", "CORE", "--section", "state", "--move", 2, MEZO_ROLE="CORE")
    record = rowq(w.db, "SELECT max(id) FROM phoenix_records WHERE role='CORE' AND section='state'")[0]
    call("memory-records.py", "--role", "CORE", "--section", "state", "--revoke", record, "--why", "проба", MEZO_ROLE="CORE")
    call("role-rights.py", "grant", "--role", "CORE", "--right", "проба", "--kind", "once", "--scope", "проба", "--authorized-by", "owner",
         "--granted-at", "2026-12-03 10:00 UTC", "--source-ref", "чат COORD 2026-12-03 10:00 UTC")
    moved = changed(before, prints(w.db))
    silent = [t for t in CLIENT_TABLES if t not in moved]
    rec.notes["㉕"] = "\n".join(said)
    rec.case("㉕", title, not failed and not silent and len(triggers(w.db)) == TOTAL,
             f"вызовов {len(said)}, с кодом не 0: {failed or 'нет'}; строки изменились в таблицах {len(CLIENT_TABLES) - len(silent)} из "
             f"{len(CLIENT_TABLES)}, без записи остались: {silent or 'нет'}")


# Кому что можно писать мимо службы. Переписано рукой, а не взято из mezo_wall.SANCTIONED_WRITERS: право, расширенное там, проваливает ㉖.
WRITER_RIGHTS = {
    "20260904-rule-skill-delivery.py": {"rules"},
    "check-errors.py": {"messages"},
    "clean-words.py": {"messages", "messages_archive", "messages_history", "backlog", "backlog_events"},
    "fix-relative-invocations.py": {"rules", "phoenix"},
    "memory-history-fold.py": {"phoenix_history", "phoenix_history_archive"},
    "messages-fold.py": {"messages", "messages_archive"},
    "remove-rows.py": set(GUARD_TABLES),
}


def open_to(w, name):
    """Таблицы под отказом, в которые пускает соединение, зарегистрированное файлом с этим именем. Вставка пустой строки: отказ
    приходит раньше проверок полей, поэтому любая другая ошибка (NOT NULL) значит «пустил». Записанное откатывается."""
    con = sqlite3.connect(w.db)
    try:
        exec(compile("wall.register_writer(con)", name, "exec"), {"wall": w.wall(), "con": con})
        out = set()
        for table in GUARD_TABLES:
            try:
                con.execute(f"INSERT INTO {table} DEFAULT VALUES")
            except sqlite3.Error as e:
                if "мимо службы запрещена" in str(e) or FN in str(e):
                    continue
            out.add(table)
        con.rollback()
        return out
    finally:
        con.close()


def case26(w, rec, tmp, pack):
    """㉖ писатели мимо службы: каждому открыты только его таблицы, и сами программы при включённом отказе работают."""
    title = "писателям из перечня открыты только их таблицы; check-errors.py, messages-fold.py и memory-history-fold.py при отказе пишут"
    old = "datetime('now','-30 days')"
    rows = [(f"INSERT INTO messages (id, writer_role, timestamp, body_md, tags) VALUES (900, 'COORD', {old}, 'давняя записка', '[]')", ()),
            (f"INSERT INTO messages (id, writer_role, timestamp, body_md, tags) VALUES (901, 'COORD', {old}, 'сбой записи', '[\"DWERR\"]')", ()),
            ("UPDATE read_cursors SET last_read_id = 999", ())]
    rows += [("INSERT INTO phoenix_history (role, section, body, body_chars, saved_at, actor, reason) "
              "VALUES ('CORE', 'plan', ?, 8, datetime('now', ?), 'CORE', 'save')", (f"версия {n}", f"-{40 - n} days")) for n in (1, 2, 3)]
    ready, why = writer_world(w, tmp, rows)
    if not ready:
        rec.case("㉖", title, False, f"отказ не включился: {why}")
        return
    named = set(w.wall().SANCTIONED_WRITERS)
    wrong = [f"{name}: открыто {sorted(got)}, ждали {sorted(want)}" for name, want in WRITER_RIGHTS.items()
             if (got := open_to(w, name) if name in named else set()) != want]
    if named != set(WRITER_RIGHTS):
        wrong.append(f"в перечне {sorted(named ^ set(WRITER_RIGHTS))} — не как в приёмке")
    put_tools(w, pack, "memory-history-fold.py")
    runs, said = [], []

    def call(name, *args, tables, **extra):
        before = prints(w.db)
        rc, out = run([w.py(name), "--db", w.db, *args], dict(w.env, **extra), w.mez)
        moved = changed(before, prints(w.db))
        said.append(out)
        runs.append((f"{name} {args[0]}: код {rc}, строки изменились в {', '.join(moved) or 'НИ В ОДНОЙ'}"
                     + ("" if rc == 0 else f" «{out.strip()[-160:]}»"), rc == 0 and moved == list(tables)))

    call("check-errors.py", "--resolve", 901, tables=("messages",))
    call("messages-fold.py", "--role", "COORD", "--apply", tables=("messages", "messages_archive"))
    call("memory-history-fold.py", "--role", "CORE", tables=("phoenix_history", "phoenix_history_archive"), MEZO_ROLE="CORE")
    rec.notes["㉖"] = "\n".join(said)
    rec.case("㉖", title, not wrong and all(good for _, good in runs),
             f"права по таблицам у {len(WRITER_RIGHTS)} файлов: {wrong or 'как ждали'}; " + "; ".join(words for words, _ in runs))


def case27(w, rec, tmp, pack):
    """㉗ прежний набор (отказ только на rules и owner_words, функция без аргумента): он назван прежним, а не повреждённым, служба и писатели
    из перечня в него пишут, шаг включения заменяет его полным."""
    w.restore("off")
    env = owner_world(w, tmp)
    con = sqlite3.connect(w.db)
    try:
        for sql in w.wall().guard_expected(previous=True).values():
            con.execute(sql)
        con.commit()
    finally:
        con.close()
    st, found, _words = w.state()
    rc_gw, out_gw = run([w.py("guard-wall.py"), "--db", w.db], w.env, w.mez)
    loud = "прежним набором" in out_gw and "Защитить все" in out_gw and STEP in out_gw
    service, why = contour_info_field(w, tmp, pack, "write_guard")
    told = service is not None and "прежним набором" in service and "6 из 57" in service
    refused = raw(w.db, "INSERT INTO rules (rule_key, body, locked_by) VALUES ('zz-27', 'x', 'coord')")
    passes = raw(w.db, "INSERT INTO messages (writer_role, body_md) VALUES ('CORE', 'прямая запись при прежнем наборе')")
    rc_sr, out_sr = run([w.py("set-rule.py"), "--db", w.db, "--key", "zz-guard-27", "--body", "тело при прежнем наборе", "--locked-by", "coord",
                         "--actor", "COORD", "--basis", "приёмка отказа записи мимо службы", "--authorized-by", "приёмка", "--source-ref",
                         "bite-wall-guard", "--expiry-kind", "forever", "--apply"], env, w.mez)
    rc_st, out_st = run([stub(w, tmp, "remove-rows.py", "ok27"), "двадцать семь"], w.env, w.mez)
    rc_up, out_up = w.step()
    st_up, found_up, _ = w.state()
    rec.case("㉗", "прежний набор из шести триггеров: guard-wall.py — код 0 и команда «Защитить все», служба зовёт его прежним; set-rule.py и писатель "
                   "из перечня пишут; шаг включения заменяет его полным",
             st == "previous" and len(found) == 6 and rc_gw == 0 and loud and told and refused[0] == "err" and passes[0] == "ok"
             and rc_sr == 0 and rc_st == 0 and "ЗАПИСАНО" in out_st and rc_up == 0 and st_up == "on" and len(found_up) == TOTAL,
             f"состояние {st}, триггеров {len(found)}; guard-wall.py: код {rc_gw}, громкая строка {'есть' if loud else 'НЕТ'}; служба: «{service or why}»; "
             f"прямая запись в rules: {refused[0]} (ждём err), в messages: {passes[0]} (ждём ok); set-rule.py: код {rc_sr}"
             + ("" if rc_sr == 0 else f" «{out_sr.strip()[-160:]}»") + f"; писатель из перечня: код {rc_st}; шаг: код {rc_up}, состояние {st_up}, "
             f"триггеров {len(found_up)}" + ("" if rc_up == 0 else f" «{out_up.strip()[-160:]}»"))


def case28(w, rec):
    """㉘ каждая таблица базы названа ровно в одном перечне: под отказом или вне его с причиной. Новая таблица, о которой не решили,
    проваливает этот случай, а не остаётся без защиты молча."""
    wall = w.wall()
    con = sqlite3.connect(f"file:{w.db}?mode=ro", uri=True)
    try:
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT GLOB 'sqlite_*'")}
    finally:
        con.close()
    under, outside = set(wall.GUARD_TABLES), set(wall.GUARD_FREE_TABLES)
    both, nowhere, absent = sorted(under & outside), sorted(names - under - outside), sorted(under - names)
    unexplained = sorted(t for t, why in wall.GUARD_FREE_TABLES.items() if not why.strip())
    rec.case("㉘", "каждая таблица базы названа ровно в одном перечне: под отказом либо вне его с причиной",
             not both and not nowhere and not absent and not unexplained and len(under) * 3 == TOTAL,
             f"таблиц в базе {len(names)}: под отказом {len(under)}, вне его {len(outside)}; в обоих перечнях: {both or 'нет'}; ни в одном: "
             f"{nowhere or 'нет'}; под отказом, но в базе нет: {absent or 'нет'}; без причины: {unexplained or 'нет'}")


# ─────────────────────────────── нарочные поломки ───────────────────────────────

def run_break(name, designated, controls, tmp, base, pack_world, edit, runner_cases, fresh=None, words=None):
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
    if words is not None:           # поломка обязана провалиться именно этими словами, а не по постороннему поводу
        said = any(words in text for text in rec.notes.values())
        caught = caught and said
        print(f"   слова «{words}» в выводе провалившегося случая: {'есть' if said else 'НЕТ'}")
    held = [c for c in controls if rec.results.get(c) is True]
    extra = [f for f in failed if f not in designated]
    CAUGHT.append((name, caught, True))
    print(f"{'✅' if caught else '🔴'} {name} ЛОВИТСЯ СВОИМИ СЛУЧАЯМИ {'+'.join(designated)}")
    print(f"   провалились: {failed or 'ни один'} (ждали {designated}); контрольные случаи, оставшиеся целыми: {held or 'нет'}; "
          f"провалы-следствия: {extra or 'нет'}")


def copy_service_sources(wall, dest):
    """Копия исходников службы для нарочной поломки. Перечень файлов берётся у самой службы (mezo_wall._sources) —
    тот же, что входит в отпечаток и в её сборку, — а не составляется здесь. Свой перечень (*.cs и GordiWall.csproj)
    однажды разошёлся с ним: в сборку вошло объявление процесса app.manifest, копия без него не собиралась, и обе
    поломки на исходниках (П6, П11) отвечали провалом не по своему предмету."""
    (dest / "GordiWall").mkdir(parents=True)
    for p in wall._sources(PACK / "vnext" / "service"):
        shutil.copyfile(p, dest / "GordiWall" / p.name)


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
    copy_service_sources(wall, src)
    # контроль: нетронутая копия исходников устанавливается (иначе отказ ниже ничего не доказывает)
    try:
        wall.install(src, tmp / "p6" / "wall-ok", log=lambda s: None)
        control = True
    except wall.WallError as e:
        control = False
        control_why = str(e)[:200]
    bad = edit_copy(src / "GordiWall" / "Sqlite.cs", "RegisterIntFunction(WritesOnlyFunctionName, () => 1, FlagUtf8 | FlagInnocuous, argCount);",
                    "RegisterIntFunction(WritesOnlyFunctionName, () => 1, FlagUtf8, argCount);")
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


def break_p22(tmp, pack, env):
    """П22: в копии пакета шаг 7ж init-group.py пропущен (условие заменено ложным): контур собирается, отказ «не включён»;
    случай ⑯ на этой сборке обязан провалиться."""
    global FAILED
    bad_pack = tmp / "pack-p22"
    shutil.copytree(pack, bad_pack)
    bad = edit_copy(bad_pack / "scripts" / "init-group.py", "if wall_step.is_file() and wall_installed:", "if False:")
    if bad:
        CAUGHT.append(("П22", False, False))
        FAILED += 1
        print(f"🔴 П22 поломка не применилась: {bad}")
        return
    rc, out, mez = build_contour(bad_pack, tmp / "c-p22", env, keep=True)
    if rc != 0:
        CAUGHT.append(("П22", False, False))
        FAILED += 1
        print(f"🔴 П22 контур с пропущенным шагом 7ж не собрался (код {rc}): {out.strip()[-200:]}")
        return
    # судим тем же признаком, что случай ⑯ (его первая половина); сам case16 второй раз не зовём: он строит ещё и копию
    # пакета с отказавшим шагом в том же каталоге — повторный вызов упал бы на уже существующей копии, а не на предмете
    caught = not fresh_build_ok(FRESH[str(mez)])
    CAUGHT.append(("П22", caught, True))
    print(f"{'✅' if caught else '🔴'} П22 ЛОВИТСЯ СЛУЧАЕМ ⑯ (шаг 7ж пропущен: отказ после сборки «{FRESH[str(mez)][0]}», ждали «on»)")


def break_p11(tmp, base, pack):
    """П11: в копии исходников службы убрана регистрация функции у тела set-rule и у общего соединения карточек, записок и памяти; копия
    собирается и ставится в каталог wall клона контура ПОСЛЕ включения отказа исправной службой; запись set-rule.py обязана отказать
    «no such function» → ④, а записи остальных таблиц — тем же → ㉕."""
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
    copy_service_sources(wall, src)
    bad = (edit_copy(src / "GordiWall" / "SetRuleBody.cs", "if (a.Apply) conn.RegisterWritesOnlyFunction();", "")
           or edit_copy(src / "GordiWall" / "CardsCommon.cs", "if (writes) opened.RegisterWritesOnlyFunction();", ""))
    if bad:
        CAUGHT.append(("П11", False, False))
        FAILED += 1
        print(f"🔴 П11 поломка не применилась: {bad}")
        return
    w = clone(base, tmp / "break-П11")
    w.snaps["pristine"] = base.snaps["pristine"]
    w.restore("pristine")
    state = {"built": None}
    current = w.mez / "wall" / "current.txt"
    sound = current.read_bytes()       # имя исправной сборки: ею отказ включают перед ④ и ㉕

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
    broken = current.read_bytes()
    current.write_bytes(sound)
    case25(w, rec, tmp, pack, swap=lambda: current.write_bytes(broken))
    rest = rec.notes.get("㉕", "")
    caught = rec.results.get("④") is False and NO_FN in out and rec.results.get("㉕") is False and NO_FN in rest
    CAUGHT.append(("П11", caught, True))
    print(f"{'✅' if caught else '🔴'} П11 ЛОВИТСЯ СЛУЧАЯМИ ④+㉕ (служба без регистрации функции в set-rule, карточках, записках и памяти)")
    print(f"   ④ провалился: {rec.results.get('④') is False}; в выводе set-rule «{NO_FN}»: {'есть' if NO_FN in out else 'НЕТ'}; "
          f"㉕ провалился: {rec.results.get('㉕') is False}, те же слова: {'есть' if NO_FN in rest else 'НЕТ'}; "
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
        case16(rec, tmp, pack, env, FRESH[str(mez)])
        case17(w, rec, tmp)
        case18(w, rec, tmp)
        case19(w, rec, tmp)
        case20(w, rec, tmp)
        case21(w, rec, tmp)
        case22(w, rec, tmp, pack)
        case23(w, rec, tmp)
        case24(w, rec, tmp)
        case25(w, rec, tmp, pack)
        case26(w, rec, tmp, pack)
        case27(w, rec, tmp, pack)
        case28(w, rec)

        # ── нарочные поломки (каждая на своей копии контура)
        def setup(w2, rec2):
            case1(w2, rec2)
            case2(w2, rec2)

        def p1(w2):
            return edit_copy(w2.scripts / "mezo_wall.py", " WHERE {GUARD_FUNCTION}({argument}) IS NOT 1; END\")", "; END\")")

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
            return edit_copy(w2.scripts / "mezo_wall.py", "have[n] != _norm_sql(want[n])]", "False]")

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

        def p14(w2):
            return edit_copy(w2.scripts / "mezo_stand.py", '    _say(f"ℹ️ {what}: триггеров отказа', '    (lambda *_: None)(f"ℹ️ {what}: триггеров отказа')

        def p14_run(w2, r):
            setup(w2, r)
            case17(w2, r, tmp)

        def p15(w2):
            return edit_copy(w2.scripts / "mezo_stand.py", "    if not _is_stand_path(db):", "    if False:")

        def p16(w2):
            return edit_copy(w2.scripts / "remove-rows.py", "            mezo_wall.register_writer(conn)", "            pass")

        def p16_run(w2, r):
            setup(w2, r)
            case18(w2, r, tmp)

        def p17(w2):
            d = w2.mez.parent / "fixrel"
            d.mkdir(parents=True, exist_ok=True)
            for name in ("fix-relative-invocations.py", "mezo_paths.py", "mezo_wall.py"):
                shutil.copyfile(PACK / "vnext" / "prototype" / name, d / name)
            w2.fixrel = d / "fix-relative-invocations.py"
            return edit_copy(w2.fixrel, "            mezo_wall.register_writer(con)", "            pass")

        def p17_run(w2, r):
            setup(w2, r)
            case19(w2, r, tmp)

        def p18(w2):
            return edit_copy(w2.scripts / "migrations" / "20260904-rule-skill-delivery.py", "        mezo_wall.register_writer(conn)", "        pass")

        def p18_run(w2, r):
            setup(w2, r)
            case20(w2, r, tmp)

        def p19(w2):
            return edit_copy(w2.scripts / "schema_journal.py", "    if not backdated:\n        _refuse_if_guard_damaged(conn, version)\n",
                             "    if not backdated:\n        pass\n")

        def p19_run(w2, r):
            setup(w2, r)
            case21(w2, r, tmp)

        def p20(w2):
            d = w2.mez.parent / "gen" / "vnext"
            (d / "tools").mkdir(parents=True, exist_ok=True)
            (d / "prototype").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PACK / "vnext" / "tools" / "gen-schema.py", d / "tools" / "gen-schema.py")
            shutil.copyfile(PACK / "vnext" / "prototype" / "mezo_paths.py", d / "prototype" / "mezo_paths.py")
            w2.gen = d / "tools" / "gen-schema.py"
            return edit_copy(w2.gen, '    rows = [r for r in rows if not (r[0] == "trigger" and r[1].startswith(GUARD_TRIGGER_PREFIX))]\n', "")

        def p20_run(w2, r):
            setup(w2, r)
            case22(w2, r, tmp, pack, tool=w2.gen)

        def p21(w2):
            return edit_copy(w2.scripts / "share-rules.py", "    except sqlite3.Error as exc:\n        # откат ЦЕЛИКОМ", "    except ZeroDivisionError as exc:\n        # откат ЦЕЛИКОМ")

        def p21_run(w2, r):
            setup(w2, r)
            case24(w2, r, tmp)

        def p23(w2):
            return edit_copy(w2.scripts / "mezo_wall.py", '    "tracks": "track.py",\n', "")

        def p23_run(w2, r):
            case28(w2, r)

        def p24(w2):
            return edit_copy(w2.scripts / "messages-fold.py", "        mezo_wall.register_writer(conn)", "        pass")

        def p24_run(w2, r):
            setup(w2, r)
            case26(w2, r, tmp, pack)

        def p25(w2):
            return edit_copy(w2.scripts / "mezo_wall.py", "    if have == {name: _norm_sql(sql) for name, sql in guard_expected(previous=True).items()}:\n",
                             "    if False:\n")

        def p25_run(w2, r):
            setup(w2, r)
            case27(w2, r, tmp, pack)

        def p26(w2):
            return edit_copy(w2.scripts / "migrations" / STEP, "            queue.append((module, loaded))\n", "            pass\n")

        def p26_run(w2, r):
            setup(w2, r)
            case8(w2, r, tmp)
            case9(w2, r, tmp)

        def p27(w2):
            return edit_copy(w2.scripts / "mezo_wall.py", "lambda table: 1 if table in allowed else 0)", "lambda table: 1)")

        def p27_run(w2, r):
            setup(w2, r)
            case7(w2, r, tmp)
            case26(w2, r, tmp, pack)

        run_break("П23", ["㉘"], [], tmp, w, w, p23, p23_run)
        run_break("П24", ["㉖"], [], tmp, w, w, p24, p24_run, words=NO_FN)
        run_break("П25", ["㉗"], [], tmp, w, w, p25, p25_run)
        run_break("П26", ["⑧"], ["⑨"], tmp, w, w, p26, p26_run)
        run_break("П27", ["㉖"], ["⑦"], tmp, w, w, p27, p27_run)
        run_break("П14", ["⑰"], [], tmp, w, w, p14, p14_run)
        run_break("П15", ["⑰"], [], tmp, w, w, p15, p14_run)
        run_break("П16", ["⑱"], [], tmp, w, w, p16, p16_run, words=NO_FN)
        run_break("П17", ["⑲"], [], tmp, w, w, p17, p17_run, words=NO_FN)
        run_break("П18", ["⑳"], [], tmp, w, w, p18, p18_run, words=NO_FN)
        run_break("П19", ["㉑"], [], tmp, w, w, p19, p19_run)
        run_break("П20", ["㉒"], [], tmp, w, w, p20, p20_run)
        run_break("П21", ["㉔"], [], tmp, w, w, p21, p21_run)
        run_break("П1", ["④"], ["⑥"], tmp, w, w, p1, p1_run)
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
        break_p11(tmp, w, pack)
        break_p22(tmp, pack, env)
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
