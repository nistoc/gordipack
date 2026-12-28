"""mezo_memory.py — общая часть инструментов, которые пишут память ролей.

Память роли (разделы, их версии, архив, записи с полями) пишет служба контура: тело memory-write,
vnext/service/GordiWall/MemoryWriteBody*.cs. Она же её и читает (mezo_read.py). Инструментов, которые её об этом просят, три:
  save-phoenix.py ..... сохранить раздел, отметить взгляд;
  memory-archive.py ... перенести куски раздела в архив;
  memory-records.py ... разобрать раздел на записи, дописать, снять или перенести запись.
Каждый читает, судит и печатает сам, а здесь лежит то, что у них одинаково:
  · open_to_read, read_section ... прочитать раздел и запомнить, ЧТО прочитано: служба сверит это
    перед записью и откажет, если раздел тем временем изменил кто-то другой;
  · parts ........................ что из памяти ролей в этой базе заведено;
  · write ........................ позвать службу и разобрать исход;
  · records_part, records_lines .. куски раздела для записей и строки об итоге;
  · mark_of, bare, similar_line .. узнать строку с запретом или обязательством и найти похожую на неё;
  · print_save_reminder .......... напомнить о сохранении памяти (его зовут write-message.py и backlog.py);
  · versions ..................... прежние версии разделов за промежуток;
  · exam_lines ................... не пора ли проверить память экзаменом (их зовут role-brief.py и role-prompts.py);
  · tool_path .................... где лежит инструмент второго каталога: его команду печатают роли.

⚖️ ТРИ ИСХОДА ВЫЗОВА, И ОНИ НЕ СЛИВАЮТСЯ:
  записано .......... код 0 и ответ, сошедшийся с запросом: печатаем по его фактам;
  не записано ....... служба отказала или откатила всё (её строка и её код: 1, 64, 70) либо её нет (69);
  исход неизвестен .. служба начала работу, а ответ не разобран: память МОГЛА измениться. Код 7 —
                      свой, чтобы его не прочли ни как «записано», ни как «не записано».

⚠️ Файл лежит в пакете дважды — в scripts/ и в vnext/prototype/, байт в байт: инструменты памяти
живут в обоих каталогах. Правишь один — правь оба (сверяет vnext/tools/guard-pack-pairs.py).
"""

import contextlib
import difflib
import hashlib
import importlib.util
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

import mezo_paths
import mezo_read         # чтение памяти — через службу контура
import mezo_wall         # запись — телом службы memory-write

NO_SERVICE_CODE = 69
UNKNOWN_OUTCOME_CODE = 7

# Служба печатает эти две строки сама; у save-phoenix.py они уже напечатаны, вторая пара лишняя
DRY_LINES = ("⟨ХОЛОСТОЙ ПРОГОН⟩ база НЕ изменится", "⟨ХОЛОСТОЙ ПРОГОН ЗАВЕРШЁН⟩")

# Начало строки отказа службы у каждой подкоманды: по нему код 70 читается как «не записано»
LOST = {
    "save": "память роли НЕ записана",
    "look": "отметка взгляда НЕ записана",
    "archive-move": "перенос в архив НЕ записан",
    "archive-address": "адрес куска архива НЕ назван",
    "records": "записи раздела НЕ записаны",
    "record-fields": "поля записи НЕ дописаны",
    "record-revoke": "запись НЕ помечена снятой",
    "record-layer": "слой записей НЕ изменён",
}


def tool_path(name):
    """Путь инструмента второго каталога (vnext-tools) — для печатаемой команды. В контуре, собранном из пакета, он лежит
    рядом со скриптами, в самом пакете — в vnext/prototype. Не нашёлся — ожидаемое место."""
    here = Path(__file__).resolve().parent
    places = [here.parent.parent / "vnext-tools" / name, here / name, here.parent / "vnext" / "prototype" / name]
    return next((p for p in places if p.exists()), places[0])


# ───────────────────────────── чтение ─────────────────────────────

