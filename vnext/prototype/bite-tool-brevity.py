# -*- coding: utf-8 -*-
r"""bite-tool-brevity.py — приёмка карточки #586: «подсказка печатается роли один раз,
дальше — строка-ссылка» (общий помощник `mezo_hints.py`, таблица `hint_seen`).

═══ ЧТО ПРОВЕРЯЕТ ═══
Инструменты координации печатали общие пояснения (хвост про неразрешимые ссылки,
разбор замысла новой карточки, порядок снятия объявления о взятии в работу, канон
сохранённой памяти) ЦЕЛИКОМ при КАЖДОМ вызове — той же роли, тем же текстом. Теперь
первый показ паре (роль, ключ подсказки) — целиком; тот же текст той же роли, срок
ещё не истёк, — ОДНА строка-ссылка; смена текста, истёкший срок, отсутствие роли или
`--full` — снова целиком. Эта приёмка гоняет РЕАЛЬНЫЕ места применения (backlog.py,
check-dangling-refs.py, write-message.py, read-messages.py как встречный) на КОПИИ
живой базы координации — живая база не открывается на запись НИ РАЗУ.

═══ СЛУЧАИ (22: ⓪ предпосылка + ①…⑯, ⑱ + поломка ⑱-бис, ⑲, ⑳, ㉑) ═══
  ⓪ предпосылка: таблица hint_seen в копии базы ЕСТЬ — иначе ②③ не проверяют ничего
     (помощник без таблицы печатает ВСЕГДА целиком — сказано вслух, не скрыто)
  ① backlog.py add — первый показ роли паре (роль, ключ) → ПОЛНЫЙ текст блока
     «разбор замысла»
  ② тот же текст той же роли → ОДНА строка-ссылка, полного блока нет
  ③ --full → полный текст ЗАНОВО, независимо от истории показов
  ④ check-dangling-refs.py БЕЗ --role (дважды) → полный текст оба раза, hint_seen
     копии не тронута
  ⑤ ВСТРЕЧНЫЙ (вне механизма подсказок): read-messages.py — разрезанный токен
     подтверждения ленты (первая половина в ПЕРВОЙ строке, вторая — в ПОСЛЕДНЕЙ)
     остался цел; read-messages.py mezo_hints не зовёт, это контроль изоляции
  ⑥ write-message.py: позиция строки «OK #NNNN» от КОНЦА вывода ОДИНАКОВА и при
     полной лекции о неразрешимых ссылках, и при строке-ссылке — сокращение
     хвоста не сдвигает то, что печатается ПОСЛЕ него
  ⑦ backlog.py claim — «🔧 ВЗЯТО В РАБОТУ» присутствует дословно и при первом
     (полном) показе хвоста, и при втором (строке-ссылке)
  ⑧ mezo_hints.подсказка() напрямую: текст сменился при живом сроке → печатается
     ПОЛНОСТЬЮ
  ⑨ срок (TTL) истёк (shown_at подменён на позавчера) → печатается ПОЛНОСТЬЮ
  ⑩ mezo_hints.забыть(conn, role, key) → следующий показ снова ПОЛНЫЙ
  ⑪ НАРОЧНАЯ ПОЛОМКА: в КОПИИ каталога инструментов (не в живом!) из backlog.py
     вырезана строка «🔧 ВЗЯТО В РАБОТУ» — случай ⑦ на этой копии ОБЯЗАН
     покраснеть (приёмка умеет падать); на настоящем инструменте той же командой —
     снова зелёный
  ⑫ ДВЕ РОЛИ с ОДНИМ ключом подсказки — обе видят ПОЛНЫЙ текст при СВОЁМ первом
     показе (чужая история роли не касается)
  ⑬ соединение mode=ro БЕЗ db_path → первый показ полный, второй — строка-ссылка: путь базы
     называет само соединение, отметку пишет служба (карточка #806). Прежде помощник писал
     соединением вызывающего, и без db_path оба показа были полными, а таблица — не тронута
  ⑭ mode=ro С db_path → то же: первый показ полный, второй — строка-ссылка
  ⑮ conn=None, db_path задан → то же поведение, что ⑭ (своё соединение обслуживает
     и чтение, и запись само, без conn вызывающего вовсе)
  ⑯ mode=ro + db_path на несуществующий/непригодный путь → ПОЛНЫЙ текст оба раза,
     БЕЗ падения (запасной путь тоже не удался — откат остаётся в сторону полноты)

  ═══ карточка #593, находка COORD (записка #4930): «читатель ≠ хозяин предмета» ═══
  ⑱ backlog.py add — показ засчитывается РУКЕ (--actor), а не владельцу карточки
     (--role): --actor COORD дважды (полный, потом ссылка), затем --actor PROTO —
     снова полный (свой первый показ, чужая история не мешает)
  ⑱-бис НАРОЧНАЯ ПОЛОМКА: в копии backlog.py возвращена старая строка
     role=(a.role or "").upper() (без mezo_hints.кто_читает) — сценарий ⑱ на этой
     копии ОБЯЗАН покраснеть (приёмка умеет ловить именно эту беду); на настоящем
     инструменте тем же сценарием — снова зелёный (проверено случаем ⑱ выше)
     Способ поломок ⑪ и ⑱-бис (этап Э4, карточка #806): строку взятия и выбор читателя подсказки
     исполняет служба (тело «backlog-write» на C#: BacklogWriteBody.Claim.cs, BacklogWriteBody.Add.cs),
     backlog.py — тонкий клиент. Поломка делается в КОПИИ исходников службы, копия собирается и
     подставляется копии клиента (mezo_stand.build_broken_service, point_client_to). Исходов у
     поломки три: поймана · не поймана (это провал) · НЕ ЗАПУСКАЛАСЬ, с причиной: якорь не нашёлся
     или копия не собралась. Незапущенные названы в итоге отдельным числом, код 2.
  ⑲ то же для backlog.py list (ключ «backlog-list-full»): --actor COORD дважды,
     затем --role PROTO БЕЗ --actor и БЕЗ MEZO_ROLE в окружении подпроцесса —
     показ засчитан себе (PROTO), не унаследован от чужого --actor
  ⑳ то же для read-phoenix.py (ключ «read-phoenix-canon»): --actor COORD дважды,
     затем --role PROTO без --actor — канон целиком, засчитан себе
  ㉑ переменная среды MEZO_ROLE: list --role PROTO БЕЗ --actor, в окружении
     подпроцесса MEZO_ROLE=COORD → показ в hint_seen копии засчитан COORD

═══ ТРЕТИЙ ИСХОД — «не проверено» и отказ мерить (карточка #805) ═══
  · check-dangling-refs.py не найден ни в одном из трёх мест (<контейнер>/vnext-tools, испытуемый
    каталог, каталог самой приёмки) — случаи ④ и ⑫ отвечают «не проверено», а не провалом: мерить
    нечем. Остальные приняты — итог «ПРИНЯТА, не проверено 2», код 2, пропуск объявлен mezo_stand;
  · служба не найдена или не запустилась (тонкий клиент backlog.py ответил своим кодом «службы нет») —
    отказ мерить кодом 2 на первом же вызове, со словами клиента: в них команда сборки. Прежде случаи
    ①②③ проваливались, а ⑦ ронял приёмку трассой.

═══ ГРАНИЦЫ — чего эта приёмка НЕ проверяет (сказано вслух, а не скрыто) ═══
  · конкурентную запись в hint_seen (два процесса, одна пара роль+ключ одновременно);
  · поведение при ЗАБЛОКИРОВАННОЙ базе (файл занят другим соединением) — код
    mezo_hints.подсказка() откатывается в сторону полноты любой бедой БД, но
    отдельного стенда с занятой базой здесь нет;
  · экономию в символах/строках — это меряет ОТДЕЛЬНЫЙ инструмент,
    measure-tool-brevity.py (числа, не механизм).

⛔ Живая база (<КОНТУР>/.mezosync/mezosync.db) НЕ изменяется: все прогоны —
на копии (mezo_stand.new + shutil.copy2). Копия каталога инструментов для случая ⑪ —
через mezo_stand.copy_tool (инструмент со всеми соседями, иначе падение «нет модуля»
неотличимо от настоящей поломки).

Флаг --keep — не убирать временные рабочие каталоги (для разбора вручную).
Без аргументов — полный прогон.

Дата: 2026-09-07 07:57 UTC. Карточка #586, #593.
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# --keep должен попасть в окружение ДО импорта mezo_stand: тот читает
# MEZO_KEEP_STANDS в момент импорта (см. его же шапку).
if "--keep" in sys.argv:
    os.environ.setdefault("MEZO_KEEP_STANDS", "1")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_target  # noqa: E402 — испытуемое через общий выбор копии (карточка #682)
import mezo_stand  # noqa: E402

SCRIPTS = mezo_target.scripts_root()          # .mezosync/scripts (живой, только на чтение)
CONTAINER = mezo_paths.container_root(__file__)      # <КОНТУР>
LIVE_DB = mezo_paths.live_db(__file__)

BACKLOG = str(SCRIPTS / "backlog.py")
READ_MESSAGES = str(SCRIPTS / "read-messages.py")
WRITE_MESSAGE = str(SCRIPTS / "write-message.py")
READ_PHOENIX = str(SCRIPTS / "read-phoenix.py")                    # случай ⑳
SAVE_PHOENIX = str(SCRIPTS / "save-phoenix.py")                    # случай ⑳: завести подставную память
# check-dangling-refs.py — зона @PROTO, вызов ПО ПУТИ. У двух контуров РАЗНАЯ раскладка:
# в живом репозитории инструмент лежит рядом с этим файлом, в vnext-tools (ещё не уехал в
# пакет GORDI); на контуре, СОБРАННОМ ИЗ ПАКЕТА, vnext-tools вообще нет — та же проверка
# уезжает прямиком в .mezosync/scripts. CONTAINER/"vnext-tools" — путь, годный только для
# живого репозитория; на свежесобранном контуре он ведёт в НИКУДА, python получает
# несуществующий файл, молча выходит кодом 2 БЕЗ трассы — и случаи ④/⑫ читают это как
# «полного текста нет» (находка этой правки, не домысел: воспроизведено прогоном на pcK).
# Берём первый путь, который СУЩЕСТВУЕТ на этом контуре — тот же принцип, что у REFS_CANDIDATES.
# Карточка #805 (замеры COORD 18.11 и OPSSRE 06.12): мест ТРИ — третье рядом с самой приёмкой. В клоне
# пакета проверка лежит именно там (vnext/prototype), и её же берёт refs_check.py испытуемого каталога;
# без третьего места приёмка не находила то, что находит испытуемый инструмент. Не нашлось нигде —
# REFS пуст, и случаи ④ и ⑫ отвечают «не проверено»: звать несуществующий файл и читать код 2 от python
# как «полного текста нет» значит ставить провал там, где мерить нечем.
_REFS_CANDIDATES = (CONTAINER / "vnext-tools" / "check-dangling-refs.py",
                    SCRIPTS / "check-dangling-refs.py",
                    Path(__file__).resolve().parent / "check-dangling-refs.py")
_REFS_FOUND = next((p for p in _REFS_CANDIDATES if p.exists()), None)
REFS = str(_REFS_FOUND) if _REFS_FOUND is not None else None

sys.path.insert(0, str(SCRIPTS))
import mezo_hints  # noqa: E402 — помощник карточки #586, для случаев ⑧⑨⑩ зовём напрямую

# Код тонкого клиента «служба не найдена или не запустилась» берём у его хозяина, а не числом здесь.
try:
    from mezo_wall import NO_SERVICE_CODE  # noqa: E402
except ImportError:   # место старше службы: такого кода там нет, и отказа по нему не будет
    NO_SERVICE_CODE = None

results: list[tuple[str, bool]] = []
skipped: list[tuple[str, str]] = []
not_started: list[str] = []      # нарочные поломки, которых не было: копия службы не построена


def case(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok))
    print(f"{'✅' if ok else '🔴'} {name}")
    print(f"   {detail}")


def case_skip(name: str, reason: str) -> None:
    """Третий исход: случаю нечем мерить — это не провал и не «прошёл» (карточка #805)."""
    skipped.append((name, reason))
    print(f"⚪ {name}")
    print(f"   пропущен: не проверено: {reason}")


def case_not_started(number: str, reason: Exception) -> None:
    """Поломки не было, судить нечего: ни «поймана», ни «не поймана»."""
    not_started.append(number)
    print(f"⚪ {number} НАРОЧНАЯ ПОЛОМКА НЕ ЗАПУСКАЛАСЬ")
    print(f"   служба с поломкой не построена: {reason}")


def run(tool: str, db: Path, *args: str) -> tuple[int, str]:
    """Позвать инструмент с --db КОПИИ. Порядок «--db, затем подкоманда» — как у backlog.py."""
    p = subprocess.run([sys.executable, tool, "--db", str(db), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def run_merged(tool: str, db: Path, *args: str) -> tuple[int, str]:
    """Как run(), но stdout и stderr МЕРЖАТСЯ в ОДИН поток в реальном порядке записи
    (stderr=subprocess.STDOUT), а не склеиваются как две отдельные строки задним числом.
    Нужен ТОЛЬКО случаю ⑥: там важно, что стои́т ПОСЛЕ строки «OK #NNNN» в реальном
    времени вывода, а склейка «stdout потом stderr» это порядок стирает."""
    p = subprocess.run([sys.executable, tool, "--db", str(db), *args],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout or ""


def run_env(tool: str, db: Path, env: dict, *args: str) -> tuple[int, str]:
    """Как run(), но с ЯВНЫМ окружением подпроцесса — нужен случаям ⑲/㉑, где важно,
    видит ли подпроцесс переменную среды MEZO_ROLE (карточка #593, находка COORD #4930:
    показ подсказки обязан читаться по руке — --actor → MEZO_ROLE → --role, см. mezo_hints.кто_читает)."""
    p = subprocess.run([sys.executable, tool, "--db", str(db), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def extract_card_id(output: str) -> str | None:
    return output.split("backlog #")[1].split(" ")[0] if "backlog #" in output else None


def forget_keys(db: Path, role: str, keys: list[str]) -> None:
    c = sqlite3.connect(str(db))
    for k in keys:
        c.execute("DELETE FROM hint_seen WHERE role=? AND hint_key=?", (role, k))
    c.commit()
    c.close()


def ok_line_from_end(text: str) -> int | None:
    """Номер строки, содержащей «OK #», СЧИТАЯ С КОНЦА (0 — последняя непустая строка)."""
    lines = [line for line in text.splitlines() if line.strip()]
    for i, line in enumerate(reversed(lines)):
        if "OK #" in line:
            return i
    return None


def main() -> int:
    print("=" * 78)
    print("ПРИЁМКА КАРТОЧКИ #586 — mezo_hints: подсказка один раз, дальше строка-ссылка")
    print("живая база (только чтение; берётся только её схема — подставная база): " + str(LIVE_DB))
    print("=" * 78)

    stand = mezo_stand.new("bite-tool-brevity-")
    db = stand / "copy.db"
    import shutil
    mezo_stand.empty_db(LIVE_DB, db)

    # ═══ ⓪ ГЕЙТ: таблица hint_seen в копии есть ═══════════════════════════════════
    conn0 = sqlite3.connect(str(db))
    tables = {r[0] for r in conn0.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    has_table = "hint_seen" in tables
    conn0.close()
    case("⓪ предпосылка: таблица hint_seen в копии базы ЕСТЬ",
           has_table,
           "таблица на месте — есть на чём различать ①…⑯" if has_table else
           "🔴 ТАБЛИЦЫ НЕТ: без неё помощник печатает ВСЕГДА целиком (откат в сторону "
           "полноты), и случаи ②③ дальше не проверяют НИЧЕГО — сказано здесь вслух, "
           "не скрыто под успехом")

    # ═══ ①②③ backlog.py add — ключ «backlog-add-три-вопроса» ═══════════════════════
    forget_keys(db, "PROTO", ["backlog-add-три-вопроса"])
    rc1, out1 = run(BACKLOG, db, "add", "--role", "PROTO", "--actor", "PROTO",
                    "--title", "приёмка 586 случай один: первый показ",
                    "--body", "тело стендовой заявки приёмки карточки пятьсот восемьдесят шесть, случай один",
                    "--done-when", "стендовый критерий приёмки: не судится")
    if NO_SERVICE_CODE is not None and rc1 == NO_SERVICE_CODE:
        # Карточка #805 (замер OPSSRE 06.12): без службы случаи ①②③ проваливались, а ⑦ ронял приёмку
        # трассой TypeError — номера карточки нет, и в команду уходил None. backlog.py — тонкий клиент
        # службы, с ним работают случаи ①②③⑦⑪⑱⑲㉑: мерить нечем. Это отказ мерить, а не провал.
        mezo_stand.release(stand)
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: служба не найдена или не запустилась — backlog.py ответил кодом {rc1}.")
        print("   Слова клиента (в них команда сборки):")
        for line in out1.strip().splitlines()[-4:]:
            print(f"      {line}")
        print("   Код 2 — отказ мерить, а не провал: кроме предпосылки ⓪, ни один случай не судился.")
        return 2
    bid1 = extract_card_id(out1)
    THREE_QUESTIONS = (
        "есть ли путь дешевле (альтернатива)?",
        "боль в числах: сколько раз и почём (боль в числах)?",
        "чьи руки нужны кроме твоих (зона рук)?",
    )
    block1 = "💬 разбор замысла" in out1 and all(q in out1 for q in THREE_QUESTIONS)
    case("① первый показ роли паре (роль, ключ) → ПОЛНЫЙ текст блока «разбор замысла»",
           rc1 == 0 and bool(bid1) and block1,
           f"backlog #{bid1}: все три вопроса на месте" if block1 else "блок неполон или отсутствует")

    rc2, out2 = run(BACKLOG, db, "add", "--role", "PROTO", "--actor", "PROTO",
                    "--title", "приёмка 586 случай два: второй показ",
                    "--body", "тело стендовой заявки приёмки карточки пятьсот восемьдесят шесть, случай два",
                    "--done-when", "стендовый критерий приёмки: не судится")
    bid2 = extract_card_id(out2)
    link2 = "ℹ️ подсказка «backlog-add-три-вопроса» показана" in out2
    full2_absent = "чьи руки нужны кроме твоих (зона рук)?" not in out2
    case("② тот же текст той же роли, срок жив → ОДНА строка-ссылка, полного блока нет",
           rc2 == 0 and bool(bid2) and link2 and full2_absent,
           f"backlog #{bid2}: строка-ссылка есть — {link2}, полного блока нет — {full2_absent}")

    rc3, out3 = run(BACKLOG, db, "add", "--role", "PROTO", "--actor", "PROTO", "--full",
                    "--title", "приёмка 586 случай три: --full",
                    "--body", "тело стендовой заявки приёмки карточки пятьсот восемьдесят шесть, случай три",
                    "--done-when", "стендовый критерий приёмки: не судится")
    bid3 = extract_card_id(out3)
    block3 = all(q in out3 for q in THREE_QUESTIONS)
    case("③ --full → полный текст ЗАНОВО, независимо от истории показов",
           rc3 == 0 and bool(bid3) and block3,
           f"backlog #{bid3}: полный блок при --full — {block3}")

    # ═══ ④ check-dangling-refs.py БЕЗ --role, дважды ═══════════════════════════════
    tmp4 = stand / "случай4.md"
    tmp4.write_text("стендовый текст без пояснения, просто #205 без слова-типа рядом",
                    encoding="utf-8")
    conn4 = sqlite3.connect(str(db))
    rows_before4 = conn4.execute("SELECT COUNT(*) FROM hint_seen").fetchone()[0]
    conn4.close()

    def full_tail_refs(output: str) -> bool:
        return ("📌 Это ПРЕДУПРЕЖДЕНИЕ" in output
                and "📖 СЛОВА, КОТОРЫЕ ПРОВЕРКА СЧИТАЕТ ПОЯСНЯЮЩИМИ" in output)

    NO_REFS = ("check-dangling-refs.py не найден ни в одном из мест: "
               + " · ".join(p.as_posix() for p in _REFS_CANDIDATES))
    if REFS is None:
        case_skip("④ роль не задана (дважды) → ПОЛНЫЙ текст оба раза, hint_seen копии не тронута", NO_REFS)
    else:
        rc4a, out4a = run(REFS, db, "--file", str(tmp4))
        rc4b, out4b = run(REFS, db, "--file", str(tmp4))
        conn4 = sqlite3.connect(str(db))
        rows_after4 = conn4.execute("SELECT COUNT(*) FROM hint_seen").fetchone()[0]
        conn4.close()
        case("④ роль не задана (дважды) → ПОЛНЫЙ текст оба раза, hint_seen копии не тронута",
               rc4a == 1 and rc4b == 1 and full_tail_refs(out4a) and full_tail_refs(out4b)
               and rows_before4 == rows_after4,
               f"полный текст: {full_tail_refs(out4a)}/{full_tail_refs(out4b)}, "
               f"строк в hint_seen: {rows_before4} → {rows_after4} · проверка: {Path(REFS).as_posix()}")

    # ═══ ⑤ ВСТРЕЧНЫЙ: read-messages.py вне механизма подсказок ═════════════════════
    # mezo_hints этот файл не зовёт вовсе — случай подтверждает, что работа над #586
    # не задела СОСЕДНИЙ механизм (разрезанный токен подтверждения ленты).
    # На свежесобранном контуре в ленте копии НЕТ НИ ОДНОЙ записки — читать нечего, ветка
    # «нет непрочитанных» токена вообще не печатает (находка этой правки, не домысел:
    # воспроизведено прогоном на pcK — там у копии 0 строк в messages). Заводим подставную
    # записку ШТАТНЫМ write-message.py (тот же приём, что у ①②③ с backlog.py), чтобы
    # read-messages.py было что показать на ЛЮБОМ контуре, свежем или живом.
    rc5w, out5w = run(WRITE_MESSAGE, db, "--role", "COORD",
                      "--body", "стендовая записка приёмки 586 случай пять: заведена, "
                                "чтобы read-messages.py нашёл что читать")
    if rc5w != 0:
        case("⑤ ВСТРЕЧНЫЙ: read-messages.py (mezo_hints не зовёт) — разрезанный токен цел",
               False, f"🔴 подставная записка НЕ заведена (код {rc5w}): {out5w[:200]!r}")
    else:
        conn5 = sqlite3.connect(str(db))
        max_id5 = conn5.execute("SELECT MAX(id) FROM messages").fetchone()[0] or 0
        cursor5 = max(0, max_id5 - 15)
        conn5.execute("UPDATE read_cursors SET last_read_id=? WHERE reader_role='PROTO'",
                      (cursor5,))
        if conn5.execute("SELECT changes()").fetchone()[0] == 0:
            conn5.execute("INSERT INTO read_cursors (reader_role, last_read_id) VALUES ('PROTO', ?)",
                          (cursor5,))
        conn5.commit()
        conn5.close()
        rc5, out5 = run(READ_MESSAGES, db, "--role", "PROTO", "--limit", "5")
        lines5 = [line for line in out5.splitlines() if line.strip()]
        first5 = lines5[0] if lines5 else ""
        last5 = lines5[-1] if lines5 else ""
        ok5 = ("Токен разрезан: ПЕРВАЯ половина" in first5) and ("--ack <первая>-" in last5)
        case("⑤ ВСТРЕЧНЫЙ: read-messages.py (mezo_hints не зовёт) — разрезанный токен цел",
               rc5 == 0 and ok5,
               "первая строка несёт первую половину, последняя — вторую" if ok5
               else f"🔴 нарушен контракт токена; первая={first5[:70]!r} последняя={last5[:70]!r}")

    # ═══ ⑥ write-message.py: позиция «OK #NNNN» от конца ═══════════════════════════
    forget_keys(db, "PROTO", ["refs-предупреждение-не-отказ", "refs-слова-пояснения"])
    rc6a, out6a = run_merged(WRITE_MESSAGE, db, "--role", "PROTO",
                             "--body", "стендовая проверка приёмки 586: без пояснения ссылка "
                                       "#601, попытка первая")
    rc6b, out6b = run_merged(WRITE_MESSAGE, db, "--role", "PROTO",
                             "--body", "стендовая проверка приёмки 586: без пояснения ссылка "
                                       "#601, попытка вторая")
    pos_a6 = ok_line_from_end(out6a)
    pos_b6 = ok_line_from_end(out6b)
    lecture6 = "📌 Это ПРЕДУПРЕЖДЕНИЕ" in out6a
    link6 = "ℹ️ подсказка «refs-предупреждение-не-отказ» показана" in out6b
    case("⑥ «OK #NNNN» — позиция от конца ОДИНАКОВА при полной лекции и при строке-ссылке",
           rc6a == 0 and rc6b == 0 and pos_a6 is not None and pos_b6 is not None
           and pos_a6 == pos_b6 and lecture6 and link6,
           f"позиция от конца: первый прогон {pos_a6} (полная лекция={lecture6}), "
           f"второй {pos_b6} (строка-ссылка={link6})")

    # ═══ ⑦ backlog.py claim — «🔧 ВЗЯТО В РАБОТУ» в обоих показах ═══════════════════
    rc7add, out7add = run(BACKLOG, db, "add", "--role", "PROTO", "--actor", "PROTO",
                          "--title", "приёмка 586 случай семь: карточка для claim",
                          "--body", "тело карточки для проверки claim и хвоста снятия",
                          "--done-when", "стендовый критерий приёмки: не судится")
    bid7 = extract_card_id(out7add)
    forget_keys(db, "PROTO", ["backlog-claim-как-снять"])
    tail_marker = "Видно коллегам при пробуждении"
    if bid7 is None:
        # Номера нет — брать нечего. Прежде None уходил в команду, и приёмка падала трассой TypeError
        # вместо строки исхода (замер OPSSRE 06.12, карточка #805).
        case("⑦ «🔧 ВЗЯТО В РАБОТУ» присутствует и при полном хвосте, и при строке-ссылке", False,
               f"🔴 карточка для взятия НЕ заведена (код {rc7add}): {out7add[-200:]!r}")
    else:
        rc7a, out7a = run(BACKLOG, db, "claim", bid7, "--actor", "PROTO",
                          "--note", "стендовое взятие, первый показ")
        rc7b, out7b = run(BACKLOG, db, "claim", bid7, "--actor", "PROTO",
                          "--note", "стендовое взятие, второй показ")
        case("⑦ «🔧 ВЗЯТО В РАБОТУ» присутствует и при полном хвосте, и при строке-ссылке",
               rc7a == 0 and rc7b == 0
               and "🔧 ВЗЯТО В РАБОТУ" in out7a and "🔧 ВЗЯТО В РАБОТУ" in out7b
               and tail_marker in out7a and tail_marker not in out7b,
               f"backlog #{bid7}: первый показ полный — {tail_marker in out7a}, "
               f"второй сокращён — {tail_marker not in out7b}")

    # ═══ ⑧⑨⑩ mezo_hints.подсказка()/забыть() напрямую ═══════════════════════════════
    conn89 = sqlite3.connect(str(db))

    key8 = "bite-586-текст-меняется"
    mezo_hints.забыть(conn89, "PROTO", key8)
    shown1 = mezo_hints.подсказка(conn89, "PROTO", key8, "текст версии один", ttl_hours=24)
    shown2 = mezo_hints.подсказка(conn89, "PROTO", key8, "текст версии один", ttl_hours=24)
    shown3 = mezo_hints.подсказка(conn89, "PROTO", key8, "текст версии ДВА, он изменился", ttl_hours=24)
    case("⑧ текст сменился при живом сроке → печатается ПОЛНОСТЬЮ",
           shown1 is True and shown2 is False and shown3 is True,
           f"первый показ={shown1}, повтор тем же текстом={shown2}, после смены текста={shown3}")

    key9 = "bite-586-срок-истёк"
    mezo_hints.забыть(conn89, "PROTO", key9)
    mezo_hints.подсказка(conn89, "PROTO", key9, "текст с истекающим сроком", ttl_hours=24)
    two_days_ago = (datetime.now(timezone.utc) - timedelta(days=2)).replace(
        tzinfo=None, microsecond=0).isoformat()
    conn89.execute("UPDATE hint_seen SET shown_at=? WHERE role='PROTO' AND hint_key=?",
                  (two_days_ago, key9))
    conn89.commit()
    shown9 = mezo_hints.подсказка(conn89, "PROTO", key9, "текст с истекающим сроком", ttl_hours=24)
    case("⑨ срок (TTL) истёк (shown_at подменён на позавчера) → печатается ПОЛНОСТЬЮ",
           shown9 is True, f"показ после истечения TTL: {shown9}")

    key10 = "bite-586-забыть"
    mezo_hints.забыть(conn89, "PROTO", key10)
    shown10_first = mezo_hints.подсказка(conn89, "PROTO", key10, "текст для забыть()", ttl_hours=24)
    shown10_short = mezo_hints.подсказка(conn89, "PROTO", key10, "текст для забыть()", ttl_hours=24)
    removed10 = mezo_hints.забыть(conn89, "PROTO", key10)
    shown10_again = mezo_hints.подсказка(conn89, "PROTO", key10, "текст для забыть()", ttl_hours=24)
    case("⑩ забыть(conn, role, key) → следующий показ снова ПОЛНЫЙ",
           shown10_first is True and shown10_short is False and removed10 == 1 and shown10_again is True,
           f"первый={shown10_first}, до забыть={shown10_short}, удалено строк={removed10}, "
           f"после забыть={shown10_again}")
    conn89.close()

    # ═══ ⑪ НАРОЧНАЯ ПОЛОМКА в КОПИИ каталога инструментов ═══════════════════════════
    broken_stand = mezo_stand.new("bite-tool-brevity-broken-")
    broken_tool = mezo_stand.copy_tool(Path(BACKLOG), broken_stand)
    # Этап Э4 (карточка #806): строку «ВЗЯТО В РАБОТУ» печатает служба (BacklogWriteBody.Claim.cs),
    # backlog.py — тонкий клиент: правка его текста ничего не ломала, а копия без названного контейнера
    # падала до службы, и «строки нет» читалось как пойманная поломка. Строка портится в КОПИИ
    # исходников службы, копия собирается и подставляется копии клиента; контейнер копии назван средой.
    built11 = True
    try:
        wall11 = mezo_stand.build_broken_service(
            Path(BACKLOG),
            [("BacklogWriteBody.Claim.cs", "🔧 ВЗЯТО В РАБОТУ #{number}", "🔧 нечто иное #{number}")],
            broken_stand / "wall-11")
        mezo_stand.point_client_to(broken_stand, wall11)
    except mezo_stand.BrokenServiceRefused as refusal11:
        built11 = False
        case_not_started("⑪", refusal11)
    env11 = os.environ.copy()
    env11["MEZO_CONTAINER"] = str(CONTAINER)

    rc11add, out11add = run(BACKLOG, db, "add", "--role", "PROTO", "--actor", "PROTO",
                            "--title", "приёмка 586 случай одиннадцать: нарочная поломка",
                            "--body", "тело карточки для проверки нарочной поломки claim",
                            "--done-when", "стендовый критерий приёмки: не судится") if built11 else (0, "")
    bid11 = extract_card_id(out11add)
    title11 = ("⑪ НАРОЧНАЯ ПОЛОМКА в копии каталога инструментов → приёмка ловит провал, "
               "на настоящем инструменте — снова успех")
    if not built11:
        pass                            # поломка не запускалась; взятие на настоящем инструменте судит ⑦
    elif bid11 is None:
        # Тот же случай, что у ⑦: без номера карточки в команду уходил None — трасса вместо исхода.
        case(title11, False, f"🔴 карточка для взятия НЕ заведена (код {rc11add}): {out11add[-200:]!r}")
    else:
        rc11a, out11a = run_env(str(broken_tool), db, env11, "claim", bid11, "--actor", "PROTO",
                                "--note", "взятие на СЛОМАННОЙ копии инструментов")
        # Поймана — когда копия с поломанной службой отработала и напечатала испорченную строку; копия,
        # которая не запустилась вовсе, тоже «не печатает» прежнюю строку, но это не пойманная поломка.
        red_caught = "🔧 ВЗЯТО В РАБОТУ" not in out11a and "🔧 нечто иное" in out11a
        rc11b, out11b = run(BACKLOG, db, "claim", bid11, "--actor", "PROTO",
                            "--note", "взятие на настоящем инструменте после поломки")
        green_again = "🔧 ВЗЯТО В РАБОТУ" in out11b
        case(title11,
               red_caught and green_again,
               ("ждём провал — получен провал" if red_caught
                else "🔴 поломка НЕ поймана — провал ожидался, а его нет")
               + "; " + ("на настоящем инструменте снова всё проходит" if green_again
                         else "🔴 настоящий инструмент тоже проваливается — приёмка отравлена своей же подсадкой"))
    mezo_stand.release(broken_stand)

    # ═══ ⑫ ДВЕ РОЛИ с ОДНИМ ключом ══════════════════════════════════════════════════
    forget_keys(db, "PROTO", ["refs-предупреждение-не-отказ", "refs-слова-пояснения"])
    forget_keys(db, "CORE", ["refs-предупреждение-не-отказ", "refs-слова-пояснения"])
    tmp12 = stand / "случай12.md"
    tmp12.write_text("вторая стендовая проверка: голая #712 без слова-типа рядом",
                     encoding="utf-8")
    if REFS is None:
        case_skip("⑫ ДВЕ РОЛИ с ОДНИМ ключом — обе видят ПОЛНЫЙ текст при СВОЁМ первом показе", NO_REFS)
    else:
        rc12a, out12a = run(REFS, db, "--file", str(tmp12), "--role", "PROTO")
        rc12b, out12b = run(REFS, db, "--file", str(tmp12), "--role", "CORE")
        case("⑫ ДВЕ РОЛИ с ОДНИМ ключом — обе видят ПОЛНЫЙ текст при СВОЁМ первом показе",
               rc12a == 1 and rc12b == 1 and full_tail_refs(out12a) and full_tail_refs(out12b),
               f"PROTO полный={full_tail_refs(out12a)}, CORE полный={full_tail_refs(out12b)} "
               "— чужая история роли не заслоняет собственный первый показ")

    # ═══ ⑬⑭⑮⑯ mezo_hints.подсказка() — соединение mode=ro, отметку пишет служба ═══════════
    # Отдельные короткие mode=ro-соединения к ТОЙ ЖЕ копии базы — как открывает её
    # role-brief.py (resolve_db(..., readonly=True) + sqlite3.connect("file:...?mode=ro",
    # uri=True), см. .mezosync/scripts/role-brief.py:355-362). mezo_hints зовём напрямую,
    # как в случаях ⑧⑨⑩ — здесь проверяется сам помощник, а не инструмент вокруг него.
    def ro_conn():
        return sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)

    forget_keys(db, "PROTO", ["bite-586-ro-без-db-path", "bite-586-ro-с-db-path",
                               "bite-586-conn-none-db-path", "bite-586-ro-db-path-негодный"])

    key13 = "bite-586-ro-без-db-path"
    conn13a = ro_conn()
    shown13_1 = mezo_hints.подсказка(conn13a, "PROTO", key13, "текст случая тринадцать",
                                 ttl_hours=24)
    conn13a.close()
    conn13b = ro_conn()
    shown13_2 = mezo_hints.подсказка(conn13b, "PROTO", key13, "текст случая тринадцать",
                                 ttl_hours=24)
    conn13b.close()
    conn13_check = sqlite3.connect(str(db))
    rows13 = conn13_check.execute(
        "SELECT COUNT(*) FROM hint_seen WHERE role=? AND hint_key=?",
        ("PROTO", key13)).fetchone()[0]
    conn13_check.close()
    case("⑬ mode=ro БЕЗ db_path → первый показ ПОЛНЫЙ, второй — строка-ссылка: "
           "путь базы назвало соединение",
           shown13_1 is True and shown13_2 is False and rows13 == 1,
           f"первый показ полный={shown13_1}, второй показ полный={shown13_2} (False — строка-ссылка), "
           f"строк в hint_seen для ключа={rows13} (ожидание: 1)")

    key14 = "bite-586-ro-с-db-path"
    conn14a = ro_conn()
    shown14_1 = mezo_hints.подсказка(conn14a, "PROTO", key14, "текст случая четырнадцать",
                                 ttl_hours=24, db_path=str(db))
    conn14a.close()
    conn14b = ro_conn()
    shown14_2 = mezo_hints.подсказка(conn14b, "PROTO", key14, "текст случая четырнадцать",
                                 ttl_hours=24, db_path=str(db))
    conn14b.close()
    case("⑭ mode=ro С db_path → первый показ ПОЛНЫЙ, второй — строка-ссылка, "
           "отметку записала служба",
           shown14_1 is True and shown14_2 is False,
           f"первый показ полный={shown14_1}, второй показ полный={shown14_2} (False — строка-ссылка, "
           "значит отметка от первого показа прижилась в hint_seen копии через db_path)")

    key15 = "bite-586-conn-none-db-path"
    shown15_1 = mezo_hints.подсказка(None, "PROTO", key15, "текст случая пятнадцать",
                                 ttl_hours=24, db_path=str(db))
    shown15_2 = mezo_hints.подсказка(None, "PROTO", key15, "текст случая пятнадцать",
                                 ttl_hours=24, db_path=str(db))
    case("⑮ conn=None, db_path задан → то же, что ⑭ (своё соединение читает и пишет само)",
           shown15_1 is True and shown15_2 is False,
           f"первый показ полный={shown15_1}, второй показ полный={shown15_2} (False — строка-ссылка)")

    key16 = "bite-586-ro-db-path-негодный"
    bad_path = str(stand / "нет-такого-каталога" / "bad.db")
    conn16a = ro_conn()
    shown16_1 = mezo_hints.подсказка(conn16a, "PROTO", key16, "текст случая шестнадцать",
                                 ttl_hours=24, db_path=bad_path)
    conn16a.close()
    conn16b = ro_conn()
    shown16_2 = mezo_hints.подсказка(conn16b, "PROTO", key16, "текст случая шестнадцать",
                                 ttl_hours=24, db_path=bad_path)
    conn16b.close()
    case("⑯ mode=ro + db_path на несуществующий/непригодный путь → ПОЛНЫЙ текст оба раза, "
           "БЕЗ падения",
           shown16_1 is True and shown16_2 is True,
           f"первый показ полный={shown16_1}, второй показ полный={shown16_2} — запасной путь тоже "
           "не удался, но помощник не упал и подсказка не промолчала")

    # ═══ ⑱ + ⑱-бис — «читатель ≠ хозяин карточки» (карточка #593, находка COORD #4930) ═══
    # backlog.py add ЗАПИСЫВАЛ показ подсказки на ВЛАДЕЛЬЦА карточки (--role), а не на
    # РУКУ, что её завела (--actor): чужая роль в зоне PROTO списывала показ на PROTO,
    # и настоящий читатель подсказку своей рукой уже не видел. Функция ниже гоняет один
    # и тот же сценарий на НАСТОЯЩЕМ инструменте (случай ⑱, обязан быть зелёным) и на ЕГО
    # СЛОМАННОЙ копии (случай ⑱-бис, обязан быть красным — иначе эта приёмка не умеет
    # ловить именно тот класс беды, ради которого заведена).
    def scenario_18(add_tool: str, env: dict | None = None) -> tuple[bool, str]:
        """env=None — настоящий инструмент, зовём через run() как везде. env задан —
        КОПИЯ на временном стенде ВНЕ каталога-контейнера (mezo_stand кладёт её во
        %TEMP%): её собственный mezo_paths.py (уехавший туда же СОСЕДОМ, см.
        mezo_stand.copy_tool) не находит .mezosync/mezosync.db подъёмом по дереву —
        это ДРУГАЯ, известная беда («второй замок», mezo_paths.py:309-319), не та,
        что проверяет этот случай. MEZO_CONTAINER в окружении подпроцесса снимает
        её явно, и красное ⑱-бис остаётся ЗА СЧЁТ вырезанного mezo_hints.кто_читает,
        а не за счёт побочного падения на чужом замке (тот же принцип, что у измерения
        «check-fires-for-the-wrong-reason» — красное обязано красить по СВОЕЙ причине)."""
        call = (lambda *args: run_env(add_tool, db, env, *args)) if env is not None \
            else (lambda *args: run(add_tool, db, *args))
        forget_keys(db, "COORD", ["backlog-add-три-вопроса"])
        forget_keys(db, "PROTO", ["backlog-add-три-вопроса"])
        rc18a, out18a = call("add", "--role", "PROTO", "--actor", "COORD",
                         "--title", "приёмка 593 случай восемнадцать: читатель COORD, показ первый",
                         "--body", "тело стендовой заявки приёмки случая восемнадцать, показ первый",
                         "--done-when", "стендовый критерий приёмки: не судится")
        rc18b, out18b = call("add", "--role", "PROTO", "--actor", "COORD",
                             "--title", "приёмка 593 случай восемнадцать: читатель COORD, показ второй",
                             "--body", "тело стендовой заявки приёмки случая восемнадцать, показ второй",
                             "--done-when", "стендовый критерий приёмки: не судится")
        link18 = "ℹ️ подсказка «backlog-add-три-вопроса» показана" in out18b
        rc18c, out18c = call("add", "--role", "PROTO", "--actor", "PROTO",
                             "--title", "приёмка 593 случай восемнадцать: читатель PROTO, показ третий",
                             "--body", "тело стендовой заявки приёмки случая восемнадцать, показ третий",
                             "--done-when", "стендовый критерий приёмки: не судится")
        full18 = ("💬 разбор замысла" in out18c
                    and "чьи руки нужны кроме твоих (зона рук)?" in out18c)
        conn18 = sqlite3.connect(str(db))
        coord18 = conn18.execute("SELECT COUNT(*) FROM hint_seen WHERE role=? AND hint_key=?",
                                 ("COORD", "backlog-add-три-вопроса")).fetchone()[0]
        proto18 = conn18.execute("SELECT COUNT(*) FROM hint_seen WHERE role=? AND hint_key=?",
                                 ("PROTO", "backlog-add-три-вопроса")).fetchone()[0]
        conn18.close()
        ok = (rc18a == 0 and rc18b == 0 and rc18c == 0 and link18 and full18
              and coord18 == 1 and proto18 == 1)
        return ok, (f"коды возврата {rc18a}/{rc18b}/{rc18c}, второй показ (--actor COORD) дал "
                    f"строку-ссылку={link18}, третий показ (--actor PROTO) дал ПОЛНЫЙ "
                    f"текст={full18}, hint_seen копии: COORD={coord18} PROTO={proto18}")

    ok18, detail18 = scenario_18(BACKLOG)
    case("⑱ читатель ≠ хозяин карточки — backlog add: показ засчитывается --actor, "
           "не --role", ok18, detail18)

    broken_stand18 = mezo_stand.new("bite-tool-brevity-broken-actor-")
    broken18 = mezo_stand.copy_tool(Path(BACKLOG), broken_stand18)
    # Этап Э4 (карточка #806): читателя подсказки выбирает служба (BacklogWriteBody.Add.cs,
    # Hints.Reader), backlog.py — тонкий клиент: правка его текста ничего не ломала (замер 05.12:
    # «поломка НЕ поймана», коды 0/0/0). Прежний выбор — владелец карточки вместо руки — возвращается
    # в КОПИИ исходников службы, копия собирается и подставляется копии клиента.
    built18 = True
    try:
        wall18 = mezo_stand.build_broken_service(
            Path(BACKLOG),
            [("BacklogWriteBody.Add.cs",
              "var reader = Hints.Reader(a.Actor, a.Role, a.EnvRole);",
              'var reader = PyText.Upper(a.Role ?? "");')],
            broken_stand18 / "wall-18")
        mezo_stand.point_client_to(broken_stand18, wall18)
    except mezo_stand.BrokenServiceRefused as refusal18:
        built18 = False
        case_not_started("⑱-бис", refusal18)

    if built18:
        env18_broken = os.environ.copy()
        env18_broken["MEZO_CONTAINER"] = str(CONTAINER)   # см. докстринг сценарий_18: снимаем «второй
        # замок» (mezo_paths.py:309-319) явно, чтобы краснело ИМЕННО от вырезанного кто_читает
        ok18_broken, detail18_broken = scenario_18(str(broken18), env=env18_broken)
        case("⑱-бис НАРОЧНАЯ ПОЛОМКА (вернули role=(a.role or \"\").upper()) → случай ⑱ "
               "на СЛОМАННОЙ копии ОБЯЗАН провалиться",
               not ok18_broken,
               ("ждём провал — получен провал: " + detail18_broken) if not ok18_broken
               else "🔴 поломка НЕ поймана — эта приёмка не умеет ловить класс беды #4930: " + detail18_broken)
    mezo_stand.release(broken_stand18)

    # ═══ ⑲ то же для backlog.py list — ключ «backlog-list-full» ═══════════════════
    # digest_hidden (хвост про срез критерия) печатается, только когда в списке есть
    # хоть одна открытая карточка с критерием и БЕЗ --full — заводим её явно, чтобы
    # случай не зависел от того, что уже накопилось в копии живой базы до него.
    run(BACKLOG, db, "add", "--role", "PROTO", "--actor", "PROTO",
        "--title", "приёмка 593 случай девятнадцать: карточка с критерием для digest_hidden",
        "--body", "тело стендовой заявки приёмки случая девятнадцать",
        "--done-when", "стендовый критерий приёмки: не судится")
    forget_keys(db, "COORD", ["backlog-list-full"])
    forget_keys(db, "PROTO", ["backlog-list-full"])
    FULL_TAIL_LIST = "ℹ️ срез критерия у карточек скрыт"
    rc19a, out19a = run(BACKLOG, db, "list", "--role", "PROTO", "--actor", "COORD")
    rc19b, out19b = run(BACKLOG, db, "list", "--role", "PROTO", "--actor", "COORD")
    link19 = "ℹ️ подсказка «backlog-list-full» показана" in out19b
    full19a = FULL_TAIL_LIST in out19a
    env19 = os.environ.copy()
    env19.pop("MEZO_ROLE", None)   # окружение подпроцесса БЕЗ MEZO_ROLE — падать некуда, кроме --role
    rc19c, out19c = run_env(BACKLOG, db, env19, "list", "--role", "PROTO")
    full19c = FULL_TAIL_LIST in out19c   # PROTO своей рукой видит это ВПЕРВЫЕ — не COORD'ом
    case("⑲ backlog list — читатель ≠ хозяин, второй показ ссылкой, PROTO без --actor "
           "видит целиком (засчитан себе, не COORD)",
           rc19a == 0 and rc19b == 0 and rc19c == 0 and full19a and link19 and full19c,
           f"первый показ (--actor COORD) полный={full19a}, второй — ссылка={link19}, "
           f"третий (--role PROTO, без --actor, без MEZO_ROLE в среде) полный={full19c}")

    # ═══ ⑳ то же для read-phoenix.py — ключ «read-phoenix-canon» ══════════════════
    # На свежесобранном контуре у роли PROTO ещё НЕТ сохранённой памяти вовсе — read-phoenix.py
    # тогда отказывает ДО печати канона («ERR: сохранённой памяти роли PROTO в базе нет»,
    # код 1) и случаю нечего мерить (находка этой правки, не домысел: воспроизведено прогоном
    # на pcK — там зарегистрирована только роль COORD). Заводим подставную память ШТАТНЫМ
    # save-phoenix.py — тот же приём, что у ⑱ с backlog.py add. --allow-shrink не вредит
    # пустому контуру и защищает от честного отказа на живом, где у PROTO секция «state»
    # уже большая, а подставное тело короче её.
    rc20seed, out20seed = run(SAVE_PHOENIX, db, "--role", "PROTO", "--section", "state",
                              "--allow-shrink",
                              "--body", "стендовая память приёмки 586 случай двадцать: "
                                        "заведена, чтобы read-phoenix.py нашёл что показать")
    if rc20seed != 0:
        case("⑳ read-phoenix.py — читатель ≠ хозяин памяти: --actor COORD дважды (полный, "
               "потом ссылка), --role PROTO без --actor видит канон целиком (засчитан себе)",
               False, f"🔴 подставная память НЕ заведена (код {rc20seed}): {out20seed[:200]!r}")
    else:
        forget_keys(db, "COORD", ["read-phoenix-canon"])
        forget_keys(db, "PROTO", ["read-phoenix-canon"])
        CANON_MARKER = "📌 КАНОН — ИСТОЧНИК ПРАВДЫ БД"
        rc20a, out20a = run(READ_PHOENIX, db, "--role", "PROTO", "--actor", "COORD")
        rc20b, out20b = run(READ_PHOENIX, db, "--role", "PROTO", "--actor", "COORD")
        link20 = "ℹ️ подсказка «read-phoenix-canon» показана" in out20b
        full20a = CANON_MARKER in out20a
        rc20c, out20c = run(READ_PHOENIX, db, "--role", "PROTO")
        full20c = CANON_MARKER in out20c
        case("⑳ read-phoenix.py — читатель ≠ хозяин памяти: --actor COORD дважды (полный, "
               "потом ссылка), --role PROTO без --actor видит канон целиком (засчитан себе)",
               rc20a == 0 and rc20b == 0 and rc20c == 0 and full20a and link20 and full20c,
               f"первый показ (--actor COORD) полный={full20a}, второй — ссылка={link20}, "
               f"третий (--role PROTO без --actor) полный={full20c}")

    # ═══ ㉑ окружение MEZO_ROLE — засчитывается, когда --actor не передан ══════════
    forget_keys(db, "COORD", ["backlog-list-full"])
    forget_keys(db, "PROTO", ["backlog-list-full"])
    env21 = os.environ.copy()
    env21["MEZO_ROLE"] = "COORD"
    rc21, out21 = run_env(BACKLOG, db, env21, "list", "--role", "PROTO")
    conn21 = sqlite3.connect(str(db))
    coord21 = conn21.execute("SELECT COUNT(*) FROM hint_seen WHERE role=? AND hint_key=?",
                             ("COORD", "backlog-list-full")).fetchone()[0]
    proto21 = conn21.execute("SELECT COUNT(*) FROM hint_seen WHERE role=? AND hint_key=?",
                             ("PROTO", "backlog-list-full")).fetchone()[0]
    conn21.close()
    full21 = FULL_TAIL_LIST in out21
    case("㉑ переменная среды MEZO_ROLE=COORD, list --role PROTO БЕЗ --actor → показ "
           "в hint_seen копии засчитан COORD, а не PROTO",
           rc21 == 0 and full21 and coord21 == 1 and proto21 == 0,
           f"полный текст={full21}, hint_seen копии: COORD={coord21}, PROTO={proto21} "
           "(ожидание: PROTO=0 — среда победила владельца предмета)")

    mezo_stand.release(stand)

    print("")
    print("=" * 78)
    failed = [title for title, ok in results if not ok]
    print(f"РАЗЛИЧАЮЩИХ СЛУЧАЕВ {len(results)} (⓪ предпосылка + ①…⑯, ⑱+⑱-бис, ⑲, ⑳, ㉑)"
          + (f" · не проверено {len(skipped)}" if skipped else "")
          + (f" · нарочных поломок не запускалось {len(not_started)}" if not_started else ""))
    print("⚖️ ГРАНИЦА: конкурентная запись в hint_seen, заблокированная база и экономия")
    print("   в символах этой приёмкой НЕ проверяются (последнее — measure-tool-brevity.py).")
    if skipped:
        print(f"⚪ не проверено {len(skipped)}: " + " · ".join(name for name, _ in skipped))
    if not_started:
        print(f"⚪ нарочных поломок не запускалось {len(not_started)}: {' · '.join(not_started)}")
    if failed:
        print(f"🔴 ПРОВАЛЕНО {len(failed)}: {' · '.join(failed)}")
        return 1
    if skipped or not_started:
        # Пропуск при принятом вердикте — не отказ мерить: стенды убираются (карточка #729). Через
        # getattr: mezo_stand испытуемого места может быть старше объявления о пропуске.
        print(f"✅ ПРИНЯТА — пройдено {len(results)}"
              + (f", не проверено {len(skipped)}" if skipped else "")
              + (f", нарочных поломок не запускалось {len(not_started)}" if not_started else "") + "; код 2")
        declare_skips = getattr(mezo_stand, "accepted_with_skips", None)
        if declare_skips is not None:
            declare_skips()
        return 2
    print("✅ ВСЕ СЛУЧАИ ПРОЙДЕНЫ")
    return 0


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
