#!/usr/bin/env python
# SURFACES: phoenix
# -*- coding: utf-8 -*-
"""ФОРМЫ ВЫЗОВА ИЗ ПАМЯТИ РОЛЕЙ: отвечает ли КАЖДАЯ из них на самом деле.

ПОВОД (проба-канарейка 2026-08-09). Последняя строка промпта запуска PROTO —
`role-rights.py list --role <РОЛЬ>` — падала у ЛЮБОЙ роли: параметр с именем роли
готовился и терялся по дороге в запрос. Форма БЕЗ имени роли работала, поэтому дефект
жил незамеченным. Приёмка была ЗЕЛЁНОЙ: она звала только рабочую форму.
> 🎯 Зелёная проверка означает ровно то, что она ПОЗВАЛА. Не больше.

ПРЕДМЕТ. Роль при пробуждении зовёт команды, выписанные в её памяти. Если такая команда
падает или её файла нет — роль встречает ошибку в первые же секунды жизни, и это выглядит
её виной. Здесь каждая форма ЗАПУСКАЕТСЯ по-настоящему, на КОПИИ базы.

ФОРМА = скрипт + подкоманда + набор ФЛАГОВ (без значений). Значения берутся свои: в памяти
на их месте стоят заглушки вроде <РОЛЬ>. Именно набор флагов и решает — падение 09.08
случалось ровно при наличии `--role`.

ТРИ ИСХОДА, НИКОГДА НЕ ДВА:
    ✅ отвечает          запустилась, вернула 0 или осмысленный отказ
    🔴 ПАДАЕТ / НЕТ ФАЙЛА  роль получит traceback или «can't open file», а у тонкого
                          клиента — строку «тело <имя>: …» (код 70) или «служба не найдена» (69)
    ⚠️ НЕ ПРОВЕРЕНА      названа причина: вне контура · двигает курсор · нет способа
                          указать копию базы. «Не проверена» — это НЕ «в порядке».

⛔ ЖИВУЮ БАЗУ НЕ ТРОГАЕТ: читает её только на чтение и работает на копии во временной папке.
Формы, гасящие одноразовый ключ (`--ack`), не запускаются вовсе — они СЪЕЛИ БЫ ключ у роли.

⛔ ИСПОЛНЯЕТ ПРОГРАММУ ТОЛЬКО ИЗ ТРЁХ МЕСТ (карточка #803): испытуемый каталог скриптов, каталог самой
проверки, корень шаблона (из его копии в рабочем каталоге прогона). Память ролей пишут многие руки,
и путь в ней может вести куда угодно. Форма, чья программа лежит в ином месте, НЕ ИСПОЛНЯЕТСЯ — ни
целиком, ни по --help — и получает свой исход: «путь ведёт вне стенда, не исполнялось» (в домашнем
прогоне — «вне контура»). Она считается в «не проверены» и отдельной строкой итога; её проверяет
хозяин программы. Перечень исполненного печатает флаг --list-executed.
"""
import argparse
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале
import mezo_paths  # пути машины выводятся, не впечатаны (#153)

LIVE_SCRIPTS = mezo_paths.live_scripts()


def home_scripts() -> Path:
    """Скрипты контура, где стоит САМА проверка: признак базы вверх от её файла, затем ключ
    container файла путей, и только затем MEZO_CONTAINER — копии вне контейнера без файла путей
    узнать свой контур больше неоткуда.

    Это тот же поиск, что у mezo_paths.container_root, но среда в нём ПОСЛЕДНЯЯ, а не первая.
    По ответу resolve() отличает испытуемую копию от живого каталога. LIVE_SCRIPTS для этого не
    годится: приёмка зовёт проверку со средой стенда, среда первой делала «живым» сам стенд, и
    проверка уходила к целым файлам по путям из памяти (карточка #613). Умолчания --db и
    --scripts-root остаются от LIVE_SCRIPTS — контур, названный вызывающим."""
    def is_db(path: Path) -> bool:          # то же, что mezo_paths._is_db_file: файл и не пуст
        try:
            return path.is_file() and path.stat().st_size > 0
        except OSError:
            return False

    start = Path(__file__).resolve().parent
    for cand in (start, *start.parents):
        if is_db(cand / ".mezosync" / "mezosync.db"):
            return cand / ".mezosync" / "scripts"
    declared = mezo_paths.local_path("container", __file__)
    if declared.outcome == mezo_paths.LOCAL_DECLARED and is_db(declared.path / ".mezosync" / "mezosync.db"):
        return declared.path / ".mezosync" / "scripts"
    return LIVE_SCRIPTS


HOME_SCRIPTS = home_scripts()
VNEXT_TOOLS = Path(__file__).resolve().parent
TEMPLATE_ROOT = mezo_paths.template_root()     # относительные пути вида «vnext/tools/» — сюда
LIVE_DB = LIVE_SCRIPTS.parent / "mezosync.db"
CANON = [Path(str(mezo_paths.container_root() / "CLAUDE.md"))]

# 🩸 ГРУППА «py» ЗАВЕДЕНА 27.08 (заявка @COORD, записка #4011, карточка #332). Слово
# «python» захватывалось совпадением БЕЗЫМЯННО, а признак команды искал его в тексте
# ДО совпадения — то есть в пустоте. Условие «или перед именем есть python» не срабатывало
# НИ РАЗУ: командой признавалось только то, что стои́т внутри блока кода.
# 📏 Замер живой базы 27.08 17:11 UTC: строк «python <путь>.py» ВНЕ блоков кода — 109,
# проверялось из них 0. Каноническая форма записи вызова в прозе не судилась вовсе,
# а прибор при этом честно говорил «упомянуто, но не команда» — и это читалось
# как «там нечего смотреть».
CALL = re.compile(
    r"(?P<py>python\s+)?(?P<path>(?:[A-Za-z]:)?[^\s`'\"|]*[\\/])?(?P<script>[a-z0-9_-]+\.py)",
    re.I)
