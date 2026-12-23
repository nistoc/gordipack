#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""СОБЫТИЯ КОНТУРА И ИХ КЛАССЫ: записать событие · показать классы · показать один класс (план 16, этап 1) ·
первая оценка класса — «меру не вводим» или мера (план 16, этап 3) · сверка мер — исход verified или failed
(план 16, этап 4) · проверка для общего прогона и строка стартовой сводки (план 16, этап 5).

Событие — то, на чём контур учится: сбой, нехватка инструмента, новый тип задачи, близкий промах. Каждое событие
лежит в своём КЛАССЕ (ключ вида «tool:db-q:sql-error» или «card:no-criterion»), у класса — счётчик событий и
состояние: новый → оценён → мера внесена → проверена (или «не удержала»). Повтор одного и того же виден числом,
а не перечитыванием ленты.

ОЦЕНКА КЛАССА (assess) — ровно одно из двух:
  --skip --reason «…» ... меру не вводим: только у нового класса, причина обязательна;
  --measure ............. мера: карточка с меткой improve (критерий приёмки — способ проверки), способ проверки,
                          срок, строка меры; слой (--layer), вид (--kind) и чья мера (--whose) — из перечней.
                          Вид text: срок (сейчас + 7 суток) и способ проверки («окно 7 суток без нового сбоя»)
                          ставит служба, --check и --due не принимаются; у слоя containment вид text не
                          принимается. Виды check и tool: --check и --due обязательны, срок — позже текущего часа.
                          --track <набор> — набор карточки-меры, как у backlog.py add --track.
Карточку с меткой, начинающейся на «improv», backlog.py add не заводит: её заводит только assess --measure.

ИСХОД МЕРЫ (этап 4): сбой (failure или tool-gap) класса после его меры — мера не удержала: add сам ставит исход
failed, класс → «не удержала»; следующая мера — снова assess --measure (вторая мера вида text после не удержавшей
текстовой не принимается). Сверка settle проверяет меры: text — окно прошло без сбоя; check и tool — карточка done
и «принято» не её владельца. Без --apply settle только показывает, что поставила бы; с --apply — пишет.
Карточка меры закрыта failed — мера не удержала; снята (dropped) — мера не проверяется (этап 5).

КОНТРОЛЬ И ЧИСЛА (этап 5):
  guard ... проверка «улучшения» общего прогона guard-all.py: класс без первой оценки, чьё первое событие старше
            трёх суток, и мера без способа проверки — находки (строки 🔴, код 1); последняя строка — «ИТОГО
            улучшения: …». Службы нет — строка «⛔ улучшения не проверялись: служба недоступна (код 69)», код 69.
  brief ... строка стартовой сводки role-brief.py: классов без оценки и мер без исхода с вышедшим сроком; при нулях
            не печатает ничего.
  assess … слово о цене разбора — у обоих исходов ровно один из двух ключей (с выпуска 19.12 обязательно):
            --tokens N — tokens помощников (subagent, workflow), целое от 1: вывод и новое на входе из журнала
            помощника (число из извещения о его завершении — размер окна, не расход); --own-hand — разбор своей
            рукой, помощников не было. Цена — это tokens помощников: работа своей рукой в цену не входит и не меряется,
            и это не ноль. Слово пишется в строку журнала класса, которой оценка его переводит. Ни одного ключа или
            оба — отказ службы; --tokens 0 — отказ (помощников не было — --own-hand).

МЕРА «ИНСТРУКЦИЯ ПАКЕТА» (этап 6): --whose pack — менять нужно пакет. Такой мере получатель карточки обязателен:
  --role — редактор пакета контура, а где своего редактора нет — координатор; без --role и с ролью, которой нет в
  таблице ролей контура, — отказ, ничего не записано. Заявку в пакет готовит координатор:
  pack-body --class <ключ> --out <файл> — тело заявки (ЗАМЕР · КЛАСС · ПРЕДЛОЖЕНИЕ) по мере класса, только чтение;
  файл — UTF-8 с концами строк LF, существующий файл не затирается. Имена ролей контура, найденные в теле, служба
  называет в stderr: в файл они не идут. Дальше — прочесть файл целиком, затем gordi-issue.py create --dry-run, затем
  create: репозиторий пакета публичный.

