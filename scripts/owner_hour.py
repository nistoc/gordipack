#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owner_hour — сверка часа слова владельца с записями чатов: одна на все программы, которые этот час принимают.

Час слова — доказательство права: по нему ищут запись чата. Роль берёт его из подсказки хода, а та знает час вопроса, не
ответа. Судит check-owner-word-hour.py; здесь — где она лежит, её запуск и что значит её ответ. Своей копии суда здесь нет.

Зовут: write-message.py — текстом записки; clean-words.py — словами и часом из своих ключей.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import refs_check                 # знает оба каталога установки: проверка часа лежит там же, где проверка ссылок
except ImportError:
    refs_check = None

CHECK = "check-owner-word-hour.py"
TEXT_LIMIT_S = 45       # своё чтение записей проверка обрывает через 30 с; сверх того — запуск её процессов
SAID_LIMIT_S = 105      # у слов и часа из ключей — через 90 с


def ask(text: str, at: str = "") -> tuple[bool, str]:
    """Чужой ли час, и слова проверки для человека; слов нет — час сошёлся или судить нечего.

    at — час ответа, а text — сами слова владельца; без at text — текст, где слова названы вместе с часом. «Не проверено» —
    не чужой час, но слова об этом есть всегда: записей чата может не быть вовсе (другая машина, CI), а непроверенное не
    должно выглядеть проверенным."""
    checker = next((p for p in (c.with_name(CHECK) for c in (refs_check.CANDIDATES if refs_check else [])) if p.exists()), None)
    if checker is None:
        return False, f"⚠️ час слова владельца не проверен: {CHECK} не найден"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
            tmp = Path(f.name)
            f.write(text)
        what = ["--said", str(tmp), "--at", at] if at else ["--file", str(tmp)]
        r = subprocess.run([sys.executable, str(checker), *what], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=SAID_LIMIT_S if at else TEXT_LIMIT_S)
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"⚠️ час слова владельца не проверен: {type(e).__name__}: {e}"
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass
    # код 1 бывает и у проверки, упавшей на старте: находку от падения отличает её строка
    if r.returncode == 1 and "🔴" in r.stdout:
        return True, r.stdout.strip()
    said = [line for line in r.stdout.splitlines() if line.startswith("⚠️")]
    if r.returncode and not said:
        tail = (r.stderr or r.stdout).strip().splitlines() or ["без слов"]
        said = [f"⚠️ час слова владельца не проверен: {CHECK} — код {r.returncode}, {tail[-1][:200]}"]
    return False, "\n".join(said)
