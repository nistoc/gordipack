#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owner_hour — сверка часа слова владельца с записями чатов: одна на все программы, которые этот час принимают.

Час слова — доказательство права: по нему ищут запись чата. Роль берёт его из подсказки хода, а та знает час вопроса, не
ответа. Судит check-owner-word-hour.py; здесь — где она лежит, её запуск и что значит её ответ. Своей копии суда здесь нет.

Зовут: write-message.py — текстом записки (ask); clean-words.py — ответом целиком и часом из своих ключей (ask с часом);
role-rights.py, track.py, scratch-folders.py и set-rule.py — ключом, где слова и источник лежат одной строкой (mark_of).
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

import mezo_paths

try:
    import refs_check                 # знает оба каталога установки: проверка часа лежит там же, где проверка ссылок
except ImportError:
    refs_check = None

CHECK = "check-owner-word-hour.py"
TEXT_LIMIT_S = 45       # своё чтение записей проверка обрывает через 30 с; сверх того — запуск её процессов
SAID_LIMIT_S = 105      # у слов и часа из ключей — через 90 с
ALIEN, UNCHECKED, NO_WORDS, NO_FORM, NO_EXACT = range(1, 6)     # коды проверки; три последних — у ключа: в записях слов нет ·
#                         в значении нет слов или часа · час назван, но не один точный
REASON_KEY = "--word-hour-reason"
UNSURE = "час с записью чата не сверен"             # пометки ложатся в запись рядом со словом
KEPT = "час оставлен как есть"
FORM = 'чат РОЛЬ ГГГГ-ММ-ДД ЧЧ:ММ UTC, «слова владельца дословно»'
OWNER = re.compile(r"(?<!\w)владел[еь]ц|(?<![\w-])owner\b", re.I)


class NotAccepted(Exception):
    """Слово владельца не принято; текст — отказ для человека."""


def ask(text: str, at: str = "") -> tuple[bool, str]:
    """Чужой ли час, и слова проверки для человека; слов нет — час сошёлся или судить нечего.

    at — час ответа, а text — сами слова владельца; без at text — текст, где слова названы вместе с часом. «Не проверено» —
    не чужой час, но слова об этом есть всегда: записей чата может не быть вовсе (другая машина, CI), а непроверенное не
    должно выглядеть проверенным."""
    code, told = _run("--said" if at else "--file", text, at)
    return code == ALIEN, told


def _run(form: str, text: str, at: str = "") -> tuple[int, str]:
    """Запуск проверки: (её код, её слова для человека). Находка — только вместе со строкой находки: упавшая проверка — не находка."""
    checker = next((p for p in (c.with_name(CHECK) for c in (refs_check.CANDIDATES if refs_check else [])) if p.exists()), None)
    if checker is None:
        return UNCHECKED, f"⚠️ час слова владельца не проверен: {CHECK} не найден"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
            tmp = Path(f.name)
            f.write(text)
        r = subprocess.run([sys.executable, str(checker), form, str(tmp), *(["--at", at] if at else [])], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=TEXT_LIMIT_S if form == "--file" else SAID_LIMIT_S)
    except (OSError, subprocess.SubprocessError) as e:
        return UNCHECKED, f"⚠️ час слова владельца не проверен: {type(e).__name__}: {e}"
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass
    # код 1 бывает и у проверки, упавшей на старте: находку от падения отличает её строка
    if r.returncode in (ALIEN, NO_WORDS) and "🔴" in r.stdout or r.returncode in (NO_FORM, NO_EXACT) and "⛔" in r.stdout:
        return r.returncode, r.stdout.partition("\nИТОГО: ")[0].strip()
    said = [line for line in r.stdout.splitlines() if line.startswith("⚠️")]
    if r.returncode and not said:
        tail = (r.stderr or r.stdout).strip().splitlines() or ["без слов"]
        said = [f"⚠️ час слова владельца не проверен: {CHECK} — код {r.returncode}, {tail[-1][:200]}"]
    return UNCHECKED if said else 0, "\n".join(said)


