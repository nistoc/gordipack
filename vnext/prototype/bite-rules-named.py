#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: запросы к своду правил, ролям, их правам и записям контура о себе лежат в службе, программы зовут их по именам.

ПОВОД (карточка 806, пункт ①). Третья часть переноса после памяти, ленты и карточек: таблицы знает служба (ReadQueries.Rules.cs,
ReadQueries.Roles.cs), а программа — имя запроса, его значения и столбцы. Действует ли правило, отвечает столбец in_force: условие
на все запросы одно, оно лежит в RuleStatus.cs.

ЧТО СУДИТСЯ — на стенде, живой базы приёмка не касается:
  ① текст SQL к ЛЮБОЙ таблице в программах пакета, в том числе в примерах к plugins, — только в местах из перечня LEFT, у каждого
    названа причина; место, которого уже нет, — тоже провал. Проверки, замеры, выгрузки, приёмки и переносы не судятся
  ② каждый запрос службы к правилам и ролям отдаёт обещанное: столбцы, их порядок, строки и порядок строк записаны в ANSWERS;
    запрос без записанного ответа и ответ без запроса — провал
  ③ база, где поздние шаги схемы не сведены: столбца нет — вместо него пусто, таблицы нет — meta-columns её не показывает; трём
    запросам поздние столбцы обязательны — rule-status, rule-terms и rule-changed называют недостающий столбец
  ④ «правило действует» решает одно место: rule_status.py и служба отвечают одинаково о каждом правиле посева, в том числе без
    поля состояния, и второго условия на состояние в запросах к правилам нет
  ⑤ таблицы заведены в базе в обратном порядке — ответы те же; запрос, у которого порядок строк не назван, отдаёт не больше одной
  ⑥ перечень --left: каждое место названо один раз и под своей причиной, числа сходятся
  ⑦ каждая запись службы в таблицу правил спрашивает о замке владельца — SetRuleBody.OwnerLocked. Метод, который пишет, спрашивает
    сам; за поле или свойство с записью — оно само или каждый, кто его называет. Не спрашивают только записи из перечня UNASKED, у
    каждой причина. Имя OwnerLocked служба объявляет один раз и дальше только зовёт; всякое другое упоминание — тёзка, nameof,
    передача другому вызову — провал; провал и #if с невидимыми знаками, за которыми упоминания не разобрать.
    Обещает узнать INTO, UPDATE, DELETE FROM, DROP TABLE, ALTER TABLE и RENAME TO с таблицей rules, когда слова и имя таблицы написаны
    целиком внутри строки C# и разделены пробелами, \\n, \\r, \\t или переходом "…" + "…" к следующей строке. Узнаёт и больше, например
    комментарии SQL, подстановки {…}, схему, кавычки имени — ровно так, как их описывают GAP, RULES и RULE_WRITE, но этого не обещает.
    Другую запись может пропустить: например, со знаками \\u, \\x, \\f, со скобками, склейкой строк u8 или сырых строк, собранную по частям.
    Судит члены классов, struct, record и interface в файлах самого каталога службы; о записи и имени поля в атрибуте, в значении enum,
    в заголовке типа и о методе по имени extension не обещает ничего. Вопросом считает вызов в тексте члена. Не видит, например: что
    сделано с ответом (это судят случаи самих команд), исполнится ли вызов (`false && …`, Debug.Assert(…)), какая из функций внутри
    члена спросила, кто взял поле по имени в кавычках, тёзку не из исходников службы или объявленного через «bool ?». Бывает и лишний
    провал: например, вызов сразу после else или поле по имени where.
Что каждое имя кто-нибудь зовёт и каждый вызов служба исполняет, судит bite-memory-read.py, случай ⑫. Что служба соседа, которая
запроса не знает, отвергнута словами про ЕГО контур, — bite-house-marks.py, случай ⑭.

ЗОВУТ ТАК:
    python bite-rules-named.py             случаи
    python bite-rules-named.py --left      перечень мест, где текст SQL в программах ещё остался, по причинам
    python bite-rules-named.py --break     и нарочные поломки: замены в текстах и в копиях службы (они собираются; нет .NET
                                           SDK — эти поломки не проверены, код 2)
"""
from __future__ import annotations

import argparse
import functools
import importlib.util
import re
import shutil
import sqlite3
import sys
import types
import typing
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402

sys.path.insert(0, str(mezo_target.scripts_root()))
import mezo_read     # noqa: E402 — клиент из испытуемого каталога


def neighbour(name: str):
    """Соседняя приёмка модулем: посев, разбор исходников и сличение ответов живут там."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FEED = neighbour("bite-feed-named")
# Текст SQL — строка, которая начинается глаголом запроса, или обращение к таблице внутри строки («{}» — имя подставлено)
SQL = re.compile(r"\A\s*(?:SELECT|INSERT|UPDATE|DELETE|REPLACE|WITH|PRAGMA|CREATE|DROP|ALTER|BEGIN|COMMIT|ROLLBACK|SAVEPOINT|VACUUM|ATTACH|DETACH)\b"
                 r"|\b(?:FROM|JOIN|INTO|UPDATE|TABLE)\s+(?:[a-z_]+|\{\})")
# То же к таблицам этого переноса: место, оставленное из-за чужой таблицы, часа или устройства базы, их текста не оправдывает
MOVED_SQL = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+(?:pack_rules\w*|rules(?:_history)?|role_rights|roles|role_status|role_skill|owner_words|audit_log|meta)\b")
OTHER_SUBJECT = ("через службу", "спрашивает")
MODULE = "модуль"                                    # место вне функций
# Запись в правила в исходниках службы. Текст бывает склеен из строк, а имя таблицы — стоять в кавычках и с именем базы
GAP = r'(?:\s|\\[nrt]|/\*(?:(?!\*/).)*\*/|--(?:(?!\\[nr])[^\n"])*(?=\\[nr]|[\n"]|\Z)|\{[^{}"]*\}|"\s*\+\s*[$@]*")+'
QUOTE = r'(?:\\?"{1,2}|[\[\]`\'])?'
RULES = rf'(?:(?:{QUOTE}\w+{QUOTE}|\{{[^{{}}"]*\}})\s*\.\s*)?{QUOTE}rules\b'
RULE_WRITE = re.compile(rf"(?:\b|(?<=\\[nrt]))(?:INTO|UPDATE(?:{GAP}OR{GAP}\w+)?|DELETE{GAP}FROM|(?:DROP|ALTER){GAP}TABLE(?:{GAP}IF{GAP}EXISTS)?"
                        rf"|RENAME{GAP}TO){GAP}{RULES}", re.I | re.S)
# Записи, которым вопрос о замке не нужен: файл · весь текст SQL · почему. Чем меньше их, тем надёжнее случай
UNASKED = (("SetRuleBody.cs", "UPDATE rules SET skill_delivery=? WHERE rule_key=?", "доставка навыком: ни текста, ни замка, ни состояния не меняет"),)
CS_TOKEN = re.compile(r"""^[^\S\n]*\#[^\n]*|//[^\n]*|/\*.*?(?:\*/|\Z)|(?P<prefix>[$@]*)(?P<quote>(?<!@)(?<!@\$)"{3,}|")|'(?:\\.|[^'\\\n])+'|[(){}\[\]:]""", re.S | re.M)
CS_BRACES = re.compile(r"\{*")
CS_TYPE = re.compile(r"\b(?:(?:namespace\s+[\w.]*?|(?:class|struct|interface|enum|record)\s+)(?!(?:where|class|struct)\b)|(?=extension\s*[(<]))(\w+)")
CS_MARK = re.compile(r"[(){}\[\];=]|,(?=\s*\w+\s*=(?![=>]))|\boperator\b")

