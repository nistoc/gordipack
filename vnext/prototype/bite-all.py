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
"""
import argparse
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
    return _LIVE_CACHE


TEMPLATE_SCRIPTS = os.path.normpath(os.path.join(HERE, "..", "..", "scripts"))


def resolve_target(word: str) -> str:
    if word == "live":
        live = live_scripts_str()
        if not live:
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
# Свой потолок — нижняя граница для потолка ПО УМОЛЧАНИЮ. Потолок, названный ключом --timeout, — выбор
# зовущего: он действует на все приёмки как назван, и на долгие тоже.
LONG_BITES = {"bite-guard-verify-line.py": 3600}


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
    ap.add_argument("--dir", default=HERE,
                    help="каталог с приёмками (по умолчанию — рядом с этим файлом). "
                         "Нужен, чтобы САМ запускатель можно было проверить на подложенных случаях")
    ap.add_argument("--target", default="live", metavar="live|template|ПУТЬ",
                    help="какую копию МЕХАНИЗМОВ испытывать (по умолчанию живой контур). "
                         "Для не-живой копии автоматически запрещается заём из живого")
    args = ap.parse_args()

    where = os.path.abspath(args.dir)
    target = resolve_target(args.target)
    timeout = args.timeout or (CORE_TIMEOUT if args.set else NORMAL_TIMEOUT)
    named = bool(args.timeout)
    entries = None
    if args.set == "core":
        try:
            entries, broken = core_set(where)
        except OSError as e:
            print(f"⛔ НЕ ЗАПУСТИЛСЯ НАБОР: списка приёмок ядра нет — {e}\n"
                  "   Проверять нечего. Это НЕ «всё зелено».")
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
              "   Проверять нечего. Это НЕ «всё зелено».")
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
                  f"{type(e).__name__}: {e}\n   Проверять нечего. Это НЕ «всё зелено».")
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
              "останется зелёным (доказано поломкой 09.08).")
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
