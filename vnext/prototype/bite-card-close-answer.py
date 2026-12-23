#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-card-close-answer.py — приёмка ответа о событиях при закрытии карточки и «принято» не автора (план 16, этап 2;
предел номеров в теле ответа и отсев событий вместе — этап 5).

    python vnext/prototype/bite-card-close-answer.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-card-close-answer.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Тонкий клиент scripts/backlog.py (ключ --events у status, подкоманда accept) и тело backlog-write службы
(vnext/service/GordiWall/BacklogWriteBody.Status.cs и BacklogWriteBody.Accept.cs). База — своя, во временном каталоге
mezo_stand: файл схемы пакета (самый свежий schema/mezosync_v*.sql) и шаги STEPS из scripts/schema_step_order.py;
база «без таблиц событий» — та же, но без шага этапа 1 (20261212-improve-events). Карточки, взятия (claim), события
контура и «принято» хозяина сажаются в базу случая прямой записью — с названными часами, чтобы порядок времён не
зависел от секунд прогона; испытуемое (status, accept, improve.py add у ⑥, show у ④) зовётся программами из КОПИЙ
каталога scripts пакета. Живой базы приёмка не касается.

СЛОИ СЛУЖБЫ — как у bite-improve-events.py:
  настоящая ... сборка пакета для текущих исходников (mezo_wall.locate от scripts/backlog.py пакета). Её нет — случаи
                на ней печатают «НЕ ИЗМЕРЕНО» (третий исход, см. ниже). Приёмка службу НЕ собирает.
  подставная .. рядом с копией scripts лежит wall-origin.txt, называющий интерпретатор Python; в каталоге случая —
                файл «body»: дописывает полученный запрос в журнал случая и выходит кодом 0. Так видно, звал ли клиент
                службу вовсе (случай ⑬), — без сборки службы.

Случаи (строка итога на каждый, всего 22). Хозяин карточек — ALPHA, другие роли — BETA и GAMMA:
  ①  status done без --events — отказ, код 1, база не изменилась (отпечаток содержимого до и после), строка
     «добавь к своей команде --events none или --events yes»
  ②  status failed без --events — то же
  ③  status dropped без --events — проходит, события events_answer нет
  ④  status done --events none — проходит; событие events_answer с телом «none»; строка «события по карточке: не было»
     в подтверждении; show показывает событие
  ⑤  status done --events yes, событий в контуре нет вовсе — отказ, код 1, база не изменилась
  ⑥  событие записано improve.py add --card N, затем done --events yes — проходит; тело ответа «yes <номер события>»,
     номер события в подтверждении
  ⑦  к карточке привязано событие, done --events none — отказ, код 1, база не изменилась, номер события и строка
     «замени --events none на --events yes» в тексте
  ⑧  accept ролью BETA, затем done — событие accepted с первой строкой «claimed: no»; «принято: BETA» в подтверждении,
     предупреждения о «принято» нет
  ⑨  done без accepted — предупреждение «принято» от другой роли на карточке нет» и готовая команда accept; код 0,
     состояние done
  ⑩  accept хозяином карточки — отказ, код 1, база не изменилась
  ⑪  на карточке accepted только от хозяина (строка подложена в базу) → done — предупреждение есть, «принято» не названо
  ⑫  база без таблиц событий, done --events yes — проходит; тело «yes»; строка «сверить нечем»
  ⑬  status done --events maybe — отказ разбора ключей, код 2, служба не звалась (журнал подставной службы пуст)
  ⑭  привязанных событий нет, событие роли без номера карточки ПОСЛЕ её claim — yes проходит, номер события в теле
  ⑮  событие роли без номера карточки только ДО её claim (но после заведения карточки) — yes отказ, база не изменилась;
     роль карточку не брала, её событие РАНЬШЕ заведения карточки — yes отказ, база не изменилась (обе ветки границы)
  ⑯  роль карточку не брала, её событие после заведения карточки — yes проходит; событие ДРУГОЙ роли без номера
     карточки не засчитывается — yes отказ
  ⑰  status frozen без --events — проходит (решение этапа: frozen, как dropped, ответа не требует)
  ⑱  accept от роли, бравшей карточку, — тело «claimed: yes» и подсказка «ты брала эту карточку в работу»; accept от
     не бравшей — «claimed: no», подсказки нет
  ⑲  предел номеров в теле ответа (этап 5): 20 событий с номером карточки — тело «yes <20 номеров>» без «+»; 21 событие
     — «yes <первые 20> +1» (обе стороны границы, каждая на своей базе)
  ⑳  отсев вместе (этап 5): карточка взята ALPHA; рядом с одним годным событием (ALPHA, после взятия, без номера
     карточки) — три, которые не засчитываются: ALPHA до взятия, GAMMA после взятия, ALPHA после взятия с номером
     ДРУГОЙ карточки; yes проходит, тело — ровно «yes <номер годного>». До этапа 5 «до взятия» и «чужая роль» судились
     порознь (⑮, ⑯), «номер другой карточки» — ни одним случаем, все три рядом — тоже ни одним
  ㉑  dropped с заметкой «заменено: #5» — проходит, а в потоке ошибок сказано «неразрешимых ссылок — 1»; проверка ссылок
     пакета кладётся рядом с копией scripts, у прочих случаев её там нет
  ㉒  встречный: «заменено: карточка #5» — проходит, предупреждения нет, и проверка исполнялась

Нарочные поломки (BREAKS) — каждая обязана провалить ровно названный случай:
  no-key-default-none .... у done без ключа ответ «не было» по умолчанию                    → ①
  failed-not-covered ..... failed ответа не требует                                          → ②
  yes-not-checked ........ yes не сверяется, пока в контуре нет ни одного события           → ⑤
  answer-not-recorded .... ответ «не было» событием не записывается                          → ④
  owner-accept-counted ... «принято» от хозяина засчитано                                    → ⑪
  no-accept-warning ...... без «принято» вовсе предупреждение не печатается                  → ⑨
  owner-may-accept ....... accept хозяином разрешён                                          → ⑩
  none-ignores-bound ..... none при привязанных событиях не отказывает                       → ⑦
  since-ignored .......... точка отсчёта (claim или заведение карточки) не учитывается       → ⑮ ⑳
  foreign-role-counted ... засчитано событие чужой роли                                      → ⑯ ⑳
  frozen-asks-answer ..... frozen требует ответа                                             → ⑰
  claimed-not-told ....... тело accepted не различает бравшую роль                           → ⑱
  limit-ignored .......... предел номеров в теле ответа не действует                         → ⑲
  other-card-counted ..... засчитано событие роли с номером другой карточки                  → ⑳
  note-refs-unchecked .... ссылки «#N» в заметке о состоянии не проверяются                  → ㉑
  events-any-value ....... backlog.py: значение --events не сверяется перечнем               → ⑬
