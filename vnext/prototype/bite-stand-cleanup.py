# -*- coding: utf-8 -*-
"""
bite-stand-cleanup.py — приёмка помощника mezo_stand.py и утилиты janitor-stands.py.

Проверяет ЗАПУСКОМ, а не чтением: поднимает подставные проверки, смотрит, остался
каталог на диске или нет. Есть НАРОЧНЫЕ ПОЛОМКИ — если их не поймали, приёмка слепа
и её «пройдено» ничего не доказывает.

Случаи (12)–(20) — правка утилиты по карточке #657 (10.10.2026): начало f-строки,
комментарии не читаются, начала, названные руками (--prefix), общий корень gordi
не трогается, короткое начало не берётся, порог в часах различает 2 ч и 72 ч,
«освобождено» считает только удалённое, соединение каталогов наружу не проходится
ни удалением, ни подсчётом размера. У каждого — своя нарочная поломка в копии
утилиты, и случай обязан на ней провалиться. (17)–(19) — по замечаниям приёмки OPSSRE.

Этап Э6 (карточка #680, план COORD e6/stands-coord.md): список начал имён и размер стенда
переехали в mezo_stand.py (решение В2) — у автоуборки по сроку и у утилиты одно правило.
Поэтому нарочная поломка ищет своё место в ОБОИХ файлах (ровно одно на двоих), копия утилиты
едет в свой каталог вместе с mezo_stand.py, и утилита грузится вместе со своим соседом.
(21)–(23) — правка С2: возраст не ниже нуля, показ называет срок автоуборки, размер — os.lstat.

Карточка #800 (17.11.2026): вся приёмка живёт в СВОЁМ временном каталоге. До правки подставные
проверки и утилита уборки получали среду вызывающего: стенды заводились во временной папке
машины, а удаление сломанных копий утилиты (случаи (15) и (16) снимают проверку имени) держал
в каталоге приёмки один аргумент --temp-dir. Теперь main() заводит один каталог, переносит в него
TMPDIR/TEMP/TMP самой приёмки, и каждый дочерний процесс получает временный каталог ВНУТРИ него
(child_env отказывает, если каталог снаружи). (27)–(29) — случаи этой правки.

Правило deliberate-break-sandbox-env (17.11.2026): вместе с временным каталогом main() переносит в свой
каталог и домашний (HOME, USERPROFILE) — до первого дочернего процесса, поэтому его наследует и запуск,
который идёт мимо child_env. (30) — случай этой правки. Свой каталог, не убранный в конце, — провал.

Карточка #802 (06.12.2026): строка исхода ОДНА и печатается последней — после уборки своего временного
каталога. Прежде «ПРИЁМКА ПРОЙДЕНА» печаталась до уборки, и неудачная уборка дописывала ниже «ПРОВАЛЕНА»:
читатель, обрезавший вывод, видел первую. CI пакета гоняет эту приёмку в двух заданиях — Linux и Windows:
случай (30) зовёт дочерний процесс через оболочку, а она у них разная (/bin/sh и cmd).

Карточка #844 (07.12.2026): уборка по сроку судит стенд признаками «нужен» (правило stand-lives-while-needed)
ПЕРЕД переносом в Корзину. (31)–(41) — случаи этой правки; каждый стенд в них СТАРШЕ срока (72 ч при сроке
48 ч), каждый случай — различающая пара (кроме контрольных). Где идут: у каждого случая своя песочница
внутри каталога приёмки — временная папка, которую обходит уборка (TMP/TEMP/TMPDIR подставного прогона),
каталог вместо Корзины (MEZO_STAND_TEST_BIN) и контуры с маленькими базами признаков (MEZO_CONTAINER или
помощник, положенный внутрь контура). Живые временная папка, Корзина и база контура не трогаются.
  (31) ① назван путём в открытой карточке → цел; та же карточка закрыта → в Корзине
  (32) ② назван путём в записке 6 суток назад → цел; та же записка старше 7 суток → в Корзине
  (33) ③ «держу до <будущая дата> UTC» с путём → цел; дата в прошлом → в Корзине
  (34) ④ правка файла в подкаталоге 5 минут назад (верхний каталог — 72 ч) → цел; правка 2 ч назад → в Корзине
  (35) ⑤ контроль: стенды без признаков (с меткой и без) → в Корзине, строка уборки — прежняя слово в слово
  (36) метка, которую пишет сам помощник, несёт контур и роль; метка другого контура → цел, своего → в Корзине
       (свой контур найден по расположению помощника, чужой назван MEZO_CONTAINER)
  (37) контроль: метка прежнего вида без поля container → в Корзине, как прежде
  (38) контура нет → ② и ③ не судятся (так и сказано), ① судится: правка в глубине → цел, без неё → в Корзине
  (39) база контура не прочиталась (не база; файла нет) → все стенды старше срока целы, причина одной строкой
  (40) оставленных семь → под строкой уборки пять строк и «и ещё 2»
  (41) метка другого контура, которого НЕТ (нет каталога · каталог без базы · база — пустой файл) → в Корзине;
       та же метка, когда контур есть с непустой базой → цел (возврат PROTO В1)
  Замечания Р1–Р4 приёмщика части 2 (часть 3 карточки 806):
  (42) Р1 два стенда старше срока: у одного метка с нулевым байтом в поле контура → цел и назван «узнать не
       удалось»; второй без признаков → в Корзине (ошибка метки одного стенда не выключает уборку всей папки)
  (43) Р2 шесть нужных и один «узнать не удалось» (контур из метки не проверить) → он среди пяти показанных
       строк, первым; «и ещё 2»
  (44) Р3 база контура не прочиталась: свои стенды — одной строкой ⚠️, стенд чужого контура назван строкой
  (45) Р4 утилита уборки при нехватке места называет стенды контура, который есть, строкой на контур со счётом и
       ГБ — «… — не тронуты; убирает их тот контур» (идёт среди (12)–(23): поломка — в копии утилиты)
НАРОЧНЫЕ ПОЛОМКИ (--break <имя>) — замены в копии mezo_stand.py; ожидаемые провалы записаны ДО прогона в
BREAK_FAILS. Прогон с --break гоняет только (31)–(44) на сломанной копии (случаи (1)–(30) и (45) копию не берут)
и сверяет провалы с ожиданием: совпало — «ожидание ПОДТВЕРДИЛОСЬ», код 1, как у соседних приёмок.

Часть 3 карточки 806 (правило stand-lives-while-needed: ненужное — обычно в Корзину, насовсем — только при
нехватке места на диске): утилита уборки судит кандидатов признаками и переносит в Корзину. Её запуск здесь
получает каталог вместо Корзины и подставной замер (JANITOR_ENV_DROP, launch_janitor). Ожидания, которые
сменились, и почему: (7) ждёт «В КОРЗИНУ: 1» вместо «УДАЛЕНО: 1»; (18) (19) (20) (23) идут с нехваткой места
(удаление насовсем); подставные каталоги стареют целиком, вместе с файлами и соединениями внутри (иначе их
держит признак ①); (21) ищет строку плана по имени в её начале. Случаи нехватки места — bite-stand-pressure.py.

    python bite-stand-cleanup.py
    python bite-stand-cleanup.py --break <имя>        # имена — в --help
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
import importlib.util
from pathlib import Path

import mezo_stand  # noqa: E402 — уборка временного каталога, которая не молчит об отказе (карточка #817)

# ⚡ Утилита грузится С ДИСКА, а не пересказывается: копия признака в приёмке
# сходится с продуктом в день написания и расходится с ним молча.
_spec = importlib.util.spec_from_file_location(
    "janitor_under_test", Path(__file__).with_name("janitor-stands.py"))
LIVE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(LIVE)

HERE = Path(__file__).resolve().parent
JANITOR = HERE / "janitor-stands.py"
CASES = 0
OK = True
LONG_AGO = 72 * 3600
ROOT = None                              # свой временный каталог приёмки; заводит enter_own_temp()
TEMP_VARS = ("TMPDIR", "TEMP", "TMP")    # в этом порядке их читает tempfile.gettempdir()
HOME_VARS = ("MEZO_STAND_HOME", "MEZO_STAND_HOME_TEMP")   # дом стендов вызывающего
USER_HOME_VARS = ("HOME", "USERPROFILE")                  # домашний каталог: POSIX читает HOME, Windows — USERPROFILE

# ── уборка по сроку судит признаками (карточка #844), случаи (31)–(41) ──
MARKER = ".mezo_stand_kept"
SWEEP_STAMP = ".mezo_stand_sweep"
HOUR = 3600
DAY = 86400
SWEEP_ROLE = "ACCSWEEP"
SWEEP_SAID = "→ в Корзину (проверочная, вместо Корзины):"
# Среда вызывающего, которую подставной прогон уборки НЕ наследует: срок — по умолчанию помощника (48 ч), даже
# если приёмку запустили с MEZO_STAND_MAX_AGE_H=0; контур и роль — только те, что назвал случай
SWEEP_ENV_DROP = ("MEZO_KEEP_STANDS", "MEZO_SCRIPTS_ROOT", "MEZO_STAND_HOME", "MEZO_STAND_HOME_TEMP",
                  "MEZO_STAND_MAX_AGE_H", "MEZO_STAND_TEST_BIN", "MEZO_STAND_TEST_BIN_MB", "MEZO_CONTAINER",
                  "MEZO_ROLE")
# Подставной прогон: первый new() — уборка по сроку во временной папке случая
JUDGE_CODE = ("# -*- coding: utf-8 -*-\n"
              "import sys\n"
              "import mezo_stand\n"
              "r = mezo_stand.new('jprobe-judge-')\n"
              "(r / 'data.txt').write_text('x', encoding='utf-8')\n"
              "print('STAND=' + str(r), flush=True)\n"
              "sys.exit(mezo_stand.finish(%d))\n")

# Нарочные поломки уборки по сроку: замены в копии mezo_stand.py. Каждая заменяемая строка обязана встретиться
# ровно один раз — иначе помощник менялся, и приёмку надо править, а не гадать.
BREAKS = {
    # проверка признаков выключена: каждый стенд старше срока — в Корзину.
    # Место поломки сменилось в части 3 карточки 806: суд один на уборку по сроку, janitor-stands.py и уборку
    # прежнего провала (judge_stands), и строка суда передаёт ещё час конца прежнего прогона (run_ended).
    # Прежнее место: "        reasons = needed_signs(p, now=now, texts=texts)"; ожидаемые провалы не менялись
    "signs-off": [("        reasons = needed_signs(p, now=now, texts=texts, run_ended=(run_ended or {}).get(p))",
                   "        reasons = []")],
    # сверки чужого контура нет: стенд другого контура судится как свой
    "foreign-off": [("        if theirs and _real(theirs) != own:", "        if False:")],
    # есть ли контур из метки, не проверяется: любой другой контур — чужой, даже удалённый (возврат PROTO В1)
    "alive-check-off": [("            alive = _container_alive(theirs)", "            alive = True")],
    # непрочитанная база сведена к «данных нет»: признаки ② и ③ судятся по пустым текстам
    "unread-as-empty": [('            unread = "; ".join(e.errors)', "            texts = ([], [])")],
    # признак ① видит только верхний уровень стенда: правка в подкаталоге не замечается
    "deep-edit-ignored": [("                stack.append(entry.path)", "                pass")],
    # ── замечания Р1–Р3 приёмщика части 2 (часть 3 карточки 806), случаи (42)–(44) ──
    # Р1: ошибка разбора метки ОДНОГО стенда роняет всю уборку по сроку (как до правки)
    "marker-error-fatal": [("        except (ValueError, OSError) as e:      # Р1: метка ОДНОГО стенда не "
                            "разбирается — только он остаётся",
                            "        except ZeroDivisionError as e:")],
    # Р2: «узнать не удалось» не поднимается наверх — уходит в «и ещё K» за нужными
    "unsure-not-first": [("    spared.sort(key=lambda item: 0 if _unsure(item[1]) else 1)", "    pass")],
    # Р3: при непрочитанной базе стенды чужого контура посчитаны в хвосте, но не названы
    "unread-foreign-unnamed": [("        spared = list(foreign) + list(unknown)", "        spared = list(unknown)")],
}
# 📋 ОЖИДАЕМЫЕ ПРОВАЛЫ КАЖДОЙ ПОЛОМКИ — записаны ДО первого прогона. Расхождение с прогоном не исправляется
# молча: запись остаётся, рядом пишется, что дал прогон и почему.
BREAK_FAILS = {
    # (43) дописан ДО прогона, часть 3 карточки 806, Р2: без признаков шесть нужных уходят в Корзину
    "signs-off": ["(31)", "(32)", "(33)", "(34)", "(38)", "(40)", "(43)"],
    # (41) прибавлен возвратом PROTO В1 ДО прогона: без сверки чужой стенд существующего контура судится как
    # свой и уходит в Корзину — вторая половина (41).
    # (42) (43) (44) дописаны ДО прогона, часть 3 карточки 806, Р1–Р3: без сверки контура метка с нулевым байтом
    # не доходит до проверки контура и стенд уходит в Корзину (42); стенд, о контуре которого узнать не удалось,
    # судится как свой и уходит в Корзину (43); чужой стенд при непрочитанной базе становится «нужным» без
    # имени, и хвост «чужого контура» пропадает (44)
    "foreign-off": ["(36)", "(41)", "(42)", "(43)", "(44)"],
    # (44) дописан ДО прогона, часть 3 карточки 806, Р3: база читается как пустая — свои стенды уходят в Корзину
    "unread-as-empty": ["(39)", "(44)"],
    "deep-edit-ignored": ["(34)", "(38)"],
    # записано до первого прогона (41).
    # (42) (43) дописаны ДО прогона, часть 3 карточки 806, Р1–Р2: любой другой контур «есть» — метка с нулевым
    # байтом названа чужим контуром, а не «узнать не удалось» (42); стенд с контуром, о котором узнать не
    # удалось, назван просто чужим и уходит в «и ещё 2» (43)
    "alive-check-off": ["(41)", "(42)", "(43)"],
    # записаны ДО первого прогона, часть 3 карточки 806, Р1–Р3
    "marker-error-fatal": ["(42)"],
    "unsure-not-first": ["(43)"],
    "unread-foreign-unnamed": ["(44)"],
}
SWEEP_CASE_IDS = [f"({n})" for n in range(31, 45)]


RESULTS: list[tuple[str, bool]] = []      # (номер случая «(N)», прошёл ли) — для сверки с BREAK_FAILS


def case(title, ok, detail):
    global CASES, OK
    CASES += 1
    OK &= bool(ok)
    number = re.match(r"\(\d+\)", title)
    RESULTS.append((number.group(0) if number else title, bool(ok)))
    print(f"{'OK ' if ok else 'RED'} {title}\n    {detail}")
    return ok


def run_probe(body, env_extra=None, helper=None):
    """Подставная проверка: заводит каталог помощником и завершается как велено."""
    helper = helper or (HERE / "mezo_stand.py")
    d = Path(tempfile.mkdtemp(prefix="probe-host-"))
    shutil.copy2(helper, d / "mezo_stand.py")
    head = (
        "# -*- coding: utf-8 -*-\n"
        "import sys\n"
        "import mezo_stand\n"
        "root = mezo_stand.new('probe-stand-')\n"
        "(root / 'marker.txt').write_text('x', encoding='utf-8')\n"
        "print('STAND=' + str(root))\n"
    )
    (d / "probe.py").write_text(head + body, encoding="utf-8")
    base = dict(os.environ)
    base.pop("MEZO_KEEP_STANDS", None)
    for name in HOME_VARS:       # стенд подставной проверки — в каталоге приёмки, а не в доме вызывающего
        base.pop(name, None)
    base.update(env_extra or {})
    p = subprocess.run([sys.executable, "probe.py"], cwd=d, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", env=child_env(ROOT, base))
    out = (p.stdout or "") + (p.stderr or "")
    m = re.search(r"STAND=(.+)", out)
    stand = Path(m.group(1).strip()) if m else None
    mezo_stand.remove_tree(d)
    return stand, out, p.returncode


def inside_root(path) -> bool:
    """Лежит ли path внутри временного каталога приёмки (сам каталог — тоже «внутри»)."""
    if ROOT is None or not str(path):
        return False
    root = os.path.normcase(os.path.realpath(ROOT))
    try:
        return os.path.commonpath([os.path.normcase(os.path.realpath(path)), root]) == root
    except ValueError:               # разные диски
        return False


def own_home():
    """Домашний каталог приёмки — внутри её временного каталога (заводит enter_own_temp)."""
    return ROOT / "own-home"


def child_env(temp, base=None):
    """Среда дочернего процесса: его временный каталог — temp, и temp обязан лежать в каталоге приёмки.

    Карточка #800. Утилита уборки без --temp-dir идёт по tempfile.gettempdir(), помощник заводит стенды
    там же. Пока дочерний процесс получал среду вызывающего, уборку в каталоге приёмки держал один
    аргумент; сломанная копия со снятой проверкой имени, потеряв его, удаляла бы во временной папке
    машины — навсегда, мимо Корзины. Каталог снаружи — отказ ДО запуска, а не запуск наудачу.
    Домашний каталог дочернего процесса (HOME, USERPROFILE) — всегда дом приёмки внутри того же каталога.
    """
    if not inside_root(temp):
        # выход текстом оставлен: случай (28) ловит этот SystemExit и узнаёт отказ по словам из текста e.code
        sys.exit(f"НЕ ЗАПУСТИЛАСЬ: дочерний процесс получил бы временный каталог ВНЕ каталога приёмки — "
                 f"{temp} (каталог приёмки: {ROOT})")
    env = dict(os.environ if base is None else base, PYTHONIOENCODING="utf-8")
    for name in TEMP_VARS:
        env[name] = str(temp)
    for name in USER_HOME_VARS:      # дом дочернего процесса — дом приёмки, что бы ни лежало в base
        env[name] = str(own_home())
    return env


# Часть 3 карточки 806: утилита уборки переносит ненужное в Корзину, а при нехватке места на диске удаляет
# насовсем. Её запуск в приёмке получает каталог вместо Корзины (MEZO_STAND_TEST_BIN, рядом с её временным
# каталогом — внутри каталога приёмки) и подставной замер: диск (MEZO_STAND_TEST_DISK_GB) — огромный, или
# нулевой, когда случаю нужна нехватка (short=True), выделенная память — 1 ГБ. Живые Корзина, диск и контур
# (MEZO_CONTAINER, пороги вызывающего) утилите приёмки не достаются.
JANITOR_ENV_DROP = ("MEZO_CONTAINER", "MEZO_STAND_MIN_FREE_GB", "MEZO_STAND_MAX_COMMIT_GB",
                    "MEZO_STAND_TEST_BIN_MB", "MEZO_STAND_TEST_DISK_GB", "MEZO_STAND_TEST_COMMIT_GB")


def launch_janitor(temp, *args, script=None, env=None, short=False):
    """Запустить утилиту уборки; temp — временный каталог её процесса (туда она идёт без --temp-dir).
    short — подставной диск с нехваткой места (удаление насовсем); иначе места вдоволь (перенос в Корзину)."""
    base = dict(os.environ if env is None else env)
    for name in JANITOR_ENV_DROP:
        base.pop(name, None)
    bin_dir = Path(f"{temp}-bin")
    if not inside_root(bin_dir):
        mezo_stand.refuse(f"НЕ ЗАПУСТИЛАСЬ: каталог вместо Корзины утилиты — ВНЕ каталога приёмки: {bin_dir} "
                          f"(каталог приёмки: {ROOT})")
    base["MEZO_STAND_TEST_BIN"] = str(bin_dir)
    base["MEZO_STAND_TEST_DISK_GB"] = "0" if short else "1000000"
    base["MEZO_STAND_TEST_COMMIT_GB"] = "1"
    p = subprocess.run([sys.executable, str(script or JANITOR), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=child_env(temp, base))
    return (p.stdout or "") + (p.stderr or ""), p.returncode


def janitor(sandbox, tools, *extra, script=None, env=None, short=False):
    """Обычный запуск: искать в sandbox. Каталог назван дважды — аргументом и средой: потеря одного
    из двух не выводит уборку из каталога приёмки."""
    return launch_janitor(sandbox, "--temp-dir", str(sandbox), "--tools-dir", str(tools), *extra,
                          script=script, env=env, short=short)


def load(path, name):
    """Загрузить утилиту ВМЕСТЕ с mezo_stand.py из её каталога: список начал имён она берёт оттуда,
    и нарочная поломка помощника обязана до неё дойти. Без этого import взял бы уже загруженный
    помощник рядом с приёмкой — и поломка молча не действовала бы."""
    folder = str(Path(path).parent)
    saved = sys.modules.pop("mezo_stand", None)
    sys.path.insert(0, folder)
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(folder)
        sys.modules.pop("mezo_stand", None)
        if saved is not None:
            sys.modules["mezo_stand"] = saved
    return mod


def broken_copy(holder, needle, replacement):
    """Копия утилиты с одной нарочной поломкой — в ней самой или в её mezo_stand.py (список начал имён
    и размер стенда живут там с этапа Э6). Оба файла едут в свой каталог: утилита берёт соседа оттуда.
    Места нет или их больше одного на оба файла — громкий отказ, а не тихий пропуск."""
    sources = {name: (HERE / name).read_text(encoding="utf-8") for name in (JANITOR.name, "mezo_stand.py")}
    found = sum(text.count(needle) for text in sources.values())
    if found != 1:
        print(f"ПРИЁМКА НЕ СОСТОЯЛАСЬ: место для нарочной поломки найдено {found} раз в {JANITOR.name} "
              f"и mezo_stand.py вместе (нужно ровно 1) — утилита менялась, правь приёмку:\n    {needle!r}",
              file=sys.stderr)
        sys.exit(mezo_stand.finish(1))   # сломана сама приёмка, а не среда — потому не код 2
    folder = holder / f"broken-{abs(hash(needle)) % 10**6}"
    folder.mkdir(exist_ok=True)
    for name, text in sources.items():
        (folder / name).write_text(text.replace(needle, replacement, 1), encoding="utf-8")
    return folder / JANITOR.name


def old_dirs(root, *names, age=LONG_AGO):
    """Подставная временная папка: каталоги с копией внутри и датой давностью age секунд
    (по умолчанию трое суток). Копия внутри стареет вместе с каталогом (часть 3 карточки 806): утилита
    судит признак ① «правка внутри за последний час», и свежая копия держала бы каждый такой каталог."""
    root.mkdir(parents=True, exist_ok=True)
    when = time.time() - age
    for n in names:
        d = root / n
        d.mkdir()
        (d / "copy.db").write_bytes(b"x" * 1024)
        os.utime(d / "copy.db", (when, when))
        os.utime(d, (when, when))
    return root


def age_link_itself(link, seconds_ago):
    """Состарить САМУ ссылку или соединение каталогов, а не цель (образец — age_link в bite-stand-keep-last.py):
    признак ① смотрит час каждой записи стенда, и свежее соединение держало бы стенд. Вернёт False, если не вышло."""
    when = time.time() - seconds_ago
    if os.name != "nt":
        try:
            os.utime(link, (when, when), follow_symlinks=False)
            return True
        except (NotImplementedError, OSError):
            return False
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                              wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    k.CreateFileW.restype = ctypes.c_void_p
    k.SetFileTime.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    k.SetFileTime.restype = wintypes.BOOL
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    # 0x100 FILE_WRITE_ATTRIBUTES · 7 — общий доступ на всё · 3 OPEN_EXISTING ·
    # 0x02000000 FILE_FLAG_BACKUP_SEMANTICS | 0x00200000 FILE_FLAG_OPEN_REPARSE_POINT (саму ссылку)
    h = k.CreateFileW(str(link), 0x100, 7, None, 3, 0x02000000 | 0x00200000, None)
    if h is None or h == ctypes.c_void_p(-1).value:
        return False
    ticks = int((when + 11644473600) * 10 ** 7)
    ft = wintypes.FILETIME(ticks & 0xFFFFFFFF, ticks >> 32)
    ok = k.SetFileTime(h, None, ctypes.byref(ft), ctypes.byref(ft))
    k.CloseHandle(h)
    return bool(ok)


def link_dir(target, link):
    """Соединение каталогов: на Windows — junction (такие делает bite-stand-keep-last.py), иначе ссылка."""
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(Path(target).resolve()), str(Path(link).resolve()))
    else:
        os.symlink(target, link, target_is_directory=True)


def enter_own_temp():
    """Перенести приёмку в свой временный каталог: её собственные mkdtemp и среду дочерних процессов."""
    global ROOT
    saved = {name: os.environ.get(name) for name in TEMP_VARS + USER_HOME_VARS}
    ROOT = Path(os.path.realpath(tempfile.mkdtemp(prefix="bite-stand-cleanup-")))
    own_home().mkdir()
    for name in TEMP_VARS:
        os.environ[name] = str(ROOT)
    for name in USER_HOME_VARS:      # правило deliberate-break-sandbox-env ②: дом — тоже свой, до первого запуска
        os.environ[name] = str(own_home())
    tempfile.tempdir = None          # tempfile запомнил прежнюю папку при первом вызове — пусть прочтёт новую
    if not inside_root(tempfile.gettempdir()):
        got, root = tempfile.gettempdir(), ROOT
        leave_own_temp(saved)        # заведённый каталог у вызывающего не оставляем
        mezo_stand.refuse(f"НЕ ЗАПУСТИЛАСЬ: приёмка не перешла в свой временный каталог — tempfile отдаёт "
                          f"{got}, а не {root}")
    if not inside_root(os.path.expanduser("~")):
        got, root = os.path.expanduser("~"), ROOT
        leave_own_temp(saved)
        mezo_stand.refuse(f"НЕ ЗАПУСТИЛАСЬ: приёмка не перешла в свой домашний каталог — он читается как "
                          f"{got}, а не внутри {root}")
    return saved


def leave_own_temp(saved):
    """Вернуть среду и убрать свой каталог — по точному пути, без обхода соседей.
    Вернёт False, если каталог остался на диске."""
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
    if Path(root).exists():          # ignore_errors молчит о занятом файле — остаток называем вслух
        print(f"RED свой временный каталог приёмки НЕ УБРАН: {root}\n"
              f"    он остался у вызывающего: найди, что его держит (открытый файл, живой процесс), "
              f"и убери сам")
        return False
    return True


def main():
    ap = argparse.ArgumentParser(description="приёмка уборки временных каталогов проверок (mezo_stand.py, "
                                             "janitor-stands.py)")
    ap.add_argument("--break", dest="break_name", choices=sorted(BREAKS),
                    help="нарочная поломка уборки по сроку: гоняются только случаи (31)–(44) на копии "
                         "mezo_stand.py с этой поломкой; ожидаемые провалы — BREAK_FAILS")
    a = ap.parse_args()
    saved = enter_own_temp()
    verdict = None
    try:
        if a.break_name:
            verdict = run_break(a.break_name)
            code = 1
        else:
            code = run_cases()
    finally:
        cleaned = leave_own_temp(saved)
    # Строка исхода — ОДНА и печатается ПОСЛЕ уборки своего каталога (карточка #802, замечание TAXO).
    # Прежде «ПРОЙДЕНА» печаталась до уборки, и при неубранном каталоге ниже появлялась «ПРОВАЛЕНА»:
    # две противоречащие строки в одном выводе, и читатель, обрезавший вывод, видел первую.
    if not cleaned:
        print(f"ПРИЁМКА ПРОВАЛЕНА — свой временный каталог не убран (строка выше); случаев {CASES}")
        return 1
    if verdict is not None:
        print(f"{verdict} — случаев {CASES}")
        return code
    print(f"{'ПРИЁМКА ПРОЙДЕНА' if code == 0 else 'ПРИЁМКА ПРОВАЛЕНА'} — случаев {CASES}")
    return code


def run_break(name):
    """Случаи (31)–(44) на копии помощника с нарочной поломкой name. → строка исхода для main()."""
    print("=" * 78)
    print(f"ПРИЁМКА: уборка по сроку на нарочной поломке «{name}» — ждём провала РОВНО "
          f"{' '.join(BREAK_FAILS[name])} (записано в BREAK_FAILS до прогона)")
    print("=" * 78)
    helper = apply_break(name, ROOT / "broken-844")
    print(f"помощник под испытанием: {helper}")
    sweep_cases(helper)
    failed = [n for n, ok in RESULTS if not ok]
    print("\n" + "=" * 78)
    if set(failed) == set(BREAK_FAILS[name]):
        return f"НАРОЧНАЯ ПОЛОМКА «{name}»: ожидание ПОДТВЕРДИЛОСЬ — провалены ровно {' '.join(failed)}"
    return (f"НАРОЧНАЯ ПОЛОМКА «{name}»: ожидание НЕ ПОДТВЕРДИЛОСЬ — ждали {' '.join(BREAK_FAILS[name])}, "
            f"провалены {' '.join(failed) or 'ничего'}")


def apply_break(name, dest):
    """Копия mezo_stand.py с заменами поломки name. Место не найдено или найдено не один раз — громкий отказ."""
    src = (HERE / "mezo_stand.py").read_text(encoding="utf-8")
    for old, new in BREAKS[name]:
        if src.count(old) != 1:
            mezo_stand.refuse(f"НЕ ЗАПУСТИЛАСЬ: место нарочной поломки «{name}» встречается {src.count(old)} раз вместо "
                              f"одного — помощник менялся, правь приёмку:\n    {old!r}")
        src = src.replace(old, new, 1)
    dest.mkdir(parents=True, exist_ok=True)
    broken = dest / "mezo_stand.py"
    broken.write_text(src, encoding="utf-8")
    return broken


def run_cases():
    print("=" * 78)
    print("ПРИЁМКА: уборка временных каталогов проверок")
    print("=" * 78)

    # (1) успех — каталог убран
    st, out, rc = run_probe("sys.exit(mezo_stand.finish(0))")
    reported = "убрано временных каталогов: 1" in out
    case("(1) прогон УСПЕШЕН — каталог убран",
         st is not None and not st.exists() and reported,
         f"код {rc} · каталог существует: {st.exists() if st else '-'} · "
         f"отчёт об уборке напечатан: {'да' if reported else 'НЕТ'}")

    # (2) провал — каталог СОХРАНЁН и путь НАПЕЧАТАН
    st, out, rc = run_probe("sys.exit(mezo_stand.finish(1))")
    kept = st is not None and st.exists()
    printed = st is not None and str(st) in out and "СОХРАНЕНЫ" in out
    case("(2) прогон ПРОВАЛИЛСЯ — каталог сохранён, путь напечатан",
         kept and printed and "прогон провалился" in out,
         f"код {rc} · каталог на месте: {kept} · путь в выводе: {printed}")
    if st and st.exists():
        mezo_stand.remove_tree(st)

    # (3) падение без объявления исхода — каталог СОХРАНЁН
    st, out, rc = run_probe("raise SystemExit('упало до объявления исхода')")
    kept = st is not None and st.exists()
    case("(3) упал, не объявив исход — каталог сохранён (неизвестность = провал)",
         kept and "не объявлен" in out,
         f"код {rc} · каталог на месте: {kept} · "
         f"причина названа: {'да' if 'не объявлен' in out else 'НЕТ'}")
    if st and st.exists():
        mezo_stand.remove_tree(st)

    # (4) успех, но велено сохранять — каталог СОХРАНЁН
    st, out, rc = run_probe("sys.exit(mezo_stand.finish(0))", {"MEZO_KEEP_STANDS": "1"})
    kept = st is not None and st.exists()
    case("(4) успех + MEZO_KEEP_STANDS=1 — каталог всё равно сохранён",
         kept and "MEZO_KEEP_STANDS" in out,
         f"каталог на месте: {kept}")
    if st and st.exists():
        mezo_stand.remove_tree(st)

    # (5) НАРОЧНАЯ ПОЛОМКА: убирать всегда => случай (2) обязан провалиться
    broken_dir = Path(tempfile.mkdtemp(prefix="probe-broken-"))
    src = (HERE / "mezo_stand.py").read_text(encoding="utf-8")
    needle = "    why = keep_reason()"
    if needle not in src:
        print("ПРИЁМКА НЕ СОСТОЯЛАСЬ: место для нарочной поломки не найдено — "
              "помощник менялся, правь приёмку", file=sys.stderr)
        sys.exit(mezo_stand.finish(1))   # сломана сама приёмка, а не среда — потому не код 2
    broken = broken_dir / "mezo_stand.py"
    broken.write_text(src.replace(needle, "    why = None", 1), encoding="utf-8")
    st, out, rc = run_probe("sys.exit(mezo_stand.finish(1))", helper=broken)
    caught = not (st is not None and st.exists())
    case("(5) НАРОЧНАЯ ПОЛОМКА (убирать всегда) — приёмка обязана это заметить",
         caught,
         "поломанный помощник убрал каталог даже при провале => случай (2) на нём провалился бы"
         if caught else
         "ПРИЁМКА СЛЕПА: поломанный помощник ведёт себя как целый — случай (2) ничего не доказывает")
    mezo_stand.remove_tree(broken_dir)
    if st and st.exists():
        mezo_stand.remove_tree(st)

    # обстановка для утилиты уборки
    sandbox = Path(tempfile.mkdtemp(prefix="probe-temp-"))
    tools = Path(tempfile.mkdtemp(prefix="probe-tools-"))
    (tools / "fake-check.py").write_text(
        'import tempfile\nd = tempfile.mkdtemp(prefix="jprobe-oldstand-")\n', encoding="utf-8")
    old = sandbox / "jprobe-oldstand-aaaaaa"
    old.mkdir()
    (old / "copy.db").write_bytes(b"x" * 4096)
    long_ago = time.time() - LONG_AGO
    # копия внутри стареет вместе с каталогом (часть 3 карточки 806): утилита судит признак ① «правка внутри за
    # последний час», и свежая копия держала бы старый каталог — (7) проверял бы признак, а не порог возраста
    os.utime(old / "copy.db", (long_ago, long_ago))
    os.utime(old, (long_ago, long_ago))
    young = sandbox / "jprobe-oldstand-bbbbbb"
    young.mkdir()

    # (6) показ НЕ удаляет
    out, rc = janitor(sandbox, tools)
    case("(6) утилита уборки БЕЗ --apply — показывает, но не удаляет",
         old.exists() and young.exists() and "ПОКАЗ, НЕ УДАЛЕНИЕ" in out and "подпадает: 1" in out,
         f"старый каталог на месте: {old.exists()} · молодой на месте: {young.exists()}")

    # (7) --apply убирает ТОЛЬКО старое.
    #     Ожидание сменилось в части 3 карточки 806 (правило stand-lives-while-needed: ненужное — обычно в Корзину):
    #     без нехватки места на диске --apply переносит в Корзину, а не удаляет насовсем. Прежде ждали «УДАЛЕНО: 1»
    out, rc = janitor(sandbox, tools, "--apply")
    case("(7) утилита уборки С --apply — убрала старое в Корзину (места на диске вдоволь), не тронула молодое",
         not old.exists() and young.exists() and "В КОРЗИНУ: 1" in out,
         f"старый убран: {not old.exists()} · молодой уцелел: {young.exists()}")

    # (8) ноль под порогом печатается СЛОВОМ
    out, rc = janitor(sandbox, tools)
    case("(8) под порог никто не подпал — сказано словом НОЛЬ, а не тишиной",
         "НОЛЬ" in out and "Ни один каталог не старше порога" in out,
         "иначе прогон, ничего не удаливший, читался бы как успешная уборка")

    # (9) начал имён нет — громкий отказ, а не тихое «удалено 0»
    empty_tools = Path(tempfile.mkdtemp(prefix="probe-empty-"))
    (empty_tools / "nothing.py").write_text("x = 1\n", encoding="utf-8")
    out, rc = janitor(sandbox, empty_tools, "--apply")
    case("(9) начал имён в исходниках нет — громкий отказ, а не тихое «удалено 0»",
         rc == 2 and "НЕ ЗАПУСТИЛАСЬ" in out and young.exists(),
         f"код {rc} · отказ назван: {'да' if 'НЕ ЗАПУСТИЛАСЬ' in out else 'НЕТ'}")

    # (10) 🩸 УТИЛИТА САМА НАХОДИТ ВСЕ КАТАЛОГИ ИНСТРУМЕНТОВ, А НЕ ОДИН СВОЙ.
    #      Замер PROTO 2026-08-24 16:43 UTC: каталогов в контуре ДВА, и во втором лежали
    #      7 начал имён, которых не было в первом, — среди них `gordi-src-`, по которому
    #      накопилось 245 каталогов на 0.31 ГБ. Из одного каталога утилита видела 89,
    #      из обоих — 338.
    #      ⚖️ Указать второй можно было и руками, но тогда полнота уборки держалась бы
    #      ПАМЯТЬЮ зовущего: забыл — утилита честно скажет «убрано», умолчав, что смотрела
    #      в половину мест. Свойство должно проверяться, иначе оно держится случайно.
    # ГРУППА F, карточка #659 / разбор COORD (карточка #288, 27.08): LIVE загружена рядом
    # с ЭТОЙ приёмкой (vnext/prototype в пакете). У живого Atlas janitor-stands.py лежит
    # в vnext-tools ПРЯМО ПОД корнем контура, и рядом с корнем — .mezosync/scripts: два
    # места. В пакете аналог лежит в vnext/prototype — на уровень ГЛУБЖЕ, и над ним нет
    # .mezosync/scripts НИ У vnext, НИ У корня пакета: не дефект пакета, а другая раскладка
    # (доказано чтением: pw-F не несёт .mezosync ни в vnext/, ни в корне). Проверять
    # «находит ли код второй каталог» ПАМЯТЬЮ о разложении живой машины — значит держать
    # приёмку на угаданном пути, который в пакете не существует.
    # ⇒ свойство проверяем ПОСТРОЕНИЕМ: копируем janitor-stands.py БЕЗ ПРАВОК на
    # синтетическое место той же ФОРМЫ, что живой контур (свой каталог + СОСЕДНИЙ
    # .mezosync/scripts НАД ним), и зовём те же функции у копии. Так проверка держится
    # формой, которую ищет код, а не случайной раскладкой пакета или живой машины —
    # и остаётся честной в обоих контурах.
    synth = Path(tempfile.mkdtemp(prefix="janitor-topology-"))
    try:
        own_synth = synth / "vnext-tools"
        own_synth.mkdir(parents=True)
        shutil.copy2(JANITOR, own_synth / "janitor-stands.py")
        # список начал имён утилита берёт у mezo_stand.py — он лежит рядом, как в живом vnext-tools
        shutil.copy2(HERE / "mezo_stand.py", own_synth / "mezo_stand.py")
        # сосед по СВОЕМУ каталогу (как остальные ~270 bite-*.py рядом с janitor-stands.py
        # в живом vnext-tools) — чтобы «из своего» тоже было НЕ ноль, а не только «из всех»
        (own_synth / "bite-fake-check.py").write_text(
            'import tempfile\nd = tempfile.mkdtemp(prefix="jprobe-svoi-check-")\n', encoding="utf-8")
        neighbor_synth = synth / ".mezosync" / "scripts"
        neighbor_synth.mkdir(parents=True)
        (neighbor_synth / "fake-check.py").write_text(
            'import tempfile\nd = tempfile.mkdtemp(prefix="jprobe-synth-check-")\n', encoding="utf-8")

        SYNTH = load(own_synth / "janitor-stands.py", "janitor_synth")
        from_own, _ = SYNTH.prefixes_from_sources(SYNTH.TOOLS_DIR)
        dirs = SYNTH.tool_dirs()
        from_all, _ = SYNTH.prefixes_from_sources(dirs)
        case("(10) утилита сама находит ВСЕ каталоги инструментов, а не только свой "
             "(синтетическая раскладка формы живого контура: свой + сосед .mezosync/scripts)",
             len(dirs) > 1 and len(from_all) > len(from_own),
             f"каталогов найдено {len(dirs)} · начал имён из своего {len(from_own)}, "
             f"из всех {len(from_all)} — полнота уборки не должна держаться памятью зовущего")
    finally:
        mezo_stand.remove_tree(synth)

    # (11) ВСТРЕЧНЫЙ к (10): названо ЯВНО — берём названное, а не «всё, что нашли».
    #      Иначе указание пути ничего не значило бы, и случай (9) стал бы недостижим.
    only_empty, _ = LIVE.prefixes_from_sources([empty_tools])
    case("(11) ВСТРЕЧНЫЙ: названный каталог берётся ровно один, поиск не подмешивается",
         not only_empty,
         "иначе явное указание пути перестало бы значить что-либо, а отказ (9) "
         "стал бы недостижим")

    for d in (sandbox, tools, empty_tools):
        mezo_stand.remove_tree(d)

    new_cases()
    skip_cases()
    sweep_cases(HERE / "mezo_stand.py")
    covered = [n for n in SWEEP_CASE_IDS if any(n in fails for fails in BREAK_FAILS.values())]
    print(f"\nнарочные поломки уборки по сроку (--break): "
          + " · ".join(f"{name} → {' '.join(fails)}" for name, fails in BREAK_FAILS.items())
          + f" · без поломки (контрольные): {' '.join(n for n in SWEEP_CASE_IDS if n not in covered) or 'нет'}")

    print("\n" + "=" * 78)
    return 0 if OK else 1        # строку исхода печатает main() — после уборки своего каталога


def new_cases():
    """(12)–(20): правка карточки #657; (21)–(23) — правка С2 этапа Э6. Каждый случай гоняется на целой утилите и на копии
    с СВОЕЙ нарочной поломкой; на поломке он обязан провалиться, иначе случай ничего не доказывает.

    ⚠️ Все начала имён в строках-примерах этого файла — с корнем «jprobe-». Уборщик читает
    и этот файл как исходник проверки (строка-пример для него неотличима от вызова), и пример
    вида «plain-» стал бы началом, подходящим к чужим каталогам живой временной папки
    (замечание OPSSRE З2, карточка #657, 10.10). Под «jprobe-» живых каталогов нет."""
    work = Path(tempfile.mkdtemp(prefix="janitor-657-"))
    try:
        # исходники подставных проверок
        tools = work / "tools"
        tools.mkdir()
        (tools / "jprobe-fstr-check.py").write_text(
            'import tempfile\nn = 1\nd = tempfile.mkdtemp(prefix=f"jprobe-fstr-{n}-")\n', encoding="utf-8")
        (tools / "comment-check.py").write_text(
            "import tempfile\n"
            '# d = tempfile.mkdtemp(prefix="jprobe-commented-")\n'
            'x = 1  # import mezo_stand; mezo_stand.new("jprobe-trailing-")\n'
            'd = tempfile.mkdtemp(prefix="jprobe-hash#inside-")\n', encoding="utf-8")
        (tools / "jprobe-plain-check.py").write_text(
            'import tempfile\nd = tempfile.mkdtemp(prefix="jprobe-plain-")\n', encoding="utf-8")

        def prefixes_of(script):
            mod = load(script, f"janitor_{abs(hash(str(script))) % 10**6}")
            found, _ = mod.prefixes_from_sources([tools])
            return found

        # (12) начало f-строки читается до первой подстановки
        def c12(script):
            found = prefixes_of(script)
            return "jprobe-fstr-" in found and "jprobe-plain-" in found, found
        ok, found = c12(JANITOR)
        bad, _ = c12(broken_copy(work, "    r'(?:[fF][\"\\']([^\"\\'{]+)|[\"\\']([^\"\\']+)[\"\\'])')",
                                 "    r'(?:[fF][\"\\']([^\"\\'{]+)(?!)|[\"\\']([^\"\\']+)[\"\\'])')"))
        case("(12) начало f-строки читается: prefix=f\"jprobe-fstr-{n}-\" даёт «jprobe-fstr-»; "
             "поломка «f-строка не читается» проваливает случай",
             ok and not bad,
             f"на целой: jprobe-fstr- {'есть' if 'jprobe-fstr-' in found else 'НЕТ'} · jprobe-plain- "
             f"{'есть' if 'jprobe-plain-' in found else 'НЕТ'} · на поломке случай "
             f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (13) комментарии не читаются, а «#» внутри строки — не комментарий
        def c13(script):
            found = prefixes_of(script)
            return ("jprobe-commented-" not in found and "jprobe-trailing-" not in found
                    and "jprobe-hash#inside-" in found), found
        ok, found = c13(JANITOR)
        bad, _ = c13(broken_copy(work, "    return \"\".join(lines)\n", "    return text\n"))
        case("(13) комментарий не даёт начала имени (целая строка и хвост строки), "
             "«#» внутри строки — не комментарий; поломка «комментарии читаются» проваливает случай",
             ok and not bad,
             f"на целой: jprobe-commented- {'взято — ОШИБКА' if 'jprobe-commented-' in found else 'не взято'} · "
             f"jprobe-trailing- {'взято — ОШИБКА' if 'jprobe-trailing-' in found else 'не взято'} · "
             f"jprobe-hash#inside- {'взято' if 'jprobe-hash#inside-' in found else 'НЕ взято — ОШИБКА'} · "
             f"на поломке {'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (14) начало, названное руками (--prefix), берётся; без него каталог не трогается
        def c14(script):
            sb = old_dirs(work / f"sb14-{abs(hash(str(script))) % 10**6}", "named-old-aaa")
            out0, _ = janitor(sb, tools, "--apply", script=script)
            untouched = (sb / "named-old-aaa").exists()
            out1, _ = janitor(sb, tools, "--prefix", "named-old-", "--apply", script=script)
            gone = not (sb / "named-old-aaa").exists()
            return untouched and gone and "названо руками" in out1, (untouched, gone)
        ok, (untouched, gone) = c14(JANITOR)
        bad, _ = c14(broken_copy(work, "    named = set(a.prefix)\n", "    named = set()\n"))
        case("(14) --prefix добавляет начало: без него каталог named-old- цел (встречный), "
             "с ним — удалён; поломка «--prefix пропускается» проваливает случай",
             ok and not bad,
             f"без --prefix цел: {untouched} · с --prefix удалён: {gone} · на поломке "
             f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (15) общий корень gordi не берётся ни при каком начале; соседи по началу — берутся
        def c15(script):
            sb = old_dirs(work / f"sb15-{abs(hash(str(script))) % 10**6}", "gordi", "gordi-src-zzz")
            out, _ = janitor(sb, tools, "--prefix", "gordi", "--apply", script=script)
            kept = (sb / "gordi").exists()
            neighbour_gone = not (sb / "gordi-src-zzz").exists()
            return kept and neighbour_gone and "не трогаю gordi" in out, (kept, neighbour_gone)
        ok, (kept, neighbour_gone) = c15(JANITOR)
        bad, _ = c15(broken_copy(work, 'RESERVED_NAMES = {"gordi"}\n', "RESERVED_NAMES = set()\n"))
        case("(15) каталог gordi (общий корень стендов) цел даже при начале «gordi», "
             "gordi-src-zzz удалён; поломка «нет запретных имён» проваливает случай",
             ok and not bad,
             f"gordi цел: {kept} · gordi-src-zzz удалён: {neighbour_gone} · на поломке "
             f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (16) короткое начало не берётся и называется
        def c16(script):
            sb = old_dirs(work / f"sb16-{abs(hash(str(script))) % 10**6}", "abc-foreign")
            out, _ = janitor(sb, tools, "--prefix", "ab", "--apply", script=script)
            kept = (sb / "abc-foreign").exists()
            return kept and "НЕ взяты (короче" in out, kept
        ok, kept = c16(JANITOR)
        bad, _ = c16(broken_copy(work, "MIN_PREFIX_LEN = 4\n", "MIN_PREFIX_LEN = 0\n"))
        case("(16) начало короче 4 знаков («ab») не берётся и названо — чужой каталог abc-foreign цел; "
             "поломка «порога длины нет» проваливает случай",
             ok and not bad,
             f"abc-foreign цел: {kept} · на поломке "
             f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (17) «молодой, но не новый»: каталог 2 ч при пороге 24 ч остаётся, 72 ч — уходит.
        #      Случай (7) судил пару «72 ч против только что созданного», и ошибка единиц
        #      порога между ними не видна: порог в минутах удалил бы всё старше 24 МИНУТ,
        #      в том числе стенды идущих сегодня прогонов (поломка OPSSRE О1, замечание З1).
        def c17(script):
            sb = old_dirs(work / f"sb17-{abs(hash(str(script))) % 10**6}", "jprobe-age-old")
            old_dirs(sb, "jprobe-age-2h", age=2 * 3600)
            janitor(sb, tools, "--prefix", "jprobe-age-", "--apply", script=script)
            young_kept = (sb / "jprobe-age-2h").exists()
            old_gone = not (sb / "jprobe-age-old").exists()
            return young_kept and old_gone, (young_kept, old_gone)
        ok, (young_kept, old_gone) = c17(JANITOR)
        bad, _ = c17(broken_copy(work, "    limit = a.older_than_hours * 3600\n",
                                 "    limit = a.older_than_hours * 60\n"))
        case("(17) каталог 2 ч при пороге 24 ч цел, 72 ч — удалён; поломка «порог в минутах» "
             "проваливает случай",
             ok and not bad,
             f"2 ч цел: {young_kept} · 72 ч удалён: {old_gone} · на поломке "
             f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (18) «освобождено» считает только удалённое целиком (замечание OPSSRE З3).
        #      Неудалённый каталог даёт открытый файл: Windows не удаляет открытое.
        #      Часть 3 карточки 806: насовсем утилита удаляет только при нехватке места на диске — случай идёт
        #      с подставным диском без места (short=True), файл 30 МБ стареет вместе с каталогом (признак ①).
        #      Занятый каталог теперь не трогается вовсе (пробное переименование) и так же назван «НЕ УДАЛОСЬ»
        if os.name != "nt":
            print("⚪ (18) не проверено: на этой системе открытый файл удалению не мешает — "
                  "неудачу удаления здесь не поставить")
        else:
            def c18(script):
                sb = old_dirs(work / f"sb18-{abs(hash(str(script))) % 10**6}",
                              "jprobe-busy-aaa", "jprobe-free-bbb")
                big = sb / "jprobe-busy-aaa" / "held.bin"
                big.write_bytes(b"x" * (30 * 1024 * 1024))   # 30 МБ — видно в сотых долях ГБ
                when = time.time() - LONG_AGO
                os.utime(big, (when, when))
                os.utime(sb / "jprobe-busy-aaa", (when, when))
                with open(big, "rb"):
                    out, _ = janitor(sb, tools, "--prefix", "jprobe-busy-", "--prefix", "jprobe-free-",
                                     "--apply", script=script, short=True)
                busy_left = (sb / "jprobe-busy-aaa").exists()
                return (busy_left and "НЕ УДАЛОСЬ: 1" in out and "освобождено 0.00 ГБ" in out), out
            ok, out = c18(JANITOR)
            bad, _ = c18(broken_copy(work, 'f"освобождено {freed / 1024 ** 3:.2f} ГБ"',
                                     'f"освобождено {gb:.2f} ГБ"'))
            line = next((s.strip() for s in out.splitlines() if "освобождено" in s), "строки нет")
            case("(18) «освобождено» — только по удалённым целиком: каталог с открытым файлом 30 МБ "
                 "не удалён и в сумму не вошёл; поломка «считать всё отобранное» проваливает случай",
                 ok and not bad,
                 f"на целой: {line} · на поломке "
                 f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # Соединение каталогов внутри старого стенда, указывающее НАРУЖУ. Такие соединения
        # в живой временной папке есть — их нарочно делает bite-stand-keep-last.py.
        # Часть 3 карточки 806: само соединение стареет вместе со стендом (признак ① смотрит час каждой записи).
        def stand_with_link(name, outside_bytes):
            sb = old_dirs(work / name, "jprobe-link-aaa")
            outside = work / f"{name}-outside"
            outside.mkdir()
            keep = outside / "keep.bin"
            keep.write_bytes(b"x" * outside_bytes)
            link_dir(outside, sb / "jprobe-link-aaa" / "link")
            age_link_itself(sb / "jprobe-link-aaa" / "link", LONG_AGO)
            when = time.time() - LONG_AGO   # соединение обновило дату стенда — вернуть
            os.utime(sb / "jprobe-link-aaa", (when, when))
            return sb, keep

        # (19) удаление стенда не трогает файлы снаружи: ошибка здесь стирает файлы ВНЕ
        #      временной папки (поломка OPSSRE О2, замечание З5). Часть 3 карточки 806: удаление насовсем —
        #      только при нехватке места, поэтому случай идёт с подставным диском без места (short=True)
        def c19(script):
            sb, keep = stand_with_link(f"sb19-{abs(hash(str(script))) % 10**6}", 1024)
            janitor(sb, tools, "--prefix", "jprobe-link-", "--apply", script=script, short=True)
            stand_gone = not (sb / "jprobe-link-aaa").exists()
            return stand_gone and keep.exists(), (stand_gone, keep.exists())
        ok, (stand_gone, kept) = c19(JANITOR)
        bad, _ = c19(broken_copy(work, "            shutil.rmtree(d, onerror=_force_writable)\n",
                                 "            for r, _ds, fs in os.walk(d, followlinks=True):\n"
                                 "                for f in fs:\n"
                                 "                    os.remove(os.path.join(r, f))\n"
                                 "            shutil.rmtree(d, onerror=_force_writable)\n"))
        case("(19) старый стенд с соединением каталогов наружу удалён, файл снаружи цел; "
             "поломка «удаление проходит по соединению» проваливает случай",
             ok and not bad,
             f"стенд удалён: {stand_gone} · файл снаружи цел: {kept} · на поломке "
             f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (20) размер стенда не считает файлы за соединением: rmtree их не удаляет, а os.walk
        #      на Windows соединение проходит (для os.path.islink оно не ссылка). Без отсечения
        #      стенд в 1 КБ с соединением на 30 МБ снаружи показывался бы как 30 МБ.
        if os.name != "nt":
            print("⚪ (20) не проверено: здесь os.walk ссылку и так не проходит — "
                  "поломке нечего ломать")
        else:
            # часть 3 карточки 806: «освободит» — у удаления насовсем, а оно бывает только при нехватке места
            def c20(script):
                sb, _ = stand_with_link(f"sb20-{abs(hash(str(script))) % 10**6}", 30 * 1024 * 1024)
                out, _ = janitor(sb, tools, "--prefix", "jprobe-link-", script=script, short=True)
                return "освободит 0.00 ГБ" in out, out
            ok, out = c20(JANITOR)
            # отсечение соединений стоит в mezo_stand.py дважды: у размера стенда и у счёта остатка после
            # уборки (карточка #817). Ломаем то, что у размера, — место берём вместе с заголовком его цикла
            bad, _ = c20(broken_copy(
                work,
                "    for top, dirs, files in os.walk(p, onerror=lambda _e: None):\n"
                "        dirs[:] = [x for x in dirs if not _is_link_path(os.path.join(top, x))]\n",
                "    for top, dirs, files in os.walk(p, onerror=lambda _e: None):\n"))
            line = next((s.strip() for s in out.splitlines() if "освободит" in s), "строки нет")
            case("(20) размер стенда без файлов за соединением каталогов: стенд 1 КБ, снаружи 30 МБ — "
                 "показ «освободит 0.00 ГБ»; поломка «подсчёт проходит соединение» проваливает случай",
                 ok and not bad,
                 f"на целой: {line} · на поломке "
                 f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (21) дата изменения из будущего — возраст ноль, а не «-1.0 ч» (С2 плана Э6). Смотрится и
        #      строка «Самому молодому», и перечень по --all: в перечень идёт возраст каждого каталога
        def c21(script):
            sb = old_dirs(work / f"sb21-{abs(hash(str(script))) % 10**6}", "jprobe-future-aaa", age=-3600)
            out_young, _ = janitor(sb, tools, "--prefix", "jprobe-future-", script=script)
            out_all, _ = janitor(sb, tools, "--prefix", "jprobe-future-", "--all", script=script)
            # часть 3 карточки 806: перечень стал планом «имя · ГБ · возраст · решение» — строка каталога
            # начинается его именем (прежде им кончалась: «   0.0 ч  jprobe-future-aaa»)
            listed = next((s for s in out_all.splitlines() if s.strip().startswith("jprobe-future-aaa ·")), "")
            ok = ("Самому молодому 0.0 ч" in out_young
                  and re.search(r"-\d+\.\d ч", out_young + out_all) is None
                  and re.search(r"\b0\.0 ч", listed) is not None)
            return ok, (out_young, listed)
        ok, (out_young, listed) = c21(JANITOR)
        bad, _ = c21(broken_copy(work, "            age = max(0.0, now - d.stat().st_mtime)   "
                                       "# дата из будущего — не «-0.0 ч», а ноль\n",
                                 "            age = now - d.stat().st_mtime\n"))
        young_line = next((s.strip() for s in out_young.splitlines() if "Самому молодому" in s), "строки нет")
        case("(21) каталог с датой из будущего: возраст 0.0 ч, а не отрицательный — в строке «Самому "
             "молодому» и в перечне --all; поломка «возраст без нижней границы» проваливает случай",
             ok and not bad,
             f"на целой: {young_line} · перечень: {listed.strip() or 'строки нет'} · на поломке "
             f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (22) показ называет срок автоуборки mezo_stand.py — из той же переменной, что и сама уборка:
        #      без переменной 48 ч, MEZO_STAND_MAX_AGE_H=6 — 6 ч, =0 — «выключена»
        def c22(script):
            sb = old_dirs(work / f"sb22-{abs(hash(str(script))) % 10**6}", "jprobe-auto-aaa")
            base = {k: v for k, v in os.environ.items() if k != "MEZO_STAND_MAX_AGE_H"}
            lines = []
            for value in (None, "6", "0"):
                env = dict(base) if value is None else dict(base, MEZO_STAND_MAX_AGE_H=value)
                out, _ = janitor(sb, tools, "--prefix", "jprobe-auto-", script=script, env=env)
                lines.append(next((s.strip() for s in out.splitlines() if "автоуборка" in s), "строки нет"))
            ok = ("старше 48 ч" in lines[0] and "Корзину" in lines[0] and "старше 6 ч" in lines[1]
                  and "выключена" in lines[2])
            return ok, lines
        ok, lines = c22(JANITOR)
        bad, _ = c22(broken_copy(work, "    auto = mezo_stand.max_age_hours()\n", "    auto = 48.0\n"))
        case("(22) показ называет срок автоуборки: без переменной 48 ч, MEZO_STAND_MAX_AGE_H=6 — 6 ч, "
             "=0 — выключена; поломка «срок впечатан» проваливает случай",
             ok and not bad,
             f"на целой: {' | '.join(lines)} · на поломке "
             f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (23) размер — os.lstat: ссылка на файл 30 МБ снаружи весит как ссылка, а не как файл
        #      (замечание OPSSRE 10.10, перенесено в Э6). Ссылку на файл Windows без прав
        #      разработчика не даёт — тогда случай не проверяется и это сказано
        probe_dir = work / "symlink-probe"
        probe_dir.mkdir()
        try:
            os.symlink(JANITOR, probe_dir / "l")
            can_link = True
        except (OSError, NotImplementedError):
            can_link = False
        if not can_link:
            print("⚪ (23) не проверено: ссылку на файл эта учётная запись создать не может "
                  "(Windows без прав разработчика) — разницы os.lstat и getsize здесь не поставить")
        else:
            def c23(script):
                tag = abs(hash(str(script))) % 10**6
                sb = old_dirs(work / f"sb23-{tag}", "jprobe-flink-aaa")
                big = work / f"sb23-{tag}-outside.bin"
                big.write_bytes(b"x" * (30 * 1024 * 1024))
                os.symlink(big, sb / "jprobe-flink-aaa" / "big.lnk")
                age_link_itself(sb / "jprobe-flink-aaa" / "big.lnk", LONG_AGO)   # признак ① (часть 3, 806)
                when = time.time() - LONG_AGO
                os.utime(sb / "jprobe-flink-aaa", (when, when))
                out, _ = janitor(sb, tools, "--prefix", "jprobe-flink-", script=script, short=True)
                return "освободит 0.00 ГБ" in out, out
            ok, out = c23(JANITOR)
            bad, _ = c23(broken_copy(work, "                total += os.lstat(os.path.join(top, name)).st_size\n",
                                     "                total += os.path.getsize(os.path.join(top, name))\n"))
            line = next((s.strip() for s in out.splitlines() if "освободит" in s), "строки нет")
            case("(23) размер стенда — os.lstat: ссылка на файл 30 МБ снаружи не входит в «освободит»; "
                 "поломка «размер по getsize» проваливает случай",
                 ok and not bad,
                 f"на целой: {line} · на поломке "
                 f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (45) Р4 (часть 3 карточки 806): стенды контура, который ЕСТЬ, но больше не запускается, по сроку не
        #      убирает никто — их уборка по сроку идёт только из того контура. Утилита при нехватке места называет
        #      их строкой на контур со счётом и ГБ, не трогая; свой стенд без признаков при этом удалён насовсем.
        #      Контур из метки — каталог приёмки с непустым файлом .mezosync/mezosync.db (так его узнаёт помощник)
        def c45(script):
            tag = abs(hash(str(script))) % 10**6
            sb = old_dirs(work / f"sb45-{tag}", "jprobe-other-aaa", "jprobe-other-bbb", "jprobe-mine-ccc")
            other = work / f"ctr45-{tag}"
            (other / ".mezosync").mkdir(parents=True)
            (other / ".mezosync" / "mezosync.db").write_bytes(b"x" * 64)
            for name in ("jprobe-other-aaa", "jprobe-other-bbb"):
                d = sb / name
                (d / MARKER).write_text(
                    f"script=C:/elsewhere/bite-x.py\nargs=[]\nroot=\nkind=failed\nstand={real(d)}\n"
                    f"reason=прогон провалился\nat=2026-10-10T00:00:00Z\nat_ts={time.time() - LONG_AGO!r}\n"
                    f"container={real(other)}\n", encoding="utf-8")
                age_tree(d, LONG_AGO)
            out, _ = janitor(sb, tools, "--prefix", "jprobe-other-", "--prefix", "jprobe-mine-", "--apply",
                             script=script, short=True)
            line = next((s for s in out.splitlines() if s.startswith("🏠")), "")
            want = f"🏠 чужого контура {real(other)}: 2 стендов, "
            ok = (line.startswith(want) and line.endswith("ГБ — не тронуты; убирает их тот контур")
                  and (sb / "jprobe-other-aaa").exists() and (sb / "jprobe-other-bbb").exists()
                  and not (sb / "jprobe-mine-ccc").exists())
            return ok, line
        ok, line = c45(JANITOR)
        bad, _ = c45(broken_copy(work, '            print(f"🏠 {words}")\n', "            pass\n"))
        case("(45) Р4 при нехватке места стенды контура, который есть, названы строкой на контур со счётом и ГБ и не "
             "тронуты, свой стенд удалён; поломка «строки нет» проваливает случай",
             ok and not bad,
             f"на целой: {line.strip() or 'строки нет'} · на поломке "
             f"{'провалился, как должен' if not bad else 'ПРОШЁЛ — приёмка слепа'}")

        # (27) карточка #800: сломанная копия утилиты БЕЗ --temp-dir убирает там, где приёмка дала ей
        #      временный каталог, — и нигде больше. «Каталог вызывающего» здесь подставной (outer):
        #      оба запуска идут внутри каталога приёмки, во временную папку машины не выходит ни один.
        #      Встречный запуск отдаёт дочернему процессу каталог вызывающего как есть — так было
        #      до правки, — и на нём чужой каталог обязан пропасть: иначе случай не видел бы разницы.
        def c27(own_temp):
            tag = "own" if own_temp else "callers"
            outer = old_dirs(work / f"outer27-{tag}", "abc-foreign-outer")
            inner = old_dirs(work / f"inner27-{tag}", "abc-own")
            script = broken_copy(work, "MIN_PREFIX_LEN = 4\n", "MIN_PREFIX_LEN = 0\n")
            launch_janitor(inner if own_temp else outer,
                           "--tools-dir", str(tools), "--prefix", "ab", "--apply", script=script)
            return (outer / "abc-foreign-outer").exists(), (inner / "abc-own").exists()
        foreign_kept, own_left = c27(True)
        foreign_kept_bare, _ = c27(False)
        case("(27) сломанная копия утилиты (порога длины нет) БЕЗ --temp-dir удаляет только во временном "
             "каталоге, выданном приёмкой; встречный запуск с каталогом вызывающего удаляет чужой каталог",
             foreign_kept and not own_left and not foreign_kept_bare,
             f"со своим каталогом: чужой каталог снаружи цел: {foreign_kept} · каталог в своём убран: "
             f"{not own_left} · с каталогом вызывающего чужой каталог "
             f"{'удалён, как должен' if not foreign_kept_bare else 'ЦЕЛ — случай слеп'}")

        # (28) временный каталог ВНЕ каталога приёмки дочернему процессу не выдаётся: отказ до запуска.
        #      И сама приёмка живёт внутри: её mkdtemp и среда, которую наследуют дочерние процессы.
        #      Домашний каталог — тоже: и в среде приёмки, и в том, что child_env кладёт сам
        #      (основа пустая — наследованием его не получить).
        try:
            child_env(ROOT.parent)
            refused = False
        except SystemExit as e:
            refused = "ВНЕ каталога приёмки" in str(e)
        own = (inside_root(tempfile.gettempdir())
               and all(inside_root(os.environ.get(name, "")) for name in TEMP_VARS))
        home_own = (inside_root(os.path.expanduser("~"))
                    and all(inside_root(os.environ.get(name, "")) for name in USER_HOME_VARS))
        given = child_env(ROOT, {})
        home_given = all(inside_root(given.get(name, "")) for name in USER_HOME_VARS)
        case("(28) временный каталог вне каталога приёмки дочернему процессу не выдаётся (отказ до запуска); "
             "сама приёмка и её среда — внутри своего каталога, домашний каталог тоже",
             refused and own and home_own and home_given,
             f"отказ на каталоге снаружи: {refused} · tempfile и TMPDIR/TEMP/TMP приёмки внутри: {own} · "
             f"домашний каталог приёмки (HOME, USERPROFILE) внутри: {home_own} · child_env кладёт его "
             f"дочернему процессу сам: {home_given}")

        # (29) каждый запуск дочернего процесса в этом файле получает среду от child_env. Новый запуск
        #      со средой вызывающего — тот самый путь, которым удаление выходит из каталога приёмки.
        def call_text(src, at):
            depth = 0
            for i in range(src.index("(", at), len(src)):
                depth += (src[i] == "(") - (src[i] == ")")
                if depth == 0:
                    return src[at:i + 1]
            return src[at:]
        own_source = Path(__file__).read_text(encoding="utf-8")
        calls = [m.start() for m in re.finditer(
            r"subprocess\.(?:run|Popen|call|check_call|check_output)\(", own_source)]
        bare = [own_source.count("\n", 0, at) + 1 for at in calls
                if "env=child_env(" not in call_text(own_source, at)]
        case("(29) каждый запуск дочернего процесса в приёмке получает среду от child_env",
             len(calls) >= 2 and not bare,
             f"запусков в файле: {len(calls)} · без child_env — "
             + (", ".join(f"строка {n}" for n in bare) if bare else "нет"))

        # (30) правило deliberate-break-sandbox-env ⑤: дочерний процесс, запущенный МИМО child_env —
        #      со средой самой приёмки, как пошёл бы запуск через os.system или чужой помощник,
        #      которого (29) не видит, — получает временный и домашний каталог внутри каталога приёмки.
        #      Запуск здесь нарочно идёт через os.popen: среду он не передаёт, а наследует.
        script30, seen30 = work / "see30.py", work / "seen30.txt"
        script30.write_text(
            "# -*- coding: utf-8 -*-\n"
            "import os, sys, tempfile\n"
            "rows = [tempfile.gettempdir(), os.path.expanduser('~'),\n"
            "        os.environ.get('HOME', ''), os.environ.get('USERPROFILE', '')]\n"
            "with open(sys.argv[1], 'w', encoding='utf-8') as f:\n"
            "    f.write('\\n'.join(rows))\n", encoding="utf-8")
        os.popen(f'"{sys.executable}" "{script30}" "{seen30}"').close()
        seen = seen30.read_text(encoding="utf-8").split("\n") if seen30.exists() else []
        outside = [f"{label} = {value or 'пусто'}"
                   for label, value in zip(("tempfile", "дом", "HOME", "USERPROFILE"), seen)
                   if not inside_root(value)]
        case("(30) дочерний процесс, запущенный мимо child_env (среду наследует от приёмки), видит временный "
             "и домашний каталог внутри каталога приёмки",
             len(seen) == 4 and not outside,
             f"ответил дочерний процесс: {'да' if len(seen) == 4 else 'НЕТ'} · снаружи — "
             + ("; ".join(outside) if outside else "ничего"))
    finally:
        mezo_stand.remove_tree(work)



def skip_cases():
    """(24)–(26): карточка #729 — пропуск при принятом вердикте не равен отказу мерить.

    Приёмка, принявшая все свои случаи и не проверившая один (на свежем контуре не на чем),
    выходит кодом 2 — тем же, что приёмка, отказавшаяся мерить вовсе. До этой правки стенды
    сохранялись у обеих: замер COORD 28.10 17:03 UTC — 164 каталога bite-forms-* за сутки,
    по 41 на прогон, все с меткой «прогон отказался мерить».
    Решение живёт в механизме: приёмка объявляет ФАКТ пропуска (accepted_with_skips), а судит
    о стенде mezo_stand. Поэтому здесь ТРИ случая, а не один: объявление убирает стенд ТОЛЬКО
    при коде 2, а настоящий отказ и провал сохраняют его по-прежнему. У каждого случая СВОЯ
    нарочная поломка — иначе случай не доказывает, что различение живое.
    """
    work = Path(tempfile.mkdtemp(prefix="skips-729-"))
    try:
        def broken_helper(needle, replacement):
            """Копия помощника с одной нарочной поломкой (счёт мест проверяет broken_copy)."""
            return broken_copy(work, needle, replacement).parent / "mezo_stand.py"

        # (24) принято с пропуском: объявление + код 2 — стенд УБРАН и причина названа словами
        def c24(helper):
            st, out, rc = run_probe("mezo_stand.accepted_with_skips()\n"
                                    "sys.exit(mezo_stand.finish(2))", helper=helper)
            removed = st is not None and not st.exists()
            if st is not None and st.exists():
                mezo_stand.remove_tree(st)
            return removed and "не отказ" in out and rc == 2, out
        ok24, out24 = c24(None)
        bad24, _ = c24(broken_helper(" and not _skips_confirmed()", ""))
        line24 = next((s.strip() for s in out24.splitlines() if "убрано временных" in s), "строки нет")
        case("(24) приёмка ПРИНЯТА с пропуском (объявление + код 2) — стенд убран, причина названа; "
             "поломка «объявление не читается» проваливает случай",
             ok24 and not bad24,
             f"на целой: {line24} · на поломке "
             f"{'провалился, как должен' if not bad24 else 'ПРОШЁЛ — приёмка слепа'}")

        # (25) ВСТРЕЧНЫЙ: код 2 БЕЗ объявления — настоящий отказ мерить, стенд СОХРАНЁН
        def c25(helper):
            st, out, rc = run_probe("sys.exit(mezo_stand.finish(2))", helper=helper)
            kept = st is not None and st.exists()
            if kept:
                mezo_stand.remove_tree(st)
            return kept and "прогон отказался мерить" in out and rc == 2, out
        ok25, out25 = c25(None)
        bad25, _ = c25(broken_helper("    return _accepted_with_skips and _exit_code == 2",
                                     "    return _exit_code == 2"))
        case("(25) ВСТРЕЧНЫЙ: код 2 БЕЗ объявления — настоящий отказ мерить, стенд сохранён; "
             "поломка «любой код 2 — не отказ» проваливает случай",
             ok25 and not bad25,
             f"на целой: стенд сохранён и назван отказом · на поломке "
             f"{'провалился, как должен' if not bad25 else 'ПРОШЁЛ — приёмка слепа'}")

        # (26) ВСТРЕЧНЫЙ: объявление + ПРОВАЛ (код 1) — стенд СОХРАНЁН, объявление провала не отменяет
        def c26(helper):
            st, out, rc = run_probe("mezo_stand.accepted_with_skips()\n"
                                    "sys.exit(mezo_stand.finish(1))", helper=helper)
            kept = st is not None and st.exists()
            if kept:
                mezo_stand.remove_tree(st)
            return kept and "прогон провалился" in out and rc == 1, out
        ok26, out26 = c26(None)
        bad26, _ = c26(broken_helper("_accepted_with_skips and _exit_code == 2",
                                     "_accepted_with_skips"))
        case("(26) ВСТРЕЧНЫЙ: объявление + провал (код 1) — стенд сохранён, объявление провала "
             "не отменяет; поломка «объявление сильнее кода» проваливает случай",
             ok26 and not bad26,
             f"на целой: стенд сохранён и назван провалом · на поломке "
             f"{'провалился, как должен' if not bad26 else 'ПРОШЁЛ — приёмка слепа'}")
    finally:
        mezo_stand.remove_tree(work)


# ═══ (31)–(41): уборка по сроку судит признаками «нужен» (карточка #844) ═══════════════════════════════

def real(path) -> str:
    """Путь для сравнения с полями метки — так их пишет помощник (_real)."""
    return os.path.normcase(os.path.realpath(path))


def age_tree(path, seconds_ago):
    """Час правки всего дерева — снизу вверх, чтобы правка ребёнка не сдвинула родителя."""
    when = time.time() - seconds_ago
    for top, _dirs, files in os.walk(path, topdown=False):
        for name in files:
            os.utime(os.path.join(top, name), (when, when))
        os.utime(top, (when, when))


def touch(path, seconds_ago):
    when = time.time() - seconds_ago
    os.utime(path, (when, when))


def dead_pid():
    """Номер процесса, который уже завершился: метка стенда с ним — не «идёт прогон» (номер 1 на Linux жив)."""
    p = subprocess.Popen([sys.executable, "-c", "pass"], env=child_env(ROOT))   # env: caller — пустой процесс контур не читает; временная папка — каталог приёмки
    p.wait()
    return p.pid


def sql(db, query, args=()):
    """Одна правка базы признаков случая: соединение закрыто сразу — подставной прогон читает ту же базу."""
    con = sqlite3.connect(str(db))
    try:
        rowid = con.execute(query, args).lastrowid
        con.commit()
    finally:
        con.close()
    return rowid


def marker_fields(stand):
    fields = {}
    for line in (Path(stand) / MARKER).read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep:
            fields[name] = value
    return fields


def restamp(stand, seconds_ago):
    """Метка, которую написал помощник, — с часом сохранения давностью seconds_ago (поле at_ts)."""
    path = Path(stand) / MARKER
    lines = [f"at_ts={time.time() - seconds_ago!r}" if ln.startswith("at_ts=") else ln
             for ln in path.read_text(encoding="utf-8").splitlines()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def said(text, phrase, n):
    """Число n ЦЕЛЫМ словом после phrase: «: 1» не находится в «: 10»."""
    return re.search(re.escape(phrase) + rf" {n}(?!\d)", text) is not None


def sweep_line(out):
    return next((ln for ln in out.splitlines() if ln.startswith("🧺")), "строки уборки нет")


def spared_lines(out):
    return [ln for ln in out.splitlines() if ln.startswith("   оставлен ")]


class SweepLab:
    """Песочница одного случая уборки по сроку — внутри каталога приёмки: временная папка tmp (её обходит
    уборка подставного прогона), каталог bin вместо Корзины (MEZO_STAND_TEST_BIN), контуры с маленькими
    базами признаков и каталоги подставных скриптов."""

    def __init__(self, work, name, helper, pid):
        self.base = work / name
        self.tmp = self.base / "tmp"
        self.tmp.mkdir(parents=True)
        self.bin = self.base / "bin"
        self.helper = helper
        self.pid = pid

    def contour(self, name="ctr", body=None):
        """Контур случая <base>/<name>: в нём .mezosync/mezosync.db — маленькая база признаков с теми таблицами
        и колонками, что читают признаки ② и ③ (образец — notes_db в bite-stand-needed-signs.py).
        body — вместо базы файл с этими байтами (не база). → (каталог контура, путь базы)."""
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

    def stand(self, name, hours=72.0, marked=True, container=None):
        """Стенд старше срока: каталог с файлом и (marked) меткой; всё дерево — давностью hours.
        container — поле контура в метке (None — метка прежнего вида, без поля)."""
        d = self.tmp / name
        d.mkdir()
        (d / "data.txt").write_text("x", encoding="utf-8")
        if marked:
            (d / MARKER).write_text(
                f"script=C:/elsewhere/bite-x.py\nargs=[]\nroot=\nkind=failed\nstand={real(d)}\n"
                f"reason=прогон провалился\nat=2026-10-10T00:00:00Z\nat_ts={time.time() - hours * HOUR!r}\n"
                f"pid={self.pid}\n" + (f"container={container}\n" if container is not None else ""),
                encoding="utf-8")
        age_tree(d, hours * HOUR)
        return d

    def reset_stamp(self):
        """Уборка — не чаще раза в час на временную папку: перед вторым прогоном пары отметка снимается."""
        stamp = self.tmp / SWEEP_STAMP
        if stamp.exists():
            stamp.unlink()

    def run(self, code=0, container=None, role=None, host="host-s", name="judge.py", inside=None):
        """Подставной прогон из <base>/<host> (или из каталога inside): первый new() — уборка по сроку в tmp.
        container — MEZO_CONTAINER (None — переменной нет); role — MEZO_ROLE. → (вывод, код, стенды)."""
        host_dir = inside or (self.base / host)
        host_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.helper, host_dir / "mezo_stand.py")
        (host_dir / name).write_text(JUDGE_CODE % code, encoding="utf-8")
        if not inside_root(self.bin) or not inside_root(host_dir):
            mezo_stand.refuse(f"НЕ ЗАПУСТИЛАСЬ: каталог вместо Корзины или подставной скрипт ВНЕ каталога приёмки — "
                              f"{self.bin} · {host_dir} (каталог приёмки: {ROOT})")
        base = {k: v for k, v in os.environ.items() if k not in SWEEP_ENV_DROP}
        base["MEZO_STAND_TEST_BIN"] = str(self.bin)
        if container is not None:
            base["MEZO_CONTAINER"] = str(container)
        if role is not None:
            base["MEZO_ROLE"] = role
        p = subprocess.run([sys.executable, name], cwd=host_dir, capture_output=True, text=True,   # env: caller — среду собирает приёмка: контур задаёт случай
                           encoding="utf-8", errors="replace", env=child_env(self.tmp, base))
        out = (p.stdout or "") + (p.stderr or "")
        return out, p.returncode, [Path(m.strip()) for m in re.findall(r"STAND=(.+)", out)]

    def in_bin(self, d):
        """Стенд лежит в каталоге вместо Корзины — под своим именем с хвостом «.removing-<номер>»
        (так проверяет bite-stand-keep-last.py, in_bin)."""
        return self.bin.is_dir() and any(x.name.startswith(d.name) for x in self.bin.iterdir())

    def gone(self, d):
        return not d.exists() and self.in_bin(d)

    def kept(self, d):
        return d.exists() and not self.in_bin(d)


def sweep_cases(helper):
    """(31)–(44). helper — испытуемый mezo_stand.py (целый или копия с нарочной поломкой)."""
    work = Path(tempfile.mkdtemp(prefix="sweep-844-"))
    pid = dead_pid()
    now = time.time()
    fut = time.strftime("%Y-%m-%d", time.gmtime(now + 2 * DAY))
    past = time.strftime("%Y-%m-%d", time.gmtime(now - 3 * DAY))
    try:
        # (31) ① назван путём в ОТКРЫТОЙ карточке → цел; та же карточка закрыта → в Корзине
        lab = SweepLab(work, "c31", helper, pid)
        ctr, db = lab.contour()
        s = lab.stand("jprobe-judge-card0031")
        card = sql(db, "INSERT INTO backlog (title, body_md, status) VALUES ('стенд приёмки', ?, 'open')",
                   (f"рабочий стенд: {s}",))
        out1, rc1, _ = lab.run(container=ctr)
        kept1, line1 = lab.kept(s), sweep_line(out1)
        named = f"оставлен {s.name} — назван путём: карточка #{card}" in out1
        sql(db, "UPDATE backlog SET status = 'done' WHERE id = ?", (card,))
        lab.reset_stamp()
        out2, rc2, _ = lab.run(container=ctr)
        case("(31) ① стенд 72 ч назван путём в открытой карточке — цел, назван под строкой уборки; та же карточка "
             "закрыта — в Корзине",
             rc1 == 0 and rc2 == 0 and kept1 and named and said(line1, "нужных не тронуто:", 1)
             and lab.gone(s) and said(out2, SWEEP_SAID, 1),
             f"открыта: цел {kept1}, назван {named} · {line1} · закрыта: в Корзине {lab.gone(s)} · "
             f"{sweep_line(out2)}")

        # (32) ② назван путём в записке моложе 7 суток → цел; та же записка старше 7 суток → в Корзине.
        #      Стенд без метки: известное начало имени (его даёт подставной скрипт рядом с помощником)
        lab = SweepLab(work, "c32", helper, pid)
        ctr, db = lab.contour()
        s = lab.stand("jprobe-judge-note0032", marked=False)
        note = sql(db, "INSERT INTO messages (writer_role, timestamp, body_md) VALUES (?, datetime('now', "
                       "'-6 days'), ?)", (SWEEP_ROLE, f"вывод прогона лежит в {s}"))
        out1, rc1, _ = lab.run(container=ctr)
        kept1, line1 = lab.kept(s), sweep_line(out1)
        named = f"оставлен {s.name} — назван путём: записка #{note}" in out1
        sql(db, "UPDATE messages SET timestamp = datetime('now', '-8 days') WHERE id = ?", (note,))
        lab.reset_stamp()
        out2, rc2, _ = lab.run(container=ctr)
        case("(32) ② стенд 72 ч без метки назван путём в записке 6 суток назад — цел; та же записка 8 суток "
             "назад — в Корзине",
             rc1 == 0 and rc2 == 0 and kept1 and named and lab.gone(s) and said(out2, SWEEP_SAID, 1),
             f"6 суток: цел {kept1}, назван {named} · {line1} · 8 суток: в Корзине {lab.gone(s)}")

        # (33) ③ «держу до <будущая дата> UTC» с путём в той же строке → цел; дата в прошлом → в Корзине.
        #      Записка 30 суток назад: признак ② её уже не видит, держит только срок
        lab = SweepLab(work, "c33", helper, pid)
        ctr, db = lab.contour()
        s = lab.stand("jprobe-judge-hold0033")
        note = sql(db, "INSERT INTO messages (writer_role, timestamp, body_md) VALUES (?, datetime('now', "
                       "'-30 days'), ?)", (SWEEP_ROLE, f"держу до {fut} UTC: {s} — разбор провала"))
        out1, rc1, _ = lab.run(container=ctr)
        kept1, line1 = lab.kept(s), sweep_line(out1)
        held = f"оставлен {s.name} — срок объявлен: «держу до {fut} UTC» — записка #{note}" in out1
        sql(db, "UPDATE messages SET body_md = ? WHERE id = ?", (f"держу до {past} UTC: {s} — разбор провала", note))
        lab.reset_stamp()
        out2, rc2, _ = lab.run(container=ctr)
        case(f"(33) ③ «держу до {fut} UTC» с путём стенда 72 ч — цел, срок назван; та же строка с {past} — "
             "в Корзине",
             rc1 == 0 and rc2 == 0 and kept1 and held and lab.gone(s) and said(out2, SWEEP_SAID, 1),
             f"срок впереди: цел {kept1}, назван {held} · {line1} · срок прошёл: в Корзине {lab.gone(s)}")

        # (34) ④ правка файла в ПОДКАТАЛОГЕ 5 минут назад, верхний каталог — 72 ч → цел; правка 2 ч назад →
        #      в Корзине. Час изменения верхнего каталога правка в глубине не двигает — это и проверяется
        lab = SweepLab(work, "c34", helper, pid)
        ctr, db = lab.contour()
        s = lab.stand("jprobe-judge-deep0034", marked=False)
        deep = s / "sub" / "run" / "log.txt"
        deep.parent.mkdir(parents=True)
        deep.write_text("x", encoding="utf-8")
        age_tree(s, 72 * HOUR)
        touch(deep, 5 * 60)
        top_old = time.time() - s.stat().st_mtime > 71 * HOUR
        out1, rc1, _ = lab.run(container=ctr)
        kept1, line1 = lab.kept(s), sweep_line(out1)
        used = f"оставлен {s.name} — им пользуются: правка 5 мин назад" in out1
        out2, rc2 = "", None
        if kept1:                 # стенд уже унесён первым прогоном (поломка) — второй половине не на чем идти
            touch(deep, 2 * HOUR)
            lab.reset_stamp()
            out2, rc2, _ = lab.run(container=ctr)
        case("(34) ④ стенд 72 ч, правка файла в подкаталоге 5 минут назад — цел, признак назван; та же правка "
             "2 ч назад — в Корзине",
             rc1 == 0 and rc2 == 0 and top_old and kept1 and used and lab.gone(s) and said(out2, SWEEP_SAID, 1),
             f"верхний каталог старше 71 ч: {top_old} · 5 минут: цел {kept1}, назван {used} · {line1} · "
             f"2 ч: в Корзине {lab.gone(s)}")

        # (35) ⑤ контроль: стенды без признаков (с меткой и без) при прочитанной базе → в Корзине; строка уборки
        #      прежняя слово в слово — новые части при нулях не появляются
        lab = SweepLab(work, "c35", helper, pid)
        ctr, db = lab.contour()
        sql(db, "INSERT INTO backlog (title, body_md, status) VALUES ('чужая работа', 'путей стендов нет', 'open')")
        marked = lab.stand("jprobe-judge-ctl00035")
        bare = lab.stand("jprobe-judge-ctl00036", marked=False)
        out, rc, _ = lab.run(container=ctr)
        want = f"🧺 стенды старше 48 ч {SWEEP_SAID} 2 (0.00 ГБ)"
        case("(35) ⑤ контроль: стенды 72 ч без признаков (с меткой и без) — в Корзине, строка уборки прежняя",
             rc == 0 and lab.gone(marked) and lab.gone(bare) and sweep_line(out) == want and not spared_lines(out),
             f"с меткой в Корзине: {lab.gone(marked)} · без метки в Корзине: {lab.gone(bare)} · "
             f"строка: «{sweep_line(out)}» (ждём «{want}»)")

        # (36) метку пишет сам помощник: стенд контура A (помощник лежит ВНУТРИ A — контур по расположению) и
        #      стенд контура B (назван MEZO_CONTAINER). Метки несут контур и роль. Состарены до 72 ч; уборка из
        #      контура A: стенд A — в Корзину, стенд B — цел, «чужого контура не тронуто: 1»
        # (37) метка прежнего вида без поля container — в Корзину, как прежде
        lab = SweepLab(work, "c36", helper, pid)
        ctr_a, _db_a = lab.contour("ctr-a")
        ctr_b, _db_b = lab.contour("ctr-b")
        host_a = ctr_a / ".mezosync" / "scripts"
        out_a, rc_a, made_a = lab.run(code=1, inside=host_a, name="make.py", role=SWEEP_ROLE)
        out_b, rc_b, made_b = lab.run(code=1, container=ctr_b, host="host-b", name="make.py", role=SWEEP_ROLE)
        own = foreign = None
        marks_ok = False
        if len(made_a) == 1 and len(made_b) == 1 and (made_a[0] / MARKER).is_file() and (made_b[0] / MARKER).is_file():
            own, foreign = made_a[0], made_b[0]
            fa, fb = marker_fields(own), marker_fields(foreign)
            marks_ok = (fa.get("container") == real(ctr_a) and fb.get("container") == real(ctr_b)
                        and fa.get("role") == SWEEP_ROLE and fb.get("role") == SWEEP_ROLE)
            for d in (own, foreign):
                restamp(d, 72 * HOUR)
                age_tree(d, 72 * HOUR)
        old_kind = lab.stand("jprobe-judge-old00037")
        lab.reset_stamp()
        out, rc, _ = lab.run(inside=host_a, name="judge.py")
        line = sweep_line(out)
        if own is None:
            case("(36) метка помощника несёт контур и роль; стенд другого контура цел, своего — в Корзине",
                 False, f"стенды с меткой не получились: коды {rc_a}, {rc_b} · стенды {made_a}, {made_b}")
        else:
            listed = f"оставлен {foreign.name} — метка другого контура: {real(ctr_b)}" in out
            case("(36) метка помощника несёт контур и роль; уборка из контура A (найден по расположению "
                 "помощника): стенд контура A — в Корзине, стенд контура B (MEZO_CONTAINER) — цел и назван",
                 rc_a == 1 and rc_b == 1 and rc == 0 and marks_ok and lab.gone(own) and lab.kept(foreign)
                 and listed and said(line, "чужого контура не тронуто:", 1) and "контура нет" not in line,
                 f"поля меток: {marks_ok} · свой в Корзине: {lab.gone(own)} · чужой цел: {lab.kept(foreign)} · "
                 f"назван: {listed} · {line}")
        case("(37) контроль: метка прежнего вида без поля container, 72 ч — в Корзине, как прежде",
             rc == 0 and lab.gone(old_kind),
             f"в Корзине: {lab.gone(old_kind)} · {line}")

        # (38) контура нет (переменной нет, над помощником нет .mezosync/mezosync.db): признаки ② и ③ не судятся,
        #      и это сказано; ① судится — правка в глубине держит стенд, стенд без неё — в Корзину
        lab = SweepLab(work, "c38", helper, pid)
        host = lab.base / "host-s"
        found = [str(c) for c in (host, *host.parents)
                 if (c / ".mezosync" / "mezosync.db").is_file() and (c / ".mezosync" / "mezosync.db").stat().st_size]
        if found:
            print(f"⚪ (38) не проверено: над каталогом приёмки лежит база контура ({found[0]}) — прогона без "
                  f"контура здесь не поставить")
        else:
            used_dir = lab.stand("jprobe-judge-used0038")
            deep = used_dir / "sub" / "log.txt"
            deep.parent.mkdir()
            deep.write_text("x", encoding="utf-8")
            age_tree(used_dir, 72 * HOUR)
            touch(deep, 5 * 60)
            idle = lab.stand("jprobe-judge-idle0038")
            out, rc, _ = lab.run()
            line = sweep_line(out)
            said_none = "признаки ② и ③ не судились: контура нет" in line
            case("(38) контура нет — «признаки ② и ③ не судились: контура нет»; ① судится: правка в подкаталоге "
                 "5 минут назад — цел, стенд без правки — в Корзине",
                 rc == 0 and said_none and lab.kept(used_dir) and lab.gone(idle)
                 and said(line, "нужных не тронуто:", 1),
                 f"сказано: {said_none} · с правкой цел: {lab.kept(used_dir)} · без правки в Корзине: "
                 f"{lab.gone(idle)} · {line}")

        # (39) база контура не прочиталась — все стенды старше срока целы («считаю нужным»), причина — одной
        #      строкой: файл, который не база, и база, которой нет (её файл не создаётся)
        lab = SweepLab(work, "c39", helper, pid)
        junk, _ = lab.contour("ctr-junk", body=b"not a database " * 200)
        x = lab.stand("jprobe-judge-junk0039")
        y = lab.stand("jprobe-judge-junk0040", marked=False)
        out1, rc1, _ = lab.run(container=junk)
        line1 = sweep_line(out1)
        why1 = [ln for ln in out1.splitlines() if "база контура не прочиталась" in ln]
        kept1 = lab.kept(x) and lab.kept(y)
        nodb = lab.base / "ctr-none"
        nodb.mkdir()
        lab.reset_stamp()
        out2, rc2, _ = lab.run(container=nodb)
        why2 = [ln for ln in out2.splitlines() if "база контура не прочиталась" in ln]
        kept2 = lab.kept(x) and lab.kept(y)
        created = (nodb / ".mezosync" / "mezosync.db").exists()
        case("(39) база контура не прочиталась (файл — не база; файла нет) — оба стенда 72 ч целы, причина одной "
             "строкой, файл базы не создан",
             rc1 == 0 and rc2 == 0 and kept1 and kept2 and len(why1) == 1 and len(why2) == 1
             and "файла нет" in why2[0] and not created and said(line1, "нужных не тронуто:", 2)
             and not spared_lines(out1) and not spared_lines(out2),
             f"не база: целы {kept1} · {line1} · {why1[0].strip() if why1 else 'строки причины нет'} · "
             f"файла нет: целы {kept2} · {why2[0].strip() if why2 else 'строки причины нет'} · "
             f"файл базы появился: {created}")

        # (40) оставленных семь (все названы в открытой карточке) — под строкой уборки пять строк и «и ещё 2»
        lab = SweepLab(work, "c40", helper, pid)
        ctr, db = lab.contour()
        many = [lab.stand(f"jprobe-judge-many{i:04d}") for i in range(7)]
        sql(db, "INSERT INTO backlog (title, body_md, status) VALUES ('семь стендов', ?, 'open')",
            ("\n".join(str(d) for d in many),))
        out, rc, _ = lab.run(container=ctr)
        rows = spared_lines(out)
        more = "   и ещё 2" in out.splitlines()
        case("(40) оставленных стендов семь — под строкой уборки пять строк и «и ещё 2», все семь целы",
             rc == 0 and all(lab.kept(d) for d in many) and len(rows) == 5 and more
             and said(sweep_line(out), "нужных не тронуто:", 7),
             f"целы: {sum(lab.kept(d) for d in many)} из 7 · строк об оставленных: {len(rows)} · «и ещё 2»: {more}"
             f" · {sweep_line(out)}")

        # (41) метка ДРУГОГО контура, которого НЕТ, судится как своя (возврат PROTO В1): контура нет вовсе,
        #      каталог есть без файла базы, файл базы пуст → в Корзине; та же метка, когда контур есть с
        #      непустой базой → цел и назван «метка другого контура»
        lab = SweepLab(work, "c41", helper, pid)
        ctr, _db = lab.contour()
        gone_ctr = lab.base / "ctr-gone"
        bare_ctr = lab.base / "ctr-bare"
        bare_ctr.mkdir()
        empty_ctr, _empty_db = lab.contour("ctr-empty", body=b"")
        gone = lab.stand("jprobe-judge-gone0041", container=real(gone_ctr))
        bare = lab.stand("jprobe-judge-bare0041", container=real(bare_ctr))
        empty = lab.stand("jprobe-judge-empt0041", container=real(empty_ctr))
        out1, rc1, _ = lab.run(container=ctr)
        line1 = sweep_line(out1)
        lab.contour("ctr-gone")                # тот же контур появился — с непустой базой
        back = lab.stand("jprobe-judge-back0041", container=real(gone_ctr))
        lab.reset_stamp()
        out2, rc2, _ = lab.run(container=ctr)
        line2 = sweep_line(out2)
        listed = f"оставлен {back.name} — метка другого контура: {real(gone_ctr)}" in out2
        case("(41) метка другого контура, которого нет (нет каталога · каталог без базы · база — пустой файл), "
             "72 ч — в Корзине; та же метка, когда контур есть с непустой базой, — цел и назван",
             rc1 == 0 and rc2 == 0 and lab.gone(gone) and lab.gone(bare) and lab.gone(empty)
             and said(line1, SWEEP_SAID, 3) and "чужого контура" not in line1
             and lab.kept(back) and listed and said(line2, "чужого контура не тронуто:", 1),
             f"контура нет: в Корзине {lab.gone(gone)} · без базы: {lab.gone(bare)} · база пуста: "
             f"{lab.gone(empty)} · {line1} · контур есть: цел {lab.kept(back)}, назван {listed} · {line2}")

        # (42) Р1: метка ОДНОГО стенда не разбирается — нулевой байт в поле контура (на нём проверка контура
        #      роняет ValueError). Этот стенд цел и назван «узнать не удалось», второй, без признаков, — в Корзине:
        #      уборка по сроку всей папки не выключается
        lab = SweepLab(work, "c42", helper, pid)
        ctr, db = lab.contour()
        broken = lab.stand("jprobe-judge-null0042", container="C:/ctr\x00broken")
        plain = lab.stand("jprobe-judge-free0042")
        out, rc, _ = lab.run(container=ctr)
        line = sweep_line(out)
        named = any(ln.startswith(f"   оставлен {broken.name} — узнать не удалось: метка стенда не разбирается")
                    for ln in out.splitlines())
        case("(42) Р1 два стенда 72 ч: у одного метка с нулевым байтом в поле контура — цел и назван «узнать не "
             "удалось»; второй без признаков — в Корзине, уборка всей папки не выключилась",
             rc == 0 and lab.kept(broken) and named and lab.gone(plain) and said(line, SWEEP_SAID, 1)
             and said(line, "узнать не удалось, не тронуто:", 1) and "не выполнена" not in out,
             f"с испорченной меткой цел: {lab.kept(broken)}, назван: {named} · второй в Корзине: "
             f"{lab.gone(plain)} · {line}"
             + (" · уборка НЕ ВЫПОЛНЕНА" if "не выполнена" in out else ""))

        # (43) Р2: оставленных семь — шесть нужных (названы в открытой карточке) и один, о контуре которого узнать
        #      не удалось (в метке путь, на котором проверка контура отвечает ошибкой ОС, а не «нет такого»:
        #      на Windows — знак «<» в имени, WinError 123; на Linux — звено длиннее 255 байт, ENAMETOOLONG).
        #      Под строкой уборки пять строк, и он — первым, а не в «и ещё 2».
        #      Первая редакция брала одно звено «ctr<» + 300 знаков: Windows на нём отвечает «пути нет»
        #      (WinError 3), стенд судился как свой и уходил в Корзину — первый прогон 19:35 UTC 07.12 это показал
        lab = SweepLab(work, "c43", helper, pid)
        ctr, db = lab.contour()
        six = [lab.stand(f"jprobe-judge-need{i:04d}") for i in range(6)]
        sql(db, "INSERT INTO backlog (title, body_md, status) VALUES ('шесть стендов', ?, 'open')",
            ("\n".join(str(d) for d in six),))
        odd_ctr = os.path.join(os.path.abspath(os.sep), "ctr<odd" if os.name == "nt" else "n" * 300)
        odd = lab.stand("jprobe-judge-odd00043", container=odd_ctr)
        out, rc, _ = lab.run(container=ctr)
        rows = spared_lines(out)
        line = sweep_line(out)
        first = rows[0] if rows else ""
        on_top = first.startswith(f"   оставлен {odd.name} — метка другого контура:") and "узнать не удалось" in first
        more = "   и ещё 2" in out.splitlines()
        case("(43) Р2 оставленных семь: шесть нужных и один «узнать не удалось» — он среди пяти показанных строк "
             "первым, «и ещё 2», все семь целы",
             rc == 0 and all(lab.kept(d) for d in six + [odd]) and len(rows) == 5 and on_top and more
             and said(line, "нужных не тронуто:", 6) and said(line, "чужого контура не тронуто:", 1),
             f"целы: {sum(lab.kept(d) for d in six + [odd])} из 7 · строк: {len(rows)} · первым он: {on_top} · "
             f"«и ещё 2»: {more} · первая строка: {first[:120].strip() or 'нет'}")

        # (44) Р3: база контура не прочиталась — два своих стенда считаются нужными (одна строка ⚠️), стенд чужого
        #      контура (контур есть, база непуста) посчитан в хвосте И назван строкой, как при прочитанной базе
        lab = SweepLab(work, "c44", helper, pid)
        junk, _ = lab.contour("ctr-junk", body=b"not a database " * 200)
        other, _ = lab.contour("ctr-other")
        mine = [lab.stand("jprobe-judge-mine0044"), lab.stand("jprobe-judge-mine0045", marked=False)]
        theirs = lab.stand("jprobe-judge-othr0044", container=real(other))
        out, rc, _ = lab.run(container=junk)
        line = sweep_line(out)
        why = [ln for ln in out.splitlines() if "база контура не прочиталась" in ln]
        listed = f"   оставлен {theirs.name} — метка другого контура: {real(other)}" in out.splitlines()
        case("(44) Р3 база контура не прочиталась: свои два стенда целы (одна строка ⚠️), стенд чужого контура цел, "
             "посчитан и назван строкой",
             rc == 0 and all(lab.kept(d) for d in mine) and lab.kept(theirs) and len(why) == 1 and listed
             and said(line, "нужных не тронуто:", 2) and said(line, "чужого контура не тронуто:", 1),
             f"свои целы: {all(lab.kept(d) for d in mine)} · чужой цел: {lab.kept(theirs)}, назван: {listed} · "
             f"строк ⚠️: {len(why)} · {line}")
    finally:
        mezo_stand.remove_tree(work)


if __name__ == "__main__":
    sys.exit(main())
