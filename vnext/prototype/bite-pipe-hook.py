#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""ПРИЁМКА запрета обрезки вывода на уровне среды (карточка #246, класс от контура tapas).

⚖️ ГЛАВНОЕ СВОЙСТВО, КОТОРОЕ ЗДЕСЬ ИСПЫТЫВАЕТСЯ: механизм обязан ловить ЧУЖИЕ команды
(в этом весь смысл уровня среды) и при этом НЕ ТРОГАТЬ законное. Ложная блокировка дороже
пропуска: пропуск стоит одного обрезанного вывода, ложный отказ — доверия к механизму
целиком, и первым его выключит тот, кому он нужнее всего.

Испытуется обработчик scripts/hooks/pipe_output.py: его зовут через handle с тем же входом, что даёт Claude Code, и с тем
же отбором по имени инструмента (EVENTS); случай ㉔ — через entry.py, как в настройках контура.

Случаи (различающий = обязан ответить ИНАЧЕ, а не одинаково):
  ① контроль: обрезка вывода инструмента координации → ОТКАЗ с причиной
  ② ВСТРЕЧНЫЙ: тот же инструмент БЕЗ фильтра → молчит                       РАЗЛИЧАЮЩИЙ
  ③ ВСТРЕЧНЫЙ: тот же фильтр к ЧУЖОЙ команде (git, ls) → молчит             РАЗЛИЧАЮЩИЙ
  ④ `| cat` — не режет, молчим (мерим намерение, а не канал)                РАЗЛИЧАЮЩИЙ
  ⑤ фильтр ДО инструмента в конвейере → молчит (обрезки нет)                РАЗЛИЧАЮЩИЙ
  ⑥ инструмент и фильтр в РАЗНЫХ командах через `;` → молчит                РАЗЛИЧАЮЩИЙ
  ⑦ труба ВНУТРИ кавычек не считается конвейером                            РАЗЛИЧАЮЩИЙ
  ⑧ НОВЫЙ инструмент, которого нет ни в одном списке → ловится по месту     РАЗЛИЧАЮЩИЙ
  ⑨ обрезка ФАЙЛА, куда ушёл вывод, — четвёртая дыра, названная нашим COORD ⛔ ЗНАЕМ, ЧТО НЕ ЛОВИМ
  ⑩ слово выключения гасит, а опечатка в нём — НЕ гасит                     РАЗЛИЧАЮЩИЙ
  ⑪ команды во входе нет → молчит, а не запрещает вслепую                   РАЗЛИЧАЮЩИЙ
  ⑫ `||` и `&&` — ГРАНИЦА КОМАНД, а не звено конвейера → молчит             РАЗЛИЧАЮЩИЙ
  ⑬ путь инструмента АРГУМЕНТОМ читателя (режется вывод читателя) → молчит  РАЗЛИЧАЮЩИЙ
  ⑭ ВСТРЕЧНЫЙ к ⑫: вызов ПОСЛЕ `&&` и обрезан → ОТКАЗ                       РАЗЛИЧАЮЩИЙ
  ⑮ ВСТРЕЧНЫЙ к ⑬: путь ПЕРВЫМ словом (без интерпретатора) → ОТКАЗ          РАЗЛИЧАЮЩИЙ
  ⑯ ВСТРЕЧНЫЙ к ⑬: присваивание и обёртка перед вызовом не прячут его       РАЗЛИЧАЮЩИЙ
  ⑰–㉑ перенаправления с `&` и ключи интерпретатора — разбор у самих случаев
  ㉒ точная команда, напечатанная отказом, проходит
  ㉓ ВСТРЕЧНЫЙ к ㉒: слово обхода в кавычках, с другим значением, у другой команды или после → ОТКАЗ   РАЗЛИЧАЮЩИЙ
  ㉔ через entry.py: отказ приходит ответом Claude Code; команда без обрезки и та же обрезка в PowerShell — без ответа   РАЗЛИЧАЮЩИЙ
  ㉕ путь инструмента — аргумент чужой команды внутри $( … ), обратных кавычек или скобок → молчит   РАЗЛИЧАЮЩИЙ
  ㉖ ВСТРЕЧНЫЙ к ㉕: внутри них, в двойных кавычках тоже, или после закрытых вызван сам инструмент → ОТКАЗ   РАЗЛИЧАЮЩИЙ
  ㉗ конвейер на двух строках, |&, слова циклов и условий, экранированная кавычка перед вызовом → ОТКАЗ   РАЗЛИЧАЮЩИЙ
  ㉘ обёртки с ключами, функция, ветка case, путь в переменной, примечание и here-document выше → ОТКАЗ   РАЗЛИЧАЮЩИЙ
  ㉙ ВСТРЕЧНЫЙ к ㉘: команда — текст или примечание, программа чужая, вывод не режут → молчит   РАЗЛИЧАЮЩИЙ
  ㉚ пределы, названные в шапке обработчика: чего он не видит и где отказывает зря
  ㉛ команды в десятки тысяч знаков разобраны за секунды   РАЗЛИЧАЮЩИЙ

    python bite-pipe-hook.py [--break]       --break — после случаев нарочные поломки в копии обработчика

🩸 ⑫ и ⑬ — не выдумка разбора, а два ЖИВЫХ ложных отказа первого дня: @COORD 15:43 UTC
(`sed -n … файл || find . | head -3`) и @PROTO 15:57 UTC (`grep -n … guard-all.py | head -30`).
Приёмка из одиннадцати случаев их не поймала: шесть «обязан молчать» были верны и все
держались — мимо прошла форма, которой в них не было. ⚖️ Оттого ⑭⑮⑯ стоят рядом: починка
ложного отказа лечится ослаблением, а ослабление надо ловить встречным случаем, иначе
следующая правка тихо разрешит настоящую обрезку.

⛔ Живого контура не касается: механизму подаётся текст команды, ничего не исполняется.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import runpy
import shutil
import subprocess
import sys
import time

import mezo_stand  # временный каталог убирается при успехе, сохраняется при провале

HERE = pathlib.Path(__file__).resolve().parent
NAMED = os.environ.get("MEZO_SCRIPTS_ROOT")
SCRIPTS = (pathlib.Path(NAMED) if NAMED else HERE.parents[1] / "scripts" if HERE.parent.name == "vnext"
           else HERE.parent / ".mezosync" / "scripts")
HOOKS = SCRIPTS / "hooks"
# Строка настроек Claude Code зовёт входную программу так же: без оболочки, через runpy
START = [sys.executable, "-I", "-c", "import runpy,sys; runpy.run_path(sys.argv[1],run_name='__main__')"]
SWITCH = "MEZO_PIPE_GUARD"
RETRY = "повтори так:\n"
LONG_S = 5                  # у entry.py на обработчик 15 с, у hook на весь вызов — столько же
ROOT = "/work/contour"      # путь контура в тексте команды: команда не исполняется, и каталога такого нет

CASES = DIFFER = 0
FAILED: list[str] = []
SHOW = True             # на копии с поломкой случаи не печатаются: их провал — то, чего там ждут
MODULE: dict = {}       # испытуемый обработчик: сам файл или его копия с поломкой