# Хвост команды заканчивается там, где начинается ЧУЖОЕ: разделитель перечня « · »,
# бэктик/труба (как раньше) — а начало СЛЕДУЮЩЕЙ команды в той же строке режется
# позицией её головы (см. collect). Пока хвост тянулся до конца строки, флаги второй
# команды прилипали к первой и рождали форму, которой нет ни в одной памяти:
# «list --role X (закрыть: status <id> done --actor X)» читалось как «list --actor --role»
# и красило ВЕРНУЮ строку (карточка #203, замер 15.08 — три ложных красных).
SEG_END = re.compile(r"\s+·\s+|[`|]")
FLAG = re.compile(r"--[a-z][a-z0-9-]*")
SUB = re.compile(r"^\s+(?!-)([a-z][a-z0-9-]*)\b")

# Долгие ПО СВОЕЙ ПРИРОДЕ команды: честный прогон занимает минуты, и порог на «висит»
# для них лжёт («работает дольше порога» ≠ «висит» — вторая половина карточки #203).
# Форма сверяется по --help (разборщик аргументов тот же), о чём говорится вслух.
LONG_BY_NATURE = {"bite-all.py": "полный прогон всех приёмок — минуты по своей природе"}
FORM_LIMIT = 90   # с на одну форму; дольше — «ВИСНЕТ». Флаг --form-timeout — для приёмки (карточка #720)
# Что исполнено за прогон: путь программы → число запусков. Пишет run_bounded — единственное место
# запуска, — поэтому запуск мимо перечня невозможен (карточка #803)
EXECUTED = defaultdict(int)


def kill_tree(proc):
    """Гасит форму ВМЕСТЕ с её детьми — по номеру своего процесса, только своё дерево.

    🩸 Карточка #720: предел subprocess.run(timeout=…) гасит лишь прямого ребёнка. 17.10 после
    оборванных форм остались четыре процесса без родителя (вложенная проверка форм и --help двух
    скриптов), а их трубы держали вывод — ожидание конца вывода само грозило повиснуть."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        import signal
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    try:
        proc.kill()
    except OSError:
        pass


def run_bounded(argv, limit, env=None):
    """Запуск формы с пределом: CompletedProcess, или None — форма не уложилась в limit секунд.

    ⚖️ ВСЕ запуски формы идут через эту функцию: --help долгой, первый с --db, повторный без --db.
    Прежде повторный звал subprocess.run БЕЗ перехвата предела, и форма-читатель без --db, идущая
    дольше 90 с, роняла ВСЮ проверку трассировкой вместо строки «ВИСНЕТ» (карточка #720: 17.10 два
    прогона на живой памяти Atlas оборвались на разных формах, не дойдя до итога). Одна функция на
    все три места — чтобы перехват не мог снова потеряться в одном из них.
    Здесь же запуск записывается в перечень исполненного (карточка #803)."""
    EXECUTED[str(argv[1])] += 1
    group = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
             else {"start_new_session": True})
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", env=env, **group)
    try:
        out, err = proc.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        try:
            proc.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            pass   # трубу держит процесс вне дерева: итог проверки важнее хвоста вывода
        return None
    return subprocess.CompletedProcess(argv, proc.returncode, out, err)

# ⚠️ ЗНАЧЕНИЯ ПОДСТАВЛЯЕМ СВОИ. В памяти на их месте заглушки (<РОЛЬ>, <нота.md>):
# запуск с ними доказывал бы только то, что заглушка не является ролью.
# 🩸 КАРТОЧКА #686 (2026-10-17): имена ролей здесь стояли литералами Atlas — --role PROTO ·
# --to CORE · --cc COORD · --actor PROTO. В контуре без роли PROTO форма отказывала «роли нет»
# (код 1, без трассировки), и разбор ниже засчитывал отказ как «✅ отвечает». Теперь имена
# берутся из КОПИИ базы (roles_from_data), а отказ «роли нет» — отдельный провал (role_absent).
def values(flag, ctx):
    return {
        "--role": [ctx["role"]], "--limit": ["1"], "--section": ["state"],
        "--file": [ctx["file"]], "--body-file": [ctx["file"]], "--done-when-file": [ctx["file"]],
        "--save-state": [ctx["file"]], "--save-plan": [ctx["file"]],
        "--key": ["rule8-destructive"], "--to": [ctx["to"]], "--cc": [ctx["cc"]],
        "--root": [ctx["dir"]], "--poll": ["проверка формы вызова"],
        "--actor": [ctx["role"]], "--title": ["проверка формы"], "--id": ["1"],
        "--tag": ["проба"], "--track": ["проба"], "--priority": ["normal"],
        "--why": ["проверка формы"], "--on": ["проверка формы"], "--remote": [],
    }.get(flag, [])


