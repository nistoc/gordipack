#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""bite-guard-verify-line.py — приёмка карточки #821: общий прогон проверок (guard-all.py) зовёт команду
scripts/verify-install.py и печатает её исход ОДНОЙ строкой, не меняя код выхода общего прогона.
Карточка #823 добавила два случая сбоя самой команды при коде 1 (Г7, Г8) и нарочную поломку ЛГ5, а случаю Г2 — ожидание
того, что строка расхождения несёт на деле (число изменённых тел и команда разбора), с нарочной поломкой ЛГ6.

ЗАЧЕМ. Команда сверяет тела установленных файлов с записью установки (карточка #819). Запись хранит
отпечаток версии ПАКЕТА, поэтому правка контура, принятая установщиком (--accept-merge), выглядит для сверки
как порча. Проваливающая проверка сразу сломала бы общий прогон соседям с такими правками — поэтому исход
сверки печатается строкой, а код выхода и число провалов остаются прежними.

СТЕНД. Приёмка собирает свой контур во временном каталоге: рабочие скрипты (копия испытуемых), второй каталог
установки (копия каталога приёмок), объявленный ключом prototype_install_dir файла путей, база с таблицей meta
и записью установки по всем файлам обоих каталогов. Живой контур не читается и не пишется; без стенда
(mezo_stand) приёмка отказывается работать.
Команда сверки судит и службу (выпуск 04.12.2026), поэтому в контур стенда кладётся служба испытуемого места:
копия её сборки в .mezosync/wall и её отпечаток в meta базы. Без неё у сверки один ответ — «РАСХОДИТСЯ …
служба не установлена», и состояний «совпало» (Г1, Г5) в стенде не существует. Нет службы у испытуемого места
или она не цела — приёмка отказывается мерить кодом 2.

КАК СУДИТСЯ РОВНО НОВАЯ СТРОКА. Каждое состояние контура гоняется ДВАЖДЫ: общий прогон со снятой проверкой
(--skip verify-install) и с включённой. Сличаются: код выхода равен; все остальные строки вывода равны; отличие —
одна строка сверки (в прогоне со снятой — одна строка «⏭️ verify-install — пропущен по --skip»), а число
проверок в итоге больше ровно на одну. Всё, что общий прогон печатает сам по себе, из сличения уходит равным.

СЛУЧАИ (имена держатся: по ним сверяется состав упавших при нарочных поломках)
  Г0 опорный прогон: общий прогон со снятой сверкой в целом контуре стенда кончается кодом 0. Без этого сличение
     «код выхода прежний» сравнивает 1 с 1 — так и было до 05.12.2026 (четыре посторонние проверки на пустой базе)
  Г1 совпало: строка со словом «совпало» и числом файлов, равным числу пар записи
  Г2 расходится: один значащий байт в установленном файле; строка несёт признак предупреждения, в ней нет
     знака прохода и слов «совпало», «прошло»; код выхода общего прогона прежний. Строка называет ЧИСЛО
     изменённых тел («тело изменено: 1» — по числу файлов, испорченных состоянием) и после слова «разбор:»
     команду сверки; сами файлы называет команда (это судят случаи В4а и В4б приёмки bite-verify-install.py).
     Строк hook в настройках в этом состоянии нет: названы события, команда, что их поставит, и вторая строка —
     что часть проверок в чатах не работает
  Г3 нечем сверять: запись установки удалена; признак предупреждения, причина из вывода команды, ни знака
     прохода, ни слов «совпало», «прошло»
  Г4 команды нет рядом: строка «сверка тел НЕ ВЫПОЛНЕНА … это не ноль», без знака прохода
  Г5 код 0 при переименовании: команда вернула 0, но один файл лежит под другим именем — строка несёт признак
     предупреждения и число таких файлов, слова «совпало» без оговорки в ней нет
  Г6 код 0 без итога: файл команды пуст — он кончается кодом 0 и не печатает ничего; строка «сверка тел
     НЕ ВЫПОЛНЕНА … это не ноль», без знака прохода: код 0 сам по себе сверкой не считается
  Г7 код 1 без итога, вывод пуст: файл команды — одна строка raise RuntimeError; строка «сверка тел НЕ ВЫПОЛНЕНА …
     код 1 … это не ноль», без слова «РАСХОДИТСЯ», знака прохода и слов «совпало», «прошло»
  Г8 код 1 без итога, шапка напечатана: к установщику рядом с командой дописана строка «del install_path»; команда
     печатает заголовок, строку «сверяется», строку «запись … пар N» и падает; суд тот же, что у Г7
  Для Г7 и Г8 проверяется и само состояние: копия команды, запущенная напрямую, вернула код 1 и не напечатала
  строки «ИТОГ:» (для Г8 вывод не пуст и содержит «запись») — иначе случай прошёл бы по посторонней причине.
НАРОЧНЫЕ ПОЛОМКИ (в КОПИИ guard-all.py на стенде; якорь обязан найтись ровно один раз)
  ЛГ1 расхождение проваливает общий прогон (строка сверки идёт через check с провалом) → Г2
  ЛГ2 «нечем сверять» напечатано словом прохода                                       → Г3
  ЛГ3 переименование не названо в строке общего прогона                               → Г5
  ЛГ4 код 0 без итога команды напечатан знаком прохода и словом «совпало»             → Г6
  ЛГ5 сбой команды напечатан как расхождение (любой код 1 идёт в ветку «РАСХОДИТСЯ»)  → Г7, Г8
  ЛГ6 в строке расхождения нет чисел команды (число изменённых тел не названо)        → Г2
  ЛГ7 код команды сверки меняет код общего прогона, строки те же: ловится по коду    → Г2, Г3, Г7, Г8
  ЛГ8 о неработающих проверках чатов не предупреждает                                 → Г2
  ЛГ9 находка о hook в строку общего прогона не попадает                              → Г2

    MEZO_SCRIPTS_ROOT=<клон пакета>/scripts python <клон пакета>/vnext/prototype/bite-guard-verify-line.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_target  # noqa: E402
import mezo_stand  # noqa: E402

if not hasattr(mezo_stand, "stand_env"):
    # у mezo_stand старше этой приёмки может не быть и refuse: отказ — кодом 2 своей рукой
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {mezo_stand.__file__} нет stand_env (общий помощник среды стенда) — "
          "приёмка работает только на стенде; возьми помощник из той же версии пакета. Код 2 — отказ.",
          file=sys.stderr)
    sys.exit(mezo_stand.finish(2))

