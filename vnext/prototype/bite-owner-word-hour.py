#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-owner-word-hour.py — приёмка сверки часа слова владельца с записью чата.

    python vnext/prototype/bite-owner-word-hour.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-owner-word-hour.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. check-owner-word-hour.py (случаи ①–㉟, ㊸–㊾) и отказ write-message.py (㊱–㊷). Записи чатов и тексты — свои, в
домашней папке случая; база и копии scripts — устройством bite-card-close-answer.py. Живой базы и настоящих записей чатов
приёмка не касается. Записку пишет настоящая служба; нет её — отказ, код 2: судить нечем.

Случаи — в CASE_NAMES, нарочные поломки и случаи, которые каждая обязана провалить, — в BREAKS. Под поломкой повторяются
её случаи и один контрольный (CONTROL): упади программа целиком — провалился бы и он. С --break <имя> повторяются все
случаи сломанной программы: так видно, не задела ли поломка чужих.

⚖️ ГРАНИЦЫ: чтение, которое не возвращается, не подсажено (случай ⑲ берёт предел, в который не уложиться никому);
каталог контура назван переменной MEZO_CONTAINER — поиск его по расположению программы судят приёмки mezo_paths.py;
при временной папке внутри контура случай ㉔ не судит «контур не найден» и говорит об этом; скорость не мерится.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402
import mezo_wall  # noqa: E402

kit = importlib.import_module("bite-card-close-answer")   # база, копии scripts и среда случая — одним устройством
OWNER, OTHER = kit.OWNER, kit.OTHER
JUDGE, FINDER, WRITER, PATHS = "check-owner-word-hour.py", "find-owner-word.py", "write-message.py", "mezo_paths.py"
ASKER = "owner_hour.py"                 # запускает проверку для write-message.py; ею же пользуется clean-words.py
DAY = "2026-03-10"
UNCHECKED = "⚠️ час слова владельца не проверен: "
ASKED = "Как поступаем?"
CONTOUR = Path("/contour").resolve()    # на диске его нет: проверке нужен только путь, а короткий не удлиняет имён записей

CASE_NAMES = {
    "①": "назван час вопроса — код 1, в печати час ответа, чат, файл и строка записи",
    "②": "назван час ответа, с секундами и без, — код 0",
    "③": "«к» и «≤»: ответ пришёл раньше названного часа — код 0, раньше на шесть с лишним часов — не сошлось",
    "④": "«≈»: четверть часа вокруг ответа — код 0, у вопроса — код 1, двадцать минут — не сошлось",
    "⑤": "«к» с часом вопроса, ответ позже — код 1",
    "⑥": "в предложении оба часа, вопроса и ответа, — код 0; одно «UTC» относится к обоим часам",
    "⑦": "после полуночи без даты: вчерашний ответ — код 0, вчерашний вопрос — просьба назвать дату; «24:00» — полночь",
    "⑧": "цитаты нет в записях — код 2 и счёт просмотренного",
    "⑨": "такой же вопрос в те же минуты в двух чатах — не код 1",
    "⑩": "одна цитата в ответах двух чатов: час сошёлся с одним — код 0",
    "⑪": "повреждённые строки записи: прочие судятся, а при потерянной цитате назван их счёт",
    "⑫": "перенос внутри метки и цитаты с CRLF, CRCRLF и отступом, дата с точкой внутри метки — код 1",
    "⑬": "цитата в записи как \\uXXXX — код 1",
    "⑭": "час, дата и точка внутри цитаты не мешают; «ё», жирное, «(рекомендую)» и знак «>» не в счёт",
    "⑮": "слово набрано или пришло посреди хода — код 0; повтор механизма, старый будильник и сам вопрос — не слово",
    "⑯": "нет цитаты, метки или часа, цитата из двух букв или с пустой строкой — код 0, записи не открываются",
    "⑰": "запись больше куска чтения, вопрос и ответ в разных кусках: ответ найден, номер строки верный",
    "⑱": "--dir: счёт файлов, старый файл не судится, каталоги и «⚠️» названы, день без даты — день файла",
    "⑲": "названного каталога нет, запись не читается, чтение дольше предела — код 2 с причиной",
    "⑳": "звать без --file и --dir нельзя; --unjudged-ok ставит код 0 вместо «не судила»",
    "㉑": "слово лежит в чате соседнего контура — не найдено, запись соседа не открыта; с --root — найдено",
    "㉒": "начало имени каталога похоже, а чат открыт вне контура, — не читается",
    "㉓": "чат, открытый глубже каталога контура, — читается, а чужой в том же каталоге записей — нет",
    "㉔": "своих записей нет или контур не найден — код 2 с причиной, а не «цитаты нет»",
    "㉕": "ответ через три минуты после вопроса: час вопроса — код 1, час в двух минутах от ответа — не сошлось",
    "㉖": "дата без года — нынешнего, а в январе «31.12» — прошлого",
    "㉗": "цитата сокращена многоточием — сверяется её длинный кусок",
    "㉘": "выбраны два варианта, цитата — через запятую, как в записи чата",
    "㉙": "в предложении два слова: верный час одного не оправдывает час вопроса у другого",
    "㉚": "имя каталога записей у двух проектов одно — читается только свой чат",
    "㉛": "искатель лежит в другом каталоге установки или mezo_paths.py прежний — сверка судит",
    "㉜": "читающий процесс упал — названы причина и файл, на котором он остановился",
    "㉝": "час подписи и метки «[РОЛЬ ЧЧ:ММ UTC]» не оправдывает час вопроса",
    "㉞": "ответ пришёл через трое суток — «цитаты нет», хотя маленькая запись прочитана целиком",
    "㉟": "внутри длинной строки кусок записи без единого часа — вопрос до неё и ответ после неё найдены",
    "㊱": "write-message.py: час вопроса — отказ до записи, и в холостом прогоне тоже; верный час — ни слова",
    "㊲": "ключ с причиной: записка ушла, причина в теле над подписью, повтор отклонён; без находки ключ не нужен",
    "㊳": "пустая причина и причина без записки — отказ до записи",
    "㊴": "проверки нет, она упала, цитаты нет в записях, час не сошёлся ни с чем — записка ушла со строкой",
    "㊵": "проверка не ответила за предел — записка ушла со строкой",
    "㊶": "записка без цитаты проверку не запускает",
    "㊷": "проверка лежит во втором каталоге установки или рядом со скриптами, искатель — в другом: отказ",
    "㊸": "--said и --at: минута ответа и следующая — код 0; час вопроса, другой час и другая дата — код 1 с готовым --at, и это час "
          "ответа на тот самый вопрос, а у другого часа — ближайшего ответа; ответа нет в записях — код 1",
    "㊹": "--said: ответ целиком в любом виде — в две строки, с пометкой, в кавычках, за «Ответ:», посреди хода, один или все из "
          "выбранных; часть ответа и чужие слова рядом с верными — код 1",
    "㊺": "--said: записей нет, они не прочитаны, повреждены или не дочитаны в срок, файл не в UTF-8, ключ без пары или с другим "
          "текстом — код 2; owner_hour.py ждёт дольше, чем читает проверка",
    "㊻": "час вопроса и цитата в соседних предложениях, строках списка и подразделах: раздел с заголовком о слове владельца и "
          "абзац о нём читаются целиком — код 1; о часе, названном и в самом предложении, сказано один раз",
    "㊼": "целиком читается только своё: раздел кончается заголовком того же или старшего уровня, абзац — пустой строкой, метка в "
          "кавычках не в счёт, час самой записки в её начале — тоже; трое суток до дня текста судятся, четверо — нет",
    "㊽": "о разделе и абзаце сказано, только когда назван час вопроса: час ответа, чужая цитата и посторонний час — код 0 без "
          "предупреждений; записи не прочитаны — код 2",
    "㊾": "разбор текста таблицей, без записей чатов: чья дата у часа, где кончается предложение, какие слова — о слове владельца, что считается "
          "часом самой записки, блоком кода и вложенной цитатой",
}
WRITER_CASES = "㊱㊲㊳㊴㊵㊶㊷"
CONTROL = {JUDGE: "①②", WRITER: "㊶㊱", ASKER: "㊶㊱"}     # берётся первый, которого поломка не касается

OWN_FOLDER = ('        if name == own or name.startswith(own + "-"):\n            for path in sorted(folder.rglob("*.jsonl")):\n'
              '                say({"start": path.as_posix()})\n')
OWN_CHAT = "                if opened_inside(path, container, name == own):\n"

