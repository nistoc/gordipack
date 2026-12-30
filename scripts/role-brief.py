# -*- coding: utf-8 -*-
"""
role-brief.py — СОБИРАЕМЫЙ НАКАЗ РОЛИ + ПАЁК ПУЛА (заход 2.1 + П⑥ плана «Роли
не забывают»). Наказ не пишется рукой и не протухает молча: он СОБИРАЕТСЯ из живых
источников при каждом вызове. Рукописный наказ уже победил верную память роли
(живой случай 27.08) — этот собирается из того, что и так правится по ходу работы.

    python <КОНТУР>/.mezosync/scripts/role-brief.py --role PROTO

ИСТОЧНИКИ (сломанный ИСТОЧНИК НАЗЫВАЕТСЯ, наказ не собирается молча неполным):
  · реестр ролей (зона, жизненный цикл)      · права (role_rights, живые)
  · формы вызова — от каталога самого наказа    · пул: карточки + скиллы + объявления
  · умения роли (role_skill, протухшие по expired_at НЕ входят)
  · новое на карточках роли и чужие карточки, где ход у неё, — backlog.py news, перечни службы как есть;
    отказ — строка «раздел не построен: …»
  · улучшения — строка службы (её же печатает improve.py brief): классы событий без оценки, меры с вышедшим
    сроком; при нулях раздела нет вовсе
  · экзамен памяти — пока его не было, память с тех пор переписана или на нём осталось неназванное: готовая команда
    (условие — mezo_memory.exam_lines); говорить не о чем — раздела нет

СЛУЖБЫ НЕТ — НЕТ И СВОДКИ: все источники лежат в базе, а её читает служба. Ответ — код 69 и причина, а не
заголовок с пустыми разделами под ним.

ГРАНИЦА ВСЛУХ: пометки «обязательный шаг» у правил свода НЕТ полем — свод в паёк
не режется, печатается счёт активных правил и команда запроса. Резать свод на глаз
значило бы решать за читателя, что ему не понадобится.
"""
import argparse
import importlib.util
import os
import sqlite3
import sys
import textwrap
from pathlib import Path

from mezo_paths import resolve_db
import mezo_hints
import mezo_memory
import mezo_read       # чтение базы — через службу
import mezo_wall
from mezo_hints import clip      # обрыв текста, который виден

# Формы вызова печатаются от каталога, где лежит САМ наказ: у установленного наказа это и есть
# скрипты контура, и всё, что формы зовут, лежит рядом. Прежде каталог брался от
# mezo_paths.live_scripts(), то есть от MEZO_CONTAINER вызывающего: со средой стенда в формах
# оказывался путь стенда, где скриптов нет (bite-waiting-on-you.py, случай ④-бис; карточка #613).
HERE = Path(__file__).resolve().parent
S = HERE.as_posix()


def section(title, fn, out):
    """Секция наказа: поломка источника НАЗЫВАЕТСЯ строкой, а не молчит и не роняет
    остальные секции (наказ, собравшийся молча без куска, — ложь о полноте)."""
    try:
        fn(out)
    except Exception as e:                             # noqa: BLE001
        out.append(f"⚠️ {title}: ИСТОЧНИК НЕ ПРОЧИТАН ({type(e).__name__}: {e}) — "
                   f"наказ НЕПОЛОН, это не «пусто»")


def whole(text, start="", indent="       ", width=110):
    """Содержательный текст целиком: длинный перенесён строками с отступом. Слова, пути и ключи не рвутся."""
    lines = str(text or "").splitlines() or [""]
    out = []
    for i, line in enumerate(lines):
        out += textwrap.wrap(line, width, initial_indent=indent if i else start, subsequent_indent=indent,
                             break_long_words=False, break_on_hyphens=False) or [indent if i else start]
    return out


def refusal_text(said, command, limit=400):
    """Отказ службы одной строкой. У длинного пропущена середина (начало называет причину, конец — команду), и строка
    говорит, сколько пропущено и чем увидеть всё."""
    text = " ".join(said.split()) or "без вывода"
    if len(text) <= limit:
        return text
    return (f"{text[:limit // 2]} … (пропущено {len(text) - limit} знаков, целиком: {command}) … "
            f"{text[-limit // 2:]}")


def counted_by_service(body, request, command):
    """Строки раздела, который считает сама служба. Тело зовётся прямо: программа между сводкой и службой (backlog.py,
    improve.py) стоила бы ещё одного Python и ещё одного процесса службы на каждый раздел. command — та самая
    программа: её роль зовёт руками, когда отказ не поместился в строку."""
    code, out, err = mezo_wall.call_body(__file__, body, request, timeout=120)
    if code != 0:
        raise RuntimeError(f"код {code}: {refusal_text(err or out, command)}")
    return [line for line in out.splitlines() if line.strip()]


