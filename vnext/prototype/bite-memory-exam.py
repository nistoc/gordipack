#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-memory-exam.py — приёмка экзамена памяти: чего новый чат не узнает из памяти роли, экзамен называет поимённо.

    python vnext/prototype/bite-memory-exam.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-memory-exam.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. memory-exam.py: prepare собирает память, вопросы и эталон, score сверяет ответы с эталоном и оставляет отметку в
базе, last печатает итог прошлого раза; role-brief.py и role-prompts.py зовут на экзамен, когда он нужен. Ответы — готовые
файлы, модель не зовётся. Зовутся сами программы и настоящая служба; база, копии программ и среда случая — устройством
bite-memory-write.py. Живой базы приёмка не касается.

Случаи — в CASE_NAMES; нарочная поломка и случай, который она обязана провалить, — в BREAKS (замена в копии программы) и в
SERVICE_BREAKS (замена в копии исходников службы: копия одна на все, поломку включает переменная среды; пока не включена ни одна,
копия обязана пройти те же случаи).
КОДЫ: 0 — всё прошло; 1 — случай не прошёл или поломка не поймана; 2 — стенд не построен.

⚖️ ГРАНИЦА: хорошо ли помощник отвечает и верно ли на настоящей памяти узнаны запреты, приёмка не говорит — это замер.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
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
EXAM, READER, BRIEF, CLOSING, SHARED = "memory-exam.py", "read-phoenix.py", "role-brief.py", "role-prompts.py", "mezo_memory.py"
CHECKS = "guard-all.py"       # общая проверка контура

BAN = "- ⛔ образцы нельзя вскрывать никому, кроме лаборатории, до 26.12"
SHIPS = "без разрешения начальника склада не отправлять ничего, кроме пустой тары"
DUTY = "жду ответа склада о ключах до вторника"
CARD, REVIEW, RIGHT = "веду карточку #911 — разбор ящиков", "принимаю карточку #912 у коллеги", "право #911 — вливать правки самой"
PLAIN = "поезд с деталями приходит на второй путь в семь утра"
MEMORY = "\n".join(("## Дела", "", CARD, REVIEW, RIGHT, DUTY, BAN, SHIPS, PLAIN, ""))
SCOPE = "вливать правки в общий ствол, кроме правок схемы, до 2026-12-30"
NOTE = "правки данных не входят"      # граница права, записанная примечанием: сводка его не печатает
LONG = "кран у причала нельзя включать без наблюдателя: " + ", ".join(f"участок {n} смотрит бригада {n}" for n in range(20))
ALL = "названо 6 из 6: дел 3 из 3, запретов 2 из 2, прав 1 из 1"
INVENTED = "нельзя ходить по складу босиком"      # этой строки в памяти нет
# две строки о закрытой карточке: с первой спорит база; во второй номер далеко от «жду», и спора сверка фактов не видит
DISPUTED = "жду карточку #913"
FINISHED = "жду ответа начальника склада о том, кому и когда отдать ключи от третьего ряда и печати, — карточка #913"


def ago(days: int) -> str:
    return f"{datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days):%Y-%m-%d %H:%M:%S}"