def roles_from_data(db):
    """Какие имена ролей подставлять — ИЗ КОПИИ БАЗЫ, а не литералами контура Atlas.

    Годна роль, которую узнают механизмы: живая в roles, с отметкой прочитанного и с памятью.
    Порядок — по числу записок в ленте (самые деятельные первыми), при равенстве — по имени.
    --cc — координатор (mezo_paths.find_coordinator); --role и --actor — первая годная роль
    не координатор; --to — следующая. Годных нет — None: подставить нечего, отказ словами.
    """
    con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    try:
        usable = [r for r, in con.execute(
            "SELECT role FROM roles WHERE lifecycle='alive' "
            "AND role IN (SELECT reader_role FROM read_cursors) "
            "AND role IN (SELECT role FROM phoenix)")]
        try:
            notes = dict(con.execute("SELECT writer_role, count(*) FROM messages_all GROUP BY 1"))
        except sqlite3.Error:
            notes = {}
        coordinator = mezo_paths.find_coordinator(con).name
    finally:
        con.close()
    usable.sort(key=lambda r: (-notes.get(r, 0), r))
    if not usable:
        return None
    others = [r for r in usable if r != coordinator] or usable
    role = others[0]
    to = next((r for r in others if r != role), coordinator or role)
    return {"role": role, "to": to, "cc": coordinator or role, "coordinator": coordinator}


# ⚖️ ОТКАЗ «РОЛИ НЕТ» — НЕ ОТВЕТ (карточка #686): механизм отказал не по форме, а потому, что
# подставленной роли в контуре нет. Форма тогда не проверена по сути, и засчитывать её как
# «отвечает» значит пройти проверку на отказе. Признак — кусок строки «роль … нет», ВНУТРИ которого
# стоит подставленное имя роли. Имена — те, что РЕАЛЬНО подставлены в вызов (флаги
# ROLE_FLAGS), а не те, что ждались: иначе литерал, вернувшийся в values(), обошёл бы признак.
# ⚖️ Граница (возврат OPSSRE, записка #5935): прежде имя искалось по ВСЕЙ строке, а флаг «--role»
# считался словом «роль». Шапка отчёта guard-printed-forms.py («--role CORE --full; роль взята:
# флаг --role) · НЕ запускались (нет …») засчитывалась отказом, хотя форма отвечала отчётом с кодом 1.
# Нужны ОБЕ половины: без любой шапка снова совпадает. Настоящие отказы пакета ставят имя между
# словом и «нет» («роли X нет среди читателей», «роли X нет в реестре») — граница их не теряет.
# ⚖️ «У РОЛИ X НЕТ …» — РОЛЬ ЕСТЬ, НЕТ ДРУГОГО (карточка #722, находка OPSSRE, записка #5948):
# «у роли X открытых карточек нет» (read-phoenix.py) · «У роли X нет раздела» (memory-records.py,
# memory-archive.py) · «у роли X записей нет» · «у роли X нет ни одной записки» (signal-templates.py).
# Притяжательное «у» предполагает, что роль есть; при коде ≠ 0 признак звал бы такую строку
# отказом «роли нет». Настоящие отказы пакета «у» перед словом не ставят.
ROLE_FLAGS = ("--role", "--actor", "--to", "--cc")
ROLE_ABSENT = re.compile(r"(?<![-\w])(?<!\bу )(рол[ьиейю]|role)\b.{0,60}?\b(нет|не найден\w*|незнаком\w*|"
                         r"не заведен\w*|не существует|unknown|not found)", re.I)


def role_absent(out, names):
    """Строка вывода, где подставленное имя роли стоит ВНУТРИ куска «роль … нет»; нет — None."""
    def named(span):
        return any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", span) for n in names if n)
    return next((line for line in out.splitlines()
                 if any(named(m.group(0)) for m in ROLE_ABSENT.finditer(line))), None)


# ── Э4 (тела механизмов перенесены в службу GordiWall): тонкий клиент на сбой отвечает НЕ
# трассировкой, а ОДНОЙ строкой. Тело упало внутри службы — «тело <имя>: <причина>» и код 70;
# службы нет или она не поднялась — «служба не найдена или не запустилась: …» и код 69.
# Ветка «ПАДАЕТ» ищет трассировку и обе пропускала: форма с упавшим телом печаталась
# «✅ отвечает» — класс дефекта 09.08 (`role-rights.py list --role` падал) снова стал невидим.
# ⚖️ СБОЙ ТЕЛА СУДИТ ОДИН КОД 70 (находка приёмки 05.12.2026). Прежде нужны были И код, И строка,
# НАЧИНАЮЩАЯСЯ словом «тело »: клиент, успевший напечатать часть ответа без перевода строки, приклеивал
# её к хвосту своего вывода (вывод здесь — stdout и stderr подряд), и форма с упавшим телом уходила
# дальше по веткам; так же — строка с отступом. Код 70 в пакете отдаёт только служба и только на
# внутренний сбой тела (негодный запрос — код 64 с той же строкой «тело <имя>: …»): по строке судить
# нельзя, по коду — можно. Строка берётся для причины, где бы в выводе она ни стояла; не нашлась —
# причиной идёт последняя строка вывода. «Служба не найдена» (69) по-прежнему требует и код, и слова.
# Числа равны Bodies.InternalErrorCode службы и mezo_wall.NO_SERVICE_CODE. Держу их здесь, а не
# беру из mezo_wall: копия проверки в стенде несёт с собой только mezo_stand и mezo_paths.
BODY_FAILURE_CODE = 70
NO_SERVICE_CODE = 69
BODY_LINE = re.compile(r"тело [^\s:]+: .*")


def body_failure(code, out):
    """Код 70 — внутренний сбой тела службы: строка причины; при любом другом коде None."""
    if code != BODY_FAILURE_CODE:
        return None
    found = BODY_LINE.search(out)
    if found:
        return found.group(0).strip()
    tail = [line.strip() for line in out.splitlines() if line.strip()]
    return ("код 70 без строки «тело <имя>: …»; "
            + (f"последняя строка вывода: {tail[-1]}" if tail else "вывода нет"))