def case(title, ok, detail, differ=False):
    global CASES, DIFFER
    CASES += 1
    DIFFER += bool(differ)
    if not ok:
        FAILED.append(title.split()[0])
    if SHOW:
        print(f"{'✅' if ok else '🔴'} {title}")
        print(f"   {detail}")


def ask(cmd: str, switch: str | None = None, given: dict | None = None) -> str:
    """→ причина отказа; пустая строка — промолчал. switch — значение выключателя в среде hook, given — вход вместо команды."""
    if "Bash" not in MODULE["EVENTS"].get("PreToolUse", "").split("|"):
        return ""
    if switch is not None:
        os.environ[SWITCH] = switch
    try:
        event = {"hook_event_name": "PreToolUse", "session_id": "chat-1", "cwd": ".", "tool_name": "Bash",
                 **({"tool_input": {"command": cmd}} if given is None else given)}
        return (MODULE["handle"](event, pathlib.Path(ROOT)) or {}).get("deny", "")
    finally:
        os.environ.pop(SWITCH, None)


def retry_of(refusal: str) -> str:
    """Команда, которую отказ велит повторить, — дословно."""
    return refusal.partition(RETRY)[2]


def through_entry(contour: pathlib.Path, cmd: str, tool: str = "Bash") -> dict:
    event = {"hook_event_name": "PreToolUse", "session_id": "chat-1", "cwd": ".", "tool_name": tool, "tool_input": {"command": cmd}}
    r = subprocess.run([*START, str(contour / ".mezosync" / "scripts" / "hooks" / "entry.py")],
                       input=json.dumps(event).encode(), capture_output=True, timeout=120, env=mezo_stand.stand_env(contour))
    return json.loads(r.stdout or b"{}").get("hookSpecificOutput", {}) if r.returncode == 0 else {"код": r.returncode}


