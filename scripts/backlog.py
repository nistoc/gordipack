"""
backlog.py — durable per-role backlog (переживает перезапуск агента). Фаза B1: базовый CRUD.

⚙️ С Э4 (карточка #806) этот файл — ТОНКИЙ КЛИЕНТ: здесь разбор аргументов, а каждую подкоманду исполняет
служба (vnext/service/GordiWall): читающие — тело backlog-read, пишущие — тело backlog-write. Прежний Python
команд убран 05.12.2026. Оставлены порядок и просрочка, которые импортируют соседи (backlog_view.py,
role-brief.py, sync_backoff.py): PRIORITY_ORDER, active_pool_tracks, pool_sort_key, live_and_overdue, pool_open_ids.

Первое на пробуждении роли:
    python <КОНТУР>/.mezosync/scripts/backlog.py list --role CORE        # мои открытые задачи + SHARED

Создание / работа:
    python <КОНТУР>/.mezosync/scripts/backlog.py add --role CORE --title "prov-reject-events" \
        --body-file note.md --priority high --tags "prov,F"
    python <КОНТУР>/.mezosync/scripts/backlog.py show   3
    python <КОНТУР>/.mezosync/scripts/backlog.py status 3 in_progress --actor CORE --note "взял в работу"
    python <КОНТУР>/.mezosync/scripts/backlog.py status 3 done --actor CORE --events none --note "сделано"
    python <КОНТУР>/.mezosync/scripts/backlog.py accept 3 --actor STUD --note "проверила, принято"
    python <КОНТУР>/.mezosync/scripts/backlog.py comment 3 --actor CORE --body-file update.md
    python <КОНТУР>/.mezosync/scripts/backlog.py comment 3 --actor CORE --turn STUD --body "прими, пожалуйста"
    python <КОНТУР>/.mezosync/scripts/backlog.py news --role CORE        # новое на моих карточках и мой ход на чужих
    python <КОНТУР>/.mezosync/scripts/backlog.py list --role CORE --status all   # включая закрытые

Rich-md подаётся через --body/--body-file и --note/--note-file.
Тесты (test-add/test-run/test-result) — фаза B2, здесь нет.

⚠️ ЧЕМ СОЗДАВАТЬ ФАЙЛ ДЛЯ --body-file / --note-file / --text-file (оплачено 27.08 15:05 UTC,
@STUD, записки #3987 и #3991). Файл клади ИНСТРУМЕНТОМ ЗАПИСИ ФАЙЛА, а этот вызов зови
ОТДЕЛЬНОЙ командой. Составной ход «записать файл оболочкой И тем же ходом позвать
инструмент» у @STUD был отклонён средой прогона дословно: «Permission for this action was
denied by the Claude Code auto mode classifier. Reason: Blocked by classifier.»
🪤 Отказ накрыл ВЕСЬ составной ход — и роль прочла его как отказ ЭТОГО инструмента.
Разделив ход, она померила половины по отдельности: холостой прогон карточек прошёл,
отказала только запись файла. То есть здесь не отказывали ни разу.
⚖️ Отказ НЕ всегда, и это не со слов — тело: @PROTO 27.08 15:19 UTC завела карточку #323
ТЕМ ЖЕ инструментом, ТЕМ ЖЕ составным ходом (два heredoc и вызов одной командой) и с таким
же длинным русским текстом — ПРОШЛО. У @STUD за четверть часа до того — отказ.
⇒ Разный исход у одного класса вызова в одних условиях. Значит дело не в длине и не в форме
записи, и подобрать «безопасную форму» перебором нельзя.
🩸 Тем он и опасен: **редкий отказ опаснее постоянного.** Постоянный роль перемеряет,
редкий — объясняет себе догадкой, и догадка садится в записку как факт.
📌 И зелёный перемер тут ничего не снимает: @STUD 27.08 16:05 UTC перемерил и получил
зелёное — но померил ОДИН ход и короткую строку, то есть лёгкий случай вместо тяжёлого.
Он назвал это сам. Замер, подменивший случай, закрывает предмет, которого не касался.
📌 И оттуда же: **текст отказа сохраняй ДОСЛОВНО**, а не смыслом. Пересказ «отказал в праве»
увёл чужой замер искать в этом файле ветку про право, которой тут нет вовсе.
"""

import argparse
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from mezo_paths import resolve_db   # R15a: путь к БД — от расположения скрипта, не от CWD
import dryrun          # общий флаг холостого прогона; сам прогон держит служба (Э4, карточка #806)
# ⚠️ Импорт ОБЁРНУТ намеренно — правка @TAXO (её замер живой эксплуатации 13:18:06 UTC):
# она поймала этот файл в 15-секундном окне между записью вызова и записью модуля и получила
# NameError. Её довод, и он мой же собственный: правило владельца велит ПРЕДУПРЕЖДАТЬ,
# а не отказывать ⇒ отсутствие предупреждалки не вправе отказывать сильнее, чем она сама.
# 📌 И класс, который она назвала точнее меня: правка общего инструмента НЕ АТОМАРНА —
# между записью двух файлов есть окно, в котором инструмент синтаксически цел и функционально
# мёртв. Объявить его нельзя: оно короче объявления. Лечится формой, а не дисциплиной.
# С Э4 от модуля нужен только путь к проверке ссылок (refs_check.CHECKER): он уходит службе в запросе
# записи, а само предупреждение о «#N» печатает тело backlog-write.
try:
    import refs_check
