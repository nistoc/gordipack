#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""ПРИЁМКА: команда, берущая предмет ПО ПОЛОЖЕНИЮ, не захватывает чужое (карточка #218 ②③).

🩸 ОПЛАЧЕНО ДВАЖДЫ: `git add -A` унёс 4 файла соседней роли (29.07) · правка последнего
коммита пришлась на коммит другой роли, легший между двумя попытками (18.08, 26 секунд).

⚖️ ПРИЗНАК НЕ «АВТОР HEAD НЕ ТЫ» — под одним именем коммитят все роли (замер @TAXO #3675),
и такая проверка смолчала бы ровно в том случае, ради которого заводится. Здесь проверяется,
что механизм различает СОСТАВОМ и ВОЗРАСТОМ, а не именем.

Испытуется обработчик scripts/hooks/shared_repo.py: его зовут через handle с тем же входом, что даёт Claude Code, и с тем
же отбором по имени инструмента (EVENTS); случай ⑱ — через entry.py, как в настройках контура.

Случаи (различающий = обязан ответить ИНАЧЕ, а не одинаково):
  ① правка СВОЕГО последнего коммита — проходит                             (прогон «своя»)
  ② правка ПОСЛЕ чужого коммита — отказ, называющий ЧТО в нём               РАЗЛИЧАЮЩИЙ
  ③ отказ ② НЕ ссылается на автора (все роли под одним именем)              РАЗЛИЧАЮЩИЙ
  ④ смена ещё не коммитила или её журнал не прочитан — отказ «НЕ ЗНАЮ», отличный от «чужой»   РАЗЛИЧАЮЩИЙ
  ⑤ «всё вокруг» при чужих файлах — новых, изменённых, в новой папке, удалённых — отказ, файлы ПОИМЁННО  РАЗЛИЧАЮЩИЙ
  ⑥ ВСТРЕЧНЫЙ: те же файлы, но записанные ЭТОЙ сменой, и молодой незаписанный — проходит; он же старше чата — отказ   РАЗЛИЧАЮЩИЙ
  ⑦ ВСТРЕЧНЫЙ: чистое дерево — «всё вокруг» проходит                        РАЗЛИЧАЮЩИЙ
  ⑧ поимённое добавление не трогается никогда                               РАЗЛИЧАЮЩИЙ
  ⑨ репозиторий ВНЕ контура — не наш предмет, молчим                        РАЗЛИЧАЮЩИЙ
  ⑩ `git stash list` (безвредный) не путается со `stash` (забирает всё)     РАЗЛИЧАЮЩИЙ
  ⑪ слово выключения гасит, опечатка в нём — НЕ гасит                       РАЗЛИЧАЮЩИЙ
  ⑫ точная команда, напечатанная отказом, проходит (Bash)
  ⑬ то же в PowerShell: обход пишется там иначе
  ⑭ ВСТРЕЧНЫЙ к ⑫⑬: слово в кавычках, с другим значением, у другой команды или после — отказ   РАЗЛИЧАЮЩИЙ
  ⑮ commit из PowerShell запомнен, и правка его проходит; ВСТРЕЧНЫЙ: после `git status` — отказ  РАЗЛИЧАЮЩИЙ
  ⑯ «всё вокруг» и правка из PowerShell судятся так же, как из Bash
  ⑰ свой последний commit не отпускает «всё вокруг» в той же строке         РАЗЛИЧАЮЩИЙ
  ⑱ через entry.py: commit запомнен одним событием, отказ и пропуск приходят на следующих
  ⑲ `git -C` называет хранилище и сильнее `cd`; ВСТРЕЧНЫЙ: чистое хранилище из-за грязного соседа не отказ   РАЗЛИЧАЮЩИЙ
  ⑳ запись каталога из Git Bash (/c/…) — только Windows, на Linux случай пропущен
  ㉑ у каждой команды строки свой каталог: второй `cd`, скобки, popd, два commit; каталог в переменной — прежний;
     ВСТРЕЧНЫЙ: чистый каталог                                              РАЗЛИЧАЮЩИЙ
  ㉒ commit, не сдвинувший HEAD, чужой последний своим не делает; ВСТРЕЧНЫЙ: сдвинувший — делает    РАЗЛИЧАЮЩИЙ
  ㉓ строка на 100 КБ разбирается не дольше 0,5 с, и опасная команда в её конце узнана
  ㉔ тетрадь, записанная этим чатом, — своя; ВСТРЕЧНЫЙ: до записи — чужая   РАЗЛИЧАЮЩИЙ
  ㉕ одновременные вызовы одного чата не теряют записей журнала; занятая блокировка запись не останавливает

    python bite-shared-repo-guard.py [--break]       --break — после случаев нарочные поломки в копии обработчика

⛔ Живого контура не касается: хранилища и журнал смены — во временном каталоге.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import pathlib
import runpy
import shutil
import subprocess
import sys
import threading
import time

import mezo_stand  # временный каталог убирается при успехе, сохраняется при провале

HERE = pathlib.Path(__file__).resolve().parent
NAMED = os.environ.get("MEZO_SCRIPTS_ROOT")
SCRIPTS = (pathlib.Path(NAMED) if NAMED else HERE.parents[1] / "scripts" if HERE.parent.name == "vnext"
           else HERE.parent / ".mezosync" / "scripts")
HOOKS = SCRIPTS / "hooks"
# Строка настроек Claude Code зовёт входную программу так же: без оболочки, через runpy
START = [sys.executable, "-I", "-c", "import runpy,sys; runpy.run_path(sys.argv[1],run_name='__main__')"]
SWITCH = "MEZO_SHARED_REPO_GUARD"
RETRY = "повтори так:\n"

CASES = DIFFER = 0
FAILED: list[str] = []
SHOW = True             # на копии с поломкой случаи не печатаются: их провал — то, чего там ждут
SAMPLE = pathlib.Path()  # хранилище-образец, делается один раз за прогон
UNTIL = ""              # на копии с поломкой — случай, после которого судить дальше незачем


class Enough(Exception):
    pass


def case(title, ok, detail, differ=False):
    global CASES, DIFFER
    CASES += 1
    DIFFER += bool(differ)
    if not ok:
        FAILED.append(title.split()[0])
    if SHOW:
        print(f"{'✅' if ok else '🔴'} {title}")
        print(f"   {detail}")
    if UNTIL and title.startswith(UNTIL):
        raise Enough


def git(root, *args, when=None):
    """Команда git стенда. Не вышла — отказ мерить: без её commit случаи не прошли бы, а виноватым выглядел бы обработчик."""
    env = dict(os.environ, GIT_AUTHOR_NAME="Один Общий", GIT_AUTHOR_EMAIL="one@shared",
               GIT_COMMITTER_NAME="Один Общий", GIT_COMMITTER_EMAIL="one@shared")
    if when:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = when
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                       text=True, encoding="utf-8", timeout=120, env=env)
    if r.returncode:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: git {args[0]} на стенде не вышла — {r.stderr.strip()[:300]}\n   каталог: {root}")