def find_coordinator(conn):
    """(имя_или_None, пояснение) — кто в этом контуре назван координатором, ИЗ ДАННЫХ.

    Сам ОТБОР — не здесь, а в mezo_paths.find_coordinator (карточка #677, этап Э3, работа Р1):
    единственное место правила на весь контур; прежде тут была своя копия (образец —
    _find_coordinator в gordi-issue.py, там же разобраны причины). Источник —
    roles.lifecycle_reason живых ролей: слово «координатор» ищется через casefold(), а не в
    SQL — LIKE в SQLite не сворачивает регистр кириллицы. Здесь остаются слова для читателя
    сводки. Назван РОВНО ОДИН — вернём его имя в верхнем регистре, пояснение пустое. Нашлось
    0 или больше одного, либо таблицу ролей не прочитать — имя None, а пояснение — готовая
    скобка для конца строки: роль подставлять нельзя (у контура dominal координатор 3P,
    у onto не назван никто).
    """
    # ⚖️ Модуль берётся ЗДЕСЬ, а не вверху файла: сводку читает каждая роль каждую сверку, и
    # старый общий модуль без этой функции не должен обрушить её целиком — сбой останется
    # в разделе, который его назовёт (section), а остальные разделы соберутся.
    import mezo_paths
    everyone_tail = " — строку видят все роли)"
    lookup = mezo_paths.find_coordinator(conn)
    if lookup.error:
        return None, "(координатор контура в таблице ролей не назван: таблица не читается" + everyone_tail
    if lookup.name:
        return lookup.name, ""
    if not lookup.found:
        return None, "(координатор контура в таблице ролей не назван" + everyone_tail
    return None, (f"(координатор контура в таблице ролей не назван однозначно: найдено "
                  f"{len(lookup.found)}" + everyone_tail)


