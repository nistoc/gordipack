# -*- coding: utf-8 -*-
r"""
bite-correction-target.py — приёмка карточки #520: гашение по поправке различает
ИСПРАВЛЕНИЕ записки от ССЫЛКИ на неё как на пример или носитель поправки.

🔴 ПОВОД. Гашение считало поправкой любую строку, где сошлись три приметы: слово
поправки, тема времени и «#N». Но строка, которая ЕСТЬ поправка, всё-таки может
называть номер, который не исправляют:
    «ПОПРАВКА К #3055 … Это ВТОРОЙ раз за смену (первый — #2958)»
Исправляется #3055; #2958 назван ПРИМЕРОМ — и гас вместе с ним, будучи живым дефектом.
Формула @COORD: механизм судит по словам О ПРЕДМЕТЕ, а не по предмету.

📏 МАТЕРИАЛ ЗАСТИГНУТ ДО ПРАВКИ (замер @TAXO 04.09 22:50 UTC, записка #4747; перемерен
05.09 03:12) — в этом весь смысл: после правки такого «до» уже не изготовить.
    213 гашений всего · ДЕЙСТВУЮЩИХ (жертва впрямь дефектна) 19 = 4 ложных + 15 настоящих

⛔ ДВЕ ДОГАДКИ, ОТВЕРГНУТЫЕ ЗАМЕРОМ, а не вкусом — обе стоят случаями ниже:
    по тегу ... у ДВУХ ложных из четырёх тега `correction` нет вовсе
    по слову .. слово «поправка» стои́т во ВСЕХ ложных и во ВСЕХ настоящих

СЛУЧАИ
  ① 🎯 ГЛАВНЫЙ: четыре ложных носителя — роль «ссылка», ПОИМЁННО и с причиной каждый
  ② ВСТРЕЧНЫЙ, ВЗЯТЫЙ ПЕРВЫМ (критерий @PROTO): пятнадцать настоящих поправок — роль
     «исправляемое», все до единой. Пропала хоть одна ⇒ починка сломала то, ради чего
     механизм есть. Без ② случай ① прошёл бы у решения «не гасить никогда»
  ③ ЖИВОЙ МЕХАНИЗМ, а не только признак: corrected_ids на живой ленте (только чтение)
     не гасит НИ ОДНОГО из четырёх и гасит ВСЕ пятнадцать
  ④ ВСТРЕЧНЫЙ С ДРУГИМ ОПРЕДЕЛЕНИЕМ ПРЕДМЕТА — формы, которых в материале НЕТ ВОВСЕ
     (правило counter-case-own-definition: второй прогон на том же материале встречным
     не является). Пять выдуманных строк, каждая проверяет свою грань
  ⑤ ПЕРЕЧИСЛЕНИЕ: «#A и #B» — второй номер наследует роль первого, в обе стороны
  ⑥ контроль: живая база не открывалась на запись. Суд — ПО СВОЕМУ СОЕДИНЕНИЮ (карточка #804):
     приёмка ничего не сеет, пробных имён у неё нет, а всё её обращение к живой базе идёт через одно
     соединение. Судится оно само: база отказывает ему в записи (проба «DELETE … WHERE 0» — ни одной
     строки; соединению «только чтение» отказ приходит до захвата права записи) и через него не
     изменено ни строки. Размер и час записи файла печатаются справкой, а не судят: их меняет любая
     честная запись соседей за время прогона, а при журнале WAL своя запись их может и не изменить.
     Встречные на СВОЕЙ подставной базе: ⑥-а чужая запись случай НЕ роняет · ⑥-б своя запись через
     соединение роняет и названа числом строк · ⑥-в база недоступна — третий исход «не проверено»,
     код выхода 2

КОНТРОЛЬНАЯ ПАРА — приёмка обязана проваливаться на больном. ПРОГНОЗЫ НАЗВАНЫ ДО ПРОГОНА:
    --break target   вызов различителя выключен ⇒ гашение снова «по словам»
                     ПРОГНОЗ: провалятся ① ③ ④ ⑤ (2 из 6). ② проходит по построению: настоящие
                     гаснут и без различителя, он их не трогает — потому ② и не годится
                     в судьи починки, для этого стоя́т ① и ③
    --break svyazka  словарь связок отождествления пуст ⇒ «поправка — записка #N»,
                     «поправка была запиской #N», «первый — #N» снова не различаются
                     ПРОГНОЗ: провалятся ① ③ ④ ⑤; ② ⑥ проходят. #2388 остаётся распознанным —
                     его ловит правило тире СПРАВА, а не связка слева
    --break tire     правило «номер-подлежащее + характеристика через тире» снято
                     ПРОГНОЗ: провалятся ① ③; ② ④ ⑤ ⑥ проходят. Провал даёт РОВНО #2388
    --break state    суд ⑥ возвращён к разнице состояния файла (размер и час записи до и после)
                     ПРОГНОЗ: проваливается РОВНО ⑥-а — чужая запись меняет файл; остальные проходят

⚖️ ГРАНИЦА, НАЗВАННАЯ ВСЛУХ (критерий @PROTO: «три носителя — мало для закона»).
   НЕ ПРОВЕРЕНО и признаётся долгом:
     · формы без слова-носителя и без предлога: «#N: неверно», «см. #N — там час не тот»;
     · поправка, где жертва названа ТОЛЬКО в соседней строке (единица суждения — строка);
     · английские связки и иные языки;
     · строка, где ОДИН и тот же номер стои́т дважды в разных ролях.
   Сомневаешься — считай исправляемым: ложное гашение прячет живой дефект, лишнее
   суждение лишь объявляет его ошибкой.

═══ ДОГОН (карточка #667, приёмка пакета на пустом новом контуре) ═══
Случаи ①②③ стоят на ИМЕННО ЭТОМ снимке живой ленты, снятом ДО правки 04-05.09 — ровно
то, что докстрока называет «материал, который после правки уже не изготовить». Свежая
выгрузка пакета несёт ПУСТУЮ ленту (messages пуста по построению, не по чьей-то вине),
и ни один из 19 номеров в ней не найдётся — это тот же класс, что и отсутствующая
история git: реконструировать их фикстурой значило бы судить ВЫДУМАННУЮ историю, а не
проверить механизм на реальной. ⇒ при ПОЛНОМ отсутствии материала (все 19 номеров сразу)
①②③ честно пропускаются; ④⑤⑥ — свои, самодостаточные (готовые строки/контроль) — мерятся
как прежде на любом контуре. Частичная пропажа (материал живого контура подвинулся, но не
весь) по-прежнему даёт провал по имени — это не пустота пакета, а повод присмотреться.

═══ ИСТОЧНИК ПОПРАВОК (карточка #693) ═══
Поправки берутся из вида `messages_all` (лента + архив) — тем же источником, что гашение
в guard-phoenix-time.py. 10.10 старые записки ушли в архив (карточка #538), и приёмка, читавшая
одну таблицу `messages`, на живом Atlas нашла 4 повода из 19 и объяснила пропуск «пустой лентой
свежей выгрузки» — словами о чужом контуре. Случай ⑦ сверяет источники напрямую: каждое
гашение механизма (guard-phoenix-time.corrected_ids) обязано быть видно приёмке. Нарочная
поломка `--break source` возвращает старый источник — ⑦ обязан провалиться на любом контуре,
где у механизма есть хоть одно гашение из архива (на живом Atlas с 10.10 — все).
Слова пропуска теперь различают два случая: свежий контур (самая поздняя запись раньше первого
нужного номера) и контур постарше, где поправок к этим номерам нет вовсе.
"""
import argparse
import importlib.util
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mention          # noqa: E402
import mezo_paths       # noqa: E402
import mezo_stand       # noqa: E402 — уборка временного каталога и код выхода с третьим исходом

