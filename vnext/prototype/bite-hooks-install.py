#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bite-hooks-install.py — приёмка строк пакета в .claude/settings.json контура: кто их ставит, сверяет и чего не трогает.

    python vnext/prototype/bite-hooks-install.py                  # все случаи и все нарочные поломки
    python vnext/prototype/bite-hooks-install.py --break <имя>    # случаи и одна нарочная поломка
    python vnext/prototype/bite-hooks-install.py --no-build       # без случая ⑱: он собирает контур и ждёт службу

ЧТО СУДИТСЯ. Все случаи, кроме ⑱, зовут scripts/mezo_hooks.py — тот код, что общий у сборки, обновления и проверки установки, — на
учебных контурах во временной папке: настоящая входная программа, учебные обработчики (в ㉑ — обработчики пакета), свой файл настроек. Случай ⑱ целиком:
init-group.py собирает контур, verify-install.py его судит, строку снимают — и он называет снятое.

Поломки — в BREAKS (копия mezo_hooks.py) и VERIFY_BREAKS (копия verify-install.py рядом с настоящей, в собранном контуре):
что заменить и какой случай обязан её заметить; под поломкой повторяется только он.

⚖️ ГРАНИЦА. Что строку прочтёт сам Claude Code, приёмка не видит; её команду она запускает сама. Обновление контура судит
приёмка установщика, ответы входной программы — bite-hooks-entry.py. Настройки человека (~/.claude) не читаются:
CLAUDE_CONFIG_DIR указывает в стенд.

ИСХОДЫ: 0 — всё прошло; 1 — случай не прошёл или поломка не поймана; 2 — испытывать нечего или случай ⑱ не ставился.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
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
BUILDER = HERE.parents[1] / "scripts" / "init-group.py"         # в контур сборщик не едет: случай ⑱ ставится только в пакете
ROOT: Path = Path()             # каталог стенда, назначает main
COUNT = iter(range(1, 1000))

