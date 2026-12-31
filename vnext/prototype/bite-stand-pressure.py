# -*- coding: utf-8 -*-
"""
bite-stand-pressure.py — приёмка нехватки ресурсов машины в уборке стендов (часть 3 карточки 806).

Правило stand-lives-while-needed, «КОГДА УБИРАТЬ»: стенд живёт, пока нужен; ненужный убирается обычно В КОРЗИНУ,
а при нехватке места на диске — НАСОВСЕМ, от самых больших, пока свободного места не станет не меньше порога.
Замер у mezo_stand.py (measure_disk, measure_memory), исполнение — у janitor-stands.py, суд «нужен ли стенд» —
общий (judge_stands). У замера ТРИ исхода: «в норме» · «нехватка» · «не измерено»; неизмеренное — не нехватка.

Проверяет ЗАПУСКОМ: подставные стенды во временной папке случая, подставной замер (MEZO_STAND_TEST_DISK_GB —
вместимость подставного диска, занятое на нём — вес временной папки и проверочной Корзины; MEZO_STAND_TEST_COMMIT_GB
— выделенная память), каталог вместо Корзины (MEZO_STAND_TEST_BIN). Всё — внутри своего временного каталога
приёмки; живые временная папка, Корзина, диск и контур не трогаются. Утилита и помощник едут копиями в свой
каталог: нарочная поломка правит только копию.

СЛУЧАИ
  (1)  место на диске — три исхода в шапке утилиты: в норме · нехватка (и строка «⛔ места на диске мало») ·
       не измерено (и строка «это не нехватка»); настоящий замер без подмены — «в норме» или «нехватка», без
       пометки подставного
  (2)  выделенная память — три исхода; при нехватке ОДНА строка «службы стендов не гасятся: номер процесса службы
       стенда нигде не записан», при «в норме» и «не измерено» её нет; настоящий замер — «выделено»
  (3)  пороги из MEZO_STAND_MIN_FREE_GB и MEZO_STAND_MAX_COMMIT_GB действуют; нечисло и отрицательное — порог по
       умолчанию (50 и 86 ГБ) и строка-предупреждение
  (4)  показ — план от самого большого: «имя · ГБ · возраст · решение», итог плана, строка признаков; ничего не
       тронуто
  (5)  --apply без нехватки — в Корзину, от самых больших: Корзина на 4.5 МБ берёт 3 МБ и 1 МБ, 2 МБ остаётся
       («Корзина мала»); насовсем — ничего
  (6)  нехватка: A 3 МБ (2 ч), B 2 МБ (72 ч), C 1 МБ (72 ч), D 0.5 МБ (2 ч); диск 10 МБ, порог 7.5 МБ — насовсем
       A и B (замер после каждого, на пороге остановка), C — в Корзину, D цел (моложе 24 ч); план — до удаления,
       строка «для записки» — после
  (7)  нехватка: стенд, названный путём в открытой карточке, цел (признак ②), стенд без признаков удалён
  (8)  нехватка: стенд контура, который есть, цел и назван строкой контура; свой — удалён
  (9)  нехватка, база контура не прочиталась: насовсем не удалено ничего, причина названа
  (10) путь внутри от 260 знаков: без нехватки — не тронут и назван строкой со счётом; при нехватке — удалён
  (11) диск «не измерено» + --apply: насовсем — ничего, ненужный стенд — в Корзину
  (12) верхний прогон: при нехватке — ОДНА строка с готовой командой утилиты; при MEZO_STAND_MAX_AGE_H=0, «в норме»
       и «не измерено» — ни одной
  (13) подмена замера без каталога вместо Корзины (MEZO_STAND_TEST_BIN не задана) не принимается: диск и память —
       «не измерено», и --apply при подставной «нехватке» не удаляет насовсем даже стенд двух часов от роду

НАРОЧНЫЕ ПОЛОМКИ (--break <имя>): замены в копиях janitor-stands.py и mezo_stand.py (каждое место — ровно раз на
оба файла). Ожидаемые провалы записаны ДО прогона в BREAK_FAILS; прогон с --break гоняет все случаи на сломанной
копии и сверяет провалы с ожиданием: совпало — «ожидание ПОДТВЕРДИЛОСЬ», код 1, как у соседних приёмок.

    python bite-stand-pressure.py
    python bite-stand-pressure.py --break <имя>        # имена — в --help

⚠️ Начала имён в строках этого файла — с корнем «jprobe-»: утилита уборки читает и этот файл как исходник проверки,
и пример с другим началом подошёл бы к чужим каталогам живой временной папки (как в bite-stand-cleanup.py).
"""
import argparse
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import mezo_stand  # noqa: E402 — уборка своего каталога, которая не молчит об отказе