def build(conn, role, waiting_full=False, full=False, db_path=None):
    """полный=True (флаг --waiting) — раздел «ТЕБЯ ЖДУТ» печатает СПИСОК ЦЕЛИКОМ.
    Команда в строке остатка обязана существовать: обещать несуществующий вызов —
    ровно предмет карточки #124 (имя инструмента, которого нет по названному пути)."""
    out = []

    def role_registry(out):
        r = conn.named("role-list", role=role).fetchone()
        if not r:
            out.append(f"⚠️ роли {role} нет в реестре — зона неизвестна, спроси владельца")
            return
        lc, zone = r[1], r[4]
        out.append(f"🧭 РОЛЬ {role} [{lc}] · зона: {zone or '— не названа'}")
        if lc != "alive":
            out.append(f"   ⚠️ жизненный цикл «{lc}» — работать без живого слова нельзя")
    section("реестр ролей", role_registry, out)

    def rights(out):
        rows = sorted(conn.named("right-live", role=role), key=lambda r: r[0], reverse=True)       # общие права — последними
        if not rows:
            out.append("🔑 ПРАВ ИМЕННЫХ НЕТ — только общие правила свода")
            return
        out.append(f"🔑 ПРАВА (живые, {len(rows)}):")
        # Право — всегда целиком: границы и сроки обычно стоят в конце текста. Обрезка на 90 знаках молча
        # прятала их у трёх прав из четырёх, и роль считала право шире, чем его дали.
        for r_, key, scope, kind, *_ in rows:
            out += whole(scope, f"   · {key} [{kind}{', общее' if r_ == 'ALL' else ''}]: ")
    section("права", rights, out)

    def call_forms(out):
        out.append("🛠 ФОРМЫ ВЫЗОВА (вычислены от живого каталога — не переписывай в память "
                   "относительными):")
        for name, tail, purpose in [
                ("guard-all.py", "", "шаг 0 пробуждения: все гарды"),
                ("read-phoenix.py", f" --role {role}", "сохранённая память"),
                ("read-messages.py", f" --role {role}", "лента: своё телами, остальное заголовками; дочитай вывод и --ack"),
                ("backlog.py", f" list --role {role}", "карточки (пул первым)"),
                ("track.py", " view", "сводка активного пула"),
                ("write-message.py", f" --role {role} --file <нота.md>", "писать (длинное — файлом)"),
                ("save-phoenix.py", f" --role {role} --section state --file <f>", "сохранить память")]:
            out.append(f"   {purpose:32} python {S}/{name}{tail}")
        # ═══ Карточка #362: уборка памяти — ПОСЛЕ первого отчёта, не внутри старта ═══
        # Замер 29.08: полный старт роли 41 мин, из них ~13 — уборка больших разделов
        # памяти ДО первого отчёта. Владелец ждёт признака жизни, а роль прибирается.
        # Порядок называется ЗДЕСЬ, а не новым шагом: шаги пробуждения не удлиняются.
        out.append(("_HINT_", "role-brief-порядок-пробуждения",
                    "   ⚖️ порядок пробуждения: гарды → наказ → память → лента → ПЕРВЫЙ "
                    "ОТЧЁТ владельцу; УБОРКА памяти (перенос больших разделов в архив) — отдельным "
                    "ходом ПОСЛЕ отчёта: строки общего прогона о больших разделах — "
                    "сведение, а не приказ убирать немедленно",
                    "   ⚖️ порядок пробуждения: гарды → наказ → память → лента → ПЕРВЫЙ "
                    "ОТЧЁТ владельцу; УБОРКА памяти (перенос больших разделов в архив) — отдельным "
                    "ходом ПОСЛЕ отчёта: строки общего прогона о больших разделах — "
                    "сведение, а не приказ убирать немедленно"))
    section("формы вызова", call_forms, out)

    def pool(out):
        pools = {r[0]: (r[1], r[2]) for r in conn.named("card-pools")}
        if not pools:
            out.append("🎯 ПУЛ: активного пула нет")
            return
        mine = sorted((r[0], r[2], r[3], r[7]) for r in conn.named("card-list", role=role, open=1, texts=0) if r[7] in pools)
        if len(pools) > 1:
            out.append(f"⚠️ активных пулов {len(pools)} — норма ОДИН; судьба лишнего — "
                       f"слово владельца")
        else:
            # Карточка #399 ступень ④ (слово владельца 29.08 14:39 UTC): направление —
            # первой строкой секции. Взятие вне его — предупреждение; причина — вслух.
            out.append(f"🧭 НАПРАВЛЕНИЕ КОНТУРА: {next(iter(pools))} — вне его задач "
                       f"не бери; законная причина — вслух (claim --off-pool)")
        if not mine:
            out.append(f"🎯 в пуле ({', '.join(sorted(pools))}) твоих карточек нет")
            return
        unnamed = "НЕ НАЗВАНЫ — спроси заводившего пул"
        if ("skills",) not in conn.named("meta-columns", table="tracks").fetchall():
            unnamed = (f"в базе нет столбца tracks.skills — шаг схемы не сведён: python {S}/migrations/"
                       f"20260827-track-verdicts-and-skills.py")
        for tid, (title, skills) in pools.items():
            cards = [m for m in mine if m[3] == tid]
            if not cards:
                continue
            out.append(f"🎯 ПУЛ {tid}: «{clip(title, 70)}»")
            out += whole(skills or unnamed, "   🧰 скиллы под задачу: ")
            for bid, t, st, _tr in cards:
                out.append(f"   #{bid} [{st}] {clip(t, 76)}")
        sys.path.insert(0, str(HERE))  # backlog.py — сосед наказа, а не файл контура вызывающего
        from backlog import live_and_overdue, pool_open_ids
        _, overdue = live_and_overdue(conn, pool_open_ids(conn, set(pools)))
        for bid, actor, _u, note, hours in overdue[:3]:
            out.append(f"   ⏰ {actor} молчит над карточкой #{bid} — шаг истёк {hours} ч")
        if len(overdue) > 3:
            out.append(f"   ⏰ … и ещё {len(overdue) - 3} просроченных объявления пула")
        out.append(f"   полнее: python {S}/track.py view")
    section("пул", pool, out)

    def owner_questions(out):
        # ═══ Карточка #430 ступень ④ (правило interview-before-recommend): вопросы,
        # ждущие слова владельца, ДОСТАВЛЯЮТСЯ — роль видит их в стартовой сводке
        # и несёт в первый отчёт. Замер 29.08: шесть карточек ждали слова МОЛЧА,
        # старшей 11 суток — владелец не услышал ни об одной.
        # Возраст — от часа ПОСТАНОВКИ в «жду слова» (событие), не от updated_at:
        # комментарии двигают updated_at и молодили бы старый вопрос.
        rows = conn.named("card-questions").fetchall()
        if not rows:
            # ноль ждущих ⇒ НИ ОДНОЙ строки: счётчик, горящий всегда, не значит
            # ничего и промолчит, когда впервые окажется настоящим (встречный① критерия)
            return
        age_text = lambda age_hours: f"{age_hours // 24} дн" if age_hours >= 48 else f"{age_hours} ч"   # noqa: E731
        out.append(f"🙋 ЖДУТ СЛОВА ВЛАДЕЛЬЦА: {len(rows)} (старший {age_text(rows[0][3])}) — "
                   f"старое ПЕРВЫМ, неси в отчёт; отвеченное исчезает само")
        for bid, r, why, age_hours in rows[:6]:
            question = " ".join((why or "").split()) or "вопрос в карточке"
            out.append(f"   карточка #{bid} ({r}, {age_text(age_hours)}) — "
                       f"{clip(question, 84, f'python {S}/backlog.py show {bid}')}")
        if len(rows) > 6:
            out.append(f"   … и ещё {len(rows) - 6}")
    section("вопросы владельцу", owner_questions, out)

    def released(out):
        # ═══ Карточка #488 (слово владельца 30.08 11:55 UTC «1 + 2»): ВЗЯТИЕ инструмента
        # расходится само — кто упёрся, тот увидел. СНЯТИЕ не расходится никак.
        # 📏 Замер 30.08 11:36 UTC: объявлений 127, снято раньше объявленного срока 126
        # (99%), медиана зазора 36.7 мин, сумма «числится занятым, а свободен» 83.5 часа.
        # 🔴 И почему словами этого мало: строка «не жди срока, спроси состояние» стои́т
        # в тексте отказа с 29.08 (по замеру @OPSSRE). 30.08 её прочли @STUD (11:10)
        # и @CHROME (11:23) — и ОБА написали в ленте, что дождутся срока 12:36, тогда
        # как объявление сняли в 11:28:56. Предупреждение требует лишнего действия —
        # пойти и спросить; здесь роль не делает НИЧЕГО.
        # ⚖️ Окно показа — 12 часов от снятия, и оно названо словом: раздел без окна
        # стал бы вечным, а вечную строку перестают читать. Отметки «показано» нет
        # намеренно: стартовая сводка ЧИТАЕТ, и писать из неё значило бы завести
        # читающему инструменту скрытое состояние.
        try:
            rows = conn.execute(
                "SELECT w.tool, w.refused_at, l.role, l.released_at, COALESCE(l.note,'') "
                "FROM tool_lease_waits w JOIN tool_leases l ON l.id = w.lease_id "
                "WHERE UPPER(COALESCE(w.role,'')) = ? "
                "  AND l.released_at IS NOT NULL "
                "  AND l.released_at > datetime('now', '-12 hours') "
                "ORDER BY l.released_at DESC", (role.upper(),)).fetchall()
        except sqlite3.Error:
            # Копия базы старше шага — это НЕ «никто не ждал»: сказать нечего, и молчим,
            # а не печатаем ноль. Ложный ноль хуже пустоты.
            return
        if not rows:
            return                       # ноль — обычный день, вечная строка была бы шумом
        out.append(f"🔓 ОСВОБОДИЛОСЬ, ПОКА ТЫ ЖДАЛА: {len(rows)} "
                   f"(показываю 12 ч от снятия)")
        for tool, refused_at, who, released_at, change_note in rows[:5]:
            out.append(f"   {tool} — ждала с {refused_at} UTC, {who} снял(а) в {released_at} UTC")
            if change_note:
                out += whole(change_note, "      что изменилось: ", indent="         ")
        if len(rows) > 5:
            out.append(f"   … и ещё {len(rows) - 5}")
    section("освободилось", released, out)

    def waiting_on_you(out):
        # ═══ Карточка #471 (слово владельца 30.08 10:16 UTC): чужие ожидания НЕ переживают
        # пересоздания роли — ни одно. Замер @COORD 30.08 09:49: в текст пересоздания
        # попадает НОЛЬ чужих ожиданий при обеих его мерках. Сбывшийся случай — карточка
        # #124: риск назван @STUD 11.08 ПЕРЕД прошлым пересозданием PROTO, сбылся, предмет
        # ждал 19 суток. Место выбрано ЗАМЕРОМ, а не вкусом: текст пересоздания роль читает
        # ОДИН раз в жизни, стартовую сводку — каждую сверку.
        #
        # 🩸 ОТБОР ПО СЛОВАМ ОТВЕРГНУТ ЗАМЕРОМ (30.08 10:21 UTC), и это стоило мне прогноза:
        # словарь ожидания («ждёт», «рука», «решение», «приёмка»…) в окне ±120 знаков вокруг
        # имени дал 126 из 275 пар — 46%, почти половину, то есть НЕ сокращает. И главное:
        # карточку #124 он НЕ поймал — ту самую, ради которой всё делается. Узкая мерка
        # @COORD теряла её же. ⇒ Отбираем ПОЛЯМИ карточки, а не словами в тексте:
        # состояние «на приёмке» — машинный признак ожидания чужой руки, возраст — мера боли.
        # Замер того же часа: пар «роль × чужая карточка» 275 · из них на приёмке 13.
        card_rows = [(r[0], r[1], r[3], r[2], r[12] or "", r[5] or "", r[6])
                     for r in conn.named("card-list", role=None, open=1, texts=1) if r[1] != role]
        import re as _re
        about_me = _re.compile(rf"(?<![A-Za-z]){_re.escape(role)}(?![A-Za-z])")
        waiting_cards = [(i, r, st, t, age) for i, r, st, t, b, d, age in card_rows
               if about_me.search(f"{t}\n{b}\n{d}")]
        if not waiting_cards:
            # ⚖️ Ноль говорится СЛОВОМ, в отличие от соседней секции «ждут слова владельца».
            # Там ноль — норма дня, и вечная строка была бы шумом. Здесь ноль — редкость
            # (замер 30.08: непустой список у ВСЕХ девяти ролей, от 7 до 55), и роль по этому
            # разделу судит «мне никто ничего не должен». Молчащий раздел от несобравшегося
            # роль не отличит — а это ровно тот класс, ради которого раздел и заводится.
            out.append("🫱 ТЕБЯ НЕ ЖДЁТ НИКТО — проверено запросом к чужим незакрытым "
                       "карточкам, это НЕ «раздел не собрался»")
            return
        # на приёмке — первыми (чужая рука названа состоянием), дальше старшие
        waiting_cards.sort(key=lambda m: (m[2] != "in_review", -m[4]))
        shown = waiting_cards if waiting_full else waiting_cards[:10]
        age_text = lambda age_hours: f"{age_hours} дн"                             # noqa: E731
        out.append(f"🫱 ТЕБЯ ЖДУТ: {len(waiting_cards)} чужих незакрытых карточек называют тебя "
                   f"(на приёмке — первыми, дальше старшие)")
        for i, r, st, t, age in shown:
            out.append(f"   карточка #{i} [{r} · {st} · {age_text(age)}] {clip(t, 70)}")
        if len(waiting_cards) > len(shown):
            out.append(f"   … ещё {len(waiting_cards) - len(shown)} — python {S}/role-brief.py "
                       f"--role {role} --waiting")
        out.append("   ⚖️ мерка ШИРОКАЯ: имя роли названо в карточке — это УПОМИНАНИЕ, "
                   "а не доказанное ожидание. Читай сама; отбор по словам отвергнут замером")

    def news(out):
        # Чужие записи на карточках роли после её последнего следа и чужие карточки, где ход у неё. Считает служба
        # (те же строки печатает backlog.py news), здесь они печатаются как есть. Отказ — своя строка: «новое не
        # посчитано» не должно читаться как «нового нет». База — та же, что у сводки
        try:
            if db_path is None:
                raise RuntimeError("путь базы не передан")
            lines = counted_by_service("backlog-read", {"cmd": "news", "db": str(db_path), "role": role, "full": False,
                                                        "env_role": os.environ.get("MEZO_ROLE")},
                                       f"python {S}/backlog.py news --role {role}")
        except Exception as e:                         # noqa: BLE001 — любой отказ называется строкой раздела
            out.append(f"🆕 НОВОЕ НА ТВОИХ КАРТОЧКАХ и чужие карточки с твоим ходом: раздел не построен: {e}")
            return
        out.extend(lines)
    section("новое на твоих карточках", news, out)
    section("тебя ждут", waiting_on_you, out)

    def you_handed_in(out):
        # ═══ Встречная половина, находка @RCC (записка #4426 §②): пересоздания не переживает
        # не только ЧУЖОЕ ожидание, но и СВОЯ сданная работа. «У тебя роль не узнает, что ЕЁ
        # ЖДУТ; у меня — что ОНА СДАЛА и чьей руки ждёт результат». Цена разная: чужое
        # ожидание живёт в чужой голове и однажды прозвучит, а сданная работа, о которой
        # забыл сдавший, не прозвучит нигде — приёмщик ещё не дошёл, сдавший не помнит.
        # ═══ Карточка #482 ступень ③: приёмщик — ПОЛЕМ, и он виден ЗДЕСЬ. Поле, которое
        # заполняют и никто не читает, мертво; поэтому оно печатается там, где роль и так
        # смотрит, а «не назначен» говорится СЛОВОМ — иначе пустота неотличима от «назначен,
        # но не показан», и роль не узнает, что её работа не ждёт ничьей руки.
        rows = [r for r in conn.named("card-list", role=role, open=1, texts=0) if r[3] == "in_review"]
        rows = [(r[0], r[2], r[11], r[9]) for r in sorted(rows, key=lambda r: r[10])]      # по часу последней правки
        if not rows:
            return          # ноль здесь — норма дня, а не редкость: вечная строка была бы шумом
        no_reviewer = sum(1 for r in rows if not (r[3] or "").strip())
        out.append(f"📤 ТЫ СДАЛ, ЖДЁТ ЧУЖОЙ РУКИ: {len(rows)} — приёмку не торопи, "
                   f"но и не забывай: о своей сдаче помнишь только ты"
                   + (f" · 🫱 БЕЗ НАЗНАЧЕННОГО ПРИЁМЩИКА: {no_reviewer}" if no_reviewer else ""))
        for i, t, age_hours, who in rows[:6]:
            who = (who or "").strip()
            out.append(f"   карточка #{i} ({age_hours} ч на полке · "
                       + (f"приёмщик: {who}" if who else "приёмщик НЕ НАЗНАЧЕН")
                       + f") {clip(t, 52)}")
        if len(rows) > 6:
            out.append(f"   … и ещё {len(rows) - 6}")
    section("ты сдал", you_handed_in, out)

    def improvements(out):
        # ═══ План 16, этап 5: строка механизма улучшений — классы событий без первой оценки и меры без исхода с
        # вышедшим сроком. Счёт живёт в службе (ту же строку печатает improve.py brief), сводка печатает её как есть.
        # При нулях служба не печатает ничего — и раздел молчит целиком, без заголовка: строка, которая есть всегда,
        # стала бы шумом, и число строк сводки при нулях не меняется. Отказ — сбой источника, его называет section.
        # База — та же, что у самой сводки (её --db): иначе служба считала бы чужую базу.
        if db_path is None:
            raise RuntimeError("путь базы сводки не передан — счесть улучшения не по чему")
        out.extend(counted_by_service("improve", {"cmd": "brief", "db": str(db_path)}, f"python {S}/improve.py brief"))
    section("улучшения", improvements, out)

    def memory_exam(out):
        # Проверить память ролью самой нельзя: она помнит то, чего в памяти нет. Поэтому об экзамене говорит программа — по
        # состоянию базы, а не правило по сроку. Проверена и с тех пор не переписана — раздел молчит, как и улучшения
        if db_path is None:
            raise RuntimeError("путь базы сводки не передан — команду экзамена не составить")
        out.extend(mezo_memory.exam_lines(conn, role, db_path))
    section("экзамен памяти", memory_exam, out)

    def broadcasts(out):
        # Те же объявления называет старт чата (hooks/session_start.py). Подтверждены все — раздел молчит
        waiting = conn.named("feed-calls-waiting", role=role).fetchall()
        if waiting:
            read = f"python {S}/read-broadcasts.py --role {role}"
            out.append(f"📢 ОБЪЯВЛЕНИЯ БЕЗ ТВОЕГО ПОДТВЕРЖДЕНИЯ: {len(waiting)}, самое раннее от {waiting[0][2][:16]} UTC")
            out.append(f"   прочти: {read} · подтверди: {read} --ack {' '.join(str(row[0]) for row in waiting)}")
    section("объявления", broadcasts, out)

    def closed_folders(out):
        # Свою папку роль убирает сама, а у закрытого чата роли нет — о его папке говорят координатору
        if find_coordinator(conn)[0] != role:
            return
        tool = mezo_memory.tool_path("scratch-folders.py")
        spec = importlib.util.spec_from_file_location("scratch_folders", tool)
        folders = sys.modules["scratch_folders"] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(folders)
        chats = folders.closed_chats(conn)
        if chats:
            out.append(f"🧹 ЧЕРНОВЫЕ ПАПКИ ЗАКРЫТЫХ ЧАТОВ: {len(chats)} — роли у них нет, убираешь ты. "
                       f"Размер каждой и признаки «нужна»: python {tool.as_posix()} --contour")
    section("папки закрытых чатов", closed_folders, out)

    def role_skills(out):
        every = conn.named("role-skills", role=role).fetchall()
        rows = [(skill, measured, until) for skill, _why, measured, until, _by, expired_at in every if expired_at is None]
        expired = len(every) - len(rows)
        if not rows:
            out.append("🧠 УМЕНИЙ В ТАБЛИЦЕ НЕТ — таблица роли пишется её же рукой "
                       + (f"(протухших скрыто: {expired})" if expired else ""))
            return
        out.append(f"🧠 УМЕНИЯ ({len(rows)} живых"
                   + (f"; протухших скрыто {expired} — напоминание о протухшем вреднее "
                      f"отсутствия" if expired else "") + "):")
        for skill, mat, cond in rows[:6]:
            out += whole(f"{skill} (замер {mat[:10]}" + (f"; протухнет: {cond}" if cond else "") + ")", "   · ",
                         indent="     ")
        if len(rows) > 6:
            out.append(f"   … и ещё {len(rows) - 6}")
    section("умения", role_skills, out)

    def rhythm(out):
        st = conn.named("rule-status", key="sync-alarm-in-chat").fetchone()
        if st and st[0] != "active":
            # 24.09 (выбор владельца «Весь план», записка #5312): правило снято решением,
            # а не потеряно — «спроси владельца» здесь звало бы его заново решать решённое.
            out.append("⏰ РИТМ: будильника сверок нет — правило sync-alarm-in-chat снято, роли "
                       "зовут друг друга напрямую; при пробуждении — адрес и лента")
            out.append(f"   пометка о снятии: python {S}/set-rule.py --key sync-alarm-in-chat --show")
            return
        if not st:
            out.append("⏰ РИТМ: правила sync-alarm-in-chat в своде НЕТ — ритм спроси у владельца, "
                       "прежнему стандарту не верь")
            return
        out.append(("_HINT_", "role-brief-ритм",
                    "⏰ РИТМ (слово владельца 29.08): будильник ВНУТРИ чата; наказ — ФАЙЛОМ; "
                    "будильник гибнет с чатом — при пересоздании перезаведи ПЕРВЫМ ходом; "
                    "задачу-расписание вне чата для сверок не заводи",
                    "⏰ РИТМ (слово владельца 29.08): будильник ВНУТРИ чата; наказ — ФАЙЛОМ; "
                    "будильник гибнет с чатом — при пересоздании перезаведи ПЕРВЫМ ходом; "
                    "задачу-расписание вне чата для сверок не заводи"))
        out.append(f"   период и стандарт целиком: python {S}/set-rule.py "
                   f"--key sync-alarm-in-chat --show")
    section("ритм", rhythm, out)

    def rules(out):
        import rule_status              # здесь, а не вверху, — по той же причине, что mezo_paths в find_coordinator()
        n = sum(rule_status.in_force(body, live) for _key, body, _locked, live in conn.named("rule-list"))
        out.append(f"📜 СВОД: активных правил {n} —")
        out.append(("_HINT_", "role-brief-свод-целиком",
                    "   в стартовую сводку не режется (граница в шапке); оглавление: python {S}/set-rule.py --list, текст: --key <ключ> --show".format(S=S),
                    "   в стартовую сводку не режется (граница в шапке); оглавление: python {S}/set-rule.py --list, текст: --key <ключ> --show".format(S=S)))
    section("свод", rules, out)

    def answers(out):
        st = conn.named("rule-status", key="owner-reply-format").fetchone()
        if not st or st[0] != "active":
            out.append("🗣 ОТВЕТЫ ВЛАДЕЛЬЦУ: правило owner-reply-format не активно — "
                       "форму спроси у владельца")
            return
        out.append(("_HINT_", "role-brief-ответы-владельцу",
                    "🗣 ОТВЕТЫ ВЛАДЕЛЬЦУ: перед КАЖДЫМ ответом владельцу перечитай правило "
                    "(тут ссылка, не тело — две редакции разошлись бы):",
                    "🗣 ОТВЕТЫ ВЛАДЕЛЬЦУ: перед КАЖДЫМ ответом владельцу перечитай правило "
                    "(тут ссылка, не тело — две редакции разошлись бы):"))
        out.append(f"   python {S}/set-rule.py --key owner-reply-format --show")
    section("ответы владельцу", answers, out)

    def periscope_view(out):
        # ═══ Слово владельца 2026-10-04 07:38 UTC, чат PROTO: «реализовать правила в своде пакета
        # плюс строка в стартовой сводке». Замер 2026-10-03 23:30 UTC: о службе просмотра базы
        # («Перископ») не знало ни одно правило свода трёх контуров, ни заготовка роли, ни эта
        # сводка — сведения жили только в документах пакета, а их инструмент обновления не возит.
        # ⚖️ ОДНА строка в каждом исходе и ссылка, а не тело правила: две редакции разошлись бы
        # (тот же довод, что у ответов владельцу выше).
        # ⚖️ Правила НЕТ в своде — строка ведёт в ПАКЕТ, а не к set-rule.py: подсказка
        # «--key X --show» к ключу, которого у контура нет, отдаёт отказ вместо правила
        # (карточка #647). Сводка приезжает соседям раньше, чем они возьмут правило, — этот
        # исход у них первый.
        # ⚖️ Правило СНЯТО — строка говорит «снято» и где пометка: снятое словом владельца
        # контура не навязывается, а молчание раздела не отличить от несобравшегося.
        # ⚖️ КОМУ показывать (слово владельца 2026-10-04 09:29 UTC, чат COORD: «Про перископ вообще
        # не обязательно знать всем ролям контура» — службу поднимает координатор и дальше она
        # работает сама): строка — ТОЛЬКО координатору. Он берётся ИЗ ДАННЫХ (find_coordinator), а
        # не литералом «COORD»: у dominal это 3P, у onto не назван никто. Не назван однозначно —
        # строку видят ВСЕ роли и в конце сказано почему: пропажа строки у всех неотличима от
        # несобравшегося раздела.
        coordinator, everyone_note = find_coordinator(conn)
        if coordinator is not None and coordinator != role.upper():
            return
        tail = f" {everyone_note}" if everyone_note else ""
        st = conn.named("rule-status", key="periscope-viewer").fetchone()
        if not st:
            out.append("🔭 ПЕРИСКОП (просмотр базы координации глазами, только чтение): правила "
                       "periscope-viewer в своде нет — оно в пакете: "
                       f"python {S}/rules-from-pack.py --show periscope-viewer" + tail)
            return
        if st[0] != "active":
            out.append("🔭 ПЕРИСКОП: правило periscope-viewer в этом контуре снято — пометка "
                       f"о снятии: python {S}/set-rule.py --key periscope-viewer --show" + tail)
            return
        out.append("🔭 ПЕРИСКОП — просмотр базы координации глазами, только чтение (задачи, "
                   "лента, правила); как поднять и проверить, что база своя: "
                   f"python {S}/set-rule.py --key periscope-viewer --show" + tail)
    section("просмотр базы", periscope_view, out)
    return out


