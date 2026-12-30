# -*- coding: utf-8 -*-
"""owner_answer.py — ответ владельца в окне вопроса (AskUserQuestion) сам ложится в базу контура, в owner_words.

Обработчик hook: его зовёт entry.py этого же каталога, договор — в его описании.

ДВА ШАГА. В минуту ответа записать его нельзя: в записи разговора ответа ещё нет, и неизвестно, не прервёт ли владелец
ход, нажав не туда. Поэтому сначала запоминается место — файл <контур>/.mezosync/.hook-state/answers/<номер окна>.json, — а
в конце хода и со следующим сообщением служба читает запись разговора с этого места (vnext/service/GordiWall/OwnerWordWindow.cs).

Файл уходит, когда об ответе всё решено. Служба не нашлась, база занята, за ответом ещё ничего нет — остаётся до следующего
хода. Ответ, которому больше часа, заберёт любой чат контура: тот, где отвечали, мог закрыться.
Записывается только ответ в окне. Набранное сообщение — нет: там и вопросы, и команды; для него остаётся owner-word.py add.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import time

import mezo_paths
import mezo_wall

EVENTS = {"PostToolUse": "AskUserQuestion", "Stop": "", "UserPromptSubmit": ""}
CLOSED_S = 3600         # старше — чат, где отвечали, считаем закрытым и больше не ждём
SERVICE_S = 12          # меньше срока, который entry.py даёт обработчику: причину задержки назовём сами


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


def recorder() -> str:
    """owner-word.py для готовой команды: во втором каталоге установки, если контур его объявил, иначе рядом с mezo_wall.py."""
    second = mezo_paths.local_path("prototype_install_dir", mezo_wall.__file__).path
    if second and (second / "owner-word.py").is_file():
        return (second / "owner-word.py").as_posix()
    return pathlib.Path(mezo_wall.__file__).with_name("owner-word.py").as_posix()


def handle(event: dict, contour: pathlib.Path) -> dict | None:
    folder = contour / ".mezosync" / ".hook-state" / "answers"
    if event["hook_event_name"] == "PostToolUse":
        remember(event, folder)
        return {"context": "Этот ответ владельца запишет в базу контура программа, в конце хода: "
                           "owner-word.py add для него не нужен."}
    answers = pending(folder, event["session_id"])
    if not answers:
        return None
    request = {"db": (contour / ".mezosync" / "mezosync.db").as_posix(), "cmd": "window", "tool": recorder(), "answers": answers}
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
