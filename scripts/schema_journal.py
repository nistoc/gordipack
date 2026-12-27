"""Журнал изменений схемы: шаг записывает СЕБЯ, и это проверяется отпечатком.

🔴 ПОВОД (замер @PROTO #3419, 08.08 14:51 UTC, подтверждён моей рукой 15:02):
база отвечала «рубеж v3, шагов 7, сверх рубежа 0», а схема ушла на ЧЕТЫРЕ шага вперёд —
`message_addressee`, поля основания у правил, умолчание `unset`, обратное заполнение.
Журнал заполнили один раз при накате 06.08 и с тех пор он мёртв: кода, который в него
пишет, в `scripts/` не было ВООБЩЕ.

🪤 ПОЧЕМУ ЭТО ХУЖЕ ПУСТОГО ПОЛЯ. Шаг 006 делался против номера версии, который отставал
и выглядел достоверным. Починка была верной — номер перестал храниться и стал вычисляться
из журнала. Но:

    вычисляемое честно ровно настолько, насколько честен ИСТОЧНИК.
    Ложь убрали из ХРАНЕНИЯ и оставили на ВХОДЕ.

«0 сверх рубежа» читается как «всё учтено» — то есть уверенно и неправильно. Пустое поле
видно, а уверенный неверный ответ не проверяет никто.

🎯 ЧЕМ ЧИНИТСЯ — ПОСТРОЕНИЕМ, А НЕ ПАМЯТЬЮ. «Не забыть дописать строку» было бы ПЯТЫМ
механизмом-который-надо-вспомнить, а четыре предыдущих у нас уже мертвы (--task 0 из 1724 ·
parent_id 0 из 84 · «какой запиской» 0 из 9 · гашение срочности 0 из 546). Поэтому:

  ① шаг пишет себя сам — `record_step()` в той же транзакции, что и правка схемы;
  ② у каждой записи хранится ОТПЕЧАТОК схемы на момент шага;
  ③ проверка сверяет отпечаток ТЕКУЩЕЙ схемы с последним записанным. Расходится —
     значит схему меняли мимо журнала, и это видно БЕЗ реестра «что какой шаг создал».

⚖️ Отпечаток ловит обе стороны, о которых просил @PROTO: и след без записи, и запись
без следа. Реестр ожидаемых следов вести руками не нужно — он протух бы первым.

⚠️ ГРАНИЦА, НАЗВАННАЯ ВСЛУХ: отпечаток видит СТРУКТУРУ (sqlite_master), а не данные.
Шаг, который только переписывает строки (как обратное заполнение адресатов), структуру
не меняет и отпечаток не сдвинет — такой шаг обязан записать себя сам, проверка его
отсутствие не поймает. Это не дыра в проверке, это предел самого признака.
"""
import atexit
import hashlib
import os
import re
import sqlite3
import sys


def split_statements(sql):
    """Разбить набор операторов правки схемы на отдельные — НЕ через `sql.split(";")`.

    🩸 НАЙДЕНО @OPSSRE 23.08, и найдено ценой сломанной схемы. Два шага хранили правку
    одной строкой и резали её по точке с запятой. Первый же комментарий со словами
    «…ПРЕЖНЕГО тела; NULL — первая версия» РАЗОРВАЛ ОПЕРАТОР ПОПОЛАМ, и SQLite ответил
    «incomplete input» — при ПРИМЕНЕНИИ, а не при чтении кода.
    🎯 Его формулировка, забираю: приём работал не потому, что верен, а потому, что
    в комментариях пока не встречалось точки с запятой. **Знак препинания в пояснении
    ломает схему.** То же случилось бы со значением `VALUES ('a;b')`.
    ⚖️ Мест оказалось ДВА, а не одно, как в заявке: `20260816-tool-leases.py`
    и `20260820-role-skills.py`.
    ⛔ Почему не `executescript`: он делает COMMIT перед выполнением и тем разрывает
    транзакцию, в которой шаг обязан записать себя рядом с правкой. Лечение было бы
    хуже болезни — журнал снова начал бы врать про «ту же транзакцию».
    ⚖️ `sqlite3.complete_statement` разбирает сам SQLite: он видит и комментарии,
    и строковые значения (проверено замером, случаи ①② приёмки).
    """
    chunks, buf = [], ""
    for line in sql.splitlines(keepends=True):
        buf += line
        if sqlite3.complete_statement(buf):
            chunks.append(buf)
            buf = ""
    if buf.strip():
        chunks.append(buf)
    # Кусок из одних комментариев и пробелов оператором не является: SQLite на нём
    # промолчит, но «выполнено 5 операторов» станет неправдой, а число тут — замер.
    alive = []
    for k in chunks:
        body = "\n".join(s for s in k.splitlines()
                         if s.strip() and not s.strip().startswith("--"))
        if body.strip():
            alive.append(k)
    return alive


