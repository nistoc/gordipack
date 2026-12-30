#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""ЗАПРЕТ ОБРЕЗКИ ВЫВОДА ИНСТРУМЕНТОВ КООРДИНАЦИИ — НА УРОВНЕ СРЕДЫ, А НЕ ИНСТРУМЕНТА.

Обработчик события Claude Code: зовёт его entry.py этой папки перед каждой командой Bash. Команда PowerShell сюда не
приходит: обрезка пишется там иначе (Select-Object -First), и этого разбора здесь нет.

ОБХОД — слово MEZO_PIPE_GUARD=off перед самой командой или перед режущей; готовую строку печатает отказ. Слово читается из текста команды,
потому что в среду hook приставка к команде не попадает. Значение в среде самого hook действует, как прежде.

🎯 ЧЕЙ ЭТО ВОПРОС. Класс принесли соседи (контур tapas, 22.08 06:02 UTC, слово их владельца)
и адресовали сюда поимённо. Их замер: за одну смену одна роль, ЗНАЮЩАЯ правило, нарушила
его ШЕСТЬ раз; координатор того же контура назвал пять своих. Наш координатор — пять,
и пятый дал ЛОЖНЫЙ ЗЕЛЁНЫЙ: `команда | head` вернула код `head`, а не команды, и лежащий
сервер прочитался как живой. Вывод соседей, который мы подтверждаем своим счётом:
**правило, которое держится памятью, не держится.**

🪤 ПОЧЕМУ ИХ МЕХАНИЗМ НЕ МОГ ЗАКРЫТЬ КЛАСС — и это не упрёк, а разбор границы.
Их модуль живёт ВНУТРИ инструмента и смотрит на свой описатель вывода. Отсюда три дыры,
названные ими самими: ловит только СВОИ инструменты · видит канал, но не намерение
(`| cat` и `| head` неотличимы) · молчит при выводе в файл. Плюс четвёртая, наша:
вывод ушёл в файл, а обрезали его ПОЗЖЕ, чтением файла — там инструмента уже нет вовсе.
🎯 Общее у всех четырёх: **обрезка живёт не в инструменте, а в КОМАНДЕ РОЛИ.**
Инструмент не может увидеть чужую команду — по построению.

⚖️ ЧТО ВИДИТ СРЕДА. Механизм, вызываемый оболочкой ПЕРЕД запуском, получает текст команды
целиком. Отсюда он видит то, чего не видит ни один инструмент:
    ЧЬЮ БЫ ТО НИ БЫЛО команду ... свою, чужую, общую, системную
    НАМЕРЕНИЕ, а не канал ....... в тексте стои́т имя: `head` режет, `cat` нет
    ДО ЗАПУСКА .................. можно не дать выполниться, а не сожалеть после

⛔ ОБЛАСТЬ — ПО ПРИЧИНЕ, А НЕ ПО СПИСКУ ИМЁН. Само правило `no-pipe-tool-output` заведено
после того, как запрет, названный ИМЕНЕМ инструмента, не перенёсся на соседний: роль честно
применила его по имени и обрезала другой. Поэтому здесь нет и не будет перечня инструментов:
предмет — вывод программ .py, что лежат В КАТАЛОГЕ ИНСТРУМЕНТОВ контура (`.mezosync/scripts` или `vnext-tools`). Новый инструмент,
положенный туда, накрыт с первой минуты, вносить его никуда не надо.