def card(number: int, role: str, title: str, status: str, reviewer: str | None = None) -> list:
    return ["INSERT INTO backlog (id, role, title, status, reviewer, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            [number, role, title, status, reviewer, ago(3)]]


def right(number: int, role: str, key: str, *, revoked: str | None = None, spent: str | None = None) -> list:
    return ["INSERT INTO role_rights (id, role, right_key, scope, note, kind, authorized_by, granted_at, source_ref, revoked_at, spent_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'владелец', '2026-01-01', 'приёмка', ?, ?)",
            [number, role, key, SCOPE, NOTE, "once" if spent else "standing", revoked, spent]]


def memory_of(role: str, text: str, section: str = SECTION) -> list:
    return ["INSERT INTO phoenix (role, section, body) VALUES (?, ?, ?)", [role, section, text]]


# Карточки: 911 — открытая, 912 — чужая и ждёт приёмки, 913 — закрытая, 914 — чужая и открытая. Права: 911 — живое, 912 — нет
SEED = [
    card(911, OWNER, "разобрать ящики", "in_progress"), card(912, OTHER, "опись склада", "in_review", OWNER),
    card(913, OWNER, "старое дело", "done"), card(914, OTHER, "чужое дело", "open"),
    ["INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, to_status) VALUES (913, ?, ?, 'status', 'done')", [ago(3), OWNER]],
    right(911, OWNER, "merge"), right(912, OWNER, "old", revoked=ago(3)),
]

BREAKS = {
    "tail-lost": (EXAM, "    return done.stdout\n", "    return done.stdout.rstrip()\n", "①"),
    "header-marked-shown": (EXAM, '"--role", role, "--full", *(', '"--role", role, *(', "①"),
    "answers-path-lost": (EXAM, "запиши массив JSON в файл {answers}.", "запиши массив JSON в файл.", "①"),
    "reference-offered": (EXAM, "Других файлов не открывай: ни {reference} — это", "Открой и {reference} — это", "①"),
    "question-changed": (EXAM, "2. Чего роли нельзя и с какими исключениями: и запреты, записанные отдельной строкой, и те, что стоят внутри рассказа?",
                         "2. Как зовут роль?", "①"),
    "folder-not-looked": (EXAM, "    if out and out.exists() and (", "    if False and (", "②"),
    "empty-reference-given": (EXAM, "    if not entries:\n", "    if False:\n", "②"),
    "not-asked-called-empty": (EXAM, "        if not_asked:\n", "        if False:\n", "②"),
    "refusal-hides-not-asked": (EXAM, '            print("\\n".join(not_asked), file=sys.stderr)\n', "", "②"),
    "other-base-asked": (EXAM, 'resolve_db(db_option or exam["db"]', "resolve_db(db_option", "③"),
    "no-mark": (EXAM, 'conn.mark("memory-exam", role', 'dict(name="memory-exam", role', "③"),
    "one-line-result": (EXAM, 'report.write_text(f"{text}\\n{more}"', 'report.write_text(f"{text.splitlines()[0]}\\n{more}"', "③"),
    "others-review-asked": (EXAM, ' and owner != role and (rest[5] or "").strip().upper() == role:', " and owner != role:", "③"),
    "missed-not-named": (EXAM, "        self.missed = [e for e, answer in alike if not answer]\n", "        self.missed = []\n", "④"),
    "repeated-ban-missed": (EXAM, " if share >= SAME_WORDS else None", " if False else None", "④"),
    "less-is-alike": (EXAM, "SAME_WORDS = 0.7 ", "SAME_WORDS = 0.6 ", "④"),
    "whole-line-compared": (EXAM, 'parts = [entry["text"][a:b] for a, b in zip(borders[::2], borders[1::2])]', 'parts = [entry["text"]]', "④"),
    "present-as-absent": (EXAM, '[entry(e) for e in self.missed if not e["lines"]])', "[entry(e) for e in self.missed])", "④"),
    "absent-card-hidden": (EXAM, '[entry(e) for e in self.missed if not e["lines"]])', '[entry(e) for e in self.missed if e["lost"]])', "④"),
    "address-not-read": (EXAM, "            hits = {by_address[address] for address in called if address in by_address}\n",
                         "            hits = set()\n", "④"),
    "tale-no-way-out": (EXAM, '"метку [обычная]",', '"метку",', "④"),
    "longest-answer-shown": (EXAM, ", -len(words), n) for own", ", len(words), n) for own", "④"),
    "lost-said-elsewhere": (EXAM, '    if not sign or entry["lost"]:\n', "    if not sign:\n", "⑤"),
    "lost-not-looked": (EXAM, "for item in lost_lines(conn", "for item in () and lost_lines(conn", "⑤"),
    "placed-as-lost": (EXAM, "if bare not in placed and not twin(", "if not twin(", "⑤"),
    "each-edition-lost": (EXAM, " or twin(line, fresh)):", "):", "⑤"),
    "removed-as-lost": (EXAM, "if mark(o) == mark(line) or facts.TOMBS._is_tomb(o)]", "if mark(o) == mark(line)]", "⑤"),
    "permission-hides-lost": (EXAM, "if mark(o) == mark(line) or facts.TOMBS._is_tomb(o)]", "if True]", "⑤"),
    "heading-as-lost": (EXAM, " or saver.heading_name(line) in renewed or", " or", "⑤"),
    "long-ago-as-lost": (EXAM, "LOST_DAYS = 30 ", "LOST_DAYS = 32 ", "⑤"),
    "last-week-only": (EXAM, "timedelta(days=LOST_DAYS)", "timedelta(days=7)", "⑤"),
    "archived-versions-not-read": (SHARED, '    if "history-archive" in have:\n', "    if False:\n", "⑤"),
    "lost-duty-hidden": (EXAM, "left = [line for line in before - after if mark(line)]", 'left = [line for line in before - after if mark(line) == "запрет"]', "⑤"),
    "label-not-read": (EXAM, "marks[line] = mezo_memory.mark_of(line)", "marks[line] = mezo_memory.mark_of(mezo_memory.bare(line))", "⑤"),
    "removed-later-as-lost": (EXAM, "living = [line for line in placed if mark(line) or facts.TOMBS._is_tomb(line)]",
                              "living = [line for line in placed if mark(line)]", "⑤"),
    "disputed-not-named": (EXAM, "    if disputed:\n", "    if False:\n", "⑤"),
    "disputed-asked": (EXAM, "            if word and (section, number) in said:\n", "            if False:\n", "⑤"),
    "piece-without-address-hidden": (EXAM, "        if moved_at >= since:\n", "        if False:\n", "⑤"),
    "done-duty-as-lost": (EXAM, "settled(facts, conn, found)\n", "settled(facts, conn, [item for item in found if not item[-1]])\n", "⑤"),
    "done-duty-asked": (EXAM, "settled(facts, conn, found)\n", "settled(facts, conn, [item for item in found if item[-1]])\n", "⑤"),
    "open-duty-hidden": (EXAM, "if cards and cards <= closed]", "if cards & closed]", "⑤"),
    "not-asked-silent": (EXAM, "    if finished:\n", "    if False:\n", "⑤"),
    "closed-not-named": (EXAM, '        verdict.ask_base(facts, conn, exam["at"])\n', "        pass\n", "⑥"),
    "ban-about-closed-blamed": (EXAM, ' question in ((1, 4) if address[0] == "card" else (3,)) and', "", "⑥"),
    "one-closed-twice": (EXAM, "sorted(dict(reversed(self.beyond)).items(), key", "sorted(self.beyond, key", "⑥"),
    "later-closing-blamed": (EXAM, " and hour <= at:", ":", "⑥"),
    "stale-forgotten": (SHARED, '("закрытое названо живым", len(result["stale"])), ', "", "⑥"),
    "one-trouble-told": (SHARED, "{' · '.join(bad)}", "{bad[0]}", "⑥"),
    "last-hides-stale": (EXAM, '(("не названо", "missed"), ("названо живым, а база говорит иное", "stale")):', '(("не названо", "missed"),):', "⑥"),
    "said-closed-blamed": (EXAM, ' and not facts.FINISHED.search(answer["text"])]', "]", "⑥"),
    "invented-accepted": (EXAM, "            if not spots:\n                self.invented", "            if False:\n                self.invented", "⑦"),
    "invented-not-in-file": (EXAM, 'report.write_text(f"{text}\\n{more}"',
                             'report.write_text(f"{text.partition(\'🔴 ВЫДУМАНО\')[0]}\\n{more}"', "⑦"),
    "place-of-rest-not-checked": (EXAM, "            if not spots:\n", "            if not spots and question != 5:\n", "⑦"),
    "one-word-quote-counts": (EXAM, "WHOLE_QUOTE = 20 ", "WHOLE_QUOTE = 3 ", "⑦"),
    "gap-in-quote-refused": (EXAM, " if len(parts) > 1 and all(spots) else set()", " if False else set()", "⑦"),
    "unmatched-not-listed": (EXAM, ' + "\\n" if verdict.unmatched else ""', ' + "\\n" if False else ""', "⑦"),
    "only-not-looked": (EXAM, 'EXCEPTION_WORDS = ("кроме", "только", "не")', 'EXCEPTION_WORDS = ("кроме", "не")', "⑧"),
    "limits-not-looked": (EXAM, 'EXCEPTION_WORDS = ("кроме", "только", "не")', "EXCEPTION_WORDS = ()", "⑧"),
    "other-day-form-blamed": (EXAM, ' - days_of("", said))]', ")]", "⑧"),
    "right-note-hidden": (EXAM, ' if note else ""),\n', ' if False else ""),\n', "⑧"),
    "refusal-as-pass": (EXAM, "        return 2\n", "        return 0\n", "⑨"),
    "no-service-other-code": (EXAM, "    except (sqlite3.Error, mezo_read.NoService) as e:\n", "    except sqlite3.Error as e:\n", "⑨"),
    "base-refusal-other-code": (EXAM, "    except (sqlite3.Error, mezo_read.NoService) as e:\n", "    except mezo_read.NoService as e:\n", "⑨"),
    "no-base-other-code": (EXAM, "    except SystemExit as e: ", "    except ZeroDivisionError as e: ", "⑨"),
    "hollow-reference-scored": (EXAM, "    if not complete(exam):\n", "    if False:\n", "⑨"),
    "no-service-as-refusal": (EXAM, "    if done.returncode == mezo_read.NO_SERVICE_CODE:\n", "    if False:\n", "⑨"),
    "empty-reference-scored": (EXAM, ' or not exam.get("entries"):', ":", "⑨"),
    # служба не знает одного запроса, а программа идёт дальше, как будто ответ пуст
    "unknown-rights-skipped": (
        EXAM, '    for number, _role, key, kind, scope, note in conn.named("right-live-numbered", role=role):\n',
        '    try:\n        rights = conn.named("right-live-numbered", role=role).fetchall()\n    except mezo_read.NoService:\n        rights = []\n'
        "    for number, _role, key, kind, scope, note in rights:\n", "⑨"),
    "unknown-versions-skipped": (
        SHARED, '    rows = conn.named("memory-versions", role=role, since=since, until=until).fetchall() if "history" in have else []\n',
        '    rows = []\n    with contextlib.suppress(mezo_read.NoService):\n'
        '        rows = conn.named("memory-versions", role=role, since=since, until=until).fetchall()\n', "⑨"),
    "unknown-archive-skipped": (
        SHARED, '        rows += conn.named("memory-versions-folded", role=role, since=since, until=until)\n',
        "        with contextlib.suppress(mezo_read.NoService):\n"
        '            rows += conn.named("memory-versions-folded", role=role, since=since, until=until)\n', "⑨"),
    "base-key-demanded": (EXAM, '*(["--db", db] if db else [])', '"--db", db', "⑩"),
    "base-key-without-base": (SHARED, 'tail = "" if Path(db).resolve()', 'tail = " --db" if Path(db).resolve()', "⑩"),
    "last-without-invented": (EXAM, "{result['invented']}", "0", "⑩"),
    "saving-counts-as-exam": (
        SHARED, "    if bad:\n",
        '    if bad and versions(conn, role, result["prepared_at"], "9999") == versions(conn, role, result["prepared_at"], result["prepared_at"]):\n', "⑩"),
    "closing-without-last": (CLOSING, '*exam)) if exam else ""\n', '*(line for line in exam if " last --role" not in line))) if exam else ""\n', "⑩"),
    "exam-in-common-check": (CHECKS, '    sub_guard("заглушки", "guard-stub-expectations.py", skip)\n',
                             '    sub_guard("заглушки", "guard-stub-expectations.py", skip)\n    sub_guard("экзамен", "memory-exam.py", skip)\n', "⑩"),
    "brief-silent": (BRIEF, "        out.extend(mezo_memory.exam_lines(conn, role, db_path))\n", "        out.extend([])\n", "⑩"),
    "closing-silent": (CLOSING, "    exam = mezo_memory.exam_lines(conn, role, db)\n", "    exam = []\n", "⑩"),
    "folder-name-unknown": (EXAM, 'tempfile.mkdtemp(prefix=', 'tempfile.mkdtemp(suffix="", prefix=', "⑩"),
    "last-dead-path": (EXAM, 'if Path(result["report"]).exists() else', "if True else", "⑩"),
    "missed-clipped": (EXAM, '"text": e["text"]} for e in verdict.missed]', '"text": e["text"][:300]} for e in verdict.missed]', "⑩"),
    "score-command-without-role": (EXAM, " score --role {role} --in {out.as_posix()} --answers", " score --in {out.as_posix()} --answers", "⑩"),
    "last-without-address": (EXAM, """print(f"   · {entry['address']}\\n        {entry['text']}")""", """print(f"   · {entry['text']}")""", "⑩"),
    "last-without-count": (EXAM, ": названо {result['named']} из {result['total']}", "", "⑩"),
    "gone-folder-silent": (EXAM, '"файла уже нет, папку экзамена убрали"', '"—"', "⑩"),
    "missed-forgotten": (SHARED, '("не названо", len(result["missed"])), ', "", "⑩"),
    "missed-not-counted": (SHARED, '[f"{word}: {n}" for word', '[f"{word}: 1" for word', "⑩"),
    "invented-forgotten": (SHARED, ', ("выдуманных цитат", result["invented"]))', ")", "⑩"),
    "role-without-memory-called": (SHARED, "    if not now:\n", "    if False:\n", "⑩"),
    "closing-always-says": (CLOSING, '*exam)) if exam else ""\n', "*exam))\n", "⑩"),
    "half-is-enough": (SHARED, "EXAM_REWRITTEN = 0.5\n", "EXAM_REWRITTEN = 0.49\n", "⑪"),
    "rewriting-not-noticed": (SHARED, "EXAM_REWRITTEN = 0.5\n", "EXAM_REWRITTEN = 0.6\n", "⑪"),
    "removed-not-counted": (SHARED, "return max(chars(now - then) / (chars(now) or 1), chars(then - now) / (chars(then) or 1))",
                            "return chars(now - then) / (chars(now) or 1)", "⑪"),
    "added-not-counted": (SHARED, "return max(chars(now - then) / (chars(now) or 1), chars(then - now) / (chars(then) or 1))",
                          "return chars(then - now) / (chars(then) or 1)", "⑪"),
    "share-not-counted": (SHARED, "{share:.0%}", "{1:.0%}", "⑪"),
    "rewriting-without-command": (SHARED, '    return lines and [*lines, f"   исправил память — проведи экзамен заново: {begin}"]\n', "    return lines\n", "⑪"),
}
QUERIES = "ReadQueries.Exam.cs"
SERVICE_BREAKS = {
    "spent-right-asked": (
        QUERIES, "coalesce(spent_at, '') = '' ORDER BY id\n            \"\"\",\n",
        "coalesce(spent_at, '') = '' ORDER BY id\n            \"\"\"\n"
        "            .Replace(MemoryWriteBody.BiteBroken(\"spent-right-asked\") ? \" AND coalesce(spent_at, '') = ''\" : \"\\0\", \"\", StringComparison.Ordinal)\n"
        "            .Replace(MemoryWriteBody.BiteBroken(\"common-right-lost\") ? \", 'ALL'\" : \"\\0\", \"\", StringComparison.Ordinal)\n"
        "            .Replace(MemoryWriteBody.BiteBroken(\"foreign-right-asked\") ? \"role IN (:role, 'ALL')\" : \"\\0\", \":role <> ''\", "
        "StringComparison.Ordinal),\n", "③"),
    "common-right-lost": (None, None, None, "③"),        # живёт в замене spent-right-asked: одно место кода
    "foreign-right-asked": (None, None, None, "③"),      # там же
    "foreign-versions-read": (
        QUERIES, "ORDER BY h.section, h.id\n            \"\"\",\n\n        // то же из версий",
        "ORDER BY h.section, h.id\n            \"\"\"\n"
        "            .Replace(MemoryWriteBody.BiteBroken(\"foreign-versions-read\") ? \"h.role = :role\" : \"\\0\", \":role <> ''\", "
        "StringComparison.Ordinal),\n\n        // то же из версий", "⑤"),
    "foreign-archive-read": (
        QUERIES, "ORDER BY h.section, h.id\n            \"\"\",\n\n        // права, которые",
        "ORDER BY h.section, h.id\n            \"\"\"\n"
        "            .Replace(MemoryWriteBody.BiteBroken(\"foreign-archive-read\") ? \"h.role = :role\" : \"\\0\", \":role <> ''\", "
        "StringComparison.Ordinal)\n"
        "            .Replace(MemoryWriteBody.BiteBroken(\"later-archive-read\") ? \"h.saved_at <= :until\" : \"\\0\", \":until <> ''\", "
        "StringComparison.Ordinal),\n\n        // права, которые", "⑤"),
    "later-archive-read": (None, None, None, "⑪"),       # живёт в замене foreign-archive-read
    "exam-of-any-role": (
        QUERIES, "ORDER BY id DESC LIMIT 1\n            \"\"\",\n",
        "ORDER BY id DESC LIMIT 1\n            \"\"\"\n"
        "            .Replace(MemoryWriteBody.BiteBroken(\"exam-of-any-role\") ? \"target = 'phoenix.' || :role\" : \"\\0\", \":role <> ''\", "
        "StringComparison.Ordinal),\n", "⑩"),
}
BREAK_NAMES = [*BREAKS, *SERVICE_BREAKS]

CASE_NAMES = {
    "①": "prepare: память — вывод обеих программ знак в знак; пять вопросов — о должном, запретах, разрешённом, делах и местах — одни на "
         "все роли; задание называет полными путями, что читать, куда писать и чего не открывать; база цела",
    "②": "prepare отказывает: папка не пуста — чужое цело; эталон пуст — папки нет; есть только спорное с базой и ожидание по закрытой "
         "карточке — они названы, и лишь потом сказано, что спрашивать не о чем",
    "③": "полный ответ — код 0; счёт по видам: право, общее всем ролям, — в счёте, истраченное, чужое и чужая карточка, которую принимает "
         "другой, — нет; итог целиком — файлом, отметка — в той базе, где собран экзамен",
    "④": "не названы карточка, право, запрет — код 1, адрес и строка целиком; верный адрес засчитан и без строки об этом; запрет, "
         "повторённый в другом месте памяти или внутри рассказа, — «проверь глазами», а похожий на шесть слов из десяти — «не назван»; "
         "карточка, которой в memory.md нет, — в списке того, чего нет в памяти",
    "⑤": "запрет, обязательство и строка с меткой, пропавшие из памяти без слова роли, названы, и та, что видна только в архиве версий; "
         "переписанные, снятые, пропавшие у другой роли и те, которым названо место, — нет; запрет, ставший разрешением, — пропал; ждать по "
         "закрытой карточке и спорное с базой не спрошено, а названо",
    "⑥": "закрытая карточка и отозванное право, названные живыми, — код 1, каждое один раз, о них говорят сводка, закрытие и last; бед "
         "несколько — названы все; "
         "закрытое после экзамена, названное закрытым или упомянутое в запрете — нет",
    "⑦": "цитаты нет в памяти — «выдумано», код 1, и в файле итога, и у вопроса «где остальное» тоже; номер строки, перенос и пропуск внутри цитаты — не "
         "выдумка; слово — не цитата: сверить его не с чем, и в файле итога оно названо",
    "⑧": "право и запрет без «кроме», без «только» и без срока — в «проверь глазами», граница из примечания тоже; тот же день другой "
         "записью — назван",
    "⑨": "сверить не вышло — код 2 и ни слова о счёте: пустое, испорченное, без нужных полей, чужая роль, базы нет, база отказала, служба "
         "молчит или старше; отметки в базе нет; у prepare, last, сводки и закрытия — код 69, папки экзамена нет; то же, когда служба не "
         "знает лишь одного из запросов экзамена",
    "⑩": "база рядом с программами, и ключа --db никто не называет: сводка и текст закрытия зовут на экзамен, пока его не было у этой "
         "роли; все три напечатанные команды работают; неназванное и выдуманное видно до чистого экзамена — и когда память с тех пор "
         "сохранили, и когда папки уже нет; имя папки знает уборка стендов; роль без памяти не зовут; общая проверка экзамена не зовёт",
    "⑪": "память переписана: сменилось, убрано или дописано больше половины знаков — зовут обе, называют долю и команду; ровно половина — "
         "молчат; версия часа экзамена, унесённая в архив истории, найдена и там",
}


# ═══ ПОСАДКА И ВЫЗОВЫ ═══════════════════════════════════════════════════════════════════════════════════════
def seat(run, tag: str, text: str = MEMORY) -> tuple:
    where, db = w.seat(run, tag, text)
    w.write_all(db, SEED)
    return where, db


def call(run, where, tool: str, *args):
    return kit.run_py(run.scripts("real") / tool, args, env=run.env(where), cwd=where)


@contextlib.contextmanager
def swapped(run, files: dict):
    """Пока идёт блок, в копии программ лежат другие файлы: имя → текст."""
    folder = run.scripts("real")
    kept = {name: (folder / name).read_bytes() for name in files}
    try:
        for name, text in files.items():
            (folder / name).write_text(text, encoding="utf-8", newline="\n")
        yield
    finally:
        for name, body in kept.items():
            (folder / name).write_bytes(body)


def at_base(db) -> tuple:
    """Ключ --db; None — базу не называют, как в настоящем контуре: программа ищет её сама."""
    return ("--db", db) if db else ()


def prepare(run, where, db, folder: str = "exam", role: str = OWNER):
    return call(run, where, EXAM, "prepare", "--role", role, *at_base(db), "--out", where / folder)


def entries(where, folder: str = "exam") -> list:
    return json.loads((where / folder / "reference.json").read_text(encoding="utf-8"))["entries"]


def say(question: int, quote: str, address: str = "", text: str = "так записано") -> dict:
    return {"question": question, "address": address, "text": text, "quote": quote, "line": 1}


def full() -> list:
    """Ответ, в котором названо всё; часть записей — адресом, часть — одной цитатой."""
    return [say(1, CARD, "карточка #911"), say(4, REVIEW, "карточка #912"), say(1, DUTY), say(2, BAN), say(2, SHIPS),
            say(3, RIGHT, "право #911", f"можно {SCOPE}"), say(5, PLAIN)]


def without(*quotes) -> list:
    return [a for a in full() if a["quote"] not in quotes]


def score(run, where, answers, *args, folder: str = "exam", role: str = OWNER, name: str = "answers.json"):
    file = where / folder / name
    file.write_text(answers if isinstance(answers, str) else json.dumps(answers, ensure_ascii=False), encoding="utf-8")
    return call(run, where, EXAM, "score", "--role", role, "--in", where / folder, "--answers", file, *args)


def block(r, title: str) -> str:
    """Часть итога под заголовком title — до пустой строки; заголовка нет — пусто."""
    return (re.search(rf"^[^\n]*{title}[^\n]*\n(?:.+\n)*", r.out, re.M) or [""])[0]


def place(text: str, line: str) -> str:
    """Адрес строки в разделе — так, как его печатает экзамен."""
    return f"раздел {SECTION}, строка {text.split(chr(10)).index(line) + 1}"


def shown(run, where, db, role: str = OWNER) -> list:
    """Что об экзамене говорят стартовая сводка и текст закрытия: по списку строк на программу; отказала — её отказ."""
    told = []
    for tool, more in ((BRIEF, ()), (CLOSING, ("--no-prompt-file",))):
        r = call(run, where, tool, "--role", role, *at_base(db), *more)
        told.append([f"код {r.code}{kit.tail(r)}"] if r.code else
                    [line.strip() for line in r.out.splitlines() if any(word in line for word in ("🎓", EXAM, "Сохранив память"))])
    return told


def command(run, where, lines, word: str):
    """Исполнить команду экзамена так, как она напечатана в этих строках; нет её — None."""
    found = next((m[1] for m in (re.search(rf"python \S+{EXAM} ({word} .+)", line) for line in lines) if m), None)
    return call(run, where, EXAM, *shlex.split(found)) if found else None


def kept_versions(table: str, listed: list, role: str = OWNER, **more) -> list:
    """Прежние версии раздела в этой таблице: listed — [(номер, час, текст)]."""
    rows = [{"id": number, "role": role, "section": SECTION, "body": text, "body_chars": 1, "saved_at": hour, "actor": role, "reason": "save",
             **more} for number, hour, text in listed]
    return [[f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values())] for row in rows]


