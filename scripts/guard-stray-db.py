#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""guard-stray-db — у корня временной папки системы нет копии базы: ни непустого mezosync.db прямо в ней,
ни в её подкаталоге .mezosync.

    python <контур>/.mezosync/scripts/guard-stray-db.py                   # корень — временная папка системы
    python <контур>/.mezosync/scripts/guard-stray-db.py --root <каталог>  # другой корень (так её судит приёмка)
    python <контур>/.mezosync/scripts/guard-stray-db.py --db <путь>       # так зовёт общий прогон: ключ принят, не читается

ЗАЧЕМ (карточка #799). 17.11.2026 копия базы стенда, положенная командой cp в корень временной папки системы,
семь часов была «корнем мезосинка» для копий инструментов в стендах всех ролей: корень временной папки — общий
предок стендов, и инструмент из стенда без своей базы, поднимаясь по каталогам вверх, находил этот файл. По
содержимому он от своей базы не отличался ничем. Поиск корня (mezo_paths.mezo_root, mezo_wall.locate) теперь
такой файл пропускает и называет в своём отказе. Эта проверка называет его раньше — в общем прогоне, а не при
первом отказе чужого инструмента.

ЧТО ПРОВЕРЯЕТСЯ — два места, и только они: <корень>/mezosync.db и <корень>/.mezosync/mezosync.db. Глубже проверка
не смотрит: стенды держат свои базы в своих каталогах, это законно. Файл нулевой длины — не база (такой оставляет
подключение к несуществующему пути) и в счёт не идёт. Корень — tempfile.gettempdir() (переменные TMP и TEMP);
--root его заменяет. --db принимается и не читается: так общий прогон зовёт проверки, а предмет этой —
временная папка, а не база.

ЧТО ДЕЛАТЬ С НАХОДКОЙ. Проверка файл не трогает. Убирает его владелец контура — в Корзину, а не насовсем: сначала
стоит посмотреть, чья это копия (размер и час изменения названы в выводе).

КОДЫ: 0 — чисто · 1 — найден посторонний файл базы · 2 — каталог или файл не читается (не измерено: «не смог
посмотреть» не называется «чисто»). Договор вывода — как у guard-wall.py: итог в ПЕРВОЙ и в ПОСЛЕДНЕЙ строке
(общий прогон guard-all.py при коде 0 берёт последнюю строку, при провале — первую строку со знаком ⛔).
"""
from __future__ import annotations

import argparse
import os
import stat
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

DB_NAME = "mezosync.db"
PLACES = ((), (".mezosync",))           # где искать от корня: прямо в нём и в его подкаталоге .mezosync


def _posix(path) -> str:
    """Путь с прямыми косыми и полными именами каталогов (короткое имя Windows вида ABCDEF~1 раскрывается)."""
    try:
        return Path(path).resolve().as_posix()
    except (OSError, RuntimeError):
        return Path(os.path.abspath(path)).as_posix()


def _utc(ts) -> str:
    """Час изменения файла в UTC; беда перевода — словами, а не падением."""
    try:
        return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except (OverflowError, OSError, ValueError):
        return "час изменения не читается"


def _why(e: OSError) -> str:
    return f"{e.__class__.__name__}: {e.strerror or e}"


def find_stray(root) -> tuple[list, list, list]:
    """(найденные, пустые, не прочитанные) у корня root.

    найденные — [(путь, размер в байтах, час изменения UTC)]; пустые — [путь] (0 байт, не база);
    не прочитанные — [(путь, причина)]. Корня нет, он не каталог или не открывается — он сам в «не прочитанных»,
    и тогда искать дальше нечего."""
    root = Path(root)
    found, empty, unread = [], [], []
    try:
        st = os.stat(root)
    except FileNotFoundError:
        return found, empty, [(root, "каталога нет")]
    except OSError as e:
        return found, empty, [(root, _why(e))]
    if not stat.S_ISDIR(st.st_mode):
        return found, empty, [(root, "это не каталог")]
    try:
        with os.scandir(root) as entries:
            next(entries, None)         # каталог открывается на чтение — иначе «не нашла» было бы ложью
    except OSError as e:
        return found, empty, [(root, _why(e))]
    for parts in PLACES:
        f = root.joinpath(*parts, DB_NAME)
        try:
            fst = os.stat(f)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as e:
            unread.append((f, _why(e)))
            continue
        if not stat.S_ISREG(fst.st_mode):
            continue
        if fst.st_size == 0:
            empty.append(f)
            continue
        found.append((f, fst.st_size, _utc(fst.st_mtime)))
    return found, empty, unread


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="у корня временной папки системы нет копии базы (непустого mezosync.db)")
    ap.add_argument("--root", default=None, help="другой корень вместо временной папки системы (так судит приёмка)")
    ap.add_argument("--db", default=None, help="принимается и не читается: так общий прогон зовёт все проверки")
    a = ap.parse_args(argv)
    root = Path(a.root) if a.root else Path(tempfile.gettempdir())
    shown = _posix(root)
    found, empty, unread = find_stray(root)
    if found:
        head = (f"⛔ посторонний файл базы у корня {shown}: {len(found)} — "
                + " · ".join(_posix(f) for f, _size, _when in found))
        print(head)                                     # итог в первой строке
        for f, size, when in found:
            print(f"⚠️ посторонний файл базы {_posix(f)} · {size} байт · изменён {when}")
        print("   Это копия базы, оставленная выше стендов: инструмент из стенда без своей базы, поднимаясь по каталогам "
              "вверх, принял бы её за базу контура (так было 17.11.2026, карточка #799).")
        print("   Проверка файл не трогает. Убирает его владелец контура — в Корзину, не насовсем.")
        for f, why in unread:
            print(f"⚠️ не прочитано: {_posix(f)} — {why}")
        print(head)                                     # и в последней
        return 1
    if unread:
        print("⛔ не измерено: " + " · ".join(f"{_posix(f)} — {why}" for f, why in unread)
              + f" — посторонний файл базы у корня {shown} не искался до конца")
        return 2
    note = ("" if not empty else
            " (пустой файл " + " · ".join(_posix(f) for f in empty) + " — 0 байт, это не база, не в счёт)")
    print(f"✅ чисто: непустого {DB_NAME} нет ни в {shown}, ни в {shown}/.mezosync{note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