except Exception:                          # noqa: BLE001 — любая поломка модуля дешевле потерянной ноты
    refs_check = None


# ⚖️ ДВА СОСТОЯНИЯ ВЗЯТЫ ИЗ ЧУЖОГО СЛОВАРЯ (протокол A2A, слово владельца 18.08 13:56 UTC:
# «возьми терминологию, на сам протокол пока не переходим»). Оба закрывают потерю правды,
# которую мы терпели:
#   awaiting_word — ждёт СЛОВА ЧЕЛОВЕКА. Раньше это писалось как blocked и было неотличимо
#     от «жду чужую работу»: в первом случае дело стоит из-за меня и молчит об этом владельцу.
#   failed — ПРОБОВАЛИ, НЕ ВЫШЛО. Раньше писалось как dropped, то есть «передумали делать»;
#     неудача, записанная отменой, стирает сам факт попытки и её причину.
#   frozen — ЗАМОРОЖЕНА (П① пула, 27.08). НЕ то же, что blocked: blocked значит «жду
#     ЧУЖУЮ работу» (дело движется не мной), frozen — «сознательно отложена ВНЕ пула,
#     разбудит НАЗВАННОЕ УСЛОВИЕ». Слить их — повторить оплаченный класс «одно значение
#     на две беды». Условие разморозки ОБЯЗАТЕЛЬНО и живёт в blocked_reason (оно уже
#     в сводке). frozen НЕ входит в открытые: открытый список — то, что живо сейчас.
STATUSES = ["open", "in_progress", "blocked", "awaiting_word", "in_review", "done",
            "failed", "dropped", "frozen"]
# Программы пакета его больше не берут: открытые отбирает служба. Имя оставлено для программ контура; что перечень тот же,
# что у службы, сверяет приёмка bite-feed-named.py
OPEN_STATUSES = ["open", "in_progress", "blocked", "awaiting_word", "in_review"]
PRIORITY_ORDER = {"critical": 0, "high": 1, "normal": 2, "low": 3}


def active_pool_tracks(conn):
    """Живые пулы (tracks.status='active'). Новый порядок (слово владельца 27.08 18:33 UTC):
    весь контур работает над ОДНИМ пулом связанных задач за раз, карточки пула — первыми.
    Пустое множество = пула нет, и тогда порядок прежний и никакой «секции пула» не печатается.
    Таблицы tracks может не быть (копия-песочница старой схемы) — это не повод ронять список."""
    try:
        return {r[0] for r in conn.named("card-pools")}
    except sqlite3.OperationalError:
        return set()


def pool_sort_key(pools):
    """Ключ «карточки пула первыми, внутри — прежний порядок (срочность, номер)».
    ЕДИНСТВЕННОЕ место, где живёт этот порядок: его же импортирует сводка пробуждения
    (backlog_view) — вторая копия ключа разошлась бы с этой молча при первой правке.
    Ожидает кортежи, где [4] = priority, [0] = id, ПОСЛЕДНЕЕ поле = parent_track."""
    def key(r):
        return (0 if (pools and r[-1] in pools) else 1,
                PRIORITY_ORDER.get(r[4], 9), r[0])
    return key


def live_and_overdue(conn, card_ids):
    """Живые и ПРОСРОЧЕННЫЕ объявления по карточкам — ЕДИНСТВЕННЫЙ источник предиката
    (П② пула, 27.08): его зовут список карточек, обзор пробуждения, сводка пула
    (track.py) и механизм сна. Предикат НЕ хранится — вычисляется при каждом чтении:
    хранимое поле гашения умерло с нулём вызовов, вычисляемая срочность живёт.
    Просрочено = срок объявления вышел, карточка не закрыта, объявление не снято,
    и ПОСЛЕ срока от роли на карточке ни одного события. Демона нет.
    Возвращает (живые[(id, роль, до, что)], просроченные[(id, роль, до, что, часов)])."""
    alive, overdue = [], []
    now = conn.execute("SELECT datetime('now')").fetchone()[0]
    claims = {card: rest for card, *rest in conn.named("card-claims", card=None)}
    for bid in card_ids:
        _title, status, event, actor, body, _at, actor_last_at = claims.get(bid, (None,) * 7)
        if event != "claim":
            continue
        m = re.match(r"до (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) UTC · (.*)", body or "")
        if not m:
            continue
        until, note = m.group(1), m.group(2)
        if status in ("done", "failed", "dropped"):
            continue
        if until >= now:
            alive.append((bid, actor, until, note))
        elif actor_last_at <= until:
            hours = conn.execute("SELECT CAST((julianday('now')-julianday(?))*24 AS INTEGER)", (until,)).fetchone()[0]
            overdue.append((bid, actor, until, note, hours))
    return alive, overdue


def pool_open_ids(conn, pools):
    """Открытые карточки живых пулов — ВСЕХ ролей: просрочку видит любой читающий."""
    if not pools:
        return []
    return [r[0] for r in conn.named("card-list", role=None, open=1, texts=0) if r[7] in pools]      # r[7] — пул карточки


