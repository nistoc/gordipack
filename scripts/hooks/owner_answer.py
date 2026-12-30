# -*- coding: utf-8 -*-
"""owner_answer.py — ответ владельца в окне вопроса (AskUserQuestion) сам ложится в базу контура, в owner_words.

Обработчик hook: его зовёт entry.py этого же каталога, договор — в его описании.

ДВА ШАГА. В минуту ответа записать его нельзя: в записи разговора ответа ещё нет, и неизвестно, не прервёт ли владелец
ход, нажав не туда. Поэтому сначала запоминается место — файл <контур>/.mezosync/.hook-state/answers/<номер окна>.json, — а
в конце хода и со следующим сообщением служба читает запись разговора с этого места (vnext/service/GordiWall/OwnerWordWindow.cs).

ГОТОВАЯ СТРОКА — СРАЗУ. Час слова роль берёт из того, что видит, а видела она час вопроса: ответ приходит без часа. Поэтому в минуту
ответа печатается строка вида owner_hour.FORM — чат, час ответа, слова — и команда, которой её сверяют с записью чата. Слова берутся
из события hook; их там нет — печатается один час. Закрытое окно («не ответил», «без предпочтения») — не слово: строки нет.

Файл уходит, когда об ответе всё решено. Служба не нашлась, база занята, за ответом ещё ничего нет — остаётся до следующего
хода. Ответ, которому больше часа, заберёт любой чат контура: тот, где отвечали, мог закрыться.
Записывается только ответ в окне. Набранное сообщение — нет: там и вопросы, и команды; для него остаётся owner-word.py add.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import itertools
import json
import os
import pathlib
import re
import subprocess
import threading
import time

import mezo_paths
import mezo_read
import mezo_wall
import read_mark

EVENTS = {"PostToolUse": "AskUserQuestion", "Stop": "", "UserPromptSubmit": ""}
CLOSED_S = 3600         # старше — чат, где отвечали, считаем закрытым и больше не ждём
SERVICE_S = 12          # меньше срока, который entry.py даёт обработчику: причину задержки назовём сами
ROLE_S = 8              # роль — лишь имя чата в готовой строке: не узнали в срок — чат назван своим номером
# час в записи чата ответ получает, когда отработают его hook: по пробам на 0,2–0,9 с позже их начала. Без запаса на границе
# минуты вышла бы минута до ответа; следующую за ответом минуту сверка часа принимает
AHEAD = dt.timedelta(seconds=2)
SILENCE = ("[User did not answer this question", "[No preference]")     # те же, что NoAnswerMarks в OwnerWordWindow.cs
WORDS_LIMIT = 300       # длиннее — кусок с многоточием: ответ целиком роль видит и так, а сверке довольно куска
# Знаки, которых в готовой команде быть не должно: “ ” „ PowerShell считает кавычками, а «/» в начале Git Bash заменит путём Windows
SHELL_SIGNS = re.compile(r'["“”„$`\\!%,/\r\n]')


def remember(event: dict, folder: pathlib.Path) -> None:
    """Файл на каждый ответ, а не общий: hook двух окон идут разом и портили бы его друг другу."""
    # Файл назван так же, как его назовёт find-owner-word.py: ссылка и короткое имя в пути до каталога записей раскрыты, ниже него
    # путь прежний. Иначе owner-word.py source принял бы одну запись за две. Саму запись раскрывать нельзя: в Windows такой
    # вызов на записи работающего чата не возвращается
    given = pathlib.Path(event["transcript_path"])
    transcript = given.parent.parent.resolve() / given.parent.name / given.name
    answer = {"session": event["session_id"], "transcript": transcript.as_posix(), "tool_use_id": event["tool_use_id"],
              "offset": transcript.stat().st_size}
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{event['tool_use_id']}.json"
    draft = path.with_suffix(".tmp")
    draft.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
    os.replace(draft, path)


def pending(folder: pathlib.Path, session: str) -> list[dict]:
    """Ответы, о которых пора спросить службу: этого чата — все, чужие — старше часа."""
    answers = []
    for path in sorted(folder.glob("*.json")):
        try:
            last = time.time() - path.stat().st_mtime > CLOSED_S
            answer = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:       # этот ответ только что забрал другой чат
            continue
        if last or answer["session"] == session:
            answers.append({**answer, "last": last})
    return answers


def program(name: str) -> str:
    """Программа для готовой команды: во втором каталоге установки, если контур его объявил, иначе рядом с mezo_wall.py."""
    second = mezo_paths.local_path("prototype_install_dir", mezo_wall.__file__).path
    if second and (second / name).is_file():
        return (second / name).as_posix()
    return pathlib.Path(mezo_wall.__file__).with_name(name).as_posix()


def answers_of(event: dict) -> list[str] | None:
    """Ответы окна по порядку, без повторов; окно закрыли без ответа — пусто; в событии ответов нет вовсе — None."""
    for place in (event.get("tool_response"), event.get("tool_input")):
        given = place.get("answers") if isinstance(place, dict) else None
        if isinstance(given, dict) and given:
            replies = [value if isinstance(value, list) else [value] for value in given.values()]
            said = [[w for w in (str(x).strip() for x in reply if x is not None) if w and not w.startswith(SILENCE)] for reply in replies]
            return list(dict.fromkeys(", ".join(words) for words in said if words))
    return None


def chat_name(contour: pathlib.Path, session: str) -> str:
    """Роль чата; у чата без роли и без службы — первые знаки его номера, как в owner_words."""
    found: list[str] = []

    def ask() -> None:
        with contextlib.suppress(Exception), contextlib.closing(
                mezo_read.connect(contour / ".mezosync" / "mezosync.db", mezo_read.__file__, timeout=1.0, quiet=True)) as con:
            found.extend(read_mark.owners_of_chat(con, session.lower()))

    asking = threading.Thread(target=ask, daemon=True)
    asking.start()
    asking.join(ROLE_S)
    return found[0] if len(found) == 1 else session[:8]


def ready(event: dict, contour: pathlib.Path) -> list[str]:
    """Готовые строки о слове владельца; окно закрыли без ответа — ни одной."""
    given = answers_of(event)
    if given == []:
        return []
    chat, finder = chat_name(contour, event["session_id"]), program("find-owner-word.py")
    return ready_lines(given, chat, finder, dt.datetime.now(dt.timezone.utc))       # час последним: чем ближе к концу hook, тем вернее


def unpaired(words: str) -> bool:
    """Есть ли в словах «ёлочка» без пары: из строки, где слова стоят в «ёлочках», сверка взяла бы не тот кусок."""
    opened = [*itertools.accumulate((sign == "«") - (sign == "»") for sign in words)]
    return min(opened) < 0 or opened[-1] > 0


def ready_lines(given: list[str] | None, chat: str, finder: str, now: dt.datetime) -> list[str]:
    """По строке на ответ, под ними — команда сверки."""
    at = f"{now + AHEAD:%Y-%m-%d %H:%M} UTC"
    lines = ["Час ответа владельца, а не вопроса, — в готовой строке; её и ставь в записку, карточку или ключ программы:"]
    for words in given or ["слова владельца дословно"]:
        words = " ".join(words.split())
        start = words[:WORDS_LIMIT].rpartition(" ")[0]          # слово пополам сверка не узнает, а в куске ей нужно четыре буквы или цифры
        if len(words) > WORDS_LIMIT and len(re.findall(r"[^\W_]", start)) > 3:
            words = start + " …"
        if unpaired(words):
            words = re.sub("[«»]", '"', words)          # знаков сверка не сличает
        lines.append(f"чат {chat} {at}, «{words}»")
    # в готовую команду идёт кусок без знаков, которые оболочка прочтёт по-своему; «-» в начале искатель принял бы за ключ
    pieces = (re.sub(r"\A[\s-]+", "", p.strip()) for words in given or [] for p in re.split(SHELL_SIGNS, words))
    piece = max(pieces, key=len, default="")[:60].strip()
    lines.append(f'Сверить с записью чата: python "{finder}" --слово "{piece or "<слова>"}" --за {now:%Y-%m-%d}')
    return lines


def handle(event: dict, contour: pathlib.Path) -> dict | None:
    folder = contour / ".mezosync" / ".hook-state" / "answers"
    if event["hook_event_name"] == "PostToolUse":
        remember(event, folder)
        return {"context": "\n".join([*ready(event, contour), "Этот ответ владельца запишет в базу контура программа, в конце хода: "
                                                              "owner-word.py add для него не нужен."])}
    answers = pending(folder, event["session_id"])
    if not answers:
        return None
    request = {"db": (contour / ".mezosync" / "mezosync.db").as_posix(), "cmd": "window", "tool": program("owner-word.py"), "answers": answers}
    try:
        # Служба пишет, и всё же срок безопасен: незаконченная запись откатится, а повтор второй строки не заведёт
        code, out, err = mezo_wall.call_body(mezo_wall.__file__, "owner-word", request, timeout=SERVICE_S)
    except subprocess.TimeoutExpired:
        code, out, err = None, "", f"служба не ответила за {SERVICE_S} с"
    # О задержке — только со следующим сообщением: сказанное в конце хода дошло бы тогда же, когда ответ уже записан
    delay_heard = event["hook_event_name"] == "UserPromptSubmit"
    if code != 0:
        why = " ".join((err or out).split())
        if "«window» неизвестна" in why:        # по словам, а не по коду 64: им служба отвечает и на негодный запрос
            why += ". Служба старше этой программы. Обновите контур: update-tools.py --apply"
        return {"context": f"Ответы владельца в окне вопроса пока не записаны в базу ({len(answers)}): {why}. "
                           "Программа повторит на следующем ходе."} if delay_heard else None
    words = []
    for reply in map(json.loads, out.splitlines()):
        if reply["outcome"] != "waiting":
            (folder / f"{reply['tool_use_id']}.json").unlink(missing_ok=True)
        elif not delay_heard:
            continue
        words.append(reply["words"])
    return {"context": "\n".join(filter(None, words))}
