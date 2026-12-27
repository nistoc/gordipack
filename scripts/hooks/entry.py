#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""entry.py — программа, которую Claude Code зовёт на событиях контура: она запускает обработчики этого каталога и сводит
их ответы в один.

В .claude/settings.json контура на каждое нужное событие стоит одна строка, и ведёт она сюда; строки ставит и сверяет
установщик (scripts/mezo_hooks.py). Новый обработчик — новый файл рядом, настройки руками не правят.

ОБРАБОТЧИК — файл <имя>.py в этом каталоге:
    EVENTS = {"PreToolUse": "Bash|PowerShell", "Stop": ""}      событие → имена инструментов через «|»; "" — без отбора.
                                                                 Только литерал: его читают, не запуская файл
    def handle(event: dict, contour: pathlib.Path) -> dict | None
        event — вход Claude Code как есть; contour — корень контура
        ответ: {"context": "текст модели"} и/или {"deny": "причина"} (deny — только на PreToolUse); None — сказать нечего
Модули из scripts/ обработчику доступны обычным import. Кодировку файлов называй сам: Python запущен с ключом -I, и
PYTHONUTF8 на него не действует.

ЧТО БУДЕТ, ЕСЛИ
  обработчик упал, вышел любым кодом, не успел, ответил не по договору — модель видит строку с его именем и причиной, остальные
      работают, действие чата не запрещено;
  это случилось там, где чат ответа не прочтёт (конец хода, запуск и команды помощника) — строка ждёт следующего сообщения
      этого чата; туда же на таких событиях попадает "context";
  упала сама эта программа — код 1: владелец видит извещение, работа идёт. Код 2 у Claude Code значит «запретить», его
      здесь не бывает.
Одни и те же слова о сбое чат слышит один раз.

