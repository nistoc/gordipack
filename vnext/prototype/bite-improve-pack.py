#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-improve-pack.py — приёмка меры «инструкция пакета» и тела заявки в пакет (план 16, этап 6).

    python vnext/prototype/bite-improve-pack.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-improve-pack.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Тонкий клиент scripts/improve.py (assess --whose pack, подкоманда pack-body и её ключ --out) с телом improve
службы: получатель карточки у меры pack и строка «📮» (vnext/service/GordiWall/ImproveBody.Pack.cs, вызов из
ImproveBody.Assess.cs), координатор контура по данным (BacklogWriteCoordinator.cs), тело заявки pack-body; канал
scripts/gordi-issue.py create — только с --dry-run, gh не зовётся (как в bite-gordi-issue.py): приёмка судит, что тело
pack-body канал принимает, а пути машины в нём канал отвергает прежней проверкой. Канал приёмка не меняет.
База — своя, во временном каталоге mezo_stand: файл схемы пакета (самый свежий schema/mezosync_v*.sql) и шаги STEPS из
scripts/schema_step_order.py; роли ALPHA (оценивает), OMEGA (получатель карточки), HELM и KEEL (координаторы — по
случаю) и WITNESS (автор событий случая ⑦) посажены mezo_stand.seed_roles. Координатора случай называет сам: слово
«координатор» в причине живой роли. Классы и события приёмка кладёт прямой записью в свою базу — ей нужны часы событий
в прошлом, а служба пишет час «сейчас»; поэтому приёмка названа видом «стенд» в перечне vnext/tools/wall-writers.txt
проверки guard-wall-writers.py. Меры пишет служба (improve.py assess). Живой базы приёмка не касается.
База каждого случая лежит на месте базы контура случая (<каталог случая>/.mezosync/mezosync.db, MEZO_CONTAINER —
каталог случая): там её находит канал. Пути машины в тексты класса и меры подставляются во время прогона: в тексте
этого файла их нет.

СЛОИ СЛУЖБЫ — как у bite-improve-guard.py: настоящая — сборка пакета для текущих исходников (mezo_wall.locate); её
нет — все случаи «НЕ ИЗМЕРЕНО» (третий исход): каждый зовёт службу.

Случаи (строка итога на каждый, всего 16):
  ①  мера pack без --role, координатор один (HELM) — отказ кодом 1 с его именем («координатор контура сейчас: HELM»);
     состояние класса, число карточек и число мер не изменились
  ②  координатор не назван — тот же отказ, «координатор в данных контура не назван однозначно»; ничего не записано
  ③  координаторов двое (HELM и KEEL) — «не назван однозначно», ни одно имя в отказе не названо; ничего не записано
  ④  мера pack с --role OMEGA — код 0, карточка-мера у OMEGA, в выводе строка «📮» с ролью и командой pack-body
     и строка о публичной заявке пакета
  ⑤  мера contour без --role — как прежде: код 0, карточка у оценивающей роли, строки «📮» нет
     (и строки о публичной заявке нет)
  ⑥  pack-body: вывод начинается заголовком ЗАМЕР и кончается строкой срока; разделы ЗАМЕР · КЛАСС · ПРЕДЛОЖЕНИЕ по
     порядку, каждый непуст; число событий, дни первого и последнего, числа по видам и по источникам — посеянные
     (failure 3 · tool-gap 1, role 2 · tool 2: нули не печатаются); КЛАСС — ключ и текст класса, ПРЕДЛОЖЕНИЕ —
     название, слой и вид, способ и срок меры
  ⑦  слово-признак в тексте события и имя роли-автора события (WITNESS) — в теле их нет; нет и имён оценившей роли и
     получателя карточки
  ⑧  отказы pack-body — у класса нет меры · мера contour (назван «contour») · класса нет: код 1, stdout пуст, три
     разных текста
  ⑨  pack-body базу не меняет: число строк каждой таблицы и отпечаток содержимого до и после равны
  ⑩  --out: файл равен выводу без --out, концы строк LF, вывод клиента — строка «тело заявки записано», а не тело;
     затем в файл пишется метка приёмки, повтор с тем же файлом — отказ кодом 1 («уже есть»), метка цела
  ⑪  тело, записанное --out, проходит gordi-issue.py create --role HELM … --body-file <файл> --dry-run: код 0
  ⑫  путь машины в тексте класса — pack-body код 0 (пути он не ищет), путь в файле; канал — отказ прежней проверкой
     («пути ЭТОЙ машины»)
  ⑬  тот же вызов канала не координатором (OMEGA) — отказ канала: «писатель канала ОДИН — координатор HELM»
  ⑭  мера pack с --role NOBODY (такой роли нет) — отказ кодом 1 с перечнем живых ролей, база та же; мера contour с
     тем же --role — как прежде (код 0, карточка у NOBODY); мера pack с --role omega (есть, другим регистром) — код 0
  ⑮  путь машины в названии меры и (другой класс) в способе проверки — путь в теле, канал — отказ прежней проверкой
  ⑯  имя роли (OMEGA) в названии меры — pack-body код 0, в stderr ровно одна строка с именем и разделом ПРЕДЛОЖЕНИЕ,
     тело то же (название с именем на месте, строк «⚠️» в stdout нет); класс без имён — stderr пуст; с --out клиент
     показывает ту же строку в stderr, в файл она не попадает, файл равен выводу без --out
  ⑰  мера pack с --role KEEL (роль закрыта) — отказ кодом 1 словами «роль KEEL закрыта», в перечне живых ролей
     её нет, база та же; мера pack с --role спящей роли — код 0, карточка у неё      ВСТРЕЧНЫЙ: спящая — получатель

Нарочные поломки — каждая обязана провалить ровно названные случаи:
  служба (одна сборка копии исходников, переключатель — переменная среды BITE_IMPROVE_PACK_BREAK):
  no-addressee-refusal ...... мера pack без --role не отказывает: карточка у оценивающей роли    → ① ② ③
  coordinator-first ......... из двух координаторов поиск выбирает первого                        → ③
  mailbox-for-contour ....... строка «📮» печатается и у меры contour                             → ⑤
  event-text-in-body ........ тексты событий класса идут в раздел КЛАСС                           → ⑦
  author-in-body ............ авторы событий класса идут в раздел ЗАМЕР                           → ⑦
  no-zamer-section .......... раздела ЗАМЕР в теле нет                                            → ⑥ ⑪ ⑫ ⑮
  contour-accepted .......... pack-body собирает тело и по мере contour                           → ⑧
  role-not-checked .......... --role меры pack не сверяется с таблицей ролей                      → ⑭
  closed-role-passes ........ закрытая роль принимается получателем меры pack                     → ⑰
  no-name-warning ........... строки об именах ролей в теле не печатаются                         → ⑯
  копия scripts:
  out-overwrites ............ improve.py pack-body --out затирает существующий файл               → ⑩
