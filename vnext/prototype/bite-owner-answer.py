#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-owner-answer.py — приёмка: ответ владельца в окне вопроса сам ложится в базу контура.

    python vnext/prototype/bite-owner-answer.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-owner-answer.py --break <имя>    # все случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Обработчик scripts/hooks/owner_answer.py и команда window тела owner-word службы (OwnerWordWindow.cs) — вместе,
как в жизни: обработчик зовётся отдельным процессом с ключом -I, событиями Claude Code в их порядке. Записи разговоров,
вопросы и ответы — выдуманные, вид строк — как у Claude Code; база и копии scripts — устройством bite-card-close-answer.py.

Случаи — в CASE_NAMES, нарочные поломки — в SERVICE_BREAKS и CLIENT_BREAKS. Под поломкой повторяются её случай и один
контрольный (CONTROL): упади программа целиком — провалился бы и он.

ПОЛОМКИ СЛУЖБЫ — ОДНОЙ СБОРКОЙ: все вложены в одну копию исходников, каждую включает переменная среды (SWITCH_ENV), как у
bite-card-close-answer.py. На этой же копии идёт случай ON_COPY: срок на номер строки в жизни выходит на записи в гигабайты,
а здесь часы службы переведены вперёд (LATE_CLOCK). Копия не собралась (нет dotnet) — случай и поломки службы не проверены,
код 2; службы нет вовсе — отказ, код 2.

⚖️ ГРАНИЦЫ: входная программа hook (entry.py) и строки настроек — не здесь; когда Claude Code дописывает запись разговора,
приёмка берёт из проб, а не проверяет. Короткое имя каталога (⑰) бывает только в Windows: в Linux его поломки нет; том Windows,
который коротких имён не заводит, — часть ⑰ и эта поломка не проверены, код 2.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import shlex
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
import mezo_stand  # noqa: E402
import mezo_wall  # noqa: E402

kit = importlib.import_module("bite-card-close-answer")   # база, копии scripts и среда случая — одним устройством
OWNER, OTHER = kit.OWNER, kit.OTHER
CONTOUR = "контур пробы"                # с пробелом и не латиницей: путь проходит через JSON, службу и готовую команду
CHAT, NEIGHBOUR = "11111111-aaaa-4aaa-8aaa-111111111111", "22222222-bbbb-4bbb-8bbb-222222222222"
HANDLER = "hooks/owner_answer.py"
BODY = "OwnerWordWindow.cs"
ENTRANCE = "OwnerWordBody.cs"
RECORD = "OwnerWordWrite.cs"
RECORDERS = ("owner-word.py", "find-owner-word.py")
STAMP, HOUR = "2026-03-10T07:08:09.123Z", "2026-03-10 07:08:09 UTC"
SWITCH_ENV = "BITE_OWNER_ANSWER_BREAK"

# То, что делает entry.py: каталог scripts — первым в поиске модулей, зовётся только своё событие, оно — словарём, ответ — JSON
RUNNER = '''import importlib.util, json, pathlib, sys
scripts, contour, limit = sys.argv[1:]
sys.path.insert(0, scripts)
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("handler", pathlib.Path(scripts) / "hooks" / "owner_answer.py")
handler = importlib.util.module_from_spec(spec)
spec.loader.exec_module(handler)
handler.SERVICE_S = handler.ROLE_S = int(limit)
event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
tools = handler.EVENTS.get(event["hook_event_name"])
wanted = tools == "" or event.get("tool_name") in (tools or "").split("|")
print(json.dumps(handler.handle(event, pathlib.Path(contour)) if wanted else None))
'''

# ═══ НАРОЧНЫЕ ПОЛОМКИ ══════════════════════════════════════════════════════════════════════════════════════
# имя → (файл, образец, замена, случай, который она обязана провалить)
SWITCH_HELPER = (
    BODY, "    private static WindowArgs ParseWindow(JsonElement request)\n",
    "    /// <summary>Нарочная поломка приёмки bite-owner-answer.py: включена переменной среды, имена — через запятую.</summary>\n"
    "    private static bool BiteBroken(string name) =>\n"
    f"        (Environment.GetEnvironmentVariable(\"{SWITCH_ENV}\") ?? \"\").Split(',').Contains(name);\n"
    "\n"
    "    private static WindowArgs ParseWindow(JsonElement request)\n")
# Не поломка, а условие случая ON_COPY: для службы прошло на семь секунд больше, чем на деле
LATE_CLOCK = (BODY, "clock.Elapsed > LineNumberLimit",
              "clock.Elapsed + TimeSpan.FromSeconds(BiteBroken(\"late-clock\") ? 7 : 0) > LineNumberLimit")
