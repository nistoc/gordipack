#!/usr/bin/env python
# -*- coding: utf-8 -*-
# PLANTS: phoenix
"""ПРИЁМКА: проверка «формы вызова из памяти ролей» ВИДИТ поломку, а не рапортует зелёным.

Повод — проба-канарейка 2026-08-09: `role-rights.py list --role <РОЛЬ>` падала у каждой роли,
а приёмка была зелёной, потому что звала форму БЕЗ имени роли. Прибор, который ловит такое,
сам обязан быть испытан ПОЛОМКОЙ: иначе он ровно та же зелёная бумажка, только больше.

Случаи (различающий = прибор обязан ответить ИНАЧЕ, а не одинаково):
  ① контроль: неиспорченная копия — прибор молчит (зелёный)
  ② параметр роли ТЕРЯЕТСЯ по дороге в запрос → форма с --role — находка РАЗЛИЧАЮЩИЙ
     ровно дефект 09.08: без флага работает («✅»), с флагом падает. С Э4 поломка — в ТЕЛЕ
     службы (сборка копии исходников с поломкой): ответ — код 70 и строка «тело role-rights: …»;
     на месте старше Э4 (запрос строит сам скрипт) — в скрипте, ответ — трассировка
  ②-бис ВСТРЕЧНЫЙ к ②: копия проверки без ветки кода 70 — та же форма снова «✅» РАЗЛИЧАЮЩИЙ
     (на месте старше Э4 — «не проверено»: сбоя тела службы там не построить)
  ③ скрипт ИСЧЕЗ из каталога → прибор краснеет и говорит «файла нет» РАЗЛИЧАЮЩИЙ
     память копии гасится, судится ОДНА подсаженная форма (карточка #745)
  ③-бис ВСТРЕЧНЫЙ к ③: подсадки нет вовсе — исход «не проверено», а не «прошёл» РАЗЛИЧАЮЩИЙ
  ④ прибор идёт по УКАЗАННОМУ каталогу, а не по живому                РАЗЛИЧАЮЩИЙ
     без этого зелёный прогон доказывал бы исправность ОРИГИНАЛА, а не копии;
     у случая СВОЙ прогон (карточка #745), а не код возврата случая ③
  ⑤ упоминание в пояснении НЕ считается командой                      РАЗЛИЧАЮЩИЙ
     у ING в памяти лежит `.mezosync\\scripts\\x.py` — пример опасной формы, а не вызов
  ⑥ мутирующая форма НЕ запускается на живой базе (--ack не гасит ключ) РАЗЛИЧАЮЩИЙ
  ⑨ сплошная поломка: КАЖДЫЙ механизм ломается по очереди              РАЗЛИЧАЮЩИЙ
     ⚖️ с карточки #358 «СЛЕП» ставится только ДОКАЗАННО: перед приговором механизм
     зовётся напрямую тем же набором доводов на целой и сломанной копии; ответ
     не изменился ⇒ ведро «поломка на эту форму не влияет», а не обвинение прибора
  ⑨-бис ВСТРЕЧНЫЙ к третьему исходу ⑨: механизму, у которого в памяти нет
     ни одной ЗАПУСКАЕМОЙ формы, кладём запускаемую — поломка обязана
     стать видимой. Без него ведро «ломать нечего» прятало бы слепоту   РАЗЛИЧАЮЩИЙ
  ⑨-тер перемер карточки #358: механизм, НЕ читающий поле, — переименование
     флага невидимо (сокращения разборщика), прямой прогон совпадает ⇒
     ведро «не влияет», прибор НЕ обвинён                               РАЗЛИЧАЮЩИЙ
  ⑨-кватер ВСТРЕЧНЫЙ к ⑨-тер: механизм, ЧИТАЮЩИЙ поле, — та же поломка
     ответ МЕНЯЕТ, перемер этого не глушит                              РАЗЛИЧАЮЩИЙ
  ⑨-пент карточка #415: ПРИМЕНЕНИЕ перемера — вердикт выносит та же функция
     ведра, которой судит цикл ⑨; невидимая поломка → «не влияет».
     Константа True вместо перемера роняет ровно этот случай            РАЗЛИЧАЮЩИЙ
  ⑨-секст ВСТРЕЧНЫЙ к ⑨-пент: подсадной механизм, чей ответ поломка
     МЕНЯЕТ при молчащей проверке (граница ⑧) → ведро «СЛЕП».
     Константа False роняет ровно этот случай                           РАЗЛИЧАЮЩИЙ
  ⑨-септ карточка #415 ВСТРЕЧНЫЙ к ведру «форм нет»: подсаженная форма
     обязана ВЫВЕСТИ механизм из ведра; в самом ведре — независимый
     поиск командных строк, отличающий пустоту от слепоты сборщика      РАЗЛИЧАЮЩИЙ
  ⑩-септ…⑩-ундец карточка #722: признак «роли нет» различает три поломки границы
     (M1 имя без границы · M2 жадный кусок · M3 один поиск) — под каждой меняется
     ровно своя строка; «у роли X нет …» (роль есть, нет другого) — не отказ  РАЗЛИЧАЮЩИЙ
  ⑪…⑪-тер карточка #720: форма-читатель без --db дольше предела — строка
     «ВИСНЕТ», итог есть, внук формы погашен; поломки «перехват снят» и
     «гасится только ребёнок» роняют каждая свой случай                 РАЗЛИЧАЮЩИЙ
  ⑬ карточка #745 (доработка): проверка форм запускается из «домашнего» контура внутри стенда
     и НЕ исполняет ничего вне него — маяк по пути контура из памяти молчит; встречный ⑬-бис:
     поломка «идёт по пути из памяти как есть» — маяк оставляет метку    РАЗЛИЧАЮЩИЙ
  ⑬-тер карточка #803: путь НЕ вида контура, ведущий вне стенда (репозиторий другой роли, чужой рабочий
     каталог), тоже не исполняется — метки маяка нет, у формы свой исход «путь ведёт вне стенда, не
     исполнялось»; встречный ⑬-кватер: поломка «исполнять как названо» — маяк оставляет метку, а маяк
     случая ⑬ под той же поломкой молчит                                РАЗЛИЧАЮЩИЙ
     С этой карточки маяк случая ⑬ держат ДВА барьера: перевод путей контура в копию стенда и проверка
     места. ⑬-бис выключает оба — маяк оставляет метку; ⑬-квинт выключает один перевод путей — маяк
     молчит, а исход формы меняется с «файла нет» на «путь ведёт вне стенда»  РАЗЛИЧАЮЩИЙ
  ⑯ карточка #803: полный прогон по памяти БЕЗ подмены путей (память испытуемой базы как есть плюс три
     подсаженные формы) — всё исполненное лежит в стендах: перечень --list-executed и метка маяка;
     встречный ⑯-бис: поломка «исполнять как названо» видна и по метке, и по перечню  РАЗЛИЧАЮЩИЙ
  ⑯-тер карточка #803: долгая по природе сверяется по --help из КОПИИ корня шаблона; встречный
     ⑯-кватер: поломка «корень шаблона — настоящий» — метка в самом корне           РАЗЛИЧАЮЩИЙ
  ⑭ Э4: у стенда нет адреса службы — форма тонкого клиента (код 69, «служба не найдена»)
     — находка «СЛУЖБА НЕ НАЙДЕНА», а не «✅ отвечает»                    РАЗЛИЧАЮЩИЙ
  ⑭-бис ВСТРЕЧНЫЙ к ⑭: копия проверки без ветки кода 69 — та же форма снова «✅» РАЗЛИЧАЮЩИЙ
  ⑮ сбой тела службы судит один код 70 (находка приёмки 05.12.2026): строка «тело <имя>: …» с начала,
     приклеенная к хвосту вывода, с отступом или вовсе отсутствующая — всё сбой тела; та же строка
     при кодах 0, 1, 2 и 64 — не сбой тела                              РАЗЛИЧАЮЩИЙ
  ⑮-бис ВСТРЕЧНЫЙ к ⑮: копия проверки с прежним признаком (строка с начала) — три вида вывода
     из четырёх снова «не сбой тела»                                    РАЗЛИЧАЮЩИЙ

СЛУЖБА (Э4). Каталог скриптов каждого стенда получает адрес службы ИСПЫТУЕМОГО места (wall-origin.txt,
написанный для каталога стенда), иначе тонкие клиенты в стенде отвечали бы только кодом 69. Службы у
испытуемого места нет — приёмка отказывает мерить («НЕ ЗАПУСТИЛАСЬ», код 2) и называет команду сборки.

⛔ Живого контура не касается: работает на копии каталога скриптов и копии базы.
"""
import importlib.util
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_target  # noqa: E402 — какую копию испытываем, решается ОДНИМ местом
import mezo_paths  # пути машины выводятся, не впечатаны (#153)
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале

TOOL = Path(__file__).resolve().parent / "guard-launcher-forms.py"
LIVE_SCRIPTS = mezo_target.scripts_root()
LIVE_DB = mezo_paths.live_db()
CASES = DIFFER = FAILED = 0
SKIPPED: list[tuple[str, str]] = []

# Карточка #686, случаи ⑩: роль чужого контура (имени Atlas нет) и порча копии проверки форм.
FOREIGN_ROLE = "RX-A"
# «вернуть литерал»: подставные имена ролей снова литералы контура Atlas
LITERAL_PATCHES = [
    ('"--role": [ctx["role"]]', '"--role": ["PROTO"]'),
    ('"--to": [ctx["to"]], "--cc": [ctx["cc"]]', '"--to": ["CORE"], "--cc": ["COORD"]'),
    ('"--actor": [ctx["role"]]', '"--actor": ["PROTO"]'),
]
# «отказ засчитан»: признак «роли нет» выключен — отказ снова уходит в «отвечает»
ABSENT_BRANCH_PATCH = ("        elif refused and (line := role_absent(",
                       "        elif False and (line := role_absent(")
# Случаи ⑩-кватер…⑩-секст (возврат OPSSRE, записка #5935): граница признака «роли нет».
# Шапка отчёта, которую прежний признак засчитывал отказом: имя CORE стоит ДО слова «роль», а «--role» — флаг.
ROLE_HEADER_LINE = ("📋 guard-printed-forms.py --role CORE --full; роль взята: флаг --role) · "
                    "НЕ запускались (нет argparse): 3")
# Настоящие отказы — текстами самих скриптов пакета (read-messages · read-phoenix · rebirth-mark · role-rights)
ROLE_REFUSALS = ("ERR: роли PROTO нет среди читателей (есть: RX-A).",
                 "ERR: сохранённой памяти роли PROTO в базе нет. Есть: RX-A",
                 "⛔ роли PROTO нет в реестре — отметку ставить некому (регистр ВЕРХНИЙ)",
                 "роли PROTO в таблице ролей нет — пометку ставить некому.",
                 "role PROTO not found")
# поломка ⑩-квинт: имя снова ищется по всей строке
WHOLE_LINE_PATCH = ("                 if any(named(m.group(0)) for m in ROLE_ABSENT.finditer(line))), None)",
                    "                 if ROLE_ABSENT.search(line) and any(n in line for n in names)), None)")
# поломка ⑩-секст: флаг «--role» снова считается словом «роль»
FLAG_WORD_PATCH = ('ROLE_ABSENT = re.compile(r"(?<![-\\w])(?<!\\bу )(рол[ьиейю]|role)',
                   'ROLE_ABSENT = re.compile(r"(?<!\\bу )(рол[ьиейю]|role)')
# Случаи ⑩-септ…⑩-ундец (карточка #722, приёмка OPSSRE, записка #5948): три поломки границы, которых
# ⑩-кватер не различал, — у каждой своя строка, и под своей поломкой меняется РОВНО она.
BOUNDARY_LINES = (
    ("M1", "роли CORE-B нет", False),                                           # приставка — не та роль
    ("M2", "роль взята: флаг) · НЕ запускались (нет argparse): CORE не найден", False),  # лень: до первого «нет»
    ("M3", "роль взята: (нет argparse) · роли CORE нет", True),                 # второй кусок строки
)
BOUNDARY_PATCHES = {
    "M1": ('return any(re.search(rf"(?<![\\w-]){re.escape(n)}(?![\\w-])", span) for n in names if n)',
           'return any(n in span for n in names if n)'),
    "M2": (".{0,60}?\\b(нет", ".{0,60}\\b(нет"),
    "M3": ("if any(named(m.group(0)) for m in ROLE_ABSENT.finditer(line))), None)",
           "if ROLE_ABSENT.search(line) and named(ROLE_ABSENT.search(line).group(0))), None)"),
}
# Класс «у роли X нет …» — роль ЕСТЬ, нет другого: тексты самих скриптов пакета (read-phoenix ·
# memory-records · memory-archive · signal-templates · role-rights), имя подставлено.
OWNER_LINES = ("   у роли PROTO открытых карточек нет (проверено запросом, а не молчанием сохранённой памяти)",
               "⛔ У роли PROTO нет раздела «state»",
               "⚪ у роли PROTO записей нет. Разобрать раздел: --section <раздел> --разобрать",
               "⛔ НЕЧЕГО СИГНАЛИТЬ: у роли PROTO нет ни одной записки в ленте.",
               "⚠️ У РОЛИ PROTO НЕТ НИ ОДНОГО ПРАВА — и общих (ALL) тоже нет.")
OWNER_PATCH = ("(?<![-\\w])(?<!\\bу )(рол", "(?<![-\\w])(рол")
# Случаи ⑪ (карточка #720): форма-читатель без --db, идущая дольше предела. Первый запуск получает
# отказ разборщика «--db», повторный — без --db — спит дольше предела и оставляет внука.
SLOW_PROBE = ('import argparse, subprocess, sys, time\n'
              'from pathlib import Path\n'
              'ap = argparse.ArgumentParser(description="проба приёмки: читатель без --db, дольше предела")\n'
              'ap.add_argument("--limit")\n'
              'ap.parse_args()\n'
              'child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(40)"],\n'
              '                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n'
              'Path(__file__).with_name("slow-probe.pid").write_text(str(child.pid))\n'
              'time.sleep(40)\n')
SLOW_LIMIT = "4"
# поломка ⑪-бис: повторный запуск снова без перехвата предела (дефект карточки #720 дословно)
UNCAUGHT_PATCH = ('argv = [x for x in argv if x not in ("--db", str(db_copy))]\n'
                  '                r = run_bounded(argv, a.form_timeout, form_env)',
                  'argv = [x for x in argv if x not in ("--db", str(db_copy))]\n'
                  '                r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", '
                  'timeout=a.form_timeout, env=form_env)')
# поломка ⑪-тер: гасится только прямой ребёнок, как у subprocess.run
NO_TREE_PATCHES = [('subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)', 'pass'),
                   ('os.killpg(proc.pid, signal.SIGKILL)', 'pass')]
# Случаи ⑫ (карточка #721): форма из клона шаблона, пишущая РЯДОМ С СОБОЙ, — как gen-schema.py,
# чей вывод <свой каталог>/../../schema. В памяти — относительный путь «vnext/tools/», он ведёт
# в корень шаблона. Корень здесь подставной (в стенде приёмки), настоящий клон не трогается вовсе.
WRITE_NEAR_PROBE = ('import sys\n'
                    'from pathlib import Path\n'
                    'out = Path(__file__).resolve().parent.parent.parent / "schema" / "probe.sql"\n'
                    'out.parent.mkdir(exist_ok=True)\n'
                    'out.write_text("-- " + " ".join(sys.argv[1:]) + "\\n", encoding="utf-8")\n'
                    'print("схема пробы записана:", out)\n')
# поломка ⑫-бис: корень шаблона снова настоящий — форма идёт из клона, а не из копии в стенде
REAL_ROOT_PATCH = ("        exe, form_env = in_stand(exe, work)\n", "        form_env = None\n")
# Случай ⑬ (карточка #745, доработка): маяк — подставной инструмент вне стенда; при запуске пишет метку
# рядом с собой (имя метки своё на каждый запуск). Метка есть ⇒ проверка форм исполнила его по пути из памяти.
BEACON = ('import sys, time\n'
          'from pathlib import Path\n'
          'Path(__file__).with_name(f"beacon-{time.time_ns()}.mark").write_text("запущен", encoding="utf-8")\n'
          'print("маяк: запущен")\n')