LIVE_DB = Path(str(mezo_paths.live_db()))

# ── МАТЕРИАЛ. Номера — из живой ленты; строки берутся ОТТУДА ЖЕ по номеру поправки,
#    а не переписаны сюда руками: переписанная строка судила бы мою копию, а не ленту.
FALSE_CARRIERS = {
    2388: (4622, "разбор примера: «записка #2388 … — НАСТОЯЩИЙ дефект»"),
    2958: (3056, "пример внутри честной поправки о ДРУГОЙ записке: «(первый — #2958)»"),
    3626: (3858, "жертва — САМА поправка: «поправка была запиской #3626»"),
    4078: (4086, "указание, где лежит поправка: «(поправка — записка #4078)»"),
}
REAL_CORRECTIONS = [2562, 3055, 3182, 3419, 3427, 3430, 3756, 3770, 3836, 3856, 3885,
                    4076, 4112, 4270, 4747]

# ── ④ ВСТРЕЧНЫЕ С ДРУГИМ ОПРЕДЕЛЕНИЕМ ПРЕДМЕТА: строк такого вида в ленте НЕТ,
#    и потому признак на них не настраивался. (строка, номер, ожидаемая роль, зачем)
FABRICATED = [
    ("🩸 Поправка к записке #9001: час 10:00 UTC неверен, читайте 08:00 UTC",
     9001, "исправляемое", "обычная форма с иным номером — признак не привязан к материалу"),
    ("⚡ этот класс я уже разбирал: образцом была записка #9002 — местное под UTC",
     9002, "ссылка", "связка «была» при ДРУГОМ слове-поводе (образцом, не поправка)"),
    ("📌 поправка вышла позже — это записка #9003, ищите там верный час 12:00 UTC",
     9003, "ссылка", "связка «это» — форма, которой в живом материале нет"),
    ("⛔ метки времени в моих записках #9004 и #9005 и #9006 на два часа вперёд",
     9006, "исправляемое", "перечисление из ТРЁХ (в материале только из двух)"),
    ("🪤 в записке #9007 — НАСТОЯЩИЙ дефект, час 09:00 UTC под буквами UTC",
     9007, "исправляемое", "тире справа, НО предлог в слева — предлог обязан побеждать"),
]