# ОТКАЗ ЧТЕНИЯ МИМО СЛУЖБЫ (read-guard.py). Когда он включён, по прежнему адресу базы стоит указатель: шаг схемы увидел бы базу без
# единой таблицы и назвал бы неверную причину. Включение оборвалось — там нет ничего, и шаг завёл бы пустой файл. Поэтому шаг,
# запущенный по прежнему адресу, останавливается здесь — до первого запроса — и называет готовую команду; прошедший шаг обновляет
# указатель сам, чтобы тот знал новую таблицу.

def pointer_refusal(db_path) -> str | None:
    """Слова отказа, если по этому адресу не сама база: указатель, а то и ничего — включение отказа чтения оборвалось; None — база на
    месте. mezo_paths рядом нет или он прежний — None."""
    try:
        import mezo_paths
        trouble = mezo_paths.astray(db_path)
        if trouble:
            return f"⛔ НЕ ЗАПУСТИЛСЯ: {trouble[1]}\n   Шаг ничего не менял."
        if not mezo_paths.is_pointer(db_path):
            return None
    except (ImportError, AttributeError):
        return None
    real = mezo_paths.real_db(db_path).as_posix()
    keys = sys.argv[1:]
    if keys and not keys[0].startswith("-"):           # самый старый шаг берёт путь первым аргументом
        keys[0] = real
    else:
        for i in range(len(keys) - 1, -1, -1):
            if keys[i] == "--db" or keys[i].startswith("--db="):
                del keys[i:i + 2 if keys[i] == "--db" else i + 1]
        keys += ["--db", real]
    # двойные кавычки понимают и cmd.exe, и PowerShell, и bash; одинарные cmd.exe — нет
    again = " ".join(["python", *(x if re.fullmatch(r"[\w./:=-]+", x) else f'"{x}"' for x in (sys.argv[0].replace("\\", "/"), *keys))])
    return (f"⛔ НЕ ЗАПУСТИЛСЯ: по адресу {db_path} стоит указатель — отказ чтения мимо службы включён, сама база лежит в {real}.\n"
            f"   Та же команда по адресу самой базы: {again}\n"
            f"   Шаг ничего не менял.")


def _refuse_step_at_pointer() -> None:
    main = getattr(sys.modules.get("__main__"), "__file__", None) or ""
    if not re.match(r"\d{8}-", os.path.basename(main)):
        return                                         # модуль подключил не шаг схемы, запущенный сам
    with open(main, encoding="utf-8-sig") as f:
        if "real_db" in f.read():
            return                                     # шаг берёт адрес самой базы сам
    args = sys.argv[1:]
    named = next((a[len("--db="):] for a in args if a.startswith("--db=")), None)
    if named is None and "--db" in args[:-1]:
        named = args[args.index("--db") + 1]
    if named is None and args and not args[0].startswith("-"):
        named = args[0]
    scripts = os.path.dirname(os.path.dirname(os.path.abspath(main)))
    refusal = pointer_refusal(named or os.path.join(os.path.dirname(scripts), "mezosync.db"))
    if refusal:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print(refusal)
        sys.exit(2)


def _keep_pointer(conn) -> None:
    """Обновить указатель при выходе из программы: к тому времени шаг уже сохранён."""
    try:
        import mezo_paths
        file = next((r[2] for r in conn.execute("PRAGMA database_list") if r[1] == "main"), "")
        db = mezo_paths.pointer_of(file)
    except (ImportError, AttributeError):
        return
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "read-guard.py")
    if db is None or not os.path.isfile(path):
        return

    def refresh():
        import importlib.util
        spec = importlib.util.spec_from_file_location("read_guard_of_journal", path)
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        try:
            words = guard.refresh(db)
        except (OSError, sqlite3.Error, guard.Refused) as e:
            words = f"⚠️ указатель на прежнем месте базы не обновлён ({e}): повторить — {guard.command(db)}"
        if words:
            print(words)
    atexit.register(refresh)


