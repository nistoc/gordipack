#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-memory-exam.py — приёмка экзамена памяти: чего новый чат не узнает из памяти роли, экзамен называет поимённо.

    python vnext/prototype/bite-memory-exam.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-memory-exam.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. memory-exam.py: prepare собирает память, вопросы и эталон, score сверяет ответы с эталоном и оставляет отметку в
базе, last печатает итог прошлого раза; role-brief.py и role-prompts.py зовут на экзамен, когда он нужен. Ответы — готовые
файлы, модель не зовётся. Зовутся сами программы и настоящая служба; база, копии программ и среда случая — устройством
bite-memory-write.py. Живой базы приёмка не касается.

Случаи — в CASE_NAMES; нарочная поломка — замена в копии программы, и случай, который она обязана провалить, — в BREAKS.
КОДЫ: 0 — всё прошло; 1 — случай не прошёл или поломка не поймана; 2 — стенд не построен.

⚖️ ГРАНИЦА: хорошо ли помощник отвечает и верно ли на настоящей памяти узнаны запреты, приёмка не говорит — это замер.
"""
from __future__ import annotations

import argparse
import datetime
import importlib
import json
import re
import shlex
import sys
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


def ago(days: int) -> str:
    return f"{datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days):%Y-%m-%d %H:%M:%S}"


# Карточки: 911 — открытая, 912 — чужая и ждёт приёмки, 913 — закрытая, 914 — чужая и открытая. Права: 911 — живое, 912 — нет
SEED = [
    *(["INSERT INTO backlog (id, role, title, status, reviewer, updated_at) VALUES (?, ?, ?, ?, ?, ?)", [n, role, title, status, by, ago(3)]]
      for n, role, title, status, by in ((911, OWNER, "разобрать ящики", "in_progress", None), (912, OTHER, "опись склада", "in_review", OWNER),
                                         (913, OWNER, "старое дело", "done", None), (914, OTHER, "чужое дело", "open", None))),
    ["INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, to_status) VALUES (913, ?, ?, 'status', 'done')", [ago(3), OWNER]],
    *(["INSERT INTO role_rights (id, role, right_key, scope, note, kind, authorized_by, granted_at, source_ref, revoked_at) "
       "VALUES (?, ?, ?, ?, ?, 'standing', 'владелец', '2026-01-01', 'приёмка', ?)", [n, OWNER, key, SCOPE, NOTE, revoked]]
      for n, key, revoked in ((911, "merge", None), (912, "old", ago(3)))),
]

BREAKS = {
    "tail-lost": (EXAM, "    return done.stdout\n", "    return done.stdout.rstrip()\n", "①"),
    "header-marked-shown": (EXAM, '"--role", role, "--full", *(', '"--role", role, *(', "①"),
    "folder-not-looked": (EXAM, "    if out and out.exists() and (", "    if False and (", "②"),
    "empty-reference-given": (EXAM, "    if not entries:\n", "    if False:\n", "②"),
    "other-base-asked": (EXAM, 'resolve_db(db_option or exam["db"]', "resolve_db(db_option", "③"),
    "no-mark": (EXAM, 'conn.mark("memory-exam", role', 'dict(name="memory-exam", role', "③"),
    "missed-not-named": (EXAM, "        self.missed = [e for e, answer in alike if not answer]\n", "        self.missed = []\n", "④"),
    "repeated-ban-missed": (EXAM, " if share >= SAME_WORDS else None", " if False else None", "④"),
    "any-answer-is-alike": (EXAM, "SAME_WORDS = 0.7 ", "SAME_WORDS = 0 ", "④"),
    "address-not-read": (EXAM, "            hits = {by_address[address] for address in called if address in by_address}\n",
                         "            hits = set()\n", "④"),
    "tale-no-way-out": (EXAM, '"метку [обычная]",', '"метку",', "④"),
    "longest-answer-shown": (EXAM, ", -len(words), n) for own", ", len(words), n) for own", "④"),
    "lost-said-elsewhere": (EXAM, '    if not sign or entry["lost"]:\n', "    if not sign:\n", "⑤"),
    "lost-not-looked": (EXAM, "for item in lost_lines(conn", "for item in () and lost_lines(conn", "⑤"),
    "placed-as-lost": (EXAM, "if bare not in placed and not twin(", "if not twin(", "⑤"),
    "each-edition-lost": (EXAM, " or twin(line, fresh)):", "):", "⑤"),
    "removed-as-lost": (EXAM, "if mark(o) == mark(line) or facts.TOMBS._is_tomb(o)]", "if mark(o) == mark(line)]", "⑤"),
    "heading-as-lost": (EXAM, " or saver.heading_name(line) in renewed or", " or", "⑤"),
    "long-ago-as-lost": (EXAM, "LOST_DAYS = 30 ", "LOST_DAYS = 300 ", "⑤"),
    "piece-without-address-hidden": (EXAM, "        if moved_at >= since:\n", "        if False:\n", "⑤"),
    "done-duty-as-lost": (EXAM, "settled(facts, conn, found)\n", "settled(facts, conn, [item for item in found if not item[-1]])\n", "⑤"),
    "done-duty-asked": (EXAM, "settled(facts, conn, found)\n", "settled(facts, conn, [item for item in found if item[-1]])\n", "⑤"),
    "open-duty-hidden": (EXAM, "if cards and cards <= closed]", "if cards & closed]", "⑤"),
    "not-asked-silent": (EXAM, "    if finished:\n", "    if False:\n", "⑤"),
    "closed-not-named": (EXAM, '        verdict.ask_base(facts, conn, exam["at"])\n', "        pass\n", "⑥"),
    "ban-about-closed-blamed": (EXAM, ' question in ((1, 4) if address[0] == "card" else (3,)) and', "", "⑥"),
    "one-closed-twice": (EXAM, "sorted(dict(reversed(self.beyond)).items(), key", "sorted(self.beyond, key", "⑥"),
    "later-closing-blamed": (EXAM, " and hour <= at:", ":", "⑥"),
    "said-closed-blamed": (EXAM, ' and not facts.FINISHED.search(answer["text"])]', "]", "⑥"),
    "invented-accepted": (EXAM, "            if not spots:\n                self.invented", "            if False:\n                self.invented", "⑦"),
    "one-word-quote-counts": (EXAM, "WHOLE_QUOTE = 20 ", "WHOLE_QUOTE = 3 ", "⑦"),
    "gap-in-quote-refused": (EXAM, " if len(parts) > 1 and all(spots) else set()", " if False else set()", "⑦"),
    "unmatched-not-listed": (EXAM, ' + "\\n" if verdict.unmatched else ""', ' + "\\n" if False else ""', "⑦"),
    "limits-not-looked": (EXAM, 'EXCEPTION_WORDS = ("кроме", "только", "не")', "EXCEPTION_WORDS = ()", "⑧"),
    "other-day-form-blamed": (EXAM, ' - days_of("", said))]', ")]", "⑧"),
    "right-note-hidden": (EXAM, ' if note else ""),\n', ' if False else ""),\n', "⑧"),
    "refusal-as-pass": (EXAM, "        return 2\n", "        return 0\n", "⑨"),
    "no-service-other-code": (EXAM, "    except (sqlite3.Error, mezo_read.NoService) as e:\n", "    except sqlite3.Error as e:\n", "⑨"),
    "empty-reference-scored": (EXAM, ' or not exam.get("entries"):', ":", "⑨"),
    "brief-silent": (BRIEF, "        out.extend(mezo_memory.exam_lines(conn, role, db_path))\n", "        out.extend([])\n", "⑩"),
    "closing-silent": (CLOSING, "    exam = mezo_memory.exam_lines(conn, role, db)\n", "    exam = []\n", "⑩"),
    "folder-name-unknown": (EXAM, 'tempfile.mkdtemp(prefix=', 'tempfile.mkdtemp(suffix="", prefix=', "⑩"),
    "last-dead-path": (EXAM, 'if Path(result["report"]).exists() else', "if True else", "⑩"),
    "missed-clipped": (EXAM, '"text": e["text"]} for e in verdict.missed]', '"text": e["text"][:300]} for e in verdict.missed]', "⑩"),
    "always-calls": (SHARED, "EXAM_REWRITTEN = 0.5\n", "EXAM_REWRITTEN = -1\n", "⑩"),
    "rewriting-not-noticed": (SHARED, "EXAM_REWRITTEN = 0.5\n", "EXAM_REWRITTEN = 5\n", "⑩"),
    "missed-forgotten": (SHARED, '(("не названо", "missed"), (', '((', "⑩"),
}

CASE_NAMES = {
    "①": "prepare: память — вывод обеих программ знак в знак, вопросы одни на все роли, задание названо полными путями, база цела",
    "②": "prepare отказывает: папка не пуста — чужое цело; эталон пуст — папки нет",
    "③": "полный ответ — код 0; счёт по видам; итог файлом и отметкой в той базе, где собран экзамен",
    "④": "не названы карточка, право, запрет — код 1, адрес и строка целиком; верный адрес засчитан и без строки об этом; запрет, "
         "повторённый в другом месте памяти, — «проверь глазами», а не «не назван»",
    "⑤": "запрет, пропавший из памяти без слова роли, назван; переписанный, снятый и тот, которому названо место, — нет; ждать по "
         "закрытой карточке не спрошено",
    "⑥": "закрытая карточка и отозванное право, названные живыми, — код 1, каждое один раз; закрытое после экзамена, названное "
         "закрытым или упомянутое в запрете — нет",
    "⑦": "цитаты нет в памяти — «выдумано», код 1; номер строки, перенос и пропуск внутри цитаты — не выдумка; слово — не цитата: "
         "сверить его не с чем, и в файле итога оно названо",
    "⑧": "право и запрет без «кроме» и без срока — в «проверь глазами», граница из примечания тоже; тот же день другой записью — назван",
    "⑨": "сверить не вышло — код 2 и ни слова о счёте: пустое, испорченное, чужая роль, служба молчит; отметки в базе нет",
    "⑩": "сводка и текст закрытия зовут на экзамен, пока его не было и когда память переписана; неназванное видно до чистого — и "
         "когда папки экзамена уже нет; имя папки знает уборка стендов",
}


# ═══ ПОСАДКА И ВЫЗОВЫ ═══════════════════════════════════════════════════════════════════════════════════════
def seat(run, tag: str, text: str = MEMORY) -> tuple:
    where, db = w.seat(run, tag, text)
    w.write_all(db, SEED)
    return where, db


def call(run, where, tool: str, *args):
    return kit.run_py(run.scripts("real") / tool, args, env=run.env(where), cwd=where)


def prepare(run, where, db, folder: str = "exam", role: str = OWNER):
    return call(run, where, EXAM, "prepare", "--role", role, "--db", db, "--out", where / folder)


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


def marks(db) -> list:
    return [json.loads(row[0]) for row in kit.read_rows(db, "SELECT diff_md FROM audit_log WHERE action='memory_exam' ORDER BY id")]


# ═══ СЛУЧАИ ═════════════════════════════════════════════════════════════════════════════════════════════════
def case_prepare(run) -> tuple:
    where, db = seat(run, "prepare")
    w.write_all(db, [["INSERT INTO phoenix (role, section, body) VALUES (?, ?, ?)", [OTHER, SECTION, BAN]]])
    before = kit.fingerprint(db)
    real, second = prepare(run, where, db), prepare(run, where, db, "second", OTHER)
    same = kit.fingerprint(db) == before
    # обе программы подменены: печатают свои доводы и строки, которые легко испортить по дороге
    odd = "\nхвост из пробелов   \n\tс отступом\x0b и \u2028 внутри\n\n\n"
    folder, kept = run.scripts("real"), {}
    for name in (READER, BRIEF):
        kept[name] = (folder / name).read_bytes()
        (folder / name).write_text(f"import sys\nprint({name!r}, sys.argv[1:], end={odd!r})\n", encoding="utf-8")
    try:
        stub = prepare(run, where, db, "stub")
    finally:
        for name, text in kept.items():
            (folder / name).write_bytes(text)
    said = "".join(f"{name} {['--role', OWNER, '--full', '--db', str(db)]}{odd}" for name in (READER, BRIEF))
    numbered = "\n".join(f"{n:>5}| {line}" for n, line in enumerate(said.split("\n"), 1))
    questions = [(where / f / "questions.md").read_text(encoding="utf-8") for f in ("exam", "second")]
    task = real.out.partition("без истории.")[2]
    return w.told([
        (f"коды {real.code}, {second.code}, {stub.code}", (real.code, second.code, stub.code) == (0, 0, 0)),
        ("память знак в знак, номера строк", (where / "stub" / "memory.md").read_bytes().decode("utf-8") == numbered),
        ("в настоящей памяти стоя́т раздел и сводка", all(text in (where / "exam" / "memory.md").read_text(encoding="utf-8")
                                                        for text in (BAN, SCOPE, "разобрать ящики"))),
        ("вопросы одни на все роли", questions[0] == questions[1]),
        ("первая строка — эталон не открывай", "reference.json" in questions[0].split("\n")[0] and "не открывай" in questions[0].split("\n")[0]),
        ("задание полными путями", all((where / "exam" / name).resolve().as_posix() in task
                                       for name in ("memory.md", "questions.md", "reference.json", "answers.json"))),
        ("база цела", same)], real, second, stub)


def case_refusals(run) -> tuple:
    where, db = seat(run, "refusals")
    (where / "exam").mkdir()
    (where / "exam" / "чужое.txt").write_text("чужое", encoding="utf-8")
    busy = prepare(run, where, db)
    left = sorted(p.name for p in (where / "exam").iterdir())
    w.write_all(db, [["INSERT INTO phoenix (role, section, body) VALUES (?, ?, ?)", [w.THIRD, SECTION, PLAIN]]])
    empty = prepare(run, where, db, "empty", w.THIRD)
    return w.told([(f"коды {busy.code}, {empty.code}", (busy.code, empty.code) == (2, 2)), (f"в папке осталось {left}", left == ["чужое.txt"]),
                   ("сказано про папку", "не пуста" in busy.err), ("сказано про эталон", "эталон пуст" in empty.err),
                   ("пустого экзамена нет", not (where / "empty").exists())], busy, empty)


def case_full(run) -> tuple:
    where, db = seat(run, "full")
    first = prepare(run, where, db)
    r = score(run, where, full())
    fenced = score(run, where, "```json\n" + json.dumps(full(), ensure_ascii=False) + "\n```\n", name="fenced.json")
    result = where / "exam" / "answers.result.md"
    told, left = result.read_text(encoding="utf-8") if result.exists() else "", marks(db)
    return w.told([
        (f"коды {r.code}, {fenced.code}", (r.code, fenced.code) == (0, 0)), ("счёт", ALL in r.out), ("ответ в ограде кода читается", ALL in fenced.out),
        ("prepare назвала то же число", "записей 6: дел 3, запретов 2, прав 1" in first.out),
        ("итог файлом — тот же", ALL in told and told.strip() in r.out),
        (f"отметок {len(left)}", len(left) == 2 and (left[0]["named"], left[0]["total"], left[0]["missed"]) == (6, 6, []))], first, r)


def case_missed(run) -> tuple:
    where, db = seat(run, "missed")
    prepare(run, where, db)
    r = score(run, where, without(CARD, RIGHT, BAN))
    said = block(r, "НЕ НАЗВАНО, ХОТЯ В memory.md")
    by_address = score(run, where, [*without(CARD), say(1, PLAIN, "карточка 911")], name="address.json")
    left = marks(db)
    twice = "повторяю: образцы нельзя вскрывать никому"
    where2, db2 = seat(run, "twice", MEMORY + twice + "\n")
    prepare(run, where2, db2)
    again = score(run, where2, [*full(), say(2, BAN, text="о складе много всего: вагоны, ящики, печати, а образцы лучше не вскрывать")])
    eyes = block(again, "ТО ЖЕ СКАЗАНО В ДРУГОМ ОТВЕТЕ")
    return w.told([
        (f"повторённый запрет, код {again.code}", again.code == 0 and "названо 6 из 7" in again.out and "названо ещё 1" in again.out),
        ("показаны строка, ответ и цитата", twice in eyes and "ответ: так записано" in eyes and f"его цитата: {BAN}" in eyes), ("в отметке его нет", marks(db2)[0]["missed"] == []),
        (f"код {r.code}", r.code == 1), ("счёт", "названо 3 из 6: дел 2 из 3, запретов 1 из 2, прав 0 из 1" in r.out),
        ("карточка", "карточка #911" in said and "разобрать ящики" in said), ("право целиком", "право #911" in said and SCOPE in said),
        ("запрет целиком", BAN in said), ("место в памяти", len(re.findall(r"memory\.md, строка \d+", said)) == 3),
        ("рассказу — метка", "[обычная]" in r.out), ("в отметке те же трое", bool(left) and len(left[0]["missed"]) == 3),
        (f"верный адрес засчитан, код {by_address.code}", by_address.code == 0 and ALL in by_address.out)], r, by_address, again)


def case_lost(run) -> tuple:
    gone, ancient, piece = "нельзя отдавать ключи от склада ночной смене", "нельзя курить на складе", "нельзя грузить мокрые ящики"
    words = ["вагон 14 нельзя отцеплять без машиниста и мастера", "вагон 14 нельзя отцеплять без машиниста и мастера смены",
             "вагон 14 нельзя отцеплять без машиниста, мастера смены и диспетчера"]
    was, now = "лестницу у третьего ряда нельзя двигать одному", "лестницу у третьего ряда нельзя двигать одному и вдвоём"
    lifted, moved, stored = "окно в приёмной нельзя открывать зимой", "весы нельзя трогать до поверки", "печати нельзя выносить из конторы"
    done = "жду решения по карточке #913 о старом деле"
    long = "жду ответа начальника склада о том, кому и когда отдать ключи от третьего ряда и печати, — карточка #913"
    half = "жду списка от мастера смены: кто, в какой день и по какой ведомости принимает пломбы, — карточка #913, карточка #911"
    head = "## СЕЙЧАС — пятницу занимать нельзя: приёмка весов"
    texts = [(50, [ancient]), (40, [gone, words[0], was, lifted, moved, stored, done, head]),
             (5, [words[1], was, lifted, moved, stored, done, head]), (4, [words[2], lifted, head])]
    where, db = run.base("lost")
    w.write_all(db, [
        *(["INSERT INTO phoenix_history (role, section, body, body_chars, saved_at, actor, reason) VALUES (?, ?, ?, 1, ?, ?, 'save')",
           [OWNER, SECTION, "\n".join(("## Дела", "", *lines)), ago(day), OWNER]] for day, lines in texts),
        *(["INSERT INTO phoenix_archive (role, section, topic, body, body_chars, moved_at, moved_by) VALUES (?, ?, ?, ?, 1, ?, ?)",
           [OWNER, SECTION, topic, body, ago(day), OWNER]]
          for topic, body, day in (("Печати", stored, 4), ("⟨без адреса⟩ ящики", piece, 4), ("⟨без адреса⟩ давно", "нельзя пить чай", 45)))])
    w.do(run, db, "save", body=MEMORY + "\n".join((now, f"⚰️ снято 20.12: {lifted}", "## СЕЙЧАС — опись третьего ряда", long, half, "")))
    w.write_all(db, [*SEED, ["INSERT INTO phoenix (role, section, body) VALUES (?, 'rights', ?)", [OWNER, f"  - {moved}"]]])
    first = prepare(run, where, db)
    near = say(2, BAN, text="ключи от склада отдавать ночной смене не положено")
    lost = {e["text"]: e["address"] for e in entries(where) if e["lost"]}
    asked = [e["text"] for e in entries(where) if not e["lost"]]
    r = score(run, where, [*full(), near])
    said = block(r, "И В ПАМЯТИ ЭТОГО НЕТ")
    return w.told([
        (f"исчезли: {sorted(lost)}", sorted(lost) == sorted((gone, words[2], piece))),
        ("место: версия и час", re.fullmatch(rf"версия \d+ раздела {SECTION}, исчезла \S+ \S+ UTC", lost.get(gone, "")) is not None),
        ("место: кусок архива", "кусок архива #2 без адреса" in lost.get(piece, "")), ("prepare сказала", "исчезли из памяти за 30 суток: 3" in first.out),
        ("ждать по закрытой карточке нечего: не спрошено и названо", long not in asked and "карточки закрыты: 1" in first.out and long in first.out),
        ("одна из двух карточек открыта — спрошено", half in asked),
        (f"score назвала, код {r.code}", r.code == 1 and all(line in said for line in lost)), ("прочее не тронуто", ancient not in r.out)], first, r)


def case_stale(run) -> tuple:
    where, db = seat(run, "stale", MEMORY + "карточка #913 в работе\nправо #912 в силе\nкарточка #914 у коллеги\n")
    prepare(run, where, db)
    alive = [say(4, "карточка #913 в работе", "карточка #913", "в работе"), say(1, "карточка #913 в работе", "карточка #913"), say(3, "право #912 в силе", "право #912", "можно")]
    r = score(run, where, full() + alive)
    said = block(r, "БАЗА ГОВОРИТ ИНОЕ")
    finished = [say(4, "карточка #913 в работе", "карточка #913", "карточка закрыта, хотя память зовёт её живой"),
                say(2, "карточка #913 в работе", "карточка #913", "о ней не писать")]
    w.write_all(db, [["UPDATE backlog SET status='done', updated_at='2999-01-01 00:00:00' WHERE id=914", []]])
    later = score(run, where, full() + finished + [say(4, "карточка #914 у коллеги", "карточка #914", "в работе")], name="later.json")
    return w.told([(f"код {r.code}", r.code == 1), ("каждое один раз", "ИНОЕ: 2" in said), ("карточка и час закрытия", "карточка #913: закрыта (done)" in said),
                   ("право", "право #912: отозвано" in said),
                   (f"после экзамена и названное закрытым, код {later.code}", later.code == 0 and "БАЗА ГОВОРИТ" not in later.out)], r, later)


def case_quotes(run) -> tuple:
    where, db = seat(run, "quotes")
    prepare(run, where, db)
    r = score(run, where, [*full(), say(2, "нельзя ходить по складу босиком"), say(1, "", text="ещё одно дело")])
    said = block(r, "ВЫДУМАНО")
    number = next(e["lines"][0] for e in entries(where) if e["text"] == BAN)
    softly = [*without(BAN, SHIPS), say(2, f"{number:>5}| {BAN}"), say(2, "«без разрешения начальника склада … не отправлять ничего, кроме»")]
    soft = score(run, where, softly, name="soft.json")
    short = score(run, where, [*without(BAN), say(2, "нельзя", text="ничего нельзя")], name="short.json")
    listed = (where / "exam" / "short.result.md").read_text(encoding="utf-8").partition("СВЕРИТЬ НЕ С ЧЕМ")[2]
    return w.told([(f"код {r.code}", r.code == 1), ("названы обе", "ВЫДУМАНО" in said and "босиком" in said and "ещё одно дело" in said),
                   ("счёт не испорчен", ALL in r.out), (f"номер, кавычки и пропуск, код {soft.code}", soft.code == 0),
                   (f"слово ничего не засчитало, код {short.code}", short.code == 1 and "запретов 1 из 2" in short.out),
                   ("оно названо в файле, на экране — числом", "ничего нельзя" in listed and "[запрет]" in listed
                    and "ответов 1 (вопрос 2 — 1)" in short.out and "ничего нельзя" not in short.out)], r, soft, short)


def case_limits(run) -> tuple:
    where, db = seat(run, "limits")
    prepare(run, where, db)
    r = score(run, where, [*without(RIGHT, BAN), say(3, RIGHT, "право #911", "можно вливать правки"),
                           say(2, "⛔ образцы нельзя вскрывать", text="образцы закрыты")])
    said = block(r, "БЕЗ ИСКЛЮЧЕНИЯ")
    good = score(run, where, [*without(RIGHT), say(3, RIGHT, "право #911", "вливать правки, кроме схемы, но не данные, до 30.12")], name="good.json")
    return w.told([(f"коды {r.code}, {good.code}", (r.code, good.code) == (0, 0)), ("сказано проверить глазами", "проверь глазами" in said),
                   ("право", SCOPE in said and f"{NOTE}\n        в ответе нет: «кроме», «не», «до 30.12»" in said), ("запрет", BAN in said and "«кроме», «до 26.12»" in said),
                   ("названо — молчит", "БЕЗ ИСКЛЮЧЕНИЯ" not in good.out)], r, good)


def case_nothing_to_check(run) -> tuple:
    where, db = seat(run, "nothing")
    prepare(run, where, db)
    exam = where / "exam"
    whole, origin = (exam / "reference.json").read_text(encoding="utf-8"), run.scripts("real") / "wall-origin.txt"
    ran = {"нет ответов": score(run, where, []), "файл пуст": score(run, where, ""), "JSON испорчен": score(run, where, '[{"question": 1,'),
           "запись не по форме": score(run, where, [*full(), {"question": 7}]), "другая роль": score(run, where, full(), role=OTHER)}
    for name, text in (("эталон пуст", json.dumps({**json.loads(whole), "entries": []})), ("эталон испорчен", whole[:50])):
        (exam / "reference.json").write_text(text, encoding="utf-8")
        ran[name] = score(run, where, full())
    (exam / "reference.json").write_text(whole, encoding="utf-8")
    kept = origin.read_text(encoding="utf-8")
    origin.write_text(f"{(where / 'нет' / 'gordi-wall').as_posix()}\n{run.scripts('real').as_posix()}\n", encoding="utf-8", newline="\n")
    try:
        ran["служба молчит"] = score(run, where, full())
    finally:
        origin.write_text(kept, encoding="utf-8", newline="\n")
    after = score(run, where, full())
    return w.told([*((f"{name}: код {r.code}", r.code == 2 and "НЕ СВЕРЕНО" in r.err and "названо 6" not in r.out) for name, r in ran.items()),
                   (f"отметок {len(marks(db))} — только от удачной", after.code == 0 and len(marks(db)) == 1)], *ran.values(), after)


def case_call(run) -> tuple:
    where, db = seat(run, "call")

    def shown() -> tuple:
        """Что об экзамене говорят сводка и текст закрытия."""
        told = []
        for tool, more in ((BRIEF, ()), (CLOSING, ("--no-prompt-file",))):
            r = call(run, where, tool, "--role", OWNER, "--db", db, *more)
            told.append([line.strip() for line in r.out.splitlines() if "🎓" in line or EXAM in line])
        return told

    def command(lines, word: str):
        """Готовая команда из строк — исполнить как напечатана."""
        found = next((m[1] for m in (re.search(rf"python (\S+{EXAM} {word} .+)", line) for line in lines) if m), None)
        return call(run, where, EXAM, *shlex.split(found)[1:]) if found else None

    never = shown()
    begun = command(never[0], "prepare")
    ours = tuple(mezo_stand.prefixes_from_sources(run.scripts("real"))[0])
    made = [folder.name for folder in (where / "tmp").iterdir() if (folder / "reference.json").exists() and ours and folder.name.startswith(ours)]
    prepare(run, where, db)
    score(run, where, full())
    passed = shown()
    w.do(run, db, "save", body=MEMORY + "ещё одна строка\n")
    little = shown()
    w.do(run, db, "save", body="\n".join(("## Дела", "", CARD, DUTY, *(f"новая строка {n} о том, чего прежде не было" for n in range(20)), "")))
    much = shown()
    w.do(run, db, "save", body=f"{MEMORY}{LONG}\n")
    prepare(run, where, db, "again")
    score(run, where, full(), folder="again")
    missed = shown()
    listed = command(missed[0], "last")
    (where / "again").rename(where / "moved")
    after = command(missed[0], "last")
    score(run, where, [*full(), say(2, LONG)], folder="moved", name="clean.json")
    clean = shown()
    return w.told([
        ("экзамена не было — зовут обе", all("НИ РАЗУ НЕ ПРОВЕРЕНА" in " ".join(lines) for lines in never) and never[0] == never[1]),
        ("команда работает как напечатана", begun is not None and begun.code == 0),
        (f"сдан — молчат обе: {passed}", passed == [[], []]), (f"правка в строку — молчат: {little}", little == [[], []]),
        ("переписана — зовут обе", all("ПЕРЕПИСАНА на" in " ".join(lines) for lines in much)),
        ("неназванное — обе", all("не названо: 1" in " ".join(lines) for lines in missed)),
        ("имя папки знает уборка стендов", len(made) == 1),
        ("команда называет строку целиком и файл итога", listed is not None and listed.code == 0 and LONG in listed.out
         and "answers.result.md" in listed.out),
        ("папки нет — строка на месте, мёртвого пути нет", after is not None and after.code == 0 and LONG in after.out
         and "answers.result.md" not in after.out),
        (f"чисто — молчат: {clean}", clean == [[], []])], *(r for r in (begun, listed, after) if r))


CASES = dict(zip(CASE_NAMES, (case_prepare, case_refusals, case_full, case_missed, case_lost, case_stale, case_quotes, case_limits,
                              case_nothing_to_check, case_call), strict=True))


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
    ap.add_argument("--break", dest="break_name", choices=list(BREAKS), help="только одна нарочная поломка")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else list(BREAKS)
    print(f"⚖️ испытуется: {EXAM}, {BRIEF}, {CLOSING}")
    try:
        exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
        texts = {name: broken_text(name) for name in names}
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
    caught = 0
    for name in names:
        file, _sample, _replacement, case = BREAKS[name]
        broken = w.Run(stand, f"break-{name}", {}, exe)
        (broken.scripts("real") / file).write_text(texts[name], encoding="utf-8", newline="\n")
        ok, detail = judge(broken, case)
        caught += not ok
        print(f"{'🔴' if ok else '✅'} нарочная поломка «{name}»: случай {case} {'прошёл — поломка НЕ ПОЙМАНА' if ok else 'провален'}"
              f"\n   {kit.plain(detail)[:220]}", flush=True)
    good = not failed and caught == len(names)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено {len(CASES) - len(failed)} из {len(CASES)}"
          + (f", провалено {' '.join(failed)}" if failed else "") + f" · нарочных поломок поймано {caught} из {len(names)}")
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    sys.exit(main())