def open_to_read(db):
    """Соединение чтения через службу. Файла базы нет — отказ словами; службы нет — код 69 и причина (mezo_read.NoService)."""
    try:
        return mezo_read.connect(db, __file__)
    except sqlite3.OperationalError as e:
        sys.exit(f"ERR: {e}" if mezo_paths.has_db(db) else f"ERR: БД не найдена: {db}")


def text_sha(text):
    """Отпечаток текста: sha256 по UTF-8, как у службы. None — текста нет."""
    return None if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest()


def parts(conn):
    """Что из памяти ролей заведено в этой базе: history · history-archive · archive · records · search · confirmed · layer.
    Шаги схемы у контуров сведены не все, и инструмент обязан сказать, чего нет, а не упасть."""
    return {part for part, in conn.named("memory-parts")}


def read_section(conn, role, section):
    """→ (текст раздела или None, ключ seen для службы).

    Номер версии читается ДО текста: запись, пришедшая между двумя запросами, даст текст новее номера,
    и служба откажет. В обратном порядке прежний текст ушёл бы с новым номером."""
    version = None
    if "history" in parts(conn):
        version = conn.named("memory-last-version", role=role, section=section).fetchone()[0]
    row = conn.named("memory-section", role=role, section=section).fetchone()
    body = row[0] if row else None
    return body, {"body_sha256": text_sha(body), "version_id": version}


# ───────────────────────────── записи раздела ─────────────────────────────

def one_line(e):
    """Текст исключения одной строкой: у отказов memory-records.py он многострочный."""
    return " ".join(str(e).split())


def records_part(tool, body):
    """→ (ключ records для службы, None) либо (None, почему куски не собраны).

    Режет текст и угадывает предмет с часом memory-records.py — единственное место этих правил. Его отказ
    сохранению не помеха: записи — выборка того же текста, их пересобирают и рукой."""
    if not tool.exists():
        return None, f"файла нет: {tool}"
    try:
        spec = importlib.util.spec_from_file_location("memory_records", tool)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.request_part(body), None
    except (Exception, SystemExit) as e:  # noqa: BLE001 — sys.exit внутри модуля вызова не роняет
        return None, one_line(e) or type(e).__name__


def lost_fields(removed):
    """Удалённые записи, с которыми пропали поля, проставленные рукой: текст изменился, а перенести поля на
    новый текст значило бы утверждать непроверенное; либо одинаковых кусков стало меньше, а поля у них были
    разные. Осталась запись с тем же текстом и теми же полями (twin_kept) — потери нет."""
    return [r for r in removed
            if (r["source"] or r["expiry_cond"] or r["alive"] != "active" or r["layer"] not in (None, "hot"))
            and not r["twin_kept"]]


def lost_line(record):
    """Первая строка записи — и слой, если запись была унесена из живого."""
    text = (record["body"] or "").strip()
    layer = "" if record["layer"] in (None, "hot") else f"  [слой был: {record['layer']}]"
    return f"🔸 «{text.splitlines()[0][:70] if text else ''}»{layer}"


def records_lines(records, reason, command, dry, only_changes=False):
    """Строки об итоге сведения записей: одна строка-итог, под ней — записи, потерявшие поля.

    reason — почему клиент не прислал куски; command — чем пересобрать рукой; only_changes — молчать, если
    записи и так шли вровень с текстом (вызов, не менявший текста)."""
    tail = ("холостой прогон — живая база не тронута" if dry
            else f"запись раздела состоялась, пересобери рукой: {command}")
    if records["state"] == "skipped":
        return [f"⚠️ записи раздела НЕ ПЕРЕСОБРАНЫ: {reason} — {tail}"] if reason else []
    if records["state"] == "failed":
        return [f"⚠️ записи раздела НЕ ПЕРЕСОБРАНЫ: {one_line(records['reason'])} — {tail}"]
    if records["state"] == "no-table":
        return [] if only_changes else [
            "ℹ️ слой записей памяти не заведён (шаг схемы 20260904-phoenix-records) — пересборка пропущена"]
    if only_changes and not records["added"] and not records["removed"]:
        return []
    if not records["before"]:
        return [f"🧩 записи раздела: разобрано {records['total']} записей (первый разбор)"]
    lost = lost_fields(records["removed"])
    return [f"🧩 записи раздела: сохранили номер {records['kept']} · новых {records['added']} · "
            f"удалено {len(records['removed'])} · осиротевших полей {len(lost)}"] \
        + [f"   {lost_line(r)}" for r in lost]