# Где текст SQL в программах пакета остался: почему → программа → функции (None — вся программа)
LEFT = (
    ("открывает базу сам, соединением sqlite3: пишет, переносит или копирует её", dict.fromkeys((
        "20260907-phoenix-records-fts.py", "backup-db.py", "clean-words.py", "fix-relative-invocations.py",
        "init-group-vnext.py", "memory-history-fold.py", "messages-fold.py", "read-guard.py", "remove-rows.py", "sandbox-bootstrap.py",
        "schema_journal.py", "update-tools.py"))),
    ("работает и на соединении sqlite3: его зовут пишущие программы, шаги схемы, выгрузки, проверки и приёмки", {
        "mezo_paths.py": ("is_pointer", "is_zero_day", MODULE), "mezo_refs.py": None, "mezo_wall.py": None, "plain_words.py": None,
        "read_mark.py": ("_cursor", "_seen", "_tables", "_window_lines", "first_touch", "latest_mark", "window"),
        "rule_status.py": ("has_status_field", "read_rules"), "urgency.py": ("urgency_state",)}),
    ("база в памяти: её строит и читает сама программа, службе её не видно", {"rules-from-pack.py": ("load_pack_expiry", MODULE)}),
    ("через службу, но таблица другого предмета: адреса и чаты ролей", {
        "read_mark.py": ("owners_of_chat",), "scratch-folders.py": ("history_by_transcript", "roles_by_transcript", "transcript_of"),
        "session_start.py": ("greeting",), "signal-templates.py": ("get_address", "main"), "unread-notes.py": ("role_by_session",), "write-message.py": ("unreachable_addressees",)}),
    ("через службу, но таблица другого предмета: соседние контуры", {
        "new-bridge-letter.py": ("neighbour_containers",), "share-rules.py": ("neighbour",), "signal-templates.py": ("neighbor_groups", "our_group"),
        "sync_backoff.py": ("_neighbour_rows",)}),
    ("через службу, но таблица другого предмета: объявления о правке, показанные подсказки, пересоздания, счёт тишины", {
        "lease.py": ("_cli", "_live", "_waiters"), "mezo_hints.py": ("подсказка", "забыть"), "rebirth-mark.py": ("main", "recent"),
        "role-brief.py": ("released",), "signal-templates.py": ("current_lease",), "sync_backoff.py": ("_saved",)}),
    ("через службу, но таблица другого предмета: состояние карточки", {"write-message.py": ("card_state",)}),
    ("через службу, но таблица другого предмета: счёт по памяти среди прочего", {
        "phoenix_lag.py": ("_look", "_roles", "memory_lag", "seen_at"), "role-prompts.py": ("counts",), "sieve-role-memory.py": ("sieve",),
        "stats.py": ("collect",)}),
    ("спрашивает у базы час, а не данные", {
        "gordi-issue.py": ("cmd_poll",), "machine_layer.py": ("_collect",), "save-phoenix.py": ("file_time_question",),
        "share-rules.py": ("main",), "signal-templates.py": ("claim_info",), "write-message.py": ("main",)}),
    ("спрашивает об устройстве базы, а не данные", {
        "mezo_hints.py": ("_mark_shown",), "phoenix_lag.py": ("_has",), "read_mark.py": ("_db_option",), "rules-from-pack.py": ("_conn_mezo_dir",),
        "scratch-folders.py": ("has_messages_table",)}),
    ("разовый вопрос человека к базе — в этом работа программы", {"db-q.py": None}),
    ("не запрос: команда или слова, которые программа печатает человеку, и слова самого клиента службы", {
        "backlog.py": ("live_and_overdue",), "machine_layer.py": ("_own_notes_command",), "mezo_read.py": ("commit", "rollback"),
        "read-messages.py": ("_touch_check_cmd", "main"), "read-phoenix.py": (MODULE,)}),
)

ME, OTHER = "СТЕНД", "ДРУГАЯ"                         # роли посева bite-read-session.py (seed_rules)
D1, D2, D3 = "2026-01-01 10:00:00", "2026-01-02 10:00:00", "2026-01-03 10:00:00"
CANCELLED = "⛔ ОТОЗВАНО: прежний порядок"
ONE = "rule_key body locked_by updated_at status in_force"
TERMS = "basis expiry_kind expiry_cond status revoked_at revoked_by revoked_reason superseded_by updated_at in_force"
LISTED = "rule_key body locked_by in_force"
PACK = "rule_set rule_key body locked_by text_sha pack_updated_at pack_commit removed_at"
ROLES = "role lifecycle lifecycle_at lifecycle_reason zone"
SKILLS = "skill evidence measured_at until_cond written_by expired_at"
RIGHTS = "role right_key scope kind authorized_by granted_at source_ref note"
HELD_BY = "role right_key authorized_by granted_at source_ref declared_by"
MINE = (ME, "alive", D1, "Координатор стенда", "проверки")
SHARED = ("ALL", "общее", "всем", "standing", "owner", D1, "чат", None)
# Право, где в отметке об отзыве или о трате стоит пустая строка, живое
BLANK = ((ME, "отзыв пуст", None, "standing", "owner", D1, "чат", None), (ME, "трата пуста", None, "once", "owner", D1, "чат", None))
# Запрос, значения · столбцы · строки
ANSWERS = (
    ("rule-status", {"key": "проба"}, "status", [("active",)]),
    ("rule-status", {"key": "снятое"}, "status", [("revoked",)]),
    ("rule-status", {"key": "такого нет"}, "status", []),
    ("rule-one", {"key": "проба"}, ONE, [("проба", "действующее", "owner", D2, "active", 1)]),
    ("rule-one", {"key": "снятое"}, ONE, [("снятое", CANCELLED, "coord", D3, "revoked", 0)]),
    ("rule-one", {"key": "такого нет"}, ONE, []),
    ("rule-terms", {"key": "проба"}, TERMS, [("слово владельца", "until", "до переезда", "active", None, None, None, None, D2, 1)]),
    ("rule-terms", {"key": "снятое"}, TERMS, [(None, None, None, "revoked", D3, ME, "порядок сменился", None, D3, 0)]),
    ("rule-terms", {"key": "заменённое"}, TERMS, [(None, None, None, "superseded", None, None, None, 1, D1, 0)]),
    ("rule-list", {}, LISTED, [("проба", "действующее", "owner", 1), ("снятое", CANCELLED, "coord", 0), ("заменённое", "прежняя редакция", "coord", 0)]),
    ("rule-changed", {"after": D1}, "rule_key version status", [("снятое", 2, "revoked"), ("проба", 3, "active")]),
    ("rule-changed", {"after": D3}, "rule_key version status", []),
    ("rule-pack", {}, PACK, [("universal", "проба", "текст пакета", "coord", "отпечаток", D2, "abc1234", None),
                             ("universal", "прежнее", "убрано", "coord", "иной", D1, "abc1234", D3)]),
    ("rule-pack-text", {"set": "universal", "key": "проба", "sha": "отпечаток"}, "body first_seen_at", [("текст пакета", D2)]),
    ("rule-pack-text", {"set": "universal", "key": "проба", "sha": "иной"}, "body first_seen_at", []),
    ("role-list", {"role": None}, ROLES, [(OTHER, "closed", D2, None, None), MINE]),
    ("role-list", {"role": ME}, ROLES, [MINE]),
    ("role-list", {"role": "НИКТО"}, ROLES, []),
    ("role-skills", {"role": ME}, SKILLS, [("строить стенд", "карточка", D2, None, OTHER, None), ("мерить время", "замер", D2, None, ME, D3),
                                           ("читать базу", "записка", D1, "до смены службы", ME, None)]),
    ("right-live", {"role": ME}, RIGHTS, [SHARED, (ME, "своё", "стенд", "once", "owner", D2, "чат", "до вечера"), *BLANK]),
    ("right-live", {"role": OTHER}, RIGHTS, [SHARED, (OTHER, "чужое", None, "standing", "owner", D1, "чат", None)]),
    ("right-by-id", {"id": 3}, HELD_BY, [(ME, "отозванное", "owner", D1, "чат", "field")]),
    ("right-by-id", {"id": 4}, HELD_BY, [(ME, "потраченное", "owner", D1, "чат", "field")]),
    ("right-by-id", {"id": 99}, HELD_BY, []),
    ("meta-value", {"key": "проба"}, "value", [("значение",)]),
    ("meta-value", {"key": "такого нет"}, "value", []),
    ("meta-audit-next", {}, "id", [(42,)]),
    ("meta-columns", {"table": "meta"}, "name", [("key",), ("value",)]),
    ("meta-columns", {"table": "такой нет"}, "name", []),
)
# База без поздних шагов схемы: чего в ней нет · те же вопросы
EARLIER = ("CREATE TABLE kept AS SELECT rule_key, body, locked_by, version, updated_at FROM rules ORDER BY id", "DROP TABLE rules",
           "CREATE TABLE rules AS SELECT * FROM kept",
           *(f"ALTER TABLE roles DROP COLUMN {column}" for column in ("lifecycle", "lifecycle_at", "lifecycle_reason", "zone")),
           "ALTER TABLE role_skill DROP COLUMN expired_at", "DROP TABLE role_rights")
