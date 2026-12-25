# -*- coding: utf-8 -*-
r"""bite-all-verdict.py — приёмка приговора общего прогона bite-all.py: «не запустилась»
ставится только по ПРИМЕТЕ ЦЕЛЫМ СЛОВОМ и только когда приёмка не напечатала ни одного
своего случая — а не по подстроке в тексте случаев.

═══ ЧТО БЫЛО (возврат карточки #659 по ①, находка COORD 26.09, записка #5398)
Примета «не найден» искалась подстрокой во всём выводе приёмки. Приёмка поиска по памяти
печатает обычные строки случаев «код 2 → не найдено (ждали …)» — и её настоящий провал
с кодом 1 общий прогон называл «не запустилась». Живой итог по сути был «сломано 2»,
а читался «сломано 1».

═══ ВТОРОЙ ВОЗВРАТ (находка COORD 26.09 21:28 UTC, записка #5403)
И ЦЕЛЫМ словом примета стоит в тексте случая: «ответ снова не найден» у
bite-bridge-own-letters.py — её провал случая ⑤ на новом контуре печатался «не запустилась».
Теперь примета судит только вывод, где приёмка не напечатала ни одного своего случая.

═══ СЛУЧАИ
    ① провал (код 1) со строкой случая «не найдено (ждали …)» — приговор «СЛОМАНО»
    ② ВСТРЕЧНЫЙ: провал со строкой «ERR: файл не найден», случаев нет — «не запустилась», как прежде
    ③ ВСТРЕЧНЫЙ: код 2 — отказ мерить, как прежде
    ④ ОБРАТНЫЙ ХОД: прежнее правило (подстрока) на выводе ① — снова «не запустилась»
    ⑤ провал с напечатанными случаями, где примета стоит ЦЕЛЫМ словом в тексте случая — «СЛОМАНО»
    ⑥ ОБРАТНЫЙ ХОД: правило «только целым словом» (без проверки случаев) на выводе ⑤ — «незапуск»
    ⑦ ВСТРЕЧНЫЙ: трасса падения до первого случая (ModuleNotFoundError) — «не запустилась»

═══ КАРТОЧКИ #759 И #760 (набор приёмок: код выхода, --verbose, принята с пропуском)
    ⑧  одна не запустившаяся и остальные прошедшие — код выхода набора 2 (карточка #759, пункт ①)
    ⑨  ВСТРЕЧНЫЙ: всё прошло — код 0
    ⑩  ВСТРЕЧНЫЙ: есть сломанная — код 1
    ⑪  ВСТРЕЧНЫЙ: сломанная вместе с не запустившейся — код 1 (сломанная сильнее)
    ⑫  ВСТРЕЧНЫЙ: настоящий отказ мерить (код 2) — «⚠️ … не запустилась», в «принято с пропуском» не идёт (#760 ④)
    ⑬  приёмка, принявшая себя с пропуском (код 2 как у bite-launcher-forms и код 0), — «✅ принята, пропущено N»,
        в «НЕ ПРОВЕРЕНО» не идёт, код набора 0, в итоге «принято с пропуском: K» (карточка #760, пункт ③)
    ⑭  ВСТРЕЧНЫЙ к ⑬: отказ с числом «не проверено» без слова «принята» и «НЕ ПРИНЯТ … пропущено» остаются отказом
    ⑮  --verbose печатает вывод приёмки ЦЕЛИКОМ, строка «ИТОГ: …» из середины вывода видна (карточка #760, пункт ①)
    ⑯  ВСТРЕЧНЫЙ к ⑮: без --verbose — прежний хвост из шести непустых строк, строки «ИТОГ: …» нет
    ⑰  число пропуска в ЦИТАТЕ — не пропуск (карточка #806): подробность случая с отступом («…не проверено 7»)
        и итог испытуемого инструмента ВЫШЕ приговора приёмки («ИТОГ: … пропущено 1») — «свойство держится»;
        итог инструмента стоит и внутри десяти последних строк, и за ними: приговор от хвоста не зависит
    ⑱  ВСТРЕЧНЫЙ к ⑰: собственный итог приёмки («ИТОГ: … · пропущено 2») и строка «⚪ не проверено 1» после
        приговора — по-прежнему «принята, пропущено N»
    ⑲  ОБРАТНЫЙ ХОД: прежнее правило (любое число в десяти последних строках) на выводах ⑰ — снова пропуск, а
        на том же итоге за последними десятью строками его нет: приговор зависел от длины хвоста
    Случаи ⑧–⑪, ⑬, ⑮, ⑯, ⑰ гоняют сам bite-all.py подложенным каталогом приёмок (--dir) и подложенной копией
    «лежащей контуром» (--target): код выхода и текст читаются у настоящего набора, а не у его функции.

═══ НАХОДКА ПРИЁМКИ 05.12.2026 (потолок времени долгой приёмки)
    ⑳  у приёмки сверки тел (bite-guard-verify-line.py) свой потолок: без ключа --timeout он выше замера под
        нагрузкой (1494 с) и в полном наборе, и в наборе ядра; у прочих приёмок — общий
    ㉑  ВСТРЕЧНЫЙ к ⑳: потолок, названный ключом --timeout, действует и на неё — настоящий набор с подложенной
        долгой приёмкой под этим именем и «--timeout 1» печатает «не запустилась — потолок времени», код 2
    ㉒  ОБРАТНЫЙ ХОД: прежнее правило (один потолок на всех) — общий потолок ниже замера без нагрузки (998 с)

═══ РЕЖИМ ВНЕ CI (--outside-ci): настоящий набор по ПОДДЕЛКЕ пакета (--pack), день прогона назван (--today)
    Н1–Н6    исход по коду: код 1 с провалом случаев и падение на импорте — мертва; код 2 с выводом — отказ среды с
             причиной; код 2 без вывода и код 3 — мертва; своя итоговая строка «ПРИНЯТА … пропущено 2» с кодом 2 —
             «принята, часть случаев не проверена» (первая примета)
    Н7–Н12   перечень известных: «известна» и «известный отказ» в срок · срок вчера не действует · день срока
             действует · строка у прошедшей и строка не того вида — «строка устарела»
    Н13–Н18  кто в наборе: имена из одной строки run:, блока «|» и значения «>-» — нет; имя в комментарии YAML и в
             строке-комментарии блока — да; три каталога; одноимённые — путём, шаг и строка перечня с путём
             называют одну из двух
    Н19–Н20  девять чисел итога, код 1 и файл итога при провале
    Н21–Н27  правила перечня: срок через 45 суток принят, через 46 — отказ начинать; приёмки нет в наборе; вид не из
             двух слов; путь машины в причине (двоеточие времени и путь пакета — не путь машины); файл итога при
             отказе начинать
    Н28–Н35  код набора: отказ без строки — 2; известные код не поднимают — 0; устаревшая строка — 1; бюджет:
             меньше запаса — не дошли, чуть больше — дошли; свой потолок долгой приёмки больше остатка — не дошла,
             меньше — прошла; предел времени — «не уложилась»
    Н36–Н38  --outside-ci с --only — отказ; нет .github/workflows — отказ; ключи режима в обычном режиме — отказ
    Н39      мёртвая без строки при отказе без строки и без устаревших строк — код 1: мёртвая сильнее отказа
    Н40–Н48  код 2 с выводом — по обе стороны каждой приметы «принята, часть случаев не проверена»: фраза уборки
             стенда есть — принята, нет — отказ; своя итоговая строка с числом при прошедших случаях — принята; то же
             без прошедших случаев, с провалившимся случаем, с «НЕ ЗАПУСТИЛАСЬ» и с числом 0 — отказ; причина отказа —
             последняя строка без отступа мимо хвостов «📂» и «🧹», а когда все строки с отступом — последняя непустая
    Н49–Н51  прошедшая вместе с принятой — код 0 и своё число итога; принятая со строкой перечня в срок — строка
             устарела, код 1; со строкой, чей срок вышел, — строка не действует и не устарела, код 0
    Н52–Н55  защиты третьей приметы от отказа, в выводе которого нашлась строка «✅»: свой итог «не проверено 5 из
             5» — отказ; строка заголовка «⛔» без отступа — отказ; свой итог «поставленных 0» — отказ; ВСТРЕЧНЫЙ:
             «не проверено 1 из 3 (поставленных 2 …)» — принята
    Каждая нарочная поломка OUTSIDE_CI_BREAKS — копия bite-all.py с правкой одного правила — обязана провалить ровно
    свои случаи (ключ --break гоняет одну). Случаи ①–㉒ обычного режима гоняются без правки своих ожиданий.
    Поломки границы «принята, часть случаев не проверена» и что каждая проваливает:
      partial-is-refusal ........ принятая считается отказом — проваливает ровно Н3 Н19 Н40 Н42 Н49 Н50 Н51 Н55
      sign3-no-passed-case ...... третья примета без строки прошедшего случая — проваливает ровно Н43
      sign3-ignores-failed ...... третья примета не смотрит на провалившийся случай — проваливает ровно Н44
      reason-last-line .......... причина отказа — снова просто последняя строка — проваливает ровно Н47
      partial-raises-code ....... принятая поднимает код набора — проваливает ровно Н49 Н51
      partial-line-not-stale .... строка перечня у принятой не устаревает — проваливает ровно Н50
      sign3-ignores-refusal-head ..... третья примета не смотрит на заголовок отказа «⛔» — проваливает ровно Н53
      sign3-all-skipped-accepted ..... итог «N из N» не считается «не измерено ничего» — проваливает ровно Н52
      sign3-any-of-refused ........... любое «N из M» считается «не измерено ничего» — проваливает ровно Н55
      sign3-none-measured-accepted ... итог «поставленных 0» не считается «не измерено ничего» — проваливает ровно Н54

═══ ГРАНИЦА
Судится функция приговора verdict() из самого bite-all.py (берётся из исходника, не
переписана здесь). Какие приметы вообще считать признаком незапуска — приёмка не судит.
Приёмки в подложенном каталоге — заглушки с заданным кодом и текстом, а не настоящие: что настоящая
bite-launcher-forms печатает именно так, видно из её строк 1165–1184, а не из этого прогона.
Режим вне CI судится по подделке пакета: что настоящие workflows пакета называют приёмки именно в строках run:, а не
иначе (составной action, скрипт), этот прогон не проверяет. Прогон по настоящим каталогам пакета здесь не делается.
"""
import argparse
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNNER = HERE / "bite-all.py"

