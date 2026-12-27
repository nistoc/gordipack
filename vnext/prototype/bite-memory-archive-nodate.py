#!/usr/bin/env python
# SURFACES: memory
# -*- coding: utf-8 -*-
"""ПРИЁМКА карточки #556: разгрузка памяти называет ПОСЛЕДСТВИЕ у блока без даты.

ПРЕДМЕТ. Блок, в тексте которого нет ДАТЫ, механизм держит от архива и честно говорит
«возраст мерить нечем — смотри сам». Правда — но без последствия: такой приговор
НЕ ИЗМЕНИТСЯ НИКОГДА, потому что дата в тексте сама не появится. Строка читалась как
оговорка осторожного механизма, то есть как «подожди», а означала «чини».
⚡ КЛАСС: честное «я не знаю» и ВЕЧНЫЙ отказ выглядят одинаково. Первое ждут, второе
чинят — а текст один и тот же.

Найдено @OPSSRE 05.09 06:37 UTC на своей памяти (записка #4792), разрешение и приёмка
@PROTO (записка #4794 §④): «Ⓐ+Ⓑ — да, твоей рукой».

⚖️ ЧЕМ СУДИМ. Часть случаев зовёт `advise()` напрямую — там предмет это ОДИН приговор.
Часть строит НАСТОЯЩИЙ раздел памяти во временной базе и зовёт `show()` — там предмет
это ИТОГ ЧИСЛОМ, и проверить его на отдельном приговоре нельзя по построению.
⛔ Живая база только ЧИТАЕТСЯ (случай ⑥), и только чужие разделы — ни одного переноса.
⛔ ИСПЫТУЕМЫЙ ФАЙЛ только читается. Порча случая ⑤ вносится в его КОПИЮ на стенде: прежде она
писалась в сам файл и потом снималась — прерванный прогон оставил бы испорченный инструмент,
а соседний прогон в ту же минуту судил бы порчу. Случай ⑦ сверяет, что файл после прогона тот
же — и текстом, и временем изменения (перезапись прежним текстом по тексту не видна).

ДВЕ НАРОЧНЫЕ ПОЛОМКИ САМОЙ ПРИЁМКИ — в её копии на стенде, рядом с копией инструмента:
порча снова пишется в сам инструмент · инструмент переписан прежним текстом. Каждая обязана
провалить ровно ⑦.
    python <КОНТУР>/vnext-tools/bite-memory-archive-nodate.py            # всё
    python <КОНТУР>/vnext-tools/bite-memory-archive-nodate.py --cases    # только случаи ⓪–⑦
Выход: 0 — всё сошлось · 1 — нет · 2 — порчу случая ⑤ вложить некуда.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import io
import pathlib
import re
import sqlite3
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
TOOL = HERE / "memory-archive.py"
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — рабочие каталоги: убрать при успехе, сохранить при провале

ap = argparse.ArgumentParser(description="Приёмка memory-archive.py: последствие у блока памяти без даты.")
ap.add_argument("--cases", action="store_true", help="только случаи, без нарочных поломок самой приёмки")
args = ap.parse_args()
stand = mezo_stand.new("bite-memory-nodate-")
# Снимок испытуемого ДО первого обращения к нему — с ним сверяет случай ⑦
source_bytes = TOOL.read_bytes()
source_time = TOOL.stat().st_mtime_ns

spec = importlib.util.spec_from_file_location("memarch", TOOL)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

TODAY = datetime.date(2026, 9, 5)
cases: list[tuple[str, str, str, bool]] = []


def record_case(name: str, expected: str, actual: str) -> None:
    ok = expected == actual
    cases.append((name, expected, actual, ok))
    print(f"  {'✅' if ok else '🔴'} {name}")
    print(f"      ждали: {expected} · вышло: {actual}")


def verdict(text: str) -> tuple[str, str, bool]:
    return m.advise(text, TODAY)


def memory_db(db_path: pathlib.Path, body: str) -> sqlite3.Connection:
    """База стенда с одним разделом памяти."""
    c = sqlite3.connect(db_path)
    c.execute("CREATE TABLE phoenix (role TEXT, section TEXT, body TEXT, saved_at TEXT)")
    c.execute("INSERT INTO phoenix VALUES ('X','state',?,'2026-09-05T06:00:00Z')", (body,))
    c.commit()
    return c


def render_section(body: str) -> str:
    """Настоящий путь показа: временная база, соединение службы — как у самой программы — и show(). Возвращает весь вывод."""
    db = stand / f"t{len(cases)}.db"
    memory_db(db, body).close()
    c = m.mezo_memory.open_to_read(db)
    saved_stdout, sys.stdout = sys.stdout, io.StringIO()
    try:
        m.show(c, "X", "state")
        return sys.stdout.getvalue()
    finally:
        sys.stdout = saved_stdout
        c.close()


def source_state() -> str:
    """Что стало с испытуемым файлом с начала прогона — текст и время изменения порознь."""
    same_text = TOOL.read_bytes() == source_bytes
    same_time = TOOL.stat().st_mtime_ns == source_time
    return (f"текст {'прежний' if same_text else 'ИЗМЕНЁН'} · "
            f"время изменения {'прежнее' if same_time else 'ДРУГОЕ'}")


# Нарочные поломки самой приёмки: (название, образец, замена, что обязан сказать случай ⑦)
SELF_BREAKS = [
    ("порча снова пишется в сам инструмент",
     "\nspoiled_tool = mezo_stand.copy_tool(TOOL, stand / \"spoiled\", service_address=False)\n",
     "\nspoiled_tool = TOOL\n",
     "текст ИЗМЕНЁН · время изменения ДРУГОЕ"),
    ("инструмент переписан прежним текстом",
     "\nspoiled_tool = mezo_stand.copy_tool(TOOL, stand / \"spoiled\", service_address=False)\n",
     "\nspoiled_tool = mezo_stand.copy_tool(TOOL, stand / \"spoiled\", service_address=False)\n"
     "TOOL.write_bytes(source_bytes)\n",
     "текст прежний · время изменения ДРУГОЕ"),
]


def run_broken_self(number: int, old: str, new: str) -> str:
    """Копия приёмки с поломкой рядом с копией инструмента: настоящий файл ей не виден.
    -> что вышло: код выхода, проваленные случаи и ответ случая ⑦."""
    folder = stand / f"self-{number}"
    own = mezo_stand.copy_tool(pathlib.Path(__file__).resolve(), folder, service_address=False)
    mezo_stand.copy_tool(TOOL, folder)      # с адресом службы: показ читает базу через неё
    text = own.read_text(encoding="utf-8")
    if text.count(old) != 1:
        return f"поломка не вложена: образец найден {text.count(old)} раз"
    own.write_text(text.replace(old, new), encoding="utf-8")
    box = folder / "box"
    (box / ".mezosync").mkdir(parents=True)
    memory_db(box / ".mezosync" / "mezosync.db", HOT).close()
    # Временный каталог копии — внутри стенда: копия кончается провалом, и её стенды уходят вместе с этим
    own_temp = folder / "temp"
    own_temp.mkdir()
    r = subprocess.run([sys.executable, str(own), "--cases"], capture_output=True, timeout=120,
                       env=mezo_stand.stand_env(box, PYTHONIOENCODING="utf-8", TEMP=str(own_temp),
                                                TMP=str(own_temp), TMPDIR=str(own_temp)))
    out = (r.stdout + r.stderr).decode("utf-8", "replace")
    if "Traceback" in out:
        return "копия упала с ошибкой Python — поломка негодна: " + out.strip().splitlines()[-1]
    failed = sorted(set(re.findall(r"^  🔴 (\S+)", out, re.M)))
    said = re.search(r"^  \S+ ⑦ .*\n.* вышло: (.+)$", out, re.M)
    return (f"код {r.returncode} · провал {' '.join(failed) or 'никого'} · "
            f"{said.group(1).strip() if said else 'случая ⑦ в выводе нет'}")


# ── тексты. У «архивной по возрасту» приметы (⚰️ · урок · снято…) возраст ЕСТЬ условие ──
NO_DATE = "## ⚰️ надгробие: правило снято\nурок оплачен, разбор ниже\nтело блока\n"
WITH_DATE = "## ⚰️ надгробие 2026-08-01: правило снято\nурок оплачен\nтело блока\n"
CLOSED_NO_DATE = "## работа закрыт, сделано\nподробности замера\n"
NO_MARKERS = "## просто раздел\nникаких примет тут нет\n"
HOT = "## ⛔ ЗАПРЕТ действует\nправо, слово владельца\n"

print("ПРИЁМКА карточки #556 · разгрузка памяти: последствие у блока без даты")
print(f"инструмент: {TOOL}")
source_text = source_bytes.decode("utf-8")
print(f"отпечаток испытуемого: {hashlib.md5(source_bytes).hexdigest()}")
print("-" * 88)

# ⓪ КОНТРОЛЬ ПЕРВЫМ — не зелен контроль, встречные не значат ничего
mark, why, holds = verdict(HOT)
record_case("⓪ контроль: горячий блок судится как раньше", "🔥 · не держится", f"{mark} · {'держится' if holds else 'не держится'}")

# ① Ⓐ ПОСЛЕДСТВИЕ НАЗВАНО В САМОЙ СТРОКЕ
mark, why, holds = verdict(NO_DATE)
has_consequence = "НЕ ИЗМЕНИТСЯ САМ НИКОГДА" in why and "ПРОСТАВЬ ДАТУ" in why
record_case("① Ⓐ приговор несёт ПОСЛЕДСТВИЕ, а не только причину",
       "⚖️ · последствие названо · держится",
       f"{mark} · {'последствие названо' if has_consequence else '🔴 только причина'} · "
       f"{'держится' if holds else 'не держится'}")

# ③ ВСТРЕЧНЫЙ ГЛАВНЫЙ: та же примета, но ДАТА ЕСТЬ ⇒ ни строки, ни счёта
mark, why, holds = verdict(WITH_DATE)
record_case("③ встречный: дата ЕСТЬ ⇒ новой строки нет и в счёт не идёт",
       "последствия нет · не держится",
       f"{'🔴 последствие названо' if 'НЕ ИЗМЕНИТСЯ' in why else 'последствия нет'} · "
       f"{'держится' if holds else 'не держится'}")

# ③b ВСТРЕЧНЫЙ: примета архивная, но ВНЕ возрастной группы — возраст ей не нужен
mark, why, holds = verdict(CLOSED_NO_DATE)
record_case("③b встречный: закрытая работа без даты ⇒ её никто не держит",
       "📦 · не держится", f"{mark} · {'держится' if holds else 'не держится'}")

# ③c ВСТРЕЧНЫЙ: примет нет вовсе — «дат нет» тут не беда, а обычное дело
mark, why, holds = verdict(NO_MARKERS)
record_case("③c встречный: примет нет ⇒ в счёт не идёт (иначе признак горел бы всегда)",
       "⚪ · не держится", f"{mark} · {'держится' if holds else 'не держится'}")

# ② Ⓑ ИТОГ ЧИСЛОМ — на НАСТОЯЩЕМ пути показа, два таких блока в разделе
output = render_section(NO_DATE + "\n" + NO_DATE.replace("надгробие", "надгробие второе")
                       + "\n" + WITH_DATE + "\n" + HOT)
match = re.search(r"БЛОКОВ БЕЗ ДАТЫ: (\d+) · суммарно (\d+) знаков", output)
record_case("② Ⓑ итог числом: два таких блока сосчитаны, третий и четвёртый — нет",
       "число 2 · размер больше нуля",
       (f"число {match.group(1)} · размер {'больше нуля' if int(match.group(2)) > 0 else '0'}")
       if match else "🔴 строки итога НЕТ ВОВСЕ")

# ④ ВТОРОЙ ВСТРЕЧНЫЙ: таких блоков НЕТ ⇒ итоговой строки быть НЕ ДОЛЖНО
clean_output = render_section(HOT + "\n" + WITH_DATE + "\n" + CLOSED_NO_DATE)
record_case("④ встречный: таких блоков нет ⇒ итоговой строки НЕТ (ноль не горит)",
       "строки итога нет",
       "🔴 строка итога напечатана" if "БЛОКОВ БЕЗ ДАТЫ" in clean_output else "строки итога нет")

# ⑤ ПОРЧА В КОПИИ ИНСТРУМЕНТА — обезврежен признак «дат в блоке нет»
print("  … ставлю порчу: обезвреживаю признак «дат в блоке нет» в копии инструмента на стенде")
target_line = "if archive_by_age and age_days is None:"
corrupted_text = source_text.replace(target_line, "if archive_by_age and False:")
print(f"  … порча изменила текст: {corrupted_text != source_text}")
if corrupted_text == source_text:
    print("  🔴 ОТКАЗ: порча НЕ применилась — прогон ничего не докажет")
    sys.exit(mezo_stand.finish(2))
failed_under_corruption: list[str] = []
spoiled_tool = mezo_stand.copy_tool(TOOL, stand / "spoiled", service_address=False)
spoiled_tool.write_bytes(corrupted_text.encode("utf-8"))
spec2 = importlib.util.spec_from_file_location("memarch_b", spoiled_tool)
mb = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(mb)
mark2, why2, holds2 = mb.advise(NO_DATE, TODAY)
if "НЕ ИЗМЕНИТСЯ САМ НИКОГДА" not in why2:
    failed_under_corruption.append("①")
if not holds2:
    failed_under_corruption.append("②")
_, _, holds3 = mb.advise(WITH_DATE, TODAY)              # встречный обязан УСТОЯТЬ
counter_intact = not holds3
record_case("⑤ ПОРЧА: без признака ① и ② проваливаются, встречный ③ цел",
       "пали ①②, встречный цел",
       f"пали {''.join(failed_under_corruption) or 'никто'}, встречный "
       f"{'цел' if counter_intact else '🔴 тоже упал'}")

# ⑥ ЖИВАЯ ПАМЯТЬ НЕСКОЛЬКИХ РОЛЕЙ — только чтение, ни одного переноса
conn = sqlite3.connect(f"file:{m.mezo_paths.live_db()}?mode=ro", uri=True)
rows = conn.execute("SELECT role, section, body FROM phoenix ORDER BY role, section").fetchall()
by_role: dict[str, int] = {}
failed = []
for role, section, body in rows:
    try:
        chunks, _ = m.blocks(body or "")
        n = sum(1 for chunk in chunks if m.advise(chunk["тело"], TODAY)[2])
        by_role[role] = by_role.get(role, 0) + n
    except Exception as e:
        failed.append(f"{role}/{section}: {e.__class__.__name__}")
conn.close()
record_case("⑥ живая память всех ролей: считается у каждой, ни одна не падает",
       f"ролей {len(by_role)} · падений 0",
       f"ролей {len(by_role)} · падений {len(failed)}" + (f" ({'; '.join(failed[:2])})" if failed else ""))
print("      блоков без даты по ролям: " +
      " · ".join(f"{r} {n}" for r, n in sorted(by_role.items()) if n) or "      ни у кого")

# ⑦ ИСПЫТУЕМЫЙ ФАЙЛ НЕ ТРОНУТ — последним: судит весь прогон, а не один случай
record_case("⑦ испытуемый файл после приёмки тот же: и текст, и время изменения",
       "текст прежний · время изменения прежнее", source_state())

if not args.cases:
    for number, (title, old, new, said) in enumerate(SELF_BREAKS, 1):
        record_case(f"нарочная поломка «{title}» проваливает ровно ⑦",
               f"код 1 · провал ⑦ · {said}", run_broken_self(number, old, new))

print("-" * 88)
matched = sum(1 for *_, ok in cases if ok)
print(f"сошлось {matched} из {len(cases)}")
if matched != len(cases):
    for name, expected, actual, ok in cases:
        if not ok:
            print(f"  🔴 {name}: ждали «{expected}», вышло «{actual}»")
    sys.exit(mezo_stand.finish(1))
print("⚖️ ГРАНИЦА: судится ТОЛЬКО тот случай, где блок держат ЗА отсутствие даты.")
print("   Блоки без даты с ДРУГИМ приговором (закрытая работа · примет нет) в счёт")
print("   НЕ идут намеренно: их никто не держит, и счёт с ними горел бы почти всегда.")
sys.exit(mezo_stand.finish(0))