class Chat:
    """Чат контура: одно и то же событие отдаётся обработчику так, как его отдал бы Claude Code."""

    def __init__(self, module: dict, contour: pathlib.Path, name: str, cwd: pathlib.Path):
        self.module, self.contour, self.name, self.cwd = module, contour, name, cwd

    def send(self, event: str, tool: str, given: dict, call: str = "") -> dict:
        if tool not in self.module["EVENTS"].get(event, "").split("|"):
            return {}
        return self.module["handle"]({"hook_event_name": event, "session_id": self.name, "cwd": str(self.cwd),
                                      "tool_name": tool, "tool_input": given, "tool_use_id": call}, self.contour) or {}

    def before(self, command: str, tool: str = "Bash", call: str = "") -> str:
        """Перед командой: причина отказа; пустая строка — пропущена."""
        return self.send("PreToolUse", tool, {"command": command}, call).get("deny", "")

    def after(self, command: str, tool: str = "Bash", call: str = "") -> None:
        self.send("PostToolUse", tool, {"command": command}, call)

    def wrote(self, path: pathlib.Path) -> None:
        self.send("PostToolUse", "Write", {"file_path": str(path)})
        path.write_text("моя работа", encoding="utf-8")


def new_contour(place: pathlib.Path) -> tuple:
    """→ (контур, репозиторий). Репозиторий — общий: в нём коммитят разные роли."""
    contour = place / "контур"
    (contour / ".mezosync").mkdir(parents=True)
    return contour, new_repository(contour / "общий.archs")


def new_repository(root: pathlib.Path) -> pathlib.Path:
    """Хранилище с одним commit — копия образца: на занятой машине один запуск git занимает секунды, а хранилищ десятки."""
    return pathlib.Path(shutil.copytree(SAMPLE, root))


def make_sample(root: pathlib.Path) -> None:
    global SAMPLE
    SAMPLE = root
    root.mkdir()
    git(root, "init", "-q", "--template=")
    commit(root, "начало.md", "первый", "10:00:00")


def commit(root: pathlib.Path, name: str, words: str, hour: str) -> None:
    (root / name).write_text(words, encoding="utf-8")
    git(root, "add", name)
    git(root, "commit", "-q", "-m", words, when=f"2026-08-20T{hour}+0000")


def leave_foreign(root: pathlib.Path, *names) -> None:
    """Незаписанные файлы соседа: старше этого чата."""
    for name in names:
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_text("работа соседа", encoding="utf-8")
        os.utime(root / name, (time.time() - 7200, time.time() - 7200))


def retry_of(refusal: str) -> str:
    """Команда, которую отказ велит повторить, — дословно."""
    return refusal.partition(RETRY)[2]


def through_entry(contour: pathlib.Path, event: dict) -> dict:
    r = subprocess.run([*START, str(contour / ".mezosync" / "scripts" / "hooks" / "entry.py")],
                       input=json.dumps(event).encode(), capture_output=True, timeout=120, env=mezo_stand.stand_env(contour))
    return json.loads(r.stdout or b"{}").get("hookSpecificOutput", {}) if r.returncode == 0 else {"код": r.returncode}