SERVICE_BREAKS = {
    "hour-is-now": (
        BODY, "        return new WindowRecord(at, stamp[..19].Replace('T', ' ') + \" UTC\",\n",
        "        return new WindowRecord(at, BiteBroken(\"hour-is-now\") ? NowUtc() + \" UTC\" : stamp[..19].Replace('T', ' ') + \" UTC\",\n",
        "①"),
    "line-number-off": (
        BODY, "        file.Position = 0;\n", "        file.Position = BiteBroken(\"line-number-off\") ? at / 2 : 0;\n", "①"),
    "not-named-as-service": (
        ENTRANCE, " || window is not null) conn.RegisterWritesOnlyFunction();",
        " || (window is not null && !BiteBroken(\"not-named-as-service\"))) conn.RegisterWritesOnlyFunction();", "①"),
    "choices-lost": (
        BODY, "parts.AddRange(answer.Value.EnumerateArray().Select(choice => choice.GetString()));",
        "parts.AddRange(answer.Value.EnumerateArray().Take(BiteBroken(\"choices-lost\") ? 1 : 99).Select(choice => choice.GetString()));",
        "②"),
    "questions-not-joined": (
        BODY, "            if (same < 0) words.Add((text, [answer.Name]));\n",
        "            if (same < 0 || BiteBroken(\"questions-not-joined\")) words.Add((text, [answer.Name]));\n", "③"),
    "silence-as-answer": (
        BODY, "!Array.Exists(NoAnswerMarks, ", "!Array.Exists(BiteBroken(\"silence-as-answer\") ? [] : NoAnswerMarks, ", "④"),
    "note-lost-at-one-line": (
        BODY, "            parts.Add(TextMember(",
        "            if (answer.Value.ValueKind == JsonValueKind.Array || !BiteBroken(\"note-lost-at-one-line\"))\n"
        "                parts.Add(TextMember(", "②"),
    "earlier-answer-taken": (
        BODY, " || line.Span.IndexOf(id.AsSpan()) < 0) return null;",
        " || (line.Span.IndexOf(id.AsSpan()) < 0 && !BiteBroken(\"earlier-answer-taken\"))) return null;", "⑧"),
    "long-mark-not-known": (
        BODY, "    private const string InterruptMark = \"[Request interrupted by user\";\n",
        "    private static string InterruptMark =>\n"
        "        \"[Request interrupted by user\" + (BiteBroken(\"long-mark-not-known\") ? \"]\" : \"\");\n", "⑤"),
    "interruption-not-seen": (
        BODY, "text.StartsWith(InterruptMark, StringComparison.Ordinal);",
        "(text.StartsWith(InterruptMark, StringComparison.Ordinal) && !BiteBroken(\"interruption-not-seen\"));", "⑤"),
    "compaction-as-refusal": (
        BODY, "        return text.Length == 0 ? null : ",
        "        if (IsTrue(record, \"isCompactSummary\") && BiteBroken(\"compaction-as-refusal\")) return true;\n"
        "        return text.Length == 0 ? null : ", "⑥"),
    "helper-as-model": (
        BODY, " || IsTrue(record, \"isSidechain\")) return null;",
        " || (IsTrue(record, \"isSidechain\") && !BiteBroken(\"helper-as-model\"))) return null;", "⑦"),
    "source-not-checked": (
        BODY, "        var byProgram = found.Source is not null && ",
        "        var byProgram = found.Source is not null && !BiteBroken(\"source-not-checked\") && ", "⑪"),
    "old-answer-waits": (
        BODY, "            : interrupted is null && answer.Last ? ",
        "            : interrupted is null && answer.Last && !BiteBroken(\"old-answer-waits\") ? ", "⑬"),
    "one-failure-stops-all": (
        BODY, "            catch (Exception e)     // беда одного ответа не держит остальные\n",
        "            catch (Exception e) when (!BiteBroken(\"one-failure-stops-all\"))\n", "⑭"),
    "one-line-split": (
        BODY, "                parts.Add(answer.Value.GetString());\n",
        "                parts.AddRange(BiteBroken(\"one-line-split\") ? answer.Value.GetString()!.Split(\", \")"
        " : [answer.Value.GetString()!]);\n", "②"),
    "number-at-any-cost": (
        BODY, "LineNumberLimit = TimeSpan.FromSeconds(6);",
        "LineNumberLimit = TimeSpan.FromSeconds(BiteBroken(\"number-at-any-cost\") ? 600 : 6);", "⑮"),
    "no-number-no-word": (
        BODY, "LineNumberLimit) return null;",
        "LineNumberLimit) return BiteBroken(\"no-number-no-word\") ? throw new TimeoutException(\"номер строки не найден\") : (long?)null;",
        "⑮"),
    "number-not-added-later": (
        RECORD, "\"AND (coalesce(source_file,'')='' OR source_line IS NULL)\"",
        "(BiteBroken(\"number-not-added-later\") ? \"AND coalesce(source_file,'')=''\""
        " : \"AND (coalesce(source_file,'')='' OR source_line IS NULL)\")", "⑮"),
    "same-file-not-recognized": (
        RECORD, "!PyPath.Same(Stringify(row[\"source_file\"]), path))",
        "(BiteBroken(\"same-file-not-recognized\") || !PyPath.Same(Stringify(row[\"source_file\"]), path)))", "⑮"),
    "repeat-refused": (
        BODY, "(?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING\",\n",
        "(?,?,?,?,?,?,?,?,?)\" + (BiteBroken(\"repeat-refused\") ? \"\" : \" ON CONFLICT DO NOTHING\"),\n", "⑩"),
    "busy-as-lost": (BODY, "var passing = e is ", "var passing = !BiteBroken(\"busy-as-lost\") && e is ", "⑯"),
}
CLIENT_BREAKS = {
    "waiting-as-decided": (HANDLER, "        if reply[\"outcome\"] != \"waiting\":\n", "        if True:\n", "⑦"),
    "file-removed-without-service": (
        HANDLER, "    if code != 0:\n", "    if code != 0:\n        [p.unlink() for p in folder.glob(\"*.json\")]\n", "⑧"),
    "delay-said-at-the-end": (HANDLER, " = event[\"hook_event_name\"] == \"UserPromptSubmit\"\n", " = True\n", "⑧"),
    "late-service-not-caught": (HANDLER, "    except subprocess.TimeoutExpired:\n", "    except ZeroDivisionError:\n", "⑫"),
    "foreign-fresh-taken": (HANDLER, "        if last or answer[\"session\"] == session:\n", "        if True:\n", "⑬"),
    "closed-chat-ignored": (HANDLER, "        if last or answer[\"session\"] == session:\n",
                            "        if answer[\"session\"] == session:\n", "⑬"),
    "next-message-not-heard": (HANDLER, "\"Stop\": \"\", \"UserPromptSubmit\": \"\"}", "\"Stop\": \"\"}", "⑤"),
    "delay-not-told-at-all": (HANDLER, "\"Stop\": \"\", \"UserPromptSubmit\": \"\"}", "\"Stop\": \"\"}", "⑧"),
    "service-asked-for-nothing": (HANDLER, "    if not answers:\n        return None\n", "", "⑧"),
    "service-limit-over-entry": (HANDLER, "SERVICE_S = 12 ", "SERVICE_S = 120 ", "⑫"),
    "role-limit-other-number": (HANDLER, "ROLE_S = 8 ", "ROLE_S = 11 ", "⑫"),
    "role-waited-forever": (HANDLER, "asking.join(ROLE_S)", "asking.join()", "⑲"),
    "role-limit-over-entry": (HANDLER, "ROLE_S = 8 ", "ROLE_S = 80 ", "⑫"),
    "foreign-taken-in-a-minute": (HANDLER, "CLOSED_S = 3600 ", "CLOSED_S = 60 ", "⑬"),
    "foreign-waits-two-hours": (HANDLER, "CLOSED_S = 3600 ", "CLOSED_S = 7000 ", "⑬"),
    "link-left-in-the-address": (HANDLER, "given.parent.parent.resolve() / given.parent.name / given.name", "given", "⑰"),
    "record-itself-opened": (HANDLER, "given.parent.parent.resolve() / given.parent.name / given.name", "given.resolve()", "⑰"),
    "old-service-not-told": (HANDLER, "    if code != 0:\n", "    if code in (None, 69):\n", "⑫"),
    "update-command-not-named": (HANDLER, "        if \"«window» неизвестна\" in why:", "        if False:", "⑫"),
    "second-folder-forgotten": (HANDLER, "    if second and (second / name).is_file():\n", "    if False:\n", "⑤"),
    "question-hour-printed": (HANDLER, "{now + AHEAD:", "{now - 60 * AHEAD:", "⑱"),
    "same-answer-twice": (HANDLER, 'return list(dict.fromkeys(", ".join(words) for words in said if words))',
                          'return [", ".join(words) for words in said if words]', "⑱"),
    "line-break-in-the-line": (HANDLER, 'words = " ".join(words.split())', 'words = re.sub(" +", " ", words)', "⑱"),
    "sign-in-the-command": (HANDLER, "re.split(SHELL_SIGNS, words)", "[words]", "⑱"),
    "answer-in-the-event-not-read": (HANDLER, "if isinstance(given, dict) and given:", "if False:", "⑱"),
    "input-not-read": (HANDLER, "(event.get(\"tool_response\"), event.get(\"tool_input\"))", "(event.get(\"tool_response\"),)", "⑲"),
    "no-line-without-words": (HANDLER, "    if given == []:\n", "    if not given:\n", "⑲"),
    "silence-printed": (HANDLER, " and not w.startswith(SILENCE)", "", "⑲"),
    "long-answer-whole": (HANDLER, "        if len(words) > WORDS_LIMIT and", "        if False and", "⑲"),
    "second-folder-without-a-look": (HANDLER, "if second and (second / name).is_file():", "if second:", "⑳"),
    "widest-by-spaces": (HANDLER, "p.strip()) for words", "p) for words", "⑳"),
    "chat-number-whole": (HANDLER, "else session[:8]", "else session", "⑲"),
    "first-of-two-roles": (HANDLER, "found[0] if len(found) == 1 else", "found[0] if found else", "⑲"),
    "minute-without-reserve": (HANDLER, "AHEAD = dt.timedelta(seconds=2)", "AHEAD = dt.timedelta(0)", "⑳"),
    "empty-answers-taken": (HANDLER, "if isinstance(given, dict) and given:", "if isinstance(given, dict):", "⑳"),
    "answers-not-a-table": (HANDLER, "if isinstance(given, dict) and given:", "if given:", "⑳"),
    "spaces-make-another-answer": (HANDLER, "(str(x).strip() for x in reply", "(str(x) for x in reply", "⑳"),
    "none-printed": (HANDLER, " if x is not None)", ")", "⑳"),
    "empty-piece-printed": (HANDLER, "if w and not w.startswith", "if not w.startswith", "⑳"),
    "powershell-quote-left": (HANDLER, 'r\'["“”„$', 'r\'["$', "⑳"),
    "slash-left": (HANDLER, "%,/", "%,", "⑳"),
    "dash-taken-for-a-key": (HANDLER, '[\\s-]+", "", p.strip()', '\\s+", "", p.strip()', "⑳"),
    "unpaired-quote-left": (HANDLER, "        if unpaired(words):", "        if False:", "⑳"),
    "unpaired-close-passed": (HANDLER, "min(opened) < 0 or ", "", "⑳"),
    "unpaired-open-passed": (HANDLER, " or opened[-1] > 0", "", "⑳"),
    "paired-quotes-changed": (HANDLER, "        if unpaired(words):", "        if True:", "⑳"),
    "single-long-word-cut": (HANDLER, ' and len(re.findall(r"[^\\W_]", start)) > 3:', ":", "⑳"),
    "three-letters-are-enough": (HANDLER, "start)) > 3:", "start)) > 2:", "⑳"),
    "four-letters-not-enough": (HANDLER, "start)) > 3:", "start)) > 4:", "⑳"),
    "signs-taken-for-letters": (HANDLER, 're.findall(r"[^\\W_]", start)', "start", "⑳"),
    "spaces-in-the-length": (HANDLER, '        words = " ".join(words.split())\n', "", "⑳"),
    "day-of-the-reserve": (HANDLER, "--за {now:%Y-%m-%d}", "--за {at[:10]}", "⑳"),
    "border-length-cut": (HANDLER, "len(words) > WORDS_LIMIT and", "len(words) >= WORDS_LIMIT and", "⑳"),
    "word-cut-in-half": (HANDLER, "words = start + ", "words = words[:WORDS_LIMIT] + ", "⑳"),
    "long-piece-in-the-command": (HANDLER, ")[:60].strip()", ").strip()", "⑳"),
    "no-hint-for-the-word": (HANDLER, "{piece or \"<слова>\"}", "{piece}", "⑳"),
    "command-for-every-answer": (HANDLER, "    return lines\n", "    return lines + lines[-1:] * (len(given or []) > 1)\n", "⑱"),
    "where-to-put-it-lost": (HANDLER, "; её и ставь в записку, карточку или ключ программы:", ":", "⑱"),
    "hour-in-the-day": (HANDLER, "--за {now:%Y-%m-%d}", "--за {at}", "⑳"),
}
SHORT_NAME_BREAK = "short-name-in-the-address"
if os.name == "nt":                     # ссылку раскрывает, короткое имя оставляет: 0x400 — признак ссылки у каталога Windows
    CLIENT_BREAKS[SHORT_NAME_BREAK] = (
        HANDLER, "given.parent.parent.resolve()",
        "(given.parent.parent.resolve() if given.parent.parent.lstat().st_file_attributes & 0x400 else given.parent.parent)", "⑰")
