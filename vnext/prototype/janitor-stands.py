# -*- coding: utf-8 -*-
"""
janitor-stands.py — убрать временные рабочие каталоги проверок (стенды), которые больше не нужны.

ЗАЧЕМ. Проверки контура создают временные каталоги с копиями рабочей базы и не убирают
их. Помощник mezo_stand.py лечит будущие прогоны; эта утилита убирает то, что уже
накопилось, и то, что сохранено намеренно после провалов и давно осмотрено.

ПО УМОЛЧАНИЮ НИЧЕГО НЕ ТРОГАЕТ — показывает ПЛАН. Исполнение включается указанием --apply.
ПРАВИЛО stand-lives-while-needed (часть 3 карточки 806): стенд живёт, пока нужен; ненужный убирается ОБЫЧНО В
КОРЗИНУ. Прежнее «--apply удаляет навсегда, мимо Корзины» ушло:
  · каждый кандидат судится признаками «нужен» ТЕМ ЖЕ кодом, что уборка по сроку (mezo_stand.judge_stands):
    ① правка внутри за последний час или живой процесс из метки · ② назван путём в открытой карточке или записке
    за 7 суток · ③ строка «держу до <дата UTC>». Нужный не трогается ни при каком ключе. Контур прогона — как у
    уборки по сроку (MEZO_CONTAINER или подъём от mezo_stand.py), база читается один раз и только на чтение; стенд
    другого существующего контура не трогается; база не прочиталась — нужными считаются все;
  · место на диске в норме или НЕ ИЗМЕРЕНО — ненужные переносятся в Корзину, от самых больших. Не поместился,
    Корзины нет — стенд остаётся, причина строкой. Каталог с путём от 260 знаков внутри Корзина не берёт
    (Windows стёрла бы его насовсем) — такие названы отдельной строкой со счётом и не трогаются;
  · НЕХВАТКА места на диске (mezo_stand.measure_disk: свободно меньше MEZO_STAND_MIN_FREE_GB, по умолчанию 50 ГБ)
    — стенды без признаков удаляются НАСОВСЕМ, от самых больших, пока свободного места не станет не меньше порога:
    после каждого удаления замер повторяется, порог достигнут — удаление останавливается, остальное идёт обычным
    порядком в Корзину. Длинный путь при нехватке удаляется тоже (приставка \\\\?\\). Возраст при нехватке по
    умолчанию не учитывается (правило: «немедленно, не дожидаясь срока»); названный --older-than-hours действует.
    До удаления печатается план, после — готовая строка для записки;
  · мимо Корзины — только стенды (каталоги с началами имён стендов в корне временной папки) и только при
    нехватке. «Не измерено» — не нехватка: по неизмеренному насовсем не удаляется ничего;
  · стенды другого существующего контура не трогаются никогда: их уборка по сроку идёт только из того контура, и
    если он больше не запускается, их не убирает никто. Поэтому при нехватке они названы строкой на контур —
    «чужого контура <путь>: N стендов, X ГБ — не тронуты; убирает их тот контур»;
  · метка стенда не разбирается (например, нулевой байт в поле контура) — «узнать не удалось» для ЭТОГО стенда:
    он остаётся, причина в плане; остальные судятся как обычно;
  · нехватка выделенной памяти (MEZO_STAND_MAX_COMMIT_GB, по умолчанию 86 ГБ) печатается замером и строкой
    «службы стендов не гасятся: номер процесса службы стенда нигде не записан» — номера процесса службы,
    поднятой на стенде, нет ни в стенде, ни в его метке, а поиск по имени программы запрещён.
С этапа Э6 (карточка #680) стенды старше срока (MEZO_STAND_MAX_AGE_H, по умолчанию 48 ч) переносит
в Корзину сам mezo_stand.py — первый за час верхний прогон любой проверки; при нехватке места он же печатает
одну строку с готовой командой этой утилиты. Показ называет срок автоуборки.

СПИСОК НАЧАЛ ИМЁН, РАЗМЕР СТЕНДА, ЗАМЕР И СУД — ИЗ mezo_stand.py (решение В2 плана Э6, записка #5832): у
автоуборки и у этой утилиты одно правило, какой каталог наш, сколько он весит и нужен ли он. Утилита поэтому
работает только рядом со своим mezo_stand.py — как и лежит в vnext-tools и в пакете.

⚠️ ПОРОГ ЗАДАЁТСЯ В ЧАСАХ, А НЕ В ДНЯХ, И ЭТО НЕ МЕЛОЧЬ. Замер 24.08.2026: самому старому
каталогу было 6 дней, поэтому порог «старше 7 дней» удалил бы РОВНО НОЛЬ, отчитавшись
«готово». Утилита, которая ничего не сделала, но отчиталась успехом, хуже отсутствующей:
её запускают и считают вопрос закрытым. Поэтому здесь ноль печатается словом «НОЛЬ».

НАЧАЛА ИМЁН НЕ ВПЕЧАТАНЫ — они ВЫЧИТЫВАЮТСЯ ИЗ ИСХОДНИКОВ проверок (как это уже принято
в mezo_paths.py). Появится новая проверка со своим началом имени — утилита узнает о нём
сама, без правки. Список впечатанных начал протух бы молча.
Чего вычитать нельзя — начало, которое проверка передаёт ПЕРЕМЕННОЙ (bite-milestone-step-set.py
зовёт mezo_stand.new(label) с «m509-…» и «m536-…»), и начала проверок, лежащих вне
каталогов контура (bite-target-selection.py живёт только в пакете), — называется руками:
--prefix. Замер карточки #657 (04.10.2026): таких каталогов 402, ≈13,5 ГБ, и прежняя
редакция их не видела вовсе.

ЧЕГО УТИЛИТА НЕ ТРОГАЕТ НИКОГДА:
  · каталог gordi в корне временной папки — общий корень стендов (замысел карточки #657);
    у него старая дата изменения, и первое же короткое начало имени снесло бы его вместе
    с живыми прогонами;
  · начала короче 4 знаков — такое начало подходит к чужим каталогам; утилита его
    называет и не берёт;
  · ссылки и соединения каталогов с началом имени стенда — это не стенд;
  · комментарии в исходниках: пример вызова в комментарии — не начало имени.
    Прежняя редакция брала из собственного комментария начало «…» (многоточие).

ПРИМЕРЫ:
    python janitor-stands.py                       # план: что старше суток и не нужно
    python janitor-stands.py --older-than-hours 6  # план для того, что старше шести часов
    python janitor-stands.py --prefix m509- --prefix m536-   # плюс названные руками начала
    python janitor-stands.py --apply               # исполнить план: в Корзину (при нехватке места — насовсем)
    python janitor-stands.py --all --apply         # то же для всех, включая сегодняшнее
"""
import argparse
import os
import shutil
import stat
import sys
import tempfile
import time
from pathlib import Path

