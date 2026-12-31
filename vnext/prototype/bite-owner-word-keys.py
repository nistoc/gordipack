#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-owner-word-keys.py — приёмка сверки слова владельца, которое программе дают ключом.

    python vnext/prototype/bite-owner-word-keys.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-owner-word-keys.py --break <имя>    # все случаи под одной нарочной поломкой

ЧТО СУДИТСЯ. Шесть мест, где слово владельца ложится в базу или разрешает уборку: role-rights.py (grant, amend, coordinator),
track.py open, set-rule.py и scratch-folders.py; rules-from-pack.py, который зовёт set-rule.py; общая часть — owner_hour.py и
check-owner-word-hour.py --key. Ту же проверку для записок и ответов целиком судит bite-owner-word-hour.py.

Каждый случай — свой контур во временной папке: база, записи чатов в своей домашней папке, настоящая служба. Живой базы и
настоящих записей чатов приёмка не касается. Службы нет — отказ, код 2: судить нечем.

Случаи — в CASE_NAMES, нарочные поломки и случаи, которые каждая обязана провалить, — в BREAKS. Под поломкой повторяются
её случаи и один контрольный (CONTROL): упади программа целиком — провалился бы и он.

⚖️ ГРАНИЦЫ: запрос прямо в службу мимо программ эту сверку минует — приёмка этого не судит; цена чтения записей не меряется.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402
import mezo_wall  # noqa: E402

kit = importlib.import_module("bite-card-close-answer")   # база, копии scripts и среда случая — одним устройством
hour_kit = importlib.import_module("bite-owner-word-hour")   # строки записей чата
told = hour_kit.told
OWNER, OTHER = kit.OWNER, kit.OTHER
JUDGE, FINDER, ASKER = hour_kit.JUDGE, hour_kit.FINDER, hour_kit.ASKER
RIGHTS, TRACK, RULE, PACK_RULES, FOLDERS = "role-rights.py", "track.py", "set-rule.py", "rules-from-pack.py", "scratch-folders.py"
PACK = HERE.parents[1]
MINUTE = timedelta(minutes=1)
WORDS, NEVER = "«Сузить до одной»", "«Расширить до трёх»"
REASON = "--word-hour-reason"
UNSURE, KEPT = "час с записью чата не сверен", "час оставлен как есть: сказано 'голосом'"
VOICE = (REASON, 'сказано "голосом"')
REFUSED = "СЛОВО ВЛАДЕЛЬЦА НЕ ПРИНЯТО"

CASE_NAMES = {
    "①": "role-rights.py grant: час ответа — записано; чужой час — код 1 и с причиной; слова не из чата, без «ёлочек» и час неточный — код 1, с причиной записано",
    "②": "role-rights.py amend: то же у нового часа при прежнем источнике",
    "③": "role-rights.py coordinator: то же у --word, пробный прогон отказывает так же",
    "④": "track.py open: то же у --word",
    "⑤": "scratch-folders.py --apply: то же у --owner-word, а без часа — код 2; папка остаётся на месте",
    "⑥": "set-rule.py: то же, а без слов в кавычках — одна строка, и правило записано",
    "⑦": "записей чатов нет — принято у всех шести, сказано вслух, пометка рядом со словом",
    "⑧": "короткий ответ «1», «Да»: минута ответа — код 0; час вопроса, другой час и слово без часа — код 1",
    "⑨": "отзыв права, правка без нового часа, право из старой прозы и право не от владельца не сверяются",
    "⑩": "amend: судится то, что станет в записи; те же значения — не правка; служба старше программы — ничего не записано",
    "⑪": "set-rule.py: владелец назван в любом ключе и регистре; при снятии пометка стоит у причины; не назван или правило лишь читают — не сверяется",
    "⑫": "слова есть в чужой домашней папке — не найдены, прочитанный каталог назван",
    "⑬": "база не этого контура: слово не сверяется, об этом сказано и помечено",
    "⑭": "rules-from-pack.py --adopt и --merge: чужой час и слова не из чата не записаны, причина дошла до правила; о замке владельца сказано верно",
    "⑮": "scratch-folders.py из второго каталога установки находит owner_hour.py; нет его — сказано и помечено",
    "⑯": "check-owner-word-hour.py --key, час: коды 0–5; неточный, второй и будущий час — отказ; из двух таких ответов назван ближайший",
    "⑰": "причина: пустая — отказ, лишняя — не вписана, ненаступивший час не открывает; своё примечание рядом с пометкой цело",
    "⑱": "форму слова, которую печатают отказы, подсказки службы о праве и о правиле и приложение правила, программа принимает",
    "⑲": "check-owner-word-hour.py --key, слова: знаки и регистр не в счёт, «ёлочки» внутри, пропуск «…», целые слова; короткие — целиком",
    "⑳": "check-owner-word-hour.py --key, границы: год, дата внутри числа, адреса и стрелки, слова неточности и предела, повреждённая запись",
}


# ═══ КОНТУР СЛУЧАЯ ══════════════════════════════════════════════════════════════════════════════════
def clock(at: datetime) -> str:
    return f"{at:%Y-%m-%d %H:%M} UTC"


class Spot:
    """Контур случая: живая база, домашняя папка, копии программ; часы вопроса и ответа."""

    def __init__(self, run, tag: str, *, talk: bool = True):
        self.run = run
        where, copy = run.base(tag)
        self.where = where.resolve()
        self.db = self.where / ".mezosync" / "mezosync.db"
        self.db.parent.mkdir()
        shutil.move(str(copy), str(self.db))
        now = datetime.now(timezone.utc)
        self.asked, self.answer = now - 50 * MINUTE, now - 30 * MINUTE
        self.n = 0
        self.tools = run.scripts("real")
        for name in (FINDER, JUDGE, FOLDERS):
            if not (self.tools / name).exists():
                shutil.copyfile(HERE / name, self.tools / name)
        kit.write_rows(self.db, "INSERT INTO role_sessions (role, address, noted_by, transcript_id) VALUES (?, 'проба', ?, ?)", OWNER, OWNER,
                       "11111111-2222-3333-4444-555555555555")
        self.seat = OTHER           # кого назначает следующий вызов coordinator
        if talk:
            hour_kit.chats(self.where, opened=self.where, alpha=hour_kit.window(self.asked, self.answer, WORDS[1:-1]))

    def call(self, tool: str, *args, folder: Path | None = None, **env):
        return kit.run_py((folder or self.tools) / tool, args, cwd=self.where, env=self.run.env(self.where, **env))

    def settle(self, folder: Path) -> Path:
        """Программы — в каталог самого контура: там их ставит пакет."""
        shutil.copytree(self.tools, folder, ignore=shutil.ignore_patterns(mezo_wall.ORIGIN_NAME), dirs_exist_ok=True)
        mezo_wall.write_origin(folder, self.run.exe)
        return folder

    def number(self) -> int:
        self.n += 1
        return self.n

    def last(self, sql: str) -> str:
        rows = kit.read_rows(self.db, sql)
        return str(rows[-1][0] or "") if rows else ""

    def right(self, source: str = f"чат {OWNER}, {WORDS}", by: str = "owner", at: str = "2026-01-02", declared: str = "field") -> int:
        return kit.write_rows(self.db, "INSERT INTO role_rights (role, right_key, scope, kind, authorized_by, granted_at, source_ref,"
                              " declared_by) VALUES (?, ?, 'проба', 'standing', ?, ?, ?, ?)", OWNER, f"посев-{self.number()}", by, at,
                              source, declared)


# ── шесть мест: вызов со словами и часом · где искать записанное ──
def grant(s: Spot, words: str, at: str, *more, by: str = "Владелец"):
    return s.call(RIGHTS, "--db", s.db, "grant", "--role", OWNER, "--right", f"проба-{s.number()}", "--kind", "standing", "--scope", "проба",
                  "--authorized-by", by, "--source-ref", f"чат {OWNER}, {words}", "--granted-at", at, *more)


def amend(s: Spot, words: str, at: str, *more):
    number = s.right(f"чат {OWNER}, {words}")
    s.seeded = kit.fingerprint(s.db)
    return s.call(RIGHTS, "--db", s.db, "amend", "--id", number, "--granted-at", at, "--by", OWNER, "--why", "час перемерен", *more)


def coordinator(s: Spot, words: str, at: str, *more, go: tuple = ("--apply",)):
    r = s.call(RIGHTS, "--db", s.db, "coordinator", "--set", s.seat, "--actor", OWNER, "--word", f"чат {OWNER} {at}, {words}", *go, *more)
    if go and r.code == 0:
        s.seat = OWNER if s.seat == OTHER else OTHER
    return r


def track(s: Spot, words: str, at: str, *more):
    return s.call(TRACK, "--db", s.db, "open", "--id", f"TRACK-WORD-{s.number()}", "--title", "проба", "--actor", OWNER,
                  "--word", f"чат {OWNER} {at}, {words}", *more)