def add_reason(parser) -> None:
    """Ключ с причиной — один у всех программ, где слово владельца даётся ключом."""
    parser.add_argument(REASON_KEY, metavar="ПРИЧИНА", help="почему слово владельца не сверить с записью чата: у слова, "
                        "которое сверяется, она ляжет рядом; отказа из-за чужого часа ключ не отменяет")


def names_owner(*texts) -> bool:
    """Назван ли владелец в значениях ключей: «владелец», «владельца», «owner» — в любом регистре.

    Узнаётся слово, а не смысл: «без владельца» и «владелец карточки» — тоже он; «совладелец» и «repo-owner» — нет."""
    return any(OWNER.search(text or "") for text in texts)


def mark_of(words: str, at: str = "", *, db, script_file, reason: str | None = None, sample: str = FORM, must: bool = True) -> str:
    """Пометка, которая ляжет в запись рядом со словом владельца; пусто — слова и час сошлись с записью чата.

    words — значение ключа, где слова стоят в «кавычках», at — их час, если он дан другим ключом; sample — готовая форма для
    отказа. must=False — слов или часа может не быть вовсе: тогда одна строка вместо отказа. Причина — для слов, которых в записях
    чатов этого контура нет, для короткого ответа, которого нет в названную минуту, и когда нет дословных слов или точного часа;
    отказа из-за чужого часа она не отменяет. Сверяется только запись в живую базу контура: слово для копии или чужого контура в чатах этого не лежит."""
    if reason is not None:
        reason = " ".join(reason.replace('"', "'").split())
        if not reason:
            raise NotAccepted(f"⛔ причина в {REASON_KEY} пустая: её увидит читатель записи")
    kept = f"{KEPT}: {reason}" if reason else UNSURE
    if not _is_live(db, script_file):
        if not must and not ("«" in words and "UTC" in words):
            return ""
        print(f"⚠️ слово владельца не сверено: база не этого контура — {db}")
        return kept
    code, told = _run("--key", words, at)
    if code == ALIEN:
        raise NotAccepted(f"⛔ СЛОВО ВЛАДЕЛЬЦА НЕ ПРИНЯТО, ничего не записано.\n{told}\n   Поставь час ответа из записи чата. {REASON_KEY} "
                          "чужой час не открывает" + ("; эти же слова сказаны и в другом чате — назови их кусок длиннее" if "Замена: " in told else ""))
    if (code == NO_EXACT or code == NO_FORM and must) and not reason:
        raise NotAccepted(f"⛔ СЛОВО ВЛАДЕЛЬЦА НЕ ПРИНЯТО, ничего не записано.\n{told}\n   Нужны его слова в «ёлочках» и минута ответа: {sample}\n"
                          f"   Дословных слов или точного часа нет — добавь {REASON_KEY} \"ПРИЧИНА\": она ляжет в запись")
    if code == NO_WORDS and not reason:
        raise NotAccepted(f"⛔ СЛОВО ВЛАДЕЛЬЦА НЕ ПРИНЯТО, ничего не записано.\n{told}\n   Слова — дословно, как в записи чата. Сказаны они не в "
                          f"чатах этого контура, или запись удалена — добавь {REASON_KEY} \"ПРИЧИНА\": она ляжет в запись")
    if code == NO_FORM and not reason:
        print(f"ℹ️ слово владельца с записью чата не сверялось — {told.removeprefix('⛔ судить нечего: ')}. Сверяется такая форма: {sample}")
        return ""
    if code == 0:
        if reason:
            print(f"ℹ️ ключ {REASON_KEY} не понадобился: слова и час сошлись с записью чата, причина в запись не вписана")
        return ""
    print("⚠️ " + told.lstrip("⛔🔴⚠️ "))        # принято: причина названа или сверить нечем
    return kept


def _is_live(db, script_file) -> bool:
    """Живая ли это база контура, где лежит программа; контура нет — нет и его чатов."""
    try:
        return Path(db).resolve() == mezo_paths.live_db(script_file).resolve()
    except (SystemExit, OSError):
        return False
