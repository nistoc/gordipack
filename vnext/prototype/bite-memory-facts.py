#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-memory-facts.py — приёмка: память роли сверяется с живыми карточками, правами и правилами.

    python vnext/prototype/bite-memory-facts.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-memory-facts.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. guard-memory-facts.py берёт из разделов памяти адреса и спрашивает о каждом базу; находка — только спор: строка
говорит о живом, а база — о конченом. read-phoenix.py при пробуждении печатает число таких строк. Зовутся сами программы и
настоящая служба; база, копии программ и среда случая — устройством bite-memory-write.py. Живой базы приёмка не касается.

Службы нет — «не проверено», код 69: это судит bite-checks-read.py, у всех проверок сразу.

Случаи — в CASE_NAMES; нарочная поломка — замена в копии программы, и случай, который она обязана провалить, — в BREAKS.
КОДЫ: 0 — всё прошло; 1 — случай не прошёл или поломка не поймана; 2 — стенд не построен.

⚖️ ГРАНИЦА: сколько ложных находок даёт сверка на настоящей памяти, эта приёмка не говорит — это замер на копии базы.
"""
from __future__ import annotations

import argparse
import importlib
import re
import shlex
import shutil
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
CHECK, READER, REFS = "guard-memory-facts.py", "read-phoenix.py", "check-dangling-refs.py"
CLOSED_AT, ENDED_AT = "2026-01-10 11:12:13", "2026-01-11 12:13:14"
LIVE_RULE, OLD_RULE, NO_RULE = "probe-alive-rule", "probe-old-rule", "probe-no-such-rule"

# Что лежит в базе: открытая карточка 901, закрытые 902–904, права и правила — действующее и конченые
SEED = [
    *(["INSERT INTO backlog (id, role, title, status, updated_at) VALUES (?, ?, 'дело', ?, '2026-02-02 00:00:00')", [n, OWNER, s]]
      for n, s in ((901, "open"), (902, "done"), (903, "dropped"), (904, "failed"))),
    *(["INSERT INTO backlog_events (backlog_id, at, actor_role, event_type, to_status) VALUES (?, ?, ?, 'status', ?)",
       [n, CLOSED_AT, OWNER, s]] for n, s in ((902, "done"), (903, "dropped"))),
    *(["INSERT INTO role_rights (id, role, right_key, kind, authorized_by, granted_at, source_ref, revoked_at, spent_at) "
       "VALUES (?, ?, 'проба', ?, 'владелец', '2026-01-01', 'приёмка', ?, ?)", [n, OWNER, kind, revoked, spent]]
      for n, kind, revoked, spent in ((901, "standing", None, None), (902, "standing", ENDED_AT, None), (903, "once", None, ENDED_AT))),
    ["INSERT INTO rules (rule_key, body) VALUES (?, 'текст')", [LIVE_RULE]],
    ["INSERT INTO rules (rule_key, body, status, revoked_at, revoked_by, revoked_reason) "
     "VALUES (?, 'текст', 'revoked', ?, 'coord', 'проба')", [OLD_RULE, ENDED_AT]],
    ["INSERT INTO messages (id, writer_role, body_md) VALUES (901, ?, 'записка пробы')", [OTHER]],
    ["INSERT INTO cross_links (source_group, target_group, target_db_path) VALUES ('own', 'delta', 'x')", []],
]
WAITS = "жду решения по карточке #902 — без него дальше нельзя"
NOT_HERE = "жду карточку #999"            # номера в базе нет: он часто чужого контура, и это не спор

BREAKS = {
    "table-missing-as-absent": (CHECK, '            return UNKNOWN, "таблицы в этой базе нет"\n', '            table = {}\n', "④"),
    "neighbour-as-own": (CHECK, "            if other:\n", "            if False:\n", "④"),
    "absent-as-unknown": (CHECK, '            return ABSENT, "в базе такого нет"\n', '            return UNKNOWN, "в базе такого нет"\n', "①"),
    "absent-as-dispute": (CHECK, '                    absent.append(f"{name}: {detail}")\n',
                          '                    (disputed if dispute(kind, line, start, end) else absent).append(f"{name}: {detail}")\n', "①"),
    "wrong-total": (CHECK, "· адресов {sum(look.answers.values())}: ", "· адресов {look.sections}: ", "①"),
    "opened-not-heard": (CHECK, "открыт(?:а|ы|ая", "открыт(?:ы|ая", "①"),
    "capital-not-heard": (CHECK, "{_CARD_LIVE})(?![а-яё])\", re.I)", "{_CARD_LIVE})(?![а-яё])\")", "①"),
    "revoked-right-alive": (CHECK, '        if kind == "right" and any(table[key]):\n', '        if False:\n', "①"),
    "revoked-rule-alive": (CHECK, '        if kind == "rule" and table[key][0] != "active":\n', '        if False:\n', "①"),
    "wrong-hour": (CHECK, "{self.closed_at.get(key) or table[key][1]} UTC", "{table[key][1]} UTC", "②"),
    "closed-is-dispute": (CHECK, "                    word = dispute(kind, line, start, end)\n",
                          "                    word = dispute(kind, line, start, end) or 'адрес'\n", "③"),
    "finish-not-heard": (CHECK, "    if not live or any(m.start() > live[-1].start() for m in FINISHED.finditer(text, left, right)):\n",
                         "    if not live:\n", "③"),
    "past-as-present": (CHECK, " and not PAST.search(text, left, m.start())]", "]", "③"),
    "whole-line-judged": (CHECK, "    for cut in CUT.finditer(text):\n", "    for cut in ():\n", "③"),
    "far-word-judged": (CHECK, "NEAR = 70 ", "NEAR = 7000 ", "③"),
    "removed-line-judged": (CHECK, "                if named and TOMBS._is_tomb(line):\n", "                if False:\n", "⑤"),
    "quoted-judged": (CHECK, " and not any(a < at < b for a, b in quoted):", ":", "⑥"),
    "date-as-right": (CHECK, 'if kind and line[at] == "#" and not', "if kind and not", "⑥"),
    "soft-run-fails": (CHECK, "    return 1 if disputes and not a.soft else 0\n", "    return 1 if disputes else 0\n", "⑦"),
    "soft-run-silent": (CHECK, '        print(f"⚠️ {role}: строк памяти,', '        print(f"· {role}: строк памяти,', "⑦"),
    "memory-of-all": (CHECK, "role=role, texts=True)]", "role=None, texts=True)]", "⑦"),
    "first-role-only": (CHECK, "    for role in roles:\n", "    for role in roles[:1]:\n", "⑦"),
    "wake-counts-one": (READER, "count = len(facts.Look(conn, role).disputes)", "count = min(1, len(facts.Look(conn, role).disputes))", "⑧"),
    "wake-silent": (READER, "        if count:\n            print(f\"   ⚠️ строк памяти", "        if False:\n            print(f\"   ⚠️ строк памяти", "⑧"),
    "wake-always-speaks": (READER, "        if count:\n            print(f\"   ⚠️ строк памяти", "        if True:\n            print(f\"   ⚠️ строк памяти", "⑧"),
    "wake-hides-failure": (READER, "        print(f\"   ⚠️ память с базой НЕ СВЕРЕНА", "        str(f\"   ⚠️ память с базой НЕ СВЕРЕНА", "⑧"),
    "wake-only-by-section": (READER, "\n    print_disputes(db, role)\n", "\n    if \"--section\" in sys.argv: print_disputes(db, role)\n", "⑧"),
    "wake-without-state-silent": (READER, "                print_archive(args.db, role)\n", "", "⑧"),
    "wake-falls-with-check": (READER, "    except (Exception, SystemExit) as e:", "    except Exception as e:", "⑧"),
    "card-words-at-right": (CHECK, "(?:{_RIGHT_LIVE})(?![а-яё])", "(?:{_RIGHT_LIVE}|{_CARD_LIVE})(?![а-яё])", "③"),
    "neighbours-only-here": (CHECK, "mezo_memory.tool_path(file)", "Path(__file__).with_name(file)", "⑨"),
}

CASE_NAMES = {
    "①": "адреса каждого вида: карточка, право, правило, записка, событие — и каждый ответ базы; номер, которого в базе нет, назван "
         "отдельно и спором не считается, даже если строка его ждёт",
    "②": "спор назван целиком: раздел и номер строки, вся строка, что говорит база и с какого часа; закрытие — по событию, а не "
         "по последней правке карточки",
    "③": "закрытая карточка в рассказе о сделанном, в прошедшем времени, в чужом отрезке строки и далеко от слова о живом — не "
         "находка; «жду» рядом с отозванным правом — тоже: у права слова свои",
    "④": "«не смогла проверить» — не «такого нет»: таблицы нет, номер другого контура",
    "⑤": "строка с пометкой о снятии не судится и сосчитана",
    "⑥": "адрес в кавычках, дата «право 08.08», пункт списка задач чата — не адреса",
    "⑦": "коды: спор 1, нет спора 0, мягкий режим 0 с одной строкой «⚠️» и командой; ролей две — у каждой свои числа",
    "⑧": "пробуждение: число спорных строк и команда — у раздела, у всей памяти и у роли без раздела state; споров нет — строки нет, "
         "сверка сломана или вышла сама — сказано",
    "⑨": "контур со вторым каталогом: проверка среди скриптов, её соседи — в vnext-tools; ответ тот же",
}


def seat(run, tag: str, *lines) -> tuple:
    where, db = w.seat(run, tag, "## Дела\n\n" + "\n".join(lines) + "\n")
    w.write_all(db, SEED)
    return where, db


def check(run, where, db, *args, kind: str = "real", role: str | None = OWNER):
    """role=None — память всех ролей."""
    return kit.run_py(run.scripts(kind) / CHECK, ["--db", db, *(["--role", role] if role else []), *args], env=run.env(where), cwd=where)


def disputes(r) -> list:
    """[(место, что сказала база, строка)] — споры из вывода."""
    return re.findall(r"   спор · \[([^]]+)\] (.+)\n      (.+)\n", r.out)


def totals(r) -> dict:
    return {name: int(n) for name, n in re.findall(
        r"(живой|закрыт|отозвано или истрачено|снято|такого нет|не смогла проверить) (\d+)", r.out.partition("\n")[0])}


# ═══ СЛУЧАИ ═════════════════════════════════════════════════════════════════════════════════════════════════
def case_kinds(run) -> tuple:
    alive = ["жду карточку #901", "право #901 действует", f"правило `{LIVE_RULE}` действует", "записка #901 прочитана"]
    ended = ["жду карточку #902", "карточка #903 в работе", "карточки #901 и #904 открыты", "право #902 действует",
             "по праву #903 — разрешено", f"правило `{OLD_RULE}` действует", "карточка #903 открыта", "Жду карточку #902"]
    absent = ["карточка #999", "право #999", f"правило `{NO_RULE}`", "записка #999", "событие #999", NOT_HERE]
    where, db = seat(run, "kinds", *alive, *ended, *absent)
    r = check(run, where, db)
    said = {line: what for _place, what, line in disputes(r)}
    return w.told([
        (f"код {r.code}", r.code == 1),
        (f"ответы: {totals(r)}", totals(r) == {"живой": 5, "закрыт": 5, "отозвано или истрачено": 2, "снято": 1, "такого нет": 6,
                                               "не смогла проверить": 0}),
        ("в первой строке — споры и все адреса", r.out.startswith(f"🔴 {OWNER}: строк, с которыми спорит база: 8 · адресов 19: ")),
        ("спорят восемь строк, ожидание номера, которого нет, — не спор", sorted(said) == sorted(ended)),
        ("права: отозвано и истрачено", "отозвано " in said.get(ended[3], "") and "истрачено " in said.get(ended[4], "")),
        ("в перечне назван только закрытый номер", "#904" in said.get(ended[2], "") and "#901" not in said.get(ended[2], "")),
        ("«такого нет» — строками", [line for _place, line in re.findall(r"   такого нет · \[([^]]+)\] .+\n      (.+)\n", r.out)] == absent),
    ], r)


def case_whole_line(run) -> tuple:
    long = WAITS + " " + "и так далее " * 30 + "конец"
    where, db = seat(run, "whole", "первая строка", long, "право #902 действует", "карточка #904 в работе")
    r = check(run, where, db)
    found = disputes(r)
    return w.told([
        (f"споров {len(found)}", len(found) == 3 and found[0][0] == f"{SECTION}:4"),
        ("строка целиком", found and found[0][2] == long),
        (f"карточка: {found[0][1] if found else None}", found and found[0][1] == f"карточка #902 — закрыта (done) {CLOSED_AT} UTC, "
                                                                                 "а строка говорит «жду»"),
        ("право — с часа отзыва", len(found) > 1 and f"отозвано {ENDED_AT} UTC" in found[1][1]),
        ("события закрытия нет — час последней правки", len(found) > 2 and "2026-02-02 00:00:00" in found[2][1]),
        ("сказано, что делать", "Исправь строку" in r.out)], r)


def case_story(run) -> tuple:
    where, db = seat(
        run, "story", "карточка #902 закрыта, правка влита", "ждала карточку #902 две недели, карточка #902 закрыта",
        "жду ответа по карточке #902 — сделано 10.01", "была открыта карточка #902, теперь приёмка",
        "карточка #902 влита. Осталось прибрать стенд", "· карточка #902 ⛔ жду слова владельца о стенде",
        "право #902 отозвано, прежде было стоячее", "жду бумаг из архива, право #902 лежит там же",
        "жду письма со склада о замках и полках, которые привезут на той неделе вместе с новой лестницей, а карточка #902 тут для справки")
    r = check(run, where, db)
    return w.told([(f"код {r.code}, споров {disputes(r)}", r.code == 0 and not disputes(r)),
                   (f"ответы: {totals(r)}", totals(r).get("закрыт") == 8 and totals(r).get("отозвано или истрачено") == 2)], r)


def case_unknown(run) -> tuple:
    lines = ["жду карточку #902", "право #902 действует", "записка #901", f"правило `{OLD_RULE}` действует"]
    where, db = seat(run, "unknown", *lines, "жду delta, карточка #902", "карточка #902 соседнего контура открыта")
    first = check(run, where, db)
    w.write_all(db, [[f"DROP TABLE {t}", []] for t in ("role_rights", "cross_links")])
    r = check(run, where, db)
    return w.told([
        (f"номера соседей: {totals(first)}", totals(first) == {"живой": 1, "закрыт": 1, "отозвано или истрачено": 1, "снято": 1,
                                                               "такого нет": 0, "не смогла проверить": 2}
         and "рядом назван контур delta" in first.out),
        (f"таблицы прав нет: {totals(r)}", totals(r).get("такого нет") == 0 and "не смогла проверить 1: таблицы в этой базе нет" in r.out),
        ("остальное сверено", [what.split(" — ")[0] for _p, what, _l in disputes(r)][:1] == ["карточка #902"]),
    ], first, r)


def case_removed(run) -> tuple:
    where, db = seat(run, "removed", "⚰️ жду карточку #902", "~~право #902 действует~~", "жду карточку #901")
    r = check(run, where, db)
    return w.told([(f"код {r.code}, ответы {totals(r)}", r.code == 0 and totals(r).get("живой") == 1 and totals(r).get("закрыт") == 0),
                   ("пропущенные названы числом", "с пометкой о снятии пропущено 2" in r.out)], r)


def case_not_addresses(run) -> tuple:
    where, db = seat(run, "quoted", "писала «жду карточку #902» — это прежний текст", "право 902 действует с 08.08",
                     "задача #902 в работе", "карточка #902 — «ждёт приёмки» было её названием", "жду `карточка #902`")
    r = check(run, where, db)
    return w.told([(f"код {r.code}, ответы {totals(r)}", r.code == 0 and sum(totals(r).values()) == 1)], r)


def case_codes(run) -> tuple:
    where, db = seat(run, "codes", WAITS, "жду карточку #903", NOT_HERE)
    other = w.do(run, db, "save", role=OTHER, body="## Дела\n\nкарточка #904 в работе\nжду карточку #901\n")
    each, each_soft = check(run, where, db, role=None), check(run, where, db, "--soft", role=None)
    hard, soft, nobody = check(run, where, db), check(run, where, db, "--soft"), check(run, where, db, role="NOBODY")
    warned = [line for line in soft.out.splitlines() if line.startswith("⚠️")]
    command = re.search(r": 2 — python (.+)", warned[0]) if warned else None
    again = kit.run_py(Path(shlex.split(command[1])[0]), shlex.split(command[1])[1:], env=run.env(where), cwd=where) if command else soft
    w.write_all(db, [["UPDATE backlog SET status='open'", []]])
    clean = check(run, where, db)
    return w.told([(f"коды {hard.code}, {soft.code}, {nobody.code}, {clean.code}", (hard.code, soft.code, nobody.code, clean.code) == (1, 0, 0, 0)),
                   (f"мягкий режим: строк «⚠️» {len(warned)}", len(warned) == 1),
                   ("его команда показывает те же споры", disputes(again) == disputes(hard) and len(disputes(hard)) == 2),
                   ("роли нет — судить нечем", "памяти роли NOBODY нет" in nobody.out),
                   (f"ролей две: коды {other.code}, {each.code}, {each_soft.code}, числа у каждой свои", (other.code, each.code, each_soft.code) == (0, 1, 0)
                    and re.findall(r"^\S+ (\w+): строк, с которыми спорит база: (\d+) · адресов (\d+)", each.out, re.M)
                    == [(OWNER, "2", "3"), (OTHER, "1", "2")] and "ИТОГ: ролей 2 · строк, с которыми спорит база: 3\n" in each.out),
                   ("ролей две: в мягком режиме по строке на каждую", re.findall(r"^⚠️ (\w+): .+: (\d+) — python ", each_soft.out, re.M)
                    == [(OWNER, "2"), (OTHER, "1")])], hard, soft, again, each, each_soft)


def case_wake(run) -> tuple:
    where, db = seat(run, "wake", WAITS, "жду карточку #903", NOT_HERE, "карточка #904 в работе")

    def wake(*args, role: str = OWNER) -> str:
        r = kit.run_py(run.scripts("real") / READER, ["--db", db, "--role", role, *args], env=run.env(where), cwd=where)
        return r.out.partition("## §4⅝")[2].partition("\n" + "─" * 79)[0]

    def wake_with(text: str) -> str:
        """Пробуждение, когда вместо сверки лежит программа text."""
        tool = run.scripts("real") / CHECK
        whole = tool.read_bytes()
        tool.write_text(text, encoding="utf-8")
        try:
            return wake("--section", SECTION)
        finally:
            tool.write_bytes(whole)

    said = "⚠️ строк памяти, с которыми спорит база: {} — прочитай до работы: python "
    first, whole = wake("--section", SECTION), wake()
    other = w.do(run, db, "save", role=OTHER, section="plan", body="## План\n\nжду карточку #902\n")
    no_state = wake(role=OTHER)
    command = re.search(said.format(3) + "(.+)", first)
    r = kit.run_py(Path(shlex.split(command[1])[0]), shlex.split(command[1])[1:], env=run.env(where), cwd=where) if command else None
    w.write_all(db, [["DROP TABLE phoenix_archive", []]])
    poor = wake("--section", SECTION)
    w.write_all(db, [["UPDATE backlog SET status='open'", []]])
    clean = wake("--section", SECTION)
    broken, gone = wake_with("raise ValueError('сломана')\n"), wake_with("raise SystemExit('служба замолчала')\n")
    return w.told([("число и команда", bool(command)), ("команда показывает строки", r is not None and len(disputes(r)) == 3),
                   ("вся память, без --section, — та же строка", said.format(3) in whole),
                   (f"у роли нет раздела state (код {other.code}) — строка есть", other.code == 0 and said.format(1) in no_state),
                   ("архива нет — строка та же", "спорит база: 3" in poor), (f"споров нет: {clean.strip()[-80:]!r}", "спорит" not in clean),
                   ("сверка сломана — сказано", "НЕ СВЕРЕНА (ValueError: сломана)" in broken and "НЕ «споров нет»" in broken),
                   ("сверка вышла сама — тоже", "НЕ СВЕРЕНА (SystemExit: служба замолчала)" in gone)])


def case_two_folders(run) -> tuple:
    where, db = seat(run, "folders", WAITS)
    here = check(run, where, db)
    apart = where / "contour" / ".mezosync" / "scripts"
    shutil.copytree(run.scripts("real"), apart)
    mezo_wall.write_origin(apart, run.exe)
    second = where / "contour" / "vnext-tools"
    second.mkdir()
    for name in (REFS, "guard-memory-section-refs.py"):
        shutil.move(apart / name, second / name)
    r = kit.run_py(apart / CHECK, ["--db", db, "--role", OWNER], env=run.env(where), cwd=where)
    return w.told([(f"коды {here.code} и {r.code}", (here.code, r.code) == (1, 1)),
                   ("споры те же", len(disputes(here)) == 1 and disputes(r) == disputes(here))], r)


CASES = dict(zip(CASE_NAMES, (case_kinds, case_whole_line, case_story, case_unknown, case_removed, case_not_addresses, case_codes,
                              case_wake, case_two_folders), strict=True))


# ═══ ПРОГОН И СУД ═══════════════════════════════════════════════════════════════════════════════════════════
def judge(run, case: str) -> tuple:
    try:
        return CASES[case](run)
    except Exception as e:  # noqa: BLE001 — сбой самого случая — его провал, а не трасса
        return False, f"сбой случая: {e.__class__.__name__}: {str(e)[:300]}"


def broken_text(name: str) -> str:
    """Программа с поломкой; образец обязан встретиться ровно один раз — иначе ломать нечего."""
    file, sample, replacement, _case = BREAKS[name]
    source = HERE / file if (HERE / file).exists() else kit.SCRIPTS / file
    text = source.read_bytes().decode("utf-8").replace("\r\n", "\n")
    if text.count(sample) != 1:
        raise kit.Refused(f"поломку «{name}» вложить некуда: образец встретился в {file} {text.count(sample)} раз — {sample.strip()[:90]!r}")
    return text.replace(sample, replacement)


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка: память роли сверяется с базой")
    ap.add_argument("--break", dest="break_name", choices=list(BREAKS), help="только одна нарочная поломка")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else list(BREAKS)
    print(f"⚖️ испытуется: {CHECK} и {READER}")
    try:
        exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
        texts = {name: broken_text(name) for name in names}
        stand = kit.Stand(mezo_stand.new("bite-memory-facts-"), exe, "")
        stand.build_bases()
        mezo_stand.seed_roles(stand.full_db, [OWNER, OTHER, w.THIRD])
    except (kit.Refused, mezo_wall.WallError) as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kit.plain(str(e))[:400]}. Это не «провал» и не «принята».")

    clean, failed = w.Run(stand, "clean", {}, exe), []
    for case in CASES:
        ok, detail = judge(clean, case)
        print(f"{'✅' if ok else '🔴'} {case} {CASE_NAMES[case]}\n   {kit.plain(detail)}")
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
              f"\n   {kit.plain(detail)[:220]}")
    good = not failed and caught == len(names)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено {len(CASES) - len(failed)} из {len(CASES)}"
          + (f", провалено {' '.join(failed)}" if failed else "") + f" · нарочных поломок поймано {caught} из {len(names)}")
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    sys.exit(main())