# поломка ⑬-бис: проверка идёт по пути из памяти как есть (ветка «указанный ≠ домашний» выключена).
# С карточки #803 в ⑬-бис вместе с ней выключается проверка места (RUN_AS_NAMED_PATCH): барьеров стало два.
# Одна, без второй, — поломка ⑬-квинт
FOLLOW_PATH_PATCH = ("    if root.resolve() != HOME_SCRIPTS.resolve():", "    if False:")
# Случаи ⑬-тер и ⑯ (карточка #803): маяк вне стенда по пути НЕ вида контура — как репозиторий другой роли или
# чужой рабочий каталог. Такой путь в копию стенда не переводится; до карточки программа исполнялась как названо.
# поломка ⑬-кватер и ⑯-бис: проверка места выключена — программа снова исполняется по пути из памяти
RUN_AS_NAMED_PATCH = ("        if place is None:\n", "        if False:\n")
OUTSIDE_WORDS = "путь ведёт вне стенда, не исполнялось"
# Случаи ⑯-тер и ⑯-кватер: подставная долгая по природе — файл с именем из LONG_BY_NATURE проверки форм, она
# сверяется по --help. При запуске пишет метку рядом с собой: метка в подставном корне шаблона ⇒ --help шёл
# в самом корне, а не в его копии.
LONG_PROBE = ('import sys, time\n'
              'from pathlib import Path\n'
              'Path(__file__).with_name(f"long-{time.time_ns()}.mark").write_text(" ".join(sys.argv[1:]), '
              'encoding="utf-8")\n'
              'print("подставная долгая: запущена с", sys.argv[1:])\n')
# Случай ② (Э4, карточка 806): поломка живёт в ТЕЛЕ службы, куда переехал запрос role-rights. Из запроса выпадает
# условие с параметром роли, а сам параметр по-прежнему едет в запрос: привязать его некуда, SQLite отказывает
# (номер параметра вне диапазона), и тело падает внутренним сбоем — строка «тело role-rights: …» и код 70.
# Без роли параметров нет, и форма без флага работает. ⚠️ Убрать из запроса сами параметры мало: недостающий
# параметр SQLite связывает как NULL — сбоя нет, строки просто не находятся, и падения не было бы вовсе.
BODY_FILE = "RoleRightsBody.cs"
BODY_BREAK = ("            sql += \" WHERE role IN (?, 'ALL')\";\n",
              "            // поломка приёмки: условие с параметром роли потеряно по дороге в запрос\n")
# ② на испытуемом месте ДО переноса тела в службу (role-rights.py ещё сам строит запрос): параметры собираются
# и теряются в самом скрипте — дефект 09.08 дословно, ответ — трассировка
SCRIPT_BREAK = ('sql + " ORDER BY role, right_key", par', 'sql + " ORDER BY role, right_key"')
# поломки ②-бис и ⑭-бис: новая ветка приговора выключена — ответ службы снова уходит в «отвечает»
BODY_BRANCH_PATCH = ("        elif refused and (line := body_failure(",
                     "        elif False and (line := body_failure(")
NO_SERVICE_BRANCH_PATCH = ("        elif refused and (line := no_service(",
                           "        elif False and (line := no_service(")
# Случай ⑮: четыре вида вывода упавшего тела. Второй и третий — пробы приёмщика (05.12.2026): клиент успел
# напечатать часть ответа без перевода строки, и строка причины приклеилась к хвосту; строка с отступом
BODY_OUTPUTS = (("с начала строки", "тело role-rights: IndexError: 1\n"),
                ("приклеена к хвосту", "часть ответа без перевода строкитело role-rights: IndexError: 1\n"),
                ("с отступом", "   тело role-rights: IndexError: 1\n"),
                ("строки нет", "напечатано другое\n"))
# поломка ⑮-бис: прежний признак — строка, НАЧИНАЮЩАЯСЯ словом «тело »
BODY_LINE_START_PATCH = ("    found = BODY_LINE.search(out)\n",
                         "    return next((line.strip() for line in out.splitlines()\n"
                         "                 if line.startswith(\"тело \") and \": \" in line), None)\n")
# Случай ⑭: тонкие клиенты и их заведомо годные формы — первый, чей файл в испытуемом месте зовёт службу
THIN_FORMS = (("role-rights.py", "list"), ("set-rule.py", "--list"))


def pid_alive(pid):
    """Жив ли процесс — только спросить, ничего не посылая (на Windows os.kill его бы убил)."""
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259                    # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def case(title, ok, detail, differ=False):
    global CASES, DIFFER, FAILED
    CASES += 1
    DIFFER += bool(differ)
    FAILED += (not ok)
    print(f"{'✅' if ok else '🔴'} {title}")
    print(f"   {detail}")
    return ok


def case_skip(title, reason):
    SKIPPED.append((title, reason))
    print(f"⚪ {title}")
    print(f"   пропущен: не проверено: {reason}")


def seed_source(db, text, wipe=False):
    """Подкладывает СВОЮ строку в PROTO/sources — УПОР (upsert), не UPDATE.

    🩹 ДОГОН (карточка #667, приёмка пакета на пустом новом контуре): прежние места
    этого файла звали `UPDATE phoenix SET body = body || ? WHERE role='PROTO' AND
    section='sources'` — а на свежей выгрузке пакета строки PROTO/sources в phoenix
    НЕТ ВООБЩЕ (там только COORD/identity), и UPDATE молча правит НОЛЬ строк. Подсадка
    пропадала без следа, память оставалась пустой, и дальше ВСЁ опиралось на вызов
    `--only <механизм>`, который без единой формы отвечает «СУД НЕ СОСТОЯЛСЯ» (код 1,
    guard-launcher-forms.py карточка #368) — не по вине проверяемого механизма. INSERT …
    ON CONFLICT создаёт строку, если её не было, и доращивает тело, если была — на
    живом контуре (где PROTO/sources уже есть) ведёт себя как прежний UPDATE."""
    con = sqlite3.connect(db)
    if wipe:
        con.execute("UPDATE phoenix SET body=''")
    con.execute(
        "INSERT INTO phoenix (role, section, body) VALUES ('PROTO', 'sources', ?) "
        "ON CONFLICT(role, section) DO UPDATE SET body = phoenix.body || excluded.body",
        (text,))
    con.commit()
    con.close()


def refuse(text):
    """Отказ мерить: приёмке нечем мерить. Это не провал и не «принято» — код 2, стенды остаются."""
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {text}")
    print("   Это ОТКАЗ мерить, а не провал: код 2.")
    raise SystemExit(mezo_stand.finish(2))


_SERVICE = {}


def tested_service():
    """Служба испытуемого места: (модуль mezo_wall испытуемого каталога, путь к исполняемому файлу) или None.

    🩸 Э4 (карточка 806). Тонкий клиент ищет службу от СВОЕГО каталога: рядом wall-origin.txt, иначе — признак
    дерева пакета или контура выше. Копия каталога скриптов в стенде не несёт ни того, ни другого (а скопированный
    wall-origin.txt написан для чужого каталога и негоден), и каждый тонкий клиент в стенде отвечал «служба не
    найдена» кодом 69: случаи по ним проходили без предмета, а поломку тела было не построить вовсе.
    Адрес берётся от ИСПЫТУЕМОГО места тем же поиском, каким службу ищет клиент там (образец — конец
    mezo_stand.copy_tool). None — у испытуемого места нет mezo_wall.py: выпуск до службы, тонких клиентов нет.
    Служба нужна, а её нет — отказ мерить кодом 2 с командой сборки, а не прогон без предмета."""
    if "value" not in _SERVICE:
        wall_py = LIVE_SCRIPTS / "mezo_wall.py"
        if not wall_py.is_file():
            _SERVICE["value"] = None
            return None
        spec = importlib.util.spec_from_file_location("mezo_wall_tested", wall_py)
        wall = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = wall
        spec.loader.exec_module(wall)
        try:
            exe = wall.locate(wall_py)
        except wall.WallError as e:
            # Команда сборки — под раскладку испытуемого места: в дереве пакета mezo_wall сам найдёт исходники;
            # в контуре исходников выше нет — их даёт дерево этой приёмки, а сборка кладётся в <контур>/.mezosync/wall
            build = f"python {wall_py.as_posix()} build"
            source = wall.tree_service_dir(Path(__file__).resolve().parent)
            if wall.tree_service_dir(wall_py.parent) is None and source is not None:
                build += f" --source {source.as_posix()} --dest {(LIVE_SCRIPTS.parent / 'wall').as_posix()}"
            refuse(f"у испытуемого места {LIVE_SCRIPTS} нет службы, а тонкие клиенты без неё отвечают только "
                   f"«служба не найдена» (код 69) — мерить ими нечего.\n   {e}\n   собрать службу: {build}")
        _SERVICE["value"] = (wall, exe)
    return _SERVICE["value"]


def give_service(scripts):
    """Каталогу скриптов стенда — адрес службы испытуемого места: wall-origin.txt, написанный для ЭТОГО каталога
    (скопированный чужой перезаписывается). Клиент обязан найти именно её — проверяется тем же поиском, каким
    ищет он сам (client_sees): адрес, по которому клиент не пойдёт, равен его отсутствию."""
    service = tested_service()
    if service is None:
        return
    wall, exe = service
    try:
        wall.write_origin(scripts, exe)
        wall.client_sees(scripts, exe)
    except wall.WallError as e:
        refuse(f"адрес службы стенду не подставлен ({scripts}): {e}")


def sandbox():
    """Копия каталога скриптов + копия базы, где память переписана на этот каталог."""
    d = mezo_stand.new("bite-forms-")
    # Песочница — НАСТОЯЩАЯ раскладка контура (.mezosync/scripts + база рядом), а не файлы
    # рядом. С 20.08 помощник путей отказывает ГРОМКО, если корень не найден: в прежней
    # раскладке КАЖДЫЙ механизм падал ещё до разбора доводов, и поломка флага переставала
    # что-либо менять — проверка честно не видела разницы между целым и сломанным.
    # 🎯 Так «слепых» стало пятеро, и ни один из них не был дефектом самой проверки.
    mezo_dir = d / ".mezosync"
    scripts = mezo_dir / "scripts"
    shutil.copytree(LIVE_SCRIPTS, scripts)
    give_service(scripts)      # Э4: без адреса службы тонкие клиенты стенда отвечали бы только кодом 69
    db = mezo_dir / "mezosync.db"
    mezo_stand.snapshot_db(LIVE_DB, db)
    return d, scripts, db


HOME_GUARD = {}


def home_guard():
    """Копия проверки форм в «ДОМАШНЕМ» контуре — отдельной песочнице с раскладкой настоящего контура.

    🩸 КАРТОЧКА #745 (доработка 18.11, находка разбора ⑨). Проверка, позванная прямо из пакета, не
    имеет над своим файлом контейнера, и «домашним» каталогом считает сам стенд из среды (home_scripts()
    берёт среду ПОСЛЕДНЕЙ). Тогда ветка «указанный каталог ≠ домашний» выключена, и форма, у которой в памяти
    назван абсолютный путь в контур (.mezosync/scripts), исполняла ОРИГИНАЛ по этому пути — настоящий
    установленный механизм на машине с живым контуром, а не испытуемую копию. Приёмка тем самым запускала
    чужое и шесть механизмов ⑨ выходили «слепыми» зря.
    Копия, положенная внутрь отдельной песочницы, видит над собой её контейнер: «домашний» каталог — её
    scripts, а указанный вызывающим стенд от него отличается, и пути контура из памяти разрешаются в
    ИСПЫТУЕМУЮ копию. Песочница одна на прогон приёмки (строится при первом вызове)."""
    if "tool" not in HOME_GUARD:
        d = mezo_stand.new("bite-home-")
        scripts = d / ".mezosync" / "scripts"
        shutil.copytree(LIVE_SCRIPTS, scripts)
        give_service(scripts)  # Э4: тот же адрес службы, что у стендов sandbox()
        mezo_stand.snapshot_db(LIVE_DB, d / ".mezosync" / "mezosync.db")
        for name in ("mezo_stand.py", "mezo_paths.py"):
            shutil.copy2(TOOL.parent / name, scripts / name)
        tool = scripts / TOOL.name
        shutil.copy2(TOOL, tool)
        HOME_GUARD["dir"], HOME_GUARD["tool"] = d, tool
    return HOME_GUARD["tool"]


def run(scripts, db, *extra, tool=None):
    # Среда стенда (карточка #613): MEZO_CONTAINER — корень песочницы (она — настоящая раскладка
    # контура: <корень>/.mezosync/mezosync.db), номер чата не передаётся. Прежде проверка форм
    # получала среду вызывающего и по корню контура читала ЖИВОЙ CLAUDE.md рядом с песочницей;
    # теперь — CLAUDE.md песочницы, которого там нет, как и у копий проверки в run_copy ниже.
    # Сама проверка — копия из «домашнего» контура (home_guard): ничего вне стенда не исполняется.
    r = subprocess.run([sys.executable, str(tool or home_guard()), "--scripts-root", str(scripts),
                        "--db", str(db), *extra],
                       capture_output=True, text=True, encoding="utf-8", timeout=600,
                       env=mezo_stand.stand_env(Path(db).parent.parent,
                                                MEZO_TEMPLATE=str(mezo_paths.template_root())))
    return (r.stdout or "") + (r.stderr or ""), r.returncode


# tool_copy и run_copy вынесены из main() на уровень файла (Э4): ими пользуется и случай ②-бис, идущий
# раньше случаев ⑩, где они были заведены.
def tool_copy(stand, patches):
    """Копия проверки форм ВНУТРИ песочницы (её контейнер — песочница), с порчей patches."""
    # Копия кладётся в «домашний» контур (карточка #745, доработка): рядом с целой проверкой, в той же
    # раскладке, — иначе поломка и целый код различались бы ещё и раскладкой, а не одной правкой.
    home_guard()
    tdir = HOME_GUARD["dir"] / ".mezosync" / ("tool-copy-" + stand.name)
    tdir.mkdir(exist_ok=True)
    for name in ("mezo_stand.py", "mezo_paths.py"):
        shutil.copy2(TOOL.parent / name, tdir / name)
    text = TOOL.read_text(encoding="utf-8")
    for old, new in patches:
        if text.count(old) != 1:
            return None, f"поломка не легла: «{old[:60]}» найдено {text.count(old)} раз"
        text = text.replace(old, new)
    (tdir / TOOL.name).write_text(text, encoding="utf-8")
    return tdir / TOOL.name, ""


def run_copy(tool, stand, scripts_, db_, only="read-messages"):
    r = subprocess.run([sys.executable, str(tool), "--scripts-root", str(scripts_), "--db", str(db_),
                        "--only", only],
                       capture_output=True, text=True, encoding="utf-8", timeout=600,
                       # среда стенда — через stand_env: по нему check-acceptance-env.py видит
                       # закрепление (записка #5921); прежний словарь вручную давал то же, но проверке невидимо
                       env=mezo_stand.stand_env(stand, MEZO_TEMPLATE=str(mezo_paths.template_root())))
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def forms(output, name):
    """Строки прибора, относящиеся ИМЕННО к этому механизму — по ТОЧНОМУ имени файла.

    🩸 ОПЛАЧЕНО ЗАМЕРОМ 2026-08-29 (карточка #356). Прежняя редакция судила ⑨ по ОБЩЕМУ
    исходу прогона `--only <имя без .py>`, а отбор у прибора — ПОДСТРОКА имени.
    «broadcast» ловит ещё и read-broadcasts.py: формы СОСЕДА делали вид, что механизм
    судится, и молчание прибора о самом broadcast.py (форм которого в памяти нет вовсе)
    засчитывалось в «🔴 СЛЕП». Оба «слепых» вердикта 28.08 оказались НЕ дефектом прибора,
    а ложным красным самой приёмки — класс «проверка срабатывает не по своей причине».
    ⚖️ Зеркальная половина того же: краснота СОСЕДА по подстроке засчитывалась за
    «✅ увидел» — приёмка хвалила прибор за чужую находку. Обе половины лечит один
    отбор: имя механизма — ПЕРВОЕ слово показанной формы, и оно должно совпасть ТОЧНО.

    → {"ok": [...], "red": [...], "skip": [...]} — показанные формы этого механизма.
    """
    result = {"ok": [], "red": [], "skip": []}
    for line in output.splitlines():
        for symbol, key in (("✅", "ok"), ("\U0001f534", "red"), ("⚠️", "skip")):
            if not line.startswith(symbol):
                continue
            shown = line[len(symbol):].strip()
            if shown.split(" ", 1)[0] == name:
                result[key].append(shown)
    return result