def judge(handler: pathlib.Path, tmp: pathlib.Path) -> list[str]:
    """Случаи на одном файле обработчика — все или до UNTIL; отдаёт метки непрошедших."""
    global CASES, DIFFER
    CASES = DIFFER = 0
    FAILED.clear()
    module = runpy.run_path(str(handler))

    # ① ПРАВКА СВОЕГО. Прогон «своя сторона» из критерия ③.
    contour, repo = new_contour(tmp / "a")
    chat = Chat(module, contour, "смена-1", repo)
    commit(repo, "моё.md", "мой коммит", "11:00:00")
    chat.after("git commit -m 'мой коммит'")
    case("① правка СВОЕГО последнего коммита — проходит",
         not chat.before("git commit --amend --no-edit"),
         "механизм, запрещающий законную правку своей же работы, будет выключен "
         "первым — и вместе с ним уйдёт защита от чужого")

    # ② ПРАВКА ПОСЛЕ ЧУЖОГО. Ровно случай 18.08.
    commit(repo, "чужое.md", "коммит другой роли", "11:00:26")
    why = chat.before("git commit --amend --no-edit")
    case("② правка ПОСЛЕ чужого коммита — отказ, называющий ЧТО в нём",
         "чужое.md" in why and "УЖЕ НЕ ТВОЙ" in why,
         "26 секунд между двумя вызовами — и «последний» перестал означать «мой»",
         differ=True)

    # ③ ОТКАЗ НЕ ПО АВТОРУ. 🪤 Первая заявка на этот механизм звучала «автор HEAD не ты»
    #    и была снята замером: под одним именем коммитят ВСЕ роли. Здесь оба коммита
    #    сделаны одним автором нарочно — и механизм всё равно различил.
    case("③ отказ НЕ ссылается на автора (все роли под одним именем)",
         "автор" not in why.lower().replace("не по автору", "") and "HEAD сдвинулся" in why,
         "оба коммита в стенде сделаны ОДНИМ автором — различить можно только "
         "составом и сдвигом, и механизм различил именно так", differ=True)

    # ④ «НЕ ЗНАЮ» ≠ «ЧУЖОЙ». Смена ещё не коммитила: сравнивать не с чем.
    contour2, repo2 = new_contour(tmp / "b")
    newcomer = Chat(module, contour2, "смена-2", repo2)
    unknown = newcomer.before("git commit --amend --no-edit")
    (contour2 / ".mezosync" / ".hook-state" / "смена-2б.json").write_text("{", encoding="utf-8")
    unread = Chat(module, contour2, "смена-2б", repo2).before("git commit --amend --no-edit")
    case("④ смена ещё не коммитила или её журнал не прочитан — отказ «НЕ ЗНАЮ», отличный от «чужой»",
         "НЕ ЗНАЕТ" in unknown and "НЕ ПРОЧИТАН" in unread and "УЖЕ НЕ ТВОЙ" not in unknown + unread,
         "тихо пропустить здесь значило бы вернуть ту же беду; и назвать это "
         "«чужим» тоже нельзя — мы не проверяли", differ=True)

    # ⑤ «ВСЁ ВОКРУГ» ПРИ ЧУЖИХ ФАЙЛАХ. Случай 29.07.
    contour3, repo3 = new_contour(tmp / "c")
    third = Chat(module, contour3, "смена-3", repo3)
    third.before("git status")
    git(repo3, "mv", "начало.md", "переехал.md")        # прежний час изменения файл уносит с собой
    moved = third.before("git add -A")
    git(repo3, "mv", "переехал.md", "начало.md")
    (repo3 / "начало.md").unlink()
    gone = third.before("git add -A")
    leave_foreign(repo3, "чужое-1.md", "чужое-2.md", "папка/чужое-3.md", "начало.md")
    for name in ("моё-новое.md", "папка/моё.md"):       # папка от этой записи моложе чата, а чужой файл в ней — нет
        third.wrote(repo3 / name)
    around = third.before("git add -A && git commit -m 'всё'")
    case("⑤ «всё вокруг» при чужих файлах — новых, изменённых, в новой папке, удалённых, переименованных — отказ, файлы названы ПОИМЁННО",
         all(f"· {name}\n" in around for name in ("чужое-1.md", "чужое-2.md", "папка/чужое-3.md", "начало.md"))
         and "моё" not in around and "· начало.md (удалён, кем — неизвестно)" in gone and "· переехал.md\n" in moved,
         "отказ без имён нельзя ни оспорить, ни исполнить: роль не узнает, "
         "что именно чужое", differ=True)

    # ⑥ ВСТРЕЧНЫЙ к ⑤: те же файлы, но записанные ЭТОЙ сменой.
    contour4, repo4 = new_contour(tmp / "d")
    fourth = Chat(module, contour4, "смена-4", repo4)
    (repo4 / "новая").mkdir()
    for name in ("а.md", "б.md", "новая/в.md"):
        fourth.wrote(repo4 / name)
    os.utime(repo4 / "новая", (time.time() - 7200,) * 2)        # папка бывает старше чата, а файл в ней — его
    # Файл из команды Bash в журнал не попадает. Он моложе чата, значит мог быть и своим: такой не держит — и свежий файл соседа тоже.
    unwritten = repo4 / "из-команды.md"
    unwritten.write_text("вывод команды", encoding="utf-8")
    os.utime(unwritten, (time.time() + 1,) * 2)     # часы файлов бывают на миллисекунды позади часов программы
    young = fourth.before("git add -A")
    os.utime(unwritten, (time.time() - 7200,) * 2)
    aged = fourth.before("git add -A")
    unwritten.unlink()
    # Чат без единой записи: его начало — первая команда, и созданный ею файл не старше его
    contour4b, repo4b = new_contour(tmp / "d2")
    quiet = Chat(module, contour4b, "смена-4б", repo4b)
    quiet.before("ls > из-команды.md")
    time.sleep(0.1)
    (repo4b / "из-команды.md").write_text("вывод команды", encoding="utf-8")
    time.sleep(0.1)                 # файл моложе первой команды и старше второй
    only_commands = quiet.before("git add -A")
    leave_foreign(repo4b, "чужое.md")
    case("⑥ ВСТРЕЧНЫЙ: записанные ЭТОЙ сменой и молодой незаписанный, в том числе у чата без записей, — проходит; старше чата — отказ",
         not young and "из-команды.md" in aged and "а.md" not in aged
         and not only_commands and "чужое.md" in quiet.before("git add -A"),
         "без него ⑤ проходил бы у механизма, запрещающего «всё вокруг» ВСЕГДА — "
         "то есть не различающего вовсе", differ=True)

    # ⑦ ВСТРЕЧНЫЙ: чистое дерево — брать нечего.
    contour5, repo5 = new_contour(tmp / "e")
    case("⑦ ВСТРЕЧНЫЙ: чистое дерево — проходит",
         not Chat(module, contour5, "смена-5", repo5).before("git add -A"),
         "отказ на пустом месте учит выключать механизм", differ=True)

    # ⑧ ПОИМЁННОЕ ДОБАВЛЕНИЕ — то самое, чего требует правило. Никогда не трогаем.
    case("⑧ поимённое добавление не трогается никогда",
         not third.before("git add моё-новое.md"),
         "механизм обязан пропускать ровно тот способ, к которому подталкивает",
         differ=True)

    # ⑨ ХРАНИЛИЩЕ ВНЕ КОНТУРА — не наш предмет.
    outside = new_repository(tmp / "снаружи")
    leave_foreign(outside, "файл.md")
    case("⑨ репозиторий ВНЕ контура — молчим",
         not Chat(module, contour5, "смена-9", outside).before("git add -A"),
         "правило про общее хранилище ролей; запрет шире предмета — путь "
         "к выключению", differ=True)

    # ⑩ БЕЗВРЕДНЫЙ ОДНОКОРЕННОЙ. `stash list` только показывает.
    case("⑩ `git stash list` не путается со `stash` (забирает всё)",
         not third.before("git stash list") and "начало.md" in third.before("git stash"),
         "третья команда того же рода — отложить незакоммиченное; ловится "
         "по способу брать, а не по имени", differ=True)

    # ⑪ ВЫКЛЮЧАТЕЛЬ узким словом — в среде самого hook.
    answers = {}
    for value in ("off", "0"):
        os.environ[SWITCH] = value
        answers[value] = third.before("git add -A")
    del os.environ[SWITCH]
    case("⑪ слово выключения гасит, опечатка в нём — НЕ гасит",
         not answers["off"] and bool(answers["0"]),
         "выключатель, гаснущий от чего угодно непустого, гасится опечаткой "
         "и молча", differ=True)

    # ⑫ ОБХОД ИЗ ОТКАЗА. Прежний совет «повтори с …=off» был неисполним: приставка к команде в среду hook не попадает.
    lines = {
        "git commit --amend --no-edit": f"{SWITCH}=off git commit --amend --no-edit",
        'git commit --amend -m "раз; два & три"': f'{SWITCH}=off git commit --amend -m "раз; два & три"',
        f'cd "{repo2}" && git commit --amend --no-edit': f'cd "{repo2}" && {SWITCH}=off git commit --amend --no-edit',
        "if true; then git commit --amend; fi": f"if true; then {SWITCH}=off git commit --amend; fi",
        "git status\ngit commit \\\n  --amend": f"git status\n{SWITCH}=off git commit \\\n  --amend",
    }
    wrong = [line for line, want in lines.items()
             if retry_of(newcomer.before(line)) != want or newcomer.before(want)]
    both = third.before("git add -A && git commit --amend --no-edit")
    if retry_of(both) != f"{SWITCH}=off git add -A && {SWITCH}=off git commit --amend --no-edit" or third.before(retry_of(both)):
        wrong.append("две опасные команды в строке")
    case("⑫ точная команда, напечатанная отказом, проходит (Bash)", not wrong,
         f"строк {len(lines) + 1}; не прошли: {' · '.join(wrong) or 'таких нет'}")

    # ⑬ В PowerShell приставки нет: переменная ставится отдельной строкой впереди.
    shell = [retry_of(newcomer.before("git commit --amend --no-edit", "PowerShell")),
             retry_of(third.before("git add -A; git stash", "PowerShell"))]
    case("⑬ то же в PowerShell: обход пишется там иначе",
         shell == [f"$env:{SWITCH}='off'; git commit --amend --no-edit", f"$env:{SWITCH}='off'; git add -A; git stash"]
         and not newcomer.before(shell[0], "PowerShell") and not third.before(shell[1], "PowerShell"),
         f"напечатано: {shell[0] or 'ничего'}")

    # ⑭ ВСТРЕЧНЫЙ к ⑫⑬: слово, которое в оболочке не подействовало бы на эту команду, её не отпускает.
    held = [
        ("Bash", f'git commit --amend -m "{SWITCH}=off"'),
        ("Bash", f'git commit --amend -m "раз; {SWITCH}=off два"'),
        ("Bash", f"{SWITCH}=off git status && git commit --amend"),
        ("Bash", f"{SWITCH}=0 git commit --amend"),
        ("Bash", f"{SWITCH}=offline git commit --amend"),
        ("Bash", f"git commit --amend {SWITCH}=off"),
        ("PowerShell", f"$env:{SWITCH}='0'; git commit --amend"),
        ("PowerShell", f"git commit --amend; $env:{SWITCH}='off'"),
        ("PowerShell", f"git commit --amend -m '$env:{SWITCH}=off'"),
    ]
    passed = [line for tool, line in held if not newcomer.before(line, tool)]
    case("⑭ ВСТРЕЧНЫЙ: слово в кавычках, с другим значением, у другой команды или после — отказ", not passed,
         f"строк {len(held)}; прошли зря: {' · '.join(passed) or 'таких нет'}", differ=True)

    # ⑮ COMMIT ИЗ POWERSHELL. Не запомненный, он дал бы ложный отказ «этот чат ещё не коммитил».
    contour6, repo6 = new_contour(tmp / "f")
    sixth = Chat(module, contour6, "смена-6", contour6)         # чат стоит в корне контура, хранилище называет сама команда
    commit(repo6, "моё.md", "мой коммит", "11:00:00")
    sixth.after(f"Set-Location '{repo6}'\ngit status", "PowerShell")
    looked = sixth.before(f'cd "{repo6}" && git commit --amend --no-edit')
    sixth.after(f"Set-Location '{repo6}'\ngit commit -m 'мой коммит'", "PowerShell")
    case("⑮ commit из PowerShell запомнен, и правка его проходит; после `git status` — отказ",
         "НЕ ЗНАЕТ" in looked and not sixth.before(f'cd "{repo6}" && git commit --amend --no-edit')
         and not sixth.before(f"Set-Location -Path '{repo6}'; git commit --amend --no-edit", "PowerShell"),
         "отбор расширен на PowerShell с обеих сторон: судить, не запоминая, значило бы отказывать в своём", differ=True)

    # ⑯ ТЕ ЖЕ КОМАНДЫ ИЗ POWERSHELL.
    commit(repo6, "чужое.md", "коммит другой роли", "11:00:26")
    leave_foreign(repo6, "чужое-3.md")
    amend = sixth.before(f"Set-Location '{repo6}'; git commit --amend --no-edit", "PowerShell")
    around = sixth.before(f"Push-Location '{repo6}'\ngit add .", "PowerShell")
    case("⑯ «всё вокруг» и правка из PowerShell судятся так же, как из Bash",
         "УЖЕ НЕ ТВОЙ" in amend and "чужое-3.md" in around, "до переноса PowerShell проходил мимо обеих проверок")

    # ⑰ ОБЕ ОПАСНОСТИ В ОДНОЙ СТРОКЕ. Раньше свой последний commit отпускал всю строку, и `git add -A` забирал чужое.
    leave_foreign(repo4, "чужое-4.md")
    commit(repo4, "моё.md", "мой коммит", "11:00:00")
    fourth.after("git commit -m 'мой коммит'")
    mixed = fourth.before("git add -A && git commit --amend --no-edit")
    case("⑰ свой последний commit не отпускает «всё вокруг» в той же строке",
         "чужое-4.md" in mixed and "КОММИТ" not in mixed and not fourth.before("git commit --amend --no-edit")
         and retry_of(mixed) == f"{SWITCH}=off git add -A && git commit --amend --no-edit" and not fourth.before(retry_of(mixed)),
         "обход вписан только перед командой, которой отказано", differ=True)

    # ⑱ ЧЕРЕЗ ВХОДНУЮ ПРОГРАММУ, как в настройках контура.
    contour7, repo7 = new_contour(tmp / "g")
    hooks = contour7 / ".mezosync" / "scripts" / "hooks"
    hooks.mkdir(parents=True)
    shutil.copy2(HOOKS / "entry.py", hooks)
    shutil.copy2(handler, hooks / "shared_repo.py")
    event = {"session_id": "chat-7", "cwd": str(repo7), "tool_name": "Bash"}
    amend = {**event, "hook_event_name": "PreToolUse", "tool_input": {"command": "git commit --amend --no-edit"}}
    first = through_entry(contour7, amend)
    silent = through_entry(contour7, {**event, "hook_event_name": "PostToolUse", "tool_input": {"command": "git commit -m 'мой'"}})
    second = through_entry(contour7, amend)
    case("⑱ через entry.py: commit запомнен одним событием, отказ и пропуск приходят на следующих",
         first.get("permissionDecision") == "deny" and "НЕ ЗНАЕТ" in first.get("permissionDecisionReason", "")
         and silent == {} and second == {}, f"до commit — {first.get('permissionDecision', 'пропущено')}, после — "
                                            f"{second.get('permissionDecision', 'пропущено')}")

    # ⑲ GIT -C. Чаты работают из корня контура, где хранилища нет: без -C в разборе такая команда проходила молча.
    contour8, clean = new_contour(tmp / "h")
    dirty = new_repository(contour8 / "соседний")
    leave_foreign(dirty, "чужое-8.md")
    eighth = Chat(module, contour8, "смена-8", contour8)
    lines = ["git -C соседний add -A", f'git -C "{dirty}" add -A', f"git -C '{contour8}' -C соседний add .",
             f"cd {clean.name} && git -C ../соседний stash", "git --no-pager -c user.name='Имя Рода' -C соседний add -A"]
    wrong = [line for line in lines if "чужое-8.md" not in eighth.before(line) or eighth.before(retry_of(eighth.before(line)))]
    if eighth.before(f"cd соседний && git -C ../{clean.name} add -A"):
        wrong.append("чистое хранилище")
    unknown = eighth.before("git -C соседний commit --amend --no-edit")
    eighth.after("git -C соседний commit -m 'мой'")
    case("⑲ `git -C` называет хранилище и сильнее `cd`; чистое хранилище — не отказ",
         not wrong and "НЕ ЗНАЕТ" in unknown and not eighth.before("git -C соседний commit --amend --no-edit"),
         f"форм {len(lines) + 1}, commit через -C запомнен; не так: {' · '.join(wrong) or 'таких нет'}", differ=True)

    # ⑳ ЗАПИСЬ КАТАЛОГА ИЗ GIT BASH. Python в Windows понимает /c/… как каталог «c» в корне диска.
    if os.name == "nt":
        place = dirty.resolve().as_posix()
        place = f"/{place[0].lower()}{place[2:]}"
        wrong = [line for line in (f'cd "{place}" && git add -A', f'git -C "{place}" add -A')
                 if "чужое-8.md" not in eighth.before(line)]
        case("⑳ запись каталога из Git Bash узнана: /c/… — это C:/…", not wrong, f"не узнаны: {' · '.join(wrong) or 'таких нет'}")
    elif SHOW:
        print("⚪ ⑳ запись каталога из Git Bash — пропущен: в этой системе /c/… обычный путь")

    # ㉑ У КАЖДОЙ КОМАНДЫ СВОЙ КАТАЛОГ. Раньше вся строка судилась в каталоге первого `cd`, а относительный не читался вовсе.
    inside = Chat(module, contour8, "смена-21", dirty)
    refused = [eighth.before(f"cd {clean.name} && git add начало.md && cd ../соседний && git add -A"),
               inside.before(f"(cd ../{clean.name} && git status) && git add -A"),
               inside.before(f"pushd ../{clean.name}; git status; popd; git add -A"),
               eighth.before("(cd соседний && git add -A)"), eighth.before('bash -c "cd соседний && git add -A && git status"'),
               # каталог в переменной и несуществующий неизвестны: команда судится там, где стоит чат
               inside.before('cd "$R" && git add -A'), inside.before('cd "/нет/такого" && git add -A'),
               # а известный из той же строки каталог — сильнее каталога чата
               eighth.before('cd соседний && cd "$R" && git add -A')]
    passed = [eighth.before(f"cd соседний && git add начало.md && cd ../{clean.name} && git add -A"),
              inside.before(f"(cd ../{clean.name} && git add -A)"), inside.before(f"cd ../{clean.name} && git add -A")]
    inside.after(f"cd ../{clean.name} && git commit -m 'а' && cd ../соседний && git commit -m 'б'")
    amends = [inside.before("git commit --amend --no-edit"), inside.before(f"git -C ../{clean.name} commit --amend --no-edit")]
    case("㉑ у каждой команды строки свой каталог: второй `cd`, скобки, popd, два commit; каталог в переменной — прежний",
         all("чужое-8.md" in why for why in refused) and not any(passed) and not any(amends),
         f"отказов {sum(map(bool, refused))} из {len(refused)}, зря — {sum(map(bool, passed))}; "
         f"из двух commit запомнено {amends.count('')}", differ=True)

    # ㉒ COMMIT НЕ СОСТОЯЛСЯ (`git commit … || true`): последним остаётся чужой, и своим он от этого не становится.
    contour9, repo9 = new_contour(tmp / "i")
    ninth, line, amend = Chat(module, contour9, "смена-22", repo9), "git commit -m 'мой' || true", "git commit --amend --no-edit"
    ninth.before(line, call="t1")
    ninth.after(line, call="t1")
    empty = ninth.before(amend)
    ninth.before(line, call="t2")
    commit(repo9, "моё.md", "мой коммит", "11:00:00")
    ninth.before(line, call="t3")               # второй вызов того же чата начался раньше, чем кончился первый
    ninth.after(line, call="t2")
    ninth.after(line, call="t3")
    mine = ninth.before(amend)
    commit(repo9, "чужое.md", "коммит другой роли", "11:00:26")
    ninth.before(line, call="t4")
    ninth.after(line, call="t4")
    ninth.before(line, "PowerShell", call="t6")
    ninth.after(line, "PowerShell", call="t6")
    foreign = ninth.before(amend)
    bare = contour9 / "пустое"
    bare.mkdir()
    git(bare, "init", "-q")
    ninth.before("git -C ../пустое commit -m 'первый'", call="t5")
    commit(bare, "моё.md", "первый", "11:00:00")
    ninth.after("git -C ../пустое commit -m 'первый'", call="t5")
    first = ninth.before("git -C ../пустое commit --amend")
    case("㉒ commit, не сдвинувший HEAD, чужой последний своим не делает; сдвинувший — делает",
         "НЕ ЗНАЕТ" in empty and not mine and "УЖЕ НЕ ТВОЙ" in foreign and not first,
         f"не состоялся — {'отказ' if empty else 'пропущено'}, состоялся — {'отказ' if mine else 'пропущено'}, чужой после "
         f"своего — {'отказ' if foreign else 'пропущено'}, первый в хранилище — {'отказ' if first else 'пропущено'}", differ=True)

    # ㉓ ДЛИННАЯ СТРОКА. Прежнее выражение тратило 23 с на 20 КБ, а срок обработчика — 15 с: отказ потерялся бы.
    slow, tail = {}, " git commit --amend"
    for words in ("git commit текст ", "git commit -m 'текст'; ", "cd соседний; cd ..; ", "git -C соседний status; ", "git -x "):
        text = (words * (100_000 // len(words)))[:100_000 - len(tail)].rpartition(" ")[0] + tail
        for _ in range(2):                      # второй замер — на случай, если машину занял сосед
            began = time.perf_counter()
            found, _commits = module["walk"](text, contour8)
            spent = time.perf_counter() - began
            if spent <= 0.5:
                break
        if spent > 0.5 or not any(amend for _, amend, _ in found):
            slow[words.strip()] = f"{spent:.1f} с, правка {'узнана' if found else 'не узнана'}"
    case("㉓ строка на 100 КБ разбирается не дольше 0,5 с, и опасная команда в её конце узнана", not slow,
         f"повторов пяти видов; не уложились: {slow or 'таких нет'}")

    # ㉔ ТЕТРАДЬ. Claude Code называет её путь другим словом.
    leave_foreign(clean, "тетрадь.ipynb")
    line = f"git -C {clean.name} add -A"
    was = eighth.before(line)
    eighth.send("PostToolUse", "NotebookEdit", {"notebook_path": str(clean / "тетрадь.ipynb"), "new_source": "1"})
    case("㉔ тетрадь, записанная этим чатом, — своя; до записи — чужая", "тетрадь.ipynb" in was and not eighth.before(line),
         "у NotebookEdit путь лежит в notebook_path", differ=True)

    # ㉕ ОДНОВРЕМЕННЫЕ ВЫЗОВЫ: чат и его помощники пишут один журнал.
    many = Chat(module, contour9, "смена-25", contour9)
    journal = contour9 / ".mezosync" / ".hook-state" / "смена-25.json"
    names, start = [f"файл-{n}.md" for n in range(16)], threading.Barrier(16)

    def write(name: str) -> None:
        start.wait()
        many.send("PostToolUse", "Write", {"file_path": name})

    threads = [threading.Thread(target=write, args=(name,)) for name in names]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    kept = json.loads(journal.read_text(encoding="utf-8"))["писала"]
    with module["locked"](journal):
        many.send("PostToolUse", "Write", {"file_path": "при занятой.md"})
    busy = json.loads(journal.read_text(encoding="utf-8"))["писала"]
    left = [f.name for f in journal.parent.iterdir() if f.suffix not in (".json", ".lock")]
    case("㉕ одновременные вызовы одного чата не теряют записей; занятая блокировка запись не останавливает",
         sorted(kept) == sorted(names) and "при занятой.md" in busy and len(busy) == 17 and not left,
         f"записано {len(kept)} из {len(names)}, при занятой блокировке — ещё {len(busy) - len(kept)}; лишних файлов {len(left)}")
    return list(dict.fromkeys(FAILED))


# что сломано · образец в shared_repo.py · замена · случай, который обязан не пройти
BREAKS = (
    ("сдвиг последнего commit не замечен", "or head == mine:", "or mine:", "②"),
    ("слово обхода из команды Bash не читается", "free = off or bool(OFF_BASH.match(text))", "free = off", "⑫"),
    ("слово обхода вписано в начало строки, а не перед командой", "place = start + LEAD.match(text).end()", "place = 0", "⑫"),
    ("обход PowerShell не читается", "off = off or bool(OFF_POWERSHELL.match(text))", "off = False", "⑬"),
    ("слово обхода отпускает, где бы ни стояло", "free = off or bool(OFF_BASH.match(text))",
     'free = off or f"{SWITCH}={OFF}" in line', "⑭"),
    ("commit из PowerShell не запоминается", "        if before is None: ",
     '        if event["tool_name"] == "PowerShell":\n            before = {}\n        if before is None: ', "⑮"),
    ("переход в каталог командой PowerShell не узнан", "|pushd|sl|Set-Location|Push-Location)", "|pushd)", "⑮"),
    ("PowerShell выпал из отбора", '"PreToolUse": "Bash|PowerShell"', '"PreToolUse": "Bash"', "⑯"),
    ("свой commit отпускает всю строку", "refusals = [text for text in why.values() if text]",
     'refusals = [] if "" in why.values() else list(why.values())', "⑰"),
    ("`git -C` не читается", "at = go(at, option[1]) if option[1] else at", "pass", "⑲"),
    ("запись каталога из Git Bash не переводится", '    if os.name == "nt":\n        name =', '    if False:\n        name =', "⑳"),
    ("вся строка судится в каталоге первого `cd`", "folder, inner = folder if quote else here, here",
     "folder, inner = folder if quote or trail[1:] else here, here", "㉑"),
    ("`cd` в скобках действует и после них", "folder = nest.pop() if nest else folder", "pass", "㉑"),
    ("commit считается своим, даже если HEAD не сдвинулся", "if head and head != was:", "if head:", "㉒"),
    ("разбор длинной строки медленный", "        text = line[start:end]\n",
     '        text = line[start:end]\n        re.search(r"\\bgit\\b[^|;&]*--amended", text)\n', "㉓"),
    ("путь тетради не читается", ' or given.get("notebook_path")', "", "㉔"),
    ("журнал пишется без блокировки", "for _ in range(100):", "for _ in ():", "㉕"),
    ("непрочитанный журнал правку отпускает", "    if journal is None:\n", '    if journal is None:\n        return ""\n', "④"),
    ("переименованный судят по старому имени", 'name = name.split(" -> ", 1)[1]', 'name = name.split(" -> ", 1)[0]', "⑤"),
    ("новая папка судится целиком", ', "--untracked-files=all")', ")", "⑤"),
    ("смотрят только новые файлы", "    for line in state.splitlines():\n",
     '    for line in (s for s in state.splitlines() if s.startswith("??")):\n', "⑤"),
    ("об удалённом сказано как об изменённом", ' if "D" in line[:2] else "")', ' if False else "")', "⑤"),
    ("начало чата — его первая запись", "    if not journal_file(event, contour).exists():\n", "    if False:\n", "⑥"),
    ("неудавшийся commit из PowerShell считается своим", "        if committed:\n",
     '        if committed and event["tool_name"] == "Bash":\n', "㉒"),
    ("возраст файла не смотрят", "if full.exists() and full.stat().st_mtime >= began:", "if False:", "⑥"),
    ("команду в неизвестном каталоге не судят", "return there if there.is_dir() else folder",
     "return there if there.is_dir() else Path(there.anchor)", "㉑"),
)


def breaks(handler: pathlib.Path, stand: pathlib.Path) -> int:
    global SHOW, UNTIL
    SHOW = False
    text, survived = handler.read_text(encoding="utf-8"), 0
    chosen = [b for b in BREAKS if b[3] != "⑳" or os.name == "nt"]      # случай ⑳ есть только в Windows
    for number, (name, old, new, expected) in enumerate(chosen):
        if text.count(old) != 1:
            print(f"🔴 НЕ ПОСТАВЛЕНА: {name} — образец найден {text.count(old)} раз")
            survived += 1
            continue
        folder = stand / f"break-{number}"
        folder.mkdir()
        (folder / handler.name).write_text(text.replace(old, new), encoding="utf-8")
        UNTIL = expected
        with contextlib.suppress(Enough):
            judge(folder / handler.name, folder)
        failed = list(dict.fromkeys(FAILED))
        survived += expected not in failed
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: {name} — ждали отказ случая {expected}, "
              f"не прошли: {', '.join(failed) or 'таких нет'}", flush=True)
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {len(chosen) - survived} из {len(chosen)}")
    return 1 if survived else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки в копии обработчика")
    args = parser.parse_args()
    handler = HOOKS / "shared_repo.py"
    for need in (handler, HOOKS / "entry.py"):
        if not need.is_file():
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет механизма — {need}")
    os.environ.pop(SWITCH, None)
    print(f"⚖️ испытуется: {handler}")
    tmp = mezo_stand.new("bite-shared-repo-")
    try:
        make_sample(tmp / "образец")
        failed = judge(handler, tmp)
        print()
        print(f"{'🔴 НЕ ПРИНЯТО — не прошли: ' + ', '.join(failed) if failed else '✅ ЗАХВАТ ЧУЖОГО — ПРИНЯТО'} — "
              f"случаев {CASES}, различающих {DIFFER}")
        return 1 if failed else breaks(handler, tmp) if args.broken else 0
    finally:
        mezo_stand.release(tmp)  # уборка отложена до исхода прогона


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