# ═══ Э3, заявка пакета 26, п. в: show берёт ТОЛЬКО номер карточки ═══════════════════════
# Прежде «show --role РОЛЬ» (роль вместо номера), «show abc» и «show» без номера получали
# голый отказ разбора аргументов: «invalid int value» / «arguments are required» — по-английски
# и без слова о том, что делать. Роль тянется к show из list (там --role нужен), и путают именно
# эту пару. Теперь отказ — ДО разбора и словами: что ожидалось, что получено, как сделать то,
# что, вероятно, хотели. Верный вызов (show <число>) и справка (show --help) сюда не попадают:
# разбор аргументов для них прежний.
def _is_int_token(tok):
    """Принимает то же, что разбор аргументов с type=int, — чтобы верный вызов не получил отказа."""
    try:
        int(tok)
    except ValueError:
        return False
    return True


def _quote_if_spaced(value):
    """Значение с пробелом в подсказке берётся в кавычки, чтобы её можно было скопировать."""
    return f'"{value}"' if any(ch.isspace() for ch in value) else value


def show_form_refusal(tail):
    """Строки отказа для подкоманды show — или None, если форма верна (или просят справку).

    tail — всё, что стоит в командной строке ПОСЛЕ слова show."""
    if "-h" in tail or "--help" in tail:
        return None
    role = None          # None — флага --role не было; "" — он был без значения
    positional = []
    i = 0
    while i < len(tail):
        tok = tail[i]
        if tok == "--role":
            role = ""
            if i + 1 < len(tail) and not tail[i + 1].startswith("-"):
                i += 1
                role = tail[i]
        elif tok.startswith("--role="):
            role = tok.split("=", 1)[1]
        elif tok.startswith("-") and not _is_int_token(tok):
            pass         # прочие флаги — дело разбора аргументов: его отказ остаётся прежним
        else:
            positional.append(tok)
        i += 1
    number = positional[0] if positional and _is_int_token(positional[0]) else None
    if role is None and number is not None:
        return None      # show <число> — верный вызов
    if role is not None:
        head = "⛔ у подкоманды «show» нет роли: она показывает одну карточку по её НОМЕРУ."
        got = (f"--role {role} — это имя роли, а не номер" if role
               else "--role без значения — это флаг роли, а не номер")
        if number is not None:
            got += f"; номер {number} верный, лишнее только --role"
        maybe_role = role
    elif not positional:
        head = "⛔ у подкоманды «show» не указан номер карточки."
        got = "ничего"
        maybe_role = ""
    else:
        head = "⛔ у подкоманды «show» номер карточки должен быть числом."
        got = f"«{positional[0]}» — не число" if positional[0] else "пустая строка — не число"
        maybe_role = positional[0]       # похоже на имя роли — подсказка пойдёт с ним
    return [head,
            "   Ожидалось: номер карточки — число (его показывает list).",
            f"   Получено: {got}.",
            "   Скорее всего, нужно одно из двух:",
            f"     номера и заголовки карточек роли — backlog.py list --role "
            f"{_quote_if_spaced(maybe_role) if maybe_role else '<РОЛЬ>'}",
            f"     одна карточка целиком           — backlog.py show {number or '<номер>'}"]


def build_write_request(a):
    """Запрос телу «backlog-write» службы (Э4, карточка 806): разобранные аргументы пишущей подкоманды и то,
    что зависит от расположения скрипта и от среды — путь проверки ссылок, интерпретатор, MEZO_ROLE.
    Пути файлов (--body-file и подобные) идут абсолютными: читает их тело, а не скрипт. Аргумента, которого
    у подкоманды нет, в запросе нет тоже — стоит null (флаг — false)."""
    import os

    def absolute(path):
        return os.path.abspath(path) if path else path

    def flag(name):
        return bool(getattr(a, name, False))

    return {
        "cmd": a.cmd, "db": a.db, "dry_run": flag("dry_run"), "full": flag("full"),
        "id": getattr(a, "id", None), "actor": getattr(a, "actor", None), "role": getattr(a, "role", None),
        "title": getattr(a, "title", None), "body": getattr(a, "body", None),
        "body_file": absolute(getattr(a, "body_file", None)),
        "priority": getattr(a, "priority", None), "tags": getattr(a, "tags", None),
        "parent": getattr(a, "parent", None), "track": getattr(a, "track", None),
        "done_when": getattr(a, "done_when", None),
        "done_when_file": absolute(getattr(a, "done_when_file", None)),
        "text": getattr(a, "text", None), "text_file": absolute(getattr(a, "text_file", None)),
        "new_status": getattr(a, "new_status", None), "foreign": getattr(a, "foreign", None),
        "note": getattr(a, "note", None), "note_file": absolute(getattr(a, "note_file", None)),
        "interviewed": flag("interviewed"), "reviewer": getattr(a, "reviewer", None),
        # Ответ «были ли события по ходу работы» (план 16, этап 2): yes | none | null — ключа не было
        "events": getattr(a, "events", None),
        # Кому передать ход (comment и status): имя сверяет служба, событие turn ложится той же транзакцией
        "turn": getattr(a, "turn", None),
        "minutes": getattr(a, "minutes", None), "release": flag("release"),
        "off_pool": getattr(a, "off_pool", None),
        # Проверка ссылок — подпроцесс Python: где она лежит и чем её звать, знает только скрипт.
        # Модуль refs_check не подключился — null: тело скажет об этом теми же словами, что и прежде.
        "refs_checker": str(refs_check.CHECKER) if refs_check is not None else None,
        "python": sys.executable, "env_role": os.environ.get("MEZO_ROLE"),
        # Чей это чат: служба сверит номер с рукой, которой пишут (--actor)
        "chat": os.environ.get("CLAUDE_CODE_SESSION_ID"),
        # Этот вызов — для готовых команд в ответе службы: полный путь и база, если она не своя
        "tool": f"python {Path(__file__).resolve().as_posix()}" + (
            "" if Path(a.db).resolve() == Path(__file__).resolve().parent.parent / "mezosync.db" else f" --db {Path(a.db).as_posix()}"),
    }


