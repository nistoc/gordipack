#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""КОМАНДА, БЕРУЩАЯ ПРЕДМЕТ ПО ПОЛОЖЕНИЮ, В ОБЩЕМ ХРАНИЛИЩЕ ЗАХВАТЫВАЕТ ЧУЖОЕ.

🩸 ОПЛАЧЕНО ДВАЖДЫ, РАЗНЫМИ РОЛЯМИ И РАЗНЫМИ КОМАНДАМИ.
    29.07  `git add -A` в общем репозитории унёс в чужой коммит 4 файла соседней роли;
    18.08  правка последнего коммита (`--amend`) пришлась на коммит другой роли, легший
           между двумя попытками. 26 секунд разницы. Его работа (345 строк) цела, но
           на сервере носит чужое сообщение; чинится только разрушающим ходом.
🎯 Класс назвал @COORD правилом `command-picks-target-by-position`: опасна не команда,
а СПОСОБ, которым она выбирает предмет. «Всё вокруг» · «последнее» · «что накопилось» —
в общем хранилище это молча означает «и чужое тоже».

⚖️ ПОЧЕМУ ПРИЗНАК НЕ «АВТОР HEAD НЕ ТЫ» — замер @TAXO (записка #3675), и он снял мою же
первую заявку: под одним именем в контуре коммитят ВСЕ роли. Проверка по автору сказала бы
«твой» и на чужом коммите, то есть смолчала бы ровно в том случае, ради которого заводится.
⇒ Признаки взяты ДРУГИЕ, оба проверяемы замером:
    СОСТАВ ... что эта смена писала своей рукой (журнал ведётся тем же механизмом);
    ВОЗРАСТ .. файл, изменённый ДО начала смены, этой сменой не трогался по построению.
               Начало — первая команда или первая запись чата. У удалённого файла часа нет:
               кто его удалил, неизвестно, и отказ так и говорит.

🪤 И ГЛАВНОЕ РАЗЛИЧЕНИЕ, БЕЗ КОТОРОГО МЕХАНИЗМ БЫЛ БЫ ВРЕДЕН: у него ТРИ исхода, а не два.
    свой ....... пропускаем молча;
    чужой ...... отказ, называющий ЧЕМ отличили и какие файлы чужие — поимённо;
    НЕ ЗНАЮ .... смена ещё не коммитила в этот репозиторий, сравнивать не с чем. Это НЕ
                 «свой»: тихо пропустить здесь значит вернуть ровно ту беду. Отказ говорит
                 отдельными словами, что механизм не знает, и называет выход.

Обработчик события Claude Code, зовёт его entry.py этой папки: перед командой (PreToolUse) он судит, после команды и после
записи файла (PostToolUse) — запоминает, что сделал этот чат. Bash и PowerShell судятся и запоминаются одинаково: commit,
сделанный из PowerShell и не запомненный, дал бы ложный отказ на следующей правке.

КАТАЛОГ у каждой команды строки свой: `git -C`, иначе последний `cd` до неё, иначе каталог чата. Commit запоминается своим,
только если HEAD после команды другой, чем был до неё: иначе неудавшийся commit присвоил бы чужой последний.

ОБХОД — слово MEZO_SHARED_REPO_GUARD=off: в Bash перед самой командой, в PowerShell строкой `$env:…='off';` впереди. Без него
новый чат не смог бы поправить свой же commit из прошлого чата. Готовую строку печатает отказ. Слово читается из текста
команды, потому что в среду hook оно оттуда не попадает; значение в среде самого hook действует, как прежде.
"""
from __future__ import annotations

import contextlib
import functools
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

EVENTS = {"PreToolUse": "Bash|PowerShell", "PostToolUse": "Bash|PowerShell|Write|Edit|NotebookEdit"}

OFF = "off"
SWITCH = "MEZO_SHARED_REPO_GUARD"

# Слово команды: части в кавычках и без них вплотную
ARG = r"""(?:"[^"\n]*"|'[^'\n]*'|\\[ ]|[^\s"'|;&()])+"""
OPTION = rf"\s+(?:-C\s+({ARG})|-c\s+{ARG}|(?!--amend)--?[\w-]+(?:={ARG})?)"
# Команды, выбирающие предмет ПО ПОЛОЖЕНИЮ. Перечисляются не подзащитные (их множество открыто), а сами СПОСОБЫ брать «всё
# вокруг» — ровно то, что правило называет причиной. Строка читается один раз по словам: одно выражение вида «git … commit …
# --amend» на 20 КБ повторов тратило 23 секунды.
TOKEN = re.compile(
    rf"(?P<git>\bgit\b(?:\.exe)?[\"']?(?P<options>(?:{OPTION})*))"
    r"|(?P<commit>\bcommit\b)|(?P<amend>--amend)"
    r"|(?P<all>\badd\b\s+(?:-A|--all|-u|--update|\.)(?=[\s)]|$)|\bstash\b(?!\s+(?:list|show|pop|apply|drop)))"
    r"|(?P<cd>\b(?:cd|chdir|pushd|sl|Set-Location|Push-Location)(?:\s+(?:--|-[PL]|-(?:Literal)?Path))?"
    rf"\s+(?P<folder>{ARG}))"
    r"|(?P<back>\b(?:popd|Pop-Location)\b)|(?P<mark>[|;&()\"'])", re.IGNORECASE)

# Слова оболочки, после которых начинается сама команда: слово обхода ставится за ними, иначе строка не разберётся
LEAD = re.compile(r"(?:[\s({]|!\s|(?:if|then|elif|else|while|until|do|time)\s)*")
OFF_BASH = re.compile(LEAD.pattern + r"(?:\w+=\S*\s+)*" + SWITCH + r"=([\"']?)" + OFF + r"\1(?=\s|$)", re.IGNORECASE)
OFF_POWERSHELL = re.compile(r"\s*\$env:" + SWITCH + r"\s*=\s*([\"']?)" + OFF + r"\1\s*$", re.IGNORECASE)


def commands(line: str) -> list[tuple[int, int]]:
    """Отдельные команды строки: (начало, конец). Границы — ; & | и перевод строки вне кавычек и без знака переноса."""
    found, start, quote = [], 0, ""
    for i, ch in enumerate(line):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch in ";&|" or ch == "\n" and line[max(i - 1, 0)] not in "\\`":
            found.append((start, i))
            start = i + 1
    return [*found, (start, len(line))]


def step(folder: Path, named: str) -> Path:
    """Каталог, названный командой, считая от folder. Нет такого (имя в переменной, ещё не создан) — остаёмся в folder."""
    name = re.sub(r"[\"']", "", named).replace("\\ ", " ").strip()
    if os.name == "nt":
        name = re.sub(r"^/([a-z])(?:/|$)", r"\1:/", name, flags=re.IGNORECASE)      # Git Bash: /c/… вместо C:/…
    there = Path(os.path.normpath(folder / name))       # иначе повторы `cd ..` удлиняли бы путь без конца
    return there if there.is_dir() else folder


def walk(line: str, folder: Path) -> tuple[list[tuple[int, bool, Path]], list[Path]]:
    """→ (команды, берущие предмет по положению: место в строке, правка ли это последнего commit, каталог · каталоги, где
    строка делает commit). Среди первых нет отпущенных обходом, среди вторых есть: такой commit тоже свой."""
    risky, commits, trail, nest, off = [], [], [], [], False
    go = functools.cache(step)                              # каждый каталог ищется на диске один раз
    for start, end in commands(line):
        text = line[start:end]
        off = off or bool(OFF_POWERSHELL.match(text))       # переменная PowerShell действует на всё, что стоит после неё
        free = off or bool(OFF_BASH.match(text))            # приставка Bash — только на команду, перед которой стоит
        place = start + LEAD.match(text).end()
        found, quote, inner = [], "", folder                # inner — каталог внутри кавычек: `cd` из bash -c "…" наружу не действует
        at, called, committed = None, False, False          # каталог git · узнан ли сам вызов, а не слово в пути · был ли commit
        for m in TOKEN.finditer(text):
            kind, here = m.lastgroup, inner if quote else folder
            if kind == "git" and not called:
                at = here
                for option in re.finditer(OPTION, m["options"]):
                    at = go(at, option[1]) if option[1] else at
                called = bool(m["options"]) or text[m.end():m.end() + 1].isspace()
            elif kind in ("cd", "back"):
                if kind == "back" or m["folder"] == "-":
                    here = trail.pop() if trail else here
                else:
                    trail.append(here)
                    here = go(here, m["folder"])
                folder, inner = folder if quote else here, here
            elif kind == "mark" and m[0] in "|;&":          # граница команды и внутри кавычек: bash -c "a && b"
                at, called, committed = None, False, False
            elif m[0] == "(" and not quote:                 # `cd` в скобках после них не действует
                nest.append(folder)
            elif m[0] == ")" and not quote:
                folder = nest.pop() if nest else folder
            elif kind == "commit" and at and not committed:
                committed = True
                commits.append(at)
            elif not free and (kind == "all" and at or kind == "amend" and committed):
                found.append((place, kind == "amend", at))
            for ch in m[0]:
                if ch in "\"'":
                    quote = "" if ch == quote else quote or ch
            inner = inner if quote else folder
        # Правка последнего commit судится одна: «git add -A» рядом с ней — обычно слова сообщения, а не команда
        risky += [danger for danger in found if danger[1]] or found
    return risky, commits


def repository(folder: Path, contour: Path) -> Path | None:
    """Хранилище, в котором сработает команда. None — его нет или каталог вне контура: правило — про общее хранилище ролей.

    Путь — настоящий (resolve): Bash и PowerShell пишут один каталог по-разному (буква диска, короткое имя), а commit,
    запомненный под одним написанием, под другим не нашёлся бы."""
    folder = folder.resolve()
    if not folder.is_relative_to(contour.resolve()):
        return None
    return next((p for p in (folder, *folder.parents) if (p / ".git").exists()), None)


# ── ЖУРНАЛ ЧАТА ────────────────────────────────────────────────────────────────────
# Ключи журнала — данные: по ним читаются и журналы чатов, начатых до переноса файла сюда. Поэтому они не переведены.
def journal_file(event: dict, contour: Path) -> Path:
    return contour / ".mezosync" / ".hook-state" / f"{event.get('session_id') or 'без-имени'}.json"


@contextlib.contextmanager
def locked(path: Path):
    """Журнал чата делят его параллельные вызовы и вызовы его помощников. Не дождались за 2 с — работаем без блокировки:
    потерять запись дешевле, чем остановить чат. Файл .lock остаётся: блокирует не он сам, а система, и до выхода программы."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_suffix(".lock"), "ab") as held:
        for _ in range(100):
            try:
                if os.name == "nt":
                    held.seek(0)
                    msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                time.sleep(0.02)
        yield


def load(path: Path) -> dict | None:
    """Журнал чата. None — файл есть, но не прочитан: это не «пустой журнал», пустой значит «ничего не писала»."""
    if not path.exists():
        return {}
    for _ in range(10):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            return None
        except OSError:                     # Windows: в эту минуту журнал подменяют или его держит антивирус
            time.sleep(0.02)
    return None


@contextlib.contextmanager
def changing(path: Path):
    """Журнал, который можно менять: перечитан под блокировкой, на диск ложится целиком — читающий не увидит половины."""
    with locked(path):
        journal = load(path) or {}
        journal["начало"] = journal.get("начало") or time.time()
        yield journal
        text = json.dumps(journal, ensure_ascii=False)
        fd, fresh = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.")
        with open(fd, "w", encoding="utf-8") as f:
            f.write(text)
        for _ in range(20):
            try:
                return os.replace(fresh, path)
            except PermissionError:         # Windows: журнал в эту минуту открыт — соседом без блокировки или антивирусом
                time.sleep(0.02)
        os.unlink(fresh)
        path.write_text(text, encoding="utf-8")


def git(root: Path, *args) -> tuple[int, str]:
    try:
        r = subprocess.run(["git", "-C", str(root), "-c", "core.quotepath=false", *args],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return r.returncode, (r.stdout or "")


def head_of(root: Path | str) -> str:
    """Последний commit хранилища; пустая строка — его ещё нет."""
    code, head = git(root, "rev-parse", "HEAD")
    return head.strip() if code == 0 else ""


def record(event: dict, contour: Path) -> None:
    path, given = journal_file(event, contour), event.get("tool_input") or {}
    written, moved = "", {}
    if event.get("tool_name") in ("Write", "Edit", "NotebookEdit"):
        written = str(given.get("file_path") or given.get("notebook_path") or "")
    else:
        with locked(path):
            before = (load(path) or {}).get("до", {}).get(call_of(event))
        if before is None:                  # HEAD до команды не записан: сравнить не с чем, верим самой команде
            _, commits = walk(str(given.get("command") or ""), Path(event.get("cwd") or "."))
            before = {str(root): None for root in {repository(folder, contour) for folder in commits} if root}
        for root, was in before.items():    # git — до блокировки: на занятой машине он запускается секундами
            head = head_of(root)
            if head and head != was:
                moved[root] = head
    with changing(path) as journal:
        if written and written not in journal.setdefault("писала", []):
            journal["писала"].append(written)
        journal.get("до", {}).pop(call_of(event), None)
        # Запоминаем HEAD ПОСЛЕ нашего коммита: с ним и сравним при правке.
        journal.setdefault("коммиты", {}).update(moved)


def call_of(event: dict) -> str:
    """Метка вызова: одна и та же до команды и после неё."""
    return str(event.get("tool_use_id") or "")


def remember_heads(event: dict, contour: Path, roots: set[Path]) -> None:
    """Перед командой с commit: какой HEAD был до неё."""
    heads = {str(root): head_of(root) for root in roots}
    with changing(journal_file(event, contour)) as journal:
        before = journal.setdefault("до", {})
        before[call_of(event)] = heads
        for old in list(before)[:-20]:      # вызовы, после которых события не было: команда не удалась или запрещена
            del before[old]


# ── СУД ────────────────────────────────────────────────────────────────────────────
def amend_refusal(root: Path, journal: dict | None) -> str:
    """Почему правка последнего commit не проходит; пустая строка — проходит."""
    if journal is None:
        return ("⛔ ПРАВКА ПОСЛЕДНЕГО КОММИТА: журнал этого чата НЕ ПРОЧИТАН, чей это коммит — "
                "неизвестно. Это не «твой»: в общем хранилище «последний» перестаёт "
                "означать «мой» молча. 👉 Посмотри сам: git log -1 --stat.")
    mine = (journal.get("коммиты") or {}).get(str(root))
    if not mine:
        return ("⛔ ПРАВКА ПОСЛЕДНЕГО КОММИТА: этот чат ещё НЕ КОММИТИЛ в этот "
                f"репозиторий ({root.name}), поэтому сравнивать не с чем — чей сейчас "
                "последний коммит, механизм НЕ ЗНАЕТ. Тихо пропустить значило бы вернуть "
                "случай 18.08: правка легла на коммит другой роли, и его работа ушла "
                "на сервер под чужим именем. 👉 Посмотри сам: git log -1 --stat.")
    code, head = git(root, "rev-parse", "HEAD")
    head = head.strip()
    if code != 0 or not head or head == mine:
        return ""
    _, foreign = git(root, "show", "--name-only", "--format=%h · %s", head)
    return ("⛔ ПОСЛЕДНИЙ КОММИТ УЖЕ НЕ ТВОЙ. После твоего коммита в этом репозитории "
            "появился другой — правка пришлась бы на него, и чужая работа ушла бы "
            "под твоим сообщением (так было 18.08: 26 секунд разницы).\n"
            f"   твой был ....... {mine[:12]}\n"
            f"   сейчас HEAD .... {head[:12]}\n"
            f"   а это в нём: {' | '.join(foreign.split(chr(10))[:6])}\n"
            "   ⚖️ Отличили НЕ по автору: под одним именем коммитят все роли. "
            "Отличили по тому, что HEAD сдвинулся после твоей записи.")


def everything_refusal(root: Path, journal: dict | None) -> str:
    """Что чужое захватит команда «всё вокруг»: берём незаписанное и вычитаем СВОЁ. Пустая строка — чужого нет."""
    # all: иначе новую папку git отдаёт одной строкой, и файл соседа в ней прячется за возрастом папки
    code, state = git(root, "status", "--porcelain", "--untracked-files=all")
    if code != 0:
        return ""
    journal = journal or {}
    began = journal.get("начало") or time.time()
    own = {os.path.normcase(os.path.realpath(p)) for p in (journal.get("писала") or [])}
    foreign = []
    for line in state.splitlines():
        name = line[3:].strip().strip('"')
        if " -> " in name:                      # переименование: берём цель
            name = name.split(" -> ", 1)[1]
        full = root / name
        if os.path.normcase(os.path.realpath(full)) in own:
            continue
        try:
            # ВОЗРАСТ: изменённое ДО начала смены этой сменой не трогалось по построению.
            if full.exists() and full.stat().st_mtime >= began:
                continue
        except OSError:
            pass
        foreign.append(name + (" (удалён, кем — неизвестно)" if "D" in line[:2] else ""))
    if not foreign:
        return ""
    shown = "\n".join(f"   · {name}" for name in foreign[:8])
    more = f"\n   … и ещё {len(foreign) - 8}" if len(foreign) > 8 else ""
    return ("⛔ КОМАНДА БЕРЁТ «ВСЁ ВОКРУГ», А ВОКРУГ ЛЕЖИТ ЧУЖОЕ. В этом репозитории "
            f"({root.name}) есть незаписанные изменения, которых за этим чатом НЕ ЗАМЕЧЕНО:\n"
            f"{shown}{more}\n"
            "   ⚖️ Отличили замером, а не по автору: этих файлов нет среди записанных "
            "этим чатом, и они изменены до его начала.\n"
            "   👉 Добавляй ПОИМЁННО: git add <файл> <файл>. Так 29.07 в чужой коммит "
            "уехали 4 файла соседней роли.")


def judge(event: dict, contour: Path) -> dict | None:
    if not journal_file(event, contour).exists():
        with changing(journal_file(event, contour)):    # начало чата — до первой команды: файл, созданный ею, уже не старше чата
            pass
    line = str((event.get("tool_input") or {}).get("command") or "")
    risky, commits = walk(line, Path(event.get("cwd") or "."))
    roots = {folder: repository(folder, contour) for folder in {*commits, *(folder for *_, folder in risky)}}
    # Судятся ВСЕ опасности строки: `git add -A && git commit --amend` забирает чужое и тогда, когда commit свой
    threats = {(amend, roots[folder]) for _, amend, folder in risky if roots[folder]}
    why = {}
    if threats:
        path = journal_file(event, contour)
        with locked(path):
            journal = load(path)
        why = {(amend, root): (amend_refusal if amend else everything_refusal)(root, journal)
               for amend, root in sorted(threats)}
    refusals = [text for text in why.values() if text]
    if not refusals:
        committed = {roots[folder] for folder in commits if roots[folder]}
        if committed:
            remember_heads(event, contour, committed)
        return None
    if event.get("tool_name") == "PowerShell":
        retry = f"$env:{SWITCH}='{OFF}'; {line}"
    else:
        retry = line
        # с конца: вставка не сдвигает места, которые ещё впереди
        for at in sorted({at for at, amend, folder in risky if why.get((amend, roots[folder]))}, reverse=True):
            retry = f"{retry[:at]}{SWITCH}={OFF} {retry[at:]}"
    return {"deny": "\n\n".join(refusals) + f"\nПосмотрел, и всё это твоё — повтори так:\n{retry}"}


def handle(event: dict, contour: Path) -> dict | None:
    if (os.environ.get(SWITCH) or "").strip().lower() == OFF:
        return None
    if event["hook_event_name"] == "PostToolUse":
        return record(event, contour)
    return judge(event, contour)