def folders(s: Spot, words: str, at: str, *more, folder: Path | None = None):
    scratch = s.where / "root" / "s" / "123456789012" / "scratchpad"
    old = scratch / f"old-{s.number()}"
    old.mkdir(parents=True)
    (old / "a.txt").write_text("черновик", encoding="utf-8")
    past = time.time() - 5 * 86400
    for path in (old / "a.txt", old):
        os.utime(path, (past, past))
    (s.where / "trash").mkdir(exist_ok=True)
    s.old = old
    return s.call(FOLDERS, "--role", OWNER, "--apply", "--folder", scratch, "--owner-word", f"{words} {at}", *more, folder=folder,
                  MEZO_SCRATCH_ROOT=s.where / "root", MEZO_TRASH_DIR=s.where / "trash", MEZO_ROLE=OWNER)


def rule(s: Spot, words: str, at: str, *more, by: str = "владелец"):
    return s.call(RULE, "--db", s.db, "--key", f"proba-{s.number()}", "--body", "текст правила", "--basis", "проба", "--authorized-by", by,
                  "--source-ref", f"чат {OWNER} {at}, {words}", "--expiry-kind", "forever", "--actor", OWNER, "--apply", *more)


NOTE = "SELECT note FROM role_rights ORDER BY id"
SOURCE = "SELECT source_ref FROM rules ORDER BY id"
PLACES = {      # имя → (вызов, где записанное, образец формы в отказе)
    "grant": (grant, NOTE, '--source-ref "чат РОЛЬ, «слова владельца дословно»"'),
    "amend": (amend, NOTE, '--source-ref "чат РОЛЬ, «слова владельца дословно»"'),
    "coordinator": (coordinator, "SELECT diff_md FROM audit_log ORDER BY id", '--word "чат РОЛЬ ГГГГ-ММ-ДД ЧЧ:ММ UTC, «слова'),
    "track": (track, "SELECT owner_decision FROM tracks ORDER BY rowid", '--word "чат РОЛЬ ГГГГ-ММ-ДД ЧЧ:ММ UTC, «слова'),
    "folders": (folders, None, '--owner-word "«слова владельца дословно» ГГГГ-ММ-ДД ЧЧ:ММ UTC"'),
    "rule": (rule, SOURCE, None),
}


def written(s: Spot, sql: str | None, r) -> str:
    """Что легло рядом со словом: поле базы, а у уборки — строка «основание»."""
    return s.last(sql) if sql else next((x for x in r.out.splitlines() if "основание:" in x), "")


# ═══ СЛУЧАИ ═════════════════════════════════════════════════════════════════════════════════════════
def outcomes(run, name: str) -> tuple:
    """Одна таблица исходов для всех шести мест."""
    call, sql, sample = PLACES[name]
    s = Spot(run, name)
    checks, runs = [], []

    def refuses(what: str, *said, words=WORDS, at=s.asked, more=(), code=1, **k):
        s.seeded = kit.fingerprint(s.db)
        r = call(s, words, at if isinstance(at, str) else clock(at), *more, **k)
        text = r.out + r.err
        stays = kit.unchanged(s.db, s.seeded) and (sql is not None or s.old.is_dir())
        missing = [x for x in (*([REFUSED] if code == 1 else []), *said) if x not in text]
        checks.append((f"{what}: код {r.code}, {'цело' if stays else 'ИЗМЕНИЛОСЬ'}, нет слов {missing}", r.code == code and stays and not missing))
        runs.append(r)

    def takes(what: str, mark: str, *said, words=WORDS, at=s.answer, more=()):
        r = call(s, words, at if isinstance(at, str) else clock(at), *more)
        left = written(s, sql, r)
        missing = [x for x in said if x not in r.out]
        fine = r.code == 0 and not missing and (mark in left if mark else UNSURE not in left and "оставлен" not in left)
        checks.append((f"{what}: код {r.code}, рядом со словом «{left[-90:]}», нет слов {missing}", fine))
        runs.append(r)

    turn = f"{s.answer:%H:%M:%S} UTC"
    refuses("час вопроса", "это час вопроса", f"Замена: {turn}")
    refuses("час вопроса с причиной", "это час вопроса", "чужой час не открывает", more=VOICE)
    refuses("другой час", "час не сошёлся", turn, at=s.asked - 300 * MINUTE)
    refuses("другой час с причиной", "час не сошёлся", at=s.asked - 300 * MINUTE, more=VOICE)
    refuses("слов нет в записях", "нет в записях чатов", REASON, words=NEVER, at=s.answer)
    if name == "coordinator":
        refuses("пробный прогон, час вопроса", "это час вопроса", go=())
    if name == "folders":
        for what, form in (("час без даты", "%H:%M UTC"), ("дата «ДД.ММ»", "%d.%m %H:%M UTC")):
            refuses(what, "НЕТ ЧАСА UTC", at=f"{s.answer:{form}}", code=2)
    about, day = f"≈{clock(s.answer)}", f"{s.answer:%Y-%m-%d}"
    refuses("час неточный", f"названо: ≈ · {clock(s.answer)}", *([sample] if sample else []), at=about)
    if not sample:
        unasked = "ℹ️ слово владельца с записью чата не сверялось — "
        takes("слова без кавычек", "", unasked + "нет слов владельца", words="записка #7")
        takes("ответ из одних знаков", "", unasked + "нет слов владельца", words="«+»")
        takes("дата без часа", "", unasked + "нет часа", at=day)
    else:
        refuses("слова без кавычек", "нет слов владельца в «ёлочках»", sample, REASON, words='"Сузить до одной"', at=s.answer)
        refuses("ответ из одних знаков", "нет слов владельца в «ёлочках»", sample, REASON, words="«+»", at=s.answer)
        refuses("дата без часа", *(("нет часа", sample) if name != "folders" else ("НЕТ ЧАСА UTC",)), at=day, code=1 if name != "folders" else 2)
    takes("слова без кавычек, причина названа", KEPT, "⚠️ судить нечего", words='"Сузить до одной"', more=VOICE)
    takes("час неточный, причина названа", KEPT, "⚠️ час не сверить", at=about, more=VOICE)
    takes("слов нет в записях, причина названа", KEPT, "⚠️ слов владельца", words=NEVER, more=VOICE)
    takes("час ответа", "")
    if name == "folders":
        takes("готовая строка: час перед словами", "", words=f"чат {OWNER}", at=f"{clock(s.answer)}, {WORDS}")
    return told(checks, *(r for r, (_name, ok) in zip(runs, checks) if not ok))


def case_no_records(run) -> tuple:
    checks, bad = [], []
    for name, (call, sql, _sample) in PLACES.items():
        s = Spot(run, f"silent-{name}", talk=False)
        r = call(s, WORDS, clock(s.asked))
        left = written(s, sql, r)
        ok = r.code == 0 and UNSURE in left and "⚠️ час слова владельца не проверен" in r.out
        checks.append((f"{name}: код {r.code}, рядом со словом «{left[-90:]}»", ok))
        bad += [] if ok else [r]
    return told(checks, *bad)


def case_short(run) -> tuple:
    s = Spot(run, "short", talk=False)
    long_ago = s.asked - 200 * MINUTE
    hour_kit.chats(s.where, opened=s.where, alpha=[
        hour_kit.typed(long_ago, "1 и 2", **hour_kit.HUMAN), *hour_kit.window(s.asked, s.answer, "Да"),
        hour_kit.typed(s.answer + 5 * MINUTE, "1", **hour_kit.HUMAN)])
    one = s.answer + 5 * MINUTE

    def dry(words: str, hour: str, *more):
        return coordinator(s, words, hour, *more, go=())

    runs = {"«1», минута ответа": (dry("«1»", clock(one)), 0, "ПРОБНЫЙ ПРОГОН"),
            "«Да», минута ответа": (dry("«Да»", clock(s.answer)), 0, "ПРОБНЫЙ ПРОГОН"),
            "«Да», час вопроса": (dry("«Да»", clock(s.asked)), 1, "это час вопроса"),
            "«Да», минута после вопроса": (dry("«Да»", clock(s.asked + MINUTE)), 1, "это час вопроса"),
            "«Да», час вопроса с причиной": (dry("«Да»", clock(s.asked), *VOICE), 1, "это час вопроса"),
            "«1», другой час": (dry("«1»", clock(one - 90 * MINUTE)), 1, "ответа владельца «1» в названную минуту нет"),
            "«1» — часть ответа": (dry("«1»", clock(long_ago)), 1, "ответа владельца «1» в названную минуту нет"),
            "«1» без часа": (dry("«1»", ""), 1, "нет часа"),
            "«1», другой час, причина": (dry("«1»", clock(one - 90 * MINUTE), *VOICE), 0, KEPT)}
    return told([(f"{what}: код {r.code}, ждали {code} и «{text}»", r.code == code and text in r.out + r.err)
                 for what, (r, code, text) in runs.items()], *(r for r, code, text in runs.values() if r.code != code or text not in r.out + r.err))