⚖️ ОТСТУПЛЕНИЯ:
  · no-addressee-refusal проваливает три случая (① ② ③): у всех трёх отказ без адресата — общий, различаются слова
    о координаторе. Своя поломка, проваливающая ровно ③, — coordinator-first; у ① и ② своей нет: их слова судит
    только общий отказ.
  · no-zamer-section проваливает четыре случая: ⑥ судит разделы сам, а ⑪ ⑫ ⑮ — канал, который при пустом разделе
    отказывает раньше проверки путей (другими словами). ⑬ под ней проходит: канал отказывает не координатору раньше.
  · У ⑨ (pack-body базу не меняет) и ⑬ (канал не координатору) своей поломки нет: первое — свойство подкоманды только
    на чтение, второе — прежняя проверка канала, которую этап не меняет; оба судят, что сборка и канал не разошлись.
  · ⑪ берёт тело из своего прогона pack-body --out, тем же путём, что ⑩: случаи независимы и идут одновременно.
  · Авторы событий во всех случаях, кроме ⑦, — «tool:probe», не роль контура, а тексты событий без имён ролей: иначе
    author-in-body и event-text-in-body проваливали бы ещё и ⑯ (строки об именах ролей в stderr).
  · ⑩ перед повтором пишет в файл свою метку: затирание тем же телом иначе неотличимо от «файл цел».
  · Сравнение файла с выводом — по тексту, который отдал процесс (концы строк при чтении приводятся к LF); что в самом
    файле нет «\\r», проверяется по байтам.

ПОЛОМКИ СЛУЖБЫ — ОДНОЙ СБОРКОЙ, как у bite-improve-guard.py: все вложены в одну копию исходников
(mezo_stand.build_broken_service), каждая действует, только когда BITE_IMPROVE_PACK_BREAK равна её имени; помощник
переключателя вкладывается в класс ImproveBody (файл Pack) и виден файлу BacklogWriteCoordinator.cs. Без переменной
копия обязана вести себя как чистая служба — это сверяет контрольный прогон случаев на ней («контроль», строкой без
знака исхода). Образец поломки не нашёлся или нашёлся не один раз — «НЕ ЗАПУСТИЛАСЬ», код 2 (проверяется до прогона,
и без службы тоже). Контроль и поломки идут одновременно, по WORKERS прогонов; печать — после, в порядке перечня.

ТРЕТИЙ ИСХОД. Без настоящей службы случаи и поломки — «⚪ … пропущен: не проверено: НЕ ИЗМЕРЕНО …», итог «✅ ПРИНЯТА —
пройдено N, не проверено M; код 2», пропуск объявлен mezo_stand.accepted_with_skips. Там, где служба собрана (CI),
пропусков нет: код 0 — все случаи и все поломки; 1 — нет; 2 — не смогла мерить или часть не проверена. Знаков «✅»
в выводе при полном прохождении: 16 случаев + 10 поломок (9 службы, 1 копии scripts) + строка итога = 27; «🔴» — ни
одного.

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS), без
признаков сессии и без BITE_IMPROVE_PACK_BREAK вызывающего; домашняя и временная папки — внутри каталога случая,
MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER — каталог случая.

⚖️ ГРАНИЦЫ: сеть (gh) и создание issue не проверяются — только --dry-run канала; занятая база и отказ службы кодом 70
здесь не проверяются; правило свода о мере пакета судит его собственная проверка.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале
import mezo_wall  # noqa: E402 — двойник scripts/mezo_wall.py: поиск службы и файл wall-origin.txt

PACK = HERE.parent.parent
SCRIPTS = PACK / "scripts"
SCHEMA_DIR = PACK / "schema"
SERVICE_DIR = PACK / "vnext" / "service" / "GordiWall"
CLIENT = "improve.py"
CHANNEL = "gordi-issue.py"
EVENTS_STEP = "20261212-improve-events"
MEASURES_STEP = "20261213-improve-measures"
SWITCH_ENV = "BITE_IMPROVE_PACK_BREAK"       # какая поломка копии службы включена
WORKERS = 4                                  # прогонов поломок одновременно (контроль и поломки)
DROP_ENV = {"CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID",
            "CLAUDE_CODE_EXECPATH", SWITCH_ENV}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)

ACTOR = "ALPHA"                              # оценивающая роль
EDITOR = "OMEGA"                             # получатель карточки-меры пакета
COORD = "HELM"                               # координатор случая
COORD2 = "KEEL"                              # второй координатор (случай ③)
WITNESS = "WITNESS"                          # автор событий случая ⑦ — имя роли контура
NOBODY = "NOBODY"                            # роли с таким именем в таблице ролей нет
ROLES = [ACTOR, EDITOR, COORD, COORD2, WITNESS]
SEED_REASON = "посажена приёмкой на подставной базе"          # причина роли у mezo_stand.seed_roles
COORD_REASON = "координатор контура — назван приёмкой на подставной базе"
EVENT_AUTHOR = "tool:probe"                  # автор событий вне случая ⑦: не роль контура
EVENT_TEXT = "событие пробы"
EVENT_SIGN = "ПРИМЕТА-СОБЫТИЯ-7Q"            # слово-признак текста события (случай ⑦)
TITLE = "мера пробы: проверка ловит класс"
BODY = "почему случилось: проба · почему не поймали: проба · почему система позволила: проба"
CHECK = "прогон пробы проходит"
SECTIONS = ("ЗАМЕР", "КЛАСС", "ПРЕДЛОЖЕНИЕ")  # разделы тела — как SECTIONS канала gordi-issue.py
OUT_WRITTEN = "тело заявки записано:"
MAILBOX = "📮"
PUBLIC_NOTE = "публичную заявку пакета"       # строка-напоминание после оценки с --whose pack
FILE_MARK = "прежний файл приёмки\n"         # метка в файле перед повтором --out (случай ⑩)


def machine_path() -> str:
    """Путь этой машины по примете канала (буква диска, «:/», Users) — собирается при прогоне, литералом в файле нет."""
    return "Q:" + "/" + "Users" + "/probe/контур/журнал.md"


# ═══ НАРОЧНЫЕ ПОЛОМКИ ══════════════════════════════════════════════════════════════════════════════════════
PACK_CS = "ImproveBody.Pack.cs"
ASSESS_CS = "ImproveBody.Assess.cs"
COORDINATOR_CS = "BacklogWriteCoordinator.cs"

SWITCH_HELPERS = [(
    PACK_CS, "    // ───────────── assess --whose pack: получатель карточки ─────────────\n",
    "    /// <summary>Нарочная поломка приёмки bite-improve-pack.py: включена переменной среды.</summary>\n"
    "    internal static bool BitePackBroken(string name) =>\n"
    f"        Environment.GetEnvironmentVariable(\"{SWITCH_ENV}\") == name;\n"
    "\n"
    "    // ───────────── assess --whose pack: получатель карточки ─────────────\n")]

