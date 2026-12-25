# -*- coding: utf-8 -*-
"""lease.py — ОБЪЯВЛЕНИЕ О ПРАВКЕ ИНСТРУМЕНТА (правило tool-edit-announce) (карточка #204).

Вопрос владельца 2026-08-16 09:59 UTC: пока роль правит инструмент, другие могут его звать
и не знать, что он в отладке; нужно уметь временно закрывать — и уметь СПРОСИТЬ, освободилось ли.

ЧТО ЭТОТ МОДУЛЬ ЗАКРЫВАЕТ И ЧЕГО НЕ ЗАКРЫВАЕТ — сказано до кода, чтобы не пришлось выяснять:
  ✅ закрывает окно «СМЫСЛ ИЗМЕНИЛСЯ, А ЗОВУЩИЙ НЕ ЗНАЕТ» — широкое и дорогое. Оплачено
     16.08 мной же: я менял смысл поля в живом инструменте, роли в это время могли его звать.
  ⛔ НЕ закрывает окно «файл записан наполовину» — оно узкое (миллисекунды) и закрывается
     не объявлением, а атомарной установкой: `atomic-install.py` пишет рядом и ПЕРЕИМЕНОВЫВАЕТ.
  ⛔ НЕ блокирует файл средствами системы: наши инструменты — короткоживущие программы,
     они не держат файл открытым, и замок ОС им нечего защищать.

БАЗУ ЧИТАЕТ СЛУЖБА (mezo_read.py): проверка перед работой, показ и запись ожидания. Сам этот файл открывает базу в
одном месте — запись объявления (take, release).
  ⛔ СЛУЖБЫ НЕТ — ОБЪЯВЛЕНИЕ НИКОГО НЕ ОСТАНАВЛИВАЕТ, но проверка говорит об этом строкой в stderr «объявления о правке
     не проверены: служба контура не ответила»: иначе чистка слов или шаг схемы пошли бы поверх чужой правки, не зная
     о ней. Команде, которой служба нужна, она откажет сама (код 69); обслуживающая работает дальше. Прежде объявление
     действовало и без службы: проверка открывала файл базы сама.

ТРИ СВОЙСТВА, БЕЗ КОТОРЫХ АРЕНДА ВРЕДНЕЕ ОТСУТСТВИЯ:
  ① ГАСНЕТ САМО. Забытое объявление не имеет права держать контур: вечный запрет учит
     обходить запреты, и первым обойдёт тот, кому нужнее всего.
  ② ЧИТАЮЩЕМУ — ПРЕДУПРЕЖДЕНИЕ, НЕ ЗАПРЕТ. Отняв у роли чтение ленты и памяти, мы отнимаем
     ровно тот способ, которым она узнаёт о работах. Запрет — только пишущим.
  ③ ОТКАЗ НЕСЁТ ИМЯ, ПРИЧИНУ И ГОТОВЫЙ ВОПРОС. «Занято» без этого — тупик: ждать нечего,
     спросить некого. Поэтому в отказе печатается и команда, которой спрашивают статус.

Пишущим считается инструмент, чьё имя НЕ похоже на читающее (guard-/check-/read-/bite-/
измерители). Эвристика названа вслух: она может ошибиться в сторону лишней строгости
(читающий инструмент получит отказ вместо предупреждения) — и НЕ может ошибиться
в сторону тишины, а это верная сторона для механизма безопасности.

КОГДА `take` ОТКАЗЫВАЕТ (карточка 836). Если на любое из названных имён уже есть живое объявление
ДРУГОЙ роли, новое не выдаётся: код 3, в отказе номер, роль, срок, причина и общие имена, а ожидание
записывается за ролью, которая просила. Сознательное второе объявление рядом — доводом
`--alongside ПРИЧИНА`: оно выдаётся, а в журнале остаётся отдельная запись с причиной. Имена режутся
по пробелам и запятым; слова без латинской буквы или цифры («ПОДСАДКА», «+») — пометки, их не сравнивают.
"""
from __future__ import annotations

import os
import re
import sqlite3
import sys
from pathlib import Path

# Имя читающего инструмента. Тот же словарь, что у проверки печатных форм, — намеренно:
# два разных списка «кто читает» разъедутся, и разъедутся молча.
READING = re.compile(
    r"^(guard-|check-|measure-|read-|bite-|stats\.|feed\.|unsaved\.|dashboard\.|export-|"
    r"refs_check|db-q|periscope|restore-verify|[a-z_]+_layer\.)", re.I)

