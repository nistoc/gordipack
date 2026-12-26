#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""count-db-opens — счёт во время работы: какие программы на Python открыли базу SQLite, каким местом кода и сколько раз.

    python vnext/tools/count-db-opens.py python <контур>/.mezosync/scripts/db-q.py "SELECT 1"
    python vnext/tools/count-db-opens.py --db <контур>/.mezosync/mezosync.db python <контур>/.mezosync/scripts/guard-all.py
    python vnext/tools/count-db-opens.py --db <база> --commands <файл>        # несколько команд: по одной в строке

ЗАЧЕМ. Проверка guard-wall-readers.py судит по тексту: где в коде пакета стоит открытие базы. Здесь — что открылось на самом деле
за прогон: одна команда роли поднимает другие программы, и каждая открывает базу сама. Перенос чтения за службу закончен, когда
для базы контура здесь остаются только названные исключения.

КАК. Команда идёт с переменной PYTHONPATH, где первым стоит временный каталог с файлом sitecustomize.py: Python исполняет его при
старте каждого процесса, и он подписывается на событие sqlite3.connect (sys.addaudithook). У каждого процесса свой файл журнала
во временном каталоге, на каждое открытие — одна строка JSON: программа, база, место кода. Прежний PYTHONPATH остаётся следом.

КЛЮЧИ (стоят раньше команды):
  --db <файл> ......... считать только открытия этого файла; пути сравниваются полными. Без ключа — все базы, и в памяти тоже
  --commands <файл> ... команды по одной в строке, пути — прямыми косыми; пустые строки и строки с «#» пропускаются

ВЫВОД. Таблица «сколько раз · программа · место · база» — обычным выводом; то, что печатают сами команды, уходит в поток ошибок.

ГРАНИЦА. Не видны процессы Python с ключами -I, -E или -S (PYTHONPATH или sitecustomize они не читают), процессы, которым программа
сама заменила PYTHONPATH, и программы не на Python, в том числе служба. Считается попытка открыть: база, которая не открылась, тоже
в счёте. «file:…» всегда читается как адрес: был ли у вызова uri=True, событие не говорит. Если у процесса есть свой
sitecustomize.py, на время счёта он не исполняется. Запись, которую журнал не принял, теряется молча: программу, которую меряют,
счёт ронять не вправе.

