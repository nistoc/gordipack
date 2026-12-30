# -*- coding: utf-8 -*-
"""session_start.py — чат начался: одной сводкой — что ждёт его роль, и готовая команда к каждой строке.

Обработчик hook: его зовёт entry.py этого же каталога, договор — в его описании. Событие приходит, когда чат открыт,
продолжен, очищен или сжат.

ЗАЧЕМ. С чего начинать, роль помнила сама: прочесть ленту, подтвердить объявления, запустить общий прогон, записать свой
адрес. Забыла — работала по вчерашним правилам и чужому слову, а коллега писал в закрытый чат.

ЧТО ПЕЧАТАЕТ
  · чат записан за ролью — её непрочитанное; объявления, которых она не подтвердила; давность общего прогона, если он
    старше суток или не был; что стало с её адресом. Чего ждать нечего, о том строки нет;
  · чат записан за двумя ролями — сводка обеих и просьба оставить одну;
  · чат ни за кем не записан — одна строка с командой записи: роль назначает владелец, и без его слова команда не исполнится.
    Номер записи разговора у роли прежний, а сессия та же (чат очищен) — в команде уже стоит роль;
  · роль перешла в другой чат — одна строка: здесь за неё не работают без слова владельца.
Долг больше порога долгого сна печатается с кусками для помощников. Помощнику не печатает ничего.

ЧТО МЕНЯЕТ
  · номер сессии в адресе роли, когда чат тот же и имя его то же, а номер в реестре прежний. Прежняя строка остаётся в
    истории. Имя другое или записей об этом чате две — печатает, а не пишет;
  · раз в сутки запускает уборку черновиков роли (drafts_cleanup.py), отдельным процессом.

ЧЕГО НЕ ДЕЛАЕТ. Отметку прочитанного не двигает, объявлений не подтверждает, общий прогон не запускает.
Не успела за срок — печатает, что успела, и называет остаток.
"""
from __future__ import annotations

import contextlib
import pathlib
import threading
import time

import drafts_cleanup
import last_run
import mezo_memory
import mezo_read
import mezo_sessions
import read_mark

EVENTS = {"SessionStart": ""}
LIMIT_S = 5                             # срок entry.py втрое больше: чат не должен ждать зависшую службу
RUN_STALE_H = 24
WHOLE_MANY, DEBT_MANY = 200, 1000       # долгий сон: столько к чтению целиком или во всём долге — «больше», а не «от»
PIECE, TAIL = 50, 20                    # кусок ленты помощнику; последние записки роль читает сама
HELPERS = 10                            # больше помощников роль не зовёт: долг длиннее — куски крупнее


def handle(event: dict, contour: pathlib.Path) -> dict | None:
    chat = str(event.get("session_id") or "").strip().lower()
    if not chat or event.get("agent_id"):       # помощник работает от имени чата, который его запустил
        return None
    lines: list[str] = []
    done = threading.Event()

    def work():
        try:
            for line in greeting(contour, chat):
                lines.append(line)
        except mezo_read.NoService as e:
            lines.append(f"🧭 MEZO, старт чата: сводка не снята — {e}")
        except Exception as e:          # noqa: BLE001 — молчание прочли бы как «ничего не ждёт»
            lines.append(f"🧭 MEZO, старт чата: дальше не снято ({type(e).__name__}: {e})")
        done.set()

    threading.Thread(target=work, daemon=True).start()
    if not done.wait(LIMIT_S):
        lines = [*lines, f"🧭 MEZO, старт чата: остальное не снято — служба не ответила за {LIMIT_S} с"]
    return {"context": "\n".join(lines)} if lines else None


def greeting(contour: pathlib.Path, chat: str):
    """Строки сводки по одной: что готово, то чат и увидит, даже если следующая не успеет."""
    scripts = contour / ".mezosync" / "scripts"
    db = contour / ".mezosync" / "mezosync.db"
    with contextlib.closing(mezo_read.connect(db, mezo_read.__file__, timeout=1.0, quiet=True)) as con:
        roles = read_mark.owners_of_chat(con, chat)
        home = {row[0].upper(): row[1:] for row in con.execute("SELECT role, address, session_id, transcript_id FROM role_sessions")}
        if not roles:
            here = own_sessions(chat)
            yield nobody(home, here[0] if len(here) == 1 else None)
            return
        if (home.get(roles[0], ("", "", ""))[2] or "").strip().lower() != chat:      # роль чата — из истории адресов
            yield (f"🧭 MEZO, старт чата: этот чат вёл роль {roles[0]}, теперь она записана за чатом "
                   f"«{home.get(roles[0], ('без адреса',))[0]}» — здесь за неё работай только по слову владельца")
            return
        if len(roles) > 1:
            yield (f"🧭 MEZO, старт чата: чат записан сразу за ролями {', '.join(roles)} — оставь одну: у другой запиши её "
                   f"чат, python {tool('signal-templates.py')} --list")
        for role in roles:
            waiting = [*debt(con, role, scripts), *calls(con, role, scripts), *run(db, role, scripts)]
            yield (f"🧭 MEZO, старт чата роли {role} (на {time.strftime('%H:%M', time.gmtime())} UTC, сводка — python "
                   f"{tool('role-brief.py')} --role {role}): " + ("ждёт —" if waiting else "ничего не ждёт"))
            yield from waiting
        if len(roles) == 1:
            yield from address(con, roles[0], chat, home[roles[0]])
            yield from drafts_cleanup.at_start(con, db, roles[0], chat)


