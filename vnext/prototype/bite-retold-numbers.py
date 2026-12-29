# -*- coding: utf-8 -*-
r"""ПРИЁМКА признака «пересказ измеримого» (check-retold-numbers.py, карточка #154).

Главное свойство: признак ПЕРЕМЕРЯЕТ, а не требует пометки, и МОЛЧИТ на совпавшем —
кроме числа ролей, которое канон запрещает держать текстом даже верным.

🪤 Первая редакция признака дала 8 ложных из 8 на живом (регекспы из головы). Приёмка
стережёт обе стороны: находит подложенные жертвы И молчит на всех видах шума, которые
живой материал уже предъявил (цитаты-«ёлочки» · доли «X из Y» · идентификаторы · истории).

⛔ Живой базы не касается: стенд — временная БД в песочнице.
⛔ Число случаев печатает прогон.
"""
import os
import pathlib
import sqlite3
import subprocess
import sys

import mezo_stand  # временный каталог убирается при успехе, сохраняется при провале

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "check-retold-numbers.py")
if not os.path.exists(CHECK):
    print(f"⛔ ИСПЫТУЕМОГО НЕТ: {CHECK} — отказ мерить, не «чисто»")
    sys.exit(mezo_stand.finish(2))

CASES = 0
DIFFER = 0


def case(title, verdict, detail, differ=False):
    global CASES, DIFFER
    CASES += 1
    DIFFER += bool(differ)
    print(f"{'✅' if verdict else '🔴'} {title}")
    print(f"   {detail}")
    return verdict


def stand(tmp, name, body, open_cards=3, check=CHECK):
    db = os.path.join(tmp, f"{name}.db")
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE phoenix (role TEXT, section TEXT, saved_at TEXT, body TEXT)")
    con.execute("CREATE TABLE backlog (id INTEGER PRIMARY KEY, role TEXT, status TEXT)")
    con.execute("CREATE TABLE rules (id INTEGER PRIMARY KEY, body TEXT)")
    con.execute("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY)")
    con.execute("INSERT INTO phoenix VALUES ('T','state','2026-08-09 12:00', ?)", (body,))
    for _ in range(open_cards):
        con.execute("INSERT INTO backlog (role, status) VALUES ('T','open')")
    for i in range(5):
        con.execute("INSERT INTO rules (body) VALUES ('живое правило')")
    con.execute("INSERT INTO rules (body) VALUES ('⛔ ОТОЗВАНО владельцем')")
    for i in range(4):
        con.execute("INSERT INTO schema_migrations VALUES (?)", (f"s{i}",))
    con.commit()
    con.close()
    r = subprocess.run([sys.executable, str(check), "--db", db],
                       capture_output=True, text=True, encoding="utf-8",
                       env=mezo_stand.stand_env(tmp))  # карточка #613: env закреплён за стендом
    return (r.stdout or "") + (r.stderr or ""), r.returncode


