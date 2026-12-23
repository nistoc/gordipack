#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-clean-words.py — приёмка замены внутренних слов в базе контура (scripts/clean-words.py, scripts/plain_words.py).

plain-words: файл ОБСУЖДАЕТ прежние слова — их упоминания здесь ЗАКОННЫ (опытные тексты и ответы вместо модели).

    python vnext/prototype/bite-clean-words.py                  # все случаи и все нарочные поломки (каждая — на своих)
    python vnext/prototype/bite-clean-words.py --break <имя>    # все случаи и одна нарочная поломка
    python vnext/prototype/bite-clean-words.py --full           # каждая поломка на всех случаях: не уронила ли чужих

МОДЕЛЬ НЕ ЗОВЁТСЯ: её ответы лежат в файле случая (переменная MEZO_WORDS_MODEL_FILE). Какие слова модель подбирает на деле,
приёмка не судит. Базу и копии scripts строит устройство bite-feed-read-ack.py: самый свежий файл схемы и все шаги, роли
HELM, OMEGA, KEEL, RUDDER; служба не нужна.

Случаи (строка итога на каждый):
  ①  счёт по таблицам: записки с архивом и ранней историей, карточки с событиями, правила, память; код, цитаты, перечень
     «слово → замена» и строка с ключом местом не считаются; check базу не меняет
  ②  база без слов: «спрашивать нечего», вопроса нет, код 0
  ③  вопрос владельцу: место и числа, цена, два ответа, у каждого плюс, минус и пример, команды записи ответа, цвета
  ④  ответ без слов владельца, со скобками вместо слов, без часа, с будущим часом, без роли; запись без слов владельца
     и до плана — отказ кодом 2, в базе ничего не изменилось
  ⑤  весь путь: ответ → план → пробный прогон → запись → возврат: тексты верны; копия базы с планом и программами,
     журнал, записка и строки audit_log (и о слове владельца) на месте; после возврата все тексты прежние до знака
  ⑥  строка изменилась между чтением и записью: не тронута и названа, остальные записаны, код 1
  ⑦  база изменилась после плана: сдвинутое место найдено, изменённые соседи и новая записка не тронуты
  ⑧  слова владельца без кавычек (есть в owner_words) местом не считаются и не меняются
  ⑨  CRLF: перевод строки сохранён; кусок через перевод строки не меняется; возврат — до знака
  ⑩  после «не сейчас» вопроса нет; вернулся, когда мест стало заметно больше и когда вышел новый словарь
  ⑪  нет программы claude: код 2, сказано, что делать; ответ владельца сохранён
  ⑫  правила: своё — в файле предложений, под замком — отдельным списком, правило пакета, снятое и правило о самих словах
     туда не попали; перечень пакета берётся и из папки --source, и из базы
  ⑬  план изменён после подсчёта: отказ, база прежняя
  ⑭  слово старше плана, повтор первого ответа, слово старше возврата: отказ; новое слово после возврата принято
  ⑮  правила, память ролей и phoenix_records записью не тронуты; журнал с таблицей памяти возврату не подчиняется
  ⑯  напоминание: счёта ещё не было — строка координатору (нет его — всем, «посчитает одна роль»); своей роли —
     «спроси владельца» с командой, чужой — «самой не спрашивать» и в check, и в question; пока вопрос открыт, чужой
     счёт спрашивающую не меняет; ждать нечего — пусто
  ⑰  словарь знает каждое слово правила plain-words и счётчика measure-old-words.py; цветов о проверках в нём нет
  ⑱  другой контур: база старой схемы без части таблиц и колонок — счёт, план, запись и возврат проходят
  ⑲  свои слова контура считаются и заменяются; повтор слова пакета и кривой файл — отказ словами
  ⑳  возврат: записка, унесённая в архив, возвращена там; правленая и удалённая названы, остальные возвращены, код 1
  ㉑  прерванный план продолжается: за полученные ответы второй раз не платят
  ㉒  журнал не лёг на диск — в базе ничего не изменилось
  ㉓  отказы от замены: проверка не приняла, другое число, пропал знак ⚰️, слово в обычном смысле; исправление проверки
     принимается после второй проверки
  ㉔  update-tools.py: счёт напечатан; программы нет у контура, но есть в пакете — «приедет»; нет нигде — молчит
  ㉕  модель вписала в замену пояснение в скобках или правила чужую цитату — отказ; одно слово в кавычках согласовать можно;
     длинный кусок принят, пока в нём изменено немного слов, переписанный — нет
  ㉖  край замены повторяет соседнее слово («перед каждым каждым») — отказ
  ㉗  слово прежнего рода дальше по предложению: исправлено и подтверждено — записано; не подтверждено — остаётся прежняя
     замена; совет проверки с более широким куском принят
  ㉘  рамка «```»: обычный текст столбцами меняется, правый столбец стоит на прежнем месте; строка кода в рамке цела,
     рамка с меткой языка цела вся; сколько мест не берётся вовсе и почему — напечатано
  ㉙  «слово → что угодно» меняется, перечень «слово → его замена» цел
  ㉚  цитата «> …» меняется; рядом с упоминанием владельца — цела, и длинная тоже до последней строки
  ㉛  второй проход: до записи — отказ; берёт только несделанное, о решённом модель не спрашивает; возврат отменяет оба
     прохода, повторный возврат чужих правок не выдумывает и говорит «возвращать нечего»
  ㉜  250 строк: запись сорвалась на второй порции — названо, сколько записано; повтор дописывает; записка считает весь
     план и повтором без замен не портится; недописанная строка журнала названа и не мешает возврату, испорченная в
     середине — отказ
  ㉝  правка между проходами: возврат не выдаёт замены первого прохода за прежний текст
  ㉞  вызов модели без ответа: своя причина, код 1 и «повтори plan»; «заменять нечего» по такому плану не решается
  ㉟  цена в вопросе зависит от числа мест
  ㊱  пароли и ключи каждого вида: место не берётся и модели не уходит
  ㊲  замена, задевшая соседним куском кавычки, чужие слова, адрес, число, знак числа или «не», в план не идёт
  ㊳  то, что стало закрытым после плана, перед записью сверяется снова
  ㊴  записанные слова владельца защищены и на краю его цитаты
  ㊵  две чистки подряд: возврат идёт от последней к прежней и называет каталог; дальше — «возвращать нечего», код 1
  ㊶  путь с «#» и «%» открывает ту самую базу
  ㊷  нет audit_log: отказ до платы модели
  ㊸  испорченная база: копия не прошла integrity_check — в базу не пишется; не прошла проверка после записи — код 1
  ㊹  второй вопрос: числа по нынешней базе, 6 пар, причины отказов, как вернуть, два ответа; чужой роли — не задаётся

Нарочные поломки (правка копии scripts) — каждая обязана провалить названные случаи (перечень BREAKS). Обычный прогон
гоняет поломку только на них; что она не роняет других, показывает ключ --full. Они идут одним процессом на поломку:
запуск Python на каждый вызов удлинил бы прогон в разы. Что способ сам ничего не роняет, показывает контрольный прогон —
все случаи без поломки тем же способом.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib
import importlib.util
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале

stand_kit = importlib.import_module("bite-feed-read-ack")   # база и копии scripts — одним устройством

TOOL, WORDS = "clean-words.py", "plain_words.py"
MODEL_ENV = "MEZO_WORDS_MODEL_FILE"
OK_CHECK = [["", {"ok": True}]]
FIRST, SECOND = "Да, подберите замены", "Да, записывайте"

# имя: (файл, образец, замена, случаи, которые обязаны провалиться)
BREAKS = {
    "owner-words-open": (WORDS, "any(near in said for said in owner) or", "False or", {"⑧", "㊳"}),
    "no-recheck": (TOOL, """ WHERE rowid = ? AND "{column}" = ?', (new, rid, old))""",
                   """ WHERE rowid = ?', (new, rid))""", {"⑥"}),
    "journal-after-base": (TOOL, """                f.flush()
                os.fsync(f.fileno())               # журнал на диске раньше, чем правка в базе
                conn.execute("COMMIT")
""", """                conn.execute("COMMIT")
                f.flush()
                os.fsync(f.fileno())
""", {"㉒"}),
    "no-word-needed": (TOOL, """    if not re.search(r"\\w", word) or re.fullmatch(r"<.*>", word):\n""", "    if False:\n", {"④"}),
    "plan-unchecked": (TOOL, """    if sha(raw) != plan["print"]:\n""", "    if False:\n", {"⑬"}),
    "old-word-taken": (TOOL, """    if said["at"] < since:\n""", "    if False:\n", {"⑭"}),
    "no-is-forgotten": (TOOL, """        close(state, "владелец ответил «нет»", said["at"], words, count.ours)\n""",
                        """        state.pop("answer")\n""", {"⑩"}),
    "one-table-undo": (TOOL, "(table, MOVED.get(table))", "(table, None)", {"⑳"}),
    "any-table-written": (TOOL, "    if column not in WRITE.get(table, ()):\n", "    if False:\n", {"⑮"}),
    "pack-rules-offered": (TOOL, """                if key in pack or state != "active":""",
                           """                if state != "active":""", {"⑫"}),
    "crlf-lost": (TOOL, """ or "\\r" in real or "⏎" in real:""", ":", {"⑨"}),
    "paid-twice": (TOOL, """                self.d[(r["s"], r["k"])] = r["a"]\n""", "                pass\n", {"㉑", "㉛"}),
    "verdict-ignored": (TOOL, """            if verdict.get("ok") is True:\n                continue\n""",
                        "            if True:\n                continue\n", {"㉓", "㉗"}),
    "signs-ignored": (TOOL, "    if signs_in(was) != signs_in(new): ", "    if False: ", {"㉕", "㊲"}),
    "doubled-taken": (TOOL, "    if doubled(was, new, text[:i], text[i + len(was):]):\n", "    if False:\n", {"㉖"}),
    "no-agreement": (TOOL, "agree(model, store, found, edits, flagged) + ", "0 + ", {"㉗", "㉞"}),
    "frame-closed": (WORDS, "    for x in MASK.finditer(text):\n",
                     "    for x in (*MASK.finditer(text), *FRAME.finditer(text)):\n", {"㉘"}),
    "code-open": (WORDS, "(tag or CODE.search(text[a:b]))", "tag", {"㉘"}),
    "language-frame-open": (WORDS, "(tag or CODE.search(text[a:b]))", "CODE.search(text[a:b])", {"㉘"}),
    "column-moves": (TOOL, "    return {k: pad(words, found[k], edit) for", "    return {k: edit for", {"㉘"}),
    "untouched-silent": (WORDS, "                            untouched[table, why] += 1\n", "                            pass\n",
                         {"①", "㉘", "㊱", "㊲"}),
    "any-arrow": (WORDS, "    if GLOSS.search(text[end:b]):\n", """    if "→" in text[end:b]:\n""", {"㉙"}),
    "gloss-open": (WORDS, "    if GLOSS.search(text[end:b]):\n", "    if False:\n", {"①", "㉙"}),
    "any-quote": (WORDS, "    return bool(OWNER.search(", "    return True or bool(OWNER.search(", {"㉚"}),
    "owner-quote-open": (WORDS, "    return bool(OWNER.search(", "    return False and bool(OWNER.search(", {"㉚", "㊲"}),
    "long-quote-open": (WORDS, "        top = up\n", "        break\n", {"㉚"}),
    "one-pass-undone": (TOOL, "            folder = plans_dir(a.base) / after if after else None\n",
                        "            folder = None\n", {"㉛", "㉝"}),
    "undo-twice-lies": (TOOL, "        if sha(text) != became and sha(text) in allowed[n]:", "        if sha(text) == was:",
                        {"㉛"}),
    "everyone-asks": (TOOL, "    elif me != asker:\n", "    elif False:\n", {"⑯"}),
    "never-counted-silent": (TOOL, """    if "places" not in state:      #""", "    if False:      #", {"⑯"}),
    "word-dropped": (WORDS, """    ("решето", "реш(?:ет(?:о|а|у|ом|е|ам|ами|ах)|ёт)", "проверка памяти на устаревшие утверждения"),\n""",
                     "", {"⑰"}),
    "undo-any-earlier": (TOOL, "        allowed[n] = frozenset(earlier[row_of(records[n])])\n",
                         "        allowed[n] = {r[4] for r in records}\n", {"㉝"}),
    "partial-line-refused": (TOOL, "            if lines.pop():\n",
                             '            if lines[-1] == b"":\n                lines.pop()\n            if False:\n', {"㉜"}),
    "one-lost-per-batch": (TOOL, "in rows[i:i + 100]:", "in rows[i:i + 99]:", {"㉜"}),
    "first-chunk-only": (TOOL, "for i in range(0, len(todo), size)]", "for i in range(0, min(len(todo), size), size)]", {"㉜"}),
    "undo-unlogged": (TOOL, '            audit(conn, role or "clean-words", table',
                      '            0 and audit(conn, role or "clean-words", table', {"㉜"}),
    "note-last-run": (TOOL, "diff_md LIKE ? AND rowid > COALESCE(",
                      "diff_md LIKE ? AND timestamp = (SELECT MAX(timestamp) FROM audit_log) AND rowid > COALESCE(", {"㉜"}),
    "note-not-rebuilt": (TOOL, "    if written or not note.exists():", "    if written:", {"㉜"}),
    "busy-silent": (TOOL, " Уже записано строк {len(written)} из {len(rows)}. ", " ", {"㉜"}),
    "silent-check": (TOOL, "            if not verdict:\n", "            if False:\n", {"㉞"}),
    "silent-replace": (TOOL, "            if not reply:\n", "            if False:\n", {"㉓", "㉞"}),
    "price-flat": (TOOL, '    part = count.distinct / COST["places"]\n', "    part = 1\n", {"㉟"}),
    "password-word-dead": (WORDS, "api[_-]?key|парол\\w*)\\s*", "api[_-]?key)\\s*", {"㊱"}),
    "bare-keys-open": (WORDS, 'r"|\\bbearer\\s+', 'r"|(?!)\\bbearer\\s+', {"㊱"}),
    "closed-touched": (TOOL, "        if plain_words.touches(text, i, real, say, owner):\n", "        if False:\n",
                       {"㊲", "㊳"}),
    "plan-not-checked": (TOOL, "        for k, n in shut.items():\n", "        for k, n in ():\n", {"㊲"}),
    "address-open": (WORDS, "    if any(address[start:end]):\n", "    if False:\n", {"㊲"}),
    "numbers-unordered": (TOOL, '            re.findall(r"(?:(?<!\\w)[−+-])?\\d+(?:[.,]\\d+)*", text))',
                          '            sorted(re.findall(r"\\d+", text)))', {"㊲"}),
    "denial-ignored": (TOOL, "    if denials(was) != denials(new):\n", "    if False:\n", {"㊲"}),
    "quote-edge-open": (WORDS, " or quote_edge(text, start, end, owner):", ":", {"㊴"}),
    "word-not-logged": (TOOL, '    audit(conn, said["role"], "meta", "value", STATE_KEY,\n',
                        '    0 and audit(conn, said["role"], "meta", "value", STATE_KEY,\n', {"⑤"}),
    "undo-stops-at-last": (TOOL, "        if changes:\n            break\n", "        break\n", {"⑤", "㉛", "㊵"}),
    "path-not-quoted": (TOOL, 'quote(Path(path).as_posix(), safe="/:")', "Path(path).as_posix()", {"㊶"}),
    "audit-unchecked": (TOOL, "    ready_to_write(conn)                           # до платы модели\n", "", {"㊷"}),
    "backup-unchecked": (TOOL, '    if said != "ok":\n', "    if False:\n", {"㊸"}),
    "spoilt-base-ok": (TOOL, ' or whole != "ok" else 0', " else 0", {"㊸"}),
    "second-plan-numbers": (TOOL, "    places = sum(len(r[5]) for r in rows)\n", '    places = plan["places"]\n', {"㊹"}),
    "everyone-records": (TOOL, 'state["asker"] if question_open(state, words, count.ours) else ', "", {"⑯"}),
    "others-told-to-ask": (TOOL, "    if step and asker and me and me != asker:\n", "    if False:\n", {"⑯"}),
    "never-counted-to-all": (TOOL, "        if coordinator and me and me != coordinator:\n", "        if False:\n", {"⑯"}),
}

# Исполнитель контрольного прогона и поломок: один процесс, по строке JSON на вызов. Главный файл грузится каждый раз заново.
# no_disk — запись журнала на диск отвечает ошибкой (os.fsync); spoil — проверка базы после записи находит порчу.
WORKER = '''# -*- coding: utf-8 -*-
import functools, importlib.util, io, json, os, sqlite3, sys, traceback
from pathlib import Path

out, real_fsync, real_connect = sys.stdout.buffer, os.fsync, sqlite3.connect


class Spoilt(sqlite3.Connection):
    def execute(self, sql, *args):
        return super().execute("SELECT 'row 1 missing from index'" if sql == "PRAGMA quick_check" else sql, *args)


def refuse(_fd):
    raise OSError("диск не отвечает (опыт приёмки)")


def run(q):
    os.environ.clear()
    os.environ.update(q["env"])
    os.chdir(q["cwd"])
    os.fsync = refuse if q["no_disk"] else real_fsync
    sqlite3.connect = functools.partial(real_connect, factory=Spoilt) if q["spoil"] else real_connect
    sys.argv = q["argv"]
    here = str(Path(sys.argv[0]).parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    sys.stdout, sys.stderr = (io.TextIOWrapper(io.BytesIO(), encoding="utf-8", newline="\\n") for _ in range(2))
    try:
        spec = importlib.util.spec_from_file_location("called", sys.argv[0])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        code = module.main()
    except SystemExit as e:
        code = e.code
        if isinstance(code, str):
            print(code, file=sys.stderr)
            code = 1
    except BaseException:
        traceback.print_exc()
        code = 1
    said = []
    for stream in (sys.stdout, sys.stderr):
        stream.flush()
        said.append(stream.buffer.getvalue().decode("utf-8"))
    return [code or 0, *said]


for line in sys.stdin.buffer:
    out.write(json.dumps(run(json.loads(line))).encode("ascii") + b"\\n")
    out.flush()
'''

class Pass:
    """Один прогон случаев: база стенда, копия scripts (с поломкой или без) и способ запуска программы."""

    def __init__(self, stand, label: str, changed: dict, direct: bool):
        self.run = stand_kit.Run(stand, label, changed, None)
        self.scripts = self.run.scripts("none")
        self.direct, self.worker = direct, None

    def base(self, tag: str, *rows) -> tuple:
        where, db = self.run.base(tag)
        put(db, *rows)
        return where, db

    def call(self, where: Path, script: Path, *args, no_disk=False, spoil=False, **extra):
        env = self.run.env(where, **extra)
        if self.direct and not no_disk and not spoil:
            return stand_kit.run_py(script, args, env=env, cwd=where)
        if self.worker is None:
            body = self.run.root / "worker.py"
            body.write_text(WORKER, encoding="utf-8", newline="\n")
            self.worker = subprocess.Popen([sys.executable, str(body)], env=env, cwd=str(where),   # env: caller — каталог случая
                                           stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        ask = dict(argv=[str(script), *map(str, args)], env=env, cwd=str(where), no_disk=no_disk, spoil=spoil)
        self.worker.stdin.write(json.dumps(ask).encode("ascii") + b"\n")
        self.worker.stdin.flush()
        line = self.worker.stdout.readline()
        if not line:
            raise RuntimeError("исполнитель поломок оборвался")
        return stand_kit.Ran(*json.loads(line))

    def tool(self, at: tuple, command: str, *args, **extra):
        where, db = at
        return self.call(where, self.scripts / TOOL, command, "--db", db, *args, **extra)

    def close(self) -> None:
        if self.worker is not None:
            self.worker.stdin.close()
            self.worker.wait(timeout=30)
            self.worker.stdout.close()


# ═══ ОПЫТНЫЕ ДАННЫЕ ═════════════════════════════════════════════════════════════════════════════════════════
def put(db: Path, *rows) -> None:
    """rows: (таблица, {колонка: значение}) либо готовая команда SQL."""
    con = sqlite3.connect(str(db))
    try:
        with con:
            for row in rows:
                if isinstance(row, str):
                    con.execute(row)
                    continue
                table, values = row
                con.execute(f"INSERT INTO {table} ({', '.join(values)}) VALUES ({', '.join('?' * len(values))})",
                            tuple(values.values()))
    finally:
        con.close()


def note(mid: int, text: str, table="messages") -> tuple:
    row = dict(id=mid, writer_role="OMEGA", timestamp="2026-06-15 09:00:00", body_md=text)
    return table, dict(row, moved_by="KEEL", rule="приёмка") if table == "messages_archive" else row


def card(cid: int, title: str, body="", blocked=None, done=None) -> tuple:
    return "backlog", dict(id=cid, role="KEEL", title=title, body_md=body, blocked_reason=blocked, done_when=done)


def event(eid: int, text: str) -> tuple:
    return "backlog_events", dict(id=eid, backlog_id=1, actor_role="KEEL", event_type="comment", body_md=text)


def rule(key: str, text: str, lock="coord", **more) -> tuple:
    return "rules", dict(rule_key=key, body=text, locked_by=lock, **more)


def memory(role: str, text: str) -> tuple:
    return "phoenix", dict(role=role, section="state", body=text)


def texts(db: Path) -> dict:
    """Все тексты базы, которые программа читает, и память записями — для сверки до знака."""
    have = {r[0] for r in stand_kit.read_rows(db, "SELECT name FROM sqlite_master WHERE type = 'table'")}
    return {t: stand_kit.read_rows(db, f"SELECT rowid, * FROM {t} ORDER BY rowid")
            for t in ("messages", "messages_archive", "messages_history", "backlog", "backlog_events", "rules", "phoenix",
                      "phoenix_records", "owner_words") if t in have}


def body(db: Path, mid: int, table="messages"):
    row = stand_kit.read_rows(db, f"SELECT body_md FROM {table} WHERE id = ?", mid)
    return row[0][0] if row else None


def saved(db: Path) -> dict:
    row = stand_kit.read_rows(db, "SELECT value FROM meta WHERE key = 'words_clean'")
    return json.loads(row[0][0]) if row else {}


def utc(shift_minutes=0) -> str:
    moment = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=shift_minutes)
    return moment.strftime("%Y-%m-%d %H:%M UTC")


def model(at: tuple, name="model.json", *, agree=OK_CHECK, **steps) -> dict:
    """Файл ответов вместо модели: ступени «замена», «проверка» и «согласование» (replace, check, agree)."""
    path = at[0] / name
    names = {"replace": "замена", "check": "проверка", "agree": "согласование"}
    steps["agree"] = agree
    path.write_text(json.dumps({names[k]: v for k, v in steps.items()}, ensure_ascii=False), encoding="utf-8")
    return {MODEL_ENV: path}


def say(piece: str, was: str, new: str) -> list:
    return [piece, {"from": was, "to": new}]


def yes(p: Pass, at: tuple):
    return p.tool(at, "answer", "--yes", "--word", FIRST, "--at", utc(), "--role", "HELM")


def planned(p: Pass, at: tuple, replace: list, check=None, agree=None) -> stand_kit.Ran:
    """Ответ «да» и план с заданными ответами модели."""
    first = yes(p, at)
    if first.code:
        return first
    return p.tool(at, "plan", **model(at, replace=replace, check=check or OK_CHECK, agree=agree or OK_CHECK))


def write(p: Pass, at: tuple, *args, word=SECOND, when=None, **extra):
    return p.tool(at, "apply", "--word", word, "--at", when or utc(), "--role", "HELM", *args, **extra)


def folder(at: tuple) -> Path:
    return at[1].parent / "local" / "words-clean" / saved(at[1])["plan"]["dir"]


def told(checks: list, *runs) -> tuple:
    """Не сошлось — названо, рядом вывод вызовов случая."""
    bad = [name for name, ok in checks if not ok]
    if not bad:
        return True, f"сверено {len(checks)}: " + " · ".join(name for name, _ in checks)
    return False, "НЕ СОШЛОСЬ: " + " · ".join(bad) + "".join(
        f"\n   вывод (код {r.code}): " + stand_kit.plain((r.out + r.err).strip())[-700:] for r in runs)


NEW = say("новый [[прибор]]", "новый прибор", "новый инструмент")
OLD = say("[[градусник]]", "Старый градусник", "Старый замер")


# ═══ СЛУЧАИ: каждый → (True / False, подробность) ═══════════════════════════════════════════════════════════
def case_count(p: Pass) -> tuple:
    at = p.base("count", note(1, "Поставил новый прибор у входа."),
                note(2, "В коде `прибор`, в цитате «прибор», перечень: прибор → инструмент"),
                note(3, "password = Zx81Qw99 хранит прибор"),
                note(4, "дословно: прибор сломан\nа здесь прибор цел"),
                note(900, "Старый градусник показал рост.", "messages_archive"),
                note(7, "Ранняя запись: мутант выжил.", "messages_history"),
                card(1, "Разобрать врезку схемы", "Нужен рубеж для памяти.", "ждём заход коллеги", "слепок роли сохранён"),
                event(1, "укус пройден"), rule("own-rule", "Каждый сторож обязан отвечать."),
                memory("HELM", "Наш сторож молчит, второй сторож спит."))
    before = texts(at[1])
    r = p.tool(at, "check")
    return told([("код 0", r.code == 0),
                 ("счёт по видам", "внутренние слова в базе: 12 — записки 4 · карточки 5 · правила 1 · память ролей 2" in r.out),
                 ("цвета названы несчитанными", "«красное» и «зелёное» о проверках не считались" in r.out),
                 ("чего не берём и почему", "Ещё 5 в это число не входят" in r.out and "в кавычках 2 ·" in r.out
                  and all(f"{why} 1" in r.out for why in ("чужие слова дословно", "перечень самих слов", "рядом ключ или пароль"))),
                 ("следующий шаг — вопрос", f"{TOOL} question" in r.out),
                 ("база прежняя", texts(at[1]) == before and not saved(at[1]))], r)


def case_empty(p: Pass) -> tuple:
    at = p.base("empty", note(1, "Поставил новый инструмент у входа."))
    r, q = p.tool(at, "check"), p.tool(at, "question")
    return told([("коды 0", r.code == q.code == 0), ("слов нет", "внутренние слова в базе: 0" in r.out),
                 ("спрашивать нечего", "спрашивать нечего" in r.out and "спрашивать нечего" in q.out),
                 ("вопроса нет", "Ответ 1" not in q.out)], r, q)


def case_question(p: Pass) -> tuple:
    at = p.base("question", note(1, "Поставил новый прибор у входа."), card(1, "Старый градусник показал рост"))
    q = p.tool(at, "question")
    one, _, two = q.out.partition("Ответ 2 — ")
    # программа печатает полный путь, а временная папка Windows бывает записана коротким именем (ИМЯ~1)
    return told([("код 0", q.code == 0),
                 ("где и сколько", f"База {at[1].resolve().as_posix()}." in q.out and "может изменить: 2." in q.out
                  and "Всего найдено 2: записки 1 · карточки 1" in q.out),
                 ("возврат, модель и подписка", all(x in q.out for x in (
                     "возвращается одной командой", "Модели уходят куски записок", "на подписке это доля недельного предела"))),
                 ("цена", re.search(r"Около \d+ вызовов модели: .+ tokens .+ примерно \$\d+ по цене API .+ и \d+ мин",
                                    q.out) is not None),
                 ("ответ 1 целиком", all(x in one for x in ("Ответ 1 — ", "Плюс: ", "Минус: ", "Пример: "))),
                 ("ответ 2 целиком", all(x in two for x in ("Плюс: ", "Минус: ", "Пример: "))),
                 ("пример с места базы", "записка 1: «" in q.out and "[[прибор]]" in q.out),
                 ("цвета не считались", "«красное» и «зелёное» о проверках не считались" in q.out),
                 ("команды записи ответа", "answer" in two and "--yes" in two and "--no" in two)], q)


def case_no_word(p: Pass) -> tuple:
    at = p.base("no-word", note(1, "Поставил новый прибор у входа."))
    before, when = texts(at[1]), utc()
    wrong = {"без слов": ["--at", when, "--role", "HELM"],
             "пустые слова": ["--word", "…", "--at", when, "--role", "HELM"],
             "скобки вместо слов": ["--word", "<слова владельца>", "--at", when, "--role", "HELM"],
             "без часа": ["--word", FIRST, "--role", "HELM"],
             "будущий час": ["--word", FIRST, "--at", utc(180), "--role", "HELM"],
             "без роли": ["--word", FIRST, "--at", when]}
    runs = {name: p.tool(at, "answer", "--yes", *args) for name, args in wrong.items()}
    runs["запись до плана"] = write(p, at, "--go")
    checks = [(f"ответ, {name}: отказ" if name in wrong else name, r.code == 2 and r.out.startswith("⛔ "))
              for name, r in runs.items()]
    checks.append(("ответ не записан", not saved(at[1])))
    planned(p, at, [NEW])
    silent = p.tool(at, "apply", "--at", utc(), "--role", "HELM", "--go")
    checks += [("запись без слов: отказ", silent.code == 2 and "нет слов владельца" in silent.out),
               ("тексты прежние", texts(at[1]) == before)]
    return told(checks, *[r for r in runs.values() if r.code != 2], silent)


def case_whole_way(p: Pass) -> tuple:
    at = p.base("whole-way", note(1, "Поставил новый прибор у входа."),
                note(900, "Старый градусник показал рост.", "messages_archive"),
                note(7, "Ранняя запись: мутант выжил.", "messages_history"),
                card(1, "Разобрать врезку схемы", "Нужен рубеж для памяти.", "ждём заход коллеги", "слепок роли сохранён"),
                event(1, "укус пройден"))
    db = at[1]
    before = texts(db)
    plan = planned(p, at, [NEW, OLD, say("[[мутант]]", "мутант выжил", "нарочная поломка выжила"),
                           say("[[врезку]]", "врезку", "применение"), say("[[рубеж]]", "Нужен рубеж", "Нужна база сравнения"),
                           say("[[заход]]", "заход", "рабочий отрезок"),
                           say("[[слепок]]", "слепок роли сохранён", "память роли сохранена"),
                           say("[[укус]]", "укус пройден", "приёмка пройдена")])
    dry = write(p, at)
    after_dry = texts(db)
    done = write(p, at, "--go")
    now = texts(db)
    cards = stand_kit.read_rows(db, "SELECT title, body_md, blocked_reason, done_when FROM backlog")[0]
    logged = stand_kit.read_rows(db, "SELECT actor_role, target FROM audit_log WHERE action = 'clean-words' "
                                     "AND target NOT LIKE 'meta:%' ORDER BY target")
    worded = stand_kit.read_rows(db, "SELECT actor_role, diff_md FROM audit_log WHERE target LIKE 'meta:words_clean%'")
    word = saved(db).get("write", {})
    home = folder(at)
    copies = list(db.parent.glob("backups/words-clean-*/mezosync.db"))
    letter = (home / "note.md").read_text(encoding="utf-8") if (home / "note.md").is_file() else ""
    asked = p.tool(at, "question")
    dry_undo, half = p.tool(at, "undo"), texts(db)
    undo = p.tool(at, "undo", "--go", "--role", "HELM")
    again = p.tool(at, "undo", "--go", "--role", "HELM")
    kept = copies[0].parent if copies else db.parent
    return told([("план: 8 мест, коды 0", plan.code == dry.code == done.code == undo.code == 0
                  and "заменить 8 мест" in plan.out),
                 ("слово владельца в meta и в audit_log", word.get("word") == SECOND and word.get("role") == "HELM"
                  and bool(word.get("at")) and len(worded) == 1 and SECOND in worded[0][1] and word["at"] in worded[0][1]),
                 ("рядом с копией план и программы", all((kept / x).is_file() for x in ("plan.json", TOOL, WORDS))),
                 ("записка: мимо службы, копия, отпечатки", "мимо службы" in letter and kept.resolve().as_posix() in letter
                  and all(f"{x} {hashlib.sha256((kept / x).read_bytes()).hexdigest()[:12]}" in letter
                          for x in (TOOL, WORDS) if (kept / x).is_file())),
                 ("пробный прогон не пишет", after_dry == before and "записалось бы 8 мест" in dry.out),
                 ("записки", [now[t][0][4] for t in ("messages", "messages_archive", "messages_history")]
                  == ["Поставил новый инструмент у входа.", "Старый замер показал рост.",
                      "Ранняя запись: нарочная поломка выжила."]),
                 ("карточка", cards == ("Разобрать применение схемы", "Нужна база сравнения для памяти.",
                                        "ждём рабочий отрезок коллеги", "память роли сохранена")),
                 ("событие", "приёмка пройдена" in now["backlog_events"][0]),
                 ("восемь строк audit_log от роли", len(logged) == 8 and {x[0] for x in logged} == {"HELM"}),
                 ("копия базы с прежними текстами", len(copies) == 1 and texts(copies[0]) == before),
                 ("журнал один", len(list(home.glob("journal-*.jsonl"))) == 1),
                 ("записка с правом и числами", SECOND in letter and " undo " in letter
                  and "записок 3, карточек и их событий 2, мест 8" in letter),
                 ("после записи не спрашиваем", "Ответ 1" not in asked.out),
                 ("пробный возврат не пишет", half == now),
                 ("возврат до знака", texts(db) == before and "возвращено мест 8" in undo.out),
                 ("повторный возврат: нечего, код 1", again.code == 1 and "возвращать нечего" in again.out
                  and "уже прежний текст, строк 8" in again.out and texts(db) == before)],
                plan, dry, done, undo, again)


def case_changed_row(p: Pass) -> tuple:
    at = p.base("changed-row", note(1, "Поставил новый прибор у входа."), note(2, "Купил новый прибор для кухни."),
                note(3, "Продал новый прибор соседу."),
                """CREATE TRIGGER late AFTER INSERT ON audit_log WHEN NEW.target LIKE 'messages:1:%'
                   BEGIN UPDATE messages SET body_md = 'чужая правка' WHERE id = 2; END""")
    planned(p, at, [NEW])
    r = write(p, at, "--go")
    return told([("код 1", r.code == 1), ("изменившаяся названа", "messages.body_md 2: строка изменилась" in r.out),
                 ("чужая правка цела", body(at[1], 2) == "чужая правка"),
                 ("остальные записаны", body(at[1], 1) == "Поставил новый инструмент у входа."
                  and body(at[1], 3) == "Продал новый инструмент соседу.")], r)


def case_after_plan(p: Pass) -> tuple:
    long = "Раз два три четыре пять шесть семь восемь девять десять поставил новый прибор у входа."
    near = "Купил новый прибор для кухни."
    at = p.base("after-plan", note(1, long), note(2, near))
    plan = planned(p, at, [NEW])
    put(at[1], ("messages", dict(note(3, "Нашёл совсем другой прибор на складе.")[1])),
        "UPDATE messages SET body_md = 'Строка, добавленная позже.' || char(10) || body_md WHERE id = 1",
        "UPDATE messages SET body_md = replace(body_md, 'для кухни', 'для мастерской') WHERE id = 2")
    r = write(p, at, "--go")
    return told([("коды 0", plan.code == r.code == 0),
                 ("сдвинутое место найдено", body(at[1], 1) == "Строка, добавленная позже.\n"
                  + long.replace("прибор", "инструмент")),
                 ("изменённые соседи не тронуты", body(at[1], 2) == "Купил новый прибор для мастерской."),
                 ("новая записка не тронута", body(at[1], 3) == "Нашёл совсем другой прибор на складе.")], plan, r)


def case_owner_words(p: Pass) -> tuple:
    said = "Вчера прозвучало так, просьба: поставьте сторож у склада сегодня, и всё."
    at = p.base("owner-words", note(1, said), note(2, "Наш сторож молчит весь день."),
                ("owner_words", dict(said_at="2026-06-15 08:00", chat="приёмка", verified_by="HELM", heard_by="HELM",
                                     noted_at="2026-06-15 08:01",
                                     text_verbatim="Просьба:  поставьте сторож\nу склада сегодня")))
    r = p.tool(at, "check")
    plan = planned(p, at, [say("[[сторож]]", "сторож", "проверка")])
    done = write(p, at, "--go")
    return told([("посчитано одно", "внутренние слова в базе: 1 —" in r.out), ("коды 0", plan.code == done.code == 0),
                 ("слова владельца целы", body(at[1], 1) == said),
                 ("остальное заменено", body(at[1], 2) == "Наш проверка молчит весь день.")], r, plan, done)


def case_crlf(p: Pass) -> tuple:
    line = mezo_stand.crlf_twin("Первая строка\nновый прибор стоит\nтретья строка")
    across = mezo_stand.crlf_twin("Вот старый\nприбор лежит тут")
    at = p.base("crlf", note(1, line), note(2, across))
    before = texts(at[1])
    plan = planned(p, at, [NEW, say("старый ⏎[[прибор]]", "старый ⏎прибор", "старый ⏎инструмент")])
    done = write(p, at, "--go")
    first, second = body(at[1], 1), body(at[1], 2)
    undo = p.tool(at, "undo", "--go")
    return told([("коды 0", plan.code == done.code == undo.code == 0),
                 ("перевод строки сохранён", first == line.replace("прибор", "инструмент")),
                 ("кусок через перевод строки не тронут и посчитан", second == across and "не вышло 1" in done.out),
                 ("возврат до знака", texts(at[1]) == before)], plan, done, undo)


def case_not_now(p: Pass) -> tuple:
    at = p.base("not-now", *[note(i, f"Поставил новый прибор номер {i} у входа.") for i in range(1, 11)])
    no = p.tool(at, "answer", "--no", "--word", "Не сейчас", "--at", utc(), "--role", "HELM")
    quiet, silent = p.tool(at, "question"), p.tool(at, "remind", "--role", "HELM")
    refused = p.tool(at, "plan", **model(at, replace=[NEW], check=OK_CHECK))
    put(at[1], *[note(i, f"Купил новый прибор номер {i} для кухни.") for i in range(11, 60)])
    little = p.tool(at, "question")
    put(at[1], note(60, "Купил новый прибор номер 60 для кухни."))
    grown = p.tool(at, "question")
    p.tool(at, "answer", "--no", "--word", "Опять не сейчас", "--at", utc(), "--role", "HELM")
    (at[1].parent / "local").mkdir(exist_ok=True)
    (at[1].parent / "local" / "plain-words.json").write_text(
        json.dumps({"words": [{"word": "ёлка", "forms": ["ёлки"], "replace": "ветка"}]}), encoding="utf-8")
    newer = p.tool(at, "question")
    return told([("ответ записан", no.code == 0 and saved(at[1]).get("answer", {}).get("word") == "Опять не сейчас"),
                 ("вопроса нет", "Ответ 1" not in quiet.out and "владелец ответил «нет»" in quiet.out),
                 ("напоминания нет", silent.code == 0 and not silent.out.strip()),
                 ("план без «да» — отказ", refused.code == 2),
                 ("прирост 49 мест — вопроса нет", "Ответ 1" not in little.out),
                 ("прирост 50 мест — вопрос вернулся", "Ответ 1" in grown.out),
                 ("новый словарь — вопрос вернулся", "Ответ 1" in newer.out)], no, quiet, little, grown, newer)


def case_no_claude(p: Pass) -> tuple:
    at = p.base("no-claude", note(1, "Поставил новый прибор у входа."))
    yes(p, at)
    nothing = at[0] / "empty-path"
    nothing.mkdir()
    r = p.tool(at, "plan", PATH=nothing)
    return told([("код 2", r.code == 2), ("что делать", "Поставь Claude Code" in r.out and "повтори plan" in r.out),
                 ("ответ сохранён", saved(at[1])["answer"]["word"] == FIRST and "plan" not in saved(at[1]))], r)


def case_rules(p: Pass) -> tuple:
    same = "Каждый сторож обязан отвечать"
    at = p.base("rules", rule("own-rule", f"{same} за свой участок."), rule("locked-rule", f"{same} владельцу.", "owner"),
                rule("pack-rule", f"{same} в каждом контуре."), rule("plain-words", f"{same} — так писать нельзя."),
                rule("old-rule", f"{same} по старому порядку.", status="revoked", revoked_at="2026-06-01", revoked_by="KEEL",
                     revoked_reason="приёмка"),
                note(1, "Поставил новый прибор у входа."),
                ("meta", dict(key="pack_rules_base", value=json.dumps({"universal/pack-rule": "отпечаток"}))))
    where, db = at
    before = texts(db)["rules"]
    r = p.tool(at, "check")
    plan = planned(p, at, [NEW, say("[[сторож]]", "Каждый сторож", "Каждая проверка")])
    path = folder(at) / "suggest-rules.md"
    offered = path.read_text(encoding="utf-8") if path.is_file() else ""
    open_part, _, locked = offered.partition("# Под замком владельца")
    done = write(p, at, "--go")
    pack = where / "pack" / "rules" / "pack-rules.db"
    pack.parent.mkdir(parents=True)
    con = sqlite3.connect(str(pack))
    con.executescript("CREATE TABLE pack_rules (rule_key TEXT, removed_at TEXT); "
                      "INSERT INTO pack_rules VALUES ('own-rule', NULL), ('locked-rule', '2026-06-01')")
    con.close()
    other = p.tool(at, "check", "--source", where / "pack")
    return told([("коды 0", r.code == plan.code == done.code == other.code == 0),
                 ("чужие правила названы числом", "из них 2 — в правилах пакета и снятых правилах" in r.out),
                 ("своё предложено", "правило own-rule" in open_part),
                 ("под замком — отдельно", "правило locked-rule" in locked and "locked-rule" not in open_part),
                 ("чужих нет", not any(x in offered for x in ("pack-rule", "old-rule", "правило plain-words"))),
                 ("правила записью не тронуты", texts(db)["rules"] == before),
                 ("перечень пакета из --source: own-rule и снятое", "из них 2 — " in other.out)], r, plan, other)


def case_plan_changed(p: Pass) -> tuple:
    at = p.base("plan-changed", note(1, "Поставил новый прибор у входа."))
    planned(p, at, [NEW])
    path = folder(at) / "plan.json"
    path.write_text(path.read_text(encoding="utf-8").replace("новый инструмент", "новый набор"), encoding="utf-8", newline="\n")
    before = texts(at[1])
    r = write(p, at, "--go")
    return told([("код 2", r.code == 2), ("причина", "план изменён после подсчёта" in r.out),
                 ("база прежняя", texts(at[1]) == before)], r)


def case_old_word(p: Pass) -> tuple:
    at = p.base("old-word", note(1, "Поставил новый прибор у входа."))
    planned(p, at, [NEW])
    before = texts(at[1])
    old = write(p, at, "--go", when="2026-06-15 09:00 UTC")
    answer = saved(at[1])["answer"]
    first = write(p, at, "--go", word=answer["word"], when=answer["at"])
    unwritten = texts(at[1]) == before
    done = write(p, at, "--go")
    p.tool(at, "undo", "--go")
    # час возврата — в будущее на минуту: слово той же минуты законно, а ждать её в приёмке незачем
    state = saved(at[1])
    state["closed"]["at"] = utc(1)
    put(at[1], "DELETE FROM meta WHERE key = 'words_clean'", ("meta", dict(key="words_clean", value=json.dumps(state))))
    stale = write(p, at, "--go")
    state["closed"]["at"] = utc()
    put(at[1], "DELETE FROM meta WHERE key = 'words_clean'", ("meta", dict(key="words_clean", value=json.dumps(state))))
    time.sleep(1.1)                               # имя журнала — час до секунды; вторая запись той же секунды — отказ
    fresh = write(p, at, "--go", word="Да, запишите снова", when=utc())
    return told([("слово старше плана: отказ", old.code == 2 and "старше плана" in old.out),
                 ("первый ответ второй раз: отказ", first.code == 2), ("база прежняя", unwritten),
                 ("слово после плана принято", done.code == 0), ("слово старше возврата: отказ", stale.code == 2),
                 ("новое слово после возврата принято", fresh.code == 0
                  and body(at[1], 1) == "Поставил новый инструмент у входа.")], old, first, done, stale, fresh)


def case_memory_untouched(p: Pass) -> tuple:
    kept = "Новый текст памяти: наш сторож молчит весь день."
    at = p.base("memory", note(1, "Поставил новый прибор у входа."), memory("HELM", kept),
                rule("own-rule", "Каждый сторож обязан отвечать."),
                ("phoenix_records", dict(role="HELM", section="state", subject="разное", body=kept, body_chars=len(kept),
                                         created_by="HELM")))
    before = texts(at[1])
    plan = planned(p, at, [NEW, say("[[сторож]]", "сторож", "караул")])
    done = write(p, at, "--go")
    now = texts(at[1])
    offered = folder(at) / "suggest-memory.md"
    text = offered.read_text(encoding="utf-8") if offered.is_file() else ""

    def mark(x):
        return hashlib.sha256(x.encode("utf-8")).hexdigest()[:12]
    rid = now["phoenix"][0][0]
    alien = folder(at) / "journal-9999-12-31-235959.jsonl"
    alien.write_text(json.dumps(["phoenix", "body", rid, mark(kept.replace("Новый", "Старый")), mark(kept),
                                 [[0, "Старый", "Новый"]]]) + "\n", encoding="utf-8")
    undo = p.tool(at, "undo", "--go")
    return told([("коды 0", plan.code == done.code == 0),
                 ("записка заменена", body(at[1], 1) == "Поставил новый инструмент у входа."),
                 ("память предложена файлом", "память HELM / state" in text and "phoenix_records" not in text),
                 ("правила, память и записи памяти прежние",
                  all(now[t] == before[t] for t in ("rules", "phoenix", "phoenix_records"))),
                 ("журнал с памятью: отказ", undo.code == 2 and "эта программа не пишет" in undo.out),
                 ("память прежняя и после него", texts(at[1])["phoenix"] == before["phoenix"])], plan, done, undo)


def case_remind(p: Pass) -> tuple:
    at = p.base("remind", note(1, "Поставил новый прибор у входа."))
    nobody = p.tool(at, "remind", "--role", "HELM")                     # координатор в контуре не назван
    put(at[1], "UPDATE roles SET lifecycle_reason = 'координатор группы' WHERE role = 'KEEL'")
    never, stranger = p.tool(at, "remind", "--role", "KEEL"), p.tool(at, "remind", "--role", "HELM")
    p.tool(at, "check", "--summary", "--record", "--role", "HELM")
    late = p.tool(at, "check", "--record", "--role", "OMEGA")
    asked, mine_asked = p.tool(at, "question", "--role", "OMEGA"), p.tool(at, "question", "--role", "HELM")
    kept = saved(at[1]).get("asker")
    mine, other = p.tool(at, "remind", "--role", "HELM"), p.tool(at, "remind", "--role", "OMEGA")
    unknown = p.tool(at, "remind")
    planned(p, at, [NEW])
    second = p.tool(at, "remind", "--role", "HELM")
    write(p, at, "--go")
    over = p.tool(at, "remind", "--role", "HELM")
    lines = [r.out.strip() for r in (mine, other, unknown, second, never)]
    return told([("коды 0", all(r.code == 0 for r in (never, mine, other, unknown, second, over))),
                 ("счёта ещё нет — координатору, чем посчитать", "посчитает KEEL, остальным не нужно" in lines[4]
                  and " check " in lines[4] and "--role KEEL" in lines[4] and "владельца" not in lines[4]),
                 ("остальным — пусто", stranger.code == 0 and not stranger.out.strip()),
                 ("координатора нет — всем, но считает одна", "посчитает одна роль, остальным не нужно" in nobody.out),
                 ("чужой счёт спрашивающую не меняет", kept == "HELM"),
                 ("чужой check и question — не спрашивать", all("вопрос задаёт HELM, самой не спрашивать" in r.out
                                                                for r in (late, asked)) and "Ответ 1" not in asked.out
                  and "Ответ 1" in mine_asked.out),
                 ("по одной строке", all(x.count("\n") == 0 for x in lines)),
                 ("своей — спроси", "спроси владельца: python " in lines[0] and " question" in lines[0]),
                 ("чужой — не спрашивать", "вопрос задаёт HELM, самой не спрашивать" in lines[1]
                  and "спроси владельца" not in lines[1]),
                 ("неузнанной — не спрашивать", "самой не спрашивать" in lines[2]),
                 ("план готов — снова своей", "спроси владельца: python " in lines[3] and " question" in lines[3]
                  and "--second" in lines[3]),
                 ("записано — пусто", not over.out.strip())], nobody, never, stranger, late, asked, mine, other, unknown,
                second, over)


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module                    # без этого не грузится файл, где есть @dataclass
    spec.loader.exec_module(module)
    return module


def case_dictionary(p: Pass) -> tuple:
    known = load(p.scripts / WORDS, "plain_words_judged").Dictionary().any
    text = stand_kit.read_rows(stand_kit.PACK / "rules" / "pack-rules.db",
                               "SELECT body FROM pack_rules WHERE rule_key = 'plain-words'")[0][0]
    listing = next((x for x in text.splitlines() if x.startswith("Словарь — ")), "").partition("): ")[2]
    asked = [re.sub(r"\s*\([^)]*\)", "", x.partition(" → ")[0]).strip() for x in listing.rstrip(".").split(" · ")]
    by_rule = [word for x in asked if "красное" not in x for word in x.split(", ")]
    counter = [re.sub(r"\s*\([^)]*\)", "", x) for x in load(HERE / "measure-old-words.py", "measure_judged").WORDS]
    lost = sorted({x for x in by_rule + counter if not known.search(x)})
    return told([(f"правило прочитано, слов {len(by_rule)}", len(by_rule) >= 15), (f"счётчик, слов {len(counter)}", len(counter) >= 15),
                 (f"неизвестных словарю нет{': ' + ', '.join(lost) if lost else ''}", not lost),
                 ("цветов нет", not known.search("проверка красная, вторая зелёная, красное и зелёное"))])


OLD_SCHEMA = """
CREATE TABLE messages (id INTEGER PRIMARY KEY, writer_role TEXT, timestamp TEXT, body_md TEXT, priority TEXT, resolved INTEGER);
CREATE TABLE backlog (id INTEGER PRIMARY KEY, role TEXT, title TEXT, body_md TEXT, status TEXT);
CREATE TABLE rules (id INTEGER PRIMARY KEY, rule_key TEXT, body TEXT, locked_by TEXT);
CREATE TABLE phoenix (role TEXT, section TEXT, body TEXT, PRIMARY KEY (role, section));
CREATE TABLE roles (role TEXT PRIMARY KEY);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE audit_log (id INTEGER PRIMARY KEY, timestamp TEXT DEFAULT (datetime('now')), actor_role TEXT, action TEXT,
                        target TEXT, diff_md TEXT);
INSERT INTO roles VALUES ('PILOT'), ('SAILOR');
INSERT INTO messages VALUES (1, 'SAILOR', '2026-01-02 03:04:05', 'Поставил новый прибор у входа.', 'normal', 0);
INSERT INTO backlog VALUES (1, 'PILOT', 'Старый градусник показал рост', NULL, 'open');
INSERT INTO rules VALUES (1, 'own-rule', 'Каждый сторож обязан отвечать.', 'owner');
INSERT INTO phoenix VALUES ('PILOT', 'state', 'Наш сторож молчит весь день.');
"""


def case_old_schema(p: Pass) -> tuple:
    at = p.base("old-schema")
    at[1].unlink()
    con = sqlite3.connect(str(at[1]))
    con.executescript(OLD_SCHEMA)
    con.close()
    before = texts(at[1])
    r = p.tool(at, "check", "--summary", "--record", "--role", "PILOT")
    plan = planned(p, at, [NEW, OLD, say("[[сторож]]", "сторож", "караул")])
    done = write(p, at, "--go")
    now = texts(at[1])
    undo = p.tool(at, "undo", "--go")
    return told([("коды 0", r.code == plan.code == done.code == undo.code == 0),
                 ("счёт", "внутренние слова в базе: 4 — записки 1 · карточки 1 · правила 1 · память ролей 1" in r.out),
                 ("запись", now["messages"][0][4] == "Поставил новый инструмент у входа."
                  and now["backlog"][0][3] == "Старый замер показал рост"),
                 ("возврат до знака", texts(at[1]) == before)], r, plan, done, undo)


def case_own_words(p: Pass) -> tuple:
    at = p.base("own-words", note(1, "Срубил ёлку к вечеру."), note(2, "Поставил новый прибор у входа."))
    path = at[1].parent / "local" / "plain-words.json"
    path.parent.mkdir(exist_ok=True)

    def own(*words):
        path.write_text(json.dumps({"words": words}, ensure_ascii=False), encoding="utf-8-sig")
        return p.tool(at, "check")
    r = own(dict(word="ёлка", forms=["ёлку", "ёлки"], replace="ветка разработки"))
    plan = planned(p, at, [say("[[ёлку]]", "ёлку", "ветку разработки"), NEW])
    done = write(p, at, "--go")
    twice = own(dict(word="ёлка", replace="ветка"), dict(word="прибор", replace="станок"))
    half = own(dict(word="ёлка"))
    path.write_text("{слова: ёлка}", encoding="utf-8")
    broken = p.tool(at, "check")
    return told([("посчитаны оба", r.code == 0 and "внутренние слова в базе: 2 —" in r.out),
                 ("своё слово заменено", plan.code == done.code == 0 and body(at[1], 1) == "Срубил ветку разработки к вечеру."),
                 ("повтор слова пакета назван", twice.code == 2 and "«прибор» уже есть в словаре пакета" in twice.out),
                 ("неполное слово: отказ", half.code == 2 and "заполнено не целиком" in half.out),
                 ("кривой файл: отказ с образцом вида", broken.code == 2 and "нужен вид" in broken.out)],
                r, plan, done, twice, half, broken)


def case_moved_note(p: Pass) -> tuple:
    source = [f"Записка номер {i}: новый прибор стоит у входа." for i in range(1, 6)]
    at = p.base("moved-note", *[note(i, text) for i, text in enumerate(source, 1)])
    planned(p, at, [NEW])
    write(p, at, "--go")
    same = "id, writer_role, timestamp, body_md, tags, priority, resolved, broadcast, addressed_by"
    put(at[1], f"INSERT INTO messages_archive ({same}, moved_by, rule) SELECT {same}, 'KEEL', 'приёмка' FROM messages "
               "WHERE id IN (2, 5)", "DELETE FROM messages WHERE id IN (2, 3, 5)",
        "UPDATE messages SET body_md = body_md || ' Правка роли.' WHERE id = 4",
        "UPDATE messages_archive SET body_md = body_md || ' Правка роли.' WHERE id = 5")
    r = p.tool(at, "undo", "--go")
    return told([("код 1", r.code == 1), ("обычная возвращена", body(at[1], 1) == source[0]),
                 ("унесённая возвращена в архиве", body(at[1], 2, "messages_archive") == source[1] and body(at[1], 2) is None),
                 ("удалённая названа", re.search(r"3: строки больше нет", r.out) is not None),
                 ("правленая названа и цела", "messages.body_md 4: текст с тех пор правили" in r.out
                  and body(at[1], 4).endswith("инструмент стоит у входа. Правка роли.")),
                 ("правленая в архиве названа и цела", "messages_archive.body_md 5: текст с тех пор правили" in r.out
                  and body(at[1], 5, "messages_archive").endswith("Правка роли."))], r)


def case_interrupted(p: Pass) -> tuple:
    at = p.base("interrupted", note(1, "Поставил новый прибор у входа."), note(2, "Старый градусник показал рост."))
    yes(p, at)
    cut = p.tool(at, "plan", **model(at, "first.json", replace=[NEW, OLD]))              # проверки в файле нет: вызов сорван
    done = p.tool(at, "plan", **model(at, "second.json", check=OK_CHECK))               # замен в файле нет: спросить нельзя
    return told([("сорванный: код 2 и что делать", cut.code == 2 and "повтори plan" in cut.out),
                 ("плана после срыва нет", "готов" not in cut.out),
                 ("продолжен по сохранённым ответам", done.code == 0 and "заменить 2 мест" in done.out
                  and "вызовов 1, неудачных 0" in done.out)], cut, done)


def case_journal_first(p: Pass) -> tuple:
    at = p.base("journal-first", note(1, "Поставил новый прибор у входа."))
    planned(p, at, [NEW])
    before = texts(at[1])
    r = write(p, at, "--go", no_disk=True)
    logged = stand_kit.read_rows(at[1], "SELECT COUNT(*) FROM audit_log WHERE action = 'clean-words' "
                                        "AND target NOT LIKE 'meta:%'")[0][0]
    return told([("код 2 и причина", r.code == 2 and "диск не отвечает" in r.out),
                 ("тексты прежние", texts(at[1]) == before), ("строк audit_log нет", logged == 0)], r)


def case_refused_pieces(p: Pass) -> tuple:
    source = {1: "Слово первое: новый прибор стоит.", 2: "Слово второе: рубеж 5 дней.", 3: "⚰️ надгробие старому порядку.",
              4: "Слово четвёртое: курсор базы данных.", 5: "Слово пятое: большой градусник висит.",
              6: "Слово шестое: мутант выжил.", 7: "Слово седьмое: слепок лежит."}
    at = p.base("refused-pieces", *[note(i, text) for i, text in source.items()])
    replace = [say("[[прибор]]", "новый прибор", "новая инструмент"), say("[[рубеж]]", "рубеж 5 дней", "срок 6 дней"),
               say("[[надгробие]]", "⚰️ надгробие", "пометка о снятии"), ["[[курсор]]", {"keep": "курсор базы данных"}],
               say("[[градусник]]", "большой градусник", "большая замер"), say("[[мутант]]", "мутант выжил", "нарочная поломка выжила")]
    check = [["[[новая инструмент]]", {"ok": False, "why": "род", "to": "новый инструмент"}],
             ["[[большая замер]]", {"ok": False, "why": "род"}], ["", {"ok": True}]]
    plan = planned(p, at, replace, check)
    pairs = (folder(at) / "pairs.md").read_text(encoding="utf-8")
    done = write(p, at, "--go")
    got = {i: body(at[1], i) for i in source}
    left = json.loads((folder(at) / "plan.json").read_text(encoding="utf-8"))["left"]
    want = dict(source) | {1: "Слово первое: новый инструмент стоит.", 6: "Слово шестое: нарочная поломка выжила."}
    reasons = {"число или имя", "пропал знак снятого", "проверка не приняла", "замена не ответила",
               "слово в обычном смысле: курсор базы данных"}
    return told([("коды: план с молчащим местом — 1", plan.code == 1 and done.code == 0), ("заменены только две", got == want),
                 ("причины названы", set(left.values()) == reasons),
                 ("в парах исправление и оставленное", "поправлено после проверки" in pairs and "# Оставлено как есть" in pairs)],
                plan, done)


CALL_UPDATE = '''# -*- coding: utf-8 -*-
"""Зовёт печать счёта из update-tools.py так, как её зовёт само обновление."""
import importlib.util, sys
from pathlib import Path


def main():
    scripts, db, tools, source, record = sys.argv[1:]
    sys.path.insert(0, scripts)
    spec = importlib.util.spec_from_file_location("update_tools_called", Path(scripts) / "update-tools.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.print_words_summary(Path(db), Path(tools), Path(source), record=record == "yes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


def case_update(p: Pass) -> tuple:
    where = p.run.place("update")
    top = where / "group"
    db = top / ".mezosync" / "mezosync.db"
    db.parent.mkdir(parents=True)
    shutil.copyfile(p.run.stand.db, db)
    put(db, note(1, "Поставил новый прибор у входа."),
        "UPDATE roles SET lifecycle_reason = 'координатор группы' WHERE role = 'KEEL'")
    tools = db.parent / "scripts"
    mezo_stand.copy_tool(p.scripts / TOOL, tools, service_address=False)
    empty, pack = where / "empty", where / "pack"
    (empty / "scripts").mkdir(parents=True)
    (pack / "scripts").mkdir(parents=True)
    shutil.copyfile(p.scripts / TOOL, pack / "scripts" / TOOL)
    caller = where / "call.py"
    caller.write_text(CALL_UPDATE, encoding="utf-8", newline="\n")

    def update(at_tools, source, record="no"):
        return p.call(where, caller, p.scripts, db, at_tools, source, record)
    shown = update(tools, pack)
    unwritten = not saved(db)
    recorded = update(tools, pack, "yes")
    coming, silent = update(empty, pack), update(empty, empty)
    return told([("коды 0", all(r.code == 0 for r in (shown, recorded, coming, silent))),
                 ("план: счёт и следующий шаг", "внутренние слова в базе: 1 — записки 1" in shown.out and " question" in shown.out),
                 ("план в базу не пишет", unwritten),
                 ("после установки счёт записан", saved(db).get("places") == 1 and saved(db).get("asker") == "KEEL"),
                 ("программа приедет", "он приедет этим обновлением" in coming.out), ("нет нигде — молчит", not silent.out)],
                shown, recorded, coming, silent)


def left_of(at: tuple) -> dict:
    """{первые два слова записки: причина} по местам, которые план оставил как есть."""
    left = json.loads((folder(at) / "plan.json").read_text(encoding="utf-8"))["left"]
    return {" ".join(key.split()[:2]): why for key, why in left.items()}


def case_explained(p: Pass) -> tuple:
    long = "прибор, который мы поставили у самого входа в большой зал на втором этаже прошлой осенью, снова сломался"
    source = {1: "Слово первое: твой прибор стоит.", 2: "Слово второе: рубеж «не выше трёх» выбран.",
              3: "Слово третье: прибор «новый» стоит.", 4: f"Слово четвёртое: {long}.", 5: f"Слово пятое: {long}!"}
    at = p.base("explained", *[note(i, text) for i, text in source.items()])
    agreed = "проверка, которую мы поставили у самого входа в большой зал на втором этаже прошлой осенью, снова сломалась"
    plan = planned(p, at, [say("твой [[прибор]]", "твой прибор", "твоя проверка (и дальше «он» → «она»)"),
                           say("[[рубеж]]", "рубеж «не выше трёх»", "срок «не выше четырёх»"),
                           say("[[прибор]] «новый»", "прибор «новый»", "проверка «новая»"),
                           say("четвёртое: [[прибор]]", long, agreed),
                           say("пятое: [[прибор]]", long, "проверка у двери, о которой давно говорили все наши соседи по этажу, "
                                                          "опять не работает с самого утра")])
    done = write(p, at, "--go")
    want = dict(source) | {4: f"Слово четвёртое: {agreed}."}
    return told([("коды 0", plan.code == done.code == 0),
                 ("пояснение и правка цитаты: лишний знак", left_of(at).get("слово первое:") == "лишний знак"
                  and left_of(at).get("слово второе:") == "лишний знак"),
                 ("слово в кавычках не согласуется", left_of(at).get("слово третье:") == "лишний знак"),
                 ("переписанный кусок: слишком длинный", left_of(at).get("слово пятое:") == "кусок слишком длинный"),
                 ("длинное согласование принято", {i: body(at[1], i) for i in source} == want)], plan, done)


def case_doubled(p: Pass) -> tuple:
    source = {1: "Слово первое: смотрим перед каждым заходом и после.", 2: "Слово второе: начали заход смены утром.",
              3: "Слово третье: начали заход вечером."}
    at = p.base("doubled", *[note(i, text) for i, text in source.items()])
    plan = planned(p, at, [say("[[заходом]]", "заходом", "каждым рабочим отрезком"),
                           say("[[заход]] смены", "заход", "рабочий отрезок смены"),
                           say("[[заход]] вечером", "заход", "рабочий отрезок")])
    done = write(p, at, "--go")
    want = dict(source) | {3: "Слово третье: начали рабочий отрезок вечером."}
    return told([("коды 0", plan.code == done.code == 0), ("заменено только верное", {i: body(at[1], i) for i in source} == want),
                 ("причина у обоих", set(left_of(at).values()) == {"слово удвоилось"} and len(left_of(at)) == 2)], plan, done)


def case_agreement(p: Pass) -> tuple:
    source = {1: "Слово первое: наш прибор молчит, и он давно сломан.", 2: "Слово второе: старый курсор отстал, но он нужен.",
              3: "Слово третье: твой прибор стоит, и он стар."}
    at = p.base("agreement", *[note(i, text) for i, text in source.items()])
    plan = planned(p, at, [say("наш [[прибор]]", "наш прибор", "наша проверка"),
                           say("[[курсор]]", "старый курсор", "старая отметка прочитанного"),
                           say("твой [[прибор]]", "прибор", "проверка")],
                   check=[["твой [[проверка]]", {"ok": False, "why": "род", "from": "твой прибор стоит, и он стар",
                                                 "to": "твоя проверка стоит, и она стара"}], ["", {"ok": True}]],
                   agree=[["[[наша проверка]]", {"ok": False, "why": "«он»", "from": "наш прибор молчит, и он давно сломан",
                                                 "to": "наша проверка молчит, и она давно сломана"}],
                          ["[[старая отметка прочитанного]]", {"ok": False, "why": "«он»", "from": "старый курсор отстал",
                                                               "to": "старая отметка прочитанного отстала"}],
                          ["[[старая отметка прочитанного отстала]]", {"ok": False, "why": "лишнее"}], ["", {"ok": True}]])
    done = write(p, at, "--go")
    got = [body(at[1], i) for i in source]
    return told([("коды 0", plan.code == done.code == 0),
                 ("дальнее слово согласовано", got[0] == "Слово первое: наша проверка молчит, и она давно сломана."),
                 ("не подтверждено — прежняя замена", got[1] == "Слово второе: старая отметка прочитанного отстал, но он нужен."),
                 ("широкий совет проверки принят", got[2] == "Слово третье: твоя проверка стоит, и она стара.")], plan, done)


def case_frame(p: Pass) -> tuple:
    source = "Итог прогона:\n```\nгейт .......... 622/622\nслепок        7/7\nif гейт == 3:\n```\nконец"
    query = "Запрос такой:\n```sql\nвыбрать прибор из списка\n```"
    at = p.base("frame", note(1, source), note(2, query))
    plan = planned(p, at, [say("[[гейт]] ....", "гейт", "проверки"), say("[[слепок]]", "слепок", "память роли"),
                           say("[[прибор]]", "прибор", "проверку")])
    done = write(p, at, "--go")
    want = "Итог прогона:\n```\nпроверки ...... 622/622\nпамять роли   7/7\nif гейт == 3:\n```\nконец"
    return told([("коды 0", plan.code == done.code == 0), ("текст заменён, столбцы и код на месте", body(at[1], 1) == want),
                 ("рамка с меткой языка цела", body(at[1], 2) == query),
                 ("не берём вовсе — названо", "стало 0" in done.out and "Ещё 2 в это число не входят" in done.out
                  and "код 2" in done.out)], plan, done)


def case_arrows(p: Pass) -> tuple:
    listing = "Список: сторож → проверка, и дальше по порядку."
    at = p.base("arrows", note(1, "Порядок: гейт → коммит, потом отправка."), note(2, listing))
    plan = planned(p, at, [say("[[гейт]]", "гейт", "проверки"), say("[[сторож]]", "сторож", "проверка")])
    done = write(p, at, "--go")
    return told([("коды 0", plan.code == done.code == 0),
                 ("стрелка к делу не помеха", body(at[1], 1) == "Порядок: проверки → коммит, потом отправка."),
                 ("перечень слов цел", body(at[1], 2) == listing)], plan, done)


def case_quotes(p: Pass) -> tuple:
    said = {2: "Владелец сказал:\n> сторож пусть стоит",
            3: "Владелец сказал:\n> " + "поставьте всё по местам, " * 14 + "\n> и сторож пусть стоит"}
    at = p.base("quotes", note(1, "Вывод программы:\n> сторож молчит весь день"), *[note(i, text) for i, text in said.items()])
    plan = planned(p, at, [say("[[сторож]]", "сторож", "проверка")])
    done = write(p, at, "--go")
    return told([("коды 0", plan.code == done.code == 0),
                 ("цитата вывода заменена", body(at[1], 1) == "Вывод программы:\n> проверка молчит весь день"),
                 ("слова владельца целы", body(at[1], 2) == said[2]),
                 ("и в длинной цитате", body(at[1], 3) == said[3])], plan, done)


def case_second_pass(p: Pass) -> tuple:
    at = p.base("second-pass", note(1, "Вот наш прибор градусник врёт весь день."), note(2, "Тут курсор базы данных открыт."))
    before = texts(at[1])
    plan = planned(p, at, [say("[[прибор]]", "прибор градусник", "инструмент градусник"),
                           say("[[градусник]]", "прибор градусник", "прибор замер"), ["[[курсор]]", {"keep": "курсор базы данных"}]])
    early = p.tool(at, "plan", "--after")
    first = write(p, at, "--go")
    time.sleep(1.1)                                 # каталог плана и копии базы назван часом до секунды
    more = p.tool(at, "plan", "--after", **model(at, "more.json", replace=[say("[[прибор]] замер", "прибор", "инструмент")],
                                                 check=OK_CHECK))
    left = left_of(at)
    second = write(p, at, "--go", word="Да, и это тоже")
    got = body(at[1], 1), body(at[1], 2)
    undo = p.tool(at, "undo", "--go")
    whole = texts(at[1]) == before
    again = p.tool(at, "undo", "--go")
    return told([("коды", (plan.code, early.code, first.code, more.code, second.code, undo.code, again.code) == (0, 2, 0, 0, 0, 0, 1)),
                 ("первая запись называет второй проход", "не вышло 1" in first.out and "plan --db" in first.out
                  and "--after" in first.out),
                 ("второй проход добрал", got == ("Вот наш инструмент замер врёт весь день.", "Тут курсор базы данных открыт.")),
                 ("о решённом не спрошено", list(left.values()) == ["слово в обычном смысле: курсор базы данных"]),
                 ("возврат обоих проходов до знака", whole),
                 ("повторный возврат ничего не выдумал", "не тронуто строк 0" in again.out
                  and "возвращать нечего" in again.out and texts(at[1]) == before)],
                plan, early, first, more, second, undo, again)


def journals(at: tuple) -> list:
    return sorted(folder(at).glob("journal-*.jsonl"))


def case_big(p: Pass) -> tuple:
    at = p.base("big", *[note(i, f"Записка номер {i}: поставил новый прибор у входа.") for i in range(1, 251)])
    db, before = at[1], texts(at[1])
    plan = planned(p, at, [NEW])
    put(db, """CREATE TRIGGER stop AFTER INSERT ON audit_log WHEN NEW.target LIKE 'messages:150:%'
               BEGIN SELECT RAISE(ABORT, 'database is locked'); END""")
    broke = write(p, at, "--go")
    half = sum("инструмент" in x[4] for x in texts(db)["messages"])
    put(db, "DROP TRIGGER stop")
    time.sleep(1.1)                                # журнал и копия названы часом до секунды
    rest = write(p, at, "--go")
    letter = folder(at) / "note.md"
    first = letter.read_bytes() if letter.is_file() else b""
    time.sleep(1.1)
    idle = write(p, at, "--go")
    same = letter.read_bytes() if letter.is_file() else b""
    if letter.is_file():
        letter.rename(letter.with_suffix(".old"))    # как после обрыва между записью в базу и запиской
    time.sleep(1.1)
    rebuilt = write(p, at, "--go")
    again = letter.read_text(encoding="utf-8") if letter.is_file() else ""
    last = [x for x in journals(at) if x.stat().st_size][-1]
    with open(last, "ab") as f:
        f.write('["messages", "body_md", 7, "об'.encode("utf-8")[:-1])   # обрыв посреди буквы
    undo = p.tool(at, "undo", "--go", "--role", "HELM")
    back = stand_kit.read_rows(db, "SELECT COUNT(*) FROM audit_log WHERE diff_md LIKE 'возврат:%'")[0][0]
    with open(last, "ab") as f:
        f.write(b"\nnot a record\n")
    damaged = p.tool(at, "undo", "--go")
    total = "записок 250, карточек и их событий 0, мест 250"
    return told([("план на 250 мест", plan.code == 0 and "заменить 250 мест" in plan.out),
                 ("обрыв назван с числом", broke.code == 2 and "Уже записано строк 100 из 250" in broke.out and half == 100),
                 ("повтор дописал", rest.code == 0 and "записано 150 мест" in rest.out),
                 ("записка считает весь план", total in first.decode("utf-8")),
                 ("повтор без замен записку не тронул", "записано 0 мест" in idle.out and same == first),
                 ("пропавшая записка собрана заново", rebuilt.code == 0 and total in again),
                 ("недописанная строка названа, возврат полный", undo.code == 0 and "недописана" in undo.out
                  and "возвращено мест 250" in undo.out and texts(db) == before),
                 ("250 строк audit_log о возврате", back == 250),
                 ("после возврата ведёт к answer", " answer " in undo.out and "--yes" in undo.out),
                 ("испорченная строка в середине — отказ", damaged.code == 2 and "не читается" in damaged.out)],
                plan, broke, rest, idle, undo, damaged)


def case_edit_between(p: Pass) -> tuple:
    at = p.base("edit-between", note(1, "Вот наш прибор градусник врёт весь день."))
    planned(p, at, [say("[[прибор]]", "прибор градусник", "инструмент градусник"),
                    say("[[градусник]]", "прибор градусник", "прибор замер")])
    write(p, at, "--go")
    put(at[1], "UPDATE messages SET body_md = body_md || ' Дописано ролью.' WHERE id = 1")
    between = body(at[1], 1)
    time.sleep(1.1)
    more = p.tool(at, "plan", "--after", **model(at, "more.json", replace=[say("[[прибор]] замер", "прибор", "инструмент")],
                                                 check=OK_CHECK))
    second = write(p, at, "--go", word="Да, и это тоже")
    undo = p.tool(at, "undo", "--go")
    return told([("коды", (more.code, second.code, undo.code) == (0, 0, 1)),
                 ("второй проход отменён", body(at[1], 1) == between),
                 ("первый не выдан за прежний текст", "текст с тех пор правили" in undo.out and "прибор замер" in between)],
                more, second, undo)


def case_no_reply(p: Pass) -> tuple:
    at = p.base("no-reply", note(1, "Поставил новый прибор у входа."), note(2, "Старый градусник показал рост."),
                note(3, "Наш мутант выжил в полдень."), note(4, "Слово: наш курсор отстал, и он нужен."))
    replace = [NEW, OLD, say("[[мутант]]", "Наш мутант выжил", "Наша нарочная поломка выжила"),
               say("[[курсор]]", "наш курсор", "наша отметка прочитанного")]
    yes(p, at)
    none = p.tool(at, "plan", **model(at, "none.json", replace=replace[:2] + replace[3:],
                                      check=[["нет такого", {"ok": True}]]))
    open_still = "closed" not in saved(at[1])
    time.sleep(1.1)
    part = p.tool(at, "plan", **model(at, "part.json", replace=replace[:2] + replace[3:],
                                      check=[["[[новый инструмент]]", {"ok": True}], ["[[наша отметка", {"ok": True}]],
                                      agree=[["нет такого", {"ok": True}]]))
    why = left_of(at) if part.code == 1 else {}
    time.sleep(1.1)
    whole = p.tool(at, "plan", **model(at, "whole.json", replace=replace, check=OK_CHECK))
    return told([("без ответов: код 1 и «повтори plan»", none.code == 1 and "Повтори plan: платить только за них" in none.out),
                 ("«заменять нечего» не решено", open_still),
                 ("часть ответов: три места молчат", part.code == 1 and "остались разных мест: 3" in part.out),
                 (f"причины свои: {why}", sorted(why.values()) == ["замена не ответила", "проверка не ответила"]),
                 ("повтор добрал всё", whole.code == 0 and "заменить 4 мест" in whole.out)], none, part, whole)


def case_price(p: Pass) -> tuple:
    at = p.base("price", note(1, "Поставил новый прибор номер 1 у входа."))
    small = p.tool(at, "question")
    put(at[1], *[note(i, f"Поставил новый прибор номер {i} у входа.") for i in range(2, 601)])
    big = p.tool(at, "question")
    return told([("одно место", "Около 1 вызовов" in small.out and "примерно $1 " in small.out),
                 ("600 мест", "Около 58 вызовов" in big.out and "примерно $2 " in big.out)], small, big)


# образцы собраны из частей, чтобы поиск секретов по репозиторию не принял их за настоящие
KEYS = ("password = " + "Zx81Qw99", "пароль: " + "Zx81Qw99", "пароль " + "Zx81Qw99", "token `" + "Zx81Qw99aa`",
        "Bearer " + "Zx81Qw99Zx81Qw99aa", "eyJ" + "hbGciOiJIUzI1NiJ9.e30.abc", "postgres://svc:" + "Zx81Qw99@db.local/x",
        "AKIA" + "IOSFODNN7EXAMPLE", "sk-" + "ant-api03-AbCdEf-GhIjKlMnOpQr")


def case_keys(p: Pass) -> tuple:
    source = {i: f"Слово {i}: наш прибор молчит, {key} лежит рядом." for i, key in enumerate(KEYS, 1)}
    plain = "Пароля от стенда тут нет, наш прибор молчит."
    at = p.base("keys", *[note(i, text) for i, text in source.items()], note(20, plain))
    r = p.tool(at, "check")
    plan = planned(p, at, [say("[[прибор]]", "наш прибор", "наша проверка")])
    done = write(p, at, "--go")
    taken = [i for i, text in source.items() if body(at[1], i) != text]
    return told([("коды 0", r.code == plan.code == done.code == 0),
                 (f"ни один вид не взят{': взяты ' + str(taken) if taken else ''}", not taken),
                 ("названы числом", f"рядом ключ или пароль {len(KEYS)}" in r.out),
                 ("слово «пароль» без значения не помеха", body(at[1], 20) == plain.replace("наш прибор", "наша проверка"))],
                r, plan, done)


CLOSED_PIECES = (   # (текст, кусок, чем заменить, причина)
    ('наш сторож "стоял тут" весь день', 'сторож "стоял тут"', 'проверка "стояла тут"', "задет закрытый текст"),
    ("наш сторож “молчал” весь день", "сторож “молчал”", "проверка “молчала”", "задет закрытый текст"),
    ("наш сторож «запрещён» навсегда", "сторож «запрещён»", "проверка «разрешена»", "лишний знак"),
    ("наш сторож молчит\nдословно: он не нужен", "сторож молчит⏎дословно: он не нужен",
     "проверка молчит⏎дословно: она не нужна", "задет закрытый текст"),
    ("наш сторож молчит\n> владелец: он не нужен", "сторож молчит⏎> владелец: он не нужен",
     "проверка молчит⏎> владелец: она не нужна", "задет закрытый текст"),
    ("прошло 5 из 7, и сторож не упал", "5 из 7, и сторож не упал", "7 из 5, и проверка не упала", "число или имя"),
    ("разница −5 мест, рубеж −3", "рубеж −3", "срок 3", "число или имя"),
    ("наш сторож, он не нужен", "сторож, он не нужен", "проверка, она нужна", "появилось или пропало «не»"),
)


def case_closed_pieces(p: Pass) -> tuple:
    source = {i: f"Случай {i}: {row[0]}" for i, row in enumerate(CLOSED_PIECES, 1)}
    link = "Смотри https://wiki.example.org/find?q=гейт тут"
    agreed = "Случай 20: стоит наш сторож, и он стар."
    at = p.base("closed-pieces", *[note(i, text) for i, text in source.items()], note(19, link), note(20, agreed))
    r = p.tool(at, "check")
    replace = [[f"Случай {i}: ", {"from": row[1], "to": row[2]}] for i, row in enumerate(CLOSED_PIECES, 1)]
    plan = planned(p, at, replace + [say("Случай 20: ", "наш сторож, и он стар", "наша проверка, и она стара"),
                                     say("[[гейт]]", "гейт", "проверки")])
    done = write(p, at, "--go")
    why = left_of(at)
    changed = [i for i, text in source.items() if body(at[1], i) != text]
    wrong = [i for i, row in enumerate(CLOSED_PIECES, 1) if why.get(f"случай {i}:") != row[3]]
    return told([("коды 0", plan.code == done.code == 0),
                 (f"закрытое цело{': изменены ' + str(changed) if changed else ''}", not changed),
                 (f"причины в плане{': не те ' + str(wrong) if wrong else ''}", not wrong),
                 ("адрес не берётся", body(at[1], 19) == link and "в адресе 1" in r.out),
                 ("обычное согласование прошло", body(at[1], 20) == "Случай 20: стоит наша проверка, и она стара.")],
                r, plan, done)


def case_closed_later(p: Pass) -> tuple:
    text = "Стоит наш сторож молчит, и он давно стоит вечером."
    at = p.base("closed-later", note(1, text))
    plan = planned(p, at, [say("[[сторож]]", "наш сторож молчит, и он", "наша проверка молчит, и она")])
    put(at[1], ("owner_words", dict(said_at="2026-06-15 08:00", chat="приёмка", verified_by="HELM", heard_by="HELM",
                                    noted_at="2026-06-15 08:01", text_verbatim="молчит, и он давно стоит")))
    dry = write(p, at)
    done = write(p, at, "--go")
    return told([("коды 0", plan.code == done.code == 0), ("пробный называет", "задели бы закрытый текст 1" in dry.out),
                 ("запись называет и не пишет", "не записано 1" in done.out and body(at[1], 1) == text)], plan, dry, done)


def case_quote_edge(p: Pass) -> tuple:
    source = {1: "Владелец написал так: сторож у склада поставьте сегодня.",
              2: "Просьба владельца — поставьте сегодня у склада сторож, срочно."}
    said = [("owner_words", dict(said_at=f"2026-06-15 08:0{n}", chat="приёмка", verified_by="HELM", heard_by="HELM",
                                 noted_at="2026-06-15 08:01", text_verbatim=text))
            for n, text in enumerate(("сторож у склада поставьте сегодня", "поставьте сегодня у склада сторож"))]
    at = p.base("quote-edge", *[note(i, text) for i, text in source.items()], note(3, "Наш сторож молчит весь день."), *said)
    plan = planned(p, at, [say("[[сторож]]", "сторож", "проверка")])
    done = write(p, at, "--go")
    return told([("коды 0", plan.code == done.code == 0), ("оба края целы", all(body(at[1], i) == x for i, x in source.items())),
                 ("обычное место заменено", body(at[1], 3) == "Наш проверка молчит весь день.")], plan, done)


def case_two_cleanups(p: Pass) -> tuple:
    source = {1: "Поставил новый прибор у входа.", 2: "Срубил ёлку к вечеру."}
    at = p.base("two-cleanups", *[note(i, text) for i, text in source.items()])
    planned(p, at, [NEW])
    write(p, at, "--go")
    older = folder(at).name
    (at[1].parent / "local" / "plain-words.json").write_text(
        json.dumps({"words": [{"word": "ёлка", "forms": ["ёлку"], "replace": "ветка"}]}, ensure_ascii=False), encoding="utf-8")
    time.sleep(1.1)
    planned(p, at, [say("[[ёлку]]", "ёлку", "ветку")])
    write(p, at, "--go", word="Да, и это тоже")
    one = p.tool(at, "undo", "--go")
    after_one = body(at[1], 1), body(at[1], 2)
    two = p.tool(at, "undo", "--go")
    after_two = body(at[1], 1), body(at[1], 2)
    three = p.tool(at, "undo", "--go")
    return told([("коды 0, 0, 1", (one.code, two.code, three.code) == (0, 0, 1)),
                 ("первым возвращена вторая", after_one == ("Поставил новый инструмент у входа.", source[2])),
                 ("вторым — первая, каталог назван", after_two == (source[1], source[2])
                  and f"возвращаю по журналу" in two.out and older in two.out),
                 ("дальше нечего", "возвращать нечего" in three.out)], one, two, three)


def case_odd_path(p: Pass) -> tuple:
    where, db = p.base("odd-path", note(1, "Поставил новый прибор у входа."))
    odd = where / "группа #1 20%25" / ".mezosync" / "mezosync.db"
    odd.parent.mkdir(parents=True)
    shutil.copyfile(db, odd)
    r = p.tool((where, odd), "check")
    return told([("код 0", r.code == 0), ("считана та самая база", "внутренние слова в базе: 1 —" in r.out),
                 ("чужих файлов не появилось", sorted(x.name for x in where.glob("группа*")) == [odd.parent.parent.name])], r)


def case_no_audit(p: Pass) -> tuple:
    at = p.base("no-audit", note(1, "Поставил новый прибор у входа."))
    put(at[1], "DROP TABLE audit_log")
    r = planned(p, at, [NEW])
    home = at[1].parent / "local" / "words-clean"
    return told([("код 2 и чего нет", r.code == 2 and "audit_log" in r.out),
                 ("модель не звали", "plan" not in saved(at[1]) and not list(home.glob("answers-*")))], r)


def case_spoilt(p: Pass) -> tuple:
    at = p.base("spoilt", note(1, "Поставил новый прибор у входа."))
    planned(p, at, [NEW])
    before = texts(at[1])
    put(at[1], "CREATE TABLE sample (x INTEGER CHECK (x > 0))", "PRAGMA ignore_check_constraints = ON",
        "INSERT INTO sample VALUES (-1)")
    refused = write(p, at, "--go")
    untouched = texts(at[1]) == before
    put(at[1], "DELETE FROM sample")
    time.sleep(1.1)
    after = write(p, at, "--go", spoil=True)
    return told([("испорченная до записи: отказ", refused.code == 2 and "integrity_check" in refused.out and untouched),
                 ("порча после записи: код 1", after.code == 1 and "missing from index" in after.out)], refused, after)


def case_second_question(p: Pass) -> tuple:
    at = p.base("second-question", *[note(i, f"Поставил новый прибор номер {i} у входа.") for i in range(1, 21)],
                note(30, "Тут курсор базы данных открыт."))
    early = p.tool(at, "question", "--second")
    plan = planned(p, at, [say("[[прибор]]", "новый прибор", "новый инструмент"), ["[[курсор]]", {"keep": "курсор базы"}]])
    put(at[1], "DELETE FROM messages WHERE id IN (1, 2)")
    q, dry = p.tool(at, "question", "--second", "--role", "HELM"), write(p, at)
    other = p.tool(at, "question", "--second", "--role", "OMEGA")
    one, _, two = q.out.partition("Ответ 2 — ")
    return told([("до плана — не нужен", early.code == 0 and "Ответ 1" not in early.out),
                 ("коды 0", plan.code == q.code == dry.code == other.code == 0),
                 ("числа по нынешней базе", "Замен 18 в 18 текстах" in q.out and "записалось бы 18 мест в 18 строках" in dry.out),
                 ("6 пар «было → стало»", "Случайные пары (6)" in q.out and q.out.count("БЫЛО: ") == 6
                  and q.out.count("СТАЛО: ") == 6),
                 ("отклонённое по причинам", "разных мест: 1" in q.out and "слово в обычном смысле: 1" in q.out),
                 ("как вернуть и где всё", " undo " in q.out and "pairs.md" in q.out),
                 ("два ответа целиком", all(x in one for x in ("Ответ 1 — ", "Плюс: ", "Минус: ", "Пример: "))
                  and all(x in two for x in ("Плюс: ", "Минус: ", "Пример: ", "apply", "--no"))),
                 ("пробный ведёт к вопросу", "question" in dry.out and "--second" in dry.out),
                 ("чужой не задаётся", "вопрос задаёт HELM" in other.out and "Ответ 1" not in other.out)],
                early, plan, q, dry, other)


CASES = {"①": case_count, "②": case_empty, "③": case_question, "④": case_no_word, "⑤": case_whole_way, "⑥": case_changed_row,
         "⑦": case_after_plan, "⑧": case_owner_words, "⑨": case_crlf, "⑩": case_not_now, "⑪": case_no_claude, "⑫": case_rules,
         "⑬": case_plan_changed, "⑭": case_old_word, "⑮": case_memory_untouched, "⑯": case_remind, "⑰": case_dictionary,
         "⑱": case_old_schema, "⑲": case_own_words, "⑳": case_moved_note, "㉑": case_interrupted, "㉒": case_journal_first,
         "㉓": case_refused_pieces, "㉔": case_update, "㉕": case_explained, "㉖": case_doubled, "㉗": case_agreement,
         "㉘": case_frame, "㉙": case_arrows, "㉚": case_quotes, "㉛": case_second_pass, "㉜": case_big,
         "㉝": case_edit_between, "㉞": case_no_reply, "㉟": case_price, "㊱": case_keys, "㊲": case_closed_pieces,
         "㊳": case_closed_later, "㊴": case_quote_edge, "㊵": case_two_cleanups, "㊶": case_odd_path, "㊷": case_no_audit,
         "㊸": case_spoilt, "㊹": case_second_question}


def run_all(p: Pass, only=None) -> dict:
    results = {}
    try:
        for case, func in CASES.items():
            if only is not None and case not in only:
                continue
            try:
                results[case] = func(p)
            except Exception as e:  # noqa: BLE001 — сбой самого случая называется его провалом, а не трассой
                results[case] = (False, f"сбой случая: {e.__class__.__name__}: {str(e)[:300]}")
    finally:
        p.close()
    return results


def broken_text(name: str) -> dict:
    """Правленый файл поломки. Образец обязан встретиться ровно один раз — иначе мерить нечем."""
    file, anchor, replacement, _cases = BREAKS[name]
    text = (stand_kit.SCRIPTS / file).read_bytes().decode("utf-8").replace("\r\n", "\n")
    n = text.count(anchor)
    if n != 1:
        raise stand_kit.Refused(f"поломку «{name}» вложить некуда: образец встретился в {file} {n} раз, а нужно ровно 1 — "
                                f"{anchor.strip()[:90]!r}")
    return {file: text.replace(anchor, replacement)}


def failed_in(results: dict) -> set:
    return {case for case, (ok, _d) in results.items() if not ok}


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка замены внутренних слов в базе контура")
    ap.add_argument("--break", dest="break_name", choices=list(BREAKS),
                    help="только одна нарочная поломка (без ключа — все случаи и все поломки)")
    ap.add_argument("--full", action="store_true", help="каждую поломку гонять на всех случаях (долго)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else list(BREAKS)
    print(f"⚖️ испытуются: {TOOL} и {WORDS} (копии из {stand_kit.SCRIPTS})")
    try:
        changed = {name: broken_text(name) for name in BREAKS}
        stand = stand_kit.Stand(mezo_stand.new("bite-clean-words-"), None)
        stand.build_base()
    except stand_kit.Refused as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {e}. Это не «провал» и не «принята».")

    results = run_all(Pass(stand, "clean", {}, direct=True))
    for case, (ok, detail) in results.items():
        print(f"{'✅' if ok else '🔴'} {case} {stand_kit.plain(detail) if ok else detail}")
    control = failed_in(run_all(Pass(stand, "control", {}, direct=False)))
    print(f"\n{'🔴' if control else '✅'} контрольный прогон — те же случаи без поломки, способом поломок: "
          + (f"провалились {' '.join(sorted(control))}" if control else "прошли все"))

    caught = 0
    for name in names:
        expected = BREAKS[name][3]
        broken = run_all(Pass(stand, f"break-{name}", changed[name], direct=False), only=None if a.full else expected)
        red = failed_in(broken)
        caught += red == expected
        print(f"{'✅' if red == expected else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(red)) or 'никто'} · "
              f"ждали {'ровно ' if a.full else ''}{' '.join(sorted(expected))}", flush=True)
        if red != expected:
            for case in sorted(red | expected):
                print(f"   {case}: {broken.get(case, (0, 'не гонялся'))[1]}")

    failed = sorted(failed_in(results))
    good = not failed and not control and caught == len(names)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено {len(CASES) - len(failed)} из {len(CASES)}"
          + (f", провалено {' '.join(failed)}" if failed else "")
          + f" · нарочных поломок провалили {'ровно ' if a.full else ''}свои случаи {caught} из {len(names)}")
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