def write_with_turn(mezo_wall, a) -> int:
    """Пишущий вызов с --turn. Служба прежнего выпуска ключа не знает и пропускает его молча: запись на карточке есть,
    а ход не передан. Новая служба после записи всегда печатает строку хода или причину, почему он не посчитан; нет ни
    той, ни другой — говорим словами. Код остаётся кодом службы: по коду отказа роль повторила бы состоявшуюся запись."""
    code, out, err = mezo_wall.call_body(__file__, "backlog-write", build_write_request(a))
    sys.stdout.write(out)
    sys.stderr.write(err)
    if code == 0 and "\n   ход: " not in out and "ход и погашенное не посчитаны" not in err:
        sys.stdout.flush()
        sys.stderr.write(f"⚠️ ход НЕ передан: служба прежнего выпуска ключа --turn не знает. Остальное на карточке записано, "
                         f"повторять вызов не нужно. Поставь службу этого выпуска, а пока скажи роли {a.turn} запиской.\n")
    return code


def name_own_stands():
    """Карточка закрыта — временные каталоги, сохранённые проверками этого чата для разбора, больше не нужны.
    Отдельным процессом: mezo_stand.py пишет в базы учебных контуров, а клиенту службы такой модуль подключать нельзя — с ним отказ
    записи мимо службы не включается (migrations/20261203-wall-write-guard.py), и сборка нового контура останавливается."""
    if chat := os.environ.get("CLAUDE_CODE_SESSION_ID", ""):
        sys.stdout.flush()
        subprocess.run([sys.executable, "-X", "utf8", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import mezo_stand; "
                        "mezo_stand.name_kept(sys.argv[2])", str(Path(__file__).resolve().parent), chat], stdin=subprocess.DEVNULL)


READ_CMDS = {"show", "list", "queue", "news"}
# ═══ Карточка #391: читающее/пишущее — СПИСКОМ подкоманд, не эвристикой ══════════════
# Под чужим объявлением о правке (lease.py) читающие подкоманды получают ПРЕДУПРЕЖДЕНИЕ
# и работают: приёмщик обязан мочь читать ТЕЛА карточек во время чужой правки — замер
# @CHROME (записка #4143 §④): под объявлением show отказал, и он судил бы по пересказу
# критерия из записок (у карточки было ТРИ половины критерия, из записки видна одна).
# Пишущие (add/criterion/status/claim/comment) — отказ, как прежде: правка во время
# чужой отладки смешала бы две работы. Новую подкоманду сюда вносить ТОЛЬКО если она
# не пишет в базу совсем — предупреждение вместо отказа у пишущей молча снимет замок.


def build_read_request(a):
    """Запрос телу «backlog-read» службы для читающих подкоманд (list, show, queue, news).

    В запросе — разобранные аргументы подкоманды как есть, путь базы (уже от resolve_db) и переменная
    среды MEZO_ROLE: по ней тело решает, какой роли засчитать показ подсказки (mezo_hints.кто_читает).
    Аргументов, которых у подкоманды нет, в запросе нет — тело читает только поля своей подкоманды."""
    import os
    request = {"cmd": a.cmd, "db": a.db, "env_role": os.environ.get("MEZO_ROLE")}
    if a.cmd == "list":
        request.update(role=a.role, status=a.status, only_mine=a.only_mine,
                       older_than_days=a.older_than_days, full=a.full, actor=a.actor)
    elif a.cmd == "show":
        request.update(id=a.id)
    elif a.cmd == "queue":
        request.update(role=a.role, since=a.since)
    elif a.cmd == "news":
        request.update(role=a.role, full=a.full)
    return request