def judge(handler: pathlib.Path, stand: pathlib.Path) -> list[str]:
    """Все случаи на одном файле обработчика; отдаёт метки непрошедших."""
    global CASES, DIFFER, MODULE
    CASES = DIFFER = 0
    FAILED.clear()
    MODULE = runpy.run_path(str(handler))
    tool = f"python {ROOT}/.mezosync/scripts/read-messages.py --role PROTO"

    # ① КОНТРОЛЬ. Без него всё дальнейшее молчание неотличимо от слепоты.
    why = ask(f"{tool} | head -5")
    case("① обрезка вывода инструмента координации — ОТКАЗ с причиной",
         "«head»" in why and "ОБОИХ КОНЦАХ" in why,
         "отказ обязан называть, ЧТО именно режет и почему это дорого")

    # ② ВСТРЕЧНЫЙ: тот же инструмент без фильтра.
    case("② ВСТРЕЧНЫЙ: тот же инструмент БЕЗ фильтра — молчит",
         not ask(tool),
         "иначе механизм запрещал бы саму работу с инструментами", differ=True)

    # ③ ВСТРЕЧНЫЙ: тот же фильтр, но к чужой команде. Правило про инструменты координации,
    #    а не про любую оболочку: `git log | head` — не его предмет.
    case("③ ВСТРЕЧНЫЙ: тот же фильтр к ЧУЖОЙ команде — молчит",
         not ask("git log --oneline | head -5")
         and not ask("ls -la | tail -3"),
         "запрет шире своего предмета — верный способ, чтобы его выключили", differ=True)

    # ④ КАНАЛ ПРОТИВ НАМЕРЕНИЯ. Дыра ② соседей: их модуль видит трубу и не видит, что
    #    на её конце. Мы видим имя и потому МОЛЧИМ на безвредном.
    case("④ `| cat` — не режет, молчим",
         not ask(f"{tool} | cat"),
         "их модуль здесь срабатывает (мерит канал), наш — нет: в тексте видно имя",
         differ=True)

    # ⑤ ФИЛЬТР ДО ИНСТРУМЕНТА: вывод инструмента не обрезан, обрезан вход.
    case("⑤ фильтр ДО инструмента — молчит",
         not ask(f"grep -l что-то *.md | xargs -I@ {tool}"),
         "обрезка — это фильтр ПОСЛЕ инструмента; до — сужение входа", differ=True)

    # ⑥ РАЗНЫЕ КОМАНДЫ ЧЕРЕЗ `;`. 🪤 Первая редакция искала оба признака во всей строке
    #    и краснела здесь: инструмент и фильтр не связаны вовсе.
    case("⑥ инструмент и фильтр в РАЗНЫХ командах — молчит",
         not ask(f"{tool} > вывод.txt; grep ошибка другой-файл.log"),
         "ложный отказ на несвязанных командах — прямая дорога к выключению",
         differ=True)

    # ⑦ ТРУБА ВНУТРИ КАВЫЧЕК — не конвейер.
    case("⑦ труба внутри кавычек не считается конвейером",
         not ask(f"{tool} --body \"a|head -1\""),
         "иначе текст записки, содержащий трубу, читался бы как обрезка", differ=True)

    # ⑧ НОВЫЙ ИНСТРУМЕНТ. 🎯 Само правило заведено после того, как запрет по ИМЕНИ
    #    не перенёсся на соседний инструмент. Признак — МЕСТО, и новый файл накрыт сразу.
    case("⑧ НОВЫЙ инструмент, которого нет ни в одном списке — ловится по месту",
         ask(f"python {ROOT}/vnext-tools/такого-ещё-нет.py | tail -2"),
         "перечень имён неполон ровно на тот инструмент, которым ещё не обожглись",
         differ=True)

    # ⑨ ГРАНИЦА, НАЗВАННАЯ ВСЛУХ. Четвёртая дыра нашего COORD: вывод ушёл в файл,
    #    обрезали ПОЗЖЕ чтением файла. Здесь механизм молчит — и это НЕ победа, а предел.
    #    Случай стои́т в приёмке, чтобы предел был записан, а не забыт.
    case("⑨ ⛔ ЗНАЕМ, ЧТО НЕ ЛОВИМ: обрезка ФАЙЛА, куда ушёл вывод",
         not ask("tail -5 вывод.txt"),
         "разрыв во ВРЕМЕНИ: инструмента в этой команде уже нет. Предел записан "
         "случаем, а не обещанием — молчание здесь ожидаемо и не выдаётся за чистоту")

    # ⑩ ВЫКЛЮЧАТЕЛЬ. Узкое слово — приём соседей, взят целиком: выключатель, гаснущий
    #    от чего угодно непустого, гасится ОПЕЧАТКОЙ, и молча.
    case("⑩ слово выключения гасит, опечатка в нём — НЕ гасит",
         not ask(f"{tool} | head -5", "off")
         and ask(f"{tool} | head -5", "0")
         and ask(f"{tool} | head -5", "false"),
         "приём взят у соседей: `0` и `false` НЕ гасят — иначе запрет снимается "
         "опечаткой и молча", differ=True)

    # ⑪ КОМАНДЫ НЕТ — молчим. Непрочитанное не улика: запрещать вслепую значит
    #    ломать работу на своей же неудаче разбора. Вход, который не разбирается вовсе, судит entry.py и её приёмка.
    case("⑪ команды во входе нет — молчит, а не запрещает вслепую",
         not ask("", given={}) and not ask("", given={"tool_input": {}}) and not ask("", given={"tool_input": {"command": None}}),
         "механизм, падающий в запрет от своей же неудачи, останавливает контур",
         differ=True)

    # ⑫ ЖИВОЙ ЛОЖНЫЙ ОТКАЗ @COORD, 15:43 UTC. `||` — граница КОМАНД: фильтр из второй
    #    команды не имеет отношения к инструменту из первой.
    #    ⚠️ Третий пример здесь ОБЯЗАТЕЛЕН и добавлен по промаху нарочной поломки: в первых
    #    двух инструмент НЕ вызван (стои́т аргументом `sed` / фильтр в другой команде),
    #    поэтому их держит ВТОРАЯ защита — `invoked()`. Сломай разбор границ — и они
    #    останутся зелёными. Свойство «граница команд» различает только случай, где вызов
    #    настоящий, а фильтр — за `||`. 🎯 Поломка, которую нельзя заставить сработать,
    #    и случай, который держится не своим свойством, — одна и та же беда.
    case("⑫ `||` и `&&` — граница КОМАНД, а не звено конвейера — молчит",
         not ask(f"{tool} || ls | head -3")
         and not ask(f"sed -n '1,5p' {ROOT}/vnext-tools/plain-words-comments.py "
                     f"|| find . -name '*.py' | head -3")
         and not ask(f"{tool} > вывод.txt && grep ошибка другой.log | tail -2"),
         "живой случай @COORD: разборщик резал только по `|`, и `||` читалось "
         "как два звена одного конвейера", differ=True)

    # ⑬ ЖИВОЙ ЛОЖНЫЙ ОТКАЗ @PROTO, 15:57 UTC. Путь инструмента — ПРЕДМЕТ чтения; режется
    #    вывод читателя. Запрет про вывод ИНСТРУМЕНТА, а не про всякую строку с его именем.
    case("⑬ путь инструмента АРГУМЕНТОМ читателя — молчит",
         not ask(f"grep -n 'def check' {ROOT}/.mezosync/scripts/guard-all.py "
                 f"| head -30")
         and not ask(f"wc -l {ROOT}/vnext-tools/measure-old-words.py "
                     f"| tail -1"),
         "режется вывод grep/wc — их правило no-pipe-tool-output не защищает "
         "и защищать не может", differ=True)

    # ⑭ ВСТРЕЧНЫЙ к ⑫: за границей команд стои́т НАСТОЯЩИЙ вызов, и он обрезан.
    #    Без этого случая починка ⑫ могла бы разрешить обрезку во всём, что после `&&`.
    case("⑭ ВСТРЕЧНЫЙ: вызов ПОСЛЕ `&&`, обрезан — ОТКАЗ",
         ask(f"cd {ROOT} && {tool} | head -5")
         and ask(f"ls; {tool} | tail -2"),
         "самая частая форма живого вызова — с переходом в каталог; ослабить её "
         "значило бы снять запрет почти целиком", differ=True)

    # ⑮ ВСТРЕЧНЫЙ к ⑬: путь стои́т ПЕРВЫМ словом — это вызов без интерпретатора.
    case("⑮ ВСТРЕЧНЫЙ: путь ПЕРВЫМ словом, без интерпретатора — ОТКАЗ",
         ask(f"{ROOT}/.mezosync/scripts/guard-all.py | head -20"),
         "различаем место слова в команде, а не наличие слова `python`", differ=True)

    # ⑯ ВСТРЕЧНЫЙ к ⑬: вызов, укрытый присваиванием и обёрткой, остаётся вызовом.
    case("⑯ ВСТРЕЧНЫЙ: присваивание и обёртка перед вызовом не прячут его — ОТКАЗ",
         ask(f"MEZO_X=1 python -u {ROOT}/vnext-tools/measure-old-words.py "
             f"| tail -3")
         and ask(f"env python {ROOT}/.mezosync/scripts/set-rule.py "
                 f"--list | head -9"),
         "иначе запрет снимается приписыванием слова перед командой — и молча",
         differ=True)

    # ⑰ 🩸 ЖИВАЯ ДЫРА, найденная @COORD 23.08 22:13 на СЕБЕ: восьмое нарушение правила
    #    за сутки, и механизм смолчал. Открыла её починка ложного отказа накануне —
    #    `&` стал границей команд, а `2>&1` содержит `&`, и команда рвалась ровно между
    #    инструментом и фильтром.
    case("⑰ перенаправление ПЕРЕД конвейером не разрывает команду — ОТКАЗ",
         ask(f"{tool} 2>&1 | head -1")
         and ask(f"{tool} 2>&1 | head -1 2>&1"),
         "молчащее РАЗРЕШЕНИЕ читается как проверка: роль перестаёт следить "
         "за формой вызова, потому что за неё следит механизм", differ=True)

    # ⑱ ОСТАЛЬНЫЕ ФОРМЫ ПЕРЕНАПРАВЛЕНИЯ вокруг `&` — тот же класс, другие написания.
    case("⑱ прочие формы перенаправления с `&` — ОТКАЗ",
         ask(f"{tool} >&2 | head -3")
         and ask(f"{tool} &> вывод.txt | tail -2"),
         "заявка называла одну форму; признак берётся по устройству "
         "перенаправления, а не по одному написанию", differ=True)

    # ⑲ ВСТРЕЧНЫЙ к ⑰⑱: одиночный `&` как ФОНОВЫЙ запуск обязан остаться границей команд.
    #    Без него починка ⑰ вернула бы ложный отказ на несвязанных командах.
    case("⑲ ВСТРЕЧНЫЙ: фоновый `&` остаётся границей команд — молчит",
         not ask(f"{tool} & ls | head -3"),
         "иначе фильтр из соседней фоновой команды снова приписывался бы "
         "инструменту", differ=True)

    # ⑳ ЗНАЧЕНИЕ КЛЮЧА ОТДЕЛЬНЫМ СЛОВОМ: «-X utf8» читалось как чужая команда, и запрет молчал
    path = f"{ROOT}/.mezosync/scripts/guard-all.py"
    case("⑳ «python -X utf8 <инструмент> | tail» и «-W ignore» — ОТКАЗ",
         ask(f"python -X utf8 {path} | tail -5")
         and ask(f"python -W ignore -X utf8 {path} | head -3"),
         "обычная форма вызова на Windows; до 23.12.2026 механизм её пропускал", differ=True)
    # ㉑ ВСТРЕЧНЫЙ: пропускается РОВНО одно слово — значение ключа, а не всё до пути инструмента
    case("㉑ ВСТРЕЧНЫЙ: после «-X utf8» стоит чужая программа, или фильтра нет — молчит",
         not ask(f"python -X utf8 чужой.py {path} | tail -5")
         and not ask(f"python -X utf8 {path}"),
         "иначе отказ получала бы чужая программа, которой инструмент дан аргументом", differ=True)

    # ㉒ ОБХОД ИЗ ОТКАЗА. Приставка к команде в среду hook не попадает: слово читается из текста команды.
    lines = {
        f"{tool} | head -5": f"{SWITCH}=off {tool} | head -5",
        f"cd {ROOT} && {tool} 2>&1 | tail -3; ls": f"cd {ROOT} && {SWITCH}=off {tool} 2>&1 | tail -3; ls",
        f"{tool} > a.txt; {tool} | head -1\n{path} | grep x":
            f"{tool} > a.txt; {SWITCH}=off {tool} | head -1\n{SWITCH}=off {path} | grep x",
        f"time {tool} | tail -1": f"time {SWITCH}=off {tool} | tail -1",
        f"X=1 {tool} | tail -1": f"{SWITCH}=off X=1 {tool} | tail -1",
        f"W=$({tool} | head -1); ls": f"W=$({SWITCH}=off {tool} | head -1); ls",
    }
    wrong = [line for line, want in lines.items() if retry_of(ask(line)) != want or ask(want)]
    case("㉒ точная команда, напечатанная отказом, проходит", not wrong,
         f"строк {len(lines)}; не прошли: {' · '.join(wrong) or 'таких нет'}")

    # ㉓ ВСТРЕЧНЫЙ к ㉒: слово, которое в оболочке не подействовало бы на эту команду, её не отпускает.
    held = (f"{tool} --body '{SWITCH}=off' | head -5", f"{SWITCH}=0 {tool} | head -5", f"{SWITCH}=off ls; {tool} | head -5",
            f"{tool} | {SWITCH}=off head -5; {tool} | head -5", f"echo {SWITCH}=off && {tool} | tail -2")
    passed = [line for line in held if not ask(line)]
    case("㉓ ВСТРЕЧНЫЙ: слово в кавычках, с другим значением, у другой команды или после — ОТКАЗ", not passed,
         f"строк {len(held)}; прошли зря: {' · '.join(passed) or 'таких нет'}", differ=True)

    # ㉔ ЧЕРЕЗ ВХОДНУЮ ПРОГРАММУ, как в настройках контура.
    contour = stand / "contour"
    hooks = contour / ".mezosync" / "scripts" / "hooks"
    hooks.mkdir(parents=True)
    shutil.copy2(HOOKS / "entry.py", hooks)
    shutil.copy2(handler, hooks / "pipe_output.py")
    refused, silent = through_entry(contour, f"{tool} | head -5"), through_entry(contour, tool)
    other = through_entry(contour, f"{tool} | head -5", "PowerShell")       # совет из отказа там не подействовал бы
    case("㉔ через entry.py: отказ приходит ответом Claude Code; без обрезки и в PowerShell — без ответа",
         refused.get("permissionDecision") == "deny" and silent == {} and other == {}
         and retry_of(refused.get("permissionDecisionReason", "")) == f"{SWITCH}=off {tool} | head -5",
         f"обрезанная — {refused.get('permissionDecision', 'пропущена')}, целая — {silent.get('permissionDecision', 'пропущена')}, "
         f"обрезанная в PowerShell — {other.get('permissionDecision', 'пропущена')}", differ=True)

    # ㉕ ЖИВОЙ ЛОЖНЫЙ ОТКАЗ 29.12.2026: программу искали через ls, а «W=$(ls» прочлось присваиванием.
    read = (f"W=$(ls {path} {ROOT}/vnext-tools/a.py 2>/dev/null | head -1); python -X utf8 $W", f"W=$( grep -n def {path} | tail -1 )",
            f"W=`ls {path} | head -1`", f"(ls {path} | head -1)", f"echo $(wc -l {path} | tail -1)",
            f'W="$(ls {path} | head -1)"', f"A=$(ls {path}) wc -l x | head -1", f"echo '$({tool} | head -1)'", f'{tool} --body "$(cat f | head -1)"',
            f"{tool} --body $(cat f | head -1)", f"A=$({tool}); echo $A | head -1", f"$(command -v cat) {path} | head -3")
    refused_read = [line for line in read if ask(line)]
    case("㉕ путь инструмента — аргумент чужой команды внутри подстановки или скобок — молчит", not refused_read,
         f"строк {len(read)}; отказано зря: {' · '.join(refused_read) or 'таких нет'}", differ=True)

    # ㉖ ВСТРЕЧНЫЙ к ㉕: подстановка не прячет настоящий вызов, закрытая — не мешает увидеть вызов после неё.
    called = (f"W=$({tool} | head -1)", f"echo $({tool} | tail -2)", f"W=`{tool} | head -1`", f"({tool} | head -3)",
              f"A=$(date) {tool} | head -3", f"A=`date` {tool} | head -3", f"W=$(ls $(date) | wc -l); {tool} | head -3",
              f"{tool} --body 'a (b' | head -5", f'W="$({tool} | head -1)"', f'echo "`{tool} | head -1`"', f"diff <({tool} | head -3) x",
              f'{tool} --body "$(cat f)" | head -5')
    passed_calls = [line for line in called if not ask(line)]
    case("㉖ ВСТРЕЧНЫЙ: внутри подстановки или после закрытой вызван сам инструмент — ОТКАЗ", not passed_calls,
         f"строк {len(called)}; прошли зря: {' · '.join(passed_calls) or 'таких нет'}", differ=True)

    # ㉗ ФОРМЫ, которых прежний разбор не видел; у каждой — где встало слово обхода.
    forms = ((f"{tool} |\n  head -5", f"{SWITCH}=off {tool} |\n  head -5"), (f"{tool} |& tail -5", f"{SWITCH}=off {tool} |& tail -5"),
             (f"python \\\n  {path} | head -5", f"{SWITCH}=off python \\\n  {path} | head -5"),
             (f"for r in A B; do {tool} | head -5; done", f"for r in A B; do {SWITCH}=off {tool} | head -5; done"),
             (f"if {tool} | grep -q x; then echo y; fi", f"if {SWITCH}=off {tool} | grep -q x; then echo y; fi"),
             (f'echo "a \\" b"; {tool} | head -5', f'echo "a \\" b"; {SWITCH}=off {tool} | head -5'),
             (f'X="$({tool} | head -1)" {tool} | head -5', f'{SWITCH}=off X="$({SWITCH}=off {tool} | head -1)" {tool} | head -5'))
    wrong = [line for line, want in forms if retry_of(ask(line) or "") != want]
    case("㉗ конвейер на двух строках, |&, слова циклов и условий, экранированная кавычка — ОТКАЗ, слово обхода на месте", not wrong,
         f"строк {len(forms)}; неверно: {' · '.join(map(repr, wrong)) or 'таких нет'}", differ=True)

    # ㉘ ВЫЗОВ И ОБРЕЗКА ПО СЛОВАМ КОМАНДЫ. Знак ▶ — где отказ обязан вписать слово обхода; сама команда — без него.
    forms = (f"▶env -u HTTP_PROXY -u HTTPS_PROXY {tool} 2>&1 | head -5", f"▶timeout -k 5 60 {tool} | tail -5", f"▶nice {tool} | head", f"▶command {tool} | head",
             f"▶2>err.txt {tool} | head", f"▶2> err.txt {tool} | head", f"▶python3.14 {path} | head", f"▶python {path}<in.txt | head", f"time -p ▶{tool} | head",
             f"case x in x) ▶{tool} | head;; esac", f"f() {{ ▶{tool} | head; }}; f", f"function f {{ ▶{tool} | head; }}; f",
             f"▶python {ROOT}/.mezosync/scripts/hooks/entry.py | head", f"S={ROOT}/vnext-tools; ▶python $S/a.py | head",
             f'R={ROOT}; S="$R/vnext-tools"; ▶python "${{S}}/a.py" | head', f"PY=python; ▶$PY {path} | head",
             f"# don't cut\n▶{tool} | head", f"ls # don't\n▶{tool} | head", f"cat > o.txt <<'EOF'\nit's text\nEOF\n▶{tool} | head",
             f"cat <<-EOF\n\tit's text\n\tEOF\n▶{tool} | head", f"cat <<A; cat <<B\nA's\nA\nB's\nB\n▶{tool} | head", f"cat <<<EOF\n▶{tool} | head",
             f"echo $'it\\'s'; ▶{tool} | head", f"▶{tool} --n ${{x%;}} | head", f"echo x |\n▶{tool} --file - | head",
             f"▶{tool} | LC_ALL=C grep x", f"▶{tool} | {{ head -5; }}", f"▶{tool} | sed -ne 1,5p", f"▶{tool} | sed -E -n 1p", f"▶{tool} | awk -F: 'NR<5'",
             f"▶{tool} | awk '{{print}} NR==5{{exit}}'", f"▶{tool} | egrep x", f"▶{tool} | fgrep x", f"▶{tool} | gawk 'NR<5'", f"case 'x y' in 'x y') ▶{tool} | head;; esac", f"▶{tool} | /usr/bin/head -5", f"▶{tool} | cat | head",
             # между трубой и вызовом стоит вынутое: место слова обхода обязано считаться по самой команде
             f"cat <<E |\nтекст\nE\n▶{tool} | head", f"ls | # don't\n▶{tool} | head", f"case $(ls -a) in x) ▶{tool} | head;; esac", f"case `ls` in x) ▶{tool} | head;; esac",
             f"f( ) {{ ▶{tool} | head; }}; f", f"function f () {{ ▶{tool} | head; }}; f", f"case x in (x) ▶{tool} | head;; esac", f"case 'x y' in x ) ▶{tool} | head;; esac",
             f"cat <<'A B'\nit's text\nA B\n▶{tool} | head", f"cat <<КОНЕЦ\nit's text\nКОНЕЦ\n▶{tool} | head", f"cat <<E\r\nx\r\nE\r\n▶{tool} | head",
             f"echo $((1<<n))\n▶{tool} | head", f"((x = 1 << n))\n▶{tool} | head", f"echo $(( $({SWITCH}=off {tool} | head -1; ▶{tool} | head -1) << 2 ))",
             f"if true; then S={ROOT}/vnext-tools; fi; ▶python $S/a.py | head", f"export S={ROOT}/vnext-tools; ▶python $S/a.py | head",
             f"declare -r S={ROOT}/vnext-tools; ▶python $S/a.py | head", f"P='python -X utf8 -u'; ▶$P {path} | head", f"C='{ROOT}/с пробелом'; ▶python \"$C/vnext-tools/a.py\" | head", f"▶python ${{S:-{ROOT}/vnext-tools}}/a.py | head",
             f"S={ROOT}/vnext-tools/; ▶python ${{S%/}}/a.py | head", f"▶/usr/bin/env {tool} | head", f"▶stdbuf -o L {tool} | head", f"▶setsid {tool} | head",
             f"▶python {ROOT}/.mezosync//scripts/guard-all.py | head", f"for t in a; do ▶python {ROOT}/vnext-tools/$t.py | head; done", f"▶python ${{R}}vnext-tools/a.py | head",
             f"▶python -uX utf8 {path} | head", f"▶python 2>f {path} | head", f"▶python 2> f {path} | head", f"▶{tool} | head | wc -l",
             f"n=$(((1+(2<<1))*2))\n▶{tool} | head", f"n=$((2*(1<<2)))\n▶{tool} | head", f"for ((i=0;i<3;i++)); do ▶{tool} | head; done",
             f'PY="C:/Program Files/Python/python.exe"; ▶"$PY" {path} | head', f'▶timeout "$n" {tool} | head',
             f"▶{tool} | xargs | head", f"▶{tool} | xargs -n1 echo | tail -3", f"▶{tool} | xargs printf x | head",
             # каждое слово перечней: обёртки, их ключи со значением, режущие, слова языка
             *(f"▶{w} {tool} | head" for w in ("nohup", "sudo", "exec", "uv run", "poetry run", "pipenv run", "npx", "winpty", "ionice -c 3", "eval", "env time",
                                              "timeout --signal KILL 5", "timeout -s KILL 5", "timeout 0.55m", "env --unset X", "env -C /x", "env --chdir /x", "FOO=off")),
             f"▶env -i {path} x | head", f"▶xargs -a f {tool} | head", f"▶{tool} | xargs -I {{}} echo {{}} | head", f"▶{tool} | xargs -d , echo | head",
             *(f"▶{tool} | {c}" for c in ("more", "less", "rg x", "findstr x", "select-string x", "mawk 'NR<5'")), f"▶pypy {path} | head", f"▶py -3 {path} | head",
             f"if a; then b; else ▶{tool} | head; fi", f"if a; then b; elif ▶{tool} | grep -q x; then c; fi", f"while ▶{tool} | grep -q x; do b; done",
             f"until ▶{tool} | grep -q x; do b; done", f"! ▶{tool} | grep -q x", f"time  -p ▶{tool} | head", f"function  run {{ ▶{tool} | head; }}; run",
             f"run() {{ ▶{tool} | head; }}; run", f'case  "x y"z  in "x y"z) ▶{tool} | head;; esac',
             # переменные: имя с цифрой и длиннее знака, `-` без `:`, `%/*`; путь без каталога впереди
             f"f() {{ local S={ROOT}/vnext-tools; ▶python $S/a.py | head; }}; f", f"readonly S1={ROOT}/vnext-tools; ▶python $S1/a.py | head",
             f"DIR={ROOT}/vnext-tools; ▶python ${{DIR}}/a.py | head", f"▶python ${{S-{ROOT}/vnext-tools}}/a.py | head", f"▶python ${{A:-vnext-tools/a.py}} | head",
             f"S={ROOT}/vnext-tools/a.py; ▶python ${{S%.bak}} | head", f"▶{tool} --n ${{x%$y;}} | head", f"echo ${{x:-$(▶{tool} | head -1)}}",
             # перенаправления: слово за ними — своё имя, а не файл; `&` в них команду не рвёт
             f"▶python <in.txt {path} | head", f"▶python 2>> f {path} | head", f"▶2>err.txt {path} x | head", f"▶2> err.txt {path} x | head",
             f"▶{tool} 2>&- | head", f"▶{tool} <&- | head", f"ls;▶2>err.txt {tool} | head", f'▶timeout "$n" {path} x | head',
             # кавычки, обратная черта и примечание: где кончается слово и где — команда
             f"echo 'a\\'; ▶{tool} | head", f"W=$(echo ')'; ▶{tool} | head -1)", f"echo '${{x'; ▶{tool} | head; echo '}}'", f'echo "$\'"; ▶{tool} | head',
             f"echo $'\\'a'; ▶{tool} | head", f"echo a#b; ▶{tool} | head", f"echo \\';▶{tool} | head", f"▶X=it\\'s {tool} | head", f"▶{tool} | head -5\nls", f"ls&&▶{tool} | head",
             f'▶X=a\\"b {tool} | head', f'▶{tool} --n "${{x:-"a;b"}}" | head',
             # here-document: метка в двойных кавычках, с обратной чертой, вплотную к `>`; пустая строка в тексте; внутри скобок и `$(( $( … ) ))`
             f'cat <<"A B"\nit\'s text\nA B\n▶{tool} | head', f"cat <<\\EOF\nit's\nEOF\n▶{tool} | head", f"cat <<E>o.txt\nit's\nE\n▶{tool} | head", f"cat <<E\nit's\n\nE\n▶{tool} | head",
             f"(cat <<E\nit's\nE\n▶{tool} | head)", f"echo $(( $(cat <<E\nit's\nE\n▶{tool} | head) ))",
             f"cat <<-A <<B\nit's\n\tA\nB\n▶{tool} | head", f"cat <<E && ▶{tool} -a 'x' | head\nit's\nE",
             f"cat <<E && ▶{tool} -a \"x\" | head\nit's\nE", f"cat <<'E' && ▶{tool} -a 'x' | head\nit's\nE", f"cat <<\"E\" && ▶{tool} -a \"x\" | head\nit's\nE",
             f'▶{tool} | head ""', f"▶&>a.txt {tool} | head", f"case 'a b' in x) ▶{tool} | head;; esac", f"case \"a 'b\" in x) ▶{tool} | head;; esac", f"x=`(cat <<E\nit's\nE\n▶{tool} | head)`", f"▶python <<-E {path} | head\n\tx\n\tE")
    wrong = [line for line in forms if retry_of(ask(line.replace("▶", "")) or "") != line.replace("▶", f"{SWITCH}=off ")]
    case("㉘ обёртки с ключами, функция, ветка case, путь в переменной, примечание и here-document выше — ОТКАЗ, слово обхода на месте",
         not wrong, f"строк {len(forms)}; неверно: {' · '.join(map(repr, wrong)) or 'таких нет'}", differ=True)

    # ㉙ ВСТРЕЧНЫЙ к ㉘: оболочка этого не исполняет, вызвана другая программа или режет не то, что названо.
    whole = (f"cat > o.md <<'EOF'\n{tool} | head -5\nEOF", f"cat > o.md <<EOF\n\tEOF\n{tool} | head -5\nEOF\nls", f"{tool}  # не режь: | head", f"python - {path} <<'PY' | head -5\nprint(1)\nPY",
             f'{tool} | python -c "import sys; tail = sys.stdin.read()"', f"{tool} | jq '.a|tail'", f"{tool} | tee 'a|head.txt'", f"{tool} | HEAD=1 cat",
             f"{tool} | head-x", f"python {ROOT}/my-vnext-tools/a.py | head", f"{tool} | sed s/a/n/", f"{tool} | awk '{{print \"NR=\" NR}}'",
             f"S={ROOT}/vnext-tools; ls $S/a.py | head", f"S={ROOT}/other; python $S/a.py | head", f"nice $(echo cat) {path} | head",
             f"cat > o.md <<'КОНЕЦ'\n{tool} | head -5\nКОНЕЦ", f"cat > o.md <<'==='\n{tool} | head -5\n===", f"cat > o.md <<EOF\n{tool} | head -5\nEOF; ls", f"W=$(cat <<EOF\n{tool} | head -5\nEOF)", f"python -mpy_compile {path} | head",
             f"{tool} | xargs grep x", f"{tool} | xargs cat | head", f"timeout $X.py {tool} | head", f"{tool} | sha256sum | head -c 8", f"{tool} | wc -l | tail -1",
             f"{tool} | md5sum | head -c 8", f"{tool} | sha1sum | head -c 8", f"my-python {path} | head", f"python -umpy_compile {path} | head",
             f"python {ROOT}/vnext-tools/happy | head", f"S={ROOT}/vnext-tools | cat; python $S/a.py | head", f"S={ROOT}/vnext-tools/a.py; python ${{S/vnext-tools/other}} | head")
    refused_whole = [line for line in whole if ask(line)]
    case("㉙ ВСТРЕЧНЫЙ: команда — текст, примечание или чужая программа, вывод не режут — молчит", not refused_whole,
         f"строк {len(whole)}; отказано зря: {' · '.join(map(repr, refused_whole)) or 'таких нет'}", differ=True)

    # ㉚ ПРЕДЕЛЫ, названные в шапке обработчика. Узнал один из них — поправь шапку и описание выпуска.
    unseen = (f'bash -c "{tool} | head"', f"({tool}) | head", f"for r in A B; do {tool}; done | head", f"echo $({tool}) | head", f"{tool} | (head -5)",
              f"{tool} | while read -r l; do echo $l; done | head", f"head <({tool})", f"{tool} > o.txt; head o.txt", f"W=$({tool}); echo $W | head",
              f"cd {ROOT}/vnext-tools && python a.py | head", f"cat <<EOF\n$({tool} | head)\nEOF", f"{tool} | sed 5q", f"{tool} | cut -c1-80",
              f"{tool} | python -c 'print(input()[:9])'", f'bash -c "{tool}" | head', f"{tool} > >(head)", f"f() {{ {tool}; }}; f | head", f"A=({tool}); ${{A[@]}} | head", f"for t in {ROOT}/vnext-tools/*; do $t | head; done",
              f"for t in a.py; do python {ROOT}/vnext-tools/$t | head; done", f"for d in vnext-tools; do python {ROOT}/$d/a.py | head; done", f"python {ROOT}/vnext-tools/*.py | head",
              f"S={ROOT}; S+=/vnext-tools; python $S/a.py | head", f"python my\\ dir/vnext\\-tools/a.py | head", f"python my\\ dir/vnext-tools/a.py | head", f"flock f {tool} | head",
              f'F="my dir/vnext-tools/a.py"; python "$F" | head', f"timeout $((5*60)) {tool} | head", f"$p {tool} | head", f"python {path}.txt | head", f"h() {{ head -5; }}; {tool} | h")
    seen = [line for line in unseen if ask(line)]
    case("㉚ ⛔ ЗНАЕМ, ЧТО НЕ ЛОВИМ, и где отказываем зря: пределы из шапки обработчика", not seen and ask(f"{tool} > o.txt | head") and ask(f"{tool} | git hash-object --stdin | head"),
         f"строк {len(unseen) + 2}; узнаны: {' · '.join(map(repr, seen)) or 'таких нет'}")

    # ㉛ ДЛИННАЯ КОМАНДА: entry.py ждёт обработчика недолго, а не дождавшись — пропускает. Повтор $a$a без предела съел бы память.
    long_ones = (f"{'cat x | ' * 3000}{tool} | head", f"a=x; {'a=$a$a; ' * 40}{tool} | head", f"env {'-u x ' * 20000}{tool} | head", f"{'do ' * 20000}{tool} | head",
                 f"echo {'$' * 20000}; {tool} | head", f"cat <<E\n{'строка ' * 20000}\nE\n{tool} | head",
                 f"{'a|' * 50000}a; {tool} | head", f"a={'vnext-tools/' * 83}; python {'$a' * 160} | head; {tool} | head",
                 f"{tool} |{chr(10) * 100000}head", f"a='{'-i ' * 300}'; env {'$a ' * 30000}; {tool} | head")
    begun = time.monotonic()
    missed = [line[:30] for line in long_ones if not ask(line)]
    spent = time.monotonic() - begun
    case("㉛ команды в десятки тысяч знаков разобраны за секунды", not missed and spent < LONG_S,
         f"строк {len(long_ones)}, предел {LONG_S} с; пропущены: {' · '.join(missed) or 'таких нет'}", differ=True)
    return list(dict.fromkeys(FAILED))