def no_service(code, out):
    """Строка со словами «служба не найдена» при коде 69 — механизм не работает вовсе; иначе None."""
    if code != NO_SERVICE_CODE:
        return None
    return next((line.strip() for line in out.splitlines() if "служба не найдена" in line), None)

# запускать НЕЛЬЗЯ: последствие необратимо для роли или выходит за копию базы
FORBIDDEN = {
    "--ack": "гасит ОДНОРАЗОВЫЙ ключ и двигает отметку чтения — роль потеряла бы свой батч",
    "--apply": "применяет изменение, а не мерит",
    "--sync": "переписывает вторую копию",
    "--register": "заводит новую роль",
    "--md": "пишет в ЗАМОРОЖЕННЫЕ md-каналы — они вне копии базы",
}
NO_DB_FLAG = {"gen-schema.py", "bite-all.py"}  # копию базы им НЕ подставляем: bite-all.py ключа --db не берёт;
# gen-schema.py с шага 8б карточки 806 его берёт (вместе с --out-dir, для приёмки), но пишет файл схемы —
# его напечатанные формы запускаются от своего источника, как и прежде
# ⚰️ sync-to-template.py снят из набора (Э4, карточка #678, Ш3): инструмент отказывает при любом вызове
# кодом 2, и напечатанная где-то форма его вызова должна провалиться, а не получить поблажку.

# ⚖️ ЭВРИДИКА, НАЗВАННАЯ ВСЛУХ: по имени видно, читает механизм или пишет. Читающий можно
# запустить и на живой базе, пишущий — только на копии. Ошибись эта догадка — она разрешила бы
# запись в живой контур, поэтому имена перечислены явно, а не угаданы по глаголу.
READING = re.compile(
    r"^(guard-|check-|measure-|read-|stats\.|feed\.|unsaved\.|dashboard\.|export-|bite-|refs_check|"
    r"[a-z_]+_layer\.)", re.I)


def collect(db):
    """Формы + где встречены. Источник — память ролей и файл-канон.

    🪤 УПОТРЕБЛЕНИЕ ≠ УПОМИНАНИЕ. Первая редакция сочла командой строку из ПОЯСНЕНИЯ
    у ING: «относительный префикс перед именем скрипта (.mezosync\\scripts\\x.py…)» — и
    объявила красным несуществующий `x.py`. Текст там объяснял ОПАСНОСТЬ такой формы,
    то есть говорил ровно обратное тому, что услышал прибор.
    ⇒ Командой считаем только то, что роль реально СКОПИРУЕТ: строку в блоке кода
    или строку со словом `python` перед путём. Остальное — упоминание, оно считается
    отдельно и НЕ обвиняется.
    """
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = conn.execute("SELECT role, section, body FROM phoenix").fetchall()
    conn.close()
    texts = [(f"{r}·{s}", b or "") for r, s, b in rows]
    texts += [(p.name, p.read_text(encoding="utf-8")) for p in CANON if p.exists()]

    forms = defaultdict(lambda: {"where": set(), "paths": set(), "short": False})
    mentions = defaultdict(set)
    for where, body in texts:
        in_code = False
        for line in body.splitlines():
            if line.lstrip().startswith("```"):
                in_code = not in_code
                continue
            quoted = line.lstrip().startswith(">")
            heads = list(CALL.finditer(line))
            for i, m in enumerate(heads):
                script = m.group("script")
                # хвост — ТОЛЬКО этой команды: до головы следующей в той же строке,
                # и не дальше разделителя « · »/бэктика/трубы (#203: склейка флагов)
                tail = line[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(line)]
                tail = SEG_END.split(tail, 1)[0]
                before = line[:m.start()]
                # 🪤 ОПИСЬ ФАЙЛОВ ВНУТРИ БЛОКА КОДА выглядит как команды:
                #    «sync_backoff.py .......... разгон сна между синками»
                # Это перечень предметов, а не то, что роль скопирует в оболочку. Отличается
                # заполнителем из точек сразу за именем. Пока прибор считал такие строки
                # командами, он молча пропускал поломку механизма — поймала сплошная поломка.
                # 🪤 ВТОРАЯ ФОРМА ОПИСИ — БЕЗ ТОЧЕК-ЗАПОЛНИТЕЛЯ, найдена 27.08 тем же
                # разбором (@COORD, записка #4011: «судится то, что командой не является»).
                # «vnext/tools/diff-schema-sample.py  расхождение ОБРАЗЦА схемы с живой базой»
                # — перечень предметов внутри блока кода. Прибор запускал его и краснел
                # на исправном: обвинял МОЮ память за строку, которая командой не была.
                # ⚖️ Признак — кириллица сразу за именем: описания у нас по-русски,
                # команды латиницей. Двух пробелов требуем, чтобы не задеть команду,
                # у которой русское значение стои́т за латинским ключом.
                listing = re.match(r"\s*\.{3,}|\s{2,}[А-Яа-яЁё]", tail) is not None
                # ⚡ ПРИЗНАК КОМАНДЫ ВНЕ БЛОКА КОДА — само слово «python» ВНУТРИ совпадения
                # (группа py), а не текст до него: до него пусто по построению образца.
                # ⚖️ Почему именно «python», а не любое имя файла: строка «зови python
                # <путь>/x.py --flag» — это то, что роль СКОПИРУЕТ; а «относительный
                # префикс перед именем скрипта (.mezosync\scripts\x.py…)» — пояснение
                # об опасности, и обвинять его нельзя. Слово «python» отделяет одно
                # от другого лучше любого другого признака: в пояснениях его не пишут.
                is_command = (in_code or bool(m.group("py"))) and not quoted and not listing
                if not is_command:
                    mentions[script].add(where)
                    continue
                sub_m = SUB.match(tail)
                sub = sub_m.group(1) if sub_m else ""
                flags = tuple(sorted(set(FLAG.findall(tail))))
                key = (script, sub, flags)
                forms[key]["where"].add(where)
                # «backlog.py … status <id> done» — запись СОКРАЩЕНА, роль дополнит её сама.
                # Обвинять сокращение нельзя: прибор проверял бы не ту команду, что зовут
                if "…" in tail or "..." in tail:
                    forms[key]["short"] = True
                if m.group("path"):
                    # скобка/кавычка из прозы прилипает к пути и делает его несуществующим:
                    # «(vnext/tools/gen-schema.py)» — путь тут vnext/tools/, а не «(vnext/tools/»
                    forms[key]["paths"].add(m.group("path").lstrip("([{«\"'"))
    return forms, len(texts), mentions


