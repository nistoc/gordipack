# -*- coding: utf-8 -*-
"""
bite-stand-needed-signs.py — приёмка: признаки «нужен» общего кода mezo_stand.py (раздел «ПРИЗНАКИ
«НУЖЕН»») и правила уборки контура (rules_allow_cleanup).

Каталог (стенд приёмки, подпапка черновой папки роли) НУЖЕН, если верен хоть один признак:
  ① им пользуются: правка внутри за последний час (час — у каждого файла и каталога), жив процесс из
    метки стенда; дерево не досчитано до конца — тоже «нужен»;
  ② он назван путём в открытой карточке (или её комментарии) или в записке за последние 7 суток;
  ③ хозяин объявил срок строкой «держу до <дата>[ <час>] UTC» с путём в ТОЙ ЖЕ строке — в карточке
    любого статуса, в записке любого возраста (живая лента, архив записок, ретро-импорт прежних
    каналов), по просьбе — в памяти ролей; истёкший срок не держит.
База не прочиталась — это не «нигде не назван»: needed_signs отвечает «нужен».
Уборка без слова владельца разрешена только там, где свод контура несёт оба правила уборки со
status = 'active'; свод не прочитался — ответ None, а не «правил нет» и не «правила есть».

ГДЕ ИДЁТ. Стенд — mezo_stand.new (во временной папке); в нём маленькие базы, собранные этой приёмкой
(карточки, комментарии, записки, архив и история записок, память ролей, свод правил), и каталоги с
нужным часом правки.
Живая база контура не открывается вовсе. Испытуемый помощник грузится отдельным модулем из файла
(--helper, по умолчанию mezo_stand.py рядом); нарочная поломка ложится в его копию на стенде.

СЛУЧАИ (у каждого встречный):
  ① правка файла в глубине 5 минут назад (каталоги — 2 часа назад) → «им пользуются»; всё старое → нет
  ② в метке стенда номер живого процесса → «идёт прогон»; номер завершившегося процесса → нет
  ③ обход упёрся в предел записей → «нужен: не досчитал»; предел больше дерева → нет
  ④ путь в комментарии ОТКРЫТОЙ карточки → «назван путём: карточка #N»; путь в закрытой карточке → нет
  ⑤ путь в записке 6 суток назад → назван; в записке 8 суток назад → нет
  ⑥ путь без диска «<родитель>/<имя>» (короткое имя) → назван; «<родитель>/<имя>0» и «<имя>.bak» → нет
  ⑦ «держу до <дата> <час> UTC» с путём в той же строке закрытой карточки → «срок объявлен»
  ⑧ истёкший срок с путём → нет
  ⑨ дата без часа держит до конца этих суток UTC: в полдень → да; в первую минуту следующих → нет
  ⑩ «держу до» без пути в строке (путь — строкой ниже) → нет
  ⑪ «держу до» в памяти роли: с with_memory → да (подпись «память <РОЛЬ> · <раздел>»); без него → нет
  ⑫ базы нет или файл — не база → needed_signs «базу прочитать не удалось — считаю нужным», файл не
     создан; база без таблицы комментариев → reference_texts бросает SignsUnreadable с прочитанным
     в .partial; встречный — читаемая база, каталог нигде не назван → пустой список
  ⑬ rules_allow_cleanup: оба правила уборки active → True
  ⑭ одного правила нет → False, недостающее названо
  ⑮ правило снято (status = revoked) → False, названо со статусом
  ⑯ нет таблицы rules / нет файла базы → None с причиной, файл не создан
  ⑰ «держу до <будущая дата>» с путём ТОЛЬКО в архиве записок (messages_archive) → «срок объявлен —
     записка #N»; встречный: база без архива и без истории записок → не ошибка, признака нет
  ⑱ то же ТОЛЬКО в истории записок (messages_history) → держит; встречный: база с архивом, но без
     истории → не ошибка, запись истории другой базы не держит

НАРОЧНЫЕ ПОЛОМКИ (--break <имя>) — список замен в копии помощника; ожидаемые провалы записаны
ДО прогона в BREAK_FAILS; прогон с --break сверяет ожидание с фактом.

    python bite-stand-needed-signs.py
    python bite-stand-needed-signs.py --helper <путь к mezo_stand.py>
    python bite-stand-needed-signs.py --break <имя>
"""
import argparse
import calendar
import importlib.util
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mezo_stand  # noqa: E402 — стенд этой приёмки; испытуемый помощник грузится отдельно (load_helper)