Настройки могут назвать вторым аргументом выключенные обработчики: entry.py <имя>,<имя>.
"""
from __future__ import annotations

import ast
import contextlib
import importlib.util
import json
import os
import pathlib
import re
import sys
import threading
import time
import traceback

DEADLINE_S = 15             # срок обработчика; строке настроек установщик даёт на 5 с больше, чтобы ответить успели мы, а не Claude Code
LIMIT = 9500                # длиннее 10 000 знаков Claude Code подменяет текст путём к файлу, и модель его не читает
PROBE = "ContourProbe"      # событие проверки установки: загрузить каждый обработчик, ничего не выполняя
# События, на которых модель читает текст hook. У Stop он тоже доходит, но начинает новый ход — ради строки о сбое не стоит
HEARS = {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure", "PostToolBatch", "SubagentStart"}


def read_events(path: pathlib.Path) -> dict[str, str]:
    """EVENTS обработчика без его запуска; негодный файл — ValueError или SyntaxError."""
    for node in ast.parse(path.read_text(encoding="utf-8-sig")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "EVENTS":
            events = ast.literal_eval(node.value)
            if (isinstance(events, dict) and events and all(isinstance(x, str) for x in [*events, *events.values()])
                    and all(re.fullmatch(r"([\w-]+(\|[\w-]+)*)?", tools) for tools in events.values())):
                return events
            raise ValueError("EVENTS — не словарь «событие → имена инструментов через |»")
    raise ValueError("нет словаря EVENTS")


def read_handlers(folder: pathlib.Path) -> tuple[dict[str, dict], dict[str, str]]:
    """(имя обработчика → его EVENTS, имя негодного файла → причина). Читают её и эта программа, и установщик: два разных
    чтения однажды разошлись бы. Первыми стоят те, кто умеет запрещать."""
    good, bad = {}, {}
    for path in sorted(folder.glob("*.py")):
        if path.name == pathlib.Path(__file__).name:
            continue
        try:
            good[path.stem] = read_events(path)
        except (SyntaxError, ValueError, OSError) as e:
            bad[path.stem] = f"{type(e).__name__}: {e}"
    denies = [name for name in good if re.search(r"""["']deny["']""", (folder / f"{name}.py").read_text(encoding="utf-8-sig"))]
    return {name: good[name] for name in sorted(good, key=lambda n: (n not in denies, n))}, bad


def load(path: pathlib.Path):
    """Обработчик как модуль; без handle — ошибка."""
    spec = importlib.util.spec_from_file_location(f"contour_hook_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if not callable(getattr(module, "handle", None)):
        raise AttributeError("нет функции handle")
    return module


def run_handler(path: pathlib.Path, event: dict, contour: pathlib.Path, done: dict) -> None:
    """Положить в done ответ обработчика (словарь) или причину сбоя (строка)."""
    try:
        reply = load(path).handle(event, contour) or {}
        if not isinstance(reply, dict) or reply.keys() - {"context", "deny"} or not all(isinstance(v, str) for v in reply.values()):
            raise TypeError(f"ответ не по договору: {str(reply)[:200]}")
        if "deny" in reply and event["hook_event_name"] != "PreToolUse":
            raise TypeError(f"отказ возможен только на PreToolUse: {reply['deny'][:200]}")
        done[path.stem] = reply
    except BaseException as e:      # noqa: BLE001 — sys.exit(2) обработчика тоже: этот код запретил бы действие чата
        traceback.print_exc()
        done[path.stem] = f"{type(e).__name__}: {e}"


def run_all(event: dict, folder: pathlib.Path, contour: pathlib.Path, off: list[str]) -> tuple[list, list, list]:
    """(тексты модели, причины отказа, сбои) — пары «имя, текст»."""
    name, tool = event["hook_event_name"], event.get("tool_name", "")
    good, bad = read_handlers(folder)
    done: dict = {}
    # Потоки, а не очередь: застрявший тратит только свой срок, и отказ соседа из-за него не теряется
    threads = {n: threading.Thread(target=run_handler, args=(folder / f"{n}.py", event, contour, done), daemon=True)
               for n, events in good.items()
               if n not in off and name in events and (not events[name] or tool in events[name].split("|"))}
    for thread in threads.values():
        thread.start()
    until = time.monotonic() + DEADLINE_S
    for thread in threads.values():
        thread.join(max(0.0, until - time.monotonic()))
    replies = {n: done.get(n, f"не успел за {DEADLINE_S} с") for n in threads}      # опоздавший ответ сюда уже не попадёт
    troubles = [(n, f"файл не годится: {why}") for n, why in bad.items() if n not in off]
    troubles += [(n, why) for n, why in replies.items() if isinstance(why, str)]
    said = {n: reply for n, reply in replies.items() if isinstance(reply, dict)}
    return ([(n, r["context"]) for n, r in said.items() if r.get("context")],
            [(n, r["deny"]) for n, r in said.items() if "deny" in r],
            # одной строкой: по целым строкам файл чата узнаёт, что это уже сказано
            [(n, " ".join(f"hook контура {n} не отработал ({name}): {why}".split())) for n, why in troubles])


def fit(parts: list) -> str:
    """Склеить тексты; что не влезло — обрезать и назвать, чьё."""
    text, cut = "", []
    for name, piece in parts:
        room = max(0, LIMIT - len(text))
        text += piece[:room] + "\n\n"
        if len(piece) > room:
            cut.append(name)
    return text.strip() + (f"\n… обрезано, строки длиннее предела: {', '.join(cut)}" if cut else "")


@contextlib.contextmanager
def state_trouble():
    """Беда с файлом состояния — не повод терять ответ и отказ: она уходит в stderr."""
    try:
        yield
    except OSError as e:
        print(f"hook контура: состояние не записано — {e}", file=sys.stderr)


def append(path: pathlib.Path, texts: list[str]) -> None:
    if texts:
        with state_trouble(), open(path, "a", encoding="utf-8") as f:
            f.writelines(text + "\n" for text in texts)


def answer(event: dict, contexts: list, denials: list, troubles: list, state: pathlib.Path) -> dict | None:
    """Ответ для Claude Code. Чего чат сейчас не услышит, ложится в файл этого чата и приходит со следующим сообщением."""
    name = event["hook_event_name"]
    chat = re.sub(r"[^\w-]", "-", str(event.get("session_id") or "unknown"))
    told, waiting = state / f"told-{chat}.txt", state / f"untold-{chat}.txt"      # на каждый чат свои: сбой одного не читает другой
    known: list[str] = []
    with state_trouble():
        known = told.read_text(encoding="utf-8").splitlines() if told.is_file() else []
    now = [(n, words) for n, words in troubles if words not in known]
    append(told, [words for _n, words in now])
    # помощнику о сбое hook говорить незачем: чинить его будет чат, который помощника запустил
    if name not in HEARS or name == "SubagentStart" or event.get("agent_id"):
        append(waiting, [words for _n, words in now])
        now = []
    if name not in HEARS:
        append(waiting, [text for _n, text in contexts])
        contexts = []
    if name == "UserPromptSubmit" and waiting.is_file():
        with state_trouble():
            now.insert(0, ("прежние сбои", waiting.read_text(encoding="utf-8").strip()))
            waiting.unlink()
    out = {"hookEventName": name}
    if now or contexts:
        out["additionalContext"] = fit(now + contexts)
    if denials:
        out.update(permissionDecision="deny", permissionDecisionReason=fit(denials))
    return {"hookSpecificOutput": out} if len(out) > 1 else None


def probe(folder: pathlib.Path) -> dict[str, str]:
    """Для проверки установки: имя обработчика → беда при загрузке ("" — загрузился). handle не зовётся."""
    sys.dont_write_bytecode = True          # проверка установки ничего не пишет
    good, bad = read_handlers(folder)
    for name in good:
        try:
            load(folder / f"{name}.py")
            bad[name] = ""
        except BaseException as e:          # noqa: BLE001
            bad[name] = f"{type(e).__name__}: {e}"
    return bad


def main() -> int:
    pipe = os.dup(1)
    os.dup2(2, 1)           # печать обработчиков и их программ уходит в stderr: лишняя строка испортила бы JSON
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    name = event["hook_event_name"]
    folder = pathlib.Path(__file__).resolve().parent
    contour = folder.parents[2]             # от места файла, а не из cwd: после cd в чате cwd уезжает
    sys.path.insert(0, str(folder.parent))
    if name == PROBE:
        reply = probe(folder)
    else:
        state = contour / ".mezosync" / ".hook-state"
        with state_trouble():
            state.mkdir(exist_ok=True)
        off = sys.argv[2].split(",") if len(sys.argv) > 2 else []
        reply = answer(event, *run_all(event, folder, contour, off), state)
        with state_trouble():       # по этой отметке проверка установки отличает «строка стоит» от «hook действительно работает»
            stamp = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
            (state / f"ran-{re.sub(r'[^A-Za-z]', '', name)}").write_text(stamp, encoding="utf-8")
    if reply is not None:
        with os.fdopen(pipe, "wb") as out:
            out.write(json.dumps(reply).encode("ascii"))
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except BaseException as e:              # noqa: BLE001 — любой код, кроме 0 и 1, мог бы запретить действие чата
        traceback.print_exc()
        print(f"hook контура: входная программа упала — {type(e).__name__}: {e}", file=sys.stderr)
        code = 1
    for stream in (sys.stdout, sys.stderr):
        stream.flush()
    os._exit(code)                          # застрявший обработчик остался в своём потоке, ждать его некому
