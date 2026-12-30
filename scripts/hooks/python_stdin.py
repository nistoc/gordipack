#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Вызов Python без программы — отказ до запуска. Обработчик события Claude Code, зовёт его entry.py этой папки.

`python`, `python -` и `python -X utf8 -` ждут программу со стандартного ввода. Когда её туда никто не подал, команда чата в
Windows висит до своего срока; `< /dev/null` не спасает: устройство NUL Python принимает за терминал. Так бывает, когда
программу вынесли в файл, а начало прежней команды осталось.

Программа подана, и вызов проходит: файл, -c, -m, канал перед Python, heredoc, `< файл`. Проходит и то, что печатает и
выходит само: -h, -V, `py -0`, любой ключ с двух чёрточек.

Обхода нет: отказ печатает формы, которые проходят всегда. Лучше пропустить вызов, который повиснет, чем отказать
верной команде, поэтому внутри кавычек, скобок, `{ }`, `if`, `case`, цикла и функции не судят: программу туда мог
подать канал, стоящий снаружи. Подстановку в двойных кавычках судят: `x="$(python -)"` получит отказ.

До конца команды обработчик молчит с того места, где стоит `exec` со знаком `<`, кавычки внутри кавычек
(`"$(ls "$x")"`), `function f() {` или одинокая скобка в `${x:-(}`, и на строках после `<<`, если это не here-document
или в его метке пробел: `# <<EOF`, `$((1<<2))`, `<<'E F'`. Программой он считает всякий ввод, кроме /dev/null:
`< /dev/stdin`, `<&0`, `{fd}<файл`; подано и то и другое (`cat файл | python - </dev/null`) — тоже. Не видит он и
Python после незнакомого слова (`uv run python -`, `$PY -`), и ключей `python $КЛЮЧИ -`, `python -uX utf8 -`,
`py -V:3 -`, `python --`, и ввода, которого `python -i файл.py` ждёт после файла; команды PowerShell сюда не приходят.

Лишний отказ бывает, когда программа подана снаружи, а группу открывает `for((…))`, `if((…))`, `time -p {`, `coproc {`
или в скобках стоит `case`; когда ввод подал `exec` внутри `if` или функции; когда среди аргументов есть `${x:-(}`.
Получит его и вызов, который не ждёт, а кончится ошибкой: `python ''`, `python -z`.
"""
from __future__ import annotations

import re

from hooks.pipe_output import ASSIGNMENT, pipelines, words

EVENTS = {"PreToolUse": "Bash"}

PYTHON = re.compile(r"(?:.*[\\/])?(?:python|pypy|py)w?[\d.]*(?:\.exe)?", re.IGNORECASE)
VALUE_FLAGS = {"-X", "-W"}                                                  # значение стоит отдельным словом: «python -X utf8 …»
OWN_FLAGS = re.compile(r"-(?!0)[^-cmhV?]+")                                 # -u, -I, -3; в связке без -c и -m, без справки и версии
WRAPPERS = {"env", "nohup", "time", "sudo", "exec", "winpty", "timeout"}    # `command -v python` ищет программу, а не запускает
WRAPPER_ARGUMENT = re.compile(r"-.*|\d+(\.\d+)?[smhd]?")                    # `timeout -k 5 110 python …`
WRAPPER_VALUE_FLAGS = {"-s", "--signal", "-u", "--unset", "-C", "--chdir"}  # `timeout -s KILL 5 python …`, `env -u ИМЯ python …`
REDIRECT = re.compile(r"(\d*|&)(<<<|<<-?|<>|>>|>\||[<>]&?)(.*)", re.S)
NOTHING = {"/dev/null", "nul"}
FUSED = re.compile(r"((?:(?<=[<>])&|[^\s<>&;|()\d])\d*)(?=[<>]|&>)")       # `-<<EOF`, `done<a.txt`; одно число перед знаком — номер потока
HEREDOC = re.compile(r"(?<!<)<<(-?)\s*[\"'\\]?([^\s;&|<>()\"'\\]+)")
SPACED_FUNCTION = re.compile(r"(?<![\w.-])([\w.-]+)[ \t]+\(\)(?=\s*\{)")       # `f () {` — то же, что `f() {`
# строка в кавычках или знак после «\» · комментарий · любой другой знак
PIECE = re.compile(r"""("(?:\\.|[^"\\])*"|'[^']*'|`[^`]*`|\\.)|(?<![^\s;&|()])#[^\n]*|.""", re.S)
BACKTICKS = re.compile(r"^`")                                              # подстановка: внутри не судят, как и внутри скобок
CUT_SUBSTITUTION = re.compile(r'\$\([^()]*"$')                              # `"$(basename "$x")"`: кавычки внутри кавычек
OPENS = re.compile(r"\{|if|for|while|until|select|case|function|\S*\(\)\{")
CLOSES = re.compile(r"\}|fi|done|esac")
LEADS = re.compile(r"do|then|else|elif|!|time|\S*\)")                       # после них открывающее слово ещё возможно; `a)` — ветка case
EXEC_INPUT = re.compile(r"\s*exec\s[^\n]*<")                                # `exec < a.py`: ввод подан всем командам дальше


