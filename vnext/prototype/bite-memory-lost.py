#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-memory-lost.py — приёмка: строка, исчезнувшая из памяти роли, находится.

    python vnext/prototype/bite-memory-lost.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-memory-lost.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Роль переписывает раздел (save-phoenix.py) — строки, которых в её памяти больше нет, служба кладёт в архив
памяти одним куском «⟨без адреса⟩»; read-phoenix.py называет их при пробуждении, memory-archive.py даёт назвать, куда ушло
дело, find-phoenix.py вспоминает об архиве. Зовутся сами программы и настоящая служба; база, копии программ и среда случая —
устройством bite-memory-write.py. Живой базы приёмка не касается.

Случаи — в CASE_NAMES, нарочные поломки и случай, который каждая обязана провалить, — в SERVICE_BREAKS и CLIENT_BREAKS. Под
поломкой повторяется только её случай. Поломки службы вложены в ОДНУ копию исходников и включаются переменной среды; копия
без включённой поломки обязана пройти те же случаи (контроль).

ТРИ ИСХОДА: 0 — всё прошло; 1 — случай не прошёл или поломка не поймана; 2 — случаи прошли, а копия службы с поломками не
собралась (нет dotnet): её поломки названы непроверенными.

⚖️ ГРАНИЦА: здесь судится, ЧТО кладётся в архив и находится ли оно; сколько лишнего ложится туда на настоящей памяти, эта
приёмка не говорит.
"""
from __future__ import annotations

import argparse
import importlib
import json
import re
import shlex
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402
import mezo_wall  # noqa: E402

w = importlib.import_module("bite-memory-write")      # запросы к службе, клиенты и чтение базы — одним устройством
kit = w.kit
OWNER, OTHER, SECTION = w.OWNER, w.OTHER, w.SECTION
NO_ADDRESS = "⟨без адреса⟩ "
LONG_AGO = "2026-01-05 08:00:00"

HEAD = "## Дела\n\n"
STAYS = "проверить ноябрьский отчёт и отправить его заказчику\n"
TASK = "- [ ] дозвониться до склада и забрать запасной ключ"
GONE = [TASK, "    звонить с утра, спросить смену приёмки", "запрет: до пятницы образцы не вскрывать",
        "право подписывать накладные дано 12.12"]
FULL = HEAD + "\n".join(GONE) + "\n" + STAYS
SHORT = HEAD + STAYS
FRESH = "заметка дня: поезд приходит на второй путь"      # родилась и исчезла между двумя пробуждениями
OTHERS = "## Порядок\n\nутром читать почту, вечером закрывать смену\n"      # раздел plan

# Прежняя служба: ключа lost не знает, подкоманды адреса — тоже
OLD_BODY = '''# -*- coding: utf-8 -*-
import json, os, subprocess, sys
real = json.loads(os.environ["MEMORY_REAL_SERVICE"])
if sys.argv[1] != "memory-write":
    sys.exit(subprocess.run([*real, *sys.argv[1:]]).returncode)
path = sys.argv[sys.argv.index("--request") + 1]
with open(path, encoding="utf-8") as f:
    request = json.load(f)
if request["cmd"] == "archive-address":
    sys.stderr.buffer.write("запрос не принят: подкоманда «archive-address» не из перечня".encode("utf-8"))
    sys.exit(64)
request.pop("lost", None)
with open(path, "w", encoding="utf-8") as f:
    json.dump(request, f, ensure_ascii=False)
done = subprocess.run([*real, *sys.argv[1:]], capture_output=True)
answer = json.loads(done.stdout)
del answer["lost"]
sys.stdout.buffer.write(json.dumps(answer, ensure_ascii=False).encode("utf-8"))
sys.exit(done.returncode)
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ: имя → (файл, образец, замена, случай) ════════════════════════════════════════════════
QUERIES = "ReadQueries.Memory.cs"
SERVICE_BREAKS = {
    "stranger-line-archived": (
        w.SAVE, "        if (gone is null) return;\n",
        "        if (gone is null || BiteBroken(\"stranger-line-archived\")) return;\n", "⑦"),
    "archive-failure-loses-text": (
        w.SAVE, "            conn.RollbackTo(\"memory_gone\");\n",
        "            if (BiteBroken(\"archive-failure-loses-text\")) conn.Rollback();\n"
        "            else conn.RollbackTo(\"memory_gone\");\n", "⑪"),
    "address-half-named": (
        w.ARCHIVE, "            if (wrong.Count > 0) throw",
        "            if (wrong.Count > 0 && BiteBroken(\"address-half-named\")) ids = ids.Take(ids.Count - wrong.Count).ToList();\n"
        "            else if (wrong.Count > 0) throw", "⑨"),
    "address-named-twice": (
        w.ARCHIVE, "                else if ((row[1] as string)?.StartsWith(NoAddress, StringComparison.Ordinal) is not true)\n",
        "                else if ((row[1] as string)?.StartsWith(NoAddress, StringComparison.Ordinal) is not true\n"
        "                         && !BiteBroken(\"address-named-twice\"))\n", "⑨"),
    "address-of-another-role": (
        w.ARCHIVE, "                else if (!string.Equals(row[0] as string, who.Role, StringComparison.Ordinal))\n",
        "                else if (!string.Equals(row[0] as string, who.Role, StringComparison.Ordinal)\n"
        "                         && !BiteBroken(\"address-of-another-role\"))\n", "⑨"),
    "address-not-journaled": (
        w.ARCHIVE, "            conn.Execute(InsertAudit, who.Actor, \"archive_address\",",
        "            if (!BiteBroken(\"address-not-journaled\")) conn.Execute(InsertAudit, who.Actor, \"archive_address\",", "⑨"),
    "gone-counted-as-moved": (
        QUERIES, "        [\"memory-archive-origins\"] = \"\"\"",
        "        [\"memory-archive-origins\"] = MemoryWriteBody.BiteBroken(\"gone-counted-as-moved\") ? \"\"\"\n"
        "            SELECT origin_saved_at FROM phoenix_archive\n"
        "             WHERE role = :role AND section = :section AND moved_at >= :since AND moved_at <= :until\n"
        "            \"\"\" : \"\"\"", "⑤"),
}
SAVER, READER, FINDER, SHARED = "save-phoenix.py", "read-phoenix.py", "find-phoenix.py", "mezo_memory.py"
CLIENT_BREAKS = {
    "gone-not-sent": (SAVER, "\"\\n\".join(gone)} if gone else None)", "\"\\n\".join(gone)} if False else None)", "①"),
    "only-first-three-kept": (SAVER, "\"body\": \"\\n\".join(gone)}", "\"body\": \"\\n\".join(gone[:3])}", "①"),
    "only-many-kept": (SAVER, "\"\\n\".join(gone)} if gone else None)", "\"\\n\".join(gone)} if len(gone) > 1 else None)", "③"),
    "wake-silent": (READER, "        if lost:\n", "        if False:\n", "③"),
    "rewritten-as-gone": (SAVER, "    *_, gone, classified = compare_lines(prev_body, body)\n",
                          "    _, gone, *_, classified = compare_lines(prev_body, body)\n", "④"),
    "other-sections-not-read": (SAVER, "        if name != section:\n", "        if False:\n", "④"),
    "archive-not-read": (SAVER, "    if has_archive:\n        for", "    if False:\n        for", "④"),
    "rules-and-fences-kept": (SAVER, "if not l.startswith(\"```\") and any(c.isalnum() for c in l) and", "if", "④"),
    "rewritten-heading-as-gone": (SAVER, " and heading_name(l) not in fresh}", "}", "⑭"),
    "any-heading-skipped": (SAVER, " and heading_name(l) not in fresh}", " and not heading_name(l)}", "⑭"),
    "restore-exempt": (SAVER, "\"\\n\".join(gone)} if gone else None)",
                       "\"\\n\".join(gone)} if gone and not args.restore else None)", "⑥"),
    "dry-run-as-done": (SAVER, "одним куском:\" if dry else\n", "одним куском:\" if False else\n", "⑧"),
    "old-service-silent": (SAVER, "    if not gone:\n        return []\n    tool", "    if not gone or not lost:\n        return []\n    tool", "⑩"),
    "old-service-as-unknown": (SHARED, "    if gone is None or \"lost\" not in answer:\n", "    if gone is None:\n", "⑩"),
    "archive-failure-silent": (SAVER, "    if not gone:\n        return []\n    tool",
                               "    if not gone or lost[\"state\"] == \"failed\":\n        return []\n    tool", "⑪"),
    "archive-not-mentioned": (FINDER, "    if found:\n        asked", "    if False:\n        asked", "⑫"),
    "empty-archive-silent": (READER, "            print(\"   архив пуст: из памяти роли ничего не унесено\")\n", "            pass\n", "⑬"),
    "wake-shows-oldest": (READER, "in reversed(pieces[-3:]):", "in pieces[:3]:", "⑮"),
    "wake-topics-oldest-first": (READER, "in reversed(pieces[-3:]):", "in pieces[-3:]:", "⑮"),
    "wake-shows-all-topics": (READER, "in reversed(pieces[-3:]):", "in reversed(pieces):", "⑮"),
    "wake-counts-pieces-as-chars": (READER, "знаков {sum(p[3] for p in pieces)}", "знаков {len(pieces)}", "⑮"),
    "wake-counts-all-as-lost": (READER, "кусков {len(lost)}, строк", "кусков {len(pieces)}, строк", "⑮"),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

CASE_NAMES = {
    "①": "незакрытое дело выпало при переписывании: все исчезнувшие строки в архиве одним куском, роли названы число, номер, "
         "первые три и команда; команда работает, пробуждение называет дело — до адреса и не после",
    "②": "двадцать мелких обрезок подряд: в архиве каждая строка",
    "③": "строка родилась и исчезла между двумя пробуждениями — она в архиве, и пробуждение говорит о ней",
    "④": "нового куска нет: перестановка строк, переписанная строка, строка уехала в другой раздел, исчезла черта или ограда, "
         "строка с тем же текстом уже лежит в архиве",
    "⑤": "перенос кусков рукой: куска без адреса не рождает ни он, ни следующее сохранение; взгляд роли после него в силе",
    "⑥": "--restore к прежней версии: исчезнувшее ложится в архив так же",
    "⑦": "служба сверяет строки: чужая строка — отказ, база та же; кусок без пометки и пустой — запрос не принят",
    "⑧": "холостой прогон: сказано, что легло бы, номера и команды нет, база та же",
    "⑨": "адрес: чужая рука, чужой кусок, несуществующий номер и повтор — отказ, и среди годных номеров не изменено ничего; "
         "два номера разом — оба, с записью в журнале",
    "⑩": "прежняя служба: раздел записан, о строках сказано, что в архив не легли; адрес не назван. Запрос прежней программы "
         "новая служба принимает",
    "⑪": "архив не пишется: раздел сохранён, причина названа; архива в базе нет — то же",
    "⑫": "поиск: слово нашлось в живой памяти — назван и архив с командой, коды прежние; в архиве его нет — строки нет",
    "⑬": "пробуждение без кусков: архив пуст — строка; архива в базе нет — строка",
    "⑭": "заголовок о текущем деле: начат тем же словом, хоть и непохож, — нового куска нет; исчез вовсе — он в архиве",
    "⑮": "пробуждение при пяти кусках: сколько всего кусков и знаков, три последние темы — от новой к старой, с разделом и часом; "
         "без адреса — только те, что его ждут; чужие куски не сочтены",
}


def pieces(db: Path) -> list:
    """Куски архива роли: (номер, раздел, тема, текст, знаков, час, рука, час прежнего текста)."""
    return kit.read_rows(db, "SELECT id, section, topic, body, body_chars, moved_at, moved_by, origin_saved_at "
                             "FROM phoenix_archive WHERE role=? ORDER BY id", OWNER)


def save(run, where: Path, db: Path, text: str, *extra, section: str = SECTION, kind: str = "real", **env):
    return kit.run_py(run.scripts(kind) / SAVER, ["--db", db, "--role", OWNER, "--section", section, "--body", text, *extra],
                      env=run.env(where, MEZO_ROLE=OWNER, **env), cwd=where)


def call(run, where: Path, db: Path, tool: str, *args, kind: str = "real", role: str = OWNER, **env):
    return kit.run_py(run.scripts(kind) / tool, ["--db", db, "--role", role, *args], env=run.env(where, **env), cwd=where)


def wake(run, where: Path, db: Path) -> str:
    """Блок об архиве из того, что роль читает при пробуждении."""
    out = call(run, where, db, READER, "--section", SECTION).out
    return out.partition("## §4⅝")[2].partition("\n" + "─" * 79)[0]


def aged(db: Path, *tables) -> None:
    """Состарить написанное: иначе два сохранения одной секунды неразличимы по часу."""
    w.write_all(db, [[f"UPDATE {t} SET {c}=?", [LONG_AGO]] for t, c in tables])


# ═══ СЛУЧАИ ═════════════════════════════════════════════════════════════════════════════════════════════════
def case_task(run) -> tuple:
    where, db = w.seat(run, "task", FULL)
    aged(db, ("phoenix", "saved_at"))
    r = save(run, where, db, SHORT)
    now = pieces(db)
    piece = now[0] if now else (0,) * 8
    before = wake(run, where, db)
    listed = call(run, where, db, "memory-archive.py", "--without-address").out
    command = re.search(r"python (\S+memory-archive\.py .*--to) \"карточка", r.out)
    named = kit.run_py(Path(shlex.split(command[1])[0]), [*shlex.split(command[1])[1:], "карточка  #12"],
                       env=run.env(where), cwd=where) if command else r
    topic = pieces(db)[0][2] if now else ""
    after = wake(run, where, db)
    return w.told([
        (f"код {r.code}, кусков {len(now)}", r.code == 0 and len(now) == 1),
        ("в куске все строки, дословно и по порядку", piece[3] == "\n".join(GONE) and piece[4] == len(piece[3])),
        (f"тема и часы: {piece[2]!r} {piece[5]} {piece[7]}",
         piece[2] == NO_ADDRESS + TASK and (piece[1], piece[6], piece[7]) == (SECTION, OWNER, LONG_AGO)
         and piece[5] == w.text_row(db)[1]),
        ("роли названы число, номер и первые три строки", f"строк: 4 — они в архиве, кусок #{piece[0]}" in r.out
         and all(f"      · {line.strip()}\n" in r.out for line in GONE[:3]) and "… и ещё 1" in r.out),
        ("пробуждение называет дело", TASK in before and "БЕЗ АДРЕСА: кусков 1, строк 4" in before),
        ("--without-address показывает текст целиком", all(line in listed for line in GONE) and f"#{piece[0]} · {SECTION}" in listed),
        (f"напечатанная команда назвала адрес: {topic!r}", named.code == 0 and topic == f"⟨адрес: карточка #12⟩ {TASK}"),
        ("после адреса пробуждение о нём молчит", "БЕЗ АДРЕСА" not in after and "адрес: карточка #12" in after),
    ], r, named)


def case_twenty(run) -> tuple:
    names = ("липа ольха ясень тополь каштан рябина калина орешник можжевельник черёмуха "
             "боярышник облепиха крушина бузина жимолость шиповник тёрн барбарис акация ива").split()
    lines = [f"{name}: {name * 2} — {i * 7919}" for i, name in enumerate(names)]
    where, db = w.seat(run, "twenty", HEAD + "\n".join(lines) + "\n" + STAYS)
    codes = [save(run, where, db, HEAD + "".join(f"{line}\n" for line in lines[i:]) + STAYS, "--allow-shrink").code
             for i in range(1, len(lines) + 1)]
    kept = [line for p in pieces(db) for line in p[3].splitlines()]
    return w.told([(f"коды {set(codes)}", set(codes) == {0}), (f"в архиве строк {len(kept)} из {len(lines)}", kept == lines)])


def case_between(run) -> tuple:
    where, db = w.seat(run, "between", SHORT)
    first = save(run, where, db, SHORT + FRESH + "\n")
    second = save(run, where, db, SHORT + "Всё.\n")      # прежний текст знак в знак вернуть без --restore нельзя
    said = wake(run, where, db)
    return w.told([(f"коды {first.code}, {second.code}; кусков {len(pieces(db))}",
                    first.code == second.code == 0 and [p[3] for p in pieces(db)] == [FRESH]),
                   ("о рождении строки не сказано ничего", "ИСЧЕЗЛО" not in first.out),
                   ("пробуждение говорит о ней", FRESH in said and "БЕЗ АДРЕСА: кусков 1, строк 1" in said)], first, second)


def case_nothing_new(run) -> tuple:
    decor = "────────────────\n```python title=\"проба\"\n"
    where, db = w.seat(run, "nothing", FULL + decor + "Холодно.\n")
    checks, seen = [], []

    def step(name: str, text: str, want: int, section: str = SECTION) -> None:
        # короткая строка с номером шага: прежний текст знак в знак вернуть без --restore нельзя
        r = save(run, where, db, f"{text}№ {len(seen)}\n", "--allow-shrink", section=section)
        seen.append(r)
        checks.append((f"{name}: код {r.code}, кусков {len(pieces(db))}",
                       r.code == 0 and len(pieces(db)) == want and ("ИСЧЕЗЛО" in r.out) == (name == "строка исчезла")))

    step("черта, ограда и короткая строка", FULL, 0)
    step("перестановка", HEAD + STAYS + "\n".join(reversed(GONE)) + "\n", 0)
    step("переписанная строка", FULL.replace("забрать запасной ключ", "забрать оба запасных ключа"), 0)
    step("возврат", FULL, 0)
    step("строка — в другой раздел", OTHERS + GONE[2] + "\n", 0, "plan")
    step("и ушла из своего", FULL.replace(GONE[2] + "\n", ""), 0)
    step("строка исчезла", FULL.replace(GONE[2] + "\n", "").replace(GONE[3] + "\n", ""), 1)
    step("вернулась", FULL.replace(GONE[2] + "\n", ""), 1)
    step("и исчезла снова", FULL.replace(GONE[2] + "\n", "").replace(GONE[3] + "\n", ""), 1)
    return w.told(checks, seen[-1])


def case_moved_by_hand(run) -> tuple:
    where, db = w.seat(run, "moved", FULL + "\n## Прошлое\n\nв октябре красили забор и чинили калитку\n")
    aged(db, ("phoenix", "saved_at"), ("phoenix_history", "saved_at"))
    first = save(run, where, db, SHORT + "\n## Прошлое\n\nв октябре красили забор и чинили калитку\n", "--allow-shrink")
    moved = call(run, where, db, "memory-archive.py", "--section", SECTION, "--move", "2", MEZO_ROLE=OWNER)
    # час переноса — позже часа взгляда: в одну секунду сличать читателю было бы нечего
    later = "2099-01-01 00:00:00"
    w.write_all(db, [["UPDATE phoenix SET saved_at=? WHERE section=?", [later, SECTION]],
                     ["UPDATE phoenix_history SET saved_at=? WHERE reason LIKE 'archive-move%'", [later]],
                     ["UPDATE phoenix_archive SET moved_at=? WHERE topic='Прошлое'", [later]]])
    seen = call(run, where, db, READER, "--section", SECTION).out
    body = w.text_row(db)[0]
    last = save(run, where, db, body + FRESH + "\n")
    topics = [p[2] for p in pieces(db)]
    return w.told([(f"коды {first.code}, {moved.code}, {last.code}", first.code == moved.code == last.code == 0),
                   (f"куски: {topics}", topics == [NO_ADDRESS + TASK, "Прошлое"]),
                   ("взгляд роли в силе", "[сохранено" in seen and "🔴 подтверждение" not in seen)], first, moved, last)


def case_restore(run) -> tuple:
    where, db = w.seat(run, "restore", SHORT)
    number = w.versions(db)[-1][0]
    save(run, where, db, SHORT + FRESH + "\n")
    r = kit.run_py(run.scripts("real") / SAVER, ["--db", db, "--role", OWNER, "--section", SECTION, "--restore", number],
                   env=run.env(where, MEZO_ROLE=OWNER), cwd=where)
    return w.told([(f"код {r.code}, раздел прежний", r.code == 0 and w.text_row(db)[0] == SHORT),
                   ("исчезнувшее в архиве", [p[3] for p in pieces(db)] == [FRESH] and "ИСЧЕЗЛО" in r.out)], r)


def case_stranger(run) -> tuple:
    _where, db = w.seat(run, "stranger", FULL)
    before, checks, seen = kit.fingerprint(db), [], []
    for name, code, lost in (("чужая строка", 1, {"topic": NO_ADDRESS + TASK, "body": TASK + "\nэтого роль не писала"}),
                             ("отступ не тот", 1, {"topic": NO_ADDRESS + TASK, "body": "  " + TASK}),
                             ("тема без пометки", 64, {"topic": TASK, "body": TASK}),
                             ("пустой кусок", 64, {"topic": NO_ADDRESS + TASK, "body": " \n"}),
                             ("не объект", 64, [TASK])):
        r = w.do(run, db, "save", body=SHORT, lost=lost)
        seen.append(r)
        checks.append((f"{name}: код {r.code}, база та же", r.code == code and kit.fingerprint(db) == before))
    checks.append(("чужая строка названа", "этого роль не писала" in seen[0].err and seen[0].err.startswith("память роли НЕ записана")))
    return w.told(checks, *seen)


def case_dry(run) -> tuple:
    where, db = w.seat(run, "dry", FULL)
    before = kit.fingerprint(db)
    r = save(run, where, db, SHORT, "--dry-run")
    return w.told([(f"код {r.code}, база та же", r.code == 0 and kit.fingerprint(db) == before),
                   ("сказано, что легло бы", "строк: 4 — запись положила бы их в архив" in r.out),
                   ("ни номера, ни команды", "--address" not in r.out and "кусок #" not in r.out)], r)


def case_address(run) -> tuple:
    where, db = w.seat(run, "address", FULL)
    w.write_all(db, [["INSERT INTO phoenix_archive (role, section, topic, body, body_chars, moved_by) VALUES (?, 'state', ?, 'x', 1, ?)",
                      [role, topic, role]] for role, topic in ((OTHER, NO_ADDRESS + "чужое"), (OWNER, NO_ADDRESS + "первое"),
                                                               (OWNER, NO_ADDRESS + "второе"), (OWNER, "Унесено рукой"))])
    before, checks, seen = kit.fingerprint(db), [], []

    def refuse(name: str, words: str, ids: list, actor: str = OWNER) -> None:
        r = w.do(run, db, "archive-address", ids=ids, address="карточка #1", actor=actor)
        seen.append(r)
        checks.append((f"{name}: код {r.code}, база та же", r.code == 1 and words in r.err and kit.fingerprint(db) == before))

    refuse("чужая рука", "только свою", [2], OTHER)
    refuse("чужой кусок", f"#1 — кусок роли {OTHER}", [2, 1])
    refuse("нет такого", "#99 — такого куска", [2, 3, 99])
    refuse("адреса не ждёт", "#4 — не из кусков без адреса", [2, 4])
    done = call(run, where, db, "memory-archive.py", "--actor", OWNER, "--address", "2", "3", "3", "--to", "сделано 12.12")
    topics = [p[2] for p in pieces(db)]
    before = kit.fingerprint(db)
    refuse("повторно", "#2 — не из кусков без адреса", [2])
    lone = call(run, where, db, "memory-archive.py", "--actor", OWNER, "--address", "2")
    checks += [
        (f"два номера разом: код {done.code}, {topics}", done.code == 0
         and topics == ["⟨адрес: сделано 12.12⟩ первое", "⟨адрес: сделано 12.12⟩ второе", "Унесено рукой"]),
        ("в журнале одна строка", kit.read_rows(db, "SELECT actor_role, target, diff_md FROM audit_log WHERE action='archive_address'")
         == [(OWNER, f"phoenix_archive.{OWNER}", "куски #2, #3 — адрес: сделано 12.12")]),
        (f"--address без --to: код {lone.code}", lone.code == 1 and "вместе" in lone.err)]
    return w.told(checks, *seen, done)


def case_old_service(run) -> tuple:
    where, db = w.seat(run, "old", FULL)
    (where / "body").write_text(OLD_BODY, encoding="utf-8")
    env = {"kind": "fake", "MEMORY_REAL_SERVICE": json.dumps(w.service_command(run))}
    r = save(run, where, db, SHORT, **env)
    named = call(run, where, db, "memory-archive.py", "--actor", OWNER, "--address", "1", "--to", "карточка #1", **env)
    kept = len(pieces(db))
    _where, other = w.seat(run, "old-program", FULL)
    plain = w.do(run, other, "save", body=SHORT)
    return w.told([(f"код {r.code}, раздел записан", r.code == 0 and w.text_row(db)[0] == SHORT and kept == 0),
                   ("сказано, что строки не легли и чем обновить", "строк: 4, и в архив они НЕ ЛЕГЛИ: служба контура старше" in r.out
                    and "update-tools.py" in r.out and "--history" in r.out),
                   (f"адрес: код {named.code}", named.code == 64 and "адрес куска архива НЕ назван" in named.err),
                   (f"запрос без ключа: код {plain.code}, кусков нет", plain.code == 0 and plain.data["lost"] is None
                    and not pieces(other))], r, named, plain)


def case_archive_fails(run) -> tuple:
    checks, seen = [], []
    for name, sql, words in (
            ("запись в архив не прошла", "CREATE TRIGGER bite_no BEFORE INSERT ON phoenix_archive BEGIN SELECT RAISE(ABORT, "
             "'полка занята'); END", "полка занята"), ("архива нет", "DROP TABLE phoenix_archive", "архива памяти в этой базе нет")):
        where, db = w.seat(run, "fails-" + str(len(seen)), FULL)
        w.write_all(db, [[sql, []]])
        r = save(run, where, db, SHORT)
        seen.append(r)
        checks += [(f"{name}: код {r.code}, раздел и записи сохранены", r.code == 0 and w.text_row(db)[0] == SHORT
                    and "".join(w.records(db)) == SHORT),
                   (f"{name}: сказано", f"в архив они НЕ ЛЕГЛИ: {words}" in r.out and "--address" not in r.out)]
    return w.told(checks, *seen)


def case_find(run) -> tuple:
    where, db = w.seat(run, "find", FULL + "ключ от сарая висит у входа\n")
    save(run, where, db, SHORT + "ключ от сарая висит у входа\n", "--allow-shrink")
    live = call(run, where, db, FINDER, "ключ")
    w.write_all(db, [["DELETE FROM phoenix_records", []]])
    text = call(run, where, db, FINDER, "ключ")
    absent = call(run, where, db, FINDER, "сарая")
    command = re.search(r"в архиве памяти ещё кусков с этими словами: 1 — python (.+)", live.out)
    shown = kit.run_py(Path(shlex.split(command[1])[0]), [*shlex.split(command[1])[1:], "--db", db], env=run.env(where),
                       cwd=where) if command else live
    return w.told([(f"коды {live.code}, {text.code}, {absent.code}", (live.code, text.code, absent.code) == (0, 3, 3)),
                   ("назван архив, и команда его показывает", bool(command) and TASK in shown.out),
                   ("и когда слово только в тексте раздела", "в архиве памяти ещё кусков с этими словами: 1" in text.out),
                   ("в архиве слова нет — строки нет", "в архиве памяти ещё" not in absent.out)], live, text)


def case_wake_without_pieces(run) -> tuple:
    where, db = w.seat(run, "wake", FULL)
    empty = wake(run, where, db)
    w.write_all(db, [["DROP TABLE phoenix_archive", []]])
    none = wake(run, where, db)
    w.write_all(db, [["DELETE FROM phoenix WHERE section=?", [SECTION]], [
        "INSERT INTO phoenix (role, section, body) VALUES (?, 'plan', ?)", [OWNER, OTHERS]]])
    newborn = wake(run, where, db)
    return w.told([(f"пуст: {empty.strip()[-60:]!r}", "архив пуст" in empty), (f"нет: {none.strip()[-60:]!r}", "в этой базе нет" in none),
                   ("раздела state ещё нет — блок печатается", "в этой базе нет" in newborn)])


def case_heading(run) -> tuple:
    first, second = "## Сейчас — жду ответа склада о ключах", "## Сейчас — крашу забор, рейка кончилась"
    where, db = w.seat(run, "heading", f"{first}\n\n{SHORT}")
    changed = save(run, where, db, f"{second}\n\n{SHORT}")
    between = pieces(db)
    dropped = save(run, where, db, SHORT)
    return w.told([(f"сменён: код {changed.code}, кусков {len(between)}", changed.code == 0 and not between and "ИСЧЕЗЛО" not in changed.out),
                   (f"исчез: код {dropped.code}, кусков {len(pieces(db))}",
                    dropped.code == 0 and [p[3] for p in pieces(db)] == [second])], changed, dropped)


def case_wake_with_many(run) -> tuple:
    where, db = w.seat(run, "many", FULL)
    rows = [(OWNER, "state", "Первая тема", "аб"), (OWNER, "plan", NO_ADDRESS + "вторая", "одна\nдве"), (OWNER, "state", "Третья тема", "вгд"),
            (OWNER, "plan", NO_ADDRESS + "четвёртая", "три"), (OWNER, "tails", "Пятая тема", "еёжз"), (OTHER, "state", NO_ADDRESS + "чужая", "чужое")]
    w.write_all(db, [["INSERT INTO phoenix_archive (role, section, topic, body, body_chars, moved_at, moved_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
                      [role, section, topic, body, len(body), f"2026-12-0{day} 10:00:00", role]]
                     for day, (role, section, topic, body) in enumerate(rows, 1)])
    said = wake(run, where, db)
    shown = re.findall(r"^ +#(\d+) · (.+)$", said.partition("последние темы:")[2], re.M)
    chars = sum(len(body) for role, _s, _t, body in rows if role == OWNER)
    return w.told([
        (f"кусков 5, знаков {chars}: {said.strip().splitlines()[1:2]}", f"кусков 5, знаков {chars};" in said),
        (f"три последние темы, новая первой: {shown}", shown == [
            (str(n), f"{rows[n - 1][1]} · 2026-12-0{n} 10:00 UTC · {rows[n - 1][2]}") for n in (5, 4, 3)]),
        ("без адреса — два куска, строк три", "БЕЗ АДРЕСА: кусков 2, строк 3 " in said)])


CASES = dict(zip(CASE_NAMES, (
    case_task, case_twenty, case_between, case_nothing_new, case_moved_by_hand, case_restore, case_stranger, case_dry, case_address,
    case_old_service, case_archive_fails, case_find, case_wake_without_pieces, case_heading,
    case_wake_with_many), strict=True))


# ═══ ПРОГОН И СУД ═══════════════════════════════════════════════════════════════════════════════════════════
def judge(run, case: str) -> tuple:
    try:
        return CASES[case](run)
    except Exception as e:  # noqa: BLE001 — сбой самого случая — его провал, а не трасса
        return False, f"сбой случая: {e.__class__.__name__}: {str(e)[:300]}"


def broken_run(stand, name: str, real_exe: Path, broken_exe: Path | None):
    if name in SERVICE_BREAKS:
        return w.Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
    file, sample, replacement, _case = CLIENT_BREAKS[name]
    text = (kit.SCRIPTS / file).read_bytes().decode("utf-8").replace("\r\n", "\n")
    return w.Run(stand, f"break-{name}", {file: text.replace(sample, replacement)}, real_exe)


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка: исчезнувшее из памяти роли находится")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES, help="только одна нарочная поломка")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: служба ({kit.SERVICE_DIR}) и программы {SAVER}, {READER}, {FINDER}, memory-archive.py")
    try:
        real_exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
        w.anchored(kit.SERVICE_DIR, {"вставка": (*w.SWITCH_HELPER, ""), **SERVICE_BREAKS})
        w.anchored(kit.SCRIPTS, CLIENT_BREAKS)
        stand = kit.Stand(mezo_stand.new("bite-memory-lost-"), real_exe, "")
        stand.build_bases()
        mezo_stand.seed_roles(stand.full_db, [OWNER, OTHER, w.THIRD])
    except (kit.Refused, mezo_wall.WallError) as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kit.plain(str(e))[:400]}. Это не «провал» и не «принята».")

    clean, failed = w.Run(stand, "clean", {}, real_exe), []
    for case in CASES:
        ok, detail = judge(clean, case)
        print(f"{'✅' if ok else '🔴'} {case} {CASE_NAMES[case]}\n   {kit.plain(detail)}")
        if not ok:
            failed.append(case)

    broken_exe, unbuilt = None, ""
    service_names = [n for n in names if n in SERVICE_BREAKS]
    if service_names:
        try:
            broken_exe = mezo_stand.build_broken_service(kit.SCRIPTS / kit.CLIENT, [w.SWITCH_HELPER, *(b[:3] for b in SERVICE_BREAKS.values())],
                                                         stand.root / "broken-service")
        except mezo_stand.BrokenServiceRefused as e:
            unbuilt = kit.plain(str(e))[:300]
    if broken_exe:
        control = w.Run(stand, "control", {}, broken_exe, exe_is_broken=True)
        off = [c for c in sorted({SERVICE_BREAKS[n][3] for n in service_names}) if not judge(control, c)[0]]
        print(f"\n   контроль: копия службы с поломками, ни одна не включена — {'провалила ' + ' '.join(off) if off else 'как чистая'}")
        failed += [f"контроль-{c}" for c in off]

    caught, skipped = 0, []
    for name in names:
        case = (SERVICE_BREAKS.get(name) or CLIENT_BREAKS.get(name))[3]
        if name in SERVICE_BREAKS and not broken_exe:
            skipped.append(name)
            continue
        ok, detail = judge(broken_run(stand, name, real_exe, broken_exe), case)
        caught += not ok
        print(f"{'🔴' if ok else '✅'} нарочная поломка «{name}»: случай {case} {'прошёл — поломка НЕ ПОЙМАНА' if ok else 'провален'}"
              f"\n   {kit.plain(detail)[:220]}")
    if skipped:
        mezo_stand.accepted_with_skips()
        print(f"⚪ НЕ ПРОВЕРЕНО: копия службы с поломками не собралась — {unbuilt}\n   поломки: {', '.join(skipped)}")
    good = not failed and caught == len(names) - len(skipped)
    print(f"\n{'🔴 НЕ ПРИНЯТА' if not good else '⚪ ПРИНЯТА НЕ ЦЕЛИКОМ' if skipped else '✅ ПРИНЯТА'} — ИТОГ: случаев пройдено "
          f"{len(CASES) - len([c for c in failed if c in CASES])} из {len(CASES)}" + (f", провалено {' '.join(failed)}" if failed else "")
          + f" · нарочных поломок поймано {caught} из {len(names)}")
    return mezo_stand.finish(1 if not good else 2 if skipped else 0)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
