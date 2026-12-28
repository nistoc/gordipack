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

⚖️ ГРАНИЦА: сколько лишних строк слова запрета дают на настоящей памяти, эта приёмка не говорит — это замер.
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
HELD, USUAL = "- [запрет] весы стоят у входа до пятницы", "- [обычная] в столовую нельзя пройти после семи"
# Каждое слово, по которому запрет и обязательство узнаются без метки: строка и правка в ней — слово запрета цело, сменено другое
WORDS = (("нельзя курить у бочек с краской", "краской", "лаком"), ("красную папку запрещено выносить из кабинета", "кабинета", "архива"),
         ("не удалять письма заказчика за октябрь", "октябрь", "ноябрь"), ("не отправлять посылки по субботам", "субботам", "средам"),
         ("не трогать настройку весов до осмотра", "осмотра", "ремонта"), ("не стирать надпись на доске", "доске", "двери"),
         ("не пушить ветку с отчётом", "отчётом", "сметой"), ("счёт за свет оплачивать только по слову бухгалтера", "свет", "воду"),
         ("без слова не заходить в котельную", "котельную", "прачечную"),
         ("без слова владельца не вскрывать конверты", "конверты", "коробки"),
         ("без его разрешения не менять замок на воротах", "воротах", "калитке"), ("обещал принести лестницу к обеду", "обеду", "ужину"),
         ("смена должна сдать ведомость до десяти", "десяти", "девяти"), ("жду ключи от подвала", "подвала", "чердака"),
         ("Нельзя оставлять окно открытым на ночь", "ночь", "выходные"), ("НЕ УДАЛЯТЬ опись ящиков", "ящиков", "полок"),
         ("без слова прощания он не ушёл со двора", "двора", "склада"))
ALLOWED = "ходить по двору не запрещено никому, и сторожу тоже"
NOT_SOUGHT = "— похожую строку не искали, правок слишком много: посмотри, что с ней стало"

# Прежняя служба: ключей kept, chat и other_chat не знает, о чате прошлой версии не отвечает; запроса memory-work-since-save
# не знает тоже — вопрос о нём уходит настоящей под именем, которого нет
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
if done.returncode == 0 and sys.argv[1] == "memory-write":
    answer = json.loads(done.stdout)
    answer.pop("last_chat", None)
    sys.stdout.buffer.write(json.dumps(answer, ensure_ascii=False).encode("utf-8"))
else:
    sys.stdout.buffer.write(done.stdout)