⚖️ ОТСТУПЛЕНИЯ ОТ ДОСЛОВНОГО ЗАДАНИЯ — ради правила «поломка проваливает РОВНО свой случай»:
  · «отказ без ключа снят» снят только у done: у failed его держит поломка failed-not-covered (случай ②);
  · «yes не сверяется» — только пока событий в контуре нет вовсе: снятый целиком отказ провалил бы и ⑮, и ⑯;
  · «предупреждение о «принято» не печатается» — только когда «принято» нет вовсе: снятое целиком, оно провалило бы и ⑪.
  · ⑳ (этап 5) судит три отсева ВМЕСТЕ — поэтому since-ignored и foreign-role-counted проваливают его вместе со своими
    ⑮ и ⑯ (их наборы — по два случая, названы выше); ровно ⑳ проваливает своя поломка other-card-counted.

ПОЛОМКИ СЛУЖБЫ — ОДНОЙ СБОРКОЙ. Копию исходников с поломками собирает mezo_stand.build_broken_service, копии клиента её
подставляет mezo_stand.point_client_to — как у bite-improve-events.py. Но пятнадцать поломок вложены в одну копию, и
каждая включается своим значением переменной среды BITE_CARD_CLOSE_BREAK (клиент передаёт среду службе): сборка одна,
а не двенадцать — задание CI на Linux укладывается в свой предел времени. Без переменной копия обязана вести себя как
чистая служба — это сверяет контрольный прогон всех случаев на ней («контроль», строкой без знака исхода); не сошлось —
провал приёмки.
Образец поломки не нашёлся или нашёлся не один раз — «НЕ ЗАПУСТИЛАСЬ», код 2 (проверяется до прогона, и без службы
тоже). Копия службы с поломками не собралась — так же: это не «поймана» и не «прошла».

ТРЕТИЙ ИСХОД. Случаю, которому нужна настоящая служба, при её отсутствии — «⚪ … пропущен: не проверено: НЕ ИЗМЕРЕНО …»;
поломкам службы — так же. Всё прочее прошло — итог «✅ ПРИНЯТА — пройдено N, не проверено M; код 2», пропуск объявлен
mezo_stand.accepted_with_skips. Там, где служба собрана (CI), пропусков нет: код 0 — все случаи и все поломки; 1 — нет;
2 — не смогла мерить или часть не проверена.

СРЕДА ПРОГРАММ — своя, по образцу tests/conftest.clean_env: без MEZO_* вызывающего (кроме MEZO_KEEP_STANDS), без
признаков сессии и без BITE_CARD_CLOSE_BREAK вызывающего; домашняя и временная папки — внутри каталога случая,
MEZO_STAND_MAX_AGE_H=0, MEZO_CONTAINER — каталог случая.

⚖️ ГРАНИЦЫ: имя роли в --actor называет сама роль — подделку имени приёмка не судит (её не ловит и этап); смена хозяина
карточки после приёмки здесь моделируется подложенной строкой «принято» хозяина (⑪), команды смены хозяина нет; занятая
база и отказ службы кодом 70 не проверяются.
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
from dataclasses import dataclass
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
CLIENT = "backlog.py"
STEP = "20261212-improve-events"       # шаг таблиц событий: база «без таблиц событий» — без него
SERVICE_TAG = "service"
SWITCH_ENV = "BITE_CARD_CLOSE_BREAK"   # какая поломка копии службы включена
DROP_ENV = {"CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR", "PYTHONSTARTUP", "CLAUDE_CODE_HOST_SESSION_ID",
            "CLAUDE_CODE_EXECPATH", SWITCH_ENV}
KEEP_MEZO_ENV = ("MEZO_KEEP_STANDS",)

OWNER, OTHER, THIRD = "ALPHA", "BETA", "GAMMA"
# Часы, которые приёмка сажает сама: событие раньше заведения карточки · заведение карточки · событие до взятия ·
# взятие · событие после взятия
BEFORE_CREATED = "2026-01-01 07:00:00"
CREATED = "2026-01-01 08:00:00"
BEFORE_CLAIM = "2026-01-01 09:00:00"
CLAIMED = "2026-01-01 10:00:00"
AFTER_CLAIM = "2026-01-01 11:00:00"

NO_KEY_LINE = "добавь к своей команде --events none или --events yes"
REPLACE_LINE = "замени --events none на --events yes"
NO_ACCEPT_WARNING = "«принято» от другой роли на карточке нет"
CLAIMER_HINT = "ты брала эту карточку в работу"
BODY_LIMIT = 20                        # сколько номеров событий пишет в тело ответа служба (EventsBodyLimit), этап 5