EARLIER_ANSWERS = (
    ("rule-one", {"key": "снятое"}, ONE, [("снятое", CANCELLED, "coord", D3, None, None)]),
    ("rule-list", {}, LISTED, [("проба", "действующее", "owner", None), ("снятое", CANCELLED, "coord", None), ("заменённое", "прежняя редакция", "coord", None)]),
    ("rule-status", {"key": "проба"}, "OperationalError: no such column: status", []),
    ("rule-terms", {"key": "проба"}, "OperationalError: no such column: basis", []),
    ("rule-changed", {"after": D1}, "OperationalError: no such column: status", []),
    ("role-list", {"role": None}, ROLES, [(OTHER, None, None, None, None), (ME, None, None, None, None)]),
    ("role-skills", {"role": OTHER}, SKILLS, [("молчать", "замер", D3, None, OTHER, None)]),
    ("meta-columns", {"table": "role_rights"}, "name", []),
)
# Действует ли правило: с полем состояния · без него, по тексту (замену одного правила другим текст не называет)
IN_FORCE = ({"проба": True, "снятое": False, "заменённое": False, "такого нет": False},
            {"проба": True, "снятое": False, "заменённое": True, "такого нет": False})
OWN_CONDITION = re.compile(r"\bstatus\s*(?:=|<>|!=|IS\b|IN\b|LIKE\b)")


def seed(root: Path) -> tuple[Path, Path, Path]:
    """База по последней схеме с посевом, она же без поздних шагов схемы и она же с таблицами в обратном порядке."""
    session = neighbour("bite-read-session")
    now, earlier, turned = root / "now.db", root / "earlier.db", root / "turned.db"
    session.new_base(now)
    con = sqlite3.connect(now)
    session.seed_rules(con)
    con.commit()
    con.close()
    shutil.copyfile(now, earlier)
    con = sqlite3.connect(earlier)
    for sql in EARLIER:
        con.execute(sql)
    con.commit()
    con.close()
    shutil.copyfile(now, turned)
    FEED.turn_over(turned)
    return now, earlier, turned


def left_places(texts: dict[str, str]) -> dict[tuple[str, str], str]:
    """Все места с текстом SQL в программах пакета: (программа, функция) → почему остался; пусто — причины нет, None — нет места."""
    places = neighbour("bite-memory-read").sql_places
    found = {(name, function or MODULE): "" for name, text in texts.items() if name.endswith(".py") and not FEED.NOT_JUDGED.match(name)
             for function in places(text, SQL)}
    for why, programs in LEFT:
        for program, functions in programs.items():
            for place in [(program, f) for f in functions] if functions else [p for p in found if p[0] == program] or [(program, "вся программа")]:
                found[place] = why if place in found else None
                if found[place] and why.startswith(OTHER_SUBJECT) and place[1] in {f or MODULE for f in places(texts[program], MOVED_SQL)}:
                    found[place] = ""
    return found


class Member(typing.NamedTuple):
    """Метод, свойство, поле или заголовок класса: где лежит в файле, в каких классах, имя поля или свойства (у прочих пусто)."""
    file: str
    start: int
    end: int
    types: tuple[str, ...]
    name: str
    code: str


@functools.lru_cache(maxsize=512)
def cs_texts(text: str) -> tuple[str, str]:
    """Исходник C# без комментариев и строк «#…» и он же ещё и без текста в кавычках; длина прежняя. Подставленное в строку, `$"{Имя:формат}"`,
    остаётся кодом в круглых скобках: `(Имя)`."""
    bare, code = list(text), list(text)

    def hide(start: int, end: int, *where: list[str]) -> None:
        for at in range(start, min(end, len(text))):
            for one in where if text[at] != "\n" else ():
                one[at] = " "

    def scan(at: int, hole: bool = False) -> int:
        """Код до конца файла, а подставленное в строку — до своей закрывающей скобки или до двоеточия вне скобок: за ним формат."""
        depth = 0
        while token := CS_TOKEN.search(text, at):
            at = token.end()
            if token["quote"]:
                hide(token.start(), at, code)
                at = string(at, token["quote"], "@" in token["prefix"], token["prefix"].count("$"))
            elif token[0] in "(){}[]:":
                if hole and not depth and token[0] in "}:":
                    return token.start()
                depth += (token[0] in "([{") - (token[0] in ")]}")
            else:
                hide(token.start(), at, *((code,) if token[0][0] == "'" else (bare, code)))
        return len(text)

    def string(at: int, quote: str, verbatim: bool, holes: int) -> int:
        """Остаток строки после открывающих кавычек; отдаёт место после закрывающих."""
        while at < len(text) and not (text.startswith(quote, at) and not (verbatim and text.startswith('""', at))):
            braces = CS_BRACES.match(text, at).end() - at if holes else 0
            size = braces or (2 if len(quote) == 1 and (text[at] == "\\" and not verbatim or text.startswith('""', at)) else 1)
            hide(at, at + size, code)
            at += size
            if braces and (braces >= holes if len(quote) > 1 else braces % 2):
                code[at - 1], at = "(", scan(at, hole=True)
                shut = text.find("}", at) % (len(text) + 1)      # скобки нет — конец файла
                hide(at, shut + holes, code)
                if shut < len(text):
                    code[shut] = ")"
                at = shut + holes
        hide(at, at + len(quote), code)
        return at + len(quote)

    scan(0)
    return "".join(bare), "".join(code)


