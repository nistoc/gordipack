"""
broadcast.py — общий канал: любая роль объявляет что-то ВСЕМ.

Broadcast — это обычное сообщение в общей ленте `messages`, помеченное тегом `ALL`.
Все роли видят его одним запросом (read-broadcasts.py), не сканируя 8 хвостов.

Использование:
    # простое объявление всем (FYI)
    python <КОНТУР>/.mezosync/scripts/broadcast.py --role ING --body "aia.llmgateway UP на http://localhost:5297"

    # призыв к действию (CTA): priority=high + требует ACK от ролей
    python <КОНТУР>/.mezosync/scripts/broadcast.py --role COORD --body "всем сохранить phoenix" --cta

    # с дополнительными тегами
    python <КОНТУР>/.mezosync/scripts/broadcast.py --role STUD --body "..." --tags "release,ui"

ТЕЛО В СЛУЖБЕ. Разбор аргументов со справкой, имя роли верхним регистром и путь базы (от расположения скрипта) остались
здесь; всё остальное — список тегов, строка ленты, печать — делает тело «feed-write», подкоманда broadcast, в службе
(vnext/service/GordiWall/FeedWriteBody.cs). Скрипт шлёт ему запрос и отдаёт ответ как есть; службу находит mezo_wall.py
(файл wall-origin.txt рядом со скриптом · сборка в дереве пакета · каталог контура). Служба не найдена — одна строка
в stderr и код 69. Где прежний скрипт падал трассировкой Python (нет таблицы messages, --db указывает на каталог или
на файл, который не база, база занята дольше пяти секунд), служба отвечает одной строкой «тело feed-write: <причина>»
и кодом 70.
"""

import argparse
import os
import sys
from pathlib import Path

from mezo_paths import resolve_db   # R15a: путь к БД — от расположения скрипта, не от CWD


def main():
    p = argparse.ArgumentParser(description="Объявить broadcast всем ролям")
        # R15a довезён 27.07 (замер PROTO #2867: справка не может обещать то, чего
    # механизм не умеет). Проверка готовности — ПРОГОН из чужого каталога.

    p.add_argument("--db", default=None, help="Путь к mezosync.db (по умолчанию — рядом со скриптом)")
    p.add_argument("--role", required=True, help="Кто объявляет (writer_role)")
    p.add_argument("--body", required=True, help="Текст объявления")
    p.add_argument("--tags", default="", help="Доп. теги через запятую (ALL добавляется всегда)")
    p.add_argument("--cta", action="store_true",
                   help="Call-to-action: priority=high + тег CTA (ждёт ACK ролей)")
    args = p.parse_args()
    # Имя роли — ВЕРХНИМ регистром на входе, как у write-message.py и read-messages.py: «--role coord»
    # писало writer_role = 'coord', и группировки по писателю расходились (находка тестов PR #44).
    args.role = args.role.strip().upper()
    args.db = str(resolve_db(args.db, __file__))   # R15a: от расположения скрипта

    # ── Тело исполняет служба (vnext/service/GordiWall): тело «feed-write», подкоманда broadcast. Здесь остались разбор
    # аргументов, имя роли и путь базы — они зависят от этого процесса. Путь — тем же видом, каким прежний скрипт
    # печатал отказ «БД не найдена» и открывал базу: str(Path(args.db)).
    request = {"cmd": "broadcast", "db": str(Path(args.db)), "role": args.role, "body": args.body,
               "tags": args.tags, "cta": args.cta,
               "chat": os.environ.get("CLAUDE_CODE_SESSION_ID")}   # чей это чат — служба сверит с ролью
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        return 69
    return mezo_wall.run_body(__file__, "feed-write", request)


if __name__ == "__main__":
    sys.exit(main())
