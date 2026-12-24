# -*- coding: utf-8 -*-
r"""
bite-milestone-step-set.py — приёмка карточки #509: веха-рубеж сверяет НАБОР записанных
шагов с каталогом миграций и при пропуске В СЕРЕДИНЕ отказывает ПОИМЁННО.

🔴 ПОВОД. Защита вехи смотрела на ЧИСЛО шагов сверх отметки: «7 из 7» и «7 из 9» для
счётчика одно и то же. Пустой ХВОСТ ловился, дырка В СЕРЕДИНЕ — нет. Нашёл второй
потребитель нашего набора шагов (соседний контур AIA), мы воспроизвели на копии.

Каждый случай идёт на СВОЁМ стенде — копии живой базы И копии каталога скриптов
(scripts/schema_journal.py + scripts/migrations/*.py). Живое не открывается на запись
ни разу: веха на стенде находит свою базу сама, потому что её умолчание --db считается
от расположения файла.

СЛУЧАИ
  ① полный набор проходит без возражений: копия без рубежа v5 ⇒ «набор полон: все 7»,
     код 0. Без этого случая любой зелёный ответ ниже ничего не значит
  ② 🎯 ГЛАВНЫЙ: из журнала убраны ДВА шага ИЗ СЕРЕДИНЫ ⇒ отказ, и в тексте названы
     ОБА имени файла. Это тот самый случай, который прежняя защита пропускала молча
  ③ ВСТРЕЧНЫЙ (прежняя защита цела): убраны ВСЕ шаги после v4 ⇒ отказ приходит от
     счётчика («сверх отметки ноль шагов»), а не от новой сверки
  ④ ВСТРЕЧНЫЙ ложным находкам: веха v4, окно «с начала». Три шага записаны под
     ПОРЯДКОВЫМИ именами (008-, 009-), а файлы переименованы на именование с датой ⇒
     сверка обязана свести их по хвосту и НЕ объявить пропажей. 11 из 11
  ⑤ различение внутри ④: из журнала убрана запись «009-role-rights» ⇒ отказ ПОИМЁННО,
     назван файл 20260808-role-rights.py. Без ⑤ случай ④ был бы зелёным по построению
  ⑥ запись в журнале БЕЗ файла на диске ⇒ ЗАМЕЧАНИЕ, а не отказ: код 0, имя названо
  ⑦ ВСТРЕЧНЫЙ к ⑥ и предел, названный вслух: файл убран из каталога, запись в журнале
     цела ⇒ проверка его НЕ требует. Ожидаемое строится ИЗ КАТАЛОГА, а не из описи
  ⑧ отказ ⑤ имеет СВОЮ причину: в его выводе НЕТ слов прежней защиты. Красное,
     пришедшее не от того сторожа, посылает чинить не то
  ⑨ при отказе веха НИЧЕГО не пишет: записи рубежа в стенде ② после прогона нет
  ⑪ 🎯 ДВОЙНИК ХВОСТА ПРЯЧЕТ ДЫРКУ (карточка #536, стенд @COORD ⓑ, записка #4722): в каталог
     подсажен 20260821-tool-leases.py — копия настоящего шага с датой в окне, тот же хвост, —
     и из журнала убрана запись 20260816-tool-leases ⇒ отказ, код ≠ 0, и названы ОБА файла
     (ни у одного нет записи под своим полным именем). До 04.09 22:15 UTC веха отвечала
     «⚠️ исключены: tool-leases · ожидается 6 · ✅ набор полон · код 0». Контроль без
     двойника — случай ②: он отказывал и раньше, и отказывает теперь
  ⑫ ВСТРЕЧНЫЙ к ⑪ (стенд ⓔ): тот же двойник при ЦЕЛОЙ записи ⇒ замечания «файла в
     каталоге нет» НЕТ (файлов на диске два, пропажи не было), слова «исключены» нет,
     ожидается 8 (семь шагов + двойник), и красен РОВНО двойник 20260821-tool-leases.py —
     файл-шаг в окне без записи под своим именем. Это не смягчение, а тот же принцип,
     что у ⑦: ожидаемое строится ИЗ КАТАЛОГА, и двойник — не исключение из него
  ⑩ контроль: живая база и живые файлы вех не изменились. Живая база судится ПО СВОЕМУ
     (карточка #804), а не по размеру и отпечатку файла — те меняет любая честная запись
     соседей за время прогона:
       · подсадка (версия и примечание строки журнала шагов из случая ⑥) — своими следами
         поимённо: вопрос mezo_stand.ask_traces, судится ПРИБАВКА следов;
       · удаления (версии, которые стенды сняли у себя) метки не несут — судятся свойством,
         которого соседи не нарушают: каждая такая версия, бывшая в живом журнале до прогона,
         в нём на месте (строк журнала шагов соседи не удаляют).
     Отпечатки двух файлов вех оставлены как были — не чиню, потому что это файлы каталога
     испытуемых инструментов, а не база: роли в него не пишут, его меняет только установка
     инструментов (замер 21.11.2026: оба файла в живом каталоге контура Atlas не менялись
     с 07.09.2026).
     Встречные на подставной базе стенда: ⑩-а чужая запись случай НЕ роняет · ⑩-б свой след
     роняет и назван поимённо · ⑩-в база недоступна — третий исход «не проверено», код 2 ·
     ⑩-г оба пробных имени на стенде находятся · ⑩-д новый шаг соседа суд об удалениях НЕ
     роняет · ⑩-е пропавшая версия роняет и названа · ⑩-ж журнал недоступен — третий исход

⚖️ СПИСОК ШАГОВ ДЛЯ ③ БЕРЁТСЯ ИЗ ЖИВОГО ЖУРНАЛА (только чтение), а не снимком: снимок из
   девяти имён (31.08) протух через четверо суток — три шага 04.09 легли ПОСЛЕ него, хвост
   стенда ③ перестал быть пустым, и случай краснел не по своей причине (нашёл @COORD,
   приёмка карточки #509). Снимок лечили снимком побольше — и он протух так же.

КОНТРОЛЬНАЯ ПАРА — приёмка обязана краснеть на больном:
    --break slug   голова имени снова «6–8 цифр» ⇒ хвосты 008-/009- не сводятся
                   ПРОГНОЗ: 18 из 19, красный РОВНО ④ (три ложных пропажи из одиннадцати);
                   до карточки #804 — 11 из 12: семь встречных случая ⑩ поломка не задевает
    --break guard  вызов сверки набора выключен ⇒ дырка в середине снова не видна
                   ПРОГНОЗ: 10 из 19; зелёными остаются РОВНО ③ ⑨ ⑩ и семь встречных ⑩ — то
                   есть встречный на прежнюю защиту, «при отказе ничего не пишет» и контроль
                   живого (до карточки #804 — 3 из 12).
                   🩸 Первый мой прогноз здесь был «6 из 10, красные ② ⑤ ⑥ ⑧» и он НЕВЕРЕН:
                   я считала только случаи, ждущие ОТКАЗА, и забыла, что ① ④ ⑦ сверяют
                   ЧИСЛО ожидаемых шагов, а выключенная сверка отвечает нулём на всё.
                   Пересчитан ДО прогона и оставлен здесь надгробием: прогноз, который
                   подгоняют ПОСЛЕ, не проверяет ничего
    --break twin   двойники хвоста снова НЕ ожидаются (прежнее поведение) ⇒ дырка под
                   двойником снова невидима. ПРОГНОЗ: 17 из 19, красные РОВНО ⑪ ⑫
                   (до карточки #804 — 10 из 12)
                   (прогноз назван ДО прогона 04.09 22:16 UTC, сошёлся первым же прогоном)
                   🩸 А чистый прогон первым разом дал 10 из 12 — ⑪⑫ красные ПРИ ВЕРНОМ
                   поведении вехи: условие искало слово «исключены», а новая честная строка
                   вехи говорит «из сверки НЕ исключены». Проверка споткнулась о мой же
                   текст. ⚡ КЛАСС: условие «плохого слова нет» обязано искать ФРАЗУ ЦЕЛИКОМ,
                   иначе отрицание той же фразы красит исправное

Запуск:
    python <КОНТУР>/vnext-tools/bite-milestone-step-set.py
"""
import argparse
import hashlib
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths  # noqa: E402
import mezo_target  # noqa: E402 — испытуемое через общий выбор копии (карточка #682)

