# -*- coding: utf-8 -*-
"""mezo_hooks.py — строки пакета в .claude/settings.json контура: какие положены этой версией, как свести их с настройками
человека, стоят ли они.

Зовут его сборка (init-group.py), обновление (update-tools.py) и проверка установки (verify-install.py). На каждое событие
Claude Code ставится одна строка, и ведёт она в scripts/hooks/entry.py; что на этом событии делать, решают обработчики рядом
с ним. Ни в базу, ни на экран модуль не пишет: запись установки хранит вызывающий, слова печатает он же.

ЗАПИСЬ УСТАНОВКИ — ключ meta.template_hooks:
    {"put": {событие: поставленная строка}, "replaced": {событие: [прежние строки пакета, снятые ради обработчика]},
     "off": [обработчики, выключенные в этом контуре]}
По ней видно, чья рука меняла настройки: строка в записи есть, а в файле нет — сняли руками, такую не возвращаем; в файле
другая — правили руками, не трогаем. Чужие строки и прочие ключи настроек не меняются никогда.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import subprocess
from pathlib import Path
from typing import NamedTuple

RECORD_KEY = "template_hooks"
OFF_AT_BIRTH: tuple[str, ...] = ()          # обработчики, которые пакет никому не включает сам
# Прежний файл → обработчик, который его заменил. Прежняя строка уходит, только когда этот обработчик приехал и включён:
# иначе контур остался бы без проверки, которая работала.
REPLACES = {"hook-pipe-tool-output.py": "pipe_output", "hook-shared-repo-guard.py": "shared_repo",
            "hook-unread-digest.py": "unread_digest"}
MEZO_NAME = ".mezosync"                     # строка настроек одна на все контуры, поэтому и каталог в ней назван один
ENTRY = f"/{MEZO_NAME}/scripts/hooks/entry.py"
# Не «python <путь>»: нет файла — Python выходит с кодом 2, а у Claude Code это «запретить», и контур без .mezosync (свежий
# клон) запер бы и команды, и сообщения владельца. Через runpy отсутствие файла даёт код 1: извещение, работа идёт
RUN = "import runpy,sys; runpy.run_path(sys.argv[1],run_name='__main__')"
SPARE_S = 5                                 # на столько строке дано больше, чем обработчику: ответить должны успеть мы


class SettingsRefused(Exception):
    """Файл настроек не разобрать: менять его вслепую нельзя."""


class Shipped(NamedTuple):
    """Что привезла эта версия пакета."""
    lines: dict[str, dict]                  # событие → строка настроек
    handlers: dict[str, dict]               # обработчик → {событие: инструменты}, выключенные тоже
    broken: dict[str, str]                  # негодный файл → причина


class Plan(NamedTuple):
    path: Path
    settings: dict
    changed: bool
    record: dict
    words: list[str]


def settings_path(scripts: Path) -> Path:
    """Настройки контура — от каталога его программ: база бывает названа и чужая (--db <копия>)."""
    mezo = Path(scripts).resolve().parent
    if mezo.name != MEZO_NAME:
        raise SettingsRefused(f"каталог контура зовётся «{mezo.name}», а строки hook ведут в {MEZO_NAME} — здесь их не ставят")
    return mezo.parent / ".claude" / "settings.json"


def shipped(hooks_dir: Path, off=()) -> Shipped:
    """Обработчики каталога и строки настроек для них. Нет entry.py — в этой версии пакета hook нет."""
    source = Path(hooks_dir) / "entry.py"
    if not source.is_file():
        return Shipped({}, {}, {})
    spec = importlib.util.spec_from_file_location("contour_hooks_entry", source)
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    handlers, broken = entry.read_handlers(Path(hooks_dir))
    asked: dict[str, list[str]] = {}
    for name, events in handlers.items():
        for event, tools in events.items():
            if name not in off:
                asked.setdefault(event, []).append(tools)
    silent = sorted(set(off) & set(handlers))
    command = {"type": "command", "command": "python", "timeout": entry.DEADLINE_S + SPARE_S,
               "args": ["-I", "-c", RUN, "${CLAUDE_PROJECT_DIR}" + ENTRY, *([",".join(silent)] if silent else [])]}
    lines = {}
    for event, wanted in sorted(asked.items()):
        # хоть один обработчик ждёт любой вызов — отбора нет
        matcher = "" if "" in wanted else "|".join(sorted({tool for tools in wanted for tool in tools.split("|")}))
        lines[event] = {**({"matcher": matcher} if matcher else {}), "hooks": [command]}
    return Shipped(lines, handlers, broken)


def read(path: Path) -> dict:
    """Настройки из файла; файла нет — пустые. Не разобрать — SettingsRefused."""
    if not path.is_file():
        return {}
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig"))
        for groups in settings.get("hooks", {}).values():
            for group in groups:
                for hook in group["hooks"]:
                    hook.get("command")
    except (ValueError, AttributeError, KeyError, TypeError) as e:
        raise SettingsRefused(f"{path.as_posix()} не разбирается как настройки Claude Code ({type(e).__name__}: {e})") from e
    return settings


def said_in(hook: dict) -> str:
    return " ".join(map(str, [hook.get("command"), *(hook.get("args") or [])]))


def is_ours(hook: dict) -> bool:
    return ENTRY in said_in(hook)


def successor(hook: dict) -> str | None:
    """Обработчик, заменивший прежнюю строку пакета; None — строка не прежняя."""
    return next((name for old, name in REPLACES.items() if old in said_in(hook)), None)


def lost_file(hook: dict, root: Path) -> Path | None:
    """Файл, который зовёт прежняя строка пакета и которого в контуре нет; файл на месте или путь не разобрать — None."""
    said = said_in(hook)
    old = next((name for name in REPLACES if name in said), None)
    found = old and re.search(rf"""["']([^"']*{re.escape(old)})["']|([^"'\s]*{re.escape(old)})""", said)
    if not found:
        return None
    path = root / re.sub(r"\$\{?CLAUDE_PROJECT_DIR\}?|%CLAUDE_PROJECT_DIR%", lambda _: root.as_posix(), found[1] or found[2])
    return None if path.is_file() else path


def settings_places(path: Path) -> tuple[Path, ...]:
    """Файлы настроек, которые читает Claude Code, по старшинству: местные настройки, настройки контура, человека."""
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return path.with_name("settings.local.json"), path, home / "settings.json"


def callers_of_old_files(scripts: Path) -> dict[str, list[Path]]:
    """Прежний файл hook → файлы настроек, которые его ещё зовут; не зовёт никто — его работу делает обработчик пакета. Настройки не
    разобрать — пусто."""
    try:
        said = {place: [said_in(hook) for groups in read(place).get("hooks", {}).values() for group in groups for hook in group["hooks"]]
                for place in settings_places(settings_path(scripts))}
    except SettingsRefused:
        return {}
    return {old: [place for place, lines in said.items() if any(old in line for line in lines)] for old in REPLACES}


def take_out(groups: list, gone) -> list:
    """Убрать из групп команды, для которых gone(команда) верно; отдать убранное такими же группами."""
    taken = []
    for group in list(groups):
        out = [hook for hook in group["hooks"] if gone(hook)]
        if out:
            taken.append({**group, "hooks": out})
            group["hooks"] = [hook for hook in group["hooks"] if not gone(hook)]
            if not group["hooks"]:
                groups[:] = [g for g in groups if g is not group]
    return taken


def merge(settings: dict, new: Shipped, record: dict | None, restore: bool = False, lost=lambda hook: None) -> tuple[dict, dict, list[str]]:
    """(новые настройки, новая запись установки, слова о каждом шаге). Ничего не пишет. lost — файл строки, которого в контуре нет."""
    settings, record = copy.deepcopy(settings), copy.deepcopy(record or {})
    hooks = settings.get("hooks", {})
    empty = {event for event, groups in hooks.items() if not groups}
    put, replaced, off = record.get("put", {}), record.get("replaced", {}), record.get("off", list(OFF_AT_BIRTH))
    running, words = set(new.handlers) - set(off), []

    for event, groups in hooks.items():
        old = take_out(groups, lambda hook: successor(hook) in running)
        if old:
            replaced.setdefault(event, []).extend(old)
            words.append(f"{event}: прежняя строка пакета снята, её работу делает обработчик "
                         f"{', '.join(sorted({successor(h) for g in old for h in g['hooks']}))}")
    for event in sorted({*new.lines, *put, *hooks}):
        groups = hooks.get(event, [])
        mine = [g for g in groups if any(map(is_ours, g["hooks"]))]
        want = new.lines.get(event)
        if want is None:
            if take_out(groups, is_ours):
                words.append(f"{event}: строка пакета снята — её обработчиков в этой версии нет или они выключены")
            put.pop(event, None)
            continue
        if mine != [want]:
            if event in put and not restore and not mine:
                words.append(f"{event}: строку пакета сняли руками — не возвращаю; вернуть: update-tools.py --restore-hooks --apply")
                continue
            if event in put and not restore and mine != [put[event]]:
                words.append(f"{event}: строка пакета правлена руками — не трогаю; заменить своей: update-tools.py --restore-hooks --apply")
                continue
            at = groups.index(mine[0]) if mine else len(groups)
            take_out(groups, is_ours)
            groups.insert(at, want)
            hooks[event] = groups
            words.append(f"{event}: строка пакета {'обновлена' if mine else 'поставлена'}"
                         + (f", инструменты — {want['matcher']}" if "matcher" in want else ""))
        put[event] = want
    for event, groups in list(replaced.items()):        # обработчика больше нет — прежняя строка возвращается на место
        # без своего файла не возвращается: Python вышел бы с кодом 2, а это «запретить» — и сообщения владельца тоже
        back = take_out(groups, lambda hook: successor(hook) not in new.handlers and not lost(hook))
        if back:
            hooks.setdefault(event, []).extend(back)
            words.append(f"{event}: прежняя строка пакета возвращена — обработчика для неё в этой версии нет")
        words += [f"{event}: прежняя строка пакета НЕ возвращена — файла, который она зовёт, в контуре нет: {lost(hook).as_posix()}"
                  for group in groups for hook in group["hooks"] if successor(hook) not in new.handlers and lost(hook)]
        if not groups:
            del replaced[event]
    hooks = {event: groups for event, groups in hooks.items() if groups or event in empty}
    if hooks or "hooks" in settings:
        settings["hooks"] = hooks
    return settings, {"put": put, "replaced": replaced, "off": sorted(off)}, words


def held_by_hand(planned: Plan, source_hooks: Path, off: list[str], on: list[str]) -> list[str]:
    """События, где выключить или включить обработчик не вышло: строку правили или, для включения, сняли руками, и она
    осталась как есть."""
    new = shipped(source_hooks, planned.record["off"])
    held = set()
    for name in (*off, *on):
        for event in new.handlers.get(name, ()):
            mine = [g for g in planned.settings.get("hooks", {}).get(event, []) if any(map(is_ours, g["hooks"]))]
            if event in new.lines and mine != [new.lines[event]] and (mine or name in on):
                held.add(event)
    return sorted(held)


def plan(scripts: Path, source_hooks: Path, record: dict | None, restore: bool = False) -> Plan:
    """Что изменится в настройках контура. scripts — программы контура; source_hooks — каталог hooks той версии, которую
    ставят: возврат на прежнюю версию считается так же, и строки, которых в ней нет, уходят."""
    path = settings_path(scripts)
    before = read(path)
    new = shipped(source_hooks, (record or {}).get("off", OFF_AT_BIRTH))
    settings, record, words = merge(before, new, record, restore, lambda hook: lost_file(hook, path.parent.parent))
    words += [f"файл обработчика {name}.py не годится, строка для него не поставлена: {why}" for name, why in new.broken.items()]
    changed = settings != before
    if changed and in_git(path):
        words.append(f"{path.as_posix()} лежит в git: изменение появится в git status, решать о нём вам")
    return Plan(path, settings, changed, record, words)


def in_git(path: Path) -> bool:
    try:
        return subprocess.run(["git", "-C", str(path.parent), "ls-files", "--error-unmatch", path.name],
                              capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def write(planned: Plan, keep: Path) -> bool:
    """Записать настройки; прежний файл — копией в keep. True — копия сделана. Порядок вызывающему: сначала это, потом
    запись установки: сбой между ними оставит строки в файле, и следующий запуск признает их своими."""
    path = planned.path
    raw = path.read_bytes() if path.is_file() else b""
    if raw:
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_bytes(raw)
    # отступ и концы строк — как у человека: иначе в git изменился бы весь файл
    indent = re.search(rb"\n([ \t]+)\S", raw)
    text = json.dumps(planned.settings, ensure_ascii=False, indent=indent.group(1).decode() if indent else 2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(path.name + ".new")
    fresh.write_bytes(text.replace("\n", "\r\n" if b"\r\n" in raw else "\n").encode("utf-8"))
    os.replace(fresh, path)
    return bool(raw)


def judge(scripts: Path, record: dict | None) -> tuple[list[str], list[str]]:
    """(строка на каждый обработчик, находки) — для проверки установки."""
    scripts = Path(scripts).resolve()
    record = record or {}
    off = record.get("off", list(OFF_AT_BIRTH))
    new = shipped(scripts / "hooks", off)
    if not new.handlers and not new.broken:
        return ["в этой версии пакета их нет"], []
    findings = [f"файл обработчика {name}.py не годится: {why}" for name, why in new.broken.items()]
    try:
        path = settings_path(scripts)
    except SettingsRefused as e:
        return [str(e)], []                     # такому контуру строк и не ставили: чинить нечего
    try:
        hooks = read(path).get("hooks", {})
    except SettingsRefused as e:
        return [], [*findings, str(e)]
    state, removed, missing = {}, [], []
    for event, want in new.lines.items():
        mine = [g for g in hooks.get(event, []) if any(map(is_ours, g["hooks"]))]
        put = record.get("put", {}).get(event)
        if mine == [want]:
            state[event] = "стоит"
        elif not mine and put:
            state[event] = "СНЯТ РУКАМИ"
            removed.append(event)
        elif not mine or mine == [put]:
            state[event] = "стоит строка прежней версии" if mine else "НЕ СТАВИЛСЯ"
            missing.append(event)
        else:
            state[event] = "строка правлена руками"
    tool = f'python "{(scripts / "update-tools.py").as_posix()}"'
    if removed:
        names = " ".join(f"--hook-off {name}" for name, events in new.handlers.items() if name not in off and set(events) & set(removed))
        findings.append(f"строки сняты руками ({', '.join(removed)}); вернуть: {tool} --restore-hooks --apply · "
                        f"снято нарочно — выключить, чтобы проверка молчала: {tool} {names} --apply")
    if missing:
        findings.append(f"строки не ставились или прежней версии ({', '.join(missing)}); поставить: {tool} --apply")
    lines = []
    for name, events in new.handlers.items():
        for event, tools in events.items():
            ran = scripts.parent / ".hook-state" / f"ran-{event}"
            hour = f"последний запуск {ran.read_text(encoding='utf-8')}" if ran.is_file() else "ещё не запускался"
            lines.append(f"{name} — {event}{f' ({tools})' if tools else ''}: "
                         + ("выключен в этом контуре" if name in off else f"{state[event]}, {hour}"))
    for name, why in probe(path, new).items():
        if name not in new.broken and name not in off:
            findings.append(f"обработчик {name} не загружается: {why}")
    where = switched_off_in(path)
    if where:
        findings.append(f"все hook выключены: disableAllHooks в {where.as_posix()}")
    return lines, findings


def probe(path: Path, new: Shipped) -> dict[str, str]:
    """Запустить команду из строки настроек с пробным событием: {обработчик: причина} о тех, кто не загрузился."""
    if not new.lines:
        return {}
    hook = next(iter(new.lines.values()))["hooks"][0]
    contour = path.parents[1].as_posix()
    argv = [hook["command"], *(a.replace("${CLAUDE_PROJECT_DIR}", contour) for a in hook["args"])]
    try:
        run = subprocess.run(argv, input=b'{"hook_event_name": "ContourProbe"}', capture_output=True, timeout=60)
        return {name: why for name, why in json.loads(run.stdout).items() if why}
    except (OSError, subprocess.TimeoutExpired, ValueError) as e:
        return {"entry.py": f"команда «{hook['command']}» из строки настроек не отработала ({type(e).__name__}: {e})"}


def switched_off_in(path: Path) -> Path | None:
    """Файл, выключающий все hook разом."""
    for place in settings_places(path):
        try:
            value = json.loads(place.read_text(encoding="utf-8-sig"))["disableAllHooks"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        return place if value else None
    return None
