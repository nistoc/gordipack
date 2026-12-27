#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""bite-update-tools-rev.py — приёмка карточки #604 ②③: update-tools.py умеет взять РОВНО
названную версию источника (--rev), не подменяет источник контура молча, и у «❓»-файлов
честно называет, когда версия появилась и когда пакет её сменил (или что истории нет вовсе).

ПОВОД. Заявка @tapas после апгрейда v4→v6, три находки контура-потребителя:
  ② сосед дал `--source <локальная папка>`, чтобы взять ПРОВЕРЕННУЮ версию пакета — и
    meta.template_source контура МОЛЧА стала указывать на чужую машину, хотя источник
    уже был записан (общий репозиторий). Разово названный --source не имеет права
    становиться постоянной записью без отдельного слова.
  ③ у шести файлов «❓ отпечатка установки нет» простояло на пакете 20.08 ПОЧТИ МЕСЯЦ,
    и строка «❓» не читалась как «застряли»: без даты неизвестно, вчера это или месяц назад.

ВОЗВРАТ OPSSRE (приёмка чужой рукой нашла три беды в первой редакции этого же случая ③):
  ③-1 проверка «источник — git?» смотрела `(path / ".git").is_dir()` — ошибалась в обе
    стороны: 38/45 ложных на выгрузке без истории, 44/45 ложных на git WORKTREE (там `.git`
    ФАЙЛ, не каталог). Чинится спросом у git (`rev-parse --git-dir`), а не именем файла.
  ③-2 дата называла ПОСЛЕДНЕЕ совпадение (соседнюю со сменой), а не ПОЯВЛЕНИЕ версии —
    живой пример: mention.py появился 09.08, пакет держал его так до 05.09, «последнее
    совпадение» назвало бы 04.09. Подпись несёт ОБЕ даты: появления и следующей смены.
  ③-3 обещание «следующий прогон скажет определённо» было ложным: отпечаток пишется
    ТОЛЬКО взятым файлам, и «❓» без него остаются «❓» на всех следующих прогонах тоже.

ЧТО ЗДЕСЬ ПРОВЕРЯЕТСЯ (случаи):
  ② --rev берёт названную версию, а не HEAD/latest
  ② source в meta НЕ меняется без --record-source (разовый --source не становится записью)
  ② встречный: --record-source МЕНЯЕТ источник в meta — слово дано явно
  ③ у «❓» печатается дата и коммит ПОЯВЛЕНИЯ версии (не последнего совпадения)
  ③-2 подпись несёт ОБЕ даты: появления и следующей смены («пакет сменил её»)
  ③ встречный: содержимого нет в истории пакета вовсе — сказано так, а не выдумана дата
  ③-3 после --apply без --overwrite-unknown — правда «останутся «❓»», не ложь «скажет
    определённо»; встречный — следующий план ДЕЙСТВИТЕЛЬНО показывает тот же «❓» у файла,
    которого нет в истории пакета (файл, найденный в истории, с карточки #677 берётся — ⑪)
  ⑪ КАРТОЧКА #677 (Э3, находка контура AIA 05.10): файл без отпечатка, чей текст — версия
    пакета из его истории, своей правки не несёт ⇒ ⑪а план ставит его в «≠ … обновится» с
    подписью версии и «своей правки нет», а не в «❓»; ⑪б --apply БЕЗ --overwrite-unknown
    берёт его и пишет отпечаток; ⑪в встречный: текст, которого в истории нет, остаётся «❓»
    и не тронут; ⑪г встречный: истории у источника нет — старая версия НЕ берётся (доказать
    нечем); ⑫ КОНТРОЛЬ нарочной поломкой — разбор «найден в истории» снят: красит РОВНО ⑪а и
    ⑪б своей причиной (файл снова «❓» и не взят), ⑪в не трогает
  ③-1а источник-выгрузка без .git вовсе → «истории у источника нет», а не «нет в истории»
  ③-1б источник с `.git`-ФАЙЛОМ (как у git worktree) → история находится, а не теряется
  ③-1в источник — подкаталог ДРУГОГО git-репозитория (возврат OPSSRE №2) → «каталог внутри
    другого репозитория (<корень>)», а не «нет в истории» — `--git-dir` иначе находит ЧУЖОЙ
    .git выше по дереву и молча ищет не там
  ③-1г источник — репозиторий без единого коммита (граница OPSSRE, записка #5116) → «нет ни
    одного коммита», а не «нет в истории»
  ⑥ КОНТРОЛЬ нарочной поломкой: --rev молча игнорируется — красит РОВНО случаи --rev,
    не трогает случай ③ (он от --rev не зависит)
  ⑦ КОНТРОЛЬ нарочной поломкой: git-детект истории возвращён к `.is_dir()` — красит РОВНО
    ③-1б (там способ проверки и есть предмет разницы) и не трогает ③-1а (там оба способа
    честно отвечают одинаково)
  ⑧ КОНТРОЛЬ нарочной поломкой (возврат OPSSRE №2): снята ИМЕННО проверка `--show-prefix` —
    красит РОВНО ③-1в, не трогает ③-1а (git-dir отказывает раньше) и ③-1б (там prefix и
    так был пуст); красит СВОЕЙ причиной — возвращается ложное «нет в истории»
  ⑨ КОНТРОЛЬ нарочной поломкой: снята проверка «нет ни одного коммита» — красит РОВНО ③-1г
    (возвращается ложное «нет в истории»), не трогает ③-1б (там HEAD есть)
  ⑩ КАРТОЧКА #608, ШАГ 3: update-tools печатает строку о правилах пакета — «правила
    пакета: …» (источник с базой правил rules/pack-rules.db), «в пакете нет базы правил»
    (источник без неё), и в ПЛАНЕ, и после --apply; КОНТРОЛЬ нарочной поломкой — сняты
    оба вызова print_pack_rules_summary, красит РОВНО ⑩а, своей причиной (строка пропадает,
    а не меняется код выхода)
  ⑩г ВОЗВРАТ PROTO (карточка #608, шаг 3, повторная приёмка): инструмента rules-from-pack.py
    нет НИ у контура, НИ в источнике — сказано честно про ОБА места, а не «приедет
    обновлением» (та строка была бы ложью — обновление его не несёт); КОНТРОЛЬ нарочной
    поломкой — снято различение «источник несёт / не несёт», красит РОВНО ⑩г своей причиной
  А стенд не получает чужой адрес службы. Испытуемый с соседями лежит в промежуточном каталоге, рядом —
    wall-origin.txt, написанный для этого каталога и называющий подставную службу OMEGA вне стенда: так
    у исходного места служба есть на любой машине. Копия испытуемого в scripts маленького контура со своей
    подставной службой KEEL идёт тем же вызовом, что у make_contour (copy_to_stand_scripts), и клиент из
    scripts обязан найти KEEL, а не OMEGA. Случаю не нужны ни служба, ни dotnet, ни пакет: он идёт ПЕРВЫМ,
    до сборки службы и до первого контура; провал — выход кодом 1 сразу. Ключ --origin-case гонит только
    его: код 0 или 1, отказ среды — 2. Нарочные поломки (их гоняет bite-copy-tool-origin.py на копии этого
    файла): вызов копирования в copy_to_stand_scripts снова без service_address=False · приёмка сама кладёт
    в scripts стенда адрес постороннего файла — обе проваливают А на любой машине, кодом 1
  Б у каждого стенда-контура сразу после make_contour, до первого --apply, клиент из его scripts находит
    службу своего стенда (mezo_wall.client_sees). Первый стенд, чей клиент найдёт чужую службу, проваливает Б
    и останавливает прогон кодом 1; итоговая строка Б — одна на прогон, с числом проверенных стендов

ОДНА СБОРКА СЛУЖБЫ НА ПРОГОН. Контуров прогон заводит больше двадцати (make_contour), и каждый ставит
службу. Готовой сборки в дереве пакета обычно нет, а положить её туда приёмка не может (пакет — только
чтение), поэтому прежде каждый контур собирал службу заново. Теперь служба собирается ОДИН раз в начале
прогона — `mezo_wall.py build --dest <стенд>/wall-ready`, — и каталог сборки получают только дочерние
процессы приёмки, переменной MEZO_WALL_READY_BUILD в их среде (не в среде самой приёмки): установка берёт
оттуда копию, пройдя ту же сверку, что у готовой сборки из дерева источника.
  · в конце прогона печатаются три числа: сколько различных версий исходников службы ставил прогон ·
    сколько раз дочерние инструменты собирали службу сами · сколько раз взяли готовую;
  · самопроверка: контуров больше нуля, а готовую не взял ни один — исход «не запустилась» (код 2), а не
    «прошло»: механизм не сработал, и прогон тихо собирал бы службу в каждом контуре. Судится сразу после
    каждого контура — первый же контур без готовой сборки останавливает прогон, не дожидаясь двадцати сборок;
  · вторая самопроверка — число сборок: всего за прогон (своя сборка прогона и сборки дочерних инструментов)
    служба собрана не больше раз, чем различных версий её исходников прогон ставил; больше — «не запустилась»
    (код 2): какой-то контур собрал службу сам, хотя готовая была. Судится после каждого контура и каждого
    запуска инструмента стенда;
  · нарочная поломка обеих самопроверок — переменная среды BITE_REV_NO_READY_FOR_CONTOUR=N: контур №N каталога
    готовых сборок не получает и собирает службу сам. N=1 ловит первая самопроверка (готовую не взял ни один),
    N=2 и больше — вторая (сборок больше, чем версий); в обоих случаях код 2 сразу после этого контура, и в
    отказе стоят слова «НАРОЧНАЯ ПОЛОМКА … ПОЙМАНА». Дошёл
    прогон с поломкой до конца — поломка не поймана, код 1. В пакете с готовой сборкой в дереве поломка
    «не измерена» (код 2 до первого контура): контур взял бы сборку из дерева и ничего не собрал;
  · третья самопроверка — замер памяти своей сборки: сборка прогона из исходников обязана напечатать строку
    «память перед сборкой: …» раньше, чем объявит запуск dotnet; приёмка печатает эту строку под строкой
    «служба для прогона». Сборка была, а строки перед ней нет — «не запустилась» (код 2): служба собрана без
    замера. Сборки не было (служба взята готовой из дерева пакета) — строки не ждём. Нарочная поломка —
    переменная среды BITE_REV_HIDE_OWN_MEMORY_LINE=1: приёмка скрывает строки замера от самой себя и обязана
    отказаться до первого контура со словами «НАРОЧНАЯ ПОЛОМКА … ПОЙМАНА»; отказа нет — поломка не поймана,
    код 1; сборки из исходников не было — поломка «не измерена», код 2;
  · счёт версий — по факту прогона, а не константа 1: `update-tools.py --rev <старая версия>` сегодня
    службы не ставит (в старой версии исходников службы нет), а когда история уйдёт вперёд, старая версия
    понесёт другие исходники службы — её сборка законна, готовой для неё нет, и счёт это покажет.

ИСПЫТУЕТСЯ через mezo_target (живой контур или MEZO_SCRIPTS_ROOT — копия для укуса).
ПАКЕТ — ЛОКАЛЬНАЯ КОПИЯ <ШАБЛОН>, ТОЛЬКО ЧТЕНИЕ: git log/show — команды на
чтение; ③-1б кладёт файл-указатель `.git` РЯДОМ С СОБОЙ (не в пакете, см.
make_worktree_like_source) — пакет ни разу не открывается на запись, что проверяет
контроль «пакет не тронут» в конце файла (HEAD · git status · отпечаток git diff, ДО/ПОСЛЕ).

    python <КОНТУР>/vnext-tools/bite-update-tools-rev.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_target  # noqa: E402

TARGET = mezo_target.script("update-tools.py")
print(f"⚖️ испытуется: {mezo_target.label()}")

# Помощник стенда — из СВОЕЙ папки приёмки (она уже в sys.path выше), а не из инструментов
# испытуемого контура: от испытуемого приёмке нужен только испытуемый инструмент (mezo_target).
# 🪤 Прежде mezo_stand брался из испытуемого контура — и приёмка падала на контуре, чьи
# инструменты старше неё (найдено OPSSRE 13.09 пробой с MEZO_CONTAINER на копию контура от
# 16:49 UTC; выбор PROTO — записка #5110).
import mezo_stand  # noqa: E402


def refuse_old_helper(reason: str):
    """Отказ среды кодом 2 своей рукой: у mezo_stand старше этой приёмки может не быть и refuse."""
    print(reason, file=sys.stderr)
    sys.exit(mezo_stand.finish(2))


if not hasattr(mezo_stand, "stand_env"):
    refuse_old_helper(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {mezo_stand.__file__} нет stand_env (общий помощник среды стенда, "
                      "записка #5096) — помощник в папке приёмки старше неё; возьми оба файла из одной версии пакета")
if "service_address" not in inspect.signature(mezo_stand.copy_tool).parameters:
    refuse_old_helper(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {mezo_stand.__file__} copy_tool не знает ключа service_address — помощник "
                      "в папке приёмки старше неё; возьми оба файла из одной версии пакета")

OK = FAIL = 0


def case(name, cond, detail=""):
    global OK, FAIL
    print(("✅" if cond else "🔴"), name)
    if detail:
        print(f"   {detail}")
    OK, FAIL = OK + (1 if cond else 0), FAIL + (0 if cond else 1)


# ═══ А СТЕНД НЕ ПОЛУЧАЕТ ЧУЖОЙ АДРЕС СЛУЖБЫ (см. шапку) — до всего, чему нужна служба
ORIGIN_CASE_KEY = "--origin-case"        # гнать только случай А: без службы, dotnet и пакета; код 0 или 1
ORIGIN_CASE_NAME = ("А стенд не получает чужой адрес службы: клиент из scripts стенда находит службу своего "
                    "стенда, а не службу исходного места испытуемого")


def copy_to_stand_scripts(tool, scripts_dir) -> pathlib.Path:
    """Копия инструмента (с соседями) в scripts стенда, у которого есть или будет своя служба.

    ОДНО место вызова копирования для make_contour, для возврата испытуемого поверх контура и для случая А:
    снятие service_address=False здесь проваливает и настоящий стенд, и случай А. Адрес службы исходного места
    такому стенду не пишется — клиенты его scripts находят службу своего стенда по признаку контура."""
    copied = mezo_stand.copy_tool(tool, scripts_dir, service_address=False)
    return copied


def origin_case(where: pathlib.Path) -> bool:
    """Случай А (см. шапку) в каталоге where. → прошёл ли; нечем мерить — отказ среды кодом 2."""
    staging = where / "staging"
    staged = mezo_stand.copy_tool(TARGET, staging, service_address=False)
    wall_py = staging / "mezo_wall.py"
    if not wall_py.is_file():
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: случай А: у испытуемого {TARGET} нет соседа mezo_wall.py — адрес "
                          f"службы копия ему не пишет, и различать случаю нечего")
    spec = importlib.util.spec_from_file_location("bite_rev_origin_wall", wall_py)
    wall = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = wall
    spec.loader.exec_module(wall)
    missing = [n for n in ("write_origin", "locate", "client_sees", "WallError", "EXE_NAME", "CURRENT_NAME")
               if not hasattr(wall, n)]
    if missing:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: случай А: в {wall_py} нет {', '.join(missing)} — модуль службы "
                          f"испытуемого старше приёмки")
    # чужая служба исходного места: подставной файл вне стенда, адрес — в wall-origin.txt промежуточного каталога
    foreign = where / "foreign-OMEGA" / wall.EXE_NAME
    foreign.parent.mkdir(parents=True)
    foreign.write_text("подставная чужая служба OMEGA: не исполняется, только называется\n", encoding="utf-8")
    wall.write_origin(staging, foreign)
    try:
        seen_from_staging = wall.locate(staged).resolve()
    except wall.WallError as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: случай А: от промежуточного каталога служба не находится: {e}")
    if seen_from_staging != foreign.resolve():
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: случай А: от промежуточного каталога найдена {seen_from_staging}, "
                          f"а не подставная {foreign} — чужой службы у исходного места нет, различать нечего")
    # стенд со своей службой: признак контура (база рядом с scripts) и current.txt, называющий подставную KEEL
    contour = where / "contour" / ".mezosync"
    scripts = contour / "scripts"
    scripts.mkdir(parents=True)
    con = sqlite3.connect(str(contour / "mezosync.db"))
    con.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    con.commit()
    con.close()
    own = contour / "wall" / "KEEL" / wall.EXE_NAME
    own.parent.mkdir(parents=True)
    own.write_text("подставная служба стенда KEEL: не исполняется, только называется\n", encoding="utf-8")
    (contour / "wall" / wall.CURRENT_NAME).write_text("KEEL\n", encoding="utf-8")
    try:
        wall.client_sees(scripts, own)
    except wall.WallError as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: случай А: ещё до копии клиент из {scripts} не находит службу "
                          f"стенда: {e}")
    copy_to_stand_scripts(staged, scripts)
    try:
        wall.client_sees(scripts, own)
        ok, detail = True, f"после копии клиент из {scripts.as_posix()} находит {own.as_posix()}"
    except wall.WallError as e:
        ok, detail = False, f"{e} · у исходного места служба {foreign.as_posix()}"
    case(ORIGIN_CASE_NAME, ok, detail)
    if not ok:
        print("⛔ случай А провален: копия в scripts стенда унесла адрес чужой службы — каждый --apply стенда "
              "отказал бы проверкой «найдут другую»; прогон остановлен до сборки службы и контуров")
    return ok