SCRIPTS = mezo_target.scripts_root()
LIVE_DB = mezo_paths.live_db()
# mezo_stand — из каталога самой приёмки, той же версии пакета (карточка #804: суд по своим следам
# есть только с неё; каталог scripts живого контура до установки выпуска — прежней). До этой правки —
# из SCRIPTS: тогда приёмка брала у помощника только то, что в обеих копиях одинаково.
import mezo_stand  # noqa: E402
sys.path.insert(0, str(SCRIPTS))

MILESTONE_V4 = "20260810-milestone-v4.py"
MILESTONE_V5 = "20260828-milestone-v5.py"

SLUG_INTACT = "_DATED = _re.compile(r'^(\\d+)-(.+)$')"
SLUG_BROKEN = "_DATED = _re.compile(r'^(\\d{6,8})-(.+)$')"
CHECK_CALL_INTACT = "step_set = milestone_step_set(conn, __file__, VERSION)"
CHECK_CALL_EMPTY = ("step_set = {'window': ('', ''), 'prev': None, 'expected': {},\n"
                "             'missing': [], 'orphan': [], 'ambiguous': []}")
# двойник хвоста ожидается под полным именем — эта строка и есть починка карточки #536
TWIN_INTACT = "expected[f[:-3]] = f"
TWIN_BROKEN = "pass  # ⟨порча twin: двойник не ожидается⟩"
STEP_REAL = "20260816-tool-leases.py"
STEP_TWIN = "20260821-tool-leases.py"