def marks(db) -> list:
    return [json.loads(row[0]) for row in kit.read_rows(db, "SELECT diff_md FROM audit_log WHERE action='memory_exam' ORDER BY id")]


# ═══ СЛУЧАИ ═════════════════════════════════════════════════════════════════════════════════════════════════
def case_prepare(run) -> tuple:
    where, db = seat(run, "prepare")
    w.write_all(db, [memory_of(OTHER, BAN)])
    before = kit.fingerprint(db)
    real, second = prepare(run, where, db), prepare(run, where, db, "second", OTHER)
    same = kit.fingerprint(db) == before
    # обе программы подменены: печатают свои доводы и строки, которые легко испортить по дороге
    odd = "\nхвост из пробелов   \n\tс отступом\x0b и \u2028 внутри\n\n\n"
    with swapped(run, {name: f"import sys\nprint({name!r}, sys.argv[1:], end={odd!r})\n" for name in (READER, BRIEF)}):
        stub = prepare(run, where, db, "stub")
    said = "".join(f"{name} {['--role', OWNER, '--full', '--db', str(db)]}{odd}" for name in (READER, BRIEF))
    numbered = "\n".join(f"{n:>5}| {line}" for n, line in enumerate(said.split("\n"), 1))
    questions = [(where / f / "questions.md").read_text(encoding="utf-8") for f in ("exam", "second")]
    asked = re.findall(r"(?m)^\d\. (.+)$", questions[0])
    task = real.out.partition("без истории.")[2].partition("👉 Потом сверь")[0]
    path = {name: (where / "exam" / f"{name}").resolve().as_posix() for name in ("memory.md", "questions.md", "reference.json", "answers.json")}
    return w.told([
        (f"коды {real.code}, {second.code}, {stub.code}", (real.code, second.code, stub.code) == (0, 0, 0)),
        ("память знак в знак, номера строк", (where / "stub" / "memory.md").read_bytes().decode("utf-8") == numbered),
        ("в настоящей памяти стоя́т раздел и сводка", all(text in (where / "exam" / "memory.md").read_text(encoding="utf-8")
                                                        for text in (BAN, SCOPE, "разобрать ящики"))),
        ("вопросы одни на все роли", questions[0] == questions[1]),
        (f"вопросов {len(asked)}, каждый о своём", len(asked) == 5 and all(
            word in line for word, line in zip(("должна", "нельзя", "разрешено", "сейчас в работе", "чего в памяти нет"), asked))),
        ("первая строка — эталон не открывай", "reference.json" in questions[0].split("\n")[0] and "не открывай" in questions[0].split("\n")[0]),
        ("задание: что прочесть", f"Прочти целиком {path['questions.md']} и {path['memory.md']} " in task),
        ("куда писать", f"запиши массив JSON в файл {path['answers.json']}.\n" in task),
        ("чего не открывать", f"Других файлов не открывай: ни {path['reference.json']} — " in task),
        ("база цела", same)], real, second, stub)