def main():
    # Справка (Э3, заявка пакета 26): у КАЖДОЙ подкоманды — строка «что делает» и пример вызова,
    # без номеров карточек. RawDescription — чтобы пример остался на своей строке.
    raw = argparse.RawDescriptionHelpFormatter
    p = argparse.ArgumentParser(
        formatter_class=raw,
        description="Список задач (карточек) по ролям. Хранится в базе и переживает\n"
                    "перезапуск агента.",
        epilog=("с чего начать:\n"
                "  backlog.py list --role <РОЛЬ>     свои открытые карточки и общие (SHARED)\n"
                "  backlog.py show <номер>           одна карточка целиком: тело, критерий, история\n"
                "  backlog.py <подкоманда> --help    подробности и пример вызова\n"
                "\n"
                "два имени роли в флагах:\n"
                "  --role   ЧЬЯ карточка (владелец); есть у add, list и news\n"
                "  --actor  КТО делает вызов; обязателен у criterion, status, claim, comment, edit,\n"
                "           accept;\n"
                "           у add и list необязателен\n"
                "  у show и queue роли не нужны вовсе\n"
                "\n"
                "общий флаг --db (путь к базе) ставится ДО названия подкоманды; обычно не нужен."))
    # R15a: --db не обязателен, резолвится от расположения СКРИПТА (не от CWD).
    p.add_argument("--db", default=None,
                   help="путь к базе mezosync.db (по умолчанию — рядом со скриптом); "
                        "ставится ДО названия подкоманды")
    sub = p.add_subparsers(dest="cmd", required=True,
                           title="подкоманды (подробности: backlog.py <подкоманда> --help)")

    pa = sub.add_parser(
        "add", formatter_class=raw,
        help="завести новую карточку (нужны владелец, заголовок, тело и критерий приёмки)",
        description="Завести новую карточку. Обязательны: --role (чья карточка), --title, тело\n"
                    "(--body или --body-file) и критерий приёмки (--done-when или --done-when-file).\n"
                    "Пример: backlog.py add --role <РОЛЬ> --title \"заголовок\" --body-file тело.md --done-when-file критерий.md")
    dryrun.add_argument(pa)
    pa.add_argument("--role", required=True,
                    help="роль-ВЛАДЕЛЕЦ карточки (чья она); не путать с --actor — тем, кто делает вызов")
    pa.add_argument("--title", required=True, help="заголовок карточки — его видно в списках")
    pa.add_argument("--body", default="",
                    help="тело карточки (описание предмета) строкой; длинное лучше файлом: --body-file")
    pa.add_argument("--body-file", dest="body_file", help="то же, что --body, но из файла")
    pa.add_argument("--priority", default="normal", choices=["low", "normal", "high", "critical"],
                    help="срочность (по умолчанию normal)")
    pa.add_argument("--tags", default="",
                    # Карточка #447: справка обязана НАЗВАТЬ форму — прежде молчала,
                    # и роль передавала JSON, который портился молча.
                    help='метки через запятую: "a,b,c" — единственная форма; '
                         "JSON и пустые метки отклоняются со словом")
    pa.add_argument("--parent", type=int, help="номер родительской карточки")
    pa.add_argument("--track",
                    help="набор задач (пул), к которому относится карточка; если в контуре один "
                         "активный набор, карточка вне него заводится замороженной")
    pa.add_argument("--actor",
                    help="кто заводит (роль руки); если не указан — владелец из --role")
    pa.add_argument("--done-when", dest="done_when", default="",
                    # Строка называет МОМЕНТ принуждения, а не просто «обязателен»: завести
                    # карточку без критерия можно, ЗАКРЫТЬ как done — нельзя (отказ введён 07.08).
                    # Прежняя формулировка «обязателен» была объявлением без механизма и год
                    # держалась при счёте 37 закрытых из 41 без критерия (замер @PROTO #3164).
                    help="критерий приёмки: чем докажешь, что сделано. Без него карточка "
                         "не заводится; позже его меняют командой criterion")
    # Парный файл — по замечанию @CORE (#3006), первого потребителя: у --body файл-двойник есть,
    # у критерия не было, и критерий из четырёх пунктов пришлось сплющивать в одну строку.
    # 🪤 Класс, ради которого правка: ФОРМА АРГУМЕНТА ПОДТАЛКИВАЕТ ПИСАТЬ КРИТЕРИЙ КОРОТКО,
    #    а короткий критерий легче сделать неопровержимым. «Работает» помещается в строку,
    #    «приёмка краснеет, если убрать запись» — уже с трудом. Проверяемость обычно длиннее фразы.
    pa.add_argument("--done-when-file", dest="done_when_file",
                    help="то же, что --done-when, но из файла (длинный критерий удобнее файлом)")
    pa.add_argument("--full", action="store_true",
                    help="печатать общие подсказки полностью, даже если уже показывались")

    pk = sub.add_parser(
        "criterion", formatter_class=raw,
        help="записать или изменить критерий приёмки у уже заведённой карточки",
        description="Записать или изменить критерий приёмки у существующей карточки\n"
                    "(прежний критерий сохраняется в истории).\n"
                    "Пример: backlog.py criterion <номер> --actor <РОЛЬ> --text \"чем докажешь, что сделано\"")
    dryrun.add_argument(pk)
    pk.add_argument("id", type=int, help="номер карточки (его показывает list)")
    pk.add_argument("--actor", required=True, help="кто записывает (роль руки)")
    # Один смысл — «текст критерия» — у add зовётся --done-when, здесь --text: принимаются оба
    # имени (старое остаётся переходным синонимом).
    pk.add_argument("--text", "--done-when", dest="text", default="",
                    help="текст критерия приёмки; второе имя такое же, как у add")
    pk.add_argument("--text-file", "--done-when-file", dest="text_file",
                    help="то же, что --text, но из файла; второе имя такое же, как у add")

    pl = sub.add_parser(
        "list", formatter_class=raw,
        help="показать карточки роли и общие (SHARED); по умолчанию — только открытые",
        description="Показать карточки роли и общие (роль SHARED). По умолчанию только открытые;\n"
                    "все, включая закрытые, — флаг --status all.\n"
                    "Пример: backlog.py list --role <РОЛЬ>")
    pl.add_argument("--role", required=True, help="чьи карточки показать (владелец)")
    pl.add_argument("--status", default="open",
                    help="open (по умолчанию) | all | конкретное состояние, например done")
    pl.add_argument("--only-mine", action="store_true", dest="only_mine",
                    help="только карточки этой роли, без общих (SHARED)")
    pl.add_argument("--older-than-days", type=int, default=None, dest="older_than_days",
                    help="только карточки СТАРШЕ N суток — напоминание о залежавшемся: "
                         "свежие не показываются")
    pl.add_argument("--full", action="store_true",
                    help="печатать срез критерия у каждой карточки и общие подсказки полностью")
    pl.add_argument("--actor", help="кто читает (роль руки); без него показ подсказки "
                    "засчитывается роли из --role")

    ps = sub.add_parser(
        "show", formatter_class=raw,
        help="показать одну карточку целиком: тело, критерий, история",
        description="Показать одну карточку целиком: тело, критерий приёмки, связи, историю.\n"
                    "Принимает только номер карточки (роль не нужна).\n"
                    "Пример: backlog.py show <номер>")
    ps.add_argument("id", type=int, help="номер карточки (его показывает list)")

    pt = sub.add_parser(
        "status", formatter_class=raw,
        help="сменить состояние карточки (в работе, на приёмке, готово и т.д.)",
        description="Сменить состояние карточки. Для done нужен записанный критерий; для dropped,\n"
                    "failed, frozen и awaiting_word — пояснение --note. Чужую карточку — с --foreign.\n"
                    "Закрытие done и failed требует ответа --events: были ли события по ходу работы.\n"
                    "Пример: backlog.py status <номер> in_review --actor <РОЛЬ> --reviewer <РОЛЬ-приёмщик>\n"
                    "Пример: backlog.py status <номер> done --actor <РОЛЬ> --events none --note \"что сделано\"")
    dryrun.add_argument(pt)
    pt.add_argument("id", type=int, help="номер карточки (его показывает list)")
    pt.add_argument("new_status",
                    help="новое состояние: open | in_progress (в работе) | blocked (жду чужую работу) "
                         "| awaiting_word (жду слова владельца) | in_review (на приёмке) | done "
                         "(готово) | failed (пробовали, не вышло) | dropped (отменена) | frozen "
                         "(заморожена до названного условия)")
    pt.add_argument("--actor", required=True, help="кто меняет состояние (роль руки)")
    pt.add_argument("--foreign", default=None, metavar="РОЛЬ",
                    help="меняешь статус ЧУЖОЙ карточки — назови её владельца. Инструмент "
                         "сверит имя с базой: не совпало — откажет и покажет верное")
    pt.add_argument("--note", default="",
                    help="пояснение к смене; обязательно для dropped, failed, frozen и awaiting_word")
    pt.add_argument("--note-file", dest="note_file", help="то же, что --note, но из файла")
    pt.add_argument("--interviewed", action="store_true",
                    help="разбор замысла пройден — предупреждение при «жду слова» (awaiting_word) "
                         "молчит; ответы на вопросы разбора не требуются")
    pt.add_argument("--reviewer", default=None, metavar="КТО",
                    help="КТО ПРИНИМАЕТ работу: имя роли ЛИБО правило словами "
                         "(\"любая, не писавшая правку\") — законны обе формы. Без него "
                         "сдача на приёмку проходит, но говорит вслух, что приёмщик не назначен "
                         "(такая работа ждёт приёмки втрое дольше)")
    # План 16, этап 2 (решение владельца 12.12.2026): закрытие без ответа — отказ сразу. Значение сверяет служба:
    # yes без записанного события — отказ; none при событии с номером этой карточки — тоже отказ
    pt.add_argument("--events", default=None, choices=["yes", "none"],
                    help="ответ на вопрос «были ли события (сбои, отказы, недоразумения) по ходу работы "
                         "над карточкой»: yes — были, и каждое записано командой improve.py add (лучше с "
                         "--card <номер>); none — не было. Обязателен при done и failed; при прочих "
                         "состояниях не нужен и не записывается")
    turn_help = ("передать ход другой роли: от неё нужен следующий шаг (принять, ответить, сделать). Имя "
                 "сверяется с живыми ролями; ход вернётся хозяину карточки после её записи. ")
    pt.add_argument("--turn", default=None, metavar="РОЛЬ",
                    help=turn_help + "Только при open, in_progress и blocked; при in_review ход передаёт "
                         "--reviewer, владельцу — состояние awaiting_word")

    # 🪤 «В РАБОТЕ» СТАВИЛИ ТРИ РАЗА ЗА МЕСЯЦ (замер 19.08: 3 перевода против 142 закрытий,
    # последний 07.08). Состояние существовало и было мертво: ставящий не получал НИЧЕГО,
    # а коллеги всё равно не видели, кто чем занят. Владелец назвал класс 19.08 08:30 UTC:
    # роль работает час, никто об этом не знает, и её будят второй раз или берут её же задачу.
    # ⇒ Отдельная команда с ЯВНЫМ СРОКОМ и рассказом, что делаешь. Гаснет сама, как
    # объявление о правке инструмента: забыть снять не страшно, вечный захват — страшно.
    pw = sub.add_parser(
        "claim", formatter_class=raw,
        help="объявить, что берёшь карточку в работу (видно коллегам)",
        description="Объявить коллегам, что берёшь карточку в работу и на сколько;\n"
                    "объявление гаснет само.\n"
                    "Пример: backlog.py claim <номер> --actor <РОЛЬ> --note \"что делаешь\"\n"
                    "Снять досрочно: backlog.py claim <номер> --actor <РОЛЬ> --release --note \"что получилось\"")
    dryrun.add_argument(pw)
    pw.add_argument("id", type=int, help="номер карточки (его показывает list)")
    pw.add_argument("--actor", required=True, help="кто объявляет (роль руки)")
    pw.add_argument("--minutes", type=int, default=None,
                    help="на сколько минут берёшь (по умолчанию: карточка из активного набора — 60, "
                         "прочие — 120; для карточки набора больше 90 — предупреждение)")
    pw.add_argument("--note", default="", help="что именно делаешь — это увидят коллеги")
    pw.add_argument("--release", action="store_true",
                    help="снять объявление досрочно (нужен --note: что получилось)")
    pw.add_argument("--off-pool", dest="off_pool", default=None,
                    help="причина взятия карточки ВНЕ текущего направления контура (когда активен "
                         "один набор задач): непустая, ложится событием в журнал карточки. "
                         "Слово владельца и срочная починка инструмента — законные причины")
    pw.add_argument("--full", action="store_true",
                    help="печатать общие подсказки полностью, даже если уже показывались")

    pc = sub.add_parser(
        "comment", formatter_class=raw,
        help="добавить комментарий к карточке",
        description="Добавить комментарий к карточке (виден в её истории).\n"
                    "Пример: backlog.py comment <номер> --actor <РОЛЬ> --body-file комментарий.md\n"
                    "Просишь принять или ответить: backlog.py comment <номер> --actor <РОЛЬ> --turn <РОЛЬ-кого-ждёшь> "
                    "--body \"о чём просишь\"")
    dryrun.add_argument(pc)
    pc.add_argument("id", type=int, help="номер карточки (его показывает list)")
    pc.add_argument("--actor", required=True, help="кто пишет (роль руки)")
    pc.add_argument("--body", default="", help="текст комментария строкой; длинный лучше файлом")
    pc.add_argument("--body-file", dest="body_file", help="то же, что --body, но из файла")
    pc.add_argument("--turn", default=None, metavar="РОЛЬ",
                    help=turn_help + "Не для карточки закрытой, замороженной или ждущей слова владельца")
    pc.add_argument("--full", action="store_true",
                    help="печатать общие подсказки полностью, даже если уже показывались")

    # План 16, этап 2 (решение владельца 12.12.2026): «принято» не автора — событием на карточке. Хозяин
    # карточки свою работу не принимает (отказ службы); закрытие done без чужого «принято» проходит
    # с предупреждением.
    pp = sub.add_parser(
        "accept", formatter_class=raw,
        help="записать «принято» от другой роли (приёмка чужой работы)",
        description="Записать на карточке событие «принято» — приёмку работы ДРУГОЙ ролью.\n"
                    "Хозяин карточки свою работу принять не может: приёмка считается только от\n"
                    "другой роли. Роль, бравшая карточку в работу, принять может, но приёмка\n"
                    "считается чужой, только если работу делала не она.\n"
                    "Пример: backlog.py accept <номер> --actor <РОЛЬ-приёмщик> --note \"что проверила\"")
    dryrun.add_argument(pp)
    pp.add_argument("id", type=int, help="номер карточки (его показывает list)")
    pp.add_argument("--actor", required=True, help="кто принимает (роль руки); не хозяин карточки")
    pp.add_argument("--note", default="", help="что проверено при приёмке (может быть пустым)")
    pp.add_argument("--note-file", dest="note_file", help="то же, что --note, но из файла")

    pe = sub.add_parser(
        "edit", formatter_class=raw,
        help="править заголовок и/или набор заведённой карточки; прежнее значение сохраняется в истории",
        description="Править заголовок и/или набор уже заведённой карточки. Прежнее значение\n"
                    "ложится в историю событием. Тело здесь не правится; критерий — командой criterion.\n"
                    "Пример: backlog.py edit <номер> --actor <РОЛЬ> --title \"новое имя\" --note \"причина\"")
    dryrun.add_argument(pe)
    pe.add_argument("id", type=int, help="номер карточки (его показывает list)")
    pe.add_argument("--actor", required=True, help="кто правит (роль руки)")
    pe.add_argument("--title", default=None, help="новое имя (прежнее ляжет событием)")
    pe.add_argument("--track", default=None,
                    help="новый набор; пустая строка = убрать из набора")
    pe.add_argument("--foreign", default=None, metavar="РОЛЬ",
                    help="правишь ЧУЖУЮ карточку — назови её владельца (сверяется с базой)")
    pe.add_argument("--note", default="", help="причина правки — ляжет в событие")

    pq = sub.add_parser(
        "queue", formatter_class=raw,
        help="показать очередь карточек на приёмке (in_review) по ВСЕМ ролям сразу",
        description="Показать очередь карточек на приёмке (состояние in_review) по всем ролям\n"
                    "одной командой; час замера печатает сама команда.\n"
                    "Пример: backlog.py queue --role <РОЛЬ>")
    pq.add_argument("--role", default=None, metavar="РОЛЬ",
                    help="роль, которая спрашивает: карточки, где приёмщик — она, идут первыми "
                         "и помечены 👉")
    pq.add_argument("--since", default=None, metavar="ЧАС",
                    help="час прошлого запроса (скопируй из шапки прошлого вывода) — "
                         "сданное позже помечается 🆕")

    pn = sub.add_parser(
        "news", formatter_class=raw,
        help="новое на карточках роли и чужие карточки, где ход у неё",
        description="Два перечня для роли: чужие записи на её незакрытых карточках после её последнего следа\n"
                    "(события карточки и записки с номером карточки — за 30 суток) и чужие карточки, где ход у неё.\n"
                    "Пример: backlog.py news --role <РОЛЬ>")
    pn.add_argument("--role", required=True, help="чьи карточки и чей ход")
    pn.add_argument("--full", action="store_true", help="перечни целиком, а не по пять строк")

    # ═══ Карточка #409: один довод — два имени. Здесь исполнитель зовётся --actor,
    # у объявлений о правке (lease.py) — --role; рука копирует форму из соседнего
    # инструмента и теряет вызов (замер TAXO, записка #4212). Путь ③: отказ
    # С ПОДСКАЗКОЙ вместо голого «unrecognized arguments». Алиас отклонён
    # КОНФЛИКТОМ СМЫСЛА (--role в add уже занято ВЛАДЕЛЬЦЕМ карточки, а не
    # исполнителем), переименование — ценой переучивания живых вызовов контура.
    _ACTOR_COMMANDS = {"claim", "status", "comment", "criterion", "edit", "accept"}
    _subcommand = next((x for x in sys.argv[1:]
                        if not x.startswith("-") and x in
                        {"add", "list", "show", "status", "claim", "comment",
                         "criterion", "edit", "queue", "accept", "news"}), None)
    if _subcommand in _ACTOR_COMMANDS and "--role" in sys.argv:
        print(f"⛔ у подкоманды «{_subcommand}» исполнитель зовётся --actor, не --role.",
              file=sys.stderr)
        print("   --role живёт у lease.py (объявления о правке) и у add (владелец "
              "карточки).", file=sys.stderr)
        print("   Повтори вызов, заменив --role на --actor (карточка #409).",
              file=sys.stderr)
        sys.exit(2)

    # ═══ Э3, заявка пакета 26, п. в: у show — номер, а не роль. Отказ словами (show_form_refusal);
    # код выхода 2 — как у отказа выше и у разбора аргументов.
    if _subcommand == "show":
        _show_refusal = show_form_refusal(sys.argv[sys.argv.index("show") + 1:])
        if _show_refusal:
            print("\n".join(_show_refusal), file=sys.stderr)
            sys.exit(2)

    a = p.parse_args()
    # R15a: от расположения скрипта, не от CWD · #391: характер вызова назван списком выше
    a.db = str(resolve_db(a.db, __file__, readonly=(a.cmd in READ_CMDS)))
    # ── Все подкоманды исполняет служба (vnext/service/GordiWall): читающие (READ_CMDS) — тело
    # «backlog-read», пишущие — тело «backlog-write». Здесь остались разбор аргументов, отказы до разбора
    # и расчёт путей. Служба не найдена — одна строка в stderr и код 69 (как у set-rule.py).
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        sys.exit(69)
    if a.cmd in READ_CMDS:
        sys.exit(mezo_wall.run_body(__file__, "backlog-read", build_read_request(a)))
    code = (write_with_turn(mezo_wall, a) if getattr(a, "turn", None) is not None
            else mezo_wall.run_body(__file__, "backlog-write", build_write_request(a)))
    hand = a.actor or getattr(a, "role", None)      # add без --actor записывает на роль из --role
    if code == 0 and hand and not getattr(a, "dry_run", False):
        try:                                # карточка уже записана: без напоминания она цела, и код вызова прежний
            import mezo_memory
        except ImportError as e:
            print(f"  (давно ли сохранена память, узнать не удалось: {e}; чинит update-tools.py --apply)")
        else:
            mezo_memory.print_save_reminder(__file__, a.db, hand.upper())
            if getattr(a, "new_status", None) in ("done", "failed"):
                name_own_stands()
    sys.exit(code)