HERE = Path(__file__).resolve().parent
JANITOR_NAME = "janitor-stands.py"
HELPER_NAME = "mezo_stand.py"
ROOT = None                              # свой временный каталог приёмки; заводит enter_own_temp()
TEMP_VARS = ("TMPDIR", "TEMP", "TMP")
USER_HOME_VARS = ("HOME", "USERPROFILE")
MARKER = ".mezo_stand_kept"
SWEEP_STAMP = ".mezo_stand_sweep"
HOUR = 3600
MB = 1024 ** 2
PREFIX = "jprobe-press-"
TEST_DISK = "MEZO_STAND_TEST_DISK_GB"
TEST_COMMIT = "MEZO_STAND_TEST_COMMIT_GB"
# Среда вызывающего, которую запуски случаев НЕ наследуют: пороги, подмены, контур, дом стендов, срок, Корзина —
# только те, что назвал случай
ENV_DROP = ("MEZO_CONTAINER", "MEZO_STAND_MIN_FREE_GB", "MEZO_STAND_MAX_COMMIT_GB", "MEZO_STAND_TEST_BIN",
            "MEZO_STAND_TEST_BIN_MB", TEST_DISK, TEST_COMMIT, "MEZO_KEEP_STANDS", "MEZO_SCRIPTS_ROOT",
            "MEZO_STAND_HOME", "MEZO_STAND_HOME_TEMP", "MEZO_STAND_MAX_AGE_H", "MEZO_ROLE")
FAKE_CHECK = 'import tempfile\nd = tempfile.mkdtemp(prefix="jprobe-press-")\n'
TOP_CODE = ("# -*- coding: utf-8 -*-\n"
            "import sys\n"
            "import mezo_stand\n"
            "r = mezo_stand.new('jprobe-press-top-')\n"
            "sys.exit(mezo_stand.finish(0))\n")
SERVICES = "службы стендов не гасятся: номер процесса службы стенда нигде не записан"

# Нарочные поломки: замены в копиях утилиты и помощника. Каждое место — ровно раз на оба файла вместе.
BREAKS = {
    # признаки выключены: каждый кандидат — «ненужный»
    "signs-off": [("        reasons = needed_signs(p, now=now, texts=texts, run_ended=(run_ended or {}).get(p))",
                   "        reasons = []")],
    # порог не останавливает удаление: замер после удаления не повторяется, нехватка «длится» до конца списка
    "threshold-no-stop": [("        current = mezo_stand.measure_disk(temp)", "        pass")],
    # «не измерено» читается как нехватка
    "unmeasured-as-short": [("            return PRESSURE_UNMEASURED", "            return PRESSURE_SHORT")],
    # без нехватки удаляет мимо Корзины: удаление насовсем идёт при любом замере
    "no-shortage-permanent": [("        if not short or current.state != mezo_stand.PRESSURE_SHORT:", "        if False:")],
    # порядок не от больших — от самых маленьких
    "order-not-largest": [("(-sizes[d], d.name)", "(sizes[d], d.name)")],
    # стенды другого существующего контура не держатся: идут в общий порядок удаления
    "foreign-not-held": [("    held = dict(unknown + needed + foreign)", "    held = dict(unknown + needed)")],
    # база контура не прочиталась — судимые стенды считаются ненужными, а не нужными
    "unread-base-movable": [
        ("            return [], [(p, unread) for p in judged], foreign, container, unread, unknown",
         "            return list(judged), [], foreign, container, unread, unknown")],
    # подмена замера принимается и без каталога вместо Корзины — как до замечания приёмщика
    "test-without-bin": [('    return f"{name} задана без {TEST_BIN_ENV} — {TEST_NEEDS_BIN}"', "    return None")],
    # пометки подставного замера нет в строке об удалённом насовсем (место — две строки: одна такая же пометка
    # стоит строкой ниже, в строке для записки, и различает их только строка перед ней)
    "done-mark-off": [
        ('(f" · НЕ УДАЛОСЬ: {len(failed)}" if failed else "")\n'
         '              + (" (подставной замер приёмки)" if disk.test else ""))',
         '(f" · НЕ УДАЛОСЬ: {len(failed)}" if failed else ""))')],
    # пометки подставного замера нет в строке для записки
    "note-mark-off": [
        ('(f"; не удалось — {len(failed)}" if failed else "")\n'
         '              + (" (подставной замер приёмки)" if disk.test else ""))',
         '(f"; не удалось — {len(failed)}" if failed else ""))')],
}
# 📋 ОЖИДАЕМЫЕ ПРОВАЛЫ КАЖДОЙ ПОЛОМКИ — записаны ДО первого прогона. Расхождение с прогоном не исправляется
# молча: запись остаётся, рядом пишется, что дал прогон и почему.
BREAK_FAILS = {
    "signs-off": ["(7)"],
    "threshold-no-stop": ["(6)"],
    # (1) — «не измерено» диска даёт строку «места мало» вместо «это не нехватка»; (2) — неизмеренная память
    # печатает строку о службах; (11) — удаление насовсем по неизмеренному; (12) — строка верхнего прогона
    # (13) — отказ в подмене читается как нехватка: стенд двух часов от роду удалён насовсем
    "unmeasured-as-short": ["(1)", "(2)", "(11)", "(12)", "(13)"],
    # (6) — после порога удаление идёт дальше (C и D)
    "no-shortage-permanent": ["(5)", "(6)", "(10)", "(11)"],
    "order-not-largest": ["(4)", "(5)", "(6)"],
    "foreign-not-held": ["(8)"],
    "unread-base-movable": ["(9)"],
    "test-without-bin": ["(13)"],
    # обе — только (6): он один читает пометку в строках об удалённом насовсем и для записки
    "done-mark-off": ["(6)"],
    "note-mark-off": ["(6)"],
}
CASE_IDS = [f"({n})" for n in range(1, 14)]

