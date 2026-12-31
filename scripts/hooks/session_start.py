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
  · чат ни за кем не записан — одна строка с командой записи: роль назначает владелец, и без его слова команда не исполнится;
  · чат очищен: сессия приложения у роли та же, а запись разговора новая — команда записи с этой ролью и её сводка. Сам не
    записывает: роль в чистом чате подтверждает владелец;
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
            for line in greeting(contour, chat, event.get("source") == "clear"):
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


def greeting(contour: pathlib.Path, chat: str, cleared: bool):
    """Строки сводки по одной: что готово, то чат и увидит, даже если следующая не успеет."""
    scripts = contour / ".mezosync" / "scripts"
    db = contour / ".mezosync" / "mezosync.db"
    with contextlib.closing(mezo_read.connect(db, mezo_read.__file__, timeout=1.0, quiet=True)) as con:
        roles = read_mark.owners_of_chat(con, chat)
        home = {row[0].upper(): row[1:] for row in con.execute("SELECT role, address, session_id, transcript_id FROM role_sessions")}
        if not roles:
            here = own_sessions(chat, cleared)
            session = here[0] if len(here) == 1 else None
            known = [role for role, (_address, number, _chat) in home.items() if session and number == session.session_id]
            if len(known) != 1:
                yield (f"🧭 MEZO, старт чата: этот чат ни за одной ролью не записан. Роль назначает владелец словом в этом чате; нет его "
                       f"слова — не записывайся. Записать: {take('<РОЛЬ>', session)}")
                return
            yield (f"🧭 MEZO, старт чата: сессия та же, что у роли {known[0]}, а запись разговора новая — чат очищен или продолжен "
                   f"копией. Подтверди роль у владельца и запиши: python {tool('signal-templates.py')} --role {known[0]} "
                   f"--session-id {session.session_id}")
            yield from summary(con, db, scripts, known[0])
            return
        if (home.get(roles[0], ("", "", ""))[2] or "").strip().lower() != chat:      # роль чата — из истории адресов
            yield (f"🧭 MEZO, старт чата: этот чат вёл роль {roles[0]}, теперь она записана за чатом "
                   f"«{home.get(roles[0], ('без адреса',))[0]}» — здесь за неё работай только по слову владельца; оно есть — запиши: "
                   + take(roles[0], next(iter(own_sessions(chat, cleared)), None)))
            return
        if len(roles) > 1:
            yield (f"🧭 MEZO, старт чата: чат записан сразу за ролями {', '.join(roles)} — оставь одну: у другой запиши её "
                   f"чат, python {tool('signal-templates.py')} --list")
        for role in roles:
            yield from summary(con, db, scripts, role)
        if len(roles) == 1:
            yield from address(con, roles[0], chat, home[roles[0]])
            yield from drafts_cleanup.at_start(con, db, roles[0], chat)


def summary(con, db: pathlib.Path, scripts: pathlib.Path, role: str):
    """Что ждёт роль: заголовок и по строке на каждое дело."""
    head = (f"🧭 MEZO, старт чата роли {role} (на {time.strftime('%H:%M', time.gmtime())} UTC, сводка — python "
            f"{tool('role-brief.py')} --role {role}): ")
    for part, source in ((debt, con), (calls, con), (run, db)):     # по одному: замолчит следующее — это чат уже увидит
        for line in part(source, role, scripts):
            if head:
                yield head + "ждёт —"
                head = ""
            yield line
    if head:
        yield head + "ничего не ждёт"


def tool(name: str) -> str:
    return mezo_memory.tool_path(name).as_posix()


def take(role: str, session) -> str:
    """Команда, которой чат берёт роль: без слова владельца она не исполнится. session — запись приложения об этом чате или None."""
    return (f"python {tool('signal-templates.py')} --role {role} --set-address \"{(session and session.title) or '<имя чата>'} "
            f"[<различитель из ListAgents>]\" --session-id {session.session_id if session else '<local_…>'} "
            f"--owner-word \"«<его слова>» <ГГГГ-ММ-ДД ЧЧ:ММ> UTC\"")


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
    parts = [f"{words} {len(mark[key])}: {', '.join(mark[key])}" for key, words in
             (("failed", "не прошли"), ("unchecked", "служба не ответила у"), ("skipped", "сняты ключом --skip")) if mark.get(key)]
    return [f"   · общий прогон проверок был {mark['at'][:16]} UTC, {age:.0f} ч назад, {'; '.join(parts) or 'прошли все'} — {command}"]


def own_sessions(chat: str, cleared: bool = False) -> list:
    """Записи приложения об этом чате. Хранилища нет (терминал) или оно чужое — пусто: сверить не с чем.

    Какая сессия идёт сейчас, приложение называет само (среда). Из двух записей об одном чате верна названная; у чата, который
    только что очистили (cleared), в хранилище ещё может стоять прежний номер разговора — и тогда верна она."""
    store = mezo_sessions.trusted(mezo_sessions.read_store())
    alive = [s for s in store.sessions if not s.archived]
    here = [s for s in alive if (s.transcript_id or "").lower() == chat]
    return [s for s in (alive if cleared else here) if s.session_id == store.current_session] or here


def address(con, role: str, chat: str, row: tuple) -> list[str]:
    """Номер сессии приложения у роли прежний, а чат тот же — записать новый; имя другое — сказать команду."""
    here = own_sessions(chat)
    if not here or row[1] in [s.session_id for s in here]:
        return []
    if len(here) > 1:
        return [f"   · адрес роли не обновлён: у приложения об этом чате записей {len(here)} — "
                + ", ".join(f"{s.session_id} «{s.title}»" for s in here) + ". Верную назовёт get_session(\"self\") — запиши: "
                f"python {tool('signal-templates.py')} --role {role} --session-id <sessionId>"]
    session = here[0]
    name = (row[0] or "").split(" [")[0].strip()
    if (session.title or "") != name:
        return [f"   · адрес роли записан на чат «{name}», а этот зовётся «{session.title}» — запиши: python "
                f"{tool('signal-templates.py')} --role {role} --set-address \"{session.title} [<различитель из ListAgents>]\" "
                f"--session-id {session.session_id}"]
    con.mark("session-address", role=role, address=row[0], session=session.session_id, actor=role, source="listing",
             transcript=chat)
    return [f"   · адрес роли обновлён: номер сессии был {row[1] or 'не записан'}, стал {session.session_id}"]