GUARD_ALL = mezo_target.script("guard-all.py")
print(f"⚖️ испытуется: {mezo_target.label()}")

OK = FAIL = 0
CHECK_NAME = "verify-install"
SECOND_PREFIX = "prototype-dir::/"          # приставка ключа файла второго каталога (своя, независимая от команды)
# в обоих прогонах каждого состояния сняты проверки, которые долго идут и к предмету не относятся; «замороженные md»
# на стенде без каталога координации провалена, а нужен прошедший опорный прогон
# 🩸 05.12.2026 (карточка 806): опорный прогон перестал проходить МОЛЧА. Четыре проверки, пришедшие в общий прогон
# позже этой приёмки, на пустой базе стенда отвечают отказом («в памяти ноль разделов», «роль без сохранённой
# памяти»): код выхода был 1 в ОБОИХ прогонах пары, и сличение «код прежний» сравнивало 1 с 1. Они сняты именами,
# а что опорный прогон прошёл, теперь судит случай Г0 — следующая такая проверка провалит его, а не промолчит.
# «приёмки: env закреплённого стенда» — половина времени общего прогона (замер 05.12: 24 с из 49), и к сверке тел
# не относится: с ней 64 общих прогона приёмки не укладывались в потолок времени общего запуска приёмок.
COMMON_SKIP = ["drift", "память", "utc", "чтение ленты", "замороженные md",
               "метка-под-UTC", "объём разделов памяти", "права: строка памяти без записи реестра",
               "отметки прочитанного: реестр", "приёмки: env закреплённого стенда"]


def case(name, cond, detail=""):
    global OK, FAIL
    print(("✅" if cond else "🔴"), name)
    if detail and not cond:
        for line in str(detail).splitlines():
            print(f"   {line}")
    OK, FAIL = OK + (1 if cond else 0), FAIL + (0 if cond else 1)