def case_not_judged(run) -> tuple:
    s = Spot(run, "not-judged")
    old = s.right("из памяти роли, дословных слов нет", at="2026-01-02")
    before = "SELECT coalesce(note, '') || '|' || (revoked_at IS NOT NULL) FROM role_rights WHERE id = "
    noted = s.call(RIGHTS, "--db", s.db, "amend", "--id", old, "--note-append", "дописано", "--by", OWNER, "--why", "проба")
    after_note = s.last(before + str(old))
    gone = s.call(RIGHTS, "--db", s.db, "revoke", "--id", old, "--by", OWNER, "--why", "больше не нужно")
    after_revoke = s.last(before + str(old))
    prose = s.call(RIGHTS, "--db", s.db, "grant", "--role", OWNER, "--right", "старое", "--kind", "standing", "--authorized-by", "владелец",
                   "--source-ref", f"чат {OWNER}, {WORDS}", "--granted-at", clock(s.asked), "--declared-by", "backfill")
    prose_note = s.last(NOTE)
    team = grant(s, WORDS, clock(s.asked), by=OTHER)
    team_note = s.last(NOTE)
    told_so = "ℹ️ слово, по которому право дано, с записью чата не сверялось"
    return told([(f"правка примечания: код {noted.code}, «{after_note}»", noted.code == 0 and told_so in noted.out and after_note.endswith("| дописано|0")),
                 (f"отзыв: код {gone.code}, «{after_revoke}»", gone.code == 0 and told_so in gone.out and after_revoke.endswith("| дописано|1")),
                 (f"старая проза: код {prose.code}", prose.code == 0 and prose_note == ""),
                 (f"право от роли: код {team.code}, примечание «{team_note}»", team.code == 0 and team_note == "" and "владельца" not in team.out)],
                noted, gone, prose, team)


def case_amend_source(run) -> tuple:
    s = Spot(run, "amend-source")
    held, team = s.right("из памяти", at=clock(s.answer)), s.right("записка #7", by=OTHER, at="2026-01-02")
    wrong = s.right("из памяти", at=clock(s.asked))

    def new(number: int, *more):
        return s.call(RIGHTS, "--db", s.db, "amend", "--id", number, *more, "--by", OWNER, "--why", "источник найден")
    source = ("--source-ref", f"чат {OWNER}, {WORDS}")
    good, bad, other = new(held, *source), new(wrong, *source), new(team, "--granted-at", clock(s.asked), "--source-ref", f"чат, {WORDS}")
    prose = new(s.right(declared="backfill"), "--granted-at", clock(s.asked))
    prose_note = s.last(NOTE)
    old = s.right(at=clock(s.asked))        # записано раньше: слова верны, час — час вопроса
    # служба, которая этого запроса ещё не знает, отвечает так же, как нынешняя — на имя, которого у неё нет
    elder = s.tools / f"elder-{RIGHTS}"
    elder.write_bytes((s.tools / RIGHTS).read_bytes().replace(b'"right-by-id"', b'"right-by-id-later"'))
    before = kit.fingerprint(s.db)
    again, erased = new(old, "--granted-at", clock(s.asked), *source), new(old, "--granted-at", "")
    late = s.call(elder.name, "--db", s.db, "amend", "--id", old, "--granted-at", clock(s.answer), "--by", OWNER, "--why", "проба")
    unread = new(10 ** 20, "--granted-at", clock(s.asked))
    same = kit.unchanged(s.db, before)
    return told([(f"новые слова, прежний час ответа: код {good.code}", good.code == 0 and "не свер" not in good.out),
                 (f"новые слова, прежний час вопроса: код {bad.code}", bad.code == 1 and "это час вопроса" in bad.err),
                 (f"право не от владельца: код {other.code}", other.code == 0 and "владельца" not in other.out),
                 (f"право из старой прозы: код {prose.code}, «{prose_note}»", prose.code == 0 and "не свер" not in prose_note),
                 (f"те же час и источник: код {again.code}", again.code == 1 and "НИЧЕГО НЕ ИЗМЕНЕНО" in again.out and REFUSED not in again.err),
                 (f"пустой час: код {erased.code}", erased.code == 1 and "нет часа" in erased.err),
                 (f"служба старше: код {late.code}", late.code == 69 and "служба старше этой программы" in late.err),
                 (f"номер, которого база не вместит: код {unread.code}", unread.code == 1 and "не прочитана" in unread.err),
                 ("после четырёх отказов база прежняя", same)], good, bad, other, prose, again, erased, late, unread)


def case_rule_named(run) -> tuple:
    s = Spot(run, "rule-named")
    hour = clock(s.asked)
    loud, inflected = rule(s, WORDS, hour, by="OWNER"), rule(s, WORDS, hour, by="выбор владельца")
    team = rule(s, WORDS, hour, by="COORD")
    team_source = s.last(SOURCE)
    kept = s.last("SELECT rule_key FROM rules ORDER BY id")
    in_source = rule(s, f"выбор владельца {WORDS}", hour, by="COORD")

    def edit(words: str, at: str, *more):
        return s.call(RULE, "--db", s.db, "--key", kept, "--body", "другой текст", "--authorized-by", f"владелец, чат {OWNER} {at}, {words}",
                      "--actor", OWNER, "--apply", *more)
    in_by, in_by_reason = edit(WORDS, hour), edit(NEVER, hour, *VOICE)
    by = s.last("SELECT authorized FROM rules ORDER BY id")

    def revoke(*more):
        return s.call(RULE, "--db", s.db, "--key", kept, "--revoke", "--reason", "проба", "--revoked-by", "owner", "--actor", OWNER, *more)
    gone = revoke("--source-ref", f"чат {OWNER} {hour}, {WORDS}", "--apply")
    silent = revoke("--revoked-at", hour)
    told_why = revoke("--authorized-by", f"владелец, чат {OWNER} {hour}, {NEVER}", "--apply", *VOICE)
    why = s.last("SELECT revoked_reason FROM rules ORDER BY id")
    strangers = {who: rule(s, WORDS, hour, by=who) for who in ("совладелец", "repo-owner", "ownership")}
    shown = s.call(RULE, "--db", s.db, "--key", kept, "--show", "--authorized-by", f"владелец, чат {OWNER} {hour}, {WORDS}")
    return told([(f"«OWNER»: код {loud.code}", loud.code == 1 and "это час вопроса" in loud.err),
                 (f"«выбор владельца»: код {inflected.code}", inflected.code == 1 and "это час вопроса" in inflected.err),
                 (f"владелец не назван: код {team.code}", team.code == 0 and UNSURE not in team_source and "владельца" not in team.out),
                 (f"владелец только в источнике: код {in_source.code}", in_source.code == 1 and "это час вопроса" in in_source.err),
                 (f"слова только в --authorized-by: код {in_by.code}", in_by.code == 1 and "это час вопроса" in in_by.err),
                 (f"то же с причиной: код {in_by_reason.code}, «{by[-80:]}»", in_by_reason.code == 0 and KEPT in by),
                 (f"снятие правила: код {gone.code}", gone.code == 1 and "это час вопроса" in gone.err),
                 (f"снятие без источника: код {silent.code}", silent.code == 0 and "не сверялось — нет слов владельца в «ёлочках» и нет часа" in silent.out),
                 *((f"«{who}» — не владелец: код {r.code}", r.code == 0 and "владельца" not in r.out)
                   for who, r in strangers.items()), (f"чтение правила: код {shown.code}", shown.code == 0 and "владельца" not in shown.err),
                 (f"снятие с причиной: код {told_why.code}, «{why}»", told_why.code == 0 and why == f"проба ({KEPT})")],
                loud, inflected, team, in_source, in_by, in_by_reason, gone, silent, told_why, *strangers.values(), shown)


def case_home(run) -> tuple:
    s = Spot(run, "home", talk=False)
    real = s.where / "elsewhere"
    hour_kit.chats(real, opened=s.where, alpha=hour_kit.window(s.asked, s.answer, WORDS[1:-1]))
    root = (s.where / "home" / ".claude" / "projects").as_posix()
    empty = grant(s, WORDS, clock(s.answer))
    hour_kit.chats(s.where, opened=s.where, alpha=[hour_kit.typed(s.answer, "другая речь", **hour_kit.HUMAN)])
    absent = grant(s, WORDS, clock(s.answer))
    return told([(f"своих записей нет: код {empty.code}", empty.code == 0 and "не проверен" in empty.out and UNSURE in s.last(NOTE)),
                 ("каталог назван", root in empty.out.replace("\\", "/")),
                 (f"в своих записях слов нет: код {absent.code}", absent.code == 1 and "нет в записях чатов" in absent.err),
                 ("каталог назван и в отказе", root in absent.err)], empty, absent)