BASH = {"PreToolUse": "Bash"}
FOREIGN = {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo чужое"}]}
OLD_PIPE = {"type": "command", "command": 'python "$CLAUDE_PROJECT_DIR/vnext-tools/hook-pipe-tool-output.py"'}


def load(text: str):
    """Модуль mezo_hooks из этого текста."""
    path = ROOT / f"mezo_hooks_{next(COUNT)}.py"
    path.write_text(text, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Contour:
    """Учебный контур: программы, настройки и запись установки, которую в жизни хранит база."""

    def __init__(self, m, **handlers):
        self.m, self.record = m, None
        self.root = ROOT / f"контур {next(COUNT)}"
        self.scripts = self.root / ".mezosync" / "scripts"
        self.path = self.root / ".claude" / "settings.json"
        self.hooks = self.release(self.scripts / "hooks", **handlers)

    @staticmethod
    def release(folder: Path, **handlers) -> Path:
        """Каталог hooks одной версии пакета: имя=события или имя=текст файла. Каталог без handlers — версия без hook."""
        folder.mkdir(parents=True)
        if handlers:
            (folder / "entry.py").write_bytes((SCRIPTS / "hooks" / "entry.py").read_bytes())
        for name, events in handlers.items():
            text = (events if isinstance(events, str)
                    else f"EVENTS = {events!r}\n\n\ndef handle(event, contour):\n    return None\n")
            (folder / f"{name}.py").write_text(text, encoding="utf-8")
        return folder

    def has(self, settings, crlf: bool = False) -> None:
        self.path.parent.mkdir(exist_ok=True)
        text = settings if isinstance(settings, str) else json.dumps(settings, ensure_ascii=False, indent=4) + "\n"
        self.path.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))

    def settings(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def install(self, source: Path | None = None, restore: bool = False) -> str:
        """Как это делают сборка и обновление: план, запись файла, запись установки. → слова плана."""
        planned = self.m.plan(self.scripts, source or self.hooks, self.record, restore)
        self.kept = self.root / ".mezosync" / "released" / str(next(COUNT)) / "settings.json"
        if planned.changed:
            self.m.write(planned, self.kept)
        self.record = json.loads(json.dumps(planned.record))
        return "\n".join(planned.words)

    def judge(self) -> tuple[str, str]:
        lines, findings = self.m.judge(self.scripts, self.record)
        return "\n".join(lines), "\n".join(findings)

    def run_line(self, event: str, told: bytes) -> subprocess.CompletedProcess:
        """Запустить команду так, как она стоит в настройках."""
        hook = self.settings()["hooks"][event][-1]["hooks"][0]
        argv = [hook["command"], *(a.replace("${CLAUDE_PROJECT_DIR}", self.root.as_posix()) for a in hook["args"])]
        return subprocess.run(argv, input=told, capture_output=True, timeout=120)


def new_contour(m):
    c = Contour(m, shell=BASH, both={"PreToolUse": "PowerShell|Bash", "Stop": ""}, every={"Stop": "", "PostToolUse": "Write"})
    c.install()
    hooks = c.settings()["hooks"]
    got = {event: [g.get("matcher") for g in groups] for event, groups in hooks.items()}
    lines, findings = c.judge()
    return (got == {"PreToolUse": ["Bash|PowerShell"], "PostToolUse": ["Write"], "Stop": [None]} and not findings
            and c.record["put"] == {event: groups[0] for event, groups in hooks.items()} and lines.count("стоит") == 5
            ), f"отборы {got}\n{lines}\n{findings}"


def foreign_is_untouched(m):
    c = Contour(m, shell=BASH)
    c.has({"model": "opus", "hooks": {"PreToolUse": [FOREIGN], "Stop": []}, "env": {"СВОЁ": "да"}}, crlf=True)
    before = c.path.read_bytes()
    c.install()
    kept, after = c.kept, c.path.read_bytes()
    now = c.settings()
    c.install()
    group = now["hooks"]["PreToolUse"]
    checks = {"порядок ключей": [*now] == ["model", "hooks", "env"], "чужая группа первой": group[0] == FOREIGN and len(group) == 2,
              "пустое чужое событие": now["hooks"]["Stop"] == [], "копия прежнего файла": kept.is_file() and kept.read_bytes() == before,
              "концы строк": after.count(b"\n") == after.count(b"\r\n") > 20, "отступ": b'\r\n    "model"' in after,
              "повтор ничего не меняет": c.path.read_bytes() == after and not c.kept.exists()}
    return all(checks.values()), "не так: " + ", ".join(k for k, ok in checks.items() if not ok)


def plan_writes_nothing(m):
    c = Contour(m, shell=BASH)
    c.has({"hooks": {"PreToolUse": [FOREIGN]}})
    before = {p: p.stat().st_mtime_ns for p in c.root.rglob("*") if "__pycache__" not in p.parts and p.is_file()}
    planned = m.plan(c.scripts, c.hooks, None)
    after = {p: p.stat().st_mtime_ns for p in c.root.rglob("*") if "__pycache__" not in p.parts and p.is_file()}
    return before == after and planned.changed and "PreToolUse: строка пакета поставлена" in "\n".join(planned.words), str(planned.words)


def removed_by_hand(m):
    c = Contour(m, shell=BASH, stop={"Stop": ""})
    c.has({"hooks": {"PreToolUse": [FOREIGN]}})
    c.install()
    c.has({"hooks": {"PreToolUse": [FOREIGN], "Stop": c.settings()["hooks"]["Stop"]}})
    words = c.install()
    left = c.settings()["hooks"]["PreToolUse"]
    lines, findings = c.judge()
    c.install(restore=True)
    back = c.settings()["hooks"]["PreToolUse"]
    command = "PreToolUse: строку пакета сняли руками — не возвращаю; вернуть: update-tools.py --restore-hooks --apply"
    return (command in words.splitlines() and left == [FOREIGN]
            and "shell — PreToolUse (Bash): СНЯТ РУКАМИ" in lines and "stop — Stop: стоит" in lines
            and "сняты руками (PreToolUse)" in findings and "--restore-hooks --apply" in findings
            and back == [FOREIGN, c.record["put"]["PreToolUse"]] and not c.judge()[1]
            ), f"{words}\n{lines}\n{findings}\nпосле возврата {len(back)}"


def edited_by_hand(m):
    c = Contour(m, shell=BASH)
    c.install()
    settings = c.settings()
    settings["hooks"]["PreToolUse"][0]["hooks"][0]["timeout"] = 90
    c.has(settings)
    c.release(c.root / "новая версия", shell={"PreToolUse": "Bash|PowerShell"})
    words = c.install(c.root / "новая версия")
    left = c.settings() == settings
    lines, findings = c.judge()
    # Других обработчиков у события нет: выключенный, он с правленой строкой работал бы дальше — строка уходит вся
    last_off = not m.plan(c.scripts, c.hooks, {**c.record, "off": ["shell"]}).settings["hooks"].get("PreToolUse")
    c.install(restore=True)
    return (left and "правлена руками — не трогаю" in words and "строка правлена руками" in lines and not findings
            and last_off and c.settings()["hooks"]["PreToolUse"][0]["hooks"][0]["timeout"] != 90
            ), f"цела {left}\n{words}\n{lines}\n{findings}\nвыключена вместе с единственным обработчиком: {last_off}"


def old_line_is_replaced(m):
    c = Contour(m, pipe_output=BASH)
    (c.root / "vnext-tools").mkdir()
    (c.root / "vnext-tools" / "hook-pipe-tool-output.py").write_text("print()\n", encoding="utf-8")
    mine = {"type": "command", "command": "echo рядом"}
    c.has({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [OLD_PIPE, mine]}]}})
    was = c.settings()
    words = c.install()
    now = c.settings()["hooks"]["PreToolUse"]
    c.release(c.root / "версия без hook")
    c.install(c.root / "версия без hook")
    back = [h for g in c.settings()["hooks"]["PreToolUse"] for h in g["hooks"]]
    return (now[0] == {"matcher": "Bash", "hooks": [mine]} and len(now) == 2 and "прежняя строка пакета снята" in words
            and sorted(map(str, back)) == sorted(map(str, was["hooks"]["PreToolUse"][0]["hooks"])) and not c.record["put"]
            and not c.record["replaced"]), f"{words}\nпосле замены {now}\nпосле возврата версии {back}"