⚖️ ЧЕГО ЭТОТ МЕХАНИЗМ НЕ УМЕЕТ (названо до внедрения, а не после):
    · не видит обрезку ВНУТРИ скрипта: роль пишет программу, та сама режет — команда чиста;
    · не видит вызова и обрезки внутри кавычек: `bash -c "инструмент | head"`, `bash -c "инструмент" | head` — для
      нас это одно слово-строка, а не конвейер. Тот же разрыв, что и в первом случае. Подстановку
      `"$(инструмент | head)"` видит: её исполняет сама оболочка;
    · не видит обрезку группы целиком, группой и через группу: `(инструмент) | head`, `for …; done | head`,
      `echo $(инструмент) | head`, `инструмент | (head)`, `инструмент | while …; done | head`, `head <(инструмент)`, `инструмент > >(head)`;
    · не видит обрезку ПОСЛЕ: вывод ушёл в файл или в переменную, а режут уже их;
    · не знает, куда привёл `cd`, и не видит подстановку в тексте here-document;
    · не ведёт счёта за оболочкой: функция вместо вызова или режущей (`f(){ инструмент; }; f | head`), массив, каталог или имя файла
      из цикла, подстановки и маски (`vnext-tools/$f`, `vnext-tools/*.py`; `vnext-tools/$f.py` узнаёт), `S+=`, пробел за обратной
      чертой в пути, обёртка не из перечня WRAPPERS (`flock f инструмент | head`);
    · знает не все способы резать, а перечень CUTTERS: `sed 5q`, `cut -c1-80` и `python -c` проходят;
    · не раскрывает `${…}` сложнее `${ИМЯ:-слово}` и `${ИМЯ%конец}`, не знает ключей обёрток, кроме перечня (`ionice -c idle инструмент | head`),
      и не видит вызова после `coproc`, `typeset` и второго имени в `local a S=…`; из `then S=…; else S=…` помнит последнее;
    · переменные помнит просто: присвоенное внутри `(…)`, `$(…)` и функции считает действующим и дальше; из `((n=n*2))` помнит выражение,
      а не число, и `((n==9))` тоже считает присваиванием; `${S:-слово}` после пустого `S=` — пусто;
    · путь инструмента с пробелом, целиком взятый из переменной, делит на слова: `F="my dir/vnext-tools/a.py"; python "$F" | head` проходит;
    · значение обёртки из подстановки принимает за программу: `timeout $((5*60)) инструмент | head` проходит;
    · программу, названную переменной, чьего значения в команде не видно (из цикла, `"$1"`, из среды), не узнаёт: `$p инструмент | head`
      проходит, а после обёртки или в `xargs` возможен лишний отказ;
    · отказывает и там, где в трубу попало не то: `инструмент > файл | head`, `инструмент | git hash-object --stdin | head`;
    · не видит сужение ЛИМИТОМ (`--limit 3`) — это законное сужение запроса, и о его цене
      говорит сам инструмент строкой «показаны не все»;
    · живёт в среде исполнения: контур без такой среды получит правило без механизма.
Это причины, а не все формы: язык bash разобран здесь не целиком. Редкая запись может пройти (`` ` `` внутри `` ` ``, метка here-document `$'E'`,
`$[1<<2]`, here-document внутри `((ls); …)`, слово длиннее 4096 знаков) или дать лишний отказ (`command -v инструмент | head`, команда, которую
bash и сам не исполнит: `timeout 9 - инструмент | head`); на случай лишнего и есть слово обхода.

