# -*- coding: utf-8 -*-
"""clean-words — ЗАМЕНА ВНУТРЕННИХ СЛОВ В ТЕКСТАХ БАЗЫ КОНТУРА: счёт, вопрос владельцу, план, запись, возврат.

ЗАЧЕМ. Роли годами писали в записках и карточках прозвищами; новый человек таких записей не понимает. Словарь —
scripts/plain_words.py и файл <каталог базы>/local/plain-words.json со словами самого контура.

ДВА ОТВЕТА ВЛАДЕЛЬЦА. Первый — на счёт и цену: разрешает потратить платную модель. Второй — на готовый план с парами
«было → стало»: разрешает запись. Без второго в текстах базы не меняется ничего.
    check [--summary]            счёт без модели; ничего не стоит
    question [--second]          готовый вопрос владельцу: первый — на счёт и цену, второй — на готовый план
    answer --yes|--no --word "…" --at "ГГГГ-ММ-ДД ЧЧ:ММ UTC" --role РОЛЬ
    plan [--after]               копия базы, замены моделью, проверка другим её вызовом, пары — в файлы;
                                 --after — второй проход после записи: добрать то, что первый план не записал
    apply --word "…" --at "…" --role РОЛЬ [--go]     без --go — пробный прогон
    undo [--go]                  прежний текст по журналу последней записи, вместе с проходом, который она продолжала

ЧТО ПИШЕТ. Только записки (с архивом и ранней историей), карточки и их события — перечень WRITE, другого пути к текстам
базы в программе нет. Правила и память ролей она лишь предлагает файлами: правила вносит координатор через set-rule.py,
память — каждая роль свою через save-phoenix.py.

КАК ЗАЩИЩЕНЫ ДАННЫЕ. План считается по копии, запись находит места в базе заново — по слову с соседями. Строка пишется,
только если её текст не изменился с момента чтения. Замена не задевает того, что закрыто для замены (кавычки, чужие
слова, код), — сверка стоит и при составлении плана, и перед записью. Журнал ложится на диск раньше правки. На каждую
строку и на слово владельца — запись в audit_log. Перед записью снимается копия базы:
<каталог базы>/backups/words-clean-<час>/mezosync.db, рядом с ней — plan.json и обе программы.

ФАЙЛЫ — <каталог базы>/local/words-clean/: ответы модели (общие для всех планов с тем же словарём, поэтому прерванный
план продолжается без повторной платы) и каталог каждого плана: plan.json, pairs.md, suggest-*.md, журналы, записка.
СОСТОЯНИЕ — строка words_clean таблицы meta.

ПОДМЕНА МОДЕЛИ (для приёмки): переменная MEZO_WORDS_MODEL_FILE — файл JSON
    {"замена": [["кусок строки", {"from": "…", "to": "…"}], …], "проверка": [["", {"ok": true}]], "согласование": […]}
на каждую строку запроса отвечает первая подходящая пара; ступени в файле нет — вызов считается неудачным.

КОДЫ ВЫХОДА: 0 — сделано; 1 — сделано не всё или делать нечего (названо что); 2 — не могу работать, причина словами.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import difflib
import hashlib
import json
import os
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_paths  # noqa: E402
import mezo_stand  # noqa: E402
import plain_words  # noqa: E402
import read_mark  # noqa: E402
from plain_words import flat  # noqa: E402

# ЕДИНСТВЕННЫЙ перечень того, что программа меняет. Правил и памяти ролей здесь нет намеренно.
WRITE = {"messages": ("body_md",), "messages_archive": ("body_md",), "messages_history": ("body_md",),
         "backlog": ("title", "body_md", "blocked_reason", "done_when"), "backlog_events": ("body_md",)}
SUGGEST = {"rules": ("body",), "phoenix": ("body",)}
MOVED = {"messages": "messages_archive", "messages_archive": "messages"}   # перенос записки сохраняет её номер
OWN_SUBJECT = ("plain-words", "owner-reply-format")   # в этих правилах сами слова — предмет текста
KINDS = (("записки", ("messages", "messages_archive", "messages_history")),
         ("карточки", ("backlog", "backlog_events")), ("правила", ("rules",)), ("память ролей", ("phoenix",)))
COLOURS = "«красное» и «зелёное» о проверках не считались: по одному слову их не отличить от обычного цвета"

STATE_KEY = "words_clean"
# Повтор вопроса после «не сейчас» и после чистки: мест прибавилось больше чем на четверть (цена растёт вместе с числом
# мест, меньший прирост решения не меняет) и не меньше чем на 50 (в малой базе четверть — это два-три слова).
GROWN_PART, GROWN_MIN = 0.25, 50

MODEL, WIN, CHUNK, PAR = "claude-sonnet-5-6", 15, 25, 2
MODEL_FILE_ENV = "MEZO_WORDS_MODEL_FILE"
# Оценка объёма в вопросе. Замер на 300 разных местах настоящей базы — 25 вызовов, 146 000 и 49 000 tokens, 141 с, но без
# согласования рода. Оно берёт 63 места из 272 замен, это до 4 вызовов сверху; они посчитаны по среднему вызову замера.
COST = dict(places=300, calls=29, inp=169_000, out=57_000, seconds=164)
# Цена — по факту чистки целой базы, а не по пробе: около $40 по цене API на 10 575 разных мест.
USD_PER_PLACE = 40 / 10_575


class Refused(Exception):
    """Работать нельзя; текст — причина и что делать. Код выхода 2."""


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def stamp() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d-%H%M%S")


def sha(data) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()[:12]


def spaced(n) -> str:
    return f"{n:,}".replace(",", " ")


def about(n) -> str:
    """Оценка словами: лишние знаки выдали бы её за точное число."""
    return f"{n / 1e6:.1f} млн".replace(".", ",") if n >= 1e6 else f"{n / 1e3:.0f} тыс."


def open_db(path, write=False) -> sqlite3.Connection:
    # «#» и «%» в пути без кодирования читались бы как части адреса, и открылась бы другая, пустая база
    target = str(path) if write else "file:" + quote(Path(path).as_posix(), safe="/:") + "?mode=ro"
    conn = sqlite3.connect(target, uri=not write, timeout=20)
    conn.isolation_level = None
    return conn


def copy_base(conn, path) -> None:
    target = sqlite3.connect(path)
    try:
        conn.backup(target)
    finally:
        target.close()


# ── СОСТОЯНИЕ ────────────────────────────────────────────────────────────────────────────────────────────────
def load_state(conn) -> dict:
    if not plain_words.columns(conn, "meta"):
        return {}
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (STATE_KEY,)).fetchone()
    try:
        state = json.loads(row[0]) if row else {}
    except ValueError as e:
        raise Refused(f"строка {STATE_KEY} таблицы meta не читается как JSON ({e})") from e
    return state if isinstance(state, dict) else {}


def save_state(db, state: dict) -> None:
    conn = open_db(db, write=True)
    try:
        conn.execute("INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                     (STATE_KEY, json.dumps(state, ensure_ascii=False)))
    finally:
        conn.close()


def waiting(state: dict, words, count: int):
    """Чего ждём: «question» — первого ответа, «plan» — счёта замен, «word» — второго ответа, None — ничего."""
    closed, answer = state.get("closed"), state.get("answer")
    if not count:
        return None
    if closed:
        grown = count - closed["places"]
        again = closed["dictionary"] != words.print or grown >= GROWN_MIN and grown > closed["places"] * GROWN_PART
        return "question" if again else None
    if not answer:
        return "question"
    return "word" if state.get("plan") else "plan"


def close(state: dict, how: str, at: str, words, count: int) -> None:
    """Дело решено; дальше вопрос повторится, только когда мест станет заметно больше или выйдет новый словарь."""
    state["closed"] = dict(how=how, at=at, dictionary=words.print, places=count)


def question_open(state: dict, words, count: int) -> bool:
    return bool(state.get("asker")) and waiting(state, words, count) is not None


def own_role(conn, arg):
    """Роль, от имени которой зовут: ключ, переменная MEZO_ROLE, номер чата в role_sessions; не узнана — None."""
    named = (arg or os.environ.get("MEZO_ROLE") or "").strip().upper()
    if named:
        return named
    chat = read_mark.chat_id()
    owners = read_mark.owners_of_chat(conn, chat) if chat else []
    return owners[0] if len(owners) == 1 else None


# ── СЧЁТ ─────────────────────────────────────────────────────────────────────────────────────────────────────
def pack_rule_keys(conn, db, source=None) -> set:
    """Ключи правил, которые несёт сам пакет: из его базы правил, а нет её под рукой — из опоры в meta контура."""
    if source is None:
        checkout = mezo_paths.local_path("template_checkout", __file__, mezo_dir=Path(db).parent)
        source = checkout.path if checkout.outcome == mezo_paths.LOCAL_DECLARED else None
    rules = Path(source) / "rules" / "pack-rules.db" if source else None
    if rules and rules.is_file():
        pack = open_db(rules)
        try:
            return {r[0] for r in pack.execute("SELECT rule_key FROM pack_rules WHERE removed_at IS NULL")}
        finally:
            pack.close()
    row = conn.execute("SELECT value FROM meta WHERE key = 'pack_rules_base'").fetchone() \
        if plain_words.columns(conn, "meta") else None
    return {key.split("/", 1)[-1] for key in json.loads(row[0])} if row else set()


class Count:
    """Места базы и то, что о них нужно знать дальше: имена правил и памяти, правила не нашей чистки."""

    def __init__(self, conn, db, words, source=None):
        self.words, self.untouched = words, collections.Counter()
        self.found = plain_words.scan(conn, words, {**WRITE, **SUGGEST}, OWN_SUBJECT, self.untouched)
        self.rules, self.memory, self.foreign = {}, {}, set()
        have = plain_words.columns(conn, "rules")
        if have:
            pack = pack_rule_keys(conn, db, source)
            status = "status" if "status" in have else "'active'"
            for rid, key, lock, state in conn.execute(f"SELECT rowid, rule_key, locked_by, {status} FROM rules"):
                self.rules[rid] = (key, lock)
                if key in pack or state != "active":       # правило пакета чистит пакет; снятое никто не читает
                    self.foreign.add(rid)
        if plain_words.columns(conn, "phoenix"):
            self.memory = {rid: (role, section) for rid, role, section in
                           conn.execute("SELECT rowid, role, section FROM phoenix")}
        self.per, self.by_word = collections.Counter(), collections.Counter()
        self.ours = self.distinct = 0
        for place in self.found.values():
            mine = [x for x in place["at"] if self.is_ours(x)]
            self.ours += len(mine)
            self.distinct += bool(mine)
            for x in place["at"]:
                self.per[x[0]] += 1
            self.by_word[place["w"]] += len(place["at"])
        self.total = sum(self.per.values())

    def is_ours(self, at) -> bool:
        return not (at[0] == "rules" and at[2] in self.foreign)

    def kinds(self) -> str:
        sums = [(name, sum(self.per[t] for t in tables)) for name, tables in KINDS]
        return " · ".join(f"{name} {n}" for name, n in sums if n)

    def beyond(self, tables) -> str:
        """Чего счёт не берёт вовсе: без этой строки «осталось 400» читалось бы как «всего осталось 400»."""
        sums = collections.Counter()
        for (table, why), n in self.untouched.items():
            if table in tables:
                sums[why] += n
        kinds = " · ".join(f"{why} {n}" for why, n in sums.most_common())
        return f"   Ещё {spaced(sum(sums.values()))} в это число не входят, программа их не меняет: {kinds}.\n" if sums else ""

    def often(self, limit=None) -> str:
        return " · ".join(f"«{self.words.words[w][0]}» {n}" for w, n in self.by_word.most_common(limit))

    def where(self, at) -> str:
        table, _column, rid = at[:3]
        if table == "rules":
            return f"правило {self.rules[rid][0]}"
        if table == "phoenix":
            return "память {} / {}".format(*self.memory[rid])
        return {"messages_history": "ранняя записка", "backlog": "карточка",
                "backlog_events": "событие карточки, строка"}.get(table, "записка") + f" {rid}"

    def examples(self, limit: int) -> list:
        """Примеры на самые частые слова: (где, слово с соседями, первая замена словаря)."""
        first = {}
        for place in self.found.values():
            mine = next((x for x in place["at"] if self.is_ours(x)), None)
            if mine:
                first.setdefault(place["w"], (mine, place))
        lines = []
        for w, _n in self.by_word.most_common():
            if w in first and len(lines) < limit:
                at, place = first[w]
                say = re.split(r"[;(]", self.words.words[w][2])[0].strip()
                lines.append((self.where(at), "… {}[[{}]]{} …".format(*cut(place, 6)), say))
        return lines


def command(a, tail: str) -> str:
    """Готовая команда этой программы — для той же базы, что и нынешний вызов."""
    name, _, rest = tail.partition(" ")
    return f"python {(HERE / 'clean-words.py').as_posix()} {name}" + (f' --db "{a.db}"' if a.db else "") \
        + (f" {rest}" if rest else "")


def next_step(a, state, words, count: Count, step, me=None) -> str:
    """me — роль, которая читает; не узнана — None."""
    asker = state.get("asker")
    if step and asker and me and me != asker:
        return f"   вопрос задаёт {asker}, самой не спрашивать"
    whose = f"   (вопрос задаёт {asker}; остальным самой не спрашивать)\n" if step and asker and not me else ""
    return whose + _step(a, state, words, count, step)


def _step(a, state, words, count: Count, step) -> str:
    if step == "question":
        return f"👉 спроси владельца окном: {command(a, 'question')} — текст вопроса готов"
    if step == "plan":
        return f"👉 владелец разрешил счёт замен {state['answer']['at']}: {command(a, 'plan')}"
    if step == "word":
        return (f"👉 план готов {state['plan']['at']}: задай владельцу второй вопрос — {command(a, 'question --second')}; "
                f"ответ «да» — " + command(a, 'apply --word "…" --at "ГГГГ-ММ-ДД ЧЧ:ММ UTC" --role РОЛЬ --go'))
    if not count.total:
        return "   спрашивать нечего: таких слов нет"
    if not count.ours:
        return "   спрашивать нечего: все места — в правилах пакета, их чистит пакет, и в снятых правилах"
    closed = state["closed"]
    if closed["how"] == RETURNED:
        return (f"   спрашивать нечего: {closed['how']} {closed['at']}. Чистить снова — по новому слову владельца: "
                + command(a, 'answer --yes --word "…" --at "ГГГГ-ММ-ДД ЧЧ:ММ UTC" --role РОЛЬ') + ", затем plan")
    return (f"   спрашивать нечего: {closed['how']} {closed['at']}; вопрос вернётся, когда мест станет больше чем на "
            f"четверть или выйдет новый словарь")


def cmd_check(a) -> int:
    words, conn = plain_words.load(a.base), open_db(a.base)
    count, state = Count(conn, a.base, words, a.source), load_state(conn)
    me = own_role(conn, a.role)
    if a.record:
        # пока вопрос открыт, спрашивающая не меняется: иначе один вопрос пришёл бы владельцу из каждого чата
        asker = state["asker"] if question_open(state, words, count.ours) else me or mezo_paths.find_coordinator(conn).name
        state.update(dictionary=words.print, places=count.ours, asker=asker)
        save_state(a.base, state)
    print(f"🔤 внутренние слова в базе: {count.total}" + (f" — {count.kinds()}" if count.total else ""))
    print(count.beyond({**WRITE, **SUGGEST}), end="")
    if count.total:
        print(f"   чаще всего: {count.often(4 if a.summary else None)}")
        if count.total > count.ours:
            print(f"   из них {count.total - count.ours} — в правилах пакета и снятых правилах: их владельцу не предлагаем")
        for where, piece, say in count.examples(1 if a.summary else 5):
            print(f"   пример, {where}: «{flat(piece)}» → {say}")
        print(f"   {COLOURS}")
    print(next_step(a, state, words, count, waiting(state, words, count.ours), me))
    return 0


def cmd_remind(a) -> int:
    """Одна строка для общего прогона проверок. Базу не считает: берёт записанное при последнем счёте."""
    conn = open_db(a.base)
    state = load_state(conn)
    if "places" not in state:      # первое обновление: его вела прежняя update-tools.py, она о счёте не знает
        # кто ставил обновление, в базе не записано — считает координатор; не назван и он — любая одна роль
        coordinator, me = mezo_paths.find_coordinator(conn).name, own_role(conn, a.role)
        if coordinator and me and me != coordinator:
            return 0
        who = f"посчитает {coordinator}" if coordinator else "посчитает одна роль"
        print(f"🔤 внутренние слова в базе ещё не считали — {who}, остальным не нужно; это бесплатно: "
              + command(a, f"check --record --role {coordinator or 'РОЛЬ'}"))
        return 0
    step = waiting(state, plain_words.load(a.base), state.get("places", 0))
    if step not in ("question", "word"):
        return 0
    asker, me = state.get("asker"), own_role(conn, a.role)
    head = f"🔤 внутренние слова в базе: {state['places']} мест, ждём ответа владельца — "
    if asker is None:
        print(head + "кто спрашивает, не записано: " + command(a, "check --record --role РОЛЬ"))
    elif me != asker:
        print(head + f"вопрос задаёт {asker}, самой не спрашивать")
    else:
        print(head + "спроси владельца: " + command(a, "question" if step == "question" else "question --second"))
    return 0


def cmd_question(a) -> int:
    words, conn = plain_words.load(a.base), open_db(a.base)
    count, state = Count(conn, a.base, words, a.source), load_state(conn)
    step, me = waiting(state, words, count.ours), own_role(conn, a.role)
    wanted, asker = "word" if a.second else "question", state.get("asker")
    if step != wanted:
        print(f"{'Второй' if a.second else 'Первый'} вопрос владельцу сейчас не нужен.\n"
              + next_step(a, state, words, count, step, me))
        return 0
    if asker and me and me != asker:
        print(f"вопрос задаёт {asker}, самой не спрашивать")
        return 0
    if asker and not me:
        print(f"Задаёт его роль {asker}; если ты не она — не спрашивай.")
    if a.second:
        return second_question(a, words, conn, count, state)
    part = count.distinct / COST["places"]
    calls, minutes = max(1, round(COST["calls"] * part)), max(1, round(COST["seconds"] * part / 60))
    examples = count.examples(3)
    where, piece, say = examples[0]
    print(f"""Вопрос владельцу — задай окном выбора, числа не меняй.

