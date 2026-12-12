#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""СОБЫТИЯ КОНТУРА И ИХ КЛАССЫ: записать событие · показать классы · показать один класс (план 16, этап 1).

Событие — то, на чём контур учится: сбой, нехватка инструмента, новый тип задачи, близкий промах. Каждое событие
лежит в своём КЛАССЕ (ключ вида «tool:db-q:sql-error» или «card:no-criterion»), у класса — счётчик событий и
состояние: новый → оценён → мера внесена → проверена (или «не удержала»). Повтор одного и того же виден числом,
а не перечитыванием ленты.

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

Коды выхода: 0 — сделано · 1 — отказ словами (событие НЕ записано) · 2 — негодные аргументы · 64 — негодный запрос
к телу · 69 — службы нет · 70 — внутренний сбой тела.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mezo_paths import resolve_db  # noqa: E402 — путь к базе от расположения скрипта, не от CWD

KINDS = ("failure", "tool-gap", "new-task", "near-miss")
SOURCES = ("role", "tool", "owner", "contour")
STATES = ("new", "assessed", "measured", "verified", "failed")
READ_CMDS = {"list", "show"}

# Все аргументы всех подкоманд — ключи запроса к телу. Чего у подкоманды нет, уходит как null.
REQUEST_KEYS = ("dry_run", "actor", "kind", "source", "class_key", "text", "text_file", "tool", "exit_code",
                "card", "note", "full", "state", "limit")

KIND_HELP = ("вид: failure — сбой · tool-gap — не хватило инструмента · new-task — новый тип задачи · "
             "near-miss — близкий промах")
SOURCE_HELP = ("откуда событие: role — роль (по умолчанию) · tool — инструмент · owner — владелец · "
               "contour — другой контур")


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

    show = sub.add_parser("show", help="класс и его события, от новых к старым")
    show.add_argument("--db", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    show.add_argument("class_key", metavar="КЛЮЧ", help="ключ класса")
    show.add_argument("--limit", type=int, default=50, help="сколько событий показать (по умолчанию 50)")

    a = ap.parse_args()
    a.db = str(resolve_db(a.db, __file__, readonly=(a.cmd in READ_CMDS)))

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
    else:
        request.update(class_key=a.class_key, limit=a.limit)
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        return 69
    return mezo_wall.run_body(__file__, "improve", request)


if __name__ == "__main__":
    sys.exit(main())