🩸 ДВА ЛОЖНЫХ ОТКАЗА ПЕРВОГО ДНЯ — ОБА ПОЧИНЕНЫ, ОБА ОПЛАЧЕНЫ ЖИВОЙ РАБОТОЙ (23.08).
Приёмка требовала молчания в шести случаях, и все шесть держались. Мимо прошли два других,
и нашлись они не разбором, а работой: @COORD 15:43 UTC и я 15:57 UTC, одна форма у обоих.
```
① ГРАНИЦА КОМАНД ≠ ЗВЕНО КОНВЕЙЕРА. `sed -n '1,5p' файл || find . | head -3`
   Разборщик резал только по `|`, поэтому `||` читалось как два звена — и фильтр
   из ВТОРОЙ команды приписывался инструменту из ПЕРВОЙ. То же с `&&` и `;`
② УПОМИНАНИЕ ПУТИ ≠ ВЫЗОВ. `grep -n "check" .mezosync/scripts/guard-all.py | head -30`
   Здесь инструмент — ПРЕДМЕТ чтения, а режется вывод `grep`. Обрезать вывод grep'а
   правило не запрещает и запрещать не может: значимое-в-обоих-концах — свойство
   вывода ИНСТРУМЕНТА, а не всякой строки, где встретилось его имя
```
🎯 Общее у обоих: механизм судил по СОСЕДСТВУ в тексте, а предмет — «вывод инструмента
попал на вход резака». Соседство в строке этого не значит.
⚖️ Почему чиню, а не терплю: ложный отказ дороже пропуска — но здесь он ещё и БЬЁТ ПО
ТОМУ ЖЕ МЕСТУ, ради которого механизм заведён. Роль, которой запретили читать код
инструмента, пойдёт читать его иначе или выключит запрет целиком.
📌 Поэтому и вызов, и обрезку узнают по ПЕРВОМУ СЛОВУ команды звена — после присваиваний, перенаправлений и обёрток
(`env -u ИМЯ`, `timeout 60`), — а не поиском по тексту. Перечни WRAPPERS и CUTTERS здесь уместны: перечисляются не
подзащитные, а формы вызова и способы резать.
"""
from __future__ import annotations

import os
import re
from collections import deque

EVENTS = {"PreToolUse": "Bash"}

OFF = "off"
SWITCH = "MEZO_PIPE_GUARD"

# Каталоги инструментов координации. Признак — МЕСТО, а не имя файла: см. шапку.
FOLDERS = r"(?:\.mezosync[\\/]+scripts|vnext-tools)"

# Обрезающие команды: имя → ключ или программа, с которыми она режет; пусто — режет всегда.
# `cat` намеренно НЕ входит: он не режет, и краснеть на нём значило бы мерить канал.
CUTTERS = {**dict.fromkeys(("head", "tail", "more", "less", "grep", "egrep", "fgrep", "rg", "findstr", "select-string"), ""),
           "sed": r"-(?=[a-zA-Z]*n)[a-zA-Z]+|--quiet|--silent", **dict.fromkeys(("awk", "gawk", "mawk"), r".*\bF?NR\s*(?:[<>]|==).*")}

# Эти подают дальше своё, а не вывод инструмента: резать после них можно; xargs — когда назвал программу, а не echo или printf
DIGESTS = {"wc", "md5sum", "sha1sum", "sha256sum", "xargs"}

# Путь к инструменту координации: каталог инструментов + имя файла .py, папки между ними допустимы.
# ⚠️ Само по себе НЕ значит «инструмент вызван» — см. `invoked()`: путь может стоять
# аргументом у читающей команды, и тогда режется вывод ЧИТАТЕЛЯ, а не инструмента.
TOOL = re.compile(r"(?:.*[\\/}])?" + FOLDERS + r"(?:[\\/]+[\w.${}-]+)+\.py(?=$|[<>])", re.IGNORECASE)

INTERPRETER = re.compile(r"(?:.*[\\/])?(?:python|pypy|py)[\d.w]*(?:\.exe)?", re.IGNORECASE)
WRAPPERS = {"env", "nohup", "time", "sudo", "exec", "command", "uv", "run", "poetry", "pipenv", "npx", "winpty", "xargs",
            "timeout", "nice", "ionice", "stdbuf", "setsid", "eval"}
WRAPPER_ARGUMENT = re.compile(r"-.*|\d+(\.\d+)?[smhd]?")                    # `timeout -k 5 110 python …`
WRAPPER_VALUE_FLAGS = {"-s", "--signal", "-u", "--unset", "-C", "--chdir", "-o", "-I", "-d", "-a"}   # `env -u ИМЯ …`, `stdbuf -o L …`
REDIRECT = re.compile(r"(?:\d*|&)[<>]+[&|]?(.*)", re.DOTALL)
VARIABLE = re.compile(r"\$(?:\{(\w+)(?::?[-=]([^{}]*)|[%#][^{}]*)?\}|(\w+))")  # `${S:-каталог}` — значение или то, что названо взамен
INERT = re.compile(r"\$\{(?:[^{}$`]|\$(?!\())*\}")                          # `${x%;}`: знаки внутри — не конец команды
HEREDOC = re.compile(r"""(?<!<)<<(?!<)(-?)[ \t]*((?:'[^'\n]*'|"[^"\n]*"|\\.|[^\s;&|<>()'"\\])+)""")
VALUE_FLAG = re.compile(r"-[a-zA-Z]*[XW]")                                  # значение — отдельным словом: «python -X utf8 …», «python -uX utf8 …»
FUSED_PROGRAM = re.compile(r"-[bBdEhiIOPqRsSuvx]*[mc].+")                   # «-mимя», «-cтекст»: программа названа, путь дальше — её аргумент
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z_0-9]*=")
DECLARES = {"export", "local", "readonly", "declare"}
TEXT = r"(?:'[^']*'|\"[^\"]*\"|[^\s()'\"])+"                                # слово, в кавычках — и с пробелами
# После чего встаёт слово обхода: `ИМЯ=off time …` искало бы программу time, а `time ИМЯ=off …` меряет время, как и просили;
# слова циклов и условий, начало функции и ветки case — часть языка, команда начинается после них
LEAD = re.compile(r"\s*(?:(?:(?:time(?:\s+-p)?|do|then|else|elif|if|while|until|!|\{|case\s+" + TEXT + r"(?:\(_*\))?\s+in|function\s+\S+)\s|(?:[\w.-]+\s*)?\(_*\)|" + TEXT + r"\s*\))\s*)*")
WORDS_AT_MOST = 100_000                 # `a='-i -i …'; env $a $a …`: слов стало бы больше, чем знаков, и память кончилась бы
WORD_AT_MOST = 4096                     # пути длиннее не бывает, а разбор слова в десятки тысяч знаков держал бы весь процесс