BREAKS = {**SERVICE_BREAKS, **CLIENT_BREAKS}
CONTROL = "⑨"                           # простой ответ до конца: жива ли программа под поломкой
ON_COPY = "⑮"                           # идёт только на копии службы: условие LATE_CLOCK вложено в неё

CASE_NAMES = {
    "①": "один ответ: к концу хода он в базе; текст, час, чат, файл, номер строки и вопрос равны записи разговора, "
         "хотя запись больше куска чтения, а база отказывает всем, кроме службы; роли в минуту ответа сказано, что записывать не надо",
    "②": "несколько выборов и приписка владельца — одно слово: списком — каждый выбор на своей строке, одной строкой — дословно, "
         "как пришли; приписка в обоих видах — следующей строкой",
    "③": "одинаковые ответы на два вопроса — одно слово с обоими вопросами, другой ответ — своим словом",
    "④": "«не ответил» и «без предпочтения» не слова; рядом с ними настоящий ответ записан один",
    "⑤": "ход прерван сразу после ответа: в базе ничего, роли названы ответ, час и готовая команда; команда записывает; то же с длинной "
         "отметкой прерывания в контуре, где owner-word.py лежит только во втором каталоге установки, — команда ведёт туда",
    "⑥": "сразу после ответа разговор сжат — ответ записан",
    "⑦": "за ответом только вложение, результат другого инструмента, работа помощника и повреждённая строка: молчание, "
         "файл ждёт; написала модель — записан",
    "⑧": "службы нет: пока ответов нет или ответ дан до установки, её и не зовут; с ответом — в конце хода молчание, со следующим "
         "сообщением причина, файл цел; служба вернулась — записан он один, без прежнего",
    "⑨": "чат без роли — в базе первые восемь знаков его номера",
    "⑩": "тот же ответ пришёл второй раз — в базе одна строка",
    "⑪": "ответила программа: в базе ничего, роли назван источник",
    "⑫": "служба не ответила в срок или старше обработчика и команды window не знает: файл цел, причина названа, у прежней службы "
         "— с командой обновления; службу обновили — записан; сроки вложены — поиск номера строки, ответ службы, обработчик",
    "⑬": "чужой ответ: моложе часа не тронут; старше часа забран и записан ролью своего чата; разговор на нём оборвался или "
         "запись пропала — роли сказано спросить владельца, файл убран",
    "⑭": "негодная запись одного ответа не мешает записать другой, причина названа",
    "⑮": "номер строки за шесть секунд не найден: слово записано без него; owner-word.py source дописывает номер, файл тот же",
    "⑯": "база занята, а ответу больше часа: он не потерян — файл ждёт, причина названа; база освободилась — записан",
    "⑰": "каталог записей назван ссылкой или коротким именем Windows: адрес — настоящий, source с ним согласен и дописывает номер; "
         "конец хода с прежним именем второй строки не заводит; ссылка ниже каталога записей не раскрыта",
    "⑱": "сразу после ответа роли напечатаны готовые строки: чат, минута ответа и слова — по одной на разный ответ; готовая "
         "команда сверки находит ответ в записи чата",
    "⑲": "ответа в событии нет — готовая строка с одним часом; ответ только во входе инструмента — взят оттуда; длинный — "
         "куском; окно закрыто без ответа — строки нет; у чата без роли, с двумя ролями и без службы — первые знаки его номера",
    "⑳": "таблица границ: что считается ответом; минута на краю часа и суток; длина ровно в предел и на знак больше; кусок для команды; "
         "второй каталог назван, а программы в нём нет",
}


class Run(kit.Run):
    """Прогон общего набора; контур случая — каталог со своим .mezosync."""

    def env(self, where: Path, *also: str, **extra) -> dict:
        """also — что включить в копии службы сверх поломки этого прогона."""
        return kit.case_env(where, container=where / CONTOUR, **{SWITCH_ENV: ",".join(filter(None, (self.switch, *also)))}, **extra)

    def scripts(self, kind: str) -> Path:
        if kind == "off" and kind not in self._dirs:        # копия без адреса службы
            self._dirs[kind] = kit.copy_scripts(self.root / "scripts-off", self.broken)
        fresh = kind not in self._dirs
        folder = super().scripts(kind)
        if fresh:                       # в контуре программы второго каталога пакета лежат рядом
            for name in RECORDERS:
                shutil.copyfile(HERE / name, folder / name)
        return folder


