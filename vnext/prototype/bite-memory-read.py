#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ПРИЁМКА: память ролей читает служба — команды памяти файл базы сами не открывают, а без службы отказывают словами.

ПОВОД (карточка 806, пункт ①). read-phoenix.py, save-phoenix.py, memory-archive.py и memory-records.py открывали файл базы
сами; теперь строки им отдаёт служба (mezo_read.py), а отметку «подсказка показана роли» пишет она же (mezo_hints.py).

ЧЕМ СУДИТСЯ. Счётчик открытий: sitecustomize.py в PYTHONPATH ставит в каждый процесс Python обработчик событий аудита и пишет
в файл, КАКОЙ модуль позвал sqlite3.connect. Свой вызов из команды памяти или её модулей — провал. Поимённый перечень NEIGHBOURS —
общие модули, которые ещё открывают базу сами: перевели модуль — случай ② велит убрать его отсюда.

ЧТО СУДИТСЯ — на стенде, живая база только читается:
  ① каждая команда отвечает по делу, а базу не открывает ни она, ни модули памяти — и на показ, и в холостом прогоне, и при записи
  ② счётчик не слеп: программа, открывшая базу сама, в нём видна; модуль из перечня NEIGHBOURS открывает базу на деле
  ③ службы нет: код 69 и причина у каждой команды, ответа «ничего не нашлось» нет
  ④ файла базы нет: прежние слова «БД не найдена» и код 1
  ⑤ подсказка read-phoenix.py: первый показ целиком, второй — строкой; отметка в базе
  ⑥ подсказка у программы, которая ещё держит sqlite3: путь базы называет само соединение, отметку пишет служба
  ⑦ у вызывающего незавершённая запись: подсказка целиком и сразу — служба не ждёт того, кто ждёт её
  ⑧ у вызывающего копия базы в памяти (холостой прогон): отметки в живом файле нет, даже если путь назван
  ⑨ службы нет: подсказка целиком, отметки нет, вызывающий работает дальше, в потоке ошибок ни знака
  ⑩ регистр: fold службы сворачивает латиницу и кириллицу как str.casefold(); отбор записей находит «ёЛкУ», а «е» и «ё» различает

ЗОВУТ ТАК:
    python bite-memory-read.py             случаи
    python bite-memory-read.py --break     и нарочные поломки: замены в копиях программ, сборка службы не нужна
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_paths    # noqa: E402
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402

NO_SERVICE = 69
ROLE, SECTION = "PROBE", "state"
FIRST = "## Сейчас\nвешаю гирлянду на ЁЛКУ\n\n## Дальше\nследующий шаг — сверка\n"
SECOND = FIRST + "\n## Замер\nчислом: 7 из 7\n"
THIRD = SECOND + "\n## Итог\nсверка сошлась\n"
SEAT = ("--role", ROLE, "--section", SECTION)

# Команда · ключи · что обязано быть в её ответе. Пишущие стоят последними: до них разбирается база, посаженная seed()
CALLS = (
    ("read-phoenix.py", ("--role", ROLE), "вешаю гирлянду на ЁЛКУ"),
    ("read-phoenix.py", ("--list",), f"{ROLE}  секций 1/"),
    ("save-phoenix.py", (*SEAT, "--read"), "вешаю гирлянду на ЁЛКУ"),
    ("save-phoenix.py", (*SEAT, "--history"), f"ВЕРСИИ {ROLE}/{SECTION}"),
    ("save-phoenix.py", (*SEAT, "--body", THIRD, "--dry-run"), "✔ сличение после записи"),
    ("memory-archive.py", ("--role", ROLE, "--find", "мишура"), "найдено кусков 1"),
    ("memory-archive.py", SEAT, "  Дальше"),
    ("memory-records.py", ("--role", ROLE), f"ПАМЯТЬ {ROLE} ЗАПИСЯМИ: 3 записей"),
    ("memory-records.py", ("--role", ROLE, "--отобрать", "сверка"), "записей 1"),
    ("save-phoenix.py", (*SEAT, "--body", THIRD), "✔ сличение после записи"),
    ("save-phoenix.py", (*SEAT, "--restore", "1"), "✔ сличение после записи"),
)
TOOLS = tuple(dict.fromkeys(tool for tool, _args, _words in CALLS))
NEIGHBOURS = {"lease.py", "backlog_view.py", "machine_layer.py", "mezo_paths.py"}

COUNTER = '''# -*- coding: utf-8 -*-
import os
import sys


def note(event, args):
    if event == "sqlite3.connect":
        caller = os.path.basename(sys._getframe(1).f_code.co_filename)
        with open(os.environ["PROBE_OPENINGS"], "a", encoding="utf-8") as log:
            log.write(caller + "\\n")


sys.addaudithook(note)
'''

