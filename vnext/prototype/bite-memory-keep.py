#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-memory-keep.py — приёмка: запреты и обязательства роли не теряются молча, второй чат роли не затирает первого, а о
сохранении памяти напоминают, когда она отстала от работы.

    python vnext/prototype/bite-memory-keep.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-memory-keep.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Сохранение раздела (save-phoenix.py) показывает переписанный запрет парой «было → стало» и кладёт прежний текст
в архив; перенос кусков (memory-archive.py) оставляет запреты в разделе; служба отказывает второму чату той же роли, пока он не
назовёт версию, которую читал; backlog.py и write-message.py напоминают о сохранении. Зовутся сами программы и настоящая
служба; база, копии программ и среда случая — устройством bite-memory-write.py. Живой базы приёмка не касается.

Случаи — в CASE_NAMES, нарочные поломки и случай, который каждая обязана провалить, — в SERVICE_BREAKS и CLIENT_BREAKS. Под
поломкой повторяется только её случай. Поломки службы вложены в ОДНУ копию исходников и включаются переменной среды; копия
без включённой поломки обязана пройти те же случаи (контроль).

ТРИ ИСХОДА: 0 — всё прошло; 1 — случай не прошёл или поломка не поймана; 2 — случаи прошли, а копия службы с поломками не
собралась (нет dotnet): её поломки названы непроверенными.