def old_line_without_file(m):
    c = Contour(m, pipe_output=BASH)
    c.has({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [OLD_PIPE]}]}})
    c.install()
    c.release(c.root / "версия без hook")
    words = c.install(c.root / "версия без hook")
    return ("hook-pipe-tool-output.py" not in c.path.read_text(encoding="utf-8") and "НЕ возвращена" in words
            and f"{c.root.name}/vnext-tools/hook-pipe-tool-output.py" in words and c.record["replaced"]), words


def every_old_line_leaves(m):
    c, old = Contour(m), ("hook-pipe-tool-output.py", "hook-shared-repo-guard.py", "hook-unread-digest.py")
    shutil.copytree(SCRIPTS / "hooks", c.hooks, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))   # имя обработчика — имя его файла
    c.has({"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": f'python "$CLAUDE_PROJECT_DIR/.mezosync/scripts/{name}"'}]}
                                          for name in old]}})
    words = c.install()
    left = [name for name in old if name in c.path.read_text(encoding="utf-8")]
    return not left and "UserPromptSubmit" in c.record["put"], f"остались {left}\n{words}"


def old_line_without_successor(m):
    c = Contour(m, shell=BASH)
    c.has({"hooks": {"PreToolUse": [{"hooks": [OLD_PIPE]}]}})
    c.install()
    missing = c.settings()["hooks"]["PreToolUse"][0] == {"hooks": [OLD_PIPE]}
    c = Contour(m, pipe_output=BASH, shell=BASH)
    c.has({"hooks": {"PreToolUse": [{"hooks": [OLD_PIPE]}]}})
    c.record = {"off": ["pipe_output"]}
    c.install()
    switched_off = c.settings()["hooks"]["PreToolUse"][0] == {"hooks": [OLD_PIPE]}
    c = Contour(m, pipe_output=BASH, shell=BASH)
    (c.root / "vnext-tools").mkdir()                # прежний файл на месте: без него строку не вернули бы и по другой причине, случай ⑲
    (c.root / "vnext-tools" / "hook-pipe-tool-output.py").write_text("print()\n", encoding="utf-8")
    c.has({"hooks": {"PreToolUse": [{"hooks": [OLD_PIPE]}]}})
    c.install()
    c.record["off"] = ["pipe_output"]
    c.install()                     # снятая раньше от выключения обработчика не возвращается: запрет заработал бы прежней программой
    stays_away = "hook-pipe" not in c.path.read_text(encoding="utf-8")
    return missing and switched_off and stays_away, (f"осталась: обработчик не приехал — {missing}, выключен — {switched_off}; "
                                                     f"снятая не вернулась — {stays_away}")


def unreadable_settings(m):
    notes = []
    for text in ('{"model": "opus",', '{"hooks": {"PreToolUse": {"matcher": "Bash"}}}',
                 '{"hooks": {"Stop": [{"command": "x"}]}}', "[]"):
        c = Contour(m, shell=BASH)
        c.has(text)
        try:
            c.install()
            notes.append(f"{text}: принят")
        except m.SettingsRefused:
            if c.path.read_text(encoding="utf-8") != text or "не разбирается" not in c.judge()[1]:
                notes.append(f"{text}: файл изменён или проверка установки молчит")
    return not notes, "; ".join(notes)