# Программа рядом с копией mezo_hints.py: зовёт подсказку дважды и печатает последней строкой, что вышло
PROBE = '''# -*- coding: utf-8 -*-
import json
import sqlite3
import sys
import time

import mezo_hints
import mezo_read

db, part = sys.argv[1], sys.argv[2]
result = {}
if part == "opens":
    sqlite3.connect(db).close()
elif part == "fold":
    letters = "".join(map(chr, range(0x20, 0x530)))
    folded = mezo_read.connect(db, __file__).execute("SELECT fold(?)", (letters,)).fetchone()[0]
    result["same"] = folded == letters.casefold()
else:
    path = None
    if part == "none":
        conn, path = None, db
    else:
        conn = sqlite3.connect("file:" + db.replace(chr(92), "/") + "?mode=" + ("rw" if part == "unfinished" else "ro"), uri=True)
    if part == "unfinished":
        conn.execute("INSERT INTO hint_seen (role, hint_key, content_hash, shown_at) VALUES ('PROBE', 'чужой ключ', 'x', 'x')")
    elif part == "memory":
        source, path = conn, db
        conn = sqlite3.connect(":memory:")
        source.backup(conn)
    began = time.monotonic()
    result["full"] = [mezo_hints.подсказка(conn, "PROBE", "проба " + part, "ТЕКСТ ПОДСКАЗКИ", db_path=path) for _ in range(2)]
    result["seconds"] = round(time.monotonic() - began, 1)
print(json.dumps(result))
'''


def seed(root: Path) -> Path:
    """Контур стенда: пустая база по схеме живой, роль, две версии раздела (пишет служба) и кусок архива. → путь базы."""
    db = root / "seed" / ".mezosync" / "mezosync.db"
    db.parent.mkdir(parents=True)
    mezo_stand.empty_db(mezo_paths.live_db(), db)
    mezo_stand.seed_roles(db, [ROLE])
    for body in (FIRST, SECOND):
        done = subprocess.run([sys.executable, "-X", "utf8", str(mezo_target.script("save-phoenix.py")), "--db", str(db), *SEAT,
                               "--body", body], env=mezo_stand.stand_env(db.parents[1], MEZO_ROLE=ROLE), capture_output=True,
                              text=True, encoding="utf-8", errors="replace")
        if done.returncode:
            mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: память стенда не посажена — код {done.returncode}: "
                              f"{(done.stderr or done.stdout).strip()[-500:]}")
    con = sqlite3.connect(db)
    con.execute("INSERT INTO phoenix_archive (role, section, topic, body, body_chars, moved_at, moved_by) "
                "VALUES (?, ?, 'Прошлое', 'снята мишура', 12, '2026-01-01T00:00:00', ?)", (ROLE, SECTION, ROLE))
    con.commit()
    con.close()
    return db


class Bench:
    """Копии программ, их база и счётчик открытий; один на прогон — обычный или с поломкой."""

    def __init__(self, root: Path, seeded: Path, edits: dict[str, str], *, service: bool = True):
        self.tools = root / "tools"
        for tool in TOOLS:
            mezo_stand.copy_tool(HERE / tool if tool.startswith("memory-") else mezo_target.script(tool), self.tools)
        for name, text in edits.items():
            (self.tools / name).write_text(text, encoding="utf-8", newline="\n")
        (self.tools / "probe.py").write_text(PROBE, encoding="utf-8", newline="\n")
        if not service:
            (self.tools / "wall-origin.txt").write_text(f"{(root / 'нет' / 'gordi-wall').as_posix()}\n{self.tools.as_posix()}\n",
                                                        encoding="utf-8", newline="\n")
        self.container = root / "contour"
        self.db = self.container / ".mezosync" / "mezosync.db"
        self.db.parent.mkdir(parents=True)
        shutil.copyfile(seeded, self.db)
        (root / "counter").mkdir()
        (root / "counter" / "sitecustomize.py").write_text(COUNTER, encoding="utf-8", newline="\n")
        self.log = root / "openings.txt"
        self.env = mezo_stand.stand_env(self.container, MEZO_ROLE=ROLE, PYTHONPATH=str(root / "counter"),
                                        PROBE_OPENINGS=str(self.log))

    def run(self, tool: str, *args) -> subprocess.CompletedProcess:
        self.log.write_text("", encoding="utf-8")
        return subprocess.run([sys.executable, "-X", "utf8", str(self.tools / tool), *map(str, args)], env=self.env,
                              cwd=self.container, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)

    def opened(self) -> set[str]:
        """Модули, которые в последнем запуске открыли базу сами."""
        return set(self.log.read_text(encoding="utf-8").split())

    def probe(self, part: str) -> tuple[subprocess.CompletedProcess, dict]:
        done = self.run("probe.py", self.db, part)
        try:
            return done, json.loads(done.stdout.splitlines()[-1])
        except (IndexError, ValueError):
            return done, {}

    def marks(self, key: str) -> int:
        con = sqlite3.connect(self.db)
        try:
            return con.execute("SELECT COUNT(*) FROM hint_seen WHERE role = ? AND hint_key = ?", (ROLE, key)).fetchone()[0]
        finally:
            con.close()