CASES = 0
OK = True
RESULTS: list[tuple[str, bool]] = []


def case(title, ok, detail):
    global CASES, OK
    CASES += 1
    OK &= bool(ok)
    number = re.match(r"\(\d+\)", title)
    RESULTS.append((number.group(0) if number else title, bool(ok)))
    print(f"{'OK ' if ok else 'RED'} {title}\n    {detail}")
    return ok


# ── свой временный и домашний каталог (как у bite-stand-cleanup.py, карточка #800 и deliberate-break-sandbox-env) ──

def inside_root(path) -> bool:
    if ROOT is None or not str(path):
        return False
    root = os.path.normcase(os.path.realpath(ROOT))
    try:
        return os.path.commonpath([os.path.normcase(os.path.realpath(path)), root]) == root
    except ValueError:
        return False


def own_home():
    return ROOT / "own-home"


def child_env(temp, base=None):
    """Среда дочернего процесса: временный каталог — temp внутри каталога приёмки, дом — дом приёмки."""
    if not inside_root(temp):
        mezo_stand.refuse(f"НЕ ЗАПУСТИЛАСЬ: дочерний процесс получил бы временный каталог ВНЕ каталога приёмки — "
                          f"{temp} (каталог приёмки: {ROOT})")
    env = dict(os.environ if base is None else base, PYTHONIOENCODING="utf-8")
    for name in TEMP_VARS:
        env[name] = str(temp)
    for name in USER_HOME_VARS:
        env[name] = str(own_home())
    return env


def enter_own_temp():
    global ROOT
    saved = {name: os.environ.get(name) for name in TEMP_VARS + USER_HOME_VARS}
    ROOT = Path(os.path.realpath(tempfile.mkdtemp(prefix="bite-stand-pressure-")))
    own_home().mkdir()
    for name in TEMP_VARS:
        os.environ[name] = str(ROOT)
    for name in USER_HOME_VARS:
        os.environ[name] = str(own_home())
    tempfile.tempdir = None
    if not inside_root(tempfile.gettempdir()) or not inside_root(os.path.expanduser("~")):
        got = f"{tempfile.gettempdir()} · {os.path.expanduser('~')}"
        root = ROOT
        leave_own_temp(saved)
        mezo_stand.refuse(f"НЕ ЗАПУСТИЛАСЬ: приёмка не перешла в свой временный и домашний каталог — {got}, а не {root}")
    return saved


def leave_own_temp(saved):
    """Вернуть среду и убрать свой каталог по точному пути. Вернёт False, если каталог остался на диске."""
    global ROOT
    for name, value in saved.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
    tempfile.tempdir = None
    root, ROOT = ROOT, None
    if root is None:
        return True
    mezo_stand.remove_tree(root)
    if Path(root).exists():
        print(f"RED свой временный каталог приёмки НЕ УБРАН: {root}\n"
              f"    он остался у вызывающего: найди, что его держит, и убери сам")
        return False
    return True


# ── копии утилиты и помощника: целые или с нарочной поломкой ──