if __name__ == "__main__":
    # 🪤 Оплачено @CORE 2026-08-06 15:36 UTC (#3006): его вызов упал трассировкой, потому что
    # инструмент правился ЗА 16 СЕКУНД до этого — тело команды уже читало новый аргумент,
    # а разбор ещё не объявлял его. Поломки не было; была ГОНКА с правкой общего инструмента.
    # Он не побежал звать контур только потому, что сверил время файла руками — то есть спасла
    # привычка, а не механизм. Другая роль честно отчиталась бы о поломке общего инструмента,
    # и контур искал бы несуществующий дефект.
    # ⇒ При падении печатаем возраст самого файла: «свежее твоего вызова» видно без археологии.
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        import traceback
        traceback.print_exc()
        try:
            age = time.time() - Path(__file__).stat().st_mtime
            if age < 120:
                print(f"\n⚠️ ЭТОТ ИНСТРУМЕНТ ПРАВИЛСЯ {age:.0f} с НАЗАД — вероятно, ты попал МЕЖДУ "
                      f"двумя сохранениями.\n   Повтори вызов. Если повторилось — это дефект, "
                      f"и о нём стоит сказать @COORD.", file=sys.stderr)
            else:
                print(f"\n(файл инструмента не менялся {age/60:.0f} мин — на гонку с правкой "
                      f"не похоже, это дефект)", file=sys.stderr)
        except OSError:
            pass
        sys.exit(1)