import mezo_stand
from mezo_stand import (MIN_PREFIX_LEN, PREFIX_RE, RESERVED_NAMES,  # noqa: F401 — прежние имена утилиты
                        code_without_comments, prefixes_from_sources, split_short)

TOOLS_DIR = Path(__file__).resolve().parent
DEFAULT_AGE_H = 24.0      # порог возраста без --older-than-hours (при нехватке места он не действует)
GB = 1024 ** 3


def tool_dirs() -> list[Path]:
    """Все каталоги контура, где живут инструменты, — ПО ПРИЗНАКУ, а не одним путём (поиск — mezo_stand.tool_dirs).

    🩸 Первая редакция брала ОДИН каталог (свой) и знала 72 начала имён. Каталогов
    оказалось два: инструменты роли и инструменты согласования, и во втором лежали
    ещё 7 начал — среди них `gordi-src-`, по которому накопилось 245 каталогов
    (замер PROTO 2026-08-24 16:43 UTC, 0.31 ГБ).
    ⚖️ Указать второй можно было и руками (`--tools-dir`), но тогда полнота уборки
    держалась бы ПАМЯТЬЮ зовущего: забыл про второй каталог — утилита честно скажет
    «убрано», умолчав, что смотрела в половину мест. Ровно то, вместо чего строятся
    механизмы.
    """
    return mezo_stand.tool_dirs(TOOLS_DIR)


