#!/usr/bin/env python
# SURFACES: memory
# -*- coding: utf-8 -*-
"""guard-memory-facts.py — строки памяти роли, с которыми спорит база.

Память роли копит слова о карточках и правах, а карточки закрывают, права отзывают, правила снимают — и новый чат роли
верит строке «жду карточку», хотя карточка давно закрыта. Проверка берёт из разделов памяти адреса — карточку, право,
записку, событие (слово-тип вплотную к «#номеру», разбор — check-dangling-refs.py) и ключ правила — и спрашивает о каждом
базу. Ответ один из шести:
    живой · закрыт (карточка) · отозвано или истрачено (право) · снято (правило) · такого нет · не смогла проверить
«Не смогла проверить» — это не «такого нет»: таблицы в этой базе нет либо рядом названо имя другого контура, чьи номера
здесь не известны.

НАХОДКА — ТОЛЬКО СПОР: строка говорит о живом («жду», «открыта», «в работе», «действует», «стоячее»…), а база — о конченом.
Закрытая карточка в рассказе о сделанном — не находка. Судится отрезок строки вокруг адреса: слово о живом — в том же
отрезке, не дальше NEAR знаков и после него нет слова о завершении. Строки с пометкой о снятии и слова в «кавычках» не судятся.
Чего проверка не видит: слово о живом в соседней строке; право и правило, названные без слова о том, что они действуют.

Базу только читает — через службу контура; службы нет — «не проверено», код 69.

    python guard-memory-facts.py                  # все роли, каждая спорная строка целиком
    python guard-memory-facts.py --role CORE      # одна роль
    python guard-memory-facts.py --soft           # общий прогон: код 0, на роль одна строка «⚠️»
Код: 0 — споров нет; 1 — есть; 2 — память не прочитана.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_memory  # noqa: E402
import mezo_paths  # noqa: E402
import mezo_read   # noqa: E402


def _neighbour(file):
    """Соседняя проверка. У контура со вторым каталогом она лежит там, а эта — среди скриптов."""
    spec = importlib.util.spec_from_file_location(file[:-3].replace("-", "_"), mezo_memory.tool_path(file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


REFS = _neighbour("check-dangling-refs.py")            # слово-тип и номер
TOMBS = _neighbour("guard-memory-section-refs.py")     # пометка о снятии

ALIVE, CLOSED, ENDED, REVOKED, ABSENT, UNKNOWN = ANSWERS = (
    "живой", "закрыт", "отозвано или истрачено", "снято", "такого нет", "не смогла проверить")

# вид адреса: чем начато слово-тип и как вид назвать. «Задача #N» сюда не входит: так зовут и пункт списка задач чата
KINDS = (("card", re.compile("карточ|бэклог|backlog"), "карточка"), ("right", re.compile("прав"), "право"),
         ("note", re.compile("записк|записок"), "записка"), ("event", re.compile("событи"), "событие"))
RULE_KEY = re.compile(r"(?<![\w./-])[a-z][a-z0-9]*(?:-[a-z0-9]+)+(?![\w/-]|\.\w)")
NAMED_AS_RULE = re.compile(r"(?<![а-яё])правил(?:о|а|у|ом|е)\s+(?:свода\s+)?[«`]*$", re.I)

NEAR = 70                   # знаков от адреса до слова о живом
ELSEWHERE_NEAR = 25         # знаков от адреса до имени другого контура
_CARD_LIVE = r"жд(?:у|ёт|ет|ут|ём|ем)|открыт(?:а|ы|ая|ые|ой|ых)|не закрыт\w*|не начат\w*|в работе|осталось"
_RIGHT_LIVE = r"действует|действуют|разрешен\w*|разрешён\w*|стояч\w*|в силе"
LIVE = {"card": re.compile(rf"(?<![а-яё])(?:{_CARD_LIVE})(?![а-яё])", re.I),
        "right": re.compile(rf"(?<![а-яё])(?:{_RIGHT_LIVE})(?![а-яё])", re.I)}
LIVE["rule"] = LIVE["right"]
# «была открыта», «простояла открытой» — рассказ о прошлом
PAST = re.compile(r"(?:был[аио]?|стоял[аио]?|простоял[аио]?|висел[аио]?|оставал\w*|не)\s*$", re.I)
FINISHED = re.compile(r"(?<![а-яё])(?<!не )(?:закрыт|закрыл|сдела[нл]|принят|влит|исполнен|отозван|снят|снял|снима|перекрыт|истек|истёк"
                      r"|истрач|завершен|завершён)|✅|\b(?:done|failed|dropped)\b", re.I)
# граница отрезка: конец предложения, « · » (но не перечень номеров) и знак, которым роли начинают новую мысль
CUT = re.compile(r"(?<![\s.])[.;!?](?=\s|$)|(?<!\d) [·|] (?![#\d])|[⚡🩸📌⛔✅📝🔴🟡]")


def _blank(match):
    return " " * len(match.group(0))


def dispute(kind, line, start, end):
    """Слово о живом, с которым спорит база, — или None. start и end — где в строке стоит адрес."""
    if kind not in LIVE:
        return None
    text = REFS.QUOTED.sub(_blank, line)
    left, right = 0, len(line)
    for cut in CUT.finditer(text):
        if cut.end() <= start:
            left = cut.end()
        elif cut.start() >= end:
            right = cut.start()
            break
    live = [m for m in LIVE[kind].finditer(text, left, right)
            if max(m.start() - end, start - m.end()) <= NEAR and not PAST.search(text, left, m.start())]
    if not live or any(m.start() > live[-1].start() for m in FINISHED.finditer(text, left, right)):
        return None
    return live[-1].group(0)


class Base:
    """Что база знает об адресах. Таблицы нет — None: о таких адресах судить нечем."""

    def __init__(self, conn, wanted):
        ask = lambda sql, kind: self._rows(conn, sql, (json.dumps(sorted(wanted[kind])),))   # noqa: E731
        among = "(SELECT value FROM json_each(?))"
        self.cards = ask(f"SELECT id, status, updated_at FROM backlog WHERE id IN {among}", "card")
        closed = ask(f"SELECT backlog_id, max(at) FROM backlog_events WHERE to_status IN ('done', 'dropped', 'failed') "
                     f"AND backlog_id IN {among} GROUP BY backlog_id", "card") or {}
        self.closed_at = {number: at for number, (at,) in closed.items()}
        self.rights = ask(f"SELECT id, revoked_at, spent_at FROM role_rights WHERE id IN {among}", "right")
        # messages_all — записки вместе с архивными; в базе, где этого вида нет, — одна лента
        self.notes = (ask(f"SELECT id FROM messages_all WHERE id IN {among}", "note")
                      or ask(f"SELECT id FROM messages WHERE id IN {among}", "note"))
        self.events = ask(f"SELECT id FROM improve_events WHERE id IN {among}", "event")
        self.rules = self._rows(conn, "SELECT rule_key, status, revoked_at FROM rules")
        own = self._rows(conn, "SELECT value FROM meta WHERE key = 'group_name'") or {}
        links = [self._rows(conn, f"SELECT {column} FROM cross_links") or {} for column in ("source_group", "target_group")]
        names = {str(n) for n in {*links[0], *links[1]} - set(own) if n}
        others = "|".join([*map(re.escape, sorted(names)), r"соседн\w+ контур\w*"])
        self.elsewhere = re.compile(rf"(?<!\w)(?:{others})(?!\w)", re.I)

    @staticmethod
    def _rows(conn, sql, values=()):
        try:
            return {row[0]: tuple(row[1:]) for row in conn.execute(sql, values)}
        except sqlite3.OperationalError:              # таблицы нет: у контура этот шаг схемы не сведён
            return None

    def answer(self, kind, key, line, start, end):
        """→ (один из ANSWERS, с каких пор и что именно говорит база)."""
        if kind != "rule":
            before = line[max(0, start - ELSEWHERE_NEAR):start].rpartition("#")[2]
            after = line[end:end + ELSEWHERE_NEAR].partition("#")[0]
            other = self.elsewhere.search(before) or self.elsewhere.search(after)
            if other:
                return UNKNOWN, f"рядом назван контур {other.group(0)}: его номеров в этой базе нет"
        table = {"card": self.cards, "right": self.rights, "note": self.notes, "event": self.events, "rule": self.rules}[kind]
        if table is None:
            return UNKNOWN, "таблицы в этой базе нет"
        if key not in table:
            return ABSENT, "в базе такого нет"
        if kind == "card" and table[key][0] in ("done", "dropped", "failed"):
            return CLOSED, f"закрыта ({table[key][0]}) {self.closed_at.get(key) or table[key][1]} UTC"
        if kind == "right" and any(table[key]):
            revoked, spent = table[key]
            return ENDED, f"{'отозвано' if revoked else 'истрачено'} {revoked or spent} UTC"
        if kind == "rule" and table[key][0] != "active":
            return REVOKED, f"снято {str(table[key][1] or '').removesuffix(' UTC')} UTC"
        return ALIVE, ""


def addresses(line, rule_keys):
    """[(вид, как назвать, номер или ключ, начало, конец)] — адреса строки. Номер — только с «#»: «право 08.08» — это дата."""
    quoted = [m.span() for m in REFS.QUOTED.finditer(line)]
    found = []
    for word, number, start, at in REFS.addresses(line):
        kind = next(((k, name) for k, begins, name in KINDS if begins.match(word)), None)
        end = at + 1 + len(str(number))
        if kind and line[at] == "#" and not line[end:end + 1].isdigit() and not any(a < at < b for a, b in quoted):
            found.append((kind[0], f"{kind[1]} #{number}", number, min(start, at), end))
    for m in RULE_KEY.finditer(line):
        if m.group(0) in rule_keys or NAMED_AS_RULE.search(line, 0, m.start()):
            found.append(("rule", f"правило {m.group(0)}", m.group(0), m.start(), m.end()))
    return found