def main() -> int:
    tmp = str(mezo_stand.new("bite-retold-num-"))
    ok = True
    # стендовая правда: карточек открытых 3 · правил живых 5, всего 6 · шагов 4

    # ① РАСХОЖДЕНИЕ ПО КАРТОЧКАМ — красное, ОБЕ стрелки
    out, code = stand(tmp, "a", "открытых карточек 7 — разбирать по одной")
    ok &= case("① «открытых карточек 7» при трёх в базе — ошибка с обеими стрелками",
               code == 1 and "7" in out and "СЕЙЧАС: 3" in out,
               "реляция, не приговор: обе стрелки печатаются рядом", differ=True)

    # ② ВСТРЕЧНЫЙ: совпадение МОЛЧИТ — красить верное значит шуметь
    out, code = stand(tmp, "b", "открытых карточек 3 — разбирать по одной")
    ok &= case("② совпавшее число карточек — МОЛЧИТ (встречный к ①)",
               code == 0, f"код {code}; шумный признак умирает непрочитанным", differ=True)

    # ③ «РОЛЕЙ N» — красное И ПРИ ВЕРНОМ ЧИСЛЕ: канон запрещает держать его текстом
    out, code = stand(tmp, "c", "ролей 9, работаем дальше")
    ok &= case("③ «ролей 9» — ошибка даже без сверки (канон: число не держим)",
               code == 1 and "РОЛЕЙ ТЕКСТОМ" in out,
               "число ролей протухает молча и учит отвергать правду", differ=True)

    # ④ ВСТРЕЧНЫЙ к ③: надгробие ЧИСЛУ в той же строке — гасит
    out, code = stand(tmp, "d", "⚰️ было «ролей 8» — число НЕ ДЕРЖИМ, спрашивай реестр")
    ok &= case("④ пометка о снятии у числа ролей в той же строке — гасит (встречный к ③)",
               code == 0, f"код {code}; иначе признак запретил бы объяснять сам запрет",
               differ=True)

    # ⑤ ЦИТАТА В «ЁЛОЧКАХ» — не утверждение (живой ложняк первой редакции)
    out, code = stand(tmp, "e", "урок: «11 правил» при четырёх — впечатанное число врёт")
    ok &= case("⑤ число в «ёлочках»-цитате — молчит (ложняк первой редакции)",
               code == 0, f"код {code}; цитата урока — не факт о сегодня", differ=True)

    # ⑥ ДОЛЯ «X из Y» — замер о наборе, не пересказ состояния (второй живой ложняк)
    out, code = stand(tmp, "f", "у 32 правил из 38 основания не найти — долг шаблона")
    ok &= case("⑥ «32 правил из 38» — молчит: доля-замер, не пересказ (ложняк №2)",
               code == 0, f"код {code}", differ=True)

    # ⑦ РАСХОЖДЕНИЕ ПО ПРАВИЛАМ: ни с живыми, ни со всеми
    out, code = stand(tmp, "g", "правил 11 — сверить свод")
    ok &= case("⑦ «правил 11» при 5 живых / 6 всего — ошибка, обе величины названы",
               code == 1 and "живых 5" in out and "всего 6" in out,
               "двусмысленность живые/всего решается показом ОБОИХ", differ=True)

    # ⑧ ВСТРЕЧНЫЙ к ⑦: совпадение с ЛЮБОЙ из двух величин — молчит
    out, code = stand(tmp, "h", "правил 5 — сверить свод")
    ok &= case("⑧ «правил 5» совпало с живыми — молчит (встречный к ⑦)",
               code == 0, f"код {code}; полусовпадение — граница, не находка", differ=True)

    # ⑨ ПУСТЫЕ СЛЕПКИ — отказ мерить (код 2), не «чисто»
    db9 = os.path.join(tmp, "i.db")
    con = sqlite3.connect(db9)
    con.execute("CREATE TABLE phoenix (role TEXT, section TEXT, saved_at TEXT, body TEXT)")
    con.commit(); con.close()
    r = subprocess.run([sys.executable, CHECK, "--db", db9],
                       capture_output=True, text=True, encoding="utf-8",
                       env=mezo_stand.stand_env(tmp))  # карточка #613: env закреплён за стендом
    ok &= case("⑨ сохранённой памяти ролей нет — отказ мерить, отдельный код",
               r.returncode == 2 and "нечего" in r.stdout,
               f"код {r.returncode}", differ=True)

    # ⑩–⑬ ШЕСТЬ ЖИВЫХ ЛОЖНЫХ СРАБАТЫВАНИЙ, взятых ЗАМЕРОМ по памятям ролей
    #      (PROTO 2026-08-24 17:20 UTC). Признак «правила» срабатывал шесть раз и все
    #      шесть — мимо; настоящего пересказа не было ни одного. Каждый случай ниже —
    #      дословная живая строка, а не выдуманная.
    out, code = stand(tmp, "j", "08.08  правил право в трёх местах памяти, а их было четыре")
    ok &= case("⑩ «08.08 правил» — молчит: дата плюс глагол «правил», а не число правил",
               code == 0,
               f"код {code}; признак ловил «08 правил» и объявлял пересказом дату",
               differ=True)

    out, code = stand(tmp, "k", "секцию я правил 09.08 своей рукой — смотрел на пути")
    ok &= case("⑪ «правил 09.08» — молчит: та же дата с другой стороны",
               code == 0, f"код {code}; ловилось «правил 09»", differ=True)

    out, code = stand(tmp, "l", "заголовков `## ` — 14, ВНУТРИ тел правил 13 ⇒ резать нельзя")
    ok &= case("⑫ «ВНУТРИ тел правил 13» — молчит: 13 ЗАГОЛОВКОВ, а не 13 правил",
               code == 0,
               f"код {code}; число относится к другому предмету, «правил» тут определение",
               differ=True)

    out, code = stand(tmp, "m", "список 15 правил вне посева с пометками подан")
    ok &= case("⑬ «15 правил вне посева» — молчит: подмножество, названное ограничением",
               code == 0, f"код {code}; часть свода — не свод", differ=True)

    # ⑭ ВСТРЕЧНЫЙ КО ВСЕМ ЧЕТЫРЁМ: сужение не должно погасить настоящее.
    #    🎯 Без него ⑩–⑬ доказывали бы только, что признак замолчал, — а замолчать он
    #       мог и совсем. Настоящий пересказ обязан остаться красным.
    out, code = stand(tmp, "n", "правил 11 — сверить свод")
    ok &= case("⑭ ВСТРЕЧНЫЙ: настоящий пересказ «правил 11» остался ОШИБКОЙ",
               code == 1 and "живых 5" in out,
               f"код {code}; гасители требуют признака ИНОГО предмета, а не отсутствия своего",
               differ=True)

    # ⑮ ОБРАТНЫЙ ХОД: снимаем гасители и требуем, чтобы ⑫ снова покраснел.
    #    Без него зелень ⑩–⑬ означала бы «сегодня не болит», а не «сужение работает».
    import shutil
    d15 = pathlib.Path(str(mezo_stand.new("bite-retold-old-")))
    whole = pathlib.Path(CHECK).read_text(encoding="utf-8")
    broken = whole.replace("if m and RULES_ALIEN.search(line):", "if m and False:", 1)
    if broken == whole:
        ok &= case("⑮ ОБРАТНЫЙ ХОД: без гасителей случай ⑫ проваливается",
                   False,
                   "⛔ НЕ ЗАПУСТИЛСЯ: место гасителей не найдено — проверка менялась, "
                   "правь приёмку. Молча пропустить нельзя: это был бы успех без опыта")
    else:
        previous = d15 / "прежний.py"  # имя ФАЙЛА не трогаем (правило владельца)
        mezo_stand.copy_tool(pathlib.Path(CHECK), d15)   # соседи и адрес службы: базу проверка читает через службу
        previous.write_text(broken, encoding="utf-8")
        db15 = os.path.join(tmp, "o.db")
        con = sqlite3.connect(db15)
        con.execute("CREATE TABLE phoenix (role TEXT, section TEXT, saved_at TEXT, body TEXT)")
        con.execute("CREATE TABLE backlog (id INTEGER PRIMARY KEY, role TEXT, status TEXT)")
        con.execute("CREATE TABLE rules (id INTEGER PRIMARY KEY, body TEXT)")
        con.execute("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY)")
        con.execute("INSERT INTO phoenix VALUES ('T','state','2026-08-09 12:00', ?)",
                    ("заголовков `## ` — 14, ВНУТРИ тел правил 13 ⇒ резать нельзя",))
        for _ in range(5):
            con.execute("INSERT INTO rules (body) VALUES ('живое правило')")
        con.commit(); con.close()
        r15 = subprocess.run([sys.executable, str(previous), "--db", db15],
                             capture_output=True, text=True, encoding="utf-8",
                             env=mezo_stand.stand_env(tmp))  # карточка #613
        ok &= case("⑮ ОБРАТНЫЙ ХОД: без гасителей случай ⑫ проваливается",
                   r15.returncode == 1,
                   f"код прежней редакции {r15.returncode} против 0 у нынешней — "
                   "разница и есть доказательство сужения", differ=True)

    # ⑯ ЧИСЛО С РАЗРЯДНЫМ ПРОБЕЛОМ — ОДНО ЧИСЛО. Дословная живая строка памяти PROTO
    #    (state, сохранено 2026-09-25 14:02 UTC): признак резал «122 606» до «правил 122».
    live16 = "ЭТАП 1 — ТРИ ВОЛНЫ ЗАПИСАНЫ: тринадцать правил 122 606 → 34 229 знаков"
    out, code = stand(tmp, "p", live16)
    ok &= case("⑯ «правил 122 606 → 34 229 знаков» — молчит: размер в знаках, а не число правил",
               code == 0, f"код {code}; число не режется на разрядной группе", differ=True)

    # ⑰ ВСТРЕЧНЫЙ к ⑯: соседнее число БЕЗ разрядной группы гасить нельзя —
    #    иначе ⑯ доказывал бы только, что признак замолкает рядом с любыми цифрами.
    out, code = stand(tmp, "q", "правил 11 · 606 знаков в своде")
    ok &= case("⑰ ВСТРЕЧНЫЙ: «правил 11 · 606 знаков» остался ОШИБКОЙ — гасит только группа разрядов",
               code == 1 and "правил 11" in out,
               f"код {code}; гаситель узок: пробел и ровно три цифры сразу после числа",
               differ=True)

    # ⑱ ОБРАТНЫЙ ХОД к ⑯: без гасителя живая строка снова краснеет — зелень ⑯
    #    иначе значила бы «сегодня не болит», а не «гаситель работает».
    d18 = mezo_stand.new("bite-retold-whole-")
    copy18 = mezo_stand.copy_tool(pathlib.Path(CHECK), d18)
    text18 = copy18.read_text(encoding="utf-8")
    old18 = 'WHOLE_AFTER = r"(?!\\s\\d{3}(?!\\d))"\n'
    if text18.count(old18) != 1:
        ok &= case("⑱ ОБРАТНЫЙ ХОД: без гасителя строка ⑯ даёт ошибку", False,
                   f"⛔ НЕ ЗАПУСТИЛСЯ: гаситель найден {text18.count(old18)} раз — проверка "
                   "менялась, правь приёмку")
    else:
        copy18.write_text(text18.replace(old18, 'WHOLE_AFTER = r""\n'), encoding="utf-8")
        db18 = os.path.join(tmp, "r.db")
        con = sqlite3.connect(db18)
        con.execute("CREATE TABLE phoenix (role TEXT, section TEXT, saved_at TEXT, body TEXT)")
        con.execute("CREATE TABLE backlog (id INTEGER PRIMARY KEY, role TEXT, status TEXT)")
        con.execute("CREATE TABLE rules (id INTEGER PRIMARY KEY, body TEXT)")
        con.execute("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY)")
        con.execute("INSERT INTO phoenix VALUES ('T','state','2026-08-09 12:00', ?)", (live16,))
        for _ in range(5):
            con.execute("INSERT INTO rules (body) VALUES ('живое правило')")
        con.commit(); con.close()
        r18 = subprocess.run([sys.executable, str(copy18), "--db", db18],
                             capture_output=True, text=True, encoding="utf-8",
                             env=mezo_stand.stand_env(tmp))  # карточка #613
        ok &= case("⑱ ОБРАТНЫЙ ХОД: без гасителя строка ⑯ даёт ошибку",
                   r18.returncode == 1 and "правил 122" in (r18.stdout or ""),
                   f"код редакции без гасителя {r18.returncode} против 0 у нынешней", differ=True)

    # ⑲ ДАТА И ВРЕМЯ — НЕ ЧИСЛО РОЛЕЙ. Первые три строки — дословно из письма контура-соседа 2026-12-28, дальше
    #    остальные записи даты, обещанные описанием проверки, и даты слева от слова.
    dates = ["ДВЕ РОЛИ — 30.08", "обе роли — 27.08 закрыли", "у роли 3 обязательства",
             "обе роли — 27 августа", "роли: 3 мая", "роли — 2026-08-30 сданы", "роли — 30.08.2026",
             "роли — 14:25", "отметка роли: 14:25:07", "2026-08-30 роли сданы", "26.07 ролей стало больше",
             "роли — 27–30.08", "роли — 27–30 августа", "память роли 21 КБ", "08.08 правил право, 24.08 правил чужой",
             "роли 8/8", "памяти роли 7/7", "правил 14:25", "2026-08-30 правил тексты",
             "открытых карточек: 14:25 разобрал", "шагов схемы: 14:25 сверил",
             "2026-08-30T14:25 роли сверены", "_30.08 роли сданы_", "правил 122 606.5 КБ", "память роли — 42 173 знака",
             "размер ролей 42 173 знака", "число_ролей: 9", "число__ролей: 9", "max_правил 11",
             "23:36:03.102 открытых карточек 3", "1:100 ролей"]
    out, code = stand(tmp, "s", "\n".join(dates))
    ok &= case(f"⑲ дата, время и «роли N» без знака — молчит, строк {len(dates)}",
               code == 0, f"код {code}" + ("" if code == 0 else f": {out[:300]}"), differ=True)

    # ⑳ ВСТРЕЧНЫЙ к ⑲: число ролей рядом с датой и во всех обещанных записях остаётся ошибкой.
    counts = ["ролей 9", "в контуре 9 ролей", "ролей: 9", "роли — 9", "роли - 5", "роли: 7", "28.12 ролей 9",
              "ролей 9, замер 28.12 в 14:25", "ролей: 9, 10 спит", "на 27 августа 9 ролей", "8/9 ролей", "ролей 5 живых",
              "2026-08-30 — ролей 9", "28.12:9 ролей", "ролей 9:5 живых", "_ролей 9_", "__ролей 9__",
              "ролей 9:120 записей"]
    out, code = stand(tmp, "t", "\n".join(counts))
    seen = [i for i in range(1, len(counts) + 1) if f"[T·state:{i}]" in out]
    ok &= case(f"⑳ ВСТРЕЧНЫЙ: число ролей рядом с датой осталось ошибкой, строк {len(counts)}",
               code == 1 and len(seen) == len(counts),
               f"код {code}, названо строк {len(seen)}"
               + "".join(f" · пропущена «{counts[i - 1]}»" for i in range(1, len(counts) + 1) if i not in seen),
               differ=True)

    # ㉑ ㉒ ОБРАТНЫЙ ХОД к ⑲: без выемки дат и без требования знака после «роли» свои строки снова дают ошибку.
    copy21 = mezo_stand.copy_tool(pathlib.Path(CHECK), mezo_stand.new("bite-retold-dates-"))
    text21 = copy21.read_text(encoding="utf-8")
    old21 = 'bare = WHEN.sub("…", ITALIC.sub(" ", line))'
    if text21.count(old21) != 1:
        ok &= case("㉑ ОБРАТНЫЙ ХОД: даты не вынуты", False,
                   f"⛔ НЕ ЗАПУСТИЛСЯ: место правки найдено {text21.count(old21)} раз — проверка менялась, правь приёмку")
    else:
        copy21.write_text(text21.replace(old21, "bare = line"), encoding="utf-8")
        out, code = stand(tmp, "u21", "\n".join(dates), check=copy21)
        ok &= case("㉑ ОБРАТНЫЙ ХОД: даты не вынуты — строки ⑲ снова дают ошибку",
                   code == 1 and "ЧИСЛО РОЛЕЙ ТЕКСТОМ (30)" in out, f"код {code} против 0 у нынешней", differ=True)

    copy22 = mezo_stand.copy_tool(pathlib.Path(CHECK), mezo_stand.new("bite-retold-dates-"))
    text22 = copy22.read_text(encoding="utf-8")
    old22 = r"\bроли\b\s*[—:\-]\s*"
    if text22.count(old22) != 1:
        ok &= case("㉒ ОБРАТНЫЙ ХОД: «роли N» читается без знака", False,
                   f"⛔ НЕ ЗАПУСТИЛСЯ: место правки найдено {text22.count(old22)} раз — проверка менялась, правь приёмку")
    else:
        copy22.write_text(text22.replace(old22, r"\bроли\b{ADJ}"), encoding="utf-8")
        out, code = stand(tmp, "u22", "\n".join(dates), check=copy22)
        ok &= case("㉒ ОБРАТНЫЙ ХОД: «роли N» читается без знака — строки ⑲ снова дают ошибку",
                   code == 1 and "ЧИСЛО РОЛЕЙ ТЕКСТОМ (3)" in out, f"код {code} против 0 у нынешней", differ=True)

    print()
    print(f"{'✅ ПРИЗНАК ПРИНЯТ' if ok else '🔴 ПРИЗНАК НЕ ПРИНЯТ'} — случаев {CASES}, "
          f"различающих {DIFFER}, у каждого различающего встречный")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