results: list[tuple[str, bool, str]] = []


def record_case(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))
    print(f"{'✅' if ok else '🔴'} {name}")
    print(f"   {detail}")


def load_runner():
    """Загрузить bite-all.py как модуль (имя с дефисом — через importlib)."""
    spec = importlib.util.spec_from_file_location("bite_all_runner", RUNNER)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(HERE))
    spec.loader.exec_module(module)
    return module


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка приговора общего прогона bite-all.py и его режима вне CI")
    ap.add_argument("--break", dest="break_name", choices=sorted(OUTSIDE_CI_BREAKS),
                    help="только одна нарочная поломка режима вне CI (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    if not RUNNER.exists():
        print(f"⚪ не проверено: рядом нет bite-all.py ({RUNNER})")
        return 2
    if a.break_name:
        got = outside_ci_cases(a.break_name)
        if got is None:
            return 2
        _failed, caught, total = got
        print(f"\n{'✅ ПРИНЯТО' if caught == total else '🔴 НЕ ПРИНЯТО'} — нарочная поломка «{a.break_name}» "
              f"{'провалила ровно свои случаи' if caught == total else 'провалила не ровно свои случаи'}")
        return 0 if caught == total else 1
    runner = load_runner()
    case_text = ("🔴 ③ встречный случай: найдено 0 из 5\n"
                 "   n1 «права на отправку кода» код 2 → не найдено (ждали «08.08»)\n")
    mark, word = runner.verdict(1, case_text)
    record_case("① провал со строкой случая «не найдено (ждали …)» — приговор «СЛОМАНО»",
                word == "СЛОМАНО", f"приговор: {mark} {word}")
    mark2, word2 = runner.verdict(1, "ERR: файл не найден: C:/x/y.py\n")
    record_case("② ВСТРЕЧНЫЙ: «файл не найден» — по-прежнему «не запустилась»",
                word2 == "не запустилась", f"приговор: {mark2} {word2}")
    mark3, word3 = runner.verdict(2, "⚪ не проверено: испытуемого нет\n")
    record_case("③ ВСТРЕЧНЫЙ: код 2 — отказ мерить, как прежде",
                word3.startswith("не запустилась (отказ мерить"), f"приговор: {mark3} {word3}")
    old_rule = any(m in case_text.lower() for m in runner.CANT_START)
    record_case("④ ОБРАТНЫЙ ХОД: прежнее правило (подстрока) видит в выводе ① «незапуск»",
                old_rule, "разница двух правил и есть починка; сойдись они — ① прошёл бы по другой причине")
    # ⑤ — живой вывод bite-bridge-own-letters.py на новом контуре (записка #5403), сокращён
    word_case_text = ("🔴 ⑤ писем в папках мостов больше нуля\n"
                      "   писем: 0\n"
                      "✅ ⑬ ОБРАТНЫЙ ХОД: без имени вопроса (прежнее сличение по темам) ответ снова не найден\n"
                      "   разница двух прогонов и есть починка\n")
    mark5, word5 = runner.verdict(1, word_case_text)
    record_case("⑤ провал с напечатанными случаями и приметой ЦЕЛЫМ словом в тексте случая — «СЛОМАНО»",
                word5 == "СЛОМАНО", f"приговор: {mark5} {word5}")
    word_rule_only = bool(runner.CANT_START_RE.search(word_case_text.lower()))
    record_case("⑥ ОБРАТНЫЙ ХОД: правило «только целым словом» видит в выводе ⑤ «незапуск»",
                word_rule_only, "без проверки напечатанных случаев вывод ⑤ снова читался бы «не запустилась»")
    mark7, word7 = runner.verdict(1, "Traceback (most recent call last):\n"
                                     "ModuleNotFoundError: No module named 'mezo_stand'\n")
    record_case("⑦ ВСТРЕЧНЫЙ: трасса падения до первого случая — «не запустилась»",
                word7 == "не запустилась", f"приговор: {mark7} {word7}")

    exit_code_and_skip_cases(runner)
    ceiling_cases(runner)
    got = outside_ci_cases(None)
    if got is None:
        return 2
    _outside_failed, caught, total = got

    failed = [n for n, ok, _ in results if not ok]
    ok = not failed and caught == total
    print("")
    print(f"{'✅ ПРИГОВОР ОБЩЕГО ПРОГОНА — ПРИНЯТО' if ok else '🔴 НЕ ПРИНЯТО'} — случаев {len(results)},"
          f" встречных 11, обратный ход 4; из них режима вне CI {len(OUTSIDE_CASE_NAMES)} · нарочных поломок"
          f" режима вне CI провалили ровно свои случаи {caught} из {total}")
    return 0 if ok else 1


# ═══ КАРТОЧКИ #759 И #760: код выхода набора, --verbose, «принята с пропуском» ═══
PASS_BITE = 'print("✅ случай")\n'
STUCK_BITE = 'import sys\nprint("⛔ НЕ ЗАПУСТИЛАСЬ: нужен контур")\nsys.exit(2)\n'
FAIL_BITE = 'import sys\nprint("🔴 случай")\nsys.exit(1)\n'
# как bite-launcher-forms.py:1165-1184: принята, часть случаев не проверена — код 2
SKIP_CODE2_BITE = ('import sys\nprint("✅ случай")\n'
                   'print("✅ ПРОВЕРКА ПРИНЯТА — случаев 35, различающих 34 · пропущено 2")\n'
                   'print("⚪ не проверено 2: первый · второй")\nsys.exit(2)\n')
SKIP_CODE0_BITE = ('print("✅ случай")\n'
                   'print("✅ ПРОВЕРКА ПРИНЯТА — случаев 4 · пропущено 3")\n')
# карточка #806: число стоит в ЦИТАТЕ, сама приёмка ничего не пропускала. Живые образцы 05.12.2026:
# bite-copy-asymmetry.py (подробность случая ⑦) и bite-memory-section-refs.py (итог испытуемой проверки,
# напечатанный выше приговора приёмки) — обе набор подписывал «принята, пропущено N».
QUOTED_DETAIL_LINES = ["✅ ⑦ успех сам называет свою границу",
                       "   каталоги совпали файл в файл, а прогон дал 34 против «сломано 2, не проверено 7»",
                       "✅ ПРИЗНАК ПРИНЯТ — случаев 7, различающих 6"]
TOOL_SUMMARY_LINES = ["ИТОГ: ролей 1 · найдено 0 · в архиве 0 · без адресата 1 · пометок о снятии пропущено 1",
                      "✅ случай: запись без адресата названа",
                      "✅ ПРИЁМКА ПРИНЯТА — случаев 23"]
FAR_SUMMARY_LINES = [TOOL_SUMMARY_LINES[0], *(f"✅ случай {n}" for n in range(1, 13)), TOOL_SUMMARY_LINES[-1]]
QUOTED_DETAIL_BITE = "".join(f"print({line!r})\n" for line in QUOTED_DETAIL_LINES)
TOOL_SUMMARY_BITE = "".join(f"print({line!r})\n" for line in TOOL_SUMMARY_LINES)
FAR_SUMMARY_BITE = "".join(f"print({line!r})\n" for line in FAR_SUMMARY_LINES)
# длинный вывод: строка «ИТОГ» стоит в СЕРЕДИНЕ, после неё ещё двенадцать строк (как «границы замера» у bite-find-owner-word)
LONG_LINES = (["🔴 случай"] + [f"строка {i}" for i in range(1, 9)] + ["ИТОГ: прошло 48 · пало 0"]
              + [f"граница замера {i}" for i in range(1, 13)])
LONG_BITE = ("import sys\n" + "".join(f"print({line!r})\n" for line in LONG_LINES) + "sys.exit(1)\n")
TAIL_PREFIX = " " * 8


def run_set(runner_path, files, extra=()):
    """Гонять НАСТОЯЩИЙ набор по подложенному каталогу приёмок (--dir) и копии, лежащей контуром (--target).
    (код выхода набора, весь вывод)."""
    with tempfile.TemporaryDirectory(prefix="bite-all-verdict-") as tmp:
        bites_dir = Path(tmp) / "bites"
        bites_dir.mkdir()
        stand = Path(tmp) / "stand"
        target = stand / ".mezosync" / "scripts"
        target.mkdir(parents=True)
        (target.parent / "mezosync.db").write_bytes(b"x")   # непустая база рядом: копия «лежит контуром», раскладка не нужна
        for name, body in files.items():
            (bites_dir / name).write_text(body, encoding="utf-8")
        # копии провалов набор кладёт во временный каталог: пусть это будет наш, он уйдёт вместе с остальным
        own_temp = Path(tmp) / "own-temp"
        own_temp.mkdir()
        # Среда набора закреплена за подложенным стендом. Без этого набор получал MEZO_CONTAINER вызывающего:
        # запущенный из живого контура, он искал бы «свой» контур в нём, а не в стенде. Проверка контура
        # «приёмки: env закреплённого стенда» назвала этот вызов новым после установки выпуска 18.11.
        import mezo_stand   # лежит рядом с приёмкой; каталог приёмки — первый в пути поиска при запуске файла
        env = mezo_stand.stand_env(stand, PYTHONIOENCODING="utf-8", TEMP=str(own_temp), TMP=str(own_temp),
                                   TMPDIR=str(own_temp))
        r = subprocess.run([sys.executable, str(runner_path), "--dir", str(bites_dir), "--target", str(target),
                            "--timeout", "60", *extra], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", cwd=str(HERE), env=env)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def line_of(out: str, needle: str) -> str:
    return next((l for l in out.splitlines() if needle in l), "")


def tail_lines(out: str, name: str):
    """Строки с отступом из вывода набора, идущие после строки приёмки `name` до разделителя итога
    (без строки о сохранении полного вывода)."""
    lines, got, on = out.splitlines(), [], False
    for l in lines:
        if not on:
            on = name in l and not l.startswith(TAIL_PREFIX)
            continue
        if l.startswith("-" * 10):
            break
        if l.startswith(TAIL_PREFIX) and "📄" not in l:
            got.append(l[len(TAIL_PREFIX):])
    return got


def exit_code_and_skip_cases(runner) -> None:
    runner_path = RUNNER
    code8, out8 = run_set(runner_path, {"bite-zz-a.py": PASS_BITE, "bite-zz-b.py": PASS_BITE,
                                        "bite-zz-stuck.py": STUCK_BITE})
    record_case("⑧ карточка #759: одна не запустившаяся, остальные прошли — код выхода набора 2",
                code8 == 2 and "НЕ ПРОВЕРЕНО 1" in out8,
                f"код {code8}; итог: {line_of(out8, 'НЕ ПРОВЕРЕНО')!r}")
    code9, out9 = run_set(runner_path, {"bite-zz-a.py": PASS_BITE, "bite-zz-b.py": PASS_BITE})
    record_case("⑨ ВСТРЕЧНЫЙ: всё прошло — код 0",
                code9 == 0 and "держится 2 · сломано 0 · НЕ ПРОВЕРЕНО 0" in out9,
                f"код {code9}; итог: {line_of(out9, 'НЕ ПРОВЕРЕНО')!r}")
    code10, out10 = run_set(runner_path, {"bite-zz-a.py": PASS_BITE, "bite-zz-fail.py": FAIL_BITE})
    record_case("⑩ ВСТРЕЧНЫЙ: есть сломанная — код 1",
                code10 == 1 and "сломано 1" in out10,
                f"код {code10}; итог: {line_of(out10, 'НЕ ПРОВЕРЕНО')!r}")
    code11, out11 = run_set(runner_path, {"bite-zz-fail.py": FAIL_BITE, "bite-zz-stuck.py": STUCK_BITE,
                                          "bite-zz-a.py": PASS_BITE})
    record_case("⑪ ВСТРЕЧНЫЙ: сломанная вместе с не запустившейся — код 1 (сломанная сильнее)",
                code11 == 1 and "сломано 1" in out11 and "НЕ ПРОВЕРЕНО 1" in out11,
                f"код {code11}; итог: {line_of(out11, 'НЕ ПРОВЕРЕНО')!r}")

    stuck_line = line_of(out8, "bite-zz-stuck.py")
    record_case("⑫ ВСТРЕЧНЫЙ: настоящий отказ мерить (код 2) — «⚠️ … не запустилась», не «принята с пропуском»",
                stuck_line.startswith("⚠️") and "не запустилась (отказ мерить, код 2)" in stuck_line
                and "принято с пропуском: 0" in out8,
                f"строка приёмки: {stuck_line!r}")

    code13, out13 = run_set(runner_path, {"bite-zz-a.py": PASS_BITE, "bite-zz-skip2.py": SKIP_CODE2_BITE,
                                          "bite-zz-skip0.py": SKIP_CODE0_BITE})
    line2, line0 = line_of(out13, "bite-zz-skip2.py"), line_of(out13, "bite-zz-skip0.py")
    record_case("⑬ карточка #760: принятая с пропуском (код 2 и код 0) — «✅ принята, пропущено N», не «не запустилась», код набора 0",
                line2.startswith("✅") and "принята, пропущено 2" in line2
                and line0.startswith("✅") and "принята, пропущено 3" in line0
                and "НЕ ПРОВЕРЕНО 0" in out13 and "принято с пропуском: 2" in out13 and code13 == 0,
                f"код {code13}; строки: {line2!r} · {line0!r}; итог: {line_of(out13, 'НЕ ПРОВЕРЕНО')!r}")

    refusal_with_number = runner.verdict(2, "⚪ не проверено 3: первый · второй\n")
    not_accepted = runner.verdict(2, "🔴 НЕ ПРИНЯТ — случаев 5 · пропущено 1\n")
    record_case("⑭ ВСТРЕЧНЫЙ к ⑬: отказ с числом «не проверено» и «НЕ ПРИНЯТ … пропущено» остаются отказом (код 2)",
                refusal_with_number[0] == "⚠️" and not_accepted[0] == "⚠️",
                f"без слова «принята»: {refusal_with_number} · «НЕ ПРИНЯТ»: {not_accepted}")

    code17, out17 = run_set(runner_path, {"bite-zz-a.py": PASS_BITE, "bite-zz-quote.py": QUOTED_DETAIL_BITE,
                                          "bite-zz-tool.py": TOOL_SUMMARY_BITE, "bite-zz-far.py": FAR_SUMMARY_BITE})
    line_q, line_t, line_f = (line_of(out17, f"bite-zz-{name}.py") for name in ("quote", "tool", "far"))
    record_case("⑰ карточка #806: число в ЦИТАТЕ (подробность случая с отступом · итог испытуемого инструмента "
                "выше приговора — внутри десяти последних строк и за ними) — не пропуск",
                all("свойство держится" in line for line in (line_q, line_t, line_f))
                and "держится 4" in out17 and "принято с пропуском: 0" in out17 and code17 == 0,
                f"код {code17}; строки: {line_q!r} · {line_t!r} · {line_f!r}; "
                f"итог: {line_of(out17, 'НЕ ПРОВЕРЕНО')!r}")

    own_total = runner.verdict(0, "✅ случай\n✅ ИТОГ: 5 из 5 · различающих 4 · пропущено 2 (первый второй)\n")
    after_verdict = runner.verdict(0, "✅ ФАЙЛ ПУТЕЙ — ПРИНЯТО — случаев 9 из 9\n"
                                      "⚪ не проверено 1: связь — причина названа выше\n")
    record_case("⑱ ВСТРЕЧНЫЙ к ⑰: собственный итог «ИТОГ: … пропущено 2» и «⚪ не проверено 1» после приговора — "
                "по-прежнему пропуск",
                own_total[1] == "принята, пропущено 2" and after_verdict[1] == "принята, пропущено 1",
                f"собственный итог: {own_total} · строка после приговора: {after_verdict}")

    def old_rule(text: str) -> int:
        """Прежнее правило: любое число после «пропущено» / «не проверено» в хвосте вывода."""
        tail = [l for l in text.splitlines() if l.strip()][-runner.SKIP_TAIL_LINES:]
        return next((int(m.group(1)) for m in map(runner.SKIP_RE.search, reversed(tail))
                     if m and int(m.group(1))), 0)

    old_q, old_t, old_f = (old_rule("\n".join(lines))
                           for lines in (QUOTED_DETAIL_LINES, TOOL_SUMMARY_LINES, FAR_SUMMARY_LINES))
    record_case("⑲ ОБРАТНЫЙ ХОД: прежнее правило (любое число в хвосте) видит в выводах ⑰ «пропуск»",
                old_q == 7 and old_t == 1 and old_f == 0,
                f"прежнее правило: подробность случая → {old_q}, итог инструмента → {old_t}, он же за последними "
                f"десятью строками → {old_f}; "
                f"разница двух правил и есть починка")

    code15, out15 = run_set(runner_path, {"bite-zz-long.py": LONG_BITE}, ("--verbose",))
    got15 = tail_lines(out15, "bite-zz-long.py")
    record_case("⑮ карточка #760: --verbose печатает вывод приёмки ЦЕЛИКОМ — строка «ИТОГ: …» из середины видна",
                got15 == LONG_LINES, f"код {code15}; напечатано строк {len(got15)} из {len(LONG_LINES)}; "
                f"«ИТОГ» {'есть' if 'ИТОГ: прошло 48 · пало 0' in got15 else 'НЕТ'}")

    code16, out16 = run_set(runner_path, {"bite-zz-long.py": LONG_BITE})
    got16 = tail_lines(out16, "bite-zz-long.py")
    record_case("⑯ ВСТРЕЧНЫЙ к ⑮: без --verbose — ровно шесть последних непустых строк, строки «ИТОГ: …» нет",
                got16 == LONG_LINES[-6:] and "ИТОГ: прошло 48 · пало 0" not in got16,
                f"код {code16}; напечатано строк {len(got16)}, ждали 6")


# ═══ НАХОДКА ПРИЁМКИ 05.12.2026: свой потолок времени у долгой приёмки ═══
LONG_NAME = "bite-guard-verify-line.py"
MEASURED_IDLE, MEASURED_LOADED = 998, 1494   # сек, замер приёмщика 05.12.2026: без нагрузки и под нагрузкой
SLOW_BITE = 'import time\ntime.sleep(8)\nprint("✅ случай")\n'


def ceiling_cases(runner) -> None:
    by_default = runner.ceiling_for(LONG_NAME, runner.NORMAL_TIMEOUT, False)
    in_core = runner.ceiling_for(LONG_NAME, runner.CORE_TIMEOUT, False)
    plain = runner.ceiling_for("bite-zz-a.py", runner.NORMAL_TIMEOUT, False)
    record_case("⑳ у приёмки сверки тел свой потолок: без ключа --timeout он выше замера под нагрузкой и в полном "
                "наборе, и в наборе ядра; у прочих приёмок — общий",
                by_default > MEASURED_LOADED and in_core > MEASURED_LOADED and plain == runner.NORMAL_TIMEOUT,
                f"полный набор: {by_default} с · набор ядра: {in_core} с · замер под нагрузкой {MEASURED_LOADED} с · "
                f"прочая приёмка: {plain} с (общий {runner.NORMAL_TIMEOUT})")
    code21, out21 = run_set(RUNNER, {"bite-zz-a.py": PASS_BITE, LONG_NAME: SLOW_BITE}, ("--timeout", "1"))
    slow_line = line_of(out21, LONG_NAME)
    record_case("㉑ ВСТРЕЧНЫЙ к ⑳: потолок, названный ключом --timeout, действует и на неё — подложенная долгая "
                "приёмка под этим именем при «--timeout 1» не запустилась, код набора 2",
                "не запустилась — потолок времени" in slow_line and code21 == 2
                and runner.ceiling_for(LONG_NAME, 1, True) == 1,
                f"код {code21}; строка приёмки: {slow_line!r}")
    record_case("㉒ ОБРАТНЫЙ ХОД: прежнее правило (один потолок на всех) — общий потолок ниже замера без нагрузки",
                runner.NORMAL_TIMEOUT < MEASURED_IDLE,
                f"общий потолок {runner.NORMAL_TIMEOUT} с против {MEASURED_IDLE} с замера: под прежним правилом приёмка "
                f"не запускалась бы никогда; разница двух правил и есть починка")


# ═══ РЕЖИМ ВНЕ CI: --outside-ci ═══
# Настоящий bite-all.py гоняется по ПОДДЕЛКЕ пакета (--pack): каталоги scripts/, vnext/prototype/, vnext/tools/ с
# приёмками-заглушками, .github/workflows со своими шагами run: и свой перечень известных. Службы и контура подделке
# не нужно: испытуемый каталог — копия, «лежащая контуром» (непустой файл базы рядом), как у run_set выше.
TODAY = "2026-12-19"      # день прогона для сроков перечня — назван ключом --today, от часов машины случаи не зависят
P = "vnext/prototype/"
OUT_PASS = 'print("✅ ① случай")\n'
OUT_FAIL = 'import sys\nprint("🔴 ① случай провален")\nsys.exit(1)\n'
OUT_IMPORT = "import mezo_no_such_module_here\n"            # падение на импорте: трасса, код 1
OUT_REFUSE = 'import sys\nprint("⛔ НЕ ЗАПУСТИЛАСЬ: нужна служба — её здесь нет")\nsys.exit(2)\n'
OUT_SILENT2 = "import sys\nsys.exit(2)\n"
OUT_CODE3 = 'import sys\nprint("✅ ① случай")\nsys.exit(3)\n'
OUT_SLOW = 'import time\ntime.sleep(30)\nprint("✅ ① случай")\n'


def code2_bite(*lines) -> str:
    """Заглушка приёмки, которая печатает эти строки и выходит кодом 2."""
    return "import sys\n" + "".join(f"print({line!r})\n" for line in lines) + "sys.exit(2)\n"


# Код 2 с выводом по обе стороны каждой приметы «принята, часть случаев не проверена». Тексты выдуманы по образцу
# настоящих выводов: итог без слова «ПРИНЯТ», строка «⚪ не проверено N», строка уборки стенда.
CLEANUP_LINE = "🧹 убрано временных каталогов: 1"
OUT_PHRASE = code2_bite("✅ ① случай", "⚪ ② не поставлен: нужна вторая система",
                        "✅ ПРИЁМКА ПРИНЯТА — прошло 1 из 2, второй не поставлен",
                        CLEANUP_LINE + " (приёмка принята, часть случаев не проверена — для уборки это не отказ)")
OUT_NOPHRASE = code2_bite("✅ ① случай", "⚪ ② не поставлен: нужна вторая система",
                          "✅ ПРИЁМКА ПРИНЯТА — прошло 1 из 2, второй не поставлен", CLEANUP_LINE)
OUT_SIGN3 = code2_bite("✅ ① случай", "✅ ② случай", "ИТОГ: 2 из 2 · пропущено 3",
                       "⚪ не проверено 3: ③ ④ ⑤ — нужна вторая система")
OUT_NOCASE = code2_bite("⚪ ① не поставлен: нужна вторая система", "ИТОГ: 0 из 0 · пропущено 3",
                        "⚪ не проверено 3: ① ② ③ — нужна вторая система")
OUT_FAILED3 = code2_bite("✅ ① случай", "🔴 ② случай провален", "ИТОГ: 1 из 2 · пропущено 3",
                         "⚪ не проверено 3: ③ ④ ⑤ — нужна вторая система")
OUT_NOTSTARTED = code2_bite("✅ ① случай", "⛔ НЕ ЗАПУСТИЛАСЬ: вторая часть — нет службы",
                            "✅ ПРИЁМКА ПРИНЯТА — случаев 4 · не проверено 2")
OUT_ZERO = code2_bite("✅ ① случай", "✅ ПРИЁМКА ПРИНЯТА — случаев 4 · пропущено 0")
OUT_TAILS = code2_bite("⛔ НЕ ЗАПУСТИЛАСЬ: в базе нет ни одной открытой карточки",
                       "   Осмотрите базу: карточки заводит другая приёмка",
                       "📂 полный вывод сохранён рядом со стендом", CLEANUP_LINE)
OUT_INDENTED = code2_bite("   ⚪ нечем проверить: нет второй системы", "   осмотрите стенд вручную")
# Отказы, в выводе которых нашлась строка «✅» (подготовка стенда, подробность с отступом), и встречный к ним —
# защиты третьей приметы. Части выводов взяты по образцу настоящих: строка «⓪ шаг схемы сведён» до всех случаев,
# заголовок «⛔ ПРИЁМКА НЕ ПОСТАВЛЕНА», итог «не проверено N из M (поставленных K …)».
OUT_ALLSKIPPED = code2_bite("✅ ⓪ шаг схемы сведён на копии", "⚪ не проверено 5 из 5: нужна вторая система")
OUT_HEAD = code2_bite("   ✅ уже сведено", "⛔ ПРИЁМКА НЕ ПОСТАВЛЕНА: нет песочницы", "⚪ не проверено 3")
OUT_NONE = code2_bite("✅ ⓪ подготовка стенда", "⚪ не проверено 4 (поставленных 0): нужна вторая система")
OUT_SOMEOF = code2_bite("✅ ① случай", "⚪ не проверено 1 из 3 (поставленных 2 — провалов среди них нет): ③")
EMPTY_WORKFLOW = ("on: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n"
                  "      - run: echo в шагах приёмок нет\n")
# Шаги подделки: одна строка run:, блок «|» с комментарием внутри, свёрнутое значение «>-» и имя в комментарии YAML.
# Блок называет scripts/bite-ci-twin.py путём — одноимённый файл vnext/prototype/ шагом не назван.
S1_WORKFLOW = """name: подделка
on: push
jobs:
  j:
    runs-on: ubuntu-latest
    steps:
      # шаг снят, имя осталось в комментарии: python pack/vnext/prototype/bite-yaml-comment.py
      - name: одна строка
        run: python pack/vnext/prototype/bite-ci-single.py
      - name: блок
        run: |
          python pack/vnext/tools/bite-ci-block.py
          # python pack/vnext/prototype/bite-block-comment.py
          python pack/scripts/bite-ci-twin.py
      - name: свёрнутое значение
        run: >-
          python pack/vnext/prototype/bite-ci-folded.py
          --key x
"""
S1_BITES = {
    "scripts/bite-s-pass.py": OUT_PASS, "scripts/bite-twin.py": OUT_FAIL, "scripts/bite-ci-twin.py": OUT_FAIL,
    P + "bite-block-comment.py": OUT_PASS, P + "bite-ci-twin.py": OUT_PASS, P + "bite-ci-single.py": OUT_FAIL,
    P + "bite-ci-folded.py": OUT_FAIL, P + "bite-yaml-comment.py": OUT_PASS,
    P + "bite-k-dayof.py": OUT_FAIL, P + "bite-k-dead.py": OUT_FAIL, P + "bite-k-expired.py": OUT_FAIL,
    P + "bite-k-mismatch.py": OUT_FAIL, P + "bite-k-mismatch2.py": OUT_REFUSE, P + "bite-k-refuse.py": OUT_REFUSE,
    P + "bite-k-stale.py": OUT_PASS, P + "bite-twin.py": OUT_FAIL,
    P + "bite-p-code3.py": OUT_CODE3, P + "bite-p-fail.py": OUT_FAIL, P + "bite-p-import.py": OUT_IMPORT,
    P + "bite-p-pass.py": OUT_PASS, P + "bite-p-refuse.py": OUT_REFUSE, P + "bite-p-silent2.py": OUT_SILENT2,
    P + "bite-p-skip2.py": SKIP_CODE2_BITE,
    "vnext/tools/bite-t-pass.py": OUT_PASS, "vnext/tools/bite-ci-block.py": OUT_FAIL,
}
# причины без двоеточий и путей: случай Н22 судит двоеточие отдельно
S1_KNOWN = [("мертва", P + "bite-k-dayof.py", "до 2026-12-19", "срок кончается в день прогона"),
            ("мертва", P + "bite-k-dead.py", "до 2026-12-31", "чинится"),
            ("мертва", P + "bite-k-expired.py", "до 2026-12-18", "срок вышел вчера"),
            ("отказ", P + "bite-k-mismatch.py", "до 2026-12-31", "вид не совпал с исходом"),
            ("мертва", P + "bite-k-mismatch2.py", "до 2026-12-31", "вид не совпал с исходом"),
            ("отказ", P + "bite-k-refuse.py", "до 2026-12-31", "нужна служба"),
            ("мертва", P + "bite-k-stale.py", "до 2026-12-31", "уже починена"),
            ("мертва", P + "bite-twin.py", "до 2026-12-31", "одноимённая в scripts строкой не покрыта")]
LABELS = ("прошли", "приняты, часть случаев не проверена", "мёртвых (без строки)", "известных мёртвых",
          "известных отказов", "отказов без строки", "не уложились", "не дошли", "устаревших строк перечня")
S1_COUNTS = (7, 1, 7, 3, 1, 2, 0, 0, 3)
ROW_MARKS = ("✅", "◐", "🔴", "⚪", "⚠️", "⏱", "⏸")


def known_text(rows) -> str:
    return "# вид\tприёмка\tсрок\tпричина\n" + "".join("\t".join(r) + "\n" for r in rows)


def one_row(kind, rel, until, reason):
    return known_text([(kind, rel, until, reason)])


# сценарий: (приёмки, шаги CI или None — каталога workflows нет, перечень или None, ключи, режим вне CI)
A = {P + "bite-a.py": OUT_PASS}
SCENARIOS = {
    "S1": (S1_BITES, S1_WORKFLOW, known_text(S1_KNOWN), ("--timeout", "60"), True),
    "S2": ({**A, P + "bite-r.py": OUT_REFUSE}, EMPTY_WORKFLOW, None, ("--timeout", "60"), True),
    "S3": ({**A, P + "bite-kd.py": OUT_FAIL, P + "bite-kr.py": OUT_REFUSE}, EMPTY_WORKFLOW,
           known_text([("мертва", P + "bite-kd.py", "до 2026-12-31", "чинится"),
                       ("отказ", P + "bite-kr.py", "до 2026-12-31", "нужна служба")]), ("--timeout", "60"), True),
    "S4a": (A, EMPTY_WORKFLOW, one_row("мертва", P + "bite-nobody.py", "до 2026-12-31", "чинится"),
            ("--timeout", "60"), True),
    "S4c": (A, EMPTY_WORKFLOW, one_row("мертва", P + "bite-a.py", "до 2027-02-03", "чинится"), ("--timeout", "60"), True),
    "S4d": (A, EMPTY_WORKFLOW, one_row("сломана", P + "bite-a.py", "до 2026-12-31", "чинится"), ("--timeout", "60"), True),
    "S4e": (A, EMPTY_WORKFLOW, one_row("мертва", P + "bite-a.py", "до 2026-12-31", "вывод в C:\\work\\out.txt"),
            ("--timeout", "60"), True),
    "S4f": (A, EMPTY_WORKFLOW, one_row("мертва", P + "bite-a.py", "до 2026-12-31", "вывод в /home/runner/out.txt"),
            ("--timeout", "60"), True),
    "S4h": (A, EMPTY_WORKFLOW, one_row("мертва", P + "bite-a.py", "до 2026-12-31", "вывод в /Users/x/out.txt"),
            ("--timeout", "60"), True),
    "S5": ({**A, P + "bite-ks.py": OUT_PASS}, EMPTY_WORKFLOW,
           one_row("мертва", P + "bite-ks.py", "до 2026-12-31", "уже починена"), ("--timeout", "60"), True),
    "S6": ({**A, P + "bite-b.py": OUT_PASS}, EMPTY_WORKFLOW, None, ("--timeout", "60", "--budget-minutes", "9.9"), True),
    "S7": ({**A, P + "bite-b.py": OUT_PASS}, EMPTY_WORKFLOW, None, ("--timeout", "60", "--budget-minutes", "10.5"),
           True),
    # без --timeout: у bite-guard-verify-line.py свой потолок 3600 с (LONG_BITES), у прочих — общий
    "S8": ({**A, P + LONG_NAME: OUT_PASS, P + "bite-z.py": OUT_PASS}, EMPTY_WORKFLOW, None,
           ("--budget-minutes", "30"), True),
    "S9": ({**A, P + LONG_NAME: OUT_PASS}, EMPTY_WORKFLOW, None, ("--budget-minutes", "61"), True),
    "S11": ({P + "bite-slow.py": OUT_SLOW}, EMPTY_WORKFLOW, None, ("--timeout", "1"), True),
    "S12": ({P + "bite-h.py": OUT_FAIL}, EMPTY_WORKFLOW, one_row("мертва", P + "bite-h.py", "до 2027-02-02", "чинится"),
            ("--timeout", "60"), True),
    "S12b": ({P + "bite-g.py": OUT_FAIL}, EMPTY_WORKFLOW,
             one_row("мертва", P + "bite-g.py", "до 2026-12-31", "разбор в 10:30 UTC, см. vnext/prototype/bite-g.py"),
             ("--timeout", "60"), True),
    "S13": (A, EMPTY_WORKFLOW, None, ("--timeout", "60", "--only", "bite-a"), True),
    "S14": (A, None, None, ("--timeout", "60"), True),
    "S15": (A, EMPTY_WORKFLOW, None, ("--timeout", "60"), False),
    "S16": ({**A, P + "bite-d.py": OUT_FAIL, P + "bite-r.py": OUT_REFUSE}, EMPTY_WORKFLOW, None, ("--timeout", "60"),
            True),
    # код 2 с выводом по обе стороны каждой приметы и причина отказа
    "S17": ({P + "bite-q-phrase.py": OUT_PHRASE, P + "bite-q-nophrase.py": OUT_NOPHRASE,
             P + "bite-q-sign3.py": OUT_SIGN3, P + "bite-q-nocase.py": OUT_NOCASE, P + "bite-q-failed.py": OUT_FAILED3,
             P + "bite-q-notstarted.py": OUT_NOTSTARTED, P + "bite-q-zero.py": OUT_ZERO,
             P + "bite-q-tails.py": OUT_TAILS, P + "bite-q-indented.py": OUT_INDENTED,
             P + "bite-q-allskipped.py": OUT_ALLSKIPPED, P + "bite-q-head.py": OUT_HEAD,
             P + "bite-q-none.py": OUT_NONE, P + "bite-q-someof.py": OUT_SOMEOF},
            EMPTY_WORKFLOW, None, ("--timeout", "60"), True),
    "S18": ({**A, P + "bite-q-phrase.py": OUT_PHRASE}, EMPTY_WORKFLOW, None, ("--timeout", "60"), True),
    "S19": ({P + "bite-q-listed.py": OUT_SIGN3}, EMPTY_WORKFLOW,
            one_row("отказ", P + "bite-q-listed.py", "до 2026-12-31", "нужна вторая система"), ("--timeout", "60"), True),
    "S20": ({P + "bite-q-expired.py": OUT_SIGN3}, EMPTY_WORKFLOW,
            one_row("отказ", P + "bite-q-expired.py", "до 2026-12-18", "срок вышел вчера"), ("--timeout", "60"), True),
}

OUTSIDE_CASE_NAMES = {
    "Н1": "приёмка с проваленными случаями (код 1) — мертва и названа, код набора 1",
    "Н2": "падение на импорте (трасса, код 1) — мертва, а не отказ",
    "Н3": "код 2 со своей итоговой строкой «ПРИНЯТА … пропущено 2» — «ПРИНЯТА, не проверено 2» (первая примета)",
    "Н4": "код 2 с выводом без примет принятой — отказ среды с причиной из вывода, не мертва",
    "Н5": "код 2 без вывода — мертва",
    "Н6": "код 3 — мертва",
    "Н7": "строка «мертва», приёмка не проходит, срок не вышел — «известна, срок до …»",
    "Н8": "строка «отказ», приёмка отказывается, срок не вышел — «известный отказ»",
    "Н9": "срок строки вчера — строка не действует: мертва, и это сказано",
    "Н10": "срок строки — день прогона: строка ещё действует",
    "Н11": "строка у прошедшей приёмки — «строка устарела»",
    "Н12": "вид строки не совпал с исходом (в обе стороны) — «строка устарела», исход как без строки",
    "Н13": "приёмки из шагов run: (одна строка, блок «|», значение «>-») в набор не входят",
    "Н14": "имя в комментарии YAML вне шага run: — приёмка идёт",
    "Н15": "имя в строке-комментарии внутри блока run: — приёмка идёт",
    "Н16": "шаг называет scripts/bite-ci-twin.py путём — одноимённая из vnext/prototype/ идёт, из scripts/ — нет",
    "Н17": "приёмки трёх каталогов идут и названы путём от корня пакета",
    "Н18": "одноимённые bite-twin.py: строка перечня с путём покрывает одну, другая мертва без строки",
    "Н19": "девять чисел итога и код набора 1",
    "Н20": "файл итога при провале: код 1, те же девять чисел, строки непрошедших, прогон окончен",
    "Н21": "срок ровно через 45 суток — строка принята",
    "Н22": "причина с двоеточием времени и путём пакета — не путь машины, строка принята",
    "Н23": "приёмки из строки перечня нет в наборе — отказ начинать, код 2",
    "Н24": "срок через 46 суток — отказ начинать, код 2",
    "Н25": "вид строки не из двух слов — отказ начинать, код 2",
    "Н26": "путь машины в причине (диск с двоеточием, /home/, /Users/) — отказ начинать, код 2",
    "Н27": "файл итога при отказе начинать: отказ, причина, код 2",
    "Н28": "отказ без строки перечня — «отказов без строки: 1», код 2",
    "Н29": "известная мёртвая и известный отказ код не поднимают — код 0",
    "Н30": "устаревшая строка — код 1",
    "Н31": "бюджет меньше запаса — «не дошли: 2», код 2",
    "Н32": "бюджет чуть больше запаса — все дошли, код 0",
    "Н33": "свой потолок долгой приёмки больше остатка бюджета — она не дошла, следующая прошла, код 2",
    "Н34": "свой потолок долгой приёмки меньше остатка бюджета — она прошла, код 0",
    "Н35": "предел времени исчерпан — «не уложилась», код 2",
    "Н36": "--outside-ci вместе с --only — отказ начинать, код 2",
    "Н37": "нет каталога .github/workflows — отказ начинать, код 2",
    "Н38": "ключи режима без --outside-ci — обычный режим отказывается, код 2",
    "Н39": "мёртвая без строки и без устаревших строк — код 1, и он сильнее отказа без строки",
    "Н40": "код 2 с фразой уборки стенда «приёмка принята, часть случаев не проверена» — принята (вторая примета)",
    "Н41": "ВСТРЕЧНЫЙ к Н40: тот же вывод, строка уборки без этой фразы — отказ среды",
    "Н42": "своя итоговая строка «пропущено 3» без слова «ПРИНЯТ», прошедшие случаи есть, провалившихся нет — "
           "«ПРИНЯТА, не проверено 3» (третья примета)",
    "Н43": "ВСТРЕЧНЫЙ к Н42: число названо, а прошедших случаев нет — отказ среды",
    "Н44": "ВСТРЕЧНЫЙ к Н42: число названо, но есть провалившийся случай — отказ среды",
    "Н45": "ВСТРЕЧНЫЙ к Н3 и Н42: в выводе «НЕ ЗАПУСТИЛАСЬ» — отказ среды, хотя итог «ПРИНЯТА … не проверено 2»",
    "Н46": "ВСТРЕЧНЫЙ к Н3: «ПРИНЯТА … пропущено 0» — не принята с частью непроверенных, а отказ среды",
    "Н47": "причина отказа — последняя строка без отступа мимо хвостов «📂» и «🧹»",
    "Н48": "все строки вывода с отступом — причина отказа: последняя непустая строка",
    "Н49": "прошедшая и принятая с частью непроверенных — код набора 0, своё число итога у принятой",
    "Н50": "принятая с частью непроверенных при строке перечня в срок — «строка устарела», код набора 1",
    "Н51": "принятая с частью непроверенных при строке перечня с вышедшим сроком — строка не действует и не устарела, "
           "код набора 0",
    "Н52": "ВСТРЕЧНЫЙ к Н42: строка «✅» есть, а свой итог «не проверено 5 из 5» — не измерено ничего, отказ среды",
    "Н53": "ВСТРЕЧНЫЙ к Н42: строка «✅» с отступом и число есть, но в выводе заголовок отказа «⛔» без отступа — "
           "отказ среды",
    "Н54": "ВСТРЕЧНЫЙ к Н42: строка «✅» и число есть, а свой итог говорит «поставленных 0» — отказ среды",
    "Н55": "ВСТРЕЧНЫЙ к Н52 и Н54: «не проверено 1 из 3 (поставленных 2 …)» — «ПРИНЯТА, не проверено 1»",
}

# Нарочные поломки копии bite-all.py: имя → ([(образец, замена), …], {случаи, которые она обязана провалить — ровно
# они}). Ключ --break гоняет одну. Образец обязан встретиться в bite-all.py ровно один раз.
OUTSIDE_CI_BREAKS = {
    "code0-dead": ([('    if code == 0:\n        return "passed", "прошла"\n',
                     '    if code == 0 and False:\n        return "passed", "прошла"\n')],
                   {"Н11", "Н14", "Н15", "Н16", "Н17", "Н19", "Н28", "Н29", "Н30", "Н32", "Н33", "Н34", "Н39", "Н49"}),
    "code1-refusal": ([('        return "dead", f"код {code}"\n', '        return "refused", f"код {code}"\n')],
                      {"Н1", "Н2", "Н6", "Н7", "Н9", "Н10", "Н12", "Н18", "Н19", "Н21", "Н22", "Н29", "Н39"}),
    "code2-silent-refused": ([('        return "dead", "код 2 без вывода"\n',
                               '        return "refused", "код 2 без вывода"\n')], {"Н5", "Н19"}),
    "code2-said-dead": ([('    return "refused", refusal_reason(said)\n', '    return "dead", refusal_reason(said)\n')],
                        {"Н4", "Н8", "Н12", "Н19", "Н28", "Н29", "Н39", "Н41", "Н43", "Н44", "Н45", "Н46", "Н47",
                         "Н48", "Н52", "Н53", "Н54"}),
    "text-signs-count": ([('    if code != 2:\n        return "dead", f"код {code}"\n',
                           '    if code != 2 and CANT_START_RE.search(out.lower()) and not CASE_LINE_RE.search(out):\n'
                           '        return "refused", "не запустилась"\n'
                           '    if code != 2:\n        return "dead", f"код {code}"\n')], {"Н2", "Н19"}),
    "skip-counted": ([('    if code == 0:\n        return "passed", "прошла"\n',
                       '    if code == 0 or skip_count(code, out):\n        return "passed", "прошла"\n')],
                     {"Н3", "Н19"}),
    "code3-passes": ([('    if code == 0:\n        return "passed", "прошла"\n',
                       '    if code in (0, 3):\n        return "passed", "прошла"\n')], {"Н6", "Н19"}),
    "run-line-ignored": ([("            got.append(m.group(3))\n", "            pass\n")], {"Н13", "Н19"}),
    "run-block-ignored": ([('        if m.group(3).strip()[:1] in ("|", ">"):\n', "        if False:\n")],
                          {"Н13", "Н16", "Н19"}),
    "comment-lines-counted": ([("SHELL_COMMENT_RE = re.compile(", 'SHELL_COMMENT_RE = re.compile(r"(?!x)x") or re.compile(')],
                              {"Н15", "Н19"}),
    "whole-workflow-read": ([("        for line in workflow_run_lines(path):\n",
                              '        for line in open(path, encoding="utf-8").read().splitlines():\n')],
                            {"Н14", "Н15", "Н19"}),
    "ci-by-basename": ([('        if "/" not in token:\n            if token == base:\n',
                         '        if True:\n            if token.rsplit("/", 1)[-1] == base:\n')], {"Н16", "Н19"}),
    "ci-exact-path-only": ([('        elif token == rel or token.endswith("/" + rel) or rel.endswith("/" + token):\n',
                             "        elif token == rel:\n")], {"Н13", "Н16", "Н19"}),
    "one-folder": ([('OUTSIDE_CI_DIRS = ("scripts", "vnext/prototype", "vnext/tools")\n',
                     'OUTSIDE_CI_DIRS = ("vnext/prototype",)\n')], {"Н17", "Н18", "Н19"}),
    "list-not-applied": ([("        entry = known.get(rel)\n", "        entry = known.get(name)\n")],
                         {"Н7", "Н8", "Н9", "Н10", "Н11", "Н12", "Н18", "Н19", "Н21", "Н22", "Н29", "Н30", "Н50",
                          "Н51"}),
    "list-by-basename": ([("        entry = known.get(rel)\n",
                           "        entry = known.get(rel) or next((v for k, v in known.items() "
                           'if k.rsplit("/", 1)[-1] == name), None)\n')], {"Н18", "Н19"}),
    "expired-still-holds": ([("    if until < today:\n", "    if until < today and False:\n")], {"Н9", "Н19", "Н51"}),
    "deadline-day-expired": ([("    if until < today:\n", "    if until <= today:\n")], {"Н10", "Н19"}),
    "horizon-45-refused": ([("        elif (until - today).days > KNOWN_HORIZON_DAYS:\n",
                             "        elif (until - today).days >= KNOWN_HORIZON_DAYS:\n")], {"Н21"}),
    "horizon-46-accepted": ([("        elif (until - today).days > KNOWN_HORIZON_DAYS:\n",
                              "        elif (until - today).days > KNOWN_HORIZON_DAYS + 1:\n")], {"Н24"}),
    "known-name-refused": ([("        if rel not in members:\n", "        if True:\n")],
                           {"Н1", "Н2", "Н3", "Н4", "Н5", "Н6", "Н7", "Н8", "Н9", "Н10", "Н11", "Н12", "Н13", "Н14",
                            "Н15", "Н16", "Н17", "Н18", "Н19", "Н20", "Н21", "Н22", "Н29", "Н30", "Н50", "Н51"}),
    "unknown-name-accepted": ([("        if rel not in members:\n", "        if False:\n")], {"Н23", "Н27"}),
    "kind-any-word": ([("        if kind not in KNOWN_KINDS:\n", "        if False:\n")], {"Н25"}),
    "kind-refusal-word-refused": ([('KNOWN_KINDS = ("мертва", "отказ")\n', 'KNOWN_KINDS = ("мертва",)\n')],
                                  {"Н1", "Н2", "Н3", "Н4", "Н5", "Н6", "Н7", "Н8", "Н9", "Н10", "Н11", "Н12", "Н13",
                                   "Н14", "Н15", "Н16", "Н17", "Н18", "Н19", "Н20", "Н29", "Н50", "Н51"}),
    "machine-path-accepted": ([("MACHINE_PATH_RE = re.compile(", 'MACHINE_PATH_RE = re.compile(r"(?!x)x") or re.compile(')],
                              {"Н26"}),
    "any-colon-is-path": ([('MACHINE_PATH_RE = re.compile(r"', 'MACHINE_PATH_RE = re.compile(r":|')], {"Н22"}),
    "stale-passing-ignored": ([('        return "passed", f"строка устарела: в перечне «{kind}», а приёмка прошла", True\n',
                                '        return "passed", "", False\n')], {"Н11", "Н19", "Н30"}),
    "dead-line-never-holds": ([('        if kind == "мертва":\n', "        if False:\n")],
                              {"Н7", "Н10", "Н18", "Н19", "Н21", "Н22", "Н29"}),
    "refusal-line-never-holds": ([('    if kind == "отказ":\n', "    if False:\n")], {"Н8", "Н19", "Н29"}),
    "any-kind-covers": ([('        if kind == "мертва":\n', "        if True:\n"),
                         ('    if kind == "отказ":\n', "    if True:\n")], {"Н12", "Н19"}),
    "dead-no-code": ([('    if counts["dead"] or counts["stale"]:\n', '    if counts["stale"]:\n')], {"Н39"}),
    "stale-no-code": ([('    if counts["dead"] or counts["stale"]:\n', '    if counts["dead"]:\n')], {"Н30", "Н50"}),
    "known-dead-raises": ([('    if counts["dead"] or counts["stale"]:\n',
                            '    if counts["dead"] or counts["stale"] or counts["known_dead"]:\n')], {"Н29"}),
    "known-refusal-raises": ([('    if counts["refused"] or counts["timeout"] or counts["not_reached"]:\n',
                               '    if counts["refused"] or counts["timeout"] or counts["not_reached"] '
                               'or counts["known_refused"]:\n')], {"Н29"}),
    "refusal-no-code": ([('    if counts["refused"] or counts["timeout"] or counts["not_reached"]:\n',
                          '    if counts["timeout"] or counts["not_reached"]:\n')], {"Н28"}),
    "timeout-no-code": ([('    if counts["refused"] or counts["timeout"] or counts["not_reached"]:\n',
                          '    if counts["refused"] or counts["not_reached"]:\n')], {"Н35"}),
    "not-reached-no-code": ([('    if counts["refused"] or counts["timeout"] or counts["not_reached"]:\n',
                              '    if counts["refused"] or counts["timeout"]:\n')], {"Н31", "Н33"}),
    "timeout-is-dead": ([('            outcome, word = "timeout", f"предел {limit} с"\n',
                          '            outcome, word = "dead", f"предел {limit} с"\n')], {"Н35"}),
    "no-reserve": ([("BUDGET_RESERVE_SECONDS = 600\n", "BUDGET_RESERVE_SECONDS = 0\n")], {"Н31"}),
    "reserve-too-big": ([("BUDGET_RESERVE_SECONDS = 600\n", "BUDGET_RESERVE_SECONDS = 660\n")], {"Н32"}),
    "own-ceiling-ignored": ([("            need = max(BUDGET_RESERVE_SECONDS, limit)\n",
                              "            need = BUDGET_RESERVE_SECONDS\n")], {"Н33"}),
    "own-ceiling-doubled": ([("            need = max(BUDGET_RESERVE_SECONDS, limit)\n",
                              "            need = max(BUDGET_RESERVE_SECONDS, limit * 2)\n")], {"Н34"}),
    "summary-not-written-at-end": ([("    if not run.write(code):\n", "    if not True:\n")], {"Н20"}),
    "summary-not-written-on-refusal": ([('    run.write(2, why="отказ начинать: ни одна приёмка не запускалась")\n',
                                         "    pass\n")], {"Н27"}),
    "only-with-outside-ci": ([("    if clash:\n", "    if False:\n")], {"Н36"}),
    "no-workflows-accepted": ([("    if named is None:\n", "    if named is None:\n        named = (set(), [])\n    if False:\n")],
                              {"Н37"}),
    "new-keys-in-normal-mode": ([("    if args.pack is not None or args.budget_minutes is not None or args.summary_file "
                                  "or args.today:\n", "    if False:\n")], {"Н38"}),
    # Граница «принята, часть случаев не проверена» — по поломке на свойство.
    # Принятая считается отказом — проваливает ровно Н3 Н19 Н40 Н42 Н49 Н50 Н51 Н55.
    "partial-is-refusal": ([("    if partial_signs(out):\n", "    if False:\n")],
                           {"Н3", "Н19", "Н40", "Н42", "Н49", "Н50", "Н51", "Н55"}),
    # Третья примета без строки прошедшего случая — проваливает ровно Н43.
    "sign3-no-passed-case": ([("PASSED_CASE_RE.search(out) is not None", "True")], {"Н43"}),
    # Третья примета не смотрит на провалившийся случай — проваливает ровно Н44.
    "sign3-ignores-failed": ([("FAILED_CASE_RE.search(out) is None", "True")], {"Н44"}),
    # Причина отказа — снова просто последняя непустая строка — проваливает ровно Н47.
    "reason-last-line": ([('    return "refused", refusal_reason(said)\n', '    return "refused", said[-1].strip()\n')],
                         {"Н47"}),
    # Принятая поднимает код набора, как отказ, — проваливает ровно Н49 Н51.
    "partial-raises-code": ([('    if counts["refused"] or counts["timeout"] or counts["not_reached"]:\n',
                              '    if counts["refused"] or counts["timeout"] or counts["not_reached"] '
                              'or counts["partial"]:\n')], {"Н49", "Н51"}),
    # Строка перечня в срок у принятой не устаревает — проваливает ровно Н50.
    "partial-line-not-stale": ([('                           "проверена"), True\n',
                                 '                           "проверена"), False\n')], {"Н50"}),
    # Защиты третьей приметы от отказа, в выводе которого нашлась строка «✅», — по поломке на каждую.
    # Третья примета не смотрит на строку заголовка отказа «⛔» — проваливает ровно Н53.
    "sign3-ignores-refusal-head": ([("REFUSAL_HEAD_RE.search(out) is None", "True")], {"Н53"}),
    # Свой итог «не проверено N из N» не считается «не измерено ничего» — проваливает ровно Н52.
    "sign3-all-skipped-accepted": ([("        if m and int(m.group(1)) == int(m.group(2)):\n",
                                     "        if False:\n")], {"Н52"}),
    # Любое «не проверено N из M» считается «не измерено ничего» — проваливает ровно Н55.
    "sign3-any-of-refused": ([("        if m and int(m.group(1)) == int(m.group(2)):\n", "        if m:\n")],
                             {"Н55"}),
    # Свой итог «поставленных 0» не считается «не измерено ничего» — проваливает ровно Н54.
    "sign3-none-measured-accepted": ([("        if NONE_MEASURED_RE.search(line):\n", "        if False:\n")],
                                     {"Н54"}),
}


class Refused(Exception):
    """Поломку вложить некуда — мерить нечем (код 2)."""


def broken_copy(name: str, folder: Path) -> Path:
    text = RUNNER.read_text(encoding="utf-8")
    for anchor, replacement in OUTSIDE_CI_BREAKS[name][0]:
        n = text.count(anchor)
        if n != 1:
            raise Refused(f"поломку «{name}» вложить некуда: образец встретился в bite-all.py {n} раз, а нужно ровно 1 — "
                          f"{anchor[:80]!r}")
        text = text.replace(anchor, replacement)
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / RUNNER.name
    copy.write_text(text, encoding="utf-8", newline="\n")
    return copy


def build_pack(root: Path, bites: dict, workflow, known) -> Path:
    """Подделка пакета: три каталога приёмок, шаги CI (None — каталога .github/workflows нет) и перечень."""
    pack = root / "pack"
    for folder in ("scripts", "vnext/prototype", "vnext/tools"):
        (pack / folder).mkdir(parents=True, exist_ok=True)
    for rel, body in bites.items():
        (pack / rel).write_text(body, encoding="utf-8")
    if workflow is not None:
        (pack / ".github" / "workflows").mkdir(parents=True)
        (pack / ".github" / "workflows" / "ci.yml").write_text(workflow, encoding="utf-8")
    if known is not None:
        (pack / "vnext" / "prototype" / "known-dead-bites.tsv").write_text(known, encoding="utf-8")
    return pack


def run_scenario(runner_path: Path, scenario: str, packs: dict, stand: Path, out_dir: Path):
    """Один прогон копии набора по подделке: (код, вывод, текст файла итога или None)."""
    _bites, _workflow, _known, keys, outside = SCENARIOS[scenario]
    own_temp = out_dir / f"temp-{scenario}"
    own_temp.mkdir(parents=True, exist_ok=True)
    summary = out_dir / f"summary-{scenario}.txt"
    target = stand / ".mezosync" / "scripts"
    if outside:
        argv = ["--outside-ci", "--pack", str(packs[scenario]), "--today", TODAY]
    else:
        empty = out_dir / f"empty-{scenario}"
        empty.mkdir(parents=True, exist_ok=True)
        argv = ["--dir", str(empty)]   # обычный режим — только по пустому каталогу: настоящие приёмки не идут никогда
    import mezo_stand   # лежит рядом с приёмкой
    # копия набора лежит во временном каталоге — модули пакета берутся отсюда (PYTHONPATH)
    env = mezo_stand.stand_env(stand, PYTHONIOENCODING="utf-8", TEMP=str(own_temp), TMP=str(own_temp),
                               TMPDIR=str(own_temp), PYTHONPATH=str(HERE))
    r = subprocess.run([sys.executable, str(runner_path), *argv, "--target", str(target), "--summary-file", str(summary),
                        *keys], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(HERE),
                       env=env)
    text = summary.read_text(encoding="utf-8") if summary.is_file() else None
    return r.returncode, (r.stdout or "") + (r.stderr or ""), text


def outside_line(out: str, rel: str) -> str:
    """Строка приёмки rel в выводе режима вне CI: «<знак>  <путь> — …»."""
    m = re.search(r"^\S+\s+" + re.escape(rel) + r" — .*$", out, re.MULTILINE)
    return m.group(0) if m else ""


def counts_of(out: str):
    """Девять чисел итога из вывода (None — строки нет)."""
    got = []
    for label in LABELS:
        m = re.search(r"^" + re.escape(label) + r": (\d+)$", out, re.MULTILINE)
        got.append(int(m.group(1)) if m else None)
    return tuple(got)


def row_lines(out: str) -> list:
    """Строки непрошедших приёмок и строк перечня с пометкой из вывода."""
    return [l for l in out.splitlines() if l.startswith(ROW_MARKS) and " — " in l and not l.startswith("✅  ")]


def judge_outside(runs: dict) -> dict:
    """Случаи режима вне CI по прогонам сценариев: {случай: (прошёл, подробность)}."""
    res = {}
    code1, out1, file1 = runs["S1"]
    ran = bool(outside_line(out1, P + "bite-p-pass.py"))

    def says(rel, *words, out=out1):
        line = outside_line(out, rel)
        return bool(line) and all(w in line for w in words), line or f"строки {rel} нет"

    def put(case, ok_detail):
        res[case] = ok_detail

    ok, line = says(P + "bite-p-fail.py", "🔴", "МЕРТВА: код 1")
    put("Н1", (ok and code1 == 1, f"код набора {code1}; {line}"))
    put("Н2", says(P + "bite-p-import.py", "🔴", "МЕРТВА: код 1"))
    put("Н3", says(P + "bite-p-skip2.py", "◐", "ПРИНЯТА, не проверено 2"))
    put("Н4", says(P + "bite-p-refuse.py", "ОТКАЗ СРЕДЫ: ⛔ НЕ ЗАПУСТИЛАСЬ: нужна служба — её здесь нет"))
    put("Н5", says(P + "bite-p-silent2.py", "🔴", "МЕРТВА: код 2 без вывода"))
    put("Н6", says(P + "bite-p-code3.py", "🔴", "МЕРТВА: код 3"))
    put("Н7", says(P + "bite-k-dead.py", "⚪", "известна, срок до 2026-12-31: код 1 · чинится"))
    put("Н8", says(P + "bite-k-refuse.py", "⚪", "известный отказ, срок до 2026-12-31"))
    put("Н9", says(P + "bite-k-expired.py", "🔴", "МЕРТВА: код 1", "срок строки перечня до 2026-12-18 вышел"))
    put("Н10", says(P + "bite-k-dayof.py", "⚪", "известна, срок до 2026-12-19"))
    put("Н11", says(P + "bite-k-stale.py", "✅", "прошла", "строка устарела"))
    ok_a, line_a = says(P + "bite-k-mismatch.py", "🔴", "МЕРТВА", "строка устарела")
    ok_b, line_b = says(P + "bite-k-mismatch2.py", "⚠️", "ОТКАЗ СРЕДЫ", "строка устарела")
    put("Н12", (ok_a and ok_b, f"{line_a} | {line_b}"))
    named = [P + "bite-ci-single.py", "vnext/tools/bite-ci-block.py", P + "bite-ci-folded.py"]
    seen = [rel for rel in named if outside_line(out1, rel)]
    put("Н13", (ran and not seen, f"набор шёл: {ran}; из названных шагами напечатаны: {seen or 'никто'}"))
    put("Н14", says(P + "bite-yaml-comment.py", "✅", "прошла"))
    put("Н15", says(P + "bite-block-comment.py", "✅", "прошла"))
    ok, line = says(P + "bite-ci-twin.py", "✅", "прошла")
    other = outside_line(out1, "scripts/bite-ci-twin.py")
    put("Н16", (ok and not other, f"{line} | scripts/bite-ci-twin.py: {other or 'строки нет'}"))
    three = [says(rel, "✅", "прошла") for rel in ("scripts/bite-s-pass.py", P + "bite-p-pass.py",
                                                    "vnext/tools/bite-t-pass.py")]
    put("Н17", (all(ok for ok, _l in three), " | ".join(l for _ok, l in three)))
    ok_a, line_a = says("scripts/bite-twin.py", "🔴", "МЕРТВА: код 1")
    ok_b, line_b = says(P + "bite-twin.py", "⚪", "известна, срок до 2026-12-31")
    put("Н18", (ok_a and ok_b, f"{line_a} | {line_b}"))
    got = counts_of(out1)
    put("Н19", (got == S1_COUNTS and code1 == 1, f"код {code1}; числа {got}, ждали {S1_COUNTS}"))
    file_rows = row_lines(file1 or "")
    put("Н20", (file1 is not None and "код набора: 1 — " in file1 and counts_of(file1) == got
                and "ПРОГОН НЕ ОКОНЧЕН" not in file1 and P + "bite-p-fail.py" in file1
                and all(row in file_rows for row in row_lines(out1)),
                "файла нет" if file1 is None else
                f"код в файле: {'1' if 'код набора: 1 — ' in file1 else 'не 1'}; числа файла {counts_of(file1)}, "
                f"вывода {got}; строк непрошедших в файле {len(file_rows)}, в выводе {len(row_lines(out1))}"))

    code, out, _f = runs["S12"]
    put("Н21", says(P + "bite-h.py", "⚪", "известна, срок до 2027-02-02", out=out))
    code, out, _f = runs["S12b"]
    put("Н22", says(P + "bite-g.py", "⚪", "известна, срок до 2026-12-31", out=out))

    def refused(scenario, *words):
        code, out, _f = runs[scenario]
        ok = code == 2 and "НАБОР ВНЕ CI НЕ НАЧАТ" in out and all(w in out for w in words)
        return ok, f"{scenario}: код {code}; {line_of(out, 'строка') or line_of(out, '⛔') or out.strip()[-160:]}"

    put("Н23", refused("S4a", "bite-nobody.py", "нет в наборе"))
    put("Н24", refused("S4c", "дальше 45 суток"))
    put("Н25", refused("S4d", "вид «сломана»"))
    three = [refused(s, "путь машины") for s in ("S4e", "S4f", "S4h")]
    put("Н26", (all(ok for ok, _d in three), " | ".join(d for _ok, d in three)))
    _code, _out, file4 = runs["S4a"]
    put("Н27", (file4 is not None and "НАБОР ВНЕ CI НЕ НАЧАТ" in file4 and "bite-nobody.py" in file4
                and "код набора: 2 — " in file4, "файла нет" if file4 is None else file4.strip().splitlines()[-1]))

    def summed(scenario, want_code, **want):
        code, out, _f = runs[scenario]
        got = dict(zip(LABELS, counts_of(out)))
        ok = code == want_code and all(got[label] == n for label, n in want.items())
        return ok, f"{scenario}: код {code}, ждали {want_code}; " + " · ".join(f"{k}: {got[k]}" for k in want)

    put("Н28", summed("S2", 2, **{"отказов без строки": 1, "прошли": 1}))
    put("Н29", summed("S3", 0, **{"известных мёртвых": 1, "известных отказов": 1, "прошли": 1}))
    put("Н30", summed("S5", 1, **{"устаревших строк перечня": 1, "прошли": 2}))
    ok, detail = summed("S6", 2, **{"не дошли": 2, "прошли": 0})
    put("Н31", (ok and "НЕ ДОШЛА" in outside_line(runs["S6"][1], P + "bite-a.py"), detail))
    put("Н32", summed("S7", 0, **{"не дошли": 0, "прошли": 2}))
    ok, detail = summed("S8", 2, **{"не дошли": 1, "прошли": 2})
    long_line = outside_line(runs["S8"][1], P + LONG_NAME)
    put("Н33", (ok and "НЕ ДОШЛА" in long_line and "прошла" in outside_line(runs["S8"][1], P + "bite-z.py"),
                f"{detail}; {long_line}"))
    put("Н34", summed("S9", 0, **{"не дошли": 0, "прошли": 2}))
    ok, detail = summed("S11", 2, **{"не уложились": 1, "мёртвых (без строки)": 0})
    put("Н35", (ok and "НЕ УЛОЖИЛАСЬ: предел 1 с" in outside_line(runs["S11"][1], P + "bite-slow.py"), detail))
    put("Н36", refused("S13", "не сочетаются с --outside-ci"))
    put("Н37", refused("S14", "нет каталога .github/workflows"))
    code, out, _f = runs["S15"]
    put("Н38", (code == 2 and "только вместе с --outside-ci" in out and "НЕ ЗАПУСТИЛСЯ НАБОР" in out,
                f"код {code}; {line_of(out, '⛔') or out.strip()[-160:]}"))
    put("Н39", summed("S16", 1, **{"мёртвых (без строки)": 1, "отказов без строки": 1, "устаревших строк перечня": 0}))

    _code, out17, _f = runs["S17"]
    put("Н40", says(P + "bite-q-phrase.py", "◐", "ПРИНЯТА, часть случаев не проверена", out=out17))
    put("Н41", says(P + "bite-q-nophrase.py", "⚠️", "ОТКАЗ СРЕДЫ: ", out=out17))
    put("Н42", says(P + "bite-q-sign3.py", "◐", "ПРИНЯТА, не проверено 3", out=out17))
    put("Н43", says(P + "bite-q-nocase.py", "⚠️", "ОТКАЗ СРЕДЫ: ⚪ не проверено 3: ① ② ③ — нужна вторая система",
                    out=out17))
    put("Н44", says(P + "bite-q-failed.py", "⚠️", "ОТКАЗ СРЕДЫ: ⚪ не проверено 3: ③ ④ ⑤ — нужна вторая система",
                    out=out17))
    put("Н45", says(P + "bite-q-notstarted.py", "⚠️", "ОТКАЗ СРЕДЫ: ✅ ПРИЁМКА ПРИНЯТА — случаев 4 · не проверено 2",
                    out=out17))
    put("Н46", says(P + "bite-q-zero.py", "⚠️", "ОТКАЗ СРЕДЫ: ✅ ПРИЁМКА ПРИНЯТА — случаев 4 · пропущено 0", out=out17))
    put("Н47", says(P + "bite-q-tails.py", "⚠️", "ОТКАЗ СРЕДЫ: ⛔ НЕ ЗАПУСТИЛАСЬ: в базе нет ни одной открытой карточки",
                    out=out17))
    put("Н48", says(P + "bite-q-indented.py", "⚠️", "ОТКАЗ СРЕДЫ: осмотрите стенд вручную", out=out17))
    put("Н52", says(P + "bite-q-allskipped.py", "⚠️", "ОТКАЗ СРЕДЫ: ⚪ не проверено 5 из 5: нужна вторая система",
                    out=out17))
    put("Н53", says(P + "bite-q-head.py", "⚠️", "ОТКАЗ СРЕДЫ: ⚪ не проверено 3", out=out17))
    put("Н54", says(P + "bite-q-none.py", "⚠️",
                    "ОТКАЗ СРЕДЫ: ⚪ не проверено 4 (поставленных 0): нужна вторая система", out=out17))
    put("Н55", says(P + "bite-q-someof.py", "◐", "ПРИНЯТА, не проверено 1", out=out17))
    ok, detail = summed("S18", 0, **{"прошли": 1, "приняты, часть случаев не проверена": 1, "отказов без строки": 0})
    put("Н49", (ok and "◐" in outside_line(runs["S18"][1], P + "bite-q-phrase.py"), detail))
    ok, detail = summed("S19", 1, **{"приняты, часть случаев не проверена": 1, "известных отказов": 0,
                                     "устаревших строк перечня": 1})
    ok_line, line = says(P + "bite-q-listed.py", "◐", "ПРИНЯТА, не проверено 3", "строка устарела: в перечне «отказ», "
                         "а приёмка принята, часть случаев не проверена", out=runs["S19"][1])
    put("Н50", (ok and ok_line, f"{detail}; {line}"))
    ok, detail = summed("S20", 0, **{"приняты, часть случаев не проверена": 1, "устаревших строк перечня": 0})
    ok_line, line = says(P + "bite-q-expired.py", "◐", "ПРИНЯТА, не проверено 3",
                         "срок строки перечня до 2026-12-18 вышел", out=runs["S20"][1])
    put("Н51", (ok and ok_line and "строка устарела" not in line, f"{detail}; {line}"))
    return res


def case_key(case: str) -> int:
    return int(case[1:])


def outside_ci_cases(break_name) -> tuple:
    """Случаи режима вне CI на чистом наборе и нарочные поломки: (провалено случаев, поломок ровно в цель, поломок)."""
    breaks = [break_name] if break_name else sorted(OUTSIDE_CI_BREAKS)
    with tempfile.TemporaryDirectory(prefix="bite-all-outside-") as tmp:
        root = Path(tmp)
        stand = root / "stand"
        (stand / ".mezosync" / "scripts").mkdir(parents=True)
        (stand / ".mezosync" / "mezosync.db").write_bytes(b"x")   # копия «лежит контуром»: раскладка не нужна
        packs = {name: build_pack(root / "packs" / name, bites, workflow, known)
                 for name, (bites, workflow, known, _keys, _outside) in SCENARIOS.items()}
        try:
            variants = {name: broken_copy(name, root / "breaks" / name) for name in breaks}
        except Refused as e:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")
            return None
        if not break_name:
            variants = {"": RUNNER, **variants}
        jobs = [(v, s) for v in variants for s in SCENARIOS]
        with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
            done = list(pool.map(lambda job: run_scenario(variants[job[0]], job[1], packs, stand,
                                                          root / "runs" / (job[0] or "clean")), jobs))
        runs = {}
        for (variant, scenario), result in zip(jobs, done):
            runs.setdefault(variant, {})[scenario] = result

    failed = 0
    if not break_name:
        print("\n═══ режим вне CI (--outside-ci) — подделка пакета, чистый bite-all.py")
        clean = judge_outside(runs[""])
        for case in sorted(clean, key=case_key):
            ok, detail = clean[case]
            record_case(f"{case} {OUTSIDE_CASE_NAMES[case]}", ok, detail)
            failed += not ok
        print()
    caught = 0
    for name in breaks:
        expected = OUTSIDE_CI_BREAKS[name][1]
        res = judge_outside(runs[name])
        red = {case for case, (ok, _d) in res.items() if not ok}
        exact = red == expected
        caught += exact
        print(f"{'✅' if exact else '🔴'} нарочная поломка «{name}»: провалились "
              f"{' '.join(sorted(red, key=case_key)) or 'никто'} · ждали ровно {' '.join(sorted(expected, key=case_key))}")
        if not exact:
            for case in sorted(red ^ expected, key=case_key):
                print(f"   {case} {res.get(case, (False, 'такого случая у приёмки нет'))[1]}")
    return failed, caught, len(breaks)


if __name__ == "__main__":
    sys.exit(main())
