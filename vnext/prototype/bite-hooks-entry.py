#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-hooks-entry.py — приёмка программы, которую Claude Code зовёт на событиях контура (scripts/hooks/entry.py).

    python vnext/prototype/bite-hooks-entry.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-hooks-entry.py --break <имя>    # случаи и одна нарочная поломка

ЧТО СУДИТСЯ. Каждый случай собирает во временной папке контур из одной копии entry.py и своих учебных обработчиков и зовёт
её отдельным процессом — той же командой, что стоит в настройках (mezo_hooks.RUN), с входом Claude Code. Срок обработчика в
копии сокращён с 15 секунд до DEADLINE: иначе случай ④ шёл бы четверть минуты.

Поломки — в BREAKS: что заменить в копии и какой случай обязан её заметить; под поломкой повторяется только он.

⚖️ ГРАНИЦА. Что сам Claude Code сделает с ответом, приёмка не видит: форма ответа и смысл кодов взяты из его документации.
Настоящие обработчики судят их приёмки, строки настроек — bite-hooks-install.py.

ИСХОДЫ: 0 — всё прошло; 1 — случай не прошёл или поломка не поймана; 2 — испытывать нечего.
"""
from __future__ import annotations

import argparse
import calendar
import json
import os
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402

NAMED = os.environ.get("MEZO_SCRIPTS_ROOT")
SCRIPTS = (Path(NAMED) if NAMED else HERE.parents[1] / "scripts" if HERE.parent.name == "vnext"
           else HERE.parent / ".mezosync" / "scripts")
sys.path.insert(0, str(SCRIPTS))
import mezo_hooks  # noqa: E402

DEADLINE = 3
FULL_DEADLINE = "DEADLINE_S = 15 "
ROOT: Path = Path()             # каталог стенда, назначает main
COUNT = iter(range(1, 1000))


class Contour:
    """Контур с одной копией entry.py и названными обработчиками {имя: текст}."""

    def __init__(self, source: str, handlers: dict[str, str]):
        self.root = ROOT / f"контур {next(COUNT)}"
        self.env = dict(os.environ)
        self.hooks = self.root / ".mezosync" / "scripts" / "hooks"
        self.state = self.root / ".mezosync" / ".hook-state"
        self.hooks.mkdir(parents=True)
        (self.hooks / "entry.py").write_text(source, encoding="utf-8")
        for name, text in handlers.items():
            (self.hooks / f"{name}.py").write_text(text, encoding="utf-8")

    def send(self, event: str | bytes, off: str = "", **fields):
        """→ (код, ответ, stderr). Ответ — hookSpecificOutput; {} — программа промолчала; None — вышло не одно JSON."""
        told = event if isinstance(event, bytes) else json.dumps(
            {"hook_event_name": event, "session_id": "чат-1", **fields}).encode()
        below = self.root / "каталог ниже корня"        # чат мог уйти в подкаталог: корень берётся не отсюда
        below.mkdir(exist_ok=True)
        r = subprocess.run([sys.executable, "-I", "-c", mezo_hooks.RUN, str(self.hooks / "entry.py"), *([off] if off else [])],
                           input=told, capture_output=True, timeout=120, cwd=below, env=self.env)
        try:
            reply = json.loads(r.stdout) if r.stdout else {}
        except ValueError:
            reply = None
        return r.returncode, reply and reply.get("hookSpecificOutput", reply), r.stderr.decode("utf-8", "replace")

    def bash(self, **fields):
        return self.send("PreToolUse", tool_name="Bash", tool_input={"command": "ls"}, **fields)


def handler(body: str, events: str = '{"PreToolUse": "Bash"}') -> str:
    return f"EVENTS = {events}\n\n\ndef handle(event, contour):\n    {body}\n"


def says(text: str, events: str = '{"PreToolUse": "Bash"}') -> str:
    return handler(f'return {{"context": "{text}"}}', events)


DENIES = handler('return {"deny": "нельзя: учебный отказ"}')
FAILS = 'raise ValueError("учебный сбой")'
PROBE = b'{"hook_event_name": "ContourProbe"}'


def context(reply) -> str:
    return (reply or {}).get("additionalContext", "")


def one_answer(source):
    c = Contour(source, {"first": handler('return {"context": f"первый: {event[\'tool_input\'][\'command\']} в {contour.name}"}'),
                         "second": says("второй"), "silent": handler("return None")})
    code, reply, _ = c.bash()
    return (code == 0 and reply.get("hookEventName") == "PreToolUse" and "permissionDecision" not in reply
            and context(reply) == f"первый: ls в {c.root.name}\n\nвторой"), f"код {code}, ответ {reply}"


def failures_do_not_deny(source):
    c = Contour(source, {"exits": handler("import sys; sys.exit(2)"), "fails": handler(FAILS), "works": says("работаю")})
    code, reply, _ = c.bash()
    text = context(reply)
    return (code == 0 and "permissionDecision" not in reply and "работаю" in text
            and "exits не отработал (PreToolUse): SystemExit: 2" in text
            and "fails не отработал (PreToolUse): ValueError: учебный сбой" in text), f"код {code}, ответ {reply}"


def printing_is_harmless(source):
    body = 'import subprocess, sys; print("лишнее"); subprocess.run([sys.executable, "-c", "print(1)"]); return {"context": "ответ"}'
    code, reply, err = Contour(source, {"talks": handler(body)}).bash()
    return code == 0 and context(reply) == "ответ" and "лишнее" in err, f"код {code}, ответ {reply}"


def stuck_one_stops_nobody(source):
    c = Contour(source, {"a_stuck": handler(f'import time; time.sleep({DEADLINE * 4}); return {{"context": "поздно"}}'),
                         "b_denies": DENIES, "c_works": says("работаю")})
    code, reply, _ = c.bash()
    text = context(reply)
    return (code == 0 and "учебный отказ" in reply.get("permissionDecisionReason", "") and "работаю" in text
            and f"a_stuck не отработал (PreToolUse): не успел за {DEADLINE} с" in text and "поздно" not in text
            ), f"код {code}, ответ {reply}"


def long_text_is_cut(source):
    c = Contour(source, {"long": handler('return {"context": "я" * 12000}'), "short": says("короткое")})
    code, reply, _ = c.bash()
    text = context(reply)
    return (code == 0 and len(text) < 10000 and text.endswith("обрезано, строки длиннее предела: long, short")
            ), f"код {code}, знаков {len(text)}, конец: {text[-60:]!r}"


def both_refusals_are_told(source):
    c = Contour(source, {"one": DENIES, "two": handler('return {"deny": "и ещё одна причина", "context": "а сделать так"}')})
    code, reply, _ = c.bash()
    why = reply.get("permissionDecisionReason", "")
    return (code == 0 and reply.get("permissionDecision") == "deny" and "учебный отказ" in why and "ещё одна причина" in why
            and context(reply) == "а сделать так"), f"код {code}, ответ {reply}"


def failure_is_told_once(source):
    c = Contour(source, {"fails": handler(FAILS), "two_lines": handler('raise ValueError("первая\\nвторая")')})
    first, second = c.bash()[1], c.bash()[1]
    other = c.bash(session_id="чат-2")[1]
    return (all(words in context(first) for words in ("учебный сбой", "первая", "вторая")) and second == {}
            and "учебный сбой" in context(other)
            ), f"первый раз {context(first)!r}, второй {second}, другой чат {context(other)!r}"


def failure_at_stop_waits(source):
    c = Contour(source, {"fails": handler(FAILS, '{"Stop": ""}'), "works": says("на конце хода", '{"Stop": ""}')})
    at_stop = c.send("Stop")
    other = c.send("UserPromptSubmit", session_id="чат-2", prompt="привет")
    mine, again = c.send("UserPromptSubmit", prompt="привет"), c.send("UserPromptSubmit", prompt="ещё")
    c.send("Stop")
    later = context(c.send("UserPromptSubmit", prompt="и ещё")[1])      # тот же сбой на следующем ходе — уже сказан
    return (at_stop[:2] == (0, {}) and other[:2] == (0, {}) and "fails не отработал (Stop)" in context(mine[1])
            and "на конце хода" in context(mine[1]) and again[:2] == (0, {}) and later == "на конце хода"
            ), (f"на Stop {at_stop[:2]}, чужой чат {other[:2]}, свой {context(mine[1])!r}, следующее сообщение {again[:2]}, "
                f"после второго конца хода {later!r}")


def helper_is_not_told(source):
    c = Contour(source, {"fails": handler(FAILS, '{"SubagentStart": "", "PreToolUse": "Bash"}'),
                         "lines": says("строки помощнику", '{"SubagentStart": ""}')})
    start = c.send("SubagentStart", agent_id="a1", agent_type="general-purpose")
    inside = c.bash(agent_id="a1")
    text = context(c.send("UserPromptSubmit", prompt="привет")[1])
    return (context(start[1]) == "строки помощнику" and inside[:2] == (0, {}) and "(SubagentStart)" in text
            and "(PreToolUse)" in text
            ), f"помощнику при запуске {context(start[1])!r}, в его команде {inside[:2]}, чату {text!r}"


def bad_input_is_code_one(source):
    c = Contour(source, {"denies": DENIES})
    got = [c.send(raw) for raw in (b"", b"{", b'{"session_id": "x"}')]
    return (all(code == 1 and reply == {} and "входная программа упала" in err for code, reply, err in got)
            ), f"коды {[g[0] for g in got]}"


def bad_files_are_named(source):
    c = Contour(source, {"syntax": "EVENTS = {\n", "computed": 'EVENTS = dict(PreToolUse="Bash")\n', "nothing": "x = 1\n",
                         "nohandle": 'EVENTS = {"PreToolUse": "Bash"}\n', "works": says("работаю")})
    code, reply, _ = c.bash()
    text = context(reply)
    return (code == 0 and "работаю" in text and "syntax не отработал" in text and "computed не отработал" in text
            and "nothing не отработал (PreToolUse): файл не годится: ValueError: нет словаря EVENTS" in text
            and "nohandle не отработал (PreToolUse): AttributeError: нет функции handle" in text), f"код {code}, ответ {text!r}"


def switched_off_is_silent(source):
    c = Contour(source, {"denies": DENIES, "broken": "EVENTS = {\n", "works": says("работаю")})
    code, reply, _ = c.bash(off="denies,broken")
    return code == 0 and reply == {"hookEventName": "PreToolUse", "additionalContext": "работаю"}, f"код {code}, ответ {reply}"


def wrong_replies_are_failures(source):
    after = '{"PostToolUse": "Bash"}'
    c = Contour(source, {"denies": handler('return {"deny": "поздно запрещать"}', after),
                         "text": handler('return "просто строка"', after), "number": handler('return {"context": 5}', after),
                         "key": handler('return {"dney": "описка"}', after)})
    code, reply, _ = c.send("PostToolUse", tool_name="Bash", tool_input={"command": "ls"})
    text = context(reply)
    return (code == 0 and "permissionDecision" not in reply and "отказ возможен только на PreToolUse: поздно запрещать" in text
            and text.count("ответ не по договору") == 3), f"код {code}, ответ {reply}"


def probe_loads_and_writes_nothing(source):
    leaves = handler('open(__file__ + ".след", "w").close()')
    c = Contour(source, {"a_works": leaves, "b_unloadable": "EVENTS = {'Stop': ''}\nimport no_such_module\n",
                         "c_syntax": "EVENTS = {\n", "z_denies": DENIES})
    before = {p.name for p in c.root.rglob("*")} | {"каталог ниже корня"}
    code, reply, _ = c.send(PROBE)
    new = {p.name for p in c.root.rglob("*")} - before
    return (code == 0 and [n for n in reply if n != "c_syntax"] == ["z_denies", "a_works", "b_unloadable"] and not new
            and (reply["a_works"], reply["z_denies"]) == ("", "") and "no_such_module" in reply["b_unloadable"]
            and "SyntaxError" in reply["c_syntax"]), f"код {code}, ответ {reply}, новые файлы {sorted(new)}"


def tools_are_selected(source):
    c = Contour(source, {"shell": says("для команд", '{"PreToolUse": "Bash|PowerShell"}'),
                         "every": says("для всех", '{"PreToolUse": ""}'),
                         "near": says("похожее имя", '{"PreToolUse": "BashOutput"}')})
    got = [context(c.send("PreToolUse", tool_name=tool, tool_input={})[1]) for tool in ("Bash", "Write")]
    return got == ["для всех\n\nдля команд", "для всех"], f"Bash {got[0]!r}, Write {got[1]!r}"


def hour_is_marked(source):
    c = Contour(source, {"silent": handler("return None")})
    c.env["TZ"] = "XXX-9"           # местное время — на девять часов впереди: на машине с поясом UTC подмены не видно
    code, reply, _ = c.bash()
    mark = c.state / "ran-PreToolUse"
    text = mark.read_text(encoding="utf-8") if mark.is_file() else ""
    hour = calendar.timegm(time.strptime(text, "%Y-%m-%d %H:%M:%S UTC")) if len(text) == 23 else 0
    return code == 0 and reply == {} and abs(time.time() - hour) < 300, f"код {code}, отметка {text!r}"


def answer_survives_the_state(source):
    c = Contour(source, {"denies": DENIES, "fails": handler(FAILS)})
    c.state.write_text("файл на месте каталога состояния", encoding="utf-8")
    code, reply, err = c.bash()
    return (code == 0 and reply.get("permissionDecision") == "deny" and "учебный сбой" in context(reply)
            and "состояние не записано" in err), f"код {code}, ответ {reply}"


CASES = {
    "①": ("два обработчика — один ответ; вход дошёл как есть, корень контура верен и из подкаталога", one_answer),
    "②": ("обработчик упал или вышел с кодом 2 — действие не запрещено, назван он и причина", failures_do_not_deny),
    "③": ("печать обработчика и его программ не портит ответ", printing_is_harmless),
    "④": ("застрявший назван по истечении срока; отказ и слова соседей дошли", stuck_one_stops_nobody),
    "⑤": ("текст длиннее предела обрезан, названо, чей", long_text_is_cut),
    "⑥": ("два отказа сразу — видны обе причины", both_refusals_are_told),
    "⑦": ("одни и те же слова о сбое, и в две строки тоже, чат слышит один раз, другой чат — свой раз", failure_is_told_once),
    "⑧": ("сбой и слова на конце хода приходят со следующим сообщением своего чата", failure_at_stop_waits),
    "⑨": ("о сбое в помощнике узнаёт чат, а не помощник", helper_is_not_told),
    "⑩": ("негодный вход — код 1 и тишина в ответе, а не «запретить»", bad_input_is_code_one),
    "⑪": ("негодный файл обработчика назван, остальные работают", bad_files_are_named),
    "⑫": ("выключенный аргументом не запускается, и о нём молчат", switched_off_is_silent),
    "⑬": ("ответ не по договору и отказ не на PreToolUse — сбой, а не ответ", wrong_replies_are_failures),
    "⑭": ("проба загружает каждого, handle не зовёт, ничего не пишет; первыми — умеющие запрещать", probe_loads_and_writes_nothing),
    "⑮": ("обработчик зовётся только для своих инструментов", tools_are_selected),
    "⑯": ("час последнего запуска отмечен, и это UTC, а не местное время", hour_is_marked),
    "⑰": ("каталог состояния не создать — ответ и отказ всё равно даны", answer_survives_the_state),
}
# имя → (что заменить в копии, на что, случай, который обязан это заметить)
BREAKS = {
    "корень контура из текущего каталога": ("contour = folder.parents[2] ", "contour = pathlib.Path.cwd() ", "①"),
    "выход обработчика не ловится": ("    except BaseException as e:      # noqa: BLE001 — sys.exit(2)",
                                     "    except Exception as e:      # sys.exit(2)", "②"),
    "печать не уведена": ("    os.dup2(2, 1) ", "    pass ", "③"),
    "срока нет": ("thread.join(max(0.0, until - time.monotonic()))", "thread.join()", "④"),
    "обработчики по очереди": ("        thread.start()\n    until = time.monotonic() + DEADLINE_S\n    for thread in threads.values():\n",
                               "        thread.start()\n        thread.join()\n    until = 0\n    for thread in threads.values():\n", "④"),
    "предел выше, чем у Claude Code": ("LIMIT = 9500 ", "LIMIT = 95000 ", "⑤"),
    "сказана одна причина отказа": ("permissionDecisionReason=fit(denials)", "permissionDecisionReason=fit(denials[:1])", "⑥"),
    "слова о сбое повторяются": ("for n, words in troubles if words not in known]", "for n, words in troubles]", "⑦"),
    "ожидающее сообщение одно на всех": ('state / f"untold-{chat}.txt"', 'state / "untold.txt"', "⑧"),
    "сбой на конце хода повторяется на каждом ходе": ("append(waiting, [words for _n, words in now])",
                                                      "append(waiting, [words for _n, words in troubles])", "⑧"),
    "сбой на конце хода теряется": ("        append(waiting, [words for _n, words in now])\n", "", "⑧"),
    "о сбое говорят помощнику": ('if name not in HEARS or name == "SubagentStart" or event.get("agent_id"):',
                                 "if name not in HEARS:", "⑨"),
    "сбой самой программы запрещает": ("        code = 1\n", "        code = 2\n", "⑩"),
    "о негодном файле молчат": ("for n, why in bad.items() if n not in off]", "for n, why in bad.items() if not n]", "⑪"),
    "выключенный работает": ("if n not in off and name in events", "if name in events", "⑫"),
    "отказ принят на любом событии": ('if "deny" in reply and event["hook_event_name"] != "PreToolUse":', "if False:", "⑬"),
    "проба зовёт обработчик": ('            load(folder / f"{name}.py")\n',
                               '            load(folder / f"{name}.py").handle({}, folder)\n', "⑭"),
    "запрещающие не первыми": ("key=lambda n: (n not in denies, n)", "key=lambda n: n", "⑭"),
    "инструмент не смотрят": ('or tool in events[name].split("|")', "or True", "⑮"),
    "час не отмечен": ('.write_text(stamp, encoding="utf-8")', ".exists()", "⑯"),
    "беда с состоянием роняет ответ": ("    except OSError as e:\n        print(", "    except KeyError as e:\n        print(", "⑰"),
    "причина в две строки не узнаётся": ('" ".join(f"hook контура {n} не отработал ({name}): {why}".split())',
                                         'f"hook контура {n} не отработал ({name}): {why}"', "⑦"),
    "час отмечен местный": ("time.gmtime()", "time.localtime()", "⑯"),
}


def judge(source: str, case: str) -> tuple[bool, str]:
    """Случай на своей копии. Ответ не той формы — случай не прошёл, а не трассировка приёмки."""
    try:
        return CASES[case][1](source)
    except (AttributeError, TypeError, KeyError, subprocess.TimeoutExpired) as e:
        return False, f"ответ не той формы: {type(e).__name__}: {e}"


def main() -> int:
    global ROOT
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--break", dest="break_name", choices=BREAKS, help="только одна нарочная поломка")
    a = ap.parse_args()
    entry = SCRIPTS / "hooks" / "entry.py"
    print(f"⚖️ испытуется: {entry}")
    text = entry.read_text(encoding="utf-8")
    lost = [name for name, (old, *_rest) in {"срок": (FULL_DEADLINE,), **BREAKS}.items() if text.count(old) != 1]
    if lost:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: в entry.py не нашёлся ровно один раз текст, который приёмка меняет: {', '.join(lost)}")
    ROOT = mezo_stand.new("bite-hooks-entry-")
    clean = text.replace(FULL_DEADLINE, f"DEADLINE_S = {DEADLINE} ")
    failed = []
    for case, (title, _run) in CASES.items():
        ok, detail = judge(clean, case)
        print(f"{'✅' if ok else '🔴'} {case} {title}\n   {detail[:400]}")
        if not ok:
            failed.append(case)
    names, caught = [a.break_name] if a.break_name else list(BREAKS), 0
    for name in names:
        old, new, case = BREAKS[name]
        ok, detail = judge(clean.replace(old, new), case)
        caught += not ok
        print(f"{'🔴' if ok else '✅'} нарочная поломка «{name}»: случай {case} "
              f"{'прошёл — поломка НЕ ПОЙМАНА' if ok else 'провален'}\n   {detail[:220]}")
    good = not failed and caught == len(names)
    print(f"\n{'✅ ПРИНЯТА' if good else '🔴 НЕ ПРИНЯТА'} — ИТОГ: случаев пройдено {len(CASES) - len(failed)} из {len(CASES)}"
          + (f", провалено {' '.join(failed)}" if failed else "") + f" · нарочных поломок поймано {caught} из {len(names)}")
    return mezo_stand.finish(0 if good else 1)


if __name__ == "__main__":
    sys.exit(main())