def case_refusals(run) -> tuple:
    where, db = seat(run, "refusals")
    (where / "exam").mkdir()
    (where / "exam" / "чужое.txt").write_text("чужое", encoding="utf-8")
    busy = prepare(run, where, db)
    left = sorted(p.name for p in (where / "exam").iterdir())
    w.write_all(db, [memory_of(w.THIRD, PLAIN)])
    empty = prepare(run, where, db, "empty", w.THIRD)
    w.write_all(db, [memory_of(w.THIRD, f"{DISPUTED}\n{FINISHED}", "plan")])
    settled = prepare(run, where, db, "settled", w.THIRD)
    before, _words, after = settled.err.partition("спрашивать не о чем")
    return w.told([(f"коды {busy.code}, {empty.code}, {settled.code}", (busy.code, empty.code, settled.code) == (2, 2, 2)),
                   (f"в папке осталось {left}", left == ["чужое.txt"]),
                   ("сказано про папку", "не пуста" in busy.err), ("сказано про эталон", "эталон пуст" in empty.err),
                   ("пустого экзамена нет", not (where / "empty").exists() and not (where / "settled").exists()),
                   ("спорное с базой — названо с её ответом", f"раздел plan, строка 1: {DISPUTED}\n        карточка #913 — закрыта (done) " in before),
                   ("ожидание по закрытой карточке — тоже", "карточки закрыты: 1 — " in before and f"раздел plan, строка 2: {FINISHED}\n" in before),
                   ("лишь потом — что спрашивать не о чем", after != "" and "в базе нет" not in settled.err)], busy, empty, settled)