def tool_copy(dest, break_name=None):
    """Каталог dest с копиями janitor-stands.py и mezo_stand.py; break_name — с заменами этой поломки.
    Место не найдено или найдено не ровно раз на оба файла — громкий отказ, а не тихий пропуск."""
    texts = {name: (HERE / name).read_text(encoding="utf-8") for name in (JANITOR_NAME, HELPER_NAME)}
    for old, new in (BREAKS[break_name] if break_name else []):
        found = sum(t.count(old) for t in texts.values())
        if found != 1:
            mezo_stand.refuse(f"НЕ ЗАПУСТИЛАСЬ: место нарочной поломки «{break_name}» найдено {found} раз в {JANITOR_NAME} и "
                              f"{HELPER_NAME} вместе (нужно ровно 1) — утилита менялась, правь приёмку:\n    {old!r}")
        texts = {name: t.replace(old, new, 1) for name, t in texts.items()}
    if not inside_root(dest):
        mezo_stand.refuse(f"НЕ ЗАПУСТИЛАСЬ: копия утилиты легла бы ВНЕ каталога приёмки: {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    for name, text in texts.items():
        (dest / name).write_text(text, encoding="utf-8")
    return dest


def age_tree(path, seconds_ago):
    """Час правки всего дерева — снизу вверх; путь с приставкой \\\\?\\ — дерево может быть глубже 260 знаков."""
    when = time.time() - seconds_ago
    for top, _dirs, files in os.walk(mezo_stand._extended(str(path)), topdown=False):
        for name in files:
            os.utime(os.path.join(top, name), (when, when))
        os.utime(top, (when, when))


def sql(db, query, args=()):
    con = sqlite3.connect(str(db))
    try:
        rowid = con.execute(query, args).lastrowid
        con.commit()
    finally:
        con.close()
    return rowid


def real(path) -> str:
    return os.path.normcase(os.path.realpath(path))


class Lab:
    """Песочница одного случая: временная папка tmp (её обходит утилита), каталог bin вместо Корзины, каталог
    исходников подставной проверки (начало имени «jprobe-press-») и копии утилиты и помощника (tool)."""

    def __init__(self, name, tool):
        self.base = ROOT / "work" / name
        self.tmp = self.base / "tmp"
        self.tmp.mkdir(parents=True)
        self.bin = self.base / "bin"
        self.tools = self.base / "tools"
        self.tools.mkdir()
        (self.tools / "fake-check.py").write_text(FAKE_CHECK, encoding="utf-8")
        self.tool = tool

    def stand(self, name, mb, hours, marker=None):
        """Стенд tmp/<PREFIX><name> с файлом mb МБ; всё дерево — давностью hours (признак ① его не держит)."""
        d = self.tmp / f"{PREFIX}{name}"
        d.mkdir()
        (d / "data.bin").write_bytes(b"x" * int(mb * MB))
        if marker is not None:
            (d / MARKER).write_text(marker, encoding="utf-8")
        age_tree(d, hours * HOUR)
        return d

    def contour(self, name, body=None):
        """Контур случая с маленькой базой признаков (таблицы и колонки, что читают признаки ② и ③); body — вместо
        базы файл с этими байтами. → (каталог контура, путь базы)."""
        root = self.base / name
        db = root / ".mezosync" / "mezosync.db"
        db.parent.mkdir(parents=True)
        if body is not None:
            db.write_bytes(body)
            return root, db
        con = sqlite3.connect(str(db))
        try:
            con.execute("CREATE TABLE backlog (id INTEGER PRIMARY KEY, title TEXT, body_md TEXT, done_when TEXT, "
                        "blocked_reason TEXT, status TEXT)")
            con.execute("CREATE TABLE backlog_events (id INTEGER PRIMARY KEY, backlog_id INTEGER, body_md TEXT)")
            con.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, writer_role TEXT, timestamp TEXT, "
                        "body_md TEXT)")
            con.commit()
        finally:
            con.close()
        return root, db

    def env(self, disk, commit, extra=None):
        base = {k: v for k, v in os.environ.items() if k not in ENV_DROP}
        if not inside_root(self.bin) or not inside_root(self.tmp):
            mezo_stand.refuse(f"НЕ ЗАПУСТИЛАСЬ: каталог вместо Корзины или временная папка случая ВНЕ каталога приёмки — "
                              f"{self.bin} · {self.tmp} (каталог приёмки: {ROOT})")
        base["MEZO_STAND_TEST_BIN"] = str(self.bin)    # всегда: настоящую Корзину приёмка не трогает
        if disk is not None:
            base[TEST_DISK] = disk
        if commit is not None:
            base[TEST_COMMIT] = commit
        base.update(extra or {})
        for name in [k for k, v in base.items() if v is None]:
            del base[name]                             # None в extra — переменную снять: случай (13)
        return child_env(self.tmp, base)

    def janitor(self, *args, disk="1000000", commit="1", extra=None):
        """Утилита на tmp случая. disk/commit — подставной замер (None — настоящий). → (вывод, код)."""
        p = subprocess.run([sys.executable, str(self.tool / JANITOR_NAME), "--temp-dir", str(self.tmp),   # env: caller — среду собирает приёмка (метод env): контур задаёт случай
                            "--tools-dir", str(self.tools), *args],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=self.env(disk, commit, extra))
        return (p.stdout or "") + (p.stderr or ""), p.returncode

    def in_bin(self, d):
        """Стенд лежит в каталоге вместо Корзины — под своим именем с хвостом «.removing-<номер>»."""
        return self.bin.is_dir() and any(x.name.partition(".removing-")[0] == d.name for x in self.bin.iterdir())

    def binned(self, d):
        return not d.exists() and self.in_bin(d)

    def deleted(self, d):
        """Удалён насовсем: нет ни на месте, ни в Корзине."""
        return not d.exists() and not self.in_bin(d)


def line_of(out, start):
    return next((ln for ln in out.splitlines() if ln.startswith(start)), "")


def plan_rows(out):
    return [ln for ln in out.splitlines() if ln.startswith(f"   {PREFIX}")]


def foreign_marker(stand, container):
    """Метка стенда другого контура (поле container)."""
    return (f"script=C:/elsewhere/bite-x.py\nargs=[]\nroot=\nkind=failed\nstand={real(stand)}\n"
            f"reason=прогон провалился\nat=2026-10-10T00:00:00Z\nat_ts={time.time() - 72 * HOUR!r}\n"
            f"container={container}\n")