sys.exit(done.returncode)
'''
OLD_READ = '''import json, os, subprocess, sys
real = subprocess.Popen([json.loads(os.environ["MEMORY_REAL_SERVICE"])[0], "read"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
for line in sys.stdin.buffer:
    real.stdin.write(line.replace(b'"memory-work-since-save"', b'"memory-work-of-tomorrow"'))
    real.stdin.flush()
    sys.stdout.buffer.write(real.stdout.readline())
    sys.stdout.buffer.flush()
real.stdin.close()
real.wait()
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
    "foreign-notes-counted": (QUERIES, "FROM messages WHERE writer_role = :role AND timestamp > s.seen",
                              "FROM messages WHERE {(MemoryWriteBody.BiteBroken(\"foreign-notes-counted\") ? \" \" : \"writer_role = :role AND \")}"
                              "timestamp > s.seen", "⑫"),
    "last-chat-unnamed": (CHATS, "[\"chat\"] = Chat,", "[\"chat\"] = BiteBroken(\"last-chat-unnamed\") ? null : Chat,", "⑪"),
    "move-as-reading": (CHATS, "conn.Execute(InsertAudit, who.Actor, action, ",
                        "conn.Execute(InsertAudit, who.Actor, BiteBroken(\"move-as-reading\") ? BySave : action, ", "⑧"),
    "own-save-not-enough": (CHATS, "written?[1] is not ByMove)", "(written?[1] is not ByMove && !BiteBroken(\"own-save-not-enough\")))", "⑧"),
    "other-move-passes": (CHATS, "if (state != \"same\" || ",
                          "if ((state != \"same\" && !(BiteBroken(\"other-move-passes\") && written?[1] is ByMove)) || ", "⑧"),
    "old-number-named": (CHATS, "--expect-version {last.Latest}: ",
                         "--expect-version {(BiteBroken(\"old-number-named\") ? last.Version : last.Latest)}: ", "⑧"),
    "last-move-blamed": (CHATS, "версия {last.Version} \"",
                         "версия {(BiteBroken(\"last-move-blamed\") ? last.Latest : last.Version)} \"", "⑧"),
    "return-not-reading": (w.SAVE, "RememberChat(conn, p, who, version, a.Chat.Chat, BySave);",
                           "RememberChat(conn, p, who, version, a.Reason.StartsWith(\"restore\") && BiteBroken(\"return-not-reading\") "
                           "? null : a.Chat.Chat, BySave);", "⑪"),
    "look-asks-chat": (w.SAVE, "нет — смотреть нечего\");\n",
                       "нет — смотреть нечего\");\n            if (BiteBroken(\"look-asks-chat\"))\n"
                       "                OnlySeenChat(io, who, a.Section, ChatOfLast(conn, who, a.Section, a.Chat.Chat), \"\", lost);\n", "⑧"),
}
ONE_LABEL = ("    if label:\n        return None if label[2].lower() == \"обычная\" else label[2].lower()\n",
             "    if label:\n        return \"обязательство\" if label[2].lower() == \"обязательство\" else None\n")
CLIENT_BREAKS = {
    "pairs-not-found": (SAVER, "        marked = marked_changes(conn, role, args.section, prev_body or \"\", body)\n", "        marked = []\n", "①"),
    "pair-cut": (SAVER, "f\"   было:  {line.strip()}\"", "f\"   было:  {line.strip()[:100]}\"", "①"),
    "pair-not-archived": (SAVER, " | {l.strip() for l, _ in marked})", ")", "①"),
    "any-line-shown": (SHARED, "    return \"запрет\" if BAN.search(line) else", "    return \"запрет\" if line else", "①"),
    "pairs-of-few": (SAVER, "    if len(changed) * len(fresh) > CLASSIFY_PAIR_CEILING:", "    if len(changed) * len(fresh) > 4:", "①"),
    "pairs-of-hundreds": (SAVER, "> CLASSIFY_PAIR_CEILING:      # переписан", "> CLASSIFY_PAIR_CEILING // 10:      # переписан", "①"),
    "not-sought-as-gone": (SAVER, "return [(l, NOT_SOUGHT) for l in changed]", "return [(l, None) for l in changed]", "①"),
    "word-forbidden": (SHARED, "|(?<!не )запрещ(?:ено|ён|ена|ены|аю)", "", "①"),
    "word-delete": (SHARED, "удаля|", "", "①"),
    "word-only-by-word": (SHARED, "|только по (?:[а-яё]+ ){0,2}(?:слову|разрешению)", "", "①"),
    "word-without-word": (SHARED, "|без (?:[а-яё]+ ){0,2}(?:слова|разрешения) (?:[а-яё]+ ){0,2}не", "", "①"),
    "word-without-owner": (SHARED, "(?:слова|разрешения) (?:[а-яё]+ ){0,2}не", "(?:слова|разрешения) не", "①"),
    "word-without-two-between": (SHARED, "(?:слова|разрешения) (?:[а-яё]+ ){0,2}не)", "(?:слова|разрешения) (?:[а-яё]+ )?не)", "①"),
    "word-ban-capital": (SHARED, "(?:[а-яё]+ ){0,2}не)(?![а-яё])\", re.I)", "(?:[а-яё]+ ){0,2}не)(?![а-яё])\")", "①"),
    "word-promised": (SHARED, "обеща(?:л|ла|ли|ю|ем)|", "", "①"),
    "word-must": (SHARED, "должна|", "", "①"),
    "label-only-in-list": (SHARED, "\\d+[.)])\\s+)?)\\[(запрет", "\\d+[.)])\\s+))\\[(запрет", "②"),
    "ban-label-not-shown": (SHARED, *ONE_LABEL, "②"),
    "ban-label-not-kept": (SHARED, *ONE_LABEL, "④"),
    "usual-label-dropped": (MOVER, "            mark = mezo_memory.mark_of(line)\n",
                            "            mark = mezo_memory.mark_of(line) or mezo_memory.mark_of(mezo_memory.bare(line))\n", "④"),
    "first-heading-taken": (MOVER, "                heading = line\n", "                heading = heading or line\n", "⑤"),
    "long-label-leaves": (MOVER, "        if mezo_memory.LABEL.match(line):\n",
                          "        if mezo_memory.LABEL.match(line) and len(line.strip()) <= BAN_KEEP_CHARS:\n", "⑤"),
    "similar-label-leaves": (MOVER, "        if mezo_memory.LABEL.match(line):\n",
                             "        if mezo_memory.LABEL.match(line) and not mezo_memory.similar_line(line.strip(), marked, SIMILAR):\n", "⑤"),
    "other-section-not-asked": (MOVER, "    left += [line for _role, name, *_, text in conn.named(\"memory-sections\", role=role, texts=True) "
                                       "if name != section\n             for line in text.splitlines()]\n", "", "⑤"),
    "limit-halved": (MOVER, "        if len(line.strip()) > BAN_KEEP_CHARS:\n", "        if len(line.strip()) > BAN_KEEP_CHARS // 2:\n", "⑤"),
    "limit-one-off": (MOVER, "        if len(line.strip()) > BAN_KEEP_CHARS:\n", "        if len(line.strip()) >= BAN_KEEP_CHARS:\n", "⑤"),
    "piece-on-screen-cut": (MOVER, "sys.stdout.buffer.write(body.encode(\"utf-8\"))",
                            "sys.stdout.buffer.write(\"\".join(l for l in body.splitlines(keepends=True) if l.rstrip(\"\\n\") not in "
                            "still_standing(conn, role, section, body)).encode(\"utf-8\"))", "⑥"),
    "reminder-hour-later": (SHARED, "SAVE_HOURS = 1\n", "SAVE_HOURS = 2\n", "⑫"),
    "reminder-only-once": (SHARED, " or records % SAVE_EVERY:", " or records != SAVE_EVERY:", "⑫"),
    "add-does-not-remind": (CARDS, "    hand = a.actor or getattr(a, \"role\", None) ", "    hand = a.actor ", "⑫"),
    "owner-reminded-for-hand": (CARDS, "    hand = a.actor or getattr(a, \"role\", None) ", "    hand = getattr(a, \"role\", None) or a.actor ", "⑫"),
    "label-not-read": (SHARED, "    if label:\n        return None", "    if False:\n        return None", "②"),
    "label-as-change": (SHARED, "    return LABEL.sub(r\"\\1\", line).strip()\n", "    return line.strip()\n", "②"),
    "other-section-not-read": (SAVER, "    kept.update(mezo_memory.bare(l) for text in others for l in text.splitlines())\n", "", "③"),
    "heading-as-duty": (SAVER, " == \"запрет\" or heading_name(l) not in renewed]", "]", "③"),
    "removed-line-as-ban": (SHARED, "    if \"⚰\" in line or \"~~\" in line:\n", "    if False:\n", "③"),
    "ban-leaves": (MOVER, "    layout, kept, gone, whole = keep_bans(conn, role, section, layout)\n",
                   "    kept, gone, whole = [], [], []\n", "④"),
    "ban-without-heading": (MOVER, "[line] if heading in (None, line) else [heading, line]", "[line]", "④"),
    "ban-without-ruled-heading": (MOVER, "            heads = is_heading(line)\n",
                                  "            heads = HEADING_RE.match(line.rstrip(\"\\n\"))\n", "④"),
    "return-doubles-ruled-heading": (MOVER, "(below and is_heading(line))", "(below and HEADING_RE.match(line))", "④"),
    "bare-rule-as-heading": (MOVER, " and not RULE_LINE_RE.match(line))\n", ")\n", "④"),
    "same-line-doubled": (MOVER, "            if not mark or mezo_memory.bare(line) in here:\n", "            if not mark:\n", "④"),
    "kept-not-named": (MOVER, "    say_kept(kept, gone, whole)\n", "", "④"),
    "repeat-stays": (MOVER, "        return similar and f\"", "        return None and f\"", "⑤"),
    "story-stays": (MOVER, "        if len(line.strip()) > BAN_KEEP_CHARS:\n", "        if False:\n", "⑤"),
    "bans-alone-moved": (MOVER, "        if stay and not any(", "        if False and not any(", "⑥"),
    "return-doubles": (MOVER, "if line not in stays), encoding", "), encoding", "⑥"),
    "return-doubles-heading": (MOVER, " or (below and is_heading(line)))", ")", "⑥"),
    "return-knows-one-ban": (MOVER, "            found[line] = n\n",
                             "            found = {**found, line: n} if is_heading(line) else {line: n}\n", "⑥"),
    "return-silent": (MOVER, "    if stays:\n", "    if False:\n", "⑥"),
    "old-service-unnamed": (SHARED, " or (request.get(\"kept\") and \"Знаки не сошлись\" in err)", "", "⑦"),
    "service-not-asked": (SAVER, "        other_chat=read_again if unseen else None,\n", "        other_chat=None,\n", "⑧"),
    "number-not-enough": (SAVER, "    unseen = actor == role and args.expect_version is None and not args.restore\n",
                          "    unseen = actor == role and not args.restore\n", "⑧"),
    "note-hides-chat": (NOTES, "            capture_output=True, text=True, encoding=\"utf-8\")\n",
                        "            capture_output=True, text=True, encoding=\"utf-8\",\n"
                        "            env={k: v for k, v in os.environ.items() if k != \"CLAUDE_CODE_SESSION_ID\"})\n", "⑧"),
    "first-save-doubted": (SAVER, " if unseen and prev_body is not None else None\n", " if unseen else None\n", "⑧"),
    "return-refused": (SAVER, "    unseen = actor == role and args.expect_version is None and not args.restore\n",
                       "    unseen = actor == role and args.expect_version is None\n", "⑪"),
    "unknown-chat-silent": (SAVER, "    if chats:\n", "    if False:\n", "⑩"),
    "no-versions-silent": (SAVER, ", \"none\": \"версий раздела в этой базе нет\"", "", "⑩"),
    "reminder-any-time": (SHARED, "    if seconds <= SAVE_HOURS * 3600 or not records or", "    if not records or", "⑫"),
    "reminder-every-record": (SHARED, " or not records or records % SAVE_EVERY:\n", " or records < SAVE_EVERY:\n", "⑫"),
    "card-does-not-remind": (CARDS, "    if code == 0 and hand and", "    if False and hand and", "⑫"),
    "turn-does-not-remind": (CARDS, "    if code == 0 and hand and not getattr(a, \"dry_run\", False):\n",
                             "    if code == 0 and hand and not getattr(a, \"dry_run\", False) and getattr(a, \"turn\", None) is None:\n", "⑫"),
    "missing-module-breaks-card": (CARDS, "        except ImportError as e:\n            print(f\"  (давно ли",
                                   "        except ZeroDivisionError as e:\n            print(f\"  (давно ли", "⑫"),
    "old-service-breaks-card": (SHARED, "    except (sqlite3.Error, mezo_read.NoService) as e:\n        print(f\"  (давно ли",
                                "    except sqlite3.Error as e:\n        print(f\"  (давно ли", "⑫"),
    "reminder-breaks-card": (SHARED, "    except (sqlite3.Error, mezo_read.NoService) as e:\n        print(f\"  (давно ли",
                             "    except ZeroDivisionError as e:\n        print(f\"  (давно ли", "⑫"),
}
BREAK_NAMES = list(SERVICE_BREAKS) + list(CLIENT_BREAKS)

CASE_NAMES = {
    "①": "«нельзя» → «можно» и выпавшее «кроме»: роль видит обе строки целиком парой «было → стало», прежний текст в архиве одним "
         "куском; пропавшая — «такой строки нет»; та же правка в обычной строке — ни пары, ни куска; каждое слово, по которому запрет "
         "узнаётся без метки, даёт свою пару — и с большой буквы; 4900 сравнений — пары есть, больше 5000 — сказано, что похожую не искали",
    "②": "метки: [запрет] и [обязательство] в строке без слов-признаков — как запрет, и в самом начале строки, без «- »; [обычная] при "
         "«нельзя» — как обычная строка; поставить или снять метку — не правка",
    "③": "пары нет: строка дословно переехала в другой раздел, строки переставлены, снятое («⚰️», «~~») переписано, сменён "
         "заголовок «## Сейчас — жду …»",
    "④": "унесён кусок с запретом внутри: кусок в архиве целиком, запрет в разделе дословно, на его месте и под своим заголовком, "
         "роль меток не ставила; [запрет] и [обязательство] остаются, обязательство без метки уходит и названо, [обычная] уходит молча; "
         "дословный повтор не двоится; запрет, убранный потом, показан; заголовок — и черта с текстом, а чистая черта — нет",
    "⑤": "строки номерами (--move-lines): запрет остаётся под ближайшим заголовком; повтор похожего — и из другого раздела — и запрет "
         "длиннее 600 знаков уходят, и почему — сказано; строка с меткой остаётся и длинная, и при похожей",
    "⑥": "в куске одни запреты — отказ, база та же; кусок достают обратно файлом — без строк, что остались в разделе, и они названы: "
         "запретов три под двумя заголовками; кусок вставлен под ними, и ничто не стоит дважды; на экран он печатается дословно",
    "⑦": "служба сверяет оставленное: строка не из обоих текстов, лишняя, не строка — отказ, база та же; прежняя служба — отказ "
         "словами «обнови», запрос прежней программы принят",
    "⑧": "второй чат роли: без номера версии — отказ (чей чат, час, команда), и команда читает раздел; с номером — запись; со "
         "старым номером — отказ; после своей записи, своего переноса и при отметке взгляда вопроса нет; перенёс кусок, раздела не "
         "прочитав, — отказ остаётся, перенос другого чата — чужая правка; память вместе с запиской — записка записана, раздел прежний",
    "⑨": "два чата сохраняют разом: записан ровно один, и текст в базе — его",
    "⑩": "чат неизвестен или версий в базе нет — запись проходит, и об этом строка; у раздела state чат прежних версий известен по "
         "отметке прочитанного",
    "⑪": "возврат версии другим чатом проходит, и дальше он пишет без номера; прежняя служба — запись и строка «не проверено»; прежняя программа — запись, а в ответе "
         "службы — чат и номер прошлой версии",
    "⑫": "напоминание: больше часа и пятая, десятая, пятнадцатая запись — одна строка с числами и командой, команда работает; звучит "
         "после любой записи карточки, и с передачей хода, у add без --actor — роли из --role; чужие записи не в счёт; одного условия мало, шестая запись "
         "молчит, холостой прогон молчит; сбой напоминания записи не отменяет, прежняя служба — тоже",
}


def save(run, where: Path, db: Path, text: str | None, *extra, section: str = SECTION, kind: str = "real", chat: str | None = None, **env):
    """text=None — вызов без текста: --confirm, --restore."""
    if chat:
        env["CLAUDE_CODE_SESSION_ID"] = chat
    body = [] if text is None else ["--body", text]
    return kit.run_py(run.scripts(kind) / SAVER, ["--db", db, "--role", OWNER, "--section", section, *body, *extra],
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
    (where / "read").write_text(OLD_READ, encoding="utf-8")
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
    many_new = "".join(f"вагон {n} разгружен\n" for n in range(20))
    dry = save(run, _where, other, text_of(other).replace("нельзя", "можно") + many_new, "--dry-run")
    lines, changed = [line for line, *_ in WORDS], [line.replace(old, new) for line, old, new in WORDS]
    _where, words = w.seat(run, "words", HEAD + "\n".join([*lines, ALLOWED]) + "\n" + STAYS)
    each = save(run, _where, words, HEAD + "\n".join([*changed, ALLOWED.replace("сторожу", "дворнику")]) + "\n" + STAYS)
    boxes = [f"ящик {n} нельзя вскрывать до пятницы" for n in range(100, 172)]        # 72 × 72 сравнений — больше потолка в 5000
    _where, many = w.seat(run, "many", HEAD + "\n".join(boxes) + "\n")
    over = save(run, _where, many, text_of(many).replace("нельзя", "можно"))
    fewer = boxes[:70]                                                                # 70 × 70 = 4900 — ещё сравнивает
    _where, less = w.seat(run, "less", HEAD + "\n".join(fewer) + "\n")
    under = save(run, _where, less, text_of(less).replace("нельзя", "можно"))
    return w.told([
        (f"коды {[x.code for x in (r, gone, plain, dry, each, over, under)]}", all(x.code == 0 for x in (r, gone, plain, dry, each, over, under))),
        ("обе пары целиком", pair(BAN, may) in r.out and pair(EXCEPT, all_of_it) in r.out and "дословно больше нет в памяти: 2" in r.out),
        (f"в архиве один кусок с прежним текстом: {len(kept)}", [body for _t, body in kept] == [f"{BAN}\n{EXCEPT}"]),
        ("номер куска и команда адреса", "кусок #1" in r.out and "--address 1" in r.out),
        ("пропавшая: пары нет — сказано", pair(all_of_it) in gone.out),
        ("в обычной строке — как прежде", "дословно больше нет" not in plain.out and not pieces(other)),
        ("холостой прогон показывает то же, и двадцать новых строк рядом не мешают", pair(BAN, may) in dry.out and not pieces(other)),
        (f"слов {len(WORDS)}: у каждого своя пара, и только у них",
         f"дословно больше нет в памяти: {len(WORDS)}\n" + "".join(map(pair, lines, changed)) + "   Задумано" in each.out),
        ("правок слишком много — похожую не искали, так и сказано",
         f"в памяти: {len(boxes)}\n" + "".join(pair(line, NOT_SOUGHT) for line in boxes) + "   Задумано" in over.out),
        ("сравнений 4900 — пары найдены", f"в памяти: {len(fewer)}\n"
         + "".join(pair(line, line.replace("нельзя", "можно")) for line in fewer) + "   Задумано" in under.out),
    ], r, gone, plain, dry, each, over, under)


def case_labels(run) -> tuple:
    duty, alone = "- [обязательство] образцы держим закрытыми до пятницы", "[запрет] запасной ключ у вахтёра до пятницы"
    later = [line.replace("до пятницы", "до среды") for line in (duty, HELD, alone)]
    where, db = w.seat(run, "labels", HEAD + f"{duty}\n{HELD}\n{alone}\n{USUAL}\n1. {EXCEPT}\n" + STAYS)
    r = save(run, where, db, HEAD + "\n".join(later) + f"\n{USUAL.replace('семи', 'восьми')}\n1. {EXCEPT}\n" + STAYS)
    marked = text_of(db).replace(f"1. {EXCEPT}", f"1. [запрет] {EXCEPT}").replace("- [обязательство] ", "- ").replace("- [запрет] ", "- ")
    relabelled = save(run, where, db, marked)
    return w.told([
        (f"коды {r.code}, {relabelled.code}", r.code == relabelled.code == 0),
        ("строки с метками — парами, метка в самом начале строки — тоже",
         "больше нет в памяти: 3\n" + "".join(map(pair, (duty, HELD, alone), later)) in r.out),
        ("[обычная] — молча", "столовую" not in r.out),
        ("метка поставлена и снята — не правка", "дословно больше нет" not in relabelled.out),
        (f"кусков {len(pieces(db))}", [body for _t, body in pieces(db)] == [f"{duty}\n{HELD}\n{alone}"])], r, relabelled)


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
    promise, twice = "- [обязательство] вернуть ключ сменщику в понедельник", "- [запрет] лестница стоит у сарая"
    past = f"## Прошлое\n\nв октябре мыли лестницу\n\n### Склад\n\nполки разобраны\n──────────\n{BAN}\n{DUTY}\n{promise}\n{HELD}\n{twice}\n{USUAL}\nвесы проверены\n\n"
    where, db = w.seat(run, "move", HEAD + STAYS + "\n" + past + f"## Дальше\n\nпочинить забор\n{twice}\n")
    before = text_of(db)
    shown = move(run, where, db, "--preview").out
    number = re.search(r"^\s*(\d+)\..*Прошлое", shown, re.M)[1]
    inner = re.search(r"^\s*(\d+)\..*Склад", shown, re.M)[1]
    r = move(run, where, db, "--move", number, inner, CLAUDE_CODE_SESSION_ID=CHAT)
    after = text_of(db)
    stays = f"### Склад\n{BAN}\n{promise}\n{HELD}\n"
    dropped = save(run, where, db, after.replace(BAN + "\n", ""), "--allow-shrink", chat=CHAT)
    today, ruled, ahead = f"═══ ДЕЛА ═══\n\n{STAYS}\n", "═══ §ПРОШЛОЕ — что было ═══\n", "═══ ДАЛЬШЕ ═══\n\nпочинить забор\n"
    _where, lined = w.seat(run, "move-ruled", f"{today}{ruled}\nполки разобраны\n{BAN}\n\n{ahead}")
    by_rule = move(run, _where, lined, "--move", "2")
    out = _where / "piece.md"
    back = kit.run_py(run.scripts("real") / MOVER, ["--db", lined, "--role", OWNER, "--show", "1", "--out", out], env=run.env(_where), cwd=_where)
    return w.told([
        (f"код {r.code}", r.code == 0),
        ("раздел: запрет и строки с метками на месте куска, под своим заголовком; та, что в разделе уже есть, — один раз",
         after == HEAD + STAYS + "\n" + stays + f"## Дальше\n\nпочинить забор\n{twice}\n"),
        ("в архиве — куски целиком", "".join(body for _t, body in pieces(db)[:2]) == past),
        ("знаки сошлись", len(after) + len(past) - len(stays) == len(before) and "− оставленное в обоих = прежнее тело" in r.out),
        ("оставленное напечатано целиком", f"       {BAN}\n" in r.out and f"       {promise}\n" in r.out),
        ("ушедшее обязательство названо, [обычная] ушла молча", "похожи на запрет или обязательство: 1\n" in r.out and USUAL not in r.out
         and f"       {DUTY}\n         └ обязательство остаётся только с меткой" in r.out),
        ("чат переноса записан, и как перенос", kit.read_rows(db, "SELECT diff_md FROM audit_log WHERE action='memory_move'") == [(CHAT,)]),
        (f"раздел размечен чертами: коды {by_rule.code}, {back.code}, запрет остался под своей чертой",
         by_rule.code == back.code == 0 and text_of(lined) == f"{today}{ruled}{BAN}\n{ahead}"),
        ("в файле с куском этой черты нет", back.code == 0 and out.read_text(encoding="utf-8") == "\nполки разобраны\n\n"),
        (f"убран потом: код {dropped.code}, показан и лежит без адреса",
         dropped.code == 0 and pair(BAN) in dropped.out and pieces(db)[-1][1] == BAN)], r, dropped, by_rule, back)


def case_move_lines(run) -> tuple:
    story = "в сентябре решили, что забор чинить нельзя: " + "маляр болел, краска сохла, " * 26
    twin = EXCEPT.replace("пустой тары", "пустых ящиков")
    lines = ["## Дела", "", STAYS.strip(), "## Прошлое", "полки разобраны", BAN, twin, story, "весы проверены", "## Дальше", EXCEPT]
    where, db = w.seat(run, "lines", "\n".join(lines) + "\n")
    r = move(run, where, db, "--move-lines", "5-9", "--expect-version", version_of(db))
    keeper = "ключ от ангара нельзя отдавать посторонним, даже на минуту"
    near = keeper.replace("минуту", "час")
    edge = ("в ангаре курить нельзя, " + "ветер гонит искры к бочкам с лаком, " * 20)[:599] + "."
    over = ("на крыше сушить бельё нельзя, " + "голуби портят простыни, а дождь наволочки; " * 20)[:600] + "."
    long = "- [запрет] весы у входа: " + "прошлой зимой их уронили, чинили месяц и поверяли заново. " * 12 + "Стоят до пятницы"
    alike = f"- [запрет] {twin}"
    lines2 = ["## Дела", "", STAYS.strip(), "## Прошлое", "### Осень", "полки разобраны", "### Зима", edge, over, near, long, alike,
              "весы проверены", "## Дальше", EXCEPT]
    where2, db2 = w.seat(run, "lines-more", "\n".join(lines2) + "\n")
    plan = save(run, where2, db2, f"## План\n\n{keeper}\n", section="plan")
    r2 = move(run, where2, db2, "--move-lines", "5-13", "--expect-version", version_of(db2))
    return w.told([
        (f"коды {r.code}, {plan.code}, {r2.code}", r.code == plan.code == r2.code == 0),
        (f"знаков {len(edge)}, {len(over)}: остались запрет в 600 знаков под ближайшим заголовком и обе строки с меткой",
         (len(edge), len(over)) == (600, 601) and len(long) > 600
         and text_of(db2) == "\n".join([*lines2[:4], "### Зима", edge, long, alike, *lines2[13:]]) + "\n"),
        ("ушли двое: запрет в 601 знак и повтор строки из другого раздела", "похожи на запрет или обязательство: 2\n" in r2.out
         and f"       {over[:300]}…\n         └ длиннее 600 знаков" in r2.out
         and f"       {near}\n         └ в памяти остаётся похожая: {keeper}\n" in r2.out),
        ("остался один запрет, под прежним заголовком", text_of(db) == "\n".join(lines[:4] + [BAN] + lines[9:]) + "\n"),
        ("кусок в архиве целиком", [body for _t, body in pieces(db)] == ["\n".join(lines[4:9]) + "\n"]),
        ("повтор назван", f"{twin}\n         └ в памяти остаётся похожая: {EXCEPT[:60]}" in r.out),
        ("рассказ назван", "длиннее 600 знаков" in r.out)], r, plan, r2)


def case_only_bans(run) -> tuple:
    gate, shed = "калитку нельзя открывать ночью", "на крыше сарая ничего не трогать до приезда мастера"
    held = ["## Склад", EXCEPT, gate, "### Сарай", shed]
    piece_text = f"## Склад\n\nполки разобраны\n{EXCEPT}\n{gate}\n### Сарай\nпетли смазаны\n{shed}\n"
    where, db = w.seat(run, "bans", HEAD + STAYS + f"## Запреты\n\n{BAN}\n\n{piece_text}")
    before, first = kit.fingerprint(db), text_of(db)
    refused = move(run, where, db, "--move", "2")
    same = kit.fingerprint(db) == before
    lines = first.splitlines()
    r = move(run, where, db, "--move-lines", f"{lines.index('## Склад') + 1}-{len(lines)}", "--expect-version", version_of(db))
    out = where / "piece.md"
    back = kit.run_py(run.scripts("real") / MOVER, ["--db", db, "--role", OWNER, "--show", "1", "--out", out], env=run.env(where), cwd=where)
    printed = kit.run_py(run.scripts("real") / MOVER, ["--db", db, "--role", OWNER, "--show", "1"], env=run.env(where), cwd=where)
    whole_piece = pieces(db)[0][1]
    text, piece = text_of(db), out.read_text(encoding="utf-8")
    number = text.split("\n").index(held[0]) + 1
    whole = text.replace(shed + "\n", shed + "\n" + piece)
    returned = save(run, where, db, whole)
    return w.told([(f"коды {refused.code}, {r.code}, {back.code}, {printed.code}", (refused.code, r.code, back.code, printed.code) == (1, 0, 0, 0)),
                   ("одни запреты: отказ, база та же", same and "НЕ ПЕРЕНЕСЕНО НИЧЕГО: кроме запретов" in refused.err),
                   ("в файле нет оставшегося в разделе", piece == "\nполки разобраны\nпетли смазаны\n"),
                   ("на экран кусок печатается дословно", printed.out == whole_piece == piece_text),
                   ("названы все запреты и оба заголовка",
                    "Строки раздела:\n" + "".join(f"      {n}: {line}\n" for n, line in enumerate(held, number)) in back.out),
                   (f"возврат: код {returned.code}, каждая строка один раз", returned.code == 0 and text_of(db) == whole
                    and sorted(whole.split("\n")) == sorted(first.split("\n")))], refused, r, back, printed, returned)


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
        glance = save(run, where, db, None, "--confirm", section=section, chat=SECOND)
        look = re.search(r": python (.+ --read --out) <файл>", refused.err)
        read = typed(run, where, f"{look[1]} {(where / 'text.md').as_posix()}") if look else refused
        number = version_of(db, section)
        passed = save(run, where, db, FULL + "первый чат дописал\nвторой тоже\n", "--expect-version", number, section=section, chat=SECOND)
        both = text_of(db, section).endswith("дописал\nвторой тоже\n")
        stale = save(run, where, db, FULL + "первый снова\n", "--expect-version", number, **mine)
        late = save(run, where, db, FULL + "первый снова\n", **mine)
        moved = move(run, where, db, "--move", "1", section=section, CLAUDE_CODE_SESSION_ID=SECOND) if section == SECTION else None
        own = save(run, where, db, HEAD + "третий текст второго чата\n", "--allow-shrink", section=section, chat=SECOND)
        seen += [first, again, refused, glance, read, passed, stale, late, own]
        checks += [
            (f"{section}: свои записи {first.code}, {again.code}", first.code == again.code == 0 and "НЕ ПРОВЕРЕНО" not in first.out + again.out),
            (f"{section}: второй чат — код {refused.code}, база та же", refused.code == 1 and same),
            (f"{section}: отметка взгляда второго чата — код {glance.code}", glance.code == 0 and "ВЗГЛЯД ОТМЕЧЕН" in glance.out),
            (f"{section}: названы чат, час и номер", CHAT in refused.err and f"--expect-version {number}" in refused.err
             and kit.read_rows(db, "SELECT saved_at FROM phoenix_history WHERE id=?", number)[0][0] in refused.err),
            (f"{section}: команда читает раздел", read.code == 0 and f"--expect-version {number}" in read.out),
            (f"{section}: с номером — код {passed.code}", passed.code == 0 and both),
            (f"{section}: со старым номером — код {stale.code}", stale.code == 1 and "менялся после версии" in stale.err),
            (f"{section}: и первому без номера — код {late.code}", late.code == 1 and SECOND in late.err),
            (f"{section}: после своей записи вопроса нет — код {own.code}", own.code == 0 and (moved is None or moved.code == 0)),
        ]
    # Второй чат переносит куски, раздела не прочитав: строки первого под его переносами остаются чужими
    where, db = run.base("chat-moved")
    first = save(run, where, db, FULL + "первый чат дописал\n\n## Склад\n\nполки разобраны\n\n## Двор\n\nснег убран\n", chat=CHAT)
    number = version_of(db)
    moves = [move(run, where, db, "--move", "2", CLAUDE_CODE_SESSION_ID=SECOND) for _ in range(2)]
    planned = save(run, where, db, "## План\n\nшаг первого чата\n", section="plan", chat=CHAT)
    before, text = kit.fingerprint(db), text_of(db)
    blind = save(run, where, db, FULL + "второй чат дописал\n", chat=SECOND)
    same = kit.fingerprint(db) == before
    back = save(run, where, db, text + "первый снова\n", chat=CHAT)
    state, plan = where / "state.md", where / "plan.md"
    state.write_text(FULL + "второй чат дописал\n", encoding="utf-8", newline="\n")
    plan.write_text("## План\n\nшаг второго чата\n", encoding="utf-8", newline="\n")
    note = kit.run_py(run.scripts("real") / NOTES, ["--db", db, "--role", OWNER, "--to", OTHER, "--body", "записка второго чата",
                                                    "--save-state", state, "--save-plan", plan],
                      env=run.env(where, MEZO_ROLE=OWNER, CLAUDE_CODE_SESSION_ID=SECOND), cwd=where)
    notes = kit.read_rows(db, "SELECT count(*) FROM messages WHERE writer_role=?", OWNER)[0][0]
    checks += [
        (f"переносы второго чата: коды {[r.code for r in moves]}", first.code == planned.code == 0 and [r.code for r in moves] == [0, 0]),
        (f"перенёс, не прочитав, — код {blind.code}, база та же", blind.code == 1 and same),
        ("названы чат и версия того, чьи строки пропали бы", f"{CHAT}, версия {number} от " in blind.err),
        ("а в команде — номер последней версии", f"--expect-version {version_of(db)}: python " in blind.err),
        (f"перенос другого чата — чужая правка: код {back.code}", back.code == 1 and SECOND in back.err),
        (f"память вместе с запиской: код {note.code}, записок {notes}, оба раздела прежние",
         note.code == 4 and notes == 1 and text_of(db) == text and "первого" in text_of(db, "plan")
         and "ЗАПИСКА ЗАПИСАНА" in note.err and "ПАМЯТЬ НЕ СОХРАНЕНА: §state, §plan" in note.err),
        ("у каждого названа команда чтения", re.findall(r"--section (\w+) .*--read --out <файл>", note.out) == ["state", "plan"]),
    ]
    return w.told(checks, *seen, first, planned, *moves, blind, back, note)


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
    w.write_all(db, [["DROP TABLE phoenix_history", []]])
    bare = save(run, where, db, FULL + "чужая рука\nсвоя без версий\n", chat=CHAT)
    said = "другой чат этой роли, НЕ ПРОВЕРЕНО: "
    return w.told([
        (f"версий в базе нет: код {bare.code}, сказано и это", bare.code == 0 and "ИСТОРИИ НЕТ" in bare.err
         and said + "версий раздела в этой базе нет" in bare.out),
        (f"коды {old.code}, {nameless.code}, {foreign.code}, {after.code}", old.code == nameless.code == foreign.code == after.code == 0),
        ("прежняя версия без чата", said + "номер её чата или этого не записан" in old.out),
        ("этот чат без номера", said + "номер её чата или этого не записан" in nameless.out),
        ("чужая рука", said + "её записала другая роль" in after.out and said not in foreign.out),
        (f"по отметке прочитанного: код {by_mark.code}", by_mark.code == 1 and SECOND in by_mark.err)],
        old, nameless, foreign, after, by_mark, bare)


def case_passes(run) -> tuple:
    where, db = w.seat(run, "passes", FULL)
    number = version_of(db)
    save(run, where, db, FULL + "первый чат\n", chat=CHAT)
    returned = kit.run_py(run.scripts("real") / SAVER, ["--db", db, "--role", OWNER, "--section", SECTION, "--restore", number],
                          env=run.env(where, MEZO_ROLE=OWNER, CLAUDE_CODE_SESSION_ID=SECOND), cwd=where)
    after = save(run, where, db, FULL + "второй чат после возврата\n", chat=SECOND)
    last = version_of(db)
    program = w.do(run, db, "save", body=FULL + "прежняя программа\n", chat=CHAT, reader_script="read-messages.py",
                   db_option="", dbq="db-q.py")
    service = save(run, where, db, FULL + "прежняя служба\n", chat=SECOND, **old_service(run, where))
    return w.told([(f"возврат: код {returned.code}", returned.code == 0 and text_of(db) != FULL),
                   (f"возвратил — значит, прочитал: код {after.code}", after.code == 0 and "НЕ ПРОВЕРЕНО" not in after.out),
                   (f"прежняя программа: код {program.code}, служба отвечает «{program.data.get('last_chat')}»",
                    program.code == 0 and program.data["last_chat"] == {"state": "other", "chat": SECOND, "version": last}),
                   (f"прежняя служба: код {service.code}", service.code == 0 and "НЕ ПРОВЕРЕНО: служба контура старше" in service.out)],
                  returned, after, program, service)


def case_reminder(run) -> tuple:
    said = f"⏳ память роли {OWNER} (раздел state) сохранена "

    def work(where: Path, db: Path, n: int, *extra, tool: str = CARDS, kind: str = "real", **env):
        args = ("comment", card, "--actor", OWNER, "--body", f"шаг {n}") if tool == CARDS else ("--role", OWNER, "--body", f"записка {n}")
        return kit.run_py(run.scripts(kind) / tool, ["--db", db, *args, *extra], env=run.env(where, MEZO_ROLE=OWNER, **env), cwd=where)

    def cards(where: Path, db: Path, *args):
        return kit.run_py(run.scripts("real") / CARDS, ["--db", db, *args], env=run.env(where, MEZO_ROLE=OWNER), cwd=where)

    def reminded(r, hours: int, records: int) -> bool:
        return r.code == 0 and r.out.count("⏳") == 1 and f"{said}{hours} ч назад, с тех пор {records} записей. " in r.out

    def stand(tag: str, ago: str, events: int) -> tuple:
        """Память сохранена ago назад; с тех пор events записей роли, а у чужой — три события карточек и три записки."""
        where, db = w.seat(run, tag, FULL)
        w.write_all(db, [["DELETE FROM backlog_events", []], ["DELETE FROM messages", []],
                         ["UPDATE phoenix SET saved_at=datetime('now', ?), confirmed_at=NULL", [ago]],
                         *(["INSERT INTO messages (writer_role, body_md, timestamp) VALUES (?, 'чужая записка', datetime('now', ?))",
                            [OTHER, f"-{n} seconds"]] for n in (31, 32, 33)),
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
    _where, tens = stand("tenth", "-3 hours", 9)
    tenth = work(_where, tens, 10)
    _where, more = stand("fifteenth", "-3 hours", 14)
    fifteenth = work(_where, more, 15)
    _where, hour = stand("hour", "-65 minutes", 4)
    over_hour = work(_where, hour, 5)
    new = ("add", "--role", OWNER, "--title", "новое дело", "--body", "полки", "--done-when", "полки стоят")
    _where, adding = stand("add", "-3 hours", 4)
    added, by_other = cards(_where, adding, *new), cards(_where, adding, *new, "--actor", OTHER)
    _where, moving = stand("status", "-3 hours", 4)
    moved = cards(_where, moving, "status", card, "in_progress", "--actor", OWNER)
    _where, handing = stand("turn", "-3 hours", 4)
    turned = work(_where, handing, 5, "--turn", OTHER)
    _where, noted = stand("note", "-3 hours", 4)
    note = work(_where, noted, 5, tool=NOTES)
    _where, broken = stand("broken", "-3 hours", 4)
    w.write_all(broken, [["ALTER TABLE phoenix RENAME TO phoenix_away", []]])
    trouble = work(_where, broken, 5)
    _where, behind = stand("old-service", "-3 hours", 2)      # запись третья и четвёртая: эта строка пятой не ждёт
    old_card, old_note = (work(_where, behind, 5, tool=tool, **old_service(run, _where)) for tool in (CARDS, NOTES))
    module = run.scripts("real") / SHARED
    module.rename(module.with_suffix(".away"))
    alone = work(_where, fresh, 6)
    module.with_suffix(".away").rename(module)
    return w.told([
        (f"коды {[r.code for r in (dry, fifth, sixth, done, young, fourth, note, trouble)]}",
         all(r.code == 0 for r in (dry, fifth, sixth, done, young, fourth, note, trouble))),
        ("пятая запись: строка с числами", reminded(fifth, 3, 5) and "запись НЕ останавливает" in fifth.out and "--section state --file <файл>" in fifth.out),
        ("команда отмечает взгляд, и строки больше нет", "ВЗГЛЯД ОТМЕЧЕН" in done.out and quiet.code == 0 and said not in quiet.out),
        ("шестая молчит", said not in sixth.out), ("холостой прогон молчит", said not in dry.out),
        ("десятая и пятнадцатая — та же строка", reminded(tenth, 3, 10) and reminded(fifteenth, 3, 15)),
        ("час и пять минут — уже больше часа", reminded(over_hour, 1, 5)),
        ("add без --actor напоминает роли из --role", reminded(added, 3, 5)),
        ("add чужой рукой хозяину карточки не напоминает", by_other.code == 0 and "⏳" not in by_other.out),
        ("status напоминает", reminded(moved, 3, 5)),
        ("запись с передачей хода напоминает", reminded(turned, 3, 5) and "\n   ход: " in turned.out),
        ("меньше часа — молчит", said not in young.out), ("четвёртая запись — молчит", said not in fourth.out),
        ("записка напоминает той же строкой, одной", reminded(note, 3, 5)),
        (f"модуля рядом нет: код {alone.code}, сказано", alone.code == 0 and "узнать не удалось: No module" in alone.out),
        (f"прежняя служба: коды {old_card.code} и {old_note.code}, у карточки и у записки — после каждой записи — строка с командой, обе записи целы", all(
            r.code == 0 and "⏳" not in r.out and re.search(r"узнать не удалось: .*служба не знает.*update-tools\.py --apply", r.out)
            for r in (old_card, old_note)) and kit.read_rows(
                behind, "SELECT (SELECT count(*) FROM backlog_events WHERE actor_role = ?1), (SELECT count(*) FROM messages WHERE "
                        "writer_role = ?1)", OWNER) == [(3, 1)]),
        ("сбой назван, запись цела", "узнать не удалось" in trouble.out
         and kit.read_rows(broken, "SELECT count(*) FROM backlog_events WHERE actor_role=?", OWNER)[0][0] == 5),
    ], fifth, sixth, done, young, fourth, tenth, fifteenth, over_hour, added, by_other, moved, turned, note, alone, trouble, old_card, old_note)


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