def executed(output):
    """Перечень исполненного из вывода проверки форм с --list-executed → (рабочий каталог прогона или None, пути).

    Перечень печатает сама проверка: строка «📜 ИСПОЛНЕНО: … рабочий каталог прогона: <путь>» и по строке
    «исполнено: <путь> · запусков N · место: …» на программу (карточка #803)."""
    work, paths = None, []
    for line in output.splitlines():
        if line.startswith("📜 ИСПОЛНЕНО:") and "рабочий каталог прогона: " in line:
            work = Path(line.split("рабочий каталог прогона: ", 1)[1].strip())
        elif line.startswith("исполнено: "):
            paths.append(Path(line[len("исполнено: "):].split(" · запусков ", 1)[0]))
    return work, paths


def lies_in(path, base):
    """Лежит ли path внутри каталога base. Оба пути приводятся одинаково; каталога может уже не быть
    (рабочий каталог проверки убран после прогона) — сравниваются пути, а не файлы."""
    try:
        Path(path).resolve().relative_to(Path(base).resolve())
        return True
    except (ValueError, OSError):
        return False


# ═══ Карточка #358: «СЛЕП» ставится только ДОКАЗАННО ═════════════════════════════════
# Поломка ⑨ — переименование ОБЪЯВЛЕНИЯ флага. Разборщик доводов допускает сокращения:
# «--role» остаётся однозначным началом «--rolezz», значение молча уезжает в поле rolezz,
# и механизм, который поле в этой подкоманде НЕ читает, продолжает работать по-настоящему.
# Молчание проверки тогда — ПРАВДА, а вердикт «СЛЕП» — обвинение исправного инструмента.
# ⇒ Перед приговором механизм зовётся НАПРЯМУЮ тем же набором доводов (собранным теми же
# функциями инструмента проверки) на целой и на сломанной копии. Сравнивается код возврата
# и приметы падения — не дословный вывод: в нём живут метки времени и пути песочниц,
# и побайтное сравнение «изменилось» находило бы всегда, убив ведро мёртвым кодом.
_GLF = None


def _glf():
    """Инструмент проверки как модуль: его же collect/build_argv собирают доводы формы."""
    global _GLF
    if _GLF is None:
        spec = importlib.util.spec_from_file_location("glf_module", str(TOOL))
        _GLF = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_GLF)
    return _GLF


def direct_answers(name, scripts_dir, db_path):
    """Ответы механизма на ЕГО формы из памяти, позванные напрямую. → {форма: примета}"""
    memory_forms, _, _ = _glf().collect(str(db_path))
    stand_dir = Path(scripts_dir).parent
    # имена ролей — той же функцией, что у проверки (карточка #686): иначе прямой прогон звал бы
    # механизм не теми ролями, что проверка, и сравнивал бы не те ответы
    ctx = {"file": str(stand_dir / "probe.md"), "dir": str(stand_dir),
           **(_glf().roles_from_data(db_path) or {"role": "", "to": "", "cc": "", "coordinator": None})}
    Path(ctx["file"]).write_text("проба прямого прогона\n", encoding="utf-8")
    answers = {}
    for (script, sub, flags), info in sorted(memory_forms.items()):
        if script != name or info["short"]:
            continue
        if any(f in _glf().FORBIDDEN for f in flags):
            continue
        argv = _glf().build_argv(Path(scripts_dir) / name, sub, flags, ctx, Path(db_path))
        try:
            # Среда стенда (карточка #613, PR 75): команда приходит возвратом build_argv, и прежде
            # проверка среды этот вызов не видела — механизм получал среду вызывающего, номер чата
            # в том числе (журнал среды: 10 запусков). Корень — тот же, что у run() выше.
            r = subprocess.run(argv, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=120,
                               env=mezo_stand.stand_env(Path(db_path).parent.parent))
            body = (r.stdout or "") + (r.stderr or "")
            # Э4: примета ответа службы — внутренний сбой тела (код 70) или «служба не найдена» (69), теми же
            # функциями, что у проверки форм. От кода 0 их и так отличает код; примета нужна answer_changed ниже
            service = ("тело" if _glf().body_failure(r.returncode, body)
                       else "служба" if _glf().no_service(r.returncode, body) else "")
            answers[(sub, tuple(flags))] = (r.returncode, "Traceback" in body,
                                           "unrecognized" in body, service)
        except subprocess.TimeoutExpired:
            answers[(sub, tuple(flags))] = ("висит", False, False, "")
    return answers


def answer_changed(name, scripts_ok, db_ok, scripts_i, db_i):
    """→ False: поломка ответ форм НЕ изменила · True: изменила · None: доказать нечем."""
    intact_answers = direct_answers(name, scripts_ok, db_ok)
    broken_answers = direct_answers(name, scripts_i, db_i)
    if not intact_answers:
        return None
    # Э4: служба не ответила уже на ЦЕЛОЙ копии — тогда совпадение ответов значит «обе копии получили отказ
    # службы», а не «поломка не влияет». Оправдывать проверку таким совпадением нечем (так тонкий клиент в
    # стенде без адреса службы отвечал 69 на обеих копиях и выглядел невидимым для поломки).
    if any(answer[3] for answer in intact_answers.values()):
        return None
    return intact_answers != broken_answers


def commands_in_memory(db, name):
    """Независимый ГРУБЫЙ счёт командных строк с именем механизма в памяти ролей.

    ═══ Карточка #415 половина ②: канал НАРОЧНО другой, чем сборщик форм прибора, —
    сборщик, переставший видеть формы механизма (сменилась разметка, новый способ
    записи), ослеп бы вместе со своей проверкой, и падение охвата было бы неотличимо
    от честной пустоты (опыт TAXO 29.08: судимых 8 → 7, вердикт остался «ПРИНЯТА»).
    Признак груб намеренно: «python …/имя» — команда, упоминания без python (случай ⑤)
    он не трогает. Замер живой базы 29.08 19:32 UTC: у всех пяти механизмов ведра
    «форм нет» совпадений 0 — красное подозрение сегодня не красит никого."""
    rx = re.compile(r"python[^\n]*[/\\]" + re.escape(name) + r"(?=[\s'\"`)\]]|$)")
    con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    n = sum(len(rx.findall(body or ""))
            for (body,) in con.execute("SELECT body FROM phoenix"))
    con.close()
    return n


def rank_mechanism(name, own_ok, own_i, scripts_ok, db_ok, scripts_i, db_i):
    """Судьба ОДНОГО механизма сплошной поломки → (ключ ведра, строка-пометка).

    ═══ Карточка #415 половина ①: это ЕДИНСТВЕННОЕ место, где перемер
    (ответ_изменился) применяется к вердикту. Цикл ⑨ и случаи ⑨-пент/⑨-секст зовут
    ОДНУ эту функцию, поэтому подмена перемера константой роняет их вместе.
    Замер TAXO 29.08 (карточка #415): прежде вызов жил в теле цикла, и подмена его
    ЛЮБОЙ из двух констант не роняла ни одного случая из 16 — прямые ⑨-тер/⑨-кватер
    доказывали функцию перемера, но не то, что она ВЫЗЫВАЕТСЯ там, где решается
    судьба вердикта."""
    if not (own_ok["ok"] or own_ok["red"] or own_ok["skip"]):
        suspicion = commands_in_memory(db_ok, name)
        if suspicion:
            return "collector_blind", (f"🔴 СБОРЩИК ОСЛЕП? форм не дал, а в памяти {suspicion} "
                             f"командн. строк с этим именем")
        return "nothing", "⚪ форм этого механизма в памяти нет — ломать нечего"
    if own_ok["red"]:
        return "unjudged", "⛔ НЕ СУДИМ: красный и на целой копии"
    if not own_ok["ok"]:
        return "unrunnable", "⚪ формы есть, но НИ ОДНА не запускается — поломке негде проявиться"
    if own_i["red"]:
        # краснеть обязан ИМЕННО этот механизм: код возврата общий на весь прогон
        return "seen", "✅ увидел"
    # ═══ Карточка #358: молчание проверки — ещё не слепота. Прежде здесь стояло
    # безусловное «🔴 СЛЕП», и оно обвиняло бы исправный инструмент всякий раз,
    # когда сокращения разборщика делают переименование флага невидимым для формы
    # (значение уезжает в новое поле, а механизм его в этой подкоманде не читает).
    # Сперва доказываем, что поломка вообще изменила ответ ИМЕННО этой формы.
    remeasure = answer_changed(name, scripts_ok, db_ok, scripts_i, db_i)
    if remeasure is False:
        return "unaffected", ("⚪ поломка ответ форм НЕ меняет (прямой прогон совпал) — "
                              "различающего случая нет")
    # True: ответ изменился, а проверка смолчала — настоящая слепота.
    # None: прямых форм не собралось — оправдать нечем, обвинение остаётся.
    return "blind", ("🔴 СЛЕП: прямой прогон показал, что ответ ИЗМЕНИЛСЯ"
                     if remeasure else "🔴 СЛЕП (прямых форм нет — оправдать нечем)")


def missing_script_outcome(scripts, db):
    """Случай ③ (скрипт исчез): три исхода → («pass» | «fail» | «unchecked», причина, вывод).

    «unchecked» — подсаженной формы в памяти копии нет вовсе (сев не лёг, память погашена): судить нечего,
    и это не «прошёл» и не «провал»: на пустой памяти проверка форм отвечает «СУД НЕ СОСТОЯЛСЯ», а
    красным или зелёным её исход был бы чужой причиной (карточка #745)."""
    if commands_in_memory(db, "read-phoenix.py") == 0:
        return "unchecked", "в памяти копии нет ни одной формы read-phoenix.py — подсадка не легла", ""
    out, code = run(scripts, db, "--only", "read-phoenix")
    good = code != 0 and ("ФАЙЛА НЕТ" in out or "НЕТ ПО НАЗВАННОМУ" in out)
    return ("pass" if good else "fail"), "", out


