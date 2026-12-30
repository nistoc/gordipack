# -*- coding: utf-8 -*-
r"""ПРИЁМКА выбора испытуемой копии в общем наборе (bite-all.py --target).

Свойство: прогон по КОПИИ и прогон по ЖИВОМУ смотрят на РАЗНЫЕ механизмы, и перепутать их
нельзя. Доказывается нарочной поломкой копии — без неё «прогон по образцу» есть намерение,
а не механизм: он был бы неотличим от прогона по живому.

🪤 И главный случай ⑥ — оплаченный ошибкой постановки опыта. Первая поломка ломала механизм,
которого НЕ ЗОВЁТ НИКТО: набор напечатал «держится 36, сломано 0» при полностью убитом файле.
Вывод «выбор копии не работает» был бы НЕВЕРЕН — не работал мой опыт. Отсюда требование:
набор обязан САМ печатать границу — сколько механизмов он реально испытывает.

⛔ Живого контура не касается: копии строятся во временном каталоге.
⏱ Гоняет набор с --only на отдельных приёмках, а не целиком: предмет здесь — выбор копии.

🪤 17.10 (записка #5902, карточка #680): раскладка копии кладёт в стенд и соседние проверки
(<копия>/../vnext/prototype) — а случая на это не было. Опыт на копии ЖИВЫХ скриптов его бы
и не дал: в живом каталоге лежит своя guard-shift-end.py, save-phoenix.py находит её рядом
с собой, и прогон зелёный с соседями, без них и со сломанным соседом. Различает только копия,
разложенная как клон пакета: скрипты отдельно, соседи — в vnext/prototype (случаи ⑪–⑬).

С выпуска 20.12 записку пишет служба. Копия «файлы рядом» (⑧ ⑨) несёт рядом со скриптами исходники
службы пакета и её готовую сборку, как клон, и набор ставит службу в стенд из дерева копии. С выпуска 24.12
служба пишет и память ролей, поэтому копия «как клон пакета» (⑪–⑬) несёт её тоже. Готовой сборки у пакета
нет — ⑧, ⑨ и ⑪–⑬ названы непроверенными, итог «ПРИНЯТ … не проверено 5» с кодом 2.
Собрать: python <пакет>/scripts/mezo_wall.py build.
"""
import ast
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import mezo_paths  # пути машины выводятся, не впечатаны (#153)
import mezo_stand  # копия живой базы — ТОЛЬКО через snapshot_db (карточка #505/#659)
import mezo_wall   # готовая сборка службы пакета для копии «как клон» (случаи ⑧ ⑨ ⑪–⑬)

HERE = os.path.dirname(os.path.abspath(__file__))
BITE_ALL = os.path.join(HERE, "bite-all.py")
LIVE = str(mezo_paths.live_scripts())
# приёмки, которые ТОЧНО зовут механизм через резолвер (замер: script("read-messages.py"))
ONLY = "to-me-empty"
# приёмка, чьему испытуемому НУЖЕН контур (write-message.py зовёт container_root): без раскладки
# копии «файлы рядом» она отказывает «контейнер группы НЕ НАЙДЕН» — замер 14.10 на прежнем bite-all.py
ONLY_CONTOUR = "default-stamp"
# ⚖️ Признак прохождения здесь — «держится 1», а не код 0: сломанное испытуемое эта приёмка с выпуска 19.12.2026
# отдаёт кодом 1 (прежде — кодом 2, и набор печатал «не запустилась»); на прежнем bite-all.py ⑧ «прошёл» бы по коду
GREEN_ONE = "держится 1 · сломано 0 · НЕ ПРОВЕРЕНО 0"
# приёмка, чьему испытуемому НУЖНЫ соседние проверки: save-phoenix.py ищет guard-shift-end.py
# через vnext_tool() — четвёртое место <стенд>/vnext/prototype. Без соседей шесть её случаев
# падают «файла нет» (замер 17.10: прошло 12 · провалилось 6)
ONLY_NEIGHBOURS = "shift-end"
NEIGHBOUR_BROKEN = "guard-shift-end.py"
# скрипты пакета — соседи этого каталога: <пакет>/scripts рядом с <пакет>/vnext/prototype
PACK_SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "scripts")
NEIGHBOURS_LINE = "соседние проверки — копия"
# служба пакета — тоже сосед: <пакет>/vnext/service рядом с <пакет>/vnext/prototype
PACK_SERVICE = os.path.join(os.path.dirname(HERE), "service")
# строка набора о службе, поставленной в стенд из дерева копии (bite-all.py::lay_out_wall)
SERVICE_LAID = "служба — сборка"

CASES = 0
DIFFERENTIATING = 0
NOT_CHECKED = []   # случаи, которые мерить нечем (службы пакета нет): названы, а не провалены
# Карточка #817: временная папка дочерних прогонов набора — ВНУТРИ каталога приёмки. Прогоны ②, ⑨, ⑫, ⑬
# проваливаются нарочно, и их стенды с журналами провалов набор сохраняет для осмотра; в общей временной
# папке они оставались после каждого прогона (замер STUD 20.11: 788 098 байт). Здесь осматривать нечего:
# всё уходит вместе с каталогом приёмки. Заводит её main().
CHILD_TEMP = None


def case(title, verdict, detail, differ=False):
    global CASES, DIFFERENTIATING
    CASES += 1
    DIFFERENTIATING += bool(differ)
    print(f"{'✅' if verdict else '🔴'} {title}")
    print(f"   {detail}")
    return verdict