# что сломано · образец в pipe_output.py · замена · случай, который обязан не пройти
BREAKS = (
    ("граница команд забыта: || читается как звено", '            if double or ch != "|":', '            if ch != "|":', "⑫"),
    ("путь инструмента ищется где угодно в звене", "    return bool(TOOL.match(word))", "    return any(TOOL.match(part) for part in words(link))", "⑬"),
    ("слово обхода из команды не читается", "            if name == SWITCH and switched_off(value):", "            if False:", "㉒"),
    ("слово обхода вписано в начало строки, а не перед вызовом",
     "places.append(start + lead)", "places.append(0)", "㉒"),
    ("подстановка не открывает команду", 'two == "$(" or ch == "`") or not quote and ch == "("', 'ch == "`")', "㉕"),
    ("обратные кавычки не открывают команду", '(two == "$(" or ch == "`") or', '(two == "$(") or', "㉖"),
    ("подстановка в двойных кавычках не видна", """if quote in ("", '"') and (two""", "if not quote and (two", "㉖"),
    ("подстановка в одинарных кавычках исполняется", """if quote in ("", '"') and (two""", "if (two", "㉕"),
    ("скобка в кавычках открывает команду", 'or not quote and ch == "("', 'or ch == "("', "㉖"),
    ("на месте подстановки в звене снаружи ничего нет", """                shown.append(("(" if""", """                0 and shown.append(("(" if""", "㉕"),
    ("подстановка после слова принята за начало функции", """("(" if ch == "(" else "$(")""", '"("', "㉙"),
    ("на месте подстановки знаков меньше, чем в ней", '.ljust(i - was - 1, "_")', "", "㉘"),
    ("экранированная кавычка закрывает строку", """if ch == "\\\\" and quote != "'":""", "if False:", "㉗"),
    ("перенос строки за обратной чертой — часть слова", """"  " if two == "\\\\\\n" else """, "", "㉗"),
    ("труба в конце строки конвейер не продолжает", """if ch == "\\n" and links and not "".join(shown).strip():""", "if False:", "㉗"),
    ("|& читается как фоновый запуск", """ or two == "|&" else 1""", " else 1", "㉗"),
    ("слова циклов и условий — чужая команда", "|do|then|else|elif|if|while|until|!|", "|", "㉗"),
    ("функция не узнана", r"|(?:[\w.-]+\s*)?\(_*\)", "", "㉘"),
    ("ветка case со скобкой впереди не узнана", r"(?:[\w.-]+\s*)?\(_*\)", r"[\w.-]+\s*\(_*\)", "㉘"),
    ("пробел в скобках функции не узнан", r"(?:[\w.-]+\s*)?\(_*\)", r"(?:[\w.-]+\s*)?\((?:__+)?\)", "㉘"),
    ("слово case в кавычках с пробелом не узнано", r"""(?:'[^']*'|\"[^\"]*\"|[^\s()'\"])+""", r"[^\s()]+", "㉘"),
    ("функция со словом function не узнана", r"|function\s+\S+", "", "㉘"),
    ("ветка case не узнана", """|" + TEXT + r"\\s*\\))""", ")", "㉘"),
    ("time с ключом — чужая команда", r"time(?:\s+-p)?", "time", "㉘"),
    ("слово command не узнано обёрткой", '"exec", "command", "uv"', '"exec", "uv"', "㉘"),
    ("ключи обёртки прячут вызов", "elif wrapped and WRAPPER_ARGUMENT.fullmatch(rest[0]):", "elif False:", "㉘"),
    ("значение ключа обёртки принято за программу", "taken = 2 if rest[0] in WRAPPER_VALUE_FLAGS else 1", "taken = 1", "㉘"),
    ("перенаправление перед программой прячет вызов", "elif REDIRECT.fullmatch(rest[0]):", "elif False:", "㉘"),
    ("имя файла, стоящее после знака отдельно, принято за программу", "taken = 1 if REDIRECT.fullmatch(rest[0])[1] else 2", "taken = 1", "㉘"),
    ("номер версии в имени Python не узнан", r"(?:python|pypy|py)[\d.w]*", "(?:python|pypy|py)w?", "㉘"),
    ("знак ввода вплотную к пути прячет вызов", r"\.py(?=$|[<>])", r"\.py$", "㉘"),
    ("папка внутри каталога инструментов не узнана", r"(?:[\\/]+[\w.${}-]+)+\.py", r"[\\/]+[\w.${}-]+\.py", "㉘"),
    ("каталог с похожим именем принят за каталог инструментов", r'TOOL = re.compile(r"(?:.*[\\/}])?', 'TOOL = re.compile(r"(?:.*)?', "㉙"),
    ("каталог сразу за переменной не узнан", r"(?:.*[\\/}])?", r"(?:.*[\\/])?", "㉘"),
    ("двойная черта в пути каталога не узнана", r"\.mezosync[\\/]+scripts", r"\.mezosync[\\/]scripts", "㉘"),
    ("имя программы в переменной не узнано", r"[\w.${}-]+)+", r"[\w.-]+)+", "㉘"),
    ("путь в переменной не прочитан", "    return VARIABLE.sub(", "    return word or VARIABLE.sub(", "㉘"),
    ("значение, названное взамен пустого, не прочитано", "m[0] if m[2] is None else m[2]", "m[0]", "㉘"),
    ("переменная с отрезанным концом не прочитана", r"|[%#][^{}]*)?\}", r")?\}", "㉘"),
    ("программа с ключами в одной переменной не узнана", 'value.split() if VARIABLE.fullmatch(word) and not INTERPRETER.fullmatch(value) else ', "", "㉘"),
    ("путь с пробелом в переменной разорван на слова", 'if VARIABLE.fullmatch(word) and', 'if word.startswith("$") and', "㉘"),
    ("присваивание после слов языка не прочитано", "alone = words(text[lead:])", "alone = words(text)", "㉘"),
    ("export прячет присваивание", "if alone and alone[0] in DECLARES:", "if False:", "㉘"),
    ("ключ declare прячет присваивание", ' if not word.startswith("-")]', "]", "㉘"),
    ("обёртка с путём не узнана", "elif base(rest[0]) in wrappers:", "elif rest[0].lower() in wrappers:", "㉘"),
    ("связка ключей Python с отдельным значением не узнана", '"-[a-zA-Z]*[XW]"', '"-[XW]"', "㉘"),
    ("перенаправление между Python и путём прячет вызов", "            elif redirect:\n                continue\n", "", "㉘"),
    ("имя файла после «2>» принято за программу Python", " or redirect and not redirect[1]:", ":", "㉘"),
    ("путь после «-mимя» принят за программу", "elif FUSED_PROGRAM.fullmatch(word):", "elif False:", "㉙"),
    ("xargs перед режущей — обёртка", "WRAPPERS - DIGESTS", "WRAPPERS", "㉙"),
    ("после wc и sha256sum режут будто бы вывод инструмента", 'None if base(name) in DIGESTS else ""', '""', "㉙"),
    ("wc в конце конвейера отпускает и обрезку перед ним", 'after = "" if here is None else here or after',
     'after = "" if None in [cutter(one, known) for _start, one in links[-3:]] else here or after', "㉘"),
    ("путь после «python -» принят за программу", 'elif word == "-" or not', "elif not", "㉙"),
    ("апостроф примечания прячет команды ниже", 'if ch == "#" and', 'if ch == "" and', "㉘"),
    ("текст here-document читается как команды", "texts.append((text[1], ", "(lambda one: None)((text[1], ", "㉙"),
    ("метка here-document с пробелом или кириллицей не узнана", """((?:'[^'\\n]*'|"[^"\\n]*"|\\\\.|[^\\s;&|<>()'"\\\\])+)""", r"([A-Za-z_][\w.-]*)", "㉘"),
    ("возврат каретки после метки мешает узнать конец текста", '.rstrip("\\r") ==', " ==", "㉘"),
    ("сдвиг в арифметике принят за here-document", "if text and not counts:", "if text:", "㉘"),
    ("скобка внутри арифметики считается командой", """ or ch == "(" and counts)""", ")", "㉘"),
    ("конец here-document с отступом не узнан", '(line.lstrip("\\t") if texts[0][0] else line)', "line", "㉘"),
    ("отступ снят там, где оболочка его не снимает", '(line.lstrip("\\t") if texts[0][0] else line)', 'line.lstrip("\\t")', "㉙"),
    ("<<< принят за here-document", "(?<!<)<<(?!<)", "<<", "㉘"),
    ("кавычка внутри $'…' закрывает строку", """if not quote and two == "$'":""", "if False:", "㉘"),
    ("знаки внутри ${…} рвут команду", "            if inert:\n", "            if False:\n", "㉘"),
    ("слово обхода встало до перевода строки", "start, shown = i, []    # строка кончилась", "shown = []    # строка кончилась", "㉘"),
    ("пустые строки после трубы копятся", "start, shown = i, []    # строка кончилась", "shown.append(ch)    # строка кончилась", "㉛"),
    ("слов из переменных набирается сколько угодно", "if len(rest) > WORDS_AT_MOST:", "if False:", "㉛"),
    ("переменная после обёртки принята за программу", "elif wrapped and VARIABLE.match(rest[0]) and", "elif False and", "㉘"),
    ("программа после обёртки, имя которой в переменной, пропущена", """ and ".py" not in rest[0]:""", ":", "㉙"),
    ("путь к Python с пробелом разорван на слова", " and not INTERPRETER.fullmatch(value)", "", "㉘"),
    ("xargs без программы отпускает обрезку", """known) or ["echo"])[0])""", """known) or [""])[0])""", "㉘"),
    ("xargs echo отпускает обрезку", 'in ("echo", "printf"):', "in ():", "㉘"),
    ("любой xargs подаёт вывод дальше", ' in ("echo", "printf"):', ":", "㉙"),
    ("режущая узнана только первым словом звена", "    link = link[LEAD.match(link).end():]\n", "", "㉘"),
    ("режущая с путём не узнана", "CUTTERS.get(base(name))", "CUTTERS.get(name.lower())", "㉘"),
    ("sed и awk режут всегда", '    return "" if needs else name\n', "    return name\n", "㉙"),
    ("ключ -n в связке не узнан", "-(?=[a-zA-Z]*n)[a-zA-Z]+", "-n", "㉘"),
    ("номер строки awk узнан только в начале программы", r'r".*\bF?NR', 'r"F?NR', "㉘"),
    ("слово NR= в печати awk принято за отбор строк", "(?:[<>]|==)", "[<>=]", "㉙"),
    ("обрезку ищут заново для каждого звена", "            here = cutter(text, known)\n", "            here = [cutter(tail, known) for _start, tail in links[-100:]][0] and None or cutter(text, known)\n", "㉛"),
    ("слово судят целиком, какой бы длины ни было", ", word[:WORD_AT_MOST])[:WORD_AT_MOST]", ", word)", "㉛"),
    ("вложенный вызов сдвигает место внешнего", "return cut_by, sorted(places)", "return cut_by, places", "㉗"),
    ("слово обхода отпускает, где бы ни стояло", "    if not places:\n", '    if not places or f"{SWITCH}={OFF}" in cmd:\n', "㉓"),
    ("обработчик не объявляет событие", 'EVENTS = {"PreToolUse": "Bash"}', 'EVENTS = {"PostToolUse": "Bash"}', "㉔"),
    ("останавливают и в PowerShell", 'EVENTS = {"PreToolUse": "Bash"}', 'EVENTS = {"PreToolUse": "Bash|PowerShell"}', "㉔"),
)