class Scene:
    """Один контур и один разговор: события hook и строки записи — в том порядке, в каком их даёт Claude Code."""

    def __init__(self, run: Run, tag: str, role: str | None = OWNER, also: str = ""):
        self.run = run
        self.where, db = run.base(tag)
        self.contour = self.where / CONTOUR
        self.db = self.contour / ".mezosync" / "mezosync.db"
        self.db.parent.mkdir(parents=True)
        shutil.move(db, self.db)
        self.env = run.env(self.where, also)        # заводит и домашнюю папку случая
        self.talk = self.where / "home" / ".claude" / "projects" / "proba" / f"{CHAT}.jsonl"
        self.talk.parent.mkdir(parents=True)
        self.lines = 0
        self.tools = None                           # свои программы контура, если они не общие (split_tools)
        self.write(type="user", message={"role": "user", "content": "начнём"})
        if role:
            kit.write_rows(self.db, "INSERT INTO role_sessions (role, address, noted_by, transcript_id) VALUES (?, 'проба', ?, ?)",
                           role, role, CHAT)

    # ── запись разговора ──
    def write(self, **record) -> int:
        """Строка записи; возвращает её номер."""
        text = json.dumps({"timestamp": STAMP, "isSidechain": False, "sessionId": CHAT, **record}, ensure_ascii=False)
        return self.write_raw(text)

    def write_raw(self, text: str) -> int:
        with open(self.talk, "a", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
        self.lines += 1
        return self.lines

    def model(self, **more) -> int:
        return self.write(type="assistant", message={"role": "assistant", "content": [{"type": "text", "text": "работаю"}]}, **more)

    def user(self, text: str, **more) -> int:
        return self.write(type="user", message={"role": "user", "content": [{"type": "text", "text": text}]}, **more)

    def answer(self, answers: dict, *, id: str = "toolu_proba", source: str = "user_temporary", heard: bool = True, **more) -> int:
        """Владелец ответил: сперва hook, и только потом строка в записи. heard=False — hook тогда ещё не стоял."""
        result = {"questions": [{"question": q} for q in answers], "answers": answers, **more.pop("result", {})}
        told = more.pop("told", {"tool_response": result})      # что об ответе знает само событие hook
        self.asked = self.hook("PostToolUse", tool_name="AskUserQuestion", tool_use_id=id, **told) if heard else ""
        return self.write(**{"type": "user", "toolUseResult": result, "permissionDecision": {"decision": "accept", "source": source},
                             "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": id,
                                                                      "content": "Your questions have been answered"}]}, **more})

    # ── hook ──
    def hook(self, name: str, *, chat: str = CHAT, kind: str = "real", limit: str = "60", **more) -> str:
        """Событие отдельным процессом, как зовёт его Claude Code; возвращает слова, которые обработчик дал модели.
        limit — срок службы: свой, дольше настоящего, иначе загруженная машина проваливала бы случаи не о сроке."""
        event = {"hook_event_name": name, "session_id": chat, "transcript_path": str(self.talk), **more}
        r = subprocess.run([sys.executable, "-I", "-c", RUNNER, str(self.tools or self.run.scripts(kind)), str(self.contour), limit],
                           input=json.dumps(event).encode("ascii"), capture_output=True, cwd=str(self.where),
                           env=self.env, timeout=120)  # env: caller — среда случая
        if r.returncode:
            return f"ОБРАБОТЧИК УПАЛ: {r.stderr.decode('utf-8', 'replace').strip()[-300:]}"
        return (json.loads(r.stdout) or {}).get("context", "")

    def turn_end(self, **more) -> str:
        return self.hook("Stop", **more)

    def message(self, **more) -> str:
        return self.hook("UserPromptSubmit", **more)

    def split_tools(self) -> Path:
        """Дальше контур живёт с двумя каталогами установки, и owner-word.py есть только во втором; возвращает его."""
        mezo, second = self.db.parent, self.contour / "второй каталог"
        self.tools = kit.copy_scripts(mezo / "scripts", self.run.broken)
        (mezo / "local").mkdir()
        (mezo / "local" / "paths.json").write_text(json.dumps({"prototype_install_dir": second.name}), encoding="utf-8")
        second.mkdir()
        for name in (*RECORDERS, "mezo_paths.py", "mezo_wall.py"):
            shutil.copyfile(HERE / name, second / name)
        for folder in (self.tools, second):
            mezo_wall.write_origin(folder, self.run.exe)
        return second

    # ── что вышло ──
    def words(self) -> list:
        return kit.read_rows(self.db, "SELECT text_verbatim, said_at, chat, heard_by, source_file, source_line, note, verified_by "
                                      "FROM owner_words ORDER BY id")

    def texts(self) -> list:
        return [row[0] for row in self.words()]

    def files(self) -> list:
        return sorted(p.name for p in (self.contour / ".mezosync" / ".hook-state" / "answers").iterdir())

    def grow_old(self, seconds: int = 7200) -> None:
        for path in (self.contour / ".mezosync" / ".hook-state" / "answers").iterdir():
            os.utime(path, (time.time() - seconds,) * 2)


def told(*checks) -> tuple:
    """Проверки случая (имя, сошлось) → (прошёл ли, что не сошлось)."""
    fell = [name for name, ok in checks if not ok]
    return not fell, "не сошлось: " + "; ".join(fell) if fell else f"сошлось проверок: {len(checks)}"


# ═══ СЛУЧАИ ═════════════════════════════════════════════════════════════════════════════════════════════════
def case_one(run) -> tuple:
    s = Scene(run, "one")
    mezo_stand.arm_wall_guard(s.db)     # как в настоящем контуре: база отказывает всем, кроме службы
    for n in range(3):                  # чтение с запомненного места начнётся посреди строки
        s.write(type="attachment", note=f"берёза {n} " * 60000)
    text = 'Вариант «б» — "строго" \\ 100% 𝄞'
    s.write(type="attachment", note="ёлка " * 400000)      # строка длиннее куска чтения
    line = s.answer({"Как поступаем?": text})
    s.model()
    end = s.turn_end()
    rows = s.words()
    row = rows[0] if rows else [None] * 8
    return told(("роли сказано: owner-word.py add не нужен", "owner-word.py add для него не нужен" in s.asked),
                (f"слово одно (их {len(rows)})", len(rows) == 1), ("текст", row[0] == text), (f"час {row[1]}", row[1] == HOUR),
                ("чат и кто услышал — роль чата", row[2:4] == (OWNER, OWNER)), ("файл записи", row[4] == s.talk.as_posix()),
                (f"номер строки {row[5]}, а не {line}", row[5] == line), ("вопрос", row[6] == "Вопрос окна: Как поступаем?"),
                ("чем сверено", row[7] == "запись разговора, окно вопроса toolu_proba"),
                ("файл ответа убран", not s.files()), ("в конце хода молчание", not end))


def case_choices(run) -> tuple:
    s = Scene(run, "choices")
    s.answer({"Что берём?": ["первое", "третье"], "Что ещё?": "второе, четвёртое"},
             result={"annotations": {"Что берём?": {"preview": "вид", "notes": "но не сразу"}, "Что ещё?": {"notes": "если успеем"}}})
    s.model()
    s.turn_end()
    return told((f"слова: {s.texts()}", s.texts() == ["первое\nтретье\nно не сразу", "второе, четвёртое\nесли успеем"]))


def case_same_answers(run) -> tuple:
    s = Scene(run, "same")
    s.answer({"Первый?": "да", "Второй?": "нет", "Третий?": "да"})
    s.model()
    s.turn_end()
    got = [(row[0], row[6]) for row in s.words()]
    return told((f"слова и вопросы: {got}", got == [("да", "Вопрос окна: Первый? / Третий?"), ("нет", "Вопрос окна: Второй?")]))


def case_no_answer(run) -> tuple:
    silent = {"Первый?": "[User did not answer this question; go on]", "Второй?": "[No preference]", "Третий?": "  "}
    s = Scene(run, "no-answer")
    s.answer(silent)
    s.model()
    end = s.turn_end()
    none = s.texts()
    s.answer({**silent, "Четвёртый?": "вот так"}, id="toolu_second")
    s.model()
    s.turn_end()
    return told((f"без ответа — слов нет: {none}", not none), ("и молчание", not end), ("файлы убраны", not s.files()),
                (f"из четырёх вопросов слово одно: {s.texts()}", s.texts() == ["вот так"]))