if ORIGIN_CASE_KEY in sys.argv[1:]:
    _origin_ok = origin_case(mezo_stand.new("bite-rev-origin-"))
    print(f"\n{'✅' if _origin_ok else '🔴'} ИТОГ: {OK} из {OK + FAIL} (только случай А, ключ {ORIGIN_CASE_KEY})")
    sys.exit(mezo_stand.finish(0 if _origin_ok else 1))

# Рабочая копия пакета — ТОЛЬКО ЧТЕНИЕ. Путь выводится, а не пишется: у потребителя пакет
# лежит в другом месте, а в образце приёмка живёт внутри самого пакета (MEZO_TEMPLATE /
# local.paths / подъём до scripts/init-group.py — см. mezo_paths.template_root).
PACKAGE = mezo_paths.template_root(__file__)
INIT = PACKAGE / "scripts" / "init-group.py"

# ═══ ПРЕДПОСЫЛКА — ИСТОРИЯ ПАКЕТА, спрошена ДО первого случая (карточка #667) ═══
# Все случаи стоят на НАСТОЯЩЕЙ истории образца: старая редакция scripts/backlog.py (8-я от
# HEAD), дата её появления и дата следующей смены. У контура, собранного из выгрузки пакета
# (архив без .git), такой истории нет ВОВСЕ — это нехватка данных, а не поломка
# update-tools.py. Прежде здесь падало «⛔ НЕ ЗАПУСТИЛАСЬ … (0)» кодом 1, и общий прогон
# (bite-all.py) печатал это «СЛОМАНО». Теперь — честный отказ мерить: «⚪ не проверено»
# и код 2. Подставную историю не строим: случаи берут --rev ЦЕЛОГО пакета и собирают
# полные контуры его же init-group.py — подставной пакет с восемью редакциями был бы
# отдельной большой постройкой, дороже честного отказа на контуре без истории.
MIN_REVISIONS = 8


def package_history_reason() -> str | None:
    """None — у образца есть своя история git и в ней ≥ MIN_REVISIONS редакций
    scripts/backlog.py. Иначе — причина честного «не проверено», словами."""
    top = subprocess.run(["git", "-C", str(PACKAGE), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True)
    if top.returncode != 0:
        return (f"образец пакета ({PACKAGE}) — каталог без истории git (выгрузка, не "
                f"репозиторий): случаи стоят на редакциях scripts/backlog.py из истории "
                f"пакета (нужно не меньше {MIN_REVISIONS}), а у выгрузки истории нет")
    if pathlib.Path(top.stdout.strip()).resolve() != PACKAGE.resolve():
        return (f"образец пакета ({PACKAGE}) лежит внутри другого репозитория "
                f"({top.stdout.strip()}) — своей истории пакета у него нет")
    log = subprocess.run(["git", "-C", str(PACKAGE), "log", "--format=%H", "--",
                          "scripts/backlog.py"], capture_output=True, text=True)
    revisions = len([h for h in (log.stdout or "").splitlines() if h.strip()])
    if revisions < MIN_REVISIONS:
        return (f"у scripts/backlog.py в истории образца пакета ({PACKAGE}) редакций "
                f"{revisions}, нужно не меньше {MIN_REVISIONS}: старой версии, отличной "
                f"от HEAD, приёмке взять неоткуда")
    return None


HISTORY_REASON = package_history_reason()
if HISTORY_REASON:
    print(f"⚪ не проверено: {HISTORY_REASON}")
    print("   Это отказ мерить, а не находка: механизм не испытан, и «в порядке» о нём "
          "сказать нельзя.")
    sys.exit(mezo_stand.finish(2))


def pack_state() -> tuple[str, str, str]:
    """Состояние рабочей копии пакета: HEAD · `git status --short` · отпечаток `git diff HEAD`."""
    def git(*args) -> bytes:
        return subprocess.run(["git", "-C", str(PACKAGE), *args], capture_output=True).stdout
    return (git("rev-parse", "HEAD").decode().strip(),
            git("status", "--short").decode("utf-8", "replace").strip(),
            hashlib.sha256(git("diff", "HEAD", "--binary")).hexdigest()[:12])


# 🪤 Контроль «пакет не тронут» сравнивает ДО и ПОСЛЕ, а не требует пустоты: рабочая копия
# может нести чужую незакоммиченную работу (например, перенос в пакет, идущий прямо сейчас),
# и это не след приёмки. Прежняя форма «status пуст» красила именно её — поймано прогоном
# PROTO 13.09 посреди переноса. Отпечаток разницы ловит и повторную правку уже изменённого.
#
# Этот контроль судит разницей состояния (HEAD · status · отпечаток разницы, до и после) — НЕ ЧИНЮ,
# потому что своих имён у следа приёмки в пакете нет: она в нём не коммитит и ничего не сеет, а
# пиши испытуемый мимо стенда, в пакет легли бы настоящие редакции его же файлов — пометить их
# нечем, и суд по своим следам был бы слеп ровно к той беде, ради которой контроль стоит
# (карточка #804). Что держит контроль от ложного провала — замер 21.11.2026:
#   окно ...... весь прогон, около 15 минут (917 с по замеру приёмщика)
#   предмет ... рабочая копия клона пакета: её меняет только git в самом клоне (commit · checkout ·
#               merge · pull) и правка файлов в нём; записки, карточки и память соседей — нет
#   соседи .... у приёмщика образец — его собственный клон, пишет в него только он. В контуре, где
#               образцом служит общий клон пакета, журнал движений HEAD дал 77 движений за 30 суток
#               (17.10–15.11), они пришлись на 12 суток из 30, в самые плотные — 21 ⇒ при ровном
#               потоке совпадение с окном ≈2,7 % на прогон, в плотные сутки до ≈20 %. После 15.11
#               движений нет: пакет правят в отдельных worktree, а они HEAD, status и разницу
#               общего клона не меняют
# Слабое место названо, а не спрятано: движение клона чужой рукой за время прогона провалит
# контроль без вины приёмки — поэтому при провале печатаются оба состояния и подсказка, где сверить.
PACK_BEFORE = pack_state()


def live_meta() -> dict:
    """meta ЖИВОГО контура, только чтение: приёмка обязана его не менять (см. mezo_stand.stand_env)."""
    c = sqlite3.connect(f"file:{mezo_paths.live_db().as_posix()}?mode=ro", uri=True)
    m = dict(c.execute("SELECT key, value FROM meta"))
    c.close()
    return m


# Контроль «meta живого контура не изменилась» тоже судит разницей (сравнение по ключам, до и
# после) — НЕ ЧИНЮ, потому что своих имён у записи стенда в meta нет: источник в ней — сам пакет,
# версия — настоящая редакция из его истории; ту же пару запишет и установка инструментов рукой
# соседа. Суд по своим следам здесь либо слеп к беде 13.09 (см. ниже у stand_env: стенд записал в
# meta живого контура источник и версию), либо неотличим от суда по разнице (карточка #804).
# Замер 21.11.2026:
#   окно ...... весь прогон, около 15 минут
#   предмет ... таблица meta (в контуре замера 14 ключей). Меняет её только установка и обновление
#               инструментов: за трое суток 18–21.11 между двумя копиями базы сменились ровно два
#               ключа — template_commit и template_files_sha, оба установкой
#   соседи .... каждая установка — одна запись; пришедшись на окно, она провалит контроль:
#               ≈1,1 % на прогон за каждую установку в те же сутки (917 с из 86 400). Установку
#               делают по слову владельца и объявляют в ленте до начала
# Слабое место названо: при провале печатаются изменившиеся ключи; если это template_commit и
# template_files_sha, а в ленте на этот час объявлена установка — писал не стенд, прогон повторить.
LIVE_META_BEFORE = live_meta()


def norm(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").rstrip()


def git_show(rev: str, rel: str) -> bytes:
    r = subprocess.run(["git", "-C", str(PACKAGE), "show", f"{rev}:{rel}"], capture_output=True)
    if r.returncode != 0:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: git show {rev}:{rel} в {PACKAGE} не удался — "
                          "пакету нечем поставить приёмку")
    return r.stdout


PACKAGE_GITDIR = subprocess.run(["git", "-C", str(PACKAGE), "rev-parse", "--absolute-git-dir"],
                                capture_output=True, text=True).stdout.strip()


def make_dump_source(dest: pathlib.Path, rel: str, content: bytes) -> None:
    """Возврат OPSSRE ③-1а: источник — ВЫГРУЗКА БЕЗ ИСТОРИИ (копия диска, не git вовсе).

    Только ЧТЕНИЕ пакета: содержимое кладётся сюда данными приёмки (`content`), не git archive
    из PACKAGE — так проще гарантировать РОВНО тот же байт-в-байт текст, что уйдёт в сравнение.
    """
    p = dest / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)