def case_other_base(run) -> tuple:
    s = Spot(run, "other-base")
    mine, s.db = s.db, s.where / "copy" / "mezosync.db"
    shutil.copyfile(mine, s.db)
    r, plain = grant(s, WORDS, clock(s.asked)), rule(s, WORDS, clock(s.asked))
    marked = s.last(SOURCE)
    note = rule(s, "записка #7", "")
    return told([(f"право: код {r.code}, «{s.last(NOTE)}»", r.code == 0 and "база не этого контура" in r.out and UNSURE in s.last(NOTE)),
                 (f"правило: код {plain.code}, «{marked}»", plain.code == 0 and "база не этого контура" in plain.out and UNSURE in marked),
                 (f"правило без слов: код {note.code}, «{s.last(SOURCE)}»", note.code == 0 and "база не этого" not in note.out
                  and UNSURE not in s.last(SOURCE))], r, plain, note)


def case_pack(run) -> tuple:
    s = Spot(run, "pack")
    key = "bytes-are-not-content"

    home = s.settle(s.where / ".mezosync" / "scripts")      # set-rule.py ищет контур от своего места

    def adopt(words: str, at: datetime, *more):
        return s.call(PACK_RULES, "--db", s.db, "--source", PACK, "--adopt", key, "--word", f"владелец, чат {OWNER} {clock(at)}, {words}",
                      "--actor", OWNER, *more, folder=home)

    def source() -> str:
        return s.last(f"SELECT source_ref FROM rules WHERE rule_key = '{key}'")
    before = kit.fingerprint(s.db)
    alien, absent = adopt(WORDS, s.asked, "--apply"), adopt(NEVER, s.answer, "--apply")
    untouched = kit.unchanged(s.db, before)
    shown = adopt(NEVER, s.answer, *VOICE)
    spoken = adopt(NEVER, s.answer, "--apply", *VOICE)
    marked = source()
    kit.write_rows(s.db, "UPDATE rules SET body = 'прежний текст' WHERE rule_key = ?", key)
    right = adopt(WORDS, s.answer, "--apply")
    taken = source()
    text = s.where / "merged.txt"
    text.write_text("сведённый текст", encoding="utf-8")

    def merge(words: str, at: datetime, *more):
        return s.call(PACK_RULES, "--db", s.db, "--source", PACK, "--merge", key, "--file", text, "--word",
                      f"владелец, чат {OWNER} {clock(at)}, {words}", "--actor", OWNER, "--apply", *more, folder=home)
    before = kit.fingerprint(s.db)
    merge_alien, merge_absent = merge(WORDS, s.asked), merge(NEVER, s.answer)
    merge_kept = kit.unchanged(s.db, before)
    merge_spoken = merge(NEVER, s.answer, *VOICE)
    merged = source()
    text.write_text("сведённый ещё раз", encoding="utf-8")
    merge_right = merge(WORDS, s.answer)
    merge_taken = source()

    def locked(word: str, *how):
        return s.call(PACK_RULES, "--db", s.db, "--source", PACK, *how, "--word", word, "--actor", OWNER, folder=home)
    key, here = "questions-via-interface", f"чат {OWNER} {clock(s.answer)}, {WORDS}"
    named, nameless = [locked(who + here, "--adopt", key) for who in ("владелец, ", "")]
    merge_named, merge_nameless = [locked(who + here, "--merge", key, "--file", text) for who in ("владелец, ", "")]
    vouched, unvouched = "ИМЕННО владельца; его слова в «ёлочках» и час set-rule.py сверяет", "иначе слово с записью чата не сверяется"
    return told([(f"час вопроса: код {alien.code}", alien.code == 1 and "это час вопроса" in alien.out + alien.err),
                 (f"слов в записях нет, причины нет: код {absent.code}", absent.code == 1 and REASON in absent.out + absent.err),
                 ("после двух отказов база прежняя", untouched),
                 ("команда холостого прогона несёт причину", shown.code == 0 and f"{REASON} \"" in shown.out),
                 (f"причина: код {spoken.code}, «{marked[-80:]}»", spoken.code == 0 and KEPT in marked),
                 (f"час ответа: код {right.code}, «{taken[-80:]}»", right.code == 0 and WORDS in taken and "час " not in taken),
                 (f"--merge, час вопроса: код {merge_alien.code}", merge_alien.code == 1 and merge_kept
                  and "это час вопроса" in merge_alien.out + merge_alien.err),
                 (f"--merge, слов в записях нет: код {merge_absent.code}", merge_absent.code == 1 and "нет в записях чатов" in merge_absent.out + merge_absent.err),
                 (f"--merge, причина: код {merge_spoken.code}, «{merged[-80:]}»", merge_spoken.code == 0 and KEPT in merged),
                 (f"--merge, час ответа: код {merge_right.code}, «{merge_taken[-80:]}»", merge_right.code == 0 and WORDS in merge_taken
                  and "час " not in merge_taken),
                 ("замок владельца, он назван", vouched in named.out and vouched in merge_named.out),
                 ("замок владельца, он не назван", unvouched in nameless.out and unvouched in merge_nameless.out)],
                alien, absent, shown, spoken, right, merge_alien, merge_absent, merge_spoken, merge_right, named, nameless, merge_named, merge_nameless)


def case_second_folder(run) -> tuple:
    s = Spot(run, "second-folder")
    second = s.where / "vnext-tools"
    second.mkdir()
    for name in [p.name for p in HERE.glob("mezo_*.py")] + [FINDER, JUDGE, FOLDERS]:
        shutil.copyfile(s.tools / name if (s.tools / name).exists() else HERE / name, second / name)
    mezo_wall.write_origin(second, run.exe)
    lost = folders(s, WORDS, clock(s.answer), folder=second)
    s.settle(s.where / ".mezosync" / "scripts")
    right, alien = folders(s, WORDS, clock(s.answer), folder=second), folders(s, WORDS, clock(s.asked), folder=second)
    return told([(f"owner_hour.py нет: код {lost.code}", lost.code == 0 and "owner_hour.py не найден" in lost.out and UNSURE in written(s, None, lost)),
                 (f"час ответа: код {right.code}", right.code == 0 and "не проверен" not in right.out and UNSURE not in right.out),
                 (f"час вопроса: код {alien.code}", alien.code == 1 and "это час вопроса" in alien.out and s.old.is_dir())], lost, right, alien)


AT_ONCE = '''"""Строки таблицы — одним процессом: main() программы на каждую, записи читает он же, а не дочерний."""
import importlib.util, json, sys, traceback
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
tool, rows, file = map(Path, sys.argv[1:])
sys.path.insert(0, str(tool.parent))
spec = importlib.util.spec_from_file_location("judge_at_once", tool)
judge = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(judge)
def verdicts_of(a, places):
    lines = StringIO()
    judge.scan(a, places, rows.with_suffix(".kept"), lines)
    last = json.loads(lines.getvalue().splitlines()[-1])
    return last["verdicts"], last.get("trouble", "")
judge.verdicts_of = verdicts_of
judge.load_finder()          # он заменяет sys.stdout — до перехвата
told = []
for text, at in json.loads(rows.read_text(encoding="utf-8")):
    file.write_text(text, encoding="utf-8", newline="\\n")
    sys.argv = [str(tool), "--key", str(file), *(["--at", at] if at else [])]
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = judge.main()
        except Exception:
            code = -1
            traceback.print_exc()
    told.append([code, out.getvalue(), err.getvalue()])
print(json.dumps(told))
'''


def judged(s: Spot, table: list, file: Path) -> tuple:
    """Таблица «значение, --at, код, слова ответа» → (проверки, чем не сошлось). Строк больше сотни, и судит их один процесс;
    программу отдельной командой, с её дочерним процессом, зовут случаи ①–⑮ и вызовы после таблиц."""
    runner, rows = s.where / "at_once.py", s.where / "rows.json"
    runner.write_text(AT_ONCE, encoding="utf-8", newline="\n")
    rows.write_text(json.dumps([[text, at or ""] for text, at, _code, _said in table]), encoding="utf-8")
    r = kit.run_py(runner, [s.tools / JUDGE, rows, file], cwd=s.where, env=s.run.env(s.where))
    if r.code:
        return [(f"таблица: код {r.code}", False)], [r]
    checks, wrong = [], []
    for (text, at, code, said), got in zip(table, json.loads(r.out), strict=True):
        ran = kit.Ran(*got)
        checks.append((f"«{text}» и «{at}»: код {ran.code}, ждали {code} и «{said}»", ran.code == code and said in ran.out))
        wrong += [] if checks[-1][1] else [ran]
    return checks, wrong