# Роль, от чьего имени идёт вызов: своё объявление НЕ мешает работать (иначе правящая роль
# не смогла бы отлаживать то, о чём объявила, — механизм стал бы бессмысленным).
ROLE_ENV = "MEZO_ROLE"
# Аварийный обход, названный вслух: это механизм координации, а не защита от врага.
# Если механизм сам сломается, у роли обязан быть ход. Обход ГРОМКИЙ: печатает предупреждение.
BYPASS_ENV = "MEZO_LEASE_BYPASS"
# Приёмка САМОГО механизма обязана уметь испытать его на копии базы — иначе доказывать
# поведение было бы не на чем. Названо отдельной переменной, чтобы это была видимая
# договорённость приёмки, а не тихое исключение внутри условия.
TEST_ENV = "MEZO_LEASE_TEST"


def _names(tools: str) -> list[str]:
    """Имена из строки объявления: режем по пробельным символам и запятым, пустые отбрасываем."""
    return [w for w in re.split(r"[\s,]+", tools or "") if w]


def _is_name(word: str) -> bool:
    """Имя файла или инструмента — слово с латинской буквой или цифрой. Остальное — пометка."""
    return re.search(r"[A-Za-z0-9]", word) is not None


def _live(con, tool: str):
    """Живые объявления о правке, накрывающие этот инструмент. Просроченные не возвращаются."""
    try:
        rows = con.execute(
            "SELECT id, role, tools, reason, taken_at, until_utc FROM tool_leases "
            "WHERE released_at IS NULL AND until_utc > datetime('now') ORDER BY id"
        ).fetchall()
    except sqlite3.Error:
        return []          # таблицы нет (контур старше шага) — это не отказ, это «объявлений нет»
    return [r for r in rows if tool in _names(r[2])]


def _who_is_calling() -> str | None:
    """Имя роли, которой сейчас отказали. Возвращает None, если узнать нечем.

    ⚖️ ПОЧЕМУ ДВА ИСТОЧНИКА, А НЕ ОДИН. MEZO_ROLE ставит только та роль, которая правит
    СВОЁ объявление, — упирающийся в ЧУЖОЕ его почти никогда не ставит (замер 30.08:
    оба живых случая, @STUD и @CHROME, звали инструмент без него). Зато имя роли стои́т
    в её же командной строке: у карточек это --actor, у объявлений и ленты --role.
    Отказ происходит ВНУТРИ процесса зовущего ⇒ sys.argv — это его собственный вызов,
    а не догадка о нём.
    ⛔ И честная граница: узнаётся не всегда. Вызов без имени роли в доводах остаётся
    безымянным, и таких мы считаем ОТДЕЛЬНО — выдуманное имя было бы хуже пустого.
    """
    env = (os.environ.get(ROLE_ENV) or "").strip().upper()
    if env:
        return env
    for flag in ("--actor", "--role"):
        if flag in sys.argv:
            i = sys.argv.index(flag) + 1
            if i < len(sys.argv):
                caller_name = sys.argv[i].strip().upper()
                if caller_name and not caller_name.startswith("-"):
                    return caller_name
        # Стандартная форма argparse «--actor=STUD» — один аргумент. Прежде её не узнавали, и отказ
        # записывался безымянным (находка тестов PR #44, tests/test_roles_and_leases.py).
        for arg in sys.argv[1:]:
            if arg.startswith(flag + "="):
                caller_name = arg[len(flag) + 1:].strip().upper()
                if caller_name and not caller_name.startswith("-"):
                    return caller_name
    return None