# ═══ НАРОЧНЫЕ ПОЛОМКИ: имя → (файл, образец, замена, случаи) ══════════════════════════════════════════════
HEADER_END = r"UTC(?= · (?:(?:пишет|отвечает|передаёт|передает) )?\W{0,3}(?:[A-Za-z]|[А-ЯЁ]{2}))"
BREAKS = {
    "always-answered": (JUDGE, "    gap = apart(at, span)\n", "    return True\n",
                        set("①③④⑤⑥⑦⑨⑪⑫⑬⑭⑰⑱⑲⑳㉓㉕㉖㉗㉘㉙㉚㉛㉝㉟㊻㊼")),
    "first-hour-only": (JUDGE, 'enumerate(place["hours"]) for w in fits', 'enumerate(place["hours"][:1]) for w in fits', {"⑥", "㊽"}),
    "right-hour-not-enough": (JUDGE, 'if right and not hint.endswith("назови дату"):', "if False:", {"㉙"}),
    "wide-counted-twice": (JUDGE, "{len(places) - wide}", "{len(places)}", {"㊽"}),
    "wide-named-when-none": (JUDGE, 'целиком {wide}" if wide else "")', 'целиком {wide}")', {"⑯"}),
    "wrapped-quote-said-twice": (JUDGE, 'quotes_of(" ".join(part.split()))]', "quotes_of(part)]", {"⑦"}),
    "torn-file-unnamed": (JUDGE, 'if last else ""', 'if False else ""', {"㉜"}),
    "file-named-before-any": (JUDGE, 'if last else ""', 'if True else ""', {"⑲", "㉜", "㊺"}),
    "nothing-written-falls": (JUDGE, '(finder.read_records(work / "out.jsonl") or [{}])[-1]', 'finder.read_records(work / "out.jsonl")[-1]', {"⑲", "㉜", "㊺"}),
    "torn-reading-taken-whole": (JUDGE, 'if "verdicts" in last:', "if True:", {"⑲", "㉜", "㊺"}),
    "wide-spaces-kept": (JUDGE, 'sentences = [" ".join(s.split()) for s in', "sentences = [s for s in", {"㊾"}),
    "one-word-clears-all": (JUDGE, 'if right and (not fit or found["unread"]):', "if right:", {"⑦", "㉙"}),
    "exact-five-minutes": (JUDGE, "EXACT_S = 61 ", "EXACT_S = 290 ", {"㉕", "㊻"}),
    "about-half-hour": (JUDGE, "ABOUT_S = 15 * 60 ", "ABOUT_S = 30 * 60 ", {"④"}),
    "by-whole-day": (JUDGE, "LIMIT_S = 6 * 3600 ", "LIMIT_S = 24 * 3600 ", {"③"}),
    "wait-one-hour": (JUDGE, "ANSWER_WAIT = dt.timedelta(days=1)", "ANSWER_WAIT = dt.timedelta(hours=1)", {"⑫", "⑰"}),
    "by-as-exact": (JUDGE, '"mode": "к" if BY_HOUR.search(before) else', '"mode": "=" if BY_HOUR.search(before) else', {"③", "㊾"}),
    "about-as-exact": (JUDGE, '"≈" if ABOUT.search(before) else "="', '"=" if ABOUT.search(before) else "="', {"④", "㊾"}),
    "today-only": (JUDGE, "[day, day - dt.timedelta(days=1), *", "[day, *", {"⑦", "⑫", "㊻", "㊾"}),
    "yesterday-refused": (JUDGE, "            if n == 1:  #", "            if False:   #", {"⑦"}),
    "two-chats-ignored": (JUDGE, 'if len({a["path"] for _gap, _call, a in near}) > 1:', "if False:", {"⑨"}),
    "midnight-not-read": (JUDGE, "== (24, 0, 0)", "== (25, 0, 0)", {"⑦"}),
    "one-utc-one-hour": (JUDGE, "UTC_NEAR = 45 ", "UTC_NEAR = 5 ", {"⑥"}),
    "yearless-not-read": (JUDGE, "date = dt.date(int(m[6] or day.year), int(m[5]), int(m[4]))", "continue", {"㉖", "㊾"}),
    "new-year-lost": (JUDGE, "date = date.replace(year=day.year - 1)", "pass", {"㉖", "㊾"}),
    "wrap-kept": (JUDGE, 're.sub(r"\\s+", " ", para)', 'para.replace("\\n", " ")', {"⑫"}),
    "dot-ends-mark": (JUDGE, r"(?:[^.]|\.(?=\d)){0,40}?", "[^.]{0,40}?", {"⑫", "㊾"}),
    "signature-judged": (JUDGE, r'SIGNATURE.sub("", text.replace("\r", ""))', r'text.replace("\r", "")', {"㉝"}),
    "label-judged": (JUDGE, 'LABEL.sub(" ", ', "str(", {"㉝"}),
    "ellipsis-kept": (JUDGE, 'max(re.split(r"…|\\.\\.\\.", q), key=len)', "q", {"㉗"}),
    "short-quote-judged": (JUDGE, "if len(norm(q)) >= 4:", "if len(norm(q)) >= 1:", {"⑯"}),
    "three-letters-judged": (JUDGE, "if len(norm(q)) >= 4:", "if len(norm(q)) >= 3:", {"⑯"}),
    "four-letters-not-judged": (JUDGE, "if len(norm(q)) >= 4:", "if len(norm(q)) >= 5:", {"⑦"}),
    "one-digit-day-lost": (JUDGE, r"(?<![\d.])(\d{1,2})\.(\d\d)", r"(?<![\d.])(\d\d)\.(\d\d)", {"㊾"}),
    "lone-quotes-by-paragraph": (JUDGE, "SENTENCE_CUT.split(hidden(area))", 'SENTENCE_CUT.split("\\n\\n".join(map(hidden, BLANK.split(area))))', {"㊼"}),
    "nested-hour-in-a-sentence": (JUDGE, "        plain = hidden(line)", """        plain = QUOTED.sub(lambda m: "«" + "x" * (len(m[0]) - 2) + "»", line)""", {"㊼"}),
    "commas-not-tried": (JUDGE, 'text += " | " + re.sub(r"\\n+", ", ", text)', "pass", {"㉘"}),
    "question-as-word": (JUDGE, 'text = window["answer_text"]', 'text = window["match"]', {"⑮"}),
    "alarm-as-word": (JUDGE, "or text.lstrip().startswith(finder.OLD_ALARM_WRAPPER)", "or False", {"⑮"}),
    "quote-sign-kept": (JUDGE, 'QUOTE_SIGN.sub("", ', "str(", {"⑭"}),
    "escaped-not-searched": (JUDGE, ", *(json.dumps(word)[1:-1].lower() for word in (run, run.lower(), run.upper(), run.capitalize()))", "", {"⑬"}),
    "quote-not-masked": (JUDGE, "    while QUOTED.search(line):", "    while False:", {"⑭", "㊼", "㊾"}),
    "machine-words": (JUDGE, 'or origin != "человек"', "or False", {"⑮"}),
    "late-start": (JUDGE, "max(0, first - 1) * PIECE", "(first + 1) * PIECE", {"⑰", "㉟"}),
    "early-end": (JUDGE, "(last + 1) * PIECE", "(first + 1) * PIECE", {"⑰", "㉟"}),
    "blank-piece-old": (JUDGE, "            if stamps:\n                return n, max(stamps)\n",
                        '            return n, max(stamps, default=b"")\n', {"㉟"}),
    "blank-piece-last": (JUDGE, "stamped(first_after(until))[0]", "first_after(until)", {"㉟"}),
    "size-matters": (JUDGE, 'words = [w for w in found["words"] if any(a <= w["at"] <= b for a, b in windows)]',
                     'words = found["words"]', {"㉞"}),
    "old-files-judged": (JUDGE, "                if changed >= edge:", "                if changed:", {"⑱"}),
    "file-day-lost": (JUDGE, "dt.datetime.fromtimestamp(changed, UTC).date()", "dt.datetime.now(UTC).date()", {"⑱"}),
    "folder-warnings-lost": (JUDGE, "lines += warned if a.file else warned[:SHOWN]", "lines += warned if a.file else []", {"⑱"}),
    "unread-silent": (JUDGE, 'seen["unread"].append(', "str(", {"⑲", "㊽"}),
    "damaged-stops": (JUDGE, "except Exception:       # noqa: BLE001 — строка, на", "except ValueError:       # строка, на", {"⑪"}),
    "reason-unsaid": (JUDGE, '        if "--scan-into" in sys.argv:\n', "        if False:\n", {"㉜"}),
    "folder-left": (JUDGE, "        shutil.rmtree(work, ignore_errors=True)\n", "        pass\n", {"①"}),
    "second-folder-ignored": (JUDGE, 'places.insert(1, mezo_paths.local_path("prototype_install_dir", __file__).path or HERE)',
                              "mezo_paths.local_path", {"㉛"}),
    "scripts-folder-ignored": (JUDGE, 'places = [HERE, HERE.parent / ".mezosync" / "scripts"]', "places = [HERE]", {"㉛"}),
    "old-paths-fatal": (JUDGE, "except AttributeError: ", "except KeyError: ", {"㉛"}),
    "all-projects-read": (JUDGE, OWN_FOLDER + OWN_CHAT, OWN_FOLDER.replace(OWN_FOLDER.splitlines()[0], "        if True:")
                          + "                if True:\n", set("㉑㉒㉓㉔㉚")),
    "name-without-cwd": (JUDGE, OWN_CHAT, "                if True:\n", set("㉒㉓㉔㉚")),
    "same-name-unchecked": (JUDGE, OWN_CHAT, "                if name == own or opened_inside(path, container, False):\n", {"㉚"}),
    "deeper-not-read": (JUDGE, ' or name.startswith(own + "-"):', ":", {"㉓"}),
    "no-own-unsaid": (JUDGE, '"" if files else f"своих', '"" if True else f"своих', {"㉔"}),
    "wide-not-read": (JUDGE, "places + wide_places(text, day, source)", "places", {"⑦", "⑱", "㊻", "㊼", "㊽"}),
    "sections-not-read": (JUDGE, "for area in areas + [part for", "for area in [part for", {"⑱", "㊻", "㊼", "㊾"}),
    "paragraphs-not-read": (JUDGE, "if about_owner(part)]:", "if False]:", {"⑦", "㊻", "㊼", "㊽", "㊾"}),
    "section-to-any-heading": (JUDGE, "if len(h[1]) <= len(head[1])), len(text))", "), len(text))", {"㊻"}),
    "section-to-same-heading": (JUDGE, "if len(h[1]) <= len(head[1])), len(text))", "if len(h[1]) == len(head[1])), len(text))", {"㊼"}),
    "section-to-the-end": (JUDGE, "if len(h[1]) <= len(head[1])), len(text))", "if False), len(text))", {"㊼"}),
    "any-section": (JUDGE, 'enumerate(heads, 1) if about_owner(head[2] or "")]', "enumerate(heads, 1)]", {"㊼"}),
    "quoted-mark-in-heading": (JUDGE, 'about_owner(head[2] or "")', 'MARK.search(head[2] or "")', {"㊻", "㊼"}),
    "any-paragraph": (JUDGE, " if about_owner(part)]:", "]:", {"⑯", "㊼", "㊾"}),
    "wrapped-mark-lost": (JUDGE, 'hidden(" ".join(text.split()))', "hidden(text)", {"㊻"}),
    "heading-above-the-header-lost": (JUDGE, r'HEADER.sub(r"\1 ", LABEL', 'HEADER.sub(" ", LABEL', {"㊼"}),
    "header-hour-judged": (JUDGE, r'text = HEADER.sub(r"\1 ", LABEL', 'text = re.sub("$^", " ", LABEL', {"㊼"}),
    "header-only-first-line": (JUDGE, r"\A((?:#[^\n]*\n)?\W*)20", r"\A(\W*)20", {"㊼"}),
    "header-anywhere": (JUDGE, r"\A((?:#[^\n]*\n)?\W*)20", r"((?:#[^\n]*\n)?\W*)20", {"㊼"}),
    "header-after-any-line": (JUDGE, r"\A((?:#[^\n]*\n)?\W*)20", r"\A((?:[^\n]*\n)?\W*)20", {"㊼"}),
    "header-in-the-heading": (JUDGE, r"\A((?:#[^\n]*\n)?\W*)20", r"\A((?:#[^\n]*)?\W*)20", {"㊼"}),
    "header-without-dot": (JUDGE, HEADER_END, "UTC", {"㊻", "㊼", "㊾"}),
    "header-any-word": (JUDGE, HEADER_END, "UTC(?= ·)", {"㊻", "㊾"}),
    "header-no-verb": (JUDGE, r"(?:(?:пишет|отвечает|передаёт|передает) )?", "", {"㊼", "㊾"}),
    "heading-anywhere": (JUDGE, r'r"^ {0,3}(#{1,6})', r'r"(#{1,6})', {"㊼"}),
    "heading-without-space": (JUDGE, r"(?:[ \t]+(.*))?$", r"(?:[ \t]*(.*))?$", {"㊼", "㊾"}),
    "heading-by-one-space": (JUDGE, r"(?:[ \t]+(.*))?$", r"(?: (.*))?$", {"㊻"}),
    "heading-not-indented": (JUDGE, r'r"^ {0,3}(#{1,6})', r'r"^(#{1,6})', {"㊻"}),
    "heading-indented-by-four": (JUDGE, r'r"^ {0,3}(#{1,6})', r'r"^ {0,4}(#{1,6})', {"㊼"}),
    "heading-of-seven": (JUDGE, r'r"^ {0,3}(#{1,6})', r'r"^ {0,3}(#{1,7})', {"㊼"}),
    "heading-of-five": (JUDGE, r'r"^ {0,3}(#{1,6})', r'r"^ {0,3}(#{1,5})', {"㊻"}),
    "empty-heading-passed": (JUDGE, r"(?:[ \t]+(.*))?$", r"[ \t]+(.*)$", {"㊼"}),
    "code-block-heading": (JUDGE, 'HEADING.finditer(FENCED.sub(lambda m: m[0].replace("#", "x"), text))', "HEADING.finditer(text)", {"㊻", "㊼"}),
    "code-block-open": (JUDGE, r"[ \t]*$|\Z)", r"[ \t]*$)", {"㊼", "㊾"}),
    "code-block-tilde": (JUDGE, r"(?=[^`\n]*$)|~{3,})", r"(?=[^`\n]*$))", {"㊼", "㊾"}),
    "code-block-shorter-fence": (JUDGE, r"^ {0,3}\1[`~]*", r"^ {0,3}[`~]{3,}", {"㊼", "㊾"}),
    "code-block-in-line": (JUDGE, r"(?=[^`\n]*$)", "", {"㊻", "㊾"}),
    "code-block-in-crlf": (JUDGE, r'text.replace("\r", "")', "text", {"㊻"}),
    "neighbour-date-taken": (JUDGE, 'day, [0, *itertools.accumulate(len(s) + 1 for s in sentences)])', "day)", {"㊻", "㊽", "㊾"}),
    "neighbour-date-not-tried": (JUDGE, ", *filter(None, [date_near(plain, m, day)])", "", {"㊻", "㊾"}),
    "neighbour-date-as-yesterday": (JUDGE, "            if n == 1:", "            if n:", {"㊻"}),
    "nested-quote-open": (JUDGE, "    while QUOTED.search(line):", "    for _once in [0]:", {"㊼", "㊾"}),
    "later-date-gap-wrong": (JUDGE, "else begin - hour.end()", "else begin + hour.end()", {"㊾"}),
    "half-a-year-short": (JUDGE, "(day - date).days > 183", "(day - date).days > 182", {"㊾"}),
    "sentence-start-early": (JUDGE, "accumulate(len(s) + 1 for s", "accumulate(len(s) for s", {"㊾"}),
    "semicolon-not-a-cut": (JUDGE, '_ENDED = r"[.!?;]', '_ENDED = r"[.!?]', {"㊾"}),
    "date-ends-the-sentence": (JUDGE, r'r"(?<!\d)" + _ENDED', "_ENDED", {"㊾"}),
    "sentence-starts-with-any-word": (JUDGE, r'[.!?]\s(?=[А-ЯЁA-Z«])"', r'[.!?]\s"', {"㊾"}),
    "bold-hides-the-cut": (JUDGE, r"|[.!?]\*\*\s", "", {"㊾"}),
    "about-from-another-sentence": (JUDGE, ", *cuts[own - 1:own]", "", {"㊾"}),
    "cut-not-before-a-quote": (JUDGE, r"(?=[А-ЯЁA-Z*«])", "(?=[А-ЯЁA-Z*])", {"㊾"}),
    "cut-not-before-bold": (JUDGE, r"(?=[А-ЯЁA-Z*«])", "(?=[А-ЯЁA-Z«])", {"㊾"}),
    "cut-before-any-word": (JUDGE, r"(?=[А-ЯЁA-Z*«])", "", {"㊾"}),
    "verb-too-far": (JUDGE, r"(?=\d)){0,40}?", r"(?=\d)){0,50}?", {"㊾"}),
    "verb-of-the-future": (JUDGE, "|решил|", "|реши|", {"㊾"}),
    "role-of-one-letter": (JUDGE, "[А-ЯЁ]{2}))", "[А-ЯЁ]))", {"㊾"}),
    "code-block-closed-with-spaces": (JUDGE, r"\1[`~]*[ \t]*$", r"\1[`~]*$", {"㊾"}),
    "bold-in-mark": (JUDGE, "[*_]* [*_]*владельца", "_* _*владельца", {"㊻", "㊾"}),
    "underline-in-mark": (JUDGE, "[*_]* [*_]*владельца", r"\** \**владельца", {"㊾"}),
    "bold-only-before-the-owner": (JUDGE, "[*_]* [*_]*владельца", " [*_]*владельца", {"㊾"}),
    "bold-only-after-the-word": (JUDGE, "[*_]* [*_]*владельца", "[*_]* владельца", {"㊻", "㊾"}),
    "underline-before-the-word": (JUDGE, r"(?<![^\W_])(?:слов\w{0,3}|", r"\b(?:слов\w{0,3}|", {"㊾"}),
    "mark-inside-a-word": (JUDGE, r"(?<![^\W_])(?:слов\w{0,3}|", r"(?:слов\w{0,3}|", {"㊼", "㊾"}),
    "mark-short-ending": (JUDGE, r"(?:\w{0,2}|ами))", r"\w{0,2})", {"㊻", "㊾"}),
    "mark-short-ending-of-the-word": (JUDGE, r"(?:слов\w{0,3}|", r"(?:слов\w{0,2}|", {"㊾"}),
    "mark-of-the-one-who-answers": (JUDGE, r"(?:\w{0,2}|ами))", r"\w{0,3})", {"㊾"}),
    "dates-sought-for-each-hour": (JUDGE, "@functools.lru_cache(maxsize=2)\ndef dates_of", "def dates_of", {"㊾"}),
    "blank-line-in-quote": (JUDGE, "for part in BLANK.split(area) for q in", "for part in [area] for q in", {"㊼"}),
    "wide-two-days": (JUDGE, "WIDE_DAYS = dt.timedelta(days=3)", "WIDE_DAYS = dt.timedelta(days=2)", {"㊼"}),
    "wide-four-days": (JUDGE, "WIDE_DAYS = dt.timedelta(days=3)", "WIDE_DAYS = dt.timedelta(days=4)", {"㊼"}),
    "wide-said-always": (JUDGE, 'judge_wide if "wide" in p else judge)', "judge)", {"⑦", "㊽"}),
    "wide-unread-silent": (JUDGE, '(found["unread"] or line.endswith("назови дату"))', 'line.endswith("назови дату")', {"㊽"}),
    "wide-yesterday-silent": (JUDGE, '(found["unread"] or line.endswith("назови дату"))', 'found["unread"]', {"⑦"}),
    "date-asked-by-the-owner": (JUDGE, 'line.endswith("назови дату")', '"назови дату" in line', {"㊽"}),
    "yesterday-under-a-right-hour": (JUDGE, 'if right and not hint.endswith("назови дату"):', "if right:", {"⑦"}),
    "underlined-heading-read": (JUDGE, "    heads = list(HEADING.finditer(",
                                '    text = re.sub(r"(?m)^([^\\n#]+)\\n[=-]{3,}[ \\t]*$", r"# \\1", text)\n    heads = list(HEADING.finditer(', {"㊼"}),
    "header-with-seconds": (JUDGE, r" \d\d:\d\d UTC(?= · ", r" \d\d:\d\d(?::\d\d)? UTC(?= · ", {"㊾"}),
    "header-of-a-bold-hour": (JUDGE, r" \d\d:\d\d UTC(?= · ", r" \d\d:\d\d UTC(?=\W{0,2} · ", {"㊾"}),
    "same-hour-twice": (JUDGE, '(kind == "молча" or found in seen)', '(kind == "молча")', {"㊻"}),
    "other-hour-taken-for-a-repeat": (JUDGE, 'found = line.split("\\n")[0]', 'found = line.split("\\n")[-1]', {"㊻"}),
    "hour-of-the-record-unseen": (JUDGE, r"|(?<=:\d\d)(?:\.\d+)?Z\b", "", {"㊾"}),
    "any-letter-is-a-zone": (JUDGE, r"(?<=:\d\d)(?:\.\d+)?Z\b", r"Z\b", {"㊾"}),
    "any-number-before-the-zone": (JUDGE, r"|(?<=:\d\d)(?:\.", r"|(?<=\d)(?:\.", {"㊾"}),
    "zone-only-after-seconds": (JUDGE, r"(?:\.\d+)?Z\b", r"Z\b", {"㊾"}),
    "zone-only-after-parts-of-a-second": (JUDGE, r"(?:\.\d+)?Z\b", r"(?:\.\d+)Z\b", {"㊾"}),
    "zone-after-three-digits-only": (JUDGE, r"(?:\.\d+)?Z\b", r"(?:\.\d{3})?Z\b", {"㊾"}),
    "open-question-hour-passed": (JUDGE, "if not ZONE.search(plain, m.end(), m.end() + UTC_NEAR):",
                                  'if not ZONE.search(plain, m.end(), m.end() + UTC_NEAR) or "спрошен" in plain[max(0, m.start() - 12):m.start()]:', {"㊻", "㊾"}),
    "one-verb-only": (JUDGE, "(?:выбрал|ответил|сказал|решил|велел|разрешил)", "(?:выбрал)", {"㊻", "㊾"}),
    "wide-not-in-plans": (JUDGE, "return places + wide_places(text, day, source)", "return places + ([] if source else wide_places(text, day, source))", {"⑱"}),
    "wide-mark-in-quotes": (JUDGE, "if about_owner(part)]:", 'if MARK.search(" ".join(part.split()))]:', {"㊼"}),
    "ellipsis-last-piece": (JUDGE, 'max(re.split(r"…|\\.\\.\\.", q), key=len)', 're.split(r"…|\\.\\.\\.", q)[-1]', {"㉗"}),
    "wide-edge-day-lost": (JUDGE, "if span[1] >= edge]", "if span[1] > edge]", {"㊼"}),
    "wide-range-by-start": (JUDGE, "if span[1] >= edge]", "if span[0] >= edge]", {"㊼"}),
    "wide-counted-as-right": (JUDGE, 'or line and (found["unread"]', 'or (found["unread"]', {"㊽"}),
    "same-line-once": (JUDGE, 'if "wide" in place and (kind', 'if (kind', {"②"}),
    "mask-shorter": (JUDGE, '"x" * (len(m[0]) - 2)', '"x" * (len(m[0]) - 3)', {"②", "⑭", "㊾"}),
    "mask-longer": (JUDGE, '"x" * (len(m[0]) - 2)', '"x" * (len(m[0]) - 1)', {"⑭", "㊾"}),
    "first-sign-cut": (JUDGE, "start = max([0] + [m.end()", "start = max([1] + [m.end()", {"②"}),
    "one-place-twice": (JUDGE, "            if bounds in seen:\n", "            if False:\n", {"②"}),
    "neighbour-sentence-in": (JUDGE, "if m.end() <= mark.start()]", "if m.end() < mark.start()]", {"⑥", "㊾"}),
    "note-judged-by-lines": (WRITER, r'if not ("«" in body and re.search(r"UTC|:\d\d(?:\.\d+)?Z\b", body) and "владел" in body.lower()):',
                             'if not any("«" in x and "UTC" in x and "владел" in x.lower() for x in body.splitlines()):', {"㊱"}),
    "note-day-lost": (JUDGE, "if a.day else dt.datetime.now(UTC).date()", "if a.day else dt.date(2100, 1, 1)", {"㊱"}),
    "refusal-not-held": (WRITER, "            if not _hour_reason:\n", "            if False:\n", {"㊱", "㊷"}),
    "body-left": (ASKER, "                tmp.unlink()\n            except OSError:\n                pass\n    # код 1",
                  "                pass\n            except OSError:\n                pass\n    # код 1", {"㊱"}),
    "always-said": (ASKER, "    if r.returncode and not said:\n", "    if not said:\n", {"㊱"}),
    "warning-lost": (ASKER, 'if line.startswith("⚠️")]\n    if r.returncode', 'if r.returncode and line.startswith("⚠️")]\n    if r.returncode',
                     {"㊴"}),
    "reason-below-signature": (WRITER, "args.body.rstrip().rpartition(NEWLINE)", "args.body.rstrip(NEWLINE).rpartition(NEWLINE)", {"㊲"}),
    "reason-always": (WRITER, '            _hour_reason = ""\n', "            pass\n", {"㊲"}),
    "one-folder-known": (ASKER, "(refs_check.CANDIDATES if refs_check", "(refs_check.CANDIDATES[-1:] if refs_check", {"㊷"}),
    "reason-lost": (WRITER, "        if _hour_reason:            #", "        if False:                   #", {"㊲"}),
    "empty-reason-taken": (WRITER, "not (has_note and _hour_reason)", "not has_note", {"㊳"}),
    "crash-as-finding": (ASKER, 'in (ALIEN, NO_WORDS) and "🔴" in r.stdout or', "in (ALIEN, NO_WORDS) or", {"㊴"}),
    "limit-as-refusal": (ASKER, "    except (OSError, subprocess.SubprocessError) as e:\n        return UNCHECKED, f\"⚠️ час",
                         "    except OSError as e:\n        return UNCHECKED, f\"⚠️ час", {"㊵"}),
    "said-other-hour-passes": (JUDGE, 'if counts["вопрос"] or said and counts["мимо"]:', 'if counts["вопрос"]:', {"㊸", "㊹"}),
    "said-minute-before": (JUDGE, "-60 <= (moment - at).total_seconds() < 60 ", "-61 <= (moment - at).total_seconds() < 61 ", {"㊹"}),
    "said-not-before": (JUDGE, '(s - SAID_NEAR, e + SAID_NEAR) if "said" in p', '(s, e + SAID_NEAR) if "said" in p', {"㊸"}),
    "said-not-after": (JUDGE, '(s - SAID_NEAR, e + SAID_NEAR) if "said" in p', '(s - SAID_NEAR, e) if "said" in p', {"㊸"}),
    "said-near-short": (JUDGE, "SAID_NEAR = dt.timedelta(hours=25)", "SAID_NEAR = dt.timedelta(hours=6)", {"㊸"}),
    "said-other-chat-answer": (JUDGE, "(asked or same)[0]", "same[0]", {"㊸"}),
    "said-farthest": (JUDGE, 'key=lambda w: abs(w["at"] - at))', 'key=lambda w: -abs(w["at"] - at))', {"㊸", "㊹"}),
    "said-as-piece": (JUDGE, 'if not forms.isdisjoint(w["whole"])]', 'if any(f in w["text"] for f in forms)]', {"㊹"}),
    "said-mark-kept": (JUDGE, 'RECOMMENDED.sub("", text).rstrip()', "text.rstrip()", {"㊹"}),
    "said-bold-kept": (JUDGE, r'RECOMMENDED = re.compile(r"\*\*|\(', r'RECOMMENDED = re.compile(r"\(', {"㊹"}),
    "said-sign-kept": (JUDGE, 'text = norm(bare(text)).strip(" .…,!")', "text = norm(bare(text))", {"㊹"}),
    "said-finder-note-kept": (JUDGE, 'FINDER_NOTE.sub("", RECOMMENDED.sub("", text).rstrip())', 'RECOMMENDED.sub("", text)', {"㊹"}),
    "said-note-only-at-end": (JUDGE, r"⟩(?=\W{0,9}$)", r"⟩\s*$", {"㊹"}),
    "said-quotes-kept": (JUDGE, "[-1:] in AROUND:", "[-1:] in ():", {"㊹"}),
    "said-comma-as-is": (JUDGE, r'return re.sub(r"\s*,\s*", ", ", text)', "return text", {"㊹"}),
    "said-answer-not-cut": (JUDGE, 'text[asked.end():] if asked else ""', '""', {"㊹"}),
    "said-asked-not-needed": (JUDGE, r'r"\s*[^\w«]{0,9}(?:Вопрос', r'r".*?(?:Вопрос', {"㊹"}),
    "said-question-no-colon": (JUDGE, r'Вопрос\w{0,3}\b(?:«[^«»]*»|[^«»:\n]|\d:\d){0,120}:.*?', "Вопрос.*?", {"㊹"}),
    "said-question-to-quote": (JUDGE, r"Вопрос\w{0,3}\b(?:«[^«»]*»|", r"Вопрос\w{0,3}\b(?:", {"㊹"}),
    "said-any-answer-word": (JUDGE, r'r"Ответ\w{0,3}\b', r'r"Ответ\w*', {"㊹"}),
    "said-answer-to-quote": (JUDGE, r"Ответ\w{0,3}\b(?:«[^«»]*»|", r"Ответ\w{0,3}\b(?:", {"㊹"}),
    "said-place-not-bare": (JUDGE, "    text = bare(text)\n", "", {"㊹"}),
    "said-parts-not-tried": (JUDGE, '(*parts, " · "', '(" · "', {"㊹"}),
    "said-dots-not-tried": (JUDGE, '" · ".join(parts), ', "", {"㊹"}),
    "said-newline-not-a-start": (JUDGE, r":.*?[\n»?.!", r":.*?[»?.!", {"㊹"}),
    "said-field-not-asked": (JUDGE, 'if parts and window["source"] == "поле записи" else', "if parts else", {"㊹"}),
    "said-one-choice-split": (JUDGE, 'asked.get("multiSelect") is False', "False", {"㊹"}),
    "said-lies-not-tried": (JUDGE, 'lies = tool["answers"].get(window["question"], "")', 'lies = ""', {"㊹"}),
    "said-own-note-not-tried": (JUDGE, 'window["note"] or ""', '""', {"㊹"}),
    "said-part-as-written": (JUDGE, 'f in whole(w["text"]) for f in forms', 'f in w["text"] for f in forms', {"㊹"}),
    "said-part-no-place": (JUDGE, "Нужен его ответ целиком: {shown(part)}", "Нужен его ответ целиком", {"㊹"}),
    "said-part-not-named": (JUDGE, "    if part:\n", "    if False:\n", {"㊹"}),
    "said-damaged-as-absent": (JUDGE, '    if found["damaged"]:\n        return', "    if False:\n        return", {"㊺"}),
    "said-unread-as-absent": (JUDGE, '    if found["unread"]:\n        return "нет", f"⚠️ час', '    if False:\n        return "нет", f"⚠️ час', {"㊺"}),
    "said-any-letters": (JUDGE, '.decode("utf-8-sig"),\n', '.decode("utf-8-sig", errors="replace"),\n', {"㊺"}),
    "said-text-limit": (JUDGE, "SAID_LIMIT_S if a.said or a.key else ", "", {"㊺"}),
    "said-asker-hurries": (ASKER, 'timeout=TEXT_LIMIT_S if form == "--file" else SAID_LIMIT_S', "timeout=TEXT_LIMIT_S", {"㊺"}),
    "empty-root-as-read": (JUDGE, '"" if files else f"записей', '"" if base.is_dir() else f"записей', {"㊺"}),
    "always-launched": (WRITER, r'    if not ("«" in body and re.search(r"UTC|:\d\d(?:\.\d+)?Z\b", body) and "владел" in body.lower()):', "    if False:", {"㊶"}),
    "hour-of-the-record-not-launched": (WRITER, r're.search(r"UTC|:\d\d(?:\.\d+)?Z\b", body)', '"UTC" in body', {"㊱"}),
    "straight-quotes-as-chevrons": (JUDGE, r'return re.sub(r"\s+", " ", text.replace("Ё", "Е")', r'return re.sub(r"\s+", " ", re.sub("[«»\"]", "", text).replace("Ё", "Е")', {"⑦"}),
    "date-asked-of-one-hour-only": (JUDGE, 'line.endswith("назови дату")) else', 'line.endswith("назови дату") and len(place["hours"]) == 1) else', {"⑦"}),
    "abbreviation-is-not-an-end": (JUDGE, r'_ENDED = r"[.!?;]\s+', r'_ENDED = r"(?<!\bсм)[.!?;]\s+', {"㊾"}),
    "row-of-dots-is-not-an-end": (JUDGE, r'_ENDED = r"[.!?;]\s+', r'_ENDED = r"(?<!\.\.)[.!?;]\s+', {"㊾"}),
    "number-of-a-point-is-not-a-start": (JUDGE, r'SENTENCE_START = re.compile(r"[.!?]\s', r'SENTENCE_START = re.compile(r"(?<!\s\d)[.!?]\s', {"㊾"}),
    "digit-holds-only-a-dot": (JUDGE, r'SENTENCE_END = re.compile(r"(?<!\d)" + _ENDED)', r'SENTENCE_END = re.compile(r"(?<!\d(?=\.))" + _ENDED)', {"㊾"}),
    "digit-holds-a-bold-end": (JUDGE, r'SENTENCE_END = re.compile(r"(?<!\d)" + _ENDED)', r'SENTENCE_END = re.compile(r"(?<!\d)(?:" + _ENDED + ")")', {"㊾"}),
    "bold-end-only-before-a-letter": (JUDGE, r'|[.!?]\*\*\s"', r'|[.!?]\*\*\s(?=[^\W\d_]|$)"', {"㊾"}),
    "cut-before-an-underline": (JUDGE, "(?=[А-ЯЁA-Z*«])", "(?=[А-ЯЁA-Z*«_])", {"㊾"}),
    "cut-before-a-backtick": (JUDGE, "(?=[А-ЯЁA-Z*«])", "(?=[А-ЯЁA-Z*«`])", {"㊾"}),
    "sentence-starts-after-a-semicolon": (JUDGE, r'SENTENCE_START = re.compile(r"[.!?]\s', r'SENTENCE_START = re.compile(r"[.!?;]\s', {"㊾"}),
    "sentence-starts-after-bold": (JUDGE, r'SENTENCE_START = re.compile(r"[.!?]\s', r'SENTENCE_START = re.compile(r"[.!?](?:\*\*)?\s', {"㊾"}),
    "sentence-starts-with-bold": (JUDGE, r'[.!?]\s(?=[А-ЯЁA-Z«])', r'[.!?]\s(?=[А-ЯЁA-Z«*])', {"㊾"}),
    "paragraph-only-with-its-section": (JUDGE, "for part in BLANK.split(text) if about_owner(part)]",
                                        "for part in BLANK.split(text) if about_owner(part) and not any(part in a for a in areas)]", {"㊾"}),
    "header-under-any-headings": (JUDGE, r"\A((?:#[^\n]*\n)?\W*)20", r"\A((?:#[^\n]*\n)*\W*)20", {"㊼"}),
    "heading-is-a-sentence": (JUDGE, "for para in PARAGRAPH.split(text):", r'for para in PARAGRAPH.split(re.sub(r"(?m)^(#{1,6} [^\n]*)\n", r"\1\n\n", text)):', {"㊾"}),
}


