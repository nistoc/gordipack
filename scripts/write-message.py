"""
write-message.py — записать сообщение в общую ленту (mezosync.db).

⚰️ ЗДЕСЬ СТОЯЛО «И в свой md-канал». Каналы заморожены 16.07.2026 (ФАЗА 4, md-off),
и надгробие об этом стоит НИЖЕ по файлу — а первая строка учила снятому. Самый читаемый
текст протухает первым: его читают целиком и раньше всего остального.

Использование агентом (из Bash tool):
    python <КОНТУР>/.mezosync/scripts/write-message.py --role COORD --file <нота.md> --to "CORE,STUD"
    python <КОНТУР>/.mezosync/scripts/write-message.py --role CORE --body "коммит abc1234" --priority high --to "OPSSRE"
    ⚠️ АДРЕСАТ — ПОЛЕМ, а не прозой в теле: названный только словами в тексте не увидит
       записку в своём отборе «обращённое лично ко мне». Имена — через запятую ИЛИ пробел,
       оба разделителя равны, и повтор флага (--to A --to B) равен «--to A,B»; «все» = всем сразу.
       Опечатка в имени — отказ ДО записи.
    ⚠️ ЧАС СЛОВА ВЛАДЕЛЬЦА — это час его ответа. Записка с цитатой и часом сверяется с записью чата
       (check-owner-word-hour.py); назван час вопроса — отказ ДО записи с готовой заменой.

⚠️ ЧЕМ СОЗДАВАТЬ САМ ФАЙЛ НОТЫ (оплачено 27.08 15:05 UTC, @STUD, записки #3987/#3991).
   Файл клади ИНСТРУМЕНТОМ ЗАПИСИ ФАЙЛА, а вызов зови ОТДЕЛЬНОЙ командой. Составной ход
   «записать файл оболочкой И тем же ходом позвать инструмент» у @STUD был отклонён средой
   прогона дословно: «Permission for this action was denied by the Claude Code auto mode
   classifier. Reason: Blocked by classifier.» Отказ накрыл весь составной ход, и роль
   прочла его как отказ ИНСТРУМЕНТА КАРТОЧЕК — которого не было: разделив ход, она
   померила обе половины, и половина с инструментом прошла.
   ⚖️ Отказ НЕ всегда, и это не со слов — тело: @PROTO 27.08 15:18 UTC отправила записку
   ТЕМ ЖЕ составным ходом (heredoc с длинным русским текстом и вызов одной командой) —
   ПРОШЛО; у @STUD за четверть часа до того тот же класс вызова отказал.
   ⇒ Дело не в длине и не в форме записи, и «безопасную форму» не подобрать перебором.
   🩸 **Редкий отказ опаснее постоянного:** постоянный роль перемеряет, редкий объясняет
   себе догадкой — и догадка садится в записку как факт.
   📌 И второе оттуда же: **текст отказа сохраняй ДОСЛОВНО**, а не смыслом. Пересказ
   «отказал в праве» увёл замер искать ветку про право, которой в инструменте нет вовсе.

ДВОЙНАЯ ЗАПИСЬ (правило sync.rules.md «Пиши И в md тоже», Фаза 3):
Раньше этот скрипт писал ТОЛЬКО в SQLite — а md-половину каждая роль дописывала РУКАМИ.
То есть двойная запись была КОНВЕНЦИЕЙ, а не механизмом: её держала память 8 ролей, и
ничто не мешало ей истлеть. Она и истлела — молча, на 4 дня, в роли STUD (находка COORD
#518, разбор STUD #1959; правило при этом ссылалось на export-markdown.py, который дописать
канал роли физически не умеет — это дамп всей базы для владельца).
Теперь обе половины пишет ОДИН вызов, и «пиши и в md» перестаёт зависеть от дисциплины.

ПОРЯДОК ЖЁСТКИЙ: SQLite — PRIMARY, пишется ПЕРВЫМ и неприкосновенен. Ошибка md НЕ роняет
запись в БД и НЕ даёт ненулевой exit: 8 ролей пишут в канал прямо сейчас, и падение из-за
второй половины стоило бы дороже, чем сама дыра. При сбое md — громкое предупреждение с
маркером DWERR (правило: «Ошибка скрипта → тег DWERR, и COORD ДОЛЖЕН на него реагировать»).
До этой правки тег DWERR не мог сработать в принципе: писать в md было нечему.
"""

import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# mezo_paths лежит рядом; каталог скрипта Python кладёт в sys.path[0] сам, поэтому импорт
# работает независимо от того, откуда скрипт позвали (в этом и смысл R15a).
from mezo_paths import resolve_db
import mezo_paths      # файл путей контура: каталог каналов (карточка #677, Э3-Р4)
import mezo_read       # чтение базы — через службу
import mezo_wall
import mezo_refusals   # счёт отказов, которые даёт сам скрипт
import dryrun          # холостой прогон: посмотреть, не сделав (13.08)
import bridge_letter   # признак «письмо написали мы» — общее место с guard-all.py (карточка #590)
import mezo_refs       # ОДНО место разрешения номера «#N»: живая лента · архив по возрасту · ретро-импорт (карточка #538 шаг ③)
# ⚠️ Импорт ОБЁРНУТ намеренно — правка @TAXO (её замер живой эксплуатации 13:18:06 UTC):
# она поймала этот файл в 15-секундном окне между записью вызова и записью модуля и получила
# NameError. Её довод, и он мой же собственный: правило владельца велит ПРЕДУПРЕЖДАТЬ,
# а не отказывать ⇒ отсутствие предупреждалки не вправе отказывать сильнее, чем она сама.
# 📌 И класс, который она назвала точнее меня: правка общего инструмента НЕ АТОМАРНА —
# между записью двух файлов есть окно, в котором инструмент синтаксически цел и функционально
# мёртв. Объявить его нельзя: оно короче объявления. Лечится формой, а не дисциплиной.
try:
    import refs_check
    from refs_check import warn_dangling as _warn_dangling_base   # предупреждение о «#N» (правило v3)
except Exception:                          # noqa: BLE001 — любая поломка модуля дешевле потерянной ноты
    refs_check = None
    def _warn_dangling_base(*_a, **_k):
        print("⚠️ проверка ссылок НЕ ВЫПОЛНЕНА: модуль refs_check недоступен", file=__import__("sys").stderr)


def warn_dangling(text, label="", *, role=None, full=False, db=None):
    """Обёртка над refs_check.warn_dangling — карточка #586: та же проверка ссылок теперь
    умеет получить РОЛЬ и НЕ ПОВТОРЯТЬ ей лекцию о «#N» при каждом вызове (общий помощник
    mezo_hints работает ВНУТРИ самой проверки — check-dangling-refs.py: первый показ этой
    паре «роль, вид пояснения» целиком, дальше строкой-ссылкой, --full — снова целиком).

    ⚖️ refs_check.py — чужая зона (@PROTO, живёт вызовом ПО ПУТИ, не импортом): его
    warn_dangling не умеет роль, а править чужой модуль здесь нельзя (объявление о правке
    покрывает только write-message.py/backlog.py, не его). Поэтому роль идёт СВОИМ, отдельным
    вызовом того же check-dangling-refs.py (путь берём готовый — refs_check.CHECKER, чтобы
    не заводить вторую копию поиска этого пути), а не через refs_check.warn_dangling.

    `db` — база, которой уже пользуется ЭТОТ вызов write-message.py (args.db): отметка показа
    обязана осесть ТАМ ЖЕ, иначе прогон на песочнице тихо толкнул бы запись в живую базу
    по умолчанию. role не назван (пусто) — поведение КАК РАНЬШЕ (refs_check.warn_dangling
    как есть): в этом файле такого вызова нет, но раздевать функцию догола не повод.
    """
    if not role or refs_check is None or not refs_check.CHECKER.exists():
        return _warn_dangling_base(text, label=label)
    if not (text or "").strip():
        return
    import subprocess
    import tempfile
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8",
                                         delete=False) as f:
            f.write(text)
            tmp = Path(f.name)
        cmd = [sys.executable, str(refs_check.CHECKER), "--file", str(tmp), "--quiet",
               "--role", role]
        if db:
            cmd += ["--db", str(db)]
        if full:
            cmd.append("--full")
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=20)
        out = ((r.stdout or "") + (r.stderr or "")).strip()
        if out:
            # Вывод печатается КАК ЕСТЬ — просьба @PROTO у refs_check.warn_dangling, тот же
            # довод и здесь: он уже называет строку, позицию и окрестность.
            if label:
                out = out.replace(tmp.name, label).replace(Path(tmp).name, label)
            print(out, file=sys.stderr)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"⚠️ проверка ссылок НЕ ВЫПОЛНЕНА ({type(e).__name__}: {e})", file=sys.stderr)
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass


WORD_HOUR_CHECK = "check-owner-word-hour.py"
WORD_HOUR_LIMIT_S = 45      # своё чтение записей проверка обрывает через 30 с; сверх того — запуск её процессов


def word_hour_is_question(body: str) -> bool:
    """Часом слова владельца в записке назван час вопроса, а не ответа? Находка сверки печатается здесь же.

    Час слова — доказательство права: по нему ищут запись чата. Отправленную записку не правят, поэтому сверка до
    записи и с отказом. «Не проверено» записку не держит, но сказано вслух: записей чата может не быть вовсе
    (другая машина, CI), а непроверенное не должно выглядеть проверенным. Лежит проверка там же, где проверка ссылок.
    """
    if not ("«" in body and "UTC" in body and "владел" in body.lower()):
        return False                # судить нечего — и платить за запуск проверки незачем
    checker = next((p for p in (c.with_name(WORD_HOUR_CHECK) for c in (refs_check.CANDIDATES if refs_check else []))
                    if p.exists()), None)
    if checker is None:
        print(f"⚠️ час слова владельца не проверен: {WORD_HOUR_CHECK} не найден", file=sys.stderr)
        return False
    import subprocess
    import tempfile
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
            tmp = Path(f.name)
            f.write(body)
        r = subprocess.run([sys.executable, str(checker), "--file", str(tmp)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=WORD_HOUR_LIMIT_S)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"⚠️ час слова владельца не проверен: {type(e).__name__}: {e}", file=sys.stderr)
        return False
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass
    # код 1 бывает и у проверки, упавшей на старте: находку от падения отличает её строка
    if r.returncode == 1 and "🔴" in r.stdout:
        print(r.stdout.strip(), file=sys.stderr)
        return True
    said = [line for line in r.stdout.splitlines() if line.startswith("⚠️")]
    if r.returncode and not said:
        tail = (r.stderr or r.stdout).strip().splitlines() or ["без слов"]
        said = [f"⚠️ час слова владельца не проверен: {WORD_HOUR_CHECK} — код {r.returncode}, {tail[-1][:200]}"]
    if said:
        print("\n".join(said), file=sys.stderr)
    return False


# `[STUD POLL] 🕐 ПОСЛ. ПРОВЕРКА …` — heartbeat-строка роли. Ловим ЛЮБУЮ роль (не только свою):
# файл принадлежит одной роли, а лишний якорь дешевле пропущенного.
POLL_RE = re.compile(r"^\[[^\]\n]{1,20}POLL\]", re.M)

# Каналы лежат НЕ рядом со скриптами: скрипты+БД в <контейнер>/.mezosync/, а sync.<роль>.md —
# в каталоге координации контура. Каталог берём из --db (он есть у всех ролей и всегда верен),
# а не из CWD: роли зовут скрипт из разных мест. Карточка #677, Э3-Р4: имя чужого репозитория
# из кода убрано — каталог объявляет сам контур ключом coordination_dir файла путей
# (<контейнер>/.mezosync/local/paths.json; читает mezo_paths.local_path), а когда ключа нет, берётся
# стандартная раскладка пакета: <контейнер>/coordination (её создаёт сборка нового контура).


def default_md_dir(db_path: Path) -> Path:
    """<контейнер>/.mezosync/mezosync.db → каталог координации: ключ coordination_dir файла
    путей этой базы, а без ключа — <контейнер>/coordination. Файл путей не читается — отказ словами."""
    mezo = db_path.resolve().parent
    res = mezo_paths.local_path("coordination_dir", mezo_dir=mezo)
    if res.outcome == mezo_paths.LOCAL_DECLARED:
        return res.path
    if res.outcome == mezo_paths.LOCAL_UNREADABLE:
        raise OSError(f"каталог каналов не определён — {res.words}")
    return mezo.parent / "coordination"


def md_note(msg_id: int, role: str, tags_list, priority: str, body: str) -> str:
    """Формат — как пишут роли руками: [время] (РОЛЬ) [...] + тело.

    Время — UTC, ЯВНЫМ СУФФИКСОМ (правило timestamp-utc-in-sqlite v2, живое слово
    владельца 2026-07-16 12:12 UTC: «все агенты ведут учёт времени только в UTC — и в
    чатах, и в БД, и в sync»). v1 держала ДВЕ шкалы (SQLite=UTC, md/POLL=локальное) и
    требовала конвертировать при каждом сравнении. Не удержалось: COORD увидел
    max(timestamp)=10:11 при стенных 12:11 и едва не объявил «синк умер 2 часа назад» —
    разница ровно 2ч была ЗОНОЙ, а не лагом. Конвертация, которой нет, не может быть
    забыта. Суффикс UTC обязателен: метка без зоны неотличима от локальной.
    Номер #id проставляем, чтобы половины были сверяемы: по нему любая роль сопоставит
    строку md с записью в БД, а не поверит, что они соответствуют.
    """
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M") + " UTC"
    tags_str = f" [{' · '.join(tags_list)}]" if tags_list else ""
    prio = f" ⚠️{priority}" if priority != "normal" else ""
    return f"[{stamp}] ({role.upper()}) [SQLite #{msg_id}]{tags_str}{prio}\n{body.strip()}\n"