def breaks(handler: pathlib.Path, stand: pathlib.Path) -> int:
    global SHOW
    SHOW = False
    text, survived = handler.read_text(encoding="utf-8"), 0
    for number, (name, old, new, expected) in enumerate(BREAKS):
        if text.count(old) != 1:
            print(f"🔴 НЕ ПОСТАВЛЕНА: {name} — образец найден {text.count(old)} раз")
            survived += 1
            continue
        folder = stand / f"break-{number}"
        folder.mkdir()
        (folder / handler.name).write_text(text.replace(old, new), encoding="utf-8")
        failed = judge(folder / handler.name, folder)
        survived += expected not in failed
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: {name} — ждали отказ случая {expected}, "
              f"не прошли: {', '.join(failed) or 'таких нет'}")
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {len(BREAKS) - survived} из {len(BREAKS)}")
    return 1 if survived else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки в копии обработчика")
    args = parser.parse_args()
    handler = HOOKS / "pipe_output.py"
    for need in (handler, HOOKS / "entry.py"):
        if not need.is_file():
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет механизма — {need}")
    os.environ.pop(SWITCH, None)
    print(f"⚖️ испытуется: {handler}")
    stand = mezo_stand.new("bite-pipe-hook-")
    failed = judge(handler, stand)
    print()
    print(f"{'🔴 НЕ ПРИНЯТ — не прошли: ' + ', '.join(failed) if failed else '✅ ЗАПРЕТ ОБРЕЗКИ ПРИНЯТ'} — случаев {CASES}, "
          f"различающих {DIFFER}")
    code = 1 if failed else breaks(handler, stand) if args.broken else 0
    mezo_stand.release(stand)       # уборка отложена до исхода прогона
    return code


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