# прежнее имя — переходный синоним (слово владельца 07.09: имена кода по-английски при касании)
каталоги_инструментов = tool_dirs


def _force_writable(func, path, _exc):
    """Windows не даёт удалить файл, помеченный только для чтения. Снять метку и повторить."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


# Размер — тем же счётом, что у автоуборки: os.lstat, за соединения каталогов не ходит
size_of = mezo_stand.stand_size


def _gb(paths, sizes) -> str:
    """Вес каталогов в ГБ словами (gb_text помощника: у мелких — четыре знака после точки)."""
    return mezo_stand.gb_text(sum(sizes[d] for d in paths) / GB)


def _by_contour(foreign, sizes) -> list[tuple[str, list[Path]]]:
    """Стенды чужого контура, сгруппированные по полю контура в метке: [(путь контура, [стенды])], от самой
    тяжёлой группы. Поле не прочиталось — группа «(контур в метке не прочитан)»."""
    groups: dict[str, list[Path]] = {}
    for d, _words in foreign:
        fields = mezo_stand._read_marker(d / mezo_stand.KEPT_MARKER) or {}
        groups.setdefault(fields.get("container") or "(контур в метке не прочитан)", []).append(d)
    return sorted(groups.items(), key=lambda kv: (-sum(sizes[d] for d in kv[1]), kv[0]))


def main() -> int:
    ap = argparse.ArgumentParser(description="убрать ненужные временные каталоги проверок (стенды)")
    ap.add_argument("--older-than-hours", type=float, default=None,
                    help=f"порог возраста в ЧАСАХ (по умолчанию {DEFAULT_AGE_H:g}; при нехватке места на диске "
                         "без этого ключа возраст не учитывается)")
    ap.add_argument("--all", action="store_true",
                    help="не смотреть на возраст — взять все найденные")
    ap.add_argument("--chat", default=None, metavar="НОМЕР",
                    help="только каталоги, сохранённые проверками этого чата больше часа назад, без порога возраста и "
                         "всегда в Корзину, даже при нехватке места; "
                         "команду с номером печатает backlog.py, когда чат закрывает карточку")
    ap.add_argument("--apply", action="store_true",
                    help="исполнить план: ненужные — в Корзину; при нехватке места на диске стенды без "
                         "признаков — насовсем, от самых больших, до порога. Без этого указания утилита "
                         "только показывает план")
    ap.add_argument("--temp-dir", default=tempfile.gettempdir(),
                    help="где искать (по умолчанию — временный каталог этой машины)")
    ap.add_argument("--tools-dir", nargs="*", default=None,
                    help="откуда вычитывать начала имён. По умолчанию — ВСЕ каталоги "
                         "инструментов контура, найденные по признаку (их обычно два)")
    ap.add_argument("--prefix", action="append", default=[], metavar="НАЧАЛО",
                    help="добавить начало имени к вычитанным из исходников; можно повторять. "
                         "Для каталогов, которые проверка заводит через переменную "
                         "(m509- и m536- у bite-milestone-step-set.py), и для проверок вне "
                         "каталогов контура (bite-target-sel- у bite-target-selection.py в пакете)")
    a = ap.parse_args()
    age_named = a.older_than_hours is not None
    if not age_named:
        a.older_than_hours = DEFAULT_AGE_H

    dirs = [Path(x) for x in a.tools_dir] if a.tools_dir else tool_dirs()
    missing = [m for m in dirs if not m.is_dir()]
    if missing:
        print("⛔ НЕ ЗАПУСТИЛАСЬ: нет каталога с исходниками проверок — "
              + " · ".join(str(m) for m in missing))
        return 2
    read_prefixes, n_files = prefixes_from_sources(dirs)
    named = set(a.prefix)
    prefixes, too_short = split_short(read_prefixes | named)
    if not prefixes:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {n_files} файлах каталогов "
              + " · ".join(str(m) for m in dirs) + " не нашлось ни одного")
        print("   начала имени временного каталога. Либо каталог не тот, либо способ")
        print("   заводить каталоги сменился и образец поиска надо перепривязать —")
        print("   молча удалять по пустому списку утилита не станет.")
        if too_short:
            print("   (короткие начала не взяты: " + " · ".join(sorted(too_short)) + ")")
        return 2

    temp = Path(a.temp_dir)
    own = mezo_stand.kept_by_chat(a.chat, temp) if a.chat is not None else None
    a.all = a.all or own is not None        # свои каталоги закрытой работы возраста не ждут
    now = time.time()
    limit = a.older_than_hours * 3600
    disk = mezo_stand.measure_disk(temp)
    memory = mezo_stand.measure_memory()
    short = disk.state == mezo_stand.PRESSURE_SHORT and own is None     # каталоги чата — только в Корзину: так обещает его команда
    age_off = short and not age_named and not a.all     # правило: при нехватке — немедленно, не дожидаясь срока

    found, reserved, links = [], [], []
    ages = {}
    for d in temp.iterdir() if temp.is_dir() else []:
        if not d.is_dir() or not any(d.name.startswith(p) for p in prefixes) or (own is not None and d not in own):
            continue
        if d.name.lower() in RESERVED_NAMES:
            reserved.append(d)
            continue
        if mezo_stand._is_link_path(str(d)):
            links.append(d)
            continue
        try:
            age = max(0.0, now - d.stat().st_mtime)   # дата из будущего — не «-0.0 ч», а ноль
        except OSError:
            continue
        found.append(d)
        ages[d] = age
    candidates = [d for d in found if age_off or a.all or ages[d] > limit]

    if own is not None:
        threshold = f"сохранены чатом {a.chat} больше часа назад"
    elif a.all:
        threshold = "все, независимо от возраста"
    elif age_off:
        threshold = (f"возраст не учитывается: места на диске мало — правило велит убирать ненужное немедленно, "
                     f"не дожидаясь срока (порог {a.older_than_hours:g} ч действует, только если назван "
                     f"--older-than-hours)")
    else:
        threshold = f"старше {a.older_than_hours:g} ч"
    print("=" * 78)
    print("ВРЕМЕННЫЕ КАТАЛОГИ ПРОВЕРОК (СТЕНДЫ): ЧТО УБРАТЬ")
    print(f"  где ищу ............ {temp}")
    # ⚠️ Перечисляем ВСЕ каталоги, а не первый: строка «вычитаны из … в vnext-tools»
    #    при двух просмотренных каталогах — надпись, которая у́же дела. Читающий решит,
    #    что вторая половина не смотрена, и пойдёт звать утилиту второй раз.
    print(f"  начал имён ......... {len(prefixes)} (вычитаны из {n_files} файлов)")
    for m in dirs:
        print(f"     · {m}")
    if named:
        print("  названо руками ..... " + " · ".join(sorted(named)))
    if too_short:
        print(f"  НЕ взяты (короче {MIN_PREFIX_LEN} знаков, подошли бы к чужим каталогам): "
              + " · ".join(sorted(too_short)))
    print(f"  порог .............. {threshold}")
    auto = mezo_stand.max_age_hours()
    print("  автоуборка ......... " + (
        f"старше {auto:g} ч переносит в Корзину сам mezo_stand.py, не чаще раза в час "
        f"({mezo_stand.MAX_AGE_ENV})" if auto is not None else
        f"выключена ({mezo_stand.MAX_AGE_ENV}={os.environ.get(mezo_stand.MAX_AGE_ENV, '')!r})"))
    print(f"  место на диске ..... {disk.words()}")
    print(f"  выделенная память .. {memory.words()}")
    print("=" * 78)
    for warning in (disk.warning, memory.warning):
        if warning:
            print(warning)
    if disk.state == mezo_stand.PRESSURE_UNMEASURED:
        print("⚠️ место на диске не измерено — это не нехватка: насовсем не удаляю ничего, ненужное — только "
              "в Корзину")
    if memory.state == mezo_stand.PRESSURE_SHORT:
        print(f"⚠️ выделенной памяти больше порога — {mezo_stand.SERVICES_NOT_STOPPED}")
    for d in reserved:
        print(f"🔒 не трогаю {d.name}: общий корень стендов, утилита его не берёт ни при каком начале")
    if links:
        print(f"🔗 не трогаю ссылки и соединения каталогов с началом имени стенда — это не стенды: {len(links)}")

    if not found:
        print("НОЛЬ — временных каталогов проверок не найдено вовсе. Убирать нечего.")
        return 0

    sizes = {d: size_of(d) for d in candidates}
    gb = sum(sizes.values()) / GB
    print(f"найдено всего: {len(found)} · под порог подпадает: "
          + (f"{len(candidates)} ({gb:.2f} ГБ)" if candidates else "НОЛЬ"))

    if not candidates:
        youngest = max(0.0, min(now - d.stat().st_mtime for d in found)) / 3600
        print(f"⚠️ Ни один каталог не старше порога. Самому молодому {youngest:.1f} ч,")
        print("   самому старому " +
              f"{max(0.0, max(now - d.stat().st_mtime for d in found)) / 3600:.1f} ч. "
              "Понизьте порог или укажите --all.")
        return 0

    # ── суд признаками — тем же кодом, что уборка по сроку ──
    movable, needed, foreign, container, unread, unknown = mezo_stand.judge_stands(candidates)
    held = dict(unknown + needed + foreign)
    every = sorted(candidates, key=lambda d: (-sizes[d], d.name))
    order = [d for d in every if d not in held]
    # путь от 260 знаков внутри Корзина не берёт: такой стенд уходит только насовсем и только при нехватке
    too_long = {}
    for d in order:
        where, longest, why = mezo_stand._longest_inside(str(d))
        if why is not None:
            too_long[d] = f"длина путей внутри не измерена ({why}) — в Корзину не переношу"
        elif longest >= mezo_stand.LONG_PATH:
            too_long[d] = (f"путь внутри {longest} знаков (самый длинный: {where}) — Корзина берёт не длиннее "
                           f"{mezo_stand.LONG_PATH - 1}, Windows стёрла бы такой каталог насовсем")
    room, move, why_not = mezo_stand._recycle_bin(temp)
    test_bin = bool(os.environ.get(mezo_stand.TEST_BIN_ENV, "").strip())

    def bin_split(rest):
        """Что из rest уходит в Корзину (по порядку, пока помещается) и почему остаётся остальное."""
        chosen, kept, left = [], {}, room
        for d in rest:
            if not (a.all or ages[d] > limit):
                kept[d] = (f"оставлен — моложе {a.older_than_hours:g} ч"
                           + ("; место на диске к этому шагу уже освобождено" if short else ""))
            elif d in too_long:
                kept[d] = f"оставлен — {too_long[d]}"
            elif move is None:
                kept[d] = f"оставлен — Корзины нет: {why_not}"
            elif sizes[d] > left:
                kept[d] = f"оставлен — Корзина мала: в ней свободно {mezo_stand.gb_text(max(left, 0) / GB)} ГБ"
            else:
                chosen.append(d)
                left -= sizes[d]
        return chosen, kept

    # ── план: при нехватке — удаление насовсем по прогнозу замера, остальное — обычным порядком ──
    planned_delete = []
    if short:
        predicted = disk.value if disk.value is not None else 0.0
        for d in order:
            if predicted >= disk.limit:
                break
            planned_delete.append(d)
            predicted += sizes[d] / GB
    planned_bin, kept_why = bin_split([d for d in order if d not in planned_delete])
    decision = {d: f"оставлен — {words}" for d, words in held.items()}
    decision.update(kept_why)
    decision.update({d: "убрать — в Корзину" for d in planned_bin})
    decision.update({d: "убрать — НАСОВСЕМ (места на диске мало)" for d in planned_delete})
    left_plan = [d for d in every if d not in planned_delete and d not in planned_bin]

    print("📋 ПЛАН — от самого большого (имя · ГБ · возраст · решение):")
    for d in every:
        print(f"   {d.name} · {mezo_stand.gb_text(sizes[d] / GB)} ГБ · {ages[d] / 3600:.1f} ч · {decision[d]}")
    print(f"итог плана: убрать {len(planned_delete) + len(planned_bin)} "
          f"({_gb(planned_delete + planned_bin, sizes)} ГБ) — насовсем {len(planned_delete)} "
          f"({_gb(planned_delete, sizes)} ГБ), в Корзину {len(planned_bin)} ({_gb(planned_bin, sizes)} ГБ) · "
          f"оставлено {len(left_plan)} ({_gb(left_plan, sizes)} ГБ), из них нужных по признакам {len(held)}")
    long_left = [d for d in left_plan if d in too_long]
    if long_left:
        print(f"📏 путь внутри от {mezo_stand.LONG_PATH} знаков (или не измерен) — Корзина такие не берёт, "
              f"не тронуто: {len(long_left)}" + ("" if short else " (насовсем их удаляет только нехватка места)"))
    if container is None:
        source = "② и ③ не судились: контура нет"
    elif unread is not None:
        source = f"② и ③ — база контура не прочиталась, все кандидаты считаются нужными: {unread}"
    else:
        source = f"② и ③ — по базе контура {container.joinpath(*mezo_stand._CONTAINER_DB)}: прочитана"
    print(f"🔎 признаки: ① правка внутри за последний час и живой процесс из метки — у каждого кандидата; {source}"
          + (f"; стенды другого существующего контура не судятся и не трогаются: {len(foreign)}" if foreign else "")
          + (f"; метка не разбирается — узнать не удалось, не тронуто: {len(unknown)}" if unknown else ""))
    if short:
        # Р4 (замечание приёмщика части 2): стенды контура, который есть, но больше не запускается, по сроку не
        # убирает никто — их уборка по сроку идёт только из того контура. При нехватке диска они названы
        # отдельной строкой на контур, со счётом и весом, а не молчат.
        for where, group in _by_contour(foreign, sizes):
            words = (f"чужого контура {where}: {len(group)} стендов, {_gb(group, sizes)} ГБ — не тронуты; "
                     f"убирает их тот контур")
            print(f"🏠 {words}")
        print(f"⛔ места на диске мало: стенды без признаков удаляются НАСОВСЕМ, от самых больших, пока свободного "
              f"не станет не меньше {disk.limit:g} ГБ; после каждого удаления замер повторяется")

    if not a.apply:
        print(f"\n👀 ПОКАЗ, НЕ УДАЛЕНИЕ. По плану: насовсем {len(planned_delete)} — освободит "
              f"{sum(sizes[d] for d in planned_delete) / GB:.2f} ГБ; в Корзину {len(planned_bin)} "
              f"({_gb(planned_bin, sizes)} ГБ) — место на диске это освободит только с очисткой Корзины.")
        print("   Чтобы исполнить план — добавьте --apply. Насовсем — только стенды без признаков и только при "
              "нехватке места на диске; остальное — в Корзину.")
        return 0

    # ── исполнение: сначала насовсем (только при нехватке), с замером после каждого удаления ──
    deleted, failed = [], []
    freed = 0  # только удалённые целиком: у неудалённого часть файлов могла остаться
    current = disk
    for stand in order:
        if not short or current.state != mezo_stand.PRESSURE_SHORT:
            break
        probe = stand.with_name(f"{stand.name}{mezo_stand._REMOVING}{os.getpid()}")
        try:
            os.rename(stand, probe)        # занятый (открыт файл) так не трогается вовсе, а не по частям
        except FileNotFoundError:
            continue                       # убрал соседний прогон
        except OSError as e:
            failed.append(stand)
            print(f"⚠️ занят — не тронут: {stand} ({e.strerror or e})")
            continue
        d = mezo_stand._extended(str(probe))   # путь от 260 знаков внутри удаляется только с приставкой \\?\
        try:
            shutil.rmtree(d, onerror=_force_writable)
            deleted.append(stand)
            freed += sizes[stand]
        except OSError as e:
            failed.append(stand)
            print(f"⚠️ удалён не до конца: {probe} — {e} (остаток уберёт уборка по сроку)")
        current = mezo_stand.measure_disk(temp)

    # ── остальное — обычным порядком, в Корзину ──
    chosen, kept_now = bin_split([d for d in order if d not in deleted and d not in failed])
    moved_paths = []
    n_bin, busy_b, refused_b = (mezo_stand._remove_previous(chosen, mezo_stand._discard_into(move, moved_paths))
                                if chosen else (0, [], []))
    moved = [d for d in chosen if d not in busy_b and d not in refused_b]

    if short:
        print(f"\n🗑 УДАЛЕНО НАСОВСЕМ: {len(deleted) if deleted else 'НОЛЬ'} каталогов · "
              f"освобождено {freed / 1024 ** 3:.2f} ГБ"
              + (f" · НЕ УДАЛОСЬ: {len(failed)}" if failed else "")
              + (" (подставной замер приёмки)" if disk.test else ""))
    else:
        print("\n🗑 насовсем не удалено ничего: "
              + ("каталоги чата уходят только в Корзину" if own is not None else
                 "места на диске достаточно" if disk.state == mezo_stand.PRESSURE_OK else
                 "место на диске не измерено — по неизмеренному насовсем не удаляю"))
    print(f"🧺 В КОРЗИНУ: {n_bin if n_bin else 'НОЛЬ'} каталогов ({_gb(moved, sizes)} ГБ)"
          + (" — проверочная Корзина вместо настоящей" if test_bin else "")
          + (f" · занято, не тронуто: {len(busy_b)}" if busy_b else "")
          + (f" · Корзина не взяла, не тронуто: {len(refused_b)}" if refused_b else "")
          + (f" · оставлено по правилам Корзины и возраста: {len(kept_now)}" if kept_now else "")
          + (f" · нужных по признакам не тронуто: {len(held)}" if held else ""))
    if short:
        after = mezo_stand.measure_disk(temp)
        free_after = mezo_stand.gb_text(after.value) if after.value is not None else "не измерено"
        print(f"📝 для записки: удалено НАСОВСЕМ {len(deleted)} стендов, освобождено "
              f"{mezo_stand.gb_text(freed / GB)} ГБ; свободно теперь {free_after} ГБ при пороге {disk.limit:g} ГБ "
              f"({after.state}); в Корзину — {n_bin}; нужных по признакам не тронуто — {len(held)}"
              + (f"; не удалось — {len(failed)}" if failed else "")
              + (" (подставной замер приёмки)" if disk.test else ""))
    return 1 if failed or busy_b or refused_b else 0


if __name__ == "__main__":
    sys.exit(main())