# ═══ ЗАПИСИ ЧАТА ═══════════════════════════════════════════════════════════════════════════════════════════
def moment(at) -> str:
    """«09:28:42» — час дня DAY; «2026-03-09 23:50:00» или datetime — как есть. В записи — с «Z»."""
    text = at.strftime("%Y-%m-%d %H:%M:%S") if isinstance(at, datetime) else at if len(at) > 8 else f"{DAY} {at}"
    return text.replace(" ", "T") + ".123Z"


def line(rec: dict, ascii_only: bool = False) -> str:
    return json.dumps(rec, ensure_ascii=ascii_only, separators=(",", ":"))


def shown(at, call: str, *labels: str, **k) -> str:
    """Окно вопросов показано."""
    options = [{"label": x} for x in (*labels, "Отложить")]
    return line({"type": "assistant", "timestamp": moment(at), "message": {"content": [
        {"type": "tool_use", "name": "AskUserQuestion", "id": call,
         "input": {"questions": [{"question": ASKED, "options": options}]}}]}}, **k)


def chosen(at, call: str, answer: str, *labels: str, **k) -> str:
    """Ответ человека в окне; labels — варианты, если выбран не один."""
    options = [{"label": x} for x in (*(labels or [answer]), "Отложить")]
    return line({"type": "user", "timestamp": moment(at), "message": {"content": [
        {"type": "tool_result", "tool_use_id": call,
         "content": f'Your questions have been answered: "{ASKED}"="{answer}". You can now continue.'}]},
        "toolUseResult": {"questions": [{"question": ASKED, "options": options}],
                          "answers": {ASKED: answer}}}, **k)


def typed(at, text: str, **fields) -> str:
    return line({"type": "user", "timestamp": moment(at), "message": {"content": text}, **fields})


HUMAN = {"origin": {"kind": "human"}}


def window(asked: str, answered: str, label: str = "Сузить до одной", call: str = "call-1", **k) -> list:
    return [shown(asked, call, label, **k), chosen(answered, call, label, **k)]


def chats(where: Path, opened: Path = CONTOUR, **records) -> Path:
    """Записи чатов случая, открытых в каталоге opened: имя чата → строки. Лежат в домашней папке случая, где их кладёт
    Claude Code; у чатов вне самого контура первыми стоят строка без рабочего каталога и строка с ним."""
    folder = where / "home" / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(opened))
    folder.mkdir(parents=True, exist_ok=True)
    head = [] if opened == CONTOUR else [line({"type": "queue-operation"}), line({"type": "attachment", "cwd": str(opened)})]
    for name, lines in records.items():
        (folder / f"{name}-0000-1111.jsonl").write_text("\n".join([*head, *lines]) + "\n", encoding="utf-8", newline="\n")
    return folder


# ═══ ПРОГОНЫ ═══════════════════════════════════════════════════════════════════════════════════════════════
def tool_text(run, name: str) -> str:
    """Текст инструмента рядом с приёмкой — с поломкой, если этот прогон её несёт."""
    return run.broken.get(name) or (HERE / name).read_bytes().decode("utf-8").replace("\r\n", "\n")