def told(done: subprocess.CompletedProcess) -> str:
    return f"код {done.returncode} · вывод: {done.stdout.strip()[-300:]} · ошибки: {done.stderr.strip()[-500:]}"


def judge(root: Path, seeded: Path, edits: dict[str, str] | None = None, only: str | None = None, show: bool = True) -> list[str]:
    """Прогнать случаи; вернуть номера не прошедших."""
    failed: list[str] = []

    def case(number: str, name: str, ok: bool, detail: str = "") -> None:
        if not ok:
            failed.append(number)
        if show or not ok:
            print(f"{'✅' if ok else '🔴'} {number} {name}" + (f"\n     {detail}" if detail and not ok else ""))

    def wanted(*numbers: str) -> bool:
        return only is None or only in numbers

    bench = Bench(root / "with", seeded, edits or {})
    lost = Bench(root / "without", seeded, edits or {}, service=False) if wanted("③", "⑨") else None

    if wanted("⑤"):
        key = "read-phoenix-canon"
        shows = [bench.run("read-phoenix.py", "--db", bench.db, "--role", ROLE) for _ in range(2)]
        whole = ["📌 КАНОН" in done.stdout for done in shows]
        case("⑤", "read-phoenix.py: подсказка целиком один раз, дальше строкой", whole == [True, False]
             and f"подсказка «{key}» показана" in shows[1].stdout and bench.marks(key) == 1,
             f"целиком: {whole}, отметок {bench.marks(key)} · {told(shows[1])}")
    if wanted("①", "②"):
        neighbours: set[str] = set()
        for tool, args, words in CALLS:
            done = bench.run(tool, "--db", bench.db, *args)
            own = bench.opened() - NEIGHBOURS
            neighbours |= bench.opened() & NEIGHBOURS
            shown = " ".join(a.splitlines()[0] for a in args)
            if wanted("①"):
                case("①", f"{tool} {shown}: ответ есть, базу открывает служба", done.returncode == 0 and words in done.stdout and not own,
                     f"базу открыли сами: {', '.join(sorted(own)) or 'никто'} · {told(done)}")
        if wanted("②"):
            done, _ = bench.probe("opens")
            case("②", "счётчик видит программу, открывшую базу сама", bench.opened() == {"probe.py"}, f"{bench.opened()} · {told(done)}")
            case("②", f"ещё открывают базу сами: {', '.join(sorted(NEIGHBOURS)) or 'никто'}", neighbours == NEIGHBOURS,
                 f"больше не открывают, уберите из NEIGHBOURS: {', '.join(sorted(NEIGHBOURS - neighbours))}")
    if wanted("③"):
        for tool, args, _words in CALLS:
            done = lost.run(tool, "--db", lost.db, *args)
            case("③", f"{tool} {' '.join(a.splitlines()[0] for a in args)}: службы нет — код 69 и причина",
                 done.returncode == NO_SERVICE and "служба не найдена" in done.stderr and not done.stdout.strip(), told(done))
    if wanted("④"):
        for tool in TOOLS:
            done = bench.run(tool, "--db", bench.db.parent / "нет.db", *SEAT, *(("--read",) if tool == "save-phoenix.py" else ()))
            case("④", f"{tool}: файла базы нет — «БД не найдена»", done.returncode == 1 and "БД не найдена" in done.stderr
                 and "Traceback" not in done.stderr, told(done))

    def hint(number: str, name: str, place: Bench, part: str, full: list[bool], marks: int, more=lambda done, got: True) -> None:
        done, got = place.probe(part)
        ok = (done.returncode == 0 and got.get("full") == full and place.marks("проба " + part) == marks
              and done.stdout.count("ТЕКСТ ПОДСКАЗКИ") == full.count(True) and more(done, got))
        case(number, name, ok, f"{got}, отметок {place.marks('проба ' + part)} · {told(done)}")

    if wanted("⑥"):
        hint("⑥", "соединение sqlite3 без db_path: второй показ — строкой, отметку записала служба", bench, "path", [True, False], 1,
             lambda done, got: "mezo_hints.py" not in bench.opened())
    if wanted("⑦"):
        hint("⑦", "незавершённая запись вызывающего: подсказка сразу, отметки нет", bench, "unfinished", [True, True], 0,
             lambda done, got: got["seconds"] < 4)
    if wanted("⑧"):
        hint("⑧", "копия базы в памяти: отметки в живом файле нет", bench, "memory", [True, True], 0)
    if wanted("⑨"):
        for part, name in (("path", "у вызывающего соединение"), ("none", "у вызывающего только путь")):
            hint("⑨", f"службы нет, {name}: подсказка целиком, вызывающий не падает", lost, part, [True, True], 0,
                 lambda done, got: not done.stderr.strip())
    if wanted("⑩"):
        done, got = bench.probe("fold")
        case("⑩", "fold службы сворачивает латиницу и кириллицу как str.casefold()", got.get("same") is True, told(done))
        for word, count in (("ёЛкУ", 1), ("елку", 0)):
            done = bench.run("memory-records.py", "--db", bench.db, "--role", ROLE, "--отобрать", word)
            case("⑩", f"отбор по «{word}» — записей {count}", f"→ записей {count}\n" in done.stdout, told(done))
    return failed