# Поломка службы: имя → (файл в GordiWall, образец, замена, случаи). Вкладываются по порядку в ОДНУ копию исходников.
SERVICE_BREAKS = {
    "no-addressee-refusal": (
        PACK_CS, "        if (named.Length == 0)\n            throw NoPackAddressee(conn, io);\n",
        "        if (named.Length == 0 && BitePackBroken(\"no-addressee-refusal\")) return;\n"
        "        if (named.Length == 0)\n            throw NoPackAddressee(conn, io);\n", {"①", "②", "③"}),
    "coordinator-first": (
        COORDINATOR_CS, "        return found.Count == 1 ? found[0] : null;\n",
        "        return found.Count == 1 || (found.Count > 1 && ImproveBody.BitePackBroken(\"coordinator-first\"))\n"
        "            ? found[0] : null;\n", {"③"}),
    "mailbox-for-contour": (
        ASSESS_CS, "        if (m.Whose == PackOwner) PrintPackMailbox(io, role, key);\n",
        "        if (m.Whose == PackOwner || BitePackBroken(\"mailbox-for-contour\")) PrintPackMailbox(io, role, key);\n",
        {"⑤"}),
    "event-text-in-body": (
        PACK_CS, "        var classSection = new List<string> { ClassLine(key, classText) };\n",
        "        var classSection = new List<string> { ClassLine(key, classText) };\n"
        "        if (BitePackBroken(\"event-text-in-body\"))\n"
        "            classSection.AddRange(conn.Db.Query(\"SELECT body_md FROM improve_events WHERE class_key = ? ORDER BY id\", key)\n"
        "                .Select(r => Show(r[0])));\n", {"⑦"}),
    "author-in-body": (
        PACK_CS, "        return zamer;\n",
        "        if (BitePackBroken(\"author-in-body\"))\n"
        "            zamer.Add(\"Авторы: \" + string.Join(\", \", EventAuthors(conn, key)));\n"
        "        return zamer;\n", {"⑦"}),
    "no-zamer-section": (
        PACK_CS, "            io.Print($\"## {name}\");\n",
        "            if (name == PackSections[0] && BitePackBroken(\"no-zamer-section\")) continue;\n"
        "            io.Print($\"## {name}\");\n", {"⑥", "⑪", "⑫", "⑮"}),
    "contour-accepted": (
        PACK_CS, "        if (owner != PackOwner)\n",
        "        if (owner != PackOwner && !BitePackBroken(\"contour-accepted\"))\n", {"⑧"}),
    "role-not-checked": (
        PACK_CS, "        if (!KnownRole(conn, named))\n",
        "        if (!KnownRole(conn, named) && !BitePackBroken(\"role-not-checked\"))\n", {"⑭"}),
    "closed-role-passes": (
        PACK_CS, "        if (ClosedRole(conn, named))\n",
        "        if (ClosedRole(conn, named) && !BitePackBroken(\"closed-role-passes\"))\n", {"⑰"}),
    "no-name-warning": (
        PACK_CS, "        WarnRoleNames(conn, io, sections);\n",
        "        if (!BitePackBroken(\"no-name-warning\")) WarnRoleNames(conn, io, sections);\n", {"⑯"}),
}