def run(target=None, only=ONLY):
    cmd = [sys.executable, BITE_ALL, "--only", only]
    if target:
        cmd += ["--target", target]
    env = None
    if CHILD_TEMP:
        env = dict(os.environ, TMP=CHILD_TEMP, TEMP=CHILD_TEMP, TMPDIR=CHILD_TEMP)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=600, env=env)
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def copy_scripts(tmp, name, break_files=()):
    # Копия строится КАК КОНТУР (.mezosync/scripts + база рядом), а не просто каталогом
    # скриптов: с 20.08 помощник путей отказывает ГРОМКО, если корень не находится, и
    # копия «файлы рядом» перестала быть испытуемой — падала целиком, ещё до предмета.
    # ⚖️ Стенд, не воспроизводящий раскладку, зелен ровно до тех пор, пока испытуемый
    # неразборчив; чинить надо стенд, а не возвращать инструменту снисходительность.
    корень = os.path.join(tmp, name, ".mezosync")
    dst = os.path.join(корень, "scripts")
    # живой-каталог-умышленно: предмет — прогон по живому против прогона по его же копии; испытуемое здесь bite-all.py
    shutil.copytree(LIVE, dst)
    mezo_stand.snapshot_db(mezo_paths.live_db(), os.path.join(корень, "mezosync.db"))
    # С выпуска 21.12 приёмке набора ONLY нужна служба: отбор --to-me исполняет тело службы, и bite-to-me-empty.py
    # без неё отказывает мерить кодом 2 — случаи ① ② ⑥ читали бы чужой отказ как свой провал. Копии даётся адрес
    # службы живого каталога, как стендам других приёмок. У живого каталога без клиента службы (выпуск старше
    # службы) подставлять нечего: его read-messages.py службу не зовёт. Клиент есть, а службы нет — мерить нечем: код 2.
    # живой-каталог-умышленно: копия снята с него, и служба у неё та же
    no_service = mezo_stand.give_service(LIVE, dst)
    if no_service:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {no_service}\n   Это отказ мерить, а не провал: код 2.")
    for f in break_files:
        with open(os.path.join(dst, f), "w", encoding="utf-8") as fh:
            fh.write("import sys\nsys.exit('НАРОЧНО СЛОМАН В КОПИИ')\n")
    return dst


def copy_flat(tmp, name, break_files=(), service=None):
    # Копия «файлы рядом» — как скрипты в клоне пакета: без .mezosync и без базы рядом
    # (находка PROTO, записка #5838: 29 приёмок прогона по клону мерить было нечем).
    dst = os.path.join(tmp, name, "scripts")
    # живой-каталог-умышленно: та же копия живого, что и в copy_scripts, разница только в раскладке
    shutil.copytree(LIVE, dst, ignore=shutil.ignore_patterns("__pycache__"))
    for f in break_files:
        with open(os.path.join(dst, f), "w", encoding="utf-8") as fh:
            fh.write("import sys\nsys.exit('НАРОЧНО СЛОМАН В КОПИИ')\n")
    if service is not None:
        # С выпуска 20.12 записку пишет служба: стенд без неё отвечал бы write-message.py кодом 69. Как в клоне,
        # рядом со скриптами кладутся исходники службы пакета и её готовая сборка (<name>/vnext/service); набор
        # ставит службу в стенд из дерева копии (bite-all.py::lay_out_wall), готовую сборку — без dotnet.
        put_service(os.path.join(tmp, name), service)
    return dst


def put_service(root, service):
    """Служба копии «как клон»: исходники и готовая сборка в <копия>/vnext/service."""
    svc = os.path.join(root, "vnext", "service")
    shutil.copytree(os.path.join(PACK_SERVICE, "GordiWall"), os.path.join(svc, "GordiWall"),
                    ignore=shutil.ignore_patterns("bin", "obj"))
    shutil.copytree(service, os.path.join(svc, "wall-build", os.path.basename(service)))


def pack_service_build():
    """Готовая сборка службы пакета для его текущих исходников: (каталог сборки, "") или (None, причина)."""
    try:
        digest = mezo_wall.source_digest(PACK_SERVICE)
        build = os.path.join(PACK_SERVICE, "wall-build", digest[:mezo_wall.DIGEST_SHORT])
        mezo_wall.verify_folder(build, digest)
    except mezo_wall.WallError as e:
        return None, str(e)
    return build, ""


def copy_pack_layout(tmp, name, service, neighbours=True, break_files=()):
    # Копия «как клон пакета»: <name>/scripts — скрипты пакета, <name>/vnext/prototype — соседние
    # проверки (копия этого каталога). Скрипты пакета, а не живые: в живом каталоге лежит своя
    # guard-shift-end.py, и с ней отсутствие соседей не видно (опыт 17.10).
    root = os.path.join(tmp, name)
    dst = os.path.join(root, "scripts")
    shutil.copytree(PACK_SCRIPTS, dst, ignore=shutil.ignore_patterns("__pycache__"))
    put_service(root, service)
    if neighbours:
        nb = os.path.join(root, "vnext", "prototype")
        shutil.copytree(HERE, nb, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "local.paths"))
        for f in break_files:
            with open(os.path.join(nb, f), "w", encoding="utf-8") as fh:
                fh.write("import sys\nsys.exit('НАРОЧНО СЛОМАН В КОПИИ')\n")
    return dst


def laid_stand(out):
    """Временный каталог, в котором набор разложил копию контуром (из его подписи), или None."""
    for line in out.splitlines():
        if "разложена во временном каталоге" in line:
            return line.split("разложена во временном каталоге", 1)[1].strip().rstrip(":")
    return None


def main() -> int:
    global CHILD_TEMP
    # живой-каталог-умышленно: спрашиваем, есть ли он; копии ниже снимаются с него
    if not os.path.isdir(LIVE):
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет живого каталога {LIVE} — строить копии не из чего")
    # 🪤 Карточка #723: с первой редакции (09.08) временный каталог не убирался никогда —
    #    ≈330 МБ на прогон, 17.10 их лежало 17 (5,4 ГБ). Убираем при ЛЮБОМ исходе: внутри только
    #    копии скриптов и базы, их строит сам прогон заново, осматривать нечего; стенды набора
    #    при провале приёмка убирает и так. Оставленный при провале копился бы до слова владельца.
    tmp = tempfile.mkdtemp(prefix="bite-target-sel-")
    CHILD_TEMP = os.path.join(tmp, "t")
    os.makedirs(CHILD_TEMP)
    try:
        ok = cases(tmp)
    finally:
        removed = mezo_stand.remove_tree(tmp)   # что осталось и почему — называет сам помощник
        print()
        print(f"🧹 временный каталог приёмки убран: {tmp}" if removed
              else f"⚠️ временный каталог приёмки убрать не удалось: {tmp}")
    # Случаи, которые мерить нечем, названы в итоге числом: набор читает «ПРИНЯТ … не проверено N» с кодом 2
    # как «принята, пропущено N» (bite-all.py::skip_count), а не как провал
    skipped = (f" · не проверено {len(NOT_CHECKED)} ({' '.join(NOT_CHECKED)}): службы пакета нет"
               if NOT_CHECKED else "")
    print(f"✅ ВЫБОР КОПИИ ПРИНЯТ — случаев {CASES}, различающих {DIFFERENTIATING}, "
          f"у каждого различающего встречный{skipped}" if ok
          else "🔴 ВЫБОР КОПИИ НЕ ПРИНЯТ — числа из прогона по образцу нести нельзя")
    if not ok:
        return 1
    return 2 if NOT_CHECKED else 0


