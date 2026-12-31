#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ПРИЁМКА: вызов Python без программы получает отказ до запуска, а всякий вызов с программой проходит (карточка 895).

Испытуется scripts/hooks/python_stdin.py — прямо и через entry.py той же папки, как его зовёт Claude Code.

  ① программы нет: «python», «python -», с ключами, обёртками, присваиванием, «< /dev/null», в любой команде строки — отказ
  ② ВСТРЕЧНЫЙ: программа подана файлом, ключом, каналом, heredoc или «< файл» — молчит
  ③ ВСТРЕЧНЫЙ: Python назван, а не запущен, либо печатает своё и выходит — молчит
  ④ отказ называет вызов с его ключами, кроме -i, и печатает три формы; каждая из них проходит
  ⑤ команды во входе нет — молчит
  ⑦ границы, названные в документе: вызов в кавычках, скобках, if, цикле и функции, «$PY -», «python -i файл» — проходит;
     после `for((…))` с вводом снаружи, у `python ''` — лишний отказ
  ⑧ перебор форм со знаком ввода или вывода: обработчик судит их так же, как настоящий bash, где вместо Python стоит функция
  ⑥ через entry.py: отказ приходит ответом Claude Code; вызов с программой и та же команда в PowerShell — без ответа

    python bite-python-stdin.py [--break]       --break — после случаев нарочные поломки в копии обработчика