Заменить старые прозвища в записках и карточках контура обычными словами?

Что это. Роли годами писали прозвищами вместо обычных слов; новый человек таких записей не поймёт.
Где. База {Path(a.base).as_posix()}.
   Мест в записках и карточках, которые программа может изменить: {spaced(sum(count.per[t] for t in WRITE))}.
   Всего найдено {spaced(count.total)}: {count.kinds()}. Чаще всего: {count.often(4)}.""")
    for item in examples:
        print("   Пример, {}: «{}» → {}".format(item[0], flat(item[1]), item[2]))
    print(f"""   Правила и память ролей программа не меняет, а только предлагает замены файлом.
{count.beyond({**WRITE, **SUGGEST})}   {COLOURS}.
Почему решаете вы. Подбор замен тратит платную модель, а сама замена меняет старые записи контура задним числом.
Цена. Около {spaced(calls)} вызовов модели: {about(COST['inp'] * part)} tokens на вход и {about(COST['out'] * part)} на выход, \
примерно ${max(1, round(USD_PER_PLACE * count.distinct))} по цене API (на подписке это доля недельного предела) и {minutes} мин.
   Модели уходят куски записок и карточек вокруг найденных слов.
   Это оценка: деньги — по чистке целой другой базы, вызовы и tokens — по пробе на {COST['places']} местах; сколько вышло на
   деле, программа напечатает после счёта.