def ready_command(said: str, key: str) -> list | None:
    """Готовая команда с этим ключом из слов для роли, разобранная, как разберёт её оболочка."""
    return next((shlex.split(line[line.index("python "):]) for line in said.splitlines() if key in line), None)


def case_interrupted(run) -> tuple:
    s = Scene(run, "interrupted")
    s.answer({"Берём?": "берём оба", "Как?": 'через "строгий" вид'})
    s.write(type="attachment", note="вложение")
    s.user("[Request interrupted by user]")
    said = s.message()
    untouched = s.texts()
    command = ready_command(said, "--text ")
    checks = [("в базе ничего", not untouched), ("файл убран", not s.files()), ("назван ответ", "«берём оба»" in said),
              ("назван час", HOUR in said), ("сказано спросить владельца", "спроси" in said), ("команда есть", command is not None),
              ("ответ с кавычками — файлом", "--text-file" in said)]
    if command:
        r = kit.run_py(Path(command[1]), command[2:], env=run.env(s.where), cwd=s.where)
        checks.append((f"команда записала слово (код {r.code}{kit.tail(r)})", r.code == 0 and s.texts() == ["берём оба"]))

    second = s.split_tools()
    s.answer({"Точно?": "только третий"}, id="toolu_long")
    s.user("[Request interrupted by user for tool use]")
    command = ready_command(s.message(), "--text ")
    checks += [(f"длинная отметка — тоже прерывание: {s.texts()}", "только третий" not in s.texts()),
               ("и при ней команда есть", command is not None)]
    if command:
        r = kit.run_py(Path(command[1]), command[2:], env=run.env(s.where), cwd=s.where)
        checks += [(f"команда ведёт во второй каталог: {command[1]}", Path(command[1]) == second / "owner-word.py"),
                   (f"и записала слово (код {r.code}{kit.tail(r)})", r.code == 0 and s.texts()[-1:] == ["только третий"])]
    return told(*checks)


def case_compacted(run) -> tuple:
    s = Scene(run, "compacted")
    s.answer({"Берём?": "берём"})
    s.write(type="system", subtype="compact_boundary", content="Conversation compacted")
    s.user("This session is being continued from a previous conversation", isCompactSummary=True)
    said = s.message()
    return told((f"слово: {s.texts()}", s.texts() == ["берём"]), (f"молчание: {said[:80]}", not said))


