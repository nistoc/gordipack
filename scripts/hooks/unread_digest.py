# -*- coding: utf-8 -*-
"""unread_digest.py — сколько непрочитанного накопилось у каждой роли: строка к каждому сообщению человека.

Обработчик hook: его зовёт entry.py этого же каталога, договор — в его описании.

ЗАЧЕМ. О новом в ленте роль узнаёт, когда сама её читает, а занятая работой — намного позже. Строка называет, сколько записок
лежит за отметкой прочитанного, сколько из них адресовано роли и сколько срочных. Это указатель, а не доставка: читают и
подтверждают по-прежнему read-messages.py.

ЧЕГО ОНА НЕ УМЕЕТ
  · приходит только с сообщением человека; посреди долгой работы и в ожидании человека будит watch-feed.py;
  · роли чата не знает, поэтому называет все роли, у которых есть непрочитанное;
  · «адресовано» — поле адресата ИЛИ @РОЛЬ в начале записки: порознь каждый признак пропускает около половины.

Ниже строки — роли, чья память отстала от их записок (phoenix_lag.py), и пульс наблюдателей watch-feed.py. Сбой назван словами
на том же месте: молчание прочли бы как «непрочитанного нет».
"""
from __future__ import annotations

import contextlib
import json
import pathlib
import threading
import time

import mezo_paths
import mezo_read

EVENTS = {"UserPromptSubmit": ""}
LIMIT_S = 5             # ответ приходит за доли секунды, дольше молчит только зависшая служба; срок entry.py втрое больше
STALE_S = 600


def handle(event: dict, contour: pathlib.Path) -> dict:
    said: list[str] = []
    reader = threading.Thread(target=lambda: said.append(digest(contour / ".mezosync" / "mezosync.db")), daemon=True)
    reader.start()
    reader.join(LIMIT_S)
    return {"context": said[0] if said else f"📬 MEZO: счёт непрочитанного не снят: служба не ответила за {LIMIT_S} с"}


def digest(db: pathlib.Path) -> str:
    try:
        with contextlib.closing(mezo_read.connect(db, mezo_read.__file__, timeout=1.0, quiet=True)) as con:
            return "\n".join([unread(con), *lag(con), *pulses()])
    except mezo_read.NoService as e:
        return f"📬 MEZO: счёт непрочитанного не снят: {e}"
    except Exception as e:      # noqa: BLE001 — причину обязан увидеть чат
        return f"📬 MEZO: счёт непрочитанного не снят ({type(e).__name__}: {e})"


def unread(con) -> str:
    # таблицы адресатов нет в базах, собранных до неё: тогда адресата узнают по одной шапке
    has_field = ("addressee",) in con.named("feed-parts").fetchall()
    parts = []
    for role, mark, _at in con.named("feed-marks", role=None).fetchall():
        total, addressed, high, critical = (con.named("feed-unread-addressed", role=role, after=mark or 0) if has_field
                                            else con.named("feed-unread", role=role, after=mark or 0)).fetchone()
        if total:
            parts.append(f"{role} {total}" + "".join(f" {sign}{n}" for sign, n in (("🔴", critical), ("✉", addressed), ("⚠", high)) if n))
    # что сосчитано и когда — в самой строке: без этого её сверяли своим запросом минутой позже и получали другое число
    return (f"📬 MEZO непрочитано — ЧУЖИЕ записки за отметкой подтверждения роли, снято {time.strftime('%H:%M:%S UTC', time.gmtime())} "
            f"(🔴 critical · ✉ адресовано полем или в шапке · ⚠ high): {' · '.join(parts) or 'долгов нет'}")


def lag(con) -> list[str]:
    try:
        import phoenix_lag
        line = phoenix_lag.lag_line(con)
    except Exception as e:      # noqa: BLE001 — счёт непрочитанного из-за неё не пропадает
        line = f"   💾 отставание памяти ролей НЕ посчитано ({type(e).__name__}: {e})"
    return [line] if line else []


def pulses() -> list[str]:
    """Пульс — о процессе наблюдения, а не о роли: он гаснет вместе с чатом, где запущен, а файл остаётся."""
    second = mezo_paths.local_path("prototype_install_dir", mezo_paths.__file__).path      # watch-feed.py кладёт файл рядом с собой
    lines = []
    for path in sorted(second.glob(".watch-state-*.json")) if second else []:
        role = path.stem.replace(".watch-state-", "")
        if role.endswith("-stand"):         # состояние приёмки, а не наблюдателя
            continue
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            lines.append(f"   наблюдение ленты ({role}): файл пульса не читается — {type(e).__name__}")
            continue
        seen, age = f"видело до #{state.get('last_seen', '?')}", int(time.time() - state.get("ts", 0))
        if age > STALE_S:
            lines.append(f"   ⚠ наблюдение ленты ({role}) молчит {age // 60} мин ({seen}); жива ли роль, говорит её отметка прочитанного")
        else:
            lines.append(f"   наблюдение ленты ({role}): пульс {age} с назад, {seen}")
    return lines