def precheck(db_path) -> str | None:
    """Предусловия шага схемы — СЛОВАМИ, до первого запроса. None — всё на месте.

    🩸 ПОВОД — приёмка @STUD карточки #380 (04.09 20:11 UTC) и его же находка на карточке
    #508. Шаг проверял ОДНО предусловие («файл базы существует») громко и понятно, а
    остальные не проверял вовсе — они приходили ПАДЕНИЕМ из чужого модуля, четыре кадра
    стека, «sqlite3.OperationalError: no such table: schema_migrations». Читатель по виду
    ответа не отличал «я дал не тот путь» от «шаг сломан». А заявитель карточки — соседний
    контур с базой БЕЗ журнала схемы: их прогон падал ровно так.
    ⚡ КЛАСС: предусловия, проверенные НЕ ВСЕ, — хуже непроверенных: одно понятное
    сообщение учит читателя, что остальные отказы тоже будут понятными.

    Три предусловия, каждое — своим словом и с подсказкой, что сделать:
      · файл есть · это база SQLite (по заголовку файла, без открытия) · журнал схемы есть.
    ⚖️ Проверка журнала — ТОЛЬКО наличие таблицы. Её колонки доводит ensure_column():
    это законное состояние старой базы, а не отказ.
    """
    import os
    file_path = os.path.abspath(str(db_path))
    at_pointer = pointer_refusal(file_path)
    if at_pointer:
        return at_pointer
    if not os.path.isfile(file_path):
        return (f"⛔ НЕ ЗАПУСТИЛСЯ: файла базы нет — {file_path}\n"
                f"   Проверь --db. Шаг ничего не менял.")
    try:
        with open(file_path, "rb") as fh:
            head = fh.read(16)
    except OSError as e:
        return f"⛔ НЕ ЗАПУСТИЛСЯ: файл базы не читается — {file_path} ({e}). Шаг ничего не менял."
    if head != b"SQLite format 3\x00":
        return (f"⛔ НЕ ЗАПУСТИЛСЯ: это не база SQLite — {file_path}\n"
                f"   (заголовок файла не «SQLite format 3»). Проверь --db. Шаг ничего не менял.")
    try:
        conn = sqlite3.connect(file_path)
        present = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                            "AND name='schema_migrations'").fetchone()
        conn.close()
    except sqlite3.Error as e:
        return f"⛔ НЕ ЗАПУСТИЛСЯ: база не открывается — {file_path} ({e}). Шаг ничего не менял."
    if not present:
        return ("⛔ НЕ ЗАПУСТИЛСЯ: в этой базе НЕТ ЖУРНАЛА СХЕМЫ (таблицы schema_migrations).\n"
                "   Шаги схемы записывают себя в журнал той же транзакцией, без него не работают.\n"
                "   Сначала заведи журнал: python <клон пакета>/vnext/prototype/migrate-live.py --db <эта база>\n"
                "   (он создаёт schema_migrations и накатывает отметки версий по порядку). Шаг ничего не менял.")
    return None


# Приставка имён триггеров отказа записи мимо службы. Литерал: он повторяет mezo_wall.GUARD_PREFIX + "*", но mezo_wall
# отсюда НЕ импортируется — schema_journal без зависимостей, его зовут шаги схемы прежних выпусков.
GUARD_TRIGGER_GLOB = "gordi_wall_guard_*"


def fingerprint(conn):
    """Отпечаток СТРУКТУРЫ базы: таблицы, вью, триггеры, индексы — без данных.

    Автоиндексы SQLite исключены: они появляются и исчезают сами при работе с ключами
    и структурным решением не являются — иначе проверка краснела бы на чужой ни в чём
    не повинной вставке.

    Триггеры отказа записи мимо службы (тип trigger, имя по образцу GUARD_TRIGGER_GLOB) в отпечаток НЕ входят.
    Прежние отпечатки это не сдвигает: триггеров с такой приставкой до сих пор не было. ГРАНИЦА, названная вслух:
    эти триггеры журнал схемы НЕ видит; их состояние (имена и тексты всех, лишний триггер с приставкой —
    «повреждён») судит guard-wall.py. Включение и снятие отказа шагом схемы не является и журнал не пишет: на копиях
    базы для стенда триггеры снимаются, и запись журнала с ними разошлась бы со структурой.
    """
    rows = conn.execute(
        "SELECT type, name, COALESCE(sql, '') FROM sqlite_master "
        "WHERE name NOT LIKE 'sqlite_autoindex%' AND NOT (type='trigger' AND name GLOB ?) ORDER BY type, name",
        (GUARD_TRIGGER_GLOB,)).fetchall()
    norm = "\n".join(f"{t}|{n}|{' '.join((s or '').split())}" for t, n, s in rows)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def ensure_column(conn):
    """Колонки отпечатка и автора. Идемпотентно (правило migration-safety)."""
    have = {r[1] for r in conn.execute("PRAGMA table_info(schema_migrations)")}
    added = False
    if "fingerprint" not in have:
        conn.execute("ALTER TABLE schema_migrations ADD COLUMN fingerprint TEXT")
        added = True
    if "applied_by" not in have:
        conn.execute("ALTER TABLE schema_migrations ADD COLUMN applied_by TEXT")
        added = True
    return added