ТЕЛО В СЛУЖБЕ. Разбор аргументов, справка и путь базы — здесь; проверки, запись и печать делает тело `improve`
службы (vnext/service/GordiWall/ImproveBody.cs). Скрипт шлёт ему запрос и отдаёт ответ как есть; службу находит
mezo_wall.py. Служба не найдена — одна строка в stderr и код 69. Прямого SQL в этом файле нет.
Пять программ контура записывают свои отказы сами, молча — через scripts/mezo_improve.py: событие пишется, только
когда программа работает с живой базой контура; работая с копией, не пишет никуда.

📌 Читать так:
    improve.py list                          все классы: счётчик, состояние, последнее событие
    improve.py list --full                   и под каждым классом — три последних события
    improve.py list --state new              только классы, ждущие первой оценки
    improve.py show <ключ>                   класс и его события, от новых к старым
📌 Записать:
    improve.py add --actor <РОЛЬ> --kind near-miss --class <ключ> --text "что случилось"
    тот же вызов с --dry-run — показать, что запишется, ничего не записав
📌 Оценить класс:
    improve.py assess <ключ> --actor <РОЛЬ> --skip --reason "почему меру не вводим" --own-hand
    improve.py assess <ключ> --actor <РОЛЬ> --measure --title "заголовок" --layer cause --kind check --whose pack \\
        --role <ПОЛУЧАТЕЛЬ> --body-file разбор.md --check "чем проверить, что мера держит" --due 2026-12-31 \\
        --tokens 41000
📌 Собрать тело заявки в пакет (только чтение):
    improve.py pack-body --class <ключ> --out заявка.md
📌 Сверить меры:
    improve.py settle --actor <РОЛЬ>              показать, что сверка поставила бы, ничего не записав
    improve.py settle <ключ> --actor <РОЛЬ> --apply   записать исходы (только этот класс)
📌 Проверить и счесть (только чтение):
    improve.py guard                         проверка для общего прогона: находки и строка ИТОГО
    improve.py brief                         строка стартовой сводки (или ничего)