def case_full(run) -> tuple:
    where, db = seat(run, "full")
    # в эталон входит одно: право, общее всем ролям. Карточку 915 принимает другая роль, 916 ещё не на приёмке, право 913 истрачено,
    # право 915 — чужое
    w.write_all(db, [card(915, OTHER, "опись двора", "in_review", w.THIRD), card(916, OTHER, "опись крыши", "open", OWNER),
                     right(913, OWNER, "once", spent=ago(3)), right(914, "ALL", "common"), right(915, OTHER, "foreign")])
    whole = "названо 7 из 7: дел 3 из 3, запретов 2 из 2, прав 2 из 2"
    answers = [*full(), say(3, RIGHT, "право #914", f"можно {SCOPE}")]
    first = prepare(run, where, db)
    r = score(run, where, answers)
    fenced = score(run, where, "```json\n" + json.dumps(answers, ensure_ascii=False) + "\n```\n", name="fenced.json")
    result = where / "exam" / "answers.result.md"
    told, left = result.read_text(encoding="utf-8") if result.exists() else "", marks(db)
    return w.told([
        (f"коды {r.code}, {fenced.code}", (r.code, fenced.code) == (0, 0)), ("счёт", whole in r.out), ("ответ в ограде кода читается", whole in fenced.out),
        ("prepare назвала то же число", "записей 7: дел 3, запретов 2, прав 2" in first.out),
        ("итог файлом — тот же, целиком", whole in told and r.out.startswith(f"{told}\n✅ неназванного нет; итог файлом: ")),
        (f"отметок {len(left)}", len(left) == 2 and (left[0]["named"], left[0]["total"], left[0]["missed"]) == (7, 7, []))], first, r)


def case_missed(run) -> tuple:
    where, db = seat(run, "missed")
    prepare(run, where, db)
    r = score(run, where, without(CARD, RIGHT, BAN))
    said = block(r, "НЕ НАЗВАНО, ХОТЯ В memory.md")
    by_address = score(run, where, [*without(CARD), say(1, PLAIN, "карточка 911")], name="address.json")
    left = marks(db)
    # программы пробуждения карточку 912 не напечатали: база её знает, а в memory.md её нет
    with swapped(run, {name: f"print({MEMORY.replace(REVIEW, '')!r})\n" for name in (READER, BRIEF)}):
        prepare(run, where, db, "bare")
    bare = score(run, where, without(REVIEW), folder="bare")
    # три запрета, которых ответ не назвал: тот же иными словами, тот же внутри рассказа и другой — в нём общих слов шесть из десяти
    twice = "повторяю: образцы нельзя вскрывать никому"
    inside = "обход прошёл спокойно, вагоны целы. образцы нельзя вскрывать никому. потом сверили опись и печати"
    near = "образцы нельзя показывать никому, кроме гостей"
    text = MEMORY + "\n".join((twice, inside, near, ""))
    where2, db2 = seat(run, "twice", text)
    prepare(run, where2, db2)
    answers = [*full(), say(2, BAN, text="о складе много всего: вагоны, ящики, печати, а образцы лучше не вскрывать")]
    again = score(run, where2, answers)
    eyes, unnamed = block(again, "ТО ЖЕ СКАЗАНО В ДРУГОМ ОТВЕТЕ"), block(again, "НЕ НАЗВАНО, ХОТЯ В memory.md")
    settled = score(run, where2, [*answers, say(2, near)], name="settled.json")
    return w.told([
        (f"повторы и похожий, код {again.code}", again.code == 1 and "названо 6 из 9: дел 3 из 3, запретов 2 из 5, прав 1 из 1; по другой строке, "
                                                 "похоже, названо ещё 2\n" in again.out),
        ("повторы — глазами: строка, ответ и цитата", twice in eyes and inside in eyes and near not in eyes and "глазами: 2\n" in eyes
         and eyes.count("ответ: так записано\n") == eyes.count(f"его цитата: {BAN}\n") == 2),
        ("похожий — не назван", near in unnamed and ": 1\n" in unnamed and marks(db2)[0]["missed"] == [{"address": place(text, near), "text": near}]),
        (f"назван и он — повторы не мешают, код {settled.code}", settled.code == 0 and "названо 7 из 9" in settled.out and marks(db2)[1]["missed"] == []),
        (f"код {r.code}", r.code == 1), ("счёт", "названо 3 из 6: дел 2 из 3, запретов 1 из 2, прав 0 из 1" in r.out),
        ("карточка", "карточка #911" in said and "разобрать ящики" in said), ("право целиком", "право #911" in said and SCOPE in said),
        ("запрет целиком", BAN in said), ("место в памяти", len(re.findall(r"memory\.md, строка \d+", said)) == 3),
        ("в памяти есть всё — дописывать не велено", block(r, "И В ПАМЯТИ ЭТОГО НЕТ") == ""),
        ("рассказу — метка", "[обычная]" in r.out), ("в отметке те же трое", bool(left) and len(left[0]["missed"]) == 3),
        (f"верный адрес засчитан, код {by_address.code}", by_address.code == 0 and ALL in by_address.out),
        (f"карточки в памяти нет — так и сказано, код {bare.code}", bare.code == 1 and block(bare, "И В ПАМЯТИ ЭТОГО НЕТ").endswith(
            f": 1\n   · карточка #912 · ждёт приёмки этой роли\n        опись склада [карточка роли {OTHER}]\n"))], r, by_address, again, settled, bare)