FAKE_BODY = '''# -*- coding: utf-8 -*-
"""Подставное тело службы приёмки bite-card-close-answer.py: `python body <имя тела> --request <файл>`.
Дописывает запрос в журнал CLOSE_FAKE_LOG одной строкой JSON и выходит кодом 0. Базу не открывает."""
import json
import os
import sys

args = sys.argv[1:]
with open(args[args.index("--request") + 1], encoding="utf-8") as f:
    request = json.load(f)
log = os.environ.get("CLOSE_FAKE_LOG")
if log:
    with open(log, "a", encoding="utf-8") as out:
        out.write(json.dumps({"argv": args[:1], "request": request}, ensure_ascii=False) + "\\n")
sys.exit(0)
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ ══════════════════════════════════════════════════════════════════════════════════════
# Поломка службы: имя → (файл в GordiWall, образец, замена, случаи). Все вкладываются в ОДНУ копию исходников; каждая
# действует, только когда BITE_CARD_CLOSE_BREAK равна её имени (помощник BiteBroken вкладывается первой правкой).
SWITCH_HELPER = (
    "BacklogWriteBody.Status.cs",
    "    /// <summary>Номера событий человеку: «#5, #7»",
    "    /// <summary>Нарочная поломка приёмки bite-card-close-answer.py: включена переменной среды.</summary>\n"
    "    private static bool BiteBroken(string name) =>\n"
    "        Environment.GetEnvironmentVariable(\"BITE_CARD_CLOSE_BREAK\") == name;\n"
    "\n"
    "    /// <summary>Номера событий человеку: «#5, #7»")
STATUS = "BacklogWriteBody.Status.cs"
ACCEPT = "BacklogWriteBody.Accept.cs"
SERVICE_BREAKS = {
    "no-key-default-none": (
        STATUS, "        if (a.Events is null)\n        {\n",
        "        if (a.Events is null && newStatus == \"done\" && BiteBroken(\"no-key-default-none\"))\n"
        "            return new EventsAnswer(\"none\", [], NoTables: false);\n"
        "        if (a.Events is null)\n        {\n", {"①"}),
    "failed-not-covered": (
        STATUS, "        if (newStatus is \"done\" or \"failed\")\n            answer = CheckEventsAnswer(",
        "        if (newStatus is \"done\" || (newStatus is \"failed\" && !BiteBroken(\"failed-not-covered\"))\n"
        "            || (newStatus is \"frozen\" && BiteBroken(\"frozen-asks-answer\")))\n"
        "            answer = CheckEventsAnswer(", {"②"}),
    "yes-not-checked": (
        STATUS, "        if (counted.Count == 0)\n",
        "        if (counted.Count == 0 && (!BiteBroken(\"yes-not-checked\")\n"
        "                                   || cards.One(\"SELECT 1 FROM improve_events\") is not null))\n", {"⑤"}),
    "answer-not-recorded": (
        STATUS, "        if (answer is not null)\n            Event(cards, id, actorArg, \"events_answer\", EventsBody(answer));\n",
        "        if (answer is not null && (answer.Word != \"none\" || !BiteBroken(\"answer-not-recorded\")))\n"
        "            Event(cards, id, actorArg, \"events_answer\", EventsBody(answer));\n", {"④"}),
    "owner-accept-counted": (
        STATUS, ".Where(role => !string.Equals(PyText.Upper(role), ownerUpper, StringComparison.Ordinal)).ToList();",
        ".Where(role => BiteBroken(\"owner-accept-counted\")\n"
        "                               || !string.Equals(PyText.Upper(role), ownerUpper, StringComparison.Ordinal))"
        ".ToList();", {"⑪"}),
    "no-accept-warning": (
        STATUS, "            else\n            {\n                io.Print(\"⚠️ «принято» от другой роли на карточке нет\"",
        "            else if (accepted.Count > 0 || !BiteBroken(\"no-accept-warning\"))\n"
        "            {\n                io.Print(\"⚠️ «принято» от другой роли на карточке нет\"", {"⑨"}),
    "owner-may-accept": (
        ACCEPT,
        "        if (string.Equals(actor, PyText.Upper(OrEmpty(owner, \"владелец карточки\")), StringComparison.Ordinal))\n",
        "        if (string.Equals(actor, PyText.Upper(OrEmpty(owner, \"владелец карточки\")), StringComparison.Ordinal)\n"
        "            && !BiteBroken(\"owner-may-accept\"))\n", {"⑩"}),
    "none-ignores-bound": (
        STATUS, "            if (bound.Count > 0)\n",
        "            if (bound.Count > 0 && !BiteBroken(\"none-ignores-bound\"))\n", {"⑦"}),
    "since-ignored": (
        STATUS, "\"AND datetime(at) >= datetime(?) ",
        "(BiteBroken(\"since-ignored\") ? \"AND ? IS NOT NULL \" : \"AND datetime(at) >= datetime(?) \") + \"",
        {"⑮", "⑳"}),
    "foreign-role-counted": (
        STATUS,
        "if (row[1] is string author && string.Equals(PyText.Upper(author), actorUpper, StringComparison.Ordinal))",
        "if (row[1] is string author && (BiteBroken(\"foreign-role-counted\")\n"
        "                    || string.Equals(PyText.Upper(author), actorUpper, StringComparison.Ordinal)))",
        {"⑯", "⑳"}),
    # frozen-asks-answer живёт в замене failed-not-covered (одно место кода); своего образца у неё нет
    "frozen-asks-answer": (None, None, None, {"⑰"}),
    "claimed-not-told": (
        ACCEPT, "        var body = (claimed ? \"claimed: yes\" : \"claimed: no\")",
        "        var body = (claimed && !BiteBroken(\"claimed-not-told\") ? \"claimed: yes\" : \"claimed: no\")", {"⑱"}),
    # план 16, этап 5: предел номеров в теле ответа и событие с номером ДРУГОЙ карточки
    "limit-ignored": (
        STATUS,
        "        var rest = answer.Counted.Count - EventsBodyLimit;\n"
        "        return answer.Word + \" \" + string.Join(' ', answer.Counted.Take(EventsBodyLimit)",
        "        var limit = BiteBroken(\"limit-ignored\") ? answer.Counted.Count : EventsBodyLimit;\n"
        "        var rest = answer.Counted.Count - limit;\n"
        "        return answer.Word + \" \" + string.Join(' ', answer.Counted.Take(limit)", {"⑲"}),
    "other-card-counted": (
        STATUS, "\"SELECT id, actor_role FROM improve_events WHERE backlog_id IS NULL \"",
        "\"SELECT id, actor_role FROM improve_events WHERE (backlog_id IS NULL OR \"\n"
        "                         + (BiteBroken(\"other-card-counted\") ? \"1\" : \"0\") + \") \"", {"⑳"}),
    "note-refs-unchecked": (
        STATUS, "        if (PyText.Strip(note).Length > 0)\n            RefsCheck.WarnDangling(",
        "        if (PyText.Strip(note).Length > 0 && !BiteBroken(\"note-refs-unchecked\"))\n"
        "            RefsCheck.WarnDangling(", {"㉑"}),
}
# Поломка клиента: правится копия backlog.py, служба — настоящая
CLIENT_BREAKS = {
    "events-any-value": (
        "    pt.add_argument(\"--events\", default=None, choices=[\"yes\", \"none\"],\n",
        "    pt.add_argument(\"--events\", default=None,  # нарочная поломка: значение не сверяется перечнем\n", {"⑬"}),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

CASE_NAMES = {
    "①": "done без --events — отказ, код 1, база та же, строка «добавь к своей команде …»",
    "②": "failed без --events — отказ, код 1, база та же, та же строка",
    "③": "dropped без --events — проходит, ответа не спрашивает",
    "④": "done --events none — проходит; событие events_answer «none»; строка подтверждения; show его показывает",
    "⑤": "done --events yes без единого события — отказ, код 1, база та же",
    "⑥": "событие improve.py add --card N, done --events yes — проходит; номер события в теле ответа",
    "⑦": "done --events none при привязанном событии — отказ, код 1, база та же, номер события в тексте",
    "⑧": "accept ролью BETA, затем done — accepted «claimed: no»; «принято: BETA», без предупреждения",
    "⑨": "done без accepted — предупреждение и готовая команда accept; код 0, состояние done",
    "⑩": "accept хозяином карточки — отказ, код 1, база та же",
    "⑪": "accepted только от хозяина → done — предупреждение есть, «принято» не названо",
    "⑫": "база без таблиц событий, done --events yes — проходит, тело «yes», строка «сверить нечем»",
    "⑬": "--events maybe — отказ разбора ключей, код 2, служба не звалась",
    "⑭": "событие роли без номера карточки после её claim — yes проходит, номер события в теле",
    "⑮": "событие роли без номера карточки только до её claim — yes отказ; без claim и раньше заведения — yes отказ",
    "⑯": "роль не брала карточку: её событие после заведения — yes проходит; событие чужой роли — yes отказ",
    "⑰": "frozen без --events — проходит, ответа не спрашивает",
    "⑱": "accept бравшей роли — «claimed: yes» и подсказка; не бравшей — «claimed: no», подсказки нет",
    "⑲": "предел тела ответа: 20 засчитанных — тело без «+»; 21 — «yes <первые 20> +1»",
    "⑳": "три отсеянных события (до claim · чужой роли · с номером другой карточки) рядом с одним годным — в теле только он",
    "㉑": "dropped с заметкой «заменено: #5» — проходит; в потоке ошибок сказано о неразрешимой ссылке",
    "㉒": "dropped с заметкой «заменено: карточка #5» — проходит, предупреждения о ссылке нет",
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
    """Конец вывода программы для подробности провала."""
    text = (r.err.strip() or r.out.strip()).replace("\n", " ⏎ ")
    return f" · вывод: {plain(text[-240:])}" if text else ""


def run_py(script: Path, args, *, env: dict, cwd: Path, timeout: int = 120) -> Ran:
    cmd = [sys.executable, str(script), *map(str, args)]
    r = subprocess.run(cmd, env=env, cwd=str(cwd),  # env: caller — среду собирает приёмка (case_env): контур — каталог случая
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


def write_rows(db: Path, sql: str, *params) -> int:
    con = sqlite3.connect(str(db))
    try:
        cur = con.execute(sql, params)
        con.commit()
        return cur.lastrowid
    finally:
        con.close()


def fingerprint(db: Path) -> str:
    """Отпечаток СОДЕРЖИМОГО базы (схема и строки всех таблиц), а не байтов файла."""
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return hashlib.sha256("\n".join(con.iterdump()).encode("utf-8")).hexdigest()
    finally:
        con.close()


def has_table(db: Path, name: str) -> bool:
    return bool(read_rows(db, "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", name))


# ═══ ПОСАДКА В БАЗУ СЛУЧАЯ ═══════════════════════════════════════════════════════════════════════════════════
def new_card(db: Path, title: str = "карточка пробы") -> int:
    """Карточка хозяина ALPHA с критерием, заведённая в час CREATED."""
    return write_rows(db, "INSERT INTO backlog (role, title, body_md, done_when, created_by, created_at, updated_at) "
                          "VALUES (?, ?, 'тело пробы', 'критерий пробы', ?, ?, ?)", OWNER, title, OWNER, CREATED, CREATED)


def seat_claim(db: Path, card: int, role: str, at: str) -> None:
    write_rows(db, "INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, body_md) "
                   "VALUES (?, ?, ?, 'claim', 'до часа пробы UTC · проба')", card, at, role)


def seat_event(db: Path, role: str, at: str, card: int | None = None) -> int:
    """Событие контура (таблица improve_events) с названным часом; card — номер карточки или None."""
    return write_rows(db, "INSERT INTO improve_events (at, actor_role, kind, source, class_key, body_md, backlog_id) "
                          "VALUES (?, ?, 'failure', 'role', 'role:close-answer:probe', 'событие пробы', ?)",
                      at, role, card)


def seat_accepted(db: Path, card: int, role: str) -> None:
    write_rows(db, "INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, body_md) "
                   "VALUES (?, datetime('now'), ?, 'accepted', 'claimed: no')", card, role)


def status_of(db: Path, card: int) -> str:
    rows = read_rows(db, "SELECT status FROM backlog WHERE id = ?", card)
    return rows[0][0] if rows else "<нет карточки>"


def card_events(db: Path, card: int, kind: str) -> list:
    return [r[0] for r in read_rows(db, "SELECT body_md FROM backlog_events WHERE backlog_id = ? AND event_type = ? "
                                        "ORDER BY id", card, kind)]


# ═══ СТЕНД И ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════
class Stand:
    """Общее для всех прогонов: две базы и подставное тело."""

    def __init__(self, root: Path, real_exe: Path | None, real_why: str):
        self.root = root
        self.real_exe = real_exe
        self.real_why = real_why
        self.body = root / "body"
        self.body.write_text(FAKE_BODY, encoding="utf-8")
        self.pre_db = root / "base" / "pre-step.db"
        self.full_db = root / "base" / "full.db"

    def build_bases(self) -> None:
        """База «файл схемы + шаги STEPS до шага этапа 1» (без таблиц событий, случай ⑫) и база «все шаги STEPS»
        (остальные случаи): копия первой, на которой шаги пакета от шага этапа 1 и дальше применены по порядку."""
        schemas = sorted(SCHEMA_DIR.glob("mezosync_v*.sql"),
                         key=lambda p: int("".join(ch for ch in p.stem.split("_v")[-1] if ch.isdigit()) or 0))
        if not schemas:
            raise Refused(f"в {SCHEMA_DIR} нет ни одного mezosync_v*.sql — базу строить не из чего")
        steps = load_steps()
        if STEP not in steps:
            raise Refused(f"шага {STEP} нет в STEPS scripts/schema_step_order.py — порядок шагов отстал от шага")
        at = steps.index(STEP)
        self.pre_db.parent.mkdir()
        con = sqlite3.connect(str(self.pre_db))
        con.executescript(schemas[-1].read_text(encoding="utf-8"))
        con.commit()
        con.close()
        env = case_env(self.root / "base-env", container=None)
        for n, step in enumerate(steps):
            if n == at:
                shutil.copyfile(self.pre_db, self.full_db)
            target = self.full_db if n >= at else self.pre_db
            r = run_py(SCRIPTS / "migrations" / f"{step}.py", ["--db", target], env=env, cwd=self.root)
            if r.code != 0:
                last = ((r.err or r.out).strip().splitlines() or ["—"])[-1]
                raise Refused(f"шаг {step} пакета на своей базе ответил кодом {r.code}: {plain(last)[:200]}")
        if not has_table(self.full_db, "improve_events") or has_table(self.pre_db, "improve_events"):
            raise Refused("базы не разошлись по таблицам событий: improve_events обязана быть только в полной базе")


def load_steps() -> list:
    import importlib.util
    spec = importlib.util.spec_from_file_location("schema_step_order_for_close_answer", SCRIPTS / "schema_step_order.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.STEPS)


def copy_scripts(dest: Path, broken: dict) -> Path:
    shutil.copytree(SCRIPTS, dest, ignore=shutil.ignore_patterns("__pycache__", "wall-origin.txt*"))
    for rel, text in broken.items():
        (dest / rel).write_text(text, encoding="utf-8", newline="\n")
    return dest


class Run:
    """Один прогон: чистый, контрольный или с одной поломкой. Копии scripts делаются по требованию."""

    def __init__(self, stand: Stand, label: str, broken: dict, exe: Path | None, *, exe_is_broken: bool = False,
                 switch: str | None = None):
        self.stand = stand
        self.root = stand.root / "runs" / label
        self.root.mkdir(parents=True)
        self.broken = broken
        self.exe = exe
        self.exe_is_broken = exe_is_broken
        self.switch = switch
        self._dirs: dict = {}
        self._n = 0

    def scripts(self, kind: str) -> Path:
        """real — настоящая служба (или копия с поломками); fake — подставная."""
        if kind in self._dirs:
            return self._dirs[kind]
        d = copy_scripts(self.root / f"scripts-{kind}", self.broken)
        if kind == "fake":
            mezo_wall.write_origin(d, sys.executable)
        elif self.exe_is_broken:
            mezo_stand.point_client_to(d, self.exe)
        else:
            mezo_wall.write_origin(d, self.exe)
        self._dirs[kind] = d
        return d

    def base(self, tag: str, *, events_tables: bool = True) -> tuple[Path, Path]:
        """Каталог случая и база программы в нём (копия полной базы или базы без таблиц событий)."""
        self._n += 1
        where = self.root / f"{self._n:02d}-{tag}"
        (where / "copy").mkdir(parents=True)
        db = where / "copy" / "mezosync.db"
        shutil.copyfile(self.stand.full_db if events_tables else self.stand.pre_db, db)
        shutil.copyfile(self.stand.body, where / "body")
        return where, db

    def env(self, where: Path, **extra) -> dict:
        switch = {SWITCH_ENV: self.switch} if self.switch else {}
        return case_env(where, container=where, **switch, **extra)

    def backlog(self, where: Path, db: Path, *args, kind: str = "real", **extra_env) -> Ran:
        return run_py(self.scripts(kind) / CLIENT, ["--db", db, *args], env=self.env(where, **extra_env), cwd=where)

    def improve(self, where: Path, db: Path, *args) -> Ran:
        return run_py(self.scripts("real") / "improve.py", ["--db", db, *args], env=self.env(where), cwd=where)


def status(run: Run, where: Path, db: Path, card: int, new_status: str, *more, actor: str = OWNER) -> Ran:
    return run.backlog(where, db, "status", card, new_status, "--actor", actor, *more)


def unchanged(db: Path, before: str) -> bool:
    return fingerprint(db) == before


def said(flag: bool) -> str:
    return "есть" if flag else "НЕТ"


# ═══ СЛУЧАИ: каждый → (True / False, подробность) ═══════════════════════════════════════════════════════════
def case_no_key(run: Run, new_status: str, note: str) -> tuple:
    where, db = run.base(f"{new_status}-no-key")
    card = new_card(db)
    before = fingerprint(db)
    r = status(run, where, db, card, new_status, "--note", note)
    same = unchanged(db, before)
    ok = r.code == 1 and same and NO_KEY_LINE in r.err
    return ok, (f"код {r.code}, база {'та же' if same else 'ИЗМЕНИЛАСЬ'}, строка «{NO_KEY_LINE}» {said(NO_KEY_LINE in r.err)}"
                + ("" if ok else tail(r)))


def case_1(run: Run) -> tuple:
    return case_no_key(run, "done", "сделано")


def case_2(run: Run) -> tuple:
    return case_no_key(run, "failed", "пробовали так; встало на том")


def case_passes_without_key(run: Run, new_status: str, note: str) -> tuple:
    where, db = run.base(f"{new_status}-no-key")
    card = new_card(db)
    r = status(run, where, db, card, new_status, "--note", note)
    now, answers = status_of(db, card), card_events(db, card, "events_answer")
    ok = r.code == 0 and now == new_status and not answers
    return ok, f"код {r.code}, состояние {now}, событий events_answer {len(answers)}" + ("" if ok else tail(r))


def case_3(run: Run) -> tuple:
    return case_passes_without_key(run, "dropped", "предмет отпал, причина пробы")


def case_17(run: Run) -> tuple:
    return case_passes_without_key(run, "frozen", "условие разморозки: событие пробы")


def case_4(run: Run) -> tuple:
    where, db = run.base("done-none")
    card = new_card(db)
    r = status(run, where, db, card, "done", "--events", "none", "--note", "сделано")
    answers = card_events(db, card, "events_answer")
    line = "события по карточке: не было" in r.out
    shown = run.backlog(where, db, "show", card)
    in_show = "events_answer" in shown.out
    ok = r.code == 0 and status_of(db, card) == "done" and answers == ["none"] and line and in_show
    return ok, (f"код {r.code}, состояние {status_of(db, card)}, тела ответа {answers}, строка подтверждения "
                f"{said(line)}, в show {said(in_show)}" + ("" if ok else tail(r)))


def refused_yes(run: Run, where: Path, db: Path, card: int, words: str) -> tuple:
    """yes обязан получить отказ: код 1, база та же, words — в тексте отказа."""
    before = fingerprint(db)
    r = status(run, where, db, card, "done", "--events", "yes", "--note", "сделано")
    same = unchanged(db, before)
    ok = r.code == 1 and same and words in r.err
    return ok, (f"код {r.code}, база {'та же' if same else 'ИЗМЕНИЛАСЬ'}, «{words}» {said(words in r.err)}"
                + ("" if ok else tail(r)))


def passed_yes(run: Run, where: Path, db: Path, card: int, body: str) -> tuple:
    """yes обязан пройти, а тело ответа — быть ровно body."""
    r = status(run, where, db, card, "done", "--events", "yes", "--note", "сделано")
    answers = card_events(db, card, "events_answer")
    ok = r.code == 0 and status_of(db, card) == "done" and answers == [body]
    return ok, f"код {r.code}, тела ответа {answers}, ждали [{body!r}]" + ("" if ok else tail(r))


def case_5(run: Run) -> tuple:
    where, db = run.base("yes-no-events")
    card = new_card(db)
    return refused_yes(run, where, db, card, "записанных событий нет")


def case_6(run: Run) -> tuple:
    where, db = run.base("yes-bound")
    card = new_card(db)
    added = run.improve(where, db, "add", "--actor", OWNER, "--kind", "failure", "--class", "role:close-answer:bound",
                        "--text", "сбой по ходу работы над карточкой", "--card", card)
    bound = [r[0] for r in read_rows(db, "SELECT id FROM improve_events WHERE backlog_id = ?", card)]
    if added.code != 0 or len(bound) != 1:
        return False, f"improve.py add --card: код {added.code}, событий с номером карточки {len(bound)}" + tail(added)
    ok, detail = passed_yes(run, where, db, card, f"yes {bound[0]}")
    return ok, f"событие #{bound[0]} записано improve.py · {detail}"


def case_7(run: Run) -> tuple:
    where, db = run.base("none-bound")
    card = new_card(db)
    event = seat_event(db, OWNER, AFTER_CLAIM, card)
    before = fingerprint(db)
    r = status(run, where, db, card, "done", "--events", "none", "--note", "сделано")
    same = unchanged(db, before)
    named, line = f"#{event}" in r.err, REPLACE_LINE in r.err
    ok = r.code == 1 and same and named and line
    return ok, (f"код {r.code}, база {'та же' if same else 'ИЗМЕНИЛАСЬ'}, номер события #{event} {said(named)}, "
                f"«{REPLACE_LINE}» {said(line)}" + ("" if ok else tail(r)))


def case_8(run: Run) -> tuple:
    where, db = run.base("accept-then-done")
    card = new_card(db)
    a = run.backlog(where, db, "accept", card, "--actor", OTHER, "--note", "проверила пробу")
    r = status(run, where, db, card, "done", "--events", "none", "--note", "сделано")
    accepted = card_events(db, card, "accepted")
    named = f"принято: {OTHER}" in r.out
    warned = NO_ACCEPT_WARNING in r.out
    ok = (a.code == 0 and r.code == 0 and len(accepted) == 1 and accepted[0].startswith("claimed: no")
          and named and not warned)
    return ok, (f"accept: код {a.code}, событий accepted {len(accepted)} {[x.splitlines()[0] for x in accepted]} · "
                f"done: код {r.code}, «принято: {OTHER}» {said(named)}, предупреждение {'ЕСТЬ' if warned else 'нет'}"
                + ("" if ok else tail(a) + tail(r)))


def case_9(run: Run) -> tuple:
    where, db = run.base("done-no-accept")
    card = new_card(db)
    r = status(run, where, db, card, "done", "--events", "none", "--note", "сделано")
    warned = NO_ACCEPT_WARNING in r.out
    command = f"backlog.py accept {card} --actor <ПРИЁМЩИК>" in r.out
    ok = r.code == 0 and status_of(db, card) == "done" and warned and command
    return ok, (f"код {r.code}, состояние {status_of(db, card)}, предупреждение {said(warned)}, готовая команда "
                f"{said(command)}" + ("" if ok else tail(r)))


def case_10(run: Run) -> tuple:
    where, db = run.base("owner-accept")
    card = new_card(db)
    before = fingerprint(db)
    r = run.backlog(where, db, "accept", card, "--actor", OWNER.lower(), "--note", "приму сама")
    same = unchanged(db, before)
    words = "принять свою карточку нельзя" in r.err
    ok = r.code == 1 and same and words
    return ok, (f"код {r.code}, база {'та же' if same else 'ИЗМЕНИЛАСЬ'}, «принять свою карточку нельзя» {said(words)}"
                + ("" if ok else tail(r)))


def case_11(run: Run) -> tuple:
    where, db = run.base("owner-accepted-row")
    card = new_card(db)
    seat_accepted(db, card, OWNER)
    r = status(run, where, db, card, "done", "--events", "none", "--note", "сделано")
    warned = NO_ACCEPT_WARNING in r.out
    named = f"принято: {OWNER}" in r.out
    ok = r.code == 0 and warned and not named
    return ok, (f"код {r.code}, предупреждение {said(warned)}, «принято: {OWNER}» {'НАЗВАНО' if named else 'не названо'}"
                + ("" if ok else tail(r)))


def case_12(run: Run) -> tuple:
    where, db = run.base("no-event-tables", events_tables=False)
    if has_table(db, "improve_events"):
        return False, "в базе «без таблиц событий» таблица improve_events есть — случай не поставлен"
    card = new_card(db)
    r = status(run, where, db, card, "done", "--events", "yes", "--note", "сделано")
    answers = card_events(db, card, "events_answer")
    line = "сверить нечем" in r.out
    ok = r.code == 0 and status_of(db, card) == "done" and answers == ["yes"] and line
    return ok, f"код {r.code}, тела ответа {answers}, «сверить нечем» {said(line)}" + ("" if ok else tail(r))


def case_13(run: Run) -> tuple:
    where, db = run.base("events-maybe")
    card = new_card(db)
    log = where / "fake-log.jsonl"
    before = fingerprint(db)
    r = run.backlog(where, db, "status", card, "done", "--actor", OWNER, "--events", "maybe", "--note", "сделано",
                    kind="fake", CLOSE_FAKE_LOG=log)
    calls = len(log.read_text(encoding="utf-8").splitlines()) if log.is_file() else 0
    words = "invalid choice" in r.err and "--events" in r.err
    same = unchanged(db, before)
    ok = r.code == 2 and words and calls == 0 and same
    return ok, (f"код {r.code}, отказ разбора ключей {said(words)}, вызовов службы {calls}, база "
                f"{'та же' if same else 'ИЗМЕНИЛАСЬ'}" + ("" if ok else tail(r)))


def case_14(run: Run) -> tuple:
    where, db = run.base("yes-after-claim")
    card = new_card(db)
    seat_claim(db, card, OWNER, CLAIMED)
    event = seat_event(db, OWNER, AFTER_CLAIM)
    ok, detail = passed_yes(run, where, db, card, f"yes {event}")
    return ok, f"взятие {CLAIMED}, событие #{event} {AFTER_CLAIM} без номера карточки · {detail}"


def case_15(run: Run) -> tuple:
    where, db = run.base("yes-before-claim")
    card = new_card(db)
    seat_claim(db, card, OWNER, CLAIMED)
    event = seat_event(db, OWNER, BEFORE_CLAIM)
    ok1, detail1 = refused_yes(run, where, db, card, "записанных событий нет")
    # Вторая ветка той же границы: роль карточку не брала ⇒ отсчёт идёт от заведения карточки; событие раньше него
    # засчитываться не должно. Без этой части снятая граница ветки «без claim» прошла бы все случаи (⑯ ждёт событие
    # ПОСЛЕ заведения — оно засчитывается и без границы).
    where2, db2 = run.base("yes-before-created")
    card2 = new_card(db2)
    early = seat_event(db2, OWNER, BEFORE_CREATED)
    ok2, detail2 = refused_yes(run, where2, db2, card2, "записанных событий нет")
    return ok1 and ok2, (f"заведение {CREATED}, событие #{event} {BEFORE_CLAIM}, взятие {CLAIMED} · {detail1} · "
                         f"без взятия: событие #{early} {BEFORE_CREATED} раньше заведения · {detail2}")


def case_16(run: Run) -> tuple:
    where, db = run.base("yes-never-claimed")
    card = new_card(db)
    event = seat_event(db, OWNER, BEFORE_CLAIM)
    ok1, detail1 = passed_yes(run, where, db, card, f"yes {event}")
    where2, db2 = run.base("yes-foreign-event")
    card2 = new_card(db2)
    foreign = seat_event(db2, THIRD, AFTER_CLAIM)
    ok2, detail2 = refused_yes(run, where2, db2, card2, "записанных событий нет")
    return ok1 and ok2, (f"своё событие #{event} после заведения: {detail1} · событие #{foreign} роли {THIRD}: "
                         f"{detail2}")


def case_18(run: Run) -> tuple:
    where, db = run.base("accept-by-claimer")
    card = new_card(db)
    seat_claim(db, card, OTHER, CLAIMED)
    r1 = run.backlog(where, db, "accept", card, "--actor", OTHER, "--note", "проверила пробу")
    r2 = run.backlog(where, db, "accept", card, "--actor", THIRD, "--note", "проверил пробу")
    bodies = card_events(db, card, "accepted")
    heads = [b.splitlines()[0] if b else "" for b in bodies]
    hint1, hint2 = CLAIMER_HINT in r1.out, CLAIMER_HINT in r2.out
    ok = (r1.code == 0 and r2.code == 0 and heads == ["claimed: yes", "claimed: no"] and hint1 and not hint2
          and all(b.endswith("пробу") for b in bodies))
    return ok, (f"accept {OTHER} (брала): код {r1.code}, подсказка {said(hint1)} · accept {THIRD}: код {r2.code}, "
                f"подсказка {'ЕСТЬ' if hint2 else 'нет'} · первые строки тел {heads}"
                + ("" if ok else tail(r1) + tail(r2)))


def case_19(run: Run) -> tuple:
    notes, ok = [], True
    for n in (BODY_LIMIT, BODY_LIMIT + 1):
        where, db = run.base(f"yes-{n}-events")
        card = new_card(db)
        events = [seat_event(db, OWNER, AFTER_CLAIM, card) for _ in range(n)]
        rest = n - BODY_LIMIT
        body = "yes " + " ".join(map(str, events[:BODY_LIMIT])) + (f" +{rest}" if rest > 0 else "")
        r = status(run, where, db, card, "done", "--events", "yes", "--note", "сделано")
        answers = card_events(db, card, "events_answer")
        good = r.code == 0 and answers == [body]
        ok &= good
        got = answers[0].split() if answers else []
        notes.append(f"событий {n}: код {r.code}, номеров в теле {sum(1 for w in got[1:] if w.isdigit())}, хвост "
                     f"«{got[-1] if len(got) > 1 else '—'}», ждали {'«+' + str(rest) + '»' if rest > 0 else 'без «+»'}"
                     + ("" if good else tail(r)))
    return ok, " · ".join(notes)


def case_20(run: Run) -> tuple:
    where, db = run.base("yes-filtered")
    card = new_card(db)
    other_card = new_card(db, "другая карточка пробы")
    seat_claim(db, card, OWNER, CLAIMED)
    before_claim = seat_event(db, OWNER, BEFORE_CLAIM)              # до взятия — не в счёт
    foreign = seat_event(db, THIRD, AFTER_CLAIM)                    # чужой роли — не в счёт
    elsewhere = seat_event(db, OWNER, AFTER_CLAIM, other_card)      # с номером ДРУГОЙ карточки — не в счёт
    valid = seat_event(db, OWNER, AFTER_CLAIM)                      # своё, после взятия, без номера — в счёт
    ok, detail = passed_yes(run, where, db, card, f"yes {valid}")
    return ok, (f"до взятия #{before_claim} · роли {THIRD} #{foreign} · карточки {other_card} #{elsewhere} · годное "
                f"#{valid} · {detail}")


def note_refs(run: Run, tag: str, note: str) -> tuple:
    """status dropped с заметкой note; проверка ссылок пакета лежит рядом с копией scripts (последнее из мест поиска)."""
    checker = run.scripts("real") / "check-dangling-refs.py"
    if not checker.is_file():
        shutil.copyfile(HERE / "check-dangling-refs.py", checker)
    where, db = run.base(tag)
    card = new_card(db)
    r = status(run, where, db, card, "dropped", "--note", note)
    return r, r.code == 0 and status_of(db, card) == "dropped" and "НЕ ВЫПОЛНЕНА" not in r.err


def case_21(run: Run) -> tuple:
    r, passed = note_refs(run, "note-bare-ref", "заменено: #5")
    found = "заметка о состоянии: неразрешимых ссылок — 1" in r.err
    return passed and found, f"код {r.code}, предупреждение о ссылке {said(found)}" + ("" if passed and found else tail(r))


def case_22(run: Run) -> tuple:
    r, passed = note_refs(run, "note-named-ref", "заменено: карточка #5")
    found = "неразрешимых ссылок" in r.err
    ok = passed and not found
    return ok, f"код {r.code}, предупреждение о ссылке {'ЕСТЬ' if found else 'нет'}" + ("" if ok else tail(r))


@dataclass
class Part:
    case: str
    real: bool
    func: object


PARTS = [
    Part("①", True, case_1), Part("②", True, case_2), Part("③", True, case_3), Part("④", True, case_4),
    Part("⑤", True, case_5), Part("⑥", True, case_6), Part("⑦", True, case_7), Part("⑧", True, case_8),
    Part("⑨", True, case_9), Part("⑩", True, case_10), Part("⑪", True, case_11), Part("⑫", True, case_12),
    Part("⑬", False, case_13), Part("⑭", True, case_14), Part("⑮", True, case_15), Part("⑯", True, case_16),
    Part("⑰", True, case_17), Part("⑱", True, case_18), Part("⑲", True, case_19), Part("⑳", True, case_20),
    Part("㉑", True, case_21), Part("㉒", True, case_22),
]


def run_part(part: Part, run: Run) -> tuple:
    """(исход «pass» · «fail» · «skip», подробность)."""
    if part.real and run.exe is None:
        return "skip", f"НЕ ИЗМЕРЕНО — {run.stand.real_why}"
    try:
        ok, detail = part.func(run)
    except mezo_stand.BrokenServiceRefused:
        raise
    except Exception as e:  # noqa: BLE001 — сбой самого случая называется его провалом, а не трассой
        return "fail", f"сбой случая: {e.__class__.__name__}: {plain(str(e))[:200]}"
    return ("pass" if ok else "fail"), detail


def print_case(case: str, state: str, detail: str) -> None:
    mark = {"pass": "✅", "fail": "🔴", "skip": "⚪"}[state]
    print(f"{mark} {case} {CASE_NAMES[case]}")
    if state == "skip":
        print(f"   пропущен: не проверено: {plain(detail)}")
    else:
        print(f"   {plain(detail)}")


def anchored_service() -> list:
    """Правки копии исходников службы: помощник переключателя и все поломки. Образец не один — Refused."""
    edits = [SWITCH_HELPER] + [(f, anchor, repl) for f, anchor, repl, _cases in SERVICE_BREAKS.values() if f]
    texts: dict = {}
    for name, anchor, _repl in edits:
        path = SERVICE_DIR / name
        if name not in texts:
            texts[name] = path.read_bytes().decode("utf-8").replace("\r\n", "\n") if path.is_file() else ""
        n = texts[name].count(anchor)
        if n != 1:
            raise Refused(f"поломку службы вложить некуда: образец встретился в {name} {n} раз, а нужно ровно 1 — "
                          f"{anchor.strip().splitlines()[0][:90]!r}")
    return edits


def anchored_client(name: str) -> str:
    anchor, replacement, _cases = CLIENT_BREAKS[name]
    path = SCRIPTS / CLIENT
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    n = text.count(anchor)
    if n != 1:
        raise Refused(f"поломку «{name}» вложить некуда: образец встретился в {CLIENT} {n} раз, а нужно ровно 1 — "
                      f"{anchor.strip()[:90]!r}")
    return text.replace(anchor, replacement)


def find_real_service() -> tuple:
    try:
        exe = mezo_wall.locate(SCRIPTS / CLIENT)
    except mezo_wall.WallError as e:
        return None, f"настоящей службы нет: {e}"
    return Path(exe), ""


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка ответа о событиях при закрытии карточки и «принято» не автора "
                                             "(план 16, этап 2)")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES,
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: {CLIENT} (копии из {SCRIPTS}) и тело backlog-write службы ({SERVICE_DIR})")
    real_exe, real_why = find_real_service()
    print(f"   служба: {'настоящая — ' + str(real_exe) if real_exe else real_why + ' — случаи на ней НЕ ИЗМЕРЕНЫ'}")

    stand_root = mezo_stand.new("bite-card-close-answer-")
    stand = Stand(stand_root, real_exe, real_why)
    try:
        service_edits = anchored_service()
        client_texts = {name: anchored_client(name) for name in CLIENT_BREAKS}
        stand.build_bases()
    except Refused as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
        return mezo_stand.finish(2)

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
        control = Run(stand, "control", {}, broken_exe, exe_is_broken=True)
        for p in PARTS:
            if p.real:
                state, detail = run_part(p, control)
                if state != "pass":
                    control_failed.append(p.case)
                    print(f"🔴 контроль: копия с поломками без переключателя провалила {p.case} — {plain(detail)}")
        if not control_failed:
            print("   контроль: копия службы с поломками без переключателя прошла все случаи, как чистая служба")

    caught = skipped_breaks = 0
    caught_lines, skipped_break_names = [], []
    for name in names:
        service_break = name in SERVICE_BREAKS
        expected = SERVICE_BREAKS[name][3] if service_break else CLIENT_BREAKS[name][2]
        if service_break and broken_exe is None:
            skipped_breaks += 1
            skipped_break_names.append(f"поломка {name}")
            print(f"⚪ нарочная поломка «{name}»: ждали ровно {' '.join(sorted(expected))}")
            print(f"   пропущен: не проверено: НЕ ИЗМЕРЕНО — {real_why}")
            continue
        if service_break:
            run = Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
        else:
            run = Run(stand, f"break-{name}", {CLIENT: client_texts[name]}, real_exe)
        res = dict(results)
        for p in PARTS:
            if p.real or not service_break:
                res[p.case] = run_part(p, run)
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