Коды выхода: 0 — сделано · 1 — отказ словами (ничего НЕ записано) · 2 — негодные аргументы · 64 — негодный запрос
к телу · 69 — службы нет · 70 — внутренний сбой тела.
"""
import argparse
import contextlib
import io
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mezo_paths import resolve_db  # noqa: E402 — путь к базе от расположения скрипта, не от CWD

# Проверка ссылок «#N» в теле карточки-меры — подпроцесс Python, который зовёт служба; от модуля нужен только путь
# к ней (как у backlog.py). Модуль не подключился — в запросе null, служба скажет об этом сама.
try:
    import refs_check  # noqa: E402
except Exception:  # noqa: BLE001 — поломка модуля дешевле несделанной оценки
    refs_check = None

KINDS = ("failure", "tool-gap", "new-task", "near-miss")
SOURCES = ("role", "tool", "owner", "contour")
STATES = ("new", "assessed", "measured", "verified", "failed")
LAYERS = ("containment", "cause", "detection", "systemic")
MEASURE_KINDS = ("text", "check", "tool")
OWNERS = ("pack", "contour", "plugin", "role")
PRIORITIES = ("low", "normal", "high", "critical")
READ_CMDS = {"list", "show", "guard", "brief", "pack-body"}
NO_SERVICE_CODE = 69                        # код клиента: служба не найдена или не запустилась (как у mezo_wall)
GUARD_NO_SERVICE = f"⛔ улучшения не проверялись: служба недоступна (код {NO_SERVICE_CODE})"

# Все аргументы всех подкоманд — ключи запроса к телу. Чего у подкоманды нет, уходит как null.
REQUEST_KEYS = ("dry_run", "actor", "kind", "source", "class_key", "text", "text_file", "tool", "exit_code",
                "card", "note", "full", "state", "limit",
                # assess (этап 3)
                "skip", "measure", "reason", "title", "layer", "measure_kind", "whose", "body", "body_file", "role",
                "priority", "check", "due", "refs_checker", "python", "env_role",
                # assess --track и settle (этап 4)
                "track", "apply",
                # assess --tokens (этап 5) и --own-hand (выпуск 19.12): оба уходят как даны — ровно ли один назван,
                # судит служба, а не разбор ключей
                "tokens", "own_hand")
# pack-body (этап 6) шлёт только class_key — он уже в перечне; --out остаётся у клиента: файл пишет он, не служба
OUT_WRITTEN = "тело заявки записано: {path} · прочти целиком перед подачей: репозиторий пакета публичный"

KIND_HELP = ("вид: failure — сбой · tool-gap — не хватило инструмента · new-task — новый тип задачи · "
             "near-miss — близкий промах")
SOURCE_HELP = ("откуда событие: role — роль (по умолчанию) · tool — инструмент · owner — владелец · "
               "contour — другой контур")
LAYER_HELP = ("слой меры: containment — сдержать · cause — устранить причину · detection — обнаружить · "
              "systemic — изменить систему")
MEASURE_KIND_HELP = ("вид меры: text — текст (срок и способ проверки ставит служба) · check — проверка · "
                     "tool — инструмент (у check и tool обязательны --check и --due)")
OWNER_HELP = "чья мера: pack — пакет · contour — контур · plugin — plugin · role — роль"
MEASURE_NEEDS = (("title", "--title"), ("layer", "--layer"), ("measure_kind", "--kind"), ("whose", "--whose"))


def write_new(path: str, text: str) -> str | None:
    """Записать текст в НОВЫЙ файл: UTF-8, концы строк LF. Файл уже есть или не открылся — слова отказа (прежний файл не
    тронут), иначе None. Проверка «уже есть» — сам режим открытия «x»: между проверкой и записью окна нет."""
    try:
        with open(path, "x", encoding="utf-8", newline="\n") as target:
            target.write(text.replace("\r\n", "\n"))
    except FileExistsError:
        return f"файл {path} уже есть: прежний не затирается — назови новый файл"
    except OSError as e:
        return f"файл {path} не открылся на запись ({e.strerror or e})"
    return None


def body_to_file(wall, request: dict, path: str) -> int:
    """pack-body --out: тело службы — в файл, а не в stdout. Поток ошибок службы (отказы и строки об именах ролей)
    человек видит как есть, в файл он не идёт. Файл пишется только при коде 0; иначе печатается то, что служба
    отдала в stdout, и код службы."""
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        code = wall.run_body(__file__, "improve", request)
    if code != 0:
        sys.stdout.write(captured.getvalue())
        return code
    refused = write_new(path, captured.getvalue())
    if refused is not None:
        sys.stderr.write(f"⛔ тело заявки НЕ записано — {refused}\n")
        return 1
    print(OUT_WRITTEN.format(path=path))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="события контура и их классы со счётчиком")
    ap.add_argument("--db", default=None, help="путь к базе (по умолчанию — от расположения скрипта)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    add = sub.add_parser("add", help="записать событие")
    add.add_argument("--db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    add.add_argument("--actor", required=True, help="кто записывает: имя роли (или tool:<имя программы>)")
    add.add_argument("--kind", required=True, choices=KINDS, help=KIND_HELP)
    add.add_argument("--class", dest="class_key", required=True, metavar="КЛЮЧ",
                     help="ключ класса: строчные латинские буквы, цифры и знаки «:._-», длина 3–80")
    text = add.add_mutually_exclusive_group(required=True)
    text.add_argument("--text", help="что случилось")
    text.add_argument("--text-file", dest="text_file", metavar="ФАЙЛ", help="что случилось — из файла (UTF-8)")
    add.add_argument("--source", default="role", choices=SOURCES, help=SOURCE_HELP)
    add.add_argument("--card", type=int, metavar="N", help="номер карточки, к которой относится событие")
    add.add_argument("--note", type=int, metavar="N", help="номер записки, где событие описано")
    add.add_argument("--tool", metavar="ИМЯ", help="программа, на которой случилось событие")
    add.add_argument("--exit-code", dest="exit_code", type=int, metavar="N", help="код выхода той программы")
    add.add_argument("--dry-run", dest="dry_run", action="store_true",
                     help="показать, что запишется, ничего не записав (работа идёт с копией базы в памяти)")

    lst = sub.add_parser("list", help="классы событий: счётчик, состояние, последнее событие")
    lst.add_argument("--db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    lst.add_argument("--full", action="store_true", help="под каждым классом — три последних события")
    lst.add_argument("--state", choices=STATES, help="только классы в этом состоянии")

    show = sub.add_parser("show", help="класс, его меры и события, от новых к старым")
    show.add_argument("--db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    show.add_argument("class_key", metavar="КЛЮЧ", help="ключ класса")
    show.add_argument("--limit", type=int, default=50, help="сколько событий показать (по умолчанию 50)")

    ass = sub.add_parser("assess", help="первая оценка класса: --skip (меру не вводим) или --measure (мера)")
    ass.add_argument("--db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    ass.add_argument("class_key", metavar="КЛЮЧ", help="ключ класса")
    ass.add_argument("--actor", required=True, help="кто оценивает: имя роли")
    way = ass.add_mutually_exclusive_group(required=True)
    way.add_argument("--skip", action="store_true",
                     help="меру не вводим (нужна причина --reason); только у нового класса")
    way.add_argument("--measure", action="store_true", help="мера: карточка, способ проверки и срок")
    ass.add_argument("--reason", help="почему меру не вводим (для --skip)")
    ass.add_argument("--title", help="заголовок карточки-меры (для --measure)")
    ass.add_argument("--layer", choices=LAYERS, help=LAYER_HELP)
    ass.add_argument("--kind", dest="measure_kind", choices=MEASURE_KINDS, help=MEASURE_KIND_HELP)
    ass.add_argument("--whose", choices=OWNERS, help=OWNER_HELP)
    body = ass.add_mutually_exclusive_group()
    body.add_argument("--body", help="тело карточки-меры — разбор: почему случилось · почему не поймали · "
                                     "почему система позволила")
    body.add_argument("--body-file", dest="body_file", metavar="ФАЙЛ", help="то же из файла (UTF-8)")
    ass.add_argument("--role", help="чья карточка-мера (по умолчанию — оценивающая роль)")
    ass.add_argument("--priority", default="normal", choices=PRIORITIES,
                     help="срочность карточки (по умолчанию normal)")
    ass.add_argument("--check", help="способ проверки, что мера держит (виды check и tool)")
    ass.add_argument("--due", metavar="СРОК",
                     help='срок проверки, UTC: ГГГГ-ММ-ДД (конец этих суток) или "ГГГГ-ММ-ДД ЧЧ:ММ[:СС]" '
                          "(виды check и tool)")
    ass.add_argument("--track", metavar="НАБОР",
                     help="набор задач (пул) карточки-меры — как у backlog.py add --track: если в контуре один "
                          "активный набор, карточка вне него заводится замороженной")
    # Слово о цене разбора — ровно один из двух ключей; пару служба судит сама (отказ называет оба), поэтому здесь
    # ключи не взаимоисключающие и не обязательные: клиент тонкий
    ass.add_argument("--tokens", type=int, metavar="N",
                     help="цена разбора: tokens помощников (subagent, workflow), целое от 1 (у --skip и у --measure): "
                          "вывод и новое на входе из журнала помощника, а не число из извещения о его завершении "
                          "(то — размер окна); нужен ровно один из ключей --tokens и --own-hand")
    ass.add_argument("--own-hand", dest="own_hand", action="store_true",
                     help="разбор своей рукой, помощников не было: в цену он не входит и не меряется, и это не ноль "
                          "(у --skip и у --measure); нужен ровно один из ключей --tokens и --own-hand")

    stl = sub.add_parser("settle", help="сверка мер: исход verified или failed (без --apply — только показ)")
    stl.add_argument("--db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    stl.add_argument("class_key", nargs="?", metavar="КЛЮЧ", help="только этот класс (по умолчанию — все)")
    stl.add_argument("--actor", required=True, help="кто сверяет: имя роли")
    stl.add_argument("--apply", action="store_true",
                     help="записать исходы (без ключа — показать, что сверка поставила бы, база не меняется)")

    grd = sub.add_parser("guard", help="проверка «улучшения» для общего прогона: находки и строка ИТОГО (только чтение)")
    grd.add_argument("--db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    brf = sub.add_parser("brief", help="строка стартовой сводки: классы без оценки и меры с вышедшим сроком "
                                       "(при нулях — ничего; только чтение)")
    brf.add_argument("--db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)

    pkb = sub.add_parser("pack-body", help="тело заявки в пакет по мере «инструкция пакета» — разделы ЗАМЕР · КЛАСС · "
                                           "ПРЕДЛОЖЕНИЕ для gordi-issue.py create (только чтение)")
    pkb.add_argument("--db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    pkb.add_argument("--class", dest="class_key", required=True, metavar="КЛЮЧ", help="ключ класса")
    pkb.add_argument("--out", metavar="ФАЙЛ",
                     help="записать тело в файл (UTF-8, концы строк LF); существующий файл не затирается — отказ")

    a = ap.parse_args()
    if a.cmd == "assess" and a.measure:
        # Заголовок, слой, вид и чья мера нужны мере всегда: без них — отказ разбора ключей, служба не зовётся
        missing = [flag for name, flag in MEASURE_NEEDS if getattr(a, name) is None]
        if missing:
            ass.error(f"--measure требует ещё: {' '.join(missing)}")
    a.db = str(resolve_db(a.db, __file__, readonly=(a.cmd in READ_CMDS or (a.cmd == "settle" and not a.apply))))

    # Запрос — по подкоманде, ПРЯМЫМ обращением к её аргументам: флаг, переименованный в разборщике, роняет
    # скрипт здесь же, а не уходит в тело молчаливым null
    request = dict.fromkeys(REQUEST_KEYS)
    request.update(cmd=a.cmd, db=a.db)
    if a.cmd == "add":
        request.update(dry_run=a.dry_run, actor=a.actor, kind=a.kind, source=a.source, class_key=a.class_key,
                       text=a.text, text_file=str(Path(a.text_file).resolve()) if a.text_file else None,
                       tool=a.tool, exit_code=a.exit_code, card=a.card, note=a.note)
    elif a.cmd == "list":
        request.update(full=a.full, state=a.state)
    elif a.cmd == "assess":
        request.update(actor=a.actor, class_key=a.class_key, skip=a.skip, measure=a.measure, reason=a.reason,
                       title=a.title, layer=a.layer, measure_kind=a.measure_kind, whose=a.whose, body=a.body,
                       body_file=str(Path(a.body_file).resolve()) if a.body_file else None, role=a.role,
                       priority=a.priority, check=a.check, due=a.due, track=a.track, tokens=a.tokens,
                       own_hand=a.own_hand,
                       refs_checker=str(refs_check.CHECKER) if refs_check is not None else None,
                       python=sys.executable, env_role=os.environ.get("MEZO_ROLE"))
    elif a.cmd == "settle":
        request.update(actor=a.actor, class_key=a.class_key, apply=a.apply)
    elif a.cmd in ("guard", "brief"):
        pass                                # кроме базы, ключей нет
    elif a.cmd == "pack-body":
        request.update(class_key=a.class_key)
    else:
        request.update(class_key=a.class_key, limit=a.limit)
    out = a.out if a.cmd == "pack-body" else None
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        code = NO_SERVICE_CODE
    else:
        if out is None:
            code = mezo_wall.run_body(__file__, "improve", request)
        else:
            code = body_to_file(mezo_wall, request, out)    # pack-body --out: тело — в файл, не в stdout
    # Проверка общего прогона: служба недоступна — третий исход, не находка. Строка — в stdout: общий прогон на коде
    # не 0 берёт первую строку со знаком ⛔, и строка провала скажет «не проверялись», а не покажет находку
    if a.cmd == "guard" and code == NO_SERVICE_CODE:
        print(GUARD_NO_SERVICE)
    return code


if __name__ == "__main__":
    sys.exit(main())