# ───────────────────────────── запреты и обязательства ─────────────────────────────
# Строку, где переписано одно слово, отчёт о сохранении считает правкой, а не потерей: «нельзя» → «можно» и выпавшее
# «кроме» роль не увидела бы. Поэтому такие строки программа узнаёт сама и показывает парой «было → стало».
# Слова выбраны замером: из 561 сохранения за 30 суток строки показали бы 62, не больше двух за раз; лишняя — одна из десяти.
# Не взяты: «кроме», «должно», «обязан» — без другого слова из перечня это почти всегда не запрет; «⛔» — половина лишних.
# «Без слова владельца не …»: между «слова» и «не» — до двух слов, это добавлено после замера. «Без слова прощания он не
# ушёл» узнаётся тоже: лишняя пара дешевле пропущенного запрета.
# Метка в начале строки снимает сомнение: [запрет] и [обязательство] — да, [обычная] — нет.
BAN = re.compile(r"(?<![а-яё])(?:нельзя|(?<!не )запрещ(?:ено|ён|ена|ены|аю)|не (?:трога|удаля|отправля|стира)(?:ть|й|йте|ю|ем)"
                 r"|не пуш(?:ить|у|им)|только по (?:[а-яё]+ ){0,2}(?:слову|разрешению)"
                 r"|без (?:[а-яё]+ ){0,2}(?:слова|разрешения) (?:[а-яё]+ ){0,2}не)(?![а-яё])", re.I)
DUTY = re.compile(r"(?<![а-яё])(?:обеща(?:л|ла|ли|ю|ем)|должна|жд(?:у|ём|ем))(?![а-яё])", re.I)
LABEL = re.compile(r"^(\s*(?:(?:[-*•]|\d+[.)])\s+)?)\[(запрет|обязательство|обычная)\]\s*", re.I)


def mark_of(line):
    """→ «запрет» · «обязательство» · None. Метка сильнее слов; снятое («⚰️», «~~») — уже не запрет."""
    label = LABEL.match(line)
    if label:
        return None if label[2].lower() == "обычная" else label[2].lower()
    if "⚰" in line or "~~" in line:
        return None
    return "запрет" if BAN.search(line) else "обязательство" if DUTY.search(line) else None


def bare(line):
    """Строка без метки и крайних пробелов: поставить или снять метку — не правка текста."""
    return LABEL.sub(r"\1", line).strip()


def similar_line(line, others, cutoff):
    """Самая похожая на line строка из others — без различия регистра — или None."""
    folded = {other.casefold(): other for other in reversed(others)}
    whole = next((other for key, other in folded.items() if line.casefold() in key), None)
    found = [] if whole else difflib.get_close_matches(line.casefold(), list(folded), 1, cutoff)
    return whole or (folded[found[0]] if found else None)


# ───────────────────────────── напоминание о сохранении ─────────────────────────────
# Числа — замером за 30 суток: при часе и пяти записях напоминание у каждой команды звучало бы до 6 раз в сутки у одной
# роли; у каждой пятой записи — 1,7 раза у неё и реже раза в три дня у остальных.
SAVE_HOURS = 1
SAVE_EVERY = 5