# Свои следы приёмки (карточка #804): версия и примечание строки журнала шагов, которую случай ⑥
# подсаживает на стенд. По ним ⑩ судит, не попала ли подсадка в живую базу; NEED — куда они сеются.
SEED_VERSION = "20260826-nothing-on-disk"
SEED_NOTE = "подсадка приёмки #509"
MARKS = (SEED_VERSION, SEED_NOTE)
NEED = ("schema_migrations",)
# Версии, которые стенды сняли у себя (удаление метки не несёт): по ним ⑩ судит «в живом журнале на месте».
REMOVED: set = set()

OK = FAIL = 0
SKIPPED: list[tuple[str, str]] = []


def case(name, ok, detail=""):
    global OK, FAIL
    print(("[ok]  " if ok else "[FAIL]"), name)
    if detail:
        print("       " + detail)
    OK, FAIL = OK + (1 if ok else 0), FAIL + (0 if ok else 1)


def case_skip(name, reason):
    SKIPPED.append((name, reason))
    print("⚪", name)
    print("       пропущен: не проверено: " + reason)


def fingerprint(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def journal_versions(db):
    """Версии журнала шагов базы — только чтение. Вернуть (множество, "") либо (None, причина)."""
    try:
        c = sqlite3.connect("file:" + Path(db).as_posix() + "?mode=ro", uri=True)
        try:
            return {v for (v,) in c.execute("SELECT version FROM schema_migrations")}, ""
        finally:
            c.close()
    except (sqlite3.Error, OSError) as e:
        return None, (type(e).__name__ + ": " + str(e))[:120]


def removed_verdict(before, after, removed):
    """Суд об удалениях ПО СВОЕМУ: каждая версия, которую стенды сняли у себя и которая была в журнале
    до прогона, после прогона в нём на месте. Три исхода: ("clean", [], "") · ("gone", [версии], "") ·
    ("unknown", [], причина). Новые строки журнала не судятся: их пишут и соседи."""
    for found, why in (before, after):
        if found is None:
            return "unknown", [], why
    gone = sorted(v for v in removed if v in before[0] and v not in after[0])
    return ("gone" if gone else "clean"), gone, ""


def removed_words(outcome, names, why):
    """Слова исхода removed_verdict() — у каждого свои, чтобы третий не читался как первый."""
    if outcome == "clean":
        return "все на месте"
    if outcome == "gone":
        return "ИСЧЕЗЛИ: " + ", ".join(names)
    return "НЕ ПРОВЕРЕНО: журнал не ответил (" + why + ")"


def line_with(output, word, otherwise="строки нет"):
    return next((s.strip() for s in output.splitlines() if word in s), otherwise)


def sandbox(label, remove_versions=(), remove_steps=(), remove_files=(), seed=(),
          duplicate=(), break_kind=None):
    """Копия базы + копия скриптов. Возвращает (корень, путь_к_базе, каталог_вех).

    удвоить — пары (файл, имя_копии): двойник хвоста в каталоге стенда (карточка #536).
    """
    root = mezo_stand.new(label)
    scripts_dir = root / "scripts"
    (scripts_dir / "migrations").mkdir(parents=True)
    shutil.copy2(SCRIPTS / "schema_journal.py", scripts_dir / "schema_journal.py")
    for f in sorted((SCRIPTS / "migrations").glob("*.py")):
        shutil.copy2(f, scripts_dir / "migrations" / f.name)
    for name in remove_files:
        (scripts_dir / "migrations" / name).unlink()
    for name, copy_name in duplicate:
        shutil.copy2(scripts_dir / "migrations" / name, scripts_dir / "migrations" / copy_name)

    if break_kind == "twin":
        p = scripts_dir / "schema_journal.py"
        t = p.read_text(encoding="utf-8")
        assert TWIN_INTACT in t, "нечего портить: строка ожидания двойника не найдена"
        p.write_text(t.replace(TWIN_INTACT, TWIN_BROKEN, 1), encoding="utf-8", newline="")
    if break_kind == "slug":
        p = scripts_dir / "schema_journal.py"
        t = p.read_text(encoding="utf-8")
        assert SLUG_INTACT in t, "нечего портить: строка свёртки не найдена"
        p.write_text(t.replace(SLUG_INTACT, SLUG_BROKEN, 1), encoding="utf-8", newline="")
    if break_kind == "guard":
        for name in (MILESTONE_V4, MILESTONE_V5):
            p = scripts_dir / "migrations" / name
            t = p.read_text(encoding="utf-8")
            assert CHECK_CALL_INTACT in t, "нечего портить: вызов сверки не найден"
            p.write_text(t.replace(CHECK_CALL_INTACT, CHECK_CALL_EMPTY, 1), encoding="utf-8", newline="")

    db_path = root / "mezosync.db"
    mezo_stand.snapshot_db(LIVE_DB, db_path)
    c = sqlite3.connect(db_path)
    # 🩸 07.09 (объявлена v6): снимая на копии отметку, снимаем и все ПОЗДНЕЙШИЕ — иначе
    # выборка версии считает «сверх отметки» от оставшейся поздней (v6) и отвечает 0,
    # веха v5 отказывает первой же защитой («объявлять нечего»), и все стенды красны
    # не по своей причине. Поздние — по ДАТЕ ФАЙЛА вехи в живом каталоге шагов.
    for v in list(remove_versions) + list(remove_steps) + later_milestones(remove_versions):
        c.execute("DELETE FROM schema_migrations WHERE version=?", (v,))
        REMOVED.add(v)
    for v in seed:
        c.execute("INSERT INTO schema_migrations(version, applied_at, note) VALUES(?,?,?)",
                  (v, "2026-08-26 00:00:00", SEED_NOTE))
    c.commit()
    c.close()
    return root, db_path, scripts_dir / "migrations"


def later_milestones(versions):
    """Отметки версий, чей файл вехи датирован ПОЗЖЕ самой поздней из снимаемых (только чтение)."""
    dates = {}
    for f in (SCRIPTS / "migrations").glob("*-milestone-v*.py"):
        m = re.match(r"^(\d{8})-milestone-(v\d+)\.py$", f.name)
        if m:
            dates[m.group(2)] = m.group(1)
    floor = max((dates.get(v, "") for v in versions), default="")
    return sorted(v for v, d in dates.items() if v not in versions and floor and d > floor)


def run(migrations_dir, milestone_file, flags=("--dry-run",)):
    r = subprocess.run([sys.executable, str(migrations_dir / milestone_file), *flags],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


# 🩸 Первая редакция перечисляла только СЕМЬ шагов окна v5 — и случай ③ покраснел
# не по своей причине: сверх отметки оставались ещё два шага от 30.08, которые лежат
# ПОЗЖЕ рубежа v5. Счётчик честно отвечал «2», прежняя защита молчала, и красное
# приходило от новой сверки — то есть случай судил не то, что называл.
# ⚡ Чтобы «пустой хвост» был правда пустым, убирать надо ВСЁ после предыдущего рубежа,
# а не только то, что укладывается в окно объявляемого.
# ⚰️ ЗДЕСЬ СТОЯЛ СНИМОК ИЗ ДЕВЯТИ ИМЁН (31.08) — и протух через четверо суток тем же
# классом: три шага 04.09 легли после него, хвост стенда ③ перестал быть пустым, случай
# краснел не по своей причине (нашёл @COORD приёмкой карточки #509 — записка #4722).
# Снимок лечили снимком побольше. Теперь список берётся ИЗ ЖИВОГО ЖУРНАЛА, только чтение:
# всё, что записано ПОСЛЕ рубежа-предшественника (по порядку записи, рубежи не в счёт).
def steps_after(after_version):
    c = sqlite3.connect("file:" + str(LIVE_DB) + "?mode=ro", uri=True)
    r = c.execute("SELECT rowid FROM schema_migrations WHERE version=?", (after_version,)).fetchone()
    assert r, "в живом журнале нет отметки версии " + after_version + " — стенд ③ строить не от чего"
    steps = [v for (v,) in c.execute(
        "SELECT version FROM schema_migrations WHERE rowid > ? AND version NOT GLOB 'v[0-9]*' "
        "ORDER BY rowid", (r[0],))]
    c.close()
    return steps


# 🩹 ДОГОН (карточка #667, приёмка пакета на пустом новом контуре): свежая выгрузка пакета
# начинает живой журнал ПРЯМО с вехи v5 (строка rowid=1) — более ранние вехи и шаги
# между ними в журнал не попали вовсе (сжаты в исходный снимок при сборке пакета, а не
# прочерчены по шагам). Случаи ①③⑪⑫ стоят на свойстве «предыдущая веха v5 — это v4» (окно
# «со времён v4», 7 шагов) — ровно так же, как они стояли бы на истории git, которой в
# свежей выгрузке тоже нет. Это не поломка механизма: отсутствует ИСТОРИЯ, а не её разбор.
def milestone_missing_reason(version: str) -> str | None:
    """None — веха version ЕСТЬ в живом журнале (только чтение): случаи, стоящие на окне
    «с этой вехи», меряют как раньше. Иначе — причина честного отказа мерить ИМЕННО
    эти случаи (а не всю приёмку): окно «с начала» вместо «с вехи version» — другое
    свойство, и числа/исключительность, названные в случаях ДО прогона, были бы о другом
    предмете, а не о том же самом, ослабленном."""
    c = sqlite3.connect("file:" + str(LIVE_DB) + "?mode=ro", uri=True)
    r = c.execute("SELECT 1 FROM schema_migrations WHERE version=?", (version,)).fetchone()
    c.close()
    if r:
        return None
    return (f"в живом журнале нет вехи {version} — свежая выгрузка пакета начинает журнал "
            f"позже, шагов между {version} и следующей вехой в нём нет (не сжато в снимок, "
            f"а не записано вовсе), и окно случая строить не от чего")


def main():
    ap = argparse.ArgumentParser(description="приёмка #509: веха сверяет НАБОР шагов")
    ap.add_argument("--break", "--порча", dest="break_kind", choices=["slug", "guard", "twin"], default=None,
                    help="контрольная пара: нарочно сломать и убедиться, что проверка проваливается")
    a = ap.parse_args()
    break_kind = a.break_kind

    # Живая база: вопрос о своих следах и список версий журнала — оба только на чтение (карточка #804).
    # Вопрос о следах — первое обращение к базе: не читается вовсе — «НЕ ПРОВЕРЕНО», код 2.
    traces_before = mezo_stand.first_traces(LIVE_DB, MARKS, NEED)
    journal_before = journal_versions(LIVE_DB)
    milestones_before = {milestone_name: fingerprint(SCRIPTS / "migrations" / milestone_name) for milestone_name in (MILESTONE_V4, MILESTONE_V5)}

    print("=" * 78)
    print("ПРИЁМКА #509 — веха сверяет НАБОР шагов, а не их число")
    print("живая база (только чтение): " + str(LIVE_DB))
    if break_kind:
        print("⚠️ КОНТРОЛЬНАЯ ПАРА: нарочная поломка «" + break_kind + "» — приёмка ОБЯЗАНА провалиться")
    print("=" * 78)

    # 🩹 ДОГОН (карточка #667): случаи ①③⑪⑫ стоят на окне «со времён v4» — на свежей
    # выгрузке пакета этой вехи в журнале нет (см. milestone_missing_reason). Проверено
    # ОДИН раз, до первого из них.
    v4_reason = milestone_missing_reason("v4")

    # ① полный набор
    if v4_reason is None:
        _, _, migrations_dir = sandbox("m509-a", remove_versions=["v5"], break_kind=break_kind)
        code1, output1 = run(migrations_dir, MILESTONE_V5)
        case("① полный набор проходит без возражений (v5: 7 из 7)",
               code1 == 0 and "набор полон" in output1 and "ожидается шагов 7" in output1,
               "код " + str(code1) + " · " + line_with(output1, "ожидается"))
    else:
        case_skip("① полный набор проходит без возражений (v5: 7 из 7)", v4_reason)

    # ② главный: две дырки в середине.
    # 🩹 ДОГОН (карточка #667): случай стоит на окне «со времён v4» ТАК ЖЕ, как ①③⑪⑫ —
    # без вехи v4 МЕХАНИЗМ переходит на окно «с начала», где отсутствуют ВСЕ шаги до v5
    # (не только два снятых здесь), и случай стал бы зелёным по ПОСТОРОННЕЙ причине
    # (красно ВСЕГДА, не из-за своей дырки) — ровно тот класс ошибки, ради которого
    # приёмка #538 ①-②③ судит РАЗНИЦУ, а не факт. db_b нужна случаю ⑨ — без неё и он
    # пропускается ниже.
    db_b = None
    if v4_reason is None:
        _, db_b, migrations_dir = sandbox("m509-b", remove_versions=["v5"],
                                remove_steps=["20260816-tool-leases",
                                             "20260822-sync-backoff-bridge-mtime"],
                                break_kind=break_kind)
        code2, output2 = run(migrations_dir, MILESTONE_V5)
        named_1 = "20260816-tool-leases.py" in output2
        named_2 = "20260822-sync-backoff-bridge-mtime.py" in output2
        case("② дырка В СЕРЕДИНЕ: отказ, и названы ОБА пропавших шага",
               code2 != 0 and named_1 and named_2 and "не хватает шагов" in output2,
               "код " + str(code2) + " · назван первый: " + str(named_1)
               + " · назван второй: " + str(named_2))
    else:
        case_skip("② дырка В СЕРЕДИНЕ: отказ, и названы ОБА пропавших шага", v4_reason)

    # ③ встречный: пустой хвост ловится прежней защитой
    if v4_reason is None:
        _, _, migrations_dir = sandbox("m509-c", remove_versions=["v5"], remove_steps=steps_after("v4"), break_kind=break_kind)
        code3, output3 = run(migrations_dir, MILESTONE_V5)
        case("③ ВСТРЕЧНЫЙ: пустой ХВОСТ по-прежнему ловит прежняя защита (счётчик)",
               code3 != 0 and "сверх отметки ноль шагов" in output3,
               "код " + str(code3) + " · причина: "
               + ("счётчик" if "сверх отметки ноль шагов" in output3 else "НЕ счётчик"))
    else:
        case_skip("③ ВСТРЕЧНЫЙ: пустой ХВОСТ по-прежнему ловит прежняя защита (счётчик)", v4_reason)

    # ④ окно «с начала»: порядковые имена не считаются пропажей.
    # 🩹 ДОГОН (карточка #667): замер показал, что «с начала» на свежей выгрузке — ТОЖЕ не
    # окно «с начала проекта», а окно «с начала СЖАТОГО журнала» (он начинается вехой v5,
    # а не вехой v1): реальных файлов-шагов ДО v5 в журнале нет НИ ОДНОГО, и случай № 4
    # красился бы «не хватает 11 из 11» — не о своём предмете (008-/009- по хвосту), а о
    # сжатой истории целиком. v4_reason — надёжная примета ОБОИХ: нет вехи v4 ⇔ журнал
    # начат позже самого раннего из используемых здесь окон.
    code5 = output5 = None
    db_f = None
    if v4_reason is None:
        _, _, migrations_dir = sandbox("m509-d", remove_versions=["v4", "v5"], break_kind=break_kind)
        code4, output4 = run(migrations_dir, MILESTONE_V4)
        case("④ ВСТРЕЧНЫЙ ложным находкам: 008-/009- сведены по хвосту, 11 из 11",
               code4 == 0 and "набор полон" in output4 and "ожидается шагов 11" in output4,
               "код " + str(code4) + " · " + line_with(output4, "ожидается"))

        # ⑤ различение внутри ④
        _, _, migrations_dir = sandbox("m509-e", remove_versions=["v4", "v5"],
                           remove_steps=["009-role-rights"], break_kind=break_kind)
        code5, output5 = run(migrations_dir, MILESTONE_V4)
        case("⑤ различает: убрана запись 009-role-rights ⇒ отказ ПОИМЁННО",
               code5 != 0 and "20260808-role-rights.py" in output5,
               "код " + str(code5) + " · имя в тексте: " + str("20260808-role-rights.py" in output5))

        # ⑥ запись без файла — замечание, не отказ
        _, db_f, migrations_dir = sandbox("m509-f", remove_versions=["v5"],
                           seed=[SEED_VERSION], break_kind=break_kind)
        code6, output6 = run(migrations_dir, MILESTONE_V5)
        case("⑥ запись в журнале БЕЗ файла — ЗАМЕЧАНИЕ, не отказ",
               code6 == 0 and SEED_VERSION in output6
               and "файла в каталоге нет" in output6,
               "код " + str(code6) + " · замечание напечатано: "
               + str("файла в каталоге нет" in output6))

        # ⑦ файл убран, запись цела — проверка его не требует
        _, _, migrations_dir = sandbox("m509-g", remove_versions=["v5"],
                           remove_files=["20260816-tool-leases.py"], break_kind=break_kind)
        code7, output7 = run(migrations_dir, MILESTONE_V5)
        case("⑦ предел вслух: файла нет в каталоге ⇒ шаг не требуется (6 из 6)",
               code7 == 0 and "ожидается шагов 6" in output7,
               "код " + str(code7) + " · " + line_with(output7, "ожидается"))

        # ⑧ отказ ⑤ пришёл от СВОЕГО сторожа
        case("⑧ отказ ⑤ имеет СВОЮ причину: слов прежней защиты в нём нет",
               code5 != 0 and "сверх отметки ноль шагов" not in output5,
               "в тексте отказа ⑤ "
               + ("нет" if "сверх отметки ноль шагов" not in output5 else "ЕСТЬ")
               + " слов счётчика")
    else:
        case_skip("④ ВСТРЕЧНЫЙ ложным находкам: 008-/009- сведены по хвосту, 11 из 11", v4_reason)
        case_skip("⑤ различает: убрана запись 009-role-rights ⇒ отказ ПОИМЁННО", v4_reason)
        case_skip("⑥ запись в журнале БЕЗ файла — ЗАМЕЧАНИЕ, не отказ", v4_reason)
        case_skip("⑦ предел вслух: файла нет в каталоге ⇒ шаг не требуется (6 из 6)", v4_reason)
        case_skip("⑧ отказ ⑤ имеет СВОЮ причину: слов прежней защиты в нём нет", v4_reason)

    # ⑨ при отказе веха ничего не пишет (стои́т на db_b случая ②: без него и сам пропущен)
    if db_b is not None:
        c = sqlite3.connect("file:" + str(db_b) + "?mode=ro", uri=True)
        found = c.execute("SELECT 1 FROM schema_migrations WHERE version='v5'").fetchone()
        c.close()
        case("⑨ при отказе веха НИЧЕГО не записала: отметки версии v5 в стенде ② нет",
               found is None, "запись v5 " + ("отсутствует" if found is None else "ПОЯВИЛАСЬ"))
    else:
        case_skip("⑨ при отказе веха НИЧЕГО не записала: отметки версии v5 в стенде ② нет", v4_reason)

    # ⑪ 🎯 двойник хвоста + убранная запись настоящего шага (карточка #536, стенд ⓑ)
    if v4_reason is None:
        _, _, migrations_dir = sandbox("m536-b", remove_versions=["v5"],
                           remove_steps=[STEP_REAL[:-3]],
                           duplicate=[(STEP_REAL, STEP_TWIN)], break_kind=break_kind)
        code11, output11 = run(migrations_dir, MILESTONE_V5)
        case("⑪ ДВОЙНИК ХВОСТА не прячет дырку: отказ, названы ОБА файла, слова «исключены» нет",
               code11 != 0 and "не хватает шагов" in output11
               and STEP_REAL in output11 and STEP_TWIN in output11
               and "из сверки исключены" not in output11,
               "код " + str(code11) + " · " + line_with(output11, "ожидается")
               + " · настоящий назван: " + str(STEP_REAL in output11)
               + " · двойник назван: " + str(STEP_TWIN in output11))
    else:
        case_skip("⑪ ДВОЙНИК ХВОСТА не прячет дырку: отказ, названы ОБА файла, слова «исключены» нет",
                  v4_reason)

    # ⑫ встречный: двойник при ЦЕЛОЙ записи (стенд ⓔ). Числа «ожидается 8» и
    # исключительность (красен РОВНО двойник) считаны ОТ ОКНА «со времён v4» — на
    # пустом окне «с начала» они были бы о другом предмете (см. v4_reason).
    if v4_reason is None:
        _, _, migrations_dir = sandbox("m536-e", remove_versions=["v5"],
                           duplicate=[(STEP_REAL, STEP_TWIN)], break_kind=break_kind)
        code12, output12 = run(migrations_dir, MILESTONE_V5)
        red12 = [s.strip() for s in output12.splitlines() if s.strip().startswith("🔴")]
        case("⑫ ВСТРЕЧНЫЙ: двойник при целой записи — «файла нет» НЕ печатается, ожидается 8, "
               "провален РОВНО двойник",
               code12 != 0 and "файла в каталоге нет" not in output12
               and "из сверки исключены" not in output12 and "ожидается шагов 8" in output12
               and red12 == ["🔴 " + STEP_TWIN],
               "код " + str(code12) + " · " + line_with(output12, "ожидается")
               + " · с ошибкой: " + (", ".join(red12) or "нет")
               + " · «файла нет»: " + str("файла в каталоге нет" in output12))
    else:
        case_skip("⑫ ВСТРЕЧНЫЙ: двойник при целой записи — «файла нет» НЕ печатается, ожидается 8, "
               "провален РОВНО двойник", v4_reason)

    # ⑩ контроль: живое не тронуто — живая база судится ПО СВОЕМУ (карточка #804): подсадка — своими
    # следами поимённо, удаления — «снятая у себя версия в живом журнале на месте». Размер и отпечаток
    # файла базы не судятся: их меняет любая честная запись соседа за время прогона.
    milestones_after = {milestone_name: fingerprint(SCRIPTS / "migrations" / milestone_name) for milestone_name in (MILESTONE_V4, MILESTONE_V5)}
    files_same = milestones_before == milestones_after
    o_t, names_t, why_t = mezo_stand.traces_verdict(traces_before, mezo_stand.ask_traces(LIVE_DB, MARKS, NEED))
    o_r, gone_r, why_r = removed_verdict(journal_before, journal_versions(LIVE_DB), REMOVED)
    said = ("база — способ: по своим следам — " + mezo_stand.traces_words(o_t, names_t, why_t)
            + " · снятые на стендах версии (" + str(len(REMOVED)) + ") в живом журнале: "
            + removed_words(o_r, gone_r, why_r)
            + " · вехи " + ("целы" if files_same else "ИЗМЕНИЛИСЬ"))
    title10 = "⑩ контроль: живая база и живые вехи не изменились"
    if o_t == "traces" or o_r == "gone" or not files_same:
        case(title10, False, said)
    elif "unknown" in (o_t, o_r):
        case_skip(title10, said + "; «не тронута» НЕ утверждается")
    else:
        case(title10, True, said)

    # ⑩-а/б/в/г ВСТРЕЧНЫЕ к суду по следам: тот же суд на подставной базе своего стенда — чужая запись,
    # свои следы по одному, база недоступна; и оба пробных имени на стенде случая ⑥ находятся.
    judge_db = mezo_stand.empty_db(LIVE_DB, mezo_stand.new("m509-judge") / "judge.db")
    step = "INSERT INTO schema_migrations(version, applied_at, note) VALUES(?,?,?)"
    for letter, title, ok, detail in mezo_stand.traces_counter_cases(
            judge_db, MARKS, NEED,
            foreign=[(step, ("20991231-neighbour-step", "2026-01-01 00:00:00", "шаг соседа"))],
            own=[("версия", step, (SEED_VERSION, "2026-08-26 00:00:00", "примечание без пробного имени"),
                  {"schema_migrations.version"}),
                 ("примечание", step, ("20991231-other-version", "2026-08-26 00:00:00", SEED_NOTE),
                  {"schema_migrations.version", "schema_migrations.note"})],
            planted=db_f):
        case("⑩-" + letter + " " + title, ok, detail)
    if db_f is None:
        case_skip("⑩-г пробные имена на стенде находятся все — вопрос к живой базе не слеп", v4_reason)

    # ⑩-д/е/ж ВСТРЕЧНЫЕ к суду об удалениях — на той же подставной базе (её журнал шагов скопирован
    # с живого): новый шаг соседа, пропавшая версия, журнал недоступен.
    judge_before = journal_versions(judge_db)
    sample = sorted(judge_before[0] or ())[:2]
    c = sqlite3.connect(str(judge_db))
    c.execute(step, ("20991231-second-neighbour-step", "2026-01-01 00:00:00", "шаг соседа"))
    c.commit()
    with_neighbour = removed_verdict(judge_before, journal_versions(judge_db), sample)
    for v in sample[:1]:
        c.execute("DELETE FROM schema_migrations WHERE version=?", (v,))
    c.commit()
    c.close()
    with_gone = removed_verdict(judge_before, journal_versions(judge_db), sample)
    blind = {name: removed_verdict(judge_before, journal_versions(judge_db.with_name(name)), sample)
             for name in ("no-such-base.db", "broken-base.db", "empty-base.db")}
    case("⑩-д суд об удалениях: новый шаг соседа в «живом» журнале случай НЕ роняет",
           len(sample) == 2 and with_neighbour[0] == "clean",
           "версий в выборке " + str(len(sample)) + "; суд: " + removed_words(*with_neighbour))
    case("⑩-е суд об удалениях: снятая у себя версия, пропавшая из «живого» журнала, случай РОНЯЕТ и названа",
           len(sample) == 2 and with_gone[0] == "gone" and with_gone[1] == sample[:1],
           "суд: " + removed_words(*with_gone))
    case("⑩-ж суд об удалениях: журнал недоступен — третий исход «НЕ ПРОВЕРЕНО», не «все на месте»",
           all(r[0] == "unknown" and "НЕ ПРОВЕРЕНО" in removed_words(*r) for r in blind.values())
           and "НЕ ПРОВЕРЕНО" not in removed_words("clean", [], ""),
           "исходы: " + ", ".join(k + "→" + v[0] for k, v in blind.items()))

    print("=" * 78)
    print("ИТОГ: " + str(OK) + " из " + str(OK + FAIL)
          + (" · пропущено " + str(len(SKIPPED)) if SKIPPED else ""))
    if break_kind:
        print("⚠️ это был прогон с нарочной поломкой «" + break_kind + "» — провал здесь ОЖИДАЕТСЯ")
    # ⚖️ ТРИ ИСХОДА (карточка #667, правило свода acceptance-isolated-from-live): настоящий
    # провал (FAIL>0) перевешивает любые «не проверено»; иначе, если что-то честно пропущено —
    # код 2, а не ложный ноль; иначе — 0.
    if FAIL != 0:
        code = 1
    elif SKIPPED:
        print("⚪ не проверено " + str(len(SKIPPED)) + " из " + str(OK + FAIL + len(SKIPPED))
              + " (проверенных " + str(OK + FAIL) + " — отказов среди них нет): "
              + " · ".join(name for name, _ in SKIPPED))
        # Пропуск при принятом вердикте — не отказ мерить: стенды убираются (карточка #729).
        # Через getattr: часть приёмок берёт mezo_stand из УСТАНОВЛЕННОГО каталога контура
        # (mezo_paths.live_scripts), и до установки он там прежний — прямой вызов ронял
        # приёмку на AttributeError (поймано прогоном 13.11). Прежний помощник сохранит
        # стенд по-старому, и об этом сказано СТРОКОЙ, а не молчанием.
        declare_skips = getattr(mezo_stand, "accepted_with_skips", None)
        if declare_skips is None:
            print("⚠️ mezo_stand испытуемого каталога старше этой приёмки: объявления "
                  "о пропуске в нём нет — стенды останутся как при отказе мерить "
                  "(карточка #729)")
        else:
            declare_skips()
        code = 2
    else:
        code = 0
    return mezo_stand.finish(code)


if __name__ == "__main__":
    sys.exit(main())
