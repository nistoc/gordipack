# -*- coding: utf-8 -*-
"""drafts_cleanup.py — ненужные черновики роли раз в сутки уезжают в Корзину сами, а чат этого не ждёт.

ЗАЧЕМ. Убирать за собой роль должна при каждом пробуждении и забывала: одна черновая папка доросла до 115 ГБ.

КАК. Старт чата зовёт at_start(): прошли сутки — уборка идёт отдельным процессом, обход большой папки занимает минуты.
Что нужно, а что нет, решает scratch-folders.py; удаляет он только в Корзину. Папка меньше OVER_GB — он ничего не трогает.
Папку, в пути которой нет номера чата, программа сама не найдёт: чат услышит команду с ключом --folder.
Итог чат услышит со следующим сообщением человека (файл untold-<чат>.txt, договор — в hooks/entry.py). Убирать оказалось
нечего или отказ тот же, что в прошлый раз, — не говорит ничего.

КОГДА. Чат записан за одной ролью, и свод контура несёт оба правила уборки. У нового и у только что очищенного чата роли ещё нет,
поэтому на деле это продолжение и сжатие.

ОТМЕТКА. <каталог базы>/local/drafts-cleanup/<РОЛЬ>-<номер>.json: at — начата, pid, ended — кончена, code, said. Её ставят до
запуска, и номер занимает кто-то один: два старта подряд второй уборки не начнут. Начата, не кончена, а процесса нет —
следующий старт говорит, что уборка оборвалась.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import time
from datetime import datetime, timezone

import mezo_memory
import mezo_paths

RULES = ("stand-lives-while-needed", "own-scratch-folders")
EVERY_H = 24
OVER_GB = 2
STARTING_S = 60         # столько процессу на то, чтобы записать свой номер
LINES = 15              # строк итога в чате; остальное — в отметке
STAMP = "%Y-%m-%d %H:%M:%S"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
APART = NO_WINDOW | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
OUT_OF_JOB = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)        # иначе уборка кончилась бы вместе с hook


def now() -> str:
    return datetime.now(timezone.utc).strftime(STAMP)


def seconds_since(at: str) -> float:
    return (datetime.now(timezone.utc) - datetime.strptime(at, STAMP).replace(tzinfo=timezone.utc)).total_seconds()


def save(path: pathlib.Path, mark: dict) -> None:
    draft = path.with_suffix(".tmp")
    draft.write_text(json.dumps(mark, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    patiently(lambda: os.replace(draft, path))


def patiently(step):
    """Windows не даёт заменить файл, который в этот миг читают, и прочесть тот, который заменяют: повторять до двух секунд."""
    for _ in range(40):
        try:
            return step()
        except PermissionError:
            time.sleep(0.05)
    return step()


def marks(db, role: str) -> list[tuple[int, pathlib.Path]]:
    """Отметки роли, старые сверху."""
    found = (mezo_paths.local_dir(db) / "drafts-cleanup").glob(f"{role}-*.json")
    return sorted((int(p.stem.rpartition("-")[2]), p) for p in found if p.stem.rpartition("-")[2].isdigit())


def load(path: pathlib.Path) -> dict:
    """Отметка; испорченная — уборка, о которой ничего не известно, кроме часа файла."""
    try:
        mark = json.loads(patiently(lambda: path.read_text(encoding="utf-8")))
        datetime.strptime(mark["at"], STAMP)
        return {"pid": 0, "ended": "", "said": [], **mark}
    except (OSError, ValueError, KeyError, TypeError):
        at = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime(STAMP)
        return {"at": at, "pid": 0, "ended": "", "said": []}


def running(mark: dict) -> bool:
    if not mark["pid"]:
        return seconds_since(mark["at"]) < STARTING_S
    import mezo_stand       # большой модуль, а нужен он только здесь
    return seconds_since(mark["at"]) < EVERY_H * 3600 and mezo_stand._pid_alive(mark["pid"])


def at_start(con, db, role: str, chat: str) -> list[str]:
    """Чат роли начался: пора — запустить уборку. Возврат — строки, которые чат должен услышать сейчас."""
    if any(con.named("rule-status", key=key).fetchone() != ("active",) for key in RULES):
        return []
    known, said = marks(db, role), []
    number, path = known[-1] if known else (0, None)
    mark = load(path) if path else None
    if mark and not mark["ended"]:
        if running(mark):
            return []
        said = [f"   · уборка черновиков оборвалась: начата {mark['at'][:16]} UTC, итог неизвестен — замер: python "
                f"{mezo_memory.tool_path('scratch-folders.py').as_posix()} --role {role}"]
        save(path, {**mark, "ended": now(), "code": None})
    if mark and seconds_since(mark["at"]) < EVERY_H * 3600:
        return said
    place = mezo_paths.local_dir(db) / "drafts-cleanup" / f"{role}-{number + 1}.json"
    place.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(place, "x", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"at": now(), "chat": chat, "pid": 0, "ended": "", "said": mark["said"] if mark else []}))
    except FileExistsError:             # этот номер занял другой старт — уборка уже его
        return said
    for _number, old in known[:-1]:
        old.unlink(missing_ok=True)
    try:
        launch(db, place, role, chat)
    except OSError as e:
        save(place, {**load(place), "ended": now(), "code": None})
        said.append(f"   · уборка черновиков не запустилась: {e}")
    return said


def launch(db, place: pathlib.Path, role: str, chat: str) -> None:
    command = [sys.executable, str(pathlib.Path(__file__).resolve()), str(db), str(place), role, chat]
    quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    if os.name != "nt":
        subprocess.Popen(command, start_new_session=True, **quiet)
        return
    try:
        subprocess.Popen(command, creationflags=APART | OUT_OF_JOB, **quiet)
    except PermissionError:             # группа процессов чата никого не отпускает
        subprocess.Popen(command, creationflags=APART, **quiet)


def outcome(done: subprocess.CompletedProcess) -> list[str]:
    """Что из вывода уборки нужно чату: папка и итог с отказами, а не начата — причина. Убирать было нечего — пусто."""
    lines = [line.rstrip() for line in (done.stdout + "\n" + done.stderr).splitlines() if line.strip()]
    folders = [line for line in lines if line.lstrip().startswith("📂")]
    start = next((i for i, line in enumerate(lines) if line.startswith("ИТОГ УБОРКИ")), None)
    if start is not None:
        return [] if done.returncode == 0 and "перенесено 0 " in lines[start] else folders + lines[start:]
    if done.returncode == 0:            # папку своего чата программа не нашла и называет команду, где её назовёт сам чат
        return [line for line in lines if "--folder" in line]
    refusals = [line for line in lines if line.lstrip().startswith("⛔")]
    return folders + (refusals or [f"код {done.returncode}: {lines[-1] if lines else 'вывод пуст'}"])


def clean(db: pathlib.Path, place: pathlib.Path, role: str, chat: str) -> int:
    """Отдельный процесс: убрать, записать итог и передать его чату."""
    mark = {**load(place), "pid": os.getpid()}
    save(place, mark)
    # своя ли это папка, scratch-folders.py узнаёт по среде: hook знает чат из события, и сам процесс этого не унаследует
    env = dict(os.environ, MEZO_ROLE=role, CLAUDE_CODE_SESSION_ID=chat, PYTHONUTF8="1")
    done = subprocess.run([sys.executable, str(mezo_memory.tool_path("scratch-folders.py")), "--role", role, "--apply",
                           "--over-gb", str(OVER_GB)], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
    said, before = outcome(done), mark["said"]
    save(place, {**mark, "ended": now(), "code": done.returncode, "said": said})
    if said and said != before:
        more = [f"   … ещё строк {len(said) - LINES}: {place.as_posix()}"] if len(said) > LINES else []
        state = pathlib.Path(mezo_paths.container_root(__file__)) / ".mezosync" / ".hook-state"
        state.mkdir(exist_ok=True)
        with open(state / f"untold-{chat}.txt", "a", encoding="utf-8") as f:
            f.write("\n".join([f"🧹 MEZO, черновики роли {role}, уборка {mark['at'][:16]}–{now()[11:16]} UTC:", *said[:LINES], *more]) + "\n")
    return done.returncode


if __name__ == "__main__":
    sys.exit(clean(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4]))