def run_cases(tool):
    """Все случаи на копиях утилиты и помощника в каталоге tool."""
    n = [0]

    def lab(name):
        n[0] += 1
        return Lab(f"c{n[0]:02d}-{name}", tool)

    # (1) место на диске — три исхода и настоящий замер
    lb = lab("disk")
    lb.stand("disk-a", 1, 72)
    outs = {v: lb.janitor(disk=v)[0] for v in ("1000000", "0", "много")}
    real_out, real_rc = lb.janitor(disk=None)
    heads = {v: line_of(o, "  место на диске") for v, o in outs.items()}
    real_head = line_of(real_out, "  место на диске")
    ok_norm = ("в норме: свободно" in heads["1000000"] and "(подставной замер приёмки)" in heads["1000000"]
               and "⛔ места на диске мало" not in outs["1000000"] and "не измерено" not in outs["1000000"])
    ok_short = ("нехватка: свободно 0.0000 ГБ" in heads["0"] and "⛔ места на диске мало" in outs["0"]
                and "убрать — НАСОВСЕМ (места на диске мало)" in outs["0"])
    ok_unmeasured = (f"не измерено: {TEST_DISK}='много' — не число ГБ — это не «в норме»" in heads["много"]
                     and "⚠️ место на диске не измерено — это не нехватка" in outs["много"]
                     and "⛔ места на диске мало" not in outs["много"]
                     and "убрать — в Корзину" in outs["много"])
    ok_real = (real_rc == 0 and re.search(r"(в норме|нехватка): свободно \d", real_head) is not None
               and "подставной" not in real_head)
    case("(1) место на диске: в норме · нехватка (строка «места мало», решение «насовсем») · не измерено (строка "
         "«это не нехватка», решение «в Корзину»); настоящий замер — без пометки подставного",
         ok_norm and ok_short and ok_unmeasured and ok_real,
         f"в норме: {ok_norm} · нехватка: {ok_short} · не измерено: {ok_unmeasured} · настоящий: {ok_real} — "
         f"{real_head.strip() or 'строки нет'}")

    # (2) выделенная память — три исхода; при нехватке одна строка о службах
    lb = lab("memory")
    lb.stand("mem-a", 1, 72)
    outs = {v: lb.janitor(commit=v)[0] for v in ("1", "100", "много")}
    real_out, _ = lb.janitor(commit=None)
    heads = {v: line_of(o, "  выделенная память") for v, o in outs.items()}
    services = {v: sum(SERVICES in ln for ln in o.splitlines()) for v, o in outs.items()}
    real_head = line_of(real_out, "  выделенная память")
    ok = ("в норме: выделено 1.00 ГБ, порог — не больше 86 ГБ" in heads["1"] and services["1"] == 0
          and "нехватка: выделено 100.00 ГБ" in heads["100"] and services["100"] == 1
          and "⚠️ выделенной памяти больше порога" in outs["100"]
          and f"не измерено: {TEST_COMMIT}='много' — не число ГБ" in heads["много"] and services["много"] == 0
          and ("выделено" in real_head or "не измерено" in real_head) and "подставной" not in real_head)
    case("(2) выделенная память: в норме · нехватка (ОДНА строка «службы стендов не гасятся…») · не измерено (строки "
         "нет); настоящий замер назван",
         ok, f"строк о службах: {services} · настоящий: {real_head.strip() or 'строки нет'}")

    # (3) пороги из переменных; нечисло и отрицательное — порог по умолчанию и предупреждение
    lb = lab("limits")
    lb.stand("lim-a", 1, 72)
    o_min, _ = lb.janitor(disk="1000", extra={"MEZO_STAND_MIN_FREE_GB": "1500"})
    o_min_bad, _ = lb.janitor(disk="1000", extra={"MEZO_STAND_MIN_FREE_GB": "пятьдесят"})
    o_mem, _ = lb.janitor(commit="1", extra={"MEZO_STAND_MAX_COMMIT_GB": "0.5"})
    o_mem_bad, _ = lb.janitor(commit="1", extra={"MEZO_STAND_MAX_COMMIT_GB": "-3"})
    o_none, _ = lb.janitor()
    checks = {
        "порог диска 1500": "нехватка: свободно" in line_of(o_min, "  место на диске")
                            and "не меньше 1500 ГБ" in o_min,
        "нечисло диска": "⚠️ MEZO_STAND_MIN_FREE_GB='пятьдесят' — не число ГБ; беру порог по умолчанию 50 ГБ" in o_min_bad
                         and "в норме: свободно" in line_of(o_min_bad, "  место на диске")
                         and "не меньше 50 ГБ" in o_min_bad,
        "порог памяти 0.5": "нехватка: выделено 1.00 ГБ, порог — не больше 0.5 ГБ" in o_mem,
        "отрицательный памяти": "⚠️ MEZO_STAND_MAX_COMMIT_GB='-3' — не число ГБ; беру порог по умолчанию 86 ГБ"
                                in o_mem_bad and "не больше 86 ГБ" in o_mem_bad,
        "умолчания 50 и 86": "не меньше 50 ГБ" in o_none and "не больше 86 ГБ" in o_none,
    }
    case("(3) пороги MEZO_STAND_MIN_FREE_GB и MEZO_STAND_MAX_COMMIT_GB действуют; нечисло и отрицательное — порог по "
         "умолчанию (50 и 86 ГБ) и строка-предупреждение",
         all(checks.values()), " · ".join(f"{k}: {v}" for k, v in checks.items()))

    # (4) показ: план от самого большого; ничего не тронуто. Имена нарочно идут по алфавиту НЕ в порядке размера
    lb = lab("plan")
    small, big, mid = lb.stand("a-small", 1, 72), lb.stand("b-big", 3, 72), lb.stand("c-mid", 2, 72)
    out, rc = lb.janitor()
    rows = plan_rows(out)
    names = [r.strip().split(" · ")[0] for r in rows]
    want = [big.name, mid.name, small.name]
    shape = all(re.fullmatch(rf"   {re.escape(PREFIX)}\S+ · \d+\.\d+ ГБ · \d+\.\d ч · убрать — в Корзину", r)
                for r in rows)
    ok = (rc == 0 and names == want and shape and "итог плана: убрать 3" in out and "🔎 признаки:" in out
          and "ПОКАЗ, НЕ УДАЛЕНИЕ" in out and all(d.exists() for d in (small, big, mid)))
    case("(4) показ — план от самого большого («имя · ГБ · возраст · решение»), итог плана и строка признаков; "
         "ничего не тронуто",
         ok, f"порядок: {' > '.join(x.replace(PREFIX, '') for x in names) or 'строк нет'} (ждём b-big > c-mid > "
             f"a-small) · вид строк: {shape} · все на месте: {all(d.exists() for d in (small, big, mid))}")

    # (5) --apply без нехватки — в Корзину от самых больших; Корзина на 4.5 МБ: 3 МБ и 1 МБ берёт, 2 МБ — нет
    lb = lab("bin")
    small, big, mid = lb.stand("a-small", 1, 72), lb.stand("b-big", 3, 72), lb.stand("c-mid", 2, 72)
    out, rc = lb.janitor("--apply", extra={"MEZO_STAND_TEST_BIN_MB": "4.5"})
    ok = (rc == 0 and lb.binned(big) and lb.binned(small) and mid.exists()
          and "оставлен — Корзина мала" in line_of(out, f"   {mid.name} ·")
          and "насовсем не удалено ничего: места на диске достаточно" in out
          and "В КОРЗИНУ: 2 каталогов" in out)
    case("(5) --apply без нехватки места — в Корзину от самых больших: Корзина на 4.5 МБ взяла 3 МБ и 1 МБ, 2 МБ "
         "остался («Корзина мала»); насовсем — ничего",
         ok, f"код {rc} · 3 МБ в Корзине: {lb.binned(big)} · 1 МБ в Корзине: {lb.binned(small)} · 2 МБ на месте: "
             f"{mid.exists()} · {line_of(out, '🧺').strip() or 'строки нет'}")

    # (6) нехватка: удаление насовсем от больших с замером после каждого, остановка на пороге
    lb = lab("short")
    a, b = lb.stand("a-3mb", 3, 2), lb.stand("b-2mb", 2, 72)
    c, d = lb.stand("c-1mb", 1, 72), lb.stand("d-halfmb", 0.5, 2)
    out, rc = lb.janitor("--apply", disk=repr(10 / 1024),
                         extra={"MEZO_STAND_MIN_FREE_GB": repr(7.5 / 1024)})
    plan_at = out.find("📋 ПЛАН")
    done_at = out.find("🗑 УДАЛЕНО НАСОВСЕМ: 2 каталогов")
    decisions = {x.name: line_of(out, f"   {x.name} ·") for x in (a, b, c, d)}
    planned = ("НАСОВСЕМ" in decisions[a.name] and "НАСОВСЕМ" in decisions[b.name]
               and "убрать — в Корзину" in decisions[c.name] and "оставлен — моложе 24 ч" in decisions[d.name])
    note = line_of(out, "📝 для записки:")
    ok = (rc == 0 and lb.deleted(a) and lb.deleted(b) and lb.binned(c) and d.exists() and planned
          and 0 <= plan_at < done_at and note.startswith("📝 для записки: удалено НАСОВСЕМ 2 стендов")
          and "(в норме)" in note and note.rstrip().endswith("(подставной замер приёмки)")
          and "(подставной замер приёмки)" in line_of(out, "🗑 УДАЛЕНО НАСОВСЕМ"))
    case("(6) нехватка: A 3 МБ и B 2 МБ удалены насовсем (замер после каждого, остановка на пороге 7.5 МБ из 10), "
         "C 1 МБ — в Корзину, D 0.5 МБ цел (моложе 24 ч); план до удаления, строка «для записки» после",
         ok, f"A насовсем: {lb.deleted(a)} · B насовсем: {lb.deleted(b)} · C в Корзине: {lb.binned(c)} · D цел: "
             f"{d.exists()} · план совпал: {planned} · план до удаления: {0 <= plan_at < done_at} · "
             f"{note.strip() or 'строки «для записки» нет'}")

    # (7) нехватка: нужный стенд (назван путём в открытой карточке) цел, стенд без признаков удалён насовсем
    lb = lab("needed")
    ctr, db = lb.contour("ctr")
    need, free = lb.stand("need", 5, 72), lb.stand("free", 1, 72)
    card = sql(db, "INSERT INTO backlog (title, body_md, status) VALUES ('стенд приёмки', ?, 'open')",
               (f"рабочий стенд: {need}",))
    out, rc = lb.janitor("--apply", disk="0", extra={"MEZO_CONTAINER": str(ctr)})
    held = f"оставлен — назван путём: карточка #{card}" in line_of(out, f"   {need.name} ·")
    ok = rc == 0 and need.exists() and held and lb.deleted(free) and "нужных по признакам не тронуто: 1" in out
    case("(7) нехватка места: стенд 5 МБ, названный путём в открытой карточке, цел и назван; стенд без признаков "
         "удалён насовсем",
         ok, f"нужный цел: {need.exists()}, назван: {held} · без признаков удалён: {lb.deleted(free)}")

    # (8) нехватка: стенд контура, который есть, цел и назван строкой контура; свой — удалён
    lb = lab("foreign")
    other, _ = lb.contour("ctr-other", body=b"x" * 64)
    theirs = lb.stand("theirs", 1, 72)
    (theirs / MARKER).write_text(foreign_marker(theirs, real(other)), encoding="utf-8")
    age_tree(theirs, 72 * HOUR)
    mine = lb.stand("mine", 1, 72)
    out, rc = lb.janitor("--apply", disk="0")
    row = line_of(out, "🏠 ")
    ok = (rc == 0 and theirs.exists() and lb.deleted(mine)
          and row.startswith(f"🏠 чужого контура {real(other)}: 1 стендов, ")
          and row.endswith("— не тронуты; убирает их тот контур"))
    case("(8) нехватка места: стенд контура, который есть, цел и назван строкой контура; свой — удалён насовсем",
         ok, f"чужой цел: {theirs.exists()} · свой удалён: {lb.deleted(mine)} · {row.strip() or 'строки нет'}")

    # (9) нехватка, база контура не прочиталась: насовсем — ничего, причина названа
    lb = lab("unread")
    junk, _ = lb.contour("ctr-junk", body=b"not a database " * 200)
    s1, s2 = lb.stand("u1", 2, 72), lb.stand("u2", 1, 72)
    out, rc = lb.janitor("--apply", disk="0", extra={"MEZO_CONTAINER": str(junk)})
    ok = (rc == 0 and s1.exists() and s2.exists() and "база контура не прочиталась" in line_of(out, "🔎 признаки")
          and "УДАЛЕНО НАСОВСЕМ: НОЛЬ" in out)
    case("(9) нехватка места, база контура не прочиталась: все стенды целы (считаются нужными), причина названа",
         ok, f"целы: {s1.exists() and s2.exists()} · {line_of(out, '🗑').strip() or 'строки нет'}")

    # (10) путь внутри от 260 знаков: без нехватки — не тронут и назван; при нехватке — удалён насовсем
    lb = lab("long")
    long_dir = lb.tmp / f"{PREFIX}long"
    deep = str(long_dir)
    while len(deep) < 300:
        deep = os.path.join(deep, "d" * 40)
    os.makedirs(mezo_stand._extended(deep))
    with open(mezo_stand._extended(os.path.join(deep, "deep.txt")), "w", encoding="utf-8") as f:
        f.write("x")
    age_tree(long_dir, 72 * HOUR)
    norm = lb.stand("norm", 1, 72)
    out1, rc1 = lb.janitor("--apply")
    row = line_of(out1, "📏")
    first = (long_dir.exists() and lb.binned(norm) and "не тронуто: 1" in row
             and "насовсем их удаляет только нехватка места" in row)
    out2, rc2 = lb.janitor("--apply", disk="0")
    second = not os.path.lexists(mezo_stand._extended(str(long_dir))) and not lb.in_bin(long_dir) \
        and "УДАЛЕНО НАСОВСЕМ: 1 каталогов" in out2
    case("(10) путь внутри от 260 знаков: без нехватки — не тронут, назван строкой со счётом (соседний — в Корзине); "
         "при нехватке — удалён насовсем",
         rc1 == 0 and rc2 == 0 and first and second,
         f"без нехватки: {first} — {row.strip() or 'строки нет'} · при нехватке удалён: {second}")

    # (11) диск «не измерено» + --apply: насовсем — ничего, ненужный — в Корзину
    lb = lab("unmeasured")
    s = lb.stand("um", 1, 72)
    out, rc = lb.janitor("--apply", disk="много")
    ok = (rc == 0 and lb.binned(s)
          and "насовсем не удалено ничего: место на диске не измерено — по неизмеренному насовсем не удаляю" in out)
    case("(11) место на диске не измерено + --apply: насовсем не удалено ничего, ненужный стенд — в Корзине",
         ok, f"в Корзине: {lb.binned(s)} · {line_of(out, '🗑').strip() or 'строки нет'}")

    # (12) верхний прогон: при нехватке — одна строка с командой; при сроке 0, «в норме», «не измерено» — ни одной
    lb = lab("top")
    host = lb.base / "host"
    host.mkdir()
    for name in (JANITOR_NAME, HELPER_NAME):
        shutil.copy2(tool / name, host / name)
    (host / "top.py").write_text(TOP_CODE, encoding="utf-8")

    def top(disk, age):
        stamp = lb.tmp / SWEEP_STAMP
        if stamp.exists():
            stamp.unlink()          # уборка по сроку — не чаще раза в час на временную папку
        extra = {} if age is None else {"MEZO_STAND_MAX_AGE_H": age}
        p = subprocess.run([sys.executable, "top.py"], cwd=host, capture_output=True, text=True, encoding="utf-8",   # env: caller — среду собирает приёмка (метод env): контур задаёт случай
                           errors="replace", env=lb.env(disk, "1", extra))
        out = (p.stdout or "") + (p.stderr or "")
        return [ln for ln in out.splitlines() if ln.startswith("⛔ МЕСТА НА ДИСКЕ МАЛО")], p.returncode

    loud, rc_loud = top("0", None)
    counts = {"срок 0": top("0", "0"), "в норме": top("1000000", None), "не измерено": top("много", None)}
    said = loud[0] if loud else ""
    command_ok = (os.path.normcase(str(host / JANITOR_NAME)) in os.path.normcase(said)
                  and os.path.normcase(f'--temp-dir "{lb.tmp}"') in os.path.normcase(said) and "--apply" in said)
    ok = (rc_loud == 0 and len(loud) == 1 and command_ok
          and all(rc == 0 and not lines for lines, rc in counts.values()))
    case("(12) верхний прогон при нехватке места — ОДНА строка с готовой командой утилиты; при "
         "MEZO_STAND_MAX_AGE_H=0, «в норме» и «не измерено» — ни одной",
         ok, f"строк при нехватке: {len(loud)}, команда верна: {command_ok} · "
             + " · ".join(f"{k}: {len(v[0])}" for k, v in counts.items())
             + (f" · {said.strip()[:160]}" if said else ""))

    # (13) подмена замера без каталога вместо Корзины не принимается: «не измерено», насовсем — ничего.
    #      Стенд — двух часов от роду: при «не измерено» он моложе порога возраста и не кандидат, так что настоящая
    #      Корзина не тронута; принятая подмена дала бы «нехватку», а при ней возраст не учитывается
    lb = lab("nobin")
    young = lb.stand("young-1mb", 1, 2)
    no_bin = {"MEZO_STAND_TEST_BIN": None, "MEZO_STAND_MIN_FREE_GB": repr(7.5 / 1024)}
    shown, _ = lb.janitor(disk=repr(1 / 1024), commit="100", extra=no_bin)
    out, rc = lb.janitor("--apply", disk=repr(1 / 1024), commit="100", extra=no_bin)
    refusal = "подмена замера без проверочной Корзины не принимается"
    disk_head, mem_head = line_of(shown, "  место на диске"), line_of(shown, "  выделенная память")
    ok = (rc == 0 and young.exists()
          and f"не измерено: {TEST_DISK} задана без MEZO_STAND_TEST_BIN — {refusal}" in disk_head
          and f"не измерено: {TEST_COMMIT} задана без MEZO_STAND_TEST_BIN — {refusal}" in mem_head
          and "⛔ места на диске мало" not in shown and "УДАЛЕНО НАСОВСЕМ" not in out
          and not any(SERVICES in ln for ln in shown.splitlines()))
    case("(13) подмена замера без каталога вместо Корзины не принимается: диск и память — «не измерено», --apply "
         "при подставной «нехватке» не удаляет насовсем стенд двух часов от роду",
         ok, f"стенд цел: {young.exists()} · {disk_head.strip() or 'строки о диске нет'} · "
             f"{mem_head.strip() or 'строки о памяти нет'}")