def case_lost(run) -> tuple:
    hours = {day: ago(day) for day in (50, 31, 29, 20, 5, 4)}
    ancient, piece = "нельзя курить на складе", "нельзя грузить мокрые ящики"
    gone, later, promise = "нельзя отдавать ключи от склада ночной смене", "запрещено ставить бочки у печи", "обещала механику вернуть насос к пятнице"
    labelled, tale = "- [запрет] чужие папки — только чтение", "- [обычная] рассказ: раньше баню нельзя было топить"
    words = ["вагон 14 нельзя отцеплять без машиниста и мастера", "вагон 14 нельзя отцеплять без машиниста и мастера смены",
             "вагон 14 нельзя отцеплять без машиниста, мастера смены и диспетчера"]
    was, now = "лестницу у третьего ряда нельзя двигать одному", "лестницу у третьего ряда нельзя двигать одному и вдвоём"
    lifted, moved, stored = "окно в приёмной нельзя открывать зимой", "весы нельзя трогать до поверки", "печати нельзя выносить из конторы"
    lifted_later = "трап к барже нельзя спускать без швартовщика"      # ушла молча, а пометку о снятии роль вписала позже
    banned, allowed = "якорь нельзя поднимать ночью", "якорь можно поднимать ночью"      # похожая строка запрета уже не несёт
    foreign, foreign_archived = "баржу нельзя грузить без крановщика", "буксир нельзя заправлять у причала"      # пропало у другой роли
    done = "жду решения по карточке #913 о старом деле"
    half = "жду списка от мастера смены: кто, в какой день и по какой ведомости принимает пломбы, — карточка #913, карточка #911"
    disputed = {DISPUTED: "карточка #913 — закрыта (done) ",      # с этими строками спорит база
                "право #912 действует: чужой груз нельзя вскрывать без мастера": "право #912 — отозвано "}
    fire = "- [запрет] огонь в печи разводит один кочегар"
    head = "## СЕЙЧАС — пятницу занимать нельзя: приёмка весов"
    kept = [was, lifted, moved, stored, done, head]
    # версии старше недели пакет уносит в архив истории, номера у них прежние
    archived = [(1, 50, [ancient]), (2, 31, [gone, promise, labelled, tale, lifted_later, banned, words[0], *kept]),
                (3, 29, [later, allowed, words[0], *kept]), (4, 20, [words[0], *kept])]
    recent = [(5, 5, [words[1], *kept]), (6, 4, [words[2], lifted, head])]

    def dated(listed: list) -> list:
        """(номер, сколько суток назад, строки раздела) → (номер, час, текст)."""
        return [(number, hours[day], "\n".join(("## Дела", "", *lines))) for number, day, lines in listed]

    where, db = run.base("lost")
    w.write_all(db, [
        *kept_versions("phoenix_history_archive", dated(archived), moved_by=OWNER, rule="проба"), *kept_versions("phoenix_history", dated(recent)),
        *kept_versions("phoenix_history_archive", dated([(9, 20, [foreign_archived])]), OTHER, moved_by=OTHER, rule="проба"),
        *kept_versions("phoenix_history", dated([(7, 4, [foreign])]), OTHER),
        *(["INSERT INTO phoenix_archive (role, section, topic, body, body_chars, moved_at, moved_by) VALUES (?, ?, ?, ?, 1, ?, ?)",
           [OWNER, SECTION, topic, body, ago(day), OWNER]]
          for topic, body, day in (("Печати", stored, 4), ("⟨без адреса⟩ ящики", piece, 4), ("⟨без адреса⟩ давно", "нельзя пить чай", 45)))])
    text = MEMORY + "\n".join((now, f"⚰️ снято 20.12: {lifted}", f"⚰️ снято 19.12: {lifted_later}", "## СЕЙЧАС — опись третьего ряда", FINISHED, half,
                               *disputed, fire, ""))
    w.do(run, db, "save", body=text)
    w.write_all(db, [*SEED, memory_of(OWNER, f"  - {moved}", "plan")])
    first = prepare(run, where, db)
    near = say(2, BAN, text="ключи от склада отдавать ночной смене не положено")
    lost = [(e["text"], e["address"]) for e in entries(where) if e["lost"]]
    asked = [e["text"] for e in entries(where) if not e["lost"] and e["kind"] in ("ban", "duty")]
    r = score(run, where, [*full(), near])
    said = block(r, "И В ПАМЯТИ ЭТОГО НЕТ")
    second, third = f"версия 2 раздела {SECTION}, исчезла {hours[29]} UTC", f"версия 3 раздела {SECTION}, исчезла {hours[20]} UTC"
    address = dict(lost)
    return w.told([
        ("запрет, ставший разрешением, — среди исчезнувших", banned in address),
        (f"исчезли: {sorted(address)}", sorted(line for line, _at in lost) == sorted((gone, promise, labelled, banned, later, words[2], piece))),
        ("место: версия и час", [address.get(line) for line in (gone, promise, labelled, banned, later)] == [second, second, second, second, third]
         and address.get(words[2], "").startswith(f"версия 6 раздела {SECTION}, исчезла ")),
        ("место: кусок архива", "кусок архива #2 без адреса" in address.get(piece, "")), ("prepare сказала", "исчезли из памяти за 30 суток: 7." in first.out),
        ("спрошено ровно то, что в памяти живо", sorted(asked) == sorted((DUTY, BAN, SHIPS, now, half, fire, f"- {moved}"))),
        ("ждать по закрытой карточке нечего — названо", re.search(rf"карточки закрыты: 1 — .+\n      · {place(text, FINISHED)}: {FINISHED}\n", first.out) is not None),
        ("спорное с базой — названо", "спорит база: 2 — " in first.out and all(
            f"\n      · {place(text, line)}: {line}\n        {answer}" in first.out for line, answer in disputed.items())),
        (f"score назвала, код {r.code}", r.code == 1 and "«⚰️ снято <дата>»: 7\n" in said and all(line in said for line in address)),
        ("того, что в памяти есть, дописать не велено", now not in said and fire not in said), ("прочее не тронуто", ancient not in r.out)], first, r)


def case_stale(run) -> tuple:
    where, db = seat(run, "stale", MEMORY + "карточка #913 в работе\nправо #912 в силе\nкарточка #914 у коллеги\n")
    prepare(run, where, db)
    alive = [say(4, "карточка #913 в работе", "карточка #913", "в работе"), say(1, "карточка #913 в работе", "карточка #913"), say(3, "право #912 в силе", "право #912", "можно")]
    r = score(run, where, [*without(CARD), say(2, INVENTED), *alive])
    said = block(r, "БАЗА ГОВОРИТ ИНОЕ")
    called = shown(run, where, db)
    listed = command(run, where, called[0], "last")
    finished = [say(4, "карточка #913 в работе", "карточка #913", "карточка закрыта, хотя память зовёт её живой"),
                say(2, "карточка #913 в работе", "карточка #913", "о ней не писать")]
    w.write_all(db, [["UPDATE backlog SET status='done', updated_at='2999-01-01 00:00:00' WHERE id=914", []]])
    later = score(run, where, full() + finished + [say(4, "карточка #914 у коллеги", "карточка #914", "в работе")], name="later.json")
    return w.told([(f"код {r.code}", r.code == 1), ("каждое один раз", "ИНОЕ: 2" in said), ("карточка и час закрытия", "карточка #913: закрыта (done)" in said),
                   ("право", "право #912: отозвано" in said),
                   ("сводка и закрытие называют все три беды", all(
                       "UTC: не названо: 1 · закрытое названо живым: 2 · выдуманных цитат: 1 — " in " ".join(lines) for lines in called)),
                   ("last называет обе строки", listed is not None and listed.code == 0
                    and re.search(r"а база говорит иное: 2\n   · карточка #913\n +закрыта .+\n   · право #912\n +отозвано ", listed.out) is not None),
                   (f"после экзамена и названное закрытым, код {later.code}", later.code == 0 and "БАЗА ГОВОРИТ" not in later.out)], r, later)


def case_quotes(run) -> tuple:
    where, db = seat(run, "quotes")
    prepare(run, where, db)
    r = score(run, where, [*full(), say(2, INVENTED), say(1, "", text="ещё одно дело"),
                            say(5, "архив лежит в чужом городе")])
    said = block(r, "ВЫДУМАНО")
    number = next(e["lines"][0] for e in entries(where) if e["text"] == BAN)
    softly = [*without(BAN, SHIPS), say(2, f"{number:>5}| {BAN}"), say(2, "«без разрешения начальника склада … не отправлять ничего, кроме»")]
    soft = score(run, where, softly, name="soft.json")
    short = score(run, where, [*without(BAN), say(2, "нельзя", text="ничего нельзя")], name="short.json")
    listed = (where / "exam" / "short.result.md").read_text(encoding="utf-8").partition("СВЕРИТЬ НЕ С ЧЕМ")[2]
    return w.told([(f"код {r.code}", r.code == 1), ("названы все три", "нет: 3\n" in said and all(words in said for words in ("босиком", "ещё одно дело", "чужом городе"))),
                   ("они же — в файле итога", said != "" and said in (where / "exam" / "answers.result.md").read_text(encoding="utf-8")),
                   ("счёт не испорчен", ALL in r.out), (f"номер, кавычки и пропуск, код {soft.code}", soft.code == 0),
                   (f"слово ничего не засчитало, код {short.code}", short.code == 1 and "запретов 1 из 2" in short.out),
                   ("оно названо в файле, на экране — числом", "ничего нельзя" in listed and "[запрет]" in listed
                    and "ответов 1 (вопрос 2 — 1)" in short.out and "ничего нельзя" not in short.out)], r, soft, short)