# Поломка копии scripts: имя → (файл в scripts, образец, замена, случаи)
SCRIPT_BREAKS = {
    "out-overwrites": (
        CLIENT, "        with open(path, \"x\", encoding=\"utf-8\", newline=\"\\n\") as target:\n",
        "        with open(path, \"w\", encoding=\"utf-8\", newline=\"\\n\") as target:  # нарочная поломка bite-improve-pack.py\n",
        {"⑩"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(SCRIPT_BREAKS)

CASE_NAMES = {
    "①": "мера pack без --role, координатор один: отказ с его именем, ничего не записано",
    "②": "мера pack без --role, координатор не назван: «не назван однозначно», ничего не записано",
    "③": "мера pack без --role, координаторов двое: «не назван однозначно», ни одно имя не выбрано",
    "④": "мера pack с --role: карточка у названной роли, строка «📮»",
    "⑤": "мера contour без --role: как прежде, строки «📮» нет",
    "⑥": "pack-body: три раздела по порядку, каждый непуст, числа — посеянные",
    "⑦": "слово-признак события и имена ролей в тело не идут",
    "⑧": "отказы pack-body: нет меры · мера contour · нет класса — три разных",
    "⑨": "pack-body базу не меняет",
    "⑩": "--out: файл равен выводу, концы строк LF; повтор — отказ, файл цел",
    "⑪": "тело из --out проходит канал gordi-issue.py create --dry-run",
    "⑫": "путь машины в тексте класса: канал отказывает прежней проверкой",
    "⑬": "канал не координатором: отказ канала",
    "⑭": "мера pack с несуществующей ролью: отказ, ничего не записано; contour — как прежде",
    "⑮": "путь машины в названии меры и в способе проверки: канал отказывает",
    "⑯": "имя роли в названии меры: строка в stderr с разделом, тело то же; без имён stderr пуст",
    "⑰": "мера pack с закрытой ролью: отказ, ничего не записано; спящая роль карточку получает",
}


class Refused(Exception):
    """Приёмка не может мерить: нет файла схемы, шага, образца поломки, база не строится."""


@dataclass
class Ran:
    code: int
    out: str
    err: str


def plain(text: str) -> str:
    """Подробность для печати: значки исхода из чужого вывода заменены словами (их считает общий прогон приёмок)."""
    return str(text).replace("✅", "[да]").replace("🔴", "[нет]")


def tail(r: Ran) -> str:
    text = (r.err.strip() or r.out.strip()).replace("\n", " ⏎ ")
    return f" · вывод: {plain(text[-240:])}" if text else ""


def said(flag: bool) -> str:
    return "есть" if flag else "НЕТ"


def utc(**delta) -> str:
    """Час UTC со сдвигом, в виде базы «ГГГГ-ММ-ДД ЧЧ:ММ:СС»."""
    return (datetime.now(timezone.utc) + timedelta(**delta)).strftime("%Y-%m-%d %H:%M:%S")


def run_py(script: Path, args, *, env: dict, cwd: Path, timeout: int = 120) -> Ran:
    cmd = [sys.executable, str(script), *map(str, args)]
    r = subprocess.run(cmd, env=env, cwd=str(cwd),  # env: caller — среду собирает приёмка (case_env)
                       capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                       timeout=timeout)
    return Ran(r.returncode, r.stdout or "", r.stderr or "")


def case_env(where: Path, *, container: Path | None, **extra) -> dict:
    """Среда программы случая: как tests/conftest.clean_env, домашняя и временная папки — внутри where."""
    env = {k: v for k, v in os.environ.items()
           if (not k.startswith("MEZO_") or k in KEEP_MEZO_ENV) and k not in DROP_ENV}
    home = where / "home"
    (home / "AppData" / "Roaming").mkdir(parents=True, exist_ok=True)
    tmp = where / "tmp"
    tmp.mkdir(exist_ok=True)
    env.update(HOME=str(home), USERPROFILE=str(home), APPDATA=str(home / "AppData" / "Roaming"),
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", PYTHONIOENCODING="utf-8",
               MEZO_STAND_MAX_AGE_H="0", MEZO_STAND_TEST_BIN=str(home / "stand-bin"),
               TEMP=str(tmp), TMP=str(tmp), TMPDIR=str(tmp))
    if container is not None:
        env["MEZO_CONTAINER"] = str(container)
    env.update({k: str(v) for k, v in extra.items()})
    return env


def read_rows(db: Path, sql: str, *params) -> list:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return con.execute(sql, params).fetchall()
    finally:
        con.close()


def fingerprint(db: Path) -> str:
    """Отпечаток СОДЕРЖИМОГО базы (схема и строки всех таблиц), а не байтов файла."""
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return hashlib.sha256("\n".join(con.iterdump()).encode("utf-8")).hexdigest()
    finally:
        con.close()


def table_counts(db: Path) -> dict:
    """Число строк каждой таблицы базы."""
    tables = [r[0] for r in read_rows(db, "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    return {t: read_rows(db, f'SELECT COUNT(*) FROM "{t}"')[0][0] for t in tables}


def has_table(db: Path, table: str) -> bool:
    return bool(read_rows(db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", table))


def class_state(db: Path, key: str) -> str | None:
    rows = read_rows(db, "SELECT state FROM improve_classes WHERE class_key = ?", key)
    return rows[0][0] if rows else None


def measures_of(db: Path, key: str) -> list:
    """Меры класса по порядку записи: (номер карточки, чья мера, роль карточки)."""
    return read_rows(db, "SELECT m.backlog_id, m.owner, b.role FROM improve_measures m "
                         "LEFT JOIN backlog b ON b.id = m.backlog_id WHERE m.class_key = ? ORDER BY m.id", key)


def written(db: Path, key: str) -> tuple:
    """Что меняет запись меры: состояние класса, число карточек, число мер."""
    return (class_state(db, key), read_rows(db, "SELECT COUNT(*) FROM backlog")[0][0],
            read_rows(db, "SELECT COUNT(*) FROM improve_measures")[0][0])


def sections_of(text: str) -> list:
    """[(имя раздела, [строки])] по заголовкам «## ИМЯ»; строки до первого заголовка — под именем None."""
    found: list = []
    for line in text.splitlines():
        if line.startswith("## "):
            found.append((line[3:].strip(), []))
        else:
            if not found:
                found.append((None, []))
            found[-1][1].append(line)
    return found


def section(text: str, name: str) -> list:
    return next((lines for n, lines in sections_of(text) if n == name), [])


# ═══ ПОДКЛАДКА В БАЗУ СЛУЧАЯ: классы, события, координаторы ═════════════════════════════════════════════════
@contextmanager
def seeded(db: Path):
    """Соединение для подкладки: одна транзакция на весь набор строк."""
    con = sqlite3.connect(str(db))
    try:
        with con:
            yield con
    finally:
        con.close()


def standard_events(author: str = EVENT_AUTHOR, text: str = EVENT_TEXT) -> list:
    """Четыре события: виды failure 3 · tool-gap 1, источники role 2 · tool 2; первое — трое суток назад, последнее —
    сутки назад. Элемент — (вид, источник, автор, час, текст)."""
    return [("failure", "role", author, utc(days=-3), text),
            ("tool-gap", "tool", author, utc(days=-2, hours=-1), text),
            ("failure", "role", author, utc(days=-2), text),
            ("failure", "tool", author, utc(days=-1), text)]


def seat_class(db: Path, key: str, events: list) -> None:
    """Класс new и его события прямой записью: счётчик, часы первого и последнего — по событиям."""
    at = sorted(e[3] for e in events)
    with seeded(db) as con:
        con.execute("INSERT INTO improve_classes (class_key, state, events_count, first_at, last_at, created_by) "
                    "VALUES (?, 'new', ?, ?, ?, ?)", (key, len(events), at[0], at[-1], events[0][2]))
        for kind, source, author, when, text in events:
            con.execute("INSERT INTO improve_events (at, actor_role, kind, source, class_key, body_md) "
                        "VALUES (?, ?, ?, ?, ?, ?)", (when, author, kind, source, key, text))


def set_coordinators(db: Path, names) -> None:
    """Координаторы контура случая: слово «координатор» в причине названных ролей, у прочих — причина посадки."""
    with seeded(db) as con:
        for role in ROLES:
            con.execute("UPDATE roles SET lifecycle_reason = ? WHERE role = ?",
                        (COORD_REASON if role in names else SEED_REASON, role))


def set_lifecycle(db: Path, role: str, state: str) -> None:
    """Состояние роли в таблице ролей случая: «closed» — закрыта, «dormant» — спит."""
    with seeded(db) as con:
        con.execute("UPDATE roles SET lifecycle = ? WHERE role = ?", (state, role))


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
def load_steps() -> list:
    import importlib.util
    spec = importlib.util.spec_from_file_location("schema_step_order_for_pack", SCRIPTS / "schema_step_order.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.STEPS)


class Stand:
    """Общее для всех прогонов: полная база (схема и все шаги) с посаженными ролями."""

    def __init__(self, root: Path, real_exe: Path | None, real_why: str):
        self.root = root
        self.real_exe = real_exe
        self.real_why = real_why
        self.db = root / "base" / "full.db"

    def build_base(self) -> None:
        """Файл схемы, затем шаги STEPS по порядку, затем роли."""
        schemas = sorted(SCHEMA_DIR.glob("mezosync_v*.sql"),
                         key=lambda p: int("".join(ch for ch in p.stem.split("_v")[-1] if ch.isdigit()) or 0))
        if not schemas:
            raise Refused(f"в {SCHEMA_DIR} нет ни одного mezosync_v*.sql — базу строить не из чего")
        steps = load_steps()
        for need in (EVENTS_STEP, MEASURES_STEP):
            if need not in steps:
                raise Refused(f"шага {need} нет в STEPS scripts/schema_step_order.py — порядок шагов отстал от шага")
        self.db.parent.mkdir()
        con = sqlite3.connect(str(self.db))
        con.executescript(schemas[-1].read_text(encoding="utf-8"))
        con.commit()
        con.close()
        env = case_env(self.root / "base-env", container=None)
        for step in steps:
            r = run_py(SCRIPTS / "migrations" / f"{step}.py", ["--db", self.db], env=env, cwd=self.root)
            if r.code != 0:
                last = ((r.err or r.out).strip().splitlines() or ["—"])[-1]
                raise Refused(f"шаг {step} пакета на своей базе ответил кодом {r.code}: {plain(last)[:200]}")
        for table in ("improve_classes", "improve_events", "improve_measures", "roles"):
            if not has_table(self.db, table):
                raise Refused(f"в собранной базе нет таблицы {table}")
        mezo_stand.seed_roles(self.db, ROLES)


def copy_scripts(dest: Path, broken: dict) -> Path:
    shutil.copytree(SCRIPTS, dest, ignore=shutil.ignore_patterns("__pycache__", "wall-origin.txt*"))
    for rel, text in broken.items():
        (dest / rel).write_text(text, encoding="utf-8", newline="\n")
    return dest


class Run:
    """Один прогон: чистый, контрольный или с одной поломкой. Копия scripts делается по требованию."""

    def __init__(self, stand: Stand, label: str, broken: dict, exe: Path | None, *, exe_is_broken: bool = False,
                 switch: str | None = None):
        self.stand = stand
        self.root = stand.root / "runs" / label
        self.root.mkdir(parents=True)
        self.broken = broken
        self.exe = exe
        self.exe_is_broken = exe_is_broken
        self.switch = switch
        self._scripts: Path | None = None
        self._n = 0

    def scripts(self) -> Path:
        """Копия scripts прогона: клиенту подставлена служба прогона (настоящая или копия с поломками)."""
        if self._scripts is None:
            d = copy_scripts(self.root / "scripts", self.broken)
            if self.exe_is_broken:
                mezo_stand.point_client_to(d, self.exe)
            else:
                mezo_wall.write_origin(d, self.exe)
            self._scripts = d
        return self._scripts

    def contour_base(self, tag: str) -> tuple[Path, Path]:
        """Каталог случая и полная база НА МЕСТЕ базы контура случая (<каталог>/.mezosync/mezosync.db)."""
        self._n += 1
        where = self.root / f"{self._n:02d}-{tag}"
        (where / ".mezosync").mkdir(parents=True)
        db = where / ".mezosync" / "mezosync.db"
        shutil.copyfile(self.stand.db, db)
        return where, db

    def env(self, where: Path) -> dict:
        switch = {SWITCH_ENV: self.switch} if self.switch else {}
        return case_env(where, container=where, **switch)

    def improve(self, where: Path, db: Path, *args) -> Ran:
        return run_py(self.scripts() / CLIENT, ["--db", db, *args], env=self.env(where), cwd=where)

    def channel(self, where: Path, *args) -> Ran:
        """Канал gordi-issue.py create из копии scripts прогона; база — контура случая (MEZO_CONTAINER)."""
        return run_py(self.scripts() / CHANNEL, ["create", *args], env=self.env(where), cwd=where)


# ═══ ПОМОЩНИКИ СЛУЧАЕВ ══════════════════════════════════════════════════════════════════════════════════════
def measure_args(key: str, whose: str, *, role: str | None = None, title: str = TITLE, body: str = BODY,
                 check: str = CHECK, due: str | None = None) -> list:
    """Аргументы assess --measure вида check, слой cause; role=None — ключа --role нет. Слово о цене разбора —
    --own-hand: без него оценка отказывает (выпуск 19.12), а цену эта приёмка не судит."""
    args = ["assess", key, "--actor", ACTOR, "--measure", "--title", title, "--layer", "cause", "--kind", "check",
            "--whose", whose, "--body", body, "--check", check, "--due", due or utc(days=2), "--own-hand"]
    if role is not None:
        args += ["--role", role]
    return args


def pack_class(run: Run, where: Path, db: Path, key: str, *, events: list | None = None, title: str = TITLE,
               body: str = BODY, check: str = CHECK) -> str:
    """Класс с событиями и мера pack с получателем OMEGA (её пишет служба). → срок меры, как его назвали."""
    seat_class(db, key, events if events is not None else standard_events())
    due = utc(days=2)
    r = run.improve(where, db, *measure_args(key, "pack", role=EDITOR, title=title, body=body, check=check, due=due))
    if r.code != 0 or class_state(db, key) != "measured":
        raise RuntimeError(f"мера pack класса {key} не записана: improve.py assess код {r.code}{tail(r)}")
    return due


def pack_body(run: Run, where: Path, db: Path, key: str, *extra) -> Ran:
    return run.improve(where, db, "pack-body", "--class", key, *extra)


def refused_without_addressee(run: Run, tag: str, coordinators, words: str, absent=()) -> tuple:
    """Мера pack без --role при названных координаторах: отказ кодом 1, words — в stderr, имён absent нет, запись меры
    ничего не изменила."""
    where, db = run.contour_base(tag)
    set_coordinators(db, coordinators)
    key = f"probe:{tag}"
    seat_class(db, key, standard_events())
    before = written(db, key)
    r = run.improve(where, db, *measure_args(key, "pack"))
    after = written(db, key)
    named = [n for n in absent if n in r.err]
    ok = r.code == 1 and words in r.err and "--role" in r.err and not named and after == before
    return ok, (f"код {r.code}, «{words}» {said(words in r.err)}, «--role» {said('--role' in r.err)}"
                + (f", названы {', '.join(named)}" if named else "")
                + f" · класс, карточек, мер: до {before}, после {after}" + ("" if ok else tail(r)))


def channel_refuses_path(run: Run, where: Path, db: Path, key: str, file_name: str) -> tuple:
    """Тело класса — в файл (--out), путь машины в нём есть, канал координатором — отказ «пути ЭТОЙ машины»."""
    body_file = where / file_name
    r = pack_body(run, where, db, key, "--out", body_file)
    text = body_file.read_text(encoding="utf-8") if body_file.is_file() else ""
    has_path = machine_path() in text
    rc = run.channel(where, "--role", COORD, "--title", "заявка пробы", "--body-file", body_file, "--dry-run")
    words = "пути ЭТОЙ машины"
    ok = r.code == 0 and has_path and rc.code == 1 and words in rc.err
    return ok, (f"pack-body код {r.code}, путь в теле {said(has_path)} · канал код {rc.code}, «{words}» "
                f"{said(words in rc.err)}" + ("" if ok else tail(r) + tail(rc)))


# ═══ СЛУЧАИ: каждый → (True / False, подробность) ═══════════════════════════════════════════════════════════
def case_1(run: Run) -> tuple:
    return refused_without_addressee(run, "one-coordinator", [COORD], f"координатор контура сейчас: {COORD}")


def case_2(run: Run) -> tuple:
    return refused_without_addressee(run, "no-coordinator", [], "координатор в данных контура не назван однозначно")


def case_3(run: Run) -> tuple:
    return refused_without_addressee(run, "two-coordinators", [COORD, COORD2],
                                     "координатор в данных контура не назван однозначно", absent=(COORD, COORD2))


def case_4(run: Run) -> tuple:
    where, db = run.contour_base("pack-addressee")
    key = "probe:pack-addressee"
    seat_class(db, key, standard_events())
    r = run.improve(where, db, *measure_args(key, "pack", role=EDITOR))
    rows = measures_of(db, key)
    mailbox = next((x for x in r.out.splitlines() if MAILBOX in x), "")
    good_line = (f"карточка у роли {EDITOR}" in mailbox and f"improve.py pack-body --class {key} --out" in mailbox)
    noted = PUBLIC_NOTE in r.out
    ok = r.code == 0 and [(m[1], m[2]) for m in rows] == [("pack", EDITOR)] and good_line and noted
    return ok, (f"код {r.code}, меры (чья, роль карточки) {[(m[1], m[2]) for m in rows]}, строка «📮» "
                f"{said(bool(mailbox))}, с ролью и командой {said(good_line)}, строка о публичной заявке "
                f"{said(noted)}" + ("" if ok else tail(r)))


def case_5(run: Run) -> tuple:
    where, db = run.contour_base("contour-as-before")
    key = "probe:contour-before"
    seat_class(db, key, standard_events())
    r = run.improve(where, db, *measure_args(key, "contour"))
    rows = measures_of(db, key)
    ok = (r.code == 0 and [(m[1], m[2]) for m in rows] == [("contour", ACTOR)] and MAILBOX not in r.out
          and PUBLIC_NOTE not in r.out and "мера записана" in r.out)
    return ok, (f"код {r.code}, меры (чья, роль карточки) {[(m[1], m[2]) for m in rows]}, строка «📮» "
                f"{said(MAILBOX in r.out)} (ждали НЕТ)" + ("" if ok else tail(r)))


def case_6(run: Run) -> tuple:
    where, db = run.contour_base("body-form")
    key = "probe:body-form"
    events = standard_events()
    due = pack_class(run, where, db, key, events=events)
    r = pack_body(run, where, db, key)
    lines = r.out.splitlines()
    found = sections_of(r.out)
    names = [n for n, _l in found]
    filled = all(any(x.strip() for x in body) for _n, body in found)
    at = sorted(e[3] for e in events)
    want = [f"Событий класса: {len(events)} · первое {at[0][:10]} · последнее {at[-1][:10]}",
            "По видам: failure 3 · tool-gap 1", "По источникам: role 2 · tool 2"]
    zamer = section(r.out, "ЗАМЕР")
    numbers = all(w in zamer for w in want)
    klass = section(r.out, "КЛАСС")
    proposal = section(r.out, "ПРЕДЛОЖЕНИЕ")
    good_class = klass[:1] == [f"{key} — {BODY}"]
    good_proposal = (len(proposal) == 4 and proposal[0] == TITLE and proposal[1].startswith("Слой: cause (")
                     and " · вид: check (" in proposal[1] and proposal[2] == f"Способ проверки: {CHECK}"
                     and proposal[3] == f"Срок проверки: {due} UTC")
    edges = bool(lines) and lines[0] == "## ЗАМЕР" and lines[-1].startswith("Срок проверки: ")
    ok = (r.code == 0 and names == list(SECTIONS) and filled and numbers and good_class and good_proposal and edges)
    return ok, (f"код {r.code}, разделы {names}, все непусты {said(filled)} · числа ЗАМЕРа {said(numbers)} · КЛАСС "
                f"{said(good_class)} · ПРЕДЛОЖЕНИЕ {said(good_proposal)} · начало и конец вывода {said(edges)}"
                + ("" if ok else f" · ЗАМЕР {zamer}" + tail(r)))


def case_7(run: Run) -> tuple:
    where, db = run.contour_base("no-leaks")
    key = "probe:no-leaks"
    events = standard_events(author=WITNESS, text=f"{EVENT_SIGN}: текст события пробы")
    pack_class(run, where, db, key, events=events)
    r = pack_body(run, where, db, key)
    leaked = [w for w in (EVENT_SIGN, WITNESS, ACTOR, EDITOR) if w in r.out]
    ok = r.code == 0 and "## КЛАСС" in r.out and not leaked
    return ok, (f"код {r.code}, в теле: " + (", ".join(leaked) if leaked else "ни признака события, ни имён ролей")
                + ("" if ok else tail(r)))


def case_8(run: Run) -> tuple:
    where, db = run.contour_base("body-refusals")
    bare, contour, none = "probe:no-measure", "probe:contour-measure", "probe:no-such-class"
    seat_class(db, bare, standard_events())
    seat_class(db, contour, standard_events())
    rc = run.improve(where, db, *measure_args(contour, "contour"))
    if rc.code != 0:
        raise RuntimeError(f"мера contour не записана: improve.py assess код {rc.code}{tail(rc)}")
    probes = [("нет меры", pack_body(run, where, db, bare), [f"у класса «{bare}» нет меры"]),
              ("мера contour", pack_body(run, where, db, contour), ["не инструкция пакета", "contour"]),
              ("нет класса", pack_body(run, where, db, none), [f"класса «{none}» нет"])]
    notes, ok = [], True
    for label, r, words in probes:
        good = r.code == 1 and not r.out.strip() and all(w in r.err for w in words)
        ok &= good
        notes.append(f"{label}: код {r.code}, слова {said(all(w in r.err for w in words))}, stdout "
                     f"{'пуст' if not r.out.strip() else 'НЕ пуст'}" + ("" if good else tail(r)))
    distinct = len({r.err.strip() for _l, r, _w in probes}) == 3
    ok &= distinct
    return ok, " · ".join(notes) + f" · три разных текста {said(distinct)}"


def case_9(run: Run) -> tuple:
    where, db = run.contour_base("read-only")
    key = "probe:read-only"
    pack_class(run, where, db, key)
    counts, print_before = table_counts(db), fingerprint(db)
    r = pack_body(run, where, db, key)
    r_none = pack_body(run, where, db, "probe:no-such-class")
    same_counts = table_counts(db) == counts
    same = fingerprint(db) == print_before
    ok = r.code == 0 and r_none.code == 1 and same_counts and same
    return ok, (f"код {r.code} (отказ — {r_none.code}) · строк таблиц {'столько же' if same_counts else 'ИНАЧЕ'} · "
                f"содержимое {'то же' if same else 'ИЗМЕНИЛОСЬ'}" + ("" if ok else tail(r)))


def case_10(run: Run) -> tuple:
    where, db = run.contour_base("out-file")
    key = "probe:out-file"
    pack_class(run, where, db, key)
    plain_run = pack_body(run, where, db, key)
    body_file = where / "issue-body.md"
    r = pack_body(run, where, db, key, "--out", body_file)
    data = body_file.read_bytes() if body_file.is_file() else b""
    equal = data == plain_run.out.encode("utf-8") and bool(data)
    lf = b"\r" not in data
    told = OUT_WRITTEN in r.out and "## ЗАМЕР" not in r.out
    mark = FILE_MARK.encode("utf-8")
    if body_file.is_file():
        body_file.write_bytes(mark)
    again = pack_body(run, where, db, key, "--out", body_file)
    kept = body_file.is_file() and body_file.read_bytes() == mark
    good_again = again.code == 1 and "уже есть" in again.err and kept
    ok = plain_run.code == 0 and r.code == 0 and equal and lf and told and good_again
    return ok, (f"без --out код {plain_run.code} · с --out код {r.code}, файл равен выводу {said(equal)}, концы LF "
                f"{said(lf)}, строка о записи вместо тела {said(told)} · повтор: код {again.code}, «уже есть» "
                f"{said('уже есть' in again.err)}, файл цел {said(kept)}" + ("" if ok else tail(r) + tail(again)))


def case_11(run: Run) -> tuple:
    where, db = run.contour_base("channel-accepts")
    set_coordinators(db, [COORD])
    key = "probe:channel-accepts"
    pack_class(run, where, db, key)
    body_file = where / "issue-body.md"
    r = pack_body(run, where, db, key, "--out", body_file)
    rc = run.channel(where, "--role", COORD, "--title", "заявка пробы", "--body-file", body_file, "--dry-run")
    ok = r.code == 0 and body_file.is_file() and rc.code == 0 and "разделы полны, отказа нет" in rc.out
    return ok, (f"pack-body --out код {r.code} · канал --dry-run код {rc.code}, «разделы полны» "
                f"{said('разделы полны, отказа нет' in rc.out)}" + ("" if ok else tail(r) + tail(rc)))


def case_12(run: Run) -> tuple:
    where, db = run.contour_base("path-in-class")
    set_coordinators(db, [COORD])
    key = "probe:path-in-class"
    pack_class(run, where, db, key, body=f"разбор пробы: сбой в {machine_path()}")
    return channel_refuses_path(run, where, db, key, "issue-body.md")


def case_13(run: Run) -> tuple:
    where, db = run.contour_base("channel-not-coordinator")
    set_coordinators(db, [COORD])
    key = "probe:not-coordinator"
    pack_class(run, where, db, key)
    body_file = where / "issue-body.md"
    r = pack_body(run, where, db, key, "--out", body_file)
    rc = run.channel(where, "--role", EDITOR, "--title", "заявка пробы", "--body-file", body_file, "--dry-run")
    words = f"писатель канала ОДИН — координатор {COORD}"
    ok = r.code == 0 and rc.code == 1 and words in rc.err
    return ok, (f"pack-body --out код {r.code} · канал ролью {EDITOR}: код {rc.code}, «{words}» {said(words in rc.err)}"
                + ("" if ok else tail(r) + tail(rc)))


def case_14(run: Run) -> tuple:
    where, db = run.contour_base("unknown-role")
    key, key_lower = "probe:unknown-role", "probe:lower-role"
    seat_class(db, key, standard_events())
    seat_class(db, key_lower, standard_events())
    before = fingerprint(db)
    r1 = run.improve(where, db, *measure_args(key, "pack", role=NOBODY))
    same = fingerprint(db) == before
    alive = r1.err.split("Живые роли:", 1)[1] if "Живые роли:" in r1.err else ""
    listed = all(role in alive for role in ROLES) and NOBODY not in alive
    good1 = r1.code == 1 and NOBODY in r1.err and "в таблице ролей контура нет" in r1.err and listed and same
    r2 = run.improve(where, db, *measure_args(key, "contour", role=NOBODY))
    rows = [(m[1], m[2]) for m in measures_of(db, key)]
    good2 = r2.code == 0 and rows == [("contour", NOBODY)]
    r3 = run.improve(where, db, *measure_args(key_lower, "pack", role=EDITOR.lower()))
    rows3 = [(m[1], m[2]) for m in measures_of(db, key_lower)]
    good3 = r3.code == 0 and rows3 == [("pack", EDITOR)]
    ok = good1 and good2 and good3
    return ok, (f"pack --role {NOBODY}: код {r1.code}, перечень живых ролей {said(listed)}, база "
                f"{'та же' if same else 'ИЗМЕНИЛАСЬ'}" + ("" if good1 else tail(r1))
                + f" · contour --role {NOBODY}: код {r2.code}, меры {rows}" + ("" if good2 else tail(r2))
                + f" · pack --role {EDITOR.lower()}: код {r3.code}, меры {rows3}" + ("" if good3 else tail(r3)))


def case_17(run: Run) -> tuple:
    where, db = run.contour_base("closed-role")
    key_closed, key_asleep = "probe:closed-role", "probe:asleep-role"
    seat_class(db, key_closed, standard_events())
    seat_class(db, key_asleep, standard_events())
    set_lifecycle(db, COORD2, "closed")
    set_lifecycle(db, WITNESS, "dormant")
    before = fingerprint(db)
    r1 = run.improve(where, db, *measure_args(key_closed, "pack", role=COORD2))
    same = fingerprint(db) == before
    alive = r1.err.split("Живые роли:", 1)[1] if "Живые роли:" in r1.err else ""
    listed = EDITOR in alive and COORD2 not in alive
    good1 = r1.code == 1 and f"роль {COORD2} закрыта" in r1.err and listed and same
    r2 = run.improve(where, db, *measure_args(key_asleep, "pack", role=WITNESS))
    rows2 = [(m[1], m[2]) for m in measures_of(db, key_asleep)]
    good2 = r2.code == 0 and rows2 == [("pack", WITNESS)]
    ok = good1 and good2
    return ok, (f"pack --role {COORD2} (закрыта): код {r1.code}, слова «закрыта» "
                f"{said(f'роль {COORD2} закрыта' in r1.err)}, в перечне живых её нет {said(listed)}, база "
                f"{'та же' if same else 'ИЗМЕНИЛАСЬ'}" + ("" if good1 else tail(r1))
                + f" · pack --role {WITNESS} (спит): код {r2.code}, меры {rows2}" + ("" if good2 else tail(r2)))


def case_15(run: Run) -> tuple:
    where, db = run.contour_base("path-in-measure")
    set_coordinators(db, [COORD])
    in_title, in_check = "probe:path-in-title", "probe:path-in-check"
    pack_class(run, where, db, in_title, title=f"мера пробы: сверить {machine_path()}")
    pack_class(run, where, db, in_check, check=f"прогон {machine_path()} проходит")
    ok1, d1 = channel_refuses_path(run, where, db, in_title, "title-body.md")
    ok2, d2 = channel_refuses_path(run, where, db, in_check, "check-body.md")
    return ok1 and ok2, f"путь в названии меры: {d1} · путь в способе проверки: {d2}"


def case_16(run: Run) -> tuple:
    where, db = run.contour_base("role-names")
    named, nameless = "probe:role-named", "probe:role-nameless"
    title = f"мера пробы: спросить {EDITOR} о способе"
    pack_class(run, where, db, named, title=title)
    pack_class(run, where, db, nameless)
    r = pack_body(run, where, db, named)
    err = [x for x in r.err.splitlines() if x.strip()]
    warned = len(err) == 1 and EDITOR in err[0] and "ПРЕДЛОЖЕНИЕ" in err[0]
    kept = title in r.out.splitlines() and "⚠️" not in r.out
    rb = pack_body(run, where, db, nameless)
    quiet = rb.code == 0 and rb.err.strip() == ""
    body_file = where / "named-body.md"
    ro = pack_body(run, where, db, named, "--out", body_file)
    text = body_file.read_text(encoding="utf-8") if body_file.is_file() else ""
    shown = any(EDITOR in x and "ПРЕДЛОЖЕНИЕ" in x for x in ro.err.splitlines())
    clean_file = bool(text) and text == r.out and "⚠️" not in text
    ok = r.code == 0 and warned and kept and quiet and ro.code == 0 and shown and clean_file
    return ok, (f"с именем: код {r.code}, строк stderr {len(err)}, имя и раздел {said(warned)}, тело с именем без "
                f"«⚠️» {said(kept)} · без имён: код {rb.code}, stderr {'пуст' if rb.err.strip() == '' else 'НЕ пуст'} · "
                f"--out: код {ro.code}, строка в stderr {said(shown)}, файл равен телу без строк «⚠️» {said(clean_file)}"
                + ("" if ok else tail(r) + tail(rb) + tail(ro)))


@dataclass
class Part:
    case: str
    func: object


PARTS = [Part("①", case_1), Part("②", case_2), Part("③", case_3), Part("④", case_4), Part("⑤", case_5),
         Part("⑥", case_6), Part("⑦", case_7), Part("⑧", case_8), Part("⑨", case_9), Part("⑩", case_10),
         Part("⑪", case_11), Part("⑫", case_12), Part("⑬", case_13), Part("⑭", case_14), Part("⑮", case_15),
         Part("⑯", case_16), Part("⑰", case_17)]


def run_part(part: Part, run: Run) -> tuple:
    """(исход «pass» · «fail» · «skip», подробность). Каждый случай зовёт службу: без неё — «skip»."""
    if run.exe is None:
        return "skip", f"НЕ ИЗМЕРЕНО — {run.stand.real_why}"
    try:
        ok, detail = part.func(run)
    except mezo_stand.BrokenServiceRefused:
        raise
    except Exception as e:  # noqa: BLE001 — сбой самого случая называется его провалом, а не трассой
        return "fail", f"сбой случая: {e.__class__.__name__}: {plain(str(e))[:300]}"
    return ("pass" if ok else "fail"), detail


def print_case(case: str, state: str, detail: str) -> None:
    mark = {"pass": "✅", "fail": "🔴", "skip": "⚪"}[state]
    print(f"{mark} {case} {CASE_NAMES[case]}")
    if state == "skip":
        print(f"   пропущен: не проверено: {plain(detail)}")
    else:
        print(f"   {plain(detail)}")


def anchored_service() -> list:
    """Правки копии исходников службы — помощник переключателя и все поломки — в порядке вкладывания; каждый образец
    ищется в уже правленом тексте и обязан встретиться ровно один раз (так же судит build_broken_service)."""
    edits = SWITCH_HELPERS + [(f, anchor, repl) for f, anchor, repl, _cases in SERVICE_BREAKS.values()]
    texts: dict = {}
    for name, anchor, replacement in edits:
        if name not in texts:
            path = SERVICE_DIR / name
            texts[name] = path.read_bytes().decode("utf-8").replace("\r\n", "\n") if path.is_file() else ""
        n = texts[name].count(anchor)
        if n != 1:
            raise Refused(f"поломку службы вложить некуда: образец встретился в {name} {n} раз, а нужно ровно 1 — "
                          f"{anchor.strip().splitlines()[0][:90]!r}")
        texts[name] = texts[name].replace(anchor, replacement)
    return edits


def anchored_scripts(name: str) -> dict:
    rel, anchor, replacement, _cases = SCRIPT_BREAKS[name]
    path = SCRIPTS / rel
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    n = text.count(anchor)
    if n != 1:
        raise Refused(f"поломку «{name}» вложить некуда: образец встретился в {rel} {n} раз, а нужно ровно 1 — "
                      f"{anchor.strip()[:90]!r}")
    return {rel: text.replace(anchor, replacement)}


def find_real_service() -> tuple:
    try:
        exe = mezo_wall.locate(SCRIPTS / CLIENT)
    except mezo_wall.WallError as e:
        return None, f"настоящей службы нет: {e}"
    return Path(exe), ""


def expected_of(name: str) -> set:
    return SERVICE_BREAKS[name][3] if name in SERVICE_BREAKS else SCRIPT_BREAKS[name][3]


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка меры «инструкция пакета» и тела заявки в пакет: получатель "
                                             "карточки, pack-body, --out, канал gordi-issue.py --dry-run (план 16, "
                                             "этап 6)")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: {CLIENT} (assess --whose pack, pack-body, --out) и {CHANNEL} create --dry-run (копии из "
          f"{SCRIPTS}), тело improve службы ({SERVICE_DIR}: Pack, Assess, BacklogWriteCoordinator)")
    real_exe, real_why = find_real_service()
    print(f"   служба: {'настоящая — ' + str(real_exe) if real_exe else real_why + ' — случаи на ней НЕ ИЗМЕРЕНЫ'}")

    stand_root = mezo_stand.new("bite-improve-pack-")
    stand = Stand(stand_root, real_exe, real_why)
    try:
        service_edits = anchored_service()
        script_texts = {name: anchored_scripts(name) for name in SCRIPT_BREAKS}
        stand.build_base()
    except Refused as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)

    # Чистый прогон — по порядку: случаи одного прогона делят его копию scripts и счёт каталогов
    clean = Run(stand, "clean", {}, real_exe)
    results = {p.case: run_part(p, clean) for p in PARTS}
    if not a.break_name:
        for p in PARTS:
            print_case(p.case, *results[p.case])
    print()

    # Копия службы со всеми поломками — одна сборка; без переключателя она обязана вести себя как чистая
    broken_exe, control_failed = None, []
    service_names = [n for n in names if n in SERVICE_BREAKS]
    if service_names and real_exe is not None:
        try:
            broken_exe = mezo_stand.build_broken_service(SCRIPTS / CLIENT, service_edits,
                                                         stand.root / "runs" / "broken-service")
        except mezo_stand.BrokenServiceRefused as e:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: копия службы с нарочными поломками не построена: {plain(str(e))[:300]}. "
                  "Это не «поймана» и не «прошла».")
            return mezo_stand.finish(2)

    def rerun(run: Run) -> dict:
        return {p.case: run_part(p, run) for p in PARTS}

    # Контроль и поломки идут ОДНОВРЕМЕННО (WORKERS прогонов): у каждого свои каталоги, базы и копии scripts
    jobs, control_job = {}, None
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        if broken_exe is not None:
            control_job = pool.submit(rerun, Run(stand, "control", {}, broken_exe, exe_is_broken=True))
        for name in names:
            if name in SERVICE_BREAKS:
                if broken_exe is None:
                    continue
                run = Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
            else:
                if real_exe is None:
                    continue
                run = Run(stand, f"break-{name}", script_texts[name], real_exe)
            jobs[name] = pool.submit(rerun, run)
    if control_job is not None:
        for case, (state, detail) in control_job.result().items():
            if state != "pass" and not (state == "skip" and results[case][0] == "skip"):
                control_failed.append(case)
                print(f"🔴 контроль: копия с поломками без переключателя провалила {case} — {plain(detail)}")
        if not control_failed:
            print("   контроль: копия службы с поломками без переключателя прошла случаи, как чистая служба")

    caught = skipped_breaks = 0
    caught_lines, skipped_break_names = [], []
    for name in names:
        expected = expected_of(name)
        if name not in jobs:
            skipped_breaks += 1
            skipped_break_names.append(f"поломка {name}")
            print(f"⚪ нарочная поломка «{name}»: ждали ровно {' '.join(sorted(expected))}")
            print(f"   пропущен: не проверено: НЕ ИЗМЕРЕНО — {real_why}")
            continue
        res = jobs[name].result()
        unmeasured = [c for c in sorted(expected) if res[c][0] == "skip"]
        if unmeasured:
            skipped_breaks += 1
            skipped_break_names.append(f"поломка {name}")
            print(f"⚪ нарочная поломка «{name}»: ждали ровно {' '.join(sorted(expected))}")
            print(f"   пропущен: не проверено: случай {unmeasured[0]} не измерен — {plain(res[unmeasured[0]][1])}")
            continue
        red = {c for c, (state, _d) in res.items() if state == "fail"}
        exact = red == expected
        caught += exact
        print(f"{'✅' if exact else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(red)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}")
        for case in sorted(red | expected):
            state, detail = res[case]
            if state == "fail" or case in expected:
                print(f"   {case}: {plain(detail)}")
        if exact:
            caught_lines.append(f"   поломка «{name}» поймана случаем {' '.join(sorted(expected))}")

    cases_total = len(PARTS)
    passed = sum(1 for state, _d in results.values() if state == "pass")
    failed = [c for c, (state, _d) in results.items() if state == "fail"]
    skipped = [c for c, (state, _d) in results.items() if state == "skip"]
    measured_breaks = len(names) - skipped_breaks
    print()
    for line in caught_lines:
        print(line)
    if failed or control_failed or caught != measured_breaks:
        print(f"🔴 НЕ ПРИНЯТА — ИТОГ: случаев пройдено {passed} из {cases_total}"
              + (f", провалено {len(failed)} ({' '.join(failed)})" if failed else "")
              + (f" · контроль копии с поломками провалил {' '.join(control_failed)}" if control_failed else "")
              + f" · нарочных поломок провалили ровно свой случай {caught} из {measured_breaks}")
        return mezo_stand.finish(1)
    if skipped or skipped_breaks:
        total_skips = len(skipped) + skipped_breaks
        print(f"✅ ПРИНЯТА — пройдено {passed + caught}, не проверено {total_skips}; код 2 · случаев пройдено "
              f"{passed} из {cases_total} · нарочных поломок поймано ровно своим случаем {caught} из {len(names)}")
        print(f"⚪ не проверено {total_skips}: " + " · ".join(skipped + skipped_break_names))
        declare_skips = getattr(mezo_stand, "accepted_with_skips", None)
        if declare_skips is not None:
            declare_skips()
        return mezo_stand.finish(2)
    print(f"✅ ПРИНЯТА — ИТОГ: случаев пройдено {passed} из {cases_total} · нарочных поломок провалили ровно свой "
          f"случай {caught} из {len(names)}")
    return mezo_stand.finish(0)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