def cases(tmp) -> bool:
    ok = True

    # ① ЦЕЛАЯ КОПИЯ — зелёное. Контроль: набор вообще умеет проходить по копии.
    whole = copy_scripts(tmp, "whole")
    out_whole, code_whole = run(whole)
    ok &= case("① целая копия — прогон прошёл (контроль: по копии вообще идём)",
               code_whole == 0 and "СЛОМАНО" not in out_whole,
               f"код {code_whole}; без этого случая провал на сломанной ничего не значит")

    # ② НАРОЧНАЯ ПОЛОМКА КОПИИ — красное. Ломаем то, что набор ДЕЙСТВИТЕЛЬНО зовёт.
    broken = copy_scripts(tmp, "broken", break_files=("read-messages.py",))
    out_bad, code_bad = run(broken)
    ok &= case("② сломанный в копии механизм — прогон по копии ПРОВАЛИВАЕТСЯ",
               code_bad == 1 and "СЛОМАНО" in out_bad,
               f"код {code_bad}; поломка копии обязана быть видна", differ=True)

    # ③ ВСТРЕЧНЫЙ и ГЛАВНЫЙ: та же поломка НЕ трогает прогон по живому.
    #    Без него нельзя утверждать, что копии РАЗНЫЕ, а не одна и та же.
    out_live, code_live = run(None)
    ok &= case("③ живой прогон при сломанной копии по-прежнему проходит (встречный к ②)",
               code_live == 0 and "СЛОМАНО" not in out_live,
               "иначе доказано лишь «что-то провалилось», а не что копии различаются",
               differ=True)

    # ④ ПОДПИСЬ НАЗЫВАЕТ КОПИЮ И НЕ ЗАШИТА. Строка «испытан живой модуль» при работе
    #    по шаблону уже однажды соврала — подпись обязана СПРАШИВАТЬ.
    ok &= case("④ подпись называет ИМЕННО испытанную копию, а не общие слова",
               broken in out_bad and "ЖИВОЙ КОНТУР" in out_live and "ЖИВОЙ" not in out_bad,
               "путь копии печатается дословно; у живого прогона — своя пометка", differ=True)

    # ⑤ КОПИИ НЕТ ВОВСЕ — отказ мерить (код 2), не «зелено» и не «сломано».
    out_miss, code_miss = run(os.path.join(tmp, "нет-такого"))
    ok &= case("⑤ несуществующая копия — отказ мерить, отдельный код",
               code_miss == 2 and "НЕ ЗАПУСТИЛСЯ НАБОР" in out_miss,
               f"код {code_miss}; опечатка в пути обязана звучать иначе, чем чистота",
               differ=True)

    # ⑥ ГРАНИЦА НАБОРА ПЕЧАТАЕТСЯ. Оплачено ошибкой опыта: сломанный, но никем не
    #    вызываемый механизм оставляет прогон зелёным — и это ЗАКОННО. Незаконно молчать.
    unused = copy_scripts(tmp, "unused", break_files=("set-rule.py",))
    out_unused, code_unused = run(unused)
    ok &= case("⑥ поломка НИКЕМ не вызываемого механизма: прогон проходит, но граница названа",
               code_unused == 0 and "ГРАНИЦА НАБОРА" in out_unused
               and "испытано механизмов" in out_unused,
               "успех без границы читался бы как «копия цела» — ложный ноль", differ=True)

    # ⑦ ВСТРЕЧНЫЙ к ⑥: у ЖИВОГО прогона границы копии нет — её печатать нечестно,
    #    живой контур и есть предмет, а не выборка из него.
    ok &= case("⑦ живой прогон не печатает границу копии (встречный к ⑥)",
               "ГРАНИЦА НАБОРА" not in out_live,
               "перенос чужой оговорки на другой случай — тоже способ соврать формой")

    # ⑧ КОПИЯ БЕЗ СВОЕГО КОНТУРА (как скрипты клона пакета) — набор раскладывает её контуром
    #    сам и меряет. До правки (записка #5838) испытуемые не находили контур, и набор красил
    #    «СЛОМАНО» то, что мерить было нечем. Зелёный прогон — убирает свой временный каталог.
    #    С выпуска 20.12 испытуемый write-message.py пишет записку через службу: копия, как клон, несёт
    #    исходники службы пакета и её готовую сборку, и набор ставит службу в стенд. Строка набора об этом —
    #    часть условия ⑧ и ⑨. Готовой сборки у пакета нет — ⑧ и ⑨ мерить нечем: они названы, а не провалены.
    #    В испытуемой копии нет клиента службы (контур старше службы) — её write-message.py пишет сам, служба
    #    копии не нужна, и ⑧ ⑨ идут, как до выпуска. Вопрос задан КОПИИ ① (она снята с живого каталога целиком),
    #    а не живому каталогу: достраивать имя инструмента к живому каталогу запрещает случай ⑭ этой же приёмки.
    client = os.path.isfile(os.path.join(whole, "mezo_wall.py"))
    service_build, no_service = pack_service_build() if client else (None, "")
    if client and service_build is None:
        for title in ("⑧", "⑨"):
            NOT_CHECKED.append(title)
            print(f"⚪ {title} НЕ ПРОВЕРЕН: у пакета нет готовой сборки службы для текущих исходников — "
                  f"копии «как клон» ставить в стенд нечего")
            print(f"   {no_service}")
            print(f"   собрать: python {os.path.join(PACK_SCRIPTS, 'mezo_wall.py')} build")
    else:
        def service_seen(out):
            # (служба там, где нужна; слово для пояснения)
            if not client:
                return True, "не нужна: в испытуемой копии нет клиента службы"
            return (True, "поставлена") if SERVICE_LAID in out else (False, "НЕ поставлена")

        flat = copy_flat(tmp, "flat", service=service_build)
        out_flat, code_flat = run(flat, ONLY_CONTOUR)
        st_flat = laid_stand(out_flat)
        svc_ok, svc_word = service_seen(out_flat)
        ok &= case("⑧ копия без контура — набор раскладывает её сам: прогон прошёл, каталог назван и убран",
                   code_flat == 0 and GREEN_ONE in out_flat and st_flat is not None
                   and flat in out_flat and svc_ok and not os.path.exists(st_flat),
                   f"код {code_flat}; разложена в {st_flat}; служба в стенде {svc_word}; после прошедшего прогона "
                   f"каталог {'убран' if st_flat and not os.path.exists(st_flat) else 'НЕ убран или не назван'}",
                   differ=True)

        # ⑨ ВСТРЕЧНЫЙ к ⑧: раскладка несёт ИСПЫТУЕМЫЙ код, а не берёт его откуда-то ещё. Поломка
        #    в копии без контура обязана покраснеть — иначе ⑧ зелёный потому, что испытывает не то.
        #    Служба в стенде — часть условия: без неё прогон не прошёл бы и с целым файлом (код 69).
        flat_bad = copy_flat(tmp, "flat-broken", break_files=("write-message.py",), service=service_build)
        out_flat_bad, code_flat_bad = run(flat_bad, ONLY_CONTOUR)
        st_bad = laid_stand(out_flat_bad)
        svc_bad_ok, svc_bad_word = service_seen(out_flat_bad)
        ok &= case("⑨ сломанный механизм в копии без контура — прогон НЕ проходит (встречный к ⑧)",
                   GREEN_ONE not in out_flat_bad and st_bad is not None and svc_bad_ok
                   and ("СЛОМАНО" in out_flat_bad or "не запустилась" in out_flat_bad),
                   f"код {code_flat_bad}; служба в стенде {svc_bad_word}; раскладка копирует испытуемое байт "
                   "в байт — сломанный write-message.py эта приёмка называет провалом (код 1): "
                   "набор печатает «СЛОМАНО» или «не запустилась»", differ=True)
        if st_bad:
            mezo_stand.remove_tree(st_bad)   # сохранён набором для осмотра — здесь осматривать нечего

    # ⑩ ВСТРЕЧНЫЙ к ⑧: копия, уже лежащая контуром (①), не раскладывается заново — её
    #    собственная база и раскладка и есть предмет опыта.
    ok &= case("⑩ копия, лежащая контуром, не раскладывается (встречный к ⑧)",
               laid_stand(out_whole) is None and laid_stand(out_live) is None,
               "раскладка — только там, где своего контура нет", differ=True)

    # ⑪ КОПИЯ КАК КЛОН ПАКЕТА — раскладка несёт и СОСЕДНИЕ проверки: save-phoenix.py в стенде
    #    находит guard-shift-end.py в <стенд>/vnext/prototype. Без этого шесть случаев приёмки
    #    падали «файла нет» (разбор 17.10, bite-all.py::lay_out_contour).
    #    Память пишет служба: без неё прогон не прошёл бы ни у ⑪, ни у встречных ⑫ и ⑬, и они ничего не различали бы.
    #    Поэтому служба в стенде — часть условия у всех трёх, а нет её сборки — все три не проверены.
    pack_build, no_pack_build = pack_service_build()
    if not os.path.isdir(PACK_SCRIPTS):
        ok &= case("⑪ копия как клон пакета — раскладка несёт соседние проверки",
                   False, f"скриптов пакета рядом нет ({PACK_SCRIPTS}) — копию клона строить не из чего; "
                   "приёмка живёт в пакете и запускается из него", differ=True)
    elif pack_build is None:
        for title in ("⑪", "⑫", "⑬"):
            NOT_CHECKED.append(title)
            print(f"⚪ {title} НЕ ПРОВЕРЕН: у пакета нет готовой сборки службы для текущих исходников — "
                  f"копии «как клон» ставить в стенд нечего")
            print(f"   {no_pack_build}")
    else:
        pack = copy_pack_layout(tmp, "pack", pack_build)
        pack_nb = os.path.join(os.path.dirname(pack), "vnext", "prototype")
        out_pack, code_pack = run(pack, ONLY_NEIGHBOURS)
        st_pack = laid_stand(out_pack)
        ok &= case("⑪ копия как клон пакета — раскладка несёт соседние проверки: прогон прошёл, "
                   "соседи названы, каталог убран",
                   code_pack == 0 and GREEN_ONE in out_pack and st_pack is not None and SERVICE_LAID in out_pack
                   and f"{NEIGHBOURS_LINE} {pack_nb}" in out_pack and not os.path.exists(st_pack),
                   f"код {code_pack}; разложена в {st_pack}; строка «{NEIGHBOURS_LINE} …» "
                   f"{'есть' if NEIGHBOURS_LINE in out_pack else 'НЕТ'}", differ=True)

        # ⑫ ВСТРЕЧНЫЙ к ⑪: те же скрипты БЕЗ соседнего каталога — прогон НЕ зелёный. Без него ⑪
        #    зелёный мог бы оказаться по другой причине (так и вышло в опыте на живых скриптах).
        bare = copy_pack_layout(tmp, "pack-bare", pack_build, neighbours=False)
        out_bare, code_bare = run(bare, ONLY_NEIGHBOURS)
        st_bare = laid_stand(out_bare)
        # 🪤 Пояснение говорит то, что видно, а не то, что ждали (замечание PROTO, записка #5917):
        #    прежнее «соседей нет» стояло и тогда, когда соседи легли в стенд из чужого места.
        #    Смотрим в стенд, если он ещё лежит. После ЗЕЛЁНОГО прогона набор убирает его сам —
        #    тогда смотреть некуда, и «соседей нет» было бы той же неправдой (поймано поломкой
        #    PROTO 17.10 22:07 UTC: прогон прошёл, а пояснение сказало «в стенде соседей нет»).
        #    🪤 Карточка #723 (поломка OPSSRE, записка #5951): набор молча клал в стенд СВОЙ каталог
        #    без guard-shift-end.py — прогон падал по другой причине, и ⑫ проходил: подмену было видно
        #    только в пояснении. Поэтому соседей в ещё лежащем стенде быть НЕ должно — это часть условия.
        green_bare = GREEN_ONE in out_bare
        nb_bare = os.path.join(st_bare, "vnext", "prototype") if st_bare else None
        nb_in_stand = bool(nb_bare) and os.path.isdir(nb_bare)
        if not st_bare:
            seen = "стенда в выводе нет — смотреть соседей негде"
        elif not os.path.isdir(st_bare):
            seen = "стенд уже убран набором — заглянуть в него нельзя"
        elif nb_in_stand:
            seen = f"в стенде соседи ЕСТЬ ({nb_bare}) — взяты не из копии"
        elif not green_bare:
            seen = f"в стенде соседей нет — save-phoenix.py не находит {NEIGHBOUR_BROKEN}"
        else:
            seen = "в стенде соседей нет"
        ok &= case("⑫ клон без соседнего каталога — прогон НЕ проходит, соседей в стенде нет (встречный к ⑪)",
                   not green_bare and "СЛОМАНО" in out_bare and st_bare is not None and SERVICE_LAID in out_bare
                   and NEIGHBOURS_LINE not in out_bare and not nb_in_stand,
                   f"код {code_bare}; в копии соседнего каталога нет; {seen}"
                   f"; строка «{NEIGHBOURS_LINE} …» {'есть' if NEIGHBOURS_LINE in out_bare else 'НЕТ'}"
                   f": прогон {'ПРОШЁЛ — соседей в копии нет, значит, они взяты не из неё' if green_bare else 'НЕ прошёл, это видно'}",
                   differ=True)
        if st_bare:
            mezo_stand.remove_tree(st_bare)   # сохранён набором для осмотра — здесь осматривать нечего

        # ⑬ ВСТРЕЧНЫЙ к ⑪: соседи берутся ИЗ КОПИИ, а не откуда-то ещё. Сломанный в копии сосед
        #    обязан провалить прогон — иначе стенд нашёл бы целую проверку в другом месте.
        nb_bad = copy_pack_layout(tmp, "pack-nb-broken", pack_build, break_files=(NEIGHBOUR_BROKEN,))
        out_nb_bad, code_nb_bad = run(nb_bad, ONLY_NEIGHBOURS)
        st_nb_bad = laid_stand(out_nb_bad)
        ok &= case("⑬ сломанный сосед в копии — прогон НЕ проходит (встречный к ⑪)",
                   GREEN_ONE not in out_nb_bad and "СЛОМАНО" in out_nb_bad and st_nb_bad is not None
                   and NEIGHBOURS_LINE in out_nb_bad and SERVICE_LAID in out_nb_bad,
                   f"код {code_nb_bad}; строка «{NEIGHBOURS_LINE} …» "
                   f"{'есть' if NEIGHBOURS_LINE in out_nb_bad else 'НЕТ'}; поломка {NEIGHBOUR_BROKEN} в "
                   f"<копия>/vnext/prototype {'дошла' if GREEN_ONE not in out_nb_bad else 'НЕ дошла'} до испытуемого",
                   differ=True)
        if st_nb_bad:
            mezo_stand.remove_tree(st_nb_bad)

    # критерий ④ карточки #682 — разбор исходников, а не поведение набора
    ok &= tested_choice_cases()

    return ok