@functools.lru_cache(maxsize=512)
def cs_members(file: str, text: str) -> tuple[Member, ...]:
    """Методы, свойства и поля файла, во вложенных классах тоже. Где кончается один и начинается другой, говорят скобки, а не слово
    доступа: `static void F()` — такой же метод, как `private static void F()`. Скобки не сошлись — ValueError."""
    code = cs_texts(text)[1]
    marks = [(m[0], m.start()) for m in CS_MARK.finditer(code)]
    closing, opened = {}, []
    for number, (mark, _at) in enumerate(marks):
        if mark in "({[":
            opened.append(number)
        elif mark in ")}]":
            if not opened or marks[opened[-1]][0] + mark not in ("()", "{}", "[]"):
                raise ValueError(f"{file}: скобки в тексте C# не сошлись, строка {code.count(chr(10), 0, marks[number][1]) + 1}")
            closing[opened.pop()] = number
    if opened:
        raise ValueError(f"{file}: скобка не закрыта, строка {code.count(chr(10), 0, marks[opened[-1]][1]) + 1}")
    found: list[Member] = []

    def walk(number: int, last: int, start: int, types: tuple[str, ...]) -> None:
        head = valued = 0                # где кончилось объявление; стоит ли после него значение: такой член кончается на «;»
        while number < last:
            mark, at = marks[number]
            after = marks[closing[number]][1] + 1 if number in closing else at + 1
            if mark == "operator":       # `operator ==(…)`: знак равенства здесь — имя
                number = next(n for n in range(number, last) if marks[n][0] == "(")
                continue
            said = CS_TYPE.search(code, start, at) if mark == "{" and not head else None
            if said:
                found.append(Member(file, start, at, types, "", code[start:at]))
                walk(number + 1, closing[number], at + 1, (*types, said[1]))
                start = after
            elif mark in "{=;" or valued:    # запятая после значения: `const string A = "…", B = "…"` — два поля
                head = head or at
                valued = valued or mark == "=" or (mark == "{" and code[after:].lstrip().startswith("="))
                if mark in ";," or (mark == "{" and not valued):
                    word = re.search(r"(\w+)\s*\Z", code[start:head])
                    name = word[1] if word and not re.search(r"\bwhere\b", code[start:head]) else ""
                    found.append(Member(file, start, after, types, name, code[start:after]))
                    start, head, valued = after, 0, 0
            number = closing.get(number, number) + 1

    walk(0, len(marks), 0, ())
    return tuple(found)


# Вызов проверки замка. Перед ним стоит знак или слово, после которых в C# бывает вызов, но не объявление; без имени класса —
# только в самом SetRuleBody. Незнакомое место считается чужим: лишний провал виден сразу, пропуск — нет
LOCK_CALL = re.compile(r"(?:=>|[&|!({;}=,\[+]|(?<!:):|\s\?|\?\?|\b(?:return|when|where)\b)\s*(SetRuleBody\s*\.\s*)?\bOwnerLocked(?=\s*\()")
# То, за чем упоминание не разобрать: код под условием и знаки, которых не видно
UNREADABLE = re.compile(r"^[^\S\n]*#[^\S\n]*(?:if|elif|else)\b|[\x85\xad\u200b-\u200f\u2028-\u202e\u2060-\u2064]", re.M)
LOCK_DECLARED = "internal static bool OwnerLocked(object? "


def lock_calls(file: str, code: str) -> set[int]:
    """Где в тексте кончается имя OwnerLocked, стоящее вызовом."""
    return {call.end() for call in LOCK_CALL.finditer(code) if call[1] or file.startswith("SetRuleBody.")}


def lock_named_twice(texts: dict[str, str]) -> list[str]:
    """Упоминания, из-за которых вопросом о замке сочли бы другое: OwnerLocked не вызовом и не единственным объявлением, SetRuleBody
    без точки и не объявлением класса, имя с @ или \\u — так пишут то же имя другими знаками. Сюда же — UNREADABLE."""
    found = []
    for file, text in sorted(texts.items()):
        if not file.endswith(".cs"):
            continue
        found += [f"{file}:{text.count(chr(10), 0, odd.start()) + 1}: {odd[0].strip()!a}" for odd in UNREADABLE.finditer(text)]
        code = cs_texts(text)[1]
        fine = lock_calls(file, code)
        if file == "SetRuleBody.cs" and code.count(LOCK_DECLARED) == 1:
            fine.add(code.index(LOCK_DECLARED) + len(LOCK_DECLARED) - len("(object? "))
        own = re.search(r"\bclass\s+SetRuleBody\b", code) if file.startswith("SetRuleBody.") else None
        fine |= {own.end()} if own else set()
        found += [f"{file}:{text.count(chr(10), 0, name.start()) + 1}: {text[name.start():name.end() + 20].splitlines()[0]}"
                  for name in re.finditer(r"\bOwnerLocked(?:Attribute)?\b|\bSetRuleBody\b(?!\s*\.)|@(?=[^\W\d])|\\[uU][0-9a-fA-F]{4}|[\u061c\u180e\u2066-\u206f\ufeff\ufff9-\ufffb]", code) if name.end() not in fine]
    return found


def rule_writes(texts: dict[str, str]) -> list[tuple[str, int, bool]]:
    """Записи службы в таблицу правил, кроме названных в UNASKED: файл, строка, спрошен ли замок владельца. Текст SQL в поле или
    свойстве судится там, где его берут; берёт всякий, кто называет такое имя: лишний провал виден сразу, пропуск — нет."""
    sources = {name: text for name, text in texts.items() if name.endswith(".cs")}

    def asks(member: Member, seen: tuple[Member, ...] = ()) -> bool:
        if lock_calls(member.file, member.code):      # что это не тёзка, судит lock_named_twice
            return True
        if not member.name or member in seen:
            return False
        users = [other for file, text in sources.items() if member.name in text for other in cs_members(file, text)
                 if other != member and re.search(rf"\b{member.name}\b", other.code)]
        return bool(users) and all(asks(other, (*seen, member)) for other in users)

    found = []
    for name, text in sorted(sources.items()):
        bare, code = cs_texts(text)
        for write in RULE_WRITE.finditer(bare):
            at = write.start()
            if code[at] != " " or any(name == file and bare.startswith(f'"{sql}",', at - 1) for file, sql, _why in UNASKED):
                continue                      # слово самого C#, а не текст в кавычках; названное исключение
            own = next((m for m in cs_members(name, text) if m.start <= at < m.end), None)
            found.append((name, text.count("\n", 0, at) + 1, own is not None and asks(own)))
    return found