def the_line_works(m):
    c = Contour(m, shell=BASH)
    c.install()
    before = c.judge()[0]
    ok = c.run_line("PreToolUse", b'{"hook_event_name": "PreToolUse", "session_id": "1", "tool_name": "Bash", "tool_input": {}}')
    after = c.judge()[0]
    (c.hooks / "entry.py").rename(c.root / "entry.py")
    missing = c.run_line("PreToolUse", b"{}")
    return (ok.returncode == 0 and "ещё не запускался" in before and "последний запуск 20" in after and missing.returncode == 1
            ), f"код {ok.returncode}, без входной программы — {missing.returncode}\n{before}\n{after}"


def deadline_leaves_room(m):
    c = Contour(m, shell=BASH)
    c.install()
    text = (SCRIPTS / "hooks" / "entry.py").read_text(encoding="utf-8")
    own = int(text.partition("\nDEADLINE_S = ")[2].split()[0])
    given = c.settings()["hooks"]["PreToolUse"][0]["hooks"][0]["timeout"]
    return given >= own + 3, f"строке дано {given} с, обработчику {own} с"


def lost_record_is_adopted(m):
    c = Contour(m, shell=BASH)
    c.install()
    put, c.record = c.record["put"], None           # файл записан, а до базы дело не дошло
    words = c.install()
    return not words and c.record["put"] == put and not c.kept.exists(), f"слова {words!r}, запись {c.record}"


def new_version(m):
    c = Contour(m, shell=BASH)
    c.install()
    c.has({"hooks": {"PreToolUse": [*c.settings()["hooks"]["PreToolUse"], FOREIGN]}})
    c.release(c.root / "новая", shell={"PreToolUse": "Bash|PowerShell"}, stop={"Stop": ""})
    words = c.install(c.root / "новая")
    now = c.settings()["hooks"]
    c.release(c.root / "без hook")
    c.install(c.root / "без hook")
    return ([g.get("matcher") for g in now["PreToolUse"]] == ["Bash|PowerShell", "Bash"] and "Stop" in now and "обновлена" in words
            and c.settings() == {"hooks": {"PreToolUse": [FOREIGN]}}
            ), f"{words}\nстало {now}\nпосле версии без hook {c.settings()}"


def line_of_old_version_is_found(m):
    c = Contour(m, shell=BASH)
    c.install()
    # файлы новой версии приехали, а настройки остались прежними
    fresh = c.release(c.root / "новая", shell={"PreToolUse": "Bash|PowerShell"}, stop={"Stop": ""})
    for path in fresh.glob("*.py"):
        (c.hooks / path.name).write_bytes(path.read_bytes())
    lines, findings = c.judge()
    command = f'python "{(c.scripts.resolve() / "update-tools.py").as_posix()}" --apply'
    return ("shell — PreToolUse (Bash|PowerShell): стоит строка прежней версии" in lines and "stop — Stop: НЕ СТАВИЛСЯ" in lines
            and f"прежней версии (PreToolUse, Stop); поставить: {command}" in findings), f"{lines}\n{findings}"


def bad_handlers_are_named(m):
    c = Contour(m, shell=BASH, broken="EVENTS = {\n", unloadable="EVENTS = {'Stop': ''}\nimport no_such_module\n")
    words = c.install()
    lines, findings = c.judge()
    return ("broken.py не годится" in words and "broken.py не годится" in findings and "unloadable не загружается" in findings
            and "no_such_module" in findings and "shell — PreToolUse (Bash): стоит" in lines), f"{words}\n{lines}\n{findings}"


def all_hooks_switched_off(m):
    notes = []
    home = Path(os.environ["CLAUDE_CONFIG_DIR"])
    home.mkdir(exist_ok=True)
    # местные настройки, настройки контура, настройки человека → в каком файле названо выключение
    for local, project, user, want in ((True, None, None, "settings.local.json"), (None, True, None, ".claude/settings.json"),
                                       (None, None, True, "человек/settings.json"), (False, True, True, ""), (None, False, True, "")):
        c = Contour(m, shell=BASH)
        c.install()
        for path, value in ((c.path.with_name("settings.local.json"), local), (c.path, project), (home / "settings.json", user)):
            settings = json.loads(path.read_text(encoding="utf-8")) if path == c.path else {}
            path.write_text(json.dumps({**settings, **({} if value is None else {"disableAllHooks": value})}), encoding="utf-8")
        findings = c.judge()[1]
        if (f"{want}" not in findings or "disableAllHooks" not in findings) if want else findings:
            notes.append(f"{(local, project, user)}: {findings!r}")
    (home / "settings.json").write_text("{}", encoding="utf-8")
    return not notes, "; ".join(notes)