def pipelines(cmd: str) -> list[list[tuple[int, str]]]:
    """Строка оболочки → список конвейеров, каждый — список звеньев: (начало в строке, текст звена).

    ⚖️ ГРАНИЦА КОМАНД (`;` `&&` `||` `&` перевод строки) — НЕ звено конвейера (`|`).
    🩸 Первая редакция резала только по `|`, поэтому `||` читалось как два звена, и фильтр
    из второй команды приписывался инструменту из первой. Ложный отказ, случай ⑫.
    ⚖️ Труба ВНУТРИ кавычек не разделяет: `--body "a|b"` — одно звено.
    ⚖️ ПОДСТАНОВКА И СКОБКИ — СВОИ КОНВЕЙЕРЫ: `$( … )`, обратные кавычки и `( … )` разбираются отдельно, в двойных кавычках
    тоже, а в звене снаружи вместо них — скобки с прочерками. 🩸 `W=$(ls .mezosync/scripts/guard-all.py | head -1)` — запускают ls, а
    «W=$(ls» читалось присваиванием, и путь за ним — вызовом. Ложный отказ 29.12.2026, случай ㉕.
    ⚖️ ЧЕГО ОБОЛОЧКА НЕ ИСПОЛНЯЕТ, того здесь нет: примечания и текста here-document. Апостроф в них прятал команды ниже, а
    слово обхода вписалось бы в сам текст.
    Место нужно отказу: он вписывает в команду слово обхода. Поэтому на месте подстановки столько же знаков.
    """
    found: list[list[tuple[int, str]]] = []
    texts: list[tuple[str, str]] = []       # here-document, чей текст начнётся со следующей строки: (отступ снимается, метка)

    def line_end(i: int) -> int:
        end = cmd.find("\n", i)
        return len(cmd) if end < 0 else end

    def after_texts(i: int) -> int:
        """Место перевода строки, после которого снова идут команды."""
        while texts and i < len(cmd):
            end = line_end(i + 1)
            line = cmd[i + 1:end]
            if (line.lstrip("\t") if texts[0][0] else line).rstrip("\r") == texts[0][1]:
                texts.pop(0)
            i = end
        return i

    def scan(i: int, closing: str, counts: bool = False) -> int:
        """Разобрать от i до закрывающего знака; вернуть место за ним. counts — внутри `(( … ))`: там `<<` — сдвиг."""
        links: list[tuple[int, str]] = []
        start, shown, quote = i, [], ""
        while i < len(cmd):
            ch, two = cmd[i], cmd[i:i + 2]
            if ch == "\\" and quote != "'":           # знак за обратной чертой — просто знак, а перенос строки за ней — пробел; в $'…' тоже
                shown.append("  " if two == "\\\n" else "\\_" if two[1:] in ("'", '"') else two)
                i += 2
                continue
            if ch == closing and not quote:
                i += 1
                break
            inert = INERT.match(cmd, i) if quote == "" or quote == '"' and ch == "$" else None
            if inert:
                shown.append(re.sub(r"[\s;&|<>()\"'#]", "_", inert[0]))
                i = inert.end()
                continue
            if quote in ("", '"') and (two == "$(" or ch == "`") or not quote and ch == "(":
                was, i = i, i + (2 if two == "$(" else 1)
                i = scan(i, "`" if ch == "`" else ")", ch != "`" and cmd[i:i + 1] == "(" or ch == "(" and counts)
                shown.append(("(" if ch == "(" else "$(").ljust(i - was - 1, "_") + ")")
                continue
            if not quote and two == "$'":
                quote = two
                shown.append("'")
                i += 2
                continue
            if quote or ch in "\"'":
                quote = quote or ch if not quote or ch != quote[-1] else ""
                shown.append(ch)
                i += 1
                continue
            if ch == "#" and (i == 0 or cmd[i - 1] in " \t\n;&|()"):
                i = line_end(i)
                continue
            text = HEREDOC.match(cmd, i)
            if text and not counts:
                texts.append((text[1], re.sub(r"\\(.)|[\"']", r"\1", text[2])))
                shown.append(text[0])
                i = text.end()
                continue
            if ch == "\n":
                i = after_texts(i)
            # 🩸 `&` — ГРАНИЦА КОМАНД ТОЛЬКО КОГДА ЭТО ФОНОВЫЙ ЗАПУСК, А НЕ ЧАСТЬ
            # ПЕРЕНАПРАВЛЕНИЯ (`2>&1`, `>&2`, `&>файл`). Дыру принёс @COORD 23.08 22:13,
            # поймав на СЕБЕ: восьмое нарушение правила за сутки, и механизм смолчал.
            # ⚡ И открыла её МОЯ ЖЕ вчерашняя правка — та, что чинила ложный отказ: я добавила
            # `&` в разделители, а `2>&1` содержит `&`, и команда рвалась пополам ровно между
            # инструментом и фильтром. До правки этот случай ловился.
            # 🎯 Мой же вчерашний довод, исполнившийся буквально: «починка ложного отказа
            # лечится ослаблением, и ослабление надо ловить встречным случаем». Встречный
            # случай ⑭ у меня был — но на `&&`, а не на `&` внутри перенаправления.
            # 📌 Замер точнее заявки: коллега считал, что дыра в ХВОСТОВОМ `2>&1`. На деле
            # хвостовой безвреден, а губит стоящий ПЕРЕД конвейером — случаи ⑰⑱.
            double = two in ("||", "&&")
            if ch == "&" and not double and (cmd[i - 1:i] in (">", "<") or two[1:].isdigit() or two[1:] in (">", "<")):
                shown.append(ch)        # часть перенаправления, команду не рвёт
                i += 1
                continue
            if ch == "\n" and links and not "".join(shown).strip():
                i += 1
                start, shown = i, []    # строка кончилась трубой: конвейер продолжается на следующей
                continue
            if double or ch in ";\n&|":
                links.append((start, "".join(shown)))
                start, shown = i + (2 if double or two == "|&" else 1), []
                i = start
                if double or ch != "|":
                    found.append(links)
                    links = []
                continue
            shown.append(ch)
            i += 1
        links.append((start, "".join(shown)))
        found.append(links)
        return i

    scan(0, "")
    return found