def own_digest(data: bytes) -> str:
    """Независимая от команды сборка отпечатка для записи установки: опора приёмки, а не испытуемое."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n").rstrip()).hexdigest()[:12]


if not (GUARD_ALL.parent / "verify-install.py").is_file():
    print(f"🔴 команды нет: {GUARD_ALL.parent / 'verify-install.py'} не найден — случаи Г0–Г8 и поломки ЛГ1–ЛГ9 не пройдены, испытывать нечего")
    print("\n🔴 ИТОГ: 0 из 18")
    sys.exit(mezo_stand.finish(1))

STAND = mezo_stand.new("bite-guard-verify-line-")
live_mezo = mezo_paths.container_root(__file__) / ".mezosync"
c_root = STAND / "contour"
SCRIPTS = c_root / ".mezosync" / "scripts"
SECOND = c_root / "vnext-tools"
shutil.copytree(GUARD_ALL.parent, SCRIPTS, ignore=shutil.ignore_patterns("__pycache__"))
shutil.copytree(pathlib.Path(__file__).resolve().parent, SECOND, ignore=shutil.ignore_patterns("__pycache__"))
DB = mezo_stand.empty_db(live_mezo / "mezosync.db", c_root / ".mezosync" / "mezosync.db")
STAND_ROLES = ("COORD", "PROTO")
mezo_stand.seed_roles(DB, STAND_ROLES)
con = sqlite3.connect(str(DB))
with con:
    con.execute("DELETE FROM cross_links")      # копия не ходит к настоящим соседям
con.close()


def refuse(text):
    """Отказ мерить: приёмке нечем мерить. Это не провал и не «принято» — код 2, стенд остаётся."""
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {text}")
    print("   Это ОТКАЗ мерить, а не провал: код 2.")
    raise SystemExit(mezo_stand.finish(2))


def lay_out_service():
    """Контуру стенда — служба испытуемого места. → слово о сделанном или None (выпуск без службы).

    🩸 05.12.2026 (карточка 806; находка приёмщика второй части этапа Э4, подтверждена полным набором приёмок).
    С выпуска 04.12 команда сверки судит и службу — теми же словами, что guard-wall.py: контур, где mezo_wall.py
    лежит, а сборки в .mezosync/wall нет, для неё «РАСХОДИТСЯ … служба не установлена». Контур этой приёмки
    собирался без службы: состояний «совпало» (Г1) и «код 0 при переименовании» (Г5) в нём не было вовсе, и каждая
    из шести нарочных поломок роняла лишние случаи — итог 6 из 14 при целых испытуемых.
    Сборка берётся та, которую клиент испытуемого места нашёл бы сам (locate от его mezo_wall.py), и кладётся
    копией: установщик службы здесь не предмет, а исходников службы нет ни у контура, ни у копии общего запуска
    приёмок. Отпечаток пишется в meta, как его пишет установка, — иначе сверка назвала бы чужой отпечаток.
    Служба нужна, а взять её негде или она не цела — отказ мерить (код 2), а не четырнадцать случаев без предмета."""
    wall_py = GUARD_ALL.parent / "mezo_wall.py"
    if not wall_py.is_file():
        return None
    spec = importlib.util.spec_from_file_location("mezo_wall_tested", wall_py)
    wall = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = wall
    spec.loader.exec_module(wall)
    try:
        source_exe = wall.locate(wall_py)
        stamp = wall.verify_folder(source_exe.parent)
    except wall.WallError as e:
        refuse(f"у испытуемого места {GUARD_ALL.parent} нет целой службы, а без неё сверка тел отвечает только "
               f"«РАСХОДИТСЯ … служба …» — состояний «совпало» не построить.\n   {e}")
    # скопированный wall-origin.txt написан для чужого каталога: с ним клиент стенда отказал бы, не дойдя до службы контура
    (SCRIPTS / wall.ORIGIN_NAME).unlink(missing_ok=True)
    wall_dir = c_root / ".mezosync" / "wall"
    build = wall_dir / source_exe.parent.name
    shutil.copytree(source_exe.parent, build)
    (wall_dir / wall.CURRENT_NAME).write_text(build.name + "\n", encoding="utf-8", newline="\n")
    try:
        wall.verify_folder(build, stamp["digest"])
        wall.client_sees(SCRIPTS, build / wall.EXE_NAME)
    except wall.WallError as e:
        refuse(f"служба в контур стенда не легла: {e}")
    con = sqlite3.connect(str(DB))
    with con:
        con.execute("INSERT INTO meta (key, value) VALUES ('wall_digest', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (stamp["digest"],))
    con.close()
    return (f"сборка {build.name} — копия {source_exe.parent.as_posix()}, файлов {len(stamp['files'])}, "
            f"отпечаток записан в meta базы стенда")


service_word = lay_out_service()
print(f"ℹ️ служба в контуре стенда: {service_word or 'выпуск без службы (mezo_wall.py рядом с испытуемыми нет) — не кладётся'}")

# два своих файла: их правит и переименовывает приёмка, не трогая то, что исполняется
FIXTURE_A = SCRIPTS / "fixture-verify-a.py"
FIXTURE_B = SCRIPTS / "fixture-verify-b.py"
FIXTURE_A.write_bytes(b"# fixture a\nA = 1\n")
FIXTURE_B.write_bytes(b"# fixture b\nB = 1\n")
PATHS_FILE = c_root / ".mezosync" / "local" / "paths.json"
PATHS_FILE.parent.mkdir(parents=True, exist_ok=True)
PATHS_FILE.write_text(json.dumps({"prototype_install_dir": SECOND.resolve().as_posix()}), encoding="utf-8")


def record_of_disk() -> dict:
    """Запись установки по тому, что лежит на диске СЕЙЧАС: первый каталог рекурсивно, второй сверху."""
    rec = {}
    for p in sorted(SCRIPTS.rglob("*")):
        if p.is_file() and "__pycache__" not in p.relative_to(SCRIPTS).parts:
            rec[p.relative_to(SCRIPTS).as_posix()] = own_digest(p.read_bytes())
    for p in sorted(SECOND.glob("*")):
        if p.is_file():
            rec[SECOND_PREFIX + p.name] = own_digest(p.read_bytes())
    return rec


def db_exec(sql, args=()):
    c = sqlite3.connect(str(DB))
    with c:
        c.execute(sql, args)
    c.close()


def write_record(rec: dict) -> None:
    db_exec("INSERT OR REPLACE INTO meta (key, value) VALUES ('template_files_sha', ?)", (json.dumps(rec),))


def lay_out_hooks() -> str:
    """Строки hook в настройках контура стенда и запись о них — как их оставляет сборка. Без них сверка честно ответила бы
    «hook не ставились», и состояния «совпало» (Г1), «код 0 при переименовании» (Г5) в стенде не было бы."""
    if not (SCRIPTS / "mezo_hooks.py").is_file():
        return "выпуск без установки hook"
    spec = importlib.util.spec_from_file_location("mezo_hooks_tested", SCRIPTS / "mezo_hooks.py")
    mezo_hooks = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mezo_hooks)
    planned = mezo_hooks.plan(SCRIPTS, SCRIPTS / "hooks", None)
    if planned.changed:
        mezo_hooks.write(planned, c_root / ".mezosync" / "released" / "settings.json")
    db_exec("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (mezo_hooks.RECORD_KEY, json.dumps(planned.record)))
    return f"строк {len(planned.record['put'])}"


print(f"ℹ️ hook в контуре стенда: {lay_out_hooks()}")
SETTINGS = c_root / ".claude" / "settings.json"
con = sqlite3.connect(str(DB))
HOOKS_RECORD = con.execute("SELECT value FROM meta WHERE key = 'template_hooks'").fetchone()[0]
con.close()
HOOK_EVENTS = set(json.loads(HOOKS_RECORD)["put"])
write_record(record_of_disk())
PAIRS = len(record_of_disk())
C_GUARD = SCRIPTS / "guard-all.py"
C_GUARD_BYTES = C_GUARD.read_bytes()
COMMAND = SCRIPTS / "verify-install.py"
COMMAND_BYTES = COMMAND.read_bytes()


def full_run(skip_check: bool, guard_bytes: bytes | None = None) -> tuple[int, list[str], str]:
    """Общий прогон копии → (код, строки вывода, вывод целиком). guard_bytes — текст guard-all.py с нарочной поломкой."""
    saved_record = None
    if guard_bytes is not None:
        # Сам guard-all.py — файл записи установки: прогон с его поломанной копией сверка тел честно назвала бы расхождением.
        # Поэтому на время прогона в записи стоит отпечаток поломанной копии; остальные пары записи (в том числе изменённый
        # состоянием файл) не трогаются, после прогона запись возвращается как была.
        con = sqlite3.connect(str(DB))
        row = con.execute("SELECT value FROM meta WHERE key='template_files_sha'").fetchone()
        con.close()
        if row is not None:                      # состояние «запись удалена» — править нечего
            saved_record = row[0]
            patched = json.loads(saved_record)
            patched["guard-all.py"] = own_digest(guard_bytes)
            db_exec("UPDATE meta SET value=? WHERE key='template_files_sha'", (json.dumps(patched),))
        C_GUARD.write_bytes(guard_bytes)
    try:
        skip = COMMON_SKIP + ([CHECK_NAME] if skip_check else [])
        r = subprocess.run([sys.executable, str(C_GUARD), "--skip", ",".join(skip)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=900, cwd=str(c_root),
                           env=mezo_stand.stand_env(c_root, PYTHONIOENCODING="utf-8", CLAUDE_CONFIG_DIR=str(c_root / "home")))
    finally:
        if guard_bytes is not None:
            C_GUARD.write_bytes(C_GUARD_BYTES)
            if saved_record is not None:
                db_exec("UPDATE meta SET value=? WHERE key='template_files_sha'", (saved_record,))
    out = (r.stdout or "") + (r.stderr or "")
    return r.returncode, out.splitlines(), out


HOOK_WARNING = "   о hook контура сказанное выше не успокаивает: пока это не исправлено, часть проверок в чатах не работает"
SUMMARY = re.compile(r"^(.*)\((\d+) проверок\)\s*$")


def split_summary(line: str):
    m = SUMMARY.match(line)
    return (m.group(1), int(m.group(2))) if m else (line, None)


def pair_compare(off: tuple, on: tuple) -> tuple[list[str], list[str]]:
    """Сличение двух прогонов одного состояния. Отдаёт (строки сверки из прогона с включённой, замечания).
    Замечание — всё, в чём прогоны отличаются кроме одной строки сверки."""
    rc_off, lines_off, _ = off
    rc_on, lines_on, _ = on
    notes = []
    if rc_on != rc_off:
        notes.append(f"код выхода общего прогона разный: со снятой проверкой {rc_off}, с включённой {rc_on}")
    mine = [l for l in lines_on if "сверка тел" in l]
    lines_on = [l for l in lines_on if l != HOOK_WARNING]       # вторая строка о том же, судит её Г2
    if len(mine) != 1:
        notes.append(f"в прогоне с включённой проверкой строк о сверке тел {len(mine)}, ждали одну")
    skip_line = f"⏭️ {CHECK_NAME} — пропущен по --skip"
    skips = [l for l in lines_off if l == skip_line]
    if len(skips) != 1:
        notes.append(f"в прогоне со снятой проверкой строк пропуска {len(skips)}, ждали одну")
    rest_off = [l for l in lines_off if l != skip_line]
    rest_on = [l for l in lines_on if "сверка тел" not in l]
    if len(rest_off) != len(rest_on):
        notes.append(f"число остальных строк разное: {len(rest_off)} и {len(rest_on)}")
    else:
        for a, b in zip(rest_off, rest_on):
            if a == b:
                continue
            ta, na = split_summary(a)
            tb, nb = split_summary(b)
            if na is not None and nb is not None and ta == tb and nb == na + 1:
                continue            # итог: число проверок больше ровно на одну, имена те же
            notes.append(f"остальная строка отличается: «{a[:90]}» и «{b[:90]}»")
            break
    return mine, notes


def no_pass_words(line: str) -> list[str]:
    bad = []
    if "✅" in line:
        bad.append("знак прохода")
    low = line.lower()
    for w in ("совпало", "прошло"):
        if w in low:
            bad.append(f"слово «{w}»")
    return bad


def judge(name: str, off: tuple, on: tuple, state_notes=()) -> tuple[bool, str]:
    """Случай Г1–Г8 по двум прогонам состояния. state_notes — замечания о самом состоянии (прямой запуск команды)."""
    mine, notes = pair_compare(off, on)
    notes += list(state_notes)
    line = mine[0] if len(mine) == 1 else ""
    if line:
        if name == "Г1":
            m = re.search(r"сверено файлов:? (\d+)", line)
            if not line.lstrip().startswith("✅") or "совпало" not in line or not m or int(m.group(1)) != PAIRS:
                notes.append(f"ждали «✅ … совпало … {PAIRS}»: {line[:120]}")
        elif name == "Г2":
            if not line.lstrip().startswith("⚠️") or "РАСХОДИТСЯ" not in line:
                notes.append(f"ждали «⚠️ … РАСХОДИТСЯ»: {line[:120]}")
            # что строка несёт на деле (карточка #823): ЧИСЛО изменённых тел из итога команды и команду разбора; файлы называет сама команда
            m = re.search(r"тело изменено: (\d+)", line)
            if not m or int(m.group(1)) != G2_SPOILED:
                notes.append(f"ждали «тело изменено: {G2_SPOILED}» — по числу файлов, испорченных состоянием: {line[:160]}")
            if "разбор:" not in line or COMMAND.name not in line.split("разбор:", 1)[-1]:
                notes.append(f"ждали слово «разбор:» и после него команду {COMMAND.name}: …{line[-140:]}")
            m = re.search(r"hook контура: строки не ставились или прежней версии \((.*?)\); поставить: (.*? --apply)", line)
            command = f'python "{(SCRIPTS.resolve() / "update-tools.py").as_posix()}" --apply'
            if not m or set(m[1].split(", ")) != HOOK_EVENTS or m[2] != command or on[1][on[1].index(line) + 1:][:1] != [HOOK_WARNING]:
                notes.append(f"ждали «hook контура: строки не ставились…» с событиями {sorted(HOOK_EVENTS)} и командой {command}, "
                             f"следующей строкой — что проверки в чатах не работают: …{line[-300:]}")
            notes += [f"в строке {w}" for w in no_pass_words(line)]
        elif name == "Г3":
            if not line.lstrip().startswith("⚠️") or "нечем сверять" not in line or "записи установки нет" not in line:
                notes.append(f"ждали «⚠️ … нечем сверять — … записи установки нет»: {line[:120]}")
            notes += [f"в строке {w}" for w in no_pass_words(line)]
        elif name == "Г4":
            if not line.lstrip().startswith("сверка тел НЕ ВЫПОЛНЕНА") or "это не ноль" not in line:
                notes.append(f"ждали «сверка тел НЕ ВЫПОЛНЕНА … это не ноль»: {line[:120]}")
            notes += [f"в строке {w}" for w in no_pass_words(line)]
        elif name == "Г5":
            m = re.search(r"но (\d+) файл", line)
            if (not line.lstrip().startswith("⚠️") or not m or int(m.group(1)) != 1 or "под другим именем" not in line
                    or "файла под именем записи нет" not in line):
                notes.append(f"ждали «⚠️ … тела совпали, но 1 файлов лежат под другим именем — файла под именем записи нет»: {line[:140]}")
            if "совпало" in line.lower() or "✅" in line:
                notes.append("в строке слово «совпало» или знак прохода без оговорки")
        elif name == "Г6":
            if not line.lstrip().startswith("сверка тел НЕ ВЫПОЛНЕНА") or "код 0" not in line or "это не ноль" not in line:
                notes.append(f"ждали «сверка тел НЕ ВЫПОЛНЕНА: команда вернула код 0 … это не ноль»: {line[:140]}")
            notes += [f"в строке {w}" for w in no_pass_words(line)]
        elif name in ("Г7", "Г8"):
            if not line.lstrip().startswith("сверка тел НЕ ВЫПОЛНЕНА") or "код 1" not in line or "это не ноль" not in line:
                notes.append(f"ждали «сверка тел НЕ ВЫПОЛНЕНА: команда вернула код 1 … это не ноль»: {line[:140]}")
            if "РАСХОДИТСЯ" in line:
                notes.append("в строке слово «РАСХОДИТСЯ»: сбой команды назван расхождением тел")
            notes += [f"в строке {w}" for w in no_pass_words(line)]
    return not notes, f"строка: {line[:200]}\n" + "\n".join(notes)


# ═══ СОСТОЯНИЯ КОНТУРА: применить → прогнать → вернуть ═══
class State:
    def __init__(self, name):
        self.name = name

    def apply(self):
        pass

    def undo(self):
        pass


class StateG1(State):
    pass


G2_SPOILED = 1          # состояние Г2 портит ровно один установленный файл (FIXTURE_A): столько тел и обязана назвать строка


class StateG2(State):
    """Испорчен файл, а строк hook нет — как после обновления прежним установщиком."""
    def apply(self):
        SETTINGS.rename(SETTINGS.with_name("settings.off"))
        db_exec("DELETE FROM meta WHERE key = 'template_hooks'")
        data = FIXTURE_A.read_bytes()
        assert data.count(b"A = 1") == 1
        FIXTURE_A.write_bytes(data.replace(b"A = 1", b"A = 2"))

    def undo(self):
        FIXTURE_A.write_bytes(b"# fixture a\nA = 1\n")
        SETTINGS.with_name("settings.off").rename(SETTINGS)
        db_exec("INSERT INTO meta (key, value) VALUES ('template_hooks', ?)", (HOOKS_RECORD,))


class StateG3(State):
    def apply(self):
        self.saved = sqlite3.connect(str(DB)).execute("SELECT value FROM meta WHERE key='template_files_sha'").fetchone()[0]
        db_exec("DELETE FROM meta WHERE key='template_files_sha'")

    def undo(self):
        db_exec("INSERT OR REPLACE INTO meta (key, value) VALUES ('template_files_sha', ?)", (self.saved,))


class StateG4(State):
    def apply(self):
        COMMAND.unlink()

    def undo(self):
        COMMAND.write_bytes(COMMAND_BYTES)


class StateG5(State):
    def apply(self):
        FIXTURE_B.rename(SCRIPTS / "fixture-verify-b-renamed.py")

    def undo(self):
        (SCRIPTS / "fixture-verify-b-renamed.py").rename(FIXTURE_B)


class StateG6(State):
    def apply(self):
        COMMAND.write_bytes(b"")          # пустой файл: интерпретатор кончает его кодом 0 и не печатает ничего

    def undo(self):
        COMMAND.write_bytes(COMMAND_BYTES)


class StateG7(State):
    def apply(self):
        COMMAND.write_bytes(b'raise RuntimeError("fixture crash")\n')      # одна строка: код 1, вывод пуст

    def undo(self):
        COMMAND.write_bytes(COMMAND_BYTES)


INSTALLER = SCRIPTS / "update-tools.py"
INSTALLER_BYTES = INSTALLER.read_bytes()


class StateG8(State):
    def apply(self):
        # установщик рядом с командой теряет install_path: команда загружает его, печатает шапку и падает на первой же паре записи
        INSTALLER.write_bytes(INSTALLER_BYTES + b"del install_path\r\n")

    def undo(self):
        INSTALLER.write_bytes(INSTALLER_BYTES)


def direct_run_notes(name: str) -> list[str]:
    """Само состояние Г7/Г8: копия команды, запущенная напрямую (так же, как её зовёт общий прогон), вернула код 1 и не
    напечатала строки «ИТОГ:». Иначе случай прошёл бы по постороннему поводу."""
    if name not in ("Г7", "Г8"):
        return []
    r = subprocess.run([sys.executable, str(COMMAND), "--db", str(DB)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120, cwd=str(c_root), env=mezo_stand.stand_env(c_root, PYTHONIOENCODING="utf-8"))
    notes = []
    if r.returncode != 1:
        notes.append(f"состояние {name}: команда напрямую вернула код {r.returncode}, ждали 1")
    if "ИТОГ:" in (r.stdout or ""):
        notes.append(f"состояние {name}: в stdout команды есть строка «ИТОГ:», ждали без неё")
    if name == "Г7" and (r.stdout or "").strip():
        notes.append(f"состояние Г7: stdout команды не пуст: {(r.stdout or '')[:80]!r}")
    if name == "Г8" and "запись" not in (r.stdout or ""):
        notes.append("состояние Г8: в stdout команды нет слова «запись» — шапка не напечатана")
    return notes


STATES = [StateG1("Г1"), StateG2("Г2"), StateG3("Г3"), StateG4("Г4"), StateG5("Г5"), StateG6("Г6"), StateG7("Г7"), StateG8("Г8")]
TITLES = {
    "Г1": "совпало: строка со словом «совпало» и числом файлов, равным числу пар записи",
    "Г2": "расходится: один значащий байт — строка с признаком предупреждения, без знака прохода и слов «совпало», «прошло»; названо число изменённых тел и команда разбора; строк hook нет — названы события, команда и что проверки в чатах не работают; код выхода прежний",
    "Г3": "нечем сверять: запись установки удалена — признак предупреждения и причина команды, без знака прохода; код выхода прежний",
    "Г4": "команды нет рядом: «сверка тел НЕ ВЫПОЛНЕНА … это не ноль», без знака прохода; код выхода прежний",
    "Г5": "код 0 при переименовании: строка с признаком предупреждения и числом файлов под другим именем, без «совпало» без оговорки",
    "Г6": "код 0 без итога команды (файл команды пуст): «сверка тел НЕ ВЫПОЛНЕНА … это не ноль», без знака прохода; код выхода прежний",
    "Г7": "код 1 без итога, вывод пуст (файл команды — одна строка raise): «сверка тел НЕ ВЫПОЛНЕНА … код 1 … это не ноль», без «РАСХОДИТСЯ» и знака прохода; код выхода прежний",
    "Г8": "код 1 без итога после шапки (установщик без install_path): «сверка тел НЕ ВЫПОЛНЕНА … код 1 … это не ноль», без «РАСХОДИТСЯ» и знака прохода; код выхода прежний",
}

# ═══ НАРОЧНЫЕ ПОЛОМКИ — в КОПИИ guard-all.py на стенде; якорь обязан найтись ровно один раз ═══
GUARD_TEXT = C_GUARD_BYTES.decode("utf-8").replace("\r\n", "\n")


def replaced(text: str, pairs, tag: str) -> str | None:
    for old, new in pairs:
        if text.count(old) != 1:
            print(f"⛔ поломка {tag} не наложилась: строка найдена {text.count(old)} раз(а), нужно ровно 1: {old!r}")
            return None
        text = text.replace(old, new)
    return text


BREAKS = {
    "ЛГ1": ("расхождение проваливает общий прогон", {"Г2"},
            [('            print(f"⚠️ сверка тел: РАСХОДИТСЯ — {tail}', '            check("verify-install", False, "расхождение")  # ПОЛОМКА ЛГ1\n            print(f"⚠️ сверка тел: РАСХОДИТСЯ — {tail}')]),
    "ЛГ2": ("«нечем сверять» напечатано словом прохода", {"Г3"},
            [('            print(f"⚠️ сверка тел: нечем сверять — {reason}")', '            print(f"✅ сверка тел: совпало — нечем сверять — {reason}")  # ПОЛОМКА ЛГ2')]),
    "ЛГ3": ("переименование не названо в строке общего прогона", {"Г5"},
            [("            if v_renamed:\n", "            if False:  # ПОЛОМКА ЛГ3\n")]),
    "ЛГ4": ("код 0 без итога команды напечатан знаком прохода", {"Г6"},
            [('                print(f"сверка тел НЕ ВЫПОЛНЕНА: команда вернула код 0,',
              '                print(f"✅ сверка тел установленных файлов: совпало — команда вернула код 0,')]),
    "ЛГ5": ("сбой команды напечатан как расхождение", {"Г7", "Г8"},
            [('        elif v_code == 1 and v_tail.startswith("ИТОГ: РАСХОДИТСЯ — "):\n', '        elif v_code == 1:  # ПОЛОМКА ЛГ5\n')]),
    "ЛГ6": ("в строке расхождения нет чисел команды", {"Г2"},
            [('РАСХОДИТСЯ — {tail} · это не провал общего прогона', 'РАСХОДИТСЯ — (числа убраны, ПОЛОМКА ЛГ6) · это не провал общего прогона')]),
    "ЛГ7": ("код команды сверки меняет код общего прогона, а строки те же", {"Г2", "Г3", "Г7", "Г8"},
            [('    sys.exit(1 if bad else 0)\n', '    sys.exit(1 if bad or v_code else 0)  # ПОЛОМКА ЛГ7\n')]),
}
# Эти две живут в ветке «РАСХОДИТСЯ» и других состояний не касаются: каждый лишний прогон — секунды
ONLY_OWN_STATE = {
    "ЛГ8": ("о неработающих проверках чатов не предупреждает", {"Г2"},
            [('            if "hook контура: " in tail:\n', '            if False:  # ПОЛОМКА ЛГ8\n')]),
    "ЛГ9": ("находка о hook в строку не попадает", {"Г2"},
            [('            tail = v_tail.split("РАСХОДИТСЯ — ", 1)[-1]\n',
              '            tail = v_tail.split("РАСХОДИТСЯ — ", 1)[-1].split(" · hook контура: ")[0]  # ПОЛОМКА ЛГ9\n')]),
}
BREAKS |= ONLY_OWN_STATE
BROKEN_TEXT = {}
for tag, (what, target, pairs) in BREAKS.items():
    patched = replaced(GUARD_TEXT, pairs, tag)
    BROKEN_TEXT[tag] = patched.encode("utf-8") if patched is not None else None

print("---- общие прогоны на копии контура (на каждое состояние: два прогона и по одному на поломку) ----")
base_ok = {}
base_off = {}          # опорные прогоны (со снятой сверкой) по состояниям: по прогону состояния Г1 судится Г0
broken_failed = {tag: set() for tag in BREAKS}
for st in STATES:
    st.apply()
    try:
        off = full_run(True)
        base_off[st.name] = off
        on = full_run(False)
        ok, detail = judge(st.name, off, on, direct_run_notes(st.name))
        base_ok[st.name] = (ok, detail)
        for tag, blob in BROKEN_TEXT.items():
            if tag in ONLY_OWN_STATE and st.name not in BREAKS[tag][1]:
                continue
            if blob is None:
                broken_failed[tag].add("не наложилась")
                continue
            on_b = full_run(False, guard_bytes=blob)
            # опорный прогон со снятой проверкой в КОПИИ с поломкой тот же, что в целой: поломка живёт только в ветке сверки
            ok_b, _ = judge(st.name, off, on_b)
            if not ok_b:
                broken_failed[tag].add(st.name)
    finally:
        st.undo()

g0_code, g0_lines, _ = base_off["Г1"]
g0_tail = next((line for line in reversed(g0_lines) if line.strip()), "")
case("Г0 опорный прогон: общий прогон со снятой сверкой в целом контуре стенда кончается кодом 0", g0_code == 0,
     f"код {g0_code} · последняя строка прогона: {g0_tail[:300]}\n"
     "упавшую постороннюю проверку снимают именем в COMMON_SKIP; пока опорный прогон не проходит, сличение "
     "«код выхода прежний» сравнивает 1 с 1")
for st in STATES:
    ok, detail = base_ok[st.name]
    case(f"{st.name} {TITLES[st.name]}", ok, detail)
for tag, (what, targets, _) in BREAKS.items():
    failed = broken_failed[tag]
    case(f"{tag} ПОЛОМКА «{what}» валит ровно {', '.join(sorted(targets))}", failed == targets,
         f"упали: {sorted(failed) or 'ни один'} · ждали: {sorted(targets)}")

total = 1 + len(STATES) + len(BREAKS)          # Г0, состояния Г1–Г8 и нарочные поломки
print(f"\n{'✅' if FAIL == 0 else '🔴'} ИТОГ: {OK} из {total}")
sys.exit(mezo_stand.finish(0 if FAIL == 0 else 1))