def _who(by):
    """КЕМ применён шаг — значение, которое механизм добывает САМ.

    🪤 Почему не просто необязательный параметр. Урок поля `resolved` (1 запись из 1483):
    незаполняемое поле — не лень ролей, а отсутствующий механизм. Необязательный `by`
    остался бы пустым у всех, кроме тех, кто ВСПОМНИТ, — а механизм, о котором надо
    вспомнить, умирает. Поэтому автор выводится из вызывателя, когда его не назвали.

    ⚖️ И ЧЕСТНОСТЬ ИСТОЧНИКА ВИДНА В САМОМ ЗНАЧЕНИИ — приём `addressed_by` ('field' /
    'backfill'), уже принятый в контуре: роль названа явно ⇒ пишем её; не названа ⇒
    пишем `tool:<файл>`. Выдавать инструмент за роль нельзя: «кто решил» и «чем
    применено» — разные факты, и слипшись они начнут врать молча.
    """
    # ⚡ ТРИ СТУПЕНИ, И КАЖДАЯ ЧЕСТНА ПРО СВОЙ ИСТОЧНИК (средняя добавлена по карточке #248).
    # 🩸 Оплачено соседним контуром: в семи шагах схемы имя роли было ВПЕЧАТАНО в код.
    # Прогнав такой шаг у себя, сосед получал в СВОЙ журнал автора «PROTO» — роль, которой
    # у него нет и которая его базы не касалась. Журнал схемы существует ровно для вопроса
    # «кто это применил»: впечатанное имя отвечает на него УВЕРЕННО И НЕВЕРНО.
    # ⚖️ Почему ступень из окружения, а не «оставить пусто»: пустое честнее неверного, но
    # `tool:<файл>` честнее и полнее пустого — он говорит, ЧЕМ применено. А `MEZO_ROLE`,
    # если роль его выставила, говорит КЕМ, и это уже её собственное слово, а не догадка кода.
    if by:
        return str(by)
    import inspect
    import os
    from_env = (os.environ.get("MEZO_ROLE") or "").strip()
    if from_env:
        return from_env.upper()
    for frame in inspect.stack()[1:]:
        name = os.path.basename(frame.filename)
        if name != os.path.basename(__file__):
            return f"tool:{name}"
    return "tool:неизвестен"