def without_heredocs(cmd: str) -> str:
    """Команда без текстов heredoc: слово «python» отдельной строкой такого текста — не вызов."""
    kept, ends = [], []
    for line in cmd.split("\n"):
        if ends:
            tabs, end = ends[0]
            if (line.lstrip("\t") if tabs else line) == end:
                ends.pop(0)
                kept.append(line)       # по этой строке pipelines узнаёт, что текст кончился
            continue
        kept.append(line)
        ends = HEREDOC.findall(line)
    return "\n".join(kept)


def outside_brackets(cmd: str) -> str:
    """Команда без того, что стоит в скобках: «;» в них сбила бы деление на звенья; скобка в комментарии — не скобка."""
    kept, depth = [], 0
    for piece in PIECE.finditer(cmd):
        text = piece[1]
        depth = max(0, depth - (piece[0] == ")"))
        if not depth:
            kept.append('"…"' if text and (BACKTICKS.search(text) or CUT_SUBSTITUTION.search(text)) else piece[0])
        if text and CUT_SUBSTITUTION.search(text):
            kept.append(" <…")      # где строка кончится, без разбора shell не узнать: эту команду считаем верной, дальше не судим
            break
        depth += piece[0] == "("
    return "".join(kept)


def nesting(link: str) -> int:
    """Сколько `{`, `if`, `case`, циклов и функций звено открывает; закрывает — число меньше нуля."""
    change = 0
    rest = iter(words(link))
    for word in rest:
        if OPENS.fullmatch(word):
            change += 1
            if word == "case":
                next((w for w in rest if w == "in"), "")     # `case $x in a) if …`: в той же строке стоит и первая ветка
        elif CLOSES.fullmatch(word):
            change -= 1
        elif not LEADS.fullmatch(word):
            break
    return change


def waits_for_program(link: str) -> str:
    """Python со своими ключами, если программу он ждёт со стандартного ввода; иначе пустая строка."""
    call: list[str] = []
    wrapped = skip = named = False
    rest = iter(words(link))
    for word in rest:
        redirect = REDIRECT.fullmatch(word)
        if redirect:
            target = redirect[3] or next(rest, "")
            if redirect[1].strip("0") == "" and redirect[2].startswith("<") and target.lower() not in NOTHING:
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
            elif wrapped and word in WRAPPER_VALUE_FLAGS:
                next(rest, "")
            elif not (wrapped and WRAPPER_ARGUMENT.fullmatch(word)):
                return ""
        elif word == "-":
            named = True
        elif word in VALUE_FLAGS or word.startswith(("-X", "-W")):
            call.append(word)
            skip = word in VALUE_FLAGS
        elif OWN_FLAGS.fullmatch(word):
            word = word.replace("i", "")    # с -i Python ждёт ввода и после программы: совет с этим ключом повис бы
            call += [word] if word != "-" else []
        else:               # файл, -c, -m либо ключ, после которого Python печатает своё и выходит
            return ""
    return " ".join(call)


def handle(event: dict, contour) -> dict | None:
    cmd = outside_brackets(without_heredocs(str((event.get("tool_input") or {}).get("command") or "")))
    cmd = SPACED_FUNCTION.sub(r"\1()", cmd)
    cmd = FUSED.sub(r"\1 ", cmd)      # знак ввода вплотную к слову shell отделяет сам: `python -<<EOF` — это `python - <<EOF`
    depth = 0
    for links in pipelines(cmd):
        _start, first = links[0]
        if EXEC_INPUT.match(first):
            break
        call = "" if depth else waits_for_program(first)    # следующим звеньям программу подаёт канал
        for _start, link in links:
            depth = max(0, depth + nesting(link))
        if call:
            return {"deny": (
                f"⛔ «{call}» ЗАПУЩЕН БЕЗ ПРОГРАММЫ. Python ждёт её со стандартного ввода, там ничего нет, и в Windows команда висит, "
                "пока не кончится срок; «< /dev/null» не помогает.\n"
                "Повтори одной из этих форм:\n"
                f"{call} C:/путь/к/программе.py\n"
                f"{call} -c \"print(1)\"\n"
                f"{call} - <<'EOF'\nтекст программы\nEOF")}
    return None