def run_break(name):
    print("=" * 78)
    print(f"ПРИЁМКА: нехватка ресурсов на нарочной поломке «{name}» — ждём провала РОВНО "
          f"{' '.join(BREAK_FAILS[name])} (записано в BREAK_FAILS до прогона)")
    print("=" * 78)
    tool = tool_copy(ROOT / f"broken-{name}", name)
    print(f"утилита и помощник под испытанием: {tool}")
    run_cases(tool)
    failed = [n for n, ok in RESULTS if not ok]
    print("\n" + "=" * 78)
    if set(failed) == set(BREAK_FAILS[name]):
        return f"НАРОЧНАЯ ПОЛОМКА «{name}»: ожидание ПОДТВЕРДИЛОСЬ — провалены ровно {' '.join(failed)}"
    return (f"НАРОЧНАЯ ПОЛОМКА «{name}»: ожидание НЕ ПОДТВЕРДИЛОСЬ — ждали {' '.join(BREAK_FAILS[name])}, "
            f"провалены {' '.join(failed) or 'ничего'}")


def main():
    ap = argparse.ArgumentParser(description="приёмка нехватки ресурсов в уборке стендов (janitor-stands.py, "
                                             "mezo_stand.py)")
    ap.add_argument("--break", dest="break_name", choices=sorted(BREAKS),
                    help="нарочная поломка в копиях утилиты и помощника; ожидаемые провалы — BREAK_FAILS")
    a = ap.parse_args()
    saved = enter_own_temp()
    verdict = None
    code = 1
    try:
        if a.break_name:
            verdict = run_break(a.break_name)
        else:
            print("=" * 78)
            print("ПРИЁМКА: нехватка ресурсов машины в уборке стендов (часть 3 карточки 806)")
            print("=" * 78)
            run_cases(tool_copy(ROOT / "tool"))
            covered = [n for n in CASE_IDS if any(n in fails for fails in BREAK_FAILS.values())]
            print("\nнарочные поломки (--break): "
                  + " · ".join(f"{name} → {' '.join(fails)}" for name, fails in BREAK_FAILS.items())
                  + f" · без поломки (контрольные): {' '.join(n for n in CASE_IDS if n not in covered) or 'нет'}")
            print("\n" + "=" * 78)
            code = 0 if OK else 1
    finally:
        cleaned = leave_own_temp(saved)
    # Строка исхода — ОДНА и последней, после уборки своего каталога (как у bite-stand-cleanup.py, карточка #802)
    if not cleaned:
        print(f"ПРИЁМКА ПРОВАЛЕНА — свой временный каталог не убран (строка выше); случаев {CASES}")
        return 1
    if verdict is not None:
        print(f"{verdict} — случаев {CASES}")
        return 1
    print(f"{'ПРИЁМКА ПРОЙДЕНА' if code == 0 else 'ПРИЁМКА ПРОВАЛЕНА'} — случаев {CASES}")
    return code


if __name__ == "__main__":
    sys.exit(main())