⛔ Живого контура не касается: команды — только текст. Bash исполняет одни формы ⑧, в каталоге стенда и без Python.
"""
from __future__ import annotations

import argparse
import json
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале

NAMED = os.environ.get("MEZO_SCRIPTS_ROOT")
SCRIPTS = (Path(NAMED) if NAMED else HERE.parents[1] / "scripts" if HERE.parent.name == "vnext"
           else HERE.parent / ".mezosync" / "scripts")
HOOKS = SCRIPTS / "hooks"
sys.path.insert(0, str(SCRIPTS))        # обработчик берёт разбор команды у соседа: hooks.pipe_output
# Строка настроек Claude Code зовёт входную программу так же: без оболочки, через runpy
START = [sys.executable, "-I", "-c", "import runpy,sys; runpy.run_path(sys.argv[1],run_name='__main__')"]

WAITS = (
    "python", "python -", "python -X utf8 -", "python -Xutf8 -u -", "python -uB", "py -3 -", "python3.14 -", "pythonw.exe -",
    "python - < /dev/null", "python < NUL", "python - </dev/null 2>&1", "python - > out.txt", "python - 2> err.txt a b", "python -i", "python -iu -",
    "C:/Python/python.exe -", '"C:/Program Files/Python/python.exe" -', "X=1 timeout 115 python -X utf8 -",
    "timeout -k 5 110 python -", "env python -", "cd C:/x && python -", "ls; python -", "python - | tail -3", "python -\nls",
    "cat > a.py <<EOF\nprint(1)\nEOF\npython -", "cat > a.txt <<EOF\nit's (\nEOF\npython -", "cat > a.txt <<'EOF'\nit's (\nEOF\npython -",
    "cat > a.txt <<END-1.2\nit's (\nEND-1.2\npython -", "cat > a.txt <<'==='\nit's (\n===\npython -", "f () { ls; }; python -", "ls # don't (\npython -", "python \\\n -X utf8 -", "cat > a.txt <<-EOF\n\tтекст\n\tEOF\npython -",
    "env X=1 python -", "MEZO_PIPE_GUARD=off python -", "timeout -s KILL 5 python -", "env -u PYTHONPATH python -",
    "cd x  # don't wait\npython -", "python  # пояснение", "x=$(date); python -", "for x in a b; do ls; done; python -", "exec python -", "exec > a.txt; python -",
    "python -< /dev/null", "python</dev/null", '"C:/Program Files/py.exe"</dev/null', "python ->o.txt", "python&>o.txt", "python 2> err.txt",
    "ls;2>err.txt python -", "while read x; do ls; done<a.txt; python -",
    # каждое слово перечней: обёртки, их ключи со значением, ключи Python
    "nohup python -", "time python -", "sudo python -", "winpty python -", "timeout --signal KILL 5 python -", "timeout --foreground 1.25m python -",
    "env --unset X python -", "env -C /x python -", "env --chdir /x python -", "pypy -", "python -W ignore -", "python -Wonce -", "python -Xfrozen_modules=off -",
    "python >> o.txt", "python <> /dev/null",
    # где кончается строка в кавычках, примечание, скобка, here-document; что закрывает `fi` и `esac`
    "cat <<< x\npython -", "cat <<E>o.txt\nit's (\nE\npython -", "cat <<A <<B\nit's (\nA\nB\npython -", 'echo "a \\" ( b"; python -', "echo '(a'; python -", "cat > a.txt <<E\n\tE\nit's (\nE\npython -",
    "x=`date`; python -", "echo \\(; python -", "ls # $(x \"\npython -", 'echo "(a"; python -', 'echo "$(echo \\"x\\")"; python -',
    "if ls; then ls; fi; python -", "case $x in a) ls;; esac; python -", "echo if; python -", "exec-it.sh < a.txt; python -",
)
GIVEN = (
    "python a.py", "python -X utf8 -W ignore a.py -", "python -c 1", "python -Ic ''", "python -m pytest", "python -X importtime -c 1",
    "python - <<'EOF'\nprint(1)\nEOF", "python -X utf8 - <<EOF\n1\nEOF", "python - <<-\"END\" a b\n1\n\tEND", "python <<< 'print(1)'",
    "echo 1 | python -", "cat a.py |\n python -", "python - < a.py", "python - a b <a.py", "python \\\n a.py", "python 2>/dev/null a.py",
    "./gen.sh |& python -", "cat a.py | (cd x && python -)", "cat a.py | { cd x; python -; }", "cat a.py | while read x; do cd $x; python -; done",
    'cat a.py | bash -c "sh -c \\"cd x; python -\\""', 'x="$(cat a.py | ssh host "cd x && python -")"',
    "python - \"$(cygpath -w \"$X\")\" <<'EOF'\nprint(1)\nEOF", "exec < a.py; python -",
    "python -<<'EOF'\nprint(1)\nEOF", "python -<<EOF 2>&1 | tail\n1\nEOF", "python -X utf8 -<<-EOF\n\t1\n\tEOF", "py -3.12 -<<EOF\n1\nEOF",
    "python -<<<'print(1)'", "python -<a.py", 'python -<"$F"', "python -u<a.py", "python -u -<a.py > out.txt", "python3.12<a.py", "python -O<a.py",
    "env -u HTTP_PROXY python -<a.py", "timeout 60 python -<a.py", "python 2>err.txt<a.py", "python >&2<a.py", "python &>o.txt<a.py", "exec<a.py; python -", "exec 0< a.py; python -",
)
NOT_RUN = (
    "which python", "command -v python", "echo python -", "grep -n python a.txt", "pip install python", "python-config --libs", "python/build.sh -",
    'PY="C:/Python314/python.exe"\n"$PY" a.py', "PY=python; $PY a.py",
    "cat > a.sh <<EOF\npython\nEOF", "cat <<-EOF\n\tpython -\n\tEOF\nls", 'git commit -m "x\npython\ny"', "ls | xargs python",
    "cat > a.sh <<'EOF'\npython -\nEOF", "git commit -m \"$(cat <<'EOF'\npython\nEOF\n)\"", "cat > a.sh <<'END-1.2'\npython\nEND-1.2",
    "cat > a.sh <<'==='\npython -\n===", "cat > a.sh <<КОНЕЦ!\npython -\nКОНЕЦ!",
    "timeout 5 ./gen.sh python -", "cat > a.sh <<E\n\tE\npython -\nE",
    "python --version", "python -V", "python -VV", "python3 -h", "py -0", "py -0p", "",
)
UNSEEN = (
    'bash -c "python -"', "sh -c 'python'", "(python -)", "( python - )", "{ python -; }", "x=$(python -)", "if python -; then ls; fi",
    "for x in 1 2; do python -; done", "while true; do python -; done", "$PY -", '"$PY" -', "python -i a.py",
    "(cd x && python -)", "x=$( python - )", "x=`cd y; python -`", "for x in a b\ndo\n  cd $x\n  python -\ndone",
    "for x in a b; do if ls; then ls; fi; python -; done", "f() { cd x; python -; }", "f(){ cd x; python -; }",
    "f () { cd x; python -; }", "f () {\n  cd x\n  python -\n}", "function f () { cd x; python -; }",
    "case $x in\n  a) if ls; then ls; fi; python -;;\nesac", "case $x in a) if ls; then ls; fi; python -;; esac",
    "until ls; do cd x; python -; done", "select x in a b; do cd x; python -; done", "build () { cd x; python -; }", "build(){ cd x; python -; }", "f  () { cd x; python -; }", "f (){ cd x; python -; }",
    "if a; then if b; then c; fi; python -; fi", "if a; then b; else if c; then d; fi; python -; fi", "if a; then b; elif { c; }; python -; then d; fi",
    "while ! { ls; }; do cd x; python -; done", "while time { ls; }; do cd x; python -; done", "echo 'a'; (python -)", "echo a#b; (python -)", "{ if ls; then ls; fi; python -; }",
    "command python -", "uv run python -", "! python -", "python - <a.py </dev/null", "python - {fd}<a.py", "x=$((1<<3))\npython -", 'cd "$(dirname "$0")"; python -',
    "exec 3<a.py; python -", "exec < /dev/null; python -", "function f() {\n ls\n}\npython -", "x=${y:-(}; python -", "ls # <<EOF\npython -",
    "cat > a.sh <<'E F'\nls\nE F\npython -", "python - < /dev/stdin", "python - <&0", "cat a.py | python - </dev/null", "python $OPTS -",
    "python -uX utf8 -", "py -V:3 -", "python --",
)
HELD = (        # лишний отказ, названный в документе: программа подана снаружи либо вызов не ждёт, а кончится ошибкой
    "for((i=0;i<1;i++)); do\n python -\ndone < a.py", "if((1)); then\n python -\nfi < a.py", "time -p {\n python -\n} < a.py",
    "coproc {\n python -\n} < a.py", "(\ncase a in\n a) ls;;\nesac\npython -\n) < a.py", "if ls; then exec < a.py; fi\npython -",
    "f () { exec < a.py; }; f; python -", "python - ${x:-(} < a.py", "python ''", "python -z", 'x="$(python -)"',
)
FORMS = "Повтори одной из этих форм:\n"
# ⑧: вызов × знак × с пробелом и без. Список команд автора полон ровно настолько, насколько он догадлив; что сделает команда, знает bash
CALLS = ("python", "python -", "python -u", "python -u -", "python -X utf8 -", "python3.12 -", "py -3 -", "python a.py", "python -c 1")
SIGNS = ("<a.py", "<'a.py'", '<"$F"', "<<<1", "<<EOF", "<<'EOF'", "<<-EOF", "</dev/null", ">o.txt", ">>o.txt", ">|o.txt", "2>&1", ">&2", "&>o.txt",
         "0<a.py", "00<a.py", "3<a.py", "3<a.py <a.py", "<>a.py", "<a.py>o.txt", ">o.txt<a.py", "2>&1<a.py", ">&2<a.py", "2>o.txt<a.py", "</dev/null>o.txt")
SHELL = r"""
F=a.py
python() {
  local word value=
  for word in "$@"; do
    if [ "$value" ]; then value=; continue; fi
    case "$word" in -) break ;; -X) value=1 ;; -c) echo given >&9; return ;; -*) ;; *) echo given >&9; return ;; esac
  done
  read -r word; case "$word" in ''|NOTHING) echo waits >&9 ;; *) echo given >&9 ;; esac
}
python3.12() { python "$@"; }
py() { python "$@"; }
while IFS= read -r -d '' form <&8; do echo "#" >&9; eval "$form" < nothing > /dev/null 2>&1; done 8< forms 9> verdicts
"""

FAILED: list[str] = []
SHOW = True             # на копии с поломкой случаи не печатаются: их провал — то, чего там ждут


def case(mark: str, title: str, ok: bool, detail: str) -> None:
    if not ok:
        FAILED.append(mark)
    if SHOW:
        print(f"{'✅' if ok else '🔴'} {mark} {title}\n   {detail}")


def bash() -> str:
    """Настоящий bash. В Windows первым в PATH бывает bash подсистемы Linux, поэтому там берём тот, что пришёл с git."""
    if os.name != "nt":
        return shutil.which("bash") or ""
    near_git = Path(shutil.which("git") or "").parents
    return next((str(up / at) for up in near_git for at in ("bin/bash.exe", "usr/bin/bash.exe") if (up / at).is_file()), "")


def ask_bash(stand: Path) -> dict[str, bool]:
    """Форма команды → ждёт ли в ней Python программу, по ответу bash. Форм, где имя слилось с числом (`python2>&1`), в ответе нет."""
    shell = bash()
    if not shell:
        mezo_stand.refuse("⛔ НЕ ЗАПУСТИЛАСЬ: на машине нет bash, случай ⑧ сличать не с чем")
    box = stand / "bash"
    box.mkdir()
    forms = [call + gap + sign + ("\n1\nEOF" if "EOF" in sign else "") for call in CALLS for sign in SIGNS for gap in ("", " ")]
    (box / "a.py").write_text("1\n", encoding="utf-8", newline="\n")
    (box / "nothing").write_text("NOTHING\n", encoding="utf-8", newline="\n")
    (box / "forms").write_bytes(b"".join(form.encode() + b"\0" for form in forms))
    (box / "ask.sh").write_text(SHELL, encoding="utf-8", newline="\n")
    subprocess.run([shell, "--noprofile", "--norc", "ask.sh"], cwd=box, check=True, timeout=300, stdin=subprocess.DEVNULL)
    said = [part.split() for part in (box / "verdicts").read_text(encoding="utf-8").split("#")[1:]]
    if len(said) != len(forms):
        mezo_stand.refuse(f"⛔ НЕ ИЗМЕРЕНО: bash ответил о {len(said)} формах из {len(forms)}")
    return {form: words == ["waits"] for form, words in zip(forms, said) if words}


def through_entry(contour: Path, handler: Path, cmd: str, tool: str = "Bash") -> dict:
    hooks = contour / ".mezosync" / "scripts" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    for name in ("entry.py", "pipe_output.py"):
        shutil.copy2(HOOKS / name, hooks)
    shutil.copy2(handler, hooks / "python_stdin.py")
    event = {"hook_event_name": "PreToolUse", "session_id": "chat-1", "cwd": ".", "tool_name": tool, "tool_input": {"command": cmd}}
    r = subprocess.run([*START, str(hooks / "entry.py")], input=json.dumps(event).encode(), capture_output=True, timeout=120,
                       env=mezo_stand.stand_env(contour))
    return json.loads(r.stdout or b"{}").get("hookSpecificOutput", {}) if r.returncode == 0 else {"код": r.returncode}


def judge(handler: Path, stand: Path, truth: dict[str, bool], entry: bool = True) -> list[str]:
    """Случаи на одном файле обработчика; отдаёт метки непрошедших. ⑥ запускает три программы, поломкам прочих случаев он не нужен."""
    FAILED.clear()
    module = runpy.run_path(str(handler))

    def ask(cmd: str) -> str:
        return (module["handle"]({"tool_input": {"command": cmd}}, stand) or {}).get("deny", "")

    def shown(lines: list[str]) -> str:
        return " · ".join(repr(line) for line in lines) or "таких нет"

    passed = [cmd for cmd in WAITS if not ask(cmd)]
    case("①", "программы нет — отказ до запуска", not passed, f"команд {len(WAITS)}; прошли зря: {shown(passed)}")
    held = [cmd for cmd in GIVEN if ask(cmd)]
    case("②", "ВСТРЕЧНЫЙ: программа подана — молчит", not held, f"команд {len(GIVEN)}; остановлены зря: {shown(held)}")
    held = [cmd for cmd in NOT_RUN if ask(cmd)]
    case("③", "ВСТРЕЧНЫЙ: Python назван, а не запущен, либо печатает своё и выходит — молчит", not held,
         f"команд {len(NOT_RUN)}; остановлены зря: {shown(held)}")

    wrong = []
    for cmd, call in {"cd C:/x; X=1 timeout 9 python -X utf8 -u - < /dev/null": "python -X utf8 -u",
                      '"C:/Program Files/py.exe" -3': '"C:/Program Files/py.exe" -3', "python -iu -i -": "python -u"}.items():
        head, _, tail = ask(cmd).partition(FORMS)
        by_file, by_key, by_text = (tail.split("\n", 2) + ["", "", ""])[:3]
        if not (f"«{call}»" in head and by_file.startswith(f"{call} C:/") and by_key.startswith(f"{call} -c ")
                and by_text.startswith(f"{call} - <<'EOF'\n") and by_text.endswith("\nEOF")):
            wrong.append(cmd)
        wrong += [form for form in (by_file, by_key, by_text) if ask(form)]
    case("④", "отказ называет вызов с его ключами и печатает три формы; каждая проходит", not wrong, f"не так: {shown(wrong)}")
    case("⑤", "команды во входе нет — молчит",
         not any(module["handle"](event, stand) for event in ({}, {"tool_input": {}}, {"tool_input": {"command": None}})),
         "непрочитанное — не повод запрещать")

    held = [cmd for cmd in UNSEEN if ask(cmd)]
    passed = [cmd for cmd in HELD if not ask(cmd)]
    case("⑦", "границы, названные в документе, верны: такой вызов проходит, а такой получает лишний отказ", not (held or passed),
         f"команд {len(UNSEEN)} и {len(HELD)}; остановлены: {shown(held)}; прошли: {shown(passed)}")

    wrong = [cmd for cmd, waits in truth.items() if bool(ask(cmd)) != waits]
    case("⑧", "формы со знаком ввода и вывода судятся так же, как их исполняет bash", bool(truth) and not wrong,
         f"форм {len(truth)}, без программы {sum(truth.values())}; судит иначе: {shown(wrong[:6])}")

    if not entry:
        return list(FAILED)
    contour = stand / "contour"
    refused, silent = through_entry(contour, handler, "python -"), through_entry(contour, handler, "python a.py")
    other = through_entry(contour, handler, "python -", "PowerShell")
    case("⑥", "через entry.py: отказ приходит ответом Claude Code; с программой и в PowerShell — без ответа",
         refused.get("permissionDecision") == "deny" and FORMS in refused.get("permissionDecisionReason", "") and silent == other == {},
         f"без программы — {refused.get('permissionDecision', 'пропущена')}; с программой — {silent or 'без ответа'}; PowerShell — {other or 'без ответа'}")
    return list(FAILED)


# что сломано · образец в python_stdin.py · замена · случай, который обязан не пройти
BREAKS = (
    ("пустое устройство принято за программу", 'NOTHING = {"/dev/null", "nul"}', "NOTHING = set()", "①"),
    ("NUL большими буквами не узнан", "target.lower() not in NOTHING", "target not in NOTHING", "①"),
    ("файл для вывода принят за программу", 'redirect[2].startswith("<") and target', "target", "①"),
    ("имя файла, стоящее после знака отдельно, не прочтено", 'redirect[3] or next(rest, "")', 'redirect[3] or "?"', "①"),
    ("обёртка перед Python прячет вызов", "                wrapped = True\n", '                return ""\n', "①"),
    ("ключи и срок обёртки прячут вызов", "elif not (wrapped and WRAPPER_ARGUMENT.fullmatch(word)):", "else:", "①"),
    ("присваивание перед Python прячет вызов", "PY=C:/Python/python.exe — не вызов\n                continue\n",
     "PY=C:/Python/python.exe — не вызов\n                return \"\"\n", "①"),
    ("присваивание пути к Python принято за вызов", "if ASSIGNMENT.match(word):", "if ASSIGNMENT.match(word) and not PYTHON.fullmatch(word):", "③"),
    ("номер версии в имени не узнан", r"w?[\d.]*(?:", "w?(?:", "①"),
    ("аргументы после «-» приняты за программу", "        elif named:         # после «-» идут аргументы программы\n            continue\n", "", "①"),
    ("ключи без значения приняты за программу", "elif OWN_FLAGS.fullmatch(word):", "elif False:", "①"),
    ("знак ввода вплотную к ключу принят за ключ", 'cmd = FUSED.sub(r"\\1 ", cmd)', "pass", "②"),
    ("ввод в другой поток принят за программу", 'redirect[1].strip("0") == "" and ', "", "⑧"),
    ("ввод в поток 0 не узнан", 'redirect[1].strip("0") == ""', 'redirect[1] == ""', "⑧"),
    ("поток 0, записанный двумя нулями, принят за другой", 'redirect[1].strip("0") == ""', 'redirect[1] in ("", "0")', "⑧"),
    ("команда делится на слова только по пробелам", 'cmd = FUSED.sub(r"\\1 ", cmd)', "pass", "⑧"),
    ("пустое устройство вплотную к ключу принято за программу", 'cmd = FUSED.sub(r"\\1 ", cmd)', "pass", "①"),
    ("номер потока отделён от знака и принят за программу", r"[^\s<>&;|()\d])\d*)", r"[^\s<>&;|()])\d*)", "①"),
    ("номер потока сразу после «;» принят за слово", r"[^\s<>&;|()\d]", r"[^\s<>&|()\d]", "①"),
    ("«&>» вплотную к слову не отделено", "(?=[<>]|&>)", "(?=[<>])", "①"),
    ("ввод сразу после «>&2» не прочтён", r"(?:(?<=[<>])&|[^\s<>&;|()\d])", r"(?:[^\s<>&;|()\d])", "②"),
    ("совет повторяет ключ -i, и напечатанная форма висит", 'word.replace("i", "")', "word", "④"),
    ("значение ключа обёртки принято за чужую программу", "elif wrapped and word in WRAPPER_VALUE_FLAGS:", "elif False:", "①"),
    ("присваивание после env прячет вызов", "if ASSIGNMENT.match(word):", "if not wrapped and ASSIGNMENT.match(word):", "①"),
    ("слово обхода, которого нет, действует", "        if call:\n", '        if call and "=off " not in cmd:\n', "①"),
    ("судится только первая команда строки", "    for links in pipelines(cmd):", "    for links in pipelines(cmd)[:1]:", "①"),
    ("heredoc не считается программой", '(<<<|<<-?|<>|>>|>\\||[<>]&?)', '(<>|>>|>\\||[<>]&?(?!<))', "②"),
    ("канал перед Python не считается программой", "    for links in pipelines(cmd):\n",
     "    for links in ([link] for line in pipelines(cmd) for link in line):\n", "②"),
    ("значение ключа -X принято за программу", "            skip = word in VALUE_FLAGS\n", "            skip = False\n", "④"),
    ("-c в связке ключей не узнан", "[^-cmhV?]+", "[^-mhV?]+", "②"),
    ("ключ -i принят за программу", "[^-cmhV?]+", "[^-cmhiV?]+", "①"),
    ("вызов в скобках остановлен", 'depth += piece[0] == "("', "depth += 0", "②"),
    ("закрывающая скобка не узнана: строка дальше не судится", 'depth - (piece[0] == ")")', "depth", "①"),
    ("вызов в { }, if и цикле остановлен", 'call = "" if depth else', "call =", "②"),
    ("вложенность звеньев после канала не считается", "        for _start, link in links:\n", "        for _start, link in links[:1]:\n", "②"),
    ("конец цикла не узнан: строка дальше не судится", "elif CLOSES.fullmatch(word):", "elif False:", "①"),
    ("if после do не узнан", 'r"do|then|', 'r"then|', "⑦"),
    ("функция и ветка case не узнаны", r"|time|\S*\)", "|time", "⑦"),
    ("ветка case в одной строке с ним не прочтена", 'if word == "case":', "if False:", "⑦"),
    ("ввод, поданный через exec, не узнан", "if EXEC_INPUT.match(first):", "if False:", "②"),
    ("exec без ввода принят за поданную программу", r"exec\s[^\n]*<", r"exec\s", "①"),
    ("функция «f(){» не узнана", r"|function|\S*\(\)\{", "|function", "⑦"),
    ("апостроф и скобка комментария прячут вызов", r"#[^\n]*|.", "#!|.", "①"),
    ("вызов в обратных кавычках остановлен", "BACKTICKS.search(text) or ", "", "⑦"),
    ("кавычки внутри «\"$(…)\"» приняты за конец строки", "if text and CUT_SUBSTITUTION.search(text):", "if False:", "②"),
    ("оборванная подстановка уносит с собой ввод команды", " or CUT_SUBSTITUTION.search(text)", "", "②"),
    ("heredoc после «\"$(… \"…\")\"» потерян", 'kept.append(" <…")', "pass", "②"),
    ("справка и версия приняты за вызов без программы", "[^-cmhV?]+", "[^-cm]+", "③"),
    ("перечень версий py -0 принят за вызов без программы", "-(?!0)", "-", "③"),
    ("апостроф и скобка в тексте heredoc прячут вызов", "without_heredocs(str((event", "str(str((event", "①"),
    ("метка heredoc в кавычках не узнана", r"""[\"'\\]?([^\s;""", r"""([^\s;""", "①"),
    ("метка heredoc с дефисом и точкой не узнана", r"""([^\s;&|<>()\"'\\]+)""", r"(\w+)(?![\w.-])", "①"),
    ("метка heredoc не из букв не узнана", r"""([^\s;&|<>()\"'\\]+)""", r"([\w.-]+)", "①"),
    ("функция «f () {» с пробелом не узнана", 'cmd = SPACED_FUNCTION.sub(r"\\1()", cmd)', "pass", "⑦"),
    ("конец heredoc с отступом не узнан", '(line.lstrip("\\t") if tabs else line)', "line", "①"),
    ("command -v принят за запуск", 'WRAPPERS = {"env", ', 'WRAPPERS = {"command", "env", ', "③"),
    ("слово python внутри имени принято за Python", "PYTHON.fullmatch(word)", "PYTHON.match(word)", "③"),
    ("ключи вызова в отказе потеряны", '    return " ".join(call)', '    return call[0] if call else ""', "④"),
    ("путь с пробелом в отказе без кавычек", """f'"{word}"' if " " in word else word""", "word", "④"),
    ("в отказе нет формы с heredoc", """ - <<'EOF'\\nтекст программы""", " -\\nтекст программы", "④"),
    ("обработчик не объявляет событие", 'EVENTS = {"PreToolUse": "Bash"}', 'EVENTS = {"PostToolUse": "Bash"}', "⑥"),
    ("останавливают и в PowerShell", 'EVENTS = {"PreToolUse": "Bash"}', 'EVENTS = {"PreToolUse": "Bash|PowerShell"}', "⑥"),
    ("команда, которой нет, роняет обработчик", '(event.get("tool_input") or {}).get("command") or ""', 'event["tool_input"]["command"]', "⑤"),
)


