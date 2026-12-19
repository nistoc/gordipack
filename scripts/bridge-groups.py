r"""
bridge-groups.py — Устанавливает связь (cross_link) между двумя группами.

Использование:
    python <КОНТУР>/.mezosync/scripts/bridge-groups.py \
        --source-db "<КОНТУР>\.mezosync\mezosync.db" \
        --target-db "<контейнер соседа>\.mezosync\mezosync.db" \
        --description "Atlas ↔ RCC DWH bridge"

Сосед, чью базу открывать нельзя (правило no-scan-external-contours), — имя группы рукой:
    python <КОНТУР>/.mezosync/scripts/bridge-groups.py \
        --source-db "<КОНТУР>/.mezosync/mezosync.db" \
        --target-db "<контейнер соседа>/.mezosync/mezosync.db" --target-group <имя> \
        --description "<откуда известно имя и путь: письмо соседа, час UTC>"
    Базу соседа инструмент тогда не открывает; нужен только существующий каталог его контейнера —
    по нему обход писем ищет папки моста (sync_backoff.py). --bidirectional с ним не сочетается:
    это запись в чужую базу.

ТЕЛО В СЛУЖБЕ. Разбор аргументов со справкой и полные пути (Path.resolve() считается от текущего каталога этого
процесса) остались здесь; всё остальное — проверки путей, отказы, имена групп из таблицы meta, строки cross_links,
печать — делает тело «bridge-groups» в службе (vnext/service/GordiWall/BridgeGroupsBody.cs). Отказы — как прежде:
в stdout и кодом 2. Скрипт шлёт телу запрос и отдаёт ответ как есть; службу находит mezo_wall.py (файл wall-origin.txt
рядом со скриптом · сборка в дереве пакета · каталог контура). Служба не найдена — одна строка в stderr и код 69.
Где прежний скрипт падал трассировкой Python (нет таблицы meta или cross_links, путь — каталог или файл, который
не база), служба отвечает одной строкой «тело bridge-groups: <причина>» и кодом 70; напечатанное и записанное до сбоя
остаётся, как прежде.
"""

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Связать две группы Горди")
    parser.add_argument("--source-db", required=True, help="Путь к БД источника")
    parser.add_argument("--target-db", required=True, help="Путь к БД цели")
    parser.add_argument("--description", default="", help="Описание связи")
    parser.add_argument("--bidirectional", action="store_true",
                        help="Создать связь в обе стороны")
    parser.add_argument("--target-group", default="",
                        help="имя группы соседа рукой — его базу тогда не открываем (карточка #684)")
    args = parser.parse_args()

    source_path = Path(args.source_db).resolve()
    target_path = Path(args.target_db).resolve()

    # ── Тело исполняет служба (vnext/service/GordiWall): тело «bridge-groups». Пути уходят полными, а каталог контейнера
    # соседа (родитель родителя пути цели) считает этот же Python: так строки путей в отказах, в печати и в cross_links
    # остаются теми, что печатал и писал прежний скрипт.
    request = {"source_db": str(source_path), "target_db": str(target_path),
               "target_container": str(target_path.parent.parent), "description": args.description,
               "bidirectional": args.bidirectional, "target_group": args.target_group}
    try:
        import mezo_wall
    except ImportError as e:
        sys.stderr.write(f"служба не найдена или не запустилась: модуль mezo_wall не подключился ({e}); "
                         f"его кладёт обновление контура: update-tools.py --apply\n")
        return 69
    return mezo_wall.run_body(__file__, "bridge-groups", request)


if __name__ == "__main__":
    # Отказ «❌» выходит кодом 2 (прежде выходил кодом 0 — вызывающий скрипт принимал его за связь); код даёт тело службы
    sys.exit(main())