def case_key(run) -> tuple:
    s = Spot(run, "key")
    q, a, day = clock(s.asked), clock(s.answer), f"{s.answer:%Y-%m-%d}"
    far, bare, alone, no_hour = clock(s.answer - 1501 * MINUTE), f"{s.answer:%Y-%m-%d %H:%M}", f"{s.answer:%H:%M}", "нет часа"
    table = [
        (f"чат A {a}, {WORDS}", None, 0, "сошлось 1"), (f"{WORDS} {a}", None, 0, "сошлось 1"), (f"чат A, {WORDS}", bare, 0, "сошлось 1"),
        (f"чат A {s.answer:%Y-%m-%dT%H:%M:%S}.120Z, {WORDS}", None, 0, "сошлось 1"), (f"чат A {a.lower()}, {WORDS} · {a}", None, 0, "сошлось 1"),
        (f"чат A {s.answer:%d.%m %H:%M} UTC, {WORDS}", None, 0, "сошлось 1"), (f"{WORDS}", f"{s.answer:%d.%m.%Y в %H:%M:%S} UTC", 0, "сошлось 1"),
        (f"чат A {s.answer + 3 * 1440 * MINUTE:%d.%m %H:%M} UTC, {WORDS}", None, 3, "нет в записях чатов"),
        (f"чат <A> {a}, {WORDS} · {s.answer:%Y-%m-%d %H:%M:%S} UTC", None, 0, "сошлось 1"),
        (f"чат A {clock(s.answer + MINUTE)}, {WORDS}", None, 0, "сошлось 1"), (f"чат A {clock(s.answer - MINUTE)}, {WORDS}", None, 1, "не сошёлся"),
        *((f"чат A {clock(s.answer + n * MINUTE)}, {WORDS}", None, 1, "не сошёлся") for n in (2, -1499)),          # окно поиска — 25 часов
        (f"чат A {q}, {WORDS}", a, 0, "сошлось 1"), (f"чат A {a}, {WORDS}", q, 1, "это час вопроса"),
        (f"чат A {q}, {WORDS}", None, 1, "это час вопроса"), (f"чат A,\n{WORDS}", q, 1, "это час вопроса"),
        (f"чат A {clock(s.asked - 300 * MINUTE)}, {WORDS}", None, 1, "час не сошёлся"),
        (f"чат A {clock(s.answer + 45 * MINUTE)}, {WORDS}", None, 1, "ещё не наступил"),
        (f"чат A {far}, {WORDS}", None, 3, "нет в записях чатов"), (f"чат A {a}, {NEVER}", None, 3, "просмотрено файлов 1"),
        (f"чат A, {WORDS}", None, 4, no_hour), (f"чат A, {WORDS}", day, 4, no_hour), (f"чат A, «Сузить до одной {a}»", None, 4, no_hour),
        (f"чат A {a}, Сузить до одной", None, 4, "нет слов владельца в «ёлочках»"),
        ("", None, 4, "нет слов владельца в «ёлочках» и нет часа"),
        *((f"чат A {sign}{a}, {WORDS}", None, 5, f"названо: {sign.strip()} · {a}") for sign in
          ("≈", "~", "<=", ">= ", "≤", "≥", "± ", "около ", "примерно ", "приблизительно ", "ориентировочно ", "плюс-минус ", "где-то ")),
        *((f"чат A {word} {a}, {WORDS}", None, 5, f"названо: {word} {a}") for word in ("до", "к", "после", "не позже", "не позднее", "не раньше чем в")),
        *((f"чат A {a}{tail}", None, 5, f"названо: верхняя граница · {a}") for tail in
          (f" (верхняя граница), {WORDS}", f" — верхняя граница, {WORDS}", f", {WORDS} (час — верхняя граница)")),
        (f"чат A, {WORDS}", f"≈{q}", 5, f"≈ · {q}"), (f"чат A, примерно так, {WORDS}", None, 4, no_hour),
        *((f"чат A {before} {a}, {WORDS}", None, 5, f"названо: {before} {a}") for before in ("<", ">", "не позже, чем")),
        *((f"чат A {a}, {WORDS}, {after}", None, 5, f"названо: {named} · {a}")
          for after, named in (("или раньше", "или раньше"), ("или позже", "или позже"), ("≤15 слов", "≤"), ("_примерно_", "примерно"))),
        *((line, None, 0, "сошлось 1") for line in (f"чат A -> {a}, {WORDS}", f"> {a}, {WORDS}", f"чат A <{a}>, {WORDS} -> принято")),
        (f">= {a}, чат A, {WORDS}", None, 5, f"названо: >= · {a}"), (f"чат A, {WORDS}", f"> {a}", 5, f"названо: > {a}"), (f"{WORDS} — > {a}", None, 5, f"названо: > {a}"),
        *((f"чат A {a}{shift}, {WORDS}", None, 5, alone) for shift in ("-5", "−5", "–5", " + 1")),
        (f"чат A {a}+1, {WORDS}", None, 5, alone), (f"чат A {a}, {WORDS}, вопрос:{s.asked:%H:%M}", None, 5, f"{a} · {s.asked:%H:%M}"),
        (f"чат A:{a}, {WORDS}, ~/x и N~1", None, 0, "сошлось 1"), (f"чат A {day}, {alone} UTC, {WORDS}", None, 0, "сошлось 1"),
        (f"чат A {bare}, {WORDS}", None, 5, f"названо: {alone}"),
        (f"чат A {bare}–{s.answer + MINUTE:%H:%M} UTC, {WORDS}", None, 5, alone), (f"чат A {alone} UTC, {WORDS}", None, 5, alone),
        (f"чат A {a}, {WORDS}, вопрос {s.asked:%H:%M} UTC", None, 5, f"{a} · {s.asked:%H:%M}"),
        (f"чат A {q}, {WORDS}, действует до {a}", None, 5, f"{q} · до {a}")]
    file = s.where / "key.txt"
    checks, wrong = judged(s, table, file)
    note = s.call(JUDGE, "--key", file, "--file", file)
    checks.append((f"вместе с --file: код {note.code}", note.code == 2 and "отказ" in note.err))
    twice = Spot(run, "key-twice", talk=False)
    first = s.answer - 300 * MINUTE
    hour_kit.chats(twice.where, opened=twice.where, alpha=[hour_kit.typed(at, WORDS[1:-1], **hour_kit.HUMAN) for at in (first, s.answer)])
    file.write_text(f"чат A {clock(first + 100 * MINUTE)}, {WORDS}", encoding="utf-8")
    near = twice.call(JUDGE, "--key", file)
    checks.append((f"два таких ответа: код {near.code}", near.code == 1 and f"{first:%H:%M:%S} UTC" in near.out
                   and f"{s.answer:%H:%M:%S} UTC" not in near.out))
    mute = Spot(run, "key-mute", talk=False).call(JUDGE, "--key", file)
    checks.append((f"записей нет: код {mute.code}", mute.code == 2 and "не проверен" in mute.out))
    closed = Spot(run, "key-closed", talk=False)
    folder = hour_kit.chats(closed.where, opened=closed.where, alpha=[hour_kit.typed(s.answer, WORDS[1:-1], **hour_kit.HUMAN)])
    (folder / "beta.jsonl").mkdir()          # каталог вместо файла: открыть его нельзя ни на одной системе
    shut = closed.call(JUDGE, "--key", file)
    checks.append((f"файл записи не читается: код {shut.code}", shut.code == 2 and "не прочитано файлов записей: 1" in shut.out))
    hasty = s.where / "hasty"
    shutil.copytree(s.tools, hasty)
    text, n = re.subn(r"\bSAID_LIMIT_S = \d+", "SAID_LIMIT_S = 0.01", (hasty / JUDGE).read_text(encoding="utf-8"))
    (hasty / JUDGE).write_text(text, encoding="utf-8", newline="\n")
    slow = s.call(JUDGE, "--key", file, folder=hasty)
    checks.append((f"срок вышел: код {slow.code}, замен {n}", n == 1 and slow.code == 2 and "не прочитаны за 0.01 с" in slow.out))
    return told(checks, *wrong[:3], *(r for r, (_what, ok) in zip((note, near, mute, shut, slow), checks[-5:]) if not ok))


def case_words(run) -> tuple:
    s = Spot(run, "words", talk=False)
    a = clock(s.answer)
    hour_kit.chats(s.where, opened=s.where, alpha=[
        hour_kit.typed(s.answer, "Берём **вариант** «А», а кнопку «Готово» оставить ещё: 1,3,6 и 8", **hour_kit.HUMAN),
        hour_kit.typed(s.answer + 5 * MINUTE, "1,3", **hour_kit.HUMAN), hour_kit.typed(s.answer + 8 * MINUTE, "МезоСинк? Нет, не он", **hour_kit.HUMAN),
        *hour_kit.window(s.answer + 9 * MINUTE, s.answer + 10 * MINUTE, "Закрыть окно")])
    b, c, d = (clock(s.answer + n * MINUTE) for n in (5, 8, 10))
    table = [(f"чат A {hour}, {words}", None, code, "сошлось 1" if code == 0 else "нет в записях чатов") for hour, words, code in (
        (a, "«Берём вариант «А»»", 0), (a, '«БЕРЕМ вариант "А" (рекомендую)»', 0), (a, "«вариант А · а кнопку»", 0), (a, "«1, 3, 6 и 8»", 0),
        (a, "«Берём … оставить ещё»", 0), (a, "«Берём …»", 0), (a, f"{NEVER} и «оставить ещё»", 0), (a, "запрос «название» и «оставить ещё", 3),
        (a, "«Убрать кнопку «Готово» и прод»", 3), (a, "«Берём … снести прод»", 3), (a, "«оставить ещё … Берём»", 3), (a, "«ерём вариант»", 3),
        (a, "«1, 3»", 3), (b, "«1, 3»", 0), (b, "«1»", 3), (c, "«Нет»", 3),
        (c, "«МезоСинк»", 0), (c, "«мезосинк»", 0), (c, "«не он»", 0), (d, "«Закрыть окно»", 0), (d, "«окно … закрыть»", 3), (d, "«окно закрыть»", 3),
        (a, "«Берём вариант «А»", 0), (a, "«Снести кнопку «Готово»", 3), (a, "«Снести «Готово» и «оставить ещё»", 0))]
    table += [(f"чат A {a}, «…» и «?!»", None, 4, "нет слов владельца в «ёлочках»")]
    checks, wrong = judged(s, table, s.where / "words.txt")
    return told(checks, *wrong[:4])