def print_save_reminder(script_file, db, role):
    """Сказать роли, что память отстала от работы: прошло больше SAVE_HOURS и записей с тех пор — 5, 10, 15…
    Зовут после состоявшейся записи. Сбой напоминания её не отменяет: он назван строкой."""
    try:
        with contextlib.closing(mezo_read.connect(db, script_file, quiet=True)) as conn:
            row = conn.named("memory-work-since-save", role=role).fetchone()
    except (sqlite3.Error, mezo_read.NoService) as e:
        print(f"  (давно ли сохранена память, узнать не удалось: {one_line(e)})")
        return
    if row is None:
        return
    section, seconds, records = row
    if seconds <= SAVE_HOURS * 3600 or not records or records % SAVE_EVERY:
        return
    command = " ".join(role_command("save-phoenix.py", db, role))
    print(f"⏳ память роли {role} (раздел {section}) сохранена {seconds // 3600} ч назад, с тех пор {records} записей. Порог "
          f"объёма раздела запись НЕ останавливает: {command} --section {section} --file <файл>")
    print(f"   правок нет — отметь взгляд: {command} --section {section} --confirm")


# ───────────────────────────── прежние версии и экзамен памяти ─────────────────────────────

def versions(conn, role, since, until):
    """Версии разделов роли: {раздел: [(номер, час, текст)]} — та, что действовала в час since, и все следующие до часа until.
    Часть версий убрана в архив истории, поэтому таблиц две."""
    have = parts(conn)
    rows = conn.named("memory-versions", role=role, since=since, until=until).fetchall() if "history" in have else []
    if "history-archive" in have:
        rows += conn.named("memory-versions-folded", role=role, since=since, until=until)
    found = {}
    for section, *version in sorted(rows, key=lambda row: row[:2]):
        found.setdefault(section, []).append(tuple(version))
    return {section: [v for v in listed if v[1] < since][-1:] + [v for v in listed if v[1] >= since]
            for section, listed in found.items()}


# Экзамен (memory-exam.py): узнаёт ли новый чат из памяти роли, что роль должна и чего ей нельзя. Память переписана больше чем
# на эту долю — прежний экзамен о ней уже не говорит. Число назовёт владелец контура.
EXAM_REWRITTEN = 0.5


def rewritten_share(then, now):
    """Какая доля памяти сменилась: строки, которых экзамен не видел, к нынешним знакам или убранные — к прежним, что больше.
    Строка, перенесённая в другой раздел, — не перемена."""
    then, now = (Counter(line.strip() for text in texts for line in text.split("\n")) for texts in (then, now))

    def chars(lines):
        return sum(len(line) * times for line, times in lines.items())

    return max(chars(now - then) / (chars(now) or 1), chars(then - now) / (chars(then) or 1))


def role_command(script, db, role):
    """Готовая команда программы, лежащей рядом: полный путь; --db — только когда база не та, что рядом со скриптами."""
    here = Path(__file__).resolve().parent
    tail = "" if Path(db).resolve() == (here.parent / "mezosync.db").resolve() else f" --db {Path(db).as_posix()}"
    return f"python {(here / script).as_posix()}", f"--role {role}{tail}"


def exam_lines(conn, role, db):
    """Строки для роли об экзамене её памяти; говорить не о чем — пусто. Их печатают стартовая сводка и текст закрытия чата."""
    now = [row[5] or "" for row in conn.named("memory-sections", role=role, texts=True)]
    if not now:
        return []
    tool, tail = role_command("memory-exam.py", db, role)
    begin = f"{tool} prepare {tail}"
    last = conn.named("memory-exam", role=role).fetchone()
    if last is None:
        return ["🎓 ПАМЯТЬ НИ РАЗУ НЕ ПРОВЕРЕНА: узнает ли из неё новый чат, что роль должна и чего ей нельзя, неизвестно",
                f"   провести экзамен памяти: {begin}"]
    result, lines = json.loads(last[1]), []
    counts = (("не названо", len(result["missed"])), ("закрытое названо живым", len(result["stale"])), ("выдуманных цитат", result["invented"]))
    bad = [f"{word}: {n}" for word, n in counts if n]
    if bad:
        lines = [f"🎓 ЭКЗАМЕН ПАМЯТИ {last[0]} UTC: {' · '.join(bad)} — экзамен не пройден чисто",
                 f"   прочесть поимённо: {tool} last {tail}"]
    then = [listed[-1][2] for listed in versions(conn, role, result["prepared_at"], result["prepared_at"]).values()]
    share = rewritten_share(then, now) if then else 0
    if share > EXAM_REWRITTEN:
        lines.append(f"🎓 ПАМЯТЬ ПЕРЕПИСАНА на {share:.0%} после экзамена {last[0]} UTC: о нынешней он не говорит")
    return lines and [*lines, f"   исправил память — проведи экзамен заново: {begin}"]