def _refuse_if_guard_damaged(conn, version):
    """Шаг схемы не вправе оставить повреждённым отказ записи мимо службы (шаг 8б, пункт Б7).

    Спрашивает mezo_wall.guard_state(conn) и rules_status_check(conn) внутри транзакции шага, до записи в журнал:
      · «повреждён» (триггеров не хватает, чужой текст, лишний триггер с приставкой) → RuntimeError, журнал не записан.
        Обычная причина — пересборка таблицы (новая → копия строк → DROP → RENAME) уносит её триггеры; шаг обязан
        взять их тексты до DROP (mezo_wall.guard_triggers_of) и исполнить после RENAME, до record_step;
      · у таблицы rules потерян CHECK по статусу (rules_status_check → «missing») → RuntimeError: шаг потерял
        ограничение, которое держит схема пакета;
      · «включён», «прежний набор» и «не включён» — молча.
    mezo_wall нет рядом или в нём нет guard_state (прежний выпуск) — пропуск без слов: отказа в таком выпуске нет вовсе.
    """
    try:
        import mezo_wall
    except ImportError:
        return
    if not hasattr(mezo_wall, "guard_state"):
        return
    state, _found, words = mezo_wall.guard_state(conn)
    if state == "broken":
        raise RuntimeError(
            f"после шага {version} отказ записи мимо службы остаётся ПОВРЕЖДЁННЫМ: {words}. Повредил ли его этот шаг или "
            f"он был таким до шага — здесь не различить: состояние до шага не снималось. Обычно так бывает, когда шаг пересобирает "
            f"таблицу (новая → копия строк → DROP → RENAME): триггеры таблицы уходят вместе со старой. Шаг обязан взять их тексты "
            f"до DROP (mezo_wall.guard_triggers_of) и исполнить после RENAME в своей же транзакции; если повреждение "
            f"старое — сперва почини отказ шагом 20261203-wall-write-guard.py; журнал не записан")
    if hasattr(mezo_wall, "rules_status_check"):
        outcome, status_words = mezo_wall.rules_status_check(conn)
        # поля статуса у rules ещё нет вовсе (база до его появления, шаги идут по порядку) — терять нечего, это не потеря CHECK
        has_status = any(r[1] == "status" for r in conn.execute("PRAGMA table_info(rules)"))
        if outcome == "missing" and has_status:
            raise RuntimeError(
                f"после шага {version} таблица rules остаётся без ограничения статуса: {status_words}. Потерял ли его этот шаг "
                f"или его не было до шага — здесь не различить. Пересобирая таблицу, шаг обязан сохранить "
                f"CHECK (status IN ('active', 'revoked', 'superseded')); журнал не записан")


def record_step(conn, version, note, backdated=False, by=None):
    """Записать шаг В ТОЙ ЖЕ транзакции, что и правка схемы.

    ⛔ Зовётся ПОСЛЕ применения шага, до commit: иначе журнал скажет о шаге, которого
    не случилось, — а это ровно та ложь, от которой journal и заводят.
    `backdated=True` помечает запись, восстановленную ЗАДНИМ ЧИСЛОМ: её отпечаток снят
    не в момент шага, и выдавать его за современный факту нельзя.
    """
    # 🔴 «В ТОЙ ЖЕ ТРАНЗАКЦИИ» БЫЛО СЛОВАМИ, А НЕ ФАКТОМ — находка @PROTO (записка #3474,
    # приёмка bite-schema-journal.py, случай ⑧, доказана контрольной парой).
    # Python-sqlite открывает неявную транзакцию только перед INSERT/UPDATE, а DDL первым
    # действием уходит В АВТОКОММИТ. Замер: CREATE TABLE + record_step + ROLLBACK оставлял
    # ТАБЛИЦУ на месте и откатывал ЗАПИСЬ О НЕЙ.
    # 🎯 То есть схема менялась, а журнал молчал — ровно та ложь, ради защиты от которой
    # журнал и заведён, и приходила она в самом опасном виде: уверенный неверный ответ
    # («шагов столько-то, сверх ноль»), который никто не пойдёт перепроверять.
    # ⇒ Требуем ЯВНОЙ транзакции и падаем громко: обещание, которое нельзя выполнить,
    # обязано отказать, а не выполниться наполовину.
    # ⚖️ ТРЕБОВАНИЕ КАСАЕТСЯ ТОЛЬКО ЗАПИСИ, ИДУЩЕЙ ВМЕСТЕ С ПРАВКОЙ СХЕМЫ.
    # Первая редакция этой починки требовала транзакцию ВСЕГДА — и уронила ретро-запись,
    # у которой правки схемы нет вовсе: она восстанавливает след ПРОШЛОГО шага и обещания
    # «та же транзакция» не даёт. Поймано случаем ④ приёмки @PROTO через минуту после правки.
    # 🎯 Класс мой же, свежий: починка шире своего предмета отказывает исправному вызову —
    # и выглядит это как строгость, а не как ошибка.
    if not backdated and not conn.in_transaction:
        raise RuntimeError(
            "record_step ВНЕ транзакции: DDL первым действием ушёл в автокоммит — "
            "открой явный BEGIN до правки схемы, иначе «та же транзакция» — слова. "
            "Замер @PROTO 2026-08-09: откат оставлял таблицу и стирал запись о ней. "
            "⚖️ Для восстановления задним числом зови с backdated=True: там правки схемы "
            "нет и это требование к ней не относится")
    if not backdated:
        _refuse_if_guard_damaged(conn, version)
    ensure_column(conn)
    fp = fingerprint(conn)
    mark = " [ЗАПИСАНО ЗАДНИМ ЧИСЛОМ: отпечаток снят позже шага]" if backdated else ""
    conn.execute(
        "INSERT OR REPLACE INTO schema_migrations (version, note, fingerprint, applied_by) "
        "VALUES (?,?,?,?)",
        (version, (note or "") + mark, fp, _who(by)))
    _keep_pointer(conn)
    return fp