def case_edges(run) -> tuple:
    s = Spot(run, "edges", talk=False)
    ahead = s.answer + 3 * 1440 * MINUTE
    ahead += (f"{ahead:%d.%m}" == "29.02") * 1440 * MINUTE          # такого дня в прошлом году нет
    last_year = ahead.replace(year=ahead.year - 1)
    hour_kit.chats(s.where, opened=s.where, alpha=[hour_kit.typed(last_year, "Прошлогодний ответ", **hour_kit.HUMAN),
        *hour_kit.window(s.asked, s.answer, WORDS[1:-1]), hour_kit.shown(s.asked, "call-2", "Убрать кнопку", "Оставить имя"),
        hour_kit.chosen(s.answer, "call-2", "Убрать кнопку, Оставить имя", "Убрать кнопку", "Оставить имя"),
        hour_kit.typed(s.answer, "Берём вариант «А»", **hour_kit.HUMAN)])
    q, a, bare, alone = clock(s.asked), clock(s.answer), f"{s.answer:%Y-%m-%d %H:%M}", f"{s.answer:%H:%M}"
    short_date, old, wrong_hour = f"{s.answer:%d.%m %H:%M} UTC", s.answer.year - 4, clock(s.asked - 300 * MINUTE)          # 29.02 есть и там
    good = [f"{bare}UTC", f"{a} -", f"{a} + слово", f"звонок {a}", f"неоколо {a}", f"{a}, околоток", f"=> {a}", f"—> {a}", f"–> {a}",
            f"{a}, 10.0.0.10:22", f"{a}, db1:5432", f"{a}, 1:2:30"]
    inexact = [(f"1{short_date}", alone), (f"3.{short_date}", alone), (f"12-{short_date}", alone), (f"14:{short_date}", alone),
               (f"{s.answer:%Y-%m-%d} 25:10 UTC", "25:10"), (f"{s.answer:%H:%M:%S}", f"{alone}\n"), (f"{a}+ 1", alone),
               (f"{a} верхней границей", "верхней границей"), (f"{a} или ранее", "или ранее"), (f"{a} или позднее", "или позднее"),
               *((f"{bound}{a}", bound) for bound in ("позже ", "позднее ", "раньше ", "ранее ", "до: ", "до (", "до — ", "до – ", "до - ", "< ")),
               (f"{a}, не позже {a}", "не позже"), (f"< {a} >", "< "), (f"<{a} -> принято", "<"), (f"<{a} => принято", "<")]
    table = [
        *((f"чат A {hour}, {WORDS}", None, 0, "сошлось 1") for hour in good),
        *((f"чат A {hour}, {WORDS}", None, 5, named) for hour, named in inexact),
        *((f"{sign}{a}, чат A, {WORDS}", None, 0, "сошлось 1") for sign in (">", "> > ")), (f"чат A {a[:10]} 1{alone} UTC, {WORDS}", None, 4, "нет часа"),
        (f"чат A {last_year:%d.%m %H:%M} UTC, «Прошлогодний ответ»", None, 0, "сошлось 1"),
        *((f"чат A {hour} UTC, {WORDS}", None, 3, "нет в записях чатов") for hour in (f"{old}-{s.answer:%m-%d %H:%M}", f"{s.answer:%d.%m}.{old} {alone}")),
        *((f"чат A {hour} UTC, {WORDS}", None, 1, "ещё не наступил") for hour in (f"{ahead:%Y-%m-%d %H:%M}", f"{ahead:%d.%m.%Y %H:%M}")),
        (f"чат A {q}, {NEVER} и {WORDS}", None, 1, f"вопрос показан {s.asked:%Y-%m-%d %H:%M:%S} UTC"), (f"чат A {q}, {WORDS}", None, 1, "назван час вопроса 1"),
        (f"чат A {q}, {NEVER} и {WORDS}", None, 1, f"ответ {WORDS}"), (f"чат A {wrong_hour}, {NEVER} и {WORDS}", None, 1, "не сошлось ни с чем 1"),
        (f"чат A {wrong_hour}, «Берём вариант «А»»", None, 1, "не сошёлся"),
        *((f"чат A {a}, {words}", None, 0, "сошлось 1") for words in (
            "«Оставить имя»", "«Берём … вариант»", "«Берём ... А»", "«Сузить до одной (recommended)»", "«Сузить_до_одной»")),
        *((f"чат A {a}, {words}", None, 3, told_absent) for words, told_absent in (
            ("«Берём вариант «Б»", "слов владельца"), ("«Берём … Берём»", "слов владельца"), (NEVER, f"слов владельца {NEVER} нет"),
            ("«Нет»", "ответа владельца «Нет» в названную минуту нет")))]
    file = s.where / "edges.txt"
    checks, wrong = judged(s, table, file)
    calls = []

    def called(what: str, r, code: int, said: str) -> None:
        checks.append((f"{what}: код {r.code}", r.code == code and said in r.out + r.err))
        calls.extend([] if checks[-1][1] else [r])
    for spare in (("--file", file), ("--said", file), ("--dir", s.where), ("--day", "2026-01-02")):
        called(f"вместе с {spare[0]}", s.call(JUDGE, "--key", file, *spare), 2, "отказ")
    torn = Spot(run, "edges-torn", talk=False)
    hour_kit.chats(torn.where, opened=torn.where, alpha=[hour_kit.typed(torn.answer, "Другое слово", **hour_kit.HUMAN),
                                                         hour_kit.chosen(torn.answer, "call-9", NEVER[1:-1])[:-40]])
    file.write_text(f"чат A {clock(torn.answer)}, {NEVER}", encoding="utf-8", newline="\n")
    called("запись повреждена", torn.call(JUDGE, "--key", file), 2, "повреждённых строк: 1")
    file.write_bytes(f"чат A {a}, {WORDS}".encode("cp1251"))
    called("не UTF-8", s.call(JUDGE, "--key", file), 2, "отказ")
    return told(checks, *wrong[:4], *calls)


def case_reason(run) -> tuple:
    s = Spot(run, "reason")
    before = kit.fingerprint(s.db)
    empty = grant(s, WORDS, clock(s.answer), REASON, "  ")
    same = kit.unchanged(s.db, before)
    spare = grant(s, WORDS, clock(s.answer), REASON, "лишняя", "--note", "до пятницы")
    note = s.last(NOTE)
    ahead = grant(s, WORDS, clock(s.answer + 600 * MINUTE), *VOICE)
    noted = grant(s, NEVER, clock(s.answer), *VOICE, "--note", "до пятницы")
    notes = [s.last(NOTE)]
    added = amend(s, NEVER, clock(s.answer), *VOICE, "--note-append", "до пятницы")
    notes.append(s.last(NOTE))
    return told([(f"час не наступил: код {ahead.code}", ahead.code == 1 and "ещё не наступил" in ahead.err and "и в другом чате" not in ahead.err),
                 (f"пустая: код {empty.code}", empty.code == 1 and same and "пустая" in empty.err),
                 (f"лишняя: код {spare.code}, примечание «{note}»", spare.code == 0 and note == "до пятницы"
                  and f"{REASON} не понадобился" in spare.out),
                 (f"своё примечание и пометка рядом: коды {noted.code} и {added.code}, {notes}", noted.code == added.code == 0
                  and all(f"до пятницы · {KEPT}" in x for x in notes))], empty, spare, ahead, noted, added)