def make_worktree_like_source(dest: pathlib.Path, rel: str, content: bytes) -> None:
    """Возврат OPSSRE ③-1б: источник, у которого `.git` — ФАЙЛ, не каталог (как у git worktree).

    ⚖️ ВЫБОР ИЗ ДВУХ СПОСОБОВ, НАЗВАН ЯВНО (карточка #604 ③, OPSSRE предложил оба):
    `git worktree add` в PACKAGE добавил бы запись в PACKAGE/.git/worktrees — временную,
    но ЗАПИСЬ. Выбран способ БЕЗ единой записи в PACKAGE: файл `.git` кладётся ЗДЕСЬ,
    в `dest`, и указывает НАПРЯМУЮ на PACKAGE/.git (`gitdir: <путь>`) — git понимает эту
    форму (ровно так устроены worktree) и резолвит историю через неё, а сам PACKAGE/.git
    при этом НЕ ПОЛУЧАЕТ НИ ОДНОЙ новой записи: git log/show/rev-parse — команды ТОЛЬКО НА
    ЧТЕНИЕ, PACKAGE ни разу не открывается на запись. Проверено прогоном (см. контроль
    «пакет не тронут» в конце этого файла) и отдельно — командой руками перед правкой.
    """
    p = dest / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    (dest / ".git").write_text(f"gitdir: {PACKAGE_GITDIR}\n", encoding="utf-8")


def make_nested_repo_source(outer_repo: pathlib.Path, rel: str, content: bytes) -> pathlib.Path:
    """Возврат OPSSRE ③-1в: источник — подкаталог ДРУГОГО git-репозитория, НЕ его корень.

    `git init` — В НОВОМ временном каталоге (не в PACKAGE, не рядом): это ЧУЖОЙ репозиторий,
    существующий только ради этого случая, к пакету отношения не имеющий. Возвращает путь
    к ВЛОЖЕННОМУ подкаталогу (то, что уходит в --source), а не к корню чужого репозитория.

    ⚖️ ВЫБОР ПЕРЕСМОТРЕН (PROTO, 13.09, граница OPSSRE «репозиторий без коммитов», записка
    #5116): у чужого репозитория ЕСТЬ коммит — посторонний файл в его корне; вложенное
    содержимое НЕ коммитится (его нет в чужой истории). Прежде коммита не было, и это было
    безразлично: `--show-prefix` отвечает одинаково с историей и без. Но с проверкой «нет ни
    одного коммита» поломка ⑧ (снят `--show-prefix`) на пустом чужом репозитории упёрлась бы
    в неё и покраснела бы НЕ ПО СВОЕЙ причине — соседняя починка прикрыла бы её. С коммитом
    поломка ⑧ снова даёт свою ложь: ищет в ЧУЖОЙ истории и печатает «нет в истории».
    """
    subprocess.run(["git", "init", "-q", str(outer_repo)], check=True)
    (outer_repo / "README-outer.txt").write_text("чужой проект\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(outer_repo), "add", "README-outer.txt"], check=True)
    subprocess.run(["git", "-C", str(outer_repo), "-c", "user.name=bite", "-c", "user.email=bite@local",
                    "commit", "-q", "--no-verify", "-m", "outer"], check=True)
    nested = outer_repo / "nested" / "source"
    p = nested / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    return nested


def make_empty_repo_source(dest: pathlib.Path, rel: str, content: bytes) -> pathlib.Path:
    """Граница OPSSRE (повтор ③-1, записка #5116): источник — КОРЕНЬ git-репозитория, в котором
    нет ни одного коммита. `--git-dir` и `--show-prefix` отвечают как у настоящего, история пуста.
    `git init` — в новом временном каталоге, к пакету отношения не имеющем."""
    subprocess.run(["git", "init", "-q", str(dest)], check=True)
    p = dest / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    return dest


def make_contour(root: pathlib.Path, under_test: pathlib.Path, *, refusal: bool = True) -> pathlib.Path:
    """Свежий контур из ПАКЕТА, с испытуемым update-tools.py (и соседями) НА МЕСТЕ шаблонного.

    refusal=False — отказ записи мимо службы снят. Так просят случаи, чей источник не целая версия пакета, а несколько
    файлов или версия старше отказа: при включённом отказе update-tools такую версию не ставит, и до предмета случая
    дело не дошло бы (сам этот отказ судит bite-update-tools-back.py).

    🪤 ПОЧЕМУ КОПИРУЕМ TARGET ВНУТРЬ, А НЕ ЗОВЁМ ЕГО СНАРУЖИ С --db/MEZO_CONTAINER:
    update-tools.py находит СВОЙ контур через mezo_paths, а mezo_paths резолвится от
    РАСПОЛОЖЕНИЯ ЗАПУЩЕННОГО ФАЙЛА (второй замок, R15a). Позвать живой update-tools.py
    снаружи с чужим --db означало бы читать БД стенда, но ПИСАТЬ в живые .mezosync/scripts —
    ровно та беда, от которой mezo_target.py и заведён (bite-self-update.py решает это так
    же: испытуемый копируется В свежий контур, а не зовётся из живого места).
    """
    db_dir = root / ".mezosync"
    r = subprocess.run([sys.executable, str(INIT), "--name", "bite604", "--path", str(db_dir),
                       "--roles", "COORD"], capture_output=True, text=True, timeout=300,
                      encoding="utf-8", errors="replace",
                      env=mezo_stand.stand_env(root, PYTHONIOENCODING="utf-8", **contour_env()))
    if r.returncode != 0:
        mezo_stand.refuse("⛔ НЕ ЗАПУСТИЛАСЬ: свежий контур не собрался:\n" + (r.stdout or "") + (r.stderr or ""))
    out = (r.stdout or "") + (r.stderr or "")
    tally(out)
    WALL_COUNT["contours"] += 1
    check_ready_used(f"после контура {root.name}", out)
    check_build_count(f"после контура {root.name}", out)
    copy_to_stand_scripts(under_test, db_dir / "scripts")   # испытуемый + соседи — ПОВЕРХ шаблонного
    check_own_service(db_dir)                               # случай Б — до первого запуска инструмента стенда
    if not refusal:
        mezo_stand.strip_wall_guard(db_dir / "mezosync.db")
    return db_dir


OWN_SERVICE = {"seen": 0, "without": []}   # случай Б: сколько стендов проверено · стенды без своей службы


def check_own_service(db_dir: pathlib.Path) -> None:
    """Случай Б (см. шапку): клиент из scripts стенда-контура находит службу этого стенда, а не чужую.

    Модуль службы — тот, что лежит в scripts стенда: им ищет службу клиент стенда. Своей службы у стенда нет
    (нет модуля или current.txt) — стенд записывается в «без своей службы», и итоговая строка Б не проходит."""
    wall_py = db_dir / "scripts" / "mezo_wall.py"
    if not wall_py.is_file():
        OWN_SERVICE["without"].append(db_dir.parent.name)
        return
    spec = importlib.util.spec_from_file_location(f"bite_rev_stand_wall_{WALL_COUNT['contours']}", wall_py)
    wall = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = wall
    spec.loader.exec_module(wall)
    marker = db_dir / "wall" / wall.CURRENT_NAME
    if not marker.is_file():
        OWN_SERVICE["without"].append(db_dir.parent.name)
        return
    exe = db_dir / "wall" / marker.read_text(encoding="utf-8").strip() / wall.EXE_NAME
    try:
        wall.client_sees(db_dir / "scripts", exe)
    except wall.WallError as e:
        case(f"Б клиент из scripts стенда-контура {db_dir.parent.name} находит службу своего стенда", False, str(e))
        print(f"⛔ случай Б провален на стенде {db_dir.parent.name}: прогон остановлен до первого --apply — каждый "
              f"--apply этого стенда отказал бы той же причиной")
        sys.exit(mezo_stand.finish(1))
    OWN_SERVICE["seen"] += 1


# ═══ ОДНА СБОРКА СЛУЖБЫ НА ПРОГОН (см. шапку) ═══
# Модуль установки — тот, которым ставит службу init-group.py пакета: PACKAGE/scripts/mezo_wall.py.
WALL_MODULE = PACKAGE / "scripts" / "mezo_wall.py"
WALL_SERVICE = PACKAGE / "vnext" / "service"
READY_ENV = "MEZO_WALL_READY_BUILD"
READY_TAKEN = f"беру готовую из каталога {READY_ENV}"     # так установка говорит, что взяла готовую
SELF_BUILT = "сборка: dotnet build"                       # так сборка из исходников объявляет запуск dotnet
WALL_PLACED = re.compile(r"сборка ([0-9a-f]{16})(?: установлена| уже есть и цела)")
READY_BUILD_LIMIT_S = 1800                                # сборка (до 900 с) и самопроверка (до 300 с) с запасом
READY_CHILD_ENV: dict = {}       # переменная для среды ДОЧЕРНИХ процессов; пусто — служба в пакете не собирается
WALL_COUNT = {"contours": 0, "taken": 0, "built": 0, "own": 0, "versions": set()}
NO_READY_ENV = "BITE_REV_NO_READY_FOR_CONTOUR"   # нарочная поломка: номер контура, которому готовую сборку не дают
NO_READY_CONTOUR = 0                # номер из NO_READY_ENV; читается после заведения стенда (no_ready_contour)
MEMORY_SAID = "память перед сборкой:"                     # так сборка из исходников называет замер памяти
HIDE_MEMORY_ENV = "BITE_REV_HIDE_OWN_MEMORY_LINE"   # нарочная поломка: строки замера своей сборки скрыты от приёмки
HIDE_OWN_MEMORY = False             # включена ли она; читается после заведения стенда (hide_own_memory_line)


def not_launched(reason: str) -> None:
    """Третий исход — «не запустилась», код 2: механизм не испытан, стенды остаются для осмотра."""
    print(f"⚪ НЕ ЗАПУСТИЛАСЬ: {reason}")
    print("   Это отказ мерить, а не находка: механизм не испытан, и «в порядке» о нём сказать нельзя.")
    sys.exit(mezo_stand.finish(2))


def tally(text: str) -> None:
    """Счёт службы по выводу дочернего процесса: версии, которые он поставил, свои сборки и взятые готовые."""
    WALL_COUNT["taken"] += text.count(READY_TAKEN)
    WALL_COUNT["built"] += text.count(SELF_BUILT)
    WALL_COUNT["versions"].update(WALL_PLACED.findall(text))


def wall_lines(text: str) -> str:
    """Строки установки службы из вывода — чтобы отказ называл, что установка сказала на самом деле."""
    lines = [ln.strip() for ln in text.splitlines()]
    said = [ln for ln in lines if ln.startswith(("сборка", "память перед сборкой")) or READY_ENV in ln]
    return " | ".join(said[:6])[:900] or "строк установки службы в выводе нет"


def check_ready_used(where: str, text: str = "") -> None:
    """Самопроверка: контуры есть, а готовую сборку не взял ни один — механизм не сработал."""
    if READY_CHILD_ENV and WALL_COUNT["contours"] > 0 and WALL_COUNT["taken"] == 0:
        not_launched(f"{where}: контуров собрано {WALL_COUNT['contours']}, а готовую сборку из каталога "
                     f"{READY_ENV} не взял ни один (собирали службу сами: {WALL_COUNT['built']} раз) — "
                     f"служба собиралась бы в каждом контуре заново. Установка сказала: {wall_lines(text)}"
                     + caught_note())


def check_build_count(where: str, text: str = "") -> None:
    """Самопроверка: за прогон служба собрана не больше раз, чем различных версий её исходников он ставил.
    Сборки считаются все — своя сборка прогона и сборки дочерних инструментов; версии тоже все — версия готовой
    сборки прогона и те, что поставили дочерние инструменты."""
    if not READY_CHILD_ENV:
        return
    builds, versions = WALL_COUNT["own"] + WALL_COUNT["built"], len(WALL_COUNT["versions"])
    if builds > versions:
        not_launched(f"{where}: сборок службы за прогон — {builds} (сам прогон — {WALL_COUNT['own']}, дочерние "
                     f"инструменты — {WALL_COUNT['built']}), а различных версий её исходников — {versions}: лишняя "
                     f"сборка — кто-то собрал службу сам, хотя готовая сборка этой версии была. "
                     f"Установка сказала: {wall_lines(text)}" + caught_note())


def caught_note() -> str:
    """Слова в отказе самопроверки при включённой нарочной поломке, когда её контур уже собран: поломка поймана.
    Без поломки и до её контура — пусто."""
    if NO_READY_CONTOUR and WALL_COUNT["contours"] >= NO_READY_CONTOUR:
        return f" НАРОЧНАЯ ПОЛОМКА {NO_READY_ENV}={NO_READY_CONTOUR} ПОЙМАНА этой самопроверкой."
    return ""


def no_ready_contour() -> int:
    """Номер контура нарочной поломки из переменной BITE_REV_NO_READY_FOR_CONTOUR; переменной нет — 0."""
    given = os.environ.get(NO_READY_ENV, "").strip()
    if not given:
        return 0
    if not given.isdigit() or int(given) < 1:
        not_launched(f"{NO_READY_ENV}={given!r}: нужен номер контура — целое от 1")
    return int(given)


def hide_own_memory_line() -> bool:
    """Включена ли нарочная поломка BITE_REV_HIDE_OWN_MEMORY_LINE: переменной нет — нет, значение 1 — да."""
    given = os.environ.get(HIDE_MEMORY_ENV, "").strip()
    if given not in ("", "1"):
        not_launched(f"{HIDE_MEMORY_ENV}={given!r}: поломку включает только значение 1")
    return given == "1"


def own_build_memory(out: str, how: str, hidden: bool) -> str:
    """Третья самопроверка. Возвращает строку замера памяти своей сборки прогона — ту, что стоит в выводе сборки
    раньше объявления запуска dotnet; сборки из исходников не было — пустую: мерить было нечего. Сборка была, а
    строки замера перед ней нет — «не запустилась»: служба собрана без замера памяти.
    hidden — нарочная поломка: строки замера из вывода убраны. Сборки не было — поломка не измерена; сборка
    была — отказ называет поломку пойманной; отказа нет — поломка не поймана, код 1."""
    if hidden:
        print(f"нарочная поломка {HIDE_MEMORY_ENV}=1: строки замера памяти своей сборки от приёмки скрыты")
        if SELF_BUILT not in out:
            not_launched(f"нарочная поломка {HIDE_MEMORY_ENV} НЕ ИЗМЕРЕНА: сборка прогона {how} — из исходников "
                         f"служба не собиралась, скрывать нечего. Нужен пакет без готовой сборки этого "
                         f"отпечатка в дереве")
        out = "\n".join(ln for ln in out.splitlines() if not ln.strip().startswith(MEMORY_SAID))
    built_at = out.find(SELF_BUILT)
    if built_at < 0:
        return ""
    said = [ln.strip() for ln in out[:built_at].splitlines() if ln.strip().startswith(MEMORY_SAID)]
    if not said:
        not_launched(f"служба для прогона собрана из исходников, а строки замера памяти («{MEMORY_SAID} …») раньше "
                     f"объявления запуска dotnet в выводе сборки нет — сборка без замера. Сборка сказала: "
                     f"{wall_lines(out)}"
                     + (f" НАРОЧНАЯ ПОЛОМКА {HIDE_MEMORY_ENV}=1 ПОЙМАНА этой самопроверкой." if hidden else ""))
    if hidden:
        print(f"⛔ НАРОЧНАЯ ПОЛОМКА {HIDE_MEMORY_ENV}=1 НЕ ПОЙМАНА: строки замера скрыты, а сборка без замера принята")
        sys.exit(mezo_stand.finish(1))
    return said[-1]


def contour_env() -> dict:
    """Переменные для init-group очередного контура: каталог готовых сборок получают все, кроме контура нарочной
    поломки — ему переменная ставится пустой, и установка каталога не смотрит."""
    if NO_READY_CONTOUR and WALL_COUNT["contours"] + 1 == NO_READY_CONTOUR:
        print(f"нарочная поломка {NO_READY_ENV}={NO_READY_CONTOUR}: контур №{NO_READY_CONTOUR} каталога готовых сборок не получает")
        return {READY_ENV: ""}
    return READY_CHILD_ENV


# Среда для всего, что запускается на стенде, — общий помощник mezo_stand.stand_env (записка #5096):
# контейнер — САМ стенд, а не среда вызывающего. Своя функция приёмки заменена им 13.09 (OPSSRE).
# 🩸 НАЙДЕНО PROTO 13.09 прогоном копии из образца с MEZO_CONTAINER живого контура: среда
# наследовалась испытуемым, mezo_paths берёт контейнер ИЗ СРЕДЫ раньше, чем от расположения
# файла, — и --apply стенда записал meta ЖИВОГО контура (источник и версию). Файлы
# инструментов не тронуты только потому, что у живого контура нет отпечатков установки.


def run(tool: pathlib.Path, *extra, timeout=180):
    env = mezo_stand.stand_env(tool.resolve().parents[2], PYTHONIOENCODING="utf-8",   # …/<стенд>/.mezosync/scripts/<инструмент>
                               **READY_CHILD_ENV)
    p = subprocess.run([sys.executable, str(tool), *extra], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, timeout=timeout)
    out = (p.stdout or "") + (p.stderr or "")
    tally(out)
    check_build_count(f"после запуска {tool.name}", out)
    return p.returncode, out


def meta_of(db: pathlib.Path) -> dict:
    c = sqlite3.connect(str(db))
    m = dict(c.execute("SELECT key, value FROM meta"))
    c.close()
    return m


def drop_fingerprints(db: pathlib.Path, *names: str) -> None:
    c = sqlite3.connect(str(db))
    sha = json.loads(dict(c.execute(
        "SELECT key, value FROM meta WHERE key='template_files_sha'")).get("template_files_sha")
        or "{}")
    for n in names:
        sha.pop(n, None)
    c.execute("UPDATE meta SET value=? WHERE key='template_files_sha'",
             (json.dumps(sha, ensure_ascii=False),))
    c.commit()
    c.close()


# ═══ ВЫБОР СТАРОГО КОММИТА — ЗАМЕРОМ ПО ИСТОРИИ ПАКЕТА, А НЕ ВПИСАН РУКОЙ: вписанный хеш
# протухнет, как только история пакета продвинется настолько, что он выпадет из окна
# (или, наоборот, совпадёт с HEAD после сквош-мержа) — и приёмка станет краснить или
# зеленеть не по своей причине.
_log = subprocess.run(["git", "-C", str(PACKAGE), "log", "--format=%H", "--",
                       "scripts/backlog.py"], capture_output=True, text=True)
_hist = [h for h in (_log.stdout or "").splitlines() if h.strip()]
if len(_hist) < 8:
    mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: у scripts/backlog.py в {PACKAGE} меньше 8 редакций в истории "
                      f"({len(_hist)}) — приёмке не на чем стоять")