⚖️ ГРАНИЦА: какие слова узнают запрет и сколько лишних строк они дают на настоящей памяти, эта приёмка не говорит — это замер.
"""
from __future__ import annotations

import argparse
import importlib
import json
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_memory  # noqa: E402
import mezo_stand  # noqa: E402
import mezo_wall  # noqa: E402

w = importlib.import_module("bite-memory-write")      # запросы к службе, клиенты и чтение базы — одним устройством
kit = w.kit
OWNER, OTHER, SECTION = w.OWNER, w.OTHER, w.SECTION
SAVER, MOVER, CARDS, NOTES, SHARED = "save-phoenix.py", "memory-archive.py", "backlog.py", "write-message.py", "mezo_memory.py"
CHAT, SECOND = "5f0c1d2e-0000-4000-8000-0000000000aa", "5f0c1d2e-0000-4000-8000-0000000000bb"      # два чата одной роли

HEAD = "## Дела\n\n"
STAYS = "проверить ноябрьский отчёт и отправить его заказчику\n"
BAN = "- образцы до пятницы нельзя вскрывать, даже если склад просит об этом по телефону, " + "и письмом тоже, " * 12 + "а в пятницу решим"
EXCEPT = "без разрешения начальника склада не отправлять ничего, кроме пустой тары"
PLAIN = "поезд с деталями приходит на второй путь в семь утра"
DUTY = "жду ответа склада о ключах до вторника"
FULL = HEAD + f"{BAN}\n{EXCEPT}\n{PLAIN}\n" + STAYS

# Прежняя служба: ключей kept, chat и other_chat не знает, о чате прошлой версии не отвечает
OLD_BODY = '''# -*- coding: utf-8 -*-
import json, os, subprocess, sys
real = json.loads(os.environ["MEMORY_REAL_SERVICE"])
path = sys.argv[sys.argv.index("--request") + 1]
with open(path, encoding="utf-8") as f:
    request = json.load(f)
for key in ("kept", "other_chat"):
    request.pop(key, None)
with open(path, "w", encoding="utf-8") as f:
    json.dump(request, f, ensure_ascii=False)
done = subprocess.run([*real, *sys.argv[1:]], capture_output=True)
sys.stderr.buffer.write(done.stderr)
if done.returncode == 0:
    answer = json.loads(done.stdout)
    answer.pop("last_chat", None)
    sys.stdout.buffer.write(json.dumps(answer, ensure_ascii=False).encode("utf-8"))
sys.exit(done.returncode)
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ: имя → (файл, образец, замена, случай) ════════════════════════════════════════════════
CHATS, QUERIES = "MemoryWriteBody.Chat.cs", "ReadQueries.Memory.cs"
SERVICE_BREAKS = {
    "kept-not-checked": (w.ARCHIVE, "StringComparison.Ordinal))) is { } stray)\n",
                         "StringComparison.Ordinal))) is { } stray\n                && !BiteBroken(\"kept-not-checked\"))\n", "⑦"),
    "kept-not-counted": (w.ARCHIVE, " - kept.Sum(line => PyText.Length(line));",
                         " - (BiteBroken(\"kept-not-counted\") ? 0 : kept.Sum(line => PyText.Length(line)));", "④"),
    "other-chat-passes": (CHATS, "        if (look is null || last.State != \"other\") return;\n",
                          "        if (look is null || last.State != \"other\" || BiteBroken(\"other-chat-passes\")) return;\n", "⑧"),
    "chat-not-remembered": (CHATS, "        if (chat is null || version is null ||",
                            "        if (BiteBroken(\"chat-not-remembered\") || chat is null || version is null ||", "⑧"),
    "state-mark-not-asked": (CHATS, "        if (chat is null && section == \"state\" &&",
                             "        if (chat is null && section == \"state\" && !BiteBroken(\"state-mark-not-asked\") &&", "⑩"),
    "unknown-as-other": (CHATS, "chat is null || mine is null ? \"unknown\"",
                         "(chat is null || mine is null) && !BiteBroken(\"unknown-as-other\") ? \"unknown\"", "⑩"),
    "foreign-events-counted": (QUERIES, "        [\"memory-work-since-save\"] = $\"\"\"",
                               "        [\"memory-work-since-save\"] = MemoryWriteBody.BiteBroken(\"foreign-events-counted\") ? $\"\"\"\n"
                               "            SELECT section, 9999, (SELECT count(*) FROM backlog_events WHERE at > p.saved_at)\n"
                               "              FROM phoenix p WHERE role = :role AND section = 'state'\n"
                               "            \"\"\" : $\"\"\"", "⑫"),
    "save-not-seen": (QUERIES, "SELECT ifnull({Confirmed}, saved_at) AS seen, section",
                      "SELECT {(MemoryWriteBody.BiteBroken(\"save-not-seen\") ? \"'2001-01-01 00:00:00'\" : $\"ifnull({Confirmed}, saved_at)\")} "
                      "AS seen, section", "⑫"),
}
CLIENT_BREAKS = {
    "pairs-not-found": (SAVER, "        marked = marked_changes(conn, role, args.section, prev_body or \"\", body)\n", "        marked = []\n", "①"),
    "pair-cut": (SAVER, "f\"   было:  {line.strip()}\"", "f\"   было:  {line.strip()[:100]}\"", "①"),
    "pair-not-archived": (SAVER, " | {l.strip() for l, _ in marked})", ")", "①"),
    "any-line-shown": (SHARED, "    return \"запрет\" if BAN.search(line) else", "    return \"запрет\" if line else", "①"),
    "label-not-read": (SHARED, "    if label:\n        return None", "    if False:\n        return None", "②"),
    "label-as-change": (SHARED, "    return LABEL.sub(r\"\\1\", line).strip()\n", "    return line.strip()\n", "②"),
    "other-section-not-read": (SAVER, "    kept.update(mezo_memory.bare(l) for text in others for l in text.splitlines())\n", "", "③"),
    "heading-as-duty": (SAVER, " == \"запрет\" or heading_name(l) not in renewed]", "]", "③"),
    "removed-line-as-ban": (SHARED, "    if \"⚰\" in line or \"~~\" in line:\n", "    if False:\n", "③"),
    "ban-leaves": (MOVER, "    layout, kept, gone, whole = keep_bans(conn, role, section, layout)\n",
                   "    kept, gone, whole = [], [], []\n", "④"),
    "ban-without-heading": (MOVER, "[line] if heading in (None, line) else [heading, line]", "[line]", "④"),
    "kept-not-named": (MOVER, "    say_kept(kept, gone, whole)\n", "", "④"),
    "repeat-stays": (MOVER, "        return similar and f\"", "        return None and f\"", "⑤"),
    "story-stays": (MOVER, "        if len(line.strip()) > BAN_KEEP_CHARS:\n", "        if False:\n", "⑤"),
    "bans-alone-moved": (MOVER, "        if stay and not any(", "        if False and not any(", "⑥"),
    "return-doubles": (MOVER, "if line not in stays), encoding", "), encoding", "⑥"),
    "return-doubles-heading": (MOVER, " or (below and HEADING_RE.match(line)))", ")", "⑥"),
    "return-silent": (MOVER, "    if stays:\n", "    if False:\n", "⑥"),
    "old-service-unnamed": (SHARED, " or (request.get(\"kept\") and \"Знаки не сошлись\" in err)", "", "⑦"),
    "service-not-asked": (SAVER, "        other_chat=read_again if unseen else None,\n", "        other_chat=None,\n", "⑧"),
    "number-not-enough": (SAVER, "    unseen = actor == role and args.expect_version is None and not args.restore\n",
                          "    unseen = actor == role and not args.restore\n", "⑧"),
    "return-refused": (SAVER, "    unseen = actor == role and args.expect_version is None and not args.restore\n",
                       "    unseen = actor == role and args.expect_version is None\n", "⑪"),
    "unknown-chat-silent": (SAVER, "    if chats:\n", "    if False:\n", "⑩"),
    "reminder-any-time": (SHARED, "    if seconds <= SAVE_HOURS * 3600 or not records or", "    if not records or", "⑫"),
    "reminder-every-record": (SHARED, " or not records or records % SAVE_EVERY:\n", " or records < SAVE_EVERY:\n", "⑫"),
    "card-does-not-remind": (CARDS, "    if code == 0 and a.actor and", "    if False and a.actor and", "⑫"),
    "missing-module-breaks-card": (CARDS, "        except ImportError as e:\n            print(f\"  (давно ли",
                                   "        except ZeroDivisionError as e:\n            print(f\"  (давно ли", "⑫"),
    "reminder-breaks-card": (SHARED, "    except (sqlite3.Error, mezo_read.NoService) as e:\n        print(f\"  (давно ли",
                             "    except ZeroDivisionError as e:\n        print(f\"  (давно ли", "⑫"),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

CASE_NAMES = {
    "①": "«нельзя» → «можно» и выпавшее «кроме»: роль видит обе строки целиком парой «было → стало», прежний текст в архиве одним "
         "куском; пропавшая — «такой строки нет»; та же правка в обычной строке — ни пары, ни куска",
    "②": "метки: [обязательство] в строке без слов-признаков — как запрет; [обычная] при «нельзя» — как обычная строка; "
         "поставить или снять метку — не правка",
    "③": "пары нет: строка дословно переехала в другой раздел, строки переставлены, снятое («⚰️», «~~») переписано, сменён "
         "заголовок «## Сейчас — жду …»",
    "④": "унесён кусок с запретом внутри: кусок в архиве целиком, запрет в разделе дословно, на его месте и под своим заголовком, "
         "роль меток не ставила; обязательство остаётся с меткой, без метки уходит и названо; запрет, убранный потом, показан",
    "⑤": "строки номерами (--move-lines): запрет остаётся; повтор похожего и запрет-рассказ уходят, и почему — сказано",
    "⑥": "в куске одни запреты — отказ, база та же; кусок достают обратно файлом — без строк, что остались в разделе, и они названы: "
         "вставлен под ними, раздел прежний, и ничто не стоит дважды",
    "⑦": "служба сверяет оставленное: строка не из обоих текстов, лишняя, не строка — отказ, база та же; прежняя служба — отказ "
         "словами «обнови», запрос прежней программы принят",
    "⑧": "второй чат роли: без номера версии — отказ (чей чат, час, команда), и команда читает раздел; с номером — запись; со "
         "старым номером — отказ; после своей записи и своего переноса вопроса нет",
    "⑨": "два чата сохраняют разом: записан ровно один, и текст в базе — его",
    "⑩": "чат неизвестен — запись проходит, и об этом строка; у раздела state чат прежних версий известен по отметке прочитанного",
    "⑪": "возврат версии другим чатом проходит; прежняя служба — запись и строка «не проверено»; прежняя программа — запись",
    "⑫": "напоминание: больше часа и пятая запись — одна строка с числами и командой, команда работает; одного условия мало, шестая "
         "запись молчит, холостой прогон молчит; сбой напоминания записи не отменяет",
}


def save(run, where: Path, db: Path, text: str, *extra, section: str = SECTION, kind: str = "real", chat: str | None = None, **env):
    if chat:
        env["CLAUDE_CODE_SESSION_ID"] = chat
    return kit.run_py(run.scripts(kind) / SAVER, ["--db", db, "--role", OWNER, "--section", section, "--body", text, *extra],
                      env=run.env(where, MEZO_ROLE=OWNER, **env), cwd=where)


def move(run, where: Path, db: Path, *args, section: str = SECTION, kind: str = "real", **env):
    return kit.run_py(run.scripts(kind) / MOVER, ["--db", db, "--role", OWNER, "--section", section, *args],
                      env=run.env(where, MEZO_ROLE=OWNER, **env), cwd=where)


def typed(run, where: Path, line: str):
    """Напечатанная программой команда «python …» — как её скопировала бы роль."""
    words = shlex.split(line)
    return kit.run_py(Path(words[0]), words[1:], env=run.env(where), cwd=where)


def pieces(db: Path) -> list:
    return kit.read_rows(db, "SELECT topic, body FROM phoenix_archive WHERE role=? ORDER BY id", OWNER)


def text_of(db: Path, section: str = SECTION) -> str:
    return kit.read_rows(db, "SELECT body FROM phoenix WHERE role=? AND section=?", OWNER, section)[0][0]


def version_of(db: Path, section: str = SECTION) -> int:
    return kit.read_rows(db, "SELECT MAX(id) FROM phoenix_history WHERE role=? AND section=?", OWNER, section)[0][0]


def pair(old: str, new: str = "— такой строки в новом тексте нет") -> str:
    return f"   было:  {old}\n   стало: {new}\n"


def old_service(run, where: Path) -> dict:
    (where / "body").write_text(OLD_BODY, encoding="utf-8")
    return {"kind": "fake", "MEMORY_REAL_SERVICE": json.dumps(w.service_command(run))}


# ═══ СЛУЧАИ ═════════════════════════════════════════════════════════════════════════════════════════════════
def case_changed(run) -> tuple:
    may, all_of_it = BAN.replace("нельзя", "можно"), EXCEPT.replace(", кроме пустой тары", "")
    where, db = w.seat(run, "changed", FULL)
    r = save(run, where, db, FULL.replace(BAN, may).replace(EXCEPT, all_of_it))
    kept = pieces(db)
    gone = save(run, where, db, FULL.replace(BAN, may).replace(EXCEPT + "\n", ""))
    _where, other = w.seat(run, "plain", FULL)
    plain = save(run, _where, other, FULL.replace("на второй путь", "на третий путь"))
    dry = save(run, _where, other, text_of(other).replace("нельзя", "можно"), "--dry-run")
    return w.told([
        (f"коды {r.code}, {gone.code}, {plain.code}, {dry.code}", r.code == gone.code == plain.code == dry.code == 0),
        ("обе пары целиком", pair(BAN, may) in r.out and pair(EXCEPT, all_of_it) in r.out and "дословно больше нет в памяти: 2" in r.out),
        (f"в архиве один кусок с прежним текстом: {len(kept)}", [body for _t, body in kept] == [f"{BAN}\n{EXCEPT}"]),
        ("номер куска и команда адреса", "кусок #1" in r.out and "--address 1" in r.out),
        ("пропавшая: пары нет — сказано", pair(all_of_it) in gone.out),
        ("в обычной строке — как прежде", "дословно больше нет" not in plain.out and not pieces(other)),
        ("холостой прогон показывает то же", pair(BAN, may) in dry.out and not pieces(other)),
    ], r, gone, plain, dry)


def case_labels(run) -> tuple:
    duty, usual = "- [обязательство] образцы держим закрытыми до пятницы", "- [обычная] в столовую нельзя пройти после семи"
    where, db = w.seat(run, "labels", HEAD + f"{duty}\n{usual}\n1. {EXCEPT}\n" + STAYS)
    r = save(run, where, db, HEAD + f"{duty.replace('до пятницы', 'до среды')}\n{usual.replace('семи', 'восьми')}\n1. {EXCEPT}\n" + STAYS)
    marked = text_of(db).replace(f"1. {EXCEPT}", f"1. [запрет] {EXCEPT}").replace("- [обязательство] ", "- ")
    relabelled = save(run, where, db, marked)
    return w.told([
        (f"коды {r.code}, {relabelled.code}", r.code == relabelled.code == 0),
        ("строка с меткой — парой", pair(duty, duty.replace("до пятницы", "до среды")) in r.out and "больше нет в памяти: 1" in r.out),
        ("[обычная] — молча", "столовую" not in r.out),
        ("метка поставлена и снята — не правка", "дословно больше нет" not in relabelled.out),
        (f"кусков {len(pieces(db))}", [body for _t, body in pieces(db)] == [duty])], r, relabelled)


def case_silent(run) -> tuple:
    removed = "⚰️ образцы нельзя выносить со склада\n~~ключ нельзя отдавать сменщику~~\n"
    where, db = w.seat(run, "silent", "## Сейчас — жду ответа склада\n\n" + FULL + removed)
    now = "## Сейчас — мою лестницу\n\n"
    turned = save(run, where, db, now + HEAD + removed + STAYS + f"{PLAIN}\n{EXCEPT}\n{BAN}\n")
    moved = save(run, where, db, f"## План\n\n  {BAN}\n", section="plan")
    left = save(run, where, db, now + HEAD + removed.replace("нельзя", "можно") + STAYS + f"{PLAIN}\n{EXCEPT}\n", "--allow-shrink")
    return w.told([(f"коды {turned.code}, {moved.code}, {left.code}", turned.code == moved.code == left.code == 0),
                   *((f"{name}: пары и куска нет", "дословно больше нет" not in r.out and "ИСЧЕЗЛО" not in r.out)
                     for name, r in (("перестановка и смена заголовка", turned), ("переезд", moved), ("ушла из своего, снятое переписано", left))),
                   ("архив пуст", not pieces(db))], turned, moved, left)


def case_move(run) -> tuple:
    promise = "- [обязательство] вернуть ключ сменщику в понедельник"
    past = f"## Прошлое\n\nв октябре мыли лестницу\n\n### Склад\n\nполки разобраны\n{BAN}\n{DUTY}\n{promise}\nвесы проверены\n\n"
    where, db = w.seat(run, "move", HEAD + STAYS + "\n" + past + "## Дальше\n\nпочинить забор\n")
    before = text_of(db)
    shown = move(run, where, db, "--preview").out
    number = re.search(r"^\s*(\d+)\..*Прошлое", shown, re.M)[1]
    inner = re.search(r"^\s*(\d+)\..*Склад", shown, re.M)[1]
    r = move(run, where, db, "--move", number, inner, CLAUDE_CODE_SESSION_ID=CHAT)
    after = text_of(db)
    stays = f"### Склад\n{BAN}\n{promise}\n"
    dropped = save(run, where, db, after.replace(BAN + "\n", ""), "--allow-shrink", chat=CHAT)
    return w.told([
        (f"код {r.code}", r.code == 0),
        ("раздел: запрет и обязательство с меткой на месте куска, под своим заголовком",
         after == HEAD + STAYS + "\n" + stays + "## Дальше\n\nпочинить забор\n"),
        ("в архиве — куски целиком", "".join(body for _t, body in pieces(db)[:2]) == past),
        ("знаки сошлись", len(after) + len(past) - len(stays) == len(before) and "− оставленное в обоих = прежнее тело" in r.out),
        ("оставленное напечатано целиком", f"       {BAN}\n" in r.out and f"       {promise}\n" in r.out),
        ("ушедшее обязательство названо", f"       {DUTY}\n         └ обязательство остаётся только с меткой" in r.out),
        ("чат переноса записан", kit.read_rows(db, "SELECT diff_md FROM audit_log WHERE action='memory_chat' ORDER BY id")[:1] == [(CHAT,)]),
        (f"убран потом: код {dropped.code}, показан и лежит без адреса",
         dropped.code == 0 and pair(BAN) in dropped.out and pieces(db)[-1][1] == BAN)], r, dropped)


def case_move_lines(run) -> tuple:
    story = "в сентябре решили, что забор чинить нельзя: " + "маляр болел, краска сохла, " * 26
    twin = EXCEPT.replace("пустой тары", "пустых ящиков")
    lines = ["## Дела", "", STAYS.strip(), "## Прошлое", "полки разобраны", BAN, twin, story, "весы проверены", "## Дальше", EXCEPT]
    where, db = w.seat(run, "lines", "\n".join(lines) + "\n")
    r = move(run, where, db, "--move-lines", "5-9", "--expect-version", version_of(db))
    return w.told([
        (f"код {r.code}", r.code == 0),
        ("остался один запрет, под прежним заголовком", text_of(db) == "\n".join(lines[:4] + [BAN] + lines[9:]) + "\n"),
        ("кусок в архиве целиком", [body for _t, body in pieces(db)] == ["\n".join(lines[4:9]) + "\n"]),
        ("повтор назван", f"{twin}\n         └ в памяти остаётся похожая: {EXCEPT[:60]}" in r.out),
        ("рассказ назван", "длиннее 600 знаков" in r.out)], r)


def case_only_bans(run) -> tuple:
    where, db = w.seat(run, "bans", HEAD + STAYS + f"## Запреты\n\n{BAN}\n\n## Склад\n\nполки разобраны\n{EXCEPT}\n")
    before, first = kit.fingerprint(db), text_of(db)
    refused = move(run, where, db, "--move", "2")
    same = kit.fingerprint(db) == before
    r = move(run, where, db, "--move", "3")
    out = where / "piece.md"
    back = kit.run_py(run.scripts("real") / MOVER, ["--db", db, "--role", OWNER, "--show", "1", "--out", out], env=run.env(where), cwd=where)
    text, piece = text_of(db), out.read_text(encoding="utf-8")
    number = text.split("\n").index(EXCEPT) + 1
    whole = text.replace(EXCEPT + "\n", EXCEPT + "\n" + piece)
    returned = save(run, where, db, whole)
    return w.told([(f"коды {refused.code}, {r.code}, {back.code}", (refused.code, r.code, back.code) == (1, 0, 0)),
                   ("одни запреты: отказ, база та же", same and "НЕ ПЕРЕНЕСЕНО НИЧЕГО: кроме запретов" in refused.err),
                   ("в файле нет оставшегося в разделе", piece == "\nполки разобраны\n"),
                   ("названы и заголовок, и запрет", f"      {number - 1}: ## Склад\n      {number}: {EXCEPT[:60]}" in back.out),
                   (f"возврат: код {returned.code}, каждая строка один раз", returned.code == 0 and text_of(db) == whole
                    and sorted(whole.split("\n")) == sorted(first.split("\n")))], refused, r, back, returned)


def case_service_keeps(run) -> tuple:
    text = HEAD + STAYS + f"## Склад\n{EXCEPT}\nполки разобраны\n"
    where, db = w.seat(run, "service", text)
    cut = text.index("## Склад")
    piece, kept = text[cut:], ["## Склад\n", EXCEPT + "\n"]
    rest = text[:cut] + "".join(kept)
    before, checks, seen = kit.fingerprint(db), [], []
    moved = [{"topic": "Склад", "body": piece}]
    same_length = [kept[0], text[:len(kept[1])]]        # знаки сходятся: выдаёт только то, что в куске этих слов нет
    for name, code, body, given in (("строка не из куска", 1, rest, [STAYS]), ("не из куска, длина та же", 1, rest, same_length),
                                    ("строка не из остатка", 1, text[:cut], kept),
                                    ("лишняя строка", 1, rest, kept + kept[:1]), ("не названа", 1, rest, None), ("не список", 64, rest, "x"),
                                    ("не строка", 64, rest, [1]), ("пустая", 64, rest, [""])):
        r = w.do(run, db, "archive-move", body=body, moved=moved, **({"kept": given} if given is not None else {}))
        seen.append(r)
        checks.append((f"{name}: код {r.code}, база та же", r.code == code and kit.fingerprint(db) == before))
    program = move(run, where, db, "--move", "2", **old_service(run, where))
    checks.append((f"прежняя служба: код {program.code}, база та же", program.code == 1 and kit.fingerprint(db) == before
                   and "Если служба старше этого инструмента" in program.err))
    plain = w.do(run, db, "archive-move", body=text[:cut], moved=moved)
    checks.append((f"прежняя программа: код {plain.code}", plain.code == 0 and text_of(db) == text[:cut]))
    return w.told(checks, *seen, program, plain)


def case_second_chat(run) -> tuple:
    checks, seen = [], []
    for section in (SECTION, "sources"):
        where, db = run.base(f"chat-{section}")
        mine = {"section": section, "chat": CHAT}
        first = save(run, where, db, FULL, **mine)
        again = save(run, where, db, FULL + "первый чат дописал\n", **mine)
        before = kit.fingerprint(db)
        refused = save(run, where, db, FULL + "второй чат дописал\n", section=section, chat=SECOND)
        same = kit.fingerprint(db) == before
        look = re.search(r": python (.+ --read --out) <файл>", refused.err)
        read = typed(run, where, f"{look[1]} {(where / 'text.md').as_posix()}") if look else refused
        number = version_of(db, section)
        passed = save(run, where, db, FULL + "первый чат дописал\nвторой тоже\n", "--expect-version", number, section=section, chat=SECOND)
        both = text_of(db, section).endswith("дописал\nвторой тоже\n")
        stale = save(run, where, db, FULL + "первый снова\n", "--expect-version", number, **mine)
        late = save(run, where, db, FULL + "первый снова\n", **mine)
        moved = move(run, where, db, "--move", "1", section=section, CLAUDE_CODE_SESSION_ID=SECOND) if section == SECTION else None
        own = save(run, where, db, HEAD + "третий текст второго чата\n", "--allow-shrink", section=section, chat=SECOND)
        seen += [first, again, refused, read, passed, stale, late, own]
        checks += [
            (f"{section}: свои записи {first.code}, {again.code}", first.code == again.code == 0 and "НЕ ПРОВЕРЕНО" not in again.out),
            (f"{section}: второй чат — код {refused.code}, база та же", refused.code == 1 and same),
            (f"{section}: названы чат, час и номер", CHAT in refused.err and f"--expect-version {number}" in refused.err
             and kit.read_rows(db, "SELECT saved_at FROM phoenix_history WHERE id=?", number)[0][0] in refused.err),
            (f"{section}: команда читает раздел", read.code == 0 and f"--expect-version {number}" in read.out),
            (f"{section}: с номером — код {passed.code}", passed.code == 0 and both),
            (f"{section}: со старым номером — код {stale.code}", stale.code == 1 and "менялся после версии" in stale.err),
            (f"{section}: и первому без номера — код {late.code}", late.code == 1 and SECOND in late.err),
            (f"{section}: после своей записи вопроса нет — код {own.code}", own.code == 0 and (moved is None or moved.code == 0)),
        ]
    return w.told(checks, *seen)


def case_two_at_once(run) -> tuple:
    checks = []
    for attempt, extra in enumerate(((), (), ("--expect-version", None))):
        where, db = w.seat(run, f"race-{attempt}", FULL)
        numbers = [str(version_of(db)) if word is None else word for word in extra]
        started = []
        for chat in (CHAT, SECOND):
            text = FULL + f"дописал чат {chat}\n"
            started.append((text, subprocess.Popen(
                [sys.executable, str(run.scripts("real") / SAVER), "--db", str(db), "--role", OWNER, "--section", SECTION, "--body", text, *numbers],
                env=run.env(where, MEZO_ROLE=OWNER, CLAUDE_CODE_SESSION_ID=chat), cwd=str(where),  # env: caller — среду собирает приёмка
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)))
        ended = [(text, p.communicate(timeout=120), p.returncode) for text, p in started]
        codes = [code for _t, _o, code in ended]
        checks.append((f"{'с номером' if extra else 'без номера'}: коды {codes}", sorted(codes) == [0, 1]
                       and [text for text, _o, code in ended if code == 0] == [text_of(db)]))
    return w.told(checks)


def case_unknown_chat(run) -> tuple:
    where, db = w.seat(run, "unknown", FULL)                    # записано службой без номера чата — как прежними выпусками
    old = save(run, where, db, FULL + "строка первая\n", chat=CHAT)
    nameless = save(run, where, db, FULL + "строка вторая\n")
    foreign = kit.run_py(run.scripts("real") / SAVER, ["--db", db, "--role", OWNER, "--section", SECTION, "--body", FULL + "чужая рука\n",
                                                      "--actor", OTHER], env=run.env(where, CLAUDE_CODE_SESSION_ID=CHAT), cwd=where)
    time.sleep(1.1)                         # отметку того же часа с двумя чатами служба честно не относит ни к одному
    after = save(run, where, db, FULL + "чужая рука\nсвоя\n", chat=SECOND)
    w.write_all(db, [["DELETE FROM audit_log WHERE action='memory_chat'", []]])      # версии, записанные до этого выпуска
    by_mark = save(run, where, db, FULL + "другой чат\n", chat=CHAT)
    said = "другой чат этой роли, НЕ ПРОВЕРЕНО: "
    return w.told([
        (f"коды {old.code}, {nameless.code}, {foreign.code}, {after.code}", old.code == nameless.code == foreign.code == after.code == 0),
        ("прежняя версия без чата", said + "номер её чата или этого не записан" in old.out),
        ("этот чат без номера", said + "номер её чата или этого не записан" in nameless.out),
        ("чужая рука", said + "её записала другая роль" in after.out and said not in foreign.out),
        (f"по отметке прочитанного: код {by_mark.code}", by_mark.code == 1 and SECOND in by_mark.err)], old, nameless, foreign, after, by_mark)


def case_passes(run) -> tuple:
    where, db = w.seat(run, "passes", FULL)
    number = version_of(db)
    save(run, where, db, FULL + "первый чат\n", chat=CHAT)
    returned = kit.run_py(run.scripts("real") / SAVER, ["--db", db, "--role", OWNER, "--section", SECTION, "--restore", number],
                          env=run.env(where, MEZO_ROLE=OWNER, CLAUDE_CODE_SESSION_ID=SECOND), cwd=where)
    program = w.do(run, db, "save", body=FULL + "прежняя программа\n", chat=CHAT, reader_script="read-messages.py",
                   db_option="", dbq="db-q.py")
    service = save(run, where, db, FULL + "прежняя служба\n", chat=SECOND, **old_service(run, where))
    return w.told([(f"возврат: код {returned.code}", returned.code == 0 and text_of(db) != FULL),
                   (f"прежняя программа: код {program.code}, служба отвечает «{program.data.get('last_chat')}»",
                    program.code == 0 and program.data["last_chat"]["state"] == "other"),
                   (f"прежняя служба: код {service.code}", service.code == 0 and "НЕ ПРОВЕРЕНО: служба контура старше" in service.out)],
                  returned, program, service)


def case_reminder(run) -> tuple:
    said = f"⏳ память роли {OWNER} (раздел state) сохранена "

    def work(where: Path, db: Path, n: int, *extra, tool: str = CARDS, kind: str = "real"):
        args = ("comment", card, "--actor", OWNER, "--body", f"шаг {n}") if tool == CARDS else ("--role", OWNER, "--body", f"записка {n}")
        return kit.run_py(run.scripts(kind) / tool, ["--db", db, *args, *extra], env=run.env(where, MEZO_ROLE=OWNER), cwd=where)

    def stand(tag: str, hours: str, events: int) -> tuple:
        """Память сохранена hours назад; с тех пор events записей роли и три записи чужой."""
        where, db = w.seat(run, tag, FULL)
        w.write_all(db, [["DELETE FROM backlog_events", []], ["DELETE FROM messages", []],
                         ["UPDATE phoenix SET saved_at=datetime('now', ?), confirmed_at=NULL", [hours]],
                         ["INSERT INTO backlog (id, role, title, done_when) VALUES (901, ?, 'дело', 'сделано')", [OWNER]],
                         *(["INSERT INTO backlog_events (backlog_id, at, actor_role, event_type) VALUES (901, datetime('now', ?), ?, 'comment')",
                            [f"-{i + 1} seconds", role]] for role, n in ((OWNER, events), (OTHER, 3)) for i in range(n))])
        return where, db

    card = "901"
    where, db = stand("fifth", "-3 hours", 4)
    dry = work(where, db, 0, "--dry-run")
    fifth = work(where, db, 5)
    time.sleep(1.1)         # записи одной секунды служба считает одной: без паузы шестая оказалась бы второй пятой
    sixth = work(where, db, 6)
    command = re.search(r"правок нет — отметь взгляд: python (.+)", fifth.out)
    done = typed(run, where, command[1]) if command else fifth
    w.write_all(db, [["INSERT INTO backlog_events (backlog_id, at, actor_role, event_type) VALUES (901, datetime('now', ?), ?, 'comment')",
                      [f"+{n} seconds", OWNER]] for n in (100, 101, 102)])      # с прежними шестью и следующей — десять
    quiet = work(where, db, 10)
    _where, fresh = stand("fresh", "-50 minutes", 4)
    young = work(_where, fresh, 5)
    _where, few = stand("few", "-9 hours", 3)
    fourth = work(_where, few, 4)
    _where, noted = stand("note", "-3 hours", 4)
    note = work(_where, noted, 5, tool=NOTES)
    _where, broken = stand("broken", "-3 hours", 4)
    w.write_all(broken, [["ALTER TABLE phoenix RENAME TO phoenix_away", []]])
    trouble = work(_where, broken, 5)
    module = run.scripts("real") / SHARED
    module.rename(module.with_suffix(".away"))
    alone = work(_where, fresh, 6)
    module.with_suffix(".away").rename(module)
    return w.told([
        (f"коды {[r.code for r in (dry, fifth, sixth, done, young, fourth, note, trouble)]}",
         all(r.code == 0 for r in (dry, fifth, sixth, done, young, fourth, note, trouble))),
        ("пятая запись: строка с числами", fifth.out.count(said) == 1 and said + "3 ч назад, с тех пор 5 записей" in fifth.out
         and "запись НЕ останавливает" in fifth.out and "--section state --file <файл>" in fifth.out),
        ("команда отмечает взгляд, и строки больше нет", "ВЗГЛЯД ОТМЕЧЕН" in done.out and quiet.code == 0 and said not in quiet.out),
        ("шестая молчит", said not in sixth.out), ("холостой прогон молчит", said not in dry.out),
        ("меньше часа — молчит", said not in young.out), ("четвёртая запись — молчит", said not in fourth.out),
        ("записка напоминает той же строкой, одной", note.out.count("⏳") == 1 and said + "3 ч назад, с тех пор 5 записей" in note.out),
        (f"модуля рядом нет: код {alone.code}, сказано", alone.code == 0 and "узнать не удалось: No module" in alone.out),
        ("сбой назван, запись цела", "узнать не удалось" in trouble.out
         and kit.read_rows(broken, "SELECT count(*) FROM backlog_events WHERE actor_role=?", OWNER)[0][0] == 5),
    ], fifth, sixth, done, young, fourth, note, alone, trouble)


CASES = dict(zip(CASE_NAMES, (
    case_changed, case_labels, case_silent, case_move, case_move_lines, case_only_bans, case_service_keeps, case_second_chat,
    case_two_at_once, case_unknown_chat, case_passes, case_reminder), strict=True))


# ═══ ПРОГОН И СУД ═══════════════════════════════════════════════════════════════════════════════════════════
def judge(run, case: str) -> tuple:
    try:
        return CASES[case](run)
    except Exception as e:  # noqa: BLE001 — сбой самого случая — его провал, а не трасса
        return False, f"сбой случая: {e.__class__.__name__}: {str(e)[:300]}"


def broken_text(name: str) -> tuple:
    """(файл, программа с поломкой); образец обязан встретиться ровно один раз — иначе ломать нечего."""
    file, sample, replacement, _case = CLIENT_BREAKS[name]
    text = (kit.SCRIPTS / file if (kit.SCRIPTS / file).exists() else HERE / file).read_bytes().decode("utf-8").replace("\r\n", "\n")
    if text.count(sample) != 1:
        raise kit.Refused(f"поломку «{name}» вложить некуда: образец встретился в {file} {text.count(sample)} раз — {sample.strip()[:90]!r}")
    return file, text.replace(sample, replacement)


def broken_run(stand, name: str, real_exe: Path, broken_exe: Path | None):
    if name in SERVICE_BREAKS:
        return w.Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
    run = w.Run(stand, f"break-{name}", {}, real_exe)
    file, text = broken_text(name)
    for kind in ("real", "fake"):
        (run.scripts(kind) / file).write_text(text, encoding="utf-8", newline="\n")
    return run


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка: запреты роли, второй чат и напоминание о сохранении памяти")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES, help="только одна нарочная поломка")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: служба ({kit.SERVICE_DIR}) и программы {SAVER}, {MOVER}, {CARDS}, {NOTES}")
    try:
        real_exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
        w.anchored(kit.SERVICE_DIR, {"вставка": (*w.SWITCH_HELPER, ""), **SERVICE_BREAKS})
        for name in CLIENT_BREAKS:
            broken_text(name)
        stand = kit.Stand(mezo_stand.new("bite-memory-keep-"), real_exe, "")
        stand.build_bases()
        mezo_stand.seed_roles(stand.full_db, [OWNER, OTHER, w.THIRD])
    except (kit.Refused, mezo_wall.WallError) as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kit.plain(str(e))[:400]}. Это не «провал» и не «принята».")

    clean, failed = w.Run(stand, "clean", {}, real_exe), []
    for case in CASES:
        ok, detail = judge(clean, case)
        print(f"{'✅' if ok else '🔴'} {case} {CASE_NAMES[case]}\n   {kit.plain(detail)}", flush=True)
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
        off = []
        for case in sorted({SERVICE_BREAKS[n][3] for n in service_names}):
            ok, detail = judge(control, case)
            if not ok:
                off.append(case)
                print(f"\n🔴 контроль, случай {case}: {kit.plain(detail)}")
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
              f"\n   {kit.plain(detail)[:220]}", flush=True)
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