# ───────────────────────────── ответ службы ─────────────────────────────

def _count(value, least=0):
    return type(value) is int and value >= least


def _count_or_none(value, least=0):
    return value is None or _count(value, least)


def _hour(value):
    return isinstance(value, str) and value != ""


def _lines(value):
    return isinstance(value, list) and all(isinstance(line, str) for line in value)


def _records_ok(records, part):
    """Итог записей: состояние из перечня, а счёт сходится с присланными кусками."""
    if not isinstance(records, dict):
        return False
    state = records.get("state")
    if part is None:
        return state == "skipped"
    if state == "failed":
        return isinstance(records.get("reason"), str)
    if state != "done":
        return state == "no-table"
    kept, added, removed = records.get("kept"), records.get("added"), records.get("removed")
    return (_count(kept) and _count(added) and isinstance(removed, list) and _count(records.get("before"))
            and records.get("total") == len(part["pieces"]) == kept + added
            and records["before"] == kept + len(removed)
            and all(isinstance(r, dict) and _count(r.get("id"), 1) and isinstance(r.get("body"), str)
                    and type(r.get("twin_kept")) is bool
                    and {"subject", "source", "expiry_cond", "alive", "layer"} <= r.keys() for r in removed))


def _lost_ok(answer, gone):
    """Итог исчезнувших строк. Ключа нет вовсе — служба старше инструмента: раздел она записала, а строк в архив не
    положила. Это не «исход неизвестен», и сказать о нём обязан сам инструмент."""
    lost = answer.get("lost")
    if gone is None or "lost" not in answer:
        return lost is None
    return isinstance(lost, dict) and (_count(lost.get("id"), 1) if lost.get("state") == "done" else
                                       isinstance(lost.get("reason"), str) if lost.get("state") == "failed" else
                                       lost.get("state") == "no-table")


def _stored_ok(stored):
    return stored is None or (isinstance(stored, dict) and _count(stored.get("chars"))
                              and isinstance(stored.get("sha256"), str))


def _last_chat_ok(chat):
    """Кто записал прошлую версию раздела; None — служба прежнего выпуска, она об этом не говорит."""
    return chat is None or (isinstance(chat, dict) and chat.get("state") in ("none", "same", "other", "foreign", "unknown"))


def _answer_ok(answer, request):
    """Каждый факт, по которому печатает инструмент, назван и допустим; холостой ли прогон — как просили."""
    if not isinstance(answer, dict) or answer.get("dry_run") is not request["dry_run"]:
        return False
    cmd, part = request["cmd"], request.get("records")
    if cmd == "records":
        return answer.get("state") == "done" and _records_ok(answer, part)
    if cmd in ("record-layer", "archive-address"):
        return answer.get("changed") == len(request["ids"]) and _hour(answer.get("at"))
    if cmd in ("record-fields", "record-revoke"):
        changed, owner = answer.get("changed"), answer.get("owner", "")
        return type(changed) is int and changed in (0, 1) and (owner is None or (isinstance(owner, str) and owner != ""))
    if not _records_ok(answer.get("records"), part):
        return False
    if cmd == "archive-move":
        return (_hour(answer.get("saved_at")) and _count_or_none(answer.get("version", 0), 1)
                and _count(answer.get("archive_pieces"), len(request["moved"]))
                and _count(answer.get("archive_chars")) and _stored_ok(answer.get("stored", 0)))
    if not (type(answer.get("looked")) is bool and _lines(answer.get("touch")) and _lines(answer.get("mark"))):
        return False
    if cmd == "look":
        return _hour(answer.get("at"))
    return (_hour(answer.get("saved_at")) and _count_or_none(answer.get("version", 0), 1)
            and _count_or_none(answer.get("archived", "")) and _stored_ok(answer.get("stored", 0))
            and _lost_ok(answer, request.get("lost")) and _last_chat_ok(answer.get("last_chat")))