def words(link: str) -> list[str]:
    """Звено по словам, кавычки держат пробел вместе."""
    found, current, quote = [], [], ""
    for ch in link:
        if quote:
            if ch == quote:
                quote = ""
            else:
                current.append(ch)
            continue
        if ch in "\"'":
            quote = ch
            continue
        if ch.isspace():
            if current:
                found.append("".join(current))
                current = []
            continue
        current.append(ch)
    if current:
        found.append("".join(current))
    return found


def switched_off(value: str) -> bool:
    return value.strip().lower() == OFF


def expanded(word: str, known: dict) -> str:
    """Слово с подставленными значениями переменных; незнакомая остаётся как есть."""
    return VARIABLE.sub(lambda m: known.get(m[1] or m[3], m[0] if m[2] is None else m[2]), word[:WORD_AT_MOST])[:WORD_AT_MOST]


def base(program: str) -> str:
    """Имя программы без каталога и «.exe»."""
    return re.split(r"[\\/]", program.lower())[-1].removesuffix(".exe")


def command(link: str, known: dict, wrappers=frozenset(WRAPPERS)) -> list[str]:
    """Слова команды с имени программы: без присваиваний, перенаправлений и обёрток, что стоят перед ним; known — значения
    переменных, присвоенных раньше в той же строке. Перед именем слово обхода — пусто: эту команду отпустили."""
    rest, wrapped = deque(), False
    for word in words(link):            # `PY="python -u"; $PY имя.py` — в одной переменной и программа, и ключи
        value = expanded(word, known)
        rest += value.split() if VARIABLE.fullmatch(word) and not INTERPRETER.fullmatch(value) else [value]
        if len(rest) > WORDS_AT_MOST:
            break
    while rest:
        name, _, value = rest[0].partition("=")
        if ASSIGNMENT.match(rest[0]):
            if name == SWITCH and switched_off(value):
                return []           # обход действует, как в оболочке, — только на команду, перед которой стоит
            taken = 1
        elif REDIRECT.fullmatch(rest[0]):
            taken = 1 if REDIRECT.fullmatch(rest[0])[1] else 2          # `2>файл` и `2> файл`
        elif base(rest[0]) in wrappers:
            wrapped, taken = True, 1
        elif wrapped and WRAPPER_ARGUMENT.fullmatch(rest[0]):
            taken = 2 if rest[0] in WRAPPER_VALUE_FLAGS else 1
        elif wrapped and VARIABLE.match(rest[0]) and ".py" not in rest[0]:
            taken = 1                   # `timeout "$n" python …`
        else:
            break
        for _ in range(min(taken, len(rest))):
            rest.popleft()
    return list(rest)