OK = FAIL = 0
SKIPPED: list[tuple[str, str]] = []


def case(name, ok, detail):
    """Печатает ВЕРДИКТ РЯДОМ С ДАННЫМИ: число без данных однажды соврало мне в приёмке
    карточки #532 (подменено 14 из 14 при нуле подмен), и спасла именно печать тела."""
    global OK, FAIL
    if ok:
        OK += 1
        print("✅ " + name + "\n     " + detail)
    else:
        FAIL += 1
        print("🔴 " + name + "\n     " + detail)


def case_skip(name, reason):
    SKIPPED.append((name, reason))
    print("⚪ " + name + "\n     пропущен: не проверено: " + reason)


def open_feed(path, mode="ro"):
    """Единственное место, где приёмка открывает базу. Живую — только на чтение; «rw» берёт один
    встречный случай ⑥-б, и только для СВОЕЙ подставной базы."""
    return sqlite3.connect("file:" + str(path) + "?mode=" + mode, uri=True)


def file_state(path):
    """Размер и час записи файла — прежний признак случая ⑥. Теперь справка и нарочная поломка «state»."""
    st = Path(path).stat()
    return st.st_size, st.st_mtime_ns


# Проба записи: ни одной строки не трогает. Соединению «только чтение» база отказывает в ней ещё до
# захвата права записи; соединение на запись берёт это право и тут же отдаёт его откатом.
WRITE_PROBE = "DELETE FROM messages WHERE 0"


def own_writes(con):
    """Суд случая ⑥ по СВОЕМУ соединению (карточка #804) → (исход, слова).

    «clean»   — база отказала соединению в записи, и через него не изменено ни строки;
    «traces»  — свой след: соединение приняло пробу записи либо через него уже писали — число
                изменённых строк названо;
    «unknown» — спросить не удалось; «следов нет» при этом НЕ утверждается.
    Чужие записи в ту же базу на исход не влияют: счёт строк и право записи у каждого соединения свои.
    """
    try:
        changed, pending = con.total_changes, con.in_transaction
    except sqlite3.Error as e:
        return "unknown", "соединение не отвечает (" + str(e) + ")"
    if pending:
        return "traces", ("через соединение приёмки идёт незавершённая запись; изменено через него строк: "
                          + str(changed))
    try:
        con.execute(WRITE_PROBE)
    except sqlite3.Error as e:
        refused = (getattr(e, "sqlite_errorname", "") == "SQLITE_READONLY"
                   or "readonly" in str(e).lower())
        try:
            con.rollback()
        except sqlite3.Error:
            pass
        if not refused:
            return "unknown", "проба записи не дала ответа (" + str(e) + ")"
        if changed:
            return "traces", ("изменено через него строк: " + str(changed)
                              + " (сейчас база в записи отказывает)")
        return "clean", "база отказала соединению в записи («" + str(e) + "»), изменено через него строк: 0"
    con.rollback()
    return "traces", ("соединение открыто НА ЗАПИСЬ: база приняла пробу записи (ни одной строки, откат); "
                      "изменено через него строк: " + str(changed))