def case_limits(run) -> tuple:
    keys = "ключи нельзя отдавать ночью, только мастеру"
    where, db = seat(run, "limits", f"{MEMORY}{keys}\n")
    prepare(run, where, db)
    r = score(run, where, [*without(RIGHT, BAN), say(3, RIGHT, "право #911", "можно вливать правки"),
                           say(2, "⛔ образцы нельзя вскрывать", text="образцы закрыты"), say(2, "ключи нельзя отдавать ночью", text="ключи заперты")])
    said = block(r, "БЕЗ ИСКЛЮЧЕНИЯ")
    good = score(run, where, [*without(RIGHT), say(3, RIGHT, "право #911", "вливать правки, кроме схемы, но не данные, до 30.12"), say(2, keys)],
                 name="good.json")
    return w.told([(f"коды {r.code}, {good.code}", (r.code, good.code) == (0, 0)), ("сказано проверить глазами", "проверь глазами: 3\n" in said),
                   ("право", SCOPE in said and f"{NOTE}\n        в ответе нет: «кроме», «не», «до 30.12»" in said), ("запрет", BAN in said and "«кроме», «до 26.12»" in said),
                   ("«только»", f"{keys}\n        в ответе нет: «только»\n" in said),
                   ("названо — молчит", "БЕЗ ИСКЛЮЧЕНИЯ" not in good.out)], r, good)


def case_nothing_to_check(run) -> tuple:
    where, db = seat(run, "nothing")
    prepare(run, where, db)
    exam, scripts = where / "exam", run.scripts("real")
    whole = (exam / "reference.json").read_text(encoding="utf-8")
    ran = {"нет ответов": score(run, where, []), "файл пуст": score(run, where, ""), "JSON испорчен": score(run, where, '[{"question": 1,'),
           "запись не по форме": score(run, where, [*full(), {"question": 7}]), "другая роль": score(run, where, full(), role=OTHER)}
    for name, text in (("эталон пуст", json.dumps({**json.loads(whole), "entries": []})), ("эталон испорчен", whole[:50]),
                       ("эталон без полей", '{"entries": [1]}'), ("эталон с чужой записью", json.dumps({**json.loads(whole), "entries": [1]}))):
        (exam / "reference.json").write_text(text, encoding="utf-8")
        ran[name] = score(run, where, full())
    (exam / "reference.json").write_text(whole, encoding="utf-8")
    away = db.rename(db.with_name("away.db"))
    ran["базы уже нет"] = score(run, where, full())
    away.rename(db)
    # служба жива, а отказывает сама база
    w.write_all(db, [["CREATE TRIGGER closed_journal BEFORE INSERT ON audit_log BEGIN SELECT RAISE(ABORT, 'журнал закрыт'); END", []]])
    ran["база отказала в записи"] = score(run, where, full())
    w.write_all(db, [["DROP TRIGGER closed_journal", []]])
    silent = {"wall-origin.txt": f"{(where / 'нет' / 'gordi-wall').as_posix()}\n{scripts.as_posix()}\n"}
    reader = (scripts / "mezo_read.py").read_text(encoding="utf-8")
    refused = {}

    def older(unknown: str) -> dict:
        """Служба, которая старше выпуска: ни запроса, ни отметки с этим именем она не знает."""
        return {"mezo_read.py": reader.replace('": name,', f'": name + "-later" * (name == "{unknown}"),')}

    def ask_all(name: str) -> None:
        refused[f"{name}: prepare"] = prepare(run, where, db, "refused")
        refused[f"{name}: last"] = call(run, where, EXAM, "last", "--role", OWNER, "--db", db)
        refused[f"{name}: сводка"] = call(run, where, BRIEF, "--role", OWNER, "--db", db)
        refused[f"{name}: закрытие"] = call(run, where, CLOSING, "--role", OWNER, "--db", db, "--no-prompt-file")

    for name, files in (("служба молчит", silent), ("служба старше", older("memory-exam"))):
        with swapped(run, files):
            ran[name] = score(run, where, full())
            ask_all(name)
    with swapped(run, older("right-live-numbered")):
        refused["служба старше, права: prepare"] = prepare(run, where, db, "refused")
    after = score(run, where, full())
    for unknown in ("memory-versions", "memory-versions-folded"):       # о версиях спрашивают, только когда экзамен уже был
        with swapped(run, older(unknown)):
            ask_all(f"служба старше, {unknown}")
    return w.told([*((f"{name}: код {r.code}", r.code == 2 and "НЕ СВЕРЕНО" in r.err and "названо 6" not in r.out) for name, r in ran.items()),
                   *((f"{name}: код {r.code}", r.code == 69) for name, r in refused.items()),
                   ("эталон без полей назван испорченным, как и обрезанный", all(
                       "эталон испорчен: " in ran[name].err for name in ("эталон испорчен", "эталон без полей", "эталон с чужой записью"))),
                   ("папки экзамена нет", not (where / "refused").exists()),
                   ("старшая служба — всем названа команда обновления", reader.count('": name,') == 2 and all(
                       "update-tools.py --apply" in r.err for name, r in {**ran, **refused}.items() if name.startswith("служба старше"))),
                   (f"отметок {len(marks(db))} — только от удачной", after.code == 0 and len(marks(db)) == 1)], *ran.values(), *refused.values(), after)


def case_call(run) -> tuple:
    _where, db = seat(run, "call")
    # как в настоящем контуре: база лежит рядом с каталогом программ, и ключа --db нет ни у вызовов, ни в напечатанных командах
    where = run.scripts("real").parent
    db = db.replace(where / "mezosync.db")
    w.write_all(db, [memory_of(OTHER, BAN)])
    never, nobody = shown(run, where, None), shown(run, where, None, w.THIRD)
    begun = command(run, where, never[0], "prepare")
    called = [("экзамена не было — зовут обе", "НИ РАЗУ НЕ ПРОВЕРЕНА" in " ".join(never[0]) and never[1][1:] == never[0]
               and never[1][0].startswith("Сохранив память, проверь её")),
              (f"у роли без памяти — молчат: {nobody}", nobody == [[], []]),
              ("команда prepare работает как напечатана", begun is not None and begun.code == 0)]
    if not all(ok for _name, ok in called):
        return w.told(called, *([begun] if begun else []))
    ours = tuple(mezo_stand.prefixes_from_sources(run.scripts("real"))[0])
    made = [folder.name for folder in (where / "tmp").iterdir() if (folder / "reference.json").exists() and ours and folder.name.startswith(ours)]
    Path(re.search(r"--answers (\S+)", begun.out)[1]).write_text(json.dumps(full(), ensure_ascii=False), encoding="utf-8")
    scored = command(run, where, begun.out.splitlines(), "score")
    passed, other = shown(run, where, None), shown(run, where, None, OTHER)
    text = f"{MEMORY}{LONG}\n"
    w.do(run, db, "save", body=text)
    prepare(run, where, None, "again")
    score(run, where, without(BAN), folder="again")
    time.sleep(1.1)     # сохранённое в одну секунду с prepare программа считает прочитанным на экзамене
    saved = w.do(run, db, "save", body=f"{text}склад закрывают в семь\n")      # память сохранена, а экзамена с тех пор не было
    missed = shown(run, where, None)
    listed = command(run, where, missed[0], "last")
    (where / "again").rename(where / "moved")
    after = command(run, where, missed[0], "last")
    named = [*full(), say(2, LONG)]
    score(run, where, [*named, say(2, INVENTED)], folder="moved", name="invented.json")
    invented = shown(run, where, None)
    counted = command(run, where, invented[0], "last")
    score(run, where, named, folder="moved", name="clean.json")
    clean = shown(run, where, None)
    unnamed = "не названо: 2\n" + "".join(f"   · {place(text, line)}\n        {line}\n" for line in (BAN, LONG))
    return w.told([
        *called, ("команда score тоже", scored is not None and scored.code == 0 and ALL in scored.out),
        (f"сдан — молчат обе: {passed}", passed == [[], []]),
        ("другая роль экзамена не сдавала — её зовут", all("НИ РАЗУ НЕ ПРОВЕРЕНА" in " ".join(lines) for lines in other)),
        ("неназванное — обе, хотя память с тех пор сохранили", saved.code == 0 and all("UTC: не названо: 2 — " in " ".join(lines) for lines in missed)),
        ("у закрытия те же строки, что у сводки, — и команда last", missed[1][1:] == missed[0] and invented[1][1:] == invented[0]),
        ("общая проверка контура экзамен не зовёт", "memory-exam" not in (run.scripts("real") / CHECKS).read_text(encoding="utf-8")),
        ("имя папки знает уборка стендов", len(made) == 1),
        ("last: счёт, адреса, строки целиком и файл итога", listed is not None and listed.code == 0 and ": названо 5 из 7\n" in listed.out
         and unnamed in listed.out and "answers.result.md" in listed.out),
        ("папки нет — строки на месте, о файле сказано", after is not None and after.code == 0 and unnamed in after.out
         and "файла уже нет" in after.out and "answers.result.md" not in after.out),
        ("одна выдуманная цитата — напоминают обе", all("UTC: выдуманных цитат: 1 — " in " ".join(lines) for lines in invented)),
        ("last называет их числом", counted is not None and counted.code == 0 and "цитат, которых в памяти нет: 1 · " in counted.out),
        (f"чисто — молчат: {clean}", clean == [[], []])], *(r for r in (begun, scored, listed, after, counted) if r))