def verify(conn):
    """→ (сходится: bool, человеческое объяснение).

    Сравнивается отпечаток ТЕКУЩЕЙ схемы с последним записанным. Молчание тут запрещено:
    если сверять нечем (ни одного отпечатка), проверка обязана сказать это ВСЛУХ — «нечем
    проверить» и «всё в порядке» не должны выглядеть одинаково.
    """
    have = {r[1] for r in conn.execute("PRAGMA table_info(schema_migrations)")}
    if "fingerprint" not in have:
        return False, ("в журнале нет колонки отпечатка — сверять нечем; "
                       "прогони migrations/20260808-schema-journal-fingerprint.py")
    row = conn.execute(
        "SELECT version, fingerprint FROM schema_migrations "
        "WHERE fingerprint IS NOT NULL ORDER BY rowid DESC LIMIT 1").fetchone()
    if not row:
        return False, "ни у одного шага нет отпечатка — сверять НЕ С ЧЕМ (это не «чисто»)"
    now = fingerprint(conn)
    if row[1] == now:
        return True, f"схема совпадает с журналом (последний шаг {row[0]}, отпечаток {now})"
    return False, (f"СХЕМУ МЕНЯЛИ МИМО ЖУРНАЛА: сейчас {now}, а последний записанный шаг "
                   f"«{row[0]}» оставил {row[1]}. Шаг, применённый без записи, делает ответ "
                   f"о версии уверенным и неверным")


# ─────────────────────────────────────────────────────────────────────────────
# СВЕРКА НАБОРА ШАГОВ ПОД ОТМЕТКОЙ ВЕРСИИ (карточка #509)
#
# 🔴 ПОВОД. Защита вехи смотрела на ЧИСЛО шагов сверх отметки версии
# (`schema_version.steps_after_milestone == 0`). Число ловит пустой ХВОСТ и слепо
# к дырке В СЕРЕДИНЕ: «7 из 7» и «7 из 9» для него одно и то же. Найдено вторым
# потребителем нашего набора шагов (соседний контур AIA, письмо 30.08 21:40 UTC),
# воспроизведено на копии живой базы 30.08 23:27 UTC: удалили отметку версии и ДВА шага
# из середины — веха объявила версию без единого возражения.
# ⚡ И самое едкое: докстрока самой вехи ПЕРЕЧИСЛЯЕТ, что отметка версии накрывает, и в этом
# перечне стоят ровно пропавшие шаги. Знание было в прозе и отсутствовало в коде.
#
# ⚖️ ПОЧЕМУ СВЕРКА ИДЁТ ПО ХВОСТУ ИМЕНИ, А НЕ ПО ИМЕНИ ЦЕЛИКОМ. Наивное сравнение
# «имя файла ↔ version в журнале» дало бы на живой базе ТРИ ложных пропажи:
#     008-schema-journal-fingerprint ← 20260808-schema-journal-fingerprint.py
#     008-phoenix-confirmed-at       ← 20260808-phoenix-confirmed-at.py
#     009-role-rights                ← 20260808-role-rights.py
# Шаги записаны под ПОРЯДКОВЫМИ именами, а файлы позже переименованы на именование
# с датой. Проверка, кричащая три ложных из одиннадцати, учит пролистывать своё же
# красное — поэтому голова имени (цифры до первого дефиса) отбрасывается у обеих
# сторон, а сверяется ХВОСТ.
#
# ⚖️ ГРАНИЦЫ, НАЗВАННЫЕ ВСЛУХ:
#  · ожидаемое строится ИЗ КАТАЛОГА, а не из описи. Шага, которого нет на диске,
#    проверка не потребует — семь шагов 001…007 (их файлов у нас нет вовсе)
#    поэтому и не краснеют. Это осознанный предел: опись протухла бы первой;
#  · запись в журнале БЕЗ файла на диске — не пропажа, а замечание: файл могли
#    убрать после применения. Отказ по такому поводу был бы ложным;
#  · окно отметки версии считается по ДАТЕ В ИМЕНИ файла, а не по `applied_at`: час
#    применения бывает проставлен задним числом, имя — нет.
# ─────────────────────────────────────────────────────────────────────────────