def main() -> int:
    ok = True
    if not TOOL.exists():
        sys.exit(f"⛔ НЕ ЗАПУСТИЛАСЬ: инструмента нет — {TOOL}")

    # ── ① контроль ────────────────────────────────────────────────────────────
    # 🩹 ДОГОН (карточка #667): случай судил ЧТО УГОДНО лежало в живой памяти о
    # role-rights.py — на свежей выгрузке пакета памяти нет вовсе (кроме COORD/identity),
    # «--only role-rights» не находит НИ ОДНОЙ формы, и guard-launcher-forms.py честно отвечает «СУД НЕ
    # СОСТОЯЛСЯ» (код 1) — не по своей вине. Своя РАБОЧАЯ форма гарантирует предмет на
    # любом контуре; на живом она лишь ДОБАВЛЯЕТСЯ к тому, что уже есть у CHROME/COORD.
    # Здесь же подсаживаем x.py для случая ⑤ (та же копия `scripts`/`db`, он ниже).
    d, scripts, db = sandbox()
    path1 = str(scripts).replace("\\", "/")
    seed_source(db, chr(10) + "```" + chr(10)
                + f"python {path1}/role-rights.py list --role PROTO" + chr(10) + "```" + chr(10))
    (scripts / "x.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    seed_source(db, chr(10) + "```" + chr(10) + f"python {path1}/x.py" + chr(10) + "```" + chr(10))
    out, code = run(scripts, db, "--only", "role-rights")
    ok &= case("① контроль: неиспорченная копия — проверка зелёная",
               code == 0 and "🔴 ПАДАЮТ ИЛИ НЕТ ФАЙЛА 0" in out,
               f"код {code} · без этого краснота дальше ничего не доказывает")

    # ── ② сломан разбор параметра (дефект 09.08 дословно) ─────────────────────
    d2, scripts2, db2 = sandbox()
    target = scripts2 / "role-rights.py"
    src = target.read_text(encoding="utf-8")
    # ⚡ С Э4 (карточка 806) запрос к базе строит служба (тело role-rights), а скрипт — тонкий клиент.
    # Класс дефекта 09.08 («параметр готовится и теряется по дороге в запрос») живёт теперь в ТЕЛЕ — туда
    # и ставится поломка: копия исходников службы с поломкой собирается и подставляется клиенту стенда.
    # Тело с ролью падает внутренним сбоем и отвечает ОДНОЙ строкой «тело role-rights: …» с кодом 70, без
    # трассировки, — ровно тот ответ, который проверка форм до Э4-правки печатала «✅ отвечает».
    # Испытуемое место старше переноса (role-rights.py сам строит запрос, службу не зовёт) — поломка в
    # скрипте, как до Э4: класс дефекта живёт там, ответ — трассировка.
    body_variant = "run_body(" in src
    if body_variant:
        try:
            exe2 = mezo_stand.build_broken_service(LIVE_SCRIPTS / "role-rights.py", [(BODY_FILE, *BODY_BREAK)],
                                                   d2 / "wall-broken")
            mezo_stand.point_client_to(scripts2, exe2)
        except mezo_stand.BrokenServiceRefused as e:
            refuse(f"поломка тела role-rights НЕ ЛЕГЛА в исходники службы: {e}")
    else:
        broken = src.replace(*SCRIPT_BREAK)
        if broken == src:
            refuse("место для поломки не найдено ни в теле службы (клиент её не зовёт), ни в скрипте — "
                   "инструмент менялся, правь приёмку")
        target.write_text(broken, encoding="utf-8")
    # 29.08: живые памяти сжались и унесли последнюю ЗАПУСКАЕМУЮ форму этого механизма —
    # случай покраснел от чужого движения данных, не от прибора. Приёмка не судит живую
    # память: запускаемую форму подсаживаем сами, как делает встречный к девятому случаю.
    path2 = str(scripts2).replace("\\", "/")
    # Сигнатуру (list, --role) несут СОКРАЩЁННЫМИ несколько живых памятей (CHROME, COORD,
    # …), прибор сливает одинаковые сигнатуры в группу и наследует «сокращено» — подсадка
    # тонула бы в чужих записях. Стенд делаем полностью управляемым: в КОПИИ гасим всю
    # память и оставляем ЕДИНСТВЕННУЮ подсаженную форму — судится ровно она.
    # Э4: подсаживается и форма БЕЗ флага — её ответ «✅» доказывает, что поломка бьёт ровно по роли,
    # а не роняет механизм целиком (тогда находку дал бы любой отказ службы).
    seed_source(db2, chr(10) + "```" + chr(10) + f"python {path2}/role-rights.py list --role PROTO"
                + chr(10) + "```" + chr(10), wipe=True)
    seed_source(db2, chr(10) + "```" + chr(10) + f"python {path2}/role-rights.py list" + chr(10) + "```" + chr(10))
    out, code = run(scripts2, db2, "--only", "role-rights")
    f2 = forms(out, "role-rights.py")
    role_red = [s for s in f2["red"] if " --role" in s]
    plain_ok = [s for s in f2["ok"] if " --role" not in s]
    plain_red = [s for s in f2["red"] if " --role" not in s]
    want2 = ("🔴 ПАДАЕТ (внутренний сбой тела службы): тело role-rights: " if body_variant else "🔴 ПАДАЕТ: ")
    why2 = next((l.strip() for l in out.splitlines() if want2 in l), "")
    ok &= case("② сломан параметр роли на пути в запрос — форма с --role находка, форма без флага «✅»"
               + (" (поломка в теле службы)" if body_variant else " (поломка в скрипте: место старше Э4)"),
               code != 0 and bool(role_red) and bool(why2) and bool(plain_ok) and not plain_red,
               f"код {code} · с --role: {'находка' if role_red else 'НЕТ находки'} · без флага: "
               f"{'✅' if plain_ok and not plain_red else 'НЕ отвечает'} · причина: {why2[:130] or 'не та, ждали ' + want2}",
               differ=True)

    # ── ②-бис ВСТРЕЧНЫЙ к ②: ветка кода 70 выключена — та же форма снова «✅ отвечает» ──────────
    # Без него ② проходил бы и тогда, когда находку дала не новая ветка, а любая другая примета. На копии
    # проверки без ветки «внутренний сбой тела службы» форма с упавшим телом обязана снова печататься
    # «✅» — так было до Э4-правки, и ровно так класс дефекта 09.08 становился невидимым.
    title2b = ("②-бис поломка «сбой тела засчитан» (ветка кода 70 выключена): форма с упавшим телом снова "
               "«✅ отвечает» — значит, ② держит именно эта ветка")
    if not body_variant:
        case_skip(title2b, "испытуемый role-rights.py сам строит запрос и службу не зовёт (место старше Э4) — "
                           "внутреннего сбоя тела службы на этой форме не построить")
    else:
        counted70, why_counted70 = tool_copy(d2, [BODY_BRANCH_PATCH])
        if counted70 is None:
            ok &= case(title2b, False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_counted70}", differ=True)
        else:
            out2b, code2b = run_copy(counted70, d2, scripts2, db2, only="role-rights")
            f2b = forms(out2b, "role-rights.py")
            role_ok = [s for s in f2b["ok"] if " --role" in s]
            ok &= case(title2b, bool(role_ok) and not f2b["red"],
                       f"код {code2b} · форма с --role: {'«✅»' if role_ok else 'НЕ «✅»'} (ждём «✅») · "
                       f"находок {len(f2b['red'])} (ждём 0)", differ=True)

    # ── ③ скрипт исчез ────────────────────────────────────────────────────────
    # 🩹 ДОГОН (карточка #667): та же беда, что у ①/②, на другом механизме — без своей
    # формы «--only read-phoenix» ничего не находит, и случай судил бы пустоту пакета,
    # а не реакцию на исчезнувший файл. Форма сеется ДО удаления файла: порядок не важен,
    # guard-launcher-forms.py смотрит на диск в момент своего прогона, а не в момент записи памяти.
    # 🩹 ДОГОН (карточка #745): как у случая ② (#667), память копии ГАСИТСЯ (wipe=True), и судится
    # ровно одна подсаженная форма. Прежде подсадка тонула среди живых записей других ролей:
    # исход случая решали чужие данные (на копии живой памяти — провал, на свежем контуре — проход).
    d3, scripts3, db3 = sandbox()
    path3 = str(scripts3).replace("\\", "/")
    seed_source(db3, chr(10) + "```" + chr(10)
                + f"python {path3}/read-phoenix.py --role PROTO" + chr(10) + "```" + chr(10), wipe=True)
    (scripts3 / "read-phoenix.py").unlink()
    verdict3, why3, out = missing_script_outcome(scripts3, db3)
    if verdict3 == "unchecked":
        # третий исход: подсадка не легла — судить нечего, и это не «прошёл»
        case_skip("③ скрипт ИСЧЕЗ — проверка краснеет и называет это «файла нет»", why3)
    else:
        ok &= case("③ скрипт ИСЧЕЗ — проверка краснеет и называет это «файла нет»",
                   verdict3 == "pass",
                   "роль получила бы «can't open file» в первую же секунду жизни", differ=True)

    # ── ③-бис ВСТРЕЧНЫЙ к ③: подсадки нет вовсе — исход «не проверено», а не «прошёл» ────
    # Память копии погашена и НИЧЕГО не подсажено: у скрипта нет ни одной формы. Случай обязан
    # сказать «не проверено» (третий исход), а не молча пройти и не покраснеть чужой причиной.
    d3b, scripts3b, db3b = sandbox()
    con3b = sqlite3.connect(db3b)
    con3b.execute("UPDATE phoenix SET body=''")
    con3b.commit()
    con3b.close()
    (scripts3b / "read-phoenix.py").unlink()
    verdict3b, why3b, _ = missing_script_outcome(scripts3b, db3b)
    ok &= case("③-бис ВСТРЕЧНЫЙ: подсадки нет вовсе — исход «не проверено», а не «прошёл»",
               verdict3b == "unchecked",
               f"исход {verdict3b!r}: {why3b or 'судил бы пустоту памяти'}", differ=True)

    # ── ④ прибор идёт по УКАЗАННОМУ каталогу, а не по живому ──────────────────
    # живой role-rights.py исправен; в копии он сломан. Если бы прибор ходил по пути
    # из памяти (абсолютному), он остался бы зелёным — и доказывал бы исправность ОРИГИНАЛА.
    # 🩹 ДОГОН (карточка #745): у случая СВОЙ прогон. Прежде он судил код возврата прогона
    # случая ③ — падал вместе с ним по чужой причине и своего предмета не имел. Теперь:
    # «живой» каталог здесь — вторая песочница (dL) с ЦЕЛЫМ role-rights.py, и память называет
    # путь именно к нему; в испытуемой копии (d4) этот файл убран. Идёт проверка по пути из
    # памяти — ответит «✅» (файл цел); идёт по указанному каталогу — «файла нет».
    # ⚠️ Проверка узнаёт свой «живой» каталог по МЕСТУ СВОЕГО ФАЙЛА (home_scripts: признак базы
    # вверх от файла, среда — последней; карточка #613). Лежащая в этой раскладке рядом с приёмкой
    # (корень пакета без контейнера), она «живым» считала бы сам стенд из среды — и различать
    # «указанный» и «живой» было бы нечем при любой поломке. Поэтому случай зовёт КОПИЮ проверки,
    # положенную ВНУТРЬ «живой» песочницы (dL): её контейнер — dL, указанный каталог — scripts4.
    d4, scripts4, db4 = sandbox()
    dL, scriptsL, dbL = sandbox()
    pathL = str(scriptsL).replace("\\", "/")
    seed_source(db4, chr(10) + "```" + chr(10) + f"python {pathL}/role-rights.py list --role PROTO"
                + chr(10) + "```" + chr(10), wipe=True)
    (scripts4 / "role-rights.py").unlink()
    tool4 = scriptsL / TOOL.name
    shutil.copy2(TOOL, tool4)
    r4 = subprocess.run([sys.executable, str(tool4), "--scripts-root", str(scripts4), "--db", str(db4),
                         "--only", "role-rights"],
                        capture_output=True, text=True, encoding="utf-8", timeout=600,
                        env=mezo_stand.stand_env(dL, MEZO_TEMPLATE=str(mezo_paths.template_root())))
    out4, code4 = (r4.stdout or "") + (r4.stderr or ""), r4.returncode
    ok &= case("④ испытан УКАЗАННЫЙ каталог, а не живой",
               code4 != 0 and "ФАЙЛА НЕТ" in out4 and (scriptsL / "role-rights.py").exists()
               and not (scripts4 / "role-rights.py").exists(),
               f"код {code4} · «живой» каталог цел (память называет путь к нему), в указанной копии файла нет; "
               "краснота пришла из копии ⇒ проверка смотрела именно на неё",
               differ=True)

    # ── ⑤ упоминание ≠ команда ────────────────────────────────────────────────
    # 🩹 ДОГОН (карточка #667): раньше случай стоял на ТОМ, что «x.py» — подстрока имени
    # «phoeniX.PY» (read-/save-phoenix.py), и на живых командах этих механизмов в чужой
    # памяти. На свежей выгрузке такой памяти нет. x.py теперь — СВОЙ, подсаженный в ①
    # файл (exit 0) с СВОЕЙ рабочей формой: случай судит то же свойство (команда с этим
    # именем отвечает, а не красится) без зависимости от чужой памяти.
    # 🩹 ДОГОН-2 (карточка #680, разбор 13.10 17:58 UTC): догон выше снял зависимость от
    # чужой памяти лишь наполовину — отбор «--only x.py» остался ПОДСТРОКОЙ и брал ещё
    # read-phoenix.py и save-phoenix.py из живой памяти, а случай судил ОБЩИЙ итог прогона.
    # 13.10 их чужая краснота провалила ⑤ три прогона подряд — 6–7 ГБ сохранённых стендов
    # за каждый. Судим ТУ САМУЮ форму по точному имени, как ⑨ (forms()).
    out, code = run(scripts, db, "--only", "x.py")
    f5 = forms(out, "x.py")
    ok &= case("⑤ пример в пояснении НЕ считается командой",
               bool(f5["ok"]) and not f5["red"],
               "у ING это строка про ОПАСНОСТЬ относительного пути — проверка обвиняла её зря",
               differ=True)

    # ── ⑤-бис..⑤-кватер: ЧТО СЧИТАТЬ КОМАНДОЙ (заявка @COORD, записка #4011, карточка #332)
    # 🩸 ЧЕМ ОПЛАЧЕНО. Условие «команда — если в блоке кода ИЛИ перед именем есть python»
    # второй половиной не срабатывало НИКОГДА: слово python захватывалось совпадением,
    # и текст ДО совпадения был пуст по построению. Замер живой базы 27.08 17:11 UTC:
    # 109 строк «python <путь>.py» вне блоков кода, проверялось из них 0.
    # Зеркальная половина того же дефекта: ОПИСЬ файлов внутри блока кода считалась
    # командой — прибор запускал перечень предметов и краснел на исправном.
    # 🪤 ПЕРВАЯ РЕДАКЦИЯ ЭТИХ ЧЕТЫРЁХ СУДИЛА ПО ОБЩЕМУ ИСХОДУ прогона — и два случая
    # краснели на исправном приборе: я ломала role-rights.py, а его формы есть в памяти
    # ДРУГИХ ролей, и краснота приходила от них, а не от подсаженной строки. Случай
    # не различал ничего. ⇒ судим по ТОЙ САМОЙ форме: подсаживаем уникальный ключ
    # и смотрим, попал ли он в разбор. Ломать механизм для этого не нужно вовсе.
    PROBE = "--zzprobe"

    def recognized(text):
        """→ True, если подсаженная строка попала в разбор КАК КОМАНДА (по своему ключу)."""
        d, scripts_, db_ = sandbox()
        path = str(scripts_).replace("\\", "/")
        # ⚠️ Ключи .format() ПО-РУССКИ нарочно: шаблоны text ниже (case ⑤-бис..⑤-квинт)
        # несут {путь}/{проба} КАК ТЕКСТ ПРИМЕРА для роли — эти строки печатаемые,
        # не идентификаторы кода, и правило само их не переводит; ключи здесь
        # обязаны совпасть с плейсхолдерами дословно.
        seed_source(db_, chr(10) + text.format(путь=path, проба=PROBE) + chr(10))
        out, _ = run(scripts_, db_, "--only", "role-rights")
        return PROBE in out

    # ⑤-бис: КАНОНИЧЕСКАЯ ФОРМА В ПРОЗЕ — команда.
    ok &= case("⑤-бис форма «python <путь>» ВНЕ блока кода — КОМАНДА, и она разбирается",
               recognized("Зови так: python {путь}/role-rights.py list {проба}"),
               "именно так записан вызов в прозе у девяти ролей: 109 живых строк, "
               "и до 27.08 не разбиралась ни одна", differ=True)

    # ⑤-трис ВСТРЕЧНЫЙ: то же имя в прозе БЕЗ слова python — упоминание, обвинять нельзя.
    ok &= case("⑤-трис ВСТРЕЧНЫЙ: имя в прозе БЕЗ «python» — упоминание, в разбор не идёт",
               not recognized("относительный префикс перед именем — "
                              "scripts/role-rights.py list {проба} — так НЕ зови"),
               "пояснение об опасности говорит обратное тому, что услышала бы проверка",
               differ=True)

    # ⑤-кватер: ОПИСЬ внутри блока кода — перечень предметов, а не то, что роль скопирует.
    ok &= case("⑤-кватер ОПИСЬ в блоке кода (имя + русское описание) — НЕ команда",
               not recognized("```" + chr(10)
                              + "{путь}/role-rights.py  расхождение прав {проба}" + chr(10)
                              + "```"),
               "проверка запускала перечень и краснела на исправном: обвиняла память "
               "за строку, которая командой не была", differ=True)

    # ⑤-квинт ВСТРЕЧНЫЙ к ⑤-кватер: русское ЗНАЧЕНИЕ за латинским ключом — всё ещё команда.
    # Без него ⑤-кватер зеленел бы оттого, что кириллица где угодно гасит разбор.
    ok &= case("⑤-квинт ВСТРЕЧНЫЙ: русское значение за латинским ключом — КОМАНДА",
               recognized("```" + chr(10)
                          + "python {путь}/role-rights.py list {проба} ВЛАДЕЛЕЦ" + chr(10)
                          + "```"),
               "иначе починка описи ослепила бы проверку на всякую команду с русским словом",
               differ=True)

    # ── ⑥ мутирующая форма не запускается ─────────────────────────────────────
    # ⚠️ Память СЕГОДНЯ может не содержать ни одной такой формы (у RCC она записана прозой,
    # а не командой). Случай, зависящий от чужого текста, зеленел бы «по отсутствию предмета»,
    # поэтому предмет кладём в копию памяти САМИ.
    d6, scripts6, db6 = sandbox()
    seed_source(db6, "\n```\npython " + str(LIVE_SCRIPTS).replace("\\", "/")
                + "/read-messages.py --role PROTO --ack КЛЮЧ\n```\n")
    out, code = run(scripts6, db6, "--only", "read-messages")
    ok &= case("⑥ форма с гашением ключа НЕ запущена, и сказано почему",
               "гасит ОДНОРАЗОВЫЙ ключ" in out,
               "запуск съел бы у роли её батч — молчаливый пропуск скрыл бы это", differ=True)

    # ── ⑦ МЕХАНИЗМ УБИТ НАСМЕРТЬ И МОЛЧИТ ─────────────────────────────────────
    # 🪤 Оплачено опытом 20.08: от механизма оставлена ОДНА строка `raise SystemExit(9)`,
    # а проверка отвечала «✅ отвечают 2». Судила она только по ТЕКСТУ ответа, а код
    # возврата не смотрела вовсе. Роль в таком случае видит пустоту и идёт дальше.
    d7a, scripts7a, db7a = sandbox()
    path7a = str(scripts7a).replace("\\", "/")
    seed_source(db7a, chr(10) + "```" + chr(10)
                + f"python {path7a}/role-rights.py list --role PROTO" + chr(10) + "```" + chr(10))
    (scripts7a / "role-rights.py").write_text("raise SystemExit(9)", encoding="utf-8")
    out, code = run(scripts7a, db7a, "--only", "role-rights")
    ok &= case("⑦ механизм отказывает МОЛЧА — проверка краснеет",
               code != 0 and "МОЛЧА ОТКАЗЫВАЕТ" in out,
               "пустой ответ при отказе неотличим для роли от сработавшего запуска",
               differ=True)

    # ── ⑧ ВСТРЕЧНЫЙ к ⑦: ненулевой код при ВНЯТНОМ отчёте — не обвинение ───────
    # Проверки контура законно отвечают кодом 1, когда нашли расхождения. Суди прибор
    # по одному коду — и он обвинил бы каждую такую находку как поломку формы.
    d8, scripts8, db8 = sandbox()
    path8 = str(scripts8).replace("\\", "/")
    seed_source(db8, chr(10) + "```" + chr(10)
                + f"python {path8}/role-rights.py list --role PROTO" + chr(10) + "```" + chr(10))
    lines = ["print('нашёл 3 расхождения — это находка, а не поломка')",
              "raise SystemExit(1)"]
    (scripts8 / "role-rights.py").write_text(chr(10).join(lines), encoding="utf-8")
    out, code = run(scripts8, db8, "--only", "role-rights")
    ok &= case("⑧ отказ кодом при ВНЯТНОМ отчёте — обвинения нет (встречный к ⑦)",
               code == 0 and "МОЛЧА ОТКАЗЫВАЕТ" not in out,
               "иначе она красила бы законные находки проверок контура", differ=True)

    # ── ⑧-бис СЛОВА ОТКАЗА В ВЫВОДЕ ПРИ КОДЕ 0 — НЕ ОТКАЗ (карточка #680) ──────────
    # 🩸 13.10: read-phoenix.py печатает память роли, а в памяти PROTO стоит пояснение
    # «отказ «unrecognized arguments»». Проверка искала эти слова подстрокой во всём выводе
    # и красила механизм, ответивший кодом 0. Механизм, печатающий текст, печатает и чужие
    # слова — признаки отказа судятся только при коде ≠ 0.
    d8b, scripts8b, db8b = sandbox()
    path8b = str(scripts8b).replace("\\", "/")
    seed_source(db8b, chr(10) + "```" + chr(10)
                + f"python {path8b}/role-rights.py list --role PROTO" + chr(10) + "```" + chr(10))
    noisy = ["print('из памяти роли: отказ «unrecognized arguments» · invalid choice · '",
             "      'Traceback (most recent call last) · expected one argument')"]
    (scripts8b / "role-rights.py").write_text(chr(10).join(noisy), encoding="utf-8")
    out, code = run(scripts8b, db8b, "--only", "role-rights")
    f8b = forms(out, "role-rights.py")
    ok &= case("⑧-бис слова отказа в ВЫВОДЕ при коде 0 — механизм ответил, обвинения нет",
               bool(f8b["ok"]) and not f8b["red"],
               "так read-phoenix.py с памятью PROTO провалил ⑤ трижды за 12–13.10", differ=True)

    # ⑧-тер ВСТРЕЧНЫЙ: те же слова от разборщика доводов кодом 2 — настоящий отказ.
    # Без него ⑧-бис зеленел бы оттого, что проверка вовсе перестала видеть «не знает формы».
    refusing = ["import sys",
                "sys.stderr.write('role-rights.py: error: unrecognized arguments: --role PROTO' + chr(10))",
                "raise SystemExit(2)"]
    (scripts8b / "role-rights.py").write_text(chr(10).join(refusing), encoding="utf-8")
    out, code = run(scripts8b, db8b, "--only", "role-rights")
    f8t = forms(out, "role-rights.py")
    ok &= case("⑧-тер ВСТРЕЧНЫЙ: отказ разборщика кодом 2 — «НЕ ЗНАЕТ ЭТОЙ ФОРМЫ»",
               code != 0 and bool(f8t["red"]) and "НЕ ЗНАЕТ ЭТОЙ ФОРМЫ" in out,
               "иначе починка ⑧-бис ослепила бы проверку на настоящий отказ", differ=True)

    # ── ⑨ СПЛОШНАЯ ПОЛОМКА: КАЖДЫЙ механизм по очереди ────────────────────────
    # Критерий карточки #147 дословно: «сломать разбор параметра у каждой такой команды
    # по очереди, прогон обязан покраснеть на каждой». Одна поломка на одном скрипте
    # доказывает, что прибор видит ЭТОТ скрипт, а не что он видит вообще.
    # Ломаем ОБЪЯВЛЕНИЕ флага: механизм перестаёт знать «--role», и вызов из памяти
    # отвечает «unrecognized arguments» — без падения. Прибор обязан счесть это отказом.
    print()
    print("⑨ СПЛОШНАЯ ПОЛОМКА — по одному механизму за раз:")
    d7, scripts7, db7 = sandbox()
    # ⚠️ Цель — скрипты, ОБЪЯВЛЯЮЩИЕ --role своим флагом, а не любое упоминание строки:
    # 13.08 guard-all получил "--role" как аргумент ПОДПРОЦЕССА (замер памяти зовёт
    # проверка памяти по ролям), и отбор по упоминанию записал его в цели. Поломка упоминания
    # контракта guard-all не рушит (его зовут без аргументов) — приёмка объявила прибор
    # «слепым» на поломке, которую роль не может встретить. Это случай ⑤ («упоминание ≠
    # команда») в самой приёмке — тем же классом, которым она судит других.
    targets = sorted({p.name for p in scripts7.glob("*.py")
                      if 'add_argument("--role"' in p.read_text(encoding="utf-8", errors="ignore")})
    # 🪤 ВСТРЕЧНЫЙ ПРОГОН НА ЦЕЛОЙ КОПИИ, найденный на себе 20.08. Прежде краснота
    # засчитывалась за «увидела поломку» — но краснеть проверка может и оттого, что этот
    # механизм краснеет САМ ПО СЕБЕ, ещё до всякой поломки. Тогда «увидел все 11» значило
    # бы «одиннадцать раз покраснело неизвестно на что»: третий исход читался как зелёный.
    # ⚖️ Судить можно только тем же запросом, каким судится сломанный: --only на тот же
    # механизм. Общий прогон по ВСЕЙ памяти для этого не годится — он краснеет законно,
    # от чужих механизмов, и запретил бы серию целиком (проверено: так и вышло).
    _, scripts_ok, db_ok = sandbox()

    # 🪤 ЧЕТЫРЕ ИСХОДА НА МЕХАНИЗМ, А НЕ ДВА (правка 29.08, карточка #356). Прежде их было
    # три, и один из них — «ломать нечего» — вычислялся по ОБЩЕМУ итогу прогона: строка
    # «отвечают 0 · падают 0 · не проверены 0». Отбор прибора идёт ПОДСТРОКОЙ имени, поэтому
    # формы соседа (read-broadcasts.py при «broadcast») делали эту строку непустой, механизм
    # выглядел судимым, и его молчание записывалось в слепоту. Теперь ведро выбирается по
    # ТОЧНОМУ имени (см. формы()), и ведра стало четыре:
    #   ⚪ форм нет вовсе ................ ломать нечего
    #   ⚪ формы есть, но НЕ ЗАПУСКАЮТСЯ .. прибор назвал причину («не проверена»), и поломка
    #                                      физически не может проявиться. Это НЕ зелёное:
    #                                      ведро печатается поимённо, а встречный ⑨-бис
    #                                      доказывает, что оно не прячет слепоту
    #   ⛔ не судим ...................... красный и на ЦЕЛОЙ копии
    #   ✅/🔴 ............................ судим: увидел или слеп
    # ═══ Карточка #415: разбор одного механизма вынесен в разряд_механизма() — цикл
    # только раскладывает ключи. Вердикт (и применение перемера в нём) живёт в ОДНОМ
    # месте, общем с ⑨-пент/⑨-секст/⑨-септ, и охраняется ими.
    blind, seen, unjudged, nothing, unrunnable, unaffected, collector_blind = [], 0, [], [], [], [], []
    for name in targets:
        base_name = name.replace(".py", "")
        out_ok, code_ok = run(scripts_ok, db_ok, "--only", base_name)
        own_ok = forms(out_ok, name)
        d_i, scripts_i, db_i = sandbox()
        f = scripts_i / name
        src = f.read_text(encoding="utf-8")
        f.write_text(src.replace('"--role"', '"--rolezz"'), encoding="utf-8")
        out_i, code_i = run(scripts_i, db_i, "--only", base_name)
        own_i = forms(out_i, name)
        key, mark = rank_mechanism(name, own_ok, own_i,
                                     scripts_ok, db_ok, scripts_i, db_i)
        if key == "nothing":
            nothing.append(name)
        elif key == "collector_blind":
            collector_blind.append(name)
        elif key == "unjudged":
            unjudged.append(name)
        elif key == "unrunnable":
            unrunnable.append(name)
        elif key == "unaffected":
            unaffected.append(name)
        elif key == "seen":
            seen += 1
        else:
            seen += 1
            blind.append(name)
        print(f"   {mark:52} {name}")
    tail_collector_blind = (" (" + ", ".join(collector_blind) + ") — формы в памяти есть, сборщик их не дал"
                   if collector_blind else "")
    # 🩹 ДОГОН (карточка #667): свойство случая — «поломка видна НА РЕАЛЬНЫХ формах из
    # ЖИВОЙ памяти ролей», не на подсаженных (те проверяют ⑨-тер..⑨-септ ниже, своей
    # фикстурой). Когда НИ ОДИН из 26 механизмов не судим (все — «форм нет»/«не
    # запускаются»/«не влияет», seen==0 и ни одного unjudged/blind) — это пустая память
    # свежего контура (ровно та, что несёт пакет до первого пробуждения ролей),
    # а не слепота guard-launcher-forms.py: предмета сплошной поломки — РЕАЛЬНЫХ
    # записанных форм — в контуре попросту нет. Честный «не проверено», а не провал
    # по пустоте.
    if seen == 0 and not blind and not collector_blind and not unjudged:
        case_skip(f"⑨ сплошная поломка: слепых N из N судимых механизмов",
                  f"ни один из {len(targets)} механизмов, объявляющих --role, не имеет в "
                  f"живой памяти ролей ни одной формы (форм нет {len(nothing)} · "
                  f"не запускаются {len(unrunnable)} · поломка не влияет {len(unaffected)}) — "
                  f"сплошной поломке негде проявиться не по вине проверки, а по пустоте "
                  f"памяти свежей выгрузки пакета")
    else:
        ok &= case(f"⑨ сплошная поломка: слепых {len(blind)} из {seen} судимых механизмов",
                   not blind and not collector_blind and seen > 0,
                   f"судимых {seen} из {len(targets)} · "
                   f"слепых {len(blind)}{': ' + ', '.join(blind) if blind else ''} · "
                   f"сборщик ослеп {len(collector_blind)}{tail_collector_blind} · "
                   f"не судимы {len(unjudged)}"
                   f"{' (' + ', '.join(unjudged) + ') — красны и без поломки' if unjudged else ''} · "
                   f"форм нет {len(nothing)} · формы есть, но не запускаются {len(unrunnable)}"
                   f"{' (' + ', '.join(unrunnable) + ') — их держит ⑨-бис' if unrunnable else ''} · "
                   f"поломка не влияет {len(unaffected)}"
                   f"{' (' + ', '.join(unaffected) + ') — доказано прямым прогоном' if unaffected else ''}",
                   differ=True)

    # ── ⑨-тер / ⑨-кватер: сам ПЕРЕМЕР карточки #358, обе половины ──────────────
    # Ведро «поломка не влияет» СНИМАЕТ обвинение с проверки — и ровно поэтому обязано
    # быть испытано с обеих сторон: гасит ложное обвинение И не глушит настоящее.
    def stand_with_form(mechanism, tail, body=None):
        d_, scripts_, db_ = sandbox()
        if body is not None:
            # подсадной механизм: файла в живом каталоге нет, кладём своё тело (#415)
            (scripts_ / mechanism).write_text(body, encoding="utf-8")
        path = str(scripts_).replace("\\", "/")
        seed_source(db_, chr(10) + "```" + chr(10) + f"python {path}/{mechanism} {tail}"
                    + chr(10) + "```" + chr(10), wipe=True)
        return scripts_, db_

    def stand_pair(mechanism, tail, body=None):
        """Целый и сломанный стенды с ЕДИНСТВЕННОЙ подсаженной формой механизма."""
        intact = stand_with_form(mechanism, tail, body)
        broken = stand_with_form(mechanism, tail, body)
        f_ = broken[0] / mechanism
        f_.write_text(f_.read_text(encoding="utf-8").replace('"--role"', '"--rolezz"'),
                      encoding="utf-8")
        return intact, broken

    def rank_on_pair(mechanism, intact, broken):
        """Ведро механизма на паре стендов — ТЕМ ЖЕ ходом, что судит цикл ⑨ (#415)."""
        base_name_ = mechanism.replace(".py", "")
        out_ok_, _ = run(intact[0], intact[1], "--only", base_name_)
        out_i_, _ = run(broken[0], broken[1], "--only", base_name_)
        return rank_mechanism(mechanism, forms(out_ok_, mechanism), forms(out_i_, mechanism),
                               intact[0], intact[1], broken[0], broken[1])

    # ⑨-тер: lease.py в подкоманде status поле не читает — ровно живой случай из
    # карточки #358, где «СЛЕП» был бы обвинением исправной проверки.
    intact, broken = stand_pair("lease.py", "status --role PROTO")
    verdict_ter = answer_changed("lease.py", intact[0], intact[1], broken[0], broken[1])
    ok &= case("⑨-тер перемер: поломка НЕВИДИМА для формы (поле не читается) → «не влияет»",
               verdict_ter is False,
               f"вердикт {verdict_ter!r}: сокращение разборщика съело переименование, ответ "
               "совпал — молчание проверки было бы ПРАВДОЙ, а не слепотой", differ=True)

    # ── ⑨-пент КАРТОЧКА #415: ПРИМЕНЕНИЕ перемера, а не его функция ────────────
    # Замер TAXO 29.08: подмена вызова перемера В ЦИКЛЕ на константу (любую из двух)
    # не роняла ни одного случая из 16 — ⑨-тер/⑨-кватер зовут функцию НАПРЯМУЮ, и до
    # применения в цикле не дотягивались. Теперь вердикт выносит разряд_механизма(),
    # общая для цикла ⑨ и этого случая: вбитая константа True (прежнее «всегда СЛЕП»)
    # переводит эту пару из «не влияет» в «СЛЕП» — и роняет ровно этот случай.
    key_pent, mark_pent = rank_on_pair("lease.py", intact, broken)
    ok &= case("⑨-пент применение перемера: разряд (той же рукой, что цикл ⑨) → «не влияет»",
               key_pent == "unaffected",
               f"разряд {key_pent!r} — {mark_pent[:80]}; константа True вместо перемера "
               "в разряд_механизма() роняет этот случай (прежде — 0 из 16)", differ=True)

    # ⑨-кватер ВСТРЕЧНЫЙ: role-rights.py в list поле ЧИТАЕТ — та же поломка ответ меняет.
    # Без него ⑨-тер зеленел бы и у перемера, который отвечает «не изменился» всегда.
    intact, broken = stand_pair("role-rights.py", "list --role PROTO")
    verdict_quater = answer_changed("role-rights.py", intact[0], intact[1], broken[0], broken[1])
    ok &= case("⑨-кватер ВСТРЕЧНЫЙ: механизм поле ЧИТАЕТ → та же поломка ответ МЕНЯЕТ",
               verdict_quater is True,
               f"вердикт {verdict_quater!r}: перемер не глушит настоящие изменения — разряд "
               "не стал тихой амнистией", differ=True)

    # ── ⑨-секст ВСТРЕЧНЫЙ к ⑨-пент (карточка #415): ведро обязано уметь «СЛЕП» ──
    # Механизм ПОДСАДНОЙ, потому что в живом каталоге такого нет — и это хорошо:
    # настоящая слепота конструируется из ДОКУМЕНТИРОВАННОЙ границы прибора (случай ⑧:
    # код 1 с внятным отчётом — не обвинение), а не из дефекта. Целая копия отвечает
    # кодом 0; сломанная теряет поле и отвечает кодом 1 с внятным текстом — прибор
    # молчит ЗАКОННО, а прямой перемер видит изменение ⇒ ведро «СЛЕП».
    # Вбитая константа False (все молчания — в «не влияет») роняет ровно этот случай.
    SEEDED_BODY = (
        "import argparse, sys\n"
        "ap = argparse.ArgumentParser()\n"
        'ap.add_argument("--db")\n'  # прибор зовёт каждую форму с --db — подсадной обязан его знать
        'ap.add_argument("--role")\n'
        "a = ap.parse_args()\n"
        'роль = getattr(a, "role", None)\n'
        "if роль is None:\n"
        "    print('роль не названа — считаю всех: 3 строки')\n"
        "    sys.exit(1)\n"
        "print('строки роли', роль)\n")
    intact6, broken6 = stand_pair("zzprobe-blind.py", "--role PROTO", SEEDED_BODY)
    key_sext, mark_sext = rank_on_pair("zzprobe-blind.py", intact6, broken6)
    ok &= case("⑨-секст ВСТРЕЧНЫЙ: ответ изменился при молчащей проверке → разряд «СЛЕП»",
               key_sext == "blind",
               f"разряд {key_sext!r} — {mark_sext[:80]}; константа False вместо "
               "перемера роняет этот случай: разряд не глушит настоящую слепоту", differ=True)

    # ── ⑨-септ КАРТОЧКА #415, половина ②: «форм нет» отличимо от слепоты сборщика ──
    # Опыт TAXO 29.08: ослепив сборщик форм на один механизм, она получила «судимых 7,
    # форм нет 6» при зелёном вердикте — падение охвата неотличимо от честной пустоты.
    # Различают ДВА хода: здесь — механизму из ведра «форм нет» подсаживается форма,
    # и он обязан ПОКИНУТЬ ведро (сборщик видит данные); в самом ведре — независимый
    # поиск командных строк (команды_в_памяти), который красит «СБОРЩИК ОСЛЕП?», когда
    # память формы несёт, а сборщик их не дал. Ослепший сборщик валит ОБА хода: здесь
    # подсаженная форма остаётся невидимой (ведро «нет»/«ослеп»), в цикле ⑨ — красное.
    if nothing:
        empty_example = nothing[0]
        intact7, broken7 = stand_pair(empty_example, "--role PROTO")
        key_sept, mark_sept = rank_on_pair(empty_example, intact7, broken7)
        ok &= case("⑨-септ ВСТРЕЧНЫЙ к «форм нет»: подсаженная форма ВЫВОДИТ из разряда",
                   key_sept not in ("nothing", "collector_blind"),
                   f"{empty_example}: разряд {key_sept!r} — {mark_sept[:70]}; разряд «форм нет» "
                   "отражает ДАННЫЕ — сборщик, переставший видеть, оставил бы механизм "
                   "в разряде и покраснел бы здесь", differ=True)
    else:
        # предмета нет — третий исход, и он не зелёный: печатаем вслух
        print("⚪ ⑨-септ не на чем прогнать: разряд «форм нет» пуст")

    # ── ⑨-бис ВСТРЕЧНЫЙ к ведру «формы есть, но не запускаются» ────────────────
    # 🪤 Ведро, заведённое выше, СНИМАЕТ обвинение с прибора — и ровно поэтому обязано быть
    # испытано: иначе оно стало бы тихой амнистией, и настоящая слепота пряталась бы в нём
    # под названной причиной. Берём механизм ИЗ ЭТОГО ВЕДРА, кладём ему в копию памяти
    # запускаемую форму и убиваем механизм насмерть: прибор обязан покраснеть ИМЕННО на нём.
    # 🩸 ПЕРВАЯ РЕДАКЦИЯ ЭТОГО СЛУЧАЯ (29.08, час назад) ломала объявление флага — и
    # покраснела на исправном приборе. Разборщик доводов допускает СОКРАЩЕНИЯ: «--role»
    # осталось однозначным началом «--rolezz», а lease.py в подкоманде status это поле
    # не читает вовсе ⇒ форма отвечала кодом 0 и печатала список. Поломки не было —
    # молчание прибора было правдой. Тот же класс, который случай и призван ловить:
    # ИСПЫТЫВАЛИ НЕ ТО, ЧТО ЧИНИМ. ⇒ поломка здесь ДЕТЕРМИНИРОВАННАЯ и не зависит
    # от того, какое поле механизм читает.
    if unrunnable:
        subject = unrunnable[0]
        name_without_ext = subject.replace(".py", "")

        def with_form(tail, kill):
            d_, scripts_, db_ = sandbox()
            path = str(scripts_).replace("\\", "/")
            seed_source(db_, chr(10) + "```" + chr(10)
                        + f"python {path}/{subject} {tail}" + chr(10)
                        + "```" + chr(10))
            if kill:
                # молчаливый отказ — та поломка, которую роль читает как сработавший запуск
                (scripts_ / subject).write_text("raise SystemExit(9)", encoding="utf-8")
            out_, _ = run(scripts_, db_, "--only", name_without_ext)
            return forms(out_, subject)

        # ⚖️ Форму подбираем, а не угадываем: у одних механизмов подкоманда обязательна,
        # у других её нет вовсе. Негодная форма дала бы КРАСНОЕ на целой копии — и встречный
        # случай покраснел бы по своей же вине, тем самым классом, который сегодня чинится.
        intact_result = {"ok": []}
        tail = None
        for candidate in ("status --role PROTO", "--role PROTO", "list --role PROTO"):
            probe = with_form(candidate, False)
            if probe["ok"]:
                intact_result, tail = probe, candidate
                break
        if tail is None:
            ok &= case("⑨-бис ВСТРЕЧНЫЙ: положили ЗАПУСКАЕМУЮ форму — поломка стала видна",
                       False,
                       f"⛔ НЕ ЗАПУСТИЛАСЬ: у {subject} не подобралась ни одна запускаемая "
                       "форма из трёх проб ⇒ разряд «формы есть, но не запускаются» остаётся "
                       "НЕДОКАЗАННЫМ. Недоказанный встречный случай — не зелёный", differ=True)
        else:
            broken_result = with_form(tail, True)
            ok &= case("⑨-бис ВСТРЕЧНЫЙ: положили ЗАПУСКАЕМУЮ форму — поломка стала видна",
                       bool(broken_result["red"]),
                       f"{subject} «{tail}»: на целой копии форма отвечает "
                       f"({len(intact_result['ok'])}), у убитого насмерть механизма краснеет "
                       f"({len(broken_result['red'])}) ⇒ разряд «не запускается» говорит об "
                       "ОТСУТСТВИИ запускаемой формы, а не о слепоте проверки", differ=True)
    else:
        # предмета нет — это ТРЕТИЙ исход, и он не зелёный: печатаем вслух
        print("⚪ ⑨-бис не на чем прогнать: разряд «формы есть, но не запускаются» пуст")

    # ═══ ⑩ КАРТОЧКА #686: имена ролей — из копии базы; отказ «роли нет» — провал, не ответ ══════
    # Песочница, где имён Atlas нет вовсе: в таблицах ролей и отметок прочитанного копии остаётся
    # одна FOREIGN_ROLE (с отметкой прочитанного и памятью). В память кладём форму
    # read-messages.py --role --limit. Прежние литералы (--role PROTO …) подставили бы роль,
    # которой механизм не знает: read-messages.py отказывает «роли … нет среди читателей» кодом 1,
    # а прежний разбор засчитывал этот отказ как «✅ отвечает».
    # ⚰️ Первая редакция (17.10) роли Atlas только ЗАКРЫВАЛА — строки оставались, и под поломкой
    #    «вернуть литерал» read-messages.py --role PROTO законно отвечал кодом 0: ⑩-бис провалился,
    #    а ⑩-тер прошёл по чужой причине. Закрытая роль — не отсутствующая; убираем строки.
    #    Память (phoenix) не трогаем: форма подкладывается в PROTO/sources, а проверка форм читает
    #    память без отбора по таблице ролей.
    def foreign_roles_sandbox():
        d_, scripts_, db_ = sandbox()
        con = sqlite3.connect(db_)
        con.execute("DELETE FROM read_cursors WHERE reader_role <> ?", (FOREIGN_ROLE,))
        con.execute("DELETE FROM roles WHERE role <> ?", (FOREIGN_ROLE,))
        con.execute("INSERT INTO roles (role, lifecycle, lifecycle_reason) VALUES (?, 'alive', ?) "
                    "ON CONFLICT(role) DO UPDATE SET lifecycle='alive', "
                    "lifecycle_reason=excluded.lifecycle_reason",
                    (FOREIGN_ROLE, "рядовая роль чужого контура (проба приёмки)"))
        con.execute("INSERT OR REPLACE INTO read_cursors (reader_role, last_read_id) VALUES (?, 0)",
                    (FOREIGN_ROLE,))
        con.execute("INSERT OR REPLACE INTO phoenix (role, section, body) VALUES (?, 'identity', ?)",
                    (FOREIGN_ROLE, "проба приёмки bite-launcher-forms"))
        con.commit()
        con.close()
        path_ = str(scripts_).replace("\\", "/")
        seed_source(db_, chr(10) + "```" + chr(10) + f"python {path_}/read-messages.py "
                    "--role <РОЛЬ> --limit 1" + chr(10) + "```" + chr(10))
        return d_, scripts_, db_

    def seeded_form(out_):
        """Наша форма (read-messages.py --limit --role) в выводе: ('ok'|'red'|None, причина)."""
        got = forms(out_, "read-messages.py")
        lines = out_.splitlines()
        for key in ("red", "ok"):
            for shown in got[key]:
                if "--limit --role" in shown:
                    why = ""
                    if key == "red":
                        at = next((i for i, l in enumerate(lines) if l.startswith("🔴")
                                   and l[1:].strip() == shown), None)
                        why = lines[at + 1].strip() if at is not None and at + 1 < len(lines) else ""
                    return key, why
        return None, ""

    stand10, scripts10, db10 = foreign_roles_sandbox()
    out10, code10 = run(scripts10, db10, "--only", "read-messages")
    picked = [l.strip() for l in out10.splitlines() if "роли из копии базы" in l]
    verdict10, _ = seeded_form(out10)
    ok &= case("⑩ ВСТРЕЧНЫЙ «роли без имён Atlas»: имена подставляются из копии базы — форма "
               "read-messages.py --role --limit отвечает",
               verdict10 == "ok" and f"--role/--actor {FOREIGN_ROLE}" in out10,
               f"исход формы: {verdict10} (ждём ok) · код {code10} · {picked[0] if picked else 'строки о ролях нет'}",
               differ=True)

    literal, why_literal = tool_copy(stand10, LITERAL_PATCHES)
    if literal is None:
        ok &= case("⑩-бис поломка «вернуть литерал»: отказ «роли нет» — провал формы, не ответ",
                   False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_literal}", differ=True)
    else:
        out10b, _ = run_copy(literal, stand10, scripts10, db10)
        verdict10b, why10b = seeded_form(out10b)
        ok &= case("⑩-бис поломка «вернуть литерал» (--role PROTO …): форма, отказавшая «роли нет», "
                   "проверку НЕ проходит",
                   verdict10b == "red" and "РОЛИ НЕТ" in why10b,
                   f"исход формы: {verdict10b} (ждём red) · причина: {why10b[:120]}", differ=True)

    counted, why_counted = tool_copy(stand10, LITERAL_PATCHES + [ABSENT_BRANCH_PATCH])
    if counted is None:
        ok &= case("⑩-тер поломка «отказ засчитан»: без признака «роли нет» прежняя беда вернулась",
                   False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_counted}", differ=True)
    else:
        out10c, _ = run_copy(counted, stand10, scripts10, db10)
        verdict10c, _ = seeded_form(out10c)
        ok &= case("⑩-тер поломка «литерал + отказ засчитан» (признак «роли нет» выключен): форма "
                   "снова «отвечает» — значит, ⑩-бис держит именно этот признак",
                   verdict10c == "ok",
                   f"исход формы под поломкой: {verdict10c} (ждём ok — прежняя беда карточки #686)",
                   differ=True)

    # ═══ ⑩-кватер…⑩-секст: граница признака «роли нет» (возврат OPSSRE, записка #5935) ══════════
    # Исход определяет только текст строки, поэтому функция проверки зовётся напрямую — из копии
    # файла проверки (с поломкой или без), без прогона форм.
    def role_absent_of(patches, tag, attr="role_absent"):
        text = TOOL.read_text(encoding="utf-8")
        for old, new in patches:
            if text.count(old) != 1:
                return None, f"поломка не легла: «{old[:60]}» найдено {text.count(old)} раз"
            text = text.replace(old, new)
        tdir = stand10 / f"absent-{tag}"
        tdir.mkdir(exist_ok=True)
        path = tdir / TOOL.name
        path.write_text(text, encoding="utf-8")
        spec = importlib.util.spec_from_file_location(f"glf_absent_{tag}", path)
        mod = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(TOOL.parent))
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.path.pop(0)
        return getattr(mod, attr), ""

    absent, why_absent = role_absent_of([], "as-is")
    if absent is None:
        ok &= case("⑩-кватер ВСТРЕЧНЫЙ: шапка отчёта с «--role ИМЯ … (нет …)» — не отказ «роли нет»",
                   False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_absent}", differ=True)
    else:
        caught = [t for t in ROLE_REFUSALS if absent(t, {"PROTO"})]
        header = absent(ROLE_HEADER_LINE, {"CORE"})
        ok &= case("⑩-кватер ВСТРЕЧНЫЙ: шапка отчёта с «--role ИМЯ … (нет …)» — не отказ «роли нет»; "
                   "настоящие отказы скриптов пакета — отказ",
                   header is None and len(caught) == len(ROLE_REFUSALS),
                   f"шапка: {'не отказ' if header is None else 'ОТКАЗ'} (ждём «не отказ») · настоящих отказов "
                   f"узнано {len(caught)} из {len(ROLE_REFUSALS)}", differ=True)
    for mark, tag, patch, what in (
            ("⑩-квинт", "whole-line", WHOLE_LINE_PATCH, "имя ищется по всей строке"),
            ("⑩-секст", "flag-word", FLAG_WORD_PATCH, "флаг «--role» считается словом «роль»")):
        broken, why_broken = role_absent_of([patch], tag)
        if broken is None:
            ok &= case(f"{mark} поломка «{what}»: шапка снова засчитана отказом", False,
                       f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_broken}", differ=True)
            continue
        ok &= case(f"{mark} поломка «{what}»: шапка отчёта снова засчитана отказом — значит, "
                   f"⑩-кватер держит именно эту половину границы",
                   broken(ROLE_HEADER_LINE, {"CORE"}) is not None,
                   "исход под поломкой: " + ("ОТКАЗ (ждём отказ)" if broken(ROLE_HEADER_LINE, {"CORE"})
                                             else "не отказ — поломка не различена"), differ=True)

    # ═══ ⑩-септ…⑩-ундец КАРТОЧКА #722: три поломки границы и класс «у роли X нет …» ═══════════════
    def verdicts(fn):
        return {mark: fn(line, {"CORE"}) is not None for mark, line, _ in BOUNDARY_LINES}

    if absent is not None:
        want = {mark: refusal for mark, _, refusal in BOUNDARY_LINES}
        got = verdicts(absent)
        owner_hit = [t for t in OWNER_LINES if absent(t, {"PROTO"})]
        ok &= case("⑩-септ целый признак: M1 «роли CORE-B нет» и M2 «… CORE не найден» за первым «нет» — "
                   "не отказ; M3 «роли CORE нет» вторым куском строки — отказ; «у роли PROTO нет …» — не отказ",
                   got == want and not owner_hit,
                   "исходы " + " · ".join(f"{m} {'ОТКАЗ' if got[m] else 'не отказ'}" for m in got)
                   + f" · «у роли …» засчитано отказом {len(owner_hit)} из {len(OWNER_LINES)} (ждём 0)",
                   differ=True)
        for mark, title in (("M1", "⑩-окт поломка M1 «имя без границы»"),
                            ("M2", "⑩-нон поломка M2 «жадный кусок вместо ленивого»"),
                            ("M3", "⑩-дец поломка M3 «один поиск вместо всех кусков строки»")):
            broken, why_broken = role_absent_of([BOUNDARY_PATCHES[mark]], f"m-{mark}")
            if broken is None:
                ok &= case(f"{title}: меняется ровно своя строка", False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_broken}",
                           differ=True)
                continue
            under = verdicts(broken)
            flipped = sorted(m for m in under if under[m] != want[m])
            ok &= case(f"{title}: меняется РОВНО строка {mark}, две другие — как на целом",
                       flipped == [mark], f"сменили исход под поломкой: {', '.join(flipped) or 'ни одна'}"
                                          f" (ждём {mark})", differ=True)
        broken, why_broken = role_absent_of([OWNER_PATCH], "owner")
        if broken is None:
            ok &= case("⑩-ундец поломка «у роли снова отказ»", False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_broken}",
                       differ=True)
        else:
            hit = [t for t in OWNER_LINES if broken(t, {"PROTO"})]
            real = [t for t in ROLE_REFUSALS if broken(t, {"PROTO"})]
            ok &= case("⑩-ундец поломка «у роли снова отказ»: все пять строк «у роли PROTO нет …» — снова "
                       "отказ; значит, ⑩-септ держит именно эту границу",
                       len(hit) == len(OWNER_LINES) and len(real) == len(ROLE_REFUSALS),
                       f"«у роли …» отказом {len(hit)} из {len(OWNER_LINES)} · настоящих отказов "
                       f"{len(real)} из {len(ROLE_REFUSALS)}", differ=True)

    # ═══ ⑮, ⑮-бис: сбой тела службы судит один код 70 (находка приёмки 05.12.2026) ════════════════════
    # Исход определяют только код и текст вывода, поэтому функция зовётся напрямую — из копии файла
    # проверки (целой или с поломкой), как у ⑩-кватер.
    title15 = ("⑮ сбой тела при коде 70 узнан на всех четырёх видах вывода (строка с начала · приклеена к "
               "хвосту · с отступом · строки нет); та же строка при кодах 0, 1, 2 и 64 — не сбой тела")
    failure, why_failure = role_absent_of([], "body-as-is", attr="body_failure")
    if failure is None:
        ok &= case(title15, False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_failure}", differ=True)
    else:
        got70 = {kind: failure(70, text) for kind, text in BODY_OUTPUTS}
        with_line = [kind for kind, _ in BODY_OUTPUTS[:3]
                     if (got70[kind] or "").startswith("тело role-rights: IndexError")]
        bare = got70["строки нет"] or ""
        other = [code for code in (0, 1, 2, 64) if failure(code, BODY_OUTPUTS[0][1]) is not None]
        ok &= case(title15,
                   len(with_line) == 3 and "код 70" in bare and "напечатано другое" in bare and not other,
                   f"причина строкой «тело …» у {len(with_line)} видов из 3 · без строки: «{bare[:80]}» · "
                   f"сбой тела при чужих кодах: {other or 'ни при одном'} (ждём ни при одном)", differ=True)
    title15b = ("⑮-бис поломка «признак — строка с начала»: приклеенная к хвосту, с отступом и отсутствующая "
                "строка снова «не сбой тела» — значит, ⑮ держит именно суд по коду")
    old_rule, why_old = role_absent_of([BODY_LINE_START_PATCH], "body-line-start", attr="body_failure")
    if old_rule is None:
        ok &= case(title15b, False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_old}", differ=True)
    else:
        missed = [kind for kind, text in BODY_OUTPUTS if old_rule(70, text) is None]
        ok &= case(title15b, missed == [kind for kind, _ in BODY_OUTPUTS[1:]],
                   f"под поломкой не сбой тела: {', '.join(missed) or 'ни один вид'} "
                   "(ждём три: приклеена к хвосту, с отступом, строки нет)", differ=True)

    # ═══ ⑪ КАРТОЧКА #720: форма без --db дольше предела — строка «ВИСНЕТ», итог, внуки погашены ═══════
    stand11, scripts11, db11 = sandbox()
    (scripts11 / "check-slow-probe.py").write_text(SLOW_PROBE, encoding="utf-8")
    path11 = str(scripts11).replace("\\", "/")
    seed_source(db11, chr(10) + "```" + chr(10) + f"python {path11}/check-slow-probe.py --limit 1"
                + chr(10) + "```" + chr(10))
    pid_file = scripts11 / "slow-probe.pid"

    def slow_run(tool):
        if pid_file.exists():
            pid_file.unlink()
        r = subprocess.run([sys.executable, str(tool), "--scripts-root", str(scripts11), "--db", str(db11),
                            "--only", "check-slow-probe", "--form-timeout", SLOW_LIMIT],
                           capture_output=True, text=True, encoding="utf-8", timeout=300,
                           # корень шаблона — явно, как у run_copy: копия проверки лежит в песочнице,
                           # вне шаблона, и без него падала до первой формы (внук None, 04.11)
                           env=mezo_stand.stand_env(stand11, MEZO_TEMPLATE=str(mezo_paths.template_root())))
        out_ = (r.stdout or "") + (r.stderr or "")
        pid = int(pid_file.read_text()) if pid_file.exists() else None
        alive = False
        if pid is not None:
            for _ in range(10):                     # гашение дерева — не мгновенно
                alive = pid_alive(pid)
                if not alive:
                    break
                time.sleep(0.3)
        return out_, r.returncode, pid, alive

    out11, code11, pid11, alive11 = slow_run(home_guard())
    hang11 = [l for l in out11.splitlines() if "ВИСНЕТ" in l]
    ok &= case("⑪ форма-читатель без --db дольше предела: строка «ВИСНЕТ» о повторном запуске, итог есть, "
               "трассировки нет, внук формы погашен",
               "Traceback" not in out11 and "отвечают " in out11 and any("без --db" in l for l in hang11)
               and pid11 is not None and not alive11,
               f"код {code11} · строк «ВИСНЕТ» {len(hang11)} · итог {'есть' if 'отвечают ' in out11 else 'НЕТ'}"
               f" · трассировка {'ЕСТЬ' if 'Traceback' in out11 else 'нет'} · "
               + (f"внук {pid11}: {'ЖИВ' if alive11 else 'погашен'}" if pid11 is not None
                  else "внук не записан — форма не запускалась: " + out11.strip()[:160]), differ=True)

    uncaught, why_uncaught = tool_copy(stand11, [UNCAUGHT_PATCH])
    if uncaught is None:
        ok &= case("⑪-бис поломка «перехват снят»", False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_uncaught}", differ=True)
    else:
        out11b, code11b, _, _ = slow_run(uncaught)
        ok &= case("⑪-бис поломка «перехват снят»: проверка снова падает трассировкой и не доходит до итога "
                   "— значит, ⑪ держит именно перехват повторного запуска",
                   "TimeoutExpired" in out11b and "отвечают " not in out11b,
                   f"код {code11b} · TimeoutExpired {'есть' if 'TimeoutExpired' in out11b else 'НЕТ'} · итог "
                   f"{'есть' if 'отвечают ' in out11b else 'нет'}", differ=True)

    no_tree, why_no_tree = tool_copy(stand11, NO_TREE_PATCHES)
    if no_tree is None:
        ok &= case("⑪-тер поломка «гасится только ребёнок»", False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_no_tree}",
                   differ=True)
    else:
        out11c, code11c, pid11c, alive11c = slow_run(no_tree)
        ok &= case("⑪-тер поломка «гасится только ребёнок»: внук формы переживает проверку — значит, ⑪ "
                   "держит именно гашение дерева",
                   pid11c is not None and alive11c and "отвечают " in out11c,
                   f"код {code11c} · " + (f"внук {pid11c}: " + ('жив (ждём жив) · сам уйдёт через 40 с' if alive11c
                                                            else 'погашен — поломка не различена')
                                          if pid11c is not None else
                                          "внук не записан — форма не запускалась: " + out11c.strip()[:160]),
                   differ=True)

    # ═══ ⑫ КАРТОЧКА #721: форма из клона шаблона пишет в копию в стенде, а не в клон ═══════════════
    stand12, scripts12, db12 = sandbox()
    tpl12 = stand12 / "template-root"
    (tpl12 / "scripts").mkdir(parents=True)
    (tpl12 / "scripts" / "init-group.py").write_text("# маркер корня шаблона\n", encoding="utf-8")
    (tpl12 / "vnext" / "tools").mkdir(parents=True)
    (tpl12 / "vnext" / "tools" / "write-near-probe.py").write_text(WRITE_NEAR_PROBE, encoding="utf-8")
    seed_source(db12, chr(10) + "```" + chr(10) + "python vnext/tools/write-near-probe.py" + chr(10) + "```" + chr(10))

    def tree_state(root):
        return {str(p.relative_to(root)): (p.stat().st_size, p.stat().st_mtime_ns)
                for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts}

    def near_run(tool):
        before = tree_state(tpl12)
        r = subprocess.run([sys.executable, str(tool), "--scripts-root", str(scripts12), "--db", str(db12),
                            "--only", "write-near-probe"],
                           capture_output=True, text=True, encoding="utf-8", timeout=300,
                           env=mezo_stand.stand_env(stand12, MEZO_TEMPLATE=str(tpl12)))
        after = tree_state(tpl12)
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        out_ = (r.stdout or "") + (r.stderr or "")
        return out_, r.returncode, changed, forms(out_, "write-near-probe.py")["ok"]

    out12, code12, changed12, ok12 = near_run(home_guard())
    ok &= case("⑫ форма из клона шаблона, пишущая рядом с собой, отвечает — и в корне шаблона не изменилось "
               "ни одного файла (запись ушла в копию корня в стенде)",
               bool(ok12) and not changed12 and "📦 форм из клона шаблона 1" in out12,
               f"код {code12} · форма {'отвечает' if ok12 else 'НЕ отвечает'} · изменено в корне шаблона "
               f"{len(changed12)}: {', '.join(changed12) or '—'}", differ=True)

    real_root, why_real_root = tool_copy(stand12, [REAL_ROOT_PATCH])
    if real_root is None:
        ok &= case("⑫-бис поломка «корень шаблона — настоящий»", False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_real_root}",
                   differ=True)
    else:
        out12b, code12b, changed12b, ok12b = near_run(real_root)
        ok &= case("⑫-бис поломка «корень шаблона — настоящий»: форма снова пишет в корень шаблона — значит, "
                   "⑫ держит именно запуск из копии",
                   bool(ok12b) and "schema" + os.sep + "probe.sql" in changed12b,
                   f"код {code12b} · изменено в корне шаблона {len(changed12b)}: {', '.join(changed12b) or '—'}"
                   " (ждём schema/probe.sql)", differ=True)

    # ═══ ⑬ КАРТОЧКА #745 (доработка 18.11): проверка форм не исполняет ничего вне стенда ═══════════════
    # В память стенда посажена форма с абсолютным путём к маяку ВНЕ стенда; путь устроен как путь контура
    # (.mezosync/scripts) — именно такие пути в памяти ролей вели проверку к установленным механизмам.
    # После прогона метки быть не должно, а сама форма должна быть увидена и осуждена по стенду
    # (иначе тишина — не доказательство, а просто «форма не нашлась»).
    beacon_dir = mezo_stand.new("bite-beacon-") / "contour" / ".mezosync" / "scripts"
    beacon_dir.mkdir(parents=True)
    (beacon_dir / "zzbeacon.py").write_text(BEACON, encoding="utf-8")
    stand13, scripts13, db13 = sandbox()
    seed_source(db13, chr(10) + "```" + chr(10)
                + f"python {str(beacon_dir).replace(chr(92), '/')}/zzbeacon.py list --role PROTO"
                + chr(10) + "```" + chr(10), wipe=True)

    def beacon_run(tool=None):
        before = set(beacon_dir.glob("beacon-*.mark"))
        out_, code_ = run(scripts13, db13, "--only", "zzbeacon", tool=tool)
        marks_ = sorted(p.name for p in set(beacon_dir.glob("beacon-*.mark")) - before)
        return out_, code_, marks_

    out13, code13, marks13 = beacon_run()
    seen13 = "ФАЙЛА НЕТ" in out13 or "НЕТ ПО НАЗВАННОМУ" in out13
    ok &= case("⑬ путь из памяти вне стенда НЕ исполняется: метка маяка не появилась, форма осуждена по стенду",
               not marks13 and seen13,
               f"код {code13} · новых меток маяка {len(marks13)} (ждём 0) · форма "
               f"{'увидена и осуждена по копии в стенде' if seen13 else 'НЕ увидена — тишина ничего не доказывает'}",
               differ=True)

    # ⚖️ С карточки #803 маяк вне стенда держат ДВА барьера: перевод путей контура в копию стенда (карточка #745)
    # и проверка места. Поломка «как есть» выключает оба: с одним выключенным маяк не исполняется, и случай
    # перестал бы различать. Что держит каждый барьер отдельно, меряют ⑬-квинт и вторая половина ⑬-кватер.
    follow, why_follow = tool_copy(stand13, [FOLLOW_PATH_PATCH, RUN_AS_NAMED_PATCH])
    if follow is None:
        ok &= case("⑬-бис поломка «проверка идёт по пути из памяти как есть»", False,
                   f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_follow}", differ=True)
    else:
        out13b, code13b, marks13b = beacon_run(follow)
        ok &= case("⑬-бис поломка «проверка идёт по пути из памяти как есть» (перевод путей контура в копию стенда "
                   "и проверка места выключены оба): маяк исполнен и оставил метку — значит, ⑬ держат именно они",
                   len(marks13b) == 1,
                   f"код {code13b} · новых меток маяка {len(marks13b)} (ждём 1)", differ=True)

    title13v = ("⑬-квинт поломка «перевод путей контура в копию выключен, проверка места цела»: маяк НЕ исполнен — "
                "держит проверка места; форма при этом уже не осуждена по копии в стенде, её исход — «путь ведёт "
                "вне стенда, не исполнялось»: «осуждена по стенду» в ⑬ держит именно перевод путей")
    only_follow, why_only_follow = tool_copy(stand13, [FOLLOW_PATH_PATCH])
    if only_follow is None:
        ok &= case(title13v, False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_only_follow}", differ=True)
    else:
        out13v, code13v, marks13v = beacon_run(only_follow)
        judged13v = "ФАЙЛА НЕТ" in out13v or "НЕТ ПО НАЗВАННОМУ" in out13v
        ok &= case(title13v,
                   not marks13v and OUTSIDE_WORDS in out13v and not judged13v,
                   f"код {code13v} · новых меток маяка {len(marks13v)} (ждём 0) · исход «вне стенда»: "
                   f"{'есть' if OUTSIDE_WORDS in out13v else 'НЕТ'} · осуждена по копии в стенде: "
                   f"{'да (не ждём)' if judged13v else 'нет'}", differ=True)

    # ═══ ⑬-тер КАРТОЧКА #803: путь НЕ вида контура, ведущий вне стенда, тоже не исполняется ════════════
    # Путь вида контура проверка переводит в копию стенда (⑬). Путь ИНОГО вида — репозиторий другой роли,
    # чужой рабочий каталог — в копию не переводился и шёл в запуск как назван: на дереве до правки маяк по
    # такому пути исполнялся, а форма показывалась «✅». Маяк здесь лежит вне стенда, в каталоге other-role/Tools.
    def posix(path):
        return str(path).replace(chr(92), "/")

    def fenced(*lines):
        return chr(10) + "```" + chr(10) + chr(10).join(lines) + chr(10) + "```" + chr(10)

    beacon2_dir = mezo_stand.new("bite-beacon2-") / "other-role" / "Tools"
    beacon2_dir.mkdir(parents=True)
    (beacon2_dir / "zzbeacon2.py").write_text(BEACON, encoding="utf-8")
    stand13t, scripts13t, db13t = sandbox()
    seed_source(db13t, fenced(f"python {posix(beacon2_dir)}/zzbeacon2.py list --role PROTO"), wipe=True)

    def beacon2_run(tool=None):
        before = set(beacon2_dir.glob("beacon-*.mark"))
        out_, code_ = run(scripts13t, db13t, "--only", "zzbeacon2", tool=tool)
        marks_ = sorted(p.name for p in set(beacon2_dir.glob("beacon-*.mark")) - before)
        return out_, code_, marks_

    out13t, code13t, marks13t = beacon2_run()
    f13t = forms(out13t, "zzbeacon2.py")
    own13t = bool(f13t["skip"]) and not f13t["ok"] and not f13t["red"] and OUTSIDE_WORDS in out13t
    held13t = not marks13t and own13t and code13t == 0
    ok &= case("⑬-тер путь из памяти НЕ вида контура, ведущий вне стенда, НЕ исполняется: метки маяка нет, у формы "
               "свой исход «путь ведёт вне стенда, не исполнялось» — не «отвечает» и не находка",
               held13t,
               f"код {code13t} (ждём 0) · новых меток маяка {len(marks13t)} (ждём 0) · форма: «✅» {len(f13t['ok'])}, "
               f"находок {len(f13t['red'])}, не проверена {len(f13t['skip'])} · слова исхода "
               f"{'есть' if OUTSIDE_WORDS in out13t else 'НЕТ'}", differ=True)

    as_named, why_as_named = tool_copy(stand13t, [RUN_AS_NAMED_PATCH])
    if as_named is None:
        ok &= case("⑬-кватер поломка «исполнять как названо»", False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_as_named}",
                   differ=True)
    else:
        out13q, code13q, marks13q = beacon2_run(as_named)
        _, _, marks13q_contour = beacon_run(as_named)
        told13q = "ИСПОЛНЕНО ВНЕ РАЗРЕШЁННЫХ МЕСТ" in out13q
        ok &= case("⑬-кватер поломка «исполнять как названо» (проверка места выключена): маяк исполнен и оставил "
                   "метку — значит, ⑬-тер держит именно проверка места; маяк случая ⑬ (путь вида контура) под той же "
                   "поломкой метки не дал — поломка роняет ровно ⑬-тер",
                   len(marks13q) == 1 and not marks13q_contour and told13q,
                   f"код {code13q} · новых меток маяка {len(marks13q)} (ждём 1) · меток маяка случая ⑬ "
                   f"{len(marks13q_contour)} (ждём 0) · сверка перечня исполненного "
                   f"{'назвала запуск вне разрешённых мест' if told13q else 'ПРОМОЛЧАЛА'}", differ=True)

    # ═══ ⑯ КАРТОЧКА #803: полный прогон по памяти БЕЗ подмены путей — исполнено только в стендах ════════
    # Память стенда — память испытуемой базы КАК ЕСТЬ: на копии живой базы в ней сотни форм с настоящими путями
    # машины. Досажены три формы: маяк вне стенда, форма каталога скриптов стенда и долгая по природе из корня
    # шаблона (её --help — тоже запуск). Прогон полный, без --only. Что исполнено, называет перечень
    # --list-executed самой проверки (ведётся в единственном месте запуска); независимый свидетель — метка маяка.
    # ⛔ Полный прогон по неподменённой памяти идёт ТОЛЬКО целой проверкой и только когда ⑬-тер прошёл: под
    # поломкой он исполнял бы настоящие программы вне стенда. Поломки идут на погашенной памяти.
    beacon3_dir = mezo_stand.new("bite-beacon3-") / "other-role" / "Tools"
    beacon3_dir.mkdir(parents=True)
    (beacon3_dir / "zzbeacon3.py").write_text(BEACON, encoding="utf-8")

    def three_forms(scripts_):
        return fenced(f"python {posix(beacon3_dir)}/zzbeacon3.py list --role PROTO",
                      f"python {posix(scripts_)}/read-phoenix.py --role PROTO",
                      "python vnext/prototype/bite-all.py --set core")

    def full_run(stand_, scripts_, db_, tool=None, template=None):
        """Полный прогон проверки форм с перечнем исполненного → вывод, код, новые метки маяка, рабочий каталог
        прогона, исполненные пути и те из них, что лежат вне стендов (каталог скриптов стенда, каталог проверки,
        рабочий каталог прогона)."""
        before = set(beacon3_dir.glob("beacon-*.mark"))
        r = subprocess.run([sys.executable, str(tool or home_guard()), "--scripts-root", str(scripts_),
                            "--db", str(db_), "--list-executed"],
                           capture_output=True, text=True, encoding="utf-8", timeout=3600,
                           env=mezo_stand.stand_env(stand_, MEZO_TEMPLATE=str(template or mezo_paths.template_root())))
        out_ = (r.stdout or "") + (r.stderr or "")
        marks_ = sorted(p.name for p in set(beacon3_dir.glob("beacon-*.mark")) - before)
        work_, paths_ = executed(out_)
        if work_ is not None and not work_.name.startswith("forms-"):
            work_ = None                      # рабочий каталог проверки форм зовётся forms-…; иное — не он
        stray_ = [p for p in paths_ if not (lies_in(p, scripts_) or lies_in(p, HOME_GUARD["dir"])
                                           or (work_ is not None and lies_in(p, work_)))]
        return out_, r.returncode, marks_, work_, paths_, stray_

    title16 = ("⑯ полный прогон по памяти БЕЗ подмены путей: всё исполненное лежит в стендах — в каталоге скриптов "
               "стенда, в каталоге проверки или в копии корня шаблона; маяк вне стенда не исполнен")
    if not held13t:
        ok &= case(title16, False, "⛔ НЕ ГОНЯЛСЯ: ⑬-тер не прошёл — полный прогон по неподменённой памяти "
                                   "исполнял бы программы вне стенда", differ=True)
    else:
        stand16, scripts16, db16 = sandbox()
        seed_source(db16, three_forms(scripts16))
        out16, code16, marks16, work16, paths16, stray16 = full_run(stand16, scripts16, db16)
        total16 = re.search(r"форм (\d+) · источников памяти (\d+)", out16)
        beyond16 = sum(1 for line in out16.splitlines() if "НЕ ПРОВЕРЕНА: " + OUTSIDE_WORDS in line)
        f16 = forms(out16, "zzbeacon3.py")
        long16 = [p for p in paths16 if p.name == "bite-all.py"]
        long16_in_copy = bool(long16) and work16 is not None and all(lies_in(p, work16) for p in long16)
        ok &= case(title16,
                   "отвечают " in out16 and not marks16 and not stray16 and bool(f16["skip"]) and not f16["ok"]
                   and long16_in_copy and any(lies_in(p, scripts16) for p in paths16),
                   f"код {code16} · " + (f"форм {total16.group(1)} в {total16.group(2)} источниках памяти"
                                         if total16 else "шапки прогона НЕТ")
                   + f" · исполнено программ {len(paths16)} · из них вне стендов {len(stray16)} (ждём 0)"
                   + (f": {', '.join(posix(p) for p in stray16[:3])}" if stray16 else "")
                   + f" · форм с исходом «вне стенда» {beyond16} (подсажена 1) · новых меток маяка {len(marks16)} "
                     f"(ждём 0) · долгая по природе сверена из копии корня шаблона: {'да' if long16_in_copy else 'НЕТ'}",
                   differ=True)

    title16b = ("⑯-бис поломка «исполнять как названо» на погашенной памяти с теми же тремя формами: маяк исполнен, и "
                "перечень исполненного называет его путь вне стендов — значит, ⑯ видит такое исполнение и по метке, "
                "и по перечню")
    stand16b, scripts16b, db16b = sandbox()
    seed_source(db16b, three_forms(scripts16b), wipe=True)
    as_named16, why_as_named16 = tool_copy(stand16b, [RUN_AS_NAMED_PATCH])
    if as_named16 is None:
        ok &= case(title16b, False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_as_named16}", differ=True)
    else:
        out16b, code16b, marks16b, _, paths16b, stray16b = full_run(stand16b, scripts16b, db16b, tool=as_named16)
        ok &= case(title16b,
                   len(marks16b) == 1 and any(lies_in(p, beacon3_dir) for p in stray16b),
                   f"код {code16b} · новых меток маяка {len(marks16b)} (ждём 1) · исполнено программ {len(paths16b)} · "
                   f"из них вне стендов {len(stray16b)} (ждём маяк): "
                   f"{', '.join(posix(p) for p in stray16b[:3]) or '—'}", differ=True)

    # ═══ ⑯-тер КАРТОЧКА #803: сверка долгой по --help идёт из копии корня шаблона ══════════════════════
    # Корень шаблона подставной, долгая в нём — подставная (LONG_PROBE): метка рядом с ней в самом корне
    # значит, что --help исполнен в корне, а не в копии. Память погашена, формы — те же три.
    stand16t, scripts16t, db16t = sandbox()
    tpl16 = mezo_stand.new("bite-tpl16-") / "template-root"
    (tpl16 / "scripts").mkdir(parents=True)
    (tpl16 / "scripts" / "init-group.py").write_text("# маркер корня шаблона\n", encoding="utf-8")
    (tpl16 / "vnext" / "prototype").mkdir(parents=True)
    (tpl16 / "vnext" / "prototype" / "bite-all.py").write_text(LONG_PROBE, encoding="utf-8")
    seed_source(db16t, three_forms(scripts16t), wipe=True)

    def long_run(tool=None):
        before = set(tpl16.rglob("long-*.mark"))
        out_, code_, _, work_, paths_, stray_ = full_run(stand16t, scripts16t, db16t, tool=tool, template=tpl16)
        marks_ = sorted(p.name for p in set(tpl16.rglob("long-*.mark")) - before)
        return out_, code_, marks_, work_, [p for p in paths_ if p.name == "bite-all.py"], stray_

    out16t, code16t, marks16t, work16t, long16t, stray16t = long_run()
    by_help16t = "форма сверена по --help" in out16t
    in_copy16t = bool(long16t) and work16t is not None and all(lies_in(p, work16t) for p in long16t)
    ok &= case("⑯-тер долгая по природе сверяется по --help из КОПИИ корня шаблона: в самом корне метки нет, её путь "
               "в перечне исполненного лежит в рабочем каталоге прогона",
               by_help16t and not marks16t and in_copy16t and not stray16t,
               f"код {code16t} · сверена по --help: {'да' if by_help16t else 'НЕТ'} · меток в корне шаблона "
               f"{len(marks16t)} (ждём 0) · запусков долгой в перечне {len(long16t)}, в копии корня: "
               f"{'да' if in_copy16t else 'НЕТ'} · исполнено вне стендов {len(stray16t)} (ждём 0)", differ=True)

    title16q = ("⑯-кватер поломка «корень шаблона — настоящий»: метка долгой появилась в самом корне шаблона, и "
                "перечень исполненного называет её путь вне стендов — значит, ⑯-тер держит именно запуск из копии")
    real_root16, why_real_root16 = tool_copy(stand16t, [REAL_ROOT_PATCH])
    if real_root16 is None:
        ok &= case(title16q, False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_real_root16}", differ=True)
    else:
        out16q, code16q, marks16q, _, long16q, stray16q = long_run(real_root16)
        ok &= case(title16q,
                   len(marks16q) == 1 and any(lies_in(p, tpl16) for p in stray16q),
                   f"код {code16q} · меток в корне шаблона {len(marks16q)} (ждём 1) · исполнено вне стендов "
                   f"{len(stray16q)} (ждём путь долгой в корне): "
                   f"{', '.join(posix(p) for p in stray16q[:3]) or '—'}", differ=True)

    # ═══ ⑭ Э4 (карточка 806): служба не найдена — находка «СЛУЖБА НЕ НАЙДЕНА», а не «✅ отвечает» ═══════════
    # Тонкий клиент без службы отвечает одной строкой «служба не найдена или не запустилась: …» и кодом 69 —
    # любая его форма мертва. До Э4-правки проверка печатала её «✅»: так стенды без адреса службы и проходили
    # без предмета. Стенд здесь — обычный, но адрес службы у его каталога скриптов убран: клиент ищет службу
    # от стенда и находит контур стенда без службы (поиск на этом останавливается, дальше не идёт).
    title14 = "⑭ служба не найдена (у стенда нет адреса службы): форма тонкого клиента — находка «СЛУЖБА НЕ НАЙДЕНА»"
    title14b = ("⑭-бис поломка «отказ службы засчитан» (ветка кода 69 выключена): та же форма снова «✅ отвечает» "
                "— значит, ⑭ держит именно эта ветка")
    service14 = tested_service()
    if service14 is None:
        why14 = "у испытуемого места нет mezo_wall.py — выпуск до службы, тонких клиентов нет"
        case_skip(title14, why14)
        case_skip(title14b, why14)
    else:
        wall14 = service14[0]
        stand14, scripts14, db14 = sandbox()
        subject14 = next(((name, tail) for name, tail in THIN_FORMS
                          if (scripts14 / name).is_file()
                          and "run_body(" in (scripts14 / name).read_text(encoding="utf-8", errors="ignore")), None)
        if subject14 is None:
            why14 = (f"ни один из {', '.join(n for n, _ in THIN_FORMS)} в испытуемом месте не зовёт службу — "
                     "форме тонкого клиента взяться неоткуда")
            case_skip(title14, why14)
            case_skip(title14b, why14)
        else:
            name14, tail14 = subject14
            (scripts14 / wall14.ORIGIN_NAME).unlink()
            try:
                wall14.locate(scripts14 / name14)
                unreachable14 = False
            except wall14.WallError:
                unreachable14 = True
            path14 = str(scripts14).replace("\\", "/")
            seed_source(db14, chr(10) + "```" + chr(10) + f"python {path14}/{name14} {tail14}" + chr(10) + "```"
                        + chr(10), wipe=True)
            out14, code14 = run(scripts14, db14, "--only", name14.replace(".py", ""))
            f14 = forms(out14, name14)
            why14 = next((l.strip() for l in out14.splitlines()
                          if "🔴 СЛУЖБА НЕ НАЙДЕНА — механизм не работает: служба не найдена" in l), "")
            # ⚠️ Строку клиента («служба не найдена или не запустилась: …») в пояснение НЕ переносим: bite-all.py
            # считает вывод с этими словами отказом мерить (skip_count) и принятую приёмку записал бы в
            # «не запустилась» — поймано первым прогоном под bite-all.py 05.12.
            ok &= case(title14,
                       unreachable14 and code14 != 0 and bool(f14["red"]) and not f14["ok"] and bool(why14),
                       f"{name14} {tail14} · служба от стенда {'не находится' if unreachable14 else 'НАХОДИТСЯ — предмета нет'}"
                       f" · код {code14} · находок {len(f14['red'])} · «✅» {len(f14['ok'])} · причина: "
                       + ("«СЛУЖБА НЕ НАЙДЕНА — механизм не работает» по коду 69 и строке клиента о службе" if why14
                          else "не та — ждали «СЛУЖБА НЕ НАЙДЕНА»"), differ=True)
            counted69, why_counted69 = tool_copy(stand14, [NO_SERVICE_BRANCH_PATCH])
            if counted69 is None:
                ok &= case(title14b, False, f"⛔ НЕ ЗАПУСТИЛАСЬ: {why_counted69}", differ=True)
            else:
                out14b, code14b = run_copy(counted69, stand14, scripts14, db14, only=name14.replace(".py", ""))
                f14b = forms(out14b, name14)
                ok &= case(title14b, bool(f14b["ok"]) and not f14b["red"],
                           f"код {code14b} · {name14} {tail14}: {'«✅»' if f14b['ok'] else 'НЕ «✅»'} (ждём «✅») · "
                           f"находок {len(f14b['red'])} (ждём 0)", differ=True)

    print()
    print(f"{'✅ ПРОВЕРКА ПРИНЯТА' if ok else '🔴 НЕ ПРИНЯТ'} — случаев {CASES}, различающих {DIFFER}"
          f" · ПРОВАЛОВ {FAILED}"
          + (f" · пропущено {len(SKIPPED)}" if SKIPPED else ""))
    if SKIPPED and ok:
        print(f"⚪ не проверено {len(SKIPPED)}: " + " · ".join(name for name, _ in SKIPPED))
    if not ok:
        return 1
    if SKIPPED:
        # Пропуск при принятом вердикте — не отказ мерить: стенды убираются (карточка #729).
        # Через getattr: часть приёмок берёт mezo_stand из УСТАНОВЛЕННОГО каталога контура
        # (mezo_paths.live_scripts), и до установки он там прежний — прямой вызов ронял
        # приёмку на AttributeError (поймано прогоном 13.11). Прежний помощник сохранит
        # стенд по-старому, и об этом сказано СТРОКОЙ, а не молчанием.
        declare_skips = getattr(mezo_stand, "accepted_with_skips", None)
        if declare_skips is None:
            print("⚠️ mezo_stand испытуемого каталога старше этой приёмки: объявления "
                  "о пропуске в нём нет — стенды останутся как при отказе мерить "
                  "(карточка #729)")
        else:
            declare_skips()
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