class Look:
    """Итог по памяти одной роли: answers — сколько адресов получили какой ответ; disputes и absent — [(раздел, номер
    строки, строка, [что говорит база])]; reasons — почему не смогла проверить; tombs — строк с пометкой о снятии."""

    def __init__(self, conn, role):
        sections = [(row[1], row[5]) for row in conn.named("memory-sections", role=role, texts=True)]
        self.sections, self.answers, self.reasons = len(sections), Counter(), Counter()
        self.disputes, self.absent, self.tombs = [], [], 0
        rules = Base._rows(conn, "SELECT rule_key FROM rules") or {}
        lines, wanted = [], {kind: set() for kind, *_ in KINDS}
        for section, body in sections:
            for number, line in enumerate((body or "").split("\n"), 1):
                named = addresses(line, rules)
                if named and TOMBS._is_tomb(line):
                    self.tombs += 1
                elif named:
                    lines.append((section, number, line, named))
                    for kind, _, key, *_ in named:
                        if kind in wanted:
                            wanted[kind].add(key)
        base = Base(conn, wanted)
        for section, number, line, named in lines:
            disputed, absent = [], []
            for kind, name, key, start, end in named:
                answer, detail = base.answer(kind, key, line, start, end)
                self.answers[answer] += 1
                if answer == UNKNOWN:
                    self.reasons[detail] += 1
                elif answer == ABSENT:
                    absent.append(f"{name}: {detail}")
                elif answer != ALIVE:
                    word = dispute(kind, line, start, end)
                    if word:
                        disputed.append(f"{name} — {detail}, а строка говорит «{word}»")
            if disputed:
                self.disputes.append((section, number, line, list(dict.fromkeys(disputed))))
            if absent:
                self.absent.append((section, number, line, list(dict.fromkeys(absent))))