# ═══ КРИТЕРИЙ ④ КАРТОЧКИ #682: НИКТО НЕ БЕРЁТ ИСПЫТУЕМОЕ МИМО ОБЩЕГО ВЫБОРА ═══════════════════
# Прежние случаи судят ПОВЕДЕНИЕ набора на копии. Этот судит ИСХОДНИКИ: приёмка, взявшая каталог
# инструментов у контейнера, названной копии не слышит вовсе — и, направленная на копию, испытывает
# живой файл, а где контура нет, не находит ничего. Поведением это не ловится: пока копия и живое
# совпадают, прогон проходит и там и там.
# Живой каталог, взятый по делу, приёмка объявляет сама, на строке или в двух строках над ней: отличить
# испытуемое от предмета сравнения разбор не умеет. Без причины пометка не действует.
MARK = "живой-каталог-умышленно"
MARK_WITH_REASON = re.compile("#.*" + MARK + r":\s*\w")
SOURCES = {"container_root": "container", "live_scripts": "tools", "_live_scripts": "tools",
           "live_db": "db", "live_db_for_check": "db"}
# own — от места самой приёмки: в контуре путь …/.mezosync/scripts оттуда ведёт в живой каталог
DOWN = {("container", ".mezosync"): "mezo", ("own", ".mezosync"): "mezo", ("own", ".."): "own", ("mezo", "scripts"): "tools"}
UP = {"tools": "mezo", "db": "mezo", "mezo": "container", "own": "own"}