def main():
    ap = argparse.ArgumentParser(description="Собираемый наказ роли + стартовая сводка пула")
    ap.add_argument("--role", required=True)
    ap.add_argument("--db", default=None)
    ap.add_argument("--waiting", action="store_true",
                    help="раздел «ТЕБЯ ЖДУТ» — список ЦЕЛИКОМ, без свёртки остатка")
    ap.add_argument("--full", action="store_true",
                    help="печатать общие подсказки полностью, даже если уже показывались")
    ap.add_argument("--actor", help="кто читает (роль руки); без него показ подсказки "
                    "засчитывается роли из --role")
    a = ap.parse_args()
    role = a.role.upper()
    try:
        # readonly=True — карточка #391: характер вызова называет САМ инструмент, а не
        # эвристика по имени файла. Стартовая сводка ТОЛЬКО читает (соединение ниже — от
        # службы, только чтение), но имя «role-brief.py» под читающий образец не подходит, и объявление
        # о правке судило её пишущей.
        # 🩸 ОПЛАЧЕНО 30.08 12:00–12:06 UTC, моей же рукой: объявив правку сводки,
        # я отказала в стартовой сводке ВСЕМ ДЕВЯТИ ролям разом — включая себя. Девять
        # отказов за четыре секунды легли в новый след ожиданий и этим себя и показали.
        # ⚡ Цена ошибки тут наибольшая в контуре: сводку читает каждая роль каждую сверку,
        # и отказ в ней — это отказ в ЕДИНСТВЕННОМ месте, где роль узнаёт своё положение.
        db = Path(resolve_db(a.db, __file__, readonly=True))
    except SystemExit as e:
        # resolve_db отказывает сам (базы нет / аренда) — наказ обязан сказать СВОИМИ
        # словами, что он НЕ СОБРАН, а не отдать голый отказ нижнего слоя.
        sys.exit(f"⛔ НАКАЗ НЕ СОБРАН: {e} — это не «пустой наказ»")
    if not db.exists():
        sys.exit(f"⛔ НАКАЗ НЕ СОБРАН: базы нет ({db}) — это не «пустой наказ»")
    try:
        conn = mezo_read.connect(db, __file__)
        items = build(conn, role, waiting_full=a.waiting, full=a.full, db_path=db.as_posix())
    except mezo_read.NoService:                # причину клиент чтения уже напечатал; код 69 — его же
        print("⛔ НАКАЗ НЕ СОБРАН: базу читает служба контура, а она не ответила — это не «пустой наказ»",
              file=sys.stderr)
        raise
    # Заголовок — после сборки: служба, умершая посреди неё, не оставит на экране начало сводки
    print(f"═══ НАКАЗ {role} (собран из живой базы сейчас; рукописной копии НЕ верь "
          f"старше этого вывода)")
    for item in items:
        if isinstance(item, tuple) and len(item) == 4 and item[0] == '_HINT_':
            _, key, text, text_for_hint = item
            mezo_hints.подсказка(conn, mezo_hints.кто_читает(a.actor, role), key, text_for_hint,
                                  full=a.full, db_path=db.as_posix())
        else:
            print(item)
    conn.close()


if __name__ == "__main__":
    main()