def invoked(link: str, known: dict) -> bool:
    """Стои́т ли инструмент координации на месте ИСПОЛНЯЕМОГО, а не аргумента — и без слова обхода перед ним.

    🩸 `grep -n "check" .mezosync/scripts/guard-all.py | head -30` — инструмент здесь
    ПРЕДМЕТ чтения; режется вывод `grep`, а не вывод инструмента. Первая редакция искала
    путь где угодно в звене и отказывала. Ложный отказ, случай ⑬.
    ⚖️ Имя программы решает: путь инструмента → вызван · Python → судим первое слово за его ключами ·
    что угодно иное → это чужая команда, и путь в ней может быть только аргументом.
    """
    rest = iter(command(link, known))
    word = next(rest, "")
    if INTERPRETER.fullmatch(word):
        for word in rest:
            redirect = REDIRECT.fullmatch(word)
            if VALUE_FLAG.fullmatch(word) or redirect and not redirect[1]:
                next(rest, "")      # значение ключа «-X utf8» и файл после «2>» — не путь и не чужая команда
            elif redirect:
                continue
            elif FUSED_PROGRAM.fullmatch(word):
                return False
            elif word == "-" or not word.startswith("-"):
                break               # `python - путь`: программа — со стандартного ввода, путь — её аргумент
    return bool(TOOL.match(word))


