r"""
set-registry.py — писатель для реестровых таблиц mezosync.db: tracks, invariants,
backlog_tests, templates.

ЗАЧЕМ: 16.07 обнаружено системно (грепом по тулкиту), что эти 4 таблицы пусты
НЕ по забывчивости — у них просто НЕТ ПИСАТЕЛЯ:
    tracks        — читает export-markdown.py, писать нечем
    invariants    — читает export-markdown.py, писать нечем
    backlog_tests — читает показ карточки (backlog.py show; с Э4 — тело backlog-read службы), писать нечем
    templates     — не читает и не пишет никто
Тот же класс, что находка STUD #1959 про двойную запись: читатель есть,
правило ссылается, а механизма нет. Данные, залитые руками мимо инструмента,
превращаются в ложь при первой же правке — поэтому сначала писатель.

ЗАПУСК:
    python <КОНТУР>/.mezosync/scripts/set-registry.py track     --id TRACK-X --title "..." [--status active]
    python <КОНТУР>/.mezosync/scripts/set-registry.py invariant --code VERIFY-AT-SOURCE --desc "..."
    python <КОНТУР>/.mezosync/scripts/set-registry.py test      --backlog-id 5 --title "..." --method "..." \
                                              [--command "..."] [--expected "..."]
    python <КОНТУР>/.mezosync/scripts/set-registry.py template  --role-type <тип роли> --name "<имя>" --prompt-file f
    python <КОНТУР>/.mezosync/scripts/set-registry.py list      [track|invariant|test|template]

Все подкоманды идемпотентны (INSERT OR REPLACE по ключу) и пишут в audit_log.
Без --apply — dry-run.

КТО ПИШЕТ (для записи, --apply): флаг --actor <РОЛЬ> → переменная среды MEZO_ROLE →
координатор контура из данных (печатается строкой «пишет: …») → отказ словами. Чтение
(list) и холостой прогон руки не ищут и не требуют.

ТЕЛО В СЛУЖБЕ (Э4, карточка 806). Разбор аргументов и расчёт путей остались здесь; всё остальное — запись
реестров, печать, выбор руки, журнал правок — делает тело `set-registry` в службе (vnext/service/GordiWall).
Скрипт шлёт ему запрос и отдаёт ответ как есть; службу находит mezo_wall.py (файл wall-origin.txt рядом со
скриптом · сборка в дереве пакета · каталог контура). Служба не найдена — одна строка в stderr и код 69.
"""

import argparse
import os
import sys

from mezo_paths import resolve_db   # R15a: путь к БД — от расположения скрипта, не от CWD


def main():
    ap = argparse.ArgumentParser()
    # R15a довезён 27.07: set-registry стоит в шапке КАНОНА (инварианты), где --db уже убран.
    ap.add_argument("--db", default=None, help="Путь к mezosync.db (по умолчанию — рядом со скриптом)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    for name in ("track", "invariant", "test", "template", "list"):
        p = sub.add_parser(name)
        # ⛔ Умолчания у руки НЕТ: см. pick_actor(). Рука нужна только записи (--apply).
        p.add_argument("--actor", default=None,
                       help="кто пишет (для --apply): иначе MEZO_ROLE, иначе координатор "
                            "контура из данных")
        p.add_argument("--apply", action="store_true", help="без него — dry-run")
        if name == "track":
            p.add_argument("--id", required=True)
            p.add_argument("--title", required=True)
            p.add_argument("--status", default="active", choices=["active", "paused", "done"])
            p.add_argument("--plan"); p.add_argument("--plan-file", dest="plan_file")
            p.add_argument("--owner-decision", dest="owner_decision")
        elif name == "invariant":
            p.add_argument("--code", required=True)
            p.add_argument("--desc", required=True)
            p.add_argument("--by", default=None,
                           help="кто установил инвариант; по умолчанию — тот, кто пишет")
        elif name == "test":
            p.add_argument("--backlog-id", dest="backlog_id", type=int, required=True)
            p.add_argument("--title", required=True)
            p.add_argument("--method", required=True, help="ЧЕМ проверяется: команда/запрос/смоук")
            p.add_argument("--spec"); p.add_argument("--spec-file", dest="spec_file")
            p.add_argument("--command"); p.add_argument("--expected")
        elif name == "template":
            p.add_argument("--role-type", dest="role_type", required=True)
            p.add_argument("--name", required=True)
            p.add_argument("--prompt"); p.add_argument("--prompt-file", dest="prompt_file")
            p.add_argument("--capabilities", default="[]"); p.add_argument("--tools", default="[]")
        elif name == "list":
            p.add_argument("what", nargs="?", choices=["track", "invariant", "test", "template", "all"])

    a = ap.parse_args()
    a.db = str(resolve_db(a.db, __file__))   # R15a: от расположения скрипта, не от CWD

    # Пути файлов — абсолютными: тело не знает, из какого каталога позван скрипт. Пустая строка остаётся
    # пустой (у прежнего скрипта она значила «файл не назван»).
    def _file(name):
        value = getattr(a, name, None)
        return os.path.abspath(value) if value else value

    # В запросе — все аргументы всех подкоманд: чего у подкоманды нет, уходит как null.
    request = {
        "cmd": a.cmd, "db": a.db, "actor": a.actor, "apply": a.apply,
        "env_role": os.environ.get("MEZO_ROLE"),
        "id": getattr(a, "id", None), "title": getattr(a, "title", None), "status": getattr(a, "status", None),
        "plan": getattr(a, "plan", None), "plan_file": _file("plan_file"),
        "owner_decision": getattr(a, "owner_decision", None),
        "code": getattr(a, "code", None), "desc": getattr(a, "desc", None), "by": getattr(a, "by", None),
        "backlog_id": getattr(a, "backlog_id", None), "method": getattr(a, "method", None),
        "spec": getattr(a, "spec", None), "spec_file": _file("spec_file"),
        "command": getattr(a, "command", None), "expected": getattr(a, "expected", None),
        "role_type": getattr(a, "role_type", None), "name": getattr(a, "name", None),
        "prompt": getattr(a, "prompt", None), "prompt_file": _file("prompt_file"),
        "capabilities": getattr(a, "capabilities", None), "tools": getattr(a, "tools", None),
        "what": getattr(a, "what", None),
    }
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        return 69
    return mezo_wall.run_body(__file__, "set-registry", request)


if __name__ == "__main__":
    sys.exit(main())