def lay(run, folder: Path, *names, **texts) -> Path:
    """Положить инструменты в каталог; paths="…" — своё содержание mezo_paths.py."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        text = texts.get("paths") if name == PATHS and "paths" in texts else tool_text(run, name)
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
    return folder


def judge_dir(run) -> Path:
    folder = run.root / "judge"
    return folder if folder.is_dir() else lay(run, folder, JUDGE, FINDER, PATHS)


def altered(run, name: str, pattern: str, value: str) -> Path:
    """Каталог сверки, где одна её константа заменена."""
    folder = lay(run, run.root / name, JUDGE, FINDER, PATHS)
    text, n = re.subn(pattern, value, tool_text(run, JUDGE))
    if n != 1:
        raise RuntimeError(f"константа «{pattern}» встретилась {n} раз")
    (folder / JUDGE).write_text(text, encoding="utf-8", newline="\n")
    return folder


def place(run, tag: str) -> Path:
    where = run.root / f"judge-{tag}"
    where.mkdir()
    return where


def check(run, where: Path, *args, folder: Path | None = None, contour: str = str(CONTOUR)):
    return kit.run_py((folder or judge_dir(run)) / JUDGE, args, env=run.env(where, MEZO_CONTAINER=contour), cwd=where)


def judge(run, where: Path, text: str, *more, day: str = DAY, **k):
    note = where / "note.md"
    note.write_bytes(text.encode("utf-8"))
    return check(run, where, "--file", note, "--day", day, *more, **k)


def told(checks: list, *runs) -> tuple:
    bad = [name for name, ok in checks if not ok]
    return not bad, "проверено: " + str(len(checks)) if not bad else "не сошлось: " + "; ".join(bad) + "".join(map(kit.tail, runs))


def wants(run, where: Path, texts: list, **k) -> tuple:
    """Тексты одной записи чата: (текст, код, строка в печати). Код None — любой: судится только строка."""
    checks, wrong = [], []
    for text, code, said in texts:
        r = judge(run, where, text, **k)
        here = [(f"«{text}»: код {r.code}, ждали {code}", code is None or r.code == code),
                (f"«{text}»: нет строки «{said}»", said in r.out)]
        checks += here
        if not all(ok for _name, ok in here):
            wrong.append(r)
    return told(checks, *wrong)


# ═══ СЛУЧАИ ПРОВЕРКИ ═══════════════════════════════════════════════════════════════════════════════════════
def case_question(run) -> tuple:
    where = place(run, "question")
    folder = chats(where, alpha=[typed("08:00:00", "начинай", **HUMAN), *window("09:28:42", "09:34:46")])
    r = judge(run, where, f"Выбор владельца {DAY} 09:28 UTC: «Сузить до одной».\n")
    # искатель раскрывает каталог записей: у Temp с коротким именем Windows (N1F27~1.TEM) в печати стоит полное
    address = f"{(folder.resolve() / 'alpha-0000-1111.jsonl').as_posix()}:3"
    kept = where / "tmp" / "find-owner-word"
    return told([(f"код {r.code}", r.code == 1), ("написанный час", "написано 09:28 UTC" in r.out),
                 ("свой временный каталог убран", kept.is_dir() and not any(kept.iterdir())),
                 ("час другого события", "Тогда допиши в то же предложение час ответа" in r.out),
                 ("замена", f"Замена: 09:34:46 UTC ({DAY}), чат alpha-00" in r.out), (f"адрес {address}", address in r.out)], r)


def case_right(run) -> tuple:
    where = place(run, "right")
    chats(where, alpha=window("09:28:42", "09:34:46"))
    return wants(run, where, [("Выбор владельца 09:34 UTC: «Сузить до одной».", 0, "сошлось 1"),
                              ("Владелец выбрал «Сузить до одной» в 09:34:46 UTC.", 0, "сошлось 1"),
                              ("Ответ владельца: «сузить до одной», 09:35 UTC.", 0, "сошлось 1"),
                              ("«Сузить до одной» — выбор владельца 09:34 UTC.", 0, "сошлось 1"),
                              ("По слову владельца и выбору владельца 09:34 UTC: «Сузить до одной».", 0, "сошлось 1 "),
                              ("Выбор владельца 09:34 UTC: «Сузить до одной». Ответ владельца, 09:34 UTC: «Сузить до одной».", 0, "сошлось 2 ")])


def case_by(run) -> tuple:
    where = place(run, "by")
    chats(where, alpha=window("09:28:42", "09:34:46"))
    return wants(run, where, [("Выбор владельца к 11:00 UTC: «Сузить до одной».", 0, "сошлось 1"),
                              ("Выбор владельца ≤11:00 UTC: «Сузить до одной».", 0, "сошлось 1"),
                              (f"Выбор владельца не позже {DAY} 11:00 UTC: «Сузить до одной».", 0, "сошлось 1"),
                              ("Выбор владельца к 15:45 UTC: «Сузить до одной».", None, "сошлось 0")])


def case_about(run) -> tuple:
    where = place(run, "about")
    chats(where, alpha=window("09:00:10", "09:40:00"))
    return wants(run, where, [("Выбор владельца ≈09:30 UTC: «Сузить до одной».", 0, "сошлось 1"),
                              ("Выбор владельца около 09:50 UTC: «Сузить до одной».", 0, "сошлось 1"),
                              ("Выбор владельца ≈09:05 UTC: «Сузить до одной».", 1, "Замена: 09:40:00 UTC"),
                              ("Выбор владельца ≈10:00 UTC: «Сузить до одной».", None, "сошлось 0")])


def case_by_question(run) -> tuple:
    where = place(run, "by-question")
    chats(where, alpha=window("20:05:12", "20:30:30"))
    return wants(run, where, [("Выбор владельца к 20:05 UTC: «Сузить до одной».", 1, "Замена: 20:30:30 UTC")])


def case_both(run) -> tuple:
    where = place(run, "both")
    chats(where, alpha=window("09:28:42", "09:34:46"))
    return wants(run, where, [("Выбор владельца «Сузить до одной»: вопрос показан в 09:28 UTC, ответ в 09:34 UTC.", 0, "сошлось 1"),
                              ("Выбор владельца «Сузить до одной» — 09:34, записка в 09:50 UTC.", 0, "сошлось 1"),
                              ("Записка в 09:34 UTC. Выбор владельца 09:28 UTC: «Сузить до одной».", 1, "Замена: 09:34:46 UTC")])


def case_midnight(run) -> tuple:
    where = place(run, "midnight")
    chats(where, alpha=[*window("2026-03-09 23:40:10", "2026-03-09 23:59:30"), *window("09:28:42", "09:34:46", "Расширить до трёх", "call-2"),
                         *window("08:00:10", "08:05:30", "да» и «нет, так", "call-3")])
    return wants(run, where, [("Слово владельца 08:05 UTC: «да\" и \"нет, так».", 2, "нет в записях чатов"),
                              ("Слово владельца есть. Получено в 23:40 UTC: «Сузить до одной». Второе в 09:34 UTC: «Расширить до трёх».", 0,
                               "2026-03-09 23:59:30 UTC; назови дату"),
                              ("Выбор владельца: «Сузить до одной», 23:40 UTC, и «Расширить до трёх», 09:34 UTC.", 0,
                               "2026-03-09 23:59:30 UTC; назови дату"),
                              ("Выбор владельца 23:59 UTC: «Сузить до одной».", 0, "сошлось 1"),
                              ("Выбор владельца 23:40 UTC: «Сузить до одной».", 0, "2026-03-09 23:59:30 UTC; назови дату"),
                              ("Выбор владельца 23:40 UTC: «Сузить\n  до одной».", 0, "целиком 1 — сошлось 0 · назван час вопроса 0 · не сошлось ни с чем 1 "),
                              ("Слово владельца есть. Получено в 23:40 UTC. Дословно: «Сузить до одной».", 0, "2026-03-09 23:59:30 UTC; назови дату"),
                              ("Слово владельца есть. Получено в 23:59 UTC. Дословно: «Сузить до одной».", 0, "целиком 1 — сошлось 0 · назван час вопроса 0 · не сошлось ни с чем 0"),
                              ("Выбор владельца 24:00 UTC: «Сузить до одной».", 0, "сошлось 1"),
                              ("Выбор владельца 23:59 UTC: «Беру».", 2, "цитаты «Беру» нет в записях чатов")])


def case_no_quote(run) -> tuple:
    where = place(run, "no-quote")
    chats(where, alpha=window("09:28:42", "09:34:46"))
    return wants(run, where, [("Выбор владельца 09:34 UTC: «Расширить до трёх».", 2,
                               UNCHECKED + "цитаты «Расширить до трёх» нет в записях чатов своего контура: просмотрено файлов 1, строк 2")])


def case_two_chats(run) -> tuple:
    where = place(run, "two-chats")
    chats(where, alpha=window("20:36:29", "20:55:06", "Привяжи сама"),
          beta=[shown("20:38:00", "call-2", "Привяжи сама"), chosen("20:41:00", "call-2", "Отложить")])
    return wants(run, where, [("Выбор владельца 20:36 UTC: «Привяжи сама».", 0, "в двух чатах, чей это час — не различить")])


def case_two_answers(run) -> tuple:
    where = place(run, "two-answers")
    chats(where, alpha=window("10:00:05", "10:20:00"), beta=window("09:40:00", "10:00:30", call="call-2"))
    return wants(run, where, [("Выбор владельца 10:00 UTC: «Сузить до одной».", 0, "сошлось 1")])


def case_damaged(run) -> tuple:
    where = place(run, "damaged")
    lost = chosen("09:50:00", "call-9", "Расширить до трёх")[:-40]
    empty = line({"type": "user", "timestamp": moment("09:00:00"), "message": None, "note": "Сузить до одной", **HUMAN})
    strange = line({"type": "assistant", "timestamp": moment("09:00:00"), "message": {"content": [
        {"type": "tool_use", "name": "AskUserQuestion", "id": "call-8", "input": "Сузить до одной"}]}})
    chats(where, alpha=[lost, empty, strange, *window("09:28:42", "09:34:46")])
    return wants(run, where, [("Выбор владельца 09:28 UTC: «Сузить до одной».", 1, "alpha-0000-1111.jsonl:5"),
                              ("Выбор владельца 09:50 UTC: «Расширить до трёх».", 2, "не разобрано повреждённых строк: 2")])


def case_crlf(run) -> tuple:
    where = place(run, "crlf")
    chats(where, alpha=window("09:28:42", "09:34:46"))
    crlf = "# Записка\r\n\r\nВот выбор\r\nвладельца 09:28 UTC: «Сузить\r\nдо одной».\r\n\r\nДальше.\r\n"
    return wants(run, where, [(text, 1, "Замена: 09:34:46 UTC") for text in (
        crlf, crlf.replace("\r\n", "\r\r\n"), "- Выбор\n  владельца 09:28 UTC: «Сузить\n  до одной».\n",
        "Владелец 10.03 в 09:28 UTC выбрал «Сузить до одной».")]
                 + [("- Выбор\n  владельца 10:50 UTC: «Сузить\n  до одной».\n", 0, "не сошлось ни с чем 1")])


def case_escaped(run) -> tuple:
    where = place(run, "escaped")
    chats(where, alpha=window("09:28:42", "09:34:46", ascii_only=True))
    return wants(run, where, [("Выбор владельца 09:28 UTC: «Сузить до одной».", 1, "Замена: 09:34:46 UTC")])


def case_inside_quote(run) -> tuple:
    where = place(run, "inside")
    chats(where, alpha=window("09:28:42", "09:34:46", "Всё сразу. К 07:15 UTC 2026-03-02, не позже"))
    return wants(run, where, [
        ("Выбор владельца — «Все **сразу**. К 07:15 UTC 2026-03-02, не позже (Рекомендую)», 09:28 UTC.", 1, "Замена: 09:34:46 UTC"),
        ("Выбор владельца, 09:34 UTC:\n> «Всё сразу. К 07:15 UTC\n> 2026-03-02, не позже»\n", 0, "сошлось 1"),
        ("«Первое», «Второе», «Третье» — так было. «Всё сразу. К 07:15 UTC 2026-03-02, не позже» — выбор владельца 09:34 UTC.", 0, "сошлось 1"),
        ("«Первое», «Второе», «Третье» — так было. Выбор владельца 09:34 UTC: «Всё сразу. К 07:15 UTC 2026-03-02, не позже». Дальше.", 0,
         "сошлось 1")])


def case_typed(run) -> tuple:
    where = place(run, "typed")
    queued = {"type": "attachment", "timestamp": moment("11:00:20"), "attachment": {
        "type": "queued_command", "prompt": "бери вторую", "commandMode": "prompt", **HUMAN}}
    chats(where, alpha=[typed("10:15:30", "делай первую, и побыстрее", **HUMAN), line(queued),
                        typed("12:00:00", "просил третью", origin={"kind": "task-notification"}, sender="human"),
                        typed("13:00:10", '<scheduled-task name="x">сверь ленту</scheduled-task>', **HUMAN),
                        *window("14:00:05", "14:10:05")])
    return wants(run, where, [("Слово владельца 10:15 UTC: «делай первую».", 0, "сошлось 1"),
                              ("Слово владельца 11:00 UTC: «бери вторую».", 0, "сошлось 1"),
                              ("Слово владельца 12:00 UTC: «просил третью».", 2, "нет в записях чатов"),
                              ("Слово владельца 13:00 UTC: «сверь ленту».", 2, "нет в записях чатов"),
                              (f"Слово владельца 14:10 UTC: «{ASKED}».", 2, "нет в записях чатов")])


def case_nothing(run) -> tuple:
    where = place(run, "nothing")       # записей у случая нет: открой проверка записи, вышел бы код 2
    return wants(run, where, [(text, 0, "ИТОГО: мест со словом владельца, цитатой и часом 0: судить нечего") for text in (
        "Выбор владельца 09:28 UTC: сузить до одной.", "Роль ответила «Сузить до одной» в 09:28 UTC.",
        "Выбор владельца: «Сузить до одной».", "Выбор владельца в 09:28: «Сузить до одной».",
        "Выбор владельца 09:28 UTC: «Да».", "Выбор владельца 09:28 UTC: «Нет».", "Выбор владельца 09:28 UTC: «Сузить\n\nдо одной».")])


def case_big_record(run) -> tuple:
    where = place(run, "big")
    filler = "x" * (1 << 20)
    start = datetime(2026, 3, 5, 15, tzinfo=timezone.utc)
    days = [typed(start + timedelta(hours=8 * n), filler) for n in range(32)]     # с 5 по 15 марта, 32 МБ
    asked, answer = window("09:28:42", "21:34:46")
    chats(where, alpha=[*days[:15], asked, days[15], answer, *days[16:]])        # вопрос — во втором куске, ответ — в третьем
    result = wants(run, where, [("Выбор владельца 09:28 UTC: «Сузить до одной».", 1, "alpha-0000-1111.jsonl:18 "),
                                ("Выбор владельца 21:34 UTC: «Сузить до одной».", 0, "сошлось 1")])
    shutil.rmtree(where / "home")
    return result


def case_folders(run) -> tuple:
    where = place(run, "folders")
    chats(where, alpha=window("09:28:42", "09:34:46"))
    text = f"Выбор владельца {DAY} 09:28 UTC: «Сузить до одной»."
    plans, empty = where / "plans", where / "empty"
    (plans / "deep").mkdir(parents=True)
    empty.mkdir()
    (plans / "note.txt").write_text(text, encoding="utf-8")
    (plans / "good.md").write_text(text.replace("09:28", "09:34"), encoding="utf-8")
    old = plans / "deep" / "old.md"
    old.write_text(text, encoding="utf-8")
    os.utime(old, (time.time() - 5 * 86400,) * 2)
    dated, lost = where / "dated", where / "many"
    for folder in (dated, lost):
        folder.mkdir()
    (dated / "plan.md").write_text(text.replace(f"{DAY} ", ""), encoding="utf-8")
    os.utime(dated / "plan.md", (datetime(2026, 3, 10, 12, tzinfo=timezone.utc).timestamp(),) * 2)
    apart = where / "apart"
    apart.mkdir()
    (apart / "plan.md").write_text("## Слово владельца\n\nОтвет получен 09:28 UTC.\n\n- «Сузить до одной».\n", encoding="utf-8")
    os.utime(apart / "plan.md", (datetime(2026, 3, 10, 12, tzinfo=timezone.utc).timestamp(),) * 2)
    split = check(run, where, "--dir", apart, "--days", 9999)
    for n in range(6):
        (lost / f"{n}.md").write_text(text.replace("Сузить до одной", "Расширить до трёх"), encoding="utf-8")
    day, many = check(run, where, "--dir", dated, "--days", 9999), check(run, where, "--dir", lost)
    clean = check(run, where, "--dir", plans, "--dir", empty)
    wide = check(run, where, "--dir", plans, "--days", 9)
    none = check(run, where, "--dir", empty, "--dir", where / "lost")
    return told([(f"код {clean.code}: старый файл не судится", clean.code == 0),
                 ("счёт по каталогам", f"ℹ️ судила файлов *.md, менявшихся за 3 сут.: 1 ({plans.as_posix()} — 1 · "
                                       f"{empty.as_posix()} — 0)" in clean.out),
                 (f"код {wide.code}: за 9 суток найден", wide.code == 1 and f"🔴 {old.as_posix()}: написано 09:28 UTC" in wide.out),
                 (f"код {none.code}: пустой каталог", none.code == 0 and "⚠️ судить нечего — файлов *.md" in none.out),
                 ("пропавший каталог назван", f"⚠️ каталога нет, судить в нём нечего: {where / 'lost'}" in none.out),
                 (f"код {day.code}: день без даты — день файла", day.code == 1),
                 (f"код {split.code}: в плане час и слова в соседних предложениях",
                  split.code == 1 and f"🔴 {(apart / 'plan.md').as_posix()}: написано 09:28 UTC" in split.out),
                 (f"код {many.code}: пять «⚠️» строками, шестое — числом", many.code == 2 and many.out.count("⚠️ ") == 6
                  and f"⚠️ {(lost / '0.md').as_posix()}: час слова" in many.out and "⚠️ и ещё таких мест: 1" in many.out)],
                clean, wide, none, day, split, many)


def case_unread(run) -> tuple:
    where = place(run, "unread")
    text = "Выбор владельца 09:28 UTC: «Сузить до одной»."
    none = judge(run, where, text, "--root", where / "lost")
    folder = chats(where, alpha=window("09:28:42", "09:34:46"))
    slow = judge(run, where, text, folder=altered(run, "judge-hasty", r"\bFILE_LIMIT_S = \d+", "FILE_LIMIT_S = 0.01"))
    (folder / "beta.jsonl").mkdir()          # каталог вместо файла: открыть его нельзя ни на одной системе
    shut = judge(run, where, text)
    right = judge(run, where, text.replace("09:28", "09:34"))
    return told([(f"каталога нет: код {none.code}", none.code == 2 and UNCHECKED + "записей чатов нет: " in none.out),
                 (f"предел: код {slow.code}", slow.code == 2 and UNCHECKED + "записи чатов не прочитаны за 0.01 с" in slow.out),
                 (f"не читается: код {shut.code}", shut.code == 2 and "не прочитано файлов записей: 1, первый: " in shut.out
                  and "beta.jsonl" in shut.out), (f"но верный час сошёлся: код {right.code}", right.code == 0)], none, slow, shut, right)


def case_call(run) -> tuple:
    where = place(run, "call")
    chats(where, alpha=window("09:28:42", "09:34:46"))
    bare = check(run, where)
    text = "Выбор владельца 09:28 UTC: «Расширить до трёх»."
    soft = judge(run, where, text, "--unjudged-ok")
    found = judge(run, where, text.replace("Расширить до трёх", "Сузить до одной"), "--unjudged-ok")
    return told([(f"без цели код {bare.code}", bare.code == 2 and "⛔ отказ: назови, что судить: --file" in bare.err),
                 (f"с ключом код {soft.code}", soft.code == 0 and UNCHECKED in soft.out),
                 (f"находку ключ не прячет: код {found.code}", found.code == 1)], bare, soft, found)


ALONE = "нет в записях чатов своего контура: просмотрено файлов 1, строк 2,"      # прочитан один свой чат, и только он


def case_neighbour(run) -> tuple:
    where = place(run, "neighbour")
    chats(where, alpha=window("08:28:42", "08:34:46", "Начать"))
    folder = chats(where, CONTOUR.with_name("neighbour"), beta=window("09:28:42", "09:34:46"))
    (folder / "shut.jsonl").mkdir()     # открой проверка каталог соседа — сказала бы «не прочитано»
    text = "Выбор владельца 09:34 UTC: «Сузить до одной»."
    own, named = judge(run, where, text), judge(run, where, text, "--root", folder)
    return told([(f"код {own.code}", own.code == 2), ("прочитан только свой чат", ALONE in own.out),
                 ("подсказано, где искать", "по записям всех проектов ищет find-owner-word.py" in own.out),
                 (f"--root: код {named.code}", named.code == 0 and "сошлось 1" in named.out)], own, named)


def case_same_start(run) -> tuple:
    where = place(run, "same-start")
    chats(where, alpha=window("08:28:42", "08:34:46", "Начать"))
    chats(where, CONTOUR.with_name("contour-deep"), beta=window("09:28:42", "09:34:46"))
    return wants(run, where, [("Выбор владельца 09:34 UTC: «Сузить до одной».", 2, ALONE)])


def case_deeper(run) -> tuple:
    where = place(run, "deeper")
    chats(where, CONTOUR.with_name("contour-deep"), alpha=window("09:29:00", "09:40:00"))
    own = str(CONTOUR / "deep")         # буква диска в записи бывает и строчной
    chats(where, Path(own[0].lower() + own[1:]), beta=window("09:28:42", "09:34:46"))
    return wants(run, where, [("Выбор владельца 09:28 UTC: «Сузить до одной».", 1, "beta-0000-1111.jsonl:4 ")])


def case_no_own(run) -> tuple:
    where = place(run, "no-own")
    text = "Выбор владельца 09:34 UTC: «Сузить до одной»."
    none = judge(run, where, text)
    for name in ("neighbour", "contour-deep"):
        chats(where, CONTOUR.with_name(name), alpha=window("09:28:42", "09:34:46"))
    foreign, lost = judge(run, where, text), judge(run, where, text, contour="")
    said = UNCHECKED + "своих записей нет: в "
    # временная папка внутри настоящего контура: поиск вверх находит его, и «контур не найден» здесь не показать
    above = [p for p in judge_dir(run).parents if (p / ".mezosync" / "mezosync.db").is_file()]
    ok, detail = told([(f"записей нет вовсе: код {none.code}", none.code == 2 and said in none.out),
                       (f"есть только чужие: код {foreign.code}", foreign.code == 2 and said in foreign.out),
                       (f"контур не найден: код {lost.code}", bool(above) or lost.code == 2
                        and UNCHECKED + "чьи записи читать, неизвестно: " in lost.out)], none, foreign, lost)
    return ok, detail + (f" · «контур не найден» не судилось: временная папка лежит в контуре {above[0]}" if above else "")


def case_close(run) -> tuple:
    where = place(run, "close")
    chats(where, alpha=window("09:28:42", "09:31:50"))
    return wants(run, where, [("Выбор владельца 09:28 UTC: «Сузить до одной».", 1, "Замена: 09:31:50 UTC"),
                              ("Выбор владельца 09:34 UTC: «Сузить до одной».", 0, "не сошлось ни с чем 1")])


def case_yearless(run) -> tuple:
    where = place(run, "yearless")
    chats(where, alpha=[*window("2025-12-31 09:28:42", "2025-12-31 09:34:46", call="call-0"),
                        *window("2026-03-05 09:28:42", "2026-03-05 09:34:46")])
    now = judge(run, where, "Выбор владельца 05.03 в 09:28 UTC: «Сузить до одной».")
    past = judge(run, where, "Выбор владельца 31.12 в 09:28 UTC: «Сузить до одной».", day="2026-01-02")
    return told([(f"05.03: код {now.code}", now.code == 1 and "09:34:46 UTC (2026-03-05)" in now.out),
                 (f"31.12: код {past.code}", past.code == 1 and "09:34:46 UTC (2025-12-31)" in past.out)], now, past)


def case_ellipsis(run) -> tuple:
    where = place(run, "ellipsis")
    chats(where, alpha=window("09:28:42", "09:34:46", "Сузить до одной, а потом сразу начать"))
    return wants(run, where, [("Выбор владельца 09:28 UTC: «Сузить… а потом сразу начать».", 1, "Замена: 09:34:46 UTC"),
                              ("Выбор владельца 09:34 UTC: «Сузить до одной, а потом …».", 0, "сошлось 1")])


def case_several(run) -> tuple:
    where = place(run, "several")
    labels = ("Первую половину", "Вторую половину")
    chats(where, alpha=[shown("09:28:42", "call-1", *labels), chosen("09:34:46", "call-1", ", ".join(labels), *labels)])
    return wants(run, where, [("Выбор владельца 09:28 UTC: «Первую половину, Вторую половину».", 1, "Замена: 09:34:46 UTC")])


def case_two_words(run) -> tuple:
    where = place(run, "two-words")
    chats(where, alpha=[*window("09:28:42", "09:34:46"), typed("11:00:20", "бери вторую", **HUMAN)])
    both = "Слово владельца 09:28 UTC, выбор окном «Сузить до одной»; и его слово 11:00 UTC «бери вторую»."
    return wants(run, where, [(both, 1, "Замена: 09:34:46 UTC"), (both.replace("09:28", "09:34"), 0, "сошлось 1"),
                              ("Выбор владельца 09:34 UTC: «Сузить до одной», а в 09:28 UTC программа сказала «всё готово».", 0,
                               "сошлось 1"),
                              ("Выбор владельца 09:34 UTC: «Сузить до одной», потом его же «бери вторую».", 0, "сошлось 1"),
                              ("Выбор владельца 09:34 UTC: «Сузить до одной», потом «бери вторую», записка в 15:00 UTC.", 0, "сошлось 1")])


def case_same_name(run) -> tuple:
    where = place(run, "same-name")
    own, foreign = Path("/атлас").resolve(), Path("/орион").resolve()
    chats(where, own, alpha=window("09:28:42", "09:34:46"))
    chats(where, foreign, beta=window("09:28:42", "09:40:00", "Расширить до трёх"))
    return wants(run, where, [("Выбор владельца 09:28 UTC: «Сузить до одной».", 1, "alpha-0000-1111.jsonl:4 "),
                              ("Выбор владельца 09:28 UTC: «Расширить до трёх».", 2, "нет в записях чатов")], contour=str(own))


OLD_PATHS = "import os\nfrom pathlib import Path\n\n\ndef container_root(_file=None):\n    return Path(os.environ['MEZO_CONTAINER'])\n"


def case_two_folders(run) -> tuple:
    where = place(run, "two-folders")
    chats(where, alpha=window("09:28:42", "09:34:46"))
    new, second = where / "a" / ".mezosync", where / "b"
    lay(run, new / "scripts", JUDGE, PATHS)
    lay(run, where / "a" / "tools", FINDER)
    (new / "local").mkdir()
    (new / "local" / "paths.json").write_text('{"prototype_install_dir": "tools"}', encoding="utf-8")
    lay(run, second / ".mezosync" / "scripts", FINDER)
    lay(run, second / "tools", JUDGE, PATHS)
    old = lay(run, where / "old", JUDGE, FINDER, PATHS, paths=OLD_PATHS)
    runs = [judge(run, where, "Выбор владельца 09:28 UTC: «Сузить до одной».", folder=folder)
            for folder in (new / "scripts", second / "tools", old)]
    return told([(f"{name}: код {r.code}", r.code == 1) for name, r in zip(
        ("искатель во втором каталоге", "искатель в scripts", "прежний mezo_paths.py"), runs)], *(r for r in runs if r.code != 1))


def case_fallen(run) -> tuple:
    where = place(run, "fallen")
    rootless = "import types\n\n\ndef local_path(*_a):\n    return types.SimpleNamespace(path=None)\n"
    folder = lay(run, where / "judge", JUDGE, FINDER, PATHS, paths=rootless)
    text = "Выбор владельца 09:28 UTC: «Сузить до одной»."
    chats(where, alpha=window("09:28:42", "09:34:46"))
    torn = altered(run, "judge-torn", r'seen\["files"\] \+= 1\n', 'raise ValueError("беда")\n')
    early = wants(run, where, [(text, 2, "has no attribute 'container_root'")], folder=folder)
    return early if not early[0] else wants(run, where, [(text, 2, "/alpha-0000-1111.jsonl: ValueError: беда")], folder=torn)


def case_stamped(run) -> tuple:
    where = place(run, "stamped")
    chats(where, alpha=window("09:28:42", "09:34:46"))
    text = "Выбор владельца 09:28 UTC: «Сузить до одной»."
    return wants(run, where, [(f"{text}\n— COORD {DAY} 09:34 UTC\n", 1, "Замена: 09:34:46 UTC"),
                              (f"{text[:-1]}\n— COORD {DAY} 09:34 UTC\n", 1, "Замена: 09:34:46 UTC"),
                              (f"# [COORD 09:34 UTC] итог\n{text}\n", 1, "Замена: 09:34:46 UTC")])


def case_late_answer(run) -> tuple:
    where = place(run, "late-answer")
    chats(where, alpha=window("2026-03-07 09:28:42", "2026-03-10 09:34:46"))
    return wants(run, where, [("Выбор владельца 2026-03-07 09:28 UTC: «Сузить до одной».", 2, "нет в записях чатов")])


def case_blank_piece(run) -> tuple:
    where = place(run, "blank-piece")
    asked, answer = window("09:28:42", "10:20:00")
    before = [typed(f"2026-03-0{n} 12:00:00", "x" * 30000) for n in (6, 7, 8, 9)]
    chats(where, alpha=[*before, asked, typed("10:00:00", "x" * 1_000_000), answer, typed("2026-03-13 12:00:00", "x" * 30000)])
    tight = altered(run, "judge-tight", r"\bPIECE = 8 \* 1024 \* 1024", "PIECE = 64 * 1024")
    return wants(run, where, [("Выбор владельца 09:28 UTC: «Сузить до одной».", 1, "alpha-0000-1111.jsonl:7 ")], folder=tight)


FOUND = "🔴 "                            # с неё начинается каждая находка


def case_wide(run) -> tuple:
    where = place(run, "wide")
    chats(where, alpha=[*window("2026-03-09 22:50:12", "2026-03-09 23:10:46", "Вернуть прежний вид", call="call-3"),
                        *window("09:28:42", "09:34:46"), *window("10:28:42", "10:31:46", "Расширить до трёх", call="call-2")])
    rest = "\n\nОтвет получен 09:28 UTC.\n\n«Сузить до одной»\n"
    code = "\n\n```bash\n# сверка\npython check.py\n```" + rest
    texts = ["## Слово владельца\n\nОтвет получен 09:28 UTC.\n\n- «Сузить до одной».\n",
             "## Слово владельца\n\n### Когда\n\n09:28 UTC\n\n### Что\n\n«Сузить до одной»\n\n## Дальше\n",
             "Слово владельца получено в 09:28 UTC. Дословно: «Сузить до одной».\n",
             "Окно закрыто в 09:28 UTC.\nТам был выбор\n  владельца: «Сузить до одной».\n",
             "## Ответ владельца\n\nВыбор владельца 09:28 UTC: «Сузить до одной».\n",
             "Слово владельца спрошено в 09:28 UTC. Дословно: «Сузить до одной».\n",
             "## Владелец ответил\n\nВ 09:28 UTC.\n\n«Сузить до одной»\n",
             "Час — 09:28 UTC. План от 2026-02-10. Слово владельца: «Сузить до одной».\n",
             "Час — 09:28 UTC.\n- план от 2026-02-10\n- слово владельца: «Сузить до одной»\n",
             f"{DAY} 09:28 UTC · выбор владельца. Дословно: «Сузить до одной».\n",
             *(head + rest for head in ("## Слово  владельца", "##\tСлово **владельца**", "   ## Слово\u00a0владельца", "###### Слово владельца",
                                        "## Решено ответами владельца")),
             "## Слово владельца" + code, (code[2:-len(rest)] + "\n\n## Слово владельца" + rest).replace("\n", "\r\n"), "```x``` в строке\n\n## Слово владельца" + rest,
             *(f"Владелец {verb} в 09:28 UTC. Дословно: «Сузить до одной».\n" for verb in ("выбрал", "ответил", "сказал", "решил", "велел", "разрешил"))]
    runs = [judge(run, where, text) for text in texts]
    both = judge(run, where, texts[2] + "\nСлово владельца получено в 10:28 UTC. Дословно: «Расширить до трёх».\n")
    named = judge(run, where, "## Слово владельца 2026-03-09\n\nПолучено в 22:50 UTC.\n\nДословно: «Вернуть прежний вид».\n")
    return told([(f"«{text}»: код {r.code}, находок {r.out.count(FOUND)}", r.code == 1 and r.out.count(FOUND) == 1
                  and "Замена: 09:34:46 UTC" in r.out) for text, r in zip(texts, runs)]
                + [(f"день назван в заголовке, час — ниже: код {named.code}", named.code == 1 and "Замена: 23:10:46 UTC (2026-03-09)" in named.out)]
                + [("два абзаца, в каждом свой час вопроса, — две находки", both.code == 1 and both.out.count(FOUND) == 2
                    and "Замена: 09:34:46 UTC" in both.out and "Замена: 10:31:46 UTC" in both.out)],
                *(r for r in runs if r.code != 1), named, both)


def case_wide_edges(run) -> tuple:
    where = place(run, "wide-edges")
    old, older = window("2026-03-07 09:28:42", "2026-03-07 09:34:46"), window("2026-03-06 09:28:42", "2026-03-06 09:34:46", "Расширить", call="call-2")
    night, late = window("2026-03-07 00:00:20", "2026-03-07 00:05:30", "Отложить", call="call-4"), window(
        "2026-03-06 23:55:20", "2026-03-07 00:20:30", "Вернуть как было", call="call-5")
    chats(where, alpha=[*older, *late, *night, *old, *window("09:28:42", "09:34:46", "Оставить обе", call="call-3")])
    hour = "Ответ получен 09:28 UTC: «Оставить обе».\n"
    return wants(run, where, [
        (f"## Слово владельца\n\nЕсть.\n\n## Другое\n\n{hour}", 0, "судить нечего"),
        (f"### Слово владельца\n\nЕсть.\n\n## Другое\n\n{hour}", 0, "судить нечего"),
        (f"## Разбор «слова владельца»\n\n{hour}", 0, "судить нечего"),
        (f"Слово владельца есть.\n\n{hour}", 0, "судить нечего"),
        (f"Разбор «слова владельца» кончен. {hour}", 0, "судить нечего"),
        (f"Раздел ## Слово владельца готов.\n\n{hour}", 0, "судить нечего"),
        (f"#12 — слово владельца.\n\n{hour}", 0, "судить нечего"),
        (f"####### Слово владельца\n\n{hour}", 0, "судить нечего"),
        (f"    ## Слово владельца\n\n{hour}", 0, "судить нечего"),
        (f"## Слово владельца\n\nЕсть.\n\n##\n\n{hour}", 0, "судить нечего"),
        (f"Слово владельца\n===============\n\n{hour}", 0, "судить нечего"),
        (f"```\n# слово владельца\n```\n\n{hour}", 0, "судить нечего"),
        (f"~~~\n# слово владельца\n~~~\n\n{hour}", 0, "судить нечего"),
        (f"````\n```\n# слово владельца\n````\n\n{hour}", 0, "судить нечего"),
        (f"```\nблок не закрыт\n# слово владельца\n\n{hour}", 0, "судить нечего"),
        (f"Условия владельца есть. {hour}", 0, "судить нечего"),
        (f"Разбор «слова владельца и «моего»» кончен. {hour}", 0, "судить нечего"),
        ("Слово владельца: «Оставить обе». Прежде: «выбор 09:28 UTC: «Оставить»».\n", 0, "судить нечего"),
        ("## Слово владельца\n\n09:28 UTC\n\n«Оставить\n\nобе»\n", 0, "судить нечего"),
        ("## Слово владельца\n\n«начато\n\nВ 09:28 UTC.\n\nкончено»\n\n«Оставить обе»\n", 0, "судить нечего"),
        ("Слово владельца: «Оставить обе», прежде «выбор 09:28 UTC: «Оставить»».\n", 0, "судить нечего"),
        (f"🕐 {DAY} 09:28 UTC · COORD\nСлово владельца: «Оставить обе».\n", 0, "судить нечего"),
        (f"🕐 {DAY} 09:28 UTC · отвечает **COORD**\nСлово владельца: «Оставить обе».\n", 0, "судить нечего"),
        (f"# Слово владельца {DAY} 09:28 UTC · COORD\n\n«Оставить обе».\n", 1, "Замена: 09:34:46 UTC"),
        (f"# Итог\n## Слово владельца\n{DAY} 09:28 UTC · COORD\n\nДословно: «Оставить обе».\n", 1, "Замена: 09:34:46 UTC"),
        (f"# Слово владельца 09:28 UTC: «Оставить обе»\n🕐 {DAY} 09:40 UTC · COORD\n", 1, "Замена: 09:34:46 UTC"),
        (f"Слово владельца есть.\n{DAY} 09:28 UTC · COORD получил ответ. Дословно: «Оставить обе».\n", 1, "Замена: 09:34:46 UTC"),
        (f"{DAY} 09:28 UTC — слово владельца. Дословно: «Оставить обе».\n", 1, "Замена: 09:34:46 UTC"),
        (f"Итог.\n\nСлово владельца, {DAY} 09:28 UTC · COORD. Дословно: «Оставить обе».\n", 1, "Замена: 09:34:46 UTC"),
        (f"🕐 {DAY} 09:28 UTC · COORD\nСлово владельца получено. Дословно: «Оставить обе».\n", 0, "судить нечего"),
        (f"# Итог\n\n🕐 {DAY} 09:28 UTC · COORD\nСлово владельца получено. Дословно: «Оставить обе».\n", 0, "судить нечего"),
        ("Слово владельца получено 2026-03-07 09:28 UTC. Дословно: «Сузить до одной».\n", 1, "Замена: 09:34:46 UTC (2026-03-07)"),
        ("Слово владельца получено 2026-03-06 09:28 UTC. Дословно: «Расширить».\n", 0, "судить нечего"),
        ("Слово владельца получено 2026-03-07 00:00 UTC. Дословно: «Отложить».\n", 1, "Замена: 00:05:30 UTC (2026-03-07)"),
        ("Слово владельца получено 2026-03-06 23:50–00:10 UTC. Дословно: «Вернуть как было».\n", 1, "Замена: 00:20:30 UTC (2026-03-07)")])


def case_wide_silent(run) -> tuple:
    where = place(run, "wide-silent")
    folder = chats(where, alpha=[*window("08:00:00", "08:05:00", "потом назови дату", "call-2"), *window("09:28:42", "09:34:46")])
    texts = ["- Ответ владельца: «потом назови дату».\n- Сборка — 14:20 UTC.\n",
             "Слово владельца получено в 09:34 UTC. Дословно: «Сузить до одной».\n",
             "Слово владельца спрошено в 09:28 UTC. Ответ — 09:34 UTC. Дословно: «Сузить до одной».\n",
             "Слово владельца есть. Проверка в 09:28 UTC сказала «судить нечего».\n",
             f"Слово владельца. Спрошено {DAY} 09:28 UTC, отвечено 09:34 UTC. Срок — 2026-03-20. Дословно: «Сузить до одной».\n",
             "Слово владельца — «Сузить до одной». Сборка кончилась в 14:20 UTC.\n"]
    runs = [judge(run, where, text) for text in texts]
    lost = judge(run, where, texts[1], "--root", where / "lost")
    (folder / "beta.jsonl").mkdir()
    shut, right = judge(run, where, texts[1].replace("Сузить до одной", "Расширить до трёх")), judge(run, where, texts[1])
    return told([(f"«{text}»: код {r.code}", r.code == 0 and "⚠️" not in r.out and FOUND not in r.out
                  and "часом 0, разделов и абзацев целиком 1 — сошлось 0 · назван час вопроса 0 · не сошлось ни с чем 0 · не проверено 0" in r.out)
                 for text, r in zip(texts, runs)]
                + [(f"записей нет: код {lost.code}", lost.code == 2 and UNCHECKED in lost.out),
                   (f"файл не прочитан: код {shut.code}", shut.code == 2 and "не прочитано файлов записей: 1" in shut.out),
                   (f"файл не прочитан, час верный: код {right.code}", right.code == 0 and "целиком 1 — сошлось 0" in right.out)],
                *(r for r in runs if r.code), lost, shut, right)


# разбор текста без записей чатов: m — испытуемая программа, ответ — строка или список строк
WAYS = '''import datetime as dt, time
DAY = dt.date(2026, 3, 10)
def shown(hours):
    return [h["mode"] + "+" * h["dated"] + " " + ", ".join(f"{s:%Y-%m-%d %H:%M:%S}" + (f"–{e:%d %H:%M:%S}" if e != s else "") for s, e in h["spans"]) for h in hours]
def quick(text):
    began = time.perf_counter()
    m.wide_places(text, DAY, "")
    return time.perf_counter() - began < 5
ways = {"быстро": quick, "часы": lambda text: shown(m.hours_of(text, DAY)), "куски": lambda text: [shown(p["hours"]) for p in m.wide_places(text, DAY, "")],
        "места": lambda text: [shown(p["hours"]) for p in m.places_of(text, DAY) if "wide" not in p],
        "предложения": m.SENTENCE_CUT.split, "о слове": m.about_owner, "час записки": lambda text: m.HEADER.search(text) is not None,
        "блоки": lambda text: m.FENCED.sub("▢", text), "без кавычек": m.hidden}
'''
PARSER = '''import importlib.util, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).parent))
spec = importlib.util.spec_from_file_location("judged", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
''' + WAYS + '''
print(json.dumps([ways[way](text) for way, text in json.load(sys.stdin)]))
'''
TWO_DAYS = "2026-03-10 09:28:00, 2026-03-09 09:28:00"
GAP = " " + "х" * 38 + " "           # ровно сорок знаков между «владелец» и глаголом
VERBS = {"выбрал": "выбрать", "ответил": "ответит", "сказал": "сказать", "решил": "решит", "велел": "велено", "разрешил": "разрешит"}
TABLE = [
    ("часы", "в 09:28 UTC", ["= " + TWO_DAYS]), ("часы", "в 09:28 без пояса", []), ("часы", "в 25:28 UTC", []), ("часы", "в 09:28, план Z", []),
    *(("часы", text, []) for text in ("в 09:28 UT", "в 09:28 TC", "2026-03-10T09:28:42Zx", "2026-03-10T09:28:42Zдень", "в 09:28, сборка 12Z", "в 09:28, модель A7Z",
                                      "в 09:28, сборка 1.12Z", "в 09:28, сборка 1234Z", "в 09:28, версия 1.123Z", "в 09:28, версия .123Z")),
    ("быстро", "## Слово владельца\n\n" + "- 09:28 UTC — «Сузить», чат CORE, карточка 214\n" * 4000, True),
    ("часы", "2026-03-10T09:28:42Z", ["=+ 2026-03-10 09:28:42"]), *(("часы", f"2026-03-10T09:28:42.{part}Z", ["=+ 2026-03-10 09:28:42"]) for part in ("1", "123", "123456", "1234567")), ("часы", "в 09:28Z", ["= " + TWO_DAYS]),
    ("часы", "2026-03-10 09:28:42–09:34:46 UTC", ["=+ 2026-03-10 09:28:42–10 09:34:46"]), ("часы", "2026-03-09 23:50–00:10 UTC", ["=+ 2026-03-09 23:50:00–10 00:10:00"]),
    ("часы", "2026-03-09 в 09:28 UTC, план 2026-03-20", ["=+ 2026-03-09 09:28:00"]), ("часы", "2026-03-01 — план на весь март, в 09:28 UTC 2026-03-09", ["=+ 2026-03-09 09:28:00"]),
    ("часы", "Python 3.12 в 09:28 UTC", ["=+ 2025-12-03 09:28:00"]),
    ("часы", "20.03.2026 в 09:28 UTC", ["=+ 2026-03-20 09:28:00"]), ("часы", "31.12.2025 в 09:28 UTC", ["=+ 2025-12-31 09:28:00"]),
    ("часы", "11.03 в 09:28 UTC", ["=+ 2026-03-11 09:28:00"]), ("часы", "12.03 в 09:28 UTC", ["= " + TWO_DAYS]),        # завтра — срок, а дальше — прошлый год
    ("часы", "08.09 в 09:28 UTC", ["=+ 2025-09-08 09:28:00"]), ("часы", "07.09 в 09:28 UTC", ["= " + TWO_DAYS]),        # 183 дня и 184
    ("часы", "к 09:28 UTC", ["к " + TWO_DAYS]), ("часы", "≈ 09:28 UTC", ["≈ " + TWO_DAYS]),
    ("часы", "к" + " " * 39 + "09:28 UTC", ["к " + TWO_DAYS]), ("часы", "к" + " " * 40 + "09:28 UTC", ["= " + TWO_DAYS]),
    ("куски", "Слово владельца. План 2026-03-08. Ответ в 09:28 UTC. «Сузить».", [["= " + TWO_DAYS + ", 2026-03-08 09:28:00"]]),
    ("куски", "Слово владельца. С 09:28  –  09:34 UTC. «Сузить».", [["= 2026-03-10 09:28:00–10 09:34:00, 2026-03-09 09:28:00–09 09:34:00"]]),
    ("куски", "2026-03-08 план. Слово владельца в 09:28 UTC: «Сузить».", [["= " + TWO_DAYS + ", 2026-03-08 09:28:00"]]),
    *(("куски", text, [["=+ 2026-03-08 09:28:00"]]) for text in (
        "2026-03-08 в 09:28 UTC — слово владельца. Дословно: «Сузить».", "Слово владельца. 2026-03-08 в 09:28 UTC. «Сузить».", "Слово владельца. План от 2026-03-08. 09:28 UTC — час. «Сузить».", "Слово владельца. В 09:28 UTC 2026-03-08. «Сузить».")),
    ("куски", "## Слово владельца\n\nПравок ≈\n\n09:28 UTC — час. «Сузить»", [["= " + TWO_DAYS]]),
    *(("места", text, [["= " + TWO_DAYS]]) for text in (
        "Слово владельца 09:28 UTC: «Сузить». Ответ пришёл в 09:34 UTC", "Отвечено в 09:34 UTC. Слово владельца 09:28 UTC: «Сузить».", "Отвечено в 09:34 UTC. «Сузить» — слово владельца 09:28 UTC",
        "Слово владельца 09:28 UTC: «Сузить»; Записано в 09:34 UTC", "Слово владельца 09:28 UTC: «Сузить». **Ответ** пришёл в 09:34 UTC", "Слово владельца в 09:28 UTC, и «Сузить». «Начать» — в 09:34 UTC",
        "**Слово владельца 09:28 UTC: «Сузить».** ответ 09:34 UTC",
        *(f"**Слово владельца 09:28 UTC: «Сузить»{end}** Ответ пришёл в 09:34 UTC" for end in ".!?"), "Слово владельца 09:28 UTC: «Сузить!» и ничего больше",
        "Записано в 09:34 UTC 10.03. Слово владельца 09:28 UTC: «Сузить»",
        *(f"Записано в 09:34 UTC{end} Слово владельца 09:28 UTC: «Сузить»" for end in "!?"),
        *(f"Записано в 09:34 UTC. {first}: слово владельца 09:28 UTC — «Сузить»" for first in ("А", "Чат", "Я", "Ёж", "A", "Kafka", "Z")),
        "Слово владельца ....... 09:28 UTC: «Сузить». Записано в 09:34 UTC")),
    *(("места", f"Слово владельца {date}. «Сузить» — в 09:28 UTC", [["=+ 2026-03-09 09:28:00"]]) for date in ("09.03", "9.03", "09.03.2026", "2026-03-09")),
    *(("места", text, [["= " + TWO_DAYS, "= " + TWO_DAYS.replace("28", "34")]]) for text in (
        "Слово владельца 09:28 UTC: «Сузить», а ответ. и 09:34 UTC", "**Слово владельца 09:28 UTC: «Сузить».**, ответ 09:34 UTC",
        "Слово владельца 09:28 UTC: «Сузить», карточка 214. Отвечено в 09:34 UTC", "Слово владельца «Сузить»: вопрос 09:28 UTC, см. §2, ответ 09:34 UTC",
        "Слово владельца «Сузить»: вопрос 09:28 UTC, отв. 09:34 UTC", "Слово владельца «Сузить»: вопрос 09:28 UTC (как быть?) → ответ 09:34 UTC",
        "Слово владельца «Сузить»: ответ 09:28 UTC, см. план. вопрос 09:34 UTC", "Слово владельца «Сузить»: спрошено 09:28 UTC, стр. 5, отвечено 09:34 UTC",
        "Слово владельца «Сузить»: вопрос 09:28 UTC (см. № 12), ответ 09:34 UTC", "Слово владельца «Сузить»: вопрос 09:28 UTC (как быть?) — ответ 09:34 UTC",
        "Слово владельца «Сузить»: окно 09:28 UTC … 09:34 UTC", "Слово владельца «Сузить»: окно 09:28 UTC; 09:34 UTC")),
    *(("места", f"Вопрос 09:34 UTC, см. {then} слово владельца 09:28 UTC: «Сузить»", [["= " + TWO_DAYS.replace("28", "34"), "= " + TWO_DAYS]])
      for then in ("план,", "§2,", "2,", "(там же)")),
    ("места", "Слово владельца — «новый!» 09:28 UTC и «Сузить»", [["= " + TWO_DAYS]]),
    ("места", "Записано в 09:34 UTC, 2. Слово владельца 09:28 UTC: «Сузить»", [["= " + TWO_DAYS]]),
    ("места", "# План на 2026-03-08\nСлово владельца 09:28 UTC: «Сузить»", [["=+ 2026-03-08 09:28:00"]]),
    *(("места", f"{before} 09:28 UTC: «Сузить»", [["= " + TWO_DAYS.replace("28", "34"), "= " + TWO_DAYS]]) for before in (
        "Отвечено в 09:34 UTC; Слово владельца", "**Отвечено в 09:34 UTC.** Слово владельца", "Отвечено в 09:34 UTC. **Слово владельца**")),
    ("куски", "## Слово владельца\n\nСлово владельца в 09:28 UTC: «Сузить».\n\nОтвет — 09:34 UTC.",
     [["= " + TWO_DAYS, "= " + TWO_DAYS.replace("28", "34")], ["= " + TWO_DAYS]]),
    *(("места", f"Слово владельца 09:28 UTC: «Сузить», карточка 214{sign} Отвечено в 09:34 UTC", [["= " + TWO_DAYS, "= " + TWO_DAYS.replace("28", "34")]])
      for sign in "!;"),
    ("места", "**Слово владельца 09:28 UTC: «Сузить», карточка 214.** Отвечено в 09:34 UTC", [["= " + TWO_DAYS]]),
    ("предложения", "а.** 5", ["а", "5"]), ("предложения", "а.** (Б)", ["а", "(Б)"]),
    ("предложения", "см. Б", ["см", "Б"]), ("предложения", "а... Б", ["а..", "Б"]), ("предложения", "а. _Б", ["а. _Б"]), ("предложения", "а. `Б", ["а. `Б"]),
    ("куски", "Слово владельца:\n- а\n- б\n- 09:28 UTC 2026-03-08\n- «Сузить»", [["=+ 2026-03-08 09:28:00"]]),
    ("куски", "## Слово владельца\n\n#тег\n\nВ 09:28 UTC.\n\n«Сузить»\n", [["= " + TWO_DAYS]]),
    ("куски", "```\n" + "код\n" * 20 + "```\n\n## Слово владельца\n\nВ 09:28 UTC.\n\n«Сузить»\n\n## Дальше\n\nНичего.\n", [["= " + TWO_DAYS]]),
    *(("предложения", f"а{sign} Б", ["а", "Б"]) for sign in (".", "!", "?", ";", ".**", "!**", "?**", ". ")), ("предложения", "а.** б", ["а", "б"]),
    *(("предложения", f"а. {first}", ["а", first]) for first in "АЯЁABZ*«"),
    *(("предложения", f"а\n{line}", ["а", line]) for line in ("- б", "· б", "• б", "* б", "1. б", "12) б", "  - б", "| б")),
    ("предложения", "а\n\nб", ["а", "б"]), ("предложения", "а\n \nб", ["а", "б"]),
    *(("предложения", text, [text]) for text in ("а!» Б", "а. б", "а. я", "а. ё", "а. b", "а. z", "а.  б", "а. ", "а) Б", "а, Б", "а.Б", "а\nб", "а\n-б", "а\n1 б", "а\n5.б",
        "а. 5", "а. 09:28", "а. № 5", "а. — Б", "а. → Б", "а. #5", "а. (Б)", "а… Б", "а.) Б", "а._ Б", "а.» Б", "а;** Б")),
    *(("о слове", text, True) for text in ("Слов владельца", "словами владельца", "выборами владельца", "ответами владельца", "владелецвыбрал", "владелец 2.5 раза выбрал", "Слово *владельца*", "Слово _владельца_", "Слово **владельца**", "**Слово** владельца", "*Выбор* владельца", "_слово владельца_", "_ответами_ владельца", "**Слово** _владельца_", "***Ответ*** владельца")),
    *(("о слове", f"владелец{GAP}{verb}", True) for verb in VERBS), *(("о слове", f"владелец{GAP}х{verb}", False) for verb in VERBS),
    *(("о слове", f"владелец {other}", False) for other in VERBS.values()),
    *(("о слове", text, False) for text in ("словечки владельца", "ответчик владельца", "выборщик владельца", "выборкой владельца", "условия владельца", "слово владельцу", "владелец есть. он выбрал", "слово_владельца", "2слово владельца", "слово - владельца")),
    *(("час записки", f"2026-03-10 09:28 UTC · {role} и текст", True) for role in (
        "CORE", "Alpha", "alpha", "beta", "Zed", "zed", "X", "АБ", "ЯЗЬ", "ЁЖИК", "ЖЁЛУДЬ", "***CORE", "пишет CORE", "отвечает CORE", "передаёт CORE", "передает CORE", "пишет ***CORE")),
    *(("час записки", f"2026-03-10 09:28 UTC{rest} и текст", False) for rest in (" · Сборка", " · К делу", " · ****CORE", " · говорит CORE", " — CORE", " ·CORE", "")),
    ("час записки", "2026-03-10 09:28:42 UTC · CORE и текст", False), ("час записки", "**2026-03-10 09:28 UTC** · CORE и текст", False),
    ("час записки", "**2026-03-10 09:28 UTC · CORE** и текст", True),
    *(("блоки", f"{block}\nпосле", "▢\nпосле") for block in ("```\nа\n```", "```\nа\n``` \t", "```\nа\n`````", "~~~\nа\n~~~", "~~~\nа\n~~~~", "   ```\nа\n   ```", "````\nа\n```\n````", "```text\nа\n```")),
    *(("блоки", text, "▢") for text in (
        "```\nа\n```б\n```", "```\nа", "```\nа\n    ```\nб\n```", "```\nа ```\nб\n```", "```\nа\n```*\nб\n```", "~~~~\nа\n~~~\nб\n~~~~")),
    ("блоки", "- ```\n  а\n  ```\nб", "- ```\n  а\n▢"), ("блоки", "  - ```\n    а\n    ```\nб", "  - ```\n    а\n    ```\nб"),
    *(("блоки", text, text) for text in ("    ```\nа", "```x``` б\nв", "``\nа\n``", "а ```\nб", "а\n```")),
    ("без кавычек", "а «б «в» г» д «е»", "а «xxxxxxx» д «x»"), ("без кавычек", "а «б» «в", "а «x» «в")]


def parsed(run, rows: list) -> list:
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", PARSER, str(judge_dir(run) / JUDGE)], input=json.dumps(rows), capture_output=True,
                       encoding="utf-8", timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[-300:])
    return json.loads(r.stdout)


def case_table(run) -> tuple:
    return told([(f"{way} «{text[:90]}»: {got!r:.200}", got == want) for (way, text, want), got in zip(TABLE, parsed(run, [row[:2] for row in TABLE]))])


# ═══ СЛУЧАИ ЗАПИСКИ ════════════════════════════════════════════════════════════════════════════════════════
def note_case(run, tag: str) -> tuple:
    """База случая, запись чата за последний час и записка с часом вопроса; дата названа — полночь не мешает."""
    where, db = run.base(tag)
    now = datetime.now(timezone.utc)
    asked, answer = now - timedelta(minutes=50), now - timedelta(minutes=30)
    chats(where, alpha=window(asked, answer))
    return where, db, f"Выбор владельца {asked:%Y-%m-%d %H:%M} UTC: «Сузить до одной».", f"{answer:%Y-%m-%d %H:%M:%S} UTC"


def with_hour(text: str, hour: str) -> str:
    """Та же записка с другим часом; дата меняется вместе с ним — полночь не мешает."""
    return re.sub(r"[\d-]{10} [\d:]{5} UTC", hour, text)


def writer(run, kind: str = "real", judge_text: str | None = None) -> Path:
    """Копия scripts с проверкой рядом (kind «bare» — без неё); judge_text — своя проверка вместо настоящей."""
    folder = run.scripts(kind)
    if kind != "bare":
        shutil.copyfile(judge_dir(run) / FINDER, folder / FINDER)
        (folder / JUDGE).write_text(judge_text or tool_text(run, JUDGE), encoding="utf-8", newline="\n")
    return folder / WRITER


def send(run, where: Path, db: Path, tool: Path, *args):
    return kit.run_py(tool, ["--db", db, "--role", OWNER, "--to", OTHER, *args],
                      env=run.env(where, MEZO_CONTAINER=CONTOUR), cwd=where)


def bodies(db: Path) -> list:
    return [b for (b,) in kit.read_rows(db, "SELECT body_md FROM messages WHERE writer_role = ? ORDER BY id", OWNER)]


def case_refused(run) -> tuple:
    where, db, text, answer = note_case(run, "refused")
    before, tool = kit.fingerprint(db), writer(run)
    r, dry = send(run, where, db, tool, "--body", text), send(run, where, db, tool, "--body", text, "--dry-run")
    hour = re.search(r"[\d-]{10} [\d:]{5} UTC", text)[0]
    apart = [send(run, where, db, tool, "--body", note) for note in (
        f"## Слово владельца\n\nОтвет получен {hour}.\n\n- «Сузить до одной».\n", f"Слово владельца получено {hour}.\nДословно: «Сузить до одной».\n",
        f"Слово владельца {hour[:10]}T{hour[11:16]}:00Z: «Сузить до одной».\n")]
    same = kit.unchanged(db, before)
    right = send(run, where, db, tool, "--body", with_hour(text, answer))
    left = list((where / "tmp").glob("*.md"))
    return told([(f"код {r.code}", r.code == 1), (f"замена {answer}", f"Замена: {answer[11:]}" in r.err),
                 *((f"час и слова в соседних предложениях или час из записи чата: код {x.code}", x.code == 1 and f"Замена: {answer[11:]}" in x.err) for x in apart),
                 ("о верном часе ни слова", "час слова" not in right.err and "час не сошёлся" not in right.err),
                 (f"во временной папке осталось тел записок: {len(left)}", not left),
                 ("сказано, как обойти", "записка НЕ записана" in r.err and "--word-hour-reason" in r.err),
                 (f"холостой прогон: код {dry.code}", dry.code == 1), ("база прежняя", same),
                 (f"с верным часом ушла: код {right.code}", right.code == 0 and len(bodies(db)) == 1)], r, dry, *apart, right)


def case_reason(run) -> tuple:
    where, db, text, answer = note_case(run, "reason")
    signed = f"{text}\n\n— {OWNER} {DAY} 09:00 UTC\n  \n"
    call = ("--body", signed, "--word-hour-reason", "час вопроса\n и нужен")
    tool = writer(run)
    r = send(run, where, db, tool, *call)
    lines = [x for x in (bodies(db) or [""])[0].splitlines() if x.strip()]
    again = send(run, where, db, tool, *call)
    spare = send(run, where, db, tool, "--body", with_hour(text, answer), "--word-hour-reason", "лишняя")
    return told([(f"ключ не нужен: код {spare.code}", spare.code == 0 and "--word-hour-reason не понадобился" in spare.err
                  and "лишняя" not in bodies(db)[-1]),
                 (f"код {r.code}", r.code == 0), ("находка напечатана", "это час вопроса" in r.err),
                 (f"конец тела: {lines[-2:]}", len(lines) == 3 and lines[1] == "[час слова владельца оставлен как есть: час вопроса и нужен]"
                  and lines[2].startswith(f"— {OWNER} 20")),
                 (f"повтор: код {again.code}, записок {len(bodies(db))}", again.code == 3 and len(bodies(db)) == 2)], r, again, spare)


def case_empty_reason(run) -> tuple:
    where, db, text, _answer = note_case(run, "empty-reason")
    before, tool = kit.fingerprint(db), writer(run)
    r = send(run, where, db, tool, "--body", text.replace("«Сузить до одной»", "без цитаты"), "--word-hour-reason", "  ")
    poll = send(run, where, db, tool, "--poll", "жива", "--word-hour-reason", "причина")
    return told([(f"пустая: код {r.code}", r.code == 1 and "ERR: --word-hour-reason" in r.err),
                 (f"без записки: код {poll.code}", poll.code == 1 and "ERR: --word-hour-reason" in poll.err),
                 ("база прежняя", kit.unchanged(db, before))], r, poll)


def case_not_judged(run) -> tuple:
    where, db, text, answer = note_case(run, "not-judged")
    between = datetime.strptime(answer, "%Y-%m-%d %H:%M:%S UTC") - timedelta(minutes=10)
    none = send(run, where, db, writer(run, "bare"), "--body", text + " Первая.")
    fallen = send(run, where, db, writer(run, judge_text="raise RuntimeError('нарочный сбой')\n"), "--body", text + " Вторая.")
    lost = send(run, where, db, writer(run), "--body", text.replace("Сузить до одной", "Расширить до трёх"))
    missed = send(run, where, db, writer(run), "--body", with_hour(text, f"{between:%Y-%m-%d %H:%M} UTC"))
    midnight, apart = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0), "Слово владельца есть. Получено в 23:20 UTC. Дословно: «{}».\n"
    folder = chats(where, beta=window(midnight - timedelta(minutes=40), midnight - timedelta(minutes=20), "Отложить", "call-2"))
    undated = send(run, where, db, writer(run), "--body", apart.format("Отложить"))
    (folder / "shut.jsonl").mkdir()
    unread = send(run, where, db, writer(run), "--body", apart.format("Расширить до трёх"))
    return told([(f"проверки нет: код {none.code}", none.code == 0 and UNCHECKED + f"{JUDGE} не найден" in none.err),
                 (f"упала: код {fallen.code}", fallen.code == 0 and UNCHECKED in fallen.err and "нарочный сбой" in fallen.err),
                 (f"цитаты нет: код {lost.code}", lost.code == 0 and UNCHECKED + "цитаты «Расширить до трёх» нет" in lost.err),
                 (f"час ни с чем не сошёлся: код {missed.code}", missed.code == 0 and "⚠️ час не сошёлся ни с вопросом, ни с ответом: "
                  in missed.err and answer in missed.err),
                 (f"вчерашний час вопроса без даты: код {undated.code}", undated.code == 0 and "назови дату" in undated.err),
                 (f"запись чата не прочитана: код {unread.code}", unread.code == 0 and UNCHECKED in unread.err),
                 (f"записок {len(bodies(db))}", len(bodies(db)) == 6)], none, fallen, lost, missed, undated, unread)


def case_limit(run) -> tuple:
    where, db, text, _answer = note_case(run, "limit")
    tool = writer(run, "hasty", judge_text="import time\ntime.sleep(30)\n")
    asker = tool.with_name(ASKER)
    asker.write_text(re.sub(r"TEXT_LIMIT_S = \d+", "TEXT_LIMIT_S = 1", asker.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    r = send(run, where, db, tool, "--body", text)
    return told([(f"код {r.code}", r.code == 0), ("сказано о пределе", UNCHECKED + "TimeoutExpired" in r.err),
                 ("записка в базе", len(bodies(db)) == 1)], r)


def case_plain_note(run) -> tuple:
    where, db, text, _answer = note_case(run, "plain-note")
    tool = writer(run, judge_text="open('launched', 'w').close()\n")
    plain = send(run, where, db, tool, "--body", text.replace("«Сузить до одной»", "сузить"))
    quiet = not (where / "launched").exists()
    quoted = send(run, where, db, tool, "--body", text)
    return told([(f"без цитаты: код {plain.code}", plain.code == 0 and quiet), ("с цитатой запускает", (where / "launched").exists()),
                 (f"записок {len(bodies(db))}", quoted.code == 0 and len(bodies(db)) == 2)], plain, quoted)


def case_two_homes(run) -> tuple:
    where, db, text, _answer = note_case(run, "two-homes")
    main, second = where / "box" / ".mezosync" / "scripts", where / "box" / "vnext-tools"
    main.parent.mkdir(parents=True)
    kit.copy_scripts(main, run.broken)
    mezo_wall.write_origin(main, run.exe)
    lay(run, main, FINDER)
    lay(run, second, JUDGE, PATHS)
    far = send(run, where, db, main / WRITER, "--body", text)
    (second / JUDGE).replace(main / JUDGE)
    (main / FINDER).replace(second / FINDER)
    (main.parent / "local").mkdir(exist_ok=True)
    (main.parent / "local" / "paths.json").write_text('{"prototype_install_dir": "vnext-tools"}', encoding="utf-8")
    near = send(run, where, db, main / WRITER, "--body", text)
    return told([(f"проверка во втором каталоге: код {far.code}", far.code == 1 and "это час вопроса" in far.err),
                 (f"проверка рядом, искатель во втором: код {near.code}", near.code == 1 and "это час вопроса" in near.err),
                 (f"записок {len(bodies(db))}", not bodies(db))], far, near)


def said(run, where: Path, words: str, at: str, *more, **k):
    """Ответ владельца и его час — готовыми, ключами; без даты — день DAY."""
    file = where / "said.txt"
    file.write_text(words, encoding="utf-8")
    return check(run, where, "--said", file, "--at", f"{at if len(at) > 5 else f'{DAY} {at}'} UTC", *more, **k)


def case_said(run) -> tuple:
    where = place(run, "said")
    # тот же ответ в другом чате ближе к часу вопроса, чем свой
    later = [typed(f"10:{m:02}:00", f"Строка номер {m}", **HUMAN) for m in range(60)]
    asked, answered = window("09:50:00", "11:20:00", "Оставить как было", call="call-3")
    chats(where, alpha=[*window("09:28:42", "09:34:46"), asked, *later, answered], beta=window("09:20:00", "09:25:00", call="call-2"))
    label, ready, absent = "Сузить до одной", f'Замена: --at "{DAY} 09:34 UTC", чат alpha', "🔴 ответа владельца «"
    want = {"минута ответа": (label, "09:34", 0, "сошлось 1"), "следующая минута": (label, "09:35", 0, "сошлось 1"),
            "минута раньше": (label, "09:33", 1, ready), "час вопроса": (label, "09:28", 1, "это час вопроса", ready, "alpha-0000-1111.jsonl:2"),
            "на два часа позже": (label, "11:34", 1, ready),
            "дата на сутки позже": (label, "2026-03-11 09:34", 1, ready), "дата на сутки раньше": (label, "2026-03-09 09:28", 1, "Замена: --at"),
            "за пять дней": (label, "2026-03-05 09:34", 1, absent), "такого не говорил": ("Расширить до трёх", "09:34", 1, absent)}
    tight = altered(run, "judge-said-tight", r"\bPIECE = 8 \* 1024 \* 1024", "PIECE = 512")
    big = said(run, where, label, "11:34", folder=tight)
    ahead = said(run, where, "Оставить как было", "09:50", folder=tight)
    return said_all(run, where, want, ahead, (f"запись больше куска чтения, на два часа позже: код {big.code}", big.code == 1 and ready in big.out),
                    (f"она же, час вопроса, ответ через полтора часа: код {ahead.code}", ahead.code == 1 and "это час вопроса" in ahead.out
                     and f'Замена: --at "{DAY} 11:20 UTC"' in ahead.out))


def said_all(run, where: Path, want: dict, other=None, *checked) -> tuple:
    """Случаи одной записи чата: имя → (слова, час, код, строки в печати); other — вызов со своей проверкой checked."""
    runs = {name: said(run, where, words, at) for name, (words, at, *_rest) in want.items()}
    checks = {name: r.code == want[name][2] and all(x in r.out for x in want[name][3:]) for name, r in runs.items()}
    return told([*((f"{name}: код {runs[name].code}", ok) for name, ok in checks.items()), *checked],
                *(runs[name] for name, ok in checks.items() if not ok), *([other] if other else []))


def case_said_words(run) -> tuple:
    where = place(run, "said-words")
    queued = {"type": "attachment", "timestamp": moment("17:00:20"), "attachment": {
        "type": "queued_command", "prompt": "бери вторую", "commandMode": "prompt", **HUMAN}}
    noted = json.loads(chosen("21:00:05", "call-5", "Да, записать"))
    noted["toolUseResult"]["annotations"] = {ASKED: {"notes": "только записки"}}
    one = json.loads(chosen("22:00:05", "call-6", "Сначала память, и без удалений", "Сначала память"))     # выбрать можно одно, а набрано своё
    one["toolUseResult"]["questions"][0]["multiSelect"] = False
    halves = ("Первую половину (Рекомендую)", "Вторую половину")
    bare = json.loads(chosen("23:00:05", "call-7", "Левую,Правую"))     # выбранное лежит одной строкой: поля с вариантами в записи нет
    del bare["toolUseResult"]
    chats(where, alpha=[*window("09:28:42", "09:34:46"), typed("10:00:00", "Пишите.\nИ давайте быстрее", **HUMAN),
                        typed("12:00:00", "Да", **HUMAN), typed("13:00:00", "Когда дадите ответ?", **HUMAN),
                        typed("15:00:00", "Берите **«Сузить до одной»**,и всё", **HUMAN), chosen("16:00:05", "call-2", "Да (Рекомендую)"),
                        line(queued), chosen("18:00:05", "call-3", ",".join(halves), *halves),
                        chosen("19:00:05", "call-4", "не 1, 2", "1", "2"), line(noted), line(one), line(bare)])
    asked, yes, no, absent = "Вопрос: «Что делаем с окнами?»", "сошлось 1", "🔴", "🔴 ответа владельца «"
    want = {"в две строки": ("Пишите.\r\nИ давайте быстрее\r\n", "10:00", 0, yes),
            "ответ в 10:00:00, минута раньше": ("Пишите. И давайте быстрее", "09:59", 1, 'Замена: --at "2026-03-10 10:00 UTC"'),
            "с пометкой": ("Сузить до одной (Рекомендую)", "09:34", 0, yes),
            "в прямых кавычках": ('"Сузить до одной"', "09:34", 0, yes), "«Да» набранное": ("Да", "12:00", 0, yes),
            "«Да» у варианта с пометкой": ("Да", "16:00", 0, yes), "«Да» до ответа": ("Да", "10:00", 1, 'Замена: --at "2026-03-10 12:00 UTC"'),
            "за «Ответ:»": (f"{asked}\nОтвет владельца дословно: «Сузить до одной (Рекомендую)»", "09:34", 0, yes),
            "за «Ответ:», «Да» и час": (f"{asked} Ответ владельца в 16:00 UTC: «Да»", "16:00", 0, yes),
            "за «Ответ:», час вопроса": (f"{asked}\nОтвет: «Сузить до одной»", "09:28", 1, "это час вопроса"),
            "вопрос без кавычек": ("Вопрос: Записать замены? Ответ владельца дословно: «Да»", "16:00", 0, yes),
            "«ёлочки» в подписи вопроса": ("Вопрос по «Окнам»: записать\nОтвет: Да", "16:00", 0, yes),
            "с припиской внутри кавычек": ("«бери вторую   ⟨косая команда, набрана владельцем⟩»", "17:00", 0, yes),
            "вопрос через тире": ("Вопрос: Записать замены — ответ владельца: «Да»", "16:00", 0, yes),
            "в фигурных кавычках": ("“Сузить до одной”", "09:34", 0, yes),
            "часть через запятую": ("одной», и", "15:00", 1, "только часть слов владельца", "alpha-0000-1111.jsonl:6"),
            "часть с жирным": ("**Берите** «Сузить", "15:00", 1, "только часть слов владельца", "alpha-0000-1111.jsonl:6"),
            "жирные подписи и точка": ("**Вопрос:** «Записать?».\n**Ответ владельца дословно:** «Да».", "16:00", 0, yes),
            "«Ответ:» и внутри вопроса": ("Вопрос: что значит «Ответ: позже»? Ответ: Да", "16:00", 0, yes),
            "ответ на «вопрос»": ("Ответ владельца на «Что делаем с окнами?»: Сузить до одной", "09:34", 0, yes),
            "кавычки и «!»": ("«Да»!", "16:00", 0, yes), "строкой списка": ("- **Ответ:** Да", "16:00", 0, yes), "ответственный": ("Ответственный за базу: Да", "16:00", 1, absent),
            "с припиской искателя": ("бери вторую   ⟨косая команда, набрана владельцем⟩", "17:00", 0, yes),
            "оба через точку": ("Первую половину · Вторую половину", "18:00", 0, yes),
            "своё, начатое с подписи": ("Сначала память, и без удалений", "22:00", 0, yes), "только подпись из него": ("Сначала память", "22:00", 1, "только часть слов"),
            "жирное": ("**Сузить до одной**", "09:34", 0, yes), "посреди хода": ("бери вторую", "17:00", 0, yes), "оба выбранных": ("Первую половину, Вторую половину", "18:00", 0, yes),
            "один из двух": ("Вторую половину", "18:00", 0, yes), "как лежит в записи": ("не 1, 2", "19:00", 0, yes),
            "выбранное одной строкой": ("Левую, Правую", "23:00", 0, yes), "одно из строки": ("Правую", "23:00", 1, "только часть слов"),
            "«Ответы…:» в вопросе": ("Вопрос: пишем? Ответы на выбор: да, нет.\nОтвет: «Да»", "16:00", 1, absent),
            "пометка к выбору": ("только записки", "21:00", 0, yes),
            "часть слов": ("Берите", "15:00", 1, "только часть слов владельца", "alpha-0000-1111.jsonl:6"), "«Да» внутри слова": ("Да", "13:00", 1, no),
            "чужие слова рядом": ("«Сузить до одной» и «Удаляйте базу целиком»", "09:34", 1, absent),
            "чужие слова до ответа": ("Удаляйте базу целиком.\nОтвет: «Сузить до одной»", "09:34", 1, absent),
            "чужие слова с «вопрос»": ("Вопрос решён, удаляйте базу целиком.\nОтвет: «Сузить до одной»", "09:34", 1, absent),
            "чужой ответ между": ("Вопрос: что берём? Ответ: удаляйте базу. Ответ: «Да»", "16:00", 1, absent),
            "цитата внутри слов": ("Берите «Сузить до одной», и всё", "09:34", 1, no)}
    return said_all(run, where, want)


def asker_waits(run, at: str) -> int:
    """Сколько секунд owner_hour.py отводит проверке."""
    waited, module = [], types.ModuleType("owner_hour")
    exec(compile(run.broken.get(ASKER) or source_of(ASKER), ASKER, "exec"), module.__dict__)
    module.refs_check = types.SimpleNamespace(CANDIDATES=[HERE / "refs_check.py"])
    module.subprocess = types.SimpleNamespace(SubprocessError=subprocess.SubprocessError, run=lambda _command, timeout, **_k: (
        waited.append(timeout), types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1])
    module.ask("Да", at)
    return waited[0]


def case_said_unjudged(run) -> tuple:
    where = place(run, "said-unjudged")
    at, label = "09:34", "Сузить до одной"
    (where / "empty").mkdir()
    none, empty = said(run, where, label, at), said(run, where, label, at, "--root", where / "empty")
    folder = chats(where, alpha=[*window("08:00:00", "08:10:00", "Отложить всё"), chosen("09:34:46", "call-9", label)[:-40]])
    spoilt = said(run, where, label, at)
    slow = said(run, where, label, at, folder=altered(run, "judge-said-hasty", r"\bSAID_LIMIT_S = \d+", "SAID_LIMIT_S = 0.01"))
    chats(where, alpha=window("09:28:42", "09:34:46"))
    (folder / "beta.jsonl").mkdir()          # каталог вместо файла: открыть его нельзя ни на одной системе
    shut = said(run, where, label, "09:28")
    note = where / "note.md"
    note.write_text("текст", encoding="utf-8")
    wrong = {"с --file": said(run, where, label, at, "--file", note), "с --day": said(run, where, label, at, "--day", DAY),
             "без часа": check(run, where, "--said", where / "said.txt"), "без слов": check(run, where, "--at", f"{DAY} {at} UTC"),
             "час без UTC": check(run, where, "--said", where / "said.txt", "--at", f"{DAY} {at}"), "пустые слова": said(run, where, " …", at)}
    note.write_text(label, encoding="utf-16")
    wrong["не в UTF-8"] = check(run, where, "--said", note, "--at", f"{DAY} {at} UTC")
    own = {name: int(re.search(rf"^{name} = (\d+)", tool_text(run, JUDGE), re.M)[1]) for name in ("SAID_LIMIT_S", "FILE_LIMIT_S")}
    waits = asker_waits(run, f"{DAY} {at} UTC"), asker_waits(run, "")
    return told([(f"своих записей нет: код {none.code}", none.code == 2 and UNCHECKED + "своих записей нет: в " in none.out),
                 (f"каталог без записей: код {empty.code}", empty.code == 2 and UNCHECKED + "записей чатов нет: " in empty.out),
                 (f"строка повреждена: код {spoilt.code}", spoilt.code == 2 and "повреждённых строк: 1" in spoilt.out),
                 (f"предел: код {slow.code}", slow.code == 2 and UNCHECKED + "записи чатов не прочитаны за 0.01 с" in slow.out),
                 (f"не читается: код {shut.code}", shut.code == 2 and "не прочитано файлов записей: 1, первый: " in shut.out),
                 (f"owner_hour.py ждёт {waits}, проверка читает {own}", waits[0] > own["SAID_LIMIT_S"] and waits[1] > own["FILE_LIMIT_S"]),
                 *((f"{name}: код {r.code}", r.code == 2 and "⛔ отказ: --said" in r.err) for name, r in wrong.items())],
                none, empty, spoilt, slow, shut, *wrong.values())


CASES = dict(zip(CASE_NAMES, (
    case_question, case_right, case_by, case_about, case_by_question, case_both, case_midnight, case_no_quote, case_two_chats,
    case_two_answers, case_damaged, case_crlf, case_escaped, case_inside_quote, case_typed, case_nothing, case_big_record,
    case_folders, case_unread, case_call, case_neighbour, case_same_start, case_deeper, case_no_own, case_close,
    case_yearless, case_ellipsis, case_several, case_two_words, case_same_name, case_two_folders, case_fallen, case_stamped,
    case_late_answer, case_blank_piece, case_refused, case_reason, case_empty_reason, case_not_judged, case_limit,
    case_plain_note, case_two_homes, case_said, case_said_words, case_said_unjudged, case_wide, case_wide_edges,
    case_wide_silent, case_table), strict=True))


def run_all(run, only=None) -> dict:
    """Случай → (прошёл ли, подробность); сбой самого случая — его провал, а не трасса."""
    results = {}
    for case, func in CASES.items():
        if only is not None and case not in only:
            continue
        try:
            results[case] = func(run)
        except Exception as e:  # noqa: BLE001
            results[case] = False, f"сбой случая: {e.__class__.__name__}: {str(e)[:200]}"
    return results


def source_of(name: str) -> str:
    folder = kit.SCRIPTS if name in (WRITER, ASKER) else HERE
    return (folder / name).read_bytes().decode("utf-8").replace("\r\n", "\n")


def anchored() -> None:
    """Образец каждой поломки обязан встретиться в своём файле ровно один раз — иначе ломать нечего."""
    for name, (file, anchor, _replacement, _cases) in BREAKS.items():
        n = source_of(file).count(anchor)
        if n != 1:
            raise kit.Refused(f"поломку «{name}» вложить некуда: образец встретился в {file} {n} раз, а нужно ровно 1 — "
                              f"{anchor.strip()[:90]!r}")


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка сверки часа слова владельца с записью чата")
    ap.add_argument("--break", dest="break_name", choices=list(BREAKS),
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else list(BREAKS)
    print(f"⚖️ испытуются: {HERE / JUDGE} и {kit.SCRIPTS / WRITER}")
    try:
        exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
        anchored()
        stand = kit.Stand(mezo_stand.new("bite-owner-word-hour-"), exe, "")
        stand.build_bases()
        mezo_stand.seed_roles(stand.full_db, [OWNER, OTHER])
    except mezo_wall.WallError as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: настоящей службы нет: {e}. Это не «провал» и не «принята».")
    except kit.Refused as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kit.plain(str(e))[:400]}. Это не «провал» и не «принята».")

    results = run_all(kit.Run(stand, "clean", {}, exe))
    for case, (ok, detail) in results.items():
        print(f"{'✅' if ok else '🔴'} {case} {CASE_NAMES[case]}\n   {kit.plain(detail)}")
    failed = [case for case, (ok, _d) in results.items() if not ok]

    caught = 0
    for name in names:
        file, anchor, replacement, expected = BREAKS[name]
        run = kit.Run(stand, f"break-{name}", {file: source_of(file).replace(anchor, replacement)}, exe)
        control = next(case for case in CONTROL[file] if case not in expected)
        broken = run_all(run, expected | {control} if not a.break_name else
                         expected | (set(WRITER_CASES) if file in (WRITER, ASKER) else set(CASES) - set(WRITER_CASES)))
        fell = {case for case, (ok, _d) in broken.items() if not ok}
        caught += fell == expected
        print(f"{'✅' if fell == expected else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(fell)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}")
        if fell != expected:
            for case in sorted(fell | expected):
                print(f"   {case}: {kit.plain(broken[case][1])}")

    good = not failed and caught == len(names)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено "
          f"{sum(ok for ok, _d in results.values())} из {len(CASES)}" + (f", провалено {' '.join(failed)}" if failed else "")
          + f" · нарочных поломок провалили свои случаи и не задели прочих повторенных {caught} из {len(names)}")
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