def lock_forms_judged(texts: dict[str, str]) -> list[str]:
    """Верно ли сам разбор судит записи: каждое исключение из UNASKED на месте, ответ о коротких классах известен, а новая запись
    поймана в каждом месте между членами SetRuleBody.cs, как бы её метод ни начинался."""
    bad = [f"{file}: в UNASKED названа запись, которой там нет: {sql}" for file, sql, _why in UNASKED if texts.get(file, "").count(f'"{sql}",') != 1]
    for number, (code, expected, *file) in enumerate(LOCK_FORMS, 1):
        said = [asked for _name, _line, asked in rule_writes({file[0] if file else "SetRuleBody.cs": f"class A\n{{\n    {ASKED_BY}\n    {code}\n}}\n"})]
        if said != expected:
            bad.append(f"образец {number}: спрошено {said}, а верно {expected}: {code[:90]}")
    for number, (code, fine, *file) in enumerate(LOCK_NAMES, 1):
        inside, beside = ("", {file[0]: code}) if file else (code, {})
        own = f"static class SetRuleBody\n{{\n    {LOCK_DECLARED}by) => by is \"owner\";\n    {inside}\n}}\n"
        if bool(said := lock_named_twice({"SetRuleBody.cs": own, **beside})) == fine:
            bad.append(f"имя {number}: {said or 'замечаний нет'}, а верно наоборот: {code[:90]}")
    text = texts["SetRuleBody.cs"]
    lines, code, depth, places = text.split("\n"), cs_texts(text)[1].split("\n"), 0, []
    for number, line in enumerate(code):
        depth += line.count("{") - line.count("}")
        after = next((later.strip() for later in code[number + 1:] if later.strip()), "")
        if depth == 1 and line.rstrip().endswith((";", "}")) and not after.startswith(tuple("=.;+:?),")):
            places.append(number)
    before = [asked for _name, _line, asked in rule_writes({"SetRuleBody.cs": text})]
    for form in NEW_WRITES:
        grown = "\n".join(line + (f"\n    {form}" if number in places else "") for number, line in enumerate(lines))
        said = [asked for _name, _line, asked in rule_writes({"SetRuleBody.cs": grown})]
        if (said.count(False), said.count(True)) != (len(places) + before.count(False), before.count(True)):
            bad.append(f"новых записей без вопроса {len(places)}, поймано {said.count(False) - before.count(False)}: {form[:90]}")
    return bad if places else [*bad, "мест между членами SetRuleBody.cs не нашлось"]


def left_report(found: dict[tuple[str, str], str]) -> str:
    """Перечень оставшихся мест для человека: причина, программы, функции."""
    lines = []
    for why in dict.fromkeys(why for _place, why in sorted(found.items(), key=lambda p: [w for w, _ in LEFT].index(p[1]) if p[1] else -1)):
        places = sorted(place for place, reason in found.items() if reason == why)
        lines += ["", f"{why or 'БЕЗ ПРИЧИНЫ'} — мест {len(places)}"]
        lines += [f"   {program}: {', '.join(function for name, function in places if name == program)}"
                  for program in dict.fromkeys(name for name, _function in places)]
    return "\n".join([*lines, "", f"ВСЕГО мест {len(found)}, программ {len({name for name, _ in found})}"])


def judge(root: Path, bases: tuple[Path, ...], edits: dict[str, str] | None = None, only: str | None = None, show: bool = True,
          exe: Path | None = None) -> list[str]:
    """Прогнать случаи (only — знаки нужных); вернуть номера не прошедших, а у ② и ⑤ — и имена запросов: «② right-live»."""
    failed: list[str] = []
    texts = FEED.sources(edits or {})
    in_pack = any(name.startswith("ReadQueries.") for name in texts)

    def case(number: str, name: str, bad: list[str]) -> None:
        if bad:
            failed.append(number)
        if show or bad:
            print(f"{'🔴' if bad else '✅'} {number} {name}" + "".join(f"\n     {line}" for line in bad))

    def wanted(number: str) -> bool:
        return only is None or number in only

    if wanted("①") and in_pack:
        found = left_places(texts)
        bad = [f"{name}, {function}: " + ("в LEFT названо, а текста SQL там нет" if why is None else "текст SQL не в службе, и LEFT его не оправдывает")
               for (name, function), why in sorted(found.items()) if not why]
        case("①", f"текст SQL в программах — только в названных местах: мест {len(found)}, программ {len({name for name, _ in found})} (перечень — --left)", bad)
    elif wanted("①"):
        print("⚪ ① НЕ ПРОВЕРЕНО: судится дерево пакета, а в каталоге контура лежат и его собственные программы")
    tool = mezo_stand.copy_tool(mezo_target.script("mezo_read.py"), root / "tools")
    if exe is not None:
        mezo_stand.point_client_to(root / "tools", exe)
    if wanted("②"):
        bad = FEED.differences(tool, bases[0], ANSWERS)
        failed += [f"② {line.split()[0]}" for line in bad]
        if in_pack:
            known = {name for file in ("ReadQueries.Rules.cs", "ReadQueries.Roles.cs")
                     for name in re.findall(r'^ +\["([^"]+)"\] = ', texts[file], re.M)}
            bad += [f"{name}: ответ записан, а запроса в службе нет, или наоборот" for name in sorted(known ^ {a[0] for a in ANSWERS})]
        case("②", f"запросы правил и ролей отдают обещанное: вопросов {len(ANSWERS)}", bad)
    if wanted("③"):
        case("③", f"поздних шагов схемы нет — запросы отвечают: вопросов {len(EARLIER_ANSWERS)}", FEED.differences(tool, bases[1], EARLIER_ANSWERS))
    if wanted("④"):
        judged = types.ModuleType("rule_status_judged")
        exec(compile(texts["rule_status.py"], "rule_status.py", "exec"), judged.__dict__)      # noqa: S102 — с правкой поломки
        bad = []
        for name, base, expected in zip(("поле состояния есть", "поля состояния нет"), bases, IN_FORCE):
            connection = mezo_read.connect(base, tool)
            told = {key: judged.rule_in_force(connection, key) for key in expected}
            connection.close()
            bad += [f"{name}, правило «{key}»: ответ {told[key]}, ждали {expected[key]}" for key in expected if told[key] is not expected[key]]
        own = OWN_CONDITION.findall(texts["ReadQueries.Rules.cs"]) if in_pack else []
        bad += [f"ReadQueries.Rules.cs: своё условие на состояние правила, мимо RuleStatus.cs: мест {len(own)}"] if own else []
        case("④", "действует ли правило — решает одно место, с полем состояния и без него", bad)
    if wanted("⑤"):
        bad = FEED.differences(tool, bases[2], ANSWERS)
        failed += [f"⑤ {line.split()[0]}" for line in bad]
        bad += [f"{name}: порядок строк не назван, а строк в ответе {len(rows)}" for name, _values, _columns, rows in ANSWERS
                if name in FEED.SINGLE and len(rows) > 1]
        case("⑤", f"таблицы заведены в обратном порядке — ответы те же: вопросов {len(ANSWERS)}", bad)
    if wanted("⑥") and in_pack:
        why, counted, printed = "", 0, []
        *report, total = left_report(left_places(texts)).splitlines()
        for line in report:
            if heading := re.fullmatch(r"(\S.*) — мест (\d+)", line):
                why, counted = heading[1], counted + int(heading[2])
            elif place := re.fullmatch(r"   (\S+): (.+)", line):
                printed += [(why, place[1], function) for function in place[2].split(", ")]
        named = {(why, program, f) for why, programs in LEFT for program, functions in programs.items() for f in functions or ()}
        whole = {(why, program) for why, programs in LEFT for program, functions in programs.items() if not functions}
        bad = [f"{program}, {function}: в LEFT названо, а в перечне нет" for _why, program, function in sorted(named - set(printed))]
        bad += [f"{program}: в LEFT названа вся, а в перечне её нет" for _why, program in sorted(whole - {p[:2] for p in printed})]
        bad += [f"{program}, {function}: напечатано под «{why}», а LEFT этого не говорит" for why, program, function in printed
                if (why, program, function) not in named and (why, program) not in whole]
        bad += [f"напечатано мест {len(printed)}, разных {len(set(printed))}, по причинам {counted}, а в конце: {total}"] if not (
            total == f"ВСЕГО мест {counted}, программ {len({p[1] for p in printed})}" and counted == len(printed) == len(set(printed))) else []
        case("⑥", f"перечень --left называет каждое место под его причиной: мест {len(printed)}", bad)
    elif wanted("⑥"):
        print("⚪ ⑥ НЕ ПРОВЕРЕНО: по той же причине, что ①")
    if wanted("⑦") and in_pack:
        writes = rule_writes(texts)
        bad = [f"{name}:{line}: правило меняется, а заперто ли оно владельцем, не спрошено — позовите SetRuleBody.OwnerLocked в том же методе; "
               "ни текста, ни замка, ни состояния запись не меняет — впишите её с причиной в UNASKED" for name, line, asked in writes if not asked]
        bad += [f"{place} — вопрос о замке здесь не узнать: тёзка, упоминание без вызова, #if или невидимый знак; пишите SetRuleBody.OwnerLocked(…)"
                for place in lock_named_twice(texts)]
        bad += lock_forms_judged(texts)
        case("⑦", f"каждая запись в правила спрашивает о замке владельца: записей {len(writes)}", bad if writes else ["ни одной записи не найдено"])
    elif wanted("⑦"):
        print("⚪ ⑦ НЕ ПРОВЕРЕНО: исходников службы в каталоге контура нет")
    return failed