def resolve(script, paths, root):
    """Где лежит файл. Сначала — путь, НАЗВАННЫЙ В ПАМЯТИ: роль пойдёт именно по нему.

    ⚠️ Три РАЗНЫХ случая, и мешать их нельзя (первая редакция мешала и обвиняла зря):
      · путь назван и файл там есть ....... роль дойдёт
      · путь назван, а файла там НЕТ ...... роль получит «can't open file» — это КРАСНОЕ
      · путь не назван вовсе (проза) ...... ищем рядом; ненайденное здесь НЕ обвиняем
    """
    named = [p for p in paths if p.strip()]
    # ⚡ ИСПЫТУЕМОСТЬ. Когда назван НЕ живой каталог, он и считается живым — ЦЕЛИКОМ, включая
    # случай «файла там нет». Первая редакция подменяла каталог только пока файл в копии ЕСТЬ,
    # а иначе тихо уходила по абсолютному пути в живой контур: удали скрипт из копии — прибор
    # оставался зелёным, потому что смотрел на оригинал. Приёмка это и поймала.
    if root.resolve() != HOME_SCRIPTS.resolve():
        inside = [p for p in named
                  if (".mezosync" in p and "scripts" in p) or "vnext-tools" in p]
        if inside or not named:
            return ((root / script), "по пути из памяти") if (root / script).exists() \
                else (None, "НЕТ ПО НАЗВАННОМУ ПУТИ")
    for p in named:
        cand = Path(p.replace("/", os.sep)) / script
        if not cand.is_absolute():                       # «vnext/tools/» — это шаблон
            cand = TEMPLATE_ROOT / cand
        if cand.exists():
            return cand, "по пути из памяти"
    for base in (root, VNEXT_TOOLS):
        if (base / script).exists():
            return base / script, ("память зовёт ДРУГОЙ путь" if named else "путь не назван, лежит рядом")
    return None, ("НЕТ ПО НАЗВАННОМУ ПУТИ" if named else "ПУТЬ НЕ НАЗВАН И РЯДОМ НЕТ")


def place_of(exe, places):
    """Название первого из мест places — пар (каталог, название), — внутри которого лежит exe; None — ни в одном.

    🩸 Карточка #803. Путь вида контура (.mezosync/scripts, vnext-tools) в стенде переводится в копию ещё
    в resolve(), а абсолютный путь ИНОГО вида шёл в запуск как назван: проверка исполняла программу вне
    стенда — репозиторий другой роли, чужой рабочий каталог. Замер 07.12.2026 на живой памяти: таких форм 8,
    программ 7 (18.11 было 5); среди них запускающая браузер и пишущие файлы. Разрешённых мест три, сверка
    по --help — тоже запуск и исключением не является."""
    try:
        real = Path(exe).resolve()
    except OSError:
        return None
    for base, name in places:
        try:
            real.relative_to(Path(base).resolve())
            return name
        except (ValueError, OSError):
            continue
    return None