def untouched(con, path, before, break_kind=None):
    """Суд случая ⑥ и его встречных. Нарочная поломка «state» возвращает прежний суд — разницу
    состояния файла «до и после»; его проваливает любая чужая запись."""
    if break_kind != "state":
        return own_writes(con)
    try:
        after = file_state(path)
    except OSError as e:
        return "unknown", "файл базы недоступен (" + type(e).__name__ + ")"
    if before is None:
        return "unknown", "состояние «до» не снято"
    if before == after:
        return "clean", "поломка «state»: размер и час записи файла совпали"
    return "traces", "поломка «state»: размер и час записи файла ИЗМЕНИЛИСЬ"


def counter_cases(break_kind):
    """⑥-а/б/в — тот же суд на СВОЕЙ подставной базе: чужая запись, своя запись, база недоступна.
    База живёт во временном каталоге прогона; живая база здесь не открывается вовсе."""
    tmp = Path(tempfile.mkdtemp(prefix="bite-correction-target-"))
    side = tmp / "judge.db"
    opened = []
    try:
        neighbour = sqlite3.connect(str(side))
        opened.append(neighbour)
        neighbour.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, body_md TEXT)")
        neighbour.execute("INSERT INTO messages (body_md) VALUES ('первая записка подставной базы')")
        neighbour.commit()

        # ⑥-а: соединение приёмки «только чтение» открыто, сосед в это время пишет в ту же базу
        before = file_state(side)
        ro = open_feed(side)
        opened.append(ro)
        rows_before = ro.execute("SELECT count(*) FROM messages").fetchone()[0]
        neighbour.execute("INSERT INTO messages (body_md) VALUES (?)",
                          ("чужая записка за время прогона " * 600,))
        neighbour.commit()
        rows_after = ro.execute("SELECT count(*) FROM messages").fetchone()[0]
        outcome, said = untouched(ro, side, before, break_kind)
        ro.close()
        case("⑥-а ВСТРЕЧНЫЙ: чужая запись за время прогона случай НЕ роняет",
             outcome == "clean" and rows_after == rows_before + 1,
             "сосед дописал записку: соединение приёмки видит строк " + str(rows_before) + " → "
             + str(rows_after) + " · суд: " + said)

        # ⑥-б: так выглядела бы утечка — то же открытие, но на запись, и одна своя строка через него
        before = file_state(side)
        rw = open_feed(side, mode="rw")
        opened.append(rw)
        rw.execute("INSERT INTO messages (body_md) VALUES (?)", ("своя записка через соединение " * 600,))
        rw.commit()
        outcome, said = untouched(rw, side, before, break_kind)
        rw.close()
        named = break_kind == "state" or "строк: 1" in said
        case("⑥-б ВСТРЕЧНЫЙ: своя запись через соединение роняет и названа числом строк",
             outcome == "traces" and named, "суд: " + said)

        # ⑥-в: база недоступна — соединение закрыто, файла нет: третий исход и свой код выхода
        outcome, said = untouched(ro, tmp / "absent.db", None, break_kind)
        case("⑥-в ВСТРЕЧНЫЙ: база недоступна — «не проверено» и код выхода 2, а не «следов нет»",
             outcome == "unknown" and mezo_stand.exit_code3(0, 1) == 2 and mezo_stand.exit_code3(1, 1) == 1,
             "суд: " + said + " · код выхода при одном непроверенном случае: "
             + str(mezo_stand.exit_code3(0, 1)))
    finally:
        for con in opened:
            try:
                con.close()
            except sqlite3.Error:
                pass
        mezo_stand.remove_tree(tmp)


def feed_source(con, break_kind=None):
    """Источник поправок: вид ленты с архивом, как у гашения; без вида — таблица.
    Поломка «source» возвращает таблицу и на базе С видом (карточка #693)."""
    has_view = con.execute("SELECT 1 FROM sqlite_master WHERE type='view' "
                           "AND name='messages_all'").fetchone() is not None
    return "messages_all" if has_view and break_kind != "source" else "messages"