def breaks(handler: Path, stand: Path, truth: dict[str, bool]) -> int:
    global SHOW
    SHOW = False
    text, survived = handler.read_text(encoding="utf-8"), []
    for number, (name, old, new, expected) in enumerate(BREAKS):
        if text.count(old) != 1:
            print(f"🔴 НЕ ПОСТАВЛЕНА: {name} — образец найден {text.count(old)} раз")
            survived.append(name)
            continue
        folder = stand / f"break-{number}"
        folder.mkdir()
        (folder / handler.name).write_text(text.replace(old, new), encoding="utf-8")
        try:
            failed = judge(folder / handler.name, folder, truth, entry=expected == "⑥")
        except (KeyError, TypeError) as e:      # так падает обработчик, которому подали вход без команды; иное падение — беда приёмки
            failed = [expected] if expected == "⑤" else [f"упал: {type(e).__name__}"]
        if expected not in failed:
            survived.append(name)
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: {name} — ждали отказ случая {expected}, "
              f"не прошли: {', '.join(failed) or 'таких нет'}")
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {len(BREAKS) - len(survived)} из {len(BREAKS)}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else ""))
    return 1 if survived else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="приёмка отказа вызову Python без программы")
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки в копии обработчика")
    args = parser.parse_args()
    handler = HOOKS / "python_stdin.py"
    for need in (handler, HOOKS / "entry.py", HOOKS / "pipe_output.py"):
        if not need.is_file():
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет механизма — {need}")
    print(f"⚖️ испытуется: {handler}")
    stand = mezo_stand.new("bite-python-stdin-")
    truth = ask_bash(stand)
    failed = judge(handler, stand, truth)
    print("-" * 76)
    print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(failed)}" if failed else "✅ ПРИНЯТО: вызов Python без программы не запускается")
    return 1 if failed else breaks(handler, stand, truth) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