MIN = 60
HOUR = 3600
DAY = 86400
MARKER = ".mezo_stand_kept"
ROLE = "ACCNEED"
CLEANUP_KEYS = ("stand-lives-while-needed", "own-scratch-folders")   # имена правил — из пакета, не из ответа

# Нарочные поломки: список замен в копии помощника. Каждая заменяемая строка обязана встретиться ровно
# один раз — иначе помощник менялся, и приёмку надо править, а не гадать.
BREAKS = {
    "fresh-ignored": [("        if age < window_s:", "        if False:")],
    "pid-ignored": [("            if _pid_alive(pid):", "            if False:")],
    "walk-unlimited": [("            if seen > limit:", "            if False:")],
    "closed-cards-count": [(
        "    open_cards = f\"status NOT IN ({', '.join(repr(s) for s in SIGN_CLOSED_STATUSES)})\"",
        "    open_cards = \"status IS NOT NULL\"")],
    "notes-any-age": [('(stamp, f"-{days} days")):', '(stamp, "-36500 days")):')],
    "tail-dropped": [("        if len(parts) >= 2:", "        if False:")],
    "hold-cards-unread": [('blocked_reason FROM backlog"):', 'blocked_reason FROM backlog WHERE 0"):')],
    "expiry-ignored": [("        if end is not None and moment < end:", "        if end is not None:")],
    "date-only-start-of-day": [("        return (day + dt.timedelta(days=1)).timestamp()",
                                "        return day.timestamp()")],
    "hold-any-line": [(
        "if not _HOLD_WORDS.search(line) or not _spelled_in(_normalized(line), spellings):",
        "if not _HOLD_WORDS.search(line) or not _spelled_in(_normalized(text), spellings):")],
    "hold-memory-skipped": [('        if holds_only and not _HOLD_WORDS.search(body or ""):',
                             "        if holds_only:")],
    "unread-as-empty": [(
        "        reasons.append(f\"базу прочитать не удалось — считаю нужным: {'; '.join(e.errors)}\")",
        "        pass")],
    "rules-always-false": [("    return True, f\"в своде действуют: {', '.join(keys)}\"",
                            "    return False, f\"в своде действуют: {', '.join(keys)}\"")],
    "rules-any-one": [("    if absent or retired:", "    if len(absent) == len(keys) or retired:")],
    "rules-status-ignored": [(
        '[f"{k} (status={status[k] or \'пусто\'})" for k in keys if k in status and status[k] != "active"]',
        '[f"{k} (status={status[k] or \'пусто\'})" for k in keys if False]')],
    "rules-none-as-true": [('        return None, f"таблица rules не читается: {e}"',
                            '        return True, f"таблица rules не читается: {e}"')],
    # архив и история записок: одна и та же строка перечня таблиц, у каждой поломки — свой пропуск
    "hold-archive-unread": [('        for table in ("messages", "messages_archive", "messages_history"):',
                             '        for table in ("messages", "messages_history"):')],
    "hold-history-unread": [('        for table in ("messages", "messages_archive", "messages_history"):',
                             '        for table in ("messages", "messages_archive"):')],
}

# 📋 ОЖИДАЕМЫЕ ПРОВАЛЫ КАЖДОЙ ПОЛОМКИ — записаны ДО первого прогона. Расхождение с прогоном не
# исправляется молча: запись остаётся, рядом пишется, что дал прогон и почему.
BREAK_FAILS = {
    "fresh-ignored": "①",
    "pid-ignored": "②",
    "walk-unlimited": "③",
    "closed-cards-count": "④",
    "notes-any-age": "⑤",
    "tail-dropped": "⑥",
    "hold-cards-unread": "⑦",
    # истёкший срок держит: падает ⑧ и встречный ⑨ (первая минута следующих суток)
    "expiry-ignored": "⑧⑨",
    "date-only-start-of-day": "⑨",
    "hold-any-line": "⑩",
    "hold-memory-skipped": "⑪",
    "unread-as-empty": "⑫",
    "rules-always-false": "⑬",
    "rules-any-one": "⑭",
    "rules-status-ignored": "⑮",
    "rules-none-as-true": "⑯",
    # записаны до первого прогона ⑰ ⑱
    "hold-archive-unread": "⑰",
    "hold-history-unread": "⑱",
}