def switched_off_handler(m):
    c = Contour(m, shell=BASH, loud={"PreToolUse": "Write", "Stop": ""}, quiet={"Stop": ""})
    c.record = {"off": ["quiet", "loud", "незнакомый"]}
    c.install()
    hooks = c.settings()["hooks"]
    lines, findings = c.judge()
    return ([*hooks] == ["PreToolUse"] and hooks["PreToolUse"][0]["matcher"] == "Bash"
            and hooks["PreToolUse"][0]["hooks"][0]["args"][-1] == "loud,quiet"
            and c.record["off"] == ["loud", "quiet", "незнакомый"] and not findings
            and all(f"{name} — Stop: выключен в этом контуре" in lines for name in ("loud", "quiet"))
            ), f"{hooks}\n{lines}\n{findings}"


def told_about_git_and_other_folder(m):
    c = Contour(m, shell=BASH)
    c.has({})
    told = []                       # без хранилища; хранилище есть, а файл в него не добавлен; добавлен
    for args in ([], ["init", "-q"], ["add", ".claude"]):
        if args:
            subprocess.run(["git", "-C", str(c.root), *args], capture_output=True, timeout=60)
        told.append("лежит в git" in "\n".join(m.plan(c.scripts, c.hooks, None).words))
    other = c.root / "другое имя" / "scripts"
    Contour.release(other / "hooks", shell=BASH)
    try:
        m.plan(other, other / "hooks", None)
        refused = False
    except m.SettingsRefused as e:
        refused = "другое имя" in str(e)
    lines, findings = m.judge(other, None)
    return (told == [False, False, True] and refused and "другое имя" in lines[0] and not findings
            ), f"сказано о git: без него, без файла в нём, с файлом — {told}; другой каталог — отказ {refused}, находки {findings}"


def every_old_line_is_replaced(m):
    """Настройки прежнего выпуска целиком: три программы, вторая зовётся на двух событиях."""
    c = Contour(m, pipe_output=BASH, shared_repo={"PreToolUse": "Bash|PowerShell", "PostToolUse": "Bash|Write"},
                unread_digest={"UserPromptSubmit": ""})
    old = c.root / "vnext-tools"
    old.mkdir()
    pipe, shared, digest = "hook-pipe-tool-output.py", "hook-shared-repo-guard.py", "hook-unread-digest.py"
    for name in (pipe, shared, digest):
        (old / name).write_text("print()\n", encoding="utf-8")

    def line(name: str, key: str = "") -> dict:
        return {"type": "command", "command": f'python "$CLAUDE_PROJECT_DIR/vnext-tools/{name}"{key}'}
    was = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [line(pipe), line(shared, " --judge")]}],
                     "PostToolUse": [{"matcher": "Bash|Write|Edit|NotebookEdit", "hooks": [line(shared, " --record")]}],
                     "UserPromptSubmit": [{"hooks": [line(digest)]}]}}
    c.has(was)
    c.install()
    now, ours = c.settings()["hooks"], {event: [group] for event, group in c.record["put"].items()}
    c.release(c.root / "версия без hook")
    c.install(c.root / "версия без hook")
    return (now == ours and [*ours] == ["PostToolUse", "PreToolUse", "UserPromptSubmit"] and c.settings() == was
            ), f"после замены {now}\nпосле возврата версии {c.settings()}"


