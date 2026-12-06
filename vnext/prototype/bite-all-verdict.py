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
        и итог испытуемого инструмента ВЫШЕ приговора приёмки («ИТОГ: … пропущено 1») — «свойство держится»
    ⑱  ВСТРЕЧНЫЙ к ⑰: собственный итог приёмки («ИТОГ: … · пропущено 2») и строка «⚪ не проверено 1» после
        приговора — по-прежнему «принята, пропущено N»
    ⑲  ОБРАТНЫЙ ХОД: прежнее правило (любое число в десяти последних строках) на выводах ⑰ — снова пропуск
    Случаи ⑧–⑪, ⑬, ⑮, ⑯, ⑰ гоняют сам bite-all.py подложенным каталогом приёмок (--dir) и подложенной копией
    «лежащей контуром» (--target): код выхода и текст читаются у настоящего набора, а не у его функции.

═══ НАХОДКА ПРИЁМКИ 05.12.2026 (потолок времени долгой приёмки)
    ⑳  у приёмки сверки тел (bite-guard-verify-line.py) свой потолок: без ключа --timeout он выше замера под
        нагрузкой (1494 с) и в полном наборе, и в наборе ядра; у прочих приёмок — общий
    ㉑  ВСТРЕЧНЫЙ к ⑳: потолок, названный ключом --timeout, действует и на неё — настоящий набор с подложенной
        долгой приёмкой под этим именем и «--timeout 1» печатает «не запустилась — потолок времени», код 2
    ㉒  ОБРАТНЫЙ ХОД: прежнее правило (один потолок на всех) — общий потолок ниже замера без нагрузки (998 с)

═══ ГРАНИЦА
Судится функция приговора verdict() из самого bite-all.py (берётся из исходника, не
переписана здесь). Какие приметы вообще считать признаком незапуска — приёмка не судит.
Приёмки в подложенном каталоге — заглушки с заданным кодом и текстом, а не настоящие: что настоящая
bite-launcher-forms печатает именно так, видно из её строк 1165–1184, а не из этого прогона.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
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
    if not RUNNER.exists():
        print(f"⚪ не проверено: рядом нет bite-all.py ({RUNNER})")
        return 2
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
                old_rule, "разница двух правил и есть починка; сойдись они — ① зеленел бы по другой причине")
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

    failed = [n for n, ok, _ in results if not ok]
    print("")
    print(f"{'🔴 НЕ ПРИНЯТО' if failed else '✅ ПРИГОВОР ОБЩЕГО ПРОГОНА — ПРИНЯТО'} — случаев {len(results)},"
          f" встречных 11, обратный ход 4")
    return 1 if failed else 0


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
QUOTED_DETAIL_BITE = "".join(f"print({line!r})\n" for line in QUOTED_DETAIL_LINES)
TOOL_SUMMARY_BITE = "".join(f"print({line!r})\n" for line in TOOL_SUMMARY_LINES)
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
                                          "bite-zz-tool.py": TOOL_SUMMARY_BITE})
    line_q, line_t = line_of(out17, "bite-zz-quote.py"), line_of(out17, "bite-zz-tool.py")
    record_case("⑰ карточка #806: число в ЦИТАТЕ (подробность случая с отступом · итог испытуемого инструмента "
                "выше приговора) — не пропуск",
                "свойство держится" in line_q and "свойство держится" in line_t
                and "держится 3" in out17 and "принято с пропуском: 0" in out17 and code17 == 0,
                f"код {code17}; строки: {line_q!r} · {line_t!r}; итог: {line_of(out17, 'НЕ ПРОВЕРЕНО')!r}")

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

    old_q, old_t = old_rule("\n".join(QUOTED_DETAIL_LINES)), old_rule("\n".join(TOOL_SUMMARY_LINES))
    record_case("⑲ ОБРАТНЫЙ ХОД: прежнее правило (любое число в хвосте) видит в выводах ⑰ «пропуск»",
                old_q == 7 and old_t == 1,
                f"прежнее правило: подробность случая → {old_q}, итог инструмента → {old_t}; "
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


if __name__ == "__main__":
    sys.exit(main())