CASE_IDS = ["①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨", "⑩", "⑪", "⑫", "⑬", "⑭", "⑮", "⑯", "⑰", "⑱"]
RESULTS: list[tuple[str, bool]] = []


def case(number: str, title: str, ok: bool, detail: str) -> None:
    RESULTS.append((number, bool(ok)))
    print(f"{'✅' if ok else '🔴'} {number} {title}\n   {detail}")


def apply_break(helper: Path, name: str, dest: Path) -> Path:
    src = helper.read_text(encoding="utf-8")
    for old, new in BREAKS[name]:
        if src.count(old) != 1:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: место нарочной поломки «{name}» встречается {src.count(old)} раз "
                  f"вместо одного — помощник менялся, правь приёмку")
            sys.exit(mezo_stand.finish(2))
        src = src.replace(old, new, 1)
    dest.mkdir(parents=True, exist_ok=True)
    broken = dest / "mezo_stand.py"
    broken.write_text(src, encoding="utf-8")
    return broken


def load_helper(path: Path):
    """Испытуемый помощник — отдельным модулем из файла: стенд этой приёмки ведёт помощник рядом,
    а судятся функции копии (с поломкой или без)."""
    spec = importlib.util.spec_from_file_location("mezo_stand_under_test", str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def age(path: Path, seconds_ago: float) -> None:
    """Час правки всего дерева — снизу вверх, чтобы правка ребёнка не сдвинула родителя."""
    t = time.time() - seconds_ago
    for dirpath, _dirnames, filenames in os.walk(path, topdown=False):
        for n in filenames:
            os.utime(os.path.join(dirpath, n), (t, t))
        os.utime(dirpath, (t, t))


def touch(path: Path, seconds_ago: float) -> None:
    t = time.time() - seconds_ago
    os.utime(path, (t, t))


def old_dir(path: Path, files: int = 1) -> Path:
    """Каталог с файлами, весь — двухчасовой давности."""
    path.mkdir(parents=True, exist_ok=True)
    for i in range(files):
        (path / f"f{i}.txt").write_text("x", encoding="utf-8")
    age(path, 2 * HOUR)
    return path


def utc_text(ts: float, fmt: str = "%Y-%m-%d %H:%M") -> str:
    return time.strftime(fmt, time.gmtime(ts))


def make_db(path: Path, with_events: bool = True) -> sqlite3.Connection:
    """Маленькая база с теми таблицами и колонками, что читают признаки ② и ③."""
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    con.execute("CREATE TABLE backlog (id INTEGER PRIMARY KEY, title TEXT, body_md TEXT, done_when TEXT, "
                "blocked_reason TEXT, status TEXT)")
    if with_events:
        con.execute("CREATE TABLE backlog_events (id INTEGER PRIMARY KEY, backlog_id INTEGER, body_md TEXT)")
    con.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, timestamp TEXT, body_md TEXT)")
    con.execute("CREATE TABLE phoenix (role TEXT, section TEXT, body TEXT, PRIMARY KEY (role, section))")
    return con


def notes_db(path: Path, table: str, note_id: int, body: str, days_ago: int) -> Path:
    """База признаков, где записка со сроком лежит ТОЛЬКО в table (архив или история записок):
    живая лента пуста, второй из двух таблиц нет вовсе. Колонки — как в схеме контура."""
    con = make_db(path)
    con.execute(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY, writer_role TEXT NOT NULL, "
                "timestamp TEXT NOT NULL, body_md TEXT NOT NULL, tags TEXT DEFAULT '[]', "
                "priority TEXT DEFAULT 'normal', resolved INTEGER DEFAULT 0)")
    con.execute(f"INSERT INTO {table} (id, writer_role, timestamp, body_md) VALUES (?, ?, datetime('now', ?), ?)",
                (note_id, ROLE, f"-{days_ago} days", body))
    con.commit()
    con.close()
    return path