Ответ 1 — «Да, подберите замены».
   Плюс: старые записи поймёт и новый человек; записанное возвращается одной командой.
   Минус: цена выше; часть замен модель подберёт неудачно, поэтому в базу ничего не пишется, пока вы не увидите готовые пары
   «было → стало» и не ответите второй раз.
   Пример: {where}, «{flat(piece)}» — вместо отмеченного слова будет предложено: {say}.
Ответ 2 — «Не сейчас».
   Плюс: ничего не тратится и не меняется.
   Минус: прозвища остаются и продолжают путать читателя.
   Пример: {where} останется как есть. Вопрос вернётся, когда мест станет больше чем на четверть или выйдет новый словарь.

Для роли — записать ответ его словами:
   {command(a, 'answer --yes --word "…" --at "ГГГГ-ММ-ДД ЧЧ:ММ UTC" --role РОЛЬ')}
   {command(a, 'answer --no --word "…" --at "ГГГГ-ММ-ДД ЧЧ:ММ UTC" --role РОЛЬ')}""")
    return 0


def read_plan(a, plan: dict) -> dict:
    """Файл плана, на который отвечает владелец: изменённый после подсчёта не годится."""
    path = plans_dir(a.base) / plan["dir"] / "plan.json"
    try:
        raw = path.read_bytes()
    except OSError as e:
        raise Refused(f"файл плана не читается: {path.as_posix()} ({e.__class__.__name__})") from e
    if sha(raw) != plan["print"]:
        raise Refused("план изменён после подсчёта: владелец отвечал не на него. Посчитай план заново и покажи ему")
    return json.loads(raw)


def second_question(a, words, conn, count: Count, state: dict) -> int:
    """Вопрос на готовый план. Числа — пробного прогона по нынешней базе, а не плана: столько и запишется."""
    plan = state["plan"]
    raw = read_plan(a, plan)
    edits = raw["edits"]
    rows, missed, _before, shut = planned_rows(conn, words, edits)
    places = sum(len(r[5]) for r in rows)
    found = plain_words.scan(conn, words, WRITE)
    pairs = []
    keys = [k for k in edits if k in found]
    for k in random.Random(plan["print"]).sample(keys, len(keys)):     # случайные, но те же при повторном вызове;
        # их шесть и с шестью соседями: вопрос длиннее в окно выбора не помещается, остальное — в перечне пар
        place, was = found[k], edits[k][1]
        left, mid = flat(place["l"]), flat(place["m"])
        i = locate(left + mid + flat(place["r"]), len(left), len(left) + len(mid), was)
        if i >= 0 and len(pairs) < 6:
            pairs.append((count.where(place["at"][0]), around(place, [i, was, edits[k][2]], 6)))
    why = collections.Counter(reason.split(":")[0] for reason in raw["left"].values())
    print(f"""Вопрос владельцу — задай окном выбора весь текст вместе с парами, числа не меняй.

Записать подобранные замены в записки и карточки контура?

Что будет. Замен {spaced(places)} в {spaced(len(rows))} текстах. База {Path(a.base).as_posix()}.
   Отклонено и оставлено как есть, разных мест: {sum(why.values())}""" + "".join(f"\n   - {w}: {n}" for w, n in why.most_common()))
    if missed or shut:
        print(f"   Не выйдет при этой записи: куски соседних слов пересеклись или задели перевод строки — {missed}, "
              f"замена задела бы закрытый текст — {sum(shut.values())}.")
    print(f"""Как вернуть. Одна команда: {command(a, 'undo --go')} — прежний текст по журналу; правленое после записи
   она не трогает и называет. Перед записью снимается копия всей базы.
Полный перечень пар: {(plans_dir(a.base) / plan['dir'] / 'pairs.md').as_posix()}

Случайные пары ({len(pairs)}):""")
    for n, (where, pair) in enumerate(pairs, 1):
        print(f" {n}. {where}\n   {pair}")
    example = "пара 1" if pairs else "перечень пар"
    print(f"""
Ответ 1 — «Да, записывайте».
   Плюс: старые записи поймёт и новый человек; вернуть всё можно одной командой.
   Минус: замены выбирала модель, смысл отдельной записи мог исказиться; тексты меняются задним числом и мимо службы.
   Пример: {example} — вместо «было» в базе станет «стало».
Ответ 2 — «Не записывать».
   Плюс: тексты остаются как были.
   Минус: прозвища остаются, потраченное на подбор не возвращается.
   Пример: {example} — в базе останется «было».