def case_nothing_after(run) -> tuple:
    s = Scene(run, "nothing-after")
    s.answer({"Берём?": "берём"})
    s.write(type="attachment", note="вложение")
    s.write(type="user", message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_x", "content": "вывод"}]})
    s.model(isSidechain=True)
    s.user("подсказка программы", isMeta=True)
    s.write_raw('{"type": "assistant", "обры')
    said = s.turn_end() + s.message()
    early, files = s.texts(), s.files()
    s.model()
    s.turn_end()
    return told((f"рано не записан: {early}", not early), (f"молчание: {said[:80]}", not said), ("файл ждёт", len(files) == 1),
                (f"потом записан: {s.texts()}", s.texts() == ["берём"]), ("файл убран", not s.files()))


def case_service_off(run) -> tuple:
    s = Scene(run, "service-off")
    s.answer({"До установки?": "давно"}, id="toolu_before", heard=False)
    s.model()
    idle = s.message(kind="off") + s.turn_end(kind="off")
    s.answer({"Берём?": "берём"})
    s.model()
    end = s.turn_end(kind="off")
    said = s.message(kind="off")
    files = s.files()
    s.turn_end()
    return told((f"до ответа молчание: {idle[:80]}", not idle), (f"в конце хода молчание: {end[:80]}", not end),
                ("файл цел", len(files) == 1),
                (f"со следующим сообщением причина: {said[:200]}", "пока не записаны" in said and "служб" in said),
                (f"служба вернулась — записан он один: {s.texts()}", s.texts() == ["берём"]))


def case_no_role(run) -> tuple:
    s = Scene(run, "no-role", role=None)
    s.answer({"Берём?": "берём"})
    s.model()
    s.turn_end()
    got = [(row[0], *row[2:4]) for row in s.words()]
    return told((f"слово, чат, кто услышал: {got}", got == [("берём", CHAT[:8], CHAT[:8])]), ("файл убран", not s.files()))


def case_twice(run) -> tuple:
    s = Scene(run, "twice")
    s.answer({"Берём?": "берём"})
    path = s.contour / ".mezosync" / ".hook-state" / "answers" / s.files()[0]
    kept = path.read_bytes()
    s.model()
    s.turn_end()
    path.write_bytes(kept)              # прошлый вызов записал слово, но был снят по сроку раньше, чем убрал файл
    said = s.turn_end()
    return told((f"строка одна: {s.texts()}", s.texts() == ["берём"]), ("файл убран", not s.files()), ("молчание", not said))


def case_program(run) -> tuple:
    s = Scene(run, "program")
    s.answer({"Берём?": "берём"}, source="hook")
    s.model()
    said = s.turn_end()
    return told((f"в базе ничего: {s.texts()}", not s.texts()), ("готовая строка напечатана: кто ответил, ещё не известно", len(ready_lines(s.asked)) == 1),
                (f"источник назван: {said[:200]}", "«hook»" in said),
                ("файл убран", not s.files()))


def case_late_service(run) -> tuple:
    s = Scene(run, "late")
    s.answer({"Берём?": "берём"})
    s.model()
    (s.where / "body").write_text("import time\ntime.sleep(60)\n", encoding="utf-8")       # подставная служба молчит
    said = s.message(kind="fake", limit="1")
    (s.where / "body").write_text("import sys\nsys.stderr.buffer.write('тело owner-word: команда «window» неизвестна\\n'.encode())\n"
                                  "sys.exit(64)\n", encoding="utf-8")        # так отвечает служба, у которой команды window ещё нет
    old = s.message(kind="fake")
    files = s.files()
    s.turn_end()
    scripts = run.scripts("fake")
    limits = [int(re.search(pattern, source_of(folder, file))[1]) for folder, file, pattern in (
        (kit.SERVICE_DIR, BODY, r"LineNumberLimit = TimeSpan\.FromSeconds\((\d+)\)"),
        (scripts, HANDLER, r"(?m)^ROLE_S = (\d+)"), (scripts, HANDLER, r"(?m)^SERVICE_S = (\d+)"), (scripts, "hooks/entry.py", r"(?m)^DEADLINE_S = (\d+)"))]
    return told((f"причина названа: {said[:200]}", "служба не ответила за 1 с" in said), ("файл цел", len(files) == 1),
                (f"прежняя служба — причина названа: {old[:200]}", "пока не записаны" in old and "команда «window» неизвестна" in old),
                (f"и команда обновления: {old[-160:]}", "Обновите контур: update-tools.py --apply" in old),
                (f"службу обновили — записан: {s.texts()}", s.texts() == ["берём"]),
                (f"сроки в секундах, каждый меньше следующего: {limits}", limits[0] < limits[1] < limits[2] < limits[3]),
                (f"роль чата обработчик ждёт 8 секунд, как сказано в UPGRADE: {limits[1]}", limits[1] == 8))


def case_foreign(run) -> tuple:
    s = Scene(run, "foreign")
    s.answer({"Берём?": "берём"})
    s.model()
    s.grow_old(3000)
    s.message(chat=NEIGHBOUR)
    fresh = s.texts(), len(s.files())
    s.grow_old(3700)
    s.turn_end(chat=NEIGHBOUR)
    taken = [(row[0], row[2]) for row in s.words()]
    s.answer({"Точно?": "точно"}, id="toolu_cut")
    s.grow_old()
    cut = s.message(chat=NEIGHBOUR)
    s.answer({"Ещё?": "ещё"}, id="toolu_gone")
    s.grow_old()
    s.talk.rename(s.talk.with_suffix(".gone"))
    gone = s.message(chat=NEIGHBOUR)
    return told((f"в пятьдесят минут не тронут: {fresh}", fresh == ([], 1)),
                (f"старый забран ролью своего чата: {taken}", taken == [("берём", OWNER)]),
                (f"разговор оборвался — спросить: {cut[:160]}", "«точно»" in cut and "спроси" in cut),
                (f"запись пропала — спросить: {gone[:160]}", "НЕ записан" in gone and "Спроси" in gone),
                (f"лишнего не записано: {s.texts()}", s.texts() == ["берём"]), (f"файлы убраны: {s.files()}", not s.files()))


def case_one_bad(run) -> tuple:
    s = Scene(run, "one-bad")
    s.answer({"Первый?": "без часа"}, id="toolu_1", timestamp=None)
    s.answer({"Второй?": "берём"}, id="toolu_2")
    s.model()
    said = s.message()
    return told((f"годный записан: {s.texts()}", s.texts() == ["берём"]), (f"причина названа: {said[:200]}", "нет часа" in said),
                (f"негодный ждёт: {s.files()}", s.files() == ["toolu_1.json"]))


def case_no_line_number(run) -> tuple:
    s = Scene(run, "no-line-number", also="late-clock")
    line = s.answer({"Что берём?": "берём оба"})
    s.model()
    s.turn_end()
    before, files = [(row[0], *row[4:6]) for row in s.words()], s.files()
    r = kit.run_py(run.scripts("real") / "owner-word.py", ["--db", s.db, "source", "--apply"], env=s.env, cwd=s.where)
    after = [(row[0], *row[4:6]) for row in s.words()]
    return told((f"слово записано без номера: {before}", before == [("берём оба", s.talk.as_posix(), None)]),
                ("файл ответа убран", not files),
                (f"source дописал номер {line} (код {r.code}{kit.tail(r)}): {after}",
                 r.code == 0 and len(after) == 1 and Path(after[0][1]) == s.talk and after[0][2] == line))


def case_base_is_busy(run) -> tuple:
    s = Scene(run, "busy")
    s.answer({"Берём?": "берём"})
    s.model()
    s.grow_old()
    busy = sqlite3.connect(s.db, isolation_level=None)
    try:
        busy.execute("BEGIN IMMEDIATE")         # читать базу можно, писать нельзя
        said = s.message()
    finally:
        busy.close()
    waits = s.texts(), len(s.files())
    s.turn_end()
    return told((f"причина названа: {said[:200]}", "пока не записан" in said and "locked" in said),
                (f"ответ ждёт: {waits}", waits == ([], 1)), (f"база освободилась — записан: {s.texts()}", s.texts() == ["берём"]),
                ("файл убран", not s.files()))


def link_folder(link: Path, target: Path) -> None:
    """Каталог target получает второе имя link. В Windows — точка соединения: ссылка требует особых прав."""
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def short_name(path: Path) -> str | None:
    """Тот же путь короткими именами Windows; None — не Windows или коротких имён в этом пути нет."""
    if os.name != "nt":
        return None
    import ctypes
    short = ctypes.create_unicode_buffer(1024)
    size = ctypes.windll.kernel32.GetShortPathNameW(str(path), short, len(short))
    return short.value if 0 < size < len(short) and short.value.lower() != str(path).lower() else None


def case_linked_records(run) -> tuple:
    s = Scene(run, "linked")
    records, real = s.talk.parent.parent, s.where / "записи"
    records.rename(real)
    link_folder(records, real)
    line = s.answer({"Что берём?": "берём оба"})
    path = s.contour / ".mezosync" / ".hook-state" / "answers" / s.files()[0]
    kept = json.loads(path.read_text(encoding="utf-8"))
    s.model()
    s.turn_end()
    address = [row[4:6] for row in s.words()]
    path.write_text(json.dumps({**kept, "transcript": s.talk.as_posix()}), encoding="utf-8")    # как запоминала прежняя версия
    s.turn_end()
    again, files = s.texts(), s.files()
    kit.write_rows(s.db, "UPDATE owner_words SET source_line = NULL")       # как если бы на номер не хватило времени
    r = kit.run_py(run.scripts("real") / "owner-word.py", ["--db", s.db, "source", "--apply"], env=s.env, cwd=s.where)
    after = [row[4:6] for row in s.words()]
    expected = [((real / s.talk.parent.name / s.talk.name).as_posix(), line)]

    below = Scene(run, "linked-below")
    project, moved = below.talk.parent, below.where / "проект"
    project.rename(moved)
    link_folder(project, moved)
    short = short_name(project.parent)
    below.talk = Path(short or project.parent) / project.name / below.talk.name
    below.answer({"Берём?": "берём"})
    below.model()
    below.turn_end()
    named = Path(below.words()[0][4]) if below.words() else Path()
    ok, detail = told((f"адрес настоящий: {address}", address == expected),
                      (f"повтор строки не прибавил: {again}", again == ["берём оба"]), ("файл ответа убран", not files),
                      (f"source дописал номер (код {r.code}{kit.tail(r)}): {after}", r.code == 0 and after == expected),
                      (f"ссылка ниже каталога записей осталась: {named}", named.parent.name == project.name),
                      (f"каталог записей в адресе настоящий: {named}", named.parent.parent == project.parent))
    return ok, detail + ("" if short else " · ⚪ НЕ ПРОВЕРЕНО: короткое имя каталога записей — здесь таких имён Windows нет")


def ready_lines(said: str) -> list:
    """Готовые строки о слове владельца: (чат, минута, слова)."""
    return re.findall(r"(?m)^чат (\S+) (\d{4}-\d\d-\d\d \d\d:\d\d) UTC, «(.*)»$", said)


def minutes_now(since: float) -> set:
    """Минуты, которые вправе назвать готовая строка: от начала случая до двух секунд после него."""
    return {time.strftime("%Y-%m-%d %H:%M", time.gmtime(t)) for t in (since, *range(int(since), int(time.time()) + 3))}


def case_ready_line(run) -> tuple:
    s, since = Scene(run, "ready"), time.time()
    s.write(type="assistant", message={"role": "assistant", "content": [{
        "type": "tool_use", "id": "toolu_proba", "name": "AskUserQuestion", "input": {"questions": [{"question": "Берём?"}]}}]})
    s.answer({"Берём?": "берём оба\nи сразу", "Как?": ["через «ёлочки»", "через $HOME"], "Ещё?": "берём оба\nи сразу"},
             timestamp=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()))
    lines, command = ready_lines(s.asked), ready_command(s.asked, "--слово ")
    checks = [(f"строка на каждый разный ответ, слова в одну строку: {lines}",
               [(chat, words) for chat, _at, words in lines] == [(OWNER, "берём оба и сразу"), (OWNER, "через «ёлочки», через $HOME")]),
              (f"минута ответа: {[at for _c, at, _w in lines]}", {at for _c, at, _w in lines} <= minutes_now(since)),
              ("сказано, что это час ответа, а не вопроса", "Час ответа владельца, а не вопроса, — в готовой строке; её и ставь в записку, карточку или ключ программы:" in s.asked),
              ("команда сверки одна на все ответы", s.asked.count("--слово ") == 1),
              ("и что записывать самой не нужно", "owner-word.py add для него не нужен" in s.asked), ("команда есть", command is not None)]
    if command:
        r = kit.run_py(Path(command[1]), command[2:], env=run.env(s.where), cwd=s.where)
        checks.append((f"команда нашла ответ (код {r.code}{kit.tail(r)})", Path(command[1]).name == "find-owner-word.py"
                       and r.code == 0 and "через «ёлочки»" in r.out))
    return told(*checks)