def case_form(run) -> tuple:
    s = Spot(run, "form")
    checks, bad = [], []

    def fill(form: str) -> str:
        for blank, value in (("чат РОЛЬ", f"чат {OWNER}"), ("чат <РОЛЬ>", f"чат {OWNER}"), ("2026-08-08 10:29 UTC", clock(s.answer)), ("«слова владельца дословно»", WORDS),
                             ("ГГГГ-ММ-ДД ЧЧ:ММ UTC", clock(s.answer))):
            form = form.replace(blank, value)
        return form

    def right(source: str, at: str):
        return s.call(RIGHTS, "--db", s.db, "grant", "--role", OWNER, "--right", f"форма-{s.number()}", "--kind", "standing", "--scope", "проба",
                      "--authorized-by", "владелец", "--source-ref", source, "--granted-at", at)

    def judged(what: str, form, r) -> None:
        ok = form is not None and r.code == 0 and UNSURE not in r.out and "не сверялось" not in r.out
        checks.append((f"{what}: форма {form!r}, код {r.code if r else 'нет'}", ok))
        bad.extend([] if ok or r is None else [r])

    def found(pattern: str, text: str):
        m = re.search(pattern, text)
        return [fill(x) for x in m.groups()] if m else None

    refused = right("из памяти", clock(s.answer))
    form = found(r'--source-ref "([^"]+)" --granted-at "([^"]+)"', refused.err)
    judged("отказ role-rights.py", form, right(*form) if form else None)
    annex = (PACK / "rules" / "annex" / "right-to-registry-same-move.md").read_text(encoding="utf-8")
    form = found(r'--source-ref "([^"]+)"', annex)
    judged("приложение правила", form, right(*form, clock(s.answer)) if form else None)
    hint = s.call(RIGHTS, "--db", s.db, "grant", "--role", OWNER, "--right", "без источника", "--kind", "standing", "--scope", "проба")
    form = found(r"ГДЕ сказано \((чат <РОЛЬ>[^·]*?) ·", hint.out)
    judged("подсказка службы о праве", form, right(*form, clock(s.answer)) if form else None)

    checks.append(("подсказка службы о праве называет ключ причины", REASON in hint.out))

    def law(*source):
        return s.call(RULE, "--db", s.db, "--key", f"forma-{s.number()}", "--body", "текст", "--basis", "проба", "--authorized-by", "владелец", *source,
                      "--expiry-kind", "forever", "--actor", OWNER, "--apply")
    asks = law()
    form = found(r"ГДЕ это сказано \(#3385 · ([^)]+)\)", asks.out + asks.err)
    judged("подсказка службы о правиле", form, law("--source-ref", *form) if form else None)

    def seat(word: str):
        return s.call(RIGHTS, "--db", s.db, "coordinator", "--set", OTHER, "--actor", OWNER, "--word", word)
    form = found(r'--word "([^"]+)"', seat("из памяти").err)
    judged("отказ coordinator", form, seat(*form) if form else None)
    form = found(r'Форма: --word "([^"]+)"', s.call(PACK_RULES, "--db", s.db, "--source", PACK, "--adopt", "questions-via-interface", "--word",
                 "решено", "--actor", OWNER, folder=s.settle(s.where / ".mezosync" / "scripts")).out)
    judged("замок владельца в rules-from-pack.py", form, seat(*form) if form else None)
    return told(checks, *bad)


CASES = {"①": lambda run: outcomes(run, "grant"), "②": lambda run: outcomes(run, "amend"), "③": lambda run: outcomes(run, "coordinator"),
         "④": lambda run: outcomes(run, "track"), "⑤": lambda run: outcomes(run, "folders"), "⑥": lambda run: outcomes(run, "rule"),
         "⑦": case_no_records, "⑧": case_short, "⑨": case_not_judged, "⑩": case_amend_source, "⑪": case_rule_named, "⑫": case_home,
         "⑬": case_other_base, "⑭": case_pack, "⑮": case_second_folder, "⑯": case_key, "⑰": case_reason, "⑱": case_form, "⑲": case_words, "⑳": case_edges}
CONTROL = "⑯⑨④"      # берётся первый, которого поломка не касается