Для роли — записать ответ его словами:
   {command(a, 'apply --word "…" --at "ГГГГ-ММ-ДД ЧЧ:ММ UTC" --role РОЛЬ --go')}
   {command(a, 'answer --no --word "…" --at "ГГГГ-ММ-ДД ЧЧ:ММ UTC" --role РОЛЬ')}""")
    return 0


# ── ОТВЕТЫ ВЛАДЕЛЬЦА ─────────────────────────────────────────────────────────────────────────────────────────
def owner_word(a) -> dict:
    """Слова владельца, их час и роль, которая их записывает; чего-то нет — отказ."""
    word, role = (a.word or "").strip(), (a.role or os.environ.get("MEZO_ROLE") or "").strip().upper()
    if not re.search(r"\w", word) or re.fullmatch(r"<.*>", word):
        raise Refused("нет слов владельца: дай его ответ дословно ключом --word \"…\"")
    try:
        at = datetime.datetime.strptime((a.at or "").strip(), "%Y-%m-%d %H:%M UTC").strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        raise Refused("нет часа ответа: дай его ключом --at \"ГГГГ-ММ-ДД ЧЧ:ММ UTC\"") from None
    if at > now():
        raise Refused(f"час ответа {at} ещё не наступил, сейчас {now()}: проверь --at")
    if not role:
        raise Refused("не названа роль, которая записывает ответ: --role РОЛЬ")
    return dict(word=word, at=at, role=role)


def cmd_answer(a) -> int:
    said = owner_word(a)
    words, conn = plain_words.load(a.base), open_db(a.base)
    count, state = Count(conn, a.base, words, a.source), load_state(conn)
    state.update(dictionary=words.print, places=count.ours, answer=dict(said, yes=a.yes))
    state["asker"] = state.get("asker") or said["role"]
    state.pop("plan", None)
    state.pop("closed", None)
    if not a.yes:
        close(state, "владелец ответил «нет»", said["at"], words, count.ours)
    save_state(a.base, state)
    print(f"✅ записан ответ владельца «{'да' if a.yes else 'нет'}» от {said['at']}, мест {count.ours}")
    print(next_step(a, state, words, count, waiting(state, words, count.ours)))
    return 0


# ── ВЫЗОВЫ МОДЕЛИ ────────────────────────────────────────────────────────────────────────────────────────────
# Запросы и ключи подобраны опытом на настоящей базе — менять их только вместе с новым замером качества.
def prompts(words) -> tuple:
    replace = f"""Ты правишь старые рабочие записи на русском языке: заменяешь внутренние прозвища обычными словами. Список (после «;» — другие значения того же слова):
{words.listing}
Каждая строка — кусок записи с номером; прозвище отмечено [[так]]. Знак ⏎ — перевод строки.
Реши по смыслу:
- прозвище в значении из списка — замени, поставив в нужный падеж и число, и поправь согласованные с ним соседние слова (прилагательные, причастия, глаголы, местоимения);
- слово в обычном смысле, часть имени, перечень самих прозвищ, дословные слова человека, точно приведённая выдача программы или код — оставь.
Больше ничего не меняй. Ответ — только строки JSON, по одной на номер:
{{"id": 7, "from": "новый прибор", "to": "новая проверка"}}   — from: точный кусок исходной строки вокруг прозвища, без скобок, как можно короче
{{"id": 8, "keep": "курсор базы данных"}}"""
    check = f"""Ты проверяешь замены внутренних прозвищ в старых рабочих записях на русском языке. Список прозвищ и замен (после «;» — другие значения того же слова):
{words.listing}
Для каждого номера даны два куска: БЫЛО и СТАЛО, изменённое место отмечено [[так]]. Знак ⏎ — перевод строки.
Замена плохая, если: слова не согласованы (падеж, род, число); выбрано не то значение или смысл стал другим; слово было в обычном смысле и менять его было нельзя; это дословные слова человека; рядом пропало или появилось лишнее слово, исчезло «не», изменилось число.
Стиль не оценивай. Другую замену предлагай, только если нынешняя неверна.
Ответ — только строки JSON, по одной на каждый номер, без пропусков:
{{"id": 7, "ok": true}}
{{"id": 8, "ok": false, "why": "род", "from": "твой прибор молчит, и он", "to": "твоя проверка молчит, и она"}}
from — точный кусок строки БЫЛО без скобок, в котором стоит отмеченное место; надо согласовать и слова за отметкой («он», «твой», «стоял») — возьми кусок шире, чтобы они в него вошли. to — весь этот кусок в новом виде; пояснений в to не пиши."""
    return replace, check


AGREE = """В старых рабочих записях на русском языке внутреннее прозвище мужского рода заменили обычным словом женского рода: «сторож» → «проверка», «слепок» → «память роли», «курсор» → «отметка прочитанного», «укус» → «приёмка» и подобные. Отмеченное [[место]] уже верно. Твоё дело — слова ВНЕ отметки: местоимения («он», «его», «который», «сам»), глаголы прошедшего времени и краткие причастия («молчал», «написан», «не заявлен»), которые относятся к заменённому слову и остались в прежнем роде.
Для каждого номера даны БЫЛО и СТАЛО. Знак ⏎ — перевод строки. Слово, которое относится к другому лицу или предмету (роль, владелец, файл, другой инструмент), не трогай. Не уверен — считай, что верно. Стиль не оценивай.
Ответ — только строки JSON, по одной на каждый номер, без пропусков:
{"id": 7, "ok": true}
{"id": 8, "ok": false, "why": "«он» — о проверке", "from": "прибор молчит, и он", "to": "проверка молчит, и она"}
from — точный кусок строки БЫЛО без скобок: от отмеченного места до последнего слова, которое надо согласовать. to — весь этот кусок в новом виде: отмеченное место — как в СТАЛО, дальше меняется только род; пояснений в to не пиши."""


def pick_model(folder):
    """Вызов модели: настоящий (программа claude) либо файл ответов приёмки."""
    given = os.environ.get(MODEL_FILE_ENV)
    if given:
        answers = json.loads(Path(given).read_text(encoding="utf-8"))
        return lambda step, system, prompt, effort: given_answers(answers, step, prompt)
    # на Windows годится только claude.exe: многострочный запрос через claude.cmd из npm обрезается на первой строке
    exe = shutil.which("claude.exe" if os.name == "nt" else "claude")
    if not exe:
        raise Refused("нет программы claude — замены подбирает она. Поставь Claude Code (на Windows нужен claude.exe в PATH), "
                      "войди в неё и повтори plan; ответ владельца уже записан, спрашивать снова не нужно")
    # среда чата, из которого зовут, вызову не нужна: она подменила бы ему сессию и каталог проекта
    env = {k: v for k, v in os.environ.items()
           if not re.match(r"CLAUDE_CODE_(SESSION|ENTRYPOINT|PLUGIN)|CLAUDECODE$|CLAUDE_PROJECT_DIR", k)}
    return lambda step, system, prompt, effort: real_call(exe, env, folder, system, prompt, effort)


def real_call(exe, env, folder, system, prompt, effort) -> dict:
    path = Path(folder) / f"{uuid.uuid4().hex}.txt"
    path.write_text(prompt, encoding="utf-8", newline="\n")
    with open(path, "rb") as f:
        r = subprocess.run([exe, "-p", "--model", MODEL, "--effort", effort, "--setting-sources", "", "--strict-mcp-config",
                            "--tools", "", "--disable-slash-commands", "--no-session-persistence",
                            "--output-format", "json", "--system-prompt", system],
                           stdin=f, capture_output=True, text=True, encoding="utf-8", cwd=folder, env=env)
    path.unlink()
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return dict(t="", err=(r.stdout + r.stderr)[:300] or f"код {r.returncode} без вывода", cost=0, out=0, inp=0)
    u = d.get("usage", {})
    return dict(t=d.get("result", ""), err=d.get("result", "")[:300] if d.get("is_error") else None,
                cost=d.get("total_cost_usd") or 0, out=u.get("output_tokens", 0),
                inp=u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0))


def given_answers(answers: dict, step: str, prompt: str) -> dict:
    pairs = answers.get(step.split("-")[0])
    if pairs is None:
        return dict(t="", err=f"в файле ответов нет ступени «{step}»", cost=0, out=0, inp=0)
    lines = []
    for n, text in re.findall(r"^(\d+)\| (.*?)(?=^\d+\| |\Z)", prompt, flags=re.M | re.S):
        reply = next((answer for part, answer in pairs if part in text), None)
        if reply:
            lines.append(json.dumps(dict(reply, id=int(n)), ensure_ascii=False))
    return dict(t="\n".join(lines), err=None, cost=0, out=0, inp=0)


def cut(place, k: int) -> tuple:
    left, right = place["l"], place["r"]
    a = [x.start() for x in re.finditer(r"\S+", left)]
    b = [x.end() for x in re.finditer(r"\S+", right)]
    return (flat(left[a[-k]:] if len(a) > k else left), flat(place["m"]),
            flat(right[:b[k - 1]] if len(b) > k else right))


def around(place, edit, k: int) -> str:
    i, was, new = edit
    text = flat(place["l"]) + flat(place["m"]) + flat(place["r"])
    left, mid, right = cut(dict(l=text[:i], m=was, r=text[i + len(was):]), k)
    return f"БЫЛО: {left}[[{mid}]]{right}\n   СТАЛО: {left}[[{new}]]{right}"


def parse(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        line = line.strip().rstrip(",")
        if line.startswith("{"):
            try:
                d = json.loads(line)
                out[int(d["id"])] = d
            except (ValueError, KeyError, TypeError):
                pass
    return out


def locate(text: str, start: int, end: int, was: str) -> int:
    """Где в тексте стоит кусок was, накрывающий слово [start, end); не накрывает — −1."""
    i = text.find(was, max(0, end - len(was)))
    return i if 0 <= i <= start else -1


def names_in(text: str) -> tuple:
    """Латинские имена и числа — числа по порядку и со знаком: «5 из 7» не равно «7 из 5», «−3» не равно «3»."""
    return (sorted(re.findall(r"[A-Za-z_][\w./:-]*", text)),
            re.findall(r"(?:(?<!\w)[−+-])?\d+(?:[.,]\d+)*", text))


def denials(text: str) -> int:
    return len(re.findall(r"\bне\b", text, re.I))


def signs_in(text: str) -> tuple:
    """Скобки, кавычки и стрелки по порядку и текст внутри кавычек."""
    return [c for c in text if c in "()«»`*[]{}|<>→=\""], re.findall(r"«[^»]*»?|`[^`]*`?", text)


def changed(was: str, new: str) -> int:
    """Сколько слов куска стало другими."""
    matcher = difflib.SequenceMatcher(None, was.split(), new.split(), False)
    return sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in matcher.get_opcodes() if op != "equal")


def doubled(was: str, new: str, before: str, after: str) -> bool:
    """Край замены повторяет соседнее слово текста («перед каждым» + «каждым отрезком»), а в прежнем куске не повторял."""
    was, new, before, after = ((x.lower().split() or [""]) for x in (was, new, before, after))
    return was[0] != new[0] == before[-1] or was[-1] != new[-1] == after[0]


def piece(place, reply):
    """Проверенный кусок [позиция в окне, было, стало] либо причина отказа."""
    if not reply:
        return None, "нет ответа"
    if "keep" in reply:
        return None, "keep"
    was, new = reply.get("from"), reply.get("to")
    if not isinstance(was, str) or not isinstance(new, str) or not was or not new.strip():
        return None, "пустая замена"
    left, mid, right = flat(place["l"]), flat(place["m"]), flat(place["r"])
    was, new = (s.replace("[[", "").replace("]]", "") for s in (was, new))
    text = left + mid + right
    i = locate(text, len(left), len(left) + len(mid), was)
    if i < 0:
        return None, "кусок не найден"
    if was.count("⏎") != new.count("⏎"):
        return None, "перевод строки"
    if was.count("⚰") != new.count("⚰"):          # по этому знаку проверки памяти узнают снятое
        return None, "пропал знак снятого"
    # длинный кусок годится, только когда в нём поправлено согласование, а не переписан текст
    if len(was) > len(mid) + 80 and (len(was) > len(mid) + 240 or changed(was, new) > 9):
        return None, "кусок слишком длинный"
    if signs_in(was) != signs_in(new):             # модель вписала пояснение или правила чужую цитату
        return None, "лишний знак"
    if doubled(was, new, text[:i], text[i + len(was):]):
        return None, "слово удвоилось"
    if names_in(was) != names_in(new):
        return None, "число или имя"
    if denials(was) != denials(new):
        return None, "появилось или пропало «не»"
    if was == new:
        return None, "keep"
    return [i, was, new], None


class Store:
    """Ответы модели на диске: ступень и ключ места → ответ. Прерванный план второй раз за них не платит."""

    def __init__(self, path: Path):
        self.path, self.lock, self.d, self.sum = path, threading.Lock(), {}, collections.Counter()
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    r = json.loads(line)
                except ValueError:                 # строка, оборванная вместе с прежним прогоном
                    continue
                self.d[(r["s"], r["k"])] = r["a"]

    def add(self, step, got: dict, spent: dict) -> None:
        with self.lock, open(self.path, "a", encoding="utf-8", newline="\n") as f:
            for k, reply in got.items():
                self.d[(step, k)] = reply
                f.write(json.dumps(dict(s=step, k=k, a=reply), ensure_ascii=False) + "\n")
            self.sum.update(spent)


def ask(model, store: Store, step: str, system: str, effort: str, items: list, size: int) -> None:
    """items: [(ключ, строка для модели)]; спрашивает только то, на что ответа ещё нет."""
    todo = [x for x in items if (step, x[0]) not in store.d]

    def one(chunk):
        r = model(step, system, "\n".join(f"{n}| {s}" for n, (_, s) in enumerate(chunk)), effort)
        if r["err"]:
            print("   ⚠️ вызов не удался:", r["err"][:160].replace("\n", " "), flush=True)
        got = {chunk[n][0]: reply for n, reply in parse(r["t"]).items() if 0 <= n < len(chunk)}
        store.add(step, got, dict(cost=r["cost"], inp=r["inp"], out=r["out"], calls=1, errs=int(bool(r["err"]))))
        return bool(r["err"])

    chunks = [todo[i:i + size] for i in range(0, len(todo), size)]
    for i in range(0, len(chunks), PAR * 5):       # порциями: отказ службы виден сразу, а не после всех вызовов
        part = chunks[i:i + PAR * 5]
        with ThreadPoolExecutor(PAR) as pool:
            bad = sum(pool.map(one, part))
        print(f"   {step}: {i + len(part)} из {len(chunks)} вызовов · ${store.sum['cost']:.2f}", flush=True)
        if bad == len(part):
            raise Refused("ни один вызов порции не удался. Полученные ответы сохранены: повтори plan, когда модель снова "
                          "доступна, — второй раз за них не платят")


# ── ПЛАН ─────────────────────────────────────────────────────────────────────────────────────────────────────
def plans_dir(db) -> Path:
    return mezo_paths.local_dir(db) / "words-clean"


def cmd_plan(a) -> int:
    conn = open_db(a.base)
    state, words = load_state(conn), plain_words.load(a.base)
    # второй проход идёт по первому ответу владельца: спрошенное в первом прочтётся из сохранённых ответов модели
    after = (state.get("plan") or {}).get("after")
    if a.after:
        if state.get("closed", {}).get("how") != WRITTEN:
            raise Refused(f"второй проход — после записи плана: сначала {command(a, 'apply')}")
        after = state["plan"]["dir"]
    elif state.get("closed") or not state.get("answer", {}).get("yes"):
        first = "" if state.get("closed", {}).get("how") == RETURNED else f"{command(a, 'question')}, затем "
        raise Refused(f"нет нового ответа владельца «да» на счёт и цену: сначала {first}answer --yes")
    ready_to_write(conn)                           # до платы модели
    with mezo_stand.temp_dir("clean-words-") as folder:
        model = pick_model(folder)
        copy = Path(folder) / "base.db"            # счёт по копии: чат контура тем временем пишет дальше
        copy_base(conn, copy)
        base = open_db(copy)
        count = Count(base, a.base, words, a.source)
        found = {k: p for k, p in count.found.items() if any(map(count.is_ours, p["at"]))}
        print(f"мест {count.ours}, разных {len(found)}", flush=True)
        plans_dir(a.base).mkdir(parents=True, exist_ok=True)
        store = Store(plans_dir(a.base) / f"answers-{words.print}.jsonl")
        edits, left, flagged, silent = choose(model, store, words, found)
        # замена, которая задела бы закрытое во всех своих местах, в план не идёт
        shut = planned_rows(base, words, edits)[3]
        base.close()
        copy.unlink()
        for k, n in shut.items():
            if n == sum(x[0] in WRITE for x in found[k]["at"]):
                del edits[k]
                left[k] = "задет закрытый текст"
    out = plans_dir(a.base) / stamp()
    out.mkdir()
    text = json.dumps(dict(dictionary=words.print, after=after, edits=edits, left=left, flagged=flagged),
                      ensure_ascii=False, indent=0)
    (out / "plan.json").write_bytes(text.encode("utf-8"))
    write_pairs(out / "pairs.md", count, found, edits, left, flagged)
    files = write_suggestions(out, count, found, edits)
    in_base = sum(x[0] in WRITE for k in edits for x in found[k]["at"])
    state = load_state(conn)
    state["plan"] = dict(dir=out.name, print=sha(text), at=now(), places=in_base, after=after)
    if a.after:
        state.pop("closed", None)                 # запись второго прохода ждёт своего ответа владельца
    if not in_base and not silent:
        close(state, "в записках и карточках заменять нечего", now(), words, count.ours)
    save_state(a.base, state)
    why = collections.Counter(reason.split(":")[0] for reason in left.values())
    spent = store.sum
    print(f"✅ план {state['plan']['print']}: заменить {in_base} мест в записках и карточках (разных кусков {len(edits)}), "
          f"оставлено разных {len(left)} — " + (" · ".join(f"{w} {n}" for w, n in why.most_common()) or "нет"))
    print(f"   в этом прогоне: вызовов {spent['calls']}, неудачных {spent['errs']}, tokens на вход {spent['inp']}, на выход "
          f"{spent['out']}, ${spent['cost']:.2f}")
    print(f"   пары «было → стало»: {(out / 'pairs.md').as_posix()}")
    for path, who in files:
        print(f"   предложения: {path.as_posix()} — вносит {who}")
    if silent:
        print(f"⚠️ без ответа модели остались разных мест: {silent}. Повтори plan: платить только за них — "
              f"{command(a, 'plan')}")
        return 1
    print(next_step(a, state, words, count, waiting(state, words, count.ours), own_role(conn, a.role)))
    return 0


def choose(model, store: Store, words, found: dict) -> tuple:
    """Замены и причины отказов: подбор, вторая попытка мелкими кусками, проверка другим вызовом (её совет проверяется
    снова, всего проверок не больше трёх), согласование слов дальше по предложению."""
    replace, check = prompts(words)
    edits, left, todo = {}, {}, list(found)
    for step, size in (("замена", CHUNK), ("замена-2", 10)):
        ask(model, store, step, replace, "low", [(k, "{}[[{}]]{}".format(*cut(found[k], WIN))) for k in todo], size)
        again = []
        for k in todo:
            reply = store.d.get((step, k))
            edit, why = piece(found[k], reply)
            if not reply:
                why = "замена не ответила"         # вызов сорван либо строка ответа пропущена: это не отказ
            if edit:
                edits[k] = edit
                left.pop(k, None)
            elif why == "keep":
                left[k] = "слово в обычном смысле: " + str(reply.get("keep", ""))[:80]
            else:
                left[k] = why
                again.append(k)
        todo = again
    flagged, todo = {}, list(edits)
    for step in ("проверка", "проверка-2", "проверка-3"):
        ask(model, store, step, check, "medium", [(k, around(found[k], edits[k], WIN)) for k in todo], CHUNK)
        again = []
        for k in todo:
            verdict = store.d.get((step, k)) or {}
            if not verdict:
                del edits[k]
                left[k] = "проверка не ответила"
                continue
            if verdict.get("ok") is True:
                continue
            flagged.setdefault(k, []).append([edits[k][2], verdict.get("why", "нет ответа"), verdict.get("to")])
            better = piece(found[k], {"from": verdict.get("from") or edits[k][1], "to": verdict["to"]})[0] \
                if step != "проверка-3" and verdict.get("to") else None
            if better:
                edits[k] = better
                again.append(k)
            else:
                del edits[k]
                left[k] = "проверка не приняла"
        todo = again
    silent = agree(model, store, found, edits, flagged) + sum(why.endswith("не ответила") for why in left.values())
    return {k: pad(words, found[k], edit) for k, edit in edits.items()}, left, flagged, silent


RUN = re.compile(r"[^⏎]{0,40}?( ?\.{4,}| {3,})")


def pad(words, place, edit) -> list:
    """Столбцы выровнены точками (от четырёх) или пробелами (от трёх): замена другой длины не сдвигает правый столбец."""
    i, was, new = edit
    run = RUN.match(flat(place["l"]) + flat(place["m"]) + flat(place["r"]), i + len(was))
    if not run or len(was) == len(new) or "⏎" in was or words.any.search(run.group()):
        return edit
    fill = run.group(1)
    gap = " " if fill[-1] == "." and fill[0] == " " else ""
    n = max(3 if fill[-1] == "." else 2, len(fill) - len(gap) - (len(new) - len(was)))
    return [i, was + run.group(), new + run.group()[:-len(fill)] + gap + fill[-1] * n]


# Признаки, что дальше заменённого места могло остаться слово прежнего рода: прозвище было мужского рода, новое слово —
# женского, а за ним местоимение или глагол. Окно проверки в 15 слов таких не видит.
HE_WORDS = re.compile(r"\b(сторож|слеп[ко]|курсор|прибор|гейт|укус|мутант|градусник|заход|синк|рубеж|пайк|паёк|хребет)", re.I)
SHE_WORDS = re.compile(r"проверк|памят|отметк|при[её]мк|поломк|сверк|сводк|карточк|вех|синхронизац|границ|попытк|пометк", re.I)
HE = re.compile(r"\b(он|его|ему|н[её]м|ним|нему|него|сам|самого|самому|котор(ый|ого|ому|ым)|один|такой|этот|этого|этому)\b", re.I)
DID = re.compile(r"\b[а-яё]{3,}(?:ал|ял|ел|ил|ыл|ул|[её]л|[её]н|ан|ян|ит)\b", re.I)


def distant(place, edit) -> bool:
    i, was, new = edit
    if not (HE_WORDS.search(was) and SHE_WORDS.search(new)):
        return False
    after = (flat(place["l"]) + flat(place["m"]) + flat(place["r"]))[i + len(was):]
    return bool(HE.search(after[:230]) or DID.search(re.split(r"[.;!?](?:\s|⏎|$)", after)[0][:90]))


def agree(model, store: Store, found: dict, edits: dict, flagged: dict) -> int:
    """Согласование: такие места перечитываются с окном в 32 слова; исправление остаётся, если его подтвердил второй вызов.
    Возвращает число мест, оставшихся без ответа."""
    silent, before, todo = 0, {}, [k for k, edit in edits.items() if distant(found[k], edit)]
    for step in ("согласование", "согласование-2"):
        ask(model, store, step, AGREE, "medium", [(k, around(found[k], edits[k], 32)) for k in todo], CHUNK)
        for k in todo:
            verdict = store.d.get((step, k)) or {}
            silent += not verdict
            if step == "согласование-2":
                if verdict.get("ok") is True:
                    flagged.setdefault(k, []).append([before[k][2], "согласование", edits[k][2]])
                else:
                    edits[k] = before[k]
                continue
            better = piece(found[k], verdict)[0] if verdict.get("ok") is False else None
            if better and better != edits[k]:
                before[k], edits[k] = edits[k], better
        todo = list(before)
    return silent


def write_pairs(path: Path, count: Count, found, edits, left, flagged) -> None:
    def where(k):
        return ", ".join(count.where(x) for x in found[k]["at"][:3])
    lines = ["# Замены"]
    for n, (k, edit) in enumerate(edits.items(), 1):
        lines.append(f"- {n} · {where(k)} · мест {len(found[k]['at'])}"
                     f"{' · поправлено после проверки' if k in flagged else ''}\n   {around(found[k], edit, 12)}")
    lines.append("\n# Оставлено как есть")
    for k, why in left.items():
        lines.append("- {} · {} · {}[[{}]]{}".format(where(k), why, *cut(found[k], 10)))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_suggestions(out: Path, count: Count, found, edits) -> list:
    """Файлы предложений для правил и памяти ролей: эти тексты программа не пишет."""
    rows = collections.defaultdict(list)
    for k, edit in edits.items():
        for at in found[k]["at"]:
            if at[0] in SUGGEST and count.is_ours(at):
                rows[at[0], at[2]].append(around(found[k], edit, 12))

    def section(table, rids, title):
        return f"\n# {title}\n" + "".join(
            f"\n## {count.where((table, '', rid))} — {len(rows[table, rid])}\n" + "".join(f"- {x}\n" for x in rows[table, rid])
            for rid in rids) if rids else ""

    rules = [rid for table, rid in rows if table == "rules"]
    locked = [rid for rid in rules if count.rules[rid][1] == "owner"]
    memory = sorted((rid for table, rid in rows if table == "phoenix"), key=count.memory.get)
    made = []
    for name, who, text in (
            ("suggest-rules.md", "координатор через set-rule.py",
             section("rules", [r for r in rules if r not in locked], "Правила контура")
             + section("rules", locked, "Под замком владельца — нужно слово владельца")),
            ("suggest-memory.md", "каждая роль свою через save-phoenix.py",
             section("phoenix", memory, "Память ролей (знак ⚰️ рядом со снятым обязан остаться)"))):
        if text:
            (out / name).write_text(f"Предложенные замены. Вносит {who}.\n{text}", encoding="utf-8", newline="\n")
            made.append((out / name, who))
    return made


# ── ЗАПИСЬ И ВОЗВРАТ ─────────────────────────────────────────────────────────────────────────────────────────
def write_text(conn, table: str, column: str, rid: int, old: str, new: str) -> bool:
    """Единственное место, где меняется текст базы. Ложь — строка с момента чтения изменилась."""
    if column not in WRITE.get(table, ()):
        raise Refused(f"{table}.{column} эта программа не пишет: её таблицы — {', '.join(WRITE)}")
    return conn.execute(f'UPDATE {table} SET "{column}" = ? WHERE rowid = ? AND "{column}" = ?', (new, rid, old)).rowcount == 1


def audit(conn, role: str, table: str, column: str, rid: int, words: str) -> None:
    conn.execute("INSERT INTO audit_log (actor_role, action, target, diff_md) VALUES (?, 'clean-words', ?, ?)",
                 (role, f"{table}:{rid}:{column}", words))


def rewrite(text: str, todo: list, owner: list) -> tuple:
    """(новый текст, сделанные правки [позиция, было, стало], число несделанных, ключи задевших закрытое).
    todo: (начало слова, конец, было, стало, ключ места)."""
    line, new, edge, done, missed, shut = flat(text), text, len(text), [], 0, []
    for start, end, was, say, key in sorted(todo, reverse=True):      # с конца: прежние позиции не сдвигаются
        i = locate(line, start, end, was)
        real = text[i:i + len(was)]
        # куски пересеклись, либо внутри стоит CR или сам знак ⏎ — перевод строки обратно не восстановить
        if i < 0 or i + len(was) > edge or "\r" in real or "⏎" in real:
            missed += 1
            continue
        say = say.replace("⏎", "\n")
        if plain_words.touches(text, i, real, say, owner):
            shut.append(key)
            continue
        new, edge = new[:i] + say + new[i + len(was):], i
        done.append([i, real, say])
    return new, done, missed, shut


def restore(text: str, done: list):
    """Прежний текст по правкам журнала; не сходится — None. Идёт с начала: слева уже прежний текст, позиции верны."""
    for i, was, say in sorted(done):
        if text[i:i + len(say)] != say:
            return None
        text = text[:i] + was + text[i + len(say):]
    return text


def ready_to_write(conn) -> None:
    """След и состояние пишутся в эти таблицы; чего-то нет — отказ раньше платы модели и раньше записи."""
    for table, need in (("audit_log", {"actor_role", "action", "target", "diff_md"}), ("meta", {"key", "value"})):
        lost = need - plain_words.columns(conn, table)
        if lost:
            raise Refused(f"в базе нет таблицы {table} с колонками {', '.join(sorted(lost))}: записать замены и след о них "
                          "некуда. Сначала доведи схему базы до нынешней")


def make_backup(conn, db, plan_file: Path) -> Path:
    """Копия базы файлом: положить её на место базы — и всё как до записи. Не backup-db.py: та держит выгрузку в памяти,
    и на базе в 360 МБ свободная память кончалась. Рядом — план и обе программы: по ним видно, чем писали."""
    out = Path(db).parent / "backups" / f"words-clean-{stamp()}" / "mezosync.db"
    out.parent.mkdir(parents=True)
    copy_base(conn, out)
    check = sqlite3.connect(str(out))
    try:
        said = check.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        check.close()
    if said != "ok":
        raise Refused(f"копия базы не прошла integrity_check: {said[:200]} — в базу ничего не записано; сначала почини базу "
                      f"(копия: {out.as_posix()})")
    for source in (plan_file, HERE / "clean-words.py", HERE / "plain_words.py"):
        shutil.copy2(source, out.parent / source.name)
    return out


def cmd_apply(a) -> int:
    said = owner_word(a)
    conn = open_db(a.base, write=a.go)
    state, words = load_state(conn), plain_words.load(a.base)
    plan = state.get("plan")
    if not plan:
        raise Refused(f"готового плана нет: сначала {command(a, 'plan')}")
    folder = plans_dir(a.base) / plan["dir"]
    edits = read_plan(a, plan)["edits"]
    # после возврата нужен новый ответ: прежний уже исполнен и отменён
    returned = state.get("closed", {}).get("how") == RETURNED
    since = max(plan["at"], state["closed"]["at"] if returned else "")
    if said["at"] < since:
        raise Refused(f"ответ владельца от {said['at']} старше плана или возврата от {since}: покажи ему нынешний план")
    if (said["word"], said["at"]) == (state["answer"]["word"], state["answer"]["at"]):
        raise Refused("это первый ответ владельца — на счёт и цену. Для записи нужен второй, на готовый план")
    if a.go:
        ready_to_write(conn)
        copy = make_backup(conn, a.base, folder / "plan.json")
        print(f"копия базы: {copy.as_posix()}", flush=True)
    rows, missed, before, shut = planned_rows(conn, words, edits)
    if not a.go:
        print(f"пробный прогон: записалось бы {sum(len(r[5]) for r in rows)} мест в {len(rows)} строках, не вышло бы {missed}, "
              f"задели бы закрытый текст {sum(shut.values())}; в базу ничего не записано.\n"
              f"Эти числа стоят во втором вопросе владельцу: {command(a, 'question --second')}. Запись — та же команда с --go")
        return 0
    # повтор той же записи после срыва помнит первую копию: вторая снята уже с частью замен
    prior = state.get("write") or {}
    keep = prior.get("plan") == plan["print"] and not returned
    state["write"] = dict(said, plan=plan["print"], backup=prior["backup"] if keep else copy.parent.as_posix())
    save_state(a.base, state)
    conn.execute("BEGIN IMMEDIATE")
    audit(conn, said["role"], "meta", "value", STATE_KEY,
          f"слово владельца на запись: «{said['word']}», {said['at']}, план {plan['print']}")
    conn.execute("COMMIT")
    journal = folder / f"journal-{stamp()}.jsonl"
    written, moved = write_rows(conn, rows, journal, said["role"], f"план {plan['print']}")
    whole = conn.execute("PRAGMA quick_check").fetchone()[0]
    count = Count(conn, a.base, words, a.source)
    after = sum(count.per[t] for t in WRITE)
    note = folder / "note.md"
    if written or not note.exists():               # повтор без новых замен прежнюю записку не трогает
        write_note(a, conn, note, state["write"])
    close(state, WRITTEN, now(), words, count.ours)
    save_state(a.base, dict(state, places=count.ours))
    print(f"✅ записано {sum(len(r[5]) for r in written)} мест в {len(written)} строках · было {before}, стало {after} · "
          f"не вышло {missed} · целостность базы: {whole}")
    print(count.beyond(WRITE), end="")
    if shut:
        print(f"   не записано {sum(shut.values())}: замена задела бы закрытый текст (цитату, чужие слова, код)")
    if missed:
        print(f"   не вышло — куски соседних слов пересеклись или задели перевод строки; их добирает второй проход: "
              f"{command(a, 'plan --after')}")
    for r in moved:
        print(f"   ⚠️ {r[0]}.{r[1]} {r[2]}: строка изменилась с момента чтения, не тронута — повтори ту же команду")
    if note.exists():
        print(f"👉 поправка в ленту готова: python {(HERE / 'write-message.py').as_posix()} --role {said['role']} --file "
              f"\"{note.as_posix()}\"")
    print(f"   вернуть прежний текст: {command(a, 'undo --go')}")
    return 1 if moved or whole != "ok" else 0


WRITTEN, RETURNED = "замены записаны", "прежний текст возвращён"


def planned_rows(conn, words, edits: dict) -> tuple:
    """([(таблица, колонка, строка, прежний текст, новый текст, правки)], несделанные места, мест всего,
    Counter «ключ места → сколько раз замена задела бы закрытое»)."""
    todo, before, owner = collections.OrderedDict(), 0, plain_words.owner_texts(conn)
    for k, place in plain_words.scan(conn, words, WRITE).items():
        before += len(place["at"])
        if k in edits:
            _i, was, say = edits[k]
            for table, column, rid, start in place["at"]:
                todo.setdefault((table, column, rid), []).append((start, start + len(place["m"]), was, say, k))
    rows, missed, shut = [], 0, collections.Counter()
    for (table, column, rid), items in todo.items():
        old = conn.execute(f'SELECT "{column}" FROM {table} WHERE rowid = ?', (rid,)).fetchone()[0]
        new, done, bad, closed = rewrite(old, items, owner)
        missed += bad
        shut.update(closed)
        if done:
            rows.append((table, column, rid, old, new, done))
    return rows, missed, before, shut


def write_rows(conn, rows: list, journal: Path, role: str, basis: str) -> tuple:
    """→ (записанные строки, изменившиеся с момента чтения)."""
    written, moved = [], []
    with open(journal, "x", encoding="utf-8", newline="\n") as f:
        for i in range(0, len(rows), 100):         # короткими порциями: чужая запись в базу не ждёт
            part = []
            try:
                conn.execute("BEGIN IMMEDIATE")
                for table, column, rid, old, new, done in rows[i:i + 100]:
                    if write_text(conn, table, column, rid, old, new):
                        audit(conn, role, table, column, rid, f"{basis}: было {sha(old)}, стало {sha(new)}, мест {len(done)}")
                        part.append((table, column, rid, old, new, done))
                    else:
                        moved.append((table, column, rid))
                for table, column, rid, old, new, done in part:
                    f.write(json.dumps([table, column, rid, sha(old), sha(new), done], ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())               # журнал на диске раньше, чем правка в базе
                conn.execute("COMMIT")
            except sqlite3.Error as e:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise Refused(f"запись прервана: база не отвечает ({e}). Уже записано строк {len(written)} из {len(rows)}. "
                              "Повтори ту же команду: записанное второй раз не пишется; вернуть — undo --go") from e
            written += part
    return written, moved


def write_note(a, conn, path: Path, said: dict) -> None:
    """Записка-поправка. Числа — по audit_log за весь план, а не за этот запуск: строка следа пишется той же
    транзакцией, что и замена (в журнале же остаются и строки откатившейся порции). Возвращённое раньше не в счёт."""
    logged = set(conn.execute(
        "SELECT target, diff_md FROM audit_log WHERE action = 'clean-words' AND diff_md LIKE ? AND rowid > COALESCE("
        "(SELECT MAX(rowid) FROM audit_log WHERE action = 'clean-words' AND diff_md LIKE 'возврат:%'), 0)",
        (f"план {said['plan']}:%",)))
    if not logged:
        return
    rows = collections.defaultdict(set)
    for target, _diff in logged:
        rows["карточек" if target.startswith("backlog") else "записок"].add(target.rsplit(":", 1)[0])   # без колонки
    places = sum(int(diff.rsplit(" ", 1)[1]) for _target, diff in logged)
    backup = Path(said["backup"])
    prints = " · ".join(f"{name} {sha((backup / name).read_bytes())}" for name in ("clean-words.py", "plain_words.py"))
    path.write_text(
        f"Поправка: в старых записях внутренние слова заменены обычными — записок {len(rows['записок'])}, карточек и их "
        f"событий {len(rows['карточек'])}, мест {places}. Тексты изменены прямо в базе, мимо службы.\n\n"
        f"Владелец разрешил: «{said['word']}», {said['at']}. План {said['plan']}, пары «было → стало»: "
        f"{(path.parent / 'pairs.md').as_posix()}\n"
        f"Копия базы до записи: {(backup / 'mezosync.db').as_posix()}; рядом plan.json и программы: {prints}\n"
        f"Замена исказила смысл — назовите запись; вернуть всё: {command(a, 'undo --go')}\n", encoding="utf-8", newline="\n")


def journal_records(folders: list) -> list:
    """Правки всех журналов, последние — первыми: (имя каталога плана, таблица, колонка, строка, было, стало, правки)."""
    records = []
    for folder in folders:
        for journal in sorted(folder.glob("journal-*.jsonl"), reverse=True):
            lines = journal.read_bytes().split(b"\n")
            # строка без перевода строки недописана: её порция в базу не попала — commit идёт после записи на диск
            if lines.pop():
                print(f"   ⚠️ в журнале {journal.as_posix()} последняя строка недописана — пропущена, в базу она не попала")
            for line in reversed(lines):
                try:
                    records.append((folder.name, *json.loads(line.decode("utf-8"))))
                    assert len(records[-1]) == 7
                except (ValueError, AssertionError):
                    raise Refused(f"журнал {journal.as_posix()} не читается: строка {line[:80]!r}") from None
    return records


def row_of(record) -> tuple:
    """Строка базы, о которой запись журнала; записка и её копия в архиве — одна строка."""
    table, column, rid = record[1:4]
    return min(table, MOVED.get(table, table)), column, rid


def what_returns(conn, records: list, names: set) -> tuple:
    """Что вернуть по журналам каталогов names: (правки, мест, строки уже прежние, отказы словами)."""
    seen, changes, already, bad = {}, [], set(), []       # seen — тексты, уже возвращённые в этом прогоне
    earlier = collections.defaultdict(set)                # «было» строки в этой и более ранних записях журналов
    allowed = [None] * len(records)
    for n in range(len(records) - 1, -1, -1):
        earlier[row_of(records[n])].add(records[n][4])
        allowed[n] = frozenset(earlier[row_of(records[n])])
    for n, (name, table, column, rid, was, became, done) in enumerate(records):
        if name not in names:
            continue
        text = None
        for table in filter(None, (table, MOVED.get(table))):          # записку могли унести в архив или вернуть из него
            at = (table, column, rid)
            text = seen[at] if at in seen else read_text(conn, table, column, rid)
            if text is not None:
                break
        if text is None:
            bad.append(f"{table}.{column} {rid}: строки больше нет, возвращать некуда")
            continue
        if sha(text) != became and sha(text) in allowed[n]:           # запись сорвалась после журнала либо возврат уже был
            already.add(at)
            continue
        old = restore(text, done) if sha(text) == became else None
        if old is None or sha(old) != was:
            bad.append(f"{table}.{column} {rid}: текст с тех пор правили, строка не тронута")
            continue
        changes.append((table, column, rid, text, old, was, became, len(done)))
        seen[at] = old
    return changes, sum(c[7] for c in changes), already - set(seen), bad


def cmd_undo(a) -> int:
    folders = sorted({p.parent for p in plans_dir(a.base).glob("*/journal-*.jsonl")}, reverse=True)
    if not folders:
        raise Refused("журнала записи нет: возвращать нечего")
    conn = open_db(a.base, write=a.go)
    state, role = load_state(conn), own_role(conn, a.role)
    records = journal_records(folders)
    if a.go:
        conn.execute("BEGIN IMMEDIATE")
    done_with, changes = set(), []
    for newest in folders:
        if newest.name in done_with:
            continue
        chain, folder = set(), newest          # каталог записи и каталоги проходов, которые она продолжала
        while folder:
            chain.add(folder.name)
            after = json.loads((folder / "plan.json").read_bytes()).get("after")
            folder = plans_dir(a.base) / after if after else None
        done_with |= chain
        changes, back, already, bad = what_returns(conn, records, chain)
        for line in bad:
            print(f"   ⚠️ {line}")
        if changes:
            break
        print(f"   по журналу {newest.as_posix()} возвращать нечего: уже прежний текст, строк {len(already)}, "
              f"не тронуто строк {len(bad)}")
    if not changes:
        if a.go:
            conn.execute("COMMIT")
        print("⚠️ возвращать нечего: ни по одному журналу")
        return 1
    print(f"   возвращаю по журналу {newest.as_posix()}")
    if a.go:
        for table, column, rid, text, old, was, became, places in changes:
            write_text(conn, table, column, rid, text, old)
            audit(conn, role or "clean-words", table, column, rid, f"возврат: было {became}, стало {was}, мест {places}")
        conn.execute("COMMIT")
        words = plain_words.load(a.base)
        count = Count(conn, a.base, words, a.source)
        close(state, RETURNED, now(), words, count.ours)
        save_state(a.base, dict(state, places=count.ours))
    print(f"{'✅ возвращено' if a.go else 'пробный прогон: вернулось бы'} мест {back} · уже прежний текст, строк {len(already)} · "
          f"не тронуто строк {len(bad)}" + ("" if a.go else ". Возврат — та же команда с --go"))
    if a.go:
        print(f"👉 чистить снова — только по новому слову владельца: "
              + command(a, 'answer --yes --word "…" --at "ГГГГ-ММ-ДД ЧЧ:ММ UTC" --role РОЛЬ'))
    return 1 if bad else 0


def read_text(conn, table: str, column: str, rid: int):
    if column not in plain_words.columns(conn, table):
        return None
    row = conn.execute(f'SELECT "{column}" FROM {table} WHERE rowid = ?', (rid,)).fetchone()
    return row[0] if row else None


# ── ВХОД ─────────────────────────────────────────────────────────────────────────────────────────────────────
def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Замена внутренних слов в текстах базы контура: счёт, вопрос владельцу, план, "
                                             "запись с журналом, возврат. Порядок и файлы — в шапке программы.",
                                 epilog=f"Код выхода: 0 — сделано; 1 — часть строк не изменена, названы; 2 — не могу работать. "
                                        f"{MODEL_FILE_ENV} — файл ответов вместо модели, для приёмки.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, func, about in (
            ("check", cmd_check, "посчитать внутренние слова; без модели, ничего не стоит"),
            ("remind", cmd_remind, "одна строка для общего прогона проверок; ждать нечего — пусто"),
            ("question", cmd_question, "напечатать готовый вопрос владельцу"),
            ("answer", cmd_answer, "записать первый ответ владельца"),
            ("plan", cmd_plan, "подобрать замены моделью по копии базы"),
            ("apply", cmd_apply, "записать план в базу; без --go — пробный прогон"),
            ("undo", cmd_undo, "вернуть прежний текст по журналу; без --go — пробный прогон")):
        p = sub.add_parser(name, help=about, description=about)
        p.set_defaults(func=func, go=False)
        p.add_argument("--db", help="база контура; без ключа — рядом с программой")
        p.add_argument("--source", help="папка пакета: из неё берётся перечень его правил; без ключа — из файла путей")
        p.add_argument("--role", help="роль, которая зовёт; без ключа — MEZO_ROLE или номер чата")
        if name == "check":
            p.add_argument("--summary", action="store_true", help="коротко: для конца сборки и обновления")
            p.add_argument("--record", action="store_true", help="запомнить счёт и роль, которая спросит владельца")
        if name == "question":
            p.add_argument("--second", action="store_true", help="вопрос на готовый план: числа, пары, как вернуть")
        if name == "answer":
            which = p.add_mutually_exclusive_group(required=True)
            which.add_argument("--yes", action="store_true", help="можно подбирать замены")
            which.add_argument("--no", action="store_true", help="не сейчас")
        if name == "plan":
            p.add_argument("--after", action="store_true", help="второй проход после записи: добрать то, что не записалось")
        if name in ("answer", "apply"):
            p.add_argument("--word", help="ответ владельца дословно")
            p.add_argument("--at", help="час ответа: ГГГГ-ММ-ДД ЧЧ:ММ UTC")
        if name in ("apply", "undo"):
            p.add_argument("--go", action="store_true", help="записать в базу")
    return ap


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    a = parser().parse_args()
    try:
        a.base = str(mezo_paths.resolve_db(a.db, __file__, readonly=a.cmd in ("check", "remind", "question") or None))
        return a.func(a)
    except (Refused, plain_words.DictionaryError) as e:
        why = str(e)
    except sqlite3.Error as e:
        why = f"база не отвечает: {e.__class__.__name__}: {e}"
    except OSError as e:
        why = f"файл не читается или не пишется: {e}"
    except SystemExit as e:                        # отказ общего модуля словами: у этой программы он — код 2
        if not isinstance(e.code, str):
            raise
        why = e.code
    print(f"⛔ {why}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