def append_md(md_dir: Path, msg_id: int, role: str, tags_list, priority: str, body: str) -> Path:
    """Дописать ноту в свой канал ПЕРЕД POLL-строкой. Бросает — вызывающий ловит → DWERR.

    Ноты идут по ВОЗРАСТАНИЮ (новое снизу): проверено по факту — COORD/CORE/ING/TAXO ведут
    файлы так. Инструмент общий ⇒ следует конвенции большинства, а не привычке одной роли.

    НО «снизу» ≠ «в самый конец»: последняя строка файла — `[РОЛЬ POLL]`, и правило
    sync.rules.md §«Heartbeat + таймер» требует держать её ПОСЛЕДНЕЙ. Это не оформление:
    роль узнаёт статус соседа, читая последнюю строку его канала ⇒ смысл POLL держится на
    ПОЗИЦИИ. Первая версия этой функции дописывала в конец и закапывала POLL — напоролся
    EYE (#1984), независимо воспроизвёл CORE (#1986), третий голос TAXO (#1988). Их обход
    («поднимать POLL руками после каждого вызова») — ровно та дисциплина, которую этот
    скрипт и пришёл заменить механизмом.
    Урок в код: ПОЗИЦИЯ — ЧАСТЬ КОНТРАКТА. Прежде чем «просто дописать в конец», спроси,
    что стоит на последней строке. Тот же класс, что несущий `ORDER BY id` в гарде
    read-messages.py:89 — выглядит косметикой, несёт смысл.
    """
    path = md_dir / f"sync.{role.lower()}.md"
    if not path.exists():
        raise FileNotFoundError(f"канал не найден: {path}")
    text = path.read_text(encoding="utf-8")
    note = md_note(msg_id, role, tags_list, priority, body)

    polls = list(POLL_RE.finditer(text))
    if polls:
        # Вставляем перед ПОСЛЕДНЕЙ POLL-строкой — она остаётся последней строкой файла.
        cut = polls[-1].start()
        head = text[:cut].rstrip("\n")
        tail = text[cut:]
        new_text = f"{head}\n\n{note}\n{tail}"
    else:
        # POLL нет (файл ещё без heartbeat) — тогда «в конец» и есть правильное место.
        sep = "" if text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
        new_text = text + sep + note + "\n"

    path.write_text(new_text, encoding="utf-8")
    return path


# Подпись роли в конце записки: «— PROTO 2026-08-08 16:04 UTC». Ловим ТОЛЬКО её:
# цитаты чужих меток и упоминания времени внутри текста трогать НЕЛЬЗЯ — записка часто
# приводит слово владельца с его временем, и «исправить» его значило бы подделать цитату.
# Запятая после имени роли («— COORD, дата») — та же подпись: неузнанная, она оставалась
# с неверным часом, а механизм дописывал ВТОРУЮ и печатал успокаивающее (карточка #371).
# Имя роли — как его принимает реестр ролей (mezo_stand.seed_roles): ВЕРХНИЙ регистр, 2–16 знаков.
# В живых составах есть имена с цифрой и дефисом — 3P (Dominal), COORD-A (координатор контура
# AIA). Прежнее [A-ZА-Я]{2,10} их не узнавало, и класс был тот же, что с запятой: подпись «— 3P …»
# с неверным часом оставалась, механизм дописывал ВТОРУЮ; заголовок «[3P 14:00 UTC]» не судился;
# копии записки такой роли сличались с подписью и дублем не считались. Одно имя на все три места.
# ⚖️ ХОТЯ БЫ ОДНА БУКВА — обязательна (просмотр вперёд в начале). Подпись ищется в ПОСЛЕДНЕЙ
# строке, а дефис пункта списка тоже считается тире: без буквы строка «- 4898 2026-09-05 10:00 UTC»
# в конце записки стала бы подписью, и механизм переписал бы час в цитате. Имени роли из одних
# цифр в живых составах нет; номер записки, счёт и год — есть в каждой второй записке.
ROLE_TOKEN = r"(?=[A-ZА-Я0-9-]*[A-ZА-Я])[A-ZА-Я0-9][A-ZА-Я0-9-]{1,15}"
SIGN = re.compile(r"^([ \t]*[—–-]{1,3}[ \t]*" + ROLE_TOKEN + r",?[ \t]+)"
                  r"(\d{4}-\d{2}-\d{2}[ \t]+\d{2}:\d{2}(?::\d{2})?)([ \t]*UTC[ \t]*)$")


def stamp_signature(body: str, role: str, now_utc: str):
    """Проставить в подпись ВРЕМЯ ЗАПИСИ. → (тело, что произошло) — или (тело, None).

    🎯 МЕХАНИЗМ ВМЕСТО ПРАВИЛА (слово владельца 2026-08-08 16:53 UTC): «время в записку
    подставляет не роль, а инструмент — тогда ошибиться нечем».
    🪤 ПОВОД, ЗАМЕРОМ: правило «время только UTC» написано подробно и известно всем — и всё
    равно 08.08 ДВЕ РОЛИ ЗА ДВА ЧАСА подписали записки местным временем под буквами «UTC»
    (+2 ч). Обе поймали себя сами, обе исправили отдельными записками. Класс живёт при
    верном и известном правиле ⇒ его лечит не дисциплина.
    ⚖️ И почему это не косметика: ошибку во времени НЕЛЬЗЯ поймать чтением. «16:51 UTC»
    выглядит безупречно; расхождение видно только сверкой с базой. А неверное время тихо
    ломает восстановление порядка событий — ровно то, ради чего лента и ведётся.
    """
    short = now_utc[:16]                       # «2026-08-08 16:55», без секунд
    lines = body.rstrip("\n").split("\n")
    for i in range(len(lines) - 1, -1, -1):
        if not lines[i].strip():
            continue
        m = SIGN.match(lines[i])
        if not m:
            break                              # подписи нет — ищем только В КОНЦЕ, не по всему телу
        was = m.group(2).strip()
        if was.replace("\t", " ")[:16] == short:
            return "\n".join(lines) + "\n", None
        lines[i] = m.group(1) + short + m.group(3)
        return "\n".join(lines) + "\n", f"подпись времени исправлена механизмом: {was} → {short} UTC"
    lines += ["", f"— {role} {short} UTC"]
    return "\n".join(lines) + "\n", f"подпись времени проставлена механизмом: {short} UTC"


# ── СУД ЧАСА В ШАПКЕ ТЕЛА (карточка #371; замер @COORD: час в шапке у 301 записки из 701,
# 8 у шести ролей смещены ровно на местное смещение — механизм их не видел и печатал
# успокаивающее). Тело НЕ правится: шапка может цитировать чужой час, а подделанная цитата
# хуже неверной метки. Расхождение НАЗЫВАЕТСЯ вслух — чинит роль запиской-поправкой.
HDR_LINE = re.compile(r"^[ \t]*(\d{4}-\d{2}-\d{2})[ \t]+(\d{2}:\d{2})(?::\d{2})?[ \t]*UTC\b")
HDR_TITLE = re.compile(r"\[" + ROLE_TOKEN + r"[ \t]+(\d{2}:\d{2})[ \t]*UTC\]")


def _candidate_lines(body: str, limit: int = 8):
    """Строки-кандидаты для суда часа в шапке — В ОБХОД огороженных блоков (```…```).

    🩸 ПРЕДЛОЖЕНИЕ AIA 03 (карточка #644, замер их живой базы 2026-09-15): граница
    блока — ПЕРЕКЛЮЧАТЕЛЬ сбора, а не конец сбора. Прежде первые восемь непустых строк
    брались ПОДРЯД, не различая блок: пример метки внутри ```…``` судился как настоящая
    подпись. Из последних 400 записок живой ленты три несли метку внутри такого блока
    в первых восьми строках — одна из трёх ОБЪЯСНЯЛА, как метку писать, и тревога
    приходила ровно на текст правила.
    """
    result, fenced = [], False
    for line in body.split("\n"):
        if line.strip().startswith("```"):
            fenced = not fenced
            continue
        if fenced or not line.strip():
            continue
        result.append(line)
        if len(result) >= limit:
            break
    return result


def check_header_times(body: str, now_utc: str):
    """Сверить АВТОРСКИЕ метки часа в шапке (первые строки + заголовок) с временем записи.

    → (предупреждения, сколько меток сверено). Порог 45 минут: меньшее — обычный разрыв
    «начал писать → отправил»; большее — почти всегда местное время под буквами UTC.
    Строка с ЧУЖОЙ датой не судится: это ссылка на прошлое, а не метка этого часа.

    🩸 ПРЕДЛОЖЕНИЕ AIA 03: сравнение часа — КРУГОВОЕ (через полночь) в ОБЕИХ ветвях,
    заголовка и шапки тела. Время суток циклично одинаково в обеих; вторая ветвь не
    унаследовала круг при заведении и давала 1436 минут вместо 4 на метке 23:58 при
    записи в 00:02 следующих суток.
    """
    now_h, now_m = int(now_utc[11:13]), int(now_utc[14:16])
    warns, checked = [], 0

    def _stamp_mismatch(h, m, circular):
        d = abs(h * 60 + m - (now_h * 60 + now_m))
        return min(d, 1440 - d) if circular else d

    lines = _candidate_lines(body, 8)
    for i, line in enumerate(lines):
        if i == 0:
            m = HDR_TITLE.search(line)
            if m:
                checked += 1
                h, mi = map(int, m.group(1).split(":"))
                d = _stamp_mismatch(h, mi, circular=True)
                if d >= 45:
                    warns.append(f"⚠️ час в ЗАГОЛОВКЕ ({m.group(1)} UTC) расходится с временем "
                                 f"записи ({now_utc[11:16]} UTC) на ~{d} мин")
        m2 = HDR_LINE.match(line)
        if m2:
            if m2.group(1) != now_utc[:10]:
                continue
            checked += 1
            h, mi = map(int, m2.group(2).split(":"))
            d = _stamp_mismatch(h, mi, circular=True)
            if d >= 45:
                warns.append(f"⚠️ час в шапке тела ({m2.group(2)} UTC) расходится с временем "
                             f"записи ({now_utc[11:16]} UTC) на ~{d} мин")
    return warns, checked


# ── ЧАСЫ В ТЕЛЕ НА СДВИГ ПОДПИСИ (карточка #708, находка @RCC, записка #5752). Подпись
# исправлена на целое число часов вперёд ⇒ автор писал местным временем, и его же метки
# «HH:MM UTC» в том же теле — подозреваемые по построению. Механизм сверял подпись и молчал
# о них: у RCC исправлена одна метка из семи, шесть остались на +2 ч.
# Тело НЕ правится (метка может быть цитатой или сроком); называется только час, отстоящий
# от записи на ТОТ ЖЕ сдвиг, — цитата прошлого часа под это не попадает никогда.
# ⚠️ Граница: сдвиг только вперёд (пояса восточнее UTC). Сдвиг назад неотличим от подписи,
# написанной за час до отправки, и прошлые часы тела называл бы ложно.
BODY_TIME = re.compile(r"(?:(\d{4}-\d{2}-\d{2})[ \tT]+)?\b(\d{1,2}):(\d{2})(?::\d{2})?[ \t]*UTC\b")
WRITING_GAP_MIN = 45   # тот же порог, что у суда шапки: «начал писать → отправил»
CLOCK_SLACK_MIN = 5    # метка чуть позже записи — расхождение часов, не сдвиг


