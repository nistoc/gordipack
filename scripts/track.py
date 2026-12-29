# -*- coding: utf-8 -*-
"""
track.py — ПУЛ КАК РАБОЧАЯ ЕДИНИЦА (П③ плана «Роли не забывают», слово владельца
27.08 18:33 UTC: все роли работают над ОДНИМ пулом связанных задач за раз).

Пул = существующая таблица tracks; этот инструмент оживляет её мёртвые поля
(plan_md — 7 записей, ни одна не читалась; owner_decision — то же) и даёт пулу
вид, закрытие с вердиктами и триаж остатка.

    python <КОНТУР>/.mezosync/scripts/track.py view                # сводка активного пула
    python <КОНТУР>/.mezosync/scripts/track.py open --id TRACK-X --title "..." --actor РОЛЬ
    python <КОНТУР>/.mezosync/scripts/track.py plan --id TRACK-X --actor РОЛЬ --file план.md
    python <КОНТУР>/.mezosync/scripts/track.py verdict --id TRACK-X --role РОЛЬ --kind process --verdict "чисто"
    python <КОНТУР>/.mezosync/scripts/track.py close --id TRACK-X --actor РОЛЬ
    python <КОНТУР>/.mezosync/scripts/track.py triage                # три корзины остатка вне пула

ГРАНИЦЫ, НАЗВАННЫЕ ВСЛУХ:
  · триаж НИЧЕГО НЕ МЕНЯЕТ — он печатает корзины и ГОТОВЫЕ команды; решение
    исполняет РУКА РОЛИ-ХОЗЯИНА (слово владельца: заморозка/закрытие — не скопом);
  · слово владельца из open --word сверяется с записью чата (owner_hour.py): слова в «кавычках»
    и час. Чужой час — отказ; слов в записях нет, слова без «кавычек» или нет точного
    часа — тоже, пока не названа причина (--word-hour-reason). Запрос прямо в службу эту сверку минует;
  · план пула ПИШЕТ роль-инициатор, СУДИТ координатор — инструмент записывает
    и журналирует, оценки не выносит;
  · закрытие требует вердикты у КАЖДОГО участника (состав — ЗАМЕРОМ по карточкам
    и событиям пула, не списком в коде); лазейка --no-verdicts требует причину
    и оставляет след в журнале действий.

ТЕЛО В СЛУЖБЕ (Э4, карточка 806). Разбор аргументов и расчёт путей остались здесь; всё остальное — чтение и
запись пулов, печать, журнал правок, холостой прогон — делает тело `track` в службе (vnext/service/GordiWall).
Скрипт шлёт ему запрос и отдаёт ответ как есть; службу находит mezo_wall.py (файл wall-origin.txt рядом со
скриптом · сборка в дереве пакета · каталог контура). Служба не найдена — одна строка в stderr и код 69.
"""
import argparse
import os
import sys
from pathlib import Path

import owner_hour
from mezo_paths import resolve_db

S = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser(description="Пул как рабочая единица (П③)")
    ap.add_argument("--db", default=None, help="необязателен: путь резолвится от скрипта (R15a)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("open", help="открыть пул")
    p.add_argument("--id", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--actor", required=True)
    p.add_argument("--plan-file")
    p.add_argument("--skills", help="скиллы под задачу (П⑥, стартовая сводка)")
    p.add_argument("--word", help="слово владельца, которым пул открыт: " + owner_hour.FORM)
    owner_hour.add_reason(p)
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("plan", help="записать словесный слой плана")
    p.add_argument("--id")
    p.add_argument("--actor", required=True)
    p.add_argument("--file", required=True)
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("view", help="просмотр пула: план, части по ролям, кто над чем, застрявшее")
    p.add_argument("--id")

    p = sub.add_parser("verdict", help="вердикт закрытия (documentation | process)")
    p.add_argument("--id")
    p.add_argument("--role", required=True)
    p.add_argument("--kind", required=True, choices=["documentation", "process"])
    p.add_argument("--verdict", required=True, help="«чисто» — тоже вердикт, явный")
    p.add_argument("--body-file")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("close", help="закрыть пул (не закроется без вердиктов участников)")
    p.add_argument("--id")
    p.add_argument("--actor", required=True)
    p.add_argument("--no-verdicts", action="store_true")
    p.add_argument("--reason")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("triage", help="три корзины остатка вне пула (П①); ничего не меняет")

    a = ap.parse_args()
    db = resolve_db(a.db, __file__)

    if a.cmd == "open" and (a.word or "").strip():
        try:
            mark = owner_hour.mark_of(a.word, db=db, script_file=__file__, reason=a.word_hour_reason,
                                      sample=f'--word "{owner_hour.FORM}"')
        except owner_hour.NotAccepted as e:
            print(e, file=sys.stderr)
            return 1
        a.word += f" ({mark})" if mark else ""

    # Пути файлов — абсолютными: тело не знает, из какого каталога позван скрипт. Пустая строка остаётся
    # пустой (у прежнего скрипта она значила «файл не назван»).
    def _file(name):
        value = getattr(a, name, None)
        return os.path.abspath(value) if value else value

    # В запросе — все аргументы всех подкоманд: чего у подкоманды нет, уходит как null (флаги — как false).
    request = {
        "cmd": a.cmd, "db": str(db), "dry_run": bool(getattr(a, "dry_run", False)),
        "id": getattr(a, "id", None), "title": getattr(a, "title", None), "actor": getattr(a, "actor", None),
        "plan_file": _file("plan_file"), "skills": getattr(a, "skills", None), "word": getattr(a, "word", None),
        "file": _file("file"), "role": getattr(a, "role", None), "kind": getattr(a, "kind", None),
        "verdict": getattr(a, "verdict", None), "body_file": _file("body_file"),
        "no_verdicts": bool(getattr(a, "no_verdicts", False)), "reason": getattr(a, "reason", None),
        # каталог скриптов прямыми косыми: тело печатает его в готовых командах разбора остатка
        "script_dir_posix": S.as_posix(),
    }
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        return 69
    return mezo_wall.run_body(__file__, "track", request)


if __name__ == "__main__":
    sys.exit(main())