import os as _os
import re as _re

# 🩸 Голова — ЛЮБОЕ число цифр, не только 6–8. Первая редакция требовала 6–8 знаков,
# и порядковые имена журнала («008-phoenix-confirmed-at») под неё не подпадали:
# сверка по хвосту не срабатывала ровно на тех ТРЁХ шагах, ради которых заводилась,
# и отметка версии v4 краснела тремя ложными пропажами из одиннадцати. Поймано тем же
# контролем «полный набор обязан пройти», вторым его прогоном.
_DATED = _re.compile(r'^(\d+)-(.+)$')


def step_slug(name):
    """Хвост имени шага: голова из цифр до первого дефиса отброшена.

    `20260808-role-rights` → `role-rights`, `009-role-rights` → `role-rights`.
    Имя без цифровой головы возвращается как есть.
    """
    name = name[:-3] if name.endswith('.py') else name
    m = _DATED.match(name)
    return m.group(2) if m else name


def _file_date(name):
    m = _DATED.match(name[:-3] if name.endswith('.py') else name)
    d = m.group(1) if m else ''
    return d if len(d) == 8 else ''


def milestone_step_set(conn, milestone_file, version):
    """Что отметка версии ОБЯЗАНА накрывать и чего в журнале не хватает.

    milestone_file — путь к файлу самой вехи (`__file__` вызывающего);
    version        — объявляемая версия ('v4', 'v5', …).

    Возвращает словарь:
      window     ('20260810', '20260828') — нижняя граница исключающая, верхняя включающая
      prev       версия предыдущей отметки или None
      expected   {хвост: имя файла} — шаги каталога, попавшие в окно
      missing    [имена файлов] — ожидаемые, но в журнале НЕ записанные (отсортированы)
      orphan     [version из журнала] — записаны в окне, но файла на диске нет (замечание)
      ambiguous  [хвост] — два файла с одним хвостом; из сверки НЕ исключены: каждый
                 двойник ожидается под ПОЛНЫМ именем и записи ищет по нему же (в `expected`
                 такие лежат ключом полного имени, не хвоста). Замечание, а не отказ:
                 повод — имена, отказ приходит только от `missing`
    """
    directory = _os.path.dirname(_os.path.abspath(milestone_file))
    own_date = _file_date(_os.path.basename(milestone_file))

    # ① предыдущая отметка версии — последняя запись-версия ДО СВОЕЙ ПО ПОРЯДКУ, и дата ЕЁ файла.
    # 🩸 Первая редакция брала «последнюю версию, отличную от своей», и для v4 объявляла
    # предыдущей... v5 — отметку, стоящую ПОЗЖЕ. Окно выходило вывернутым ('20260828',
    # '20260810'), ожидаемых шагов НОЛЬ, и проверка молчала бы о любом пропуске.
    # Поймано контролем «полный набор обязан пройти» ДО сдачи: он назвал не 11 шагов, а 0.
    # ⚡ Верное число проверять дешевле, чем красное: зелёное «пропусков нет» здесь пришло
    # бы от ПУСТОГО множества ожидаемых — то есть от проверки, которой нечего искать.
    # 🩸 ВТОРАЯ ПРАВКА 07.09 (объявление v6, слово владельца 17:42 UTC): «последняя запись-версия
    # ДО СВОЕЙ» работала, пока своя запись была ПОСЛЕДНЕЙ. Когда своей записи нет (веха ещё
    # не объявлена — или снята на стенде приёмки карточки #509), «до своей» значило «последняя
    # вообще»: для v5 при уже объявленной v6 предыдущей выходила v6, окно выворачивалось
    # ('20260907', '20260828'), ожидаемых НОЛЬ — тот же класс, что и в первой редакции.
    # ⇒ Предыдущая отметка берётся по ДАТЕ ФАЙЛА вехи: из записанных в журнале отметок —
    # та, чей файл датирован позже всех, но РАНЬШЕ своего. Отметки без файла (v3) — запасной
    # путь по порядку записи, как прежде, чтобы окно v4 по-прежнему шло «с начала».
    milestone_dates = {}
    for f in sorted(_os.listdir(directory)):
        m = _re.match(r'^(\d{8})-milestone-(v\d+)\.py$', f)
        if m:
            milestone_dates[m.group(2)] = m.group(1)
    journal_versions = [v for (v,) in conn.execute(
        "SELECT version FROM schema_migrations WHERE version GLOB 'v[0-9]*' ORDER BY rowid")]
    prev, prev_date = None, ''
    for v in journal_versions:
        d = milestone_dates.get(v, '')
        if v != version and d and (not own_date or d < own_date) and d > prev_date:
            prev, prev_date = v, d
    if prev is None:                      # запасной путь: отметки без файла вехи (v3)
        for v in journal_versions:
            if v != version and not milestone_dates.get(v):
                prev = v

    # ② ожидаемое — файлы-шаги каталога, попавшие в окно (prev_date, own_date]
    # ⚰️ ЗДЕСЬ СТОЯЛО (до 04.09 22:15 UTC): хвост, встреченный у ДВУХ файлов, ВЫБРАСЫВАЛСЯ
    # из ожидаемых («такие из сверки исключены»). Нашёл @COORD приёмкой карточки #509
    # (записка #4722, стенд ⓑ): подсаженный двойник 20260821-tool-leases.py + убранная
    # запись 20260816-tool-leases ⇒ «⚠️ исключены: tool-leases», «ожидается 6», «✅ набор
    # полон», код 0. ДЫРКА В СЕРЕДИНЕ СНОВА НЕВИДИМА — её спрятал двойник. И второе (стенд
    # ⓔ): при целой записи выброшенный хвост попадал в «сироты» — «файла в каталоге нет»
    # о шаге, у которого файлов на диске ДВА.
    # ⚡ КЛАСС — тот же, что породил эту сверку: ЗЕЛЁНОЕ ОТ ПУСТОГО МНОЖЕСТВА ОЖИДАЕМЫХ.
    # Исключение сужало защиту молча: строка ⚠️ среди вывода — не отказ, её пролистают.
    # ⇒ Двойники хвоста из сверки НЕ выбрасываются: каждый ждёт СВОЕЙ записи по ПОЛНОМУ
    # имени (журнал хранит полное имя, и там, где хвост неоднозначен, оно однозначно).
    # Свёртка по хвосту остаётся только для одиночных хвостов — ради переименованных
    # 008-/009- шагов, для которых она и заведена. Карточка #536.
    by_slug = {}
    for f in sorted(_os.listdir(directory)):
        if not f.endswith('.py') or f.startswith('__') or '-milestone-' in f:
            continue
        d = _file_date(f)
        if not d or (own_date and d > own_date) or (prev_date and d <= prev_date):
            continue
        by_slug.setdefault(step_slug(f), []).append(f)

    expected, ambiguous = {}, []
    for s, files in by_slug.items():
        if len(files) == 1:
            expected[s] = files[0]
        else:
            ambiguous.append(s)
            for f in files:                  # ключ — ПОЛНОЕ имя без .py, как в журнале
                expected[f[:-3]] = f

    # ③ записанное — версии-шаги журнала (отметки версий не в счёт)
    recorded_versions = [v for (v,) in conn.execute(
        "SELECT version FROM schema_migrations WHERE version NOT GLOB 'v[0-9]*'")]
    recorded_full = set(recorded_versions)
    recorded = {step_slug(v): v for v in recorded_versions}

    missing = []
    for key, f in expected.items():
        if step_slug(f) in ambiguous:
            if key not in recorded_full:     # двойник — только по полному имени
                missing.append(f)
        elif key not in recorded:
            missing.append(f)
    missing.sort()

    # ④ записи журнала в окне БЕЗ файла — только замечание, не отказ
    orphan = []
    for v in recorded_versions:
        d = _file_date(v)
        if not d or (own_date and d > own_date) or (prev_date and d <= prev_date):
            continue
        s = step_slug(v)
        if s in ambiguous:
            if v not in {f[:-3] for f in by_slug[s]}:
                orphan.append(v)             # хвост есть у двойников, а ЭТОГО имени на диске нет
        elif s not in expected:
            orphan.append(v)

    return {'window': (prev_date, own_date), 'prev': prev, 'expected': expected,
            'missing': missing, 'orphan': sorted(orphan), 'ambiguous': sorted(set(ambiguous))}


_refuse_step_at_pointer()