# ⑦ судит и себя. Члены класса после вопроса ASKED_BY и ответ о каждой записи: спрошен ли замок
ASKED_BY = 'static bool OwnerLocked(object? by) => by is "owner";'
ASK, PUT = "if (OwnerLocked(was)) return;", 'c.Exec("UPDATE rules SET body = 1");'
LOCK_FORMS = (
    (f"void F(Db c) {{ {ASK} {PUT} }}", [True]),
    (f"void F(Db c) => {PUT}", [False]),
    (f"class B {{ void F(Db c) {{ {ASK} {PUT} }} }}", [True]),
    (f"class B {{ void F(Db c) {{ {PUT} }} bool Asked(object o) => OwnerLocked(o); }}", [False]),
    (f"void F<T>(Db c, char q = '\"', int n = 1) where T : class {{ var o = new P {{ X = 1 }}; {ASK} c.Each(x => {{ {PUT} }}); }}", [True]),
    (f"int[] N {{ get; }} = {{ 1, 2 }};\n    public static bool operator ==(A a, A b) => a.N == b.N;\n    void F(Db c) {{ {PUT} }}", [False]),
    (f"void F(Db c) {{ /* {ASK} */ {PUT} }}", [False]),
    (f'void F(Db c) {{ c.Say("{ASK}"); {PUT} }}', [False]),
    (f'void F(Db c) {{ {ASK} c.Say($"{{(n > 0 ? "}}" : "{{")}}"); {PUT} }}', [True]),
    (f"// {PUT}\n    /* {PUT} */", []),
    ('void F(Db c) => c.Exec("UPDATE rules_history SET body = 1; DELETE FROM pack_rules; INSERT INTO rules_fts VALUES (1)");', []),
    (f'void F(Db c) {{ c.Say("UPDATE {"-" * 60}"); c.Say("UPDATE {"/**/" * 60}"); c.Say("DELETE FROM -- rules не трогаем\\n pack_rules"); }}', []),
    ('object F() => from r in all group r by r.Key into rules select rules;', []),
    (f'const string Put = "INSERT INTO rules VALUES (1)";\n    void F(Db c) {{ {ASK} c.Exec(Put); }}', [True]),
    (f'const string Put = "INSERT INTO rules VALUES (1)";\n    void F(Db c) {{ {ASK} c.Exec(Put); }}\n    void G(Db c) => c.Exec($"{{Put}}");', [False]),
    (f'const string Put = "INSERT INTO rules VALUES (1)";\n    void F(Db c) {{ {ASK} c.Exec(Put); }}\n}}\nclass B\n{{\n    void G(Db c) => c.Exec(A.Put);', [False]),
    ('const string Put = "INSERT INTO rules VALUES (1)";', [False]),
    (f'const string Put = "INSERT INTO rules VALUES (1)", Drop = "DELETE FROM rules";\n    void F(Db c) {{ {ASK} c.Exec(Put); }}\n'
     '    void G(Db c) => c.Exec(Drop);', [True, False]),
    (f'const string Put = "INSERT INTO rules VALUES (1)";\n    void F(Db c) {{ {ASK} c.Exec(Put); }}\n}}\nclass B(Db c) : Runner(c, A.Put)\n{{', [False]),
    (f'string Put => "INSERT INTO rules VALUES (1)";\n    void F(Db c) {{ {ASK} c.Exec(Put); }}\n}}\nclass B\n{{\n    void G(Db c, A a) => c.Exec(a.Put);', [False]),
    ('Mark[] All = [new("UPDATE rules SET status = 1"), new("DELETE FROM rules")];', [False, False]),
    ('void F(Db c, bool soft) => c.Exec(soft ? "UPDATE rules SET status = 1" : "DELETE FROM rules");', [False, False]),
    ('void F(Db c) { sets.Add("body = 1"); c.Exec($"UPDATE rules SET {string.Join(", ", sets)}"); }', [False]),
    (f"extension(Db c)\n    {{\n        void F() {{ {ASK} {PUT} }}\n        void G() => {PUT}\n    }}", [True, False]),
    *((f"void F(Db c) {{ {named} {PUT} }}", [False]) for named in (
        "_ = nameof(OwnerLocked);", 'c.Say($"без {nameof(OwnerLocked)}");', "hooks.Add(OwnerLocked);", "Func<object?, bool> ask = OwnerLocked;",
        "if (locks.Any(OwnerLocked)) return;", "bool OwnerLocked(object? by) => false;", "if (Other.OwnerLocked(was)) return;")),
    *((f"void F(Db c) {{ {asked} {PUT} }}", [True]) for asked in (
        "if (was is not null && !OwnerLocked(was[1])) return;", "var no = OwnerLocked\n        (was);", "bool No() => OwnerLocked(was);",
        "if (OwnerLocked(was) || SetRuleBody.OwnerLocked(now)) return;", "bool No() { return OwnerLocked(was); }",
        "var no = was is string said ? OwnerLocked(said) : known ?? OwnerLocked(was);", "if (Refuse(key, OwnerLocked(was))) return;",
        "var (text, no) = (Text(was), OwnerLocked(was));", "var marks = all.Select(r => (Key: r, No: OwnerLocked(r)));",
        'c.Say($"{key}: {OwnerLocked(was)}");', 'c.Say("заперто: " + OwnerLocked(was));', "bool[] no = [OwnerLocked(was), OwnerLocked(now)];")),
    *((f"void F(Db c) {{ {named} {PUT} }}", [False]) for named in ('c.Say($"{was:OwnerLocked(was)}");', 'c.Say($"{n :0;(OwnerLocked(was))}");',
        *(f'c.Say({head}"{"{" * 2 * pairs}!OwnerLocked(was)}}}}");' for head in ("$", "$@") for pairs in (1, 5, 40)))),
    (f'void F(Db c) {{ c.Say($"{{day:dd//MM}} {{day:hh\\"h\\"}} {{day:/*}}"); {ASK} {PUT} }}', [True]),
    (f'void F(Db c) {{ {ASK} }} void G(Db c) {{ c.Say($"{{day:dd//MM}}"); {PUT} }}', [False]),
    (f"void F(Db c) {{ if (SetRuleBody.OwnerLocked(was)) return; {PUT} }}", [True], "A.cs"),
    (f"void F(Db c) {{ {ASK} {PUT} }}", [False], "A.cs"),
    (f'#region ==== ширина 5" (без скобки ====\n    void F(Db c) {{ {ASK} c.Say(@"""", $@"""{{was}}"""); }}\n    void G(Db c) => {PUT}', [False]),
    *((f"void F(Db c) => c.Exec({sql});", [False]) for sql in (
        r'"UPDATE \"rules\" SET body = 1"', '"UPDATE main.rules SET locked_by = 1"', '"UPDATE OR IGNORE [rules] SET body = 1"',
        '"UPDATE rules SET (version, body) = (1, 2)"', r'"UPDATE rules SET \"body\" = 1"', '"DELETE FROM `rules`"', "\"DELETE FROM 'rules'\"",
        '"UPDATE " + "rules SET " + "body = 1"', '"""\n        UPDATE "rules"\n        SET body = 1\n        """', '@"DELETE FROM ""rules"""',
        '"INSERT OR REPLACE INTO rules VALUES (1)"', '"REPLACE INTO rules VALUES (1)"', '"UPDATE rules" + SetText', '"DROP TABLE IF EXISTS rules"',
        '"ALTER TABLE rules DROP COLUMN body"', '$"UPDATE {schema}.rules SET body = 1"', r'"BEGIN;\nDELETE FROM\trules"', '"UPDATE /* всё */ rules SET body = 1"',
        '"""\n        DELETE FROM -- весь свод\n        rules\n        """')),
)
# Имена рядом с проверкой замка: верно ли, что замечаний нет. Без имени файла код стоит в самом SetRuleBody.cs
LOCK_NAMES = (
    *((code, True) for code in ("", f"void F(object was) {{ {ASK} }}", 'void F() => Say("OwnerLocked"); // OwnerLocked',
        'void F() => Say($@"{OwnerLocked(was)}", @"OwnerLocked", \'@\', "\\u0041");',
        'void F(object was) => Say($"{was:OwnerLocked(was)}", $"{was::x(OwnerLocked(was))}");')),
    ("class B { void F(object was) { if (SetRuleBody.OwnerLocked(was)) return; } }", True, "B.cs"),
    (f"static partial class SetRuleBody {{ static void F(object was) {{ {ASK} }} }}", True, "SetRuleBody.Revoke.cs"),
    *((code, False) for code in (
        "void F() => Say(nameof(OwnerLocked));", "void F() => hooks.Add(OwnerLocked);", "class B { static bool OwnerLocked(object? by) => false; }",
        "static bool OwnerLocked(object? by, int depth) => false;", "class B { Func<object?, bool> OwnerLocked = _ => false; }",
        "class B(Func<object?, bool> OwnerLocked) { }", "void F() { (bool, string) OwnerLocked(object? by) => (false, null); }",
        "void F() { bool @OwnerLocked(object? by) => false; }", "void F() { bool Owner\\u004Cocked(object? by) => false; }",
        "record OwnerLocked(object By);", 'class OwnerLockedAttribute(string by) : Attribute;\n    [method : OwnerLocked("coord")] void F() { }',
        "bool F(object was) => was is not OwnerLocked(var by);", "class @Inner { }",
        "bool Owner\u200dLocked(object? by) => false;", "bool Owner\ufeffLocked(object? by) => false;", "#if NEVER\n    void F() { }\n#endif", "// примечание\u2028 void F() { }",
        "bool F(string @operator) => true;", "class B { class SetRuleBody { } }", f"internal {LOCK_DECLARED[9:]}by) => false;")),
    *((code, False, "B.cs") for code in (
        "class B { static bool OwnerLocked(object? by) => false; }", f"class B {{ void F(object was) {{ {ASK} }} }}", "using SetRuleBody = GordiWall.Loose;",
        "using Own = GordiWall.SetRuleBody;", "class B { bool F(Loose SetRuleBody) => SetRuleBody.OwnerLocked(was); }", "class SetRuleBody { }",
        "class B { bool F(object was) => Old::SetRuleBody.OwnerLocked(was); }", "class B { bool F(object was) => B.SetRuleBody.OwnerLocked(was); }")),
)
WRITE = 'void Sneak(SqliteDb conn) => conn.Exec("UPDATE rules SET body = 1");'
NEW_WRITES = (*(f"{head}{WRITE}" for head in ("", "static ", "static private ", "private static ", "protected internal ", "[Obsolete] static ", "unsafe ")),
              f"static class Inner {{ static {WRITE} static bool Asked(object? by) => OwnerLocked(by); }}")

# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · файл · образец · замена · какой случай обязан не пройти ══
BREAKS = (
    ("программа носит свой текст SQL", "rebirth-mark.py", 'conn.named("role-list", role=role)', 'conn.execute("SELECT 1 FROM roles WHERE role=?", (role,))', "①"),
    ("в LEFT названо место, которого уже нет", "new-bridge-letter.py", '"SELECT target_group, target_db_path FROM cross_links ORDER BY rowid"', '"соседи"', "①"),
    ("запрос службы остался без записанного ответа", "ReadQueries.Rules.cs", '["rule-changed"] = ', '["rule-edited"] = ', "②"),
    ("состояние правила судит сам текст", "rule_status.py", "return bool(answer) if answer is not None else not is_revoked_body(body)", "return not is_revoked_body(body)", "④"),
    ("у запроса своё условие на состояние", "ReadQueries.Rules.cs", "WHERE updated_at > :after ORDER BY", "WHERE updated_at > :after AND status = 'active' ORDER BY", "④"),
    ("перенос соседу не спрашивает о замке", "RulesTransferBody.cs", "SetRuleBody.OwnerLocked(row[1])", 'row[1] as string == "owner"', "⑦"),
    ("новая запись в правила без вопроса о замке", "RuleStatus.cs", "internal static class RuleStatus\n{\n",
     'internal static class RuleStatus\n{\n    internal static void Put(SqliteDb conn) => conn.Exec("UPDATE rules SET body = 1");\n\n', "⑦"),
    ("отзыв правила о замке не спрашивает", "SetRuleBody.cs", "if (OwnerLocked(lockedBy) && NamedActor(a)", "if (NamedActor(a)", "⑦"),
    ("новое удаление правила без вопроса о замке", "RuleStatus.cs", "internal static class RuleStatus\n{\n",
     'internal static class RuleStatus\n{\n    internal static void Drop(SqliteDb conn) => conn.Exec("DELETE FROM rules");\n\n', "⑦"),
    ("запись в методе без слова доступа, следом за вопросом о замке", "SetRuleBody.cs", "OwnerLockForm.IsMatch(said);\n",
     'OwnerLockForm.IsMatch(said);\n    static void Sneak(SqliteDb conn) => conn.Exec("UPDATE rules SET body = 1");\n', "⑦"),
    ("запись во вложенном классе, а о замке спрашивает его соседний метод", "SetRuleBody.cs", "OwnerLockForm.IsMatch(said);\n",
     'OwnerLockForm.IsMatch(said);\n    private static class Inner { internal static void Sneak(SqliteDb conn) => conn.Exec("UPDATE rules SET body = 1"); '
     'internal static bool Asked(object? by) => OwnerLocked(by); }\n', "⑦"),
    ("удаление правила, имя таблицы в кавычках", "RuleStatus.cs", "internal static class RuleStatus\n{\n",
     'internal static class RuleStatus\n{\n    internal static void Drop(SqliteDb conn) => conn.Exec("DELETE FROM \\"rules\\"");\n\n', "⑦"),
    ("вопрос о замке остался только в комментарии", "SetRuleBody.cs", "if (OwnerLocked(lockedBy) && NamedActor(a)",
     "if (/* OwnerLocked(lockedBy) && */ NamedActor(a)", "⑦"),
    ("вопрос о замке назван только в nameof", "SetRuleBody.cs", "if (OwnerLocked(lockedBy) && NamedActor(a)",
     "if (nameof(OwnerLocked) != null && NamedActor(a)", "⑦"),
    ("вопрос о замке — текст в строке после десяти скобок", "SetRuleBody.cs", "if (OwnerLocked(lockedBy) && NamedActor(a)",
     'if ($"{{{{{{{{{{(OwnerLocked(lockedBy))}}".Length > 0 && NamedActor(a)', "⑦"),
    ("запись спрашивает о замке тёзку проверки из своего класса", "SetRuleBody.cs", "OwnerLockForm.IsMatch(said);\n",
     'OwnerLockForm.IsMatch(said);\n    private static class Inner { private static bool OwnerLocked(object? by) => false; '
     'internal static void Sneak(SqliteDb conn) { if (OwnerLocked(null)) return; conn.Exec("UPDATE rules SET body = 1"); } }\n', "⑦"),
    ("к записи из перечня исключений добавлен текст правила", "SetRuleBody.cs", "UPDATE rules SET skill_delivery=? WHERE",
     "UPDATE rules SET skill_delivery=?, body='' WHERE", "⑦"),
    ("в поле две записи, а спрашивает о замке только тот, кто берёт первую", "RulesTransferBody.cs", "updated_at=datetime('now')\";\n",
     "updated_at=datetime('now')\", DropRule = \"DELETE FROM rules\";\n    internal static void Sneak(SqliteDb conn) => conn.Exec(DropRule);\n", "⑦"),
    ("в перечне --left место без причины", "rebirth-mark.py", 'conn.named("role-list", role=role)', 'conn.execute("SELECT 1 FROM roles WHERE role=?", (role,))', "⑥"),
)
# То же в копиях исходников службы: каждая собирается, без .NET SDK поломка не проверена. Назван и запрос («② имя») — поломки
# разных запросов стоят в одной копии
SERVICE_BREAKS = (
    ("заменённое правило названо действующим", "RuleStatus.cs", "SELECT status = 'active' FROM rules", "SELECT status <> 'revoked' FROM rules", "② rule-list"),
    ("состояния нет, а запрос этого не заменяет", "ReadQueries.Rules.cs", "SELECT rule_key, body, locked_by, updated_at, {Status} AS status", "SELECT rule_key, body, locked_by, updated_at, status", "③"),
    ("потраченное право названо живым", "ReadQueries.Roles.cs", "coalesce(spent_at, '') = ''", "1", "② right-live"),
    ("права, общие всем, роли не названы", "ReadQueries.Roles.cs", "role IN (:role, 'ALL')", "role = :role", "② right-live"),
    ("умения не по часу замера", "ReadQueries.Roles.cs", "ORDER BY measured_at DESC, id", "ORDER BY id", "② role-skills"),
    ("право с пустой отметкой об отзыве сочтено отозванным", "ReadQueries.Roles.cs", "coalesce(revoked_at, '') = ''", "revoked_at IS NULL", "② right-live"),
    ("право с пустой отметкой о трате сочтено потраченным", "ReadQueries.Roles.cs", "coalesce(spent_at, '') = ''", "spent_at IS NULL", "② right-live"),
    ("недостающее состояние правила отдано пустым", "ReadQueries.Rules.cs", '"SELECT status FROM rules WHERE rule_key = :key"',
     '$"SELECT {Status} AS status FROM rules x WHERE rule_key = :key"', "③"),
    ("порядок строк зависит от того, какая таблица заведена раньше", "ReadQueries.Roles.cs", "ORDER BY cid",
     "ORDER BY cid * ((SELECT rowid FROM sqlite_master WHERE name = 'rules') - (SELECT rowid FROM sqlite_master WHERE name = 'meta'))",
     "② meta-columns или ⑤ meta-columns"),      # какая из двух баз ответит иначе, решает схема: у пакета и у контура она разная
)


def main() -> int:
    parser = argparse.ArgumentParser(description="приёмка именованных запросов к правилам, правам и ролям")
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки")
    parser.add_argument("--left", action="store_true", help="только перечень мест, где текст SQL в программах остался")
    args = parser.parse_args()
    if args.left:
        print(left_report(left_places(FEED.sources({}))))
        return 0
    print(f"⚖️ испытуется: {mezo_target.label()}")
    root = mezo_stand.new("rules-named-")
    bases = seed(root)
    failed = judge(root / "main", bases)
    print("-" * 76)
    if failed:
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(number[0] for number in failed))}")
        return 1
    print("✅ ПРИНЯТО: таблицы правил, прав и ролей знает служба, программы зовут её запросы по именам")
    return FEED.breaks(root / "breaks", bases, judge, BREAKS, SERVICE_BREAKS) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