def case_ready_unknown(run) -> tuple:
    s, since = Scene(run, "ready-unknown", role=None), time.time()
    s.answer({"Берём?": "берём"}, told={})
    bare = ready_lines(s.asked)
    s.answer({"Берём?": "берём"}, told={"tool_input": {"questions": [], "answers": {"Берём?": "берём"}}, "tool_response": "строка"})
    from_input = ready_lines(s.asked)
    long = " ".join(["слово"] * 100)
    s.answer({"Берём?": long})
    cut = ready_lines(s.asked)
    s.answer({"Берём?": "[User did not answer this question; go on]", "Как?": "[No preference]", "Ещё?": "  "})
    silent = s.asked
    off = s.hook("PostToolUse", tool_name="AskUserQuestion", tool_use_id="toolu_off", kind="off", tool_response={"answers": {"Берём?": "берём"}})
    s.tools = kit.copy_scripts(s.where / "scripts-late", run.broken)       # чтение роли длится сорок секунд, а ждать его велено одну
    mezo_wall.write_origin(s.tools, run.exe)
    with open(s.tools / "read_mark.py", "a", encoding="utf-8") as f:
        f.write("\n\ndef owners_of_chat(_con, _chat):\n    import time\n    time.sleep(40)\n    return []\n")
    began = time.monotonic()
    late = s.hook("PostToolUse", tool_name="AskUserQuestion", tool_use_id="toolu_late", limit="1", tool_response={"answers": {"Берём?": "берём"}})
    waited, s.tools = time.monotonic() - began, None
    for role in (OWNER, OTHER):
        kit.write_rows(s.db, "INSERT INTO role_sessions (role, address, noted_by, transcript_id) VALUES (?, 'проба', ?, ?)", role, role, CHAT)
    s.answer({"Берём?": "берём"})
    two, chat = ready_lines(s.asked), CHAT[:8]
    return told((f"у чата две роли — назван номером: {two}", [(c, w) for c, _a, w in two] == [(chat, "берём")]),
                (f"ответа в событии нет — час и место для слов: {bare}", [(c, w) for c, _a, w in bare] == [(chat, "слова владельца дословно")]
                 and bare[0][1] in minutes_now(since)),
                (f"ответ только во входе инструмента: {from_input}", [(c, w) for c, _a, w in from_input] == [(chat, "берём")]),
                (f"длинный — куском с многоточием: {len(cut[0][2]) if cut else 0} знаков",
                 bool(cut) and cut[0][2].endswith(" …") and len(cut[0][2]) <= 302 and long.startswith(cut[0][2][:-2])),
                (f"окно закрыли без ответа — строки нет: {silent[:80]}", not ready_lines(silent) and "--слово" not in silent
                 and "запишет в базу контура программа" in silent),
                (f"роль не прочлась в срок — строка есть, ждали {waited:.0f} с: {late[:80]}",
                 [(c, w) for c, _a, w in ready_lines(late)] == [(chat, "берём")] and waited < 30),
                (f"службы нет — строка всё равно есть: {off[:80]}", [(c, w) for c, _a, w in ready_lines(off)] == [(chat, "берём")]))


PROBE = """import datetime, json, sys
sys.path[:0] = [sys.argv[1], sys.argv[1] + "/hooks"]
import owner_answer as h
heard, lines = json.loads(open(sys.argv[2], encoding="utf-8").read())
at = lambda text: datetime.datetime.fromisoformat(text + "+00:00")
h.mezo_wall.__file__ = sys.argv[3]          # отсюда обработчик ищет файл путей и свои программы
print(json.dumps([[h.answers_of(e) for e in heard], [h.ready_lines(g, "чат", "find.py", at(now)) for g, now in lines],
                  h.program("find-owner-word.py")]))
"""


def case_ready_table(run) -> tuple:
    """Функции обработчика — на данных таблицы, одним процессом: у живого hook ни секунды, ни длины не подобрать."""
    def event(response, given=None) -> dict:
        return {"tool_response": {"answers": response}, "tool_input": {"answers": given}}
    heard = [(event({"а": " берём ", "б": "берём"}), ["берём"]), (event({"а": "  [No preference]"}), []),
             (event({}, {"а": "берём"}), ["берём"]), (event({}, {}), None), (event(["берём"], {"а": "оба"}), ["оба"]),
             (event("берём"), None), ({"tool_response": None}, None), (event({"а": ["да", 2], "б": "нет"}), ["да, 2", "нет"]),
             (event({"а": None}), []), (event({"а": ["да", None, " ", "[No preference]", "нет"]}), ["да, нет"])]
    day = "2026-03-01T10:20:"
    edge = "и " * 149 + "до"                # ровно 300 знаков; одним больше — последнее слово уходит целиком
    said = [(None, day + "30", "слова владельца дословно", "<слова>", "2026-03-01 10:20"),
            (["да"], day + "57.9", "да", "да", "2026-03-01 10:20"), (["да"], day + "58", "да", "да", "2026-03-01 10:21"),
            (["да"], "2026-12-31T23:59:59", "да", "да", "2027-01-01 00:00"),
            ([edge], day + "00", edge, edge[:59], "2026-03-01 10:20"),
            ([edge + "м"], day + "00", ("и " * 149).strip() + " …", edge[:59], "2026-03-01 10:20"),
            (["я" * 301], day + "00", "я" * 301, "я" * 60, "2026-03-01 10:20"),
            (["да, _я " + "ю" * 301], day + "00", "да, _я " + "ю" * 301, "_я " + "ю" * 57, "2026-03-01 10:20"),       # три буквы и четыре
            (["да, _я2 " + "ю" * 301], day + "00", "да, _я2 …", "_я2 " + "ю" * 56, "2026-03-01 10:20"),
            (["и  " * 149 + "до"], day + "00", edge, ("и  " * 20).strip(), "2026-03-01 10:20"),
            (["«" + "и " * 150 + "»"], day + "00", '"' + ("и " * 149).strip() + " …", "«" + "и " * 29 + "и", "2026-03-01 10:20"),
            (["да» и «нет"], day + "00", 'да" и "нет', "да» и «нет", "2026-03-01 10:20"),
            (["«да"], day + "00", '"да', "«да", "2026-03-01 10:20"),
            (["«да» и «нет»"], day + "00", "«да» и «нет»", "«да» и «нет»", "2026-03-01 10:20"),
            *(([f"да {sign}нет так"], day + "00", " ".join(f"да {sign}нет так".split()), "нет так", "2026-03-01 10:20") for sign in '"“”„$`\\!%,/\r\n'),
            (["- --да как"], day + "00", "- --да как", "да как", "2026-03-01 10:20"),
            (['да       "нет'], day + "00", 'да "нет', "нет", "2026-03-01 10:20"),
            (["я" * 60 + "ю"], day + "00", "я" * 60 + "ю", "я" * 60, "2026-03-01 10:20"),
            (['да "нет, потом" $HOME'], day + "00", 'да "нет, потом" $HOME', "потом", "2026-03-01 10:20"),
            (['да"       "нет'], day + "00", 'да" "нет', "нет", "2026-03-01 10:20"),
            (["%"], day + "00", "%", "<слова>", "2026-03-01 10:20")]
    where = run.root / "table"
    own = where / CONTOUR / ".mezosync"
    (own / "local").mkdir(parents=True)     # второй каталог назван, а программы в нём нет
    (own / "local" / "paths.json").write_text(json.dumps({"prototype_install_dir": "второй"}), encoding="utf-8")
    (where / "probe.py").write_text(PROBE, encoding="utf-8")
    (where / "table.json").write_text(json.dumps([[e for e, _ in heard], [[g, now] for g, now, *_ in said]]), encoding="utf-8")
    r = kit.run_py(where / "probe.py", [run.scripts("real"), where / "table.json", own / "scripts" / "mezo_wall.py"],
                   env=run.env(where), cwd=where)
    if r.code:
        return False, f"таблица не прочтена: код {r.code}{kit.tail(r)}"
    got_heard, got_said, finder = json.loads(r.out)
    return told((f"во втором каталоге программы нет — названа своя: {finder}", Path(finder) == own / "scripts" / "find-owner-word.py"),
                *((f"ответы события {e}: {got}, а не {want}", got == want) for (e, want), got in zip(heard, got_heard)),
                *((f"строки для {str(g)[:40]} в {now}: {got[1:]}",
                   got[1:] == [f"чат чат {at} UTC, «{words}»", f'Сверить с записью чата: python "find.py" --слово "{piece}" --за {now[:10]}'])
                  for (g, now, words, piece, at), got in zip(said, got_said)))