def rules_db(path: Path, rows) -> Path:
    """База со сводом правил: rows — [(ключ, статус)]; rows=None — таблицы rules нет вовсе."""
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    con.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY)")
    if rows is not None:
        con.execute("CREATE TABLE rules (rule_key TEXT PRIMARY KEY, status TEXT)")
        con.executemany("INSERT INTO rules VALUES (?, ?)", rows)
    con.commit()
    con.close()
    return path


def dead_pid() -> int:
    """Номер процесса, который уже завершился."""
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


def run_cases(root: Path, ms) -> None:
    now = time.time()
    fut_dt = utc_text(now + 2 * DAY)
    fut_d = utc_text(now + 2 * DAY, "%Y-%m-%d")
    past_d = utc_text(now - 3 * DAY, "%Y-%m-%d")

    # ── ① свежая правка в глубине ──
    d1 = root / "t1" / "fresh-deep"
    (d1 / "sub" / "run").mkdir(parents=True)
    (d1 / "sub" / "run" / "log.txt").write_text("x", encoding="utf-8")
    age(d1, 2 * HOUR)
    touch(d1 / "sub" / "run" / "log.txt", 5 * MIN)
    d1b = old_dir(root / "t1" / "all-old", files=3)
    s1, s1b = ms.sign_in_use(d1), ms.sign_in_use(d1b)
    case("①", "правка файла в глубине 5 минут назад → «им пользуются»; всё двухчасовое → нет",
         bool(s1) and s1.startswith("им пользуются: правка 5 мин назад") and s1b is None,
         f"в глубине: «{s1}» · всё старое: {s1b!r} (ждём None)")

    # ── ② живой процесс в метке стенда ──
    d2 = root / "t2" / "live-run"
    d2.mkdir(parents=True)
    (d2 / MARKER).write_text(f"script=probe\npid={os.getpid()}\n", encoding="utf-8")
    age(d2, 2 * HOUR)
    gone = dead_pid()
    d2b = root / "t2" / "dead-run"
    d2b.mkdir(parents=True)
    (d2b / MARKER).write_text(f"script=probe\npid={gone}\n", encoding="utf-8")
    age(d2b, 2 * HOUR)
    s2, s2b = ms.sign_in_use(d2), ms.sign_in_use(d2b)
    case("②", "в метке стенда номер живого процесса → «идёт прогон»; номер завершившегося → нет",
         s2 == f"идёт прогон: жив процесс {os.getpid()} из метки стенда" and s2b is None,
         f"живой: «{s2}» · завершившийся ({gone}): {s2b!r} (ждём None)")

    # ── ③ предел обхода ──
    d3 = old_dir(root / "t3" / "many-entries", files=30)
    s3, s3b = ms.sign_in_use(d3, limit=10), ms.sign_in_use(d3, limit=1000)
    case("③", "обход упёрся в предел записей → «нужен: не досчитал»; предел больше дерева → нет",
         bool(s3) and s3.startswith("нужен: не досчитал") and s3b is None,
         f"предел 10: «{s3}» · предел 1000: {s3b!r} (ждём None)")

    # ── база признаков ② и ③ ──
    db = root / "db" / "signs.db"
    con = make_db(db)

    def card(status, body):
        return con.execute("INSERT INTO backlog (title, body_md, status) VALUES ('приёмка признаков', ?, ?)",
                           (body, status)).lastrowid

    def comment(card_id, body):
        con.execute("INSERT INTO backlog_events (backlog_id, body_md) VALUES (?, ?)", (card_id, body))

    def note(body, days_ago):
        return con.execute("INSERT INTO messages (timestamp, body_md) VALUES (datetime('now', ?), ?)",
                           (f"-{days_ago} days", body)).lastrowid

    p4 = old_dir(root / "t4" / "named-open-card")
    p4b = old_dir(root / "t4" / "named-closed-card")
    c4 = card("open", "тело без пути")
    comment(c4, f"рабочий каталог: {p4}")
    c4b = card("done", f"рабочий каталог: {p4b}")
    p5 = old_dir(root / "t5" / "named-note-6d")
    p5b = old_dir(root / "t5" / "named-note-8d")
    n5 = note(f"вывод: {p5}", 6)
    note(f"вывод: {p5b}", 8)
    p6 = old_dir(root / "t6" / "w6")
    p6b = old_dir(root / "t6" / "w7")
    n6 = note("смотри t6/w6/out.txt, а ещё t6/w70 и t6/w7.bak", 1)
    p7 = old_dir(root / "t7" / "held-future")
    c7 = card("done", f"держу до {fut_dt} UTC: {p7}")
    p8 = old_dir(root / "t8" / "held-expired")
    note(f"держу до {past_d}: {p8}", 10)
    p9 = old_dir(root / "t9" / "held-date-only")
    day9 = utc_text(now, "%Y-%m-%d")
    n9 = note(f"держу до {day9} — {p9}", 10)
    p10 = old_dir(root / "t10" / "held-next-line")
    note(f"держу до {fut_d}: вывод ниже\n{p10}", 10)
    p11 = old_dir(root / "t11" / "held-in-memory")
    con.execute("INSERT INTO phoenix VALUES (?, 'state', ?)",
                (ROLE, f"рабочие каталоги:\nдержу до {fut_dt} UTC — {p11.as_posix()}"))
    p12 = old_dir(root / "t12" / "clean-dir")
    con.commit()
    con.close()

    refs = ms.reference_texts(db)
    holds = ms.hold_texts(db)
    holds_mem = ms.hold_texts(db, with_memory=True)

    # ── ④ открытая карточка ──
    s4, s4b = ms.sign_named(p4, refs), ms.sign_named(p4b, refs)
    case("④", "путь в комментарии ОТКРЫТОЙ карточки → «назван путём: карточка #N»; путь в закрытой → нет",
         s4 == f"назван путём: карточка #{c4}" and s4b is None,
         f"открытая #{c4}: «{s4}» · закрытая #{c4b}: {s4b!r} (ждём None)")

    # ── ⑤ записки за 7 суток ──
    s5, s5b = ms.sign_named(p5, refs), ms.sign_named(p5b, refs)
    case("⑤", "путь в записке 6 суток назад → назван; в записке 8 суток назад → нет",
         s5 == f"назван путём: записка #{n5}" and s5b is None,
         f"6 суток: «{s5}» · 8 суток: {s5b!r} (ждём None)")

    # ── ⑥ написание без диска ──
    s6, s6b = ms.sign_named(p6, refs), ms.sign_named(p6b, refs)
    case("⑥", "путь без диска «t6/w6/…» (имя короче 12 знаков) → назван; «t6/w70» и «t6/w7.bak» → нет",
         s6 == f"назван путём: записка #{n6}" and s6b is None,
         f"t6/w6: «{s6}» · t6/w7: {s6b!r} (ждём None)")

    # ── ⑦–⑩ признак ③ ──
    s7 = ms.sign_hold(p7, holds)
    want7 = f"срок объявлен: «держу до {fut_dt} UTC» — карточка #{c7}"
    case("⑦", "«держу до <дата> <час> UTC» с путём в той же строке закрытой карточки → «срок объявлен»",
         s7 == want7, f"«{s7}» (ждём «{want7}»)")
    s8 = ms.sign_hold(p8, holds)
    case("⑧", "истёкший срок «держу до» с путём → нет", s8 is None, f"{s8!r} (ждём None)")
    noon = calendar.timegm(time.strptime(day9 + " 12:00", "%Y-%m-%d %H:%M"))
    next_day = noon + 12 * HOUR + MIN
    s9, s9b = ms.sign_hold(p9, holds, now=noon), ms.sign_hold(p9, holds, now=next_day)
    want9 = f"срок объявлен: «держу до {day9}» — записка #{n9}"
    case("⑨", "дата без часа держит до конца этих суток UTC: в полдень → да; в первую минуту следующих → нет",
         s9 == want9 and s9b is None,
         f"полдень {utc_text(noon)} UTC: «{s9}» · {utc_text(next_day)} UTC: {s9b!r} (ждём None)")
    s10 = ms.sign_hold(p10, holds)
    case("⑩", "«держу до» без пути в строке (путь — строкой ниже) → нет", s10 is None, f"{s10!r} (ждём None)")

    # ── ⑪ память роли ──
    s11, s11b = ms.sign_hold(p11, holds_mem), ms.sign_hold(p11, holds)
    want11 = f"срок объявлен: «держу до {fut_dt} UTC» — память {ROLE} · state"
    case("⑪", "«держу до» в памяти роли: с with_memory → да с подписью раздела; без него → нет",
         s11 == want11 and s11b is None, f"с памятью: «{s11}» · без: {s11b!r} (ждём None)")

    # ── ⑫ база не читается ──
    missing = root / "db" / "no-such.db"
    junk = root / "db" / "junk.db"
    junk.write_bytes(b"not a database " * 200)
    r_missing = ms.needed_signs(p12, db_path=missing)
    r_junk = ms.needed_signs(p12, db_path=junk)
    r_clean = ms.needed_signs(p12, db_path=db)
    db_noev = root / "db" / "no-events.db"
    con = make_db(db_noev, with_events=False)
    con.execute("INSERT INTO backlog (title, body_md, status) VALUES ('карточка', 'тело', 'open')")
    con.commit()
    con.close()
    try:
        ms.reference_texts(db_noev)
        raised, partial = False, []
    except ms.SignsUnreadable as e:
        raised, partial = True, e.partial
    said = "базу прочитать не удалось — считаю нужным"
    ok_missing = len(r_missing) == 1 and r_missing[0].startswith(said) and not missing.exists()
    ok_junk = len(r_junk) == 1 and r_junk[0].startswith(said)
    case("⑫", "базы нет или файл — не база → «базу прочитать не удалось — считаю нужным», файл не создан; "
         "база без комментариев карточек → SignsUnreadable с прочитанным; встречный: читаемая база, "
         "каталог нигде не назван → пусто",
         ok_missing and ok_junk and raised and len(partial) == 1 and r_clean == [],
         f"нет файла: {r_missing} (файл появился: {missing.exists()}) · не база: {r_junk} · без "
         f"комментариев: исключение {raised}, прочитано {len(partial)} (ждём 1) · читаемая: {r_clean} (ждём [])")

    # ── ⑬–⑯ правила уборки контура ──
    both = rules_db(root / "rules" / "both.db", [(k, "active") for k in CLEANUP_KEYS])
    one = rules_db(root / "rules" / "one.db", [("own-scratch-folders", "active")])
    rev = rules_db(root / "rules" / "revoked.db",
                   [("own-scratch-folders", "active"), ("stand-lives-while-needed", "revoked")])
    none_tab = rules_db(root / "rules" / "no-table.db", None)
    no_file = root / "rules" / "no-such.db"
    v13 = ms.rules_allow_cleanup(both)
    case("⑬", "оба правила уборки со status = active → True",
         v13[0] is True, f"ответ: {v13}")
    v14 = ms.rules_allow_cleanup(one)
    case("⑭", "одного правила нет → False, недостающее названо (а действующее — нет)",
         v14[0] is False and "нет в своде: stand-lives-while-needed" in v14[1]
         and "own-scratch-folders" not in v14[1], f"ответ: {v14}")
    v15 = ms.rules_allow_cleanup(rev)
    case("⑮", "правило снято (status = revoked) → False, названо со статусом",
         v15[0] is False and "снято: stand-lives-while-needed (status=revoked)" in v15[1], f"ответ: {v15}")
    v16, v16b = ms.rules_allow_cleanup(none_tab), ms.rules_allow_cleanup(no_file)
    case("⑯", "нет таблицы rules или нет файла базы → None с причиной (не «правил нет»), файл не создан",
         v16[0] is None and "таблица rules не читается" in v16[1] and v16b[0] is None
         and not no_file.exists(),
         f"нет таблицы: {v16} · нет файла: {v16b} · файл появился: {no_file.exists()}")

    # ── ⑰ ⑱ «держу до» в архиве и в истории записок (у каждой базы — только одна из двух таблиц) ──
    p17 = old_dir(root / "t17" / "held-in-archive")
    p18 = old_dir(root / "t18" / "held-in-history")
    db_arch = notes_db(root / "db" / "archive.db", "messages_archive", 501, f"держу до {fut_dt} UTC: {p17}", 40)
    db_hist = notes_db(root / "db" / "history.db", "messages_history", 701,
                       f"держу до {fut_dt} UTC — {p18.as_posix()}", 400)

    def holds_or_errors(path: Path):
        try:
            return ms.hold_texts(path), None
        except ms.SignsUnreadable as e:
            return e.partial, e.errors

    h_arch, e_arch = holds_or_errors(db_arch)
    h_hist, e_hist = holds_or_errors(db_hist)
    h_none, e_none = holds_or_errors(db)          # база ④–⑪: ни архива, ни истории записок
    s17, s17b = ms.sign_hold(p17, h_arch), ms.sign_hold(p17, h_none)
    want17 = f"срок объявлен: «держу до {fut_dt} UTC» — записка #501"
    case("⑰", "«держу до» с путём ТОЛЬКО в архиве записок (40 суток назад) → держит; встречный: база без "
         "архива и без истории → не ошибка, признака нет",
         s17 == want17 and e_arch is None and e_none is None and s17b is None,
         f"архив: «{s17}» (ждём «{want17}»), ошибки {e_arch} · без архива и истории: {s17b!r} (ждём None), "
         f"ошибки {e_none} (ждём None)")
    s18, s18b = ms.sign_hold(p18, h_hist), ms.sign_hold(p18, h_arch)
    want18 = f"срок объявлен: «держу до {fut_dt} UTC» — записка #701"
    case("⑱", "«держу до» с путём ТОЛЬКО в истории записок (400 суток назад) → держит; встречный: база с "
         "архивом без истории → не ошибка, этот путь не держит",
         s18 == want18 and e_hist is None and s18b is None,
         f"история: «{s18}» (ждём «{want18}»), ошибки {e_hist} · база с архивом: {s18b!r} (ждём None)")