КОД ВЫХОДА. 0 — сосчитано · 1 — сосчитано, но команда кончилась не нулём: счёт может быть неполным · 2 — сосчитать не удалось
(команда не запустилась, ни один процесс Python не попал в счёт, файла --db нет) — словами. Итог — ПЕРВОЙ и ПОСЛЕДНЕЙ строкой.
"""
import argparse
import collections
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote

# исполняется в каждом процессе Python меряемой команды; JOURNAL подставляется при запуске
HOOK = '''\
import json, os, sys, time, _thread

JOURNAL = os.path.join({journal!r}, "%d-%d.jsonl" % (os.getpid(), time.time_ns()))
LOCK = _thread.RLock()


def append(data):
    fd = os.open(JOURNAL, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)


def note_open(event, args):
    if event != "sqlite3.connect":
        return
    try:
        caller = sys._getframe(1)
        line = json.dumps({{"program": (getattr(sys, "argv", None) or ["?"])[0], "db": os.fsdecode(args[0]), "cwd": os.getcwd(),
                           "file": caller.f_code.co_filename, "line": caller.f_lineno}})
        with LOCK:
            append(line.encode("ascii") + b"\\n")
    except Exception:
        pass


try:
    append(b"")
except Exception:
    pass
sys.addaudithook(note_open)
'''


def opened_file(text, cwd):
    """Полный путь открытой базы; None — база в памяти или временная, файла у неё нет."""
    memory = text in ("", ":memory:")
    if text.startswith("file:"):
        address, _, query = text[5:].partition("#")[0].partition("?")
        if address.startswith("//"):                    # file://<узел>/путь — узел пуст или localhost
            address = "/" + address[2:].partition("/")[2]
        text = unquote(address)
        memory = text in ("", ":memory:") or "mode=memory" in query.split("&")
        if re.match(r"/[A-Za-z]:", text):               # file:///C:/… → C:/…
            text = text[1:]
    return None if memory else (Path(cwd) / text).resolve()


def code_path(name, cwd):
    """Полный путь программы: одну и ту же зовут и полным путём, и коротким. Не файл («-c», <string>) — имя как есть."""
    path = Path(cwd) / name
    return str(path.resolve()) if path.is_file() else name


def read_commands(path):
    lines = [ln.strip() for ln in Path(path).read_text(encoding="utf-8-sig").splitlines()]
    return [shlex.split(ln) for ln in lines if ln and not ln.startswith("#")]


def run_counted(commands):
    """(записи журнала, сколько процессов Python попало в счёт, коды команд). OSError — команда не запустилась."""
    with tempfile.TemporaryDirectory(prefix="count-db-opens-", ignore_cleanup_errors=True) as tmp:
        journal = Path(tmp) / "journal"
        journal.mkdir()
        (Path(tmp) / "sitecustomize.py").write_text(HOOK.format(journal=str(journal)), encoding="utf-8")
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(x for x in (tmp, os.environ.get("PYTHONPATH")) if x))
        codes = [subprocess.run(c, env=env, stdout=sys.stderr).returncode for c in commands]
        files = sorted(journal.glob("*.jsonl")) if journal.is_dir() else []
        records = [json.loads(ln) for f in files for ln in f.read_text(encoding="ascii").splitlines()]
    if os.path.exists(tmp):
        print(f"⚠️ временный каталог не убран: {tmp}", file=sys.stderr)
    return records, len(files), codes


def main(argv=None):
    ap = argparse.ArgumentParser(description="Счёт открытий баз SQLite программами на Python во время работы команды",
                                 epilog="Код выхода: 0 — сосчитано; 1 — команда кончилась не нулём; 2 — сосчитать не удалось.")
    ap.add_argument("--db", help="считать только открытия этого файла")
    ap.add_argument("--commands", help="файл с командами, по одной в строке")
    ap.add_argument("command", nargs=argparse.REMAINDER, help="команда с аргументами; ключи этой программы — раньше неё")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        command = a.command[1:] if a.command[:1] == ["--"] else a.command
        commands = (read_commands(a.commands) if a.commands else []) + ([command] if command else [])
        if not commands:
            raise ValueError("команда не названа")
        records, processes, codes = run_counted(commands)
        if not processes:
            raise ValueError("ни один процесс Python не попал в счёт: команда не на Python, идёт с ключами -I, -E, -S или журнал "
                             "не записался. Это не «открытий ноль»")
        wanted = Path(a.db).resolve() if a.db else None
        if wanted and not wanted.is_file():
            raise ValueError(f"нет файла базы {wanted} — открытий такого файла быть не может, проверь --db")
    except (ValueError, OSError) as e:
        print(f"⛔ НЕ СОСЧИТАНО: {e.__class__.__name__}: {e}")
        return 2
    counts = collections.Counter()
    for r in records:
        base = opened_file(r["db"], r["cwd"])
        if wanted is None or base == wanted:
            counts[(code_path(r["program"], r["cwd"]), f"{code_path(r['file'], r['cwd'])}:{r['line']}", str(base or "в памяти"))] += 1
    summary = (f"открытий {sum(counts.values())}" + (f" файла {wanted}" if wanted else "")
               + f": программ {len({k[0] for k in counts})}, мест {len({k[1] for k in counts})}; процессов Python {processes}")
    print(summary)
    if counts:
        print("сколько раз · программа · место · база")
    for key, n in sorted(counts.items(), key=lambda x: (-x[1], x[0])):
        print(f"{n} · " + " · ".join(key))
    failed = [(c, code) for c, code in zip(commands, codes) if code]
    for c, code in failed:
        print(f"⚠️ команда кончилась кодом {code}, счёт может быть неполным: {shlex.join(c)}")
    print(summary)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