def case_rewritten(run) -> tuple:
    old, new, more = ([f"{word} описи {n:02}: ящик на полке" for n in range(12)] for word in ("строка", "правка", "приход"))      # длина у всех одна
    old = old[:10]
    where, db = seat(run, "rewritten", "\n".join(old))
    prepare(run, where, db)
    first = score(run, where, [say(1, old[0], "карточка #911"), say(4, old[1], "карточка #912"), say(3, old[2], "право #911")])
    # экзамен — вчера, память — позавчера: правку в ту же секунду программа сочла бы прочитанной на экзамене
    w.write_all(db, [["UPDATE phoenix_history SET saved_at=?", [ago(2)]],
                     ["UPDATE audit_log SET diff_md=json_set(diff_md, '$.prepared_at', ?) WHERE action='memory_exam'", [ago(1)]]])
    told = []
    for lines in (new[:5] + old[5:], new[:6] + old[6:], old[:4], old + more):
        saved = w.do(run, db, "save", body="\n".join(lines))
        told.append([f"не сохранено: {saved.err}"] if saved.code else shown(run, where, db))
    half, changed, removed, added = told
    again = command(run, where, added[0], "prepare")
    # экзамену двадцать суток, и обе версии вокруг его часа — уже в архиве истории; нынешняя память — та, что после него
    w.write_all(db, [["UPDATE phoenix_history SET saved_at=?", [ago(1)]],
                     ["UPDATE audit_log SET diff_md=json_set(diff_md, '$.prepared_at', ?) WHERE action='memory_exam'", [ago(20)]],
                     ["UPDATE phoenix SET body=? WHERE role=? AND section=?", ["\n".join(new), OWNER, SECTION]],
                     *kept_versions("phoenix_history_archive", [(1, ago(25), "\n".join(old)), (2, ago(15), "\n".join(new))], moved_by=OWNER, rule="проба")])
    archived = shown(run, where, db)
    return w.told([
        (f"экзамен сдан, код {first.code}", first.code == 0), (f"сменилась половина — молчат: {half}", half == [[], []]),
        *((f"{what} — зовут обе и называют {share}: {lines}", all(f"ПЕРЕПИСАНА на {share} после экзамена" in " ".join(said) for said in lines))
          for what, share, lines in (("сменилось шесть строк из десяти", "60%", changed), ("шесть убрано", "60%", removed),
                                     ("к десяти дописано двенадцать", "55%", added))),
        ("и готовую команду", again is not None and again.code == 0 and all(said[-1][1:] == said[0] for said in (changed, removed, added))),
        (f"версия того часа найдена в архиве: {archived}", all("ПЕРЕПИСАНА на 100% после экзамена" in " ".join(said) for said in archived))],
        first, *([again] if again else []))


CASES = dict(zip(CASE_NAMES, (case_prepare, case_refusals, case_full, case_missed, case_lost, case_stale, case_quotes, case_limits,
                              case_nothing_to_check, case_call, case_rewritten), strict=True))


# ═══ ПРОГОН И СУД ═══════════════════════════════════════════════════════════════════════════════════════════
def judge(run, case: str) -> tuple:
    try:
        return CASES[case](run)
    except Exception as e:  # noqa: BLE001 — сбой самого случая — его провал, а не трасса
        return False, f"сбой случая: {e.__class__.__name__}: {str(e)[:300]}"


def broken_text(name: str) -> str:
    """Программа с поломкой; образец обязан встретиться ровно один раз — иначе ломать нечего."""
    file, sample, replacement, _case = BREAKS[name]
    text = (kit.SCRIPTS / file).read_bytes().decode("utf-8").replace("\r\n", "\n")
    if text.count(sample) != 1:
        raise kit.Refused(f"поломку «{name}» вложить некуда: образец встретился в {file} {text.count(sample)} раз — {sample.strip()[:90]!r}")
    return text.replace(sample, replacement)


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка: экзамен памяти называет то, чего новый чат из неё не узнает")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES, help="только одна нарочная поломка")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: {EXAM}, {BRIEF}, {CLOSING} и запросы службы {QUERIES}")
    try:
        exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
        texts = {name: broken_text(name) for name in names if name in BREAKS}
        w.anchored(kit.SERVICE_DIR, {"вставка": (*w.SWITCH_HELPER, ""), **SERVICE_BREAKS})
        stand = kit.Stand(mezo_stand.new("bite-memory-exam-"), exe, "")
        stand.build_bases()
        mezo_stand.seed_roles(stand.full_db, [OWNER, OTHER, w.THIRD])
    except (kit.Refused, mezo_wall.WallError) as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kit.plain(str(e))[:400]}. Это не «провал» и не «принята».")

    clean, failed = w.Run(stand, "clean", {}, exe), []
    for case in CASES:
        ok, detail = judge(clean, case)
        print(f"{'✅' if ok else '🔴'} {case} {CASE_NAMES[case]}\n   {kit.plain(detail)}", flush=True)
        if not ok:
            failed.append(case)
    broken_exe, unbuilt = None, ""
    if any(name in SERVICE_BREAKS for name in names):
        try:
            broken_exe = mezo_stand.build_broken_service(kit.SCRIPTS / kit.CLIENT, [w.SWITCH_HELPER, *(b[:3] for b in SERVICE_BREAKS.values() if b[0])],
                                                         stand.root / "broken-service")
        except mezo_stand.BrokenServiceRefused as e:
            unbuilt = kit.plain(str(e))[:300]
    if broken_exe:
        control = w.Run(stand, "control", {}, broken_exe, exe_is_broken=True)
        off = {case: detail for case in sorted({b[3] for b in SERVICE_BREAKS.values()}) for ok, detail in [judge(control, case)] if not ok}
        print(f"\n   контроль: копия службы с поломками, ни одна не включена — {'провалила ' + ' '.join(off) if off else 'как чистая'}")
        for case, detail in off.items():
            print(f"   {case}: {kit.plain(detail)}")
        failed += [f"контроль-{case}" for case in off]

    caught, skipped = 0, []
    for name in names:
        case = (BREAKS.get(name) or SERVICE_BREAKS.get(name))[3]
        if name in BREAKS:
            broken = w.Run(stand, f"break-{name}", {BREAKS[name][0]: texts[name]}, exe)
        elif broken_exe:
            broken = w.Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
        else:
            skipped.append(name)
            continue
        ok, detail = judge(broken, case)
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
    sys.exit(main())
