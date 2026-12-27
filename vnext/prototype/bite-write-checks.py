#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-write-checks.py — приёмка проверок записи: записка, объявление, карточка и память роли проверяют себя до записи.

    python vnext/prototype/bite-write-checks.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-write-checks.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Служба vnext/service/GordiWall: место вызова проверок (WriteChecks.cs), сами проверки (WriteCheck.*.cs) и счёт
отказов (WriteRefusals.cs) — запросами прямо в тело службы. Последняя часть — программы: номер чата доезжает до службы, отказ
самой программы посчитан один раз (mezo_refusals.py), сводка (write-refusals.py) говорит правду.
Живой базы приёмка не касается. Настоящей службы нет — отказ, код 2: судить нечем.

Случаи разделены на шесть частей; нарочная поломка гонит только случаи своей части и обязана провалить ровно названные.
Поломки службы вложены в ОДНУ копию её исходников и включаются переменной среды BITE_WRITE_CHECKS_BREAK; без неё копия
обязана пройти все случаи (контроль). Поломка программы — правка своей копии scripts, сборки она не требует. База и среда
случая — устройством bite-card-close-answer.py.

⚖️ ГРАНИЦЫ: пароли и ключи здесь выдуманы; доля верных у подсказки о просьбе здесь не меряется — она снята на записках
живого контура; доставку сигнала приёмка не проверяет.
"""
from __future__ import annotations

import argparse
import importlib
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand  # noqa: E402
import mezo_wall  # noqa: E402

kit = importlib.import_module("bite-card-close-answer")   # база, копии scripts и среда случая — одним устройством
templates = importlib.import_module("signal-templates")   # заготовка сигнала: текст службы обязан с ней сойтись
SWITCH_ENV = "BITE_WRITE_CHECKS_BREAK"
kit.SWITCH_ENV = SWITCH_ENV
kit.DROP_ENV = kit.DROP_ENV | {SWITCH_ENV}

A, B, C, D, E = ROLES = "ALPHA", "BETA", "GAMMA", "DELTA", "EPSILON"
CHAT = {role: f"{n}0000000-0000-4000-8000-00000000000{n}" for n, role in enumerate(ROLES, 1)}
UNKNOWN_CHAT = "f0000000-0000-4000-8000-00000000000f"
CHAT_ENV = "CLAUDE_CODE_SESSION_ID"
SECRET = "Zx9-kLm2Qp"                      # выдуман; ниже такие же
WITH_SECRET = f"строка соединения: Password={SECRET};Port=1"

KIND = "пароль после password= или pwd="

PEM = "-----BEGIN RSA " + "PRIVATE KEY-----\nMIIabc\n-----END RSA " + "PRIVATE KEY-----"
# Собраны из кусков: поиск секретов в исходниках пакета не должен останавливаться на этом файле
LEAKS = [
    (KIND, "Host=db;Username=app;Password=Zx9-kLm2Qp;Port=1"), (KIND, "pwd=correcthorse1"), (KIND, "PASSWORD = 'h7$Kd92!x'"),
    (KIND, "password=Qw(rt7yu"),
    (KIND, "POSTGRES_PASSWORD=Zx9kLm2Qp"), ("пароль в адресе", "postgres://app:Zx9kLm2Qp@db:5432/a"), ("закрытый ключ", PEM),
    ("ключ GitHub", "ghp_" + "a1B2" * 9), ("ключ GitHub", "github_pat_" + "a1B2" * 9),
    ("ключ GitLab", "glpat-" + "Ab1_" * 6), ("ключ вида sk-", "sk-ant-" + "a1B2" * 7),
    ("ключ AWS", "AKIA" + "ABCD1234" * 2), ("ключ Google", "AIza" + "a1B2c" * 7),
    ("токен JWT", ".".join(("eyJ" + "a1B2c3D4e5", "eyJ" + "a1B2c3D4e5", "a1B2c3D4e5"))),
]
HARMLESS = [
    "Password=__DB_PASSWORD__", "Password=$DB_PASS", "Password=%DB_PASS%", "Password=<значение>", "Password=…", "Password=***",
    "password=[^;]*", "https://имя:пароль@узел", "Password=__LOCAL_APP__;x", "password=\nследующая_строка", "pwd=ab1",
    "connect(password=args.password)", "password = db_password", "password=getpass()", 'password=os.environ["DB_PASS"]',
    "if password == expected_value:", "пароль лежит в хранилище секретов, имя записи — db/app",
]

# ═══ НАРОЧНЫЕ ПОЛОМКИ: имя → (файл службы, образец, замена, случаи) ════════════════════════════════════════
CHECKS = "WriteChecks.cs"
COUNT = "WriteRefusals.cs"
FOREIGN = "WriteCheck.ForeignChat.cs"
SECRETS = "WriteCheck.Secret.cs"
ASK = "WriteCheck.RequestWithoutCard.cs"
SIGNAL = "WriteCheck.ReadySignal.cs"
NOTE = "FeedWriteBody.Note.cs"
FEED = "FeedWriteBody.cs"
CARDS = "BacklogWriteBody.cs"
MEMORY = "MemoryWriteBody.cs"
RUNNER = "ToolRunner.cs"
SWITCH_HELPER = (
    CHECKS, "    private static readonly SecretCheck Secret = new();\n",
    "    internal static bool BiteBroken(string name) =>\n"
    f"        Environment.GetEnvironmentVariable(\"{SWITCH_ENV}\") == name;\n\n"
    "    private static readonly SecretCheck Secret = new();\n")


def on(name: str) -> str:
    return f"WriteChecks.BiteBroken(\"{name}\")"


SERVICE_BREAKS = {
    # часть «место вызова и счёт»
    "no-call-note": (
        NOTE, "WriteChecks.Before(io, conn, item, $\"⛔ {lost}\");",
        f"if (!{on('no-call-note')}) WriteChecks.Before(io, conn, item, $\"⛔ {{lost}}\");", set("①②⑧⑨")),
    "no-call-broadcast": (
        FEED, "WriteChecks.Before(io, conn, item, \"⛔ объявление НЕ записано\");",
        f"if (!{on('no-call-broadcast')}) WriteChecks.Before(io, conn, item, \"⛔ объявление НЕ записано\");", set("③⑭")),
    "no-call-card": (
        CARDS, "WriteChecks.Before(io, cards, item, ", f"if (!{on('no-call-card')}) WriteChecks.Before(io, cards, item, ",
        set("④⑦")),
    "no-call-memory": (
        MEMORY, "WriteChecks.Before(io, conn, who.Item, lost);",
        f"if (!{on('no-call-memory')}) WriteChecks.Before(io, conn, who.Item, lost);", {"⑤"}),
    "no-call-measure": (
        "ImproveBody.Assess.cs", "if (measure is not null) WriteChecks.BeforeMeasure(",
        f"if (measure is not null && !{on('no-call-measure')}) WriteChecks.BeforeMeasure(", {"⑥"}),
    "first-reason-only": (
        CHECKS, "        foreach (var check in checks)\n",
        f"        foreach (var check in checks.Where(_ => found.Count == 0 || !{on('first-reason-only')}))\n", {"⑦"}),
    "crash-stops-write": (
        CHECKS, "        catch (Exception e)\n", f"        catch (Exception e) when (!{on('crash-stops-write')})\n", {"⑨"}),
    "crash-not-counted": (
        CHECKS, "WriteRefusals.Count(item, $\"{check.Key}:сбой\");",
        f"if (!{on('crash-not-counted')}) WriteRefusals.Count(item, $\"{{check.Key}}:сбой\");", {"⑨"}),
    "dry-counted": (
        COUNT, "        if (dryRun || !File.Exists(db) && !SqliteDb.MovedAway(db)) return;\n",
        f"        if ((dryRun && !{on('dry-counted')}) || !File.Exists(db) && !SqliteDb.MovedAway(db)) return;\n", set("⑧⑬")),
    "count-off": (
        COUNT, "conn.Query(Insert, PyText.Upper(hand), target, check);",
        f"if (!{on('count-off')}) conn.Query(Insert, PyText.Upper(hand), target, check);", set("①②③④⑤⑥⑦⑨⑩⑬")),
    "count-failure-loud": (
        COUNT, "        catch (Exception)\n", f"        catch (Exception) when (!{on('count-failure-loud')})\n", {"⑭"}),
    "any-target": (
        COUNT, "        if (!TargetForm.IsMatch(target))\n",
        f"        if (!TargetForm.IsMatch(target) && !{on('any-target')})\n", {"⑬"}),
    # часть «чужая роль»
    "role-not-hand": (
        CARDS, "string.IsNullOrEmpty(a.Actor) ? a.Role ?? \"\" : a.Actor, \"--actor \"",
        f"string.IsNullOrEmpty(a.Actor) || {on('role-not-hand')} ? a.Role ?? \"\" : a.Actor, \"--actor \"", {"⑳"}),
    "mine-ignored": (
        FOREIGN, "if (owners.Count == 0 || mineToo) return null;",
        f"if (owners.Count == 0 || (mineToo && !{on('mine-ignored')})) return null;", {"⑰"}),
    "unknown-refused": (
        FOREIGN, "is not { } chat) return null;",
        f"is not {{ }} chat) return {on('unknown-refused')} ? \"номера нет\" : null;", set("⑯㉑㉒")),
    "chat-from-env": (
        CHECKS, "? FeedWriteBody.OptText(r, \"chat\") : null;",
        "? FeedWriteBody.OptText(r, \"chat\") : BiteBroken(\"chat-from-env\")\n"
        f"            ? Environment.GetEnvironmentVariable(\"{CHAT_ENV}\") : null;", {"㉑"}),
    "mcp-env-kept": (
        RUNNER, "psi.Environment.Remove(\"CLAUDE_CODE_SESSION_ID\");",
        f"if (!{on('mcp-env-kept')}) psi.Environment.Remove(\"{CHAT_ENV}\");", {"㉒"}),
    # часть «пароль»
    "placeholder-caught": (
        SECRETS, "&& !Placeholder.IsMatch(m.Groups[1].Value))",
        f"&& ({on('placeholder-caught')} || !Placeholder.IsMatch(m.Groups[1].Value)))", {"㉕"}),
    "short-caught": (
        SECRETS, "if (Real.IsMatch(m.Groups[1].Value) ",
        f"if (({on('short-caught')} || Real.IsMatch(m.Groups[1].Value)) ", {"㉕"}),
    "plain-keys-missed": (
        SECRETS, "        foreach (var (kind, form) in Whole)\n",
        f"        foreach (var (kind, form) in Whole.Where(_ => !{on('plain-keys-missed')}))\n", {"㉔"}),
    "criterion-unread": (
        CARDS, "(\"критерий\", a.DoneWhen)", f"(\"критерий\", {on('criterion-unread')} ? null : a.DoneWhen)", {"㉖"}),
    "file-unread": (
        CHECKS, "        if (string.IsNullOrEmpty(file)) return (text, file);\n",
        "        if (string.IsNullOrEmpty(file) || BiteBroken(\"file-unread\")) return (text, file);\n", {"㉖"}),
    "value-printed": (
        SECRETS, "+ \"   👉 убери значение,",
        f"+ ({on('value-printed')} ? item.Texts[0].Value : \"\") + \"   👉 убери значение,", {"㉘"}),
    "old-text-judged": (
        "MemoryWriteBody.Check.cs", "            WriteChecks.Texts([.. Typed.Select(t =>",
        f"            WriteChecks.Texts([.. {on('old-text-judged')} && r.TryGetProperty(\"lost\", out var gone)\n"
        "                                 && gone.ValueKind == JsonValueKind.Object\n"
        "                    ? new (string, string?)[] { (\"прежний текст\", gone.GetProperty(\"body\").GetString()) }\n"
        "                    : Array.Empty<(string, string?)>(),\n                .. Typed.Select(t =>", {"㉙"}),
    # часть «просьба без карточки»
    "task-ignored": (
        ASK, "if (item.Card is not null || ", f"if ((item.Card is not null && !{on('task-ignored')}) || ", {"㉜"}),
    "number-ignored": (
        ASK, "item.Texts.Any(t => CardNumber.IsMatch(t.Value))",
        f"(item.Texts.Any(t => CardNumber.IsMatch(t.Value)) && !{on('number-ignored')})", {"㉝"}),
    "denial-ignored": (
        ASK, "&& !Denied.IsMatch(own[Math.Max(0, m.Index - 8)..m.Index])) return true;",
        f"&& ({on('denial-ignored')} || !Denied.IsMatch(own[Math.Max(0, m.Index - 8)..m.Index]))) return true;", {"㉞"}),
    "quote-kept": (
        ASK, "Quoted.Replace(text, \"\")", f"({on('quote-kept')} ? text : Quoted.Replace(text, \"\"))", {"㉟"}),
    "any-addressee": (
        ASK, "r != hand && conn.One(\"SELECT 1 FROM roles WHERE role = ?\", r) is not null",
        f"{on('any-addressee')} || (r != hand && conn.One(\"SELECT 1 FROM roles WHERE role = ?\", r) is not null)", {"㊱"}),
    "order-anywhere": (
        ASK, "return Order.IsMatch(own.Split", f"return Order.IsMatch({on('order-anywhere')} ? own : own.Split", {"㊲"}),
    "dry-run-speaks": (
        NOTE, "if (id is { } number && !a.DryRun)",
        f"if (id is {{ }} number && (!a.DryRun || {on('dry-run-speaks')}))", {"㊲"}),
    # часть «готовый сигнал»
    "own-session": (
        SIGNAL, "SessionOf(conn, role) is", f"SessionOf(conn, {on('own-session')} ? hand : role) is", set("㊳㊵㊶㊷")),
    "copies-too": (
        NOTE, "            To = a.Note?.To ?? [],\n",
        f"            To = a.Note is null ? [] : {on('copies-too')} ? [.. a.Note.To, .. a.Note.Cc] : a.Note.To,\n", {"㊵"}),
    "text-differs": (
        SIGNAL, "+ \"читай лентой, не этим сообщением. Отвечать — в ленту.\";",
        f"+ ({on('text-differs')} ? \"ответь здесь\" : \"читай лентой, не этим сообщением. Отвечать — в ленту.\");", set("㊳㊶")),
    "no-limit": (SIGNAL, "if (to.Count > Most)", f"if (to.Count > Most && !{on('no-limit')})", {"㊶"}),
}
CHAT_SENT = 'os.environ.get("CLAUDE_CODE_SESSION_ID")'
# поломки программ: файл scripts, образец (встречается ровно раз), замена, какие случаи обязаны провалиться
SCRIPT_BREAKS = {
    "note-chat-lost": ("write-message.py", CHAT_SENT, "None", {"㊻"}),
    "card-chat-lost": ("backlog.py", CHAT_SENT, "None", {"㊼"}),
    "broadcast-chat-lost": ("broadcast.py", CHAT_SENT, "None", {"㊽"}),
    "program-count-off": ("mezo_refusals.py", "    if dry_run:\n        return\n", "    return\n", set("㊸㊺")),
    "program-dry-counted": ("mezo_refusals.py", "    if dry_run:\n        return\n", "", {"㊹"}),
    "service-refusal-twice": (
        "write-message.py", "        sys.exit(code)\n\n    # Исход неизвестен",
        "        mezo_refusals.count(__file__, request[\"db\"], request[\"role\"], \"feed:note\", \"other\")\n"
        "        sys.exit(code)\n\n    # Исход неизвестен", {"㊻"}),
    "days-ignored": ("write-refusals.py", "days=a.days)", "days=3650)", {"㊾"}),
    "crash-as-refusal": ("write-refusals.py", "        if check.endswith(CRASH):\n", "        if False:\n", {"㊾"}),
}
BREAKS = {**SERVICE_BREAKS, **SCRIPT_BREAKS}
BREAK_NAMES = list(BREAKS)

CASE_NAMES = {
    "①": "записка с паролем: код 1, записки нет, в базе прибавилась только строка счёта",
    "②": "статус роли с паролем (вызов без записки): то же",
    "③": "объявление с паролем: то же",
    "④": "комментарий карточки с паролем: то же",
    "⑤": "раздел памяти с паролем: то же",
    "⑥": "карточка-мера с паролем (оценка класса событий): то же",
    "⑦": "две причины сразу: напечатаны обе, строка счёта одна и называет обе",
    "⑧": "холостой прогон: отказ тот же, счёт пуст",
    "⑨": "сбой самой проверки: сказано, что она не выполнилась; записка записана; сбой посчитан",
    "⑩": "отказ не проверки, а самого тела (карточки с таким номером нет): посчитан как «other»",
    "⑪": "базы нет: код 1, файл не заведён",
    "⑫": "запрос без ключа chat (программы прежнего выпуска): записка и карточка пишутся",
    "⑬": "команда refusal: строка счёта; вхолостую и без базы — ничего; чужая форма слова — код 64, ничего",
    "⑭": "счёт записать не удалось (база занята): отказ тот же, код 1",
    "⑮": "свой чат пишет; чужая роль — отказ с именем владельца чата и готовым ключом; вид номера не важен",
    "⑯": "номера нет, номер в реестре не записан: пишется",
    "⑰": "чат записан за двумя ролями: пишет от имени каждой",
    "⑱": "номер только в прежних записях реестра: своей роли — пишется, другой — отказ",
    "⑲": "база без столбца номера чата и без реестра: пишется",
    "⑳": "карточка другой роли: с --actor своей роли заводится, без него — отказ и готовый --actor",
    "㉑": "чужой номер только в среде службы: пишется",
    "㉒": "вызов через службу MCP, запущенную чатом другой роли: память пишется",
    "㉓": "память другой роли: рука названа своей — пишется, не названа — отказ",
    "㉔": "четырнадцать выдуманных паролей и ключей: каждый отказан, и вид назван",
    "㉕": "семнадцать заглушек, обрывков и имён из кода: записка с ними записана",
    "㉖": "карточка: пароль в названии, теле, критерии, файле критерия, пояснении и причине вне набора — отказ",
    "㉗": "память: пароль в тексте раздела и в источнике отдельной записи — отказ",
    "㉘": "самого значения нет ни в выводе, ни в базе; назван номер строки",
    "㉙": "пароль уже лежит в разделе: сохранить раздел без него можно",
    "㉚": "текст карточки из файла записан как проверен; файла нет — прежний сбой, код 70",
    "㉛": "просьба с адресатом без карточки: подсказка с готовой командой, записка записана, ответ — одна строка JSON",
    "㉜": "карточка названа ключом --task: подсказки нет",
    "㉝": "карточка названа в тексте: подсказки нет",
    "㉞": "«не прошу», «ничего не  прошу»: подсказки нет",
    "㉟": "просьба внутри цитаты, команды и блока кода: подсказки нет",
    "㊱": "без адресата, владельцу, самому себе: подсказки нет",
    "㊲": "повелительное слово в первой строке — подсказка, во второй — нет; вхолостую — нет",
    "㊳": "один адресат: готовый вызов с номером сессии ЕГО чата, текст слово в слово из signal-templates.py",
    "㊴": "номер сессии не записан, столбца нет, реестра нет: записка записана, сигнала нет",
    "㊵": "копия (--cc): сигнала нет",
    "㊶": "трое — три вызова, четверо — одна строка с командой",
    "㊷": "write-message.py целиком: код 0, номер записки назван, сигнал и подсказка видны",
    "㊸": "write-message.py отказал сам (адресат, блок кода, основание, повтор): строка счёта на каждый отказ, имя проверки названо",
    "㊹": "те же отказы вхолостую: коды те же, счёт пуст",
    "㊺": "save-phoenix.py отказал сам (пустой раздел, чужая правка, резкое сокращение): посчитано",
    "㊻": "write-message.py из чата другой роли: отказ службы, посчитан один раз; своя роль — пишется",
    "㊼": "backlog.py из чата другой роли: то же",
    "㊽": "broadcast.py из чата другой роли: то же",
    "㊾": "write-refusals.py: пусто — «нет»; число только за срок; сбой проверки — отдельной строкой «⚠️», не отказом",
}
PARTS = [set("①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭"), set("⑮⑯⑰⑱⑲⑳㉑㉒㉓"), set("㉔㉕㉖㉗㉘㉙㉚"), set("㉛㉜㉝㉞㉟㊱㊲"), set("㊳㊴㊵㊶㊷"),
         set("㊸㊹㊺㊻㊼㊽㊾")]


# ═══ ЗАПРОСЫ ═══════════════════════════════════════════════════════════════════════════════════════════════
def ask(run, where: Path, body: str, request: dict, **env) -> kit.Ran:
    """Тело службы напрямую: чистая сборка или копия с поломками, среда — случая."""
    path = where / "request.json"
    path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8", newline="\n")
    r = subprocess.run([str(run.exe), "body", body, "--request", str(path)], env=run.env(where, **env), cwd=str(where),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120)
    return kit.Ran(r.returncode, r.stdout or "", r.stderr or "")


def note(db: Path, body: str | None, *, role=A, to=(), cc=(), task=None, poll=None, dry=False, **chat) -> dict:
    """Запрос записки; body=None — только статус роли; chat=… — ключ номера чата (без него ключа в запросе нет)."""
    part = None if body is None else {
        "body": body, "tags": "[]", "priority": "normal", "timestamp": "2026-01-01 12:00:00",
        "addressed_by": "field" if to else None, "broadcast": False, "reply_to": None, "resolves": False, "task": task,
        "to": list(to), "cc": list(cc), "reviewed": [], "ack": None, "status_template": None}
    return {"cmd": "note", "db": str(db), "dry_run": dry, "role": role, "note": part, "poll": poll, **chat}


def card(db: Path, cmd: str, **values) -> dict:
    keys = ("id", "actor", "role", "title", "body", "body_file", "priority", "tags", "parent", "track", "done_when",
            "done_when_file", "text", "text_file", "new_status", "foreign", "note", "note_file", "reviewer", "events", "turn",
            "minutes", "off_pool", "refs_checker", "env_role")
    request = {"cmd": cmd, "db": str(db), "dry_run": False, "full": False, "interviewed": False, "release": False,
               "python": sys.executable, **dict.fromkeys(keys)}
    if cmd == "add":
        request.update(role=A, title="карточка пробы", body="тело", tags="", done_when="критерий", priority="normal")
    return {**request, **values}


def memory(db: Path, body: str, *, role=A, actor=None, version=None, before=None, **values) -> dict:
    """Запрос сохранения раздела state; before — прежний текст раздела, version — номер его последней версии."""
    seen = None if before is None else hashlib.sha256(before.encode("utf-8")).hexdigest()
    return {"cmd": "save", "db": str(db), "dry_run": False, "role": role, "actor": actor or role, "section": "state",
            "seen": {"body_sha256": seen, "version_id": version}, "records": None, "touch": False, "chat": None,
            "reader_script": "read-messages.py", "db_option": "", "dbq": "db-q.py", "body": body, "reason": "save",
            "keep_versions": 5, "archive_rule": "проба", "audit_diff": "проба", "snapshot": None, "lost": None, **values}


def measure(db: Path, body: str) -> dict:
    return {"cmd": "assess", "db": str(db), "dry_run": False, "actor": A, "class_key": "role:write:probe", "skip": False,
            "measure": True, "reason": None, "title": "мера пробы", "layer": "cause", "measure_kind": "check",
            "whose": "contour", "body": body, "body_file": None, "role": None, "priority": "normal",
            "check": "приёмка пробы", "due": "2099-01-01", "refs_checker": None, "python": sys.executable, "env_role": None,
            "track": None, "tokens": None, "own_hand": True}


# ═══ БАЗА СЛУЧАЯ ═══════════════════════════════════════════════════════════════════════════════════════════
def seat_chat(db: Path, role: str, chat: str | None = None, session: str | None = None) -> None:
    kit.write_rows(db, "INSERT INTO role_sessions (role, address, noted_by, transcript_id, session_id) VALUES (?, ?, ?, ?, ?)",
                   role, f"{role.lower()} [abc123]", role, chat, session)


def refusals(db: Path) -> list:
    return kit.read_rows(db, "SELECT actor_role, target, diff_md FROM audit_log WHERE action = 'write_refused' "
                             "ORDER BY id")


def notes(db: Path) -> int:
    return kit.read_rows(db, "SELECT COUNT(*) FROM messages")[0][0]


def told(checks: list, *runs: kit.Ran) -> tuple:
    """(все ли сошлись, подробность): у провала названо, что не сошлось, и конец вывода."""
    bad = [name for name, ok in checks if not ok]
    return not bad, (f"сошлось: {' · '.join(name for name, _ok in checks)}" if not bad
                     else f"НЕ сошлось: {' · '.join(bad)}" + "".join(f" · код {r.code}{kit.tail(r)}" for r in runs))


def refused(run, request, body: str, lost: str, counted: tuple, *, words=(), prepare=None) -> tuple:
    """Отказ: код 1, первая строка — чего не записано, в базе прибавилась ровно одна строка счёта."""
    where, db = run.base(f"refused-{counted[1].replace(':', '-')}")
    if prepare:
        prepare(db)
    before = kit.fingerprint(db)
    r = ask(run, where, body, request(db))
    return told([("код 1", r.code == 1), (f"начало «{lost}»", r.err.startswith(lost)),
                 ("стандартный вывод пуст", not r.out),
                 *((f"«{w}»", w in r.err) for w in words),
                 ("прочее в базе прежнее", kit.fingerprint(db) == before), (f"счёт {counted}", refusals(db) == [counted])], r)


def written(run, request: dict, body: str = "feed-write", **env) -> tuple[bool, kit.Ran]:
    r = ask(run, Path(request["db"]).parent.parent, body, request, **env)
    return r.code == 0 and not refusals(Path(request["db"])), r


# ═══ ЧАСТЬ «МЕСТО ВЫЗОВА И СЧЁТ» ════════════════════════════════════════════════════════════════════════════
def case_1(run):
    return refused(run, lambda db: note(db, WITH_SECRET), "feed-write", "⛔ записка НЕ записана: ", (A, "feed:note", "secret"),
                   words=[KIND])


def case_2(run):
    return refused(run, lambda db: note(db, None, poll=WITH_SECRET), "feed-write", "⛔ статус роли НЕ записан: ",
                   (A, "feed:poll", "secret"), words=["статус роли, строка 1"])


def broadcast(db: Path, body: str, **chat) -> dict:
    return {"cmd": "broadcast", "db": str(db), "role": A, "body": body, "tags": "", "cta": False, **chat}


def case_3(run):
    return refused(run, lambda db: broadcast(db, WITH_SECRET), "feed-write", "⛔ объявление НЕ записано: ",
                   (A, "feed:broadcast", "secret"), words=[KIND])


def case_4(run):
    return refused(run, lambda db: card(db, "comment", id=1, actor=A, body=WITH_SECRET), "backlog-write",
                   "⛔ карточка #1 НЕ изменена: ", (A, "backlog:comment", "secret"), words=["тело, строка 1"], prepare=kit.new_card)


def case_5(run):
    return refused(run, lambda db: memory(db, WITH_SECRET), "memory-write", "память роли НЕ записана: ",
                   (A, "memory:save", "secret"), words=["текст раздела, строка 1"])


def case_6(run):
    return refused(run, lambda db: measure(db, WITH_SECRET), "improve", "⛔ мера НЕ записана: ",
                   (A, "improve:assess", "secret"), words=[KIND])


def case_7(run):
    def prepare(db):
        kit.new_card(db)
        seat_chat(db, B, CHAT[B])
    return refused(run, lambda db: card(db, "comment", id=1, actor=A, body=WITH_SECRET, chat=CHAT[B]), "backlog-write",
                   "⛔ карточка #1 НЕ изменена: ", (A, "backlog:comment", "foreign-chat,secret"),
                   words=[f"записан за ролью {B}", "и ещё: ", KIND], prepare=prepare)


def case_8(run):
    where, db = run.base("dry-run")
    r = ask(run, where, "feed-write", note(db, WITH_SECRET, dry=True))
    return told([("код 1", r.code == 1), ("причина названа", KIND in r.err), ("счёт пуст", refusals(db) == [])], r)


def case_9(run):
    where, db = run.base("check-crashed")
    # Имя роли в прежней записи реестра — не текст: проверка чужой роли на нём падает
    kit.write_rows(db, "INSERT INTO role_sessions_history (role, transcript_id) VALUES (x'00ff', ?)", CHAT[C])
    r = ask(run, where, "feed-write", note(db, "записка пробы", chat=CHAT[C]))
    return told([("код 0", r.code == 0), ("записка в базе", notes(db) == 1),
                 ("сказано о сбое", "проверка «foreign-chat» не выполнилась" in r.err),
                 ("сбой посчитан", refusals(db) == [(A, "feed:note", "foreign-chat:сбой")])], r)


def case_10(run):
    where, db = run.base("own-refusal")
    before = kit.fingerprint(db)
    r = ask(run, where, "backlog-write", card(db, "comment", id=77, actor="alpha", body="текст"))
    return told([("код 1", r.code == 1), ("прочее в базе прежнее", kit.fingerprint(db) == before),
                 ("посчитан", refusals(db) == [(A, "backlog:comment", "other")])], r)


def case_11(run):
    where, db = run.base("no-database")
    absent = db.with_name("absent.db")
    r = ask(run, where, "feed-write", note(absent, "записка"))
    return told([("код 1", r.code == 1), ("сказано о базе", "БД не найдена" in r.err),
                 ("файла нет", not absent.exists())], r)


def case_12(run):
    where, db = run.base("no-chat-key")
    seat_chat(db, B, CHAT[B])
    n = ask(run, where, "feed-write", note(db, "записка пробы"))
    c = ask(run, where, "backlog-write", card(db, "add"))
    return told([("записка", n.code == 0 and notes(db) == 1),
                 ("карточка", c.code == 0 and kit.status_of(db, 1) == "open")], n, c)


def case_13(run):
    where, db = run.base("refusal-command")

    def send(**values):
        return ask(run, where, "feed-write", {"cmd": "refusal", "db": str(db), "dry_run": False, "role": "alpha",
                                              "target": "feed:note", "check": "long-inline", **values})
    good = send()
    counted = refusals(db)
    absent = db.with_name("absent.db")
    quiet = [send(dry_run=True), send(db=str(absent))]
    wrong = [send(target="записка: текст, который не записали"), send(check="Password=abc"), send(role=" ")]
    return told([("код 0", good.code == 0), ("строка счёта", counted == [(A, "feed:note", "long-inline")]),
                 ("вхолостую и без базы — код 0", all(r.code == 0 for r in quiet)),
                 ("файл базы не заведён", not absent.exists()), ("чужая форма — код 64", all(r.code == 64 for r in wrong)),
                 ("лишних строк нет", refusals(db) == counted)],
                good, *quiet, *wrong)


def case_14(run):
    where, db = run.base("busy")
    con = sqlite3.connect(str(db), isolation_level=None)
    try:
        con.execute("BEGIN IMMEDIATE")
        started = time.monotonic()
        r = ask(run, where, "feed-write", broadcast(db, WITH_SECRET))
        spent = time.monotonic() - started
    finally:
        con.close()
    return told([("код 1", r.code == 1), ("причина названа", KIND in r.err), ("о счёте ни слова", "сбой" not in r.err),
                 ("ждали меньше пяти секунд", spent < 5), ("счёт пуст", refusals(db) == [])], r)


# ═══ ЧАСТЬ «ЧУЖАЯ РОЛЬ» ═════════════════════════════════════════════════════════════════════════════════════
def case_15(run):
    where, db = run.base("own-and-foreign")
    seat_chat(db, A, CHAT[A])
    seat_chat(db, B, f" {CHAT[B].upper()} ")
    own = ask(run, where, "feed-write", note(db, "записка", chat=CHAT[A]))
    other = ask(run, where, "feed-write", note(db, "записка", chat=f" {CHAT[B].upper()}"))
    return told([("свой чат: код 0", own.code == 0), ("чужая роль: код 1", other.code == 1),
                 ("назван владелец", f"записан за ролью {B}, а пишет он от имени {A}" in other.err),
                 ("готовый ключ", f"--role {B}\n" in other.err), ("команда для переведённого чата", "--set-address" in other.err),
                 ("записка одна", notes(db) == 1), ("счёт", refusals(db) == [(A, "feed:note", "foreign-chat")])], own, other)


def case_16(run):
    where, db = run.base("unknown-chat")
    seat_chat(db, B, CHAT[B])
    results = [ask(run, where, "feed-write", note(db, "записка", chat=chat)) for chat in (None, "", UNKNOWN_CHAT)]
    return told([("номера нет, пуст, не записан — код 0", all(r.code == 0 for r in results)),
                 ("три записки", notes(db) == 3)], *results)


def case_17(run):
    where, db = run.base("two-roles")
    for role in (A, B):
        seat_chat(db, role, CHAT[A])
    results = [ask(run, where, "feed-write", note(db, "записка", role=role, chat=CHAT[A])) for role in (A, B)]
    return told([("пишет от имени каждой", all(r.code == 0 for r in results)), ("две записки", notes(db) == 2)],
                *results)


def case_18(run):
    where, db = run.base("history")
    seat_chat(db, A, CHAT[C])
    kit.write_rows(db, "INSERT INTO role_sessions_history (role, transcript_id) VALUES (?, ?)", A, CHAT[A])
    own = ask(run, where, "feed-write", note(db, "записка", chat=CHAT[A]))
    other = ask(run, where, "feed-write", note(db, "записка", role=B, chat=CHAT[A]))
    return told([("своя роль: код 0", own.code == 0), ("другая: код 1", other.code == 1),
                 (f"--role {A}", f"--role {A}" in other.err)], own, other)


def case_19(run):
    results = []
    for tag, statement in (("no-column", "ALTER TABLE role_sessions DROP COLUMN transcript_id"),
                           ("no-table", "DROP TABLE role_sessions")):
        where, db = run.base(tag)
        kit.write_rows(db, statement)
        results.append(ask(run, where, "feed-write", note(db, "записка", chat=CHAT[A])))
    return told([("без столбца и без реестра — код 0", all(r.code == 0 for r in results)),
                 ("о сбое ни слова", not any("не выполнилась" in r.err for r in results))], *results)


def case_20(run):
    where, db = run.base("card-of-other-role")
    seat_chat(db, B, CHAT[B])
    named = ask(run, where, "backlog-write", card(db, "add", role=C, actor=B, chat=CHAT[B]))
    silent = ask(run, where, "backlog-write", card(db, "add", role=C, chat=CHAT[B]))
    return told([("рука названа: код 0", named.code == 0), ("не названа: код 1", silent.code == 1),
                 (f"--actor {B}", f"--actor {B}" in silent.err),
                 ("начало отказа", silent.err.startswith("⛔ карточка НЕ заведена: ")),
                 ("счёт на роли карточки", refusals(db) == [(C, "backlog:add", "foreign-chat")])], named, silent)


def case_21(run):
    _where, db = run.base("chat-in-env")
    seat_chat(db, B, CHAT[B])
    ok, r = written(run, note(db, "записка"), **{CHAT_ENV: CHAT[B]})
    return told([("код 0, отказов нет", ok), ("записка в базе", notes(db) == 1)], r)


def case_22(run):
    where, source = run.base("mcp")
    # Своих MEZO_* служба MCP программе не отдаёт: контур та находит вверх от своего места — нужна раскладка контура
    contour = where / "contour" / ".mezosync"
    kit.copy_scripts(contour / "scripts", {})
    mezo_stand.point_client_to(contour / "scripts", run.exe)
    db = contour / "mezosync.db"
    shutil.copyfile(source, db)
    seat_chat(db, B, CHAT[B])
    first = "память ALPHA: первая запись"
    ask(run, where, "memory-write", memory(db, first))
    version = kit.read_rows(db, "SELECT MAX(id) FROM phoenix_history WHERE role = ?", A)[0][0]
    contours = where / "contours.json"
    contours.write_text(json.dumps({
        "manifest": "gordi-contours/1", "python": sys.executable, "limits": {"timeout_seconds": 60, "max_output_chars": 60000},
        "contours": [{"id": "stand", "title": "проба", "storage": str(db),
                      "tools": {"runtime": str(contour / "scripts"), "vnext": str(kit.HERE)}}]}, ensure_ascii=False),
        encoding="utf-8")
    calls = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "bite", "version": "1"}}},
             {"jsonrpc": "2.0", "method": "notifications/initialized"},
             {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "memory_write", "arguments": {
                 "contour": "stand", "action": "save", "role": A, "section": "state", "body": first + "\nвторая строка",
                 "expect_version": version}}}]
    contract = kit.SERVICE_DIR.parent / "contract" / "gordi-contract.json"
    p = subprocess.Popen([str(run.exe), "serve", "--contract", str(contract), "--contours", str(contours)],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         env=run.env(where, **{CHAT_ENV: CHAT[B]}), cwd=str(where), encoding="utf-8", errors="replace")
    try:
        answers = []
        for call in calls:
            p.stdin.write(json.dumps(call, ensure_ascii=False) + "\n")
            p.stdin.flush()
            if "id" in call:
                answers.append(json.loads(p.stdout.readline() or "{}"))
    finally:
        p.stdin.close()
        try:
            p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            p.kill()
        p.stdout.close()
    result = answers[-1].get("result") or {}
    said = str((result.get("structuredContent") or {}).get("error") or result or answers[-1])
    body = kit.read_rows(db, "SELECT body FROM phoenix WHERE role = ? AND section = 'state'", A)[0][0]
    ok = "вторая строка" in body and refusals(db) == []
    return ok, (f"память {'записана' if ok else 'НЕ записана'}, отказов {len(refusals(db))}"
                + ("" if ok else f" · {kit.plain(said)[:300]}"))


def case_23(run):
    where, db = run.base("memory-of-other-role")
    seat_chat(db, B, CHAT[B])
    silent = ask(run, where, "memory-write", memory(db, "текст", chat=CHAT[B]))
    named = ask(run, where, "memory-write", memory(db, "текст", actor=B, chat=CHAT[B]))
    return told([("рука не названа: код 1", silent.code == 1), (f"--actor {B}", f"--actor {B}" in silent.err),
                 ("названа: код 0", named.code == 0), ("счёт", refusals(db) == [(A, "memory:save", "foreign-chat")])],
                silent, named)


# ═══ ЧАСТЬ «ПАРОЛЬ» ═════════════════════════════════════════════════════════════════════════════════════════
def case_24(run):
    where, db = run.base("leaks")
    # Одной запиской: отказ называет каждую находку своей строкой — вид и номер строки текста
    lines, places = [], []
    for kind, text in LEAKS:
        places.append(f"· {kind} — текст, строка {len(lines) + 1}\n")
        lines += text.split("\n")
    r = ask(run, where, "feed-write", note(db, "\n".join(lines)))
    missed = [place.strip() for place in places if place not in r.err]
    return told([("код 1", r.code == 1), (f"названы все {len(LEAKS)}, пропущены: {', '.join(missed) or 'никто'}", not missed),
                 ("записок нет", notes(db) == 0)], r)


def case_25(run):
    _where, db = run.base("placeholders")
    ok, r = written(run, note(db, "\n".join(HARMLESS)))
    return told([(f"записано всё: {len(HARMLESS)} строк", ok)], r)


def case_26(run):
    where, db = run.base("card-fields")
    kit.new_card(db)
    file = where / "критерий.txt"
    file.write_text(f"первая строка\n{WITH_SECRET}\n", encoding="utf-8")
    calls = [
        (("название, строка 1", "тело, строка 1", "критерий, строка 1"),
         card(db, "add", title=WITH_SECRET, body=WITH_SECRET, done_when=WITH_SECRET)),
        (("критерий, строка 2",), card(db, "add", done_when_file=str(file))),
        (("пояснение, строка 1",), card(db, "status", id=1, actor=A, new_status="dropped", note=WITH_SECRET)),
        (("причина вне набора, строка 1",), card(db, "claim", id=1, actor=A, note="", minutes=60, off_pool=WITH_SECRET)),
    ]
    before = kit.fingerprint(db)
    missed = []
    for places, request in calls:
        r = ask(run, where, "backlog-write", request)
        missed += [f"{place} (код {r.code})" for place in places if r.code != 1 or place not in r.err]
    return told([(f"названо каждое место, пропущены: {', '.join(missed) or 'никакие'}", not missed),
                 ("карточки прежние", kit.fingerprint(db) == before), ("посчитаны", len(refusals(db)) == len(calls))])


def case_27(run):
    where, db = run.base("memory-fields")
    body = ask(run, where, "memory-write", memory(db, f"первая\n{WITH_SECRET}"))
    field = ask(run, where, "memory-write", {
        "cmd": "record-fields", "db": str(db), "dry_run": False, "role": A, "actor": A, "id": 1, "source": WITH_SECRET,
        "expiry_cond": None, "subject": None})
    return told([("текст раздела: код 1", body.code == 1 and "текст раздела, строка 2" in body.err),
                 ("источник: код 1", field.code == 1 and "источник, строка 1" in field.err),
                 ("счёт", refusals(db) == [(A, "memory:save", "secret"), (A, "memory:record-fields", "secret")])],
                body, field)


def case_28(run):
    where, db = run.base("value-kept-out")
    r = ask(run, where, "feed-write", note(db, f"раз\nдва\n{WITH_SECRET}"))
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        stored = any(SECRET in line for line in con.iterdump())
    finally:
        con.close()
    return told([("код 1", r.code == 1), ("в выводе значения нет", SECRET not in r.out + r.err),
                 ("в базе значения нет", not stored), ("назван номер строки", "строка 3" in r.err)], r)


def case_29(run):
    where, db = run.base("old-secret")
    old = f"раздел\n{WITH_SECRET}"
    kit.write_rows(db, "INSERT INTO phoenix (role, section, body) VALUES (?, 'state', ?)", A, old)
    r = ask(run, where, "memory-write", memory(db, "раздел", before=old, lost={"topic": "⟨без адреса⟩ проба",
                                                                               "body": WITH_SECRET}))
    body = kit.read_rows(db, "SELECT body FROM phoenix WHERE role = ? AND section = 'state'", A)[0][0]
    return told([("код 0", r.code == 0), ("раздел без пароля", body == "раздел")], r)


def case_30(run):
    where, db = run.base("card-file")
    file = where / "тело.txt"
    file.write_bytes("первая\r\nвторая".encode("utf-8"))
    good = ask(run, where, "backlog-write", card(db, "add", body_file=str(file)))
    stored = kit.read_rows(db, "SELECT body_md FROM backlog")
    absent = ask(run, where, "backlog-write", card(db, "add", body_file=str(where / "нет.txt")))
    return told([("код 0", good.code == 0), ("текст файла в карточке", stored == [("первая\nвторая",)]),
                 ("файла нет: код 70", absent.code == 70)], good, absent)


# ═══ ЧАСТЬ «ПРОСЬБА БЕЗ КАРТОЧКИ» ═══════════════════════════════════════════════════════════════════════════
HINT = "💡 похоже на просьбу о работе"
REQUEST = "Состояние службы.\nПрошу перемерить время ответа."


def hint_for(run, tag: str, *texts: str, **values) -> tuple[list, list]:
    """Записки с текстами texts → (вызовы, есть ли у каждой подсказка); каждая обязана быть записана."""
    where, db = run.base(tag)
    results = [ask(run, where, "feed-write", note(db, text, **{"to": [B], **values})) for text in texts]
    if notes(db) != (0 if values.get("dry") else len(texts)) or any(r.code for r in results):
        raise AssertionError(f"записки не записаны: {[r.code for r in results]}{kit.tail(results[0])}")
    return results, [HINT in r.err for r in results]


def silent(run, tag: str, *texts: str, **values) -> tuple:
    results, hints = hint_for(run, tag, *texts, **values)
    return told([(f"тихо: {len(texts)} из {len(texts)}", not any(hints))], *results)


def case_31(run):
    (r,), (hint,) = hint_for(run, "request", REQUEST)
    lines = r.out.splitlines()
    return told([("подсказка", hint), ("команда", f"backlog.py add --role {B} --actor {A} --title" in r.err),
                 ("номер записки", "--body \"записка #1\"" in r.err),
                 ("ответ — одна строка JSON", len(lines) == 1 and json.loads(lines[0])["id"] == 1)], r)


def case_32(run):
    where, db = run.base("task")
    kit.new_card(db)
    r = ask(run, where, "feed-write", note(db, REQUEST, to=[B], task=1))
    return told([("код 0", r.code == 0), ("тихо", HINT not in r.err)], r)


def case_33(run):
    return silent(run, "number", REQUEST + " Это карточка #12.", REQUEST + " Разбор — issue 34.", REQUEST + " Правка — PR #56.")


def case_34(run):
    return silent(run, "denial", "Я не прошу ничего менять.", "Ничего не  прошу, для сведения.")


def case_35(run):
    return silent(run, "quote", "Владелец сказал: «прошу перемерить всё».", "Заголовок был `прошу проверить`.",
                  "Лог:\n```\nпрошу\n```\nвсё.")


def case_36(run):
    texts = (REQUEST,)
    results, hints = [], []
    for tag, to in (("nobody", []), ("owner", ["ВЛАДЕЛЕЦ"]), ("self", [A])):
        r, h = hint_for(run, tag, *texts, to=to)
        results += r
        hints += h
    return told([("тихо в трёх видах", not any(hints))], *results)


def case_37(run):
    first, (one,) = hint_for(run, "order-first", "Почини сборку службы, она стоит.")
    second, (two,) = hint_for(run, "order-second", "Сделано вчера.\nСовет был такой: почини сборку.")
    dry, (three,) = hint_for(run, "order-dry", REQUEST, dry=True)
    return told([("первая строка — подсказка", one), ("вторая — тихо", not two), ("вхолостую — тихо", not three)],
                *first, *second, *dry)


# ═══ ЧАСТЬ «ГОТОВЫЙ СИГНАЛ» ═════════════════════════════════════════════════════════════════════════════════
CALL = "mcp__ccd_session_mgmt__send_message("


def seat_sessions(db: Path) -> None:
    for role in ROLES:
        seat_chat(db, role, session=f"local_{role.lower()}")


def expected_call(role: str, number: int) -> str:
    text = templates.TEMPLATES["записка"]["text"].format(**{"from": A, "role": role, "last_note": number})
    return f"{CALL}session_id=\"local_{role.lower()}\", message=\"{text}\")"


def case_38(run):
    where, db = run.base("signal")
    seat_sessions(db)
    r = ask(run, where, "feed-write", note(db, "для сведения", to=[B]))
    return told([("код 0", r.code == 0), ("вызов слово в слово", expected_call(B, 1) in r.err),
                 ("он один", r.err.count(CALL) == 1)], r)


def case_39(run):
    results = []
    for tag, statements in (("no-number", []), ("no-registry", ["DROP TABLE role_sessions"]),
                            ("no-session-column", ["ALTER TABLE role_sessions DROP COLUMN session_id"])):
        where, db = run.base(tag)
        seat_chat(db, B)
        for statement in statements:
            kit.write_rows(db, statement)
        results.append(ask(run, where, "feed-write", note(db, "для сведения", to=[B])))
    return told([("код 0", all(r.code == 0 for r in results)), ("тихо", not any(r.err.strip() for r in results))],
                *results)


def case_40(run):
    where, db = run.base("copy")
    seat_sessions(db)
    r = ask(run, where, "feed-write", note(db, "для сведения", to=[B], cc=[C]))
    return told([("код 0", r.code == 0), (f"вызов {B}", "local_beta" in r.err),
                 (f"{C} не позвана", "local_gamma" not in r.err)], r)


def case_41(run):
    where, db = run.base("many")
    seat_sessions(db)
    three = ask(run, where, "feed-write", note(db, "для сведения", to=[B, C, D]))
    four = ask(run, where, "feed-write", note(db, "для сведения", to=[B, C, D, E]))
    return told([("трое — три вызова", all(expected_call(role, 1) in three.err for role in (B, C, D))),
                 ("четверо — вызовов нет", CALL not in four.err),
                 ("команда одной строкой", f"signal-templates.py --role {A} --to <РОЛЬ> --note 2" in four.err)], three, four)


def case_42(run):
    where, db = run.base("client")
    seat_sessions(db)
    r = kit.run_py(run.scripts("real") / "write-message.py", ["--db", db, "--role", A, "--to", B, "--body", REQUEST],
                   env=run.env(where), cwd=where)
    said = r.out + r.err
    return told([("код 0", r.code == 0), ("записка в базе", notes(db) == 1), ("номер назван", "#1" in r.out),
                 ("сигнал адресату", "session_id=\"local_beta\"" in said), ("подсказка", HINT in said)], r)


# ═══ ЧАСТЬ «ПРОГРАММЫ» ══════════════════════════════════════════════════════════════════════════════════════
def program(run, where: Path, name: str, db: Path, *args, **env) -> kit.Ran:
    return kit.run_py(run.scripts("real") / name, ["--db", db, *args], env=run.env(where, **env), cwd=where)


# ключи write-message.py, код отказа и имя проверки в счёте; последний — повтор записки, записанной перед ним
OWN_REFUSALS = [(["--to", "НЕТТАКОЙ", "--body", "текст"], 5, "unknown-addressee"), (["--body", "```\nобрыв"], 2, "open-fence"),
                (["--priority", "critical", "--body", "текст"], 4, "no-basis"), (["--body", "записка пробы"], 3, "duplicate")]


def own_refusals(run, tag: str, *more) -> tuple:
    """Четыре отказа подряд: (база, прогоны, все ли коды те)."""
    where, db = run.base(tag)
    first = program(run, where, "write-message.py", db, "--role", A, "--body", "записка пробы")
    ran = [program(run, where, "write-message.py", db, "--role", "alpha", *args, *more) for args, _code, _check in OWN_REFUSALS]
    return db, [first, *ran], first.code == 0 and [r.code for r in ran] == [code for _args, code, _check in OWN_REFUSALS]


def case_43(run):
    db, ran, codes = own_refusals(run, "own-refusals")
    return told([("коды", codes), ("записка одна", notes(db) == 1),
                 ("счёт", refusals(db) == [(A, "feed:note", check) for _args, _code, check in OWN_REFUSALS])], *ran)


def case_44(run):
    db, ran, codes = own_refusals(run, "own-refusals-dry", "--dry-run")
    return told([("коды", codes), ("счёт пуст", refusals(db) == [])], *ran)


def case_45(run):
    where, db = run.base("own-refusals-memory")
    save = [A, "--section", "state"]
    first = program(run, where, "save-phoenix.py", db, "--role", *save, "--body", "строка раздела пробы\n" * 40)
    ran = [program(run, where, "save-phoenix.py", db, "--role", *save, *more) for more in (
        ["--body", "  "], ["--body", "строка раздела пробы", "--expect-version", "77"], ["--body", "коротко"])]
    return told([("первое сохранение", first.code == 0), ("коды", [r.code for r in ran] == [1, 1, 1]),
                 ("счёт", refusals(db) == [(A, "memory:save", check) for check in ("empty-body", "stale-version", "shrink")])],
                first, *ran)


def foreign_program(run, tag: str, name: str, target: str, args) -> tuple:
    """Программа из чата роли B: от имени A — отказ и одна строка счёта, от имени B — запись."""
    where, db = run.base(tag)
    seat_chat(db, B, CHAT[B])
    env = {CHAT_ENV: CHAT[B]}
    alien = program(run, where, name, db, *args(A), **env)
    counted = refusals(db)
    mine = program(run, where, name, db, *args(B), **env)
    return told([("чужая: код 1", alien.code == 1), ("названа роль чата", f"записан за ролью {B}" in alien.err),
                 ("посчитано один раз", counted == [(A, target, "foreign-chat")]),
                 ("своя: код 0", mine.code == 0), ("счёт прежний", refusals(db) == counted)], alien, mine)


def case_46(run):
    return foreign_program(run, "chat-note", "write-message.py", "feed:note", lambda role: ["--role", role, "--body", "записка пробы"])


def case_47(run):
    return foreign_program(run, "chat-card", "backlog.py", "backlog:add", lambda role: [
        "add", "--role", role, "--actor", role, "--title", "карточка пробы", "--body", "тело", "--done-when", "критерий"])


def case_48(run):
    return foreign_program(run, "chat-broadcast", "broadcast.py", "feed:broadcast", lambda role: ["--role", role, "--body", "объявление"])


def case_49(run):
    where, db = run.base("summary")
    empty = program(run, where, "write-refusals.py", db, "--line")
    for hand, target, check, ago in ((A, "feed:note", "foreign-chat,secret", 0), (B, "backlog:claim", "other", 3),
                                     (A, "feed:note", "duplicate", 10), (C, "feed:note", "foreign-chat:сбой", 1)):
        kit.write_rows(db, "INSERT INTO audit_log (timestamp, actor_role, action, target, diff_md) "
                           "VALUES (datetime('now', ?), ?, 'write_refused', ?, ?)", f"-{ago} days", hand, target, check)
    line = program(run, where, "write-refusals.py", db, "--line")
    full = program(run, where, "write-refusals.py", db)
    said = line.out.splitlines()
    return told([("пусто: код 0 и «нет»", empty.code == 0 and empty.out.strip() == "✅ отказов записи за 7 сут нет"),
                 ("коды 0", line.code == full.code == 0), ("строк две", len(said) == 2),
                 ("сбой отдельно", said[:1] == ["⚠️ проверка записи не выполнялась, и записи прошли без неё: чужая роль 1 — за 7 сут"]),
                 ("число за срок", said[1:] and said[1].startswith("ℹ️ отказов записи за 7 сут: 2 — ")),
                 ("обе проверки", said[1:] and "чужая роль 1" in said[1] and "пароль или ключ в тексте 1" in said[1]),
                 ("чья рука", f"чья рука: {B} 1 · {A} 1" in full.out),
                 ("что писали", "лента (note) 1" in full.out and "карточки (claim) 1" in full.out)], empty, line, full)


CASES = dict(zip(CASE_NAMES, [globals()[f"case_{n}"] for n in range(1, len(CASE_NAMES) + 1)]))


# ═══ ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════════════
def run_cases(run, cases) -> dict:
    results = {}
    for case in cases:
        try:
            results[case] = CASES[case](run)
        except Exception as e:  # noqa: BLE001 — сбой самого случая называется его провалом, а не трассой
            results[case] = False, f"сбой случая: {type(e).__name__}: {str(e)[:300]}"
    return results


def service_edits() -> list:
    """Правки копии исходников; образец каждой обязан встретиться в своём файле ровно один раз."""
    edits = [SWITCH_HELPER, *(b[:3] for b in SERVICE_BREAKS.values())]
    for file, anchor, _replacement in edits:
        n = (kit.SERVICE_DIR / file).read_bytes().decode("utf-8").replace("\r\n", "\n").count(anchor)
        if n != 1:
            raise kit.Refused(f"поломку вложить некуда: образец встретился в {file} {n} раз, а нужно ровно 1 — "
                              f"{anchor.strip()[:90]!r}")
    return edits


def broken_script(name: str) -> dict:
    """Копия программы с поломкой: {файл scripts: текст}. Образец обязан встретиться ровно один раз."""
    file, anchor, replacement, _expected = SCRIPT_BREAKS[name]
    text = (kit.SCRIPTS / file).read_bytes().decode("utf-8").replace("\r\n", "\n")
    if text.count(anchor) != 1:
        raise kit.Refused(f"поломку вложить некуда: образец встретился в {file} {text.count(anchor)} раз, а нужно ровно 1 — "
                          f"{anchor.strip()[:90]!r}")
    return {file: text.replace(anchor, replacement)}


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка проверок записи и счёта отказов")
    ap.add_argument("--break", dest="break_name", choices=BREAK_NAMES, help="только одна нарочная поломка (без ключа — все)")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else BREAK_NAMES
    print(f"⚖️ испытуется: проверки записи службы ({kit.SERVICE_DIR})")
    try:
        real_exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
    except mezo_wall.WallError as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: настоящей службы нет: {e}. Это не «провал» и не «принята».")
    try:
        edits = service_edits()
        scripts = {name: broken_script(name) for name in SCRIPT_BREAKS}
        stand = kit.Stand(mezo_stand.new("bite-write-checks-"), real_exe, "")
        stand.build_bases()
        mezo_stand.seed_roles(stand.full_db, ROLES)
        broken_exe, built = None, ""
        if any(name in SERVICE_BREAKS for name in names):
            broken_exe = mezo_stand.build_broken_service(kit.SCRIPTS / kit.CLIENT, edits, stand.root / "broken-service")
    except (kit.Refused, mezo_stand.BrokenServiceRefused) as e:
        if isinstance(e, kit.Refused):
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kit.plain(str(e))[:400]}. Это не «провал» и не «принята».")
        built = kit.plain(str(e))[:300]

    results = run_cases(kit.Run(stand, "clean", {}, real_exe), CASES)
    for case, (ok, detail) in results.items():
        print(f"{'✅' if ok else '🔴'} {case} {CASE_NAMES[case]}\n   {kit.plain(detail)}")
    failed = [case for case, (ok, _d) in results.items() if not ok]
    if built:
        print(f"\n⛔ нарочные поломки не проверены: копия службы не построена: {built}")
        return mezo_stand.finish(1 if failed else 2)

    control, off = {}, []
    if broken_exe is not None:
        control = run_cases(kit.Run(stand, "control", {}, broken_exe, exe_is_broken=True), CASES)
        off = [case for case, (ok, _d) in control.items() if not ok]
        print(f"\n   контроль: копия службы с поломками без переключателя — {'провалила ' + ' '.join(off) if off else 'как чистая'}")
    for case in off:
        print(f"   {case}: {kit.plain(control[case][1])}")
    failed += [f"контроль-{case}" for case in off]

    caught = 0
    for name in names:
        expected = BREAKS[name][3]
        part = next(cases for cases in PARTS if expected <= cases)
        run = (kit.Run(stand, f"break-{name}", scripts[name], real_exe) if name in scripts else
               kit.Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name))
        broken = run_cases(run, [case for case in CASES if case in part])
        fell = {case for case, (ok, _d) in broken.items() if not ok}
        caught += fell == expected
        print(f"{'✅' if fell == expected else '🔴'} нарочная поломка «{name}»: провалились {' '.join(sorted(fell)) or 'никто'} · "
              f"ждали ровно {' '.join(sorted(expected))}")
        for case in sorted(fell ^ expected):
            print(f"   {case}: {kit.plain(broken[case][1])}")

    good = not failed and caught == len(names)
    passed = sum(1 for ok, _d in results.values() if ok)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено {passed} из {len(CASES)} · "
          f"нарочных поломок провалили ровно свои случаи {caught} из {len(names)}"
          + (f" · не прошли: {' '.join(failed)}" if failed else ""))
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