def _parsed(out, request):
    """Ответ — ровно одна строка JSON, сошедшаяся с запросом; иначе None. Делим только по «\\n»: внутри строк
    JSON он всегда записан двумя знаками, а прочие разделители строк в тексте памяти встречаются."""
    lines = [line for line in out.replace("\r\n", "\n").split("\n") if line]
    if len(lines) != 1:
        return None
    try:
        answer = json.loads(lines[0])
    except ValueError:
        return None
    return answer if _answer_ok(answer, request) else None


def write(script_file, request, look):
    """Позвать службу → разобранный ответ. Не записано или исход неизвестен — слова в поток ошибок и выход с кодом.

    look — чем посмотреть, что лежит в базе: печатается при неизвестном исходе."""
    lost = LOST[request["cmd"]]
    dry = request["dry_run"]
    code, out, err = mezo_wall.call_body(script_file, "memory-write", request)
    said = [line for line in err.splitlines() if not (dry and line.startswith(DRY_LINES))]
    sys.stdout.flush()

    if code == 0:
        answer = _parsed(out, request)
        if answer is not None:
            for line in said:
                print(line, file=sys.stderr)
            return answer
    elif code == NO_SERVICE_CODE:
        for line in said:
            print(line, file=sys.stderr)
        print(f"⛔ {lost}; скажи владельцу живым словом и остановись: память ролей пишет служба контура, а она не "
              f"нашлась или не запустилась.", file=sys.stderr)
        print("   👉 Канал НЕ изобретай. Служба ставится ДО инструментов: сначала её собирают и проверяют, потом "
              "обновляют скрипты (порядок — в UPGRADE.md выпуска).", file=sys.stderr)
        sys.exit(NO_SERVICE_CODE)
    elif code in (1, 64) or (code == 70 and said and said[0].startswith(lost)):
        # Служба отказала до записи или откатила всё: из этого вызова в базе ничего нет
        for i, line in enumerate(said):
            print(f"⛔ {line}" if i == 0 and line.startswith(lost) else line, file=sys.stderr)
        # Запреты, оставленные в разделе при переносе (ключ «kept»), служба прежнего выпуска считает лишними знаками
        if code == 64 or (request.get("kept") and "Знаки не сошлись" in err):
            print(f"⛔ {lost}: служба не приняла запрос. Если служба старше этого инструмента — сначала собери и "
                  f"проверь службу его выпуска (порядок — в UPGRADE.md выпуска).", file=sys.stderr)
        sys.exit(code)

    # Служба запускалась, а ответ не разобран — запись могла состояться
    if dry:
        print("⛔ исход неизвестен — холостой прогон: живая база не менялась, но ответ службы не разобран; настоящая "
              "запись с той же службой дала бы тот же сбой.", file=sys.stderr)
    else:
        print(f"⛔ исход неизвестен: память могла измениться, а ответ службы не разобран. Прежде чем повторять, "
              f"посмотри, что лежит в базе: {look}", file=sys.stderr)
    print(f"   служба: код {code}; ответ: "
          f"{' · '.join(x for x in (out.strip()[:300], ' '.join(said)[:300]) if x) or 'пусто'}", file=sys.stderr)
    sys.exit(UNKNOWN_OUTCOME_CODE)