CASES = {
    "①": ("новый контур: одна строка на событие, отбор — объединение, запись совпадает с файлом", new_contour),
    "②": ("чужие строки, ключи, отступ и концы строк целы; прежний файл — копией; повтор ничего не меняет", foreign_is_untouched),
    "③": ("план ничего не пишет", plan_writes_nothing),
    "④": ("снятая руками строка названа и не возвращена; возвращает её --restore-hooks", removed_by_hand),
    "⑤": ("правленая руками не тронута и новой версией; названа, но не находка; выключен её единственный обработчик — снята", edited_by_hand),
    "⑥": ("прежняя строка пакета заменена обработчиком, соседняя команда цела; к версии без hook — возвращена", old_line_is_replaced),
    "⑦": ("прежняя строка остаётся, если её обработчик не приехал или выключен; снятую раньше выключение не возвращает", old_line_without_successor),
    "⑳": ("все три прежние программы заменены; к версии без hook настройки возвращены целиком", every_old_line_is_replaced),
    "⑧": ("негодный файл настроек — отказ, байты те же, проверка установки его называет", unreadable_settings),
    "⑨": ("команда из настроек работает и отмечает час; без входной программы — код 1, а не 2", the_line_works),
    "⑩": ("строке дано больше времени, чем обработчику", deadline_leaves_room),
    "⑪": ("сбой между файлом и базой: свои строки признаны, второй раз не ставятся", lost_record_is_adopted),
    "⑫": ("новая версия обновляет строку на её месте, версия без hook — снимает; чужая цела", new_version),
    "⑬": ("строка прежней версии и не поставленная — находки", line_of_old_version_is_found),
    "⑭": ("негодный файл обработчика и обработчик, который не загружается, названы", bad_handlers_are_named),
    "⑮": ("disableAllHooks найден в каждом из трёх файлов, старшинство их соблюдено", all_hooks_switched_off),
    "⑯": ("выключенные в контуре: событие без строки, остальным переданы аргументом оба", switched_off_handler),
    "⑰": ("о настройках в git сказано; контур под другим именем каталога — отказ словами, но не находка", told_about_git_and_other_folder),
    "⑲": ("прежняя строка, файла которой в контуре уже нет, не возвращается и названа", old_line_without_file),
    "㉑": ("каждая из трёх прежних строк уходит, когда приехали обработчики пакета", every_old_line_leaves),
}
# имя → (что заменить в копии mezo_hooks.py, на что, случай, который обязан это заметить)
BREAKS = {
    "отбор от первого обработчика": ('"|".join(sorted({tool for tools in wanted for tool in tools.split("|")}))',
                                     "wanted[0]", "①"),
    "настройки собираются с нуля": ("    before = read(path)\n", "    before = {}\n", "②"),
    "копия прежнего файла не делается": ("        keep.write_bytes(raw)\n", "", "②"),
    "концы строк не берегутся": ('"\\r\\n" if b"\\r\\n" in raw else "\\n"', '"\\n"', "②"),
    "запись установки не ведётся": ("        put[event] = want\n", "", "④"),
    "правленое руками затирается": ("if event in put and not restore and mine != [put[event]]:", "if False:", "⑤"),
    "соседняя команда уходит с прежней": ('group["hooks"] = [hook for hook in group["hooks"] if not gone(hook)]',
                                          'group["hooks"] = []', "⑥"),
    "прежняя строка возвращается без файла": (" and not lost(hook)", "", "⑲"),
    "прежняя строка не возвращается": ("lambda hook: successor(hook) not in new.handlers", "lambda hook: False", "⑥"),
    "правленая строка переживает выключение": ("            if take_out(groups, is_ours):\n",
                                               "            if (not mine or mine == [put.get(event)]) and take_out(groups, is_ours):\n", "⑤"),
    "выключение возвращает прежнюю строку": ("lambda hook: successor(hook) not in new.handlers",
                                             "lambda hook: successor(hook) not in running", "⑦"),
    "прежняя строка снята без замены": ("lambda hook: successor(hook) in running", "lambda hook: successor(hook) is not None", "⑦"),
    "обработчик назван не именем своего файла": ('"hook-unread-digest.py": "unread_digest"', '"hook-unread-digest.py": "unread-digest"', "㉑"),
    "негодные настройки — как пустые": ('        raise SettingsRefused(f"{path.as_posix()} не разбирается',
                                        '        return {}\n        raise SettingsRefused(f"{path.as_posix()} не разбирается', "⑧"),
    "строка зовёт файл напрямую": ('"args": ["-I", "-c", RUN, ', '"args": [', "⑨"),
    "срок строки как у обработчика": ("SPARE_S = 5 ", "SPARE_S = 0 ", "⑩"),
    "свои строки не признаются": ("        if mine != [want]:\n", "        if mine != [want] or event not in put:\n", "⑪"),
    "строка ставится в конец": ("at = groups.index(mine[0]) if mine else len(groups)", "at = len(groups)", "⑫"),
    "не поставленная не находка": ("            missing.append(event)\n", "", "⑬"),
    "обработчики не загружаются на пробу": ("in probe(path, new).items():", "in ():", "⑭"),
    "смотрится один файл настроек": ('path.with_name("settings.local.json"), path, home / "settings.json"',
                                     "(path,)", "⑮"),
    "выключенные не передаются": ('*([",".join(silent)] if silent else [])', "", "⑯"),
    "имя каталога не сверяется": ("    if mezo.name != MEZO_NAME:\n", "    if False:\n", "⑰"),
    "о снятом сказано без команды": (" — не возвращаю; вернуть: update-tools.py --restore-hooks --apply", " — не возвращаю", "④"),
    "не поставленное названо без команды": ("; поставить: {tool} --apply", "", "⑬"),
    "передан один выключенный из двух": ('",".join(silent)', "silent[0]", "⑯"),
    "о git сказано и без файла в нём": ('"ls-files", "--error-unmatch", path.name', '"rev-parse", "--git-dir"', "⑰"),
    "прежний запрет забирать чужое остаётся": ('"hook-shared-repo-guard.py": "shared_repo",', "", "⑳"),
    "прежний счёт непрочитанного остаётся": ('"hook-unread-digest.py": "unread_digest"', "", "⑳"),
}
VERIFY_BREAKS = {
    "проверка установки не судит hook": (" or hook_findings:", ":", "⑱"),
    "по обработчику одна строка, а не по событию": ("    for line in lines:\n",
                                                    '    for line in {s.split(" — ")[0]: s for s in lines}.values():\n', "⑱"),
    "снятое не попадает в итог": ('            parts.append("hook контура: " + "; ".join(hook_findings))\n', "            pass\n", "⑱"),
}
WHOLE = "⑱"
WHOLE_TITLE = "контур собран с нуля в хранилище git: о git сказано, прежний файл — копией с часом UTC; hook стоят и названы, код 0; строку сняли — код 1, и она названа в итоге"