def _down(places, parts):
    """Шаги вглубь: контейнер → .mezosync → scripts (tools) → что угодно внутри (file)."""
    for part in parts:
        for name in str(getattr(part, "value", "?")).split("/"):
            places = {"file" if p in ("tools", "file") else DOWN.get((p, name)) for p in places} - {None} if name else places
    return places


def _up(places):
    return {UP.get(p) for p in places} - {None}


def _places(n, names):
    """Куда ведёт выражение: container, own, mezo, tools, db или file; пусто — не каталог контейнера."""
    if isinstance(n, ast.Name):
        return names.get(n.id, set())
    if isinstance(n, ast.Attribute):
        return ({"tools"} if n.attr == "LIVE_SCRIPTS"
                else _up(_places(n.value, names)) if n.attr in ("parent", "parents") else set())
    if isinstance(n, ast.Subscript):     # parents[N]: выше первого шага важно только своё место
        return _places(n.value, names) & {"own"}
    if isinstance(n, ast.BinOp):
        return _down(_places(n.left, names), [n.right])
    if isinstance(n, ast.JoinedStr) and n.values:
        return _down(_places(n.values[0].value, names), n.values[1:])
    if isinstance(n, ast.IfExp):
        return _places(n.body, names) | _places(n.orelse, names)
    if isinstance(n, ast.BoolOp):
        return set().union(*(_places(v, names) for v in n.values))
    if isinstance(n, ast.Call):
        name = getattr(n.func, "attr", getattr(n.func, "id", ""))
        if name in SOURCES:
            return {SOURCES[name]}
        if name in ("resolve", "absolute", "joinpath", "as_posix", "expanduser"):
            return _down(_places(getattr(n.func, "value", None), names), n.args)
        if name == "dirname" and n.args:
            return _up(_places(n.args[0], names))
        if name in ("str", "Path", "PurePath", "join", "abspath", "realpath", "normpath", "normcase", "fspath") and n.args:
            return _down(_places(n.args[0], names), n.args[1:])
    return set()