# ═══ НАРОЧНЫЕ ПОЛОМКИ: имя → (файл, образец, замена, случаи) ═════════════════════════════════════════
BREAKS = {
    "grant-unjudged": (RIGHTS, "a.note = joined(a.note, checked(a, a.source_ref, a.granted_at))", "pass", set("①⑦⑫⑬⑰⑱")),
    "amend-unjudged": (RIGHTS, "a.note_append = joined(a.note_append, amend_mark(a))", "pass", set("②⑦⑩⑰")),
    "coordinator-unjudged": (RIGHTS, "            mark = checked(a, a.word)\n", '            mark = ""\n', set("③⑦⑧⑱")),
    "track-unjudged": (TRACK, 'if a.cmd == "open" and (a.word or "").strip():', "if False:", set("④⑦")),
    "folders-unjudged": (FOLDERS, 'mark = owner_word_mark(word, args.word_hour_reason, db) if word else ""', 'mark = ""', set("⑤⑦⑮")),
    "rule-unjudged": (RULE, "if named and not (args.show", "if False and not (args.show", set("⑥⑦⑪⑬⑭")),
    "own-note-lost": (RIGHTS, '" · ".join(p for p in parts if p) or None', "next((p for p in reversed(parts) if p), None)", set("⑰")),
    "reading-judged": (RULE, "if named and not (args.show or args.list or args.annex):", "if named:", set("⑪")),
    "part-of-word-is-owner": (ASKER, r'owner\b", re.I)', r'owner", re.I)', set("⑪")),
    "same-values-judged": (RIGHTS, "if (new_at, new_source) != (at, source) and owner_hour", "if owner_hour", set("⑩")),
    "prose-judged": (RIGHTS, ' and declared != "backfill":', ":", set("⑩")),
    "elder-service-ignored": (RIGHTS, "    except (sqlite3.Error, OverflowError) as e:\n", "    except SystemExit:\n        return owner_hour.UNSURE\n"
                              "    except (sqlite3.Error, OverflowError) as e:\n", set("⑩")),
    "role-right-judged": (RIGHTS, 'owner_hour.names_owner(a.authorized_by)', "True", set("⑨")),
    "rule-source-not-asked": (RULE, "names_owner(words, args.revoked_by", "names_owner(args.authorized, args.revoked_by", set("⑪")),
    "rule-words-from-source": (RULE, "mark_of(words, db", 'mark_of(args.source_ref or "", db', set("⑪")),
    "revoke-mark-lost": (RULE, ' else "reason" if args.revoke else ', " else ", set("⑪")),
    "merge-reason-lost": (PACK_RULES, "needs_expiry_kind(conn, key), hour_reason=hour_reason)", "needs_expiry_kind(conn, key))", set("⑭")),
    "farthest-answer": (JUDGE, "word = min(asked or others", "word = max(asked or others", set("⑯")),
    "unjudged-passes": (JUDGE, 'return NOT_JUDGED if counts["нет"]', 'return OK if counts["нет"]', set("⑯⑳")),
    "about-is-hour": (JUDGE, " and not vague and not any(bounds)", "", set("①②③④⑤⑥⑯⑳")),
    "second-hour-ignored": (JUDGE, "len(moments) == 1 and not spare", "len(moments) == 1", set("⑯")),
    "future-hour-searched": (JUDGE, 'if said["said"] > dt.datetime.now(UTC)', 'if False and said["said"] > dt.datetime.now(UTC)', set("⑯⑰⑳")),
    "minute-before-taken": (JUDGE, "return 0 <= at.timestamp() // 60", "return -1 <= at.timestamp() // 60", set("⑯")),
    "minute-after-next-taken": (JUDGE, "moment.timestamp() // 60 <= 1 ", "moment.timestamp() // 60 <= 2 ", set("⑯")),
    "window-shorter": (JUDGE, "SAID_NEAR = dt.timedelta(hours=25)", "SAID_NEAR = dt.timedelta(hours=24)", set("⑯")),
    "window-longer": (JUDGE, "SAID_NEAR = dt.timedelta(hours=25)", "SAID_NEAR = dt.timedelta(hours=26)", set("⑯")),
    "future-in-an-hour": (JUDGE, "dt.datetime.now(UTC) + dt.timedelta(minutes=1)", "dt.datetime.now(UTC) + dt.timedelta(minutes=60)", set("⑯")),
    "year-ignored": (JUDGE, "int(m[1] or m[6] or today.year)", "today.year", set("⑳")),
    # сутки запаса: перед полуночью UTC «ещё не наступивший» час случая ⑯ стоит уже на завтрашней дате; будущие даты обоих случаев — через трое суток
    "far-date-moved": (JUDGE, "if not (m[1] or m[6]) and date > today:", "if date > today + dt.timedelta(days=1):", set("⑳")),
    "date-inside-number": (JUDGE, "(?<![\\w.-])(?<!\\d:)(?:(20", "(?:(20", set("⑳")),
    "utc-after-space": (JUDGE, "(?:\\s?UTC|Z)(?!", "(?:\\sUTC|Z)(?!", set("⑳")),
    "hyphen-is-offset": (JUDGE, "|\\s?[+−–-]\\d|", "|\\s?[+−–-]|", set("⑳")),
    "address-is-hour": (JUDGE, "(?<!\\d)(?<!\\d[:.])\\d{1,2}:\\d\\d(?!\\d)", "\\d{1,2}:\\d\\d", set("⑳")),
    "upper-bound-one-form": (JUDGE, "верхн\\w+\\s+границ[^\\W_]+|или", "верхняя\\s+граница|или", set("⑳")),
    "or-before-lost": (JUDGE, "|или\\s+(?:раньше|ранее|позже|позднее))", "|или\\s+(?:раньше|позже))", set("⑳")),
    "part-of-word-inexact": (JUDGE, "|(?<![^\\W_])(?:около", "|(?:около", set("⑳")),
    "last-letter-is-bound": (JUDGE, "(?:\\b(?:к|до|после|", "(?:(?:к|до|после|", set("⑳")),
    "bare-later-lost": (JUDGE, "|(?:не\\s+)?(?:позже|", "|(?:не\\s+)(?:позже|", set("⑳")),
    "one-exact-enough": (JUDGE, "and not any(bounds)", "and not (bounds and all(bounds))", set("⑳")),
    "torn-record-silent": (JUDGE, '    if not found["lines"] or found["damaged"]:\n        return "нет", (f"⚠️ час слова владельца не проверен: слов',
                           '    if not found["lines"]:\n        return "нет", (f"⚠️ час слова владельца не проверен: слов', set("⑳")),
    "piece-twice": (JUDGE, "place += len(part) + 1", "place += 0", set("⑳")),
    "three-dots-lost": (JUDGE, 'SKIPPED = re.compile(r"…|\\.\\.\\.")', 'SKIPPED = re.compile(r"…")', set("⑳")),
    "every-quote-asked": (JUDGE, 'if any(said_in(q, w) for q in place["key"])]\n    if', 'if all(said_in(q, w) for q in place["key"])]\n    if', set("⑲⑳")),
    "every-pick-asked": (JUDGE, "return any(in_order(", "return all(in_order(", set("⑳")),
    "last-word-cut": (JUDGE, "outer[after] = lone, outer[after][1]", "outer[after] = lone, outer[after][0]", set("⑳")),
    "spare-text-taken": (JUDGE, "a.said or a.file or a.dir or a.day, a.key", "a.file, a.key", set("⑳")),
    "file-beside-key": (JUDGE, "a.said or a.file or a.dir or a.day, a.key", "a.said or a.dir or a.day, a.key", set("⑯⑳")),
    "rule-reason-lost": (ASKER, "if code == NO_FORM and not reason:", "if code == NO_FORM and (not reason or not must):", set("⑥")),
    "inner-quote-judged": (JUDGE, "for start, end in reversed(pairs):\n        if end <= edge:", "for start, end in reversed(pairs):\n        if True:", set("⑲")),
    "signs-judged": (JUDGE, 'SIGNS.sub(" ", norm(RECOMMENDED.sub(" ", text)))', "norm(text)", set("⑲⑳")),
    "part-of-word-taken": (JUDGE, 'text.find(f" {part} ", place)', "text.find(part, place)", set("⑲")),
    "any-piece-enough": (JUDGE, "        if place < 0:\n            return False\n", "        if place < 0:\n            return part != parts[0]\n", set("⑲")),
    "short-as-part": (JUDGE, '    if quote["short"]:\n', "    if False:\n", set("⑧⑲")),
    "form-without-words": (RIGHTS, 'OWNER_SOURCE = "чат РОЛЬ, «слова владельца дословно»"', 'OWNER_SOURCE = "чат РОЛЬ"', set("①②⑱")),
    "plus-is-a-word": (JUDGE, r'SIGNS = re.compile(r"[\W_]+")', r'SIGNS = re.compile(r"[^\w+]+|_+")', set("①②③④⑤⑥")),
    "trailing-dots-lost": (JUDGE, "SKIPPED.split(line[start + 1:end - 1])) if w]\n        if parts:", "SKIPPED.split(line[start + 1:end - 1]))]\n        if any(parts):", set("⑲")),
    "reason-key-not-named": (ASKER, "точного часа нет — добавь {REASON_KEY}", "точного часа нет", set("①②③④⑤")),
    "reason-for-inexact-lost": (ASKER, "code == NO_FORM and must) and not reason:", "code == NO_FORM and must):", set("①②③④⑤⑥")),
    "partner-is-owner": (ASKER, "(?<!\\w)владел", "владел", set("⑪")),
    "offset-ignored": (JUDGE, "(?!\\w|\\s?[+−–-]\\d|\\s?\\+\\s\\d)", "(?!\\w)", set("⑯⑳")),
    "answer-read-twice": (JUDGE, 'f" {form} ") for form', 'f" {form} {form} ") for form', set("⑲⑳")),
    "lone-quote-dropped": (JUDGE, "for lone in reversed(opened):", "for lone in []:", set("⑲⑳")),
    "revoked-at-judged": (RULE, "for x in (args.authorized, args.source_ref) if x))", "for x in (args.authorized, args.source_ref, args.revoked_at) if x))", set("⑪")),
    "merge-reason-invented": (PACK_RULES, "needs_expiry_kind(conn, key), hour_reason=hour_reason)", 'needs_expiry_kind(conn, key), hour_reason=hour_reason or "слов нет")',
                              set("⑭")),
    "three-letters-as-part": (JUDGE, "PHRASE = 4 ", "PHRASE = 3 ", set("⑲⑳")),
    "four-letters-whole": (JUDGE, "PHRASE = 4 ", "PHRASE = 5 ", set("⑲")),
    "inner-capital-lost": (JUDGE, 'raw.decode("utf-8", "replace").lower()', 're.sub("(?<=[а-я])[А-Я]", "", raw.decode("utf-8", "replace")).lower()', set("⑲")),
    "unread-as-alien": (JUDGE, 'if unread := found["unread"]:', "if unread := []:", set("⑯")),
    "hour-without-utc": (JUDGE, "(?:\\s?UTC|Z)(?!", "(?:\\s?UTC|Z|(?=,))(?!", set("⑯")),
    "signs-forgotten": (JUDGE, "[≈≤≥±]|", "[≈]|", set("⑯")),
    "less-is-hour": (JUDGE, "|(?<![=-])<|(?<![=—–-])>)", ")", set("⑯⑳")),
    "arrow-is-more": (JUDGE, "(?<![=—–-])>)", ">)", set("⑯⑳")),
    "markdown-is-more": (JUDGE, 'MARKDOWN.sub("", " ".join(text.split()))', '" ".join(text.split())', set("⑯⑳")),
    "at-least-is-markdown": (JUDGE, '"^(?:>(?!=)\\s?)+"', '"^[> ]+"', set("⑯")),
    "brackets-are-less": (JUDGE, 'text = PAIRED.sub(r" \\1 ", text)', "text = str(text)", set("⑯")),
    "comma-than-lost": (JUDGE, "(?:,?\\s+чем)?", "(?:\\s+чем)?", set("⑯")),
    "or-earlier-lost": (JUDGE, "|или\\s+(?:раньше|ранее|позже|позднее))", ")", set("⑯⑳")),
    "comma-refused": (JUDGE, "(?:T|,?\\s(?:в\\s)?)", "(?:T|\\s(?:в\\s)?)", set("⑯")),
    "folder-hour-after-words-only": (FOLDERS, "if not OWNER_WORD_TIME.search(word):", 'if not OWNER_WORD_TIME.search(word[word.rfind("»") + 1:]):', set("⑤")),
    "undated-folder-hour": (FOLDERS, 'OWNER_WORD_TIME = re.compile(r"\\d{4}-\\d{2}-\\d{2}[ T]', 'OWNER_WORD_TIME = re.compile(r"(?:\\d{4}-\\d{2}-\\d{2}[ T])?', set("⑤")),
    "repo-owner-is-owner": (ASKER, "(?<![\\w-])owner", "owner", set("⑪")),
    "other-chat-always": (ASKER, ' if "Замена: " in told else ""', "", set("⑰")),
    "reason-opens-all": (ASKER, "    if code == ALIEN:\n", "    if code == ALIEN and not reason:\n", set("①②③④⑤⑥⑧⑰")),
}


def tools_of(name: str) -> Path:
    return (HERE if name in (JUDGE, FOLDERS) else kit.SCRIPTS) / name


def source_of(name: str) -> str:
    return tools_of(name).read_bytes().decode("utf-8").replace("\r\n", "\n")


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


def anchored() -> None:
    """Образец каждой поломки обязан встретиться в своём файле ровно один раз — иначе ломать нечего."""
    for name, (file, anchor, _replacement, _cases) in BREAKS.items():
        n = source_of(file).count(anchor)
        if n != 1:
            raise kit.Refused(f"поломку «{name}» вложить некуда: образец встретился в {file} {n} раз, а нужно ровно 1 — "
                              f"{anchor.strip()[:90]!r}")


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка сверки слова владельца, данного ключом")
    ap.add_argument("--break", dest="break_name", choices=list(BREAKS),
                    help="все случаи под одной нарочной поломкой (без ключа — все случаи и все поломки)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else list(BREAKS)
    print(f"⚖️ испытуются: {kit.SCRIPTS / ASKER} и программы, которые его зовут")
    try:
        exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
        anchored()
        stand = kit.Stand(mezo_stand.new("bite-owner-word-keys-"), exe, "")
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
        control = next(case for case in CONTROL if case not in expected)
        broken = run_all(run, None if a.break_name else expected | {control})
        fell = {case for case, (ok, _d) in broken.items() if not ok}
        caught += fell == expected
        print(f"{'✅' if fell == expected else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(fell)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}")
        if fell != expected:
            for case in sorted(fell ^ expected):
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
