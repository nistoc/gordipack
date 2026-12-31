#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ОДНА КОМАНДА НА ВСЕ ПРИЁМКИ: зовёт каждый bite-*.py рядом с собой и печатает таблицу.

Зачем. Приёмка, которую надо вспомнить и позвать поимённо, не зовётся. Замер контура:
ручка `--task` существовала всегда и не была позвана НИ РАЗУ за 1724 записки. У постоянных
проверок такой запускатель есть (`guard-all.py`), у приёмок не было — и потому в паке
пролежала СТАРАЯ редакция одной из них, красневшая на верном коде, пока её не сверили руками.

⚖️ ТРИ ИСХОДА, А НЕ ДВА — и это главное свойство этой программы.
  ✅ зелёный ...... свойство держится
  🔴 красный ...... свойство сломано
  ⚠️ НЕ ЗАПУСТИЛАСЬ  приёмке нужен контур/база/аргументы, которых здесь нет
«Не запустилась» НЕ ЕСТЬ «зелёная». Сваливать их вместе — значит печатать «всё чисто» там,
где не проверено ничего: это ложный ноль, самый дорогой сорт вранья механизма.
  ✅ принята, пропущено N — приёмка приняла себя, а N её случаев проверить было не на чем
                    (карточка #760). Это НЕ отказ мерить: в «не проверено» не считается и код 2 не даёт.
  Исходы дошли и до КОДА ВЫХОДА набора (карточка #759): есть сломанные — 1 (сильнее «не запустилась»);
  сломанных нет, но есть не запустившиеся — 2; всё прошло (в том числе «принята с пропуском») — 0.

⛔ Живую базу приёмки открывают сами и по своим правилам; эта программа только зовёт их.

--set core — не все приёмки, а набор ядра по списку core-bites.txt: строка на приёмку с числами
прогона против чисел «было» из списка (этап Э6, карточка #680; разбор — у CORE_LIST ниже).

--outside-ci — приёмки вне CI: все bite-*.py каталогов scripts/, vnext/prototype/, vnext/tools/ пакета, кроме
названных в шагах run: файлов .github/workflows. Исход — по коду выхода; код 2 с выводом делится по приметам вывода
на «принята, часть случаев не проверена» и отказ среды (outside_ci_outcome); известные непроходящие — в перечне
vnext/prototype/known-dead-bites.tsv со сроком; свой бюджет времени (--budget-minutes) и файл итога (--summary-file).
Разбор — у OUTSIDE_CI_DIRS ниже. Обычный режим этим ключом не меняется ни в одном исходе.
"""
import argparse
import datetime
import os
import re
import subprocess
import sys
import tempfile
import time
import mezo_paths  # пути машины выводятся, не впечатаны (#153)

HERE = os.path.dirname(os.path.abspath(__file__))

# ═══ ВЫБОР ИСПЫТУЕМОЙ КОПИИ (карточка #146) ═══
# 🪤 ПОВОД. Приёмки испытывали ЖИВЫЕ механизмы, а зелёный прогон читался как «шаблон цел».
# Рычаг у приёмок был (mezo_target + переменные среды), но набор про него НЕ ЗНАЛ: прогон
# «по шаблону» набирался рукой, то есть существовал как намерение, а не как механизм.
# ⚖️ Умолчание — ЖИВОЙ контур: тот, кто просто позвал набор, получает привычное поведение.
# ⚰️ Здесь стояло LIVE_SCRIPTS = str(mezo_paths.live_scripts()) — строка УРОВНЯ МОДУЛЯ.
# Снято 2026-11-13 по карточке #682: набор, запущенный ИЗ КОПИИ пакета, умирал «контейнер
# группы НЕ НАЙДЕН» ещё до разбора своих аргументов, то есть испытуемую копию нельзя было
# даже НАЗВАТЬ (замер 19:35 UTC). Тот же класс чинился в mezo_target:23 этой же карточкой.
_LIVE_CACHE = None


def live_scripts_str() -> str:
    """Живой каталог инструментов — строкой, лениво и один раз.

    Не нашёлся — пустая строка, а не падение: набору живой каталог нужен лишь для слова
    «live» и для решения «ставить ли запрет займа», и ни то ни другое не повод уронить
    прогон по НАЗВАННОЙ копии (карточка #682).
    """
    global _LIVE_CACHE
    if _LIVE_CACHE is None:
        try:
            _LIVE_CACHE = str(mezo_paths.live_scripts())
        except SystemExit:
            _LIVE_CACHE = ""
    # живой-каталог-умышленно: это умолчание ключа --target; копию набор называет приёмкам сам, переменной
    return _LIVE_CACHE


TEMPLATE_SCRIPTS = os.path.normpath(os.path.join(HERE, "..", "..", "scripts"))


def resolve_target(word: str) -> str:
    if word == "live":
        live = live_scripts_str()
        if not live:
            # выход текстом оставлен: прогон --outside-ci ловит этот SystemExit и печатает причину из текста e.code
            sys.exit("⛔ НЕ ЗАПУСТИЛАСЬ: просили прогон по ЖИВОМУ контуру (--target live),"
                     " а живого контура отсюда не видно.\n"
                     "   Задай MEZO_CONTAINER=<контейнер> либо назови каталог прямо"
                     " (--target <путь>). Код 2 — это отказ, а не провал (карточка #682).")
        return live
    return {"template": TEMPLATE_SCRIPTS}.get(word, word)


def env_for(target: str, laid_out: bool = False) -> dict:
    """Окружение прогона. ⛔ Для НЕ-живой копии ставится запрет молчаливого займа:
    без него приёмка, не нашедшая файл в шаблоне, тихо возьмёт его из живого — и прогон
    «по шаблону» на деле проверит оригинал (ровно дефект, ради которого всё заведено).
    laid_out — копию разложил контуром сам набор (lay_out_contour).
    MEZO_CONTAINER вызывающего снимается у ЛЮБОЙ не-живой цели — и у разложенной набором, и у копии,
    которая уже лежит контуром (own_contour): контур испытуемые находят по признаку, как на живом."""
    env = dict(os.environ)
    env["MEZO_SCRIPTS_ROOT"] = target
    live = live_scripts_str()
    # Живого контура отсюда не видно ⇒ целью заведомо названа КОПИЯ, и запрет займа ставится:
    # сравнивать не с чем, а молчаливый заём из живого и есть дефект, ради которого всё это.
    same_as_live = bool(live) and (os.path.normcase(os.path.abspath(target))
                                   == os.path.normcase(os.path.abspath(live)))
    if not same_as_live:
        env["MEZO_FORBID_LIVE"] = "1"
    else:
        env.pop("MEZO_FORBID_LIVE", None)
    if laid_out or not same_as_live:
        # Урок 13.09 (mezo_paths.mezo_root): копия с MEZO_CONTAINER живого записала meta Atlas.
        # Среда стоит ПЕРВОЙ в container_root — унаследованная увела бы испытуемых мимо стенда.
        # То же у копии, которая уже лежит контуром: набор её не раскладывает, а с переменной
        # вызывающего её испытуемые ушли бы в ЕГО контейнер. Запрет займа этого не закрывает:
        # он про скрипты, а не про контейнер.
        env.pop("MEZO_CONTAINER", None)
    return env


# ═══ КОПИЯ БЕЗ СВОЕГО КОНТУРА (находка PROTO, записка #5838; карточка #680) ═══
# 🪤 ПОВОД. Прогон «--target template» по клону пакета 12.10 17:19–17:49 UTC: держится 170 · сломано 23 ·
# не проверено 6 из 199, и у тех же 29 приёмок исход тот же на прежнем коде. Скрипты клона лежат
# в <клон>/scripts, а не в <контейнер>/.mezosync/scripts рядом с базой: испытуемые не находят контур
# («контейнер группы НЕ НАЙДЕН»), а приёмки, берущие базу рядом с испытуемыми (<скрипты>/../mezosync.db),
# брали пустой файл корня клона. Набор красил это «СЛОМАНО» — не поломки, а нечем мерить.
# ⇒ Копию без своего контура набор раскладывает контуром сам, во временном каталоге:
#     <стенд>/.mezosync/scripts ......... копия испытуемых (байт в байт, без __pycache__)
#     <стенд>/.mezosync/mezosync.db ..... согласованная копия живой базы (резервное копирование sqlite3)
#     <стенд>/.mezosync/local/paths.json  файл путей живого БЕЗ ключа container
# Живой контур не трогается: испытуемые находят стенд по признаку .mezosync/mezosync.db и пишут в копию.
# ⚖️ Испытуется по-прежнему код копии — подпись называет и копию, и стенд.


def own_contour(target: str) -> bool:
    """Лежит ли испытуемый каталог контуром: <контейнер>/.mezosync/scripts рядом с НЕпустой базой."""
    parent = os.path.dirname(os.path.abspath(target))
    db = os.path.join(parent, "mezosync.db")
    return os.path.basename(parent) == ".mezosync" and os.path.isfile(db) and os.path.getsize(db) > 0


def lay_out_contour(target: str):
    """Разложить копию испытуемых контуром во временном каталоге. (стенд, его скрипты, что сделано)."""
    import json
    import shutil
    import mezo_stand  # согласованная копия базы (карточка #505)
    stand = tempfile.mkdtemp(prefix="bite-all-contour-")
    mz = os.path.join(stand, ".mezosync")
    scripts = os.path.join(mz, "scripts")
    shutil.copytree(target, scripts, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    live_db = mezo_paths.live_db()
    mezo_stand.snapshot_db(live_db, os.path.join(mz, "mezosync.db"))
    words = [f"скрипты — копия {target}", f"база — копия {live_db}"]
    # 🪤 17.10 (разбор провала bite-shift-end.py под раскладкой): save-phoenix.py и соседи ищут
    # проверки (guard-shift-end.py, guard-phoenix-volume.py, memory-records.py) относительно СВОЕГО
    # файла — vnext_tool(), четыре места. В клоне их находит <клон>/vnext/prototype; перенесённые
    # в <стенд>/.mezosync/scripts скрипты соседей теряли, и шесть случаев падали «файла нет».
    # ⇒ Соседей копии кладём туда же, где их ищет четвёртое место: <стенд>/vnext/prototype.
    # local.paths не берём: старый файл путей увёл бы испытуемых в живой контур.
    proto = os.path.join(os.path.dirname(os.path.abspath(target)), "vnext", "prototype")
    if os.path.isdir(proto):
        shutil.copytree(proto, os.path.join(stand, "vnext", "prototype"),
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "local.paths"))
        words.append(f"соседние проверки — копия {proto}")
    paths_file = mezo_paths.local_dir(live_db) / "paths.json"
    if paths_file.is_file():
        data = json.loads(paths_file.read_text(encoding="utf-8-sig"))
        data.pop("container", None)
        os.makedirs(os.path.join(mz, "local"))
        with open(os.path.join(mz, "local", "paths.json"), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        words.append(f"файл путей — {paths_file.as_posix()} без ключа container")
    wall_word = lay_out_wall(target, scripts, mz)
    if wall_word:
        words.append(wall_word)
    return stand, scripts, words


def lay_out_wall(target: str, scripts: str, mz: str):
    """Поставить в стенд службу копии — тем же установщиком, что ставит её в контур. → слово о сделанном или None.

    🪤 02.12 (этап Э4, карточка #806; полный прогон по дереву ветки 21:11–22:30 UTC). Тонкие клиенты (set-rule.py,
    owner-word.py) зовут службу и ищут её как в живом контуре: <стенд>/.mezosync/wall/current.txt. Стенд без
    службы отвечал им кодом 69, и приёмки, зовущие клиента из стенда, выходили «СЛОМАНО» — не поломки, а нечем
    мерить (тот же класс, что у копии без своего контура выше).
    ⇒ Службу берём из дерева копии (готовая сборка или dotnet — решает установщик) и пишем её отпечаток в meta
    копии базы, как пишет установка: иначе проверка службы в стенде провалится на чужом отпечатке.
    None — выпуск без службы (рядом с испытуемыми нет mezo_wall.py). Отказ установщика — исключение наверх:
    набор без службы мерил бы клиентов отказом, а это не замер."""
    wall_py = os.path.join(scripts, "mezo_wall.py")
    if not os.path.isfile(wall_py):
        return None
    import importlib.util
    import sqlite3
    spec = importlib.util.spec_from_file_location("mezo_wall_laid_out", wall_py)
    wall = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = wall
    spec.loader.exec_module(wall)
    service = wall.tree_service_dir(target)
    if service is None:
        return "служба — в дереве копии её исходников нет: в стенд НЕ поставлена, клиенты ответят отказом"
    # commit не называем: стенд собран из рабочего дерева как есть, оно может отличаться от любого коммита
    exe = wall.install(service, os.path.join(mz, "wall"), commit=None, log=lambda *_a, **_k: None)
    wall.client_sees(scripts, exe)
    digest = wall.source_digest(service)
    con = sqlite3.connect(os.path.join(mz, "mezosync.db"))
    try:
        con.execute("INSERT INTO meta (key, value) VALUES ('wall_digest', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (digest,))
        con.commit()
    finally:
        con.close()
    return f"служба — сборка {digest[:wall.DIGEST_SHORT]} из {service.as_posix()}, отпечаток записан в meta копии базы"


# Приметы того, что приёмка не сломана, а не смогла начаться. Ищем в выводе.
CANT_START = (
    "no such file", "не найден", "unable to open database", "no such table",
    "usage:", "the following arguments are required", "modulenotfounderror",
    "нет базы", "не найдена база", "can't open file",
)
# 🪤 ПРИМЕТА ЦЕЛЫМ СЛОВОМ (возврат карточки #659 по ①, находка COORD 26.09, записка #5398).
# Подстрока «не найден» совпадала с «не найдено (ждали …)» — обычной строкой СЛУЧАЯ приёмки
# поиска по памяти, — и настоящий провал с кодом 1 печатался как «не запустилась»: живой
# итог по сути был «сломано 2», а читался «сломано 1». ⇒ За приметой не может идти буква.
CANT_START_RE = re.compile(
    "|".join(re.escape(m) + r"(?![a-zа-яё])" for m in CANT_START), re.IGNORECASE)
# 🪤 ВТОРОЙ ВОЗВРАТ (находка COORD 26.09 21:28 UTC, записка #5403): и целым словом примета
# стоит в тексте СЛУЧАЯ — «ответ снова не найден» у bite-bridge-own-letters.py, — и провал
# её случая ⑤ на новом контуре печатался «не запустилась». Замер на выводах провалов свежего
# контура: из 7 «не запустилась» у 6 были напечатанные случаи. ⇒ Примета судит только вывод,
# где приёмка НЕ напечатала ни одного своего случая (строка, начатая ✅ или 🔴): напечатала —
# значит, запустилась и мерила, и код 1 — провал, а не незапуск.
CASE_LINE_RE = re.compile(r"^\s*(?:✅|🔴)\s", re.MULTILINE)


def exercised(where: str, names) -> set:
    """Какие МЕХАНИЗМЫ набор реально испытывает — ЗАМЕРОМ по коду приёмок, не списком.

    🪤 ПОВОД, найденный при первой же нарочной поломке (09.08 20:00 UTC). Я сломал в копии
    `set-rule.py` и получил «держится 36, сломано 0» — прогон по копии выглядел зелёным
    при полностью убитом механизме. Причина не в наборе: этот механизм не испытывает
    НИКТО. Через резолвер зовутся четыре из сорока пяти.
    🎯 ⇒ Зелёный прогон «по образцу» без этой строки читается как «образец цел», а значит
    ровно то, чего мы избегаем: ложный ноль. Граница набора обязана печататься рядом с числом.
    """
    import re
    pat = re.compile(r'script\(\s*["\']([a-z0-9_.-]+\.py)["\']', re.I)
    found = set()
    for n in names:
        try:
            found |= set(pat.findall(
                open(os.path.join(where, n), encoding="utf-8", errors="replace").read()))
        except OSError:
            pass
    return found


def bites(where: str, only: str):
    names = sorted(f for f in os.listdir(where)
                   if f.startswith("bite-") and f.endswith(".py") and f != os.path.basename(__file__))
    return [n for n in names if not only or only in n]


# 🪤 ПРОПУСК ВНУТРИ ПРИНЯТОЙ ПРИЁМКИ (карточка #760). Приёмка bite-launcher-forms печатает
# «ПРОВЕРКА ПРИНЯТА — … · пропущено 1» и выходит кодом 2 (так принято с карточки #729: «принята,
# но часть случаев не проверена»). Набор видел код 2 и красил её «не запустилась» — два вердикта
# об одном прогоне. ⇒ Признак пропуска — число после «пропущено» / «не проверено» в ХВОСТЕ вывода:
#   код 0 — достаточно числа (приёмка приняла себя, и так же её видели прежде);
#   код 2 — число обязано стоять в строке, где сказано «ПРИНЯТ» (не «НЕ ПРИНЯТ»), и в выводе не должно
#           быть «НЕ ЗАПУСТИЛАСЬ»: настоящий отказ мерить (код 2 без «принята») остаётся отказом.
# Другие коды (1 и прочие) пропуском не бывают.
# 🪤 ЧИСЛО — ТОЛЬКО ИЗ СОБСТВЕННОГО ИТОГА ПРИЁМКИ (карточка #806, 05.12.2026). Прежде годилось ЛЮБОЕ число
# в десяти последних строках, и набор подписывал «принята, пропущено N» три приёмки, которые ничего
# не пропускали: число стояло в ЦИТАТЕ — в подробности случая («…прогон дал 34 против «сломано 2,
# не проверено 7»» у bite-copy-asymmetry, строки подложенных приёмок у bite-all-verdict) или в итоге
# испытуемого инструмента, напечатанном ВЫШЕ приговора самой приёмки («ИТОГ: … пометок о снятии
# пропущено 1» у bite-memory-section-refs). ⇒ Собственный итог — последняя строка БЕЗ ОТСТУПА,
# где стоит приговор («ПРИНЯТ…», в том числе «НЕ ПРИНЯТ…») или которая начинается словом «ИТОГ»
# (значок перед ним допустим), и строки «⚪ …» без отступа ПОСЛЕ неё. Подробности случаев печатаются
# с отступом, итог чужого инструмента стоит выше приговора — в счёт не идут. Приговора в хвосте
# нет вовсе — годятся только строки «⚪ …» без отступа.
# ⚖️ Граница: приёмка, чей приговор стоит выше десяти последних строк, судится по тому, что в хвосте
# осталось; число строк хвоста этой правкой не менялось.
SKIP_RE = re.compile(r"(?:пропущено|не проверено)\s+(\d+)", re.IGNORECASE)
ACCEPTED_RE = re.compile(r"(?<!НЕ )ПРИНЯТ")
OWN_VERDICT_RE = re.compile(r"ПРИНЯТ|^[^\w\s]*\s*ИТОГ\b")
SKIP_TAIL_LINES = 10


def own_summary(out: str) -> list:
    """Собственные итоговые строки приёмки из хвоста её вывода: строка приговора и «⚪ …» после неё."""
    tail = [l for l in out.splitlines() if l.strip()][-SKIP_TAIL_LINES:]
    flush = [(i, l) for i, l in enumerate(tail) if not l[:1].isspace()]
    last = max((i for i, l in flush if OWN_VERDICT_RE.search(l)), default=-1)
    return [l for i, l in flush if i == last or (i > last and l.startswith("⚪"))]


def skip_count(code: int, out: str) -> int:
    """Сколько случаев принятая приёмка пропустила (0 — пропуска нет или это не принятая приёмка)."""
    if code not in (0, 2):
        return 0
    for line in reversed(own_summary(out)):
        m = SKIP_RE.search(line)
        if not m or int(m.group(1)) == 0:
            continue
        if code == 2 and (not ACCEPTED_RE.search(line) or "НЕ ЗАПУСТИЛАСЬ" in out.upper()):
            continue
        return int(m.group(1))
    return 0


def verdict(code: int, out: str):
    low = out.lower()
    skipped = skip_count(code, out)
    if skipped:
        return "✅", f"принята, пропущено {skipped}"
    # Код 2 — ОТКАЗ МЕРИТЬ (дисциплина трёх исходов): «испытуемого нет» не есть «сломано».
    # Поймано 09.08 20:10: приёмка честно сказала «испытуемого нет» кодом 2, а набор
    # покрасил её «СЛОМАНО» — то есть перевёл отказ мерить в приговор механизму.
    if code == 2:
        return "⚠️", "не запустилась (отказ мерить, код 2)"
    if code != 0 and CANT_START_RE.search(low) and not CASE_LINE_RE.search(out):
        return "⚠️", "не запустилась"
    return ("✅", "свойство держится") if code == 0 else ("🔴", "СЛОМАНО")


# 🪤 ПОДПАПКА НА ПРОГОН (карточка #738, 2026-10-31). Прежде все прогоны клали копии провалов
# в одну папку %TEMP%/bite-all-failures: затереть друг друга они могли только в одну и ту же
# секунду, но разбирать было нечем — по файлу не видно, какой прогон его оставил, а два
# прогона разом перемешивали свои провалы. Имя подпапки — час запуска по UTC и номер
# процесса: оно задаётся ОДИН раз на прогон, поэтому все провалы прогона лежат вместе.
RUN_DIR_NAME = time.strftime("%Y%m%d-%H%M%S", time.gmtime()) + f"-{os.getpid()}"


def save_failure(name: str, out: str) -> None:
    # 🪤 ПОЛНЫЙ ВЫВОД УПАВШЕЙ ПРИЁМКИ СОХРАНЯЕТСЯ, А НЕ ОБРЕЗАЕТСЯ ДО ХВОСТА.
    # Повод — карточка #150, замер 2026-08-09: общий набор даёт редкий отказ (1 из 7
    # прогонов) на НЕИЗМЕННОМ коде, а в одиночку тот же укус зелёный 8 из 8.
    # Хвоста в шесть строк хватает, чтобы УВИДЕТЬ отказ, и не хватает, чтобы РАЗОБРАТЬ:
    # какое из свойств не выполнилось, видно только в теле вывода.
    # ⇒ Редкое событие нельзя ловить руками: к моменту, когда оно случится, окно
    #   вывода уже уедет. Механизм обязан его ЗАПОМНИТЬ — иначе разбор стоит ожидания.
    try:
        fail_dir = os.path.join(tempfile.gettempdir(), "bite-all-failures", RUN_DIR_NAME)
        os.makedirs(fail_dir, exist_ok=True)
        stamp = str(int(time.time()))
        path = os.path.join(fail_dir, f"{name}.{stamp}.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(out)
        print(f"        📄 полный вывод сохранён: {path}")
    except OSError as e:
        # ⚖️ Отказ сохранения НЕ роняет прогон и НЕ молчит: молчащая страховка
        #    неотличима от сработавшей.
        print(f"        ⚠️ вывод сохранить не удалось: {e}")


def print_tail(out: str, full: bool = False) -> None:
    # 🪤 Карточка #760: справка обещала «вывод целиком», а печатались шесть строк — у приёмки с длинным
    # выводом итоговой строки с числом случаев не было видно. full=True (--verbose) печатает всё;
    # без него — прежний хвост из шести непустых строк.
    if full:
        tail = out.rstrip().splitlines()
    else:
        tail = [l for l in out.strip().splitlines() if l.strip()][-6:]
    for line in tail:
        print(f"        {line}")


def finish_stand(stand, keep: bool) -> None:
    if not stand:
        return
    if keep:
        print(f"📂 контур копии сохранён для осмотра: {stand} — уберёт срок хранения стендов")
    else:
        import mezo_stand
        mezo_stand.remove_tree(stand)   # не убрался — строка в выводе (карточка #817)


# ═══ НАБОР ЯДРА ПО СПИСКУ: --set core (этап Э6, карточка #680) ═══
# 🪤 ПОВОД. Приёмки ядра переведены на подставную базу (mezo_stand.empty_db), чтобы итог не зависел от строк
# контура: у Atlas, AIA и onto одна версия пакета обязана давать одни числа. Сличать их надо ОДНОЙ командой, а
# --only отбирает по подстроке имени, не по списку, и не знает, что каждая приёмка печатала до перевода.
# ⇒ --set core берёт список core-bites.txt из каталога приёмок, гонит каждую по одной и печатает строку:
#   «было» из списка (код · ✅ · 🔴) · «стало» — те же три числа прогона · совпало или РАЗОШЛОСЬ.
# Условия — те же, при которых сняты числа «было» (bite-core-fixture.py --run): вывод в utf-8, рабочий
# каталог — каталог приёмок, ✅ и 🔴 считаются только в stdout.
# ⚖️ Граница: строка несёт три числа прогона, а не «сколько случаев ловит нарочная поломка» — это прогоном
# не меряется. И одинаковые числа у двух контуров не значат одинаковых строк вывода — только одинаковый счёт.
CORE_LIST = "core-bites.txt"
CORE_GROUPS = {"Г1", "Г2", "Г3", "Г2+Г3", "Г4"}
CORE_STATES = {"done", "wait", "own"}
# bite-memory-volume.py шла 24 мин (Р1, 18.10 UTC) — потолка 300 с хватило бы не всем
CORE_TIMEOUT = 1800
# 300 → 600 с шагом 8б карточки 806: сборка контура стала включать отказ записи мимо службы (шаг и проба, ≈2 с на
# сборку), и приёмки со множеством сборок вышли за 300 с, оставаясь исправными: bite-update-tools-rev.py — 383 с
# (37 из 37), bite-guard-skip.py — 294 с (30 из 30), замер 03.12.2026 поодиночке. Потолок ловит зависшую приёмку,
# а не медленную; запас — примерно вдвое от самой долгой исправной
NORMAL_TIMEOUT = 600
# Приёмки, которым общего потолка заведомо мало: имя → свой потолок, сек. Основание — замер, а не запас на
# глаз: bite-guard-verify-line.py идёт 998 с без нагрузки и 1494 с под нагрузкой (замер приёмщика, 05.12.2026) —
# под потолком 600 с она не запускалась бы никогда, а под 1800 с набора ядра — на гружёной машине.
# bite-owner-word-hour.py — 49 случаев и 227 нарочных поломок, почти всё время — запуски Python: 945 с в Windows на
# GitHub (30.12.2026); на занятой машине её меньший прежний состав шёл до 1039 с (23.12.2026).
# Свой потолок — нижняя граница для потолка ПО УМОЛЧАНИЮ. Потолок, названный ключом --timeout, — выбор
# зовущего: он действует на все приёмки как назван, и на долгие тоже.
LONG_BITES = {"bite-guard-verify-line.py": 3600, "bite-owner-word-hour.py": 3600}


def ceiling_for(name: str, timeout: int, named: bool) -> int:
    """Потолок одной приёмки, сек: названный ключом — как назван; по умолчанию — не ниже своего из LONG_BITES."""
    return timeout if named else max(timeout, LONG_BITES.get(name, 0))


def core_set(where: str):
    """Список приёмок ядра из <where>/core-bites.txt: ([(имя, состояние, было)], [неверные строки]).
    Разбор — как у bite-core-fixture.py (⑫); есть ли файл, судит прогон: строкой «файла нет»."""
    entries, broken = [], []
    with open(os.path.join(where, CORE_LIST), encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    for i, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split()
        if (len(parts) != 6 or parts[1] not in CORE_GROUPS or parts[2] not in CORE_STATES
                or not all(re.fullmatch(r"-?\d+", p) for p in parts[3:])):
            broken.append(f"строка {i}: {line.strip()[:80]}")
            continue
        entries.append((parts[0], parts[2], tuple(int(p) for p in parts[3:])))
    return entries, broken


def run_core_set(entries, where: str, env: dict, timeout: int, verbose: bool, named: bool = False) -> int:
    """Прогнать набор ядра по одной. Код: 0 — всё совпало · 1 — есть РАЗОШЛОСЬ · 2 — расхождений нет,
    но не запустилась хоть одна (сверять не с чем: это не «совпало»)."""
    env = dict(env)
    env["PYTHONIOENCODING"] = "utf-8"
    matched = diverged = stuck = 0
    for name, _state, want in entries:
        path = os.path.join(where, name)
        head = f"{name:40} было {want[0]} · {want[1]} · {want[2]}"
        limit = ceiling_for(name, timeout, named)
        if not os.path.isfile(path):
            print(f"⚠️  {head} · не запустилась: файла нет")
            stuck += 1
            continue
        started = time.monotonic()
        try:
            r = subprocess.run([sys.executable, path], capture_output=True, text=True, encoding="utf-8",  # env: caller — среда приходит параметром: её строит env_for (цель, запрет займа, MEZO_CONTAINER снята у не-живой цели)
                               errors="replace", timeout=limit, env=env, cwd=where)
        except subprocess.TimeoutExpired:
            print(f"⚠️  {head} · не запустилась: потолок {limit} с")
            stuck += 1
            continue
        took = time.monotonic() - started
        stdout = r.stdout or ""
        out = stdout + (r.stderr or "")
        got = (r.returncode, stdout.count("✅"), stdout.count("🔴"))
        same = got == want
        if same:
            mark, word = "✅", "совпало"
            matched += 1
        elif verdict(r.returncode, out)[0] == "⚠️":
            mark, word = "⚠️", "не запустилась"
            stuck += 1
        else:
            mark, word = "🔴", "РАЗОШЛОСЬ"
            diverged += 1
        print(f"{mark}  {head} · стало {got[0]} · {got[1]} · {got[2]} · {word} · {took:.0f} с")
        if verbose or not same:
            print_tail(out, full=verbose)
        if not same:
            save_failure(name, out)
    print("-" * 78)
    print(f"совпало {matched} · разошлось {diverged} · не запустилось {stuck} — из {len(entries)} "
          f"по списку {os.path.join(where, CORE_LIST)}")
    if stuck:
        print("⚠️  «не запустилось» — это НЕ «совпало»: числа этой приёмки сверить не с чем.")
    return 1 if diverged else (2 if stuck else 0)


# ═══ РЕЖИМ «ПРИЁМКИ ВНЕ CI»: --outside-ci ═══
# 🪤 ПОВОД. В CI идёт малая часть приёмок пакета; остальные никто не запускает, и непроходящая приёмка лежит
# незамеченной: дважды находили приёмку, которая давно не проходила. ⇒ Режим гонит каждый bite-*.py каталогов
# OUTSIDE_CI_DIRS, кроме названных в шагах run: файлов .github/workflows, и судит ПО КОДУ ВЫХОДА:
#   0 — прошла · 2 с непустым выводом — «принята, часть случаев не проверена», если верна хоть одна из трёх примет
#   partial_signs, иначе отказ среды с причиной refusal_reason · 2 без вывода и любой другой код — мертва ·
#   предел времени исчерпан — «не уложилась».
# Код 2 смешивал два исхода: приёмку, которая не измерила ничего, и приёмку, которая проверила почти всё и честно
# назвала часть случаев непроверенными. Вторая — не отказ: её число итога своё, и код набора она не поднимает.
# Прочие приметы по тексту вывода здесь не действуют: приёмка, упавшая на импорте с кодом 1, — мертва, а не
# «не запустилась» (CANT_START судит только обычный режим); код 0 — прошла, чем бы ни кончался её вывод.
# Известные непроходящие — перечень KNOWN_LIST со сроком: разбор — read_known_list, действие строки — judge_known.
# Итог — девять чисел SUMMARY_ROWS и код: 1 — есть мёртвые без строки или устаревшие строки перечня; иначе 2 — есть
# отказы без строки, не уложившиеся или не дошедшие; иначе 0. «Приняты, часть случаев не проверена» код не меняют.
# ⚖️ Обычный режим (без ключа) этим не меняется ни в одном исходе: main() уходит в run_outside_ci до его первого шага.
# ⚖️ Граница: шаг CI, названный не в строке run: (составной action, скрипт, который зовёт приёмку сам), режим не видит —
# такая приёмка пойдёт и здесь; в многострочном значении run: без «|» и «>» читается только первая строка.
PACK_ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
OUTSIDE_CI_DIRS = ("scripts", "vnext/prototype", "vnext/tools")
KNOWN_LIST = "vnext/prototype/known-dead-bites.tsv"
KNOWN_KINDS = ("мертва", "отказ")
KNOWN_HORIZON_DAYS = 45
UNTIL_RE = re.compile(r"^до (\d{4}-\d{2}-\d{2})$")
# путь машины в причине строки перечня: буква диска с двоеточием и косой чертой, домашние каталоги Linux и macOS
MACHINE_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:[\\/]|/home/|/Users/")
# --budget-minutes: новая приёмка не запускается, когда до конца бюджета меньше этого запаса или меньше её
# собственного предела времени — так набор не выходит за бюджет и успевает написать итог
BUDGET_RESERVE_SECONDS = 600
WORKFLOW_RUN_RE = re.compile(r"^(\s*)(-\s+)?run:\s*(.*)$")
BITE_TOKEN_RE = re.compile(r"(?<![\w.\-/\\])(?:[\w.\-]+[/\\])*bite-[\w.\-]*\.py(?![\w\-])")
# начало комментария в строке команды: «#» в начале строки или после пробела (в YAML и в оболочке одинаково)
SHELL_COMMENT_RE = re.compile(r"(?:^|\s)#")
# Фраза строки уборки «🧹 убрано временных каталогов: N (…)», которую печатает mezo_stand._at_exit(), когда приёмка
# объявила исход через mezo_stand.accepted_with_skips() и вышла кодом 2: приёмка принята, часть случаев не проверена.
# Текст живёт там; меняется там — меняется и здесь (вторая примета partial_signs).
ACCEPTED_WITH_SKIPS_PHRASE = "приёмка принята, часть случаев не проверена — для уборки это не отказ"
# строка прошедшего и строка провалившегося случая: знак в начале строки (после необязательных пробелов) и пробел
PASSED_CASE_RE = re.compile(r"^\s*✅\s", re.MULTILINE)
FAILED_CASE_RE = re.compile(r"^\s*🔴\s", re.MULTILINE)
# строка заголовка отказа — «⛔» в начале строки без отступа: так приёмки называют «не поставлена», «не запустилась»
REFUSAL_HEAD_RE = re.compile(r"^⛔", re.MULTILINE)
# свой итог называет непроверенными все случаи («не проверено 5 из 5») либо ни одного проверенного («поставленных 0»)
SKIP_OF_RE = re.compile(r"(?:пропущено|не проверено)\s+(\d+)\s+из\s+(\d+)", re.IGNORECASE)
NONE_MEASURED_RE = re.compile(r"(?:проверенных|поставленных)\s+0(?!\d)", re.IGNORECASE)
# хвосты стенда, которые не называют причину отказа: куда сохранён вывод и сколько временных каталогов убрано
REFUSAL_TAIL_MARKS = ("📂", "🧹")
SUMMARY_ROWS = (("passed", "прошли"), ("partial", "приняты, часть случаев не проверена"),
                ("dead", "мёртвых (без строки)"), ("known_dead", "известных мёртвых"),
                ("known_refused", "известных отказов"), ("refused", "отказов без строки"),
                ("timeout", "не уложились"), ("not_reached", "не дошли"), ("stale", "устаревших строк перечня"))
OUTSIDE_MARKS = {"passed": "✅", "partial": "◐", "dead": "🔴", "known_dead": "⚪", "known_refused": "⚪",
                 "refused": "⚠️", "timeout": "⏱", "not_reached": "⏸"}
OUTSIDE_CODE_WORDS = {
    0: "все прошли, приняты с частью непроверенных случаев или известны по перечню со сроком",
    1: "есть мёртвые без строки перечня или устаревшие строки перечня",
    2: "мёртвых без строки и устаревших строк нет, но есть отказы без строки, не уложившиеся или не дошедшие: "
       "это НЕ «всё прошло»",
}


def pack_bites(pack: str) -> list:
    """Все bite-*.py каталогов OUTSIDE_CI_DIRS — путём от корня пакета через «/», по каталогам и по имени.
    Сам набор (vnext/prototype/<этот файл>) в счёт не входит: себя он не зовёт."""
    own = "vnext/prototype/" + os.path.basename(__file__)
    found = []
    for folder in OUTSIDE_CI_DIRS:
        full = os.path.join(pack, *folder.split("/"))
        if not os.path.isdir(full):
            continue
        for name in sorted(os.listdir(full)):
            rel = f"{folder}/{name}"
            if (name.startswith("bite-") and name.endswith(".py") and rel != own
                    and os.path.isfile(os.path.join(full, name))):
                found.append(rel)
    return found


def workflow_run_lines(path: str) -> list:
    """Строки команд из шагов run: одного файла workflow. Значение «|» или «>» (с любым знаком после них) — блок:
    берутся все следующие строки глубже ключа run: и пустые между ними. Строка-комментарий и хвост строки после
    « #» в счёт не идут."""
    with open(path, encoding="utf-8-sig") as fh:
        lines = fh.read().splitlines()
    got, i = [], 0
    while i < len(lines):
        m = WORKFLOW_RUN_RE.match(lines[i])
        i += 1
        if not m:
            continue
        key_col = len(m.group(1)) + len(m.group(2) or "")
        if m.group(3).strip()[:1] in ("|", ">"):
            while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > key_col):
                got.append(lines[i])
                i += 1
        else:
            got.append(m.group(3))
    kept = []
    for line in got:
        cut = SHELL_COMMENT_RE.search(line)
        kept.append(line[:cut.start()] if cut else line)
    return kept


def ci_named(pack: str):
    """Имена приёмок из шагов run: файлов <пакет>/.github/workflows/*.yml и *.yaml: (имена, файлы workflow).
    None — каталога workflows нет."""
    folder = os.path.join(pack, ".github", "workflows")
    if not os.path.isdir(folder):
        return None
    files = sorted(f for f in os.listdir(folder) if f.endswith((".yml", ".yaml")))
    tokens = set()
    for name in files:
        path = os.path.join(folder, name)
        for line in workflow_run_lines(path):
            tokens.update("/".join(t.split("\\")) for t in BITE_TOKEN_RE.findall(line))
    return tokens, files


def named_in_ci(rel: str, tokens) -> bool:
    """Назван ли файл rel (путь от корня пакета) в шагах CI. Имя с каталогом сличается концом пути:
    «pack/scripts/bite-x.py» называет scripts/bite-x.py и не называет vnext/prototype/bite-x.py.
    Имя без каталога называет все одноимённые файлы — какой из них зовёт шаг, по одному имени не узнать."""
    base = rel.rsplit("/", 1)[-1]
    for token in tokens:
        if "/" not in token:
            if token == base:
                return True
        elif token == rel or token.endswith("/" + rel) or rel.endswith("/" + token):
            return True
    return False


def read_known_list(path: str, members, today):
    """Перечень известных непроходящих: ({приёмка: (вид, срок, причина)}, [ошибки строками]).

    Строка — четыре поля через табуляцию: вид (мертва | отказ) · приёмка путём от корня пакета · «до ГГГГ-ММ-ДД» ·
    причина. Файла нет — перечень пуст. Ошибка любой строки — отказ начинать: перечень, который читается не целиком,
    закрывал бы приёмки молча. Ошибки: не четыре поля · вид не из двух слов · приёмки нет в наборе · приёмка названа
    второй раз · срок не той формы · срок дальше KNOWN_HORIZON_DAYS суток от дня прогона · причина пуста · в причине
    путь машины. Срок в прошлом — не ошибка: строка читается и не действует (judge_known)."""
    if not os.path.isfile(path):
        return {}, []
    with open(path, encoding="utf-8-sig") as fh:
        rows = fh.read().splitlines()
    entries, errors, seen = {}, [], set()
    for n, raw in enumerate(rows, 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = [p.strip() for p in raw.split("\t")]
        if len(parts) != 4:
            errors.append(f"строка {n}: полей {len(parts)}, а нужно четыре через табуляцию — "
                          "вид · приёмка · срок · причина")
            continue
        kind, rel, until_word, reason = parts
        bad = []
        if kind not in KNOWN_KINDS:
            bad.append(f"вид «{kind}» — допустимы только {' и '.join(KNOWN_KINDS)}")
        if rel not in members:
            bad.append(f"приёмки {rel} нет в наборе вне CI (имя — путь от корня пакета; приёмки из шагов CI "
                       "в набор не входят)")
        elif rel in seen:
            bad.append(f"приёмка {rel} названа в перечне второй раз")
        seen.add(rel)
        until = None
        m = UNTIL_RE.match(until_word)
        if m:
            try:
                until = datetime.date.fromisoformat(m.group(1))
            except ValueError:
                until = None
        if until is None:
            bad.append(f"срок «{until_word}» — нужен вид «до ГГГГ-ММ-ДД» с настоящей датой")
        elif (until - today).days > KNOWN_HORIZON_DAYS:
            bad.append(f"срок до {until} дальше {KNOWN_HORIZON_DAYS} суток от дня прогона {today}: строка "
                       "закрывала бы приёмку без пересмотра")
        hit = MACHINE_PATH_RE.search(reason)
        if not reason:
            bad.append("причина пуста")
        elif hit:
            bad.append(f"в причине путь машины («{hit.group(0)}…»): пакет публичный, путей машин в нём не бывает")
        if bad:
            errors.extend(f"строка {n}: {b}" for b in bad)
        else:
            entries[rel] = (kind, until, reason)
    return entries, errors


def own_skip_number(out: str) -> int:
    """Число непроверенных случаев, которое назвала собственная итоговая строка приёмки (own_summary): первое
    ненулевое «пропущено N» / «не проверено N» снизу; 0 — не названо. В отличие от skip_count, не требует ни слова
    «ПРИНЯТ» в строке, ни отсутствия «НЕ ЗАПУСТИЛАСЬ» в выводе: эти условия ставит третья примета partial_signs."""
    for line in reversed(own_summary(out)):
        m = SKIP_RE.search(line)
        if m and int(m.group(1)):
            return int(m.group(1))
    return 0


def nothing_measured(out: str) -> bool:
    """Свой итог приёмки (own_summary) говорит, что не измерено ничего: «не проверено N из N» или «пропущено N из N»
    — непроверенными названы все случаи — либо «проверенных 0» / «поставленных 0»."""
    for line in own_summary(out):
        m = SKIP_OF_RE.search(line)
        if m and int(m.group(1)) == int(m.group(2)):
            return True
        if NONE_MEASURED_RE.search(line):
            return True
    return False


def partial_signs(out: str) -> bool:
    """Код 2 с выводом — «принята, часть случаев не проверена», если верна хоть одна примета:
      1) skip_count(2, out) > 0 — своя итоговая строка «ПРИНЯТ… пропущено/не проверено N», и «НЕ ЗАПУСТИЛАСЬ» нет;
      2) в выводе фраза ACCEPTED_WITH_SKIPS_PHRASE — приёмка объявила исход через mezo_stand.accepted_with_skips();
      3) своя итоговая строка называет N > 0 (own_skip_number), в выводе есть строка прошедшего случая, нет ни одной
         строки провалившегося случая и нет «НЕ ЗАПУСТИЛАСЬ» (без учёта регистра, как у skip_count); и две защиты от
         отказа, в выводе которого нашлась строка «✅» (подготовка стенда, подробность с отступом): в выводе нет
         строки заголовка отказа «⛔» без отступа (REFUSAL_HEAD_RE), а свой итог не говорит, что не измерено
         ничего (nothing_measured).
    Третья примета нужна приёмкам, которые итог пишут без слова «ПРИНЯТ» и уборку стенда не зовут. Защиты стоят
    только у неё: первые две приметы — собственные слова приёмки «принята», строка «✅» им не нужна."""
    if skip_count(2, out) > 0:
        return True
    if ACCEPTED_WITH_SKIPS_PHRASE in out:
        return True
    return (own_skip_number(out) > 0 and PASSED_CASE_RE.search(out) is not None
            and FAILED_CASE_RE.search(out) is None and "НЕ ЗАПУСТИЛАСЬ" not in out.upper()
            and REFUSAL_HEAD_RE.search(out) is None and not nothing_measured(out))


def refusal_reason(said: list) -> str:
    """Причина отказа среды: последняя непустая строка БЕЗ отступа, которая не начинается с REFUSAL_TAIL_MARKS
    (хвосты стенда о сохранённом выводе и уборке причину не называют); такой нет — последняя непустая строка."""
    for line in reversed(said):
        if not line[:1].isspace() and not line.startswith(REFUSAL_TAIL_MARKS):
            return line.strip()
    return said[-1].strip()


def outside_ci_outcome(code: int, out: str):
    """Исход приёмки в режиме вне CI по коду выхода: (исход, слово). Код 0 — прошла; код не 0 и не 2 — мертва;
    код 2 без вывода — мертва. Код 2 с выводом — «принята, часть случаев не проверена», если верна хоть одна примета
    partial_signs (слово — «не проверено N», когда число известно, иначе «часть случаев не проверена»), иначе отказ
    среды с причиной refusal_reason."""
    if code == 0:
        return "passed", "прошла"
    if code != 2:
        return "dead", f"код {code}"
    said = [line for line in out.splitlines() if line.strip()]
    if not said:
        return "dead", "код 2 без вывода"
    if partial_signs(out):
        number = skip_count(code, out) or own_skip_number(out)
        return "partial", (f"не проверено {number}" if number else "часть случаев не проверена")
    return "refused", refusal_reason(said)


def judge_known(outcome: str, entry, today):
    """Действие строки перечня на исход: (число итога, пометка о строке или "", устарела ли строка).

    Срок не вышел (день срока — ещё в силе): «мертва» у мёртвой — известная мёртвая, «отказ» у отказавшей —
    известный отказ; у прошедшей, у принятой с частью непроверенных случаев и при несовпавшем виде строка устарела,
    а исход считается как без строки.
    Срок вышел — строка не действует, исход как без строки, и это сказано. «Не уложилась» и «не дошла» — исход
    неизвестен: строка не судится ни в ту, ни в другую сторону."""
    if entry is None:
        return outcome, "", False
    kind, until, _reason = entry
    if outcome in ("timeout", "not_reached"):
        return outcome, f"строка перечня «{kind}» до {until} не судится: исход неизвестен", False
    if until < today:
        return outcome, (f"срок строки перечня до {until} вышел — строка не действует, исход считается "
                         "как без строки"), False
    if outcome == "passed":
        return "passed", f"строка устарела: в перечне «{kind}», а приёмка прошла", True
    if outcome == "partial":
        return "partial", (f"строка устарела: в перечне «{kind}», а приёмка принята, часть случаев не "
                           "проверена"), True
    if outcome == "dead":
        if kind == "мертва":
            return "known_dead", "", False
        return "dead", f"строка устарела: в перечне «{kind}», а приёмка мертва", True
    if kind == "отказ":
        return "known_refused", "", False
    return "refused", f"строка устарела: в перечне «{kind}», а приёмка отказалась (код 2 с причиной)", True


def outside_ci_code(counts: dict) -> int:
    """Код набора вне CI по числам итога. «Приняты, часть случаев не проверена» (partial) код не меняют: такая
    приёмка измерила своё, а чего не измерила — назвала сама."""
    if counts["dead"] or counts["stale"]:
        return 1
    if counts["refused"] or counts["timeout"] or counts["not_reached"]:
        return 2
    return 0


class OutsideCiRun:
    """Прогон вне CI: числа итога, строки непрошедших и файл итога (--summary-file).

    Файл пишется при любом исходе: при отказе начинать, после каждой приёмки (строкой «прогон не окончен» — если
    задание CI снимут по пределу времени, итог до этой приёмки останется) и в конце. Пишется рядом и переименовывается:
    упавшая запись не оставит вместо итога пустой файл."""

    def __init__(self, summary_file, today):
        self.summary_file = summary_file
        self.today = today
        self.counts = {key: 0 for key, _label in SUMMARY_ROWS}
        self.head = []
        self.notes = []
        self.refusal = []
        self.total = 0

    def summary_lines(self, code, done, why):
        lines = [f"ПРИЁМКИ ВНЕ CI — день прогона {self.today or 'не назван'} (UTC)"] + self.head
        if self.refusal:
            lines.append("⛔ НАБОР ВНЕ CI НЕ НАЧАТ — отказ, код 2:")
            lines += [f"   {r}" for r in self.refusal]
        elif code is None:
            lines.append(f"⏳ ПРОГОН НЕ ОКОНЧЕН: приёмок пройдено {done} из {self.total}; файл переписывается после "
                         "каждой — если прогон снят, итог дальше этой строки не дошёл")
        lines += [f"{label}: {self.counts[key]}" for key, label in SUMMARY_ROWS]
        if code is not None:
            lines.append(f"код набора: {code} — {why or OUTSIDE_CODE_WORDS[code]}")
        if self.notes:
            lines.append("непрошедшие и строки перечня с пометкой — по строке на приёмку:")
            lines += self.notes
        return lines

    def write(self, code=None, done=0, why=None) -> bool:
        """Записать файл итога; нет ключа — нечего писать. False — записать не удалось (сказано строкой)."""
        if not self.summary_file:
            return True
        path = os.path.abspath(self.summary_file)
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path + ".part", "w", encoding="utf-8") as fh:
                fh.write("\n".join(self.summary_lines(code, done, why)) + "\n")
            os.replace(path + ".part", path)
            return True
        except OSError as e:
            print(f"⚠️ файл итога не записан ({path}): {e}")
            return False


def refuse_outside_ci(run: OutsideCiRun, reasons, not_reached: int = 0) -> int:
    """Отказ начинать набор вне CI: код 2, причины строками — и в вывод, и в файл итога.
    not_reached — сколько приёмок набора так и не запускалось (набор ещё не собран — 0)."""
    print("⛔ НАБОР ВНЕ CI НЕ НАЧАТ — отказ, код 2:")
    for r in reasons:
        print(f"   {r}")
    print("   Проверять нечего. Это НЕ «всё прошло».")
    run.refusal = list(reasons)
    run.counts["not_reached"] = not_reached
    for key, label in SUMMARY_ROWS:
        print(f"{label}: {run.counts[key]}")
    print("код набора: 2 — отказ начинать: ни одна приёмка не запускалась")
    run.write(2, why="отказ начинать: ни одна приёмка не запускалась")
    return 2


def record_outside(run: OutsideCiRun, rel: str, outcome: str, word: str, entry, today) -> str:
    """Строка приёмки в выводе и в итоге; → число итога, в которое она легла."""
    bucket, note, stale = judge_known(outcome, entry, today)
    run.counts[bucket] += 1
    run.counts["stale"] += stale
    if bucket == "known_dead":
        text = f"известна, срок до {entry[1]}: {word} · {entry[2]}"
    elif bucket == "known_refused":
        text = f"известный отказ, срок до {entry[1]}: {word} · {entry[2]}"
    else:
        text = {"passed": "прошла", "partial": f"ПРИНЯТА, {word}", "dead": f"МЕРТВА: {word}",
                "refused": f"ОТКАЗ СРЕДЫ: {word}", "timeout": f"НЕ УЛОЖИЛАСЬ: {word}",
                "not_reached": f"НЕ ДОШЛА: {word}"}[bucket]
    line = f"{OUTSIDE_MARKS[bucket]}  {rel} — {text}" + (f" · {note}" if note else "")
    print(line)
    if bucket != "passed" or note:
        run.notes.append(line)
    return bucket


def run_outside_ci(args) -> int:
    """Режим «приёмки вне CI» (--outside-ci). Код — outside_ci_code; отказ начинать — 2."""
    started = time.monotonic()
    run = OutsideCiRun(args.summary_file, None)
    if args.today:
        try:
            today = datetime.date.fromisoformat(args.today)
        except ValueError:
            return refuse_outside_ci(run, [f"--today «{args.today}» — нужен день вида ГГГГ-ММ-ДД"])
    else:
        today = datetime.datetime.now(datetime.timezone.utc).date()
    run.today = today
    clash = [key for key, given in (("--set", args.set), ("--only", args.only), ("--dir", args.dir is not None))
             if given]
    if clash:
        return refuse_outside_ci(run, [f"ключи {', '.join(clash)} не сочетаются с --outside-ci: набор вне CI "
                                       "собирается сам — из каталогов пакета за вычетом шагов CI"])
    pack = os.path.abspath(args.pack or PACK_ROOT)
    run.head.append(f"пакет: {pack}")
    if not any(os.path.isdir(os.path.join(pack, *f.split("/"))) for f in OUTSIDE_CI_DIRS):
        return refuse_outside_ci(run, [f"в {pack} нет ни одного из каталогов {', '.join(OUTSIDE_CI_DIRS)}"])
    named = ci_named(pack)
    if named is None:
        return refuse_outside_ci(run, [f"в {pack} нет каталога .github/workflows: приёмки CI отличить не по чему, "
                                       "а без этого набор погнал бы и их"])
    tokens, workflows = named
    every = pack_bites(pack)
    in_ci = [rel for rel in every if named_in_ci(rel, tokens)]
    members = [rel for rel in every if rel not in in_ci]
    run.total = len(members)
    run.head.append(f"набор: {len(members)} из {len(every)} файлов bite-*.py в "
                    f"{', '.join(f + '/' for f in OUTSIDE_CI_DIRS)}; названы в шагах run: "
                    f"({', '.join(workflows) or 'файлов workflow нет'}) и в набор не входят: {len(in_ci)}")
    if not members:
        return refuse_outside_ci(run, ["набор пуст: приёмок вне шагов CI нет — проверять нечего"])
    list_path = os.path.join(pack, *KNOWN_LIST.split("/"))
    known, errors = read_known_list(list_path, set(members), today)
    run.head.append(f"перечень известных: {KNOWN_LIST} — "
                    + (f"строк {len(known)}" if os.path.isfile(list_path) else "файла нет, перечень пуст"))
    if errors:
        return refuse_outside_ci(run, [f"перечень {KNOWN_LIST}, {e}" for e in errors], len(members))
    try:
        target = resolve_target(args.target)
    except SystemExit as e:
        return refuse_outside_ci(run, [str(e.code)], len(members))
    if not os.path.isdir(target):
        return refuse_outside_ci(run, [f"испытуемого каталога нет — {target}"], len(members))
    live_dir = live_scripts_str()
    live = bool(live_dir) and os.path.normcase(os.path.abspath(target)) == os.path.normcase(os.path.abspath(live_dir))
    banner = f"{'⚡ ЖИВОЙ КОНТУР' if live else '📦 КОПИЯ'}: {target}"
    stand, laid = None, []
    if not live and not own_contour(target):
        try:
            stand, target, laid = lay_out_contour(target)
        except Exception as e:  # noqa: BLE001 — нечем мерить: отказ, а не «мертва» у каждой приёмки
            return refuse_outside_ci(run, [f"копию {target} не удалось разложить контуром — {type(e).__name__}: {e}"],
                                     len(members))
    timeout = args.timeout or NORMAL_TIMEOUT
    named_timeout = bool(args.timeout)
    budget = args.budget_minutes
    deadline = None if budget is None else started + budget * 60
    print("=" * 78)
    print(f"ПРИЁМКИ ВНЕ CI: {len(members)} из {len(every)} файлов bite-*.py пакета {pack}")
    print(f"названы в шагах run: ({', '.join(workflows) or 'файлов workflow нет'}) и в набор не входят: {len(in_ci)}"
          + (f" — {', '.join(in_ci)}" if in_ci else ""))
    print(run.head[-1])
    print(f"день прогона: {today} (UTC) · исход — по коду выхода: 0 — прошла · 2 с выводом — принята, часть случаев "
          "не проверена (если вывод это называет), иначе отказ среды · 2 без вывода и любой другой код — мертва")
    if deadline is None:
        print(f"бюджет набора не задан; предел одной приёмки — {timeout} с")
    else:
        print(f"бюджет набора: {budget:g} мин — новая приёмка не запускается, когда до конца бюджета меньше "
              f"{BUDGET_RESERVE_SECONDS // 60} мин или меньше её предела времени")
    print(f"ИСПЫТУЕМЫЕ МЕХАНИЗМЫ — {banner}")
    if stand:
        print(f"🧱 копия не лежит контуром — разложена во временном каталоге {stand}:")
        for w in laid:
            print(f"   · {w}")
    if not live:
        print("⛔ заём из живого контура ЗАПРЕЩЁН на этот прогон (MEZO_FORBID_LIVE=1)")
    print("=" * 78)

    env = env_for(target, laid_out=bool(stand))
    env["PYTHONIOENCODING"] = "utf-8"   # вывод приёмки — в utf-8 и на Windows: иначе печать знака роняла бы её кодом 1
    run.write(None, done=0)
    for done, rel in enumerate(members):
        name = rel.rsplit("/", 1)[-1]
        limit = ceiling_for(name, timeout, named_timeout)
        entry = known.get(rel)
        if deadline is not None:
            left = deadline - time.monotonic()
            need = max(BUDGET_RESERVE_SECONDS, limit)
            if left < need:
                record_outside(run, rel, "not_reached", f"до конца бюджета {max(left, 0) / 60:.1f} мин, а запуск "
                               f"требует не меньше {need / 60:.1f} мин", entry, today)
                continue
        try:
            r = subprocess.run([sys.executable, os.path.join(pack, *rel.split("/"))],  # env: caller — среду строит env_for выше: цель, запрет займа, MEZO_CONTAINER снята у не-живой цели
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=limit, env=env, cwd=pack)
            out = (r.stdout or "") + (r.stderr or "")
            outcome, word = outside_ci_outcome(r.returncode, out)
        except subprocess.TimeoutExpired:
            out = f"предел {limit} с исчерпан"
            outcome, word = "timeout", f"предел {limit} с"
        bucket = record_outside(run, rel, outcome, word, entry, today)
        if args.verbose or bucket == "dead":
            print_tail(out, full=args.verbose)
        if bucket != "passed":
            save_failure("__".join(rel.split("/")), out)
        run.write(None, done=done + 1)

    code = outside_ci_code(run.counts)
    print("-" * 78)
    for key, label in SUMMARY_ROWS:
        print(f"{label}: {run.counts[key]}")
    print(f"код набора: {code} — {OUTSIDE_CODE_WORDS[code]}")
    print(f"ИСПЫТАНО — {banner}")
    if not live:
        print("⚖️ И про живой контур этот прогон не говорит ничего.")
    finish_stand(stand, keep=code != 0)
    if not run.write(code):
        if code == 0:
            print("⛔ код выхода 2: файла итога нет, а его обещал ключ --summary-file")
            code = 2
    return code


def main() -> int:
    ap = argparse.ArgumentParser(
        description="прогнать все приёмки рядом с этим файлом. Код выхода: 0 — всё прошло; 1 — есть сломанные; "
                    "2 — сломанных нет, но есть не запустившиеся (проверить не удалось: это не «чисто»)")
    ap.add_argument("--only", default="", help="подстрока имени: прогнать лишь совпавшие")
    ap.add_argument("--timeout", type=int, default=None,
                    help=f"потолок на одну приёмку, сек (по умолчанию {NORMAL_TIMEOUT}; с --set core — "
                         f"{CORE_TIMEOUT}; у долгих по замеру — свой, не ниже: "
                         + ", ".join(f"{n} {s}" for n, s in sorted(LONG_BITES.items()))
                         + "). Названный ключом потолок действует на все приёмки, и на долгие тоже")
    ap.add_argument("--set", choices=("core",), default="",
                    help=f"набор по списку: core — приёмки ядра из {CORE_LIST} в каталоге приёмок; "
                         "строка на приёмку — числа прогона против «было» из списка")
    ap.add_argument("--verbose", action="store_true",
                    help="печатать вывод каждой приёмки целиком; без ключа печатаются последние шесть "
                         "непустых строк вывода сломанных приёмок")
    ap.add_argument("--dir", default=None,
                    help="каталог с приёмками (по умолчанию — рядом с этим файлом). "
                         "Нужен, чтобы САМ запускатель можно было проверить на подложенных случаях")
    ap.add_argument("--target", default="live", metavar="live|template|ПУТЬ",
                    help="какую копию МЕХАНИЗМОВ испытывать (по умолчанию живой контур). "
                         "Для не-живой копии автоматически запрещается заём из живого")
    ap.add_argument("--outside-ci", action="store_true",
                    help="приёмки вне CI: все bite-*.py каталогов scripts/, vnext/prototype/, vnext/tools/ пакета, "
                         "кроме названных в шагах run: файлов .github/workflows; исход по коду выхода "
                         "(0 — прошла · 2 с выводом — принята, часть случаев не проверена, если вывод это называет, "
                         "иначе отказ среды · 2 без вывода и любой другой — мертва; принятые с частью непроверенных "
                         "код не меняют); "
                         f"известные непроходящие — в {KNOWN_LIST}. Код: 1 — есть мёртвые без строки перечня или "
                         "устаревшие строки; иначе 2 — есть отказы без строки, не уложившиеся или не дошедшие; "
                         "иначе 0. Не сочетается с --set, --only и --dir")
    ap.add_argument("--pack", default=None,
                    help="с --outside-ci: корень пакета (по умолчанию — два каталога выше этого файла)")
    ap.add_argument("--budget-minutes", type=float, default=None,
                    help="с --outside-ci: бюджет набора, мин; новая приёмка не запускается, когда до конца бюджета "
                         f"меньше {BUDGET_RESERVE_SECONDS // 60} мин или меньше её предела времени, — она «не дошла», "
                         "и код набора не ниже 2")
    ap.add_argument("--summary-file", default=None,
                    help="с --outside-ci: файл итога — те же строки и числа и строка на каждую непрошедшую; пишется "
                         "при любом исходе, и при отказе начинать")
    ap.add_argument("--today", default=None,
                    help="с --outside-ci: день прогона ГГГГ-ММ-ДД для сроков перечня (по умолчанию — сегодня по UTC)")
    args = ap.parse_args()
    if args.outside_ci:
        return run_outside_ci(args)
    if args.pack is not None or args.budget_minutes is not None or args.summary_file or args.today:
        print("⛔ НЕ ЗАПУСТИЛСЯ НАБОР: ключи --pack, --budget-minutes, --summary-file и --today действуют только "
              "вместе с --outside-ci; без него идёт обычный режим, и эти ключи он не принимает.\n"
              "   Проверять нечего. Это НЕ «всё прошло».")
        return 2

    where = os.path.abspath(HERE if args.dir is None else args.dir)
    target = resolve_target(args.target)
    timeout = args.timeout or (CORE_TIMEOUT if args.set else NORMAL_TIMEOUT)
    named = bool(args.timeout)
    entries = None
    if args.set == "core":
        try:
            entries, broken = core_set(where)
        except OSError as e:
            print(f"⛔ НЕ ЗАПУСТИЛСЯ НАБОР: списка приёмок ядра нет — {e}\n"
                  "   Проверять нечего. Это НЕ «всё прошло».")
            return 2
        if broken:
            print(f"⛔ НЕ ЗАПУСТИЛСЯ НАБОР: список {os.path.join(where, CORE_LIST)} не читается — "
                  f"неверных строк {len(broken)}:")
            for b in broken:
                print(f"   {b}")
            return 2
        entries = [x for x in entries if not args.only or args.only in x[0]]
        names = [x[0] for x in entries]
    else:
        names = bites(where, args.only)
    if not names:
        print("⛔ приёмок не найдено — проверь каталог и --only")
        return 1
    if not os.path.isdir(target):
        # ⚖️ Отсутствие испытуемой копии — ОТКАЗ МЕРИТЬ, а не «сломано» и не «чисто».
        print(f"⛔ НЕ ЗАПУСТИЛСЯ НАБОР: испытуемого каталога нет — {target}\n"
              "   Проверять нечего. Это НЕ «всё прошло».")
        return 2

    _live_dir = live_scripts_str()
    # Живого контура отсюда не видно ⇒ целью названа копия: шапка скажет «КОПИЯ», а не соврёт
    # «ЖИВОЙ КОНТУР» по сравнению, которое не с чем делать (карточка #682).
    live = bool(_live_dir) and os.path.normcase(os.path.abspath(target)) == os.path.normcase(
        os.path.abspath(_live_dir))
    # 🎯 Подпись СПРАШИВАЕТ, что испытано, и печатается ДО прогона и ПОСЛЕ него.
    #    Зашитая строка «испытан живой модуль» уже однажды соврала при работе по шаблону.
    banner = f"{'⚡ ЖИВОЙ КОНТУР' if live else '📦 КОПИЯ'}: {target}"
    stand, laid = None, []
    if not live and not own_contour(target):
        try:
            stand, target, laid = lay_out_contour(target)
        except Exception as e:  # noqa: BLE001 — нечем мерить: отказ, а не «сломано» у каждой приёмки
            print(f"⛔ НЕ ЗАПУСТИЛСЯ НАБОР: копию {target} не удалось разложить контуром — "
                  f"{type(e).__name__}: {e}\n   Проверять нечего. Это НЕ «всё прошло».")
            return 2
    print("=" * 78)
    print(f"ПРИЁМКИ: {len(names)} шт. в {where}")
    if entries is not None:
        print(f"НАБОР ЯДРА — по списку {os.path.join(where, CORE_LIST)}, потолок {timeout} с на приёмку")
    print(f"ИСПЫТУЕМЫЕ МЕХАНИЗМЫ — {banner}")
    if stand:
        print(f"🧱 копия не лежит контуром — разложена во временном каталоге {stand}:")
        for w in laid:
            print(f"   · {w}")
    if not live:
        print("⛔ заём из живого контура ЗАПРЕЩЁН на этот прогон (MEZO_FORBID_LIVE=1)")
    print("=" * 78)

    if entries is not None:
        code = run_core_set(entries, where, env_for(target, laid_out=bool(stand)), timeout, args.verbose,
                            named)
        print(f"ИСПЫТАНО — {banner}")
        if not live:
            print("⚖️ И про живой контур этот прогон не говорит ничего.")
        finish_stand(stand, keep=code != 0)
        return code

    green = red = stuck = skipped = 0
    for name in names:
        limit = ceiling_for(name, timeout, named)
        try:
            r = subprocess.run([sys.executable, os.path.join(where, name)],  # env: caller — среду строит env_for двумя строками ниже: цель, запрет займа, MEZO_CONTAINER снята у не-живой цели
                               capture_output=True, text=True, encoding="utf-8",
                               timeout=limit, env=env_for(target, laid_out=bool(stand)))
            out, code = (r.stdout or "") + (r.stderr or ""), r.returncode
        except subprocess.TimeoutExpired:
            out, code = f"потолок {limit} с исчерпан", 1
            print(f"⚠️  {name:32} не запустилась — потолок времени ({limit} с)")
            stuck += 1
            continue

        mark, word = verdict(code, out)
        print(f"{mark}  {name:32} {word}")
        if args.verbose or mark == "🔴":
            print_tail(out, full=args.verbose)
        if mark in ("🔴", "⚠️"):
            save_failure(name, out)
        with_skip = mark == "✅" and word.startswith("принята, пропущено")
        skipped += with_skip
        green += mark == "✅" and not with_skip
        red += mark == "🔴"
        stuck += mark == "⚠️"

    print("-" * 78)
    # «принято с пропуском» — отдельное число, не входящее ни в «держится», ни в «НЕ ПРОВЕРЕНО» (карточка #760)
    print(f"держится {green} · сломано {red} · НЕ ПРОВЕРЕНО {stuck} · принято с пропуском: {skipped}")
    # 🎯 Итог повторяет, ЧТО испытано. Числа без этой строки читаются как «всё цело»
    #    независимо от того, какую копию гоняли, — а копии дают разные числа (замер 09.08).
    print(f"ИСПЫТАНО — {banner}")
    if not live:
        touched = sorted(exercised(where, names))
        total = len([f for f in os.listdir(target) if f.endswith(".py")])
        print(f"⚖️ ГРАНИЦА НАБОРА: испытано механизмов {len(touched)} из {total} в копии — "
              f"{', '.join(touched) if touched else 'НИ ОДНОГО'}")
        print("   Остальные копия содержит, но НИКТО их не зовёт: сломай их — прогон "
              "всё равно пройдёт (доказано поломкой 09.08).")
        print("⚖️ И про живой контур этот прогон не говорит ничего.")
    if stuck:
        print("⚠️  «не проверено» — это НЕ «в порядке». Пока такие есть, «всё чисто» сказать нельзя.")
    finish_stand(stand, keep=bool(red or stuck))
    # 🪤 Карточка #759: прежде здесь стояло `return 1 if red else 0` — приёмка, которой нечем мерить, отдавала
    # наружу тот же ноль, что прошедшая, и автоматика, читающая код, шла дальше. Теперь три исхода и в коде:
    # сломанная сильнее не запустившейся (1), не запустившаяся — отдельный код (2), иначе 0.
    if red:
        return 1
    if stuck:
        print("⛔ код выхода 2: сломанных нет, но не запустилось приёмок — " f"{stuck}. Это НЕ «всё прошло».")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