def _ahead_minutes(date, hh, mm, now_utc):
    """На сколько минут метка опережает время записи. С датой — разность моментов;
    без даты — время суток по кругу (через полночь), в пределах ±12 ч."""
    now = datetime.strptime(now_utc[:16], "%Y-%m-%d %H:%M")
    if date:
        try:
            t = datetime.strptime(f"{date} {int(hh):02d}:{mm}", "%Y-%m-%d %H:%M")
        except ValueError:
            return None
        return int((t - now).total_seconds() // 60)
    d = (int(hh) * 60 + int(mm) - (now.hour * 60 + now.minute)) % 1440
    return d - 1440 if d > 720 else d


def _now_as_text(now_utc):
    """Час записи как строка «ГГГГ-ММ-ДД ЧЧ:ММ:СС»: принимается и строка (так зовёт main), и datetime
    (так зовёт следующая рука, написавшая вызов сама — карточка 712). Окна и пороги не трогаются."""
    if isinstance(now_utc, datetime):
        if now_utc.tzinfo is not None:
            now_utc = now_utc.astimezone(timezone.utc).replace(tzinfo=None)
        return now_utc.strftime("%Y-%m-%d %H:%M:%S")
    return now_utc


def signature_shift(body: str, now_utc):
    """Сдвиг подписи в минутах (кратен 60, больше нуля) и номер её строки — или (None, None).

    Подпись пишется ДО отправки: её опережение = сдвиг − разрыв, разрыв от −5 до 45 мин.
    Подпись без сдвига (верная или поздняя) — (None, None): говорить не о чем.
    Час записи — строкой или datetime, ответ одинаков.
    """
    now_utc = _now_as_text(now_utc)
    lines = body.rstrip("\n").split("\n")
    for i in range(len(lines) - 1, -1, -1):
        if not lines[i].strip():
            continue
        m = SIGN.match(lines[i])
        if not m:
            return None, None
        stamp = re.sub(r"[ \t]+", " ", m.group(2).strip())
        ahead = _ahead_minutes(stamp[:10], stamp[11:13], stamp[14:16], now_utc)
        if ahead is None:
            return None, None
        shift = -(-(ahead - CLOCK_SLACK_MIN) // 60) * 60
        if shift < 60 or not -CLOCK_SLACK_MIN <= shift - ahead <= WRITING_GAP_MIN:
            return None, None
        return shift, i
    return None, None


def times_on_signature_shift(body: str, now_utc):
    """Метки «HH:MM UTC» в теле на ТОТ ЖЕ сдвиг, что у подписи. → (сдвиг в минутах, метки)
    или (None, []). Зовётся на теле ДО исправления подписи: сама подпись не считается.
    Час записи — строкой или datetime, ответ одинаков."""
    now_utc = _now_as_text(now_utc)
    shift, sign_line = signature_shift(body, now_utc)
    if shift is None:
        return None, []
    found = []
    for i, line in enumerate(body.rstrip("\n").split("\n")):
        if i == sign_line:
            continue
        for m in BODY_TIME.finditer(line):
            ahead = _ahead_minutes(m.group(1), m.group(2), m.group(3), now_utc)
            if ahead is None:
                continue
            if -CLOCK_SLACK_MIN <= shift - ahead <= WRITING_GAP_MIN:
                label = re.sub(r"[ \t]+", " ", m.group(0).strip())
                if label not in found:
                    found.append(label)
    return shift, found


def _save_phoenix_alongside(args, db_path: Path, msg_id=None) -> tuple[list, list]:
    """Сохранить память ТЕМ ЖЕ действием — и сказать вслух, если она отстала.

    → два списка разделов: сохранить НЕ УДАЛОСЬ · сохранён ли, НЕИЗВЕСТНО (оба пусты, если всё легло).
    ⚡ Возвращает, а не молчит: исход обязан дойти до кода возврата. См. вставку ниже.

    ⛔ Своей копии защит здесь НЕТ НАМЕРЕННО: зовётся ЖИВОЙ save-phoenix.py со всеми его
       отказами (пустое тело · обвал в разы · сравнение содержимого). Вторая копия правила
       разошлась бы с первой — этот класс контур ловил шесть раз за неделю на шести файлах.
    """
    import subprocess
    here = Path(__file__).resolve().parent
    not_saved, unknown = [], []
    # 🔴 ХОЛОСТОЙ ХОД НЕ ПЕРЕХОДИТ ЧЕРЕЗ ГРАНИЦУ ИНСТРУМЕНТА — карточка #473 (@ING),
    # починено 2026-08-30 10:42 UTC. Сохранение памяти идёт ОТДЕЛЬНЫМ ПРОЦЕССОМ, и он
    # открывает СВОЁ соединение с базой. Холостой прогон подменяет соединение ЭТОГО
    # инструмента — до дочернего он не доставал, и `--dry-run` откатывал записку,
    # а память писал НАСОВСЕМ, печатая при этом «НИЧЕГО НЕ ЗАПИСАНО».
    # 🩸 ОПЛАЧЕНО ДВАЖДЫ ЗА ЧАС У @ING (09:58 и 10:19 UTC): первая такая запись вытеснила
    # блок с четырьмя уроками и блок со стоячими приказами.
    # ⚡ И почему это дороже обычной поломки: страховочный ход исполнял ровно то,
    # от чего страховал. Холостой прогон зовут ИМЕННО перед опасной записью ⇒ осторожная
    # роль получала БОЛЬШЕ вреда, чем торопливая: она писала память дважды.
    # ⚖️ Почему флаг ПРОБРАСЫВАЕТСЯ, а не «просто не звать» (путь ① из карточки):
    # дочерний печатает, КАКИЕ блоки исчезнут, — это и есть польза холостого прогона.
    # Не позвав его вовсе, мы отняли бы у роли предупреждение вместе с поломкой.
    # ⚠️ Отчёт дочернего в холостом ходе помечен ИМ САМИМ как холостой — это пункт ③
    # заявки: в двух прогонах вывод обязан звучать по-разному.
    is_dry_run = bool(getattr(args, "dry_run", False))
    for section in ("state", "plan"):
        path = getattr(args, f"save_{section}", None)
        if not path:
            continue
        out = subprocess.run(
            [sys.executable, str(here / "save-phoenix.py"), "--db", str(db_path),
             "--role", args.role, "--section", section, "--file", path]
            + (["--dry-run"] if is_dry_run else []),
            capture_output=True, text=True, encoding="utf-8")
        for line in ((out.stdout or "") + (out.stderr or "")).splitlines():
            print(f"  {line}")
        if is_dry_run:
            # ⚖️ Говорится СЛОВОМ и в потоке вывода, а не молчанием: строка «ничего
            # не записано» ниже относится к ЗАПИСКЕ, и роль без этой строки читала бы
            # отчёт дочернего как описание уже случившегося. Карточка #473 §④:
            # роль читает отчёт как ПРЕДСКАЗАНИЕ, а он был описанием факта.
            print(f"  ⚖️ память (§{section}) НЕ сохранена: холостой прогон. "
                  f"Выше — что случилось БЫ, а не что случилось")
            continue
        if out.returncode != 0:
            # Отказ сохранения НЕ отменяет записку: она уже в базе, и соврать про это хуже.
            # ⚡ НО И УСПЕХОМ ВСЮ ОПЕРАЦИЮ БОЛЬШЕ НЕ ЗОВЁМ — раздел уходит наверх,
            # и код возврата станет 4. Находка @OPSSRE, записка #3776.
            # Карточка 480: номер ушедшей записки называется (роль в этот миг обязана его знать —
            # сослаться, поправить, не отправить дубль). Записки в этом вызове не было — решётки нет.
            _note_part = (f"записка #{msg_id} уже записана" if msg_id is not None
                          else "записки в этом вызове не было")
            if out.returncode == UNKNOWN_SAVE_CODE:
                # Служба начала запись, а ответ не разобран: текст МОГ лечь, и слова «не сохранена» звали бы повторить
                print(f"⚠️ сохранена ли память (§{section}), НЕИЗВЕСТНО — {_note_part}.", file=sys.stderr)
                unknown.append(section)
                continue
            print(f"⚠️ память (§{section}) НЕ сохранена — {_note_part}, память НЕТ.",
                  file=sys.stderr)
            not_saved.append(section)

    # Отставание называется ВСЛУХ и с числом — но только когда оно ЕСТЬ. Признак, который
    # горит всегда, перестаёт значить что-либо: это довод COORD против вечно-жёлтого.
    if getattr(args, "save_state", None) or getattr(args, "save_plan", None):
        return not_saved, unknown
    try:
        con = mezo_read.connect(db_path, __file__, quiet=True)
        cols = {r[1] for r in con.execute("PRAGMA table_info(phoenix)")}
        look = "confirmed_at" if "confirmed_at" in cols else "saved_at"
        # ⚖️ ВОЗРАСТ ПАМЯТИ — ПО РАЗДЕЛУ state, а не по самому свежему разделу (записка #5197,
        # PROTO, по разбору OPSSRE, записка #5196). Замер 14.09: у COORD самый свежий раздел
        # был записан за 2,4 ч до замера, а state — за 16 ч, и после него 41 её записка:
        # запись любого мелкого раздела глушила напоминание при устаревшем положении дел.
        # Раздела state нет — меряем по самому свежему, как прежде. Тот же отсчёт у сводки
        # своих записок при пробуждении (machine_layer.py).
        row = con.execute(
            f"SELECT section, COALESCE({look}, saved_at) FROM phoenix WHERE role=? AND section='state'",
            (args.role,)).fetchone()
        if not row:
            row = con.execute(
                f"SELECT section, COALESCE({look}, saved_at) AS seen FROM phoenix WHERE role=? "
                f"ORDER BY seen DESC LIMIT 1", (args.role,)).fetchone()
        con.close()
        if not row or not row[1]:
            return not_saved, unknown
        section, seen = row
        gap = (datetime.now(timezone.utc).replace(tzinfo=None)
               - datetime.fromisoformat(seen)).total_seconds() / 3600
        if gap > 3:
            print(f"\n⏳ ПАМЯТЬ РОЛИ {args.role} НЕ ПОДТВЕРЖДАЛАСЬ {gap:.0f} ч, а работа идёт.")
            if section == "state":
                print("   (возраст — по разделу state, положению дел: запись другого раздела его не обновляет)")
            else:
                print(f"   (раздела state нет — возраст по самому свежему разделу, {section})")
            print("   Приложение может закрыться без предупреждения — тогда пропадёт то,")
            print("   чего нет в базе. Сохранить ТЕМ ЖЕ вызовом:")
            print("     write-message.py … --save-state <файл> [--save-plan <файл>]")
            # 🩸 ДВЕ ПРАВДЫ В СОВЕТЕ — записка #5189 (PROTO) по разбору OPSSRE, записка #5188.
            # 14.09 роль OPSSRE трижды получила это напоминание и трижды отложила запись: считала,
            # что раздел упёрся в порог объёма и сначала надо резать или уносить в архив. Порог
            # запись НЕ останавливает (карточка #478) — та же ложная причина у ING 31.08 и RCC
            # (шапка save-phoenix.py). Совет, молчащий об этом, оставлял роли её ошибку.
            # Второй путь — «правок нет»: отметка взгляда без записи тела (карточка #160).
            # ⚖️ Число порога здесь НЕ пишется: оно живёт в guard-phoenix-volume.py (правило
            # «один источник — один текст»). Путь к save-phoenix.py — от своего расположения;
            # --db — только когда база не та, что рядом со скриптом: зовущий из песочницы
            # иначе отметил бы взгляд на ЖИВОЙ памяти.
            confirm = f"python {(here / 'save-phoenix.py').as_posix()} --role {args.role}"
            if Path(db_path).resolve() != (here.parent / "mezosync.db").resolve():
                confirm += f" --db {Path(db_path).as_posix()}"
            print("   Правок с прошлой записи нет — отметь взгляд, тело не трогая:")
            print(f"     {confirm} --section {section} --confirm")
            print("   Порог объёма раздела запись НЕ останавливает — только сообщает о превышении")
            print("   (карточка #478): резать текст или уносить в архив ПЕРЕД записью не нужно.")
    except mezo_read.NoService as exc:     # записка уже в базе: молчащая служба подсказку отменяет, а записку — нет
        print(f"  (подсказку о памяти собрать не удалось: служба не ответила — {exc})")
    except Exception as exc:  # noqa: BLE001 — подсказка не имеет права ронять запись ноты
        print(f"  (подсказку о памяти собрать не удалось: {exc.__class__.__name__})")
    return not_saved, unknown


# Код save-phoenix.py «исход неизвестен»: служба начала запись, а ответ не разобран (mezo_memory.UNKNOWN_OUTCOME_CODE)
UNKNOWN_SAVE_CODE = 7
NEWLINE = chr(10)


def _strip_signature(body: str) -> str:
    """Тело без подписи времени и лишних пробелов — по нему и сличаются записки.

    Подпись ставит сам механизм, и у двух копий, отправленных в 12:52 и 12:53, она РАЗНАЯ.
    Сличение «как есть» объявило бы такие копии разными записками — то есть проверка была бы
    зелёной ровно в том случае, ради которого заводится.
    """
    out = []
    for line in (body or "").splitlines():
        s = line.strip()
        if not s:
            continue
        if re.match(r"^—\s*" + ROLE_TOKEN + r"\s+\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}", s):
            continue
        out.append(re.sub(r"\s+", " ", s))
    return NEWLINE.join(out)


# ── СЛОВАРЬ АДРЕСАТОВ (карточка #258, Э-Б вторая половина) ────────────────────────
# 🩸 ЧЕМ ОПЛАЧЕНО. Прежний разбор делил имена ТОЛЬКО по запятой и никак не сверял их
# с реестром. Две беды за один день 27.08:
#   09:06 UTC — я, @PROTO, написала «--to "COORD ING"» через пробел. Легла ОДНА строка
#               адресата «COORD ING», и записку не увидел в своём отборе НИ ОДИН из двоих;
#   11:09 UTC — @CORE отправил просьбу о приёмке, назвав адресатов только прозой.
# ⚖️ Опечатка в имени была ещё хуже обеих: она ложилась молча, и записка числилась
# адресованной — то есть отправлена и не дошла никому. Молчащий отказ читается как успех.
SPECIAL_ADDRESSEES = {"ВЛАДЕЛЕЦ"}                      # адресуемо, но роли в реестре нет
ADDRESSEE_SYNONYMS = {"OWNER": "ВЛАДЕЛЕЦ", "ALL": "ВСЕ", "ВСЕМ": "ВСЕ"}


def parse_names(s):
    """Запятая И пробел — оба разделители; «@» и регистр не значимы; синонимы к канону.

    Карточка 596: s — строка ИЛИ список значений (повтор флага копится: «--to A --to B» и
    «--to A,B» равны, формы смешиваются). Имена без повторов, порядок первого появления."""
    pieces = s if isinstance(s, (list, tuple)) else [s]
    names_list = []
    for piece in pieces:
        for x in re.split(r"[,\s]+", piece or ""):
            x = x.strip().upper().lstrip("@")
            if x:
                x = ADDRESSEE_SYNONYMS.get(x, x)
                if x not in names_list:
                    names_list.append(x)
    return names_list


def check_addressees(conn, to, cc):
    """→ (to, cc, всем, отказ). Отказ — ДО записи: нота-призрак хуже ненаписанной.

    «ВСЕ» — СВОЙСТВО записки (колонка broadcast), а не роль: роли «ВСЕ» не существует,
    и строка о ней лгала бы о реестре.
    """
    to_all = "ВСЕ" in to or "ВСЕ" in cc
    to = [r for r in to if r != "ВСЕ"]
    cc = [r for r in cc if r != "ВСЕ"]
    # 🩸 ЗАКРЫТЫЕ РОЛИ ОТДЕЛЕНЫ ОТ ЖИВЫХ (27.08, работа по карточке #330). Прежде реестр
    # брался целиком, и EYE с GRF — закрытые апоптозом 16.07 — числились законными
    # адресатами: записка им ложилась молча и выглядела в ленте адресованной. Это ровно
    # тот случай-призрак, ради которого словарь и заводился, только спрятанный на этаж ниже.
    try:
        role_registry = {r: (l or "alive") for r, l in
                  conn.execute("SELECT role, lifecycle FROM roles")}
    except sqlite3.OperationalError:
        try:
            role_registry = {r: "alive" for (r,) in conn.execute("SELECT role FROM roles")}
        except sqlite3.OperationalError:
            return to, cc, to_all, None      # старая база без реестра — сверять нечем
    alive_roles = {r for r, l in role_registry.items() if l != "closed"} | SPECIAL_ADDRESSEES
    closed_set = {r for r, l in role_registry.items() if l == "closed"}
    for r in to + cc:
        if r in closed_set:
            return to, cc, to_all, (
                f"⛔ ОТКАЗ: роль «{r}» ЗАКРЫТА — её не прочтёт никто и никогда.{NEWLINE}"
                f"   Живые адресаты: {', '.join(sorted(alive_roles))} + «все» (всем сразу).{NEWLINE}"
                f"   Записка НЕ записана. Закрытая роль отличается от спящей: спящая"
                f" проснётся и дочитает, закрытая — нет. Поэтому здесь отказ, а не"
                f" предупреждение.")
        if r not in alive_roles:
            return to, cc, to_all, (
                f"⛔ ОТКАЗ: имени «{r}» нет в словаре адресатов.{NEWLINE}"
                f"   Словарь: {', '.join(sorted(alive_roles))} + «все» (всем сразу).{NEWLINE}"
                f"   Записка НЕ записана. Адресат опечаткой — записка-призрак:"
                f" отправлена и не дошла никому, а в ленте выглядит адресованной.")
    return to, cc, to_all, None


# ── СПЯЩИЙ АДРЕСАТ (карточка #330) ────────────────────────────────────────────────
# 🩸 ЧЕМ ОПЛАЧЕНО (27.08 16:34 UTC, записка #4000). @CORE отправил договор четырём ролям
# и написал «через сутки спрошу ещё раз». Двое из четырёх не подавали признаков жизни
# 21 час: сутки ожидания ушли бы на роли, которых никто не запускал. Знать он этого
# не мог — писатель не обращался к отметкам прочтения ВООБЩЕ.
# ⚖️ ПРЕДУПРЕЖДЕНИЕ, А НЕ ОТКАЗ: записка спящему обязана лечь в ленту, он дочитает её
# при пробуждении. Правило владельца: предупреждать, а не запрещать.
SILENCE_HOURS = 6          # ЕДИНСТВЕННОЕ место порога: две копии числа разъедутся молча


def sleeping_addressees(conn, names_list):
    """→ [(роль, часов молчания)] для тех, кто не подавал признаков жизни дольше порога.

    🔑 ПРИЗНАК СУДИТ ОБА СЛЕДА СРАЗУ — последнюю СВОЮ ноту и отметку прочтения, — и берёт
    из них СВЕЖИЙ. Порознь каждый лжёт в свою сторону: роль может весь день только читать
    (своих нот нет), а может весь день писать, не подтверждая прочтение. Оболгать
    работающую роль дороже, чем промолчать: предупреждение, кричащее на исправном,
    учит не слышать крик.
    """
    names_list = [r for r in names_list if r not in SPECIAL_ADDRESSEES]
    if not names_list:
        return []
    try:
        result_rows = conn.named("feed-silence", roles=json.dumps(names_list)).fetchall()
    except sqlite3.OperationalError:
        return []                          # старая база без отметок — сказать нечего
    # ⚠️ Пустой след (роль не писала и не читала НИКОГДА) даёт NULL, а не большое число.
    # Молчать о нём нельзя — это самый спящий из спящих; но и часов у него нет.
    return [(addressee_role, silent_hours) for addressee_role, silent_hours in result_rows
            if silent_hours is None or silent_hours >= SILENCE_HOURS]


# ── АДРЕСАТ НЕДОСТИЖИМ СИГНАЛОМ (план «убрать будильники», 24.09, записка #5312) ─────
# Будильники сверок убраны: записку, адресованную роли, теперь приносит ей СИГНАЛ-указатель
# в чат, а не будильник. Сигнал доходит только туда, где записан живой номер сессии.
# Пишущий об этом не знал — и записка пролежала бы до ручного пробуждения молча.
# ⚖️ ПРЕДУПРЕЖДЕНИЕ, А НЕ ОТКАЗ, как у спящего: записка обязана лечь в ленту.
# Номер сессии сверяется с хранилищем сессий приложения (mezo_sessions, карточка #649).
def unreachable_addressees(conn, names_list, writer_role):
    """→ (перечень [(роль, почему)], путь хранилища) или (None, причина), когда сверить нечем.

    Три беды названы порознь — лечатся они по-разному: «не записан» чинит сама роль
    записью адреса, «в архиве» и «не найден» — пробуждение её чата владельцем."""
    names_list = [r for r in names_list
                  if r not in SPECIAL_ADDRESSEES and r != (writer_role or "").upper()]
    if not names_list:
        return [], None
    try:
        import mezo_sessions
    except ImportError as exc:
        return None, f"помощника чтения хранилища сессий нет рядом ({exc.name})"
    store = mezo_sessions.read_store()
    if not store.found:
        # Н4 приёмки COORD (карточка #833): причину берём у read_store() — она называет, откуда
        # взят путь и что показал поиск, как у проверки ролей и записи адреса. Голый путь не
        # отличал «искала рядом с копией приложения — пусто» от «не искала».
        return None, store.error or f"хранилища сессий приложения нет ({store.path})"
    if store.foreign:
        # Контрольное слово (issue 34 пакета, карточка #833): в прочитанном хранилище нет даже
        # ТЕКУЩЕЙ сессии — «не найдена» у каждого адресата было бы ложью о живых чатах.
        return None, mezo_sessions.foreign_words(store)
    try:
        recorded = dict(conn.execute(
            f"SELECT role, session_id FROM role_sessions WHERE role IN "
            f"({','.join('?' * len(names_list))})", names_list).fetchall())
    except sqlite3.OperationalError:
        return None, "в базе нет реестра адресов ролей (role_sessions.session_id)"
    result = []
    for role in names_list:
        session_id = (recorded.get(role) or "").strip()
        if not session_id:
            result.append((role, "номер сессии не записан — сигнал отправить некуда"))
            continue
        record = mezo_sessions.find_by_session_id(store, session_id)
        if record is None:
            result.append((role, f"сессия {session_id[:14]}… не найдена в хранилище приложения"))
        elif record.archived:
            result.append((role, f"сессия {session_id[:14]}… в архиве"))
    return result, store.path


def find_open_fence(text: str):
    """Незакрытый блок кода в тексте записки: None, если всё закрыто, иначе (номер строки, её начало).

    Правила как у разметки Markdown, без библиотек (карточка 789):
      · вне блока строка, что после отступа начинается с трёх и более знаков ` или ~, ОТКРЫВАЕТ
        блок; запоминаются знак, длина ограничителя и номер строки;
      · внутри блока строку ЗАКРЫВАЕТ та, что после отступа состоит из ТОГО ЖЕ знака числом не
        меньше открывающего и больше ничего (кроме пробелов); остальное — содержимое блока,
        так что строка из трёх знаков внутри блока из четырёх блок не закрывает;
      · ограничитель НЕ в начале строки (цитата внутри текста) не считается вовсе;
      · строка, что начинается с ``` и несёт знак ` дальше («```код``` текст»), блок НЕ открывает:
        это код внутри строки. У ограничителя из ~ такого запрета нет.
    Строки считаются по \\n (как номера строк в редакторе); возврат каретки в конце строки срезается.
    Возвращает номер строки ОТКРЫВАЮЩЕГО ограничителя (с единицы) и первые 80 знаков этой строки.
    """
    fence = None                      # (знак, длина, номер строки, текст строки) открытого блока
    for number, line in enumerate(text.split("\n"), start=1):
        line = line.rstrip("\r")
        body = line.lstrip(" \t")
        if fence is None:
            if body[:3] in ("```", "~~~"):
                mark = body[0]
                length = len(body) - len(body.lstrip(mark))
                # «```код``` текст» в начале строки — код внутри строки, а не начало блока: у ограничителя
                # из ` в остатке строки знака ` не бывает. Без этого такая записка отклонялась бы зря.
                if mark == "`" and "`" in body[length:]:
                    continue
                fence = (mark, length, number, line[:80])
        else:
            mark, length = fence[0], fence[1]
            stripped = body.rstrip(" \t")
            if len(stripped) >= length and stripped == mark * len(stripped):
                fence = None
    return None if fence is None else (fence[2], fence[3])


# ── ЧЬИ ПИСЬМА НАЗВАНЫ В --reviewed (карточка #590) ────────────────────────────────────────────
# Признак «письмо написали мы» был у читающей стороны (guard-all.py не спрашивает разбора
# с наших писем, карточка #573) и не был у пишущей: отметку «разобрано» на своё же письмо запись
# принимала молча. Восемь таких строк сняты 07.09 по слову владельца; пока обе стороны не знают
# одного признака, та же беда возвращается тем же путём.
# Признак берётся из ОБЩЕГО места — bridge_letter.own_letter_sign, его же зовёт guard-all.py.
# ⚖️ Отказ — только когда письмо САМО называет автором наш контур (поле from шапки или первая
#    строка). Письмо без названного автора отметку принимает: неизвестное авторство — не «наше»,
#    и отказ здесь был бы хуже пропуска (пункт ③ критерия карточки). Письмо, которое нашим
#    делает одна папка, тоже принимается — со строкой об этом: по папке письмо соседа, положенное
#    в нашу исходящую, не отличить.
OWN_SIGN_WORDS = {"fields": "поле from в шапке письма называет наш контур",
                  "line": "первая строка называет автором наш контур",
                  "role": "первая строка вида «пишет РОЛЬ (наш контур)»"}


def reviewed_authorship(names, db_path):
    """Чьи письма названы в --reviewed. Возвращает (own, folder_only, unchecked):
      own ......... [(имя, слова признака, папка)] — каждое найденное письмо с этим именем само
                    называет автором наш контур; отметка на него отклоняется
      folder_only . [(имя, папка)] — автор в письме не назван, нашим его делает только папка
      unchecked ... [(имя, причина)] — проверить авторство нечем
    Письмо соседа и письмо без названного автора ни в один список не попадают."""
    own_name = None
    try:
        con = _open_before_write(db_path, "записка НЕ записана")
        try:
            row = con.execute("SELECT value FROM meta WHERE key = 'group_name'").fetchone()
        finally:
            con.close()
        own_name = (row[0] if row else "") or None
    except sqlite3.Error:
        own_name = None
    why = ""
    dirs = []
    if not own_name:
        why = "имя своего контура в базе не названо (meta.group_name)"
    else:
        # каталог контура — тот, чья база пишется; база вне каталога .mezosync — по расположению инструмента
        resolved = Path(db_path).resolve()
        if resolved.parent.name == ".mezosync":
            root = resolved.parent.parent
        else:
            try:
                root = mezo_paths.container_root(__file__)
            except SystemExit:
                root = None
        if root is None:
            why = "каталог контура не найден"
        else:
            dirs = bridge_letter.bridge_dirs(root)
            if not dirs:
                why = "каталога писем моста у контура нет"
    own, folder_only, unchecked = [], [], []
    for name in names:
        if why:
            unchecked.append((name, why))
            continue
        files = []
        if name == Path(name).name:        # имя с путём внутри в папках моста не ищем
            for bridges in dirs:
                try:
                    boxes = sorted(p for p in bridges.iterdir() if p.is_dir())
                except OSError:
                    boxes = []
                files += [box / name for box in boxes if (box / name).is_file()]
        if not files:
            unchecked.append((name, "письма с таким именем в папках моста нет"))
            continue
        signs = [bridge_letter.own_letter_sign(f, own_name) for f in files]
        if all(sign in OWN_SIGN_WORDS for sign in signs):
            own.append((name, OWN_SIGN_WORDS[signs[0]], files[0].parent.name))
        elif all(signs):
            box = next(f.parent.name for f, sign in zip(files, signs) if sign == "folder")
            folder_only.append((name, box))
    return own, folder_only, unchecked


# ── ЗАПИСЬ ДЕЛАЕТ СЛУЖБА (тело feed-write, подкоманда note: vnext/service/GordiWall/FeedWriteBody.Note.cs) ─────
# Скрипт проверяет, ставит подпись, собирает запрос и печатает; строку ленты и всё, что пишется тем же вызовом,
# служба пишет одной транзакцией и отвечает одной строкой JSON. Исходов вызова три, и они не сливаются:
#   · записано — код 0 и разборчивый ответ: печать по его фактам;
#   · не записано — служба отказала до записи или откатила всё (её строка и её код: 1, 64, 70) либо её нет (69);
#   · исход неизвестен — служба начала работу, а ответ не разобран (мусор, неизвестный код, обрыв): записка МОГЛА
#     лечь. Код свой, чтобы его не прочли ни как «записано», ни как «не записано»: повтор вслепую дал бы вторую
#     копию, а отказ от повтора — потерю. Повтор без --again ловит проверка дубля (код 3) — значит, он безопасен.
UNKNOWN_OUTCOME_CODE = 6
NO_SERVICE_CODE = 69
DRY_FINISH_HEAD = "⟨ХОЛОСТОЙ ПРОГОН ЗАВЕРШЁН⟩"


def _note_answer(out: str, request: dict):
    """Ответ службы → словарь, если он сходится с запросом; иначе None (исход неизвестен).

    Сходится — значит, одна строка JSON-объекта, и каждый факт, по которому печатает скрипт, назван и допустим:
    номер записки (целое больше нуля) — когда записку просили; имена отмеченных писем — те же и тем же порядком;
    адресатов записано столько, сколько названо; resolves, ack и status — из своих перечней; холостой ли прогон —
    как просили; статус по --poll записан, когда его просили."""
    lines = out.splitlines()
    if len(lines) != 1:
        return None
    try:
        answer = json.loads(lines[0])
    except ValueError:
        return None
    if not isinstance(answer, dict) or answer.get("dry_run") is not bool(request["dry_run"]):
        return None
    note = request["note"]
    if note is None:
        if answer.get("id") is not None:
            return None
    else:
        note_id = answer.get("id")
        if type(note_id) is not int or note_id <= 0:
            return None
        if answer.get("reviewed") != note["reviewed"]:
            return None
        if answer.get("addressees") != len(note["to"]) + len(note["cc"]):
            return None
        if answer.get("resolves") not in (("set", "missing") if note["resolves"] else (None,)):
            return None
        if answer.get("ack") not in (("set", "already", "missing") if note["ack"] is not None else (None,)):
            return None
        status = answer.get("status")
        if status not in (("set", "failed") if note["status_template"] is not None else (None,)):
            return None
        if status == "failed" and not isinstance(answer.get("status_reason"), str):
            return None
    if request["poll"] is not None and answer.get("poll") is not True:
        return None
    return answer


def _stop_without_service(lost: str):
    """Службы нет, и от этого вызова в базе нет ничего. Канал не изобретать, как у отклонённого --md ниже: сказать
    владельцу и остановиться. Причину отказа к этому мигу уже напечатал тот, кто службу звал."""
    print(f"⛔ {lost}; скажи владельцу живым словом и остановись: запись в ленту делает служба контура, "
          f"а она не нашлась или не запустилась.", file=sys.stderr)
    print("   👉 Канал НЕ изобретай. Служба ставится ДО инструментов: сначала её собирают и проверяют, потом "
          "обновляют скрипты (порядок — в UPGRADE.md выпуска).", file=sys.stderr)
    sys.exit(NO_SERVICE_CODE)


def _open_before_write(db_path, lost: str):
    """Соединение чтения для проверок ДО записи. Служба нужна уже им, поэтому её отсутствие видно здесь, а не при записи:
    слова и код — те же."""
    try:
        return mezo_read.connect(db_path, __file__, timeout=5)
    except mezo_read.NoService:
        _stop_without_service(lost)


def _write_by_service(request: dict) -> dict:
    """Позвать службу и вернуть разобранный ответ. Не записано или исход неизвестен — слова и выход с кодом."""
    lost = "записка НЕ записана" if request["note"] is not None else "статус роли НЕ записан"
    dry = bool(request["dry_run"])
    code, out, err = mezo_wall.call_body(__file__, "feed-write", request)
    # Строки холостого прогона служба печатает так же, как скрипт: скрипт свои уже напечатал (dryrun.announce),
    # и вторую пару человек увидел бы лишней. Прочее из потока ошибок службы показывается как есть.
    err_lines = [line for line in err.splitlines()
                 if not (dry and (line == dryrun.BANNER or line.startswith(DRY_FINISH_HEAD)))]

    if code == 0:
        answer = _note_answer(out, request)
        if answer is not None:
            for line in err_lines:
                print(line, file=sys.stderr)
            return answer
    elif code == NO_SERVICE_CODE:
        for line in err_lines:
            print(line, file=sys.stderr)
        _stop_without_service(lost)
    elif code in (1, 64) or (code == 70 and err_lines and err_lines[0].startswith(lost)):
        # Служба отказала до записи (1 — базы нет, 64 — запрос не принят) или откатила всё (70, её строка
        # начинается словами о том, что не записано): в базе нет ничего от этого вызова
        sys.stdout.write(out)
        sys.stdout.flush()
        for line in err_lines:
            print(line, file=sys.stderr)
        if code == 64:
            print(f"⛔ {lost}: служба не приняла запрос. Если служба старше этого инструмента — сначала собери и "
                  f"проверь службу его выпуска (порядок — в UPGRADE.md выпуска).", file=sys.stderr)
        sys.exit(code)

    # Исход неизвестен: служба запускалась, а ответ не разобран — записка могла лечь
    sys.stdout.flush()
    if dry:
        print("⛔ исход неизвестен — холостой прогон: живая база не менялась, но ответ службы не разобран; "
              "настоящая отправка с той же службой дала бы тот же сбой.", file=sys.stderr)
    elif request["note"] is not None:
        print("⛔ исход неизвестен — посмотри ленту; повтор без --again поймает проверка дубля (код 3)",
              file=sys.stderr)
    else:
        print("⛔ исход неизвестен — посмотри статус роли; повтор --poll безвреден: он перезаписывает ту же строку",
              file=sys.stderr)
    said = " · ".join(part for part in (out.strip()[:300], " ".join(err_lines)[:300]) if part)
    print(f"   служба: код {code}; ответ: {said or 'пусто'}", file=sys.stderr)
    sys.exit(UNKNOWN_OUTCOME_CODE)


# Грубый отбор: называет ли записка карточку номером. Точный разбор ссылок — у службы (CardsTurn.cs)
_CARD_REF = re.compile(r"карточ(?:к|ек)\w*[\s.]+#\d", re.IGNORECASE)
_QUENCH_LIMIT_S = 30     # дольше подсказка ждать не вправе: подтверждение «OK #N» печатается после неё


def _print_quenched(db_path, msg_id: int, body: str) -> None:
    """Что эта записка погасила из «нового» на карточках своей роли. Записка уже отправлена: любой отказ здесь —
    строка, а не код выхода."""
    if not _CARD_REF.search(body or ""):
        return
    import subprocess
    try:
        code, out, err = mezo_wall.call_body(__file__, "backlog-read",
                                             {"cmd": "quenched", "db": str(db_path), "env_role": None, "note": msg_id},
                                             timeout=_QUENCH_LIMIT_S)
    except subprocess.TimeoutExpired:
        code, out, err = 1, "", f"служба не ответила за {_QUENCH_LIMIT_S} с"
    except Exception as e:                 # noqa: BLE001 — отправленную записку сбой подсказки не портит
        code, out, err = 1, "", str(e)
    if code != 0:
        said = " ".join((err or out).split())[:300]
        print(f"что погашено — не посчитано: {said or f'служба ответила кодом {code}'}")
    elif out.strip():
        print(out.rstrip("\n"))


def _look_at_addressees(db_path, named, everyone, writer_role):
    """После записи: кто из адресатов давно молчит и до кого не дойдёт сигнал. Возврат — (спящие, недостижимые, почему
    недостижимые не сверены). Записка уже в базе, поэтому отказ службы здесь — строка, а не код выхода."""
    try:
        conn = mezo_read.connect(db_path, __file__, timeout=5, quiet=True)
        sleeping = sleeping_addressees(conn, named)
        unreachable, store_note = unreachable_addressees(conn, everyone, writer_role)
        conn.close()
        return sleeping, unreachable, store_note
    except mezo_read.NoService as e:
        print("⚠️ давно ли молчат адресаты, не проверено: служба не ответила", file=sys.stderr)
        return [], None, f"служба не ответила — {e}"


def _count_refusal(args, check):
    """Отказ самого скрипта, до службы: её отказы она считает сама."""
    mezo_refusals.count(__file__, args.db, args.role, "feed:note", check, dry_run=args.dry_run)


def main():
    # ⚰️ БЫЛО: «Записать сообщение в mezosync.db + md-канал». Заявка @RCC 2026-08-13 10:06 UTC,
    # первым же прогоном после воскрешения: печатная форма расходилась с тем, чему учит решето.
    # 🎯 Флаги --md/--no-md (⚰️ СНЯТЫ 2026-08-08 16:53 UTC) надгробия в своих подсказках несут —
    # а ОПИСАНИЕ инструмента, которое читается ПЕРВЫМ и целиком, обещало канал, замороженный
    # 16.07 и снятый 08.08. ⚠️ Пометку снятия держать В ЭТОЙ ЖЕ СТРОКЕ: проверка соседние
    # намеренно не читает, и первая редакция этого комментария зажгла его сама (11.08 — тот же класс).
    # 📌 Класс: надгробие на частности не спасает заголовок. Смотрят сверху вниз.
    # 🪤 Даты донора («заморожен 2026-07-16», «снят 2026-08-08») стояли здесь впечатанными и
    # читались свежим контуром как ЕГО история (заявка dominal 2026-09-26 00:47 UTC). Теперь —
    # без чужих дат: где правило о заморозке md действует, его час покажет set-rule.py --show.
    # 🪤 «единственный источник правды» стояло здесь безусловно — и у контура на фазе 1–2
    # перехода (md главные) противоречило его правилу (issue #37). Какая сторона главная,
    # зависит от фазы; её печатает md-phase.py, а здесь — только то, что верно в любой фазе.
    parser = argparse.ArgumentParser(
        description="Записать сообщение в ленту mezosync.db. В файлы механизм не пишет ни в какой "
                    "фазе перехода md → база: где фаза 1–2 (md главные), md-половину пишет роль своей "
                    "рукой; фазу и главную сторону печатает md-phase.py. Аварийного выхода к файлам нет: "
                    "база недоступна — зови владельца живым словом и остановись, канал не изобретай.")
    # R15a: --db БОЛЬШЕ НЕ ОБЯЗАТЕЛЕН. Путь резолвится от расположения СКРИПТА (mezo_paths),
    # а не от текущего каталога. Повод — три срабатывания за одну смену: CORE #2669 и ING #2673
    # (`can't open file`, CWD уехал после dotnet/cd в под-репо; у ING это ЗАПИСАНО в слепке — и
    # протекло дважды), COORD #2683 (укусило через 4 минуты после внесения класса в план).
    # ⚠️ Тихий подкласс дороже громкого: PROTO #2691/#2693 — относительный --db не упал и не создал
    # фантом, а МОЛЧА попал в другую живую БД (путь случайно совпал) и вернул честный «OK #2691».
    # Абсолютные --db продолжают работать как раньше — обратная совместимость полная.
    parser.add_argument("--db", default=None, help="Путь к mezosync.db (по умолчанию — рядом со скриптом)")
    parser.add_argument("--role", required=True, help="Роль писателя (COORD, CORE, ...)")
    parser.add_argument("--full", action="store_true",
                        help="печатать общие подсказки (в т.ч. хвост про неразрешимые ссылки, "
                             "карточка #586) полностью, даже если этой роли уже показывались")
    parser.add_argument("--body", help="Текст сообщения (markdown). Для длинного текста — --file")
    parser.add_argument("--file", help="Файл с текстом ноты (дифф ING #2036, применён 16.07 18:38 UTC). "
                        "Причина: bash МОЛЧА ест бэктики в --body (подстановка команд) — покалечены "
                        "броадкасты COORD #2023 и ING #2111. Файл минует shell-обработку целиком.")
    parser.add_argument("--tags", default="", help="Теги через запятую (F-24,TRACK-X)")
    parser.add_argument("--priority", default="normal", choices=["normal", "high", "critical"])
    # Правило critical-needs-basis (слово владельца 26.08.2026 18:05 UTC, чат PROTO;
    # замер: 86 из 89 живых critical основание УЖЕ несли — узаконена практика, не введена
    # новая). Квоты на high/critical НЕТ и не вводится: она наказывала бы аврал.
    parser.add_argument("--basis", default="", metavar="ЧЕМ",
                        help="critical: чем обосновано (слово владельца с часом UTC · авария · "
                             "что сломано). Ляжет ПЕРВОЙ строкой тела; без него critical "
                             "отклоняется ДО записи. high не требует ничего")
    parser.add_argument("--again", metavar="ПРИЧИНА",
                        help="осознанно повторить записку, текст которой уже отправлен: причина уйдёт в ленту первой строкой")
    # ── ТРИ РУЧКИ К СОСУДАМ, ВНЕСЁННЫМ НАКАТОМ (замер @PROTO #3089: все три пусты при 90 нотах,
    # потому что писать в них было нечем). Все НЕОБЯЗАТЕЛЬНЫЕ: старые вызовы ролей и их сохранённой памяти
    # работают без единой правки — иначе ручка сломала бы то, ради чего заводилась.
    # ⚠️ СПРАВКА ПРИВЕДЕНА К КОДУ по находке @TAXO #3101. Первая редакция обещала «адресат задан
    # полем, а НЕ пересказан прозой» — а список адресатов как лежал в теле ноты, так и лежит:
    # таблицы адресатов в базе НЕТ ВОВСЕ (шаг 002 накатил ПРИЗНАК, сосуд под имена не приехал).
    # ⇒ Роль, прочитавшая ту справку, была бы уверена, что адресация стала структурной.
    # Класс мой же, из #2869: учащая строка, ОБОГНАВШАЯ механизм, — такая же ложь, как отставшая.
    # За семь часов второй экземпляр у меня: утром это была справка про --db.
    # ✅ СОСУД ПРИЕХАЛ 2026-08-08 по слову владельца «сделай адресата полем» (11:50 UTC).
    # Прежняя редакция ПРИНИМАЛА имя и ВЫБРАСЫВАЛА его: ставила лишь метку 'field'.
    # Это ровно тот дефект, который ловит guard-printed-names: «флаг принимает значение,
    # которое код только проверяет на истинность». Теперь имена доезжают до таблицы.
    # Карточка 596: повтор флага НАКАПЛИВАЕТ (прежде молча оставалось последнее имя — адресаты
    # терялись при больше одного имени на флаг). Справка — теми же словами, что у --reviewed.
    parser.add_argument("--to", action="append", default=None,
                        help="кому ОБРАЩЕНА записка: роли (несколько — повтором флага ИЛИ через "
                             "запятую; обе формы равны). Имена ложатся в message_addressee "
                             "(kind='to') и по ним строится отбор «только моё»")
    parser.add_argument("--cc", action="append", default=None,
                        help="кто В КОПИИ: роли (несколько — повтором флага ИЛИ через запятую; "
                             "обе формы равны). Отличие от --to — "
                             "весь смысл: замер 08.08 показал, что роль названа "
                             "в 132 записках из 145, а ОБРАЩАЮТСЯ к ней в 24")
    parser.add_argument("--save-state", metavar="ФАЙЛ",
                        help="сохранить §state памяти роли ТЕМ ЖЕ вызовом (мера ② варианта А, "
                             "слово владельца 2026-08-08 16:19 UTC). Зовёт живой save-phoenix "
                             "со всеми его отказами — своей копии защит здесь нет намеренно")
    parser.add_argument("--save-plan", metavar="ФАЙЛ",
                        help="то же для §plan. План приказывает в будущее и протухает быстрее "
                             "состояния — замер 07.08: планы устаревали за ЧАСЫ, не за сутки")
    parser.add_argument("--reply-to", type=int, metavar="ID",
                        help="на какую ноту отвечаю — связывает ответ с вопросом в тред")
    parser.add_argument("--resolves", action="store_true",
                        help="эта нота ОТМЕНЯЕТ то, что сказано в --reply-to. Класс @CORE #3087:"
                             " отменённое утверждение живёт в ленте наравне с действующим,"
                             " и читающий вразбивку берёт его как истину")
    parser.add_argument("--task", type=int, metavar="N",
                        help="номер карточки, которой касается записка")
    # ⚰️ Здесь стояло объявление БЕЗ накопления: три «--reviewed X» подряд молча
    # оставляли последнее имя, а роль читала строку об одном записанном жесте как
    # подтверждение ВСЕЙ операции (карточка #253, COORD 25.08: названо 3, записано 1,
    # о двух не сказано). Повтор флага — обычная форма «нескольких значений», и молча
    # терять её нельзя. Теперь копятся ОБЕ формы: повтор флага И список через запятую.
    parser.add_argument("--reviewed", action="append", default=None, metavar="ФАЙЛ",
                        help="Я ПРОЧЁЛ И РАЗОБРАЛ записку моста <ФАЙЛ> (несколько — повтором"
                             " флага ИЛИ через запятую; обе формы равны)."
                             " Гасит признак «записка моста без ноты» ЖЕСТОМ, а не"
                             " упоминанием имени: замер @opssre 07.08 16:36 UTC — прежде признак"
                             " гасило ЛЮБОЕ появление имени файла в ленте, и погасила его его же"
                             " жалоба на то, что записку никто не разобрал. Цитата не разбор."
                             " Отметка на письмо, которое написал НАШ ЖЕ контур, отклоняется до"
                             " записи: разбора с наших писем проверка моста не спрашивает.")
    dryrun.add_argument(parser)
    parser.add_argument("--md-dir", default=None,
                        help="⛔ прежний каталог md-файлов ленты. Флаг принимается, но писать "
                             "в файлы механизм не станет: у контура-донора канал заморожен, а выход "
                             "снят (правило md-to-sqlite-phased-cutover — где оно действует). "
                             "Оставлен, чтобы старые команды не падали «unrecognized arguments».")
    # ═══ ФАЗА 4 (md-off), 2026-07-16 16:58 UTC ═══
    # md-половина БОЛЬШЕ НЕ ПИШЕТСЯ ПО УМОЛЧАНИЮ. Рукописные sync.*.md заморожены.
    # Объявлено для ВСЕХ 8 ролей сразу (правило md-to-sqlite-phased-cutover v2: роль не
    # бросает md односторонне — только после объявления фазы для всех). Основание — живое
    # слово владельца в чате COORD: «take a decision to move on» (12:50) · «добивай переход»
    # (16:47) · «я ожидаю что ты проактивно доделаешь эту систему» (16:54).
    #
    # ГЕЙТ, ЗАКРЫТЫЙ ПЕРЕД ЭТИМ (артефактами, не рапортом):
    #   · воскрешение из БД 8/8 по 7 секций; launcher никого не шлёт в md; read-phoenix.py
    #     построен (читателя таблицы phoenix НЕ СУЩЕСТВОВАЛО — её читал только stats.py)
    #   · 4 живых указателя на md внутри памятей вычищены (GRF/plan, CORE/rebirth, ING/plan,
    #     ING/rebirth) — 2 из них навели МЫ САМИ, меняя механизм под ролями
    #   · бэкап БД с ПРЕДЪЯВЛЕННЫМ восстановлением ИЗ УДАЛЁНКИ · UTC везде · ACK 7/7
    #   · sync.rules.md генерируется из БД (5 часов до этого он ЛГАЛ, держа отозванное правило)
    #
    # ⚰️ --md БОЛЬШЕ НЕ АВАРИЙНЫЙ ВЫХОД. Владелец 2026-08-08 16:53 UTC снял страховку вместе
    # с завершением перехода (правило md-to-sqlite-phased-cutover v5, замок владельца):
    # «НЕ изобретать канал молча — сказать владельцу живым словом и остановиться».
    # ⚠️ Флаг НЕ УДАЛЁН намеренно: он живёт в чужой сохранённой памяти и промптах, и молчаливое
    # исчезновение дало бы «unrecognized arguments» — отказ инструмента, который роль
    # прочтёт как поломку тулкита и пойдёт искать обход. Отказ обязан назвать ПРИЧИНУ.
    parser.add_argument("--md", action="store_true",
                        help="⛔ СНЯТ (у контура-донора — словом владельца, правило "
                             "md-to-sqlite-phased-cutover). Вызов будет отклонён с объяснением: "
                             "если база недоступна — зови владельца живым словом, не пиши в файлы.")
    parser.add_argument("--no-md", action="store_true",
                        help="(устарел, no-op) В файлы механизм и так не пишет. Флаг принимается "
                             "молча, чтобы не падали старые команды ролей — в том числе те, что записаны "
                             "в их сохранённой памяти.")
    # ═══ HEARTBEAT (слово владельца 16.07 19:23 UTC через TAXO #2189; дизайн — 5 голосов) ═══
    # POLL умер вместе с md-каналами (жил ПОСЛЕДНЕЙ строкой файла — файлы заморожены Ф4).
    # Состоянию не место в ленте: 143 POLL-строки в одном канале = 143 ноты-мусора, «состояние,
    # положенное в ленту, мутирует в историю самого себя» (TAXO). Здесь — ОДНА строка на роль,
    # перезапись. Смотреть: SELECT * FROM role_status (или generated/sync.<роль>.md, после
    # терминатора). «Жива и работаю» теперь отличимо от «выпала» без крика нотой.
    parser.add_argument("--poll", default=None, metavar="СТАТУС",
                        help="Обновить heartbeat роли (одна строка на роль, перезапись; таблица "
                             "role_status). Можно БЕЗ ноты, можно вместе с нотой.")
    # ═══ ACK-в-ноте (запрос TAXO #2181, вердикт COORD 19:47 UTC) ═══
    # 4 из 4 исполнивших CTA #2153 не нажали ACK: работа — в ноте, подтверждение — отдельным
    # вызовом, и его забывают ИМЕННО добросовестные (глубина разбора создаёт иллюзию, что второе
    # действие уже случилось — RCC #2140). Ответ и след — ОДНИМ действием. Явный флаг, НЕ парсинг
    # тела: регексп ловил бы ЦИТАТУ «CTA исполнен» (11 ложняков за день на классе «форма≠смысл»).
    parser.add_argument("--ack", type=int, default=None, metavar="ID",
                        help="Вместе с нотой проставить ACK broadcast-ноты #ID (broadcast_acks). "
                             "ACK без ноты — по-прежнему read-broadcasts.py --ack.")
    parser.add_argument("--allow-open-fence", action="store_true",
                        help="Пропустить записку с НЕЗАКРЫТЫМ блоком кода (ограничитель из ``` или ~~~ "
                             "в начале строки открыт и до конца текста не закрыт). Без флага такая "
                             "записка отклоняется кодом 2 до всякой записи: оборванный при сборке "
                             "текст иначе уходит в ленту как законченный. С флагом записка идёт, "
                             "а в выводе остаётся предупреждение с номером и началом строки.")
    parser.add_argument("--word-hour-reason", default=None, metavar="ПРИЧИНА",
                        help="Отправить записку, где часом слова владельца назван час вопроса, а не ответа. Без флага "
                             "такая записка отклоняется кодом 1 до всякой записи, с готовой заменой часа. Причина "
                             "ложится строкой в конец самой записки: её увидит читатель. Часа вопроса сверка не "
                             "нашла — ключ не нужен, о чём и сказано, а записка уходит без причины.")
    args = parser.parse_args()

    # Валидация сочетаний: нота = ровно одно из --body/--file; --poll может идти один;
    # --ack — только вместе с нотой (подтверждение без ответа — read-broadcasts.py).
    if args.body and args.file:
        print("ERR: --body и --file одновременно нельзя", file=sys.stderr)
        sys.exit(1)
    has_note = bool(args.body) or bool(args.file)
    if not has_note and not args.poll:
        print("ERR: нужно ровно одно из --body / --file (или --poll для heartbeat без ноты)",
              file=sys.stderr)
        sys.exit(1)
    if args.ack is not None and not has_note:
        print("ERR: --ack идёт вместе с нотой; подтверждение без ноты — read-broadcasts.py --ack",
              file=sys.stderr)
        sys.exit(1)
    # --reviewed тоже только вместе с нотой: жест разбора обязан оставить СЛЕД в ленте,
    # иначе получится тихое гашение признака, а это ровно тот дефект, который он лечит.
    # ⛔ Громко, а не молча: без этой проверки флаг при --poll просто ничего бы не сделал,
    # и роль ушла бы уверенной, что разбор записан.
    if args.reviewed and not has_note:
        print("ERR: --reviewed идёт вместе с нотой: разбор без следа в ленте — тихое гашение",
              file=sys.stderr)
        sys.exit(1)
    _hour_reason = " ".join((args.word_hour_reason or "").split())
    if args.word_hour_reason is not None and not (has_note and _hour_reason):
        print("ERR: --word-hour-reason идёт вместе с запиской, и причина в нём не пустая: её увидит читатель записки",
              file=sys.stderr)
        sys.exit(1)
    if args.file:
        src = Path(args.file)
        if not src.exists():
            print(f"ERR: файл ноты не найден: {src}", file=sys.stderr)
            sys.exit(1)
        args.body = src.read_text(encoding="utf-8")

    # ── НЕЗАКРЫТЫЙ БЛОК КОДА — отказ ДО любой записи и прочих побочных действий (карточка 789).
    # Текст оборван при сборке: открытый в начале строки ограничитель без закрывающего, и записка
    # уходила в ленту как законченная, код 0, об обрыве ни слова. Проверка стоит сразу после
    # получения текста (из --file и из --body — других путей входа у инструмента нет) и ДО
    # основания critical: оно дописывает строку сверху и сдвинуло бы номера строк. Холостой
    # прогон судит так же: иначе проба «пройдёт» там, где настоящая отправка отказала бы.
    if has_note:
        _open_fence = find_open_fence(args.body)
        if _open_fence:
            _fence_line, _fence_text = _open_fence
            if not args.allow_open_fence:
                print(f"ERR: незакрытый блок кода: строка {_fence_line} открывает блок "
                      f"«{_fence_text}», а закрывающего ограничителя в тексте нет. Записка НЕ "
                      f"записана. Если обрыв намеренный — повтори с флагом --allow-open-fence.",
                      file=sys.stderr)
                _count_refusal(args, "open-fence")
                sys.exit(2)
            print(f"⚠️ незакрытый блок кода пропущен по --allow-open-fence: строка {_fence_line} "
                  f"открывает блок «{_fence_text}», закрывающего ограничителя нет")

    # ── CRITICAL ТРЕБУЕТ ОСНОВАНИЯ (правило critical-needs-basis, 🔒owner, 26.08.2026).
    # Отказ ДО записи: нота-призрак не рождается. Читающий critical первым делом
    # спрашивает «почему это срочно» — ответ обязан стоять до текста, первой строкой.
    if has_note and args.priority == "critical":
        if len(args.basis.strip()) < 12:
            print("⛔ CRITICAL БЕЗ ОСНОВАНИЯ ОТКЛОНЁН: нужен --basis «чем обосновано»")
            print("   (не короче 12 знаков — слово владельца с часом UTC · авария · что сломано).")
            print("   Основание ляжет ПЕРВОЙ строкой тела: читающий critical первым делом")
            print("   спрашивает «почему это срочно», и ответ обязан быть до текста.")
            print("   Если основания нет — это high, и high не требует ничего.")
            print("   Правило: set-rule.py --key critical-needs-basis --show")
            _count_refusal(args, "no-basis")
            sys.exit(4)
        args.body = f"[основание critical: {args.basis.strip()}]{NEWLINE}{args.body}"

    # Регистр роли нормализуется на входе: writer_role нигде не сверяется со списком,
    # и «--role core» молча завёл бы ДЕВЯТОГО писателя. Тот же класс, что отметки прочитанного
    # в нижнем регистре (EYE #2063) — заряженное ружьё разряжаем до выстрела (П1, слово владельца 16.07 18:07 UTC).
    args.role = args.role.upper()


    # Путь к БД — тоже нормализация входа, и по той же причине, что регистр роли: заряженное
    # ружьё разряжаем ДО выстрела. resolve_db резолвит от расположения СКРИПТА (не от CWD):
    # абсолютный --db берётся как есть, относительный — от корня мезосинка, отсутствующий —
    # дефолт рядом со скриптом. Несуществующий путь = ГРОМКАЯ ошибка, а не тихая пустая БД.
    args.db = str(resolve_db(args.db, __file__))

    db_path = Path(args.db)
    if not db_path.exists():
        print(f"ERR: БД не найдена: {db_path}", file=sys.stderr)
        sys.exit(1)

    # ── ОТМЕТКА «РАЗОБРАНО» НА СВОЁ ЖЕ ПИСЬМО — отказ ДО любой записи (карточка #590).
    # Стоит до предупреждения о ссылках: оно пишет в базу отметку показа, а отклонённый вызов
    # не должен оставить в ней ничего. Отклоняется вызов ЦЕЛИКОМ, и при списке имён тоже:
    # записка с частью отметок читалась бы как подтверждение всех. Холостой прогон судит так же.
    _reviewed_names = ([n.strip() for piece in args.reviewed for n in piece.split(",") if n.strip()]
                       if args.reviewed else [])
    _own_letters, _folder_only, _unchecked = (reviewed_authorship(_reviewed_names, db_path)
                                             if _reviewed_names else ([], [], []))
    if _own_letters:
        for _name, _words, _box in _own_letters:
            print(f"ERR: отметка «разобрано» отклонена: {_name} написал наш же контур "
                  f"({_words}; лежит в папке {_box}).", file=sys.stderr)
        print("     Своё письмо разбирать незачем: проверка моста с наших писем разбора не "
              "спрашивает. Записка НЕ записана — убери названное из --reviewed и повтори.",
              file=sys.stderr)
        _count_refusal(args, "own-letter")
        sys.exit(2)

    # ── ЧАС СЛОВА ВЛАДЕЛЬЦА — отказ ДО любой записи, поэтому раньше предупреждения о ссылках: оно
    # пишет в базу отметку показа. Холостой прогон судит так же.
    if has_note:
        if word_hour_is_question(args.body):
            if not _hour_reason:
                print("ERR: записка НЕ записана: часом слова владельца назван час вопроса. Поставь час из строки «Замена» и "
                      "повтори.\n     Час вопроса назван нарочно — добавь --word-hour-reason \"ПРИЧИНА\": она ляжет строкой "
                      "в саму записку.", file=sys.stderr)
                _count_refusal(args, "word-hour")
                sys.exit(1)
        elif _hour_reason:
            print("ℹ️ ключ --word-hour-reason не понадобился: часа вопроса сверка не нашла, причина в записку не вписана",
                  file=sys.stderr)
            _hour_reason = ""

    # ⚠️ ПРЕДУПРЕЖДЕНИЕ О НЕРАЗРЕШИМЫХ ССЫЛКАХ — ДО записи, а не после (правило task-discipline
    # v3, слово владельца 07.08 13:01 UTC). Стоит здесь, потому что чинится это ТОЛЬКО сейчас:
    # исторические ноты не переписываются, и после «OK #NNNN» предупреждение стало бы упрёком
    # без применения.
    # 📏 Повод не умозрительный — замер @PROTO: в последних 200 записках 166 несут неразрешимые
    # ссылки (83 %) против 66 % у карточек. Болезнь сильнее ИМЕННО в ленте, то есть ровно здесь.
    # ⛔ НЕ блокирует: warn_dangling не трогает код выхода. Так решил владелец, и это верно
    # по цене ошибки — отказ по регулярке бил бы по законному тексту («миграция #038»).
    # 🪤 Позиция СМЕЩЕНА на несколько строк вниз (карточка #586): роль обязана быть УЖЕ
    # НОРМАЛИЗОВАНА (верхний регистр), а БД — УЖЕ РАЗРЕШЕНА (args.db), чтобы отметка показа
    # общей лекции легла в ТУ ЖЕ базу, которой пишет сама нота, а не в живую по умолчанию.
    # Порядок относительно самой ЗАПИСИ ноты (ниже по файлу) не изменился ни на строку.
    warn_dangling(args.body, label="нота", role=args.role, full=args.full, db=args.db)

    tags_list = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []
    tags_json = json.dumps(tags_list, ensure_ascii=False)

    # ── ПОЛОВИНА 1: SQLite (PRIMARY). Всё, что ниже, её уже не касается.
    # Скрипт базу только читает, а холостую запись откатывает служба: копия базы в памяти скрипту не нужна
    if args.dry_run:
        dryrun.announce()
    conn = _open_before_write(db_path, "записка НЕ записана" if has_note else "статус роли НЕ записан")
    # 🪤 ХОЛОСТОЙ ПРОГОН НЕ ВПРАВЕ ГОВОРИТЬ «ЗАПИСАНА» (карточка #726, проба PROTO 2026-10-18
    # 21:29 UTC): dryrun печатает «НИЧЕГО НЕ ЗАПИСАНО» на выходе, а строки ниже без этой
    # пометки следом печатали «Записка ЗАПИСАНА» и «OK #1» — номер из копии в памяти выглядел
    # номером настоящей записки. Два противоположных утверждения об одном вызове, и последнее
    # ложное. ⇒ каждое подтверждение записи ниже в холостом прогоне говорит «НЕ записана»
    # и что было бы при отправке.
    dry = bool(args.dry_run)

    # 🎯 ВРЕМЯ ПОДСТАВЛЯЕТ ИНСТРУМЕНТ, А НЕ РОЛЬ (слово владельца 2026-08-08 16:53 UTC).
    # ОДНО И ТО ЖЕ значение идёт и в подпись, и в колонку timestamp ⇒ разойтись они не могут
    # ПО ПОСТРОЕНИЮ. Прежде подпись писалась рукой из подсказки среды (местное время
    # с поправкой), и расхождение в два часа выглядело совершенно безупречно.
    # 🪤 Первая редакция стояла ВЫШЕ по коду — до открытия базы — и падала на `conn`.
    #    Упало громко и сразу; будь на её месте «тихий» дефект, он уехал бы в живую ленту.
    _now_utc = conn.execute("SELECT datetime('now')").fetchone()[0]
    _stamped = None
    _hdr_warns, _hdr_checked = [], 0
    _shift_min, _shift_times = None, []
    if has_note:
        _shift_min, _shift_times = times_on_signature_shift(args.body, _now_utc)
        args.body, _stamped = stamp_signature(args.body, args.role, _now_utc)
        if _hour_reason:            # после подписи и НАД ней: подпись ищут в последней строке
            _text, _, _sign = args.body.rstrip().rpartition(NEWLINE)
            args.body = (f"{_text.rstrip()}{NEWLINE * 2}[час слова владельца оставлен как есть: {_hour_reason}]"
                         f"{NEWLINE * 2}{_sign}{NEWLINE}")
        _hdr_warns, _hdr_checked = check_header_times(args.body, _now_utc)

    # ── СЛОВАРЬ АДРЕСАТОВ: разбор и сверка ДО записи (карточка #258) ──────────────
    # Отказ обязан прийти РАНЬШЕ вставки: записка с адресатом-опечаткой уже отправлена,
    # уже видна в ленте как адресованная — и уже не дошла никому. Отменить её нечем.
    _to_names = parse_names(args.to)
    _cc_names = parse_names(args.cc)
    _to_names, _cc_names, _to_all, _refused = check_addressees(conn, _to_names, _cc_names)
    if has_note and _refused:
        print(_refused)
        _count_refusal(args, "unknown-addressee")
        sys.exit(5)

    # ── ⛔ ОДНА И ТА ЖЕ ЗАПИСКА ДВАЖДЫ. Замер @COORD 18.08 (записка #3635 ②): за один день
    # ТРИ пары одинаковых записок у ТРЁХ разных ролей — тексты совпадали целиком, различалась
    # только минута в подписи, которую ставит сам механизм. Третья пара случилась через ТРИ
    # МИНУТЫ после того, как против этого завели правило, — то есть правилом класс не лечится:
    # роль не помнит, отправила ли она уже, а лента длинная и ответ приходит не сразу.
    # ⚖️ Поэтому механизм, а не дисциплина: сравнивается тело БЕЗ подписи времени (иначе две
    # соседние минуты выглядят разными записками), в окне последних 30 минут, у того же автора.
    # Отказ НАЗЫВАЕТ НОМЕР уже отправленной — роли нужно не «нельзя», а «вот она».
    # Осознанный повтор возможен: --again с причиной, она уходит в ленту как часть записки.
    if has_note:
        _since = datetime.fromisoformat(_now_utc) - timedelta(minutes=30)
        _fresh = conn.named("feed-own-all", role=args.role, since=f"{_since:%Y-%m-%d %H:%M:%S}").fetchall()
        _mine = _strip_signature(args.body)
        for _id, _ts, _old, _tags in reversed(_fresh[-20:]):      # новые сначала
            if _strip_signature(_old) != _mine:
                continue
            if args.again:
                args.body = (f"🔁 ПОВТОР записки #{_id} ({_ts[:16]} UTC), причина: {args.again}"
                             + NEWLINE * 2 + args.body)
                break
            print(f"⛔ ЭТО ТА ЖЕ ЗАПИСКА, ЧТО #{_id} ({_ts[:16]} UTC) — тело совпадает целиком,",
                  file=sys.stderr)
            print("   различалась бы только подпись времени. Отправка ОТМЕНЕНА.", file=sys.stderr)
            print(f"   · если ответа нет — он не появится от второй копии: смотри #{_id};",
                  file=sys.stderr)
            print("   · если повтор нужен осознанно — добавь --again \"почему\", причина",
                  file=sys.stderr)
            print("     уйдёт в ленту первой строкой, и читающий поймёт, зачем читать дважды.",
                  file=sys.stderr)
            _count_refusal(args, "duplicate")
            sys.exit(3)

    msg_id = None
    _note = None
    if has_note:
        # ── РУЧКА К МЕХАНИЗМАМ ПЕРЕВОДА (замер @PROTO #3089, правка COORD 2026-08-06).
        # Накат внёс три сосуда — адресат полем, треды, связь записки с задачей — и через
        # 2 ч 36 мин все три оказались ПУСТЫ при 90 новых нотах. Причина не лень ролей:
        # этот INSERT писал ровно четыре поля, и связать ответ с вопросом было НЕЧЕМ.
        # 🔴 И тот же замер опроверг МОЙ вывод из #3091: я объяснил мёртвый `resolved`
        # (1 запись из 1659) тем, что «поле, требующее ручного действия, не заполняется».
        # Верная причина проще и хуже: его тоже НЕЧЕМ БЫЛО ЗАПОЛНИТЬ — инструмент такого
        # не умел. Я обвинил дисциплину там, где не было ручки.
        # ⇒ Просить «пользуйтесь тредами» можно только после того, как есть чем пользоваться.
        # 🪤 И --cc ТОЖЕ ЯВНАЯ АДРЕСАЦИЯ. Прежняя строка смотрела только на --to: записка,
        # где названы лишь получатели копии, числилась бы «адресат не объявлен» — то есть
        # штамп происхождения врал бы о записке, у которой адресаты как раз есть.
        # «Всем» — тоже объявленная адресация: записка без личных имён, но обращённая
        # ко всем, адресована не меньше прочих.
        addressed = "field" if (_to_names or _cc_names or _to_all) else None
        if not addressed:
            # ⚡ 2026-09-05 (заявка @CORE, записка #4764): у отправки БЕЗ адресата не было
            # встречного случая — поле не спрашивал никто, ни инструмент, ни читатель. Умолчание
            # «никому» неотличимо от «всем» ровно до часа, когда адресат ищет своё в отборе
            # «только моё» и не находит: @CORE четырежды отправлял ГЛАВНУЮ записку смены без поля.
            # ⚖️ СЛОВО, а не отказ: записка дойдёт — обычное чтение печатает такую телом каждой роли.
            print("⚠️ БЕЗ АДРЕСАТА: --to/--cc не заданы — обычное чтение напечатает записку целиком КАЖДОЙ",
                  file=sys.stderr)
            print("   роли, а отбор «только моё» — никому. Личное — --to РОЛЬ; всем сразу — --to ВСЕ. Отправляю как есть.",
                  file=sys.stderr)
        # Строку ленты пишет служба (см. _write_by_service): здесь собирается её запрос. Состав строки прежний —
        # addressed_by и broadcast ставятся, только когда заданы; время строки — то же, что в подписи.
        _note = {"body": args.body, "tags": tags_json, "priority": args.priority, "timestamp": _now_utc,
                 "addressed_by": addressed, "broadcast": bool(_to_all)}
        # 🪤 УКУС ПОЙМАЛ ЗДЕСЬ ДВЕ ОШИБКИ, обе в первой версии этой же правки:
        # ① resolved ставился МОЕЙ ноте. Но отменяется не она, а ТА, НА КОТОРУЮ ОТВЕЧАЮТ:
        #    признак «это утверждение снято» нужен читателю СТАРОЙ ноты, а он до новой
        #    может не дойти — весь класс @CORE #3087 ровно про такого читателя.
        # ② kind='revokes' не прошёл CHECK: схема знает пять видов связи, отмены среди них нет.
        #    Не расширяю CHECK (правка живой базы — отдельное слово владельца): вид связи
        #    остаётся 'answer', а сам факт отмены несёт resolved у цели. Механизм честнее
        #    выдумывать не стал — тот, что есть, отвечает на вопрос «снято ли».
        # 🔴 Цель ответа может лежать в архиве по возрасту — UPDATE messages
        #    менял бы там НОЛЬ строк молча. Ставим resolved ТАМ, ГДЕ ЗАПИСКА ЛЕЖИТ: ищет служба тем же
        #    порядком таблиц, что mezo_refs (лента · архив по возрасту · ретро-импорт).
        _note["reply_to"] = args.reply_to or None
        _note["resolves"] = bool(args.resolves and args.reply_to)
        # Связи пишутся ПОСЛЕ вставки: нужен собственный id.
        # 🪤 ТРЕТИЙ УКУС ЭТОЙ ЖЕ ПРАВКИ: я подставил в linked_by ИМЯ РОЛИ, прочитав колонку
        # как «кто связал». CHECK сказал иначе: linked_by IN ('field','backfill') — это СПОСОБ
        # связи (задана полем или проставлена при переносе), а не автор. Имя колонки я принял
        # за её смысл — тот же класс, что «имя файла не инвентарь» (@STUD) и «ReadOnlyDb.cs
        # проверен по тому, что делает, а не по названию» (мой же вывод четыре часа назад).
        # ⇒ Схему читать, а не угадывать по имени, даже когда имя выглядит однозначным.
        # Связь с тредом (kind='answer', linked_by='field') и с задачей пишет служба тем же текстом запроса.
        _note["task"] = args.task or None
        # ── АДРЕСАТЫ ИМЕНАМИ (слово владельца 2026-08-08 11:50 UTC) ──────────────
        # linked_by='field' — ОБЪЯВЛЕНО ручкой. Разбор прозы обязан помечаться 'backfill'
        # и живёт в отдельном ходе: смешать их значило бы выдать догадку за объявленное,
        # а именно на этом смешении контур уже терял правду о происхождении штампа.
        # Имена уже разобраны и сверены со словарём ВЫШЕ, до вставки записки.
        # ⚰️ Здесь стоял свой разбор — `raw.split(",")`: он делил ТОЛЬКО по запятой,
        # и «--to "COORD ING"» ложилось ОДНОЙ строкой «COORD ING», невидимой обоим.
        # ⚖️ Таблицы message_addressee нет — сбой записи ЦЕЛИКОМ (служба откатывает всё, код 70), а не
        #    «записка записана, адресат НЕ СОХРАНЁН»: записка без адресата, которого роль назвала, не
        #    видна в отборе «только моё» — это не «всё в порядке». Таблица в схеме с v3.
        _note["to"] = [name for name in (_to_names or []) if name]
        _note["cc"] = [name for name in (_cc_names or []) if name]
        # ── ЖЕСТ РАЗБОРА ЗАПИСКИ МОСТА (карточка #117, замер @opssre 07.08 16:36 UTC) ──
        # Признак «записка моста лежит без ноты» гасился запросом
        #     SELECT MAX(timestamp) FROM messages WHERE body_md LIKE '%<имя файла>%'
        # то есть ЛЮБЫМ упоминанием имени. Погасила его записка @opssre, в которой он
        # ЖАЛОВАЛСЯ, что записку никто не разобрал: чем добросовестнее роль называет
        # непрочитанное, тем вернее признак замолкает.
        # 🎯 Класс: проверка стерегла ПРИЗНАК (имя встретилось) вместо СВОЙСТВА (записку прочли).
        # ⛔ Сужение поиска отвергнуто его же замером: исключи автора — погасит следующий
        #    цитирующий; убери поиск по ленте — признак закричит об исторических пяти.
        # ⇒ Нужен ЖЕСТ. Он едет НА ноте, которую роль и так пишет: отдельную команду
        #    пришлось бы вспоминать, а невспомненный механизм мёртв (--task: 0 вызовов
        #    за 1724 записки, parent_id: 0 из 84). Таблицу bridge_reviewed служба на ходу не заводит:
        #    она в схеме с v3, и её отсутствие — сбой записи, а не повод создать.
        _note["reviewed"] = []
        if args.reviewed:
            # args.reviewed — СПИСОК (накопление повтором флага); каждый элемент может
            # нести несколько имён через запятую — обе формы дают одни и те же жесты.
            for name in [n.strip() for piece in args.reviewed
                         for n in piece.split(",") if n.strip()]:
                _note["reviewed"].append(name)
        _note["ack"] = args.ack
        # ═══ 2.2 (28.08): СТАТУС РОЛИ — ТЕМ ЖЕ ВЫЗОВОМ. Отправка записки и есть событие
        # «чем занята роль»; отдельная кнопка статуса мертва замером (PROTO 22 дня, TAXO 20).
        # Только ЗАПИСЬ ноты: чтение ленты, --poll и --ack статус НЕ трогают — иначе он
        # перестанет значить. Ошибка не вправе отменить уже записанную ноту — только слова.
        # Заготовку статуса собирает скрипт, номер на место {id} ставит служба вторым шагом, после фиксации.
        _title_lines = (args.body or "").strip().splitlines()
        _note["status_template"] = ("записка #{id}: " + _title_lines[0][:120]) if _title_lines else None

    # --poll: одна строка на роль, перезапись — НЕ лента (пишет служба, можно и без записки).
    # --ack: подтверждение объявления; номер служба ищет и в архиве по возрасту, как mezo_refs.
    # Таблицу role_status служба на ходу не заводит: её нет — сбой записи, а не повод создать.
    _request = {"cmd": "note", "db": str(db_path), "dry_run": bool(args.dry_run), "role": args.role,
                "note": _note, "poll": args.poll or None,
                "chat": os.environ.get("CLAUDE_CODE_SESSION_ID")}   # чей это чат — служба сверит с ролью
    # 🔒 Соединение чтения закрывается ДО вызова записи, проверки адресатов после неё открывают своё: незаконченное
    #    чтение держало бы базу, и запись ждала бы его; новое соединение видит то, что записано.
    conn.close()
    _answer = _write_by_service(_request)
    msg_id = _answer.get("id")

    if _answer.get("resolves") == "missing":
        print(f"⚠️ --resolves: записки #{args.reply_to} нет ни в ленте, ни в архиве — resolved НЕ проставлен", file=sys.stderr)
    if has_note and args.reviewed:
        for name in _answer.get("reviewed") or []:
            if dry:
                print(f"⚖️ разбор НЕ записан (холостой прогон): {name} — при отправке "
                      f"лёг бы как прочитанный ролью {args.role}")
            else:
                print(f"⚖️ разбор записан: {name} — прочёл {args.role}, нота #{msg_id}")
        for _name, _box in _folder_only:
            print(f"   ⚠️ {_name}: автор в письме не назван, нашим его делает только папка "
                  f"{_box} — проверка моста разбора с него и так не спрашивает")
        for _name, _why in _unchecked:
            print(f"   ⚠️ {_name}: чьё это письмо, не проверено — {_why}")
        print("   ⛔ жест говорит «я это прочёл», а не «здесь всё верно» —"
              " верность содержимого механизм не проверяет и не обещает")

    if args.ack is not None:
        if _answer.get("ack") == "missing":
            print(f"⚠️ ACK #{args.ack}: такой ноты нет — ACK НЕ проставлен, "
                  + ("нота в холостом прогоне НЕ записана" if dry else "нота записана"),
                  file=sys.stderr)
            args.ack = None
        elif _answer.get("ack") == "already":
            print(f"[ack] #{args.ack}: уже был проставлен ранее — без изменений")
            args.ack = None

    # Спящие печатаются ПЕРЕД «OK #NNNN»: правило чтения
    # вывода опирается на то, что подтверждение записи стои́т третьей строкой С КОНЦА,
    # и блок, вставленный ниже, сдвинул бы его молча — учащая поверхность отстала бы
    # от механизма в тот же час, когда механизм появился.
    # Пишущий из имён убран ДО вызова: записка самому себе не делает его «молчащим» ни в каком режиме —
    # в холостом прогоне его свежей записки в живой базе нет (служба пишет её в свою копию).
    _named = [r for r in (_to_names or []) + (_cc_names or []) if r != args.role]
    _sleeping, _unreachable, _store_note = (_look_at_addressees(
        db_path, _named, (_to_names or []) + (_cc_names or []), args.role) if msg_id else ([], [], None))
    if msg_id is not None and _answer.get("status") != "set":
        # Причина словами из ответа службы; заготовки нет только у записки без единой строки
        _why = _answer.get("status_reason") if _answer.get("status") == "failed" else "у записки нет первой строки"
        print(f"⚠️ статус роли НЕ обновлён ({_why}) — "
              + ("записка в холостом прогоне НЕ записана" if dry else "записка записана"),
              file=sys.stderr)

    if _sleeping:
        print("⚠️  АДРЕСАТ НЕ ПОДАВАЛ ПРИЗНАКОВ ЖИЗНИ — ответа можно не дождаться:")
        for addressee_role, silent_hours in _sleeping:
            how_long = "НИ РАЗУ не писала и не читала" if silent_hours is None else f"{silent_hours:.0f} ч назад"
            print(f"   {addressee_role:9} последний след — {how_long}")
        print("   Считано по ДВУМ следам сразу: последняя своя записка И отметка прочтения;")
        if dry:
            print("   берётся свежий из двух. Холостой прогон — записка НЕ записана; отправленную")
            print("   спящий дочитал бы, когда его запустят. Это предупреждение о СРОКЕ ответа.")
        else:
            print("   берётся свежий из двух. Записка ВСЁ РАВНО ЗАПИСАНА — спящий дочитает её,")
            print("   когда его запустят. Это предупреждение о СРОКЕ ответа, а не об отправке.")
        print("   👉 Молчание такого адресата НЕ значит согласия: голоса за него не подавай.")

    if _unreachable is None:
        # Сверить нечем — сказано вслух: молчание здесь читалось бы как «все достижимы».
        print(f"📡 достижимость адресатов сигналом НЕ сверена: {_store_note}")
    elif _unreachable:
        print("📡 АДРЕСАТ НЕДОСТИЖИМ СИГНАЛОМ — записка пролежит до ручного пробуждения его чата:")
        for addressee_role, why in _unreachable:
            print(f"   {addressee_role:9} {why}")
        if dry:
            print("   Холостой прогон — записка НЕ записана. 👉 Отправив её, скажи владельцу, чей чат")
            print("   разбудить; роль, проснувшись, записывает адрес своей рукой (signal-templates.py")
            print("   --set-address … --session-id …).")
        else:
            print("   Записка ЗАПИСАНА. 👉 Скажи владельцу, чей чат разбудить; роль, проснувшись,")
            print("   записывает адрес своей рукой (signal-templates.py --set-address … --session-id …).")

    if msg_id is not None and not dry:
        _print_quenched(db_path, msg_id, args.body)

    if msg_id is not None and dry:
        # Номер из копии в памяти — не номер записки: без решётки, чтобы его не переписали ссылкой.
        print(f"⟨ХОЛОСТОЙ ПРОГОН⟩ записка НЕ записана — в копии получила бы номер {msg_id} "
              f"[{args.role}] tags={tags_json} priority={args.priority}; ссылаться на него нельзя")
    elif msg_id is not None:
        # Карточка 596 Ⓑ: число записанных адресатов — СРАЗУ ПЕРЕД подтверждением, чтобы «OK #»
        # осталась на прежнем месте от конца вывода. Печатается, когда адресаты названы.
        if _to_names or _cc_names:
            print(f"адресатов: {len(_to_names) + len(_cc_names)} — to {len(_to_names)} · cc {len(_cc_names)}"
                  + (" · всем сразу" if _to_all else ""))
        elif _to_all:
            # поимённых нет, записка ушла всем: «адресатов: 0» читалось бы как «никому»
            print("адресатов: всем сразу")
        else:
            print("адресатов: 0 — записка никому не адресована: личное — --to РОЛЬ, всем сразу — --to ВСЕ")
        print(f"OK #{msg_id} [{args.role}] tags={tags_json} priority={args.priority}")
    if _stamped:
        print(f"  🕐 {_stamped} — сверено с записью в базе по построению; это про ПОДПИСЬ,"
              f" не про весь текст")
    if _shift_times:
        print(f"  🕐 меток в теле на тот же сдвиг (+{_shift_min // 60} ч): {len(_shift_times)} — "
              f"{' · '.join(_shift_times)}. Проверь: возможно, местное под меткой UTC. Тело НЕ"
              f" правлено; своя метка — чини запиской-поправкой")
    for _w in _hdr_warns:
        print(f"  {_w} — похоже на местное время под буквами UTC. Тело НЕ правлено"
              f" (шапка может цитировать чужой час); своя метка — чини запиской-поправкой")
    if not _hdr_warns and _hdr_checked:
        print(f"  🕐 час в шапке тела сверен ({_hdr_checked} шт) — расхождений нет")
    if args.poll:
        print(f"[poll] {args.role}: heartbeat "
              + (f"НЕ обновлён — холостой прогон ({len(args.poll)} симв.)" if dry
                 else f"обновлён ({len(args.poll)} симв.)"))
    if args.ack is not None:
        print(f"[ack] broadcast #{args.ack} "
              + ("НЕ подтверждён — холостой прогон" if dry else f"подтверждён ролью {args.role}"))

    # 🎯 МЕРА ② ВАРИАНТА А (слово владельца 2026-08-08 16:19 UTC): сохранение памяти лежит
    # на пути, по которому роль И ТАК ХОДИТ, а не отдельной кнопкой.
    # 🪤 Довод — замером, а не вкусом: четыре механизма, заведённые как необязательное
    #    отдельное действие, умерли с нулём вызовов (--task 0 из 1724 · parent_id 0 из 84 ·
    #    «какой запиской» 0 из 9 · гашение срочности 1 из 546). А подтверждение прочтения,
    #    вложенное ВНУТРЬ этой же отправки (--ack), прижилось. Разница не в дисциплине.
    # ⚖️ Записка пишется тогда, когда сложилось намерение, о котором стоит сказать другим, —
    #    то есть ровно в тот момент, который и надо было сохранять.
    not_saved, unknown = _save_phoenix_alongside(args, db_path, msg_id)
    # ⚡ ЧАСТЬ РАБОТЫ НЕ СДЕЛАНА ⇒ ИСХОД НЕ «УСПЕХ». Находка @OPSSRE (записка #3776):
    # отказ сохранения памяти уходил с кодом 0, и роль, зовущая это в конце смены,
    # видела ноль и уходила — память при этом не сохранена.
    # 🔴 Защита памяти (заявка @OPSSRE) делает отказы ЧАСТЫМИ: было 0 срабатываний
    # за 15 дней, стало ~0.9 в сутки. Редкий невидимый дефект стал бы частым невидимым.
    # ⚖️ Код 4, а не 1: единица значит «записка НЕ записана», тройка занята дублем.
    # Три исхода перестают выглядеть одним.
    # 🪤 И ПОЧЕМУ ТЕКСТ ТАКОЙ ГРОМКИЙ: ненулевой код сам по себе провоцирует повтор —
    # роль читает красное как «не ушло» и шлёт записку заново. Контур платил за это
    # дважды за день. Поэтому первым словом сказано, что записка ЗАПИСАНА.
    if not_saved or unknown:
        # ⚠️ Сначала выпускаем поток вывода: без этого итог из потока ошибок
        # обгоняет и подтверждение записки, и саму причину отказа — читающий
        # видит приговор раньше повода. Замер 24.08 23:26 UTC: без этого порядок
        # был перевёрнут, и «память не сохранена» стояло выше «записка записана».
        sys.stdout.flush()
        print("\n⛔ ИСХОД: ЧАСТЬ РАБОТЫ НЕ СДЕЛАНА (код 4)." if not_saved
              else "\n⛔ ИСХОД: СДЕЛАНА ЛИ ЧАСТЬ РАБОТЫ, НЕИЗВЕСТНО (код 4).", file=sys.stderr)
        print(f"   ✅ ЗАПИСКА ЗАПИСАНА — она в базе, ПОВТОРЯТЬ НЕ НАДО.", file=sys.stderr)
        if not_saved:
            print(f"   🔴 ПАМЯТЬ НЕ СОХРАНЕНА: {', '.join('§' + s for s in not_saved)}.",
                  file=sys.stderr)
            print("   👉 Разбери причину отказа выше и сохрани память отдельным вызовом "
                  "save-phoenix.py.", file=sys.stderr)
        if unknown:
            print(f"   🔴 СОХРАНЕНА ЛИ ПАМЯТЬ, НЕИЗВЕСТНО: {', '.join('§' + s for s in unknown)}.",
                  file=sys.stderr)
            print("   👉 Прежде чем повторять, прочитай раздел: save-phoenix.py --read.", file=sys.stderr)
        sys.exit(4)

    # ── ⚰️ md-ПОЛОВИНА НЕ ПИШЕТСЯ НИКОГДА, даже по явному --md.
    # Владелец 2026-08-08 16:53 UTC снял аварийный выход к файлам вместе с завершением
    # перехода (md-to-sqlite-phased-cutover v5): «НЕ изобретать канал молча — сказать
    # владельцу живым словом и остановиться».
    # ⚖️ Отказ печатается ПОСЛЕ записи в базу и НЕ меняет код возврата: нота уже ушла,
    # и соврать про это было бы хуже, чем не дописать снятый фолбэк.
    if msg_id is None:
        return
    if args.md:
        print("\n⛔ --md ОТКЛОНЁН: аварийного выхода к файлам у механизма нет\n"
              "   (у контура-донора снят словом владельца — правило md-to-sqlite-phased-cutover,\n"
              "   час и основание — в нём: set-rule.py --key md-to-sqlite-phased-cutover --show).\n"
              + ("   ⟨ХОЛОСТОЙ ПРОГОН⟩ нота НЕ записана; при отправке легла бы в базу — отклонена\n"
                 "   была бы только md-половина.\n" if dry else
                 "   ✅ Твоя нота ЗАПИСАНА В БАЗУ — отклонена только md-половина.\n") +
              "   ℹ️ Где переход md → база на фазе 1–2 (md главные), md-половину пишет роль своей\n"
              "      рукой; фаза контура: python " + Path(__file__).resolve().with_name("md-phase.py").as_posix() + "\n"
              "   👉 Если база недоступна: НЕ изобретай канал, скажи владельцу живым словом\n"
              "      и остановись. У донора 2026-07-12 роль писала «куда-нибудь» и была молча отрезана.")
        return
    return


def _md_disabled_unreachable(args, db_path, msg_id, tags_list):
    """⚰️ Прежняя запись md-половины. НЕ ВЫЗЫВАЕТСЯ с 2026-08-09.

    Сохранена телом, а не удалена: по ней видно, ЧТО именно снято, — а удалённый код
    через месяц спорит с надгробием, которое на него ссылается.
    """
    md_dir = Path(args.md_dir) if args.md_dir else default_md_dir(db_path)
    try:
        path = append_md(md_dir, msg_id, args.role, tags_list, args.priority, args.body)
        print(f"md: дописано → {path}")
    except Exception as exc:  # noqa: BLE001 — любой сбой md обязан стать видимым, а не тихим
        print(f"\n⚠️  DWERR: md-половина НЕ записана ({exc.__class__.__name__}: {exc}).\n"
              f"    В SQLite сообщение #{msg_id} ЛЕЖИТ — потери нет, но фолбэка у него нет.\n"
              f"    Допиши в md руками и сообщи COORD тегом DWERR (роли без доступа к тулам\n"
              f"    читают только md — для них этой ноты сейчас НЕ СУЩЕСТВУЕТ).",
              file=sys.stderr)


if __name__ == "__main__":
    main()