OLD_REV = _hist[7]                                    # заведомо старше HEAD на 7+ редакций
CHANGED_REV = _hist[6]                                # СЛЕДУЮЩАЯ (более новая) правка того же пути —
                                                        # для случая ③-2 «пакет сменил её»
HEAD_CONTENT = git_show("HEAD", "scripts/backlog.py")
OLD_CONTENT = git_show(OLD_REV, "scripts/backlog.py")
if norm(HEAD_CONTENT) == norm(OLD_CONTENT):
    mezo_stand.refuse("⛔ НЕ ЗАПУСТИЛАСЬ: выбранный старый коммит не отличается от HEAD — "
                      "случай ② не будет различающим")
OLD_DATE = subprocess.run(["git", "-C", str(PACKAGE), "log", "-1", "--format=%as", OLD_REV],
                          capture_output=True, text=True).stdout.strip()
CHANGED_DATE = subprocess.run(["git", "-C", str(PACKAGE), "log", "-1", "--format=%as", CHANGED_REV],
                              capture_output=True, text=True).stdout.strip()

stand = mezo_stand.new("bite-604-rev-")

# ═══ А стенд не получает чужой адрес службы — ПЕРВЫМ, до сборки службы и до первого контура (см. шапку)
if not origin_case(stand / "origin-case"):
    print(f"\n🔴 ИТОГ: {OK} из {OK + FAIL}")
    sys.exit(mezo_stand.finish(1))