CASES = {"①": case_one, "②": case_choices, "③": case_same_answers, "④": case_no_answer, "⑤": case_interrupted, "⑥": case_compacted,
         "⑦": case_nothing_after, "⑧": case_service_off, "⑨": case_no_role, "⑩": case_twice, "⑪": case_program,
         "⑫": case_late_service, "⑬": case_foreign, "⑭": case_one_bad, "⑮": case_no_line_number, "⑯": case_base_is_busy,
         "⑰": case_linked_records, "⑱": case_ready_line, "⑲": case_ready_unknown, "⑳": case_ready_table}


# ═══ ПРОГОН ═════════════════════════════════════════════════════════════════════════════════════════════════
def judge(run, case: str) -> tuple:
    try:
        return CASES[case](run)
    except Exception as e:  # noqa: BLE001 — сбой случая — его провал, а не трасса
        return False, f"сбой случая: {e.__class__.__name__}: {str(e)[:300]}"


def source_of(folder: Path, file: str) -> str:
    return (folder / file).read_bytes().decode("utf-8").replace("\r\n", "\n")


def anchored() -> None:
    """Образец каждой поломки обязан встретиться в своём файле ровно один раз — иначе ломать нечего."""
    for name, (file, anchor, _new, _case) in {"вставка": (*SWITCH_HELPER, ""), "часы": (*LATE_CLOCK, ""), **BREAKS}.items():
        n = source_of(kit.SCRIPTS if file == HANDLER else kit.SERVICE_DIR, file).count(anchor)
        if n != 1:
            raise kit.Refused(f"поломку «{name}» вложить некуда: образец встретился в {file} {n} раз — {anchor.strip()[:90]!r}")


def broken_run(stand, name: str, real_exe: Path, broken_exe: Path | None):
    if name in SERVICE_BREAKS:
        return Run(stand, f"break-{name}", {}, broken_exe, exe_is_broken=True, switch=name)
    file, anchor, replacement, _case = CLIENT_BREAKS[name]
    return Run(stand, f"break-{name}", {file: source_of(kit.SCRIPTS, file).replace(anchor, replacement)}, real_exe)


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка: ответ владельца в окне вопроса сам ложится в базу")
    ap.add_argument("--break", dest="break_name", choices=list(BREAKS), help="только одна нарочная поломка")
    a = ap.parse_args()
    names = [a.break_name] if a.break_name else list(BREAKS)
    print(f"⚖️ испытуются: {kit.SCRIPTS / HANDLER} и {kit.SERVICE_DIR / BODY}")
    try:
        real_exe = Path(mezo_wall.locate(kit.SCRIPTS / kit.CLIENT))
        anchored()
        # Полным именем: TEMP бывает коротким (RUNNER~1), искатель слов называет файл полным, и source счёл бы их разными
        stand = kit.Stand(mezo_stand.new("bite-owner-answer-").resolve(), real_exe, "")
        stand.build_bases()
        mezo_stand.seed_roles(stand.full_db, [OWNER, OTHER])
    except (kit.Refused, mezo_wall.WallError) as e:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kit.plain(str(e))[:400]}. Это не «провал» и не «принята».")

    clean, failed = Run(stand, "clean", {}, real_exe), []

    def show(run: Run, case: str) -> None:
        ok, detail = judge(run, case)
        print(f"{'✅' if ok else '🔴'} {case} {CASE_NAMES[case]}\n   {kit.plain(detail)}")
        if not ok:
            failed.append(case)

    for case in CASES:
        if case != ON_COPY:
            show(clean, case)

    broken_exe, unbuilt = None, ""
    try:
        broken_exe = mezo_stand.build_broken_service(
            kit.SCRIPTS / kit.CLIENT, [SWITCH_HELPER, LATE_CLOCK, *(b[:3] for b in SERVICE_BREAKS.values())], stand.root / "broken-service")
    except mezo_stand.BrokenServiceRefused as e:
        unbuilt = kit.plain(str(e))[:300]
    if broken_exe:
        control = Run(stand, "control", {}, broken_exe, exe_is_broken=True)
        show(control, ON_COPY)
        judged = {SERVICE_BREAKS[n][3] for n in names if n in SERVICE_BREAKS} - {ON_COPY}
        off = [c for c in sorted(judged) if not judge(control, c)[0]]
        print(f"\n   контроль: копия службы с поломками, ни одна не включена — {'провалила ' + ' '.join(off) if off else 'как чистая'}")
        failed += [f"контроль-{c}" for c in off]

    no_short_names = os.name == "nt" and short_name(stand.root) is None
    caught, skipped = 0, []
    for name in names:
        case = BREAKS[name][3]
        if name in SERVICE_BREAKS and not broken_exe or name == SHORT_NAME_BREAK and no_short_names:
            skipped.append(name)
            continue
        run = broken_run(stand, name, real_exe, broken_exe)
        ok, detail = judge(run, case)
        alive, why = judge(run, CONTROL)
        sound = not {case, f"контроль-{case}"} & set(failed)        # провал и без поломки о поломке ничего не говорит
        good = not ok and not detail.startswith("сбой случая") and alive and sound
        caught += good
        print(f"{'✅' if good else '🔴'} нарочная поломка «{name}»: случай {case} {'прошёл — поломка НЕ ПОЙМАНА' if ok else 'провален'}"
              f"{'' if sound else '; он не проходит и без неё'}"
              f"{'' if alive else f'; провален и контрольный {CONTROL}: {kit.plain(why)[:200]}'}\n   {kit.plain(detail)[:220]}")
    gaps = [f"копия службы с поломками не собралась — {unbuilt}; случай {ON_COPY}"] if not broken_exe else []
    gaps += ["этот том не заводит коротких имён Windows; часть случая ⑰"] if no_short_names else []
    if gaps:
        mezo_stand.accepted_with_skips()
        print("⚪ НЕ ПРОВЕРЕНО: " + "\n   ".join(gaps) + f"\n   поломки: {', '.join(skipped) or 'нет'}")
    good = not failed and caught == len(names) - len(skipped)
    passed = len(CASES) - len([c for c in failed if c in CASES]) - (not broken_exe)
    print(f"\n{'🔴 НЕ ПРИНЯТА' if not good else '⚪ ПРИНЯТА НЕ ЦЕЛИКОМ' if gaps else '✅ ПРИНЯТА'} — ИТОГ: случаев пройдено "
          f"{passed} из {len(CASES)}" + (f", провалено {' '.join(failed)}" if failed else "")
          + f" · нарочных поломок поймано {caught} из {len(names)}")
    return mezo_stand.finish(1 if not good else 2 if gaps else 0)


if __name__ == "__main__":
    started = time.monotonic()
    code = main()
    print(f"   время прогона: {time.monotonic() - started:.0f} с")
    sys.exit(code)