def tool(name: str) -> str:
    return mezo_memory.tool_path(name).as_posix()


def debt(con, role: str, scripts: pathlib.Path) -> list[str]:
    mark = con.named("feed-marks", role=role).fetchone()
    after = (mark[1] if mark else 0) or 0
    notes, whole = con.named("feed-debt", role=role, after=after).fetchone()
    if not notes:
        return []
    read = f"python {(scripts / 'read-messages.py').as_posix()} --role {role}"
    if whole <= WHOLE_MANY and notes <= DEBT_MANY:
        return [f"   · лента: чужих записок за отметкой {notes}, целиком читать {whole} — {read}"]
    size = max(PIECE, -(-(notes - TAIL) // HELPERS))
    pieces = con.named("feed-debt-pieces", role=role, after=after, piece=size, tail=TAIL).fetchall()
    return [f"   · лента после долгого сна: чужих записок за отметкой {notes}, целиком читать {whole}. Старую часть раздай "
            f"помощникам на дешёвой модели, последние {TAIL} прочти сама. Кусков {len(pieces)}: "
            + " · ".join(f"{first}–{last}" for first, last, _through in pieces),
            f"     задание помощнику и порядок — python {(scripts / 'set-rule.py').as_posix()} --key full-scan-every-tick "
            "--annex, раздел «После долгого сна»",
            f"     потом отметка: {read} --pass-by-index --limit {pieces[-1][2]} --basis \"старую часть просмотрели помощники: "
            f"кусков {len(pieces)}, отмечено <сколько>: <номера>\", и {read}"]


def calls(con, role: str, scripts: pathlib.Path) -> list[str]:
    waiting = con.named("feed-calls-waiting", role=role).fetchall()
    if not waiting:
        return []
    read = f"python {(scripts / 'read-broadcasts.py').as_posix()} --role {role}"
    return [f"   · объявлений ждут твоего подтверждения: {len(waiting)}, самое раннее от {waiting[0][2][:16]} UTC — прочти: {read}; "
            f"подтверди: {read} --ack {' '.join(str(row[0]) for row in waiting)}"]


def run(db: pathlib.Path, role: str, scripts: pathlib.Path) -> list[str]:
    mark, trouble = last_run.read(db, role)
    command = f"python {(scripts / 'guard-all.py').as_posix()}"
    if trouble:
        return [f"   · общий прогон проверок: отметка не читается ({trouble}) — {command}"]
    if mark is None:
        return [f"   · общий прогон проверок: твоей отметки нет — {command}"]
    age = last_run.age_hours(mark)
    if age <= RUN_STALE_H:
        return []
    failed = f", не прошли {len(mark['failed'])}: {', '.join(mark['failed'])}" if mark["failed"] else ", прошли все"
    return [f"   · общий прогон проверок был {mark['at'][:16]} UTC, {age:.0f} ч назад{failed} — {command}"]


def own_sessions(chat: str) -> list:
    """Записи приложения об этом чате. Хранилища нет (терминал) или оно чужое — пусто: сверить не с чем."""
    store = mezo_sessions.trusted(mezo_sessions.read_store())
    return [s for s in store.sessions if (s.transcript_id or "").lower() == chat and not s.archived]


def nobody(home: dict, session) -> str:
    """Чат ни за кем не записан: строка с командой записи — готовой, если сессия у роли та же."""
    write = f"python {tool('signal-templates.py')} --role"
    known = [role for role, (_address, number, _chat) in home.items() if session and number == session.session_id]
    if len(known) == 1:
        return (f"🧭 MEZO, старт чата: сессия та же, что у роли {known[0]}, а запись разговора новая — чат очищен или продолжен "
                f"копией. Подтверди владельцу роль и запиши: {write} {known[0]} --session-id {session.session_id}")
    return (f"🧭 MEZO, старт чата: этот чат ни за одной ролью не записан. Роль назначает владелец словом в этом чате; нет его слова — "
            f"не записывайся. Записать: {write} <РОЛЬ> --set-address \"{(session and session.title) or '<имя чата>'} "
            f"[<различитель из ListAgents>]\" --session-id {session.session_id if session else '<local_…>'} "
            f"--owner-word \"«<его слова>» <ГГГГ-ММ-ДД ЧЧ:ММ> UTC\"")


def address(con, role: str, chat: str, row: tuple) -> list[str]:
    """Номер сессии приложения у роли прежний, а чат тот же — записать новый; имя другое — сказать команду."""
    here = own_sessions(chat)
    if not here or row[1] in [s.session_id for s in here]:
        return []
    if len(here) > 1:
        return [f"   · адрес роли не обновлён: у приложения об этом чате записей {len(here)} — "
                + ", ".join(f"{s.session_id} «{s.title}»" for s in here)]
    session = here[0]
    name = (row[0] or "").split(" [")[0].strip()
    if (session.title or "") != name:
        return [f"   · адрес роли записан на чат «{name}», а этот зовётся «{session.title}» — запиши: python "
                f"{tool('signal-templates.py')} --role {role} --set-address \"{session.title} [<различитель из ListAgents>]\" "
                f"--session-id {session.session_id}"]
    con.mark("session-address", role=role, address=row[0], session=session.session_id, actor=role, source="listing",
             transcript=chat)
    return [f"   · адрес роли обновлён: номер сессии был {row[1] or 'не записан'}, стал {session.session_id}"]