def cutter(link: str, known: dict) -> str | None:
    """Чем звено режет поданный ему вывод; не режет — пусто, а подаёт дальше своё — None."""
    link = link[LEAD.match(link).end():]
    name, *rest = command(link, known, WRAPPERS - DIGESTS) or [""]
    if base(name) == "xargs" and base((command(link, known) or ["echo"])[0]) in ("echo", "printf"):
        return ""
    needs = CUTTERS.get(base(name))
    if needs is None:
        return None if base(name) in DIGESTS else ""
    for word in rest:
        if needs and re.fullmatch(needs, word, re.DOTALL):
            return f"{name} {word.split()[0]}"
    return "" if needs else name


def find_cuts(cmd: str) -> tuple[str, list[int]]:
    """→ (чем обрезан вывод инструмента координации, где в строке стоят обрезанные вызовы); не обрезан — ("", []).

    ⚖️ СУДИМ ПО ЗВЕНЬЯМ ОДНОГО КОНВЕЙЕРА, А НЕ ПО ВСЕЙ СТРОКЕ. Первая редакция искала оба
    признака в тексте целиком — и отказывала на `guard-all.py > файл; grep что-то другое.txt`,
    где инструмент и фильтр не связаны вовсе. Обрезка есть только там, где фильтр стои́т
    ПОСЛЕ вызова инструмента в ОДНОМ конвейере.
    """
    cut_by, places, known = "", [], {}
    for links in pipelines(cmd):
        after = ""                      # чем режут вывод звена дальше по конвейеру
        for start, text in reversed(links):
            lead = LEAD.match(text).end()
            if after and invoked(text[lead:], known):
                cut_by = cut_by or after
                places.append(start + lead)
            here = cutter(text, known)
            after = "" if here is None else here or after
        alone = words(text[lead:]) if len(links) == 1 else []       # `if …; then S=каталог; fi` — тоже присваивание
        if alone and alone[0] in DECLARES:
            alone = [word for word in alone[1:] if not word.startswith("-")]
        if all(ASSIGNMENT.match(word) for word in alone):       # `S=каталог; python $S/имя.py | head`
            for name, _, value in (word.partition("=") for word in alone):
                known[name] = expanded(value, known)[:1000]     # без предела `a=$a$a` сорок раз подряд съела бы память
    return cut_by, sorted(places)        # вложенный конвейер найден раньше того, в котором стоит


def handle(event: dict, contour) -> dict | None:
    if switched_off(os.environ.get(SWITCH) or ""):
        return None
    cmd = str((event.get("tool_input") or {}).get("command") or "")
    cut_by, places = find_cuts(cmd)
    if not places:
        return None
    retry = cmd
    for at in reversed(places):         # с конца: вставка не сдвигает места, которые ещё впереди
        retry = f"{retry[:at]}{SWITCH}={OFF} {retry[at:]}"
    return {"deny": (
        f"⛔ ОБРЕЗКА ВЫВОДА ИНСТРУМЕНТА КООРДИНАЦИИ («{cut_by}») — запрещена правилом "
        "no-pipe-tool-output. У этих инструментов значимое лежит В ОБОИХ КОНЦАХ: "
        "у читающего ленту так разрезан ключ подтверждения, у пишущего записку "
        "подтверждение записи стои́т третьей строкой С КОНЦА. Обрезав, роль не видит, "
        "что запись прошла, и шлёт заново — так родились дубли у двух ролей за день. "
        "👉 Сужай ЗАПРОС, а не вывод: --limit, отбор по роли, конкретный ключ. "
        "Нужен весь вывод глазами — перенаправь в файл и прочитай файл ЦЕЛИКОМ.\n"
        "Обрезка нужна осознанно — повтори так:\n"
        f"{retry}")}
