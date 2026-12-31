#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмка карточки #519 — сохранение памяти отказывает на служебных блоках читалки.

ПРЕДМЕТ. Читалка памяти печатает рядом с телом раздела СВОИ блоки («## §4½ ОТКРЫТЫЕ
КАРТОЧКИ», «## §4¾ МАШИННЫЙ СЛОЙ», «## §4⅞ СЛОЙ ДИСКА»). Они собираются при каждом
вызове и нигде не хранятся. Роль, собравшая текст для сохранения ИЗ ВЫВОДА читалки,
записывает их в память как своё знание — и через сутки снимок ленты неотличим от знания.

ЧЕМ СУДИМ. Прогоняем сохранение ХОЛОСТЫМ прогоном (--dry-run): проверка стоит ДО записи,
поэтому все случаи меряются, а копия базы не меняется ни одним из них. Это проверено
случаем ⑪ (отпечаток базы до и после всего набора).

НА ЧЁМ СУДИМ. База своя: схема базы контура без строк, а роль и её раздел памяти сажает сама
приёмка (OWN_MEMORY). Поэтому она идёт и на свежем контуре, где памяти ещё ни у кого нет, и
итог не зависит от того, что записано в памяти настоящих ролей. С ключом --db судится названная
база, и раздел STUD/state обязан в ней быть.

⚖️ КОНТРОЛЬ СТОИТ ПЕРВЫМ. Пока неиспорченный текст не сохранился без единого слова об этой
проверке, красное остальных случаев не значит ничего: оно может прийти по посторонней
причине (усушка, пустота, занятость инструмента).

⚖️ ВСТРЕЧНЫЕ СЛУЧАИ ОБЯЗАТЕЛЬНЫ И С ДРУГИМ ОПРЕДЕЛЕНИЕМ ПРЕДМЕТА (правило
`counter-case-own-definition`). Опыт определяет предмет как «строка НАЧИНАЕТСЯ заголовком
служебного блока». Встречные определяют иначе:
  ④⑤ — по СЛОВАМ блока («нигде не хранится», «собран этим вызовом») в тексте роли;
  ⑥  — по ЗНАКУ блока внутри строки роли;
  ⑦  — по заголовку РАЗДЕЛА (§4 без дроби), который критерий не называет;
  ⑨  — образец записки (OWN_NOTE): слова и знаки блоков стоят в абзацах, списке и заголовке по делу.
Без них «отказ сработал» неотличимо от «отказывает на всём подряд», а лечение немотой
хуже болезни.

НАРОЧНЫЕ ПОЛОМКИ (таблица BREAKS). У каждой записано, какие случаи обязаны не пройти, — ровно они
и никакие другие: поломка, роняющая ВСЁ, не доказывает, что случаи смотрят на предмет.
  --break ........ после случаев — все поломки подряд, и про каждую сказано, чем поймана
  --break <имя> .. случаи с одной поломкой, код 1: none — проверка снята; new-block — у читалки
                   появился блок с новым знаком; new-collector — новый знак у объявленного сборщика
"""
import argparse
import hashlib
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths   # noqa: E402 — база контура и файл его путей
import mezo_stand   # noqa: E402 — карточка #629: судим не живую базу
import mezo_target  # noqa: E402 — какую копию испытываем (карточка #148)

print(f"⚖️ испытуется: {mezo_target.label()}")

ROLE = "STUD"
# 🩸 ЧЕЙ СЛЕД. Все прогоны набора подписываются ОСОБЫМ актором: живую базу пишут девять
# рук, и «база изменилась» без имени руки ничего не значит — @TAXO поймала это на первом
# же чужом прогоне (записка #4811), причём писал в тот миг автор набора.
SUITE_ACTOR = "BITE519"

# Знаки, которые проверка ЗНАЕТ. Случай ⑫ сверяет их с тем, что печатают живые файлы:
# закрытый список в одном файле и рождение заголовков в другом — это и есть беда,
# которую нашёл @COORD. Появился новый — впиши сюда И в save-phoenix.py.
EXPECTED_SERVICE_MARKS = ("§4½", "§4⅝", "§4¾", "§4⅞")

SECTION = "state"

# Заголовки, которые печатают читалка памяти и сборщик слоя диска — дословно из их кода.
BLOCK_CARDS = "## §4½ ОТКРЫТЫЕ КАРТОЧКИ   [живой запрос к базе, НЕ из сохранённого текста]"
BLOCK_ARCHIVE = "## §4⅝ АРХИВ ПАМЯТИ   [собран этим вызовом, нигде не хранится]"
BLOCK_MACHINE = "## §4¾ МАШИННЫЙ СЛОЙ   [собран этим вызовом, нигде не хранится]"
BLOCK_DISK = "## §4⅞ СЛОЙ ДИСКА   [собран этим вызовом, нигде не хранится · замер 2026-09-05T06:00:00Z]"

# Раздел памяти, который приёмка сажает в свою базу: обычный текст роли без единого служебного блока.
OWN_MEMORY = """\
# Память роли: учёт запчастей

## Кто я
Веду учёт запчастей на складе: приход, остатки, списание.
Закупку решает владелец склада, я готовлю ему список.

## Что сейчас
- Полки 1–12 пересчитаны, расхождений нет.
- Полка 13 ждёт пересчёта: ящики стоят в проходе, считать неудобно.
- Накладная на подшипники пришла без подписи, поставщик обещал новую.

## Что решено
1. Остаток считаем по факту, а не по накладной.
2. Списание — только после осмотра, с причиной одной строкой.
3. Мелочь до сотни штук взвешиваем, а не пересчитываем поштучно.

## Чего не делать
⛔ Не исправляй остаток задним числом: заведи новую запись с причиной.
⛔ Не обещай срок поставки за поставщика.

## Как считать полку
- Сними остаток из учёта и распечатай.
- Пересчитай вдвоём: один называет, другой пишет.
- Сошлось — отметь дату; не сошлось — считай ещё раз с начала.

## Ошибки, за которые уже заплачено
Однажды полку посчитали по старому списку, и лишние ящики месяц числились пропажей.
С тех пор список печатается в день пересчёта, а старый выбрасывается.

## Дальше
Сначала полка 13, затем новая накладная, затем список на закупку.
"""

# Записка, в которой слова и знаки служебных блоков стоят по делу: в абзаце, в списке, в кавычках и внутри заголовка.
OWN_NOTE = """\
# Разбор: откуда в памяти берётся чужой текст

Читалка печатает рядом с разделом то, что собирает сама. Список карточек собран этим вызовом и
нигде не хранится, поэтому завтра он будет другим, а переписанный в память останется вчерашним.

## Почему блок §4½ путают со своим текстом
Он стоит сразу под разделом и выглядит так же. Рядом с ним печатается §4¾, и у него та же пометка:
«собран этим вызовом, нигде не хранится».

Что из этого следует:
- §4½ и §4¾ в память не копируем, даже если они кажутся полезными;
- фраза «нигде не хранится» — не украшение, а предупреждение;
- вместо снимка пишем вывод из него: одну строку своими словами.

Проверка смотрит на заголовок в начале строки. Поэтому писать о §4½ можно, а вставить его — нет.
"""

# Нарочные поломки: имя → (файл инструментов, образец, замена, случаи, которые обязаны не пройти).
# new-collector файла инструментов не правит: сборщик слоя диска с новым знаком объявлен в файле путей стенда.
BREAKS = {
    "none": ("save-phoenix.py", "    line_num, block_line = service_block(body)",
             "    line_num, block_line = (None, None)  # ПОРЧА", ["①", "②", "③", "③б", "⑧", "⑩"]),
    "new-block": ("read-phoenix.py", "## §4⅝ АРХИВ ПАМЯТИ   [собран этим вызовом, нигде не хранится]\\n\")\n",
                  "## §4⅝ АРХИВ ПАМЯТИ   [собран этим вызовом, нигде не хранится]\\n\")\n"
                  "    print(\"## §4⅓ ЧУЖИЕ ОБЕЩАНИЯ   [собран этим вызовом, нигде не хранится]\")\n", ["⑫"]),
    "new-collector": (None, None, None, ["⑫"]),
}
BROKEN_WORDS = {"none": "проверка снята", "new-block": "у читалки блок с новым знаком",
                "new-collector": "у объявленного сборщика слоя диска новый знак"}
SHOW = True     # на поломках подряд строки случаев не печатаются: их провал — то, чего там ждут


def say(line):
    if SHOW:
        print(line)


def fingerprint(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def body_from_db(db, role=ROLE, section=SECTION):
    con = sqlite3.connect(db)
    row = con.execute("SELECT body FROM phoenix WHERE role=? AND section=?", (role, section)).fetchone()
    con.close()
    if not row:     # бывает только у базы, названной --db: в свою базу раздел сажает own_db
        mezo_stand.refuse(f"⛔ ОПЫТ НЕ ПОСТАВЛЕН: в базе {db} нет {role}/{section} — судить нечего.\n"
                          "   Это отказ ОПЫТА, а не находка. Без --db приёмка берёт свою базу со своим разделом.")
    return row[0]


def own_db(schema_from, workdir):
    """Своя база: схема базы контура без строк, роль и её раздел памяти."""
    db = Path(workdir) / "mezosync.db"
    mezo_stand.empty_db(schema_from, db)
    mezo_stand.seed_roles(db, [ROLE])
    con = sqlite3.connect(db)
    con.execute("INSERT INTO phoenix (role, section, body, saved_at) VALUES (?, ?, ?, '2026-01-10 09:00:00')",
                (ROLE, SECTION, OWN_MEMORY))
    con.commit()
    con.close()
    return db


def suite_traces(db, since_hour):
    """Сколько записей в историю версий памяти оставил САМ НАБОР за время прогона.

    ⚖️ Спрашиваем не «изменился ли файл», а «есть ли ТАМ МОЯ РУКА». Разница несущая:
    файл общей базы меняют девять рук, и его отпечаток отвечает на чужой вопрос.
    Возвращает (число, строки для показа).
    """
    con = sqlite3.connect(db)
    rows = con.execute(
        "SELECT id, role, section, saved_at FROM phoenix_history "
        "WHERE actor=? AND saved_at>=? ORDER BY id", (SUITE_ACTOR, since_hour)).fetchall()
    con.close()
    return len(rows), rows


def signs_at_printers(reader, mezo_dir):
    """Какие служебные знаки печатают сами читалка памяти и сборщик слоя диска.

    ⚖️ Смысл случая ⑫ (находка @COORD, записка #4810): список примет закрыт прямо здесь,
    а заголовки рождаются в ДРУГОМ месте. Строка-напоминание «допиши сюда» забывается —
    поэтому спрашиваем сами: появится четвёртый блок, и набор покраснеет, а не промолчит.
    Сборщик у каждого контура свой: путь берётся тем же ключом файла путей, что и у читалки. Не объявлен —
    читалка его не зовёт, и судить надо её одну. Объявлен, а прочесть нельзя — знаков его мы не знаем.
    Возвращает (найденные знаки, кого прочли, почему прочли не всех — или None).
    """
    def signs_in(path):
        return set(re.findall(r"#+\s*(§\d[¼-¾⅐-⅞])", Path(path).read_text(encoding="utf-8")))

    found = signs_in(reader)
    collector = mezo_paths.local_path("disk_layer_tool", __file__, mezo_dir=mezo_dir)
    if collector.outcome == mezo_paths.LOCAL_DECLARED:
        if not collector.path.is_file():
            return found, "одна читалка", f"сборщик слоя диска {collector.words}"
        return found | signs_in(collector.path), "читалка и сборщик слоя диска", None
    if collector.outcome == mezo_paths.LOCAL_UNREADABLE:
        return found, "одна читалка", collector.words
    return found, "одна читалка: сборщик слоя диска в контуре не объявлен", None


def _hour_now(db):
    """Час по мерке САМОЙ базы: сравнивать её saved_at с часом чужой машины нельзя."""
    con = sqlite3.connect(db)
    hour = con.execute("SELECT strftime('%Y-%m-%d %H:%M:%S','now')").fetchone()[0]
    con.close()
    return hour


def run_case(tool, db, text, workdir, stand_env=None):
    """Холостой прогон сохранения. Возвращает (код, весь вывод одной строкой).

    ⚡ КАРТОЧКА #613: испытуемый save-phoenix.py зовём со средой СТЕНДА
    (mezo_stand.stand_env), а не со средой вызывающего — иначе MEZO_CONTAINER
    вызывающего доедет до испытуемого инструмента (он читает её при проверке
    объявлений о правке, см. lease.check) и приёмка станет судить чужой контур.
    """
    f = Path(workdir) / "тело.md"
    f.write_text(text, encoding="utf-8")
    p = subprocess.run(
        [sys.executable, str(tool), "--db", str(db), "--role", ROLE,
         "--section", SECTION, "--file", str(f), "--dry-run", "--allow-shrink",
         "--actor", SUITE_ACTOR],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=stand_env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def cases(db):
    """Каждый случай: (номер, что проверяем, текст, ожидание).

    Ожидание — словарь: код · есть ли слова отказа · номер строки, который обязан быть назван.
    """
    base = body_from_db(db)
    base_line_count = len(base.splitlines())
    result = []

    # ⓪ КОНТРОЛЬ ПЕРВЫМ — неиспорченный текст роли
    result.append(("⓪", "контроль: обычный текст роли сохраняется и о проверке НЕ говорит",
              base + "\n\nСтрока смены: перемерил стенд, все шесть служб отвечают.\n",
              {"code": 0, "reject": False}))

    # ①②③ и ③б ПРЕДМЕТ — служебные блоки, каждый своей строкой
    for mark, block, name in (("①", BLOCK_CARDS, "§4½ открытые карточки"),
                            ("②", BLOCK_MACHINE, "§4¾ машинный слой"),
                            ("③", BLOCK_DISK, "§4⅞ слой диска"),
                            ("③б", BLOCK_ARCHIVE, "§4⅝ архив памяти")):
        text = base + "\n\n" + "─" * 79 + "\n" + block + "\n\n   строка снимка: 24 карточки\n"
        result.append((mark, f"служебный блок читалки ({name}) ⇒ ОТКАЗ с номером строки", text,
                  {"code": 1, "reject": True, "line": base_line_count + 4}))

    # ④⑤ ВСТРЕЧНЫЕ ИЗ КРИТЕРИЯ — слова блока, употреблённые РОЛЬЮ по делу
    result.append(("④", "встречный: роль ЦИТИРУЕТ «нигде не хранится» по делу ⇒ ПРОПУСК",
              base + "\n\n⚠️ Машинный слой нигде не хранится — не переписывай его в память.\n",
              {"code": 0, "reject": False}))
    result.append(("⑤", "встречный: роль ЦИТИРУЕТ «собран этим вызовом» по делу ⇒ ПРОПУСК",
              base + "\n\n📌 Список карточек собран этим вызовом, а не взят из памяти.\n",
              {"code": 0, "reject": False}))

    # ⑥ ВСТРЕЧНЫЙ С ДРУГИМ ОПРЕДЕЛЕНИЕМ ПРЕДМЕТА (пожелание PROTO, записка #4793)
    result.append(("⑥", "встречный: знак §4½ ВНУТРИ строки роли ⇒ ПРОПУСК (пишем о блоке, не блоком)",
              base + "\n\n⛔ Не копируй §4½ и §4¾ из вывода читалки — это не твой текст.\n",
              {"code": 0, "reject": False}))

    # ⑦ ВСТРЕЧНЫЙ: заголовок РАЗДЕЛА, который критерий не называет
    result.append(("⑦", "встречный: заголовок раздела «## §4 …» (без дроби) ⇒ ПРОПУСК, он вне критерия",
              base + "\n\n## §4 ТЕКУЩЕЕ СОСТОЯНИЕ — где ты сейчас\n",
              {"code": 0, "reject": False}))

    # ⑧ ОТКАЗ НАЗЫВАЕТ СТРОКУ ВЕРНО — блок в СЕРЕДИНЕ, а не в конце
    head = "\n".join(base.splitlines()[:5])
    tail = "\n".join(base.splitlines()[5:])
    result.append(("⑧", "номер строки в отказе ВЕРЕН: блок в СЕРЕДИНЕ текста, не в конце",
              head + "\n" + BLOCK_MACHINE + "\n" + tail,
              {"code": 1, "reject": True, "line": 6}))

    # ⑨ ОБРАЗЕЦ ЦЕЛИКОМ — записка о самих блоках: слова и знаки по делу, в том числе внутри заголовка
    result.append(("⑨", "встречный: записка о служебных блоках, слова и знаки стоят по делу ⇒ ПРОПУСК",
              OWN_NOTE, {"code": 0, "reject": False}))

    # ⑩ БЛОК ПЕРВОЙ СТРОКОЙ — крайний случай отбора
    result.append(("⑩", "служебный блок ПЕРВОЙ строкой ⇒ ОТКАЗ, строка 1",
              BLOCK_CARDS + "\n\n" + base,
              {"code": 1, "reject": True, "line": 1}))

    return result


def judge(tool, reader, mezo_dir, db, workdir, stand_env, own):
    """Все случаи против одного инструмента и одной читалки. Возвращает (прошло, не прошли, не проверены)."""
    before_fingerprint = fingerprint(db)
    start_hour = _hour_now(db)
    passed, failed, unchecked = 0, [], []

    for mark, what, text, expect in cases(db):
        code, output = run_case(tool, db, text, workdir, stand_env=stand_env)
        said_reject = "СЛУЖЕБНЫЙ БЛОК ЧИТАЛКИ" in output
        problems = []
        if code != expect["code"]:
            problems.append(f"код {code}, ждали {expect['code']}")
        if said_reject != expect["reject"]:
            problems.append("отказ сказан" if said_reject else "отказа НЕ сказано")
        if expect.get("line") is not None and said_reject:
            m = re.search(r"строка (\d+):", output)
            named = int(m.group(1)) if m else None
            if named != expect["line"]:
                problems.append(f"названа строка {named}, верна {expect['line']}")
        if problems:
            failed.append(mark)
            say(f"  🔴 {mark} {what}\n       {' · '.join(problems)}")
            tail = [l for l in output.splitlines() if l.strip()][:3]
            for l in tail:
                say(f"       │ {l[:100]}")
        else:
            passed += 1
            say(f"  ✅ {mark} {what}")

    # ⑪ НАБОР НЕ ПИСАЛ — судим СВОЙ след поимённо, а не отпечаток общего файла
    count, rows = suite_traces(db, start_hour)
    if count == 0:
        passed += 1
        say(f"  ✅ ⑪ набор НЕ ПИСАЛ в память: записей с актором {SUITE_ACTOR} за прогон — ноль")
    else:
        failed.append("⑪")
        say(f"  🔴 ⑪ набор ЗАПИСАЛ в память {count} раз — холостой прогон писать не должен")
        for id_, role, section, hour in rows[:5]:
            say(f"       │ #{id_} {role}/{section} {hour}")
    if before_fingerprint != fingerprint(db):
        # В свою базу, кроме прогонов этого набора, писать некому; в названную --db пишут и другие.
        # Строка обязана называть правду про КАЖДУЮ из двух баз.
        if not own:
            say("       ⚪ файл базы за это время менялся — ЧУЖОЙ рукой; на вердикт не влияет")
        else:
            say("       ⚪ файл своей базы менялся — это собственные прогоны набора (их служебные "
                "следы), а не чужая рука; что из этого попало в память, поимённо судит случай ⑪")

    # ⑫ СПИСОК ПРИМЕТ НЕ ОТСТАЁТ ОТ ТЕХ, КТО ЭТИ БЛОКИ ПЕЧАТАЕТ (находка @COORD, #4810)
    printed, asked, why_not_all = signs_at_printers(reader, mezo_dir)
    extra = printed - set(EXPECTED_SERVICE_MARKS)
    if extra:
        failed.append("⑫")
        say("  🔴 ⑫ У ЧИТАЛКИ ПОЯВИЛСЯ БЛОК, КОТОРОГО ПРОВЕРКА НЕ ЗНАЕТ: "
            + " ".join(sorted(extra)) + f" ({asked})")
        say("       │ допиши знак в SERVICE_MARKS инструмента save-phoenix.py")
        say("       │ и в EXPECTED_SERVICE_MARKS здесь — иначе блок поедет в память молча")
    elif why_not_all:
        unchecked.append("⑫")
        say(f"  ⚪ ⑫ НЕ ПРОВЕРЕНО: сверить список примет со всеми, кто печатает блоки, нельзя — {why_not_all}")
    else:
        passed += 1
        say(f"  ✅ ⑫ список примет полон: прочитано знаков {len(printed)} ({asked}), новых нет")
    return passed, failed, unchecked


def place_break(name, tool, reader, mezo_dir, workdir):
    """Поставить поломку на копии. Возвращает (инструмент, читалка, каталог базы) или None — образец не нашёлся."""
    folder = Path(workdir) / f"break-{name}"
    file_name, old, new, _ = BREAKS[name]
    if name == "new-collector":
        local = folder / ".mezosync" / "local"
        local.mkdir(parents=True)
        (folder / "disk_layer.py").write_text('print("## §4⅓ СЛОЙ ПОЛОК   [собран этим вызовом, нигде не хранится]")\n',
                                              encoding="utf-8")
        (local / "paths.json").write_text(json.dumps({"disk_layer_tool": "disk_layer.py"}), encoding="utf-8")
        return tool, reader, local.parent
    source = tool if name == "none" else reader
    text = source.read_text(encoding="utf-8")
    if text.count(old) != 1:
        return None
    # Поломка ставится на КОПИИ, на стенде: соседние модули едут вместе с ней.
    broken = mezo_stand.copy_tool(source, folder)
    broken.write_text(text.replace(old, new), encoding="utf-8")
    return (broken, reader, mezo_dir) if name == "none" else (tool, broken, mezo_dir)


def breaks(tool, reader, mezo_dir, db, workdir, stand_env, own):
    """Все поломки подряд: каждая обязана уронить свои случаи и никакие другие. Возвращает число не пойманных."""
    global SHOW
    SHOW = False
    survived = 0
    for name, (*_, expected) in BREAKS.items():
        placed = place_break(name, tool, reader, mezo_dir, workdir)
        if placed is None:
            survived += 1
            print(f"  🔴 НЕ ПОСТАВЛЕНА: {name} — образца поломки в {BREAKS[name][0]} нет или он не один")
            continue
        _, failed, _ = judge(*placed, db, workdir, stand_env, own)
        caught = failed == expected
        survived += not caught
        print(f"  {'✅ поймана' if caught else '🔴 НЕ ПОЙМАНА'}: {name} ({BROKEN_WORDS[name]}) — не прошли "
              f"{' '.join(failed) or 'никакие'}, ждали {' '.join(expected)}")
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {len(BREAKS) - survived} из {len(BREAKS)}")
    return survived


def main():
    ap = argparse.ArgumentParser(description="Приёмка карточки #519: служебные блоки читалки в памяти")
    ap.add_argument("--tool", "--инструмент", dest="tool", help="путь к save-phoenix.py (по умолчанию — живой)")
    ap.add_argument("--db", help="путь к базе, в которой есть память STUD/state (по умолчанию — СВОЯ база: "
                                 "схема базы контура и посаженный раздел; живую — только этим флагом явно)")
    ap.add_argument("--break", dest="corruption", nargs="?", const="all", choices=[*BREAKS, "all"],
                    help="нарочная поломка по имени; без имени — после случаев все поломки подряд")
    a = ap.parse_args()

    tool = Path(a.tool) if a.tool else mezo_target.script("save-phoenix.py")
    if not tool.exists():
        mezo_stand.refuse(f"⛔ ОПЫТ НЕ ПОСТАВЛЕН: инструмента нет — {tool}")
    reader = mezo_target.script("read-phoenix.py")
    if a.db and not Path(a.db).exists():
        mezo_stand.refuse(f"⛔ ОПЫТ НЕ ПОСТАВЛЕН: базы нет — {a.db}")
    circuit_db = Path(a.db) if a.db else mezo_paths.live_db_for_check(__file__, "приёмка служебных блоков")

    workdir = mezo_stand.new("bite519-")
    # прежнюю память save-phoenix.py читает через службу: без неё каждый случай получил бы код 69, а не ответ проверки
    no_service = mezo_stand.give_service(tool.parent, workdir)
    if no_service:
        mezo_stand.refuse(f"⛔ НЕ ПРОВЕРЕНО: {no_service}")
    # ⚡ КАРТОЧКА #613: испытуемые тянутся к СТЕНДУ, а не к контуру вызывающего — иначе
    # save-phoenix.py, проверяя объявление о правке (lease.check), подхватит MEZO_CONTAINER
    # вызывающего и станет судить о живом контуре, даже работая со своей базой.
    stand_env = mezo_stand.stand_env(workdir)
    db = circuit_db if a.db else own_db(circuit_db, workdir)
    # файл путей ищется рядом с базой КОНТУРА — там же, где его ищет читалка
    mezo_dir = circuit_db.resolve().parent
    given = (tool, reader, mezo_dir)
    expected = None
    if a.corruption in BREAKS:
        expected = BREAKS[a.corruption][3]
        given = place_break(a.corruption, *given, workdir)
        if given is None:
            sys.exit(f"⛔ ПОРЧА НЕ ВСТАЛА: образца поломки в {BREAKS[a.corruption][0]} нет или он не один.\n"
                     "   Это отказ ОПЫТА: без поставленной поломки успех ничего не доказывает.")

    print("═" * 92)
    print(f"ПРИЁМКА карточки #519 · инструмент: {tool.name} · база: {db.name} "
          f"({'названа явно --db' if a.db else 'своя, раздел посажен приёмкой'})"
          + (f" · ПОРЧА: {BROKEN_WORDS[a.corruption]}" if expected else ""))
    print("═" * 92)
    passed, failed, unchecked = judge(*given, db, workdir, stand_env, own=not a.db)
    if expected and failed == expected:
        mezo_stand.expected_break()

    print("─" * 92)
    if unchecked and not failed:
        mezo_stand.accepted_with_skips()
    print(("🔴 НЕ ПРИНЯТО" if failed else "⚪ ПРИНЯТО НЕ ЦЕЛИКОМ" if unchecked else "✅ ПРИНЯТО")
          + f" — случаев прошло {passed}"
          + (f" · не прошло {len(failed)} ({' '.join(failed)})" if failed else "")
          + (f" · не проверено {len(unchecked)} ({' '.join(unchecked)}, причина названа выше)" if unchecked else ""))
    survived = 0
    if a.corruption == "all" and not failed:
        survived = breaks(*given, db, workdir, stand_env, own=not a.db)
    mezo_stand.release(workdir)
    return 1 if failed or survived else 2 if unchecked else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
