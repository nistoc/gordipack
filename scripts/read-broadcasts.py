"""
read-broadcasts.py — общий канал: читать/подтверждать broadcast-объявления.

Broadcast = сообщение с тегом `ALL` в общей ленте `messages`.
Каждая роль каждый тик проверяет свой инбокс broadcast'ов одним запросом.

Использование (АБСОЛЮТНЫЙ путь; `--db` не нужен — R15a, норма 26.07):
    # мой инбокс: broadcast'ы, которые я ещё не видел (не мои, без моего ACK)
    python <КОНТУР>/.mezosync/scripts/read-broadcasts.py --role CORE

    # подтвердить, что видел (для CTA — обязательно)
    python <КОНТУР>/.mezosync/scripts/read-broadcasts.py --role CORE --ack 49 52

    # статус CTA: кто подтвердил, кто ещё нет (для автора/COORD)
    python <КОНТУР>/.mezosync/scripts/read-broadcasts.py --status

ТЕЛО В СЛУЖБЕ. Разбор аргументов со справкой, имя роли верхним регистром и путь базы (от расположения скрипта, вместе
с проверкой объявления о правке) остались здесь; всё остальное делает служба (vnext/service/GordiWall):
    входящие и --all ..... тело «feed-read», подкоманда broadcasts (FeedReadBody.cs);
    --status ............. тело «feed-read», подкоманда broadcast-status (FeedReadBody.cs);
    --ack ................ тело «feed-write», подкоманда broadcast-ack (FeedWriteBody.Ack.cs) — это запись.
Ленту тела читают через вид messages_all (живая таблица, история и архив), таблицу подтверждений broadcast_acks
заводят при первом обращении во всех трёх режимах. Службу находит mezo_wall.py (файл wall-origin.txt рядом со
скриптом · сборка в дереве пакета · каталог контура). Служба не найдена — одна строка в stderr и код 69. Где прежний
скрипт падал трассировкой Python (база занята дольше пяти секунд, --db указывает на каталог или на файл, который не
база, нет вида messages_all или таблицы read_cursors, поле записки не того вида), служба отвечает одной строкой
«тело <имя>: <причина>» и кодом 70. У подтверждения исходов три: записано (код 0) · не записано (служба отказала
или откатила всё: её строка и её код) · исход неизвестен (код 6: служба запускалась, а ответ не разобран).
"""

import argparse
import sys
from pathlib import Path

from mezo_paths import resolve_db   # R15a: путь к БД — от расположения скрипта, не от CWD

NO_SERVICE_CODE = 69
# Исход подтверждения неизвестен: служба запускалась, а ответ не разобран — строки подтверждений могли лечь.
# Код свой, как у записи записки (write-message.py), чтобы его не прочли ни как «записано», ни как «не записано».
UNKNOWN_OUTCOME_CODE = 6


def main():
    p = argparse.ArgumentParser(description="Читать/подтверждать broadcast-объявления")
    # R15a довезён 27.07: скрипт стоит в шапке пробуждения, а канон уже учит форме БЕЗ --db ⇒
    # без этого канон учил бы команде, которая ПАДАЕТ (мой долг, найден запуском — @STUD #2864).
    p.add_argument("--db", default=None, help="Путь к mezosync.db (по умолчанию — рядом со скриптом)")
    p.add_argument("--role", help="Роль-читатель (для инбокса и ACK)")
    p.add_argument("--ack", nargs="+", type=int, metavar="ID", help="Подтвердить broadcast'ы")
    p.add_argument("--status", action="store_true", help="Статус CTA: кто ACK'нул, кто нет")
    p.add_argument("--all", action="store_true", help="Показать все broadcast'ы, не только непрочитанные")
    args = p.parse_args()
    # Имя роли — ВЕРХНИМ регистром на входе: --ack пишет role.upper(), а инбокс сверял ACK по роли
    # как набрано — подтвердив как «--role core», роль снова видела объявление (находка тестов PR #44).
    if args.role:
        args.role = args.role.strip().upper()
    args.db = str(resolve_db(args.db, __file__))   # R15a: от расположения скрипта, не от CWD

    # ── Тело исполняет служба. Путь базы — тем же видом, каким прежний скрипт печатал отказ «БД не найдена» и открывал
    # базу: str(Path(args.db)). Путь клиента — тем видом, каким прежний скрипт печатал команду подтверждения.
    request = {"db": str(Path(args.db)), "role": args.role}
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        return NO_SERVICE_CODE
    if args.status:
        request["cmd"] = "broadcast-status"
    elif args.ack:
        request.update(cmd="broadcast-ack", ids=args.ack)
        return _ack_by_service(mezo_wall, request, args.ack)
    else:
        request.update(cmd="broadcasts", all=args.all, client=Path(__file__).resolve().as_posix())
    return mezo_wall.run_body(__file__, "feed-read", request)


def _acked_as_said(out: str, role, ids) -> bool:
    """Ответ службы на подтверждение сходится с запросом: по строке на каждый номер тем же порядком — строка пропуска
    или строка подтверждения от этой роли, и ничего сверх."""
    lines = out.split("\n")
    if len(lines) != len(ids) + 1 or lines[-1] != "":
        return False
    for line, mid in zip(lines, ids):
        if line not in (f"  ⚠️ #{mid} не broadcast — пропуск", f"  ✅ #{mid} ACK от {role.upper()}"):
            return False
    return True


def _ack_by_service(mezo_wall, request: dict, ids) -> int:
    """Подтверждение делает тело feed-write. Записано или не записано — ответ службы как есть и её код; ответ не
    разобран — исход неизвестен, слова и код 6."""
    code, out, err = mezo_wall.call_body(__file__, "feed-write", request)
    err_lines = err.splitlines()
    recorded = code == 0 and request["role"] and _acked_as_said(out, request["role"], ids)
    # Не записано: базы нет или роли нет (1), запрос не принят (64), службы нет (69), служба упала и откатила
    # всё (70 и её строка «тело feed-write: …» первой) — от этого вызова в базе нет ни одной строки подтверждения
    refused = (code in (1, 64, NO_SERVICE_CODE)
               or (code == 70 and err_lines and err_lines[0].startswith("тело feed-write:")))
    if recorded or refused:
        sys.stdout.write(out)
        sys.stderr.write(err)
        sys.stderr.flush()
        return code

    # Исход неизвестен: служба запускалась, а ответ не разобран — подтверждения могли лечь
    sys.stdout.flush()
    print(f"⛔ исход неизвестен — посмотри подтверждения: read-broadcasts.py --role {request['role']} --all "
          f"(подтверждённые помечены «уже ACK»); повтор --ack безвреден: второй строки он не пишет", file=sys.stderr)
    said = " · ".join(part for part in (out.strip()[:300], " ".join(err_lines)[:300]) if part)
    print(f"   служба: код {code}; ответ: {said or 'пусто'}", file=sys.stderr)
    return UNKNOWN_OUTCOME_CODE


if __name__ == "__main__":
    sys.exit(main())