def _remember_wait(db, lease_id: int, tool: str, role_name: str | None = None) -> str:
    """Отказ САМ записывает ожидание: роль уже позвала инструмент, и это её заявка.

    ⚖️ Почему это лежит здесь, а не в отдельной команде «встань в очередь»: механизм,
    о котором надо ВСПОМНИТЬ, умирает — четыре таких в контуре имеют НОЛЬ вызовов
    на тысячах записей. Здесь роль не делает НИЧЕГО лишнего.
    ⛔ Не падает при любой беде: таблицы нет (копия старше шага), база занята, прав нет, службы нет.
    Отказ в работе инструмента важнее, чем след о нём, и заслонять его нельзя.
    Пишет служба, она же решает, не лежит ли строка уже: первый отказ ценнее последующих,
    он несёт ЧАС, с которого роль ждёт.
    Возвращает пустую строку, когда ожидание записано (или уже лежит), иначе — причину:
    по ней отказ говорит «не записано», а не обещает роли то, чего не случилось.
    """
    # Роль названа явно (отказ при взятии знает её из --role) — берём её; иначе прежний путь.
    role_name = role_name or _who_is_calling()
    try:
        import mezo_read
        con = mezo_read.connect(db, __file__, timeout=2, quiet=True)
        try:
            con.mark("lease-wait", lease=lease_id, role=role_name, tool=tool)
        finally:
            con.close()
        return ""
    except (ImportError, sqlite3.Error) as e:
        return str(e)
    except mezo_read.NoService as e:
        return f"служба не ответила: {e}"


def _note_foreign_refusal(db, script_file, tool: str, lease_id, role) -> None:
    """Событие «пишущему инструменту отказано чужим объявлением» (класс tool:lease:foreign-announcement) — МОЛЧА,
    через scripts/mezo_improve.py: ни печати, ни исключения, код выхода прежний (3). Программа события — зовущий
    инструмент (отказ идёт в его процессе), класс — свой, общий на все инструменты. Событие пишется, только когда
    программа работает с живой базой контура; работая с копией, не пишет никуда."""
    try:
        import mezo_improve
        mezo_improve.record_refusal(script_file, db, "foreign-announcement",
                                    f"инструмент {tool} закрыт объявлением #{lease_id} роли {role}", 3,
                                    program="lease")
    except Exception:  # noqa: BLE001 — запись события не вправе заслонить отказ
        pass


_unchecked_said = False


def _say_unchecked() -> None:
    """Службы нет — объявлений не видно. Строка одна на программу, сколько бы раз та ни спросила путь к базе."""
    global _unchecked_said
    if not _unchecked_said:
        print("объявления о правке не проверены: служба контура не ответила", file=sys.stderr)
    _unchecked_said = True