def command(role, db):
    """Команда, которая покажет спорные строки: --db — только когда база не живая."""
    tail = "" if db is None or Path(db).resolve() == Path(mezo_paths.live_db()).resolve() else f" --db {Path(db).as_posix()}"
    return f"python {Path(__file__).resolve().as_posix()} --role {role}{tail}"


def show(role, look, *, soft, quiet, db):
    count = len(look.disputes)
    totals = " · ".join(f"{name} {look.answers[name]}" for name in ANSWERS)
    if soft:
        print(f"⚠️ {role}: строк памяти, с которыми спорит база: {count} — {command(role, db)}" if count
              else f"✅ {role}: споров с базой нет")
        return
    print(f"{'🔴' if count else '✅'} {role}: строк, с которыми спорит база: {count} · адресов {sum(look.answers.values())}: "
          f"{totals} · строк с пометкой о снятии пропущено {look.tombs}")
    for reason, times in look.reasons.most_common():
        print(f"   не смогла проверить {times}: {reason}")
    if quiet:
        return
    for title, found in (("спор", look.disputes), ("такого нет", look.absent)):
        for section, number, line, said in found:
            print(f"   {title} · [{section}:{number}] {'; '.join(said)}")
            print(f"      {line.strip()}")
    if count:
        print("   👉 Исправь строку: назови исход и дату либо убери её при следующем сохранении раздела.")


def main() -> int:
    ap = argparse.ArgumentParser(description="строки памяти роли, с которыми спорит база")
    ap.add_argument("--db", default=None)
    ap.add_argument("--role", default=None, help="одна роль; без флага — все")
    ap.add_argument("--quiet", action="store_true", help="только числа")
    ap.add_argument("--soft", action="store_true", help="код 0 всегда; роль со спорными строками — одной строкой «⚠️»")
    a = ap.parse_args()
    db = Path(a.db) if a.db else mezo_paths.live_db()
    try:
        conn = mezo_read.connect(db, __file__, check=True)
        roles = sorted({row[0] for row in conn.named("memory-sections", role=a.role and a.role.upper(), texts=False)})
    except sqlite3.Error as e:
        print(f"⛔ память не прочитана ({e}) — НЕ ПРОВЕРЕНО, это не «споров нет»")
        return 2
    if not roles:
        print(f"⚪ {f'памяти роли {a.role} нет' if a.role else 'памяти ролей в этой базе нет'} — судить нечем")
        return 0
    disputes = 0
    for role in roles:
        look = Look(conn, role)
        disputes += len(look.disputes)
        show(role, look, soft=a.soft, quiet=a.quiet, db=a.db)
    conn.close()
    print(f"\nИТОГ: ролей {len(roles)} · строк, с которыми спорит база: {disputes}"
          + (" · мягкий режим: общий прогон не проваливается" if a.soft else ""))
    return 1 if disputes and not a.soft else 0


if __name__ == "__main__":
    sys.exit(main())