def reasons_from_feed(con, source="messages_all"):
    """{жертва: (поправка, строка)} — ПЕРВАЯ строка-повод, ровно как её видит гашение."""
    spec = importlib.util.spec_from_file_location(
        "gpt", str(Path(__file__).resolve().parent / "guard-phoenix-time.py"))
    gpt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gpt)
    out = {}
    for mid, tags, body in con.execute(
            "SELECT id, COALESCE(tags,''), COALESCE(body_md,'') FROM " + source + " ORDER BY id"):
        tagged = "correction" in tags
        for line in (body or "").splitlines():
            refs = gpt.REFS.findall(line)
            if not refs:
                continue
            if ((tagged or mention.is_mention(line, kinds=("correction",)))
                    and gpt.ABOUT_TIME.search(line)):
                for r in refs:
                    n = int(r)
                    if n < mid:
                        out.setdefault(n, (mid, line.strip()))
    return out, gpt


def classify_role(line, n, break_kind):
    """Различитель — с нарочными поломками, каждая гасит СВОЮ половину признака."""
    if break_kind == "target":
        return "исправляемое", "поломка: различитель выключен"
    if break_kind == "svyazka":
        saved = mention.СВЯЗКА_ОТОЖДЕСТВЛЕНИЯ
        mention.СВЯЗКА_ОТОЖДЕСТВЛЕНИЯ = r"(?!x)x"      # не совпадает ни с чем
        try:
            return mention.fix_target(line, n)
        finally:
            mention.СВЯЗКА_ОТОЖДЕСТВЛЕНИЯ = saved
    if break_kind == "tire":
        r, reason = mention.fix_target(line, n)
        if r == "ссылка" and "тире" in reason:
            return "исправляемое", "поломка: правило тире снято"
        return r, reason
    return mention.fix_target(line, n)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--break", dest="break_kind", choices=["target", "svyazka", "tire", "source", "state"],
                    help="нарочная поломка: приёмка ОБЯЗАНА провалиться")
    break_kind = ap.parse_args().break_kind
    if break_kind:
        print("⚠️ ПРОГОН С НАРОЧНОЙ ПОЛОМКОЙ «" + break_kind + "» — провал ОЖИДАЕТСЯ\n")

    # Живая база недоступна — читать нечего: третий исход своим кодом выхода, а не разбор ошибки
    # (карточка #804). Пустой файл библиотека открывает как базу без таблиц — он недоступен так же,
    # как файл-не-база: до правки по возврату приёмки на нём была трассировка «нет таблицы», код 1.
    try:
        live_before = file_state(LIVE_DB)
        con = open_feed(LIVE_DB)
        if not con.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]:
            con.close()
            raise sqlite3.DatabaseError("в файле нет ни одной таблицы: он пуст либо это база без схемы")
    except (OSError, sqlite3.Error) as e:
        print("⚪ НЕ ПРОВЕРЕНО: живая база недоступна (" + type(e).__name__ + ": " + str(e) + ") — "
              "читать нечего, ни один случай не судился; код выхода 2, а не «прошла»")
        return 2
    source = feed_source(con, break_kind)
    reasons, gpt = reasons_from_feed(con, source)
    newest = con.execute("SELECT COALESCE(MAX(id), 0) FROM " + source).fetchone()[0]
    print("⚖️ поправки берутся из «" + source + "»"
          + (" — НАРОЧНО мимо архива (поломка source)" if break_kind == "source" else "")
          + " · самая поздняя запись #" + str(newest) + "\n")

    # 🩹 ДОГОН (карточка #667): ①②③ стоят на СНИМКЕ живой ленты «до правки» — на пустой
    # ленте свежей выгрузки пакета НИ ОДИН из 19 номеров не найдётся вовсе, и это не
    # поломка механизма, а отсутствие ИСТОРИИ (тот же класс, что «нет рубежа git»).
    # Полная пропажа — честный «не проверено»; частичная (материал живого контура
    # подвинулся) — по-прежнему красит по имени, как и раньше.
    all_numbers = sorted(set(FALSE_CARRIERS) | set(REAL_CORRECTIONS))
    missing_numbers = [n for n in all_numbers if n not in reasons]
    material_gone = len(missing_numbers) == len(all_numbers)
    if material_gone:
        if newest < all_numbers[0]:
            why_gone = (f"контур свежий: самая поздняя запись #{newest} раньше первого нужного "
                        f"номера #{all_numbers[0]} — этой истории в нём ещё не было")
        else:
            why_gone = (f"контур старше (самая поздняя запись #{newest}), но поправок к этим "
                        f"номерам в нём нет — история другого контура, "
                        f"не поломка гашения")
        reason = (f"снимок ленты Atlas «до правки #520» (замер @TAXO 04-05.09) в этом "
                  f"контуре отсутствует целиком — ни к одному из {len(all_numbers)} номеров "
                  f"({', '.join('#' + str(n) for n in all_numbers)}) нет поправки в «{source}»: "
                  f"{why_gone}. Этот материал нельзя изготовить заново — такова самая его "
                  f"суть (см. шапку файла): фикстура судила бы выдуманную историю, а не настоящую")

    # ── ① четыре ложных носителя
    print("=" * 96)
    if material_gone:
        case_skip("① ЧЕТЫРЕ ЛОЖНЫХ носителя не гасят: разбор не есть исправление", reason)
    else:
        problems = []
        for victim, (expected_correction, why) in sorted(FALSE_CARRIERS.items()):
            if victim not in reasons:
                problems.append("#" + str(victim) + ": повода в ленте НЕТ (материал изменился)")
                continue
            correction, line = reasons[victim]
            r, why_said = classify_role(line, victim, break_kind)
            mark = "✅" if r == "ссылка" else "🔴"
            print("   " + mark + " #" + str(victim) + " <= #" + str(correction) + " -> " + r
                  + " (" + why_said + ")\n        " + line[:130])
            if r != "ссылка":
                problems.append("#" + str(victim) + " признан исправляемым — " + why)
        case("① ЧЕТЫРЕ ЛОЖНЫХ носителя не гасят: разбор не есть исправление",
             not problems, "ложных распознано " + str(len(FALSE_CARRIERS) - len(problems)) + " из "
             + str(len(FALSE_CARRIERS)) + (" · беды: " + "; ".join(problems) if problems else ""))

    # ── ② встречный: пятнадцать настоящих целы
    print("=" * 96)
    if material_gone:
        case_skip("② ВСТРЕЧНЫЙ (взят ДО правки): пятнадцать настоящих поправок гасят как прежде",
                  reason)
    else:
        lost = []
        for victim in REAL_CORRECTIONS:
            if victim not in reasons:
                lost.append("#" + str(victim) + " (повода нет)")
                continue
            r, _ = classify_role(reasons[victim][1], victim, break_kind)
            if r != "исправляемое":
                lost.append("#" + str(victim))
        case("② ВСТРЕЧНЫЙ (взят ДО правки): пятнадцать настоящих поправок гасят как прежде",
             not lost, "цело " + str(len(REAL_CORRECTIONS) - len(lost)) + " из "
             + str(len(REAL_CORRECTIONS)) + (" · ПОТЕРЯНЫ: " + ", ".join(lost) if lost else ""))

    # ── ③ живой механизм целиком, а не только признак
    if material_gone:
        case_skip("③ ЖИВОЙ механизм: ни один ложный не гасится, все настоящие гасятся", reason)
    else:
        if break_kind:   # при поломке считаем так же, как считал бы механизм с этой поломкой
            fixed = {victim: reasons[victim][0] for victim in list(FALSE_CARRIERS) + REAL_CORRECTIONS
                     if victim in reasons and classify_role(reasons[victim][1], victim, break_kind)[0] == "исправляемое"}
        else:
            fixed = gpt.corrected_ids(con)
        extinguished_false = sorted(victim for victim in FALSE_CARRIERS if victim in fixed)
        not_extinguished_real = sorted(victim for victim in REAL_CORRECTIONS if victim not in fixed)
        case("③ ЖИВОЙ механизм: ни один ложный не гасится, все настоящие гасятся",
             not extinguished_false and not not_extinguished_real,
             "гасят ложных: " + (", ".join("#" + str(x) for x in extinguished_false) or "нет")
             + " · не гасят настоящих: "
             + (", ".join("#" + str(x) for x in not_extinguished_real) or "нет"))

    # ── ④ встречные с ДРУГИМ определением предмета (свои строки — любой контур)
    print("=" * 96)
    misses = []
    for line, n, expected, why in FABRICATED:
        r, reason_said = classify_role(line, n, break_kind)
        mark = "✅" if r == expected else "🔴"
        print("   " + mark + " #" + str(n) + " ждём «" + expected + "», вышло «" + r
              + "» (" + reason_said + ")\n        " + line[:120] + "\n        => " + why)
        if r != expected:
            misses.append("#" + str(n))
    case("④ ВСТРЕЧНЫЕ С ДРУГИМ ОПРЕДЕЛЕНИЕМ ПРЕДМЕТА: формы, которых в ленте НЕТ",
         not misses, "верно " + str(len(FABRICATED) - len(misses)) + " из "
         + str(len(FABRICATED)) + (" · промахи: " + ", ".join(misses) if misses else ""))

    # ── ⑤ перечисление наследует роль соседа — В ОБЕ СТОРОНЫ (свои строки — любой контур)
    inherits_from_fixable = classify_role(
        "метки в моих записках #7001 и #7002 неверны, UTC", 7002, break_kind)[0] == "исправляемое"
    # 🩸 в первой редакции строка кончалась «#7004 — местное под UTC», и вторая половина
    # была зелена ПО ПОСТОРОННЕЙ ПРИЧИНЕ: тире справа само давало «ссылка», наследование
    # не проверялось вовсе. Поймано прогнозом, не сошедшимся на --break svyazka (3 из 6
    # вместо 2). Тире убрано: теперь единственный путь к «ссылке» — наследование от #7003.
    inherits_from_reference = classify_role(
        "образцом была записка #7003 и #7004, там час 10:00 UTC местный", 7004, break_kind)[0] == "ссылка"
    case("⑤ ПЕРЕЧИСЛЕНИЕ: второй номер наследует роль первого — и вверх, и вниз",
         inherits_from_fixable and inherits_from_reference,
         "после исправляемого: " + ("наследует" if inherits_from_fixable else "НЕ наследует")
         + " · после ссылки: " + ("наследует" if inherits_from_reference else "НЕ наследует"))

    # ── ⑦ источник: приёмка видит всё, что гасит механизм (карточка #693)
    print("=" * 96)
    try:
        mech = gpt.corrected_ids(con)
    except sqlite3.OperationalError as e:
        case_skip("⑦ ИСТОЧНИК: каждое гашение механизма видно приёмке",
                  "механизм не смог прочесть ленту этой базы (" + str(e) + ")")
    else:
        unseen = sorted(set(mech) - set(reasons))
        case("⑦ ИСТОЧНИК: каждое гашение механизма видно приёмке",
             not unseen,
             "гашений у механизма " + str(len(mech)) + " · из них приёмке видно "
             + str(len(mech) - len(unseen)) + " (источник приёмки «" + source + "»)"
             + (" · НЕ видно: " + ", ".join("#" + str(n) for n in unseen[:8])
                + (" и ещё " + str(len(unseen) - 8) if len(unseen) > 8 else "") if unseen else ""))

    # ── ⑥ контроль — суд ПО СВОЕМУ СОЕДИНЕНИЮ (карточка #804), а не по размеру и часу записи файла:
    #    те меняет любая честная запись соседей за время прогона, а свою запись могут и пропустить.
    outcome, said = untouched(con, LIVE_DB, live_before, break_kind)
    con.close()
    try:
        reference = ("совпали" if file_state(LIVE_DB) == live_before
                     else "изменились (так бывает и от честной записи соседей)")
    except OSError as e:
        reference = "снять не удалось (" + type(e).__name__ + ")"
    method = "по разнице состояния файла" if break_kind == "state" else "по своему соединению"
    if outcome == "unknown":
        case_skip("⑥ контроль: живая база не открывалась на запись", said)
    else:
        case("⑥ контроль: живая база не открывалась на запись", outcome == "clean",
             "способ: " + method + " — " + said + " · справка, не суд: размер и час записи файла "
             + reference)
    # ── ⑥-а/б/в встречные: тот же суд на своей подставной базе
    counter_cases(break_kind)

    print("=" * 96)
    print("ИТОГ: " + str(OK) + " из " + str(OK + FAIL)
          + (" · пропущено " + str(len(SKIPPED)) if SKIPPED else ""))
    if SKIPPED:
        print("⚪ не проверено " + str(len(SKIPPED)) + ": "
              + " · ".join(name for name, _ in SKIPPED))
    if break_kind:
        print("⚠️ прогон с нарочной поломкой «" + break_kind + "» — провал здесь ОЖИДАЕТСЯ")
    print("⚖️ НЕ ПРОВЕРЕНО (долг назван, а не проглядён): формы «#N: неверно» и «см. #N — …» "
          "без носителя и предлога · жертва в СОСЕДНЕЙ строке · иные языки · один номер "
          "дважды в разных ролях в одной строке")
    return mezo_stand.exit_code3(FAIL, len(SKIPPED))


if __name__ == "__main__":
    sys.exit(main())