def check(db, script_file, quiet: bool = False, readonly: bool | None = None) -> None:
    """Проверка перед работой. Зовётся из ЕДИНОЙ точки (mezo_paths.resolve_db).

    Пишущему инструменту — отказ (код 3), читающему — предупреждение в stderr.
    Своё объявление и просроченное не мешают никому.

    readonly — характер ТЕКУЩЕГО ВЫЗОВА, названный самим инструментом (карточка #391):
    True — вызов читающий (предупреждение), False — пишущий (отказ), None — инструмент
    не назвал, судим по ИМЕНИ файла прежней эвристикой. Нужен инструментам со смешанными
    подкомандами: backlog.py целиком считался пишущим, и приёмщик под чужим объявлением
    не мог прочитать ТЕЛО карточки — судил бы по пересказу критерия из записок
    (замер @CHROME, записка #4143 §④). Список читающих подкоманд живёт В САМОМ
    инструменте — здесь только выбор ветки по уже названному признаку.
    """
    tool = Path(script_file).name
    # 🪤 САМ ИНСТРУМЕНТ ОБЪЯВЛЕНИЙ НИКОГДА НЕ ЗАКРЫВАЕТСЯ ОБЪЯВЛЕНИЕМ. Найдено живым
    # применением 17.08: я объявил правку lease.py — и снять это объявление стало нечем,
    # команда снятия отказывала сама себе. Механизм, запирающий свой единственный выход,
    # превращает временное объявление в необратимое до истечения срока.
    if tool == "lease.py":
        return
    # 🪤 ОБЪЯВЛЕНИЕ ДЕЙСТВУЕТ В ЖИВОМ КОНТУРЕ, А НЕ В ПЕСОЧНИЦЕ. Найдено живым применением
    # 17.08: пока я держал объявление на 13 инструментах, ШЕСТЬ приёмок контура покраснели —
    # они копируют живую базу во временное место, и объявление ехало в копию вместе с ней.
    # Механизм, наказывающий за собственное правильное применение, будет обойден первым же,
    # кому он помешает. ⇒ судим по базе: не живая — молчим.
    if not os.environ.get(TEST_ENV):
        try:
            import mezo_paths
            if Path(db).resolve() != mezo_paths.live_db().resolve():
                return
        except Exception:  # noqa: BLE001 — не смогли назвать живую базу: ведём себя как раньше
            pass
    try:
        import mezo_read                         # здесь, а не наверху: модуль грузят и там, где клиента службы рядом нет
        con = mezo_read.connect(db, script_file, timeout=3, quiet=True)
        try:
            live = _live(con, tool)
        finally:
            con.close()                          # соединение закрыто, служба ждёт следующего чтения этой же программы
    except ImportError:
        return _say_unchecked()                  # клиента службы рядом нет — исход тот же, что без службы
    except sqlite3.Error:
        return                                   # базы нет — об этом скажет сам инструмент
    except mezo_read.NoService:
        return _say_unchecked()                  # см. шапку: объявление никого не останавливает, но не молча
    if not live:
        return

    caller = (os.environ.get(ROLE_ENV) or "").upper()
    mine = [r for r in live if (r[1] or "").upper() == caller and caller]
    if mine:
        return                                   # правящая роль работает со своим — норма

    _id, role, tools, reason, taken_at, until = live[0]
    scripts = Path(script_file).resolve().parent
    ask = f"python {(scripts / 'lease.py').as_posix()} status"
    # Срок — ВЕРХНЯЯ ГРАНИЦА, не прогноз: замер @OPSSRE 29.08 (записка #4183) — четыре
    # объявления из четырёх сняты досрочно (на 2–44 мин), и по напечатанному сроку зря
    # прождали четверо. Обещание, прочитанное как состояние, протухает молча.
    head = (f"🔒 {tool} В РАБОТЕ у роли {role} (объявление #{_id}) до {until} UTC\n"
            f"   ⏱ срок — верхняя граница: объявления обычно снимают РАНЬШЕ. Не жди срока —\n"
            f"     спроси состояние (команда ниже)\n"
            f"   причина ..... {reason}\n"
            f"   взято ....... {taken_at} UTC\n"
            f"   закрыто ..... {tools}\n"
            f"   спросить, освободилось ли: {ask}\n"
            f"   если объявление ТВОЁ — назовись, иначе механизм тебя не узнаёт: "
            f"MEZO_ROLE={role} <твоя команда>")

    if os.environ.get(BYPASS_ENV):
        print(head + "\n   ⚠️ ОБХОД ВКЛЮЧЁН переменной " + BYPASS_ENV
              + " — работаю, но правящая роль об этом не знает.", file=sys.stderr)
        return

    # Признак, названный инструментом, главнее эвристики по имени: инструмент знает,
    # ЧТО делает текущая подкоманда, эвристика — только как файл называется.
    reading = readonly if readonly is not None else bool(READING.match(tool))
    if reading:
        if not quiet:
            kind = ("Подкоманда ЧИТАЮЩАЯ (названа самим инструментом)" if readonly
                    else "Инструмент ЧИТАЮЩИЙ")
            print(head + f"\n   ⚖️ {kind} — работаю дальше: читаешь во время чужой "
                         "правки, поведение может меняться прямо сейчас.", file=sys.stderr)
        return

    # Ожидание записывается ДО печати отказа: если запись почему-то не удастся, роль
    # всё равно получит свой отказ — он важнее следа о нём.
    wait_failed_why = _remember_wait(db, _id, tool)
    if wait_failed_why:
        # Запись не удалась — говорим это прямо: строка «записано» была бы обещанием без дела.
        wait_line = (f"   ⚠️ Ожидание НЕ записано ({wait_failed_why}): роль {role} о тебе не узнает — "
                     "скажи ей строкой в ленте.")
    else:
        wait_line = ("   🫱 Ждать НЕ надо: твоё ожидание записано. Роль, снимающая объявление, "
                     "увидит твоё имя и час,\n"
                     "     а освободившееся появится в твоей стартовой сводке (role-brief) "
                     "само (карточка #488).")
    print(head + "\n   ⛔ Инструмент ПИШУЩИЙ — отказ: правка во время чужой отладки "
                 "смешала бы две работы.\n"
                 "   Дождись снятия (объявление гаснет само) или договорись с правящей ролью "
                 "запиской.\n" + wait_line, file=sys.stderr)
    _note_foreign_refusal(db, script_file, tool, _id, role)
    sys.exit(3)


