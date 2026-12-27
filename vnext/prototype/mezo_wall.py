# -*- coding: utf-8 -*-
r"""mezo_wall.py — служба-стена контура: установка сборки, поиск исполняемого файла, вызов тела.

ЗАЧЕМ. Тела инструментов (свод правил, слова владельца) живут в службе на C# (`vnext/service/GordiWall`);
Python-скрипты стали тонкими клиентами: разобрали аргументы, посчитали ключи запроса и позвали тело.
Этот модуль — общее место трёх дел: собрать службу и разложить сборку (`install`), найти исполняемый файл
(`locate`), вызвать тело и отдать его ответ как есть (`run_body`) или вернуть ответ клиенту для разбора
(`call_body`).

БИБЛИОТЕЧНЫЕ ФУНКЦИИ НЕ ЗОВУТ sys.exit. На отказ они поднимают WallError с текстом для человека; код выхода
ставит только слой команд внизу файла (и run_body, который отвечает клиенту кодом 69).

РАСКЛАДКА СБОРКИ (каталог сборок — `wall_dir`):
    <wall_dir>/<16 знаков отпечатка>/     файлы сборки и wall-build.json
    <wall_dir>/current.txt                имя действующего каталога (пишется временным файлом + os.replace)
ОТПЕЧАТОК — sha256 исходников службы (`GordiWall/*.cs`, `GordiWall/*.csproj`, `GordiWall/*.manifest`): имя файла,
байт 0, тело с «\r\n», заменёнными на «\n», байт 0, файлы по порядку имён. Концы строк не в счёт: git на Windows
правит их сам. Манифест процесса (app.manifest) входит в отпечаток: он меняет поведение сборки (длинные пути
Windows), и правка его одного обязана давать другую сборку.

УСТАНОВКА (install), по порядку — берётся первое, что подошло:
    а) каталог этого отпечатка в wall_dir уже есть и цел — самопроверка и current.txt, без сборки;
    б) переменная MEZO_WALL_READY_BUILD называет каталог готовых сборок вне дерева пакета (раскладка та же, что
       у wall-build: <каталог>/<16 знаков отпечатка>/ с wall-build.json внутри). Сверка та же, что у пути в:
       каталог есть, отпечаток тот же, каждый файл на месте и цел, commit тот, что назван установке (или не
       назван никакой). Подошла — берётся КОПИЕЙ, а каталог переменной установка только читает и ничего в него
       не пишет. Журнал установки называет переменную и каталог: и когда взяла готовую, и когда она не подошла
       (с причиной). Переменной нет или она пуста — шага нет и строки о нём нет;
    в) готовая сборка в дереве источника (service_dir/wall-build/<отпечаток>/) — та же сверка, тоже копией;
    г) сборка из копии исходников: сначала замер памяти (ПАМЯТЬ ПЕРЕД СБОРКОЙ ниже), потом dotnet. Git рядом с копией нет,
       поэтому названный commit и адрес исходника (origin, см. _source_url) кладутся рядом с ней двумя файлами.
    Сборку из б, в и г самопроверка проверяет там, где она будет жить, и только потом каталог получает своё имя
    и current.txt.

ПОИСК ИСПОЛНЯЕМОГО ФАЙЛА (locate), по порядку:
    0) wall-origin.txt в каталоге скрипта — ДВЕ строки: (1) полный путь к исполняемому файлу, (2) каталог, для которого
       файл написан. Годен, если строка 2 после resolve() равна каталогу скрипта и файл из строки 1 есть. Файл есть, но
       негоден — отказ, дальше не ищем (его пишет write_origin при установке в контур или стенд);
    1) ближайший признак ВВЕРХ от каталога скрипта (первый предок, у которого он есть):
       · дерево пакета: A/vnext/service/GordiWall/GordiWall.csproj → только A/vnext/service/wall-build/<отпечаток
         ТЕКУЩИХ исходников>/ (считается при каждом вызове); нет такого каталога — отказ с командой сборки;
         контур и файл путей здесь не спрашиваются;
       · контур: A/mezosync.db → A/wall/current.txt, либо A/.mezosync/mezosync.db → A/.mezosync/wall/current.txt;
         нет каталога wall или current.txt — отказ;
    2) признака нет: mezo_paths.container_root(скрипт) → .mezosync/wall/current.txt; контейнер не нашёлся или службы
       в нём нет — дальше;
    3) отказ одной строкой: где искали и какой командой собрать.
Переменной среды для указания службы клиенту нет нарочно: она перекрывала бы всё остальное и пряталась бы от
проверки. MEZO_WALL_READY_BUILD (УСТАНОВКА, путь б) службу клиенту НЕ указывает: она только предлагает установке
готовую сборку, и та проходит ту же сверку, что готовая сборка из дерева источника.

КОМАНДЫ:
    python mezo_wall.py build  [--source <каталог vnext/service>] [--dest <каталог сборок>] [--commit <sha>]
    python mezo_wall.py locate [--for <скрипт>]
    python mezo_wall.py check  [--wall-dir <каталог сборок>]
Коды: 0 — успех, 1 — отказ одной строкой.

ОТКАЗ ЗАПИСИ МИМО СЛУЖБЫ (раздел внизу файла): триггеры на таблицах из GUARD_LEGAL_PATH, функция gordi_wall_writes_only,
перечень писателей SANCTIONED_WRITERS, guard_state / enable_guard / disable_guard / register_writer. Включает отказ шаг схемы
scripts/migrations/20261203-wall-write-guard.py, состояние судит guard-wall.py. Защита от случайной записи, не от умысла.

ПАМЯТЬ ПЕРЕД СБОРКОЙ (check_build_memory — первой строкой сборки из исходников, раньше любого вызова dotnet):
    меряются свободная физическая память и запас выделения памяти (Windows — GlobalMemoryStatusEx: ullAvailPhys и
    ullAvailPageFile; Linux — MemAvailable из /proc/meminfo, запас выделения на Linux не судится; другая система —
    не измерено). Пороги — потребность самой сборки, а не запас какой-либо машины: 1 ГБ и 2 ГБ; контур меняет их
    переменными MEZO_WALL_MIN_FREE_RAM_GB и MEZO_WALL_MIN_COMMIT_ROOM_GB. Значение 0 выключает ту проверку, чья это
    переменная, и строка сборки говорит об этом; не число — отказ с именем переменной. Памяти меньше порога или
    замер не удался — WallError с числами, порогами и тем, откуда порог взят; dotnet не запускается вовсе.
    Подмена замера для приёмки: MEZO_WALL_TEST_SYSTEM (windows · linux · other), MEZO_WALL_TEST_FREE_RAM_GB и
    MEZO_WALL_TEST_COMMIT_ROOM_GB (число ГБ; не число — «не измерено»); строка и отказ называют подмену.

КОПИЯ. Файл лежит в двух местах пакета побайтно одинаковым: scripts/mezo_wall.py и vnext/prototype/mezo_wall.py
(как mezo_paths.py); равенство держит vnext/tools/guard-pack-pairs.py.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

EXE_NAME = "gordi-wall.exe" if os.name == "nt" else "gordi-wall"
STAMP_NAME = "wall-build.json"          # описание сборки внутри её каталога
CURRENT_NAME = "current.txt"            # имя действующего каталога сборки
ORIGIN_NAME = "wall-origin.txt"         # рядом со скриптом: две строки — исполняемый файл и каталог скрипта
SOURCE_URL_NAME = "build-source-url.txt"  # рядом с build-stamp.txt: адрес исходника, читают его сборка и _source_url
SDK_MAJOR = 10
DIGEST_SHORT = 16                       # сколько знаков отпечатка идёт в имя каталога
BUILD_LIMIT_S = 900                     # предел времени сборки
SELF_CHECK_LIMIT_S = 300                # предел времени самопроверки службы
NO_SERVICE_CODE = 69                    # код клиента: служба не найдена или не запустилась
# Имя каталога для самопроверки — с кириллицей и пробелом: так служба заодно проверяет разбор путей
SELF_CHECK_PREFIX = "проверка службы "

_COMMIT_FORM = re.compile(r"^[0-9a-f]{40}$")


class WallError(Exception):
    """Отказ библиотечной функции: текст адресован человеку, код выхода ставит слой команд."""


# ───────────────────────────── отпечаток исходников ─────────────────────────────

def _sources(service_dir) -> list[Path]:
    """Исходники службы: GordiWall/*.cs, *.csproj и *.manifest, по порядку имён. Этот же перечень копируется
    в каталог сборки: файл, которого здесь нет, в сборку не попадёт."""
    folder = Path(service_dir) / "GordiWall"
    if not folder.is_dir():
        raise WallError(f"нет каталога исходников службы: {folder.as_posix()}")
    files = [p for pattern in ("*.cs", "*.csproj", "*.manifest") for p in folder.glob(pattern) if p.is_file()]
    if not files:
        raise WallError(f"в {folder.as_posix()} нет ни одного файла *.cs или *.csproj")
    return sorted(files, key=lambda p: p.name)


def source_digest(service_dir) -> str:
    """sha256 (hex) исходников службы; концы строк «\\r\\n» и «\\n» не различаются."""
    h = hashlib.sha256()
    for path in _sources(service_dir):
        h.update(path.name.encode("utf-8"))
        h.update(b"\0")
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
        h.update(b"\0")
    return h.hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ───────────────────────────── dotnet ─────────────────────────────

def find_dotnet_sdk() -> tuple[str, str]:
    """(путь к dotnet, версия SDK) — нужен SDK с главной версией 10, иначе WallError."""
    dotnet = shutil.which("dotnet")
    if not dotnet:
        raise WallError(f"нет dotnet SDK {SDK_MAJOR}: команда dotnet не найдена в PATH; "
                        f"поставьте .NET SDK {SDK_MAJOR} или возьмите готовую сборку службы")
    try:
        done = subprocess.run([dotnet, "--list-sdks"], capture_output=True, timeout=60,
                              env=_dotnet_env(), stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise WallError(f"нет dotnet SDK {SDK_MAJOR}: «dotnet --list-sdks» не выполнился ({e})") from e
    text = done.stdout.decode("utf-8", "replace")
    found = []
    for line in text.splitlines():
        m = re.match(r"^\s*(\d+)\.(\d+)\.(\d+)(\S*)", line)
        if m and int(m.group(1)) == SDK_MAJOR:
            found.append(((int(m.group(2)), int(m.group(3)), m.group(4) == ""), m.group(0).strip()))
    if done.returncode != 0 or not found:
        seen = ", ".join(sorted({ln.split()[0] for ln in text.splitlines() if ln.strip()})) or "ни одного"
        raise WallError(f"нет dotnet SDK {SDK_MAJOR}: среди установленных ({seen}) главной версии {SDK_MAJOR} нет")
    return dotnet, max(found)[1]


def _dotnet_env(ceiling=None) -> dict:
    """Среда сборки: сеть закрыта (прокси в никуда), телеметрия и заставка выключены, переменных MEZO_* нет;
    ceiling — потолок для git: КАТАЛОГ НАД временной копией (потолок, равный самой копии, git не держит — замер);
    так git не поднимается в чужой репозиторий над копией и не подмешивает его commit. GIT_DIR и GIT_WORK_TREE сильнее
    потолка (их ставит git своим обработчикам) — их в среде сборки тоже нет."""
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith("MEZO_") and k.upper() not in ("GIT_DIR", "GIT_WORK_TREE")}
    env.update({"HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9", "NO_PROXY": "",
                "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1"})
    if ceiling is not None:
        env["GIT_CEILING_DIRECTORIES"] = str(ceiling)
    return env


def _clean_env() -> dict:
    return {k: v for k, v in os.environ.items() if not k.upper().startswith("MEZO_")}


# ───────────────────────────── целость и самопроверка ─────────────────────────────

def _read_stamp(folder: Path) -> dict:
    path = folder / STAMP_NAME
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise WallError(f"нет читаемого {STAMP_NAME} в {folder.as_posix()} ({e.__class__.__name__})") from e
    if not isinstance(data, dict) or not isinstance(data.get("files"), dict) or not data["files"] \
            or not isinstance(data.get("digest"), str):
        raise WallError(f"{STAMP_NAME} в {folder.as_posix()} негоден: нет полей digest и files")
    return data


def verify_folder(folder, digest: str | None = None) -> dict:
    """Цела ли сборка в каталоге: описание читается, отпечаток совпал (если назван), каждый файл на месте
    и его sha256 совпал, исполняемый файл есть. Нарушение — WallError с названием файла. Возвращает описание."""
    folder = Path(folder)
    data = _read_stamp(folder)
    if digest is not None and data["digest"] != digest:
        raise WallError(f"сборка в {folder.as_posix()} собрана из других исходников (отпечаток {data['digest'][:DIGEST_SHORT]})")
    if EXE_NAME not in data["files"]:
        raise WallError(f"в {STAMP_NAME} сборки {folder.as_posix()} не назван исполняемый файл {EXE_NAME}")
    for name, want in sorted(data["files"].items()):
        path = folder / name
        if not path.is_file():
            raise WallError(f"в сборке {folder.as_posix()} нет файла {name}")
        if _sha256_file(path) != want:
            raise WallError(f"в сборке {folder.as_posix()} файл {name} изменён: sha256 не совпал с записанным")
    return data


DROP_TRIES = 3                          # попыток убрать временный каталог
DROP_PAUSE_S = 0.3                      # пауза между попытками: файл, отпущенный чужим процессом через миг, не держит


def _drop_tree(path) -> None:
    """Убрать временный каталог. Не вышло — назвать остаток строкой в stderr, а не промолчать: каталог сборки
    службы — десятки мегабайт на запуск, и молчащий остаток копился бы незамеченным. Саму работу отказ уборки
    не роняет: к этому мигу она либо сделана, либо уже отказана своим исключением."""
    for attempt in range(1, DROP_TRIES + 1):
        try:
            shutil.rmtree(path)
            return
        except FileNotFoundError:
            return
        except OSError as e:
            if attempt == DROP_TRIES:
                print(f"⚠️ временный каталог не убран: {Path(path).as_posix()} — {e.__class__.__name__}: {e}",
                      file=sys.stderr)
            else:
                time.sleep(DROP_PAUSE_S)


def self_check(exe) -> None:
    """Самопроверка службы: тело self-check в каталоге с кириллицей и пробелом в имени; код 0 — сошлось."""
    work = tempfile.mkdtemp(prefix=SELF_CHECK_PREFIX)
    try:
        request = Path(work) / "запрос.json"
        request.write_text(json.dumps({"dir": work}, ensure_ascii=False), encoding="utf-8", newline="\n")
        try:
            done = subprocess.run([str(exe), "body", "self-check", "--request", str(request)], capture_output=True,
                                  timeout=SELF_CHECK_LIMIT_S, env=_clean_env(), stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as e:
            raise WallError(f"самопроверка службы не уложилась в {SELF_CHECK_LIMIT_S} с") from e
        except OSError as e:
            raise WallError(f"служба {Path(exe).as_posix()} не запустилась: {e}") from e
        if done.returncode != 0:
            tail = (done.stderr + done.stdout).decode("utf-8", "replace").strip().replace("\r", "")
            tail = " | ".join(tail.splitlines()[-3:])[:400]
            raise WallError(f"самопроверка службы не сошлась (код {done.returncode}): {tail or 'вывода нет'}")
    finally:
        _drop_tree(work)


# ───────────────────────────── установка ─────────────────────────────

def _write_current(wall_dir: Path, name: str) -> None:
    """current.txt — временным файлом и os.replace: читающий видит либо старое имя, либо новое."""
    tmp = wall_dir / f"{CURRENT_NAME}.tmp-{os.getpid()}"
    try:
        tmp.write_text(name + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, wall_dir / CURRENT_NAME)
    finally:
        if tmp.exists():
            tmp.unlink()


def _intact_or_none(folder: Path, digest: str) -> dict | None:
    """Описание сборки, если каталог есть и цел; иначе None (причина здесь не нужна — будет пересборка)."""
    if not folder.is_dir():
        return None
    try:
        return verify_folder(folder, digest)
    except WallError:
        return None


def _copy_tree(src: Path, dst: Path) -> None:
    shutil.copytree(src, dst, dirs_exist_ok=True)


READY_ENV = "MEZO_WALL_READY_BUILD"     # каталог готовых сборок вне дерева: установка берёт оттуда копией


def _ready_root() -> Path | None:
    """Каталог готовых сборок из переменной MEZO_WALL_READY_BUILD; переменной нет или она пуста — None."""
    given = os.environ.get(READY_ENV, "").strip()
    if not given:
        return None
    return Path(given).resolve()


def _ready_verdict(folder: Path, digest: str, commit: str | None) -> tuple[dict | None, str]:
    """Годна ли готовая сборка в folder для установки → (описание сборки, "") или (None, причина словами).
    Сверка одна на оба источника готовой сборки — каталог MEZO_WALL_READY_BUILD и дерево источника: каталог есть,
    описание читается, отпечаток тот же, каждый файл на месте и цел, commit тот, что назван (или не назван
    никакой): описание сборки обязано называть тот commit, который вшит в сам файл службы."""
    if not folder.is_dir():
        if not folder.parent.is_dir():
            return None, f"нет самого каталога {folder.parent.as_posix()}"
        others = sorted(p.name for p in folder.parent.iterdir() if p.is_dir())
        there = ", ".join(others[:3]) + (" …" if len(others) > 3 else "") if others else "ни одного каталога"
        return None, f"нет каталога {folder.name} — сборки этого отпечатка; в нём есть: {there}"
    try:
        stamp = verify_folder(folder, digest)
    except WallError as e:
        return None, str(e)
    if commit is not None and stamp.get("commit") != commit:
        return None, f"собрана с commit {stamp.get('commit') or '(не назван)'}, а установке назван {commit}"
    return stamp, ""


# ───────────────────────────── память перед сборкой ─────────────────────────────

MIN_FREE_RAM_ENV = "MEZO_WALL_MIN_FREE_RAM_GB"          # порог свободной физической памяти, ГБ; 0 — не судить
MIN_COMMIT_ROOM_ENV = "MEZO_WALL_MIN_COMMIT_ROOM_GB"    # порог запаса выделения памяти, ГБ; 0 — не судить
DEFAULT_MIN_FREE_RAM_GB = 1.0       # потребность сборки, а не запас машины: два пика одной сборки (пик около 0,4 ГБ)
DEFAULT_MIN_COMMIT_ROOM_GB = 2.0    # четыре пика: с пустым кэшем пакетов сборка берёт больше
TEST_SYSTEM_ENV = "MEZO_WALL_TEST_SYSTEM"               # приёмка: windows · linux · other вместо системы машины
TEST_FREE_RAM_ENV = "MEZO_WALL_TEST_FREE_RAM_GB"        # приёмка: свободная память, ГБ, вместо замера системы
TEST_COMMIT_ROOM_ENV = "MEZO_WALL_TEST_COMMIT_ROOM_GB"  # приёмка: запас выделения, ГБ, вместо замера системы


def _memory_threshold(name: str, default: float) -> tuple[float, str]:
    """Порог из переменной name, ГБ → (порог, откуда он взят). Переменной нет или она пуста — умолчание пакета.
    Не число, отрицательное, бесконечность — WallError с именем переменной: умолчание взамен опечатки в настройке
    осталось бы незамеченным."""
    given = os.environ.get(name, "").strip()
    if not given:
        return default, "умолчание пакета"
    try:
        value = float(given.replace(",", "."))
    except ValueError:
        value = float("nan")
    if not 0 <= value < float("inf"):
        raise WallError(f"порог памяти {name}={given!r} не годится: нужно число ГБ от 0 (0 выключает эту проверку); "
                        f"сборка службы не начата, dotnet не запускался")
    return value, f"переменная {name}"


def _memory_substitute(name: str) -> tuple | None:
    """Подмена замера приёмкой: переменной нет — None; число ГБ — замер вида «число»; иное — «не измерено»."""
    forced = os.environ.get(name, "").strip()
    if not forced:
        return None
    try:
        value = float(forced.replace(",", "."))
    except ValueError:
        value = float("nan")
    if not 0 <= value < float("inf"):
        return "не измерено", None, f"подмена приёмки {name}={forced!r}"
    return "число", value, f"подмена приёмки {name}"


def _windows_memory_gb() -> tuple[float, float]:
    """(свободная физическая память, запас выделения памяти) в ГБ — GlobalMemoryStatusEx: ullAvailPhys и
    ullAvailPageFile. Сбой — OSError."""
    import ctypes
    from ctypes import wintypes

    class MemoryStatus(ctypes.Structure):     # MEMORYSTATUSEX
        _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MemoryStatus)]
    kernel.GlobalMemoryStatusEx.restype = wintypes.BOOL
    status = MemoryStatus()
    status.dwLength = ctypes.sizeof(MemoryStatus)
    if not kernel.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError(f"GlobalMemoryStatusEx отказал (код {ctypes.get_last_error()})")
    return status.ullAvailPhys / 1024 ** 3, status.ullAvailPageFile / 1024 ** 3


def _linux_free_ram_gb() -> float:
    """Свободная память, ГБ, — строка MemAvailable из /proc/meminfo (в кБ). Строки нет или она не читается —
    OSError."""
    with open("/proc/meminfo", encoding="ascii", errors="replace") as f:
        for line in f:
            name, _, rest = line.partition(":")
            if name.strip() != "MemAvailable":
                continue
            parts = rest.split()
            if not parts or not parts[0].isdigit():
                raise OSError(f"строка MemAvailable в /proc/meminfo не читается: {line.strip()!r}")
            return int(parts[0]) / 1024 ** 2
    raise OSError("в /proc/meminfo нет строки MemAvailable")


def _memory_readings() -> tuple[tuple, tuple]:
    """Два замера — свободная физическая память и запас выделения памяти. Каждый — (вид, число ГБ или None,
    пояснение); вид: «число» · «не измерено» · «не судится». Система — этой машины либо названная приёмкой
    (MEZO_WALL_TEST_SYSTEM); числа приёмка подменяет своими переменными, и пояснение называет подмену."""
    system = os.environ.get(TEST_SYSTEM_ENV, "").strip().lower()
    if not system:
        system = "windows" if os.name == "nt" else "linux" if sys.platform.startswith("linux") else "other"
    fake_free, fake_room = _memory_substitute(TEST_FREE_RAM_ENV), _memory_substitute(TEST_COMMIT_ROOM_ENV)
    if system == "windows":
        free = room = None
        if fake_free is None or fake_room is None:
            try:
                free_gb, room_gb = _windows_memory_gb()
                free, room = ("число", free_gb, ""), ("число", room_gb, "")
            except (OSError, AttributeError, ValueError, ImportError) as e:
                free = room = ("не измерено", None, f"{type(e).__name__}: {e}")
        return fake_free or free, fake_room or room
    if system == "linux":
        free = fake_free
        if free is None:
            try:
                free = ("число", _linux_free_ram_gb(), "")
            except (OSError, ValueError) as e:
                free = ("не измерено", None, f"{type(e).__name__}: {e}")
        return free, ("не судится", None, "на Linux не судится")
    unknown = ("не измерено", None, "для этой системы замера нет")
    return fake_free or unknown, fake_room or unknown


def check_build_memory() -> str:
    """Хватит ли памяти на сборку службы → строка для журнала сборки. Зовётся раньше любого вызова dotnet.
    Памяти меньше порога либо замер не удался — WallError с числами, порогами и тем, откуда порог взят.
    Порог 0 выключает ту проверку, чья это переменная, и строка говорит об этом."""
    free_min, free_from = _memory_threshold(MIN_FREE_RAM_ENV, DEFAULT_MIN_FREE_RAM_GB)
    room_min, room_from = _memory_threshold(MIN_COMMIT_ROOM_ENV, DEFAULT_MIN_COMMIT_ROOM_GB)
    free, room = _memory_readings()
    said, short = [], False
    for have, lack, title, (kind, value, note), limit, source, env in (
            ("свободно", "свободная память не измерена", "свободной памяти", free, free_min, free_from,
             MIN_FREE_RAM_ENV),
            ("запас выделения", "запас выделения не измерен", "запаса выделения", room, room_min, room_from,
             MIN_COMMIT_ROOM_ENV)):
        if limit == 0:
            said.append(f"проверка {title} выключена настройкой ({env}=0)")
        elif kind == "не судится":
            said.append(f"{have} {note}")
        elif kind == "не измерено":
            said.append(f"⛔ {lack} ({note}), порог {limit:g} ГБ ({source})")
            short = True
        else:
            low = value < limit
            said.append(f"{'⛔ ' if low else ''}{have} {value:.2f} ГБ при пороге {limit:g} ГБ ({source})"
                        + (f" — {note}" if note else ""))
            short = short or low
    if short:
        raise WallError("сборка службы не начата, dotnet не запускался — памяти мало или она не измерена: "
                        + " · ".join(said) + f". Пороги задают переменные {MIN_FREE_RAM_ENV} и "
                        f"{MIN_COMMIT_ROOM_ENV}, ГБ; 0 выключает проверку")
    return "память перед сборкой: " + " · ".join(said)


def strip_credentials(url: str) -> str:
    """Адрес без логина и пароля перед хозяином: в файл рядом с исходниками они не пишутся. То же правило стоит в
    GordiWall.csproj (сборка прямо из git этого модуля не зовёт) и в update-tools.py."""
    return re.sub(r"^([a-zA-Z][a-zA-Z0-9+.-]*://)[^/]*@", r"\1", url.strip())


def _source_url(service_dir: Path, commit: str) -> str:
    """Адрес origin исходников службы; пустая строка — неизвестен. Git отвечает, только когда HEAD каталога исходников равен
    commit: каталог без своего git может лежать внутри чужого, и адрес был бы чужим. Иначе — файл SOURCE_URL_NAME рядом с
    исходниками: его кладёт тот, кто выгрузил их без git (update-tools.py)."""
    def git(*args) -> str:
        try:
            done = subprocess.run(["git", *args], cwd=str(service_dir), capture_output=True, stdin=subprocess.DEVNULL)
        except OSError:
            return ""
        return done.stdout.decode("utf-8", "replace").strip() if done.returncode == 0 else ""

    if git("rev-parse", "HEAD") == commit:
        return strip_credentials(git("remote", "get-url", "origin"))
    note = service_dir / SOURCE_URL_NAME
    return strip_credentials(note.read_bytes().decode("utf-8", "replace")) if note.is_file() else ""


def _build_from_sources(service_dir: Path, commit: str | None, out_dir: Path, log) -> str:
    """Собрать службу во временном каталоге и выложить файлы сборки в out_dir. Возвращает версию SDK.
    В дереве источника не собирает: исходники копируются, сборка идёт в копии. Раньше любого вызова dotnet —
    проверка памяти (check_build_memory): не хватает или не измерена — WallError, dotnet не запускается."""
    memory_line = check_build_memory()
    dotnet, sdk = find_dotnet_sdk()
    tmp = Path(tempfile.mkdtemp(prefix="gordi-wall-src-")).resolve()
    try:
        project = tmp / "GordiWall"
        project.mkdir()
        for path in _sources(service_dir):
            shutil.copyfile(path, project / path.name)
        # версию SDK закрепляет global.json в корне копии: чужой global.json выше неё не подхватится
        (tmp / "global.json").write_text(json.dumps({"sdk": {"version": "10.0.100", "rollForward": "latestFeature"}}),
                                         encoding="utf-8", newline="\n")
        if commit:
            (tmp / "build-stamp.txt").write_text(commit + "\n", encoding="utf-8", newline="\n")
            (tmp / SOURCE_URL_NAME).write_text(_source_url(service_dir, commit) + "\n", encoding="utf-8", newline="\n")
        log(memory_line)
        log(f"сборка: dotnet build (SDK {sdk}), копия исходников во временном каталоге")
        try:
            done = subprocess.run([dotnet, "build", "GordiWall.csproj", "-c", "Release", "-m:1", "--nologo", "-v:q",
                                   "-nodeReuse:false", "-p:ImportDirectoryBuildProps=false",
                                   "-p:ImportDirectoryBuildTargets=false",
                                   "-p:IncludeSourceRevisionInInformationalVersion=false",
                                   "-p:UseSharedCompilation=false"], cwd=str(project), capture_output=True,
                                  timeout=BUILD_LIMIT_S, env=_dotnet_env(tmp.parent.as_posix()), stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as e:
            raise WallError(f"сборка не уложилась в {BUILD_LIMIT_S} с") from e
        except OSError as e:
            raise WallError(f"dotnet не запустился: {e}") from e
        if done.returncode != 0:
            tail = (done.stdout + done.stderr).decode("utf-8", "replace").replace("\r", "").strip()
            raise WallError(f"сборка не удалась (код {done.returncode}): " + " | ".join(tail.splitlines()[-4:])[:600])
        built = project / "bin" / "Release" / "net10.0"
        if not (built / EXE_NAME).is_file():
            raise WallError(f"сборка закончилась без {EXE_NAME} в bin/Release/net10.0")
        _copy_tree(built, out_dir)
        return sdk
    finally:
        _drop_tree(tmp)


def install(service_dir, wall_dir, commit=None, log=print) -> Path:
    """Установить сборку службы в wall_dir и сделать её действующей. Возвращает путь к исполняемому файлу.

    (а) каталог с этим отпечатком есть и цел → самопроверка → current.txt, без сборки;
    (б) иначе, если переменная MEZO_WALL_READY_BUILD называет каталог готовых сборок и в нём лежит годная сборка
        этого отпечатка (сверка _ready_verdict), — копируем её; каталог переменной только читается. Журнал
        называет переменную и каталог: взяла готовую — так и говорит, не подошла — говорит почему;
    (в) иначе, если годная сборка лежит в дереве источника (service_dir/wall-build/<отпечаток>/) и это другой
        каталог, — копируем её;
    (г) иначе собираем из копии исходников (сначала замер памяти). Сборку проверяет самопроверка ОТТУДА,
        где она будет жить, и только потом каталог получает своё имя и current.txt. Любой сбой — WallError,
        current.txt не тронут, временные каталоги убраны."""
    service_dir, wall_dir = Path(service_dir).resolve(), Path(wall_dir).resolve()
    if commit is not None and not _COMMIT_FORM.match(commit):
        raise WallError(f"commit «{commit}» не годится: нужны 40 знаков 0-9 a-f")
    digest = source_digest(service_dir)
    name = digest[:DIGEST_SHORT]
    final = wall_dir / name
    exe = final / EXE_NAME
    wall_dir.mkdir(parents=True, exist_ok=True)

    if _intact_or_none(final, digest) is not None:
        log(f"сборка {name} уже есть и цела — без сборки")
        self_check(exe)
        _write_current(wall_dir, name)
        return exe

    tmp = wall_dir / f"{name}.tmp-{os.getpid()}"
    if tmp.exists():
        shutil.rmtree(tmp)
    try:
        sdk, built_from = None, None
        ready, prior = None, None
        # (б) каталог готовых сборок из переменной — только чтение; строка журнала и при взятии, и при отказе
        root = _ready_root()
        if root is not None:
            offered = (root / name).resolve()
            prior, why = _ready_verdict(offered, digest, commit)
            if prior is not None:
                ready = offered
                log(f"сборка {name}: беру готовую из каталога {READY_ENV} ({root.as_posix()})")
            else:
                log(f"сборка {name}: готовая из каталога {READY_ENV} ({root.as_posix()}) не подошла — {why}")
        # (в) дерево источника — та же сверка
        if ready is None:
            in_tree = (service_dir / "wall-build" / name).resolve()
            prior = _ready_verdict(in_tree, digest, commit)[0] if in_tree != final else None
            if prior is not None:
                ready = in_tree
                log(f"сборка {name}: беру готовую из дерева источника")
        if ready is not None:
            _copy_tree(ready, tmp)
            # копию сверяем с описанием ещё раз: сборка, изменённая между сверкой и копированием, не проходит
            verify_folder(tmp, digest)
            sdk, commit, built_from = prior.get("sdk_version"), prior.get("commit"), prior.get("built_at_utc")
            (tmp / STAMP_NAME).unlink()
        else:
            tmp.mkdir()
            sdk = _build_from_sources(service_dir, commit, tmp, log)
        files = {p.relative_to(tmp).as_posix(): _sha256_file(p)
                 for p in sorted(tmp.rglob("*")) if p.is_file() and p.name != STAMP_NAME}
        stamp = {"digest": digest, "commit": commit, "sdk_version": sdk,
                 "built_at_utc": built_from or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
                 "files": files}
        (tmp / STAMP_NAME).write_text(json.dumps(stamp, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                      encoding="utf-8", newline="\n")
        verify_folder(tmp, digest)
        self_check(tmp / EXE_NAME)
        if final.exists():          # сюда попадаем, только если каталог с этим именем был негоден
            shutil.rmtree(final)
        os.replace(tmp, final)
        _write_current(wall_dir, name)
        log(f"сборка {name} установлена: {exe.as_posix()}")
        return exe
    except OSError as e:
        raise WallError(f"установка не удалась: {e}") from e
    finally:
        if tmp.exists():
            _drop_tree(tmp)


# ───────────────────────────── поиск исполняемого файла ─────────────────────────────

def tree_service_dir(start) -> Path | None:
    """От каталога start вверх: первый каталог vnext/service, где лежит GordiWall/GordiWall.csproj."""
    here = Path(start).resolve()
    for cand in (here, *here.parents):
        service = cand / "vnext" / "service"
        if (service / "GordiWall" / "GordiWall.csproj").is_file():
            return service
    return None


CONTOUR_HINT = "; поставит её обновление контура: update-tools.py --apply (после перехода на выпуск со службой — ещё раз)"


def _from_current(wall_dir: Path, where: str, hint: str = "") -> Path:
    """Исполняемый файл по current.txt каталога сборок; любой изъян — WallError (половина установки — не повод
    молча искать дальше). hint — чем поставить службу; дописывается, когда её здесь нет вовсе."""
    marker = wall_dir / CURRENT_NAME
    try:
        name = marker.read_text(encoding="utf-8").strip()
    except FileNotFoundError as e:
        raise WallError(f"{where}: служба сюда не установлена — нет файла {marker.as_posix()}{hint}") from e
    except (OSError, ValueError) as e:
        raise WallError(f"{where}: файл {marker.as_posix()} не читается ({e.__class__.__name__})") from e
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        raise WallError(f"{where}: {CURRENT_NAME} в {wall_dir.as_posix()} назвал негодный каталог «{name}»")
    exe = wall_dir / name / EXE_NAME
    if not exe.is_file():
        raise WallError(f"{where}: {CURRENT_NAME} назвал каталог {name}, а {EXE_NAME} в нём нет")
    return exe


def write_origin(target_dir, exe) -> Path:
    """Записать в target_dir файл wall-origin.txt: строка 1 — полный путь к исполняемому файлу, строка 2 — сам
    target_dir (чтобы файл, скопированный в чужой каталог, не годился). Возвращает путь к файлу."""
    target, exe = Path(target_dir).resolve(), Path(exe).resolve()
    if not exe.is_file():
        raise WallError(f"исполняемого файла нет: {exe.as_posix()}")
    path = target / ORIGIN_NAME
    tmp = target / f"{ORIGIN_NAME}.tmp-{os.getpid()}"
    try:
        tmp.write_text(exe.as_posix() + "\n" + target.as_posix() + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    except OSError as e:
        raise WallError(f"{ORIGIN_NAME} в {target.as_posix()} не записан: {e}") from e
    finally:
        if tmp.exists():
            tmp.unlink()
    return path


def _read_origin(origin: Path, script_dir: Path) -> Path:
    """Исполняемый файл из wall-origin.txt; негодный файл — WallError (дальше не ищем)."""
    try:
        lines = [ln.strip() for ln in origin.read_text(encoding="utf-8").splitlines() if ln.strip()]
    except (OSError, ValueError) as e:
        raise WallError(f"{ORIGIN_NAME} рядом со скриптом не читается ({e.__class__.__name__})") from e
    if len(lines) != 2:
        raise WallError(f"{ORIGIN_NAME} рядом со скриптом негоден: нужны две строки (файл службы и каталог), а их {len(lines)}")
    exe, written_for = Path(lines[0]), Path(lines[1])
    try:
        same = written_for.resolve() == script_dir.resolve()
    except OSError:
        same = False
    if not same:
        raise WallError(f"{ORIGIN_NAME} написан для каталога {written_for.as_posix()}, а скрипт лежит в "
                        f"{script_dir.as_posix()}: файл скопирован из другого места")
    if not exe.is_file():
        raise WallError(f"{ORIGIN_NAME} называет {exe.as_posix()}, а такого файла нет")
    return exe


def _is_db_file(path: Path) -> bool:
    """Файл базы, а не пустышка: существует, это файл, и он не пуст (как в mezo_paths). Базу, которая лежит только на новом месте
    (включение отказа чтения оборвалось, scripts/read-guard.py), узнаёт по прежнему адресу: причину скажет служба."""
    places = [path]
    try:
        import mezo_paths
        places.append(mezo_paths.moved_db(path))
    except (ImportError, AttributeError):        # рядом его нет или он прежний: нового места у базы тогда тоже нет
        pass
    try:
        return any(p.is_file() and p.stat().st_size > 0 for p in places)
    except OSError:
        return False


def _db_owns_script(root: Path, script_dir: Path) -> bool:
    """База в каталоге root — база этого скрипта: он рядом с ней или под root/scripts (правило и его причина —
    в mezo_paths.db_owns_script, карточка #799). Файл базы у предка, до которого от скрипта идти через каталог
    с другим именем, — посторонний: признаком контура он не считается."""
    try:
        rel = script_dir.relative_to(root)
    except ValueError:
        return False
    return not rel.parts or rel.parts[0] == "scripts"


def locate(script_file) -> Path:
    """Путь к исполняемому файлу службы для скрипта script_file (порядок поиска — в шапке файла)."""
    script_dir = Path(script_file).resolve().parent
    build_cmd = f"python {Path(__file__).resolve().as_posix()} build"

    origin = script_dir / ORIGIN_NAME
    if origin.is_file():
        return _read_origin(origin, script_dir)

    for ancestor in (script_dir, *script_dir.parents):
        if (ancestor / "vnext" / "service" / "GordiWall" / "GordiWall.csproj").is_file():
            service = ancestor / "vnext" / "service"
            name = source_digest(service)[:DIGEST_SHORT]
            exe = service / "wall-build" / name / EXE_NAME
            if exe.is_file():
                return exe
            raise WallError(f"в дереве пакета {ancestor.as_posix()} нет сборки службы для текущих исходников ({name}); "
                            f"соберите: {build_cmd}")
        if _is_db_file(ancestor / "mezosync.db") and _db_owns_script(ancestor, script_dir):
            return _from_current(ancestor / "wall", "контур", CONTOUR_HINT)
        if _is_db_file(ancestor / ".mezosync" / "mezosync.db"):
            return _from_current(ancestor / ".mezosync" / "wall", "контур", CONTOUR_HINT)

    try:
        import mezo_paths
        container = mezo_paths.container_root(script_file)
    except (SystemExit, ImportError, OSError):   # контейнера нет — идём дальше, это не отказ
        container = None
    if container is not None and (Path(container) / ".mezosync" / "wall" / CURRENT_NAME).is_file():
        return _from_current(Path(container) / ".mezosync" / "wall", "контур")

    raise WallError(f"службу не нашёл: нет {ORIGIN_NAME} рядом со скриптом, нет признака дерева пакета или контура "
                    f"выше него, нет службы в контейнере по mezo_paths; соберите: {build_cmd}")


def client_sees(scripts_dir, exe) -> None:
    """Найдёт ли клиент из каталога scripts_dir именно этот исполняемый файл. Поиск — тот же locate, каким
    службу ищет тонкий клиент. Не найдёт или найдёт другой — WallError: служба, поставленная туда, где её не
    ищут, для клиента равна отсутствующей, а установка при этом выглядит удавшейся."""
    scripts_dir, exe = Path(scripts_dir).resolve(), Path(exe).resolve()
    try:
        seen = locate(scripts_dir / "set-rule.py").resolve()
    except WallError as e:
        raise WallError(f"служба стоит в {exe.parent.as_posix()}, но скрипты из {scripts_dir.as_posix()} "
                        f"её не найдут: {e}") from e
    if seen != exe:
        raise WallError(f"служба стоит в {exe.parent.as_posix()}, а скрипты из {scripts_dir.as_posix()} "
                        f"найдут другую: {seen.as_posix()}")


# ───────────────────────────── вызов тела ─────────────────────────────

def run_body(script_file, name: str, request: dict) -> int:
    """Позвать тело службы: запрос — временным файлом JSON, ответ тела — в свои потоки как есть; возвращает
    код тела. Нет службы, сбой запуска или код вне 0–125 — строка в stderr и код 69.

    Порядок потоков — как у прежних скриптов на Python: stdout пишется БЕЗ явного сброса и уходит при выходе
    процесса, stderr уходит сразу. Поэтому при виде «> файл 2>&1» строки stderr стоят в файле первыми — так
    было и раньше, пока stdout меньше буфера. Явный сброс stdout перед stderr менял бы этот порядок."""
    path = None
    try:
        exe = locate(script_file)
        handle, path = tempfile.mkstemp(prefix="wall-request-", suffix=".json")
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            json.dump(request, out, ensure_ascii=False)
        try:
            done = subprocess.run([str(exe), "body", name, "--request", path], capture_output=True,
                                  stdin=subprocess.DEVNULL)
        except OSError as e:
            raise WallError(f"{Path(exe).as_posix()} не запустился: {e}") from e
        if not 0 <= done.returncode <= 125:
            raise WallError(f"служба вышла с кодом {done.returncode}, которого у тела быть не может")
        try:
            out_text, err_text = done.stdout.decode("utf-8"), done.stderr.decode("utf-8")
        except UnicodeDecodeError as e:
            raise WallError(f"ответ службы не UTF-8 ({e.reason})") from e
    except (WallError, OSError) as e:
        sys.stderr.write(f"служба не найдена или не запустилась: {e}\n")
        sys.stderr.flush()
        return NO_SERVICE_CODE
    finally:
        if path is not None:
            try:
                os.unlink(path)
            except OSError:
                pass
    sys.stdout.write(out_text)       # без сброса: см. описание функции
    sys.stderr.write(err_text)
    sys.stderr.flush()
    return done.returncode


def call_body(script_file, name: str, request: dict, timeout: float | None = None) -> tuple[int, str, str]:
    """Позвать тело службы так же, как run_body, но потоки НЕ печатать: вернуть (код, stdout, stderr) тела — ответ
    разбирает и печатает сам клиент (write-message.py: печать строк осталась в скрипте).

    Два вида неудачи различаются, потому что у них разный смысл для записи:
      · службу не нашли или она не запустилась — (69, "", строка причины): тело не начинало работу, записи не было;
      · служба запустилась, а ответ странный (код вне 0–125, поток не UTF-8) — код как есть и текст с заменой
        негодных байтов: начавшее работу тело могло успеть записать, и судить исход здесь нечем — судит клиент.
    run_body второй вид называет кодом 69, и для его клиентов это не меняется.

    timeout — предел ожидания в секундах, только для вызова, который ничего не пишет: вышел — subprocess.TimeoutExpired."""
    path = None
    try:
        exe = locate(script_file)
        handle, path = tempfile.mkstemp(prefix="wall-request-", suffix=".json")
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
            json.dump(request, out, ensure_ascii=False)
        try:
            done = subprocess.run([str(exe), "body", name, "--request", path], capture_output=True,
                                  stdin=subprocess.DEVNULL, timeout=timeout)
        except OSError as e:
            raise WallError(f"{Path(exe).as_posix()} не запустился: {e}") from e
    except (WallError, OSError) as e:
        return NO_SERVICE_CODE, "", f"служба не найдена или не запустилась: {e}\n"
    finally:
        if path is not None:
            try:
                os.unlink(path)
            except OSError:
                pass
    return (done.returncode, done.stdout.decode("utf-8", errors="replace"),
            done.stderr.decode("utf-8", errors="replace"))


# ───────────────────────────── отказ записи мимо службы ─────────────────────────────
#
# ЗАМЫСЕЛ. Правила, слова владельца, память ролей, ленту, карточки и права пишет только служба: тонкие клиенты отдают работу ей.
# На каждой таблице из GUARD_LEGAL_PATH стоят три триггера BEFORE INSERT / UPDATE / DELETE; тело триггера зовёт функцию
# gordi_wall_writes_only('<таблица>') и отказывает, если она не вернула 1. Функцию регистрирует в своём соединении только служба
# (для всех таблиц) и поимённо названные писатели из SANCTIONED_WRITERS (каждый — для своих таблиц). Соединение без неё получает
# «no such function: gordi_wall_writes_only», строки не меняются.
# КАЖДАЯ ТАБЛИЦА КОНТУРА — РОВНО В ОДНОМ СПИСКЕ: под отказом (GUARD_LEGAL_PATH, с командой, которой писать) или вне его
# (GUARD_FREE_TABLES, с причиной). Новый шаг схемы, заводящий таблицу, вписывает её сюда — иначе приёмка bite-wall-guard.py
# провалится. Те же списки берёт проверка vnext/tools/guard-wall-writers.py.
# ГРАНИЦА: это защита от СЛУЧАЙНОЙ записи, не от умысла. Кто умеет регистрировать функцию сам или снимать триггеры, обойдёт её.
# ПЕРЕСБОРКА ТАБЛИЦЫ (новая таблица, копия строк, DROP, RENAME) уносит триггеры вместе со старой. Шаг схемы, который
# пересобирает таблицу под отказом, обязан взять их тексты до DROP (guard_triggers_of) и исполнить после RENAME в той же
# транзакции: иначе состояние «повреждён», record_step такой шаг откатывает, а установка пакета называет таблицу.

GUARD_FUNCTION = "gordi_wall_writes_only"
GUARD_EVENTS = ("INSERT", "UPDATE", "DELETE")
GUARD_PREFIX = "gordi_wall_guard_"

# таблица под отказом → команда, которой в неё пишут (её называет текст отказа)
GUARD_LEGAL_PATH = {
    "rules": "set-rule.py",
    "owner_words": "owner-word.py",
    "phoenix": "save-phoenix.py",
    "phoenix_history": "save-phoenix.py",
    "phoenix_history_archive": "save-phoenix.py",
    "phoenix_archive": "memory-archive.py",
    "phoenix_records": "memory-records.py",
    "messages": "write-message.py",
    "messages_archive": "messages-fold.py",
    "messages_history": "clean-words.py",
    "message_addressee": "write-message.py",
    "message_task": "write-message.py",
    "message_thread": "write-message.py",
    "backlog": "backlog.py",
    "backlog_events": "backlog.py",
    "backlog_tests": "set-registry.py test",
    "tracks": "track.py",
    "track_verdicts": "track.py",
    "role_rights": "role-rights.py",
}
GUARD_TABLES = tuple(GUARD_LEGAL_PATH)

# таблица вне отказа → почему
_MARKS = "отметки «прочитано» и «показано»: текстов нет, пишут read_mark.py и служба по просьбе программ чтения"
_HOURS = "часы и адреса чатов: текстов нет, пишут signal-templates.py и rebirth-mark.py"
_COUNTS = "счётчики и объявления о правке: каждую пишет своя программа"
_SERVICE = "пишет только служба, новую программу-писателя ловит guard-wall-writers.py"
_SEARCH = "поиск по памяти: SQLite обновляет их сама вслед за phoenix_records"
GUARD_FREE_TABLES = {
    "audit_log": "журнал правок пишут и программы, которые правят не через службу: проверки, объявления о правке, уборка",
    "meta": "манифест контура пишут установщик и сборка",
    "schema_migrations": "журнал шагов схемы пишут сами шаги",
    "roles": "новую роль и перемену её состояния записывают рукой: команды для этого нет (правило role-lifecycle); "
             "пометку координатора в lifecycle_reason пишет служба — role-rights.py coordinator",
    **dict.fromkeys(("read_cursors", "read_batches", "read_batch_voids", "cursor_segments", "broadcast_acks", "chat_seen",
                     "hint_seen", "phoenix_read_marks"), _MARKS),
    **dict.fromkeys(("role_status", "role_sessions", "role_sessions_history", "role_rebirths", "role_rebirths_foreign"), _HOURS),
    **dict.fromkeys(("sync_backoff", "stats_log", "tool_leases", "tool_lease_waits"), _COUNTS),
    **dict.fromkeys(("improve_classes", "improve_events", "improve_class_log", "improve_measures", "invariants", "templates",
                     "bridge_reviewed", "cross_links", "role_skill"), _SERVICE),
    **dict.fromkeys(("phoenix_records_fts", "phoenix_records_fts_config", "phoenix_records_fts_data",
                     "phoenix_records_fts_docsize", "phoenix_records_fts_idx"), _SEARCH),
}

# отказа на этих таблицах нет, а пишет их только служба: программу, которая пишет в них сама, ловит проверка по тексту
SERVICE_ONLY_TABLES = tuple(t for t, why in GUARD_FREE_TABLES.items() if why == _SERVICE)

# Прежний набор: до выпуска 24.12.2026 отказ стоял на двух таблицах, а функция звалась без аргумента.
GUARD_PREVIOUS_TABLES = ("rules", "owner_words")


def guard_trigger_name(table: str, event: str) -> str:
    return f"{GUARD_PREFIX}{table}_{event.lower()}"


def guard_trigger_sql(table: str, event: str, previous: bool = False) -> str:
    """Текст триггера — единственное место, где он живёт: им и ставят, и сверяют. previous — текст прежнего набора."""
    if table not in (GUARD_PREVIOUS_TABLES if previous else GUARD_TABLES) or event not in GUARD_EVENTS:
        raise WallError(f"отказ записи: нет такого триггера ({table}, {event})")
    text = f"запись в таблицу {table} мимо службы запрещена: пишите через {GUARD_LEGAL_PATH[table]}"
    argument = "" if previous else f"'{table}'"
    return (f"CREATE TRIGGER {guard_trigger_name(table, event)} BEFORE {event} ON {table} BEGIN "
            f"SELECT RAISE(ABORT, '{text}') WHERE {GUARD_FUNCTION}({argument}) IS NOT 1; END")


def _norm_sql(text) -> str:
    return " ".join(str(text).split())


def guard_expected(previous: bool = False) -> dict:
    """Имя триггера → ожидаемый текст: по три на каждую таблицу под отказом; previous — шесть прежнего набора."""
    return {guard_trigger_name(t, e): guard_trigger_sql(t, e, previous)
            for t in (GUARD_PREVIOUS_TABLES if previous else GUARD_TABLES) for e in GUARD_EVENTS}


def guard_triggers_of(conn, table: str) -> list:
    """Тексты триггеров отказа, которые стоят на таблице сейчас (пусто — отказ не включён). Шаг схемы, пересобирающий таблицу,
    берёт их до DROP и исполняет после RENAME."""
    return [r[0] for r in conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='trigger' AND tbl_name=? AND name GLOB ? ORDER BY name",
        (table, GUARD_PREFIX + "*"))]


def guard_state(conn) -> tuple:
    """(исход, найденные имена, слова). Исходы: «on» — ровно ожидаемые имена и текст каждого равен ожидаемому; «off» —
    триггеров с приставкой нет ни одного; «previous» — ровно прежний набор, шесть триггеров с прежним текстом; всё
    остальное — «broken»."""
    rows = conn.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger' AND name GLOB ? ORDER BY name",
                        (GUARD_PREFIX + "*",)).fetchall()
    found = [r[0] for r in rows]
    want = guard_expected()
    total = len(want)
    if not rows:
        return "off", found, f"отказ записи мимо службы НЕ включён: триггеров с приставкой {GUARD_PREFIX} нет (0 из {total})"
    have = {name: _norm_sql(sql) for name, sql in rows}
    if have == {name: _norm_sql(sql) for name, sql in guard_expected(previous=True).items()}:
        return "previous", found, (f"отказ записи мимо службы включён прежним набором: защищены {', '.join(GUARD_PREVIOUS_TABLES)}, "
                                   f"без защиты — {', '.join(t for t in GUARD_TABLES if t not in GUARD_PREVIOUS_TABLES)}")
    missing = [n for n in want if n not in have]
    extra = [n for n in have if n not in want]
    other_text = [n for n in want if n in have and have[n] != _norm_sql(want[n])]
    if not (missing or extra or other_text):
        return "on", found, f"отказ записи мимо службы включён: {total} из {total} триггеров, текст каждого верный"
    parts = []
    if missing:
        parts.append("не хватает " + ", ".join(missing))
    if extra:
        parts.append("лишние " + ", ".join(extra))
    if other_text:
        parts.append("текст не тот у " + ", ".join(other_text))
    return "broken", found, (f"отказ записи мимо службы ПОВРЕЖДЁН: найдено {len(found)}, ждали {total}; "
                             + "; ".join(parts))


def rules_status_check(conn) -> tuple:
    """(исход, слова): на месте ли у таблицы rules поле status и ограничение CHECK по нему. Судит по ТЕКСТУ
    sqlite_master.sql (пробелы и регистр приведены), записью не пробует. Исходы: «ok» · «missing» (поля нет или нет
    CHECK — слова называют, чего именно) · «absent» (таблицы rules нет). Пересборка таблицы (новая → копия строк →
    DROP → RENAME) теряет это ограничение, если новый CREATE TABLE написан без него; схема пакета: CHECK (status IN
    ('active', 'revoked', 'superseded'))."""
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='rules'").fetchone()
    if row is None:
        return "absent", "таблицы rules нет"
    cols = {r[1] for r in conn.execute("PRAGMA table_info(rules)")}
    if "status" not in cols:
        return "missing", "у таблицы rules нет поля статуса (status)"
    text = " ".join((row[0] or "").lower().split())
    if not re.search(r"check\s*\(\s*[\"'`\[]?status[\"'`\]]?\s+in\s*\(", text):
        return "missing", "у таблицы rules нет ограничения CHECK по статусу (CHECK (status IN (...)))"
    return "ok", "поле статуса и CHECK по нему у таблицы rules на месте"


def _drop_guard_triggers(conn) -> None:
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name GLOB ?",
                                (GUARD_PREFIX + "*",)).fetchall():
        conn.execute(f'DROP TRIGGER IF EXISTS "{name}"')


def enable_guard(conn) -> None:
    """Поставить триггеры на все таблицы списка одной транзакцией; прежние с приставкой снимаются первыми (повтор безвреден).
    Условия включения (служба цела, клиенты тонкие) здесь НЕ проверяются — это дело шага схемы."""
    conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        _drop_guard_triggers(conn)
        for sql in guard_expected().values():
            conn.execute(sql)
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def disable_guard(conn) -> None:
    """Снять всё с приставкой одной транзакцией."""
    conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        _drop_guard_triggers(conn)
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


# ПОИМЁННЫЙ ПЕРЕЧЕНЬ писателей мимо службы. Это РЕШЕНИЕ, а не лазейка: каждый из этих файлов пишет МИМО службы и сам
# регистрирует функцию отказа в своём соединении. Файл → таблицы, которые ему разрешено писать; на любой другой таблице под
# отказом его функция отвечает 0, и база отказывает.
# rules-from-pack.py в перечне нет (пишет через set-rule.py), share-rules.py — тоже (в базу соседа пишет служба соседа).
# schema_journal.py в перечне нет: журнал схемы пишет свои таблицы, они вне отказа.
SANCTIONED_WRITERS = {
    "20260904-rule-skill-delivery.py": ("rules",),
    "clean-words.py": ("messages", "messages_archive", "messages_history", "backlog", "backlog_events"),
    "fix-relative-invocations.py": ("rules", "phoenix"),
    "memory-history-fold.py": ("phoenix_history", "phoenix_history_archive"),
    "messages-fold.py": ("messages", "messages_archive"),
    "remove-rows.py": GUARD_TABLES,      # таблицу называет вызывающий, строки уходят в audit_log
}


def register_writer(conn) -> None:
    """Зарегистрировать функцию отказа в соединении писателя из перечня — только для его таблиц. Имя вызывающего файла берётся
    из кадра вызова, а не из аргумента: назвать себя чужим именем можно только скопировав файл под это имя."""
    caller = Path(sys._getframe(1).f_code.co_filename).name
    if caller not in SANCTIONED_WRITERS:
        raise WallError(f"{caller or 'вызывающий файл'} не назван в перечне писателей мимо службы "
                        f"(SANCTIONED_WRITERS в {Path(__file__).name}): регистрировать {GUARD_FUNCTION} ему нельзя")
    allowed = frozenset(SANCTIONED_WRITERS[caller])
    # Python не умеет ставить флаг INNOCUOUS, поэтому доверие схеме включается на этом соединении
    conn.execute("PRAGMA trusted_schema=ON")
    conn.create_function(GUARD_FUNCTION, 1, lambda table: 1 if table in allowed else 0)
    if allowed & set(GUARD_PREVIOUS_TABLES):
        conn.create_function(GUARD_FUNCTION, 0, lambda: 1)      # прежний набор зовёт функцию без аргумента


# ───────────────────────────── команды ─────────────────────────────

def _default_service() -> Path:
    service = tree_service_dir(Path(__file__).resolve().parent)
    if service is None:
        raise WallError("дерево пакета (vnext/service/GordiWall) не найдено выше этого файла — назовите --source")
    return service


def _cmd_build(a) -> None:
    service = Path(a.source) if a.source else _default_service()
    dest = Path(a.dest) if a.dest else service / "wall-build"
    started = time.monotonic()
    exe = install(service, dest, a.commit)
    name = (dest / CURRENT_NAME).read_text(encoding="utf-8").strip()
    print(f"каталог сборки: {(dest / name).resolve().as_posix()}")
    print(f"исполняемый файл: {exe.as_posix()}")
    print(f"{CURRENT_NAME}: {name}")
    print(f"время: {time.monotonic() - started:.1f} с")


def _cmd_locate(a) -> None:
    script = a.for_script or str(Path(__file__).resolve())
    print(locate(script).as_posix())


def _cmd_check(a) -> None:
    if a.wall_dir:
        wall_dir = Path(a.wall_dir)
    else:
        wall_dir = _default_service() / "wall-build"
    if not wall_dir.is_dir():
        raise WallError(f"каталога сборок нет: {wall_dir.as_posix()}")
    exe = _from_current(wall_dir, "проверка")
    data = verify_folder(exe.parent)
    print(f"сборка {exe.parent.name}: файлов {len(data['files'])}, sha256 каждого совпал")
    self_check(exe)
    print("самопроверка службы сошлась")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Служба-стена контура: сборка, поиск, проверка")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="собрать службу и сделать сборку действующей (повтор без перемен — без сборки)")
    b.add_argument("--source", help="каталог vnext/service с исходниками (по умолчанию — дерево этого пакета)")
    b.add_argument("--dest", help="каталог сборок (по умолчанию — <source>/wall-build)")
    b.add_argument("--commit", help="commit исходников (40 знаков) — вшивается в сборку")
    lc = sub.add_parser("locate", help="напечатать путь к исполняемому файлу службы")
    lc.add_argument("--for", dest="for_script", help="скрипт, для которого ищем (по умолчанию — этот файл)")
    ck = sub.add_parser("check", help="проверить целость действующей сборки и самопроверку службы")
    ck.add_argument("--wall-dir", help="каталог сборок (по умолчанию — <дерево пакета>/vnext/service/wall-build)")
    a = ap.parse_args(argv)
    try:
        {"build": _cmd_build, "locate": _cmd_locate, "check": _cmd_check}[a.cmd](a)
    except WallError as e:
        print(f"⛔ {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