# ══ НАРОЧНЫЕ ПОЛОМКИ: имя · файл · образец · замена · какой случай обязан не пройти ══
BREAKS = (
    ("read-phoenix.py открывает файл сам", "read-phoenix.py", "conn = mezo_read.connect(args.db, __file__)",
     "conn = sqlite3.connect(args.db)", "①"),
    ("общее чтение памяти открывает файл само", "mezo_memory.py", "return mezo_read.connect(db, __file__)",
     "return sqlite3.connect(db)", "①"),
    ("холостой прогон снимает копию базы", "save-phoenix.py", "conn = mezo_memory.open_to_read(args.db)\n",
     "conn = dryrun.connect(args.db, True) if args.dry_run else mezo_memory.open_to_read(args.db)\n", "①"),
    ("отказ службы выдан за отсутствие базы", "mezo_memory.py", "except sqlite3.OperationalError:",
     "except (sqlite3.OperationalError, mezo_read.NoService):", "③"),
    ("отсутствие базы не названо", "mezo_memory.py", "except sqlite3.OperationalError:", "except ZeroDivisionError:", "④"),
    ("показ при чтении через службу не отмечен", "mezo_hints.py", 'conn.mark("hint", role=role, key=key, hash=text_hash)', "pass", "⑤"),
    ("путь базы у соединения не спрошен", "mezo_hints.py", "mezo_read.connect(db_path or file, ", "mezo_read.connect(db_path, ", "⑥"),
    ("незавершённую запись не замечают", "mezo_hints.py", "    if conn.in_transaction:\n", "    if False:\n", "⑦"),
    ("копию в памяти принимают за базу", "mezo_hints.py", "    if not file: ", "    if False: ", "⑧"),
    ("отказ службы роняет вызывающего", "mezo_hints.py", "        except (Exception, mezo_read.NoService):  # noqa: BLE001 — в следующий",
     "        except Exception:  # noqa: BLE001 — в следующий", "⑨"),
    ("регистр сворачивает lower() базы", "memory-records.py", '"(fold(subject) LIKE fold(?) OR fold(body) LIKE fold(?))"',
     '"(lower(subject) LIKE lower(?) OR lower(body) LIKE lower(?))"', "⑩"),
)


def source_text(name: str) -> str:
    path = HERE / name if name.startswith("memory-") else mezo_target.script(name)
    return path.read_text(encoding="utf-8")


def breaks(root: Path, seeded: Path) -> int:
    survived = []
    for number, (name, file, old, new, expected) in enumerate(BREAKS, 1):
        print(f"═══ {file}: {name} ═══")
        text = source_text(file)
        if text.count(old) != 1:
            print(f"🔴 НЕ ПОСТАВЛЕНА: образец найден {text.count(old)} раз")
            survived.append(name)
            continue
        failed = judge(root / f"b{number}", seeded, {file: text.replace(old, new)}, only=expected, show=False)
        if expected not in failed:
            survived.append(name)
        print(f"{'✅ поймана' if expected in failed else '🔴 НЕ ПОЙМАНА'}: ждали отказ случая {expected}")
    print("-" * 76)
    print(f"{'🔴' if survived else '✅'} нарочных поломок поймано {len(BREAKS) - len(survived)} из {len(BREAKS)}"
          + (f"; не пойманы: {' · '.join(survived)}" if survived else ""))
    return 1 if survived else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="приёмка чтения памяти ролей через службу")
    parser.add_argument("--break", dest="broken", action="store_true", help="после случаев — нарочные поломки")
    args = parser.parse_args()
    print(f"⚖️ испытуется: {mezo_target.label()}")
    root = mezo_stand.new("memory-read-")
    seeded = seed(root)
    failed = judge(root / "main", seeded)
    print("-" * 76)
    if failed:
        print(f"🔴 НЕ ПРИНЯТО — не прошли случаи: {', '.join(dict.fromkeys(failed))}")
        return 1
    print("✅ ПРИНЯТО: память читает служба, а без неё команды отказывают словами")
    return breaks(root / "breaks", seeded) if args.broken else 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