def build() -> tuple[Path | None, str]:
    """Собрать контур сборщиком пакета. → (корень или None, вывод)."""
    root = ROOT / "собранный"
    (root / ".claude").mkdir(parents=True)
    (root / ".claude" / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [FOREIGN]}}), encoding="utf-8")
    for args in (["init", "-q"], ["add", ".claude"]):
        subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=60)
    began = time.gmtime()
    r = subprocess.run([sys.executable, str(BUILDER), "--name", "bite-hooks", "--path", str(root / ".mezosync"), "--roles", "coord"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900, cwd=root,
                       # местное время — на девять часов впереди: на машине с поясом UTC подмены часа не видно
                       env=mezo_stand.stand_env(root, PYTHONIOENCODING="utf-8", TZ="XXX-9"))
    told = r.stdout + r.stderr
    kept = [p.parent.name for p in (root / ".mezosync" / "released").glob("*/settings.json")]
    hours = [time.strftime("%Y%m%d-%H%M%SZ", moment) for moment in (began, time.gmtime())]
    if r.returncode == 0 and not (len(kept) == 1 and hours[0] <= kept[0] <= hours[1] and "лежит в git" in told):
        return None, f"сборка прошла, но прежний файл лежит в {kept}, ждали час UTC между {hours}; о git сказано: {'лежит в git' in told}"
    return (root if r.returncode == 0 else None), told


def whole_way(root: Path, tool: str = "verify-install.py") -> tuple[bool, str]:
    """Случай ⑱ на собранном контуре; tool — какой копией проверки установки судить."""
    def verify():
        r = subprocess.run([sys.executable, str(root / ".mezosync" / "scripts" / tool)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300, cwd=root,
                           env=mezo_stand.stand_env(root, PYTHONIOENCODING="utf-8"))
        return r.returncode, r.stdout + r.stderr, next((s for s in r.stdout.splitlines() if s.startswith("ИТОГ:")), "")
    m = load((SCRIPTS / "mezo_hooks.py").read_text(encoding="utf-8"))
    path = root / ".claude" / "settings.json"
    raw = path.read_bytes()
    settings = json.loads(raw)
    lines = m.shipped(root / ".mezosync" / "scripts" / "hooks").lines
    placed = settings["hooks"]["PreToolUse"][0] == FOREIGN and all(line in settings["hooks"].get(e, []) for e, line in lines.items())
    code, out, _ = verify()
    named = [f"{n} — {event}" for n, events in m.shipped(root / ".mezosync" / "scripts" / "hooks").handlers.items()
             for event in events if not re.search(rf"^hook контура: {n} — {event}\b", out, re.M)]
    event = next(iter(lines))
    settings["hooks"][event] = [g for g in settings["hooks"][event] if g != lines[event]]
    path.write_text(json.dumps(settings), encoding="utf-8")
    code_off, out_off, verdict = verify()
    path.write_bytes(raw)
    ok = placed and lines and code == 0 and not named and code_off == 1 and f"сняты руками ({event})" in verdict
    return bool(ok), (f"строки стоят {placed}, код {code}, не названы {named}; после снятия {event} — код {code_off}, {verdict[-300:]}"
                      + ("" if code == 0 else "\n" + out[-600:]))


def judge(m, case: str) -> tuple[bool, str]:
    """Случай. Поломанная копия ответила не той формой — случай не прошёл, а не трассировка приёмки."""
    try:
        return CASES[case][1](m)
    except (AttributeError, TypeError, KeyError, IndexError, ValueError, OSError, m.SettingsRefused) as e:
        return False, f"{type(e).__name__}: {e}"


def main() -> int:
    global ROOT
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--break", dest="break_name", choices=[*BREAKS, *VERIFY_BREAKS], help="только одна нарочная поломка")
    ap.add_argument("--no-build", action="store_true", help="без случая ⑱: не собирать контур")
    a = ap.parse_args()
    print(f"⚖️ испытуется: {SCRIPTS / 'mezo_hooks.py'}, сборщик — {BUILDER}")
    text, verify = ((SCRIPTS / name).read_text(encoding="utf-8") for name in ("mezo_hooks.py", "verify-install.py"))
    lost = [name for table, body in ((BREAKS, text), (VERIFY_BREAKS, verify)) for name, (old, *_r) in table.items() if body.count(old) != 1]
    if lost:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: текст, который меняет поломка, найден не ровно один раз: {', '.join(lost)}")
    ROOT = mezo_stand.new("bite-hooks-install-")
    os.environ["CLAUDE_CONFIG_DIR"] = str(ROOT / "человек")
    failed, names, caught, skipped = [], [a.break_name] if a.break_name else [*BREAKS, *VERIFY_BREAKS], 0, []

    def say(ok: bool, words: str, detail: str) -> None:
        print(f"{'✅' if ok else '🔴'} {words}" + "".join(f"\n   {s}" for s in detail.splitlines()[:12] if not ok or len(s) < 200))

    clean = load(text)
    for case, (title, _run) in CASES.items():
        ok, detail = judge(clean, case)
        say(ok, f"{case} {title}", "" if ok else detail)
        failed += [] if ok else [case]
    root = None
    if a.no_build or not BUILDER.is_file():
        why = "снят ключом --no-build" if a.no_build else "сборщика рядом нет: он есть только в пакете"
        print(f"⚪ {WHOLE} не ставился: {why}")
    else:
        root, out = build()
        ok, detail = whole_way(root) if root else (False, "сборка не прошла:\n" + out[-1500:])
        say(ok, f"{WHOLE} {WHOLE_TITLE}", detail)
        failed += [] if ok else [WHOLE]

    for name in names:
        old, new, case = {**BREAKS, **VERIFY_BREAKS}[name]
        if name in VERIFY_BREAKS and not root:
            skipped.append(name)
            continue
        if name in VERIFY_BREAKS:
            tool = root / ".mezosync" / "scripts" / f"verify-broken-{next(COUNT)}.py"
            tool.write_text(verify.replace(old, new), encoding="utf-8")
            ok, detail = whole_way(root, tool.name)
        else:
            ok, detail = judge(load(text.replace(old, new)), case)
        caught += not ok
        say(not ok, f"нарочная поломка «{name}»: случай {case} {'прошёл — поломка НЕ ПОЙМАНА' if ok else 'провален'}", detail[:300])
    if skipped:
        print(f"⚪ НЕ ПРОВЕРЕНО: контур не собирался, поломки {', '.join(skipped)}")
    whole = not a.no_build and BUILDER.is_file()
    if not whole:
        mezo_stand.accepted_with_skips()
    good, total = not failed and caught == len(names) - len(skipped), len(CASES) + whole
    print(f"\n{'🔴 НЕ ПРИНЯТА' if not good else '✅ ПРИНЯТА' if whole else '⚪ ПРИНЯТА НЕ ЦЕЛИКОМ'} — ИТОГ: случаев пройдено "
          f"{total - len(failed)} из {total}" + (f", провалено {' '.join(failed)}" if failed else "")
          + f" · нарочных поломок поймано {caught} из {len(names)}")
    return mezo_stand.finish(1 if not good else 0 if whole else 2)


if __name__ == "__main__":
    sys.exit(main())