def main() -> int:
    ap = argparse.ArgumentParser(description="приёмка: признаки «нужен» и правила уборки контура (mezo_stand.py)")
    ap.add_argument("--helper", default=str(HERE / "mezo_stand.py"), help="помощник под испытанием")
    ap.add_argument("--break", dest="break_name", choices=sorted(BREAKS), help="нарочная поломка")
    a = ap.parse_args()

    root = mezo_stand.new("bite-stand-needed-")
    helper = Path(a.helper).resolve()
    if a.break_name:
        helper = apply_break(helper, a.break_name, root / "broken")
        print(f"🧪 НАРОЧНАЯ ПОЛОМКА «{a.break_name}»: ждём провала РОВНО {' '.join(BREAK_FAILS[a.break_name])} "
              f"(записано в BREAK_FAILS до прогона)\n")
    print(f"помощник под испытанием: {helper}\n")
    run_cases(root, load_helper(helper))

    failed = [n for n, ok in RESULTS if not ok]
    passed = len(RESULTS) - len(failed)
    covered = sorted(set().union(*(set(v) for v in BREAK_FAILS.values())), key=CASE_IDS.index)
    uncovered = [n for n in CASE_IDS if n not in covered]
    print("")
    mismatch = False
    if a.break_name:
        expected = set(BREAK_FAILS[a.break_name])
        if expected == set(failed):
            print(f"🧪 ожидание поломки «{a.break_name}» ПОДТВЕРДИЛОСЬ: провалены ровно {' '.join(failed)}")
            mezo_stand.expected_break()
        else:
            mismatch = True
            print(f"⚠️ ожидание поломки «{a.break_name}» НЕ ПОДТВЕРДИЛОСЬ: ждали "
                  f"{' '.join(n for n in CASE_IDS if n in expected)}, провалены {' '.join(failed) or 'ничего'}")
    print(f"ИТОГ: {passed} из {len(RESULTS)} · покрыто нарочными поломками {len(covered)}: {' '.join(covered)} · "
          f"без поломки (контрольные): {' '.join(uncovered) or 'нет'}")
    return 0 if not failed and not mismatch else 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