# ── командная часть: взять · снять · посмотреть ──────────────────────────────
def _cli() -> int:
    import argparse
    from mezo_paths import resolve_db

    ap = argparse.ArgumentParser(description="объявление о правке инструмента (#204)")
    ap.add_argument("cmd", choices=["take", "release", "status"])
    ap.add_argument("--db", default=None)
    ap.add_argument("--role", help="кто берёт (для take/release)")
    ap.add_argument("--tools", help="имена файлов через пробел: связанные — одним объявлением")
    ap.add_argument("--reason", help="зачем: без причины ждать нечего")
    ap.add_argument("--minutes", type=int, default=60,
                    help="на сколько минут (по умолчанию 60; объявление гаснет САМО)")
    ap.add_argument("--id", type=int, help="какое объявление снять")
    ap.add_argument("--note", help="что изменилось — читает тот, кто ждал")
    ap.add_argument("--alongside", metavar="ПРИЧИНА",
                    help="take: сознательно выдать второе объявление рядом с чужим живым; "
                         "причина обязательна")
    # ═══ Карточка #409: один довод — два имени. Здесь роль зовётся --role,
    # у карточек (backlog.py) исполнитель — --actor; рука копирует форму из
    # соседнего инструмента и теряет вызов. Отказ С ПОДСКАЗКОЙ вместо голого
    # «unrecognized arguments».
    if "--actor" in sys.argv:
        print("⛔ здесь роль зовётся --role, не --actor.", file=sys.stderr)
        print("   --actor живёт у backlog.py (карточки: claim/status/comment/…).",
              file=sys.stderr)
        print("   Повтори вызов, заменив --actor на --role (карточка #409).",
              file=sys.stderr)
        return 2
    a = ap.parse_args()

    db = resolve_db(a.db, __file__)

    if a.cmd == "status":
        import mezo_read
        con = mezo_read.connect(db, __file__)
        rows = con.execute(
            "SELECT id, role, tools, reason, taken_at, until_utc, released_at, note "
            "FROM tool_leases ORDER BY id DESC LIMIT 20").fetchall()
        live = [r for r in rows if r[6] is None]
        now = con.execute("SELECT datetime('now')").fetchone()[0]
        active = [r for r in live if r[5] > now]
        print(f"🔑 ОБЪЯВЛЕНИЯ О ПРАВКЕ на {now} UTC: живых {len(active)} "
              f"(показаны последние {len(rows)} записей всего)")
        if not active:
            print("   живых объявлений НЕТ — инструменты свободны. "
                  "(Просроченные не показаны живыми: объявление гаснет само.)")
        for r in rows:
            state = ("🔓 снята " + r[6] if r[6] else
                     ("🔒 ЖИВА" if r[5] > now else "⌛ истекла сама"))
            print(f"  #{r[0]} {state} · {r[1]} · до {r[5]} UTC · {r[2]}")
            print(f"      причина: {r[3]}" + (f" · итог: {r[7]}" if r[7] else ""))
        con.close()
        return 0

    if not a.role:
        sys.exit("ERR: нужен --role")
    con = sqlite3.connect(db, timeout=5)

    if a.cmd == "take":
        if not a.tools or not a.reason:
            sys.exit("ERR: нужны --tools и --reason. Объявление без причины неоспоримо: "
                     "ждущий не может понять, чего ждёт.")
        if a.minutes <= 0 or a.minutes > 480:
            sys.exit("ERR: срок 1–480 минут. Объявление на сутки — это уже запрет; "
                     "запрет обходят.")
        if a.alongside is not None and not a.alongside.strip():
            sys.exit("ERR: у --alongside нужна причина: почему второе объявление рядом с чужим. "
                     "Пустая причина ничего не объясняет тому, кто держит первое. "
                     "Ничего не записано.")
        # Проверка и вставка — одной транзакцией: пока мы смотрим чужие объявления, второй
        # такой же вызов не может вставить своё между нашим чтением и записью.
        con.isolation_level = None
        try:
            con.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as e:
            sys.exit(f"ERR: база занята, объявление не взято ({e}). Повтори вызов.")
        my_names = {w for w in _names(a.tools) if _is_name(w)}
        mine_role = a.role.strip().upper()
        clashes = []                      # (строка чужого объявления, общие имена)
        for r in con.execute(
                "SELECT id, role, tools, reason, taken_at, until_utc FROM tool_leases "
                "WHERE released_at IS NULL AND until_utc > datetime('now') "
                "ORDER BY id"
        ).fetchall():
            if (r[1] or "").strip().upper() == mine_role:
                continue
            shared = sorted(my_names & {w for w in _names(r[2]) if _is_name(w)})
            if shared:
                clashes.append((r, shared))
        if clashes and a.alongside is None:
            con.execute("ROLLBACK")
            con.close()
            # Ожидание пишется ПОСЛЕ отката: иначе второе соединение упрётся в нашу же блокировку.
            not_written = []              # (роль державшего, причина): ожидание записать не удалось
            for r, shared in clashes:
                for name in shared:
                    wait_failed = _remember_wait(db, r[0], name, mine_role)
                    if wait_failed:
                        not_written.append((r[1], wait_failed))
            if not_written:
                # Запись не удалась — говорим это прямо, а не обещаем роли то, чего не случилось.
                holders = ", ".join(sorted({h for h, _ in not_written}))
                wait_line = (f"   ⚠️ Ожидание НЕ записано ({not_written[0][1]}): роль {holders} о тебе "
                             "не узнает — скажи ей строкой в ленте.\n")
            else:
                wait_line = ("   🫱 Твоё ожидание записано: роль, снимающая объявление, "
                             "увидит твоё имя.\n")
            ask = f"python {Path(__file__).resolve().as_posix()} status"
            for r, shared in clashes:
                print(f"🔒 ОТКАЗ: на {', '.join(shared)} уже есть живое объявление #{r[0]} "
                      f"роли {r[1]} — до {r[5]} UTC\n"
                      f"   причина ..... {r[3]}\n"
                      f"   взято ....... {r[4]} UTC\n"
                      f"   закрыто ..... {r[2]}\n"
                      f"   общие имена . {', '.join(shared)}", file=sys.stderr)
            print("   ⏱ срок — верхняя граница: объявления обычно снимают РАНЬШЕ. Не жди срока — "
                  "спроси состояние:\n"
                  f"     {ask}\n" + wait_line +
                  "   Если второе объявление нужно сознательно — повтори с "
                  "--alongside \"почему рядом\"", file=sys.stderr)
            return 3
        try:
            cur = con.execute(
                "INSERT INTO tool_leases (role, tools, reason, until_utc) "
                "VALUES (?, ?, ?, datetime('now', ?))",
                (a.role.upper(), a.tools.strip(), a.reason.strip(), f"+{a.minutes} minutes"))
            con.execute("INSERT INTO audit_log (actor_role, action, target, diff_md) "
                        "VALUES (?, 'lease_take', ?, ?)",
                        (a.role.upper(), a.tools.strip(),
                         f"{a.minutes} мин · {a.reason.strip()}"))
            if clashes and a.alongside is not None:
                who = "; ".join(f"#{r[0]} {r[1]} (общее: {', '.join(shared)})"
                                for r, shared in clashes)
                con.execute("INSERT INTO audit_log (actor_role, action, target, diff_md) "
                            "VALUES (?, 'lease_take_alongside', ?, ?)",
                            (a.role.upper(), str(cur.lastrowid),
                             f"рядом с чужими: {who} · причина: {a.alongside.strip()}"))
            con.execute("COMMIT")
        except BaseException:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise
        row = con.execute("SELECT until_utc FROM tool_leases WHERE id=?",
                          (cur.lastrowid,)).fetchone()
        print(f"🔒 ОБЪЯВЛЕНО #{cur.lastrowid} взята ролью {a.role.upper()} до {row[0]} UTC")
        print(f"   закрыто: {a.tools.strip()}")
        print(f"   ⚖️ Читающим — предупреждение, пишущим — отказ. Гаснет САМО: "
              f"забыть снять не страшно.")
        print(f"   снять: python {Path(__file__).resolve().as_posix()} release "
              f"--role {a.role.upper()} --id {cur.lastrowid} --note \"что изменилось\"")
        for r, shared in clashes:
            print(f"   ⚠️ ОБЪЯВЛЕНО РЯДОМ с чужим живым объявлением #{r[0]} роли {r[1]} "
                  f"(общее: {', '.join(shared)}) — скажи этой роли строкой в ленте")
        if a.alongside is not None and not clashes:
            print("   флаг --alongside не понадобился: чужих живых объявлений на эти имена нет")
        marks = [w for w in _names(a.tools) if not _is_name(w)]
        if my_names:
            print(f"   имена, по которым судится занятость: {' '.join(sorted(my_names))}")
        else:
            print("   ⚠️ в --tools нет ни одного имени (слова с латинской буквой или цифрой): "
                  "такое объявление никого не останавливает и ни с кем не сталкивается")
        if marks:
            print(f"   слова-пометки (не сравниваются): {' '.join(marks)}")
        con.close()
        return 0

    # release
    if not a.id:
        sys.exit("ERR: нужен --id (посмотри: lease.py status)")
    row = con.execute("SELECT role, released_at FROM tool_leases WHERE id=?", (a.id,)).fetchone()
    if not row:
        sys.exit(f"ERR: объявления #{a.id} нет")
    if row[1]:
        sys.exit(f"ERR: объявление #{a.id} уже снята {row[1]}")
    if row[0].upper() != a.role.upper():
        sys.exit(f"⛔ ОТКАЗ: объявление #{a.id} взята ролью {row[0]}, а снять просит {a.role.upper()}.\n"
                 f"   Чужое объявление не снимают молча: договорись запиской. "
                 f"Оно в любом случае истечёт само.")
    con.execute("UPDATE tool_leases SET released_at = datetime('now'), note = ? WHERE id = ?",
                (a.note, a.id))
    con.execute("INSERT INTO audit_log (actor_role, action, target, diff_md) "
                "VALUES (?, 'lease_release', ?, ?)",
                (a.role.upper(), str(a.id), a.note or "без пометки"))
    con.commit()
    # ═══ Карточка #488: СНЯТИЕ НАЗЫВАЕТ ЖДУЩИХ. Взятие расходится само — кто упёрся,
    # тот увидел; снятие не расходится никак. Показываем ЗДЕСЬ, потому что рука снимающего
    # уже на инструменте: ему остаётся одна строка в ленте, и он единственный, кто знает,
    # что именно изменилось.
    # ⛔ ЭТО НЕ ЗАПРЕТ: снятие БЕЗ оповещения проходит, код успешный.
    waiters = _waiters(con, a.id)
    con.close()
    print(f"🔓 СНЯТО ОБЪЯВЛЕНИЕ #{a.id}. Инструменты свободны."
          + (f"\n   итог: {a.note}" if a.note else ""))
    if waiters:
        named_waiters = [w for w in waiters if w[0]]
        unnamed_count = len(waiters) - len(named_waiters)
        # Пустого раздела при отсутствии ждущих НЕТ намеренно: признак, горящий всегда,
        # не значит ничего.
        print(f"\n🫱 ТЕБЯ ЖДАЛИ: {len(waiters)}"
              + (f" · безымянных вызовов: {unnamed_count}" if unnamed_count else ""))
        for role_name, tool_name, since, hours_waiting in named_waiters:
            stale_note = " · ⌛ ожиданию больше суток, роль могла обойтись без тебя" \
                       if hours_waiting is not None and hours_waiting >= 24 else ""
            print(f"   {role_name} — {tool_name}, ждёт с {since} UTC{stale_note}")
        if unnamed_count:
            print(f"   ⚖️ безымянные вызовы ({unnamed_count}) — это отказы, в доводах которых "
                  f"имени роли не было;\n"
                  f"      выдуманное имя было бы хуже пустого, поэтому они только сосчитаны")
        print("   👉 СКАЖИ ИМ СТРОКОЙ В ЛЕНТЕ: снятие само до них не доходит. "
              "Своё они увидят в стартовой сводке,\n"
              "     но живое слово быстрее — 30.08 двое ждали срока час после снятия")
    return 0


def _waiters(con, lease_id: int):
    """Кто упёрся в этот инструмент, пока объявление было живым.

    Возвращает (роль, инструмент, час отказа, часов назад). Роль бывает None —
    см. _who_is_calling. Молчит, если таблицы нет: копия базы может быть старше шага,
    и снятие объявления не имеет права от этого падать.
    """
    try:
        return con.execute(
            "SELECT role, tool, refused_at, "
            "       CAST((julianday('now') - julianday(refused_at)) * 24 AS INTEGER) "
            "FROM tool_lease_waits WHERE lease_id = ? ORDER BY refused_at",
            (lease_id,)).fetchall()
    except sqlite3.Error:
        return []


if __name__ == "__main__":
    sys.exit(_cli())