# ═══ служба: собрать ОДИН раз в каталог стенда; дочерним процессам — переменная с этим каталогом
NO_READY_CONTOUR = no_ready_contour()
HIDE_OWN_MEMORY = hide_own_memory_line()
if (WALL_SERVICE / "GordiWall" / "GordiWall.csproj").is_file():
    _wall_spec = importlib.util.spec_from_file_location("bite_rev_mezo_wall", WALL_MODULE)
    WALL = importlib.util.module_from_spec(_wall_spec)
    _wall_spec.loader.exec_module(WALL)
    if getattr(WALL, "READY_ENV", None) != READY_ENV:
        not_launched(f"установка службы пакета ({WALL_MODULE}) не знает каталога готовых сборок {READY_ENV} — "
                     f"контуры собирали бы службу каждый сам; модуль установки старше приёмки")
    READY_DIR = stand / "wall-ready"
    _ready_env = mezo_stand.stand_env(stand, PYTHONIOENCODING="utf-8")
    _ready_env.pop(READY_ENV, None)          # своя сборка прогона — из исходников пакета, не из чужого каталога
    _t_ready = time.monotonic()
    try:
        _rb = subprocess.run([sys.executable, str(WALL_MODULE), "build", "--source", str(WALL_SERVICE),
                              "--dest", str(READY_DIR)], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", env=_ready_env, timeout=READY_BUILD_LIMIT_S, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        not_launched(f"служба для прогона не собралась за {READY_BUILD_LIMIT_S} с")
    _rb_out = (_rb.stdout or "") + (_rb.stderr or "")
    if _rb.returncode != 0:
        not_launched(f"служба для прогона не собралась (код {_rb.returncode}): "
                     + " | ".join(_rb_out.strip().splitlines()[-4:])[:900])
    _want = WALL.source_digest(WALL_SERVICE)
    try:
        _ready_name = (READY_DIR / WALL.CURRENT_NAME).read_text(encoding="utf-8").strip()
        WALL.verify_folder(READY_DIR / _ready_name, _want)
    except (OSError, WALL.WallError) as e:
        not_launched(f"сборка службы для прогона в {READY_DIR} негодна: {e}")
    if _ready_name != _want[:WALL.DIGEST_SHORT]:
        not_launched(f"сборка службы для прогона называет отпечаток {_ready_name}, а исходники пакета — "
                     f"{_want[:WALL.DIGEST_SHORT]}")
    _how = ("собрана из исходников" if SELF_BUILT in _rb_out
            else "взята готовой из дерева пакета" if "беру готовую из дерева источника" in _rb_out
            else "уже стояла")
    _memory = own_build_memory(_rb_out, _how, HIDE_OWN_MEMORY)
    print(f"служба для прогона: отпечаток {_ready_name} → {READY_DIR} ({_how}, {time.monotonic() - _t_ready:.0f} с); "
          f"контурам — переменной {READY_ENV} в их среде")
    if _memory:
        print(f"   {_memory}")
    READY_CHILD_ENV[READY_ENV] = str(READY_DIR)
    WALL_COUNT["own"] = 1 if SELF_BUILT in _rb_out else 0
    WALL_COUNT["versions"].add(_ready_name)
    if NO_READY_CONTOUR and not WALL_COUNT["own"]:
        not_launched(f"нарочная поломка {NO_READY_ENV} НЕ ИЗМЕРЕНА: сборка прогона {_how} — контур без каталога "
                     f"готовых сборок возьмёт готовую из дерева пакета и службу не соберёт, лишнюю сборку "
                     f"показать нечем. Нужен пакет без готовой сборки этого отпечатка в дереве")
else:
    print(f"служба для прогона: исходников службы в пакете нет ({WALL_SERVICE}) — собирать нечего, "
          f"самопроверка готовой сборки не судится")
    if NO_READY_CONTOUR:
        not_launched(f"нарочная поломка {NO_READY_ENV} НЕ ИЗМЕРЕНА: исходников службы в пакете нет")
    if HIDE_OWN_MEMORY:
        not_launched(f"нарочная поломка {HIDE_MEMORY_ENV} НЕ ИЗМЕРЕНА: исходников службы в пакете нет")

# ═══ ② --rev берёт названную версию (не HEAD) + source в meta не меняется без слова
t1 = stand / "t1"
db1_dir = make_contour(t1, TARGET, refusal=False)
db1 = db1_dir / "mezosync.db"
upd1 = db1_dir / "scripts" / "update-tools.py"
meta_before = meta_of(db1)

rc1, out1 = run(upd1, "--source", str(PACKAGE), "--rev", OLD_REV, "--apply")
consumer_backlog = db1_dir / "scripts" / "backlog.py"
took_old = consumer_backlog.exists() and norm(consumer_backlog.read_bytes()) == norm(OLD_CONTENT)
case("② --rev берёт названную версию, а не HEAD/latest",
     rc1 == 0 and took_old, f"код {rc1} · содержимое = версии {OLD_REV[:12]}: {took_old}")

meta_after = meta_of(db1)
case("② source в meta НЕ меняется от разового --source без --record-source",
     meta_after.get("template_source") == meta_before.get("template_source")
     and meta_after.get("template_source") != str(PACKAGE),
     f"было {meta_before.get('template_source')} · стало {meta_after.get('template_source')}")

# 🪤 Первый --apply взял СТАРУЮ версию пакета — и вместе с ней мог заменить сам update-tools.py
# стенда, если его отпечаток совпал с установленным (так бывает, когда испытуемый уже лежит
# в пакете). Второй прогон тогда шёл бы старым инструментом без --record-source. Возвращаем
# испытуемого на место — поймано PROTO 13.09 сразу после переноса в пакет.
# Соседей — тоже: копия кладёт только недостающих, а прежний mezo_paths.py испытуемому не подходит.
for neighbour in mezo_stand.neighbours_of(TARGET):
    (db1_dir / "scripts" / neighbour.name).unlink(missing_ok=True)
copy_to_stand_scripts(TARGET, db1_dir / "scripts")
rc1b, out1b = run(upd1, "--source", str(PACKAGE), "--rev", OLD_REV, "--record-source", "--apply")
meta_after2 = meta_of(db1)
case("② встречный: --record-source МЕНЯЕТ источник в meta — слово дано явно",
     rc1b == 0 and meta_after2.get("template_source") == str(PACKAGE),
     f"стало {meta_after2.get('template_source')}")

# ═══ ③ у «❓» — версия появления + следующая смена (НЕ «последнее совпадение», возврат
# OPSSRE ③-2); встречный — «нет в истории»
t2 = stand / "t2"
db2_dir = make_contour(t2, TARGET)
db2 = db2_dir / "mezosync.db"
upd2 = db2_dir / "scripts" / "update-tools.py"

(db2_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
ghost_marker = ("# УНИКАЛЬНАЯ ПОДСТАВА bite-update-tools-rev, которой в истории пакета не будет: "
        + hashlib.sha256(os.urandom(16)).hexdigest() + "\n")
(db2_dir / "scripts" / "write-message.py").write_text(ghost_marker, encoding="utf-8")
drop_fingerprints(db2, "backlog.py", "write-message.py")

rc2, out2 = run(upd2, "--source", str(PACKAGE))
appearance_sig = f"версия пакета от {OLD_DATE} (коммит {OLD_REV[:12]})"
changed_sig = f"пакет сменил её {CHANGED_DATE} (коммит {CHANGED_REV[:12]})"
case("③ у файла без отпечатка печатается дата и коммит ПОЯВЛЕНИЯ версии, а не последнего совпадения",
     rc2 == 0 and appearance_sig in out2
     and "backlog.py" in out2.split(appearance_sig)[0].splitlines()[-1],
     f"код {rc2} · ищем «{appearance_sig}» рядом с backlog.py")
case("③-2 подпись несёт ОБЕ даты: появления И следующей смены («пакет сменил её»)",
     rc2 == 0 and appearance_sig in out2 and changed_sig in out2
     and out2.index(appearance_sig) < out2.index(changed_sig) < out2.index(appearance_sig) + 200,
     f"ищем рядом «{appearance_sig}; {changed_sig}»")
case("③ встречный: содержимого нет в истории пакета — сказано так, а не выдумана дата",
     rc2 == 0 and "в истории пакета такого содержимого нет" in out2
     and "write-message.py" in out2.split("в истории пакета такого содержимого нет")[0]
         .splitlines()[-1],
     f"код {rc2}")

# ═══ ③-CRLF КАРТОЧКА #626: тот же опыт, что ③, но УСТАНОВЛЕННЫЙ файл явно лежит в форме
# CRLF (mezo_stand.crlf_twin) — как он лежит у контура-потребителя после git-чекаута на
# Windows, а не платформенной случайностью объекта из истории пакета (git-блоб — LF).
# Дата появления обязана найтись всё равно: сравнение по СОДЕРЖИМОМУ (norm — уже
# нормализует CRLF→LF), а не по байтам истории.
t2e = stand / "t2e"
db2e_dir = make_contour(t2e, TARGET)
upd2e = db2e_dir / "scripts" / "update-tools.py"
old_content_crlf = mezo_stand.crlf_twin(OLD_CONTENT.decode("utf-8")).encode("utf-8")
(db2e_dir / "scripts" / "backlog.py").write_bytes(old_content_crlf)
(db2e_dir / "scripts" / "write-message.py").write_text(ghost_marker, encoding="utf-8")
drop_fingerprints(db2e_dir / "mezosync.db", "backlog.py", "write-message.py")
rc2e, out2e = run(upd2e, "--source", str(PACKAGE))
installed_is_crlf = old_content_crlf != OLD_CONTENT and b"\r\n" in old_content_crlf
case("③-CRLF тот же опыт: установленный файл явно в форме CRLF — дата появления версии "
     "всё равно находится",
     installed_is_crlf and rc2e == 0 and appearance_sig in out2e
     and "backlog.py" in out2e.split(appearance_sig)[0].splitlines()[-1],
     f"код {rc2e} · установленный файл явно в форме CRLF: {installed_is_crlf}")

# ═══ ③-3 (возврат OPSSRE): после --apply без --overwrite-unknown — ПРАВДА, а не обещание
# «следующий прогон скажет определённо» (он НЕ скажет — отпечаток пишется только взятым
# файлам, «❓» без него так и останутся «❓»). Тот же t2/db2 — backlog.py и write-message.py
# всё ещё без отпечатка, всё ещё «❓».
rc2b, out2b = run(upd2, "--source", str(PACKAGE), "--apply")
case("③-3 после --apply БЕЗ --overwrite-unknown нет ложного обещания «скажет определённо»",
     rc2b == 0 and "следующий прогон скажет" not in out2b,
     f"код {rc2b} · искомая ложь отсутствует: {'следующий прогон скажет' not in out2b}")
case("③-3 вместо обещания — правда: «останутся «❓»» и рецепт (--overwrite-unknown / ничего)",
     rc2b == 0 and "останутся «❓»" in out2b and "--overwrite-unknown" in out2b,
     f"код {rc2b}")
rc2c, out2c = run(upd2, "--source", str(PACKAGE))          # план ЕЩЁ РАЗ — без --apply
# 🪤 КАРТОЧКА #677: прежде здесь ждали «❓» у backlog.py — но его текст есть в истории пакета, и
# с этой карточки --apply его БЕРЁТ (случай ⑪). «❓» на следующих прогонах остаётся только у
# текста, которого в истории нет, — его здесь и ищем.
NOT_IN_HISTORY = "в истории пакета такого содержимого нет"
case("③-3 встречный: следующий план ДЕЙСТВИТЕЛЬНО показывает тот же «❓» у файла вне истории пакета — "
     "обещание было ложным не только на словах",
     rc2c == 0 and NOT_IN_HISTORY in out2c
     and "❓ write-message.py" in out2c.split(NOT_IN_HISTORY)[0].splitlines()[-1],
     f"код {rc2c}")

# ═══ ③-1а (возврат OPSSRE): источник — ВЫГРУЗКА БЕЗ ИСТОРИИ. Обязана сказать «истории нет»,
# а НЕ «в истории такого содержимого нет» — это РАЗНЫЕ ответы: второй лжёт, что смотрели.
t2a = stand / "t2a"
db2a_dir = make_contour(t2a, TARGET, refusal=False)
upd2a = db2a_dir / "scripts" / "update-tools.py"
dump_src = stand / "dump-source"
make_dump_source(dump_src, "scripts/backlog.py", HEAD_CONTENT)
(db2a_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2a_dir / "mezosync.db", "backlog.py")
rc2a, out2a = run(upd2a, "--source", str(dump_src))
case("③-1а источник-выгрузка (без .git вовсе) → «истории у источника нет», не выдумана дата",
     rc2a == 0 and "истории у источника нет" in out2a
     and "в истории пакета такого содержимого нет" not in out2a
     and "версия пакета от" not in out2a,
     f"код {rc2a}")

# ═══ ③-1б (возврат OPSSRE, ГЛАВНЫЙ по этому возврату): источник — как git WORKTREE
# (`.git` ФАЙЛ, не каталог). Прежняя проверка `(path / ".git").is_dir()` считала такой
# источник НЕ-гитом и лгала «в истории нет» — 44 ложных находки из 45 у OPSSRE. `.git`
# здесь — ФАЙЛ-УКАЗАТЕЛЬ на PACKAGE/.git (см. make_worktree_like_source): PACKAGE
# при этом НИ РАЗУ не открывается на запись — контроль «пакет не тронут» ниже это проверяет.
t2b = stand / "t2b"
db2b_dir = make_contour(t2b, TARGET, refusal=False)
upd2b = db2b_dir / "scripts" / "update-tools.py"
worktree_src = stand / "worktree-like-source"
make_worktree_like_source(worktree_src, "scripts/backlog.py", HEAD_CONTENT)
(db2b_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2b_dir / "mezosync.db", "backlog.py")
rc2b_wt, out2b_wt = run(upd2b, "--source", str(worktree_src))
case("③-1б источник с `.git`-ФАЙЛОМ (как worktree) → история найдена, не «истории нет»",
     rc2b_wt == 0 and appearance_sig in out2b_wt and "истории у источника нет" not in out2b_wt,
     f"код {rc2b_wt} · ищем «{appearance_sig}»")

# ═══ ③-1в (возврат OPSSRE №2, ГЛАВНЫЙ по этому возврату): источник — подкаталог ДРУГОГО
# git-репозитория, не его корень. `git rev-parse --git-dir` из подкаталога находит .git ЭТОГО
# чужого репозитория (идёт вверх по дереву) — прежняя редакция принимала это за историю
# ПАКЕТА. Обязана сказать «каталог внутри другого репозитория», а НЕ «нет в истории»: второе
# лгало бы, что смотрели в правильном месте.
t2c = stand / "t2c"
db2c_dir = make_contour(t2c, TARGET, refusal=False)
upd2c = db2c_dir / "scripts" / "update-tools.py"
outer_repo = stand / "outer-repo"
nested_src = make_nested_repo_source(outer_repo, "scripts/backlog.py", HEAD_CONTENT)
(db2c_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2c_dir / "mezosync.db", "backlog.py")
rc2c_nested, out2c_nested = run(upd2c, "--source", str(nested_src))
case("③-1в источник — подкаталог чужого репозитория → «каталог внутри другого репозитория»",
     rc2c_nested == 0 and "каталог внутри другого репозитория" in out2c_nested
     and str(outer_repo) in out2c_nested
     and "в истории пакета такого содержимого нет" not in out2c_nested
     and "версия пакета от" not in out2c_nested,
     f"код {rc2c_nested} · назван корень чужого репозитория: {str(outer_repo) in out2c_nested}")

# ═══ ③-1г (граница OPSSRE из повтора ③-1, записка #5116): источник — корень репозитория без
# единого коммита. История пуста; «в истории пакета такого содержимого нет» лгало бы, что искали.
t2d = stand / "t2d"
db2d_dir = make_contour(t2d, TARGET, refusal=False)
upd2d = db2d_dir / "scripts" / "update-tools.py"
empty_repo_src = make_empty_repo_source(stand / "empty-repo-source", "scripts/backlog.py", HEAD_CONTENT)
(db2d_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2d_dir / "mezosync.db", "backlog.py")
rc2d, out2d = run(upd2d, "--source", str(empty_repo_src))
case("③-1г источник — репозиторий без единого коммита → «нет ни одного коммита», не «нет в истории»",
     rc2d == 0 and "нет ни одного коммита" in out2d
     and "в истории пакета такого содержимого нет" not in out2d
     and "версия пакета от" not in out2d,
     f"код {rc2d}")

# ═══ ⑪ КАРТОЧКА #677 (Э3, находка контура AIA 05.10 21:30 UTC): файл без отпечатка, чей текст —
# версия пакета из его истории, своей правки не несёт. Прежде инструмент сам печатал «версия пакета
# от …» и всё равно требовал --overwrite-unknown — потребитель стоял на шаге обновления.
def unknown_pair_contour(root: pathlib.Path, tool: pathlib.Path) -> pathlib.Path:
    """Контур с двумя файлами без отпечатка: backlog.py — СТАРАЯ версия пакета (есть в истории),
    write-message.py — текст, которого в истории пакета нет (ghost_marker)."""
    db_dir = make_contour(root, tool)
    (db_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
    (db_dir / "scripts" / "write-message.py").write_text(ghost_marker, encoding="utf-8")
    drop_fingerprints(db_dir / "mezosync.db", "backlog.py", "write-message.py")
    return db_dir


def line_of(out: str, name: str) -> str:
    """Строка плана, где стоит имя файла (первая), или пустая строка."""
    return next((ln for ln in out.splitlines() if f" {name} " in ln), "")


def installed_fingerprint(db_dir: pathlib.Path, name: str):
    return json.loads(meta_of(db_dir / "mezosync.db").get("template_files_sha") or "{}").get(name)


t11 = stand / "t11"
db11_dir = unknown_pair_contour(t11, TARGET)
upd11 = db11_dir / "scripts" / "update-tools.py"
rc11, out11 = run(upd11, "--source", str(PACKAGE))
line11 = line_of(out11, "backlog.py")
case("⑪а файл без отпечатка, чей текст — версия пакета: план ставит его в «≠ … обновится» с подписью "
     "версии и «своей правки нет», а не в «❓»",
     rc11 == 0 and line11.lstrip().startswith("≠") and "обновится" in line11
     and appearance_sig in line11 and "своей правки нет" in line11,
     f"код {rc11} · строка: {line11.strip()[:200] or '(нет строки с backlog.py)'}")

rc11b, out11b = run(upd11, "--source", str(PACKAGE), "--apply")
took_head = norm((db11_dir / "scripts" / "backlog.py").read_bytes()) == norm(HEAD_CONTENT)
fp11 = installed_fingerprint(db11_dir, "backlog.py")
case("⑪б --apply БЕЗ --overwrite-unknown берёт его и пишет ему отпечаток",
     rc11b == 0 and took_head and bool(fp11),
     f"код {rc11b} · текст = версии пакета HEAD: {took_head} · отпечаток записан: {bool(fp11)}")

ghost_kept = (db11_dir / "scripts" / "write-message.py").read_text(encoding="utf-8") == ghost_marker
case("⑪в встречный: текст, которого в истории пакета нет, остаётся «❓», не тронут и без отпечатка",
     rc11b == 0 and ghost_kept and installed_fingerprint(db11_dir, "write-message.py") is None
     and "❓ write-message.py" in line_of(out11, "write-message.py"),
     f"текст на месте: {ghost_kept}")

t11g = stand / "t11g"
db11g_dir = make_contour(t11g, TARGET, refusal=False)
upd11g = db11g_dir / "scripts" / "update-tools.py"
dump_src11 = stand / "dump-source-11"
make_dump_source(dump_src11, "scripts/backlog.py", HEAD_CONTENT)
(db11g_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db11g_dir / "mezosync.db", "backlog.py")
rc11g, out11g = run(upd11g, "--source", str(dump_src11), "--apply")
old_kept = norm((db11g_dir / "scripts" / "backlog.py").read_bytes()) == norm(OLD_CONTENT)
case("⑪г встречный: истории у источника нет — старая версия НЕ берётся (доказать «своей правки нет» нечем)",
     rc11g == 0 and old_kept and "истории у источника нет" in out11g,
     f"код {rc11g} · прежний текст на месте: {old_kept}")

# ═══ ⑫ КОНТРОЛЬ нарочной поломкой: снят разбор «текст найден в истории пакета» — такие файлы
# снова «❓». Красить ОБЯЗАНА ⑪а и ⑪б — своей причиной (backlog.py в «❓» и не взят); ⑪в — нет.
broken7_dir = stand / "broken7"
broken7_tool = mezo_stand.copy_tool(TARGET, broken7_dir)
broken7_src = broken7_tool.read_text(encoding="utf-8")
anchor7 = '        old_pack = [rel for rel in unknown if (history.get(rel) or {}).get("found")]\n'
if broken7_src.count(anchor7) != 1:
    print("⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: строка разбора «найден в истории пакета» не найдена в испытуемом "
          "ровно один раз — поломка ⑫ бьёт мимо", file=sys.stderr)
    sys.exit(mezo_stand.finish(1))   # сломана сама приёмка, а не среда — потому не код 2
broken7_tool.write_text(broken7_src.replace(anchor7, "        old_pack = []\n"), encoding="utf-8")
t12 = stand / "t12"
db12_dir = unknown_pair_contour(t12, broken7_tool)
upd12 = db12_dir / "scripts" / "update-tools.py"
rc12, out12 = run(upd12, "--source", str(PACKAGE))
rc12b, out12b = run(upd12, "--source", str(PACKAGE), "--apply")
line12 = line_of(out12, "backlog.py")
still_old = norm((db12_dir / "scripts" / "backlog.py").read_bytes()) == norm(OLD_CONTENT)
case("⑫ поломка (снят разбор «найден в истории») ПРОВАЛИВАЕТ ⑪а и ⑪б своей причиной: файл снова «❓» и не взят",
     rc12 == 0 and rc12b == 0 and line12.lstrip().startswith("❓") and still_old,
     f"строка: {line12.strip()[:160]} · старый текст остался: {still_old}")
case("⑫ та же поломка НЕ трогает ⑪в: текст вне истории по-прежнему «❓» и не тронут",
     (db12_dir / "scripts" / "write-message.py").read_text(encoding="utf-8") == ghost_marker
     and "❓ write-message.py" in line_of(out12, "write-message.py"),
     "")

# ═══ ⑥ КОНТРОЛЬ нарочной поломкой: --rev молча игнорируется (rev=rev → rev=None)
# Поломка стоит внутри fetch_noting_refusal(): оба вызывающих места (запись источника и само
# обновление) ходят в fetch() только через неё, и строка «return fetch(source, rev=rev)» в
# испытуемом одна — её единственность сверяет vnext/tools/guard-break-anchors.py.
# 🩸 БЕЗ ЭТОГО СЛУЧАЯ приёмка могла бы зеленеть по СЛУЧАЙНОЙ причине (например, если бы
# --rev тихо не долетал до fetch()). Ломаем РОВНО эту строку и смотрим, что покраснеет:
# должны покраснеть ОБА случая ②, завязанных на --rev, и НИ ОДИН случай ③ — он от --rev
# не зависит вовсе, и его зелёный цвет обязан остаться зелёным.
broken_dir = stand / "broken"
broken_tool = mezo_stand.copy_tool(TARGET, broken_dir)
original_text = broken_tool.read_text(encoding="utf-8")
broken_text = original_text.replace("return fetch(source, rev=rev)", "return fetch(source, rev=None)")
if broken_text == original_text:
    print("⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: строка для поломки «return fetch(source, rev=rev)» не найдена в "
          "испытуемом — переименовали аргумент, поломка бьёт мимо", file=sys.stderr)
    sys.exit(mezo_stand.finish(1))   # сломана сама приёмка, а не среда — потому не код 2
broken_tool.write_text(broken_text, encoding="utf-8")

t3 = stand / "t3"
db3_dir = make_contour(t3, broken_tool, refusal=False)
db3 = db3_dir / "mezosync.db"
upd3 = db3_dir / "scripts" / "update-tools.py"
meta3_before = meta_of(db3)
rc3, out3 = run(upd3, "--source", str(PACKAGE), "--rev", OLD_REV, "--apply")
meta3_after = meta_of(db3)
meta3_changed = sorted(k for k in set(meta3_before) | set(meta3_after)
                       if meta3_before.get(k) != meta3_after.get(k))
consumer_backlog3 = db3_dir / "scripts" / "backlog.py"
broken_took_old = (consumer_backlog3.exists()
                        and norm(consumer_backlog3.read_bytes()) == norm(OLD_CONTENT))
# Контур собран из HEAD пакета, поэтому «старая версия не взята» верно и тогда, когда сломанный
# инструмент отказал и не поставил ничего. Поломка засчитывается, только если установка дошла
# до конца: код 0 и запись об установке в meta изменилась.
last_line3 = (out3.strip().splitlines() or [""])[-1][:160]
case("⑥ поломка (--rev игнорируется) ПРОВАЛИВАЕТ случай «--rev берёт названную версию»",
     rc3 == 0 and bool(meta3_changed) and not broken_took_old,
     f"код {rc3} · запись об установке изменилась: {', '.join(meta3_changed) or 'нет'} · "
     f"старая версия взята: {broken_took_old}"
     + ("" if rc3 == 0 else f" · последняя строка вывода: {last_line3}"))

t4 = stand / "t4"
db4_dir = make_contour(t4, broken_tool)
db4 = db4_dir / "mezosync.db"
upd4 = db4_dir / "scripts" / "update-tools.py"
(db4_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
(db4_dir / "scripts" / "write-message.py").write_text(ghost_marker, encoding="utf-8")
drop_fingerprints(db4, "backlog.py", "write-message.py")
rc4, out4 = run(upd4, "--source", str(PACKAGE))
case("⑥ та же поломка НЕ трогает случай ③ (он от --rev не зависит)",
     rc4 == 0 and appearance_sig in out4
     and "в истории пакета такого содержимого нет" in out4,
     f"код {rc4} — ③ обязан по-прежнему пройти при поломке, которая бьёт только --rev")

# ═══ ⑦ КОНТРОЛЬ нарочной поломкой (возврат OPSSRE): git_history_root() возвращён к старой
# проверке `(path / ".git").is_dir()`. Красить ОБЯЗАНА ровно ③-1б (worktree-подобный
# источник — там разница между способами и есть сам предмет находки OPSSRE) и НЕ обязана
# красить ③-1а (там и старая, и новая проверка одинаково честно отвечают «истории нет» —
# .git там нет вовсе, никакого различия способ проверки не вносит).
broken2_dir = stand / "broken2"
broken2_tool = mezo_stand.copy_tool(TARGET, broken2_dir)
old_check_src = broken2_tool.read_text(encoding="utf-8")
old_check_anchor = "            history_repo, reason = git_history_root(probe_dir)\n"
old_check_replacement = (
    "            history_repo, reason = ((probe_dir, \"\") if (probe_dir / \".git\").is_dir()\n"
    "                                    else (None, \"источник не git-репозиторий "
    "(нарочная поломка ③-1)\"))\n")
if old_check_anchor not in old_check_src:
    print("⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: строка для поломки «git_history_root(probe_dir)» не найдена "
          "в испытуемом — переименовали переменную/функцию, поломка бьёт мимо", file=sys.stderr)
    sys.exit(mezo_stand.finish(1))   # сломана сама приёмка, а не среда — потому не код 2
broken2_tool.write_text(old_check_src.replace(old_check_anchor, old_check_replacement),
                        encoding="utf-8")

t2b_broken = stand / "t2b-broken"
db2b_broken_dir = make_contour(t2b_broken, broken2_tool, refusal=False)
upd2b_broken = db2b_broken_dir / "scripts" / "update-tools.py"
worktree_src2 = stand / "worktree-like-source-2"
make_worktree_like_source(worktree_src2, "scripts/backlog.py", HEAD_CONTENT)
(db2b_broken_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2b_broken_dir / "mezosync.db", "backlog.py")
rc7a, out7a = run(upd2b_broken, "--source", str(worktree_src2))
case_1b_turned_red = "истории у источника нет" in out7a
case("⑦ поломка (вернули `.is_dir()`) ПРОВАЛИВАЕТ ровно ③-1б: worktree-подобный источник",
     rc7a == 0 and case_1b_turned_red,
     f"код {rc7a} · «истории у источника нет» напечатано (ложно): {case_1b_turned_red}")

t2a_broken = stand / "t2a-broken"
db2a_broken_dir = make_contour(t2a_broken, broken2_tool, refusal=False)
upd2a_broken = db2a_broken_dir / "scripts" / "update-tools.py"
dump_src2 = stand / "dump-source-2"
make_dump_source(dump_src2, "scripts/backlog.py", HEAD_CONTENT)
(db2a_broken_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2a_broken_dir / "mezosync.db", "backlog.py")
rc7b, out7b = run(upd2a_broken, "--source", str(dump_src2))
case_1a_stayed_green = "истории у источника нет" in out7b
case("⑦ та же поломка НЕ трогает ③-1а: у обеих проверок один честный ответ («истории нет»)",
     rc7b == 0 and case_1a_stayed_green,
     f"код {rc7b} · ответ прежний («истории нет»): {case_1a_stayed_green} — "
     f"назван честно: этот случай поломка НЕ проваливает, различие способов проверки тут не видно")

# ═══ ⑧ КОНТРОЛЬ нарочной поломкой (возврат OPSSRE №2): убрана ИМЕННО проверка
# `--show-prefix` внутри git_history_root — `--git-dir` остаётся (③-1б по-прежнему находит
# worktree), но чужой репозиторий больше не отсекается. Красить ОБЯЗАНА ровно ③-1в
# (подкаталог чужого репо) и НЕ обязана трогать ③-1а (там `--git-dir` уже отказывает раньше,
# до show-prefix) и ③-1б (там `--show-prefix` и с проверкой был пуст — снятие проверки
# для НЕГО ничего не меняет).
broken3_dir = stand / "broken3"
broken3_tool = mezo_stand.copy_tool(TARGET, broken3_dir)
prefix_check_src = broken3_tool.read_text(encoding="utf-8")
prefix_check_anchor = (
    "    prefix = subprocess.run([\"git\", \"-C\", str(path), \"rev-parse\", \"--show-prefix\"],\n"
    "                            capture_output=True, text=True)\n"
    "    if (prefix.stdout or \"\").strip():\n"
    "        top = subprocess.run([\"git\", \"-C\", str(path), \"rev-parse\", \"--show-toplevel\"],\n"
    "                             capture_output=True, text=True)\n"
    "        outer_root = (top.stdout or \"\").strip() or \"корень не определился\"\n"
    "        return None, f\"каталог внутри другого репозитория ({outer_root})\"\n")
if prefix_check_anchor not in prefix_check_src:
    print("⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: блок проверки --show-prefix не найден в испытуемом дословно "
          "— переписали git_history_root, поломка бьёт мимо", file=sys.stderr)
    sys.exit(mezo_stand.finish(1))   # сломана сама приёмка, а не среда — потому не код 2
# снимается ТОЛЬКО блок --show-prefix; проверка «нет ни одного коммита» ниже него остаётся
broken3_tool.write_text(prefix_check_src.replace(prefix_check_anchor, ""), encoding="utf-8")

t2c_broken = stand / "t2c-broken"
db2c_broken_dir = make_contour(t2c_broken, broken3_tool, refusal=False)
upd2c_broken = db2c_broken_dir / "scripts" / "update-tools.py"
outer_repo2 = stand / "outer-repo-2"
nested_src2 = make_nested_repo_source(outer_repo2, "scripts/backlog.py", HEAD_CONTENT)
(db2c_broken_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2c_broken_dir / "mezosync.db", "backlog.py")
rc8a, out8a = run(upd2c_broken, "--source", str(nested_src2))
# красит СВОЕЙ причиной: фраза пропала И вернулась прежняя ложь — поиск в ЧУЖОЙ истории
case_1v_turned_red = ("каталог внутри другого репозитория" not in out8a
                      and "в истории пакета такого содержимого нет" in out8a)
case("⑧ поломка (сняли --show-prefix) ПРОВАЛИВАЕТ ровно ③-1в: подкаталог чужого репозитория",
     rc8a == 0 and case_1v_turned_red,
     f"код {rc8a} · фраза пропала и вернулось ложное «нет в истории»: {case_1v_turned_red}")

t2b_broken3 = stand / "t2b-broken3"
db2b_broken3_dir = make_contour(t2b_broken3, broken3_tool, refusal=False)
upd2b_broken3 = db2b_broken3_dir / "scripts" / "update-tools.py"
worktree_src3 = stand / "worktree-like-source-3"
make_worktree_like_source(worktree_src3, "scripts/backlog.py", HEAD_CONTENT)
(db2b_broken3_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2b_broken3_dir / "mezosync.db", "backlog.py")
rc8b, out8b = run(upd2b_broken3, "--source", str(worktree_src3))
case("⑧ та же поломка НЕ трогает ③-1б: там --show-prefix и раньше был пуст",
     rc8b == 0 and appearance_sig in out8b,
     f"код {rc8b} · ③-1б обязан по-прежнему пройти — сняли проверку, которая для него не "
     f"срабатывала")

t2a_broken3 = stand / "t2a-broken3"
db2a_broken3_dir = make_contour(t2a_broken3, broken3_tool, refusal=False)
upd2a_broken3 = db2a_broken3_dir / "scripts" / "update-tools.py"
dump_src3 = stand / "dump-source-3"
make_dump_source(dump_src3, "scripts/backlog.py", HEAD_CONTENT)
(db2a_broken3_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2a_broken3_dir / "mezosync.db", "backlog.py")
rc8c, out8c = run(upd2a_broken3, "--source", str(dump_src3))
case("⑧ та же поломка НЕ трогает ③-1а: `--git-dir` там отказывает раньше show-prefix",
     rc8c == 0 and "истории у источника нет" in out8c,
     f"код {rc8c}")

# ═══ ⑨ КОНТРОЛЬ нарочной поломкой (граница OPSSRE, записка #5116): снята ИМЕННО проверка
# «нет ни одного коммита». Красить ОБЯЗАНА ровно ③-1г — и своей причиной: вернулась ложь «нет в
# истории»; НЕ обязана трогать ③-1б (там HEAD есть — проверка для него не срабатывала).
broken4_dir = stand / "broken4"
broken4_tool = mezo_stand.copy_tool(TARGET, broken4_dir)
head_check_src = broken4_tool.read_text(encoding="utf-8")
head_check_anchor = (
    "    head = subprocess.run([\"git\", \"-C\", str(path), \"rev-parse\", \"--verify\", \"-q\", \"HEAD\"],\n"
    "                          capture_output=True, text=True)\n"
    "    if head.returncode != 0:\n"
    "        return None, \"в репозитории-источнике нет ни одного коммита\"\n")
if head_check_anchor not in head_check_src:
    print("⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: блок проверки «нет ни одного коммита» не найден в испытуемом "
          "дословно — переписали git_history_root, поломка бьёт мимо", file=sys.stderr)
    sys.exit(mezo_stand.finish(1))   # сломана сама приёмка, а не среда — потому не код 2
broken4_tool.write_text(head_check_src.replace(head_check_anchor, ""), encoding="utf-8")

t2d_broken = stand / "t2d-broken"
db2d_broken_dir = make_contour(t2d_broken, broken4_tool, refusal=False)
upd2d_broken = db2d_broken_dir / "scripts" / "update-tools.py"
empty_repo_src2 = make_empty_repo_source(stand / "empty-repo-source-2", "scripts/backlog.py", HEAD_CONTENT)
(db2d_broken_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2d_broken_dir / "mezosync.db", "backlog.py")
rc9a, out9a = run(upd2d_broken, "--source", str(empty_repo_src2))
case_1g_turned_red = ("нет ни одного коммита" not in out9a
                      and "в истории пакета такого содержимого нет" in out9a)
case("⑨ поломка (сняли проверку HEAD) ПРОВАЛИВАЕТ ровно ③-1г: вернулось ложное «нет в истории»",
     rc9a == 0 and case_1g_turned_red,
     f"код {rc9a} · фраза пропала и вернулась прежняя ложь: {case_1g_turned_red}")

t2b_broken4 = stand / "t2b-broken4"
db2b_broken4_dir = make_contour(t2b_broken4, broken4_tool, refusal=False)
upd2b_broken4 = db2b_broken4_dir / "scripts" / "update-tools.py"
worktree_src4 = stand / "worktree-like-source-4"
make_worktree_like_source(worktree_src4, "scripts/backlog.py", HEAD_CONTENT)
(db2b_broken4_dir / "scripts" / "backlog.py").write_bytes(OLD_CONTENT)
drop_fingerprints(db2b_broken4_dir / "mezosync.db", "backlog.py")
rc9b, out9b = run(upd2b_broken4, "--source", str(worktree_src4))
case("⑨ та же поломка НЕ трогает ③-1б: там HEAD есть",
     rc9b == 0 and appearance_sig in out9b,
     f"код {rc9b}")

# ═══ ⑩ КАРТОЧКА #608, ШАГ 3: update-tools печатает строку о правилах пакета — и когда
# источник несёт базу правил, и когда её нет. rules-from-pack.py копируем в контур ОТДЕЛЬНО
# от TARGET: update-tools зовёт его подпроцессом по строковому пути, а не импортом, и
# copy_tool() по AST-соседям такую связь не видит — граница названа в её же шапке (docstring
# copy_tool: «не чинит уже написанные приёмки, которые копируют файл своей рукой»).
RFP_TOOL = mezo_target.script("rules-from-pack.py")


def make_minimal_source(root: pathlib.Path, with_pack_db: bool) -> pathlib.Path:
    """Минимальный источник для update-tools: пустой scripts/ (диффу нечего брать — нам
    важна только строка о правилах, не сам перенос файлов) и, по флагу, rules/pack-rules.db
    по контракту rules-from-pack.py (та же схема, что у bite-rules-from-pack.py)."""
    (root / "scripts").mkdir(parents=True, exist_ok=True)
    if with_pack_db:
        rules_dir = root / "rules"
        rules_dir.mkdir(parents=True, exist_ok=True)
        pconn = sqlite3.connect(str(rules_dir / "pack-rules.db"))
        pconn.executescript(
            "CREATE TABLE pack_rules (rule_set TEXT, rule_key TEXT, body TEXT, locked_by TEXT, "
            "text_sha TEXT, pack_updated_at TEXT, pack_commit TEXT, removed_at TEXT, "
            "PRIMARY KEY (rule_set, rule_key));"
            "CREATE TABLE pack_rules_history (rule_set TEXT, rule_key TEXT, text_sha TEXT, "
            "body TEXT, locked_by TEXT, first_commit TEXT, first_seen_at TEXT, replaced_at TEXT, "
            "PRIMARY KEY (rule_set, rule_key, text_sha));"
            "CREATE TABLE pack_rules_meta (key TEXT PRIMARY KEY, value TEXT);"
        )
        pconn.commit()
        pconn.close()
    return root


t10 = stand / "t10"
db10_dir = make_contour(t10, TARGET, refusal=False)
upd10 = db10_dir / "scripts" / "update-tools.py"
copy_to_stand_scripts(RFP_TOOL, db10_dir / "scripts")   # испытуемый зовёт его подпроцессом

src_with_db = make_minimal_source(stand / "pack-with-rules-db", with_pack_db=True)
src_without_db = make_minimal_source(stand / "pack-without-rules-db", with_pack_db=False)

rc10a, out10a = run(upd10, "--source", str(src_with_db))
case("⑩а update-tools печатает «правила пакета: …» в ПЛАНЕ, когда у источника есть база правил",
     rc10a == 0 and "правила пакета: " in out10a,
     f"код {rc10a} · строка найдена: {'правила пакета: ' in out10a}")

rc10b, out10b = run(upd10, "--source", str(src_without_db))
case("⑩б update-tools печатает «в пакете нет базы правил», когда у источника её нет — не молчит",
     rc10b == 0 and "в пакете нет базы правил" in out10b,
     f"код {rc10b} · строка найдена: {'в пакете нет базы правил' in out10b}")

rc10c, out10c = run(upd10, "--source", str(src_with_db), "--apply")
case("⑩в строка о правилах пакета печатается и ПОСЛЕ --apply, не только в плане",
     rc10c == 0 and "правила пакета: " in out10c,
     f"код {rc10c} · строка найдена: {'правила пакета: ' in out10c}")

# ── ⑩ КОНТРОЛЬ нарочной поломкой (требование задания, п3): update-tools больше НЕ зовёт
# print_pack_rules_summary — случай ⑩а обязан провалиться ИМЕННО по этой причине.
broken5_dir = stand / "broken5"
broken5_tool = mezo_stand.copy_tool(TARGET, broken5_dir)
broken5_src = broken5_tool.read_text(encoding="utf-8")
# Отступ у двух вызовов РАЗНЫЙ (план — глубже вложен, чем итог --apply) — образец режет
# ЦЕЛУЮ строку по отступу, а не литеральный текст с зашитыми пробелами: иначе снятие одного
# отступа оставило бы обрывок пробелов перед следующей строкой и испортило бы синтаксис файла.
call_pattern = re.compile(r"[ \t]*print_pack_rules_summary\(db, tools, src_dir\)\n")
occurrences = len(call_pattern.findall(broken5_src))
if occurrences != 2:
    print(f"⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: строка вызова print_pack_rules_summary встречена "
          f"{occurrences} раз (ждали 2) — испытуемое изменилось, поломка бьёт мимо", file=sys.stderr)
    sys.exit(mezo_stand.finish(1))   # сломана сама приёмка, а не среда — потому не код 2
broken5_tool.write_text(call_pattern.sub("", broken5_src), encoding="utf-8")

t10d = stand / "t10d"
db10d_dir = make_contour(t10d, broken5_tool, refusal=False)
upd10d = db10d_dir / "scripts" / "update-tools.py"
copy_to_stand_scripts(RFP_TOOL, db10d_dir / "scripts")
src_with_db2 = make_minimal_source(stand / "pack-with-rules-db-2", with_pack_db=True)
rc10e, out10e = run(upd10d, "--source", str(src_with_db2))
case("⑩ ПОЛОМКА (сняты оба вызова print_pack_rules_summary) ПРОВАЛИВАЕТ ровно случай ⑩а — своей "
     "причиной",
     rc10e == 0 and "правила пакета: " not in out10e,
     f"код {rc10e} · строка пропала: {'правила пакета: ' not in out10e}")

# ── ⑩г ОТЗЫВ PROTO (карточка #608, шаг 3): инструмента rules-from-pack.py нет НИ у контура,
# НИ в источнике — update-tools обязан назвать ОБА места, а не соврать «приедет обновлением»
# (та ложь заставила бы ждать инструмент, который никогда не приедет). src_without_db — тот же
# минимальный источник, что и в случае ⑩б: он никогда не несёт rules-from-pack.py
# (make_minimal_source кладёт только пустой scripts/).
# 🩸 КОНТУР БЕЗ ИНСТРУМЕНТА СТЕНД ДЕЛАЕТ САМ, А НЕ ПОЛАГАЕТСЯ НА ПАКЕТ. make_contour() собирает
# контур init-group.py ИЗ РАБОЧЕЙ КОПИИ ПАКЕТА, а с переносом карточки #608 (14.09) пакет несёт
# scripts/rules-from-pack.py — и свежий контур получает его сам. Прежний комментарий здесь
# («контур честно остаётся без него») был верен, пока пакет инструмента не нёс: 14.09 11:04 UTC
# случай провалился на ИСПРАВНОМ update-tools.py — стенд перестал строить свою предпосылку
# (найдено PROTO прогоном после переноса в пакет). ⇒ убираем файл из контура стенда явно
# и проверяем, что его там нет, до запуска.
def drop_rfp_from_stand(db_dir: pathlib.Path) -> None:
    rfp_in_stand = db_dir / "scripts" / "rules-from-pack.py"
    if rfp_in_stand.exists():
        rfp_in_stand.unlink()
    if rfp_in_stand.exists():
        mezo_stand.refuse("⛔ НЕ ЗАПУСТИЛАСЬ: rules-from-pack.py не убран из контура стенда — случай ⑩г "
                          "проверял бы не то")


t10g = stand / "t10g"
db10g_dir = make_contour(t10g, TARGET, refusal=False)
drop_rfp_from_stand(db10g_dir)           # это и есть случай: у контура инструмента нет
upd10g = db10g_dir / "scripts" / "update-tools.py"
rc10g, out10g = run(upd10g, "--source", str(src_without_db))
case("⑩г строка о правилах пакета честно называет ОБА места, где инструмента нет — не путает "
     "с «приедет обновлением»",
     rc10g == 0 and "нет ни у контура, ни в источнике" in out10g
     and "приедет этим обновлением" not in out10g,
     f"код {rc10g} · строка: {out10g.strip().splitlines()[-1] if out10g.strip() else '(пусто)'}")

# ── ⑩г КОНТРОЛЬ нарочной поломкой: снимаем именно различение «источник несёт инструмент /
# не несёт» — инструмент начинает ВСЕГДА печатать «приедет обновлением», даже когда его нет
# нигде. Красит РОВНО случай ⑩г (там источник тоже пуст — «приедет» там ложь), а случаи
# ⑩а/⑩б/⑩в не трогает: там rules-from-pack.py у контура ЕСТЬ, и до этой ветки исполнение
# вообще не доходит (rfp.exists() истинно раньше).
broken6_dir = stand / "broken6"
broken6_tool = mezo_stand.copy_tool(TARGET, broken6_dir)
broken6_src = broken6_tool.read_text(encoding="utf-8")
anchor6 = (
    '        if (src_dir / "scripts" / "rules-from-pack.py").exists():\n'
    '            print("сверка правил пакета: инструмента rules-from-pack.py у контура нет — он "\n'
    '                  "приедет этим обновлением")\n'
    '        else:\n'
    '            print("сверка правил пакета: инструмента rules-from-pack.py нет ни у контура, "\n'
    '                  "ни в источнике")\n'
    '        return\n'
)
if broken6_src.count(anchor6) != 1:
    print("⛔ ПРИЁМКА НЕ СОСТОЯЛАСЬ: якорь ветвления «приедет / нет нигде» в update-tools.py "
          "найден не ровно один раз — испытуемое изменилось, поломка бьёт мимо", file=sys.stderr)
    sys.exit(mezo_stand.finish(1))   # сломана сама приёмка, а не среда — потому не код 2
patched6 = broken6_src.replace(
    anchor6,
    '        print("сверка правил пакета: инструмента rules-from-pack.py у контура нет — он "\n'
    '              "приедет этим обновлением")\n'
    '        return\n',
)
broken6_tool.write_text(patched6, encoding="utf-8")

t10h = stand / "t10h"
db10h_dir = make_contour(t10h, broken6_tool, refusal=False)
drop_rfp_from_stand(db10h_dir)           # та же предпосылка, что у ⑩г
upd10h = db10h_dir / "scripts" / "update-tools.py"
rc10i, out10i = run(upd10h, "--source", str(src_without_db))
case("⑩г ПОЛОМКА (снято различение источника) ПРОВАЛИВАЕТ ровно случай ⑩г — своей причиной (лжёт "
     "«приедет», хотя нет нигде)",
     rc10i == 0 and "приедет этим обновлением" in out10i
     and "нет ни у контура, ни в источнике" not in out10i,
     f"код {rc10i} · строка: {out10i.strip().splitlines()[-1] if out10i.strip() else '(пусто)'}")

_without = OWN_SERVICE["without"]
case("Б клиенты из scripts каждого стенда-контура находят службу своего стенда, а не чужую",
     OWN_SERVICE["seen"] == WALL_COUNT["contours"] and OWN_SERVICE["seen"] > 0 and not _without,
     f"проверено стендов {OWN_SERVICE['seen']} из {WALL_COUNT['contours']}"
     + (f" · без своей службы: {', '.join(_without)}" if _without else ""))

print("---- контроль: рабочая копия пакета не тронута ----")
pack_after = pack_state()
case("контроль: рабочая копия пакета та же, что до приёмки — приёмка ничего в ней не изменила",
     pack_after == PACK_BEFORE,
     f"до: {PACK_BEFORE[0][:12]} · разница {PACK_BEFORE[2]} · {PACK_BEFORE[1][:160] or '(чисто)'}\n"
     f"   после: {pack_after[0][:12]} · разница {pack_after[2]} · {pack_after[1][:160] or '(чисто)'}"
     + ("" if pack_after == PACK_BEFORE else
        "\n   если за время прогона клон пакета двигала чужая рука (commit, checkout, merge, pull), "
        "приёмка не виновата — она в пакете не коммитит: сверь журнал движений HEAD клона и повтори прогон"))
live_after = live_meta()
changed = sorted(k for k in set(LIVE_META_BEFORE) | set(live_after)
                 if LIVE_META_BEFORE.get(k) != live_after.get(k))
case("контроль: meta живого контура не изменилась — стенд писал только в себя",
     not changed, "изменились ключи: " + (", ".join(changed) or "нет")
     + ("" if not changed else
        " — если это template_commit и template_files_sha, а в ленте на этот час объявлена установка "
        "инструментов, писал не стенд: повтори прогон"))

print("---- служба: одна сборка на прогон ----")
_versions = sorted(WALL_COUNT["versions"])
print(f"служба: различных версий исходников ставил прогон — {len(_versions)} ({', '.join(_versions) or 'ни одной'}) · "
      f"дочерние инструменты собирали службу сами — {WALL_COUNT['built']} раз · взяли готовую из каталога "
      f"{READY_ENV} — {WALL_COUNT['taken']} раз · контуров собрано — {WALL_COUNT['contours']} · сам прогон собрал "
      f"службу — {WALL_COUNT['own']} раз")
if FAIL == 0:
    check_ready_used("в конце прогона")
    check_build_count("в конце прогона")
    if NO_READY_CONTOUR:
        print(f"⛔ НАРОЧНАЯ ПОЛОМКА {NO_READY_ENV}={NO_READY_CONTOUR} НЕ ПОЙМАНА: прогон дошёл до конца — контуров собрано "
              f"{WALL_COUNT['contours']}, а лишней сборки ни одна самопроверка не увидела")
        sys.exit(mezo_stand.finish(1))
print(f"\n{'✅' if FAIL == 0 else '🔴'} ИТОГ: {OK} из {OK + FAIL}")
sys.exit(mezo_stand.finish(0 if FAIL == 0 else 1))