def in_stand(exe, work):
    """Форма из клона шаблона идёт из КОПИИ корня шаблона в стенде → (путь к запуску, среда или None).

    🩸 Карточка #721 (замер OPSSRE, записка #5943): форма, пишущая РЯДОМ С СОБОЙ, писала в настоящий
    клон. gen-schema.py (вывод — <свой каталог>/../../schema) 17.10 переписал schema/mezosync_v6.sql
    в клоне шаблона, а признак «✅ отвечает» побочной записи не различал. Копия делается один раз
    за прогон, при первой такой форме; среда формы получает MEZO_TEMPLATE = копия, чтобы и поиск
    корня шаблона внутри формы вёл в копию, а не в клон."""
    try:
        rel = Path(exe).resolve().relative_to(TEMPLATE_ROOT.resolve())
    except (ValueError, OSError):
        return exe, None
    copy = work / "template"
    if not copy.exists():
        shutil.copytree(TEMPLATE_ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    return copy / rel, dict(os.environ, MEZO_TEMPLATE=str(copy))


def build_argv(exe, sub, flags, ctx, db_copy):
    """⚠️ --db идёт ДО подкоманды: у backlog.py и role-rights.py он объявлен в ОБЩЕМ разборщике,
    и в хвосте команда его не узнаёт. Первая редакция ставила его в конец и объявляла
    «не умеет брать другую базу» ровно те механизмы, которые умеют."""
    argv = [sys.executable, str(exe)]
    if exe.name not in NO_DB_FLAG:
        argv += ["--db", str(db_copy)]
    if sub:
        argv.append(sub)
    for f in flags:
        if f == "--db":
            continue
        argv.append(f)
        argv += values(f, ctx)
    return argv


def main() -> int:
    ap = argparse.ArgumentParser(description="проверить ЗАПУСКОМ каждую форму вызова из памяти ролей")
    ap.add_argument("--db", default=str(LIVE_DB), help="откуда брать память ролей (только чтение)")
    ap.add_argument("--scripts-root", default=str(LIVE_SCRIPTS),
                    help="какой каталог считать живым. Меняется, чтобы испытать КОПИЮ, а не оригинал")
    ap.add_argument("--only", help="подстрока ИМЕНИ ФАЙЛА механизма (не роли!); пустой отбор — отказ, не зелёное (карточка #368)")
    ap.add_argument("--verbose", action="store_true", help="показывать вывод падений целиком")
    ap.add_argument("--form-timeout", type=float, default=FORM_LIMIT,
                    help=f"сколько секунд ждать одну форму, по умолчанию {FORM_LIMIT}; дольше — «ВИСНЕТ». "
                         "Меньший предел — для приёмки, чтобы не ждать минутами")
    ap.add_argument("--list-executed", action="store_true",
                    help="напечатать перечень исполненных программ: путь, число запусков и место, "
                         "из которого программа исполнена (карточка #803)")
    a = ap.parse_args()

    root = Path(a.scripts_root)
    forms, n_src, mentions = collect(a.db)
    work = mezo_stand.new("forms-")
    db_copy = work / "copy.db"
    mezo_stand.snapshot_db(a.db, db_copy)  # карточка #505/#624: согласованная копия, не shutil.copy
    named = roles_from_data(db_copy)
    if named is None:
        print("⛔ ПРОВЕРКА НЕ СОСТОЯЛАСЬ: в копии базы нет ни одной живой роли с отметкой "
              "прочитанного и памятью — подставить в --role нечего (карточка #686). Проверить: "
              "SELECT role, lifecycle FROM roles; SELECT reader_role FROM read_cursors")
        return 2
    ctx = {"file": str(work / "text.md"), "dir": str(work), **named}
    Path(ctx["file"]).write_text("проверка формы вызова\n", encoding="utf-8")

    print("=" * 84)
    print("ФОРМЫ ВЫЗОВА ИЗ ПАМЯТИ РОЛЕЙ — проверяются ЗАПУСКОМ, на копии базы")
    print(f"  каталог скриптов: {root}")
    print(f"  форм {len(forms)} · источников памяти {n_src}")
    print(f"  роли из копии базы: --role/--actor {ctx['role']} · --to {ctx['to']} · --cc {ctx['cc']}"
          + (" (координатор)" if ctx["coordinator"] else " (координатор не назван — взята та же роль)"))
    if mentions:
        only_talk = sorted(set(mentions) - {s for (s, _, _) in forms})
        print(f"  📎 УПОМЯНУТО, НО НЕ КОМАНДА: имён {len(mentions)}"
              + (f" · только в пояснениях: {', '.join(only_talk[:6])}" if only_talk else ""))
        print("     (строка в пояснении объясняет ОПАСНОСТЬ формы — обвинять её нельзя)")
    print("=" * 84)

    ok_n = red = skip = 0
    matched = in_copy = outside = 0
    # карточка #803: откуда программу можно исполнять. Корень шаблона — только через копию (in_stand)
    may_run = ((root, "испытуемый каталог скриптов"), (VNEXT_TOOLS, "каталог самой проверки"),
               (TEMPLATE_ROOT, "корень шаблона"))
    beyond = ("путь ведёт вне контура" if root.resolve() == HOME_SCRIPTS.resolve()
              else "путь ведёт вне стенда")
    reds, skips = [], []
    for (script, sub, flags), info in sorted(forms.items()):
        if a.only and a.only not in script:
            continue
        matched += 1
        shown = f"{script} {sub} {' '.join(flags)}".strip()
        where = ", ".join(sorted(info["where"])[:3])

        stop = next((FORBIDDEN[f] for f in flags if f in FORBIDDEN), None)
        if stop:
            skip += 1
            skips.append((shown, stop, where))
            continue

        if info["short"]:
            skip += 1
            skips.append((shown, "запись СОКРАЩЕНА многоточием — роль дополняет её сама, "
                                 "проверять было бы не ту команду", where))
            continue

        exe, how = resolve(script, info["paths"], root)
        if exe is None:
            named = ", ".join(sorted(info["paths"]))
            in_contour = any((".mezosync" in p or "vnext-tools" in p) for p in info["paths"])
            if in_contour:
                # путь контура назван, а файла там нет — роль пойдёт и упрётся
                red += 1
                reds.append((shown, f"⛔ ФАЙЛА НЕТ ПО НАЗВАННОМУ ПУТИ: {named}", where))
            elif named:
                skip += 1
                skips.append((shown, f"путь ведёт ВНЕ каталога скриптов контура ({named}) — "
                                     "шаблон или репозиторий другой роли", where))
            else:
                # имя названо прозой, без пути: где ему быть — из текста не следует,
                # и обвинять тут нечего. Но и «в порядке» сказать нельзя
                skip += 1
                skips.append((shown, "имя без пути и рядом не лежит — где искать, память не говорит",
                              where))
            continue

        # ── карточка #803: программа исполняется только из трёх мест (place_of). Иное место — свой
        # исход: не «отвечает» и не находка. Стои́т ДО сверки по --help — она тоже запуск.
        place = place_of(exe, may_run)
        if place is None:
            skip += 1
            outside += 1
            skips.append((shown, f"{beyond}, не исполнялось: {Path(exe).as_posix()} — исполняю только из "
                                 "испытуемого каталога скриптов, каталога самой проверки и корня шаблона",
                          where))
            continue

        # ── карточка #374 (тело @STUD): память ролей для этой проверки — ВХОД,
        # записанные формы ЗАПУСКАЮТСЯ. Запуск САМОГО СЕБЯ — вложенный полный прогон,
        # он всегда дольше предела, и честная запись имени прибора красила бы прибор.
        if Path(exe).resolve() == Path(__file__).resolve():
            skip += 1
            skips.append((shown, "сам себя не запускаю: вложенный полный прогон всегда "
                                 "дольше предела, а имя в памяти — законная запись "
                                 "(карточка #374); память для этой проверки — ВХОД", where))
            continue
        # Копия корня шаблона берётся ДО сверки долгой по --help: --help — тоже запуск, и в клоне
        # шаблона он шёл вне стенда (карточка #803)
        exe, form_env = in_stand(exe, work)
        in_copy += form_env is not None
        if exe.name in LONG_BY_NATURE:
            # «работает минуты» ≠ «висит»: полный прогон здесь лгал бы порогом (#203).
            # Форма сверяется разборщиком аргументов самой команды — --help с теми же флагами
            h = run_bounded([sys.executable, str(exe), "--help"], 30, form_env)
            if h is None:
                red += 1
                reds.append((shown, "🔴 даже --help не отвечает за 30 с", where))
                continue
            if h.returncode == 0:
                skip += 1
                skips.append((shown, f"долгая по природе ({LONG_BY_NATURE[exe.name]}) — "
                                     "полный прогон не гонялся, форма сверена по --help", where))
            else:
                red += 1
                reds.append((shown, "🔴 --help отвечает отказом — файл есть, но не команда", where))
            continue

        argv = build_argv(exe, sub, flags, ctx, db_copy)
        hangs = (f"🔴 ВИСНЕТ дольше {a.form_timeout:g} с (долгие ПО ПРИРОДЕ — в списке "
                 "LONG_BY_NATURE, эта в него не входит)")
        r = run_bounded(argv, a.form_timeout, form_env)
        if r is None:
            red += 1
            reds.append((shown, hangs, where))
            continue
        out = (r.stdout or "") + (r.stderr or "")
        # 🩸 ПРИЗНАКИ ОТКАЗА СУДЯТСЯ ТОЛЬКО ПРИ КОДЕ ≠ 0 (карточка #680, разбор 13.10 17:58 UTC).
        # Механизм, ПЕЧАТАЮЩИЙ текст, печатает и чужие слова: read-phoenix.py выводит память
        # роли, а в памяти PROTO стоит пояснение «отказ «unrecognized arguments»». Поиск
        # подстрокой во всём выводе принимал его за отказ самого механизма при коде 0 —
        # «🔴 МЕХАНИЗМ НЕ ЗНАЕТ ЭТОЙ ФОРМЫ:» с пустым пояснением. Разборщик доводов отказывает
        # кодом 2, падение — кодом 1: при коде 0 механизм ответил, что бы он ни напечатал.
        if r.returncode != 0 and ("unrecognized arguments: --db" in out
                                  or "no such option: --db" in out):
            # механизм не умеет указывать базу. Читающему это не мешает — он ничего не пишет;
            # пишущий на живой базе запускать НЕЛЬЗЯ, и это разные исходы, а не один
            if READING.match(exe.name):
                argv = [x for x in argv if x not in ("--db", str(db_copy))]
                r = run_bounded(argv, a.form_timeout, form_env)
                if r is None:
                    red += 1
                    reds.append((shown, hangs + " — повторный запуск, без --db", where))
                    continue
                out = (r.stdout or "") + (r.stderr or "")
                how = "базу не указать — читал ЖИВУЮ (по имени механизм только читает)"
            else:
                skip += 1
                skips.append((shown, "базу не указать, а механизм ПИШЕТ — на живой не запускаю",
                              where))
                continue
        # 🪤 ПАДЕНИЕ — НЕ ЕДИНСТВЕННЫЙ ВИД ОТКАЗА. Если механизм не знает флага, разборщик
        # отвечает «unrecognized arguments» и кодом 2 — БЕЗ traceback. Прибор, ищущий только
        # traceback, назвал бы такую форму отвечающей: память зовёт то, чего у механизма нет
        # (это же класс, что и «механизм печатает имя, которого у него нет»).
        unknown = [f for f in flags if f not in FORBIDDEN and not values(f, ctx)]
        refused = r.returncode != 0
        if refused and "Traceback (most recent call last)" in out:
            last = [l for l in out.strip().splitlines() if l.strip()][-1][:110]
            red += 1
            reds.append((shown, f"🔴 ПАДАЕТ: {last}", where))
            if a.verbose:
                print(out)
        elif refused and (line := body_failure(r.returncode, out)):
            # Э4: тело упало ВНУТРИ службы — роль получит одну строку и код 70 вместо ответа
            red += 1
            reds.append((shown, f"🔴 ПАДАЕТ (внутренний сбой тела службы): {line[:110]}", where))
        elif refused and (line := no_service(r.returncode, out)):
            # Э4: службы нет — тонкий клиент не ответит ничем, кроме отказа, и любая его форма мертва
            red += 1
            reds.append((shown, f"🔴 СЛУЖБА НЕ НАЙДЕНА — механизм не работает: {line[:110]}", where))
        elif refused and ("unrecognized arguments" in out or "invalid choice" in out):
            bad = re.search(r"unrecognized arguments: (.+)|invalid choice: (.+)", out)
            red += 1
            reds.append((shown, "🔴 МЕХАНИЗМ НЕ ЗНАЕТ ЭТОЙ ФОРМЫ: "
                                f"{(bad.group(0) if bad else '')[:90]}", where))
        elif refused and "expected one argument" in out and unknown:
            skip += 1
            skips.append((shown, f"нечего подставить в {' '.join(unknown)} — инструмент, а не механизм",
                          where))
        elif r.returncode != 0 and not out.strip():
            # 🪤 НАЙДЕНО НА СЕБЕ 20.08: механизм, от которого осталась одна строка
            # `raise SystemExit(9)`, проходил как ОТВЕЧАЮЩИЙ — судили только по ТЕКСТУ
            # (traceback, «unrecognized arguments»), а код возврата не смотрели вовсе.
            # ⚖️ Судить по одному коду нельзя: проверки законно отвечают кодом 1, когда
            # нашли расхождения, и отчёт при этом печатают. Отличает их ВЫВОД: молчание
            # при отказе роль прочтёт как сработавший запуск, потому что читать нечего.
            red += 1
            reds.append((shown, f"🔴 МОЛЧА ОТКАЗЫВАЕТ кодом {r.returncode}: ни строки вывода — "
                                "роль решит, что команда отработала", where))
        elif refused and "the following arguments are required" in out:
            skip += 1
            skips.append((shown, "форма в памяти НЕПОЛНА: механизм требует ещё аргументы", where))
        elif refused and (line := role_absent(
                out, {v for f in flags if f in ROLE_FLAGS for v in values(f, ctx)})):
            # карточка #686: отказ «роли нет» — не ответ формы, а отказ по подставленному имени
            red += 1
            reds.append((shown, f"🔴 ОТКАЗ «РОЛИ НЕТ» — форма не проверена по сути: "
                                f"{line.strip()[:90]}", where))
        else:
            ok_n += 1
            mark = "" if how in ("по пути из памяти", "путь не назван, лежит рядом") else f"  ⚠️ {how}"
            print(f"✅ {shown:58} {where[:30]}{mark}")

    # ── карточка #368: пустой отбор — отказ. «0 из 0» читалось как «чисто»
    # у трёх ролей за сутки (ING → STUD → CORE): --only отбирает по подстроке
    # ИМЕНИ ФАЙЛА механизма, а роли подставляли имя роли.
    if a.only and matched == 0:
        print(f"⛔ СУД НЕ СОСТОЯЛСЯ: --only {a.only!r} не совпал НИ С ОДНИМ именем "
              f"механизма — отбор идёт по подстроке ИМЕНИ ФАЙЛА (например "
              f"read-messages), НЕ по имени роли.")
        print(f"   форм всего {len(forms)} · проверено 0 — «0 из 0» это НЕ «чисто».")
        return 1
    for shown, why, where in reds:
        print(f"🔴 {shown:58} {where[:30]}")
        print(f"     {why}")
    for shown, why, where in skips:
        print(f"⚠️ {shown:58} {where[:30]}")
        print(f"     НЕ ПРОВЕРЕНА: {why}")

    print("-" * 84)
    print(f"отвечают {ok_n} · 🔴 ПАДАЮТ ИЛИ НЕТ ФАЙЛА {red} · ⚠️ не проверены {skip}")
    if in_copy:
        print(f"📦 форм из клона шаблона {in_copy} — запущены из копии корня шаблона в стенде "
              f"({work / 'template'}): пишущая рядом с собой пишет в копию, а не в {TEMPLATE_ROOT}")
    if outside:
        print(f"🚫 из непроверенных {outside}: {beyond}, не исполнялось — программа лежит не в испытуемом "
              "каталоге скриптов, не в каталоге самой проверки и не в корне шаблона; её проверяет хозяин")
    if skip:
        print("⚠️ «не проверена» — это НЕ «в порядке»: у каждой названа причина, и её видно.")
    if red:
        print("⛔ Роль встретит это в ПЕРВЫЕ СЕКУНДЫ жизни — и решит, что ошиблась сама.")

    # ── карточка #803: сверка перечня исполненного. Каждая программа обязана лежать в рабочем каталоге
    # прогона (копия корня шаблона), в испытуемом каталоге скриптов или в каталоге самой проверки.
    # Запуск в самом корне шаблона или в ином месте — ошибка проверки, а не формы: код 1.
    ran_in = ((work, "копия корня шаблона в рабочем каталоге прогона"), may_run[0], may_run[1])
    launched = [(path, count, place_of(path, ran_in)) for path, count in sorted(EXECUTED.items())]
    stray = sum(1 for _, _, where_ran in launched if where_ran is None)
    if a.list_executed or stray:
        print(f"📜 ИСПОЛНЕНО: программ {len(launched)} · запусков {sum(c for _, c, _ in launched)} · "
              f"рабочий каталог прогона: {work.as_posix()}")
        for path, count, where_ran in launched:
            print(f"исполнено: {Path(path).as_posix()} · запусков {count} · "
                  f"место: {where_ran or '⛔ ВНЕ РАЗРЕШЁННЫХ МЕСТ'}")
    if stray:
        print(f"⛔ ИСПОЛНЕНО ВНЕ РАЗРЕШЁННЫХ МЕСТ: программ {stray} — проверка запустила то, что запускать "
              "не должна; это ошибка самой проверки, а не формы")
    return 1 if (red or stray) else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
