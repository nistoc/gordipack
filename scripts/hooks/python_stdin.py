#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Вызов Python без программы — отказ до запуска. Обработчик события Claude Code, зовёт его entry.py этой папки.

`python`, `python -` и `python -X utf8 -` ждут программу со стандартного ввода. Когда её туда никто не подал, команда чата в
Windows висит до своего срока; `< /dev/null` не спасает: устройство NUL Python принимает за терминал. Так бывает, когда
программу вынесли в файл, а начало прежней команды осталось.

Программа подана, и вызов проходит: файл, -c, -m, канал перед Python, heredoc, `< файл`. Проходит и то, что печатает и
выходит само: -h, -V, `py -0`, любой ключ с двух чёрточек.

Обхода нет: отказ печатает формы, которые проходят всегда. Не видит обработчик вызова внутри кавычек, скобок, `if` и цикла и
ввода, которого `python -i файл.py` ждёт после файла; команды PowerShell сюда не приходят.
"""
from __future__ import annotations

import re

from hooks.pipe_output import ASSIGNMENT, VALUE_FLAGS, pipelines, words

EVENTS = {"PreToolUse": "Bash"}

PYTHON = re.compile(r"(?:.*[\\/])?(?:python|pypy|py)w?[\d.]*(?:\.exe)?", re.IGNORECASE)
OWN_FLAGS = re.compile(r"-(?!0)[^-cmhV?]+")                                 # -u, -I, -3; в связке без -c и -m, без справки и версии
WRAPPERS = {"env", "nohup", "time", "sudo", "exec", "winpty", "timeout"}    # `command -v python` ищет программу, а не запускает
WRAPPER_ARGUMENT = re.compile(r"-.*|\d+(\.\d+)?[smhd]?")                    # `timeout -k 5 110 python …`
REDIRECT = re.compile(r"(\d*|&)(<<<|<<-?|<>|>>|>\||[<>]&?)(.*)", re.S)
NOTHING = {"/dev/null", "nul"}
HEREDOC = re.compile(r"(?<!<)<<(-?)\s*([\"']?)(\w+)\2")


def without_heredocs(cmd: str) -> str:
    """Команда без текстов heredoc: слово «python» отдельной строкой такого текста — не вызов."""
    kept, ends = [], []
    for line in cmd.split("\n"):
        if ends:
            tabs, end = ends[0]
            if (line.lstrip("\t") if tabs else line) == end:
                ends.pop(0)
            continue
        kept.append(line)
        ends = [(tabs, end) for tabs, _quote, end in HEREDOC.findall(line)]
    return "\n".join(kept)


def waits_for_program(link: str) -> str:
    """Python со своими ключами, если программу он ждёт со стандартного ввода; иначе пустая строка."""
    call: list[str] = []
    wrapped = skip = named = False
    rest = iter(words(link))
    for word in rest:
        redirect = REDIRECT.fullmatch(word)
        if redirect:
            target = redirect[3] or next(rest, "")
            if redirect[2].startswith("<") and target.lower() not in NOTHING:
                return ""
        elif named:         # после «-» идут аргументы программы
            continue
        elif skip:
            call.append(word)
            skip = False
        elif not call:
            if ASSIGNMENT.match(word):      # раньше имени: PY=C:/Python/python.exe — не вызов
                continue
            if PYTHON.fullmatch(word):
                call.append(f'"{word}"' if " " in word else word)
            elif word in WRAPPERS:
                wrapped = True
            elif not (wrapped and WRAPPER_ARGUMENT.fullmatch(word)):
                return ""
        elif word == "-":
            named = True
        elif word in VALUE_FLAGS or word.startswith(("-X", "-W")) or OWN_FLAGS.fullmatch(word):
            call.append(word)
            skip = word in VALUE_FLAGS
        else:               # файл, -c, -m либо ключ, после которого Python печатает своё и выходит
            return ""
    return " ".join(call)


def handle(event: dict, contour) -> dict | None:
    cmd = without_heredocs(str((event.get("tool_input") or {}).get("command") or ""))
    cmd = re.sub(r"\\\r?\n|(?<=\|)\s*\n", " ", cmd)         # команда продолжается на следующей строке
    for links in pipelines(cmd):
        call = waits_for_program(cmd[slice(*links[0])])     # следующим звеньям программу подаёт канал
        if call:
            return {"deny": (
                f"⛔ «{call}» ЗАПУЩЕН БЕЗ ПРОГРАММЫ. Python ждёт её со стандартного ввода, там ничего нет, и в Windows команда висит, "
                "пока не кончится срок; «< /dev/null» не помогает.\n"
                "Повтори одной из этих форм:\n"
                f"{call} C:/путь/к/программе.py\n"
                f"{call} -c \"print(1)\"\n"
                f"{call} - <<'EOF'\nтекст программы\nEOF")}
    return None