def _reads_named(n):
    """Чтение MEZO_SCRIPTS_ROOT: get("…"), getenv("…"), environ["…"], «"…" in …», «"…" not in …»."""
    name = getattr(n.func, "attr", getattr(n.func, "id", "")) if isinstance(n, ast.Call) else ""
    read = (n.args[:1] if name in ("get", "getenv")
            else [n.slice] if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Load)
            else [n.left] if isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.In, ast.NotIn)) else [])
    return any(getattr(r, "value", "") == "MEZO_SCRIPTS_ROOT" for r in read)


def _module_search(n, up):
    """Каталог отдан только поиску модулей: sys.path или PYTHONPATH."""
    while not isinstance(n, ast.stmt):
        n, inner = up[n], n
        if (isinstance(n, ast.Call) and ast.unparse(n.func).startswith("sys.path.")
                or isinstance(n, ast.keyword) and n.arg == "PYTHONPATH"
                or isinstance(n, ast.Dict) and any(v is inner and getattr(k, "value", "") == "PYTHONPATH"
                                                   for k, v in zip(n.keys, n.values))
                or isinstance(n, ast.Assign) and any(word in ast.unparse(t) for t in n.targets
                                                     for word in ("sys.path", "PYTHONPATH"))):
            return True
    return False


def _tested_via_live(root: pathlib.Path):
    """Места, где приёмка берёт каталог инструментов контейнера или файл из него мимо mezo_target.

    Место — всякое употребление, кроме имени, данного каталогу (судится там, где имя употреблено), поиска
    модулей, сравнения и шага вверх: перечень запретных действий пропускал бы всё, чего в нём нет.
    ⛔ ГРАНИЦА: имена прослеживаются внутри ОДНОГО файла, без различия функций и только данные простым «имя = …».
    Не видны: контейнер, .mezosync или своё место, отданные функции или другому модулю, возвращённые своей функцией,
    лежащие в словаре, списке или поле; каталог программ, названный в теле класса; источник под другим именем, через
    getattr или from … import LIVE_SCRIPTS; своё место из sys.argv; путь из переменной среды, собранный через format,
    «%», замену, glob или в обёртке, которой нет в перечнях _places (lower, rstrip, expandvars и другие); часть пути
    другими словами, чем .mezosync и scripts; испытуемое, пришедшее через import после sys.path; копирование внутри
    sys.path и PYTHONPATH. Путь от своего места не судится во всём файле, если где-то в нём стоит get("MEZO_SCRIPTS_ROOT"),
    getenv, […], in или not in с этим именем, пусть даже о выводе инструмента или о среде стенда.
    Сравнение и шаг вверх узнаются только прямые: ==, !=, «каталог in …», .parent, dirname.
    Напрасно называются: имя, занятое потом другим каталогом; метод или поле чужого предмета с именем источника;
    .mezosync/scripts на любом шаге от своего места; поиск модулей не вызовом sys.path.…, не записью «… = …» и не
    ключом PYTHONPATH в {…}, в dict(…) или слева от «=»; папка внутри scripts или каталог в такой
    обёртке, отданные поиску модулей через имя;
    приёмка, которая читает MEZO_SCRIPTS_ROOT иначе, чем get("…"), getenv("…"), environ["…"], in и not in."""
    out = []
    for path in sorted(root.glob("bite-*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(text)
        except SyntaxError as e:
            out.append((path.name, e.lineno))   # не разбирается — тоже находка, а не «чисто»
            continue
        rows, nodes, grew = text.splitlines(), list(ast.walk(tree)), True
        # приёмка сама читает MEZO_SCRIPTS_ROOT — путь от своего места у неё запасной, без названного каталога
        names = {} if any(map(_reads_named, nodes)) else {"__file__": {"own"}}
        while grew:                      # имя через имя — пока находятся новые
            grew = False
            for n in nodes:
                got = _places(n.value, names) - {"file"} if isinstance(n, ast.Assign) else set()
                for t in n.targets if got else ():
                    if isinstance(t, ast.Name) and not got <= names.get(t.id, set()):
                        names[t.id] = names.get(t.id, set()) | got
                        grew = True
        up = {child: n for n in nodes for child in ast.iter_child_nodes(n)}
        for n in nodes:
            places = _places(n, names)
            if not places & {"tools", "file"} or isinstance(getattr(n, "ctx", None), (ast.Store, ast.Del)):
                continue
            owner = up[n]
            if isinstance(up[owner], ast.Call) and not _places(owner, names):
                owner = up[owner]            # метод каталога: resolve() ведёт дальше, glob() — уже обращение
            if (isinstance(owner, ast.Assign) and "file" not in places and all(isinstance(t, ast.Name) for t in owner.targets)
                    or ast.Compare in (type(owner), type(up[n])) or _places(owner, names) or _module_search(n, up)
                    or any(MARK_WITH_REASON.search(r) for r in rows[:n.lineno][-3:])):
                continue
            out.append((path.name, n.lineno))
    return sorted(set(out))


# Чем заменяется строка TAKEN в копии приёмки SAMPLE и сколько мест обязан назвать разбор: 1 — поломка, 0 — встречный
SAMPLE = "bite-guard-all-retired-wiring.py"
TAKEN = 'GUARD = str(mezo_target.script("guard-all.py"))'
CHOICE_FORMS = (
    ("путь от container_root()", 1,
     'GUARD = mezo_paths.container_root(__file__) / ".mezosync" / "scripts" / "guard-all.py"'),
    ("каталог копируется целиком", 1, 'shutil.copytree(mezo_paths.live_scripts(), "stand")'),
    ("имя через два присваивания", 1,
     'if sys.argv:\n    FIRST = mezo_paths.live_scripts()\nSECOND = FIRST\nGUARD = SECOND / "guard-all.py"'),
    ("запуск, где каталог стоит ещё и в PYTHONPATH", 1,
     'TOOLS = mezo_paths.live_scripts()\n'
     'subprocess.run([sys.executable, TOOLS / "guard-all.py"], env=dict(PYTHONPATH=str(TOOLS)))'),
    ("LIVE_SCRIPTS", 1, 'GUARD = mezo_target.LIVE_SCRIPTS / "guard-all.py"'),
    ("_live_scripts()", 1, 'GUARD = mezo_target._live_scripts() / "guard-all.py"'),
    ("рядом с базой", 1, 'GUARD = mezo_paths.live_db().parent / "scripts" / "guard-all.py"'),
    ("вверх от базы и вниз", 1,
     'ROOT = mezo_paths.live_db_for_check(__file__).parent.parent\nGUARD = ROOT / ".mezosync/scripts/guard-all.py"'),
    ("путь одной строкой, файл во вложенной папке", 1,
     'GUARD = mezo_paths.container_root(__file__) / ".mezosync/scripts/hooks/entry.py"'),
    ("перебор каталога", 1, 'FOUND = sorted(mezo_paths.live_scripts().glob("*.py"))'),
    ("условие", 1, 'TOOLS = mezo_paths.live_scripts() if sys.argv else None\nGUARD = TOOLS / "guard-all.py"'),
    ("условие наоборот", 1, 'TOOLS = None if sys.argv else mezo_paths.live_scripts()\nGUARD = TOOLS / "guard-all.py"'),
    ("или", 1, 'TOOLS = os.environ.get("X") or mezo_paths.live_scripts()\nGUARD = TOOLS / "guard-all.py"'),
    ("joinpath", 1, 'TOOLS = mezo_paths.container_root(__file__).joinpath(".mezosync", "scripts")\nprint(TOOLS)'),
    ("resolve", 1, 'TOOLS = mezo_paths.live_scripts().resolve()\nprint(TOOLS)'),
    ("absolute", 1, 'TOOLS = mezo_paths.live_scripts().absolute()\nprint(TOOLS)'),
    ("Path из частей", 1, 'TOOLS = Path(mezo_paths.container_root(__file__), ".mezosync", "scripts")\nprint(TOOLS)'),
    ("os.path.join", 1, 'TOOLS = os.path.join(mezo_paths.container_root(__file__), ".mezosync", "scripts")\nprint(TOOLS)'),
    *(("обёртка " + way.format("…"), 1,
       f'GUARD = Path({way.format("mezo_paths.container_root(__file__)")}) / ".mezosync/scripts/guard-all.py"')
      for way in ("PurePath({})", "os.path.abspath({})", "os.path.realpath({})", "os.path.normpath({})",
                  "os.path.normcase({})", "os.fspath({})", "{}.as_posix()", "{}.expanduser()")),
    ("склейка строк", 1, 'TOOLS = str(mezo_paths.container_root(__file__)) + "/.mezosync/scripts"\nprint(TOOLS)'),
    ("f-строка", 1, 'TOOLS = f"{mezo_paths.container_root(__file__)}/.mezosync/scripts"\nprint(TOOLS, f"")'),
    ("каталог в словаре", 1, 'ENV = {}\nENV["TOOLS"] = str(mezo_paths.live_scripts())'),
    ("Path от каталога базы", 1, 'GUARD = Path(mezo_paths.live_db().parent, "scripts", "guard-all.py")'),
    ("свойство каталога", 1, 'NAME = mezo_paths.live_scripts().name'),
    ("своя функция", 1, 'GUARD = resolve(mezo_paths.live_scripts())'),
    ("другой ключ рядом с PYTHONPATH", 1, 'ENV = dict(TOOLS=str(mezo_paths.live_scripts()), PYTHONPATH="")'),
    ("другой ключ словаря", 1, 'ENV = {"TOOLS": str(mezo_paths.live_scripts()), "PYTHONPATH": ""}'),
    ("пометка без причины", 1, f'# {MARK}:\nGUARD = mezo_paths.live_scripts() / "guard-all.py"'),
    ("пометка тремя строками выше", 1,
     f'# {MARK}: сличается с копией\n#\n#\nGUARD = mezo_paths.live_scripts() / "guard-all.py"'),
    ("пометка в строке программы, а не в примечании", 1,
     f'NOTE = "{MARK}: сличается"\nGUARD = mezo_paths.live_scripts() / "guard-all.py"'),
    ("файл по имени и шаг вверх", 1, 'HOME = (mezo_paths.live_scripts() / TOOL).parent\nprint(HOME)'),
    ("от своего места", 1,
     'GUARD = Path(__file__).resolve().parent.parent / ".mezosync" / "scripts" / "guard-all.py"'),
    ("от своего места через parents", 1, 'GUARD = Path(__file__).parents[1] / ".mezosync/scripts/guard-all.py"'),
    ("от своего места, а переменная только снята", 1,
     'os.environ.pop("MEZO_SCRIPTS_ROOT", None)\nGUARD = Path(__file__).parents[1] / ".mezosync/scripts/guard-all.py"'),
    *((f"от своего места, а рядом {near}", 1, near + '\nGUARD = Path(__file__).parents[1] / ".mezosync/scripts/guard-all.py"')
      for near in ('NAMED = os.environ.get("MEZO_SCRIPTS_ROOT_OLD")', 'NAMED = os.environ.get("X", "MEZO_SCRIPTS_ROOT")',
                   'os.environ["MEZO_SCRIPTS_ROOT"] = "stand"',
                   'NAMED = os.environ["X"]', 'NAMED = "MEZO_SCRIPTS_ROOT" == __name__',
                   'print("MEZO_SCRIPTS_ROOT")', '# os.environ.get("MEZO_SCRIPTS_ROOT")')),
    ("от своего места через «..»", 1,
     'MINE = os.path.dirname(os.path.abspath(__file__))\n'
     'GUARD = os.path.join(MINE, "..", ".mezosync", "scripts", "guard-all.py")'),
    ("файл не разбирается", 1, 'GUARD = ('),
    ("каталог в sys.path", 0, 'sys.path.insert(0, str(mezo_paths.live_scripts()))'),
    ("sys.path целиком", 0, 'sys.path = [str(mezo_paths.live_scripts())] + sys.path'),
    ("каталог в PYTHONPATH", 0, 'ENV = dict(PYTHONPATH=str(mezo_paths.live_scripts()))'),
    ("PYTHONPATH в словаре", 0, 'ENV = {"TOOLS": "", "PYTHONPATH": str(mezo_paths.live_scripts())}'),
    ("PYTHONPATH присвоен", 0, 'os.environ["PYTHONPATH"] = str(mezo_paths.live_scripts())'),
    ("условие и «или», отданные поиску модулей", 0,
     'TOOLS = (mezo_paths.live_scripts() if sys.argv else None) or mezo_paths.live_scripts()\nsys.path.append(str(TOOLS))'),
    ("каталог уровнем выше", 0, 'print(mezo_paths.live_scripts().parent)'),
    ("путь дальше по методам", 0, 'TOOLS = Path(mezo_paths.live_scripts().resolve()).absolute()'),
    ("сравнение с живым каталогом", 0, 'SAME = mezo_target.scripts_root() == mezo_target.LIVE_SCRIPTS'),
    ("сравнение внутри вызова", 0, 'print(mezo_target.scripts_root() == mezo_target.LIVE_SCRIPTS)'),
    ("от своего места, если копия не названа", 0,
     'NAMED = os.environ.get("MEZO_SCRIPTS_ROOT")\n'
     'GUARD = Path(NAMED or Path(__file__).parents[1] / ".mezosync/scripts") / "guard-all.py"'),
    ("то же через getenv", 0,
     'NAMED = os.getenv("MEZO_SCRIPTS_ROOT")\nGUARD = NAMED or Path(__file__).parents[1] / ".mezosync/scripts/guard-all.py"'),
    ("то же через environ[…]", 0,
     'NAMED = os.environ["MEZO_SCRIPTS_ROOT"]\nGUARD = NAMED or Path(__file__).parents[1] / ".mezosync/scripts/guard-all.py"'),
    ("то же через not in", 0,
     'ALONE = "MEZO_SCRIPTS_ROOT" not in os.environ\nGUARD = Path(__file__).parents[1] / ".mezosync/scripts/guard-all.py"'),
    ("то же через in", 0,
     'NAMED = "MEZO_SCRIPTS_ROOT" in os.environ\nGUARD = Path(__file__).parents[1] / ".mezosync/scripts/guard-all.py"'),
    ("каталог пакета от своего места", 0, 'GUARD = Path(__file__).parents[2] / "scripts" / "guard-all.py"'),
    ("другой каталог контейнера", 0, 'LOG = mezo_paths.container_root(__file__).parent / ".mezosync" / "logs"'),
    ("имя снято", 0, 'TOOLS = mezo_paths.live_scripts()\ndel TOOLS'),
    ("имя занято заново", 0, 'TOOLS = mezo_paths.live_scripts()\nfor TOOLS in ():\n    pass'),
    ("пометка с причиной", 0, f'# {MARK}: сличается с копией\nGUARD = mezo_paths.live_scripts() / "guard-all.py"'),
    ("пометка после других слов примечания", 0,
     f'GUARD = mezo_paths.live_scripts() / "guard-all.py"  # образец; {MARK}: сличается с копией'),
    ("dirname с именованным аргументом", 0, 'print(os.path.dirname(p=__file__))'),
    ("пометка двумя строками выше", 0, f'# {MARK}:сличается\n#\nGUARD = mezo_paths.live_scripts() / "guard-all.py"'),
)


def tested_choice_cases() -> bool:
    """Случаи ⑭–⑰ критерия ④ карточки #682."""
    here = pathlib.Path(HERE)
    found = _tested_via_live(here)
    ok = case("⑭ ни одна приёмка не берёт испытуемое мимо общего выбора (разбор исходников)",
              not found,
              f"мест: {len(found)}"
              + ("" if not found else " — " + "; ".join(f"{name}:{line}" for name, line in found)
                 + f". Бери через mezo_target.script или scripts_root; живой каталог нужен по делу — «# {MARK}: причина»"),
              differ=True)

    # ⑮–⑰ НАРОЧНЫЕ ПОЛОМКИ И ВСТРЕЧНЫЕ: в КОПИИ одной приёмки меняется строка, где берётся испытуемое.
    #    Копия кладётся в отдельный каталог — файлы пакета не трогаются.
    text = (here / SAMPLE).read_text(encoding="utf-8")
    if text.count(TAKEN) != 1:
        return case("⑮ НАРОЧНАЯ ПОЛОМКА: образец для поломки не найден",
                    False, f"в {SAMPLE} нет строки, которую можно сломать —"
                    " случай ⑭ остался бы без различителя", differ=True) and ok
    with tempfile.TemporaryDirectory(prefix="bite-target-choice-") as tmp:
        def places_with(code):
            (pathlib.Path(tmp) / SAMPLE).write_bytes(text.replace(TAKEN, code).encode("utf-8"))
            return len(_tested_via_live(pathlib.Path(tmp)))

        hurt = places_with(TAKEN.replace("mezo_target.script(", "(mezo_paths.live_scripts() / "))
        ok &= case("⑮ НАРОЧНАЯ ПОЛОМКА: прежняя форма в копии приёмки ⇒ ⑭ её НАХОДИТ",
                   hurt == 1, f"в поломанной копии найдено {hurt}" + ("" if hurt else " — разбор слеп"), differ=True)
        for title, want in (("⑯ НАРОЧНЫЕ ПОЛОМКИ: каждую другую форму ⑭ НАХОДИТ", 1),
                            ("⑰ ВСТРЕЧНЫЕ: что разрешено, находкой не становится", 0)):
            seen = {what: places_with(code) for what, count, code in CHOICE_FORMS if count == want}
            ok &= case(title, set(seen.values()) == {want},
                       " · ".join(f"{what}: {count}" for what, count in seen.items()) + f" (ждём по {want})", differ=True)
    return ok


if __name__ == "__main__":
    sys.exit(main())
