#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""ПРИЁМКА: каждый помощник получает обязательные строки контура, а модель и каталог помощника прежние (карточка 893, ③).

Испытуется scripts/hooks/helper_lines.py — прямо и через entry.py той же папки, как его зовёт Claude Code.

  ① запуск помощника любого вида — в ответе весь текст
  ② каждая строка перечня на месте
  ③ ответ ничего не меняет во входе: есть только текст, событие только «помощник запущен», без отбора по виду
  ④ текст в пакете один; ВСТРЕЧНЫЙ: подложенная вторая копия найдена
  ⑤ через entry.py: Claude Code получает разрешённый по договору ответ с тем же текстом, и ничего, кроме него

    python bite-helper-lines.py [--break]       --break — после случаев нарочные поломки в копии обработчика

⛔ Живого контура не касается: контур для ⑤ — во временном каталоге.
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
IN_PACK = HERE.parent.name == "vnext"
SCRIPTS = Path(NAMED) if NAMED else HERE.parents[1] / "scripts" if IN_PACK else HERE.parent / ".mezosync" / "scripts"
HOOKS = SCRIPTS / "hooks"
# Строка настроек Claude Code зовёт входную программу так же: без оболочки, через runpy
START = [sys.executable, "-I", "-c", "import runpy,sys; runpy.run_path(sys.argv[1],run_name='__main__')"]

# Что обязан услышать помощник → слова, по которым строка узнаётся (не сама строка: текст в пакете один)
REQUIRED = {
    "задание сильнее этих строк": "действует задание",
    "переписку, карточки и память ведёт чат": "карточки задач",
    "ничего не удалять": "не удаляй",
    "разрушающее и рабочая база — нет": "Разрушающих команд",
    "подсказок и фоновых задач не заводить": "подсказок владельцу",
    "новые файлы — в каталоге задания": "в каталоге, названном в задании",
    "вывод не обрезать": "не обрезай",
    "час — командой": "date -u",
    "комментарии не переводить": "Комментарии в коде не переводи",
    "обычные слова": "не знают внутренних прозвищ",
}
AGENTS = ("general-purpose", "Explore", "свой-вид")
SKIP_DIRS = {".git", "node_modules", "__pycache__", "bin", "obj", "wall-build"}
TEXTS = {".py", ".md", ".sql", ".json", ".txt", ".cs", ".tsv", ".yml", ".ps1", ".js", ".ts", ".tsx"}

FAILED: list[str] = []
SHOW = True             # на копии с поломкой случаи не печатаются: их провал — то, чего там ждут


def case(mark: str, title: str, ok: bool, detail: str) -> None:
    if not ok:
        FAILED.append(mark)
    if SHOW:
        print(f"{'✅' if ok else '🔴'} {mark} {title}\n   {detail}")


def started(agent: str) -> dict:
    return {"hook_event_name": "SubagentStart", "session_id": "chat-1", "agent_id": "a1", "agent_type": agent, "cwd": "."}


def copies(root: Path, lines: str) -> list[str]:
    """Файлы, где стоят две строки перечня и больше. Одна строка — ещё не копия: фразу об обычных словах приводит и правило."""
    items = [line[2:] for line in lines.splitlines() if line.startswith("- ")]
    found = []
    for folder, names, files in os.walk(root):
        names[:] = [n for n in names if n not in SKIP_DIRS]
        for name in files:
            if Path(name).suffix in TEXTS:
                text = Path(folder, name).read_text(encoding="utf-8", errors="replace")
                if sum(item in text for item in items) > 1:
                    found.append(Path(folder, name).relative_to(root).as_posix())
    return sorted(found)


def through_entry(contour: Path, handler: Path, event: dict) -> tuple[int, dict]:
    hooks = contour / ".mezosync" / "scripts" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    shutil.copy2(HOOKS / "entry.py", hooks)
    shutil.copy2(handler, hooks / "helper_lines.py")
    r = subprocess.run([*START, str(hooks / "entry.py")], input=json.dumps(event).encode(), capture_output=True,
                       timeout=120, env=mezo_stand.stand_env(contour))
    return r.returncode, json.loads(r.stdout or b"{}").get("hookSpecificOutput", {})


def judge(handler: Path, stand: Path) -> list[str]:
    """Все случаи на одном файле обработчика; отдаёт метки непрошедших."""
    FAILED.clear()
    module = runpy.run_path(str(handler))
    events, lines = module["EVENTS"], module["LINES"]
    replies = [module["handle"](started(agent), stand) for agent in AGENTS]
    case("①", "запуск помощника любого вида — в ответе весь текст", all(r.get("context") == lines for r in replies),
         f"виды: {', '.join(AGENTS)}; знаков {len(lines)}")
    lost = [what for what, words in REQUIRED.items() if words not in lines]
    case("②", "каждая строка перечня на месте", not lost, f"требований {len(REQUIRED)}; нет: {', '.join(lost) or 'таких нет'}")
    case("③", "модель, вид и каталог помощника не меняются",
         events == {"SubagentStart": ""} and all(set(r) == {"context"} for r in replies),
         f"события: {events}; в ответе только текст, вход инструмента обработчик не видит")
    root = SCRIPTS.parent if (SCRIPTS.parent / "vnext").is_dir() else SCRIPTS
    planted = stand / "planted"
    planted.mkdir(exist_ok=True)
    (planted / "second.md").write_text("Помощнику:\n" + lines, encoding="utf-8")
    place = "scripts/hooks/helper_lines.py" if root != SCRIPTS else "hooks/helper_lines.py"
    found = copies(root, lines)
    case("④", "текст в пакете один; подложенная вторая копия найдена",
         found == [place] and copies(planted, lines) == ["second.md"],
         f"искали в {root.as_posix()}; нашли: {', '.join(found) or 'ничего'}")
    code, out = through_entry(stand / "contour", handler, started("Explore"))
    case("⑤", "через entry.py приходит тот же текст и ничего, кроме него",
         code == 0 and out == {"hookEventName": "SubagentStart", "additionalContext": lines},
         f"код {code}, поля ответа: {', '.join(out) or 'нет'}")
    return list(FAILED)


# что сломано · образец в helper_lines.py · замена · случай, который обязан не пройти
BREAKS = (
    ("обработчик не объявляет событие", 'EVENTS = {"SubagentStart": ""}', 'EVENTS = {"SubagentStop": ""}', "⑤"),
    ("строка перечня пропала", "- Ничего не удаляй, в том числе временное и кэш.\n", "", "②"),
    ("строки получает не каждый помощник", '    return {"context": LINES}',
     '    return {"context": LINES if event["agent_type"] == "Explore" else ""}', "①"),
    ("ответ меняет вход помощника",
     '    return {"context": LINES}', '    return {"context": LINES, "updatedInput": {"model": "haiku"}}', "③"),
)


def breaks(handler: Path, stand: Path) -> int:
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
    handler = HOOKS / "helper_lines.py"
    for need in (handler, HOOKS / "entry.py"):
        if not need.is_file():
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет {need}")
    print(f"⚖️ испытуется: {handler}")
    stand = mezo_stand.new("bite-helper-lines-")
    failed = judge(handler, stand)
    print(f"\n{'🔴 НЕ ПРИНЯТО — не прошли: ' + ', '.join(failed) if failed else '✅ СТРОКИ ПОМОЩНИКУ — ПРИНЯТО'} — случаев 5")
    code = 1 if failed else breaks(handler, stand) if args.broken else 0
    mezo_stand.release(stand)       # уборка отложена до исхода прогона
    return code


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
