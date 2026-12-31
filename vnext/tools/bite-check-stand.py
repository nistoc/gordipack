# -*- coding: utf-8 -*-
r"""ПРИЁМКА ПРОВЕРКИ СТЕНДА ПРИЁМЩИКА: vnext/tools/check-stand.py.

ЧТО СУДИТ. Программа до первой приёмки говорит, годен ли стенд, собранный по ACCEPTING-A-BRANCH.md, а с --break испытывает
приёмку нарочной поломкой приёмщика. Ошибка в ней дорога в обе стороны: негодный стенд, названный годным, возвращает ложные
провалы; годный, названный негодным, останавливает приёмку. Поэтому у каждой строки суда здесь есть случай «беда названа», а
у границ — случай по другую сторону.

КАК. Во временной папке собирается маленький пакет: git-клон с настоящими mezo_paths.py, mezo_wall.py, mezo_stand.py и
bite-all.py, испытуемой программой из нескольких строк и пробной приёмкой, которая по её ответу проходит, проваливается, отказывается
мерить или падает. Сборка службы — файл-пустышка в каталоге с настоящим отпечатком исходников: программа её ищет, но не
запускает. У каждого случая своя копия стенда, испытуемый — отдельный процесс. Среда git пустая: настройки машины не видны.

СЛУЧАИ стенда сверяют код, ВСЕ строки «⛔» и «⚠️» (лишняя — провал) и что ни дерево, ни контур, ни каталоги среды не изменились.
СЛУЧАИ поломки сверяют код, слова, то же самое о дереве и контуре, что копия убрана, а файлы вывода есть ровно тогда, когда приёмка
запускалась. СЛУЧАИ разбора (имена text-…) — таблицы «что подать — что ответит»: их задают функциям программы напрямую, без стенда, поэтому
в таблице стоит каждая форма часов, номера, литерала. Нарочная поломка программы обязана провалить названные ей случаи и не тронуть годный стенд.

НЕ СУДИТ: настоящую службу и настоящую приёмку (их гоняет тот, кто принимает ветку), клон размером с пакет, часы прогона; готовую
команду среды исполняет не bash, а разбор её слов; отказы git посреди пробы («копия дерева не сделана», «копия стоит не на commit»,
«правка на копию не ложится», «с копии не снимается»): они достижимы только сбоем git.

КОДЫ: 0 — принята · 1 — случай или поломка не держится · 2 — не запустилась: нет git, временная папка лежит внутри контура
или её полный путь длиннее 137 знаков, образец поломки не найден ровно один раз.
"""
import ast
import concurrent.futures
import itertools
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parents[1]
TARGET = HERE / "check-stand.py"
sys.path.insert(0, str(PACKAGE / "vnext" / "prototype"))
sys.dont_write_bytecode = True
import mezo_stand  # noqa: E402
import mezo_wall   # noqa: E402
from mezo_paths import READ_GUARD_ID  # noqa: E402

WORKERS = 4
LONGEST_ROOT = 137        # длиннее — каталоги случаев вышли бы за предел самой программы, 150 знаков
PLACES = ("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "MEZO_STAND_TEST_BIN")
LIMIT_S, ANSWER_S = 180, 30     # сроки: прогон программы на стенде · ответ на таблицу вопросов
OTHER_PACK = ("MEZO_TEMPLATE", "MEZO_PACK_ROOT")

TOOL = '''# испытуемая программа пробы \u2028 с редким разделителем строк

def answer():
    return "верный ответ испытуемой программы"


FOLDER, COUNT = "archived", 3
QUOTED = "строка вместе со своими кавычками"


def label(number):
    return f"подпись испытуемой программы номер {number}"


def total(value_of_the_probe_tool):
    return f"итог {value_of_the_probe_tool + 1} штук"


def spare(value):  # запасной путь испытуемой программы пробы
    return value  # строка для соседней приёмки пакета


# кромка кромка кромка кро
# грань грань грань грань г
# plain line for a sample kept as bytes
'''
PROBE = '''import importlib.util, os, pathlib, subprocess, sys, time
WANTED = "верный ответ испытуемой программы"
LABEL = "подпись испытуемой программы номер "
SIGNS = {"крест": "❌ ①", "слово": "① ПРОВАЛ:", "латиница": "FAIL ①"}
OWN_BREAK = "def spare(value):  # запасной путь испытуемой программы пробы"
SHORT_24, LONG_25 = "кромка кромка кромка кро", "грань грань грань грань г"
IN_FIELD, IN_QUOTES = "value_of_the_probe_tool + 1", '"строка вместе со своими кавычками"'
LEGEND = "легенда: FAIL — случай не прошёл"
IN_DOC = "слова документа пробы, взятые в кавычки"
keys = sys.argv[1:]
named = [k.partition("=")[2] for k in keys if k.startswith(("--tool=", "tool="))] + ([keys[keys.index("--tool") + 1]] if "--tool" in keys else [])
tool = pathlib.Path(named[0] if named else os.path.join(os.environ["MEZO_SCRIPTS_ROOT"], "probe_tool.py"))
spec = importlib.util.spec_from_file_location("probe_tool", tool)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
print(f"стенд /x/bite-probe-7{os.urandom(4).hex()[1:]}")          # имя без единой цифры — названная граница программы
print(f"прогон {time.time_ns() // 100 % 100000 / 100} с")
print(f"процесс pid {os.getpid()}")
print(f"час 2026-12-{os.urandom(1)[0] % 20 + 10} {os.urandom(1)[0] % 14 + 10}:{os.urandom(1)[0] % 50 + 10}:{os.urandom(1)[0] % 50 + 10}")
print(f"снято {os.urandom(1)[0] % 14 + 10}:{os.urandom(1)[0] % 50 + 10} · {os.urandom(1)[0] % 50 + 10} мин · процесс {os.getpid()}")
print(f"каталог bite-{module.FOLDER} · случаев {module.COUNT} с ошибкой")
print("кэш программ выключен:", sys.dont_write_bytecode, "· каталог:", pathlib.Path.cwd().name, "· концы строк CRLF:", b"\\r\\n" in tool.read_bytes())
print("ключей:", len(keys), "· ввод пуст:", not sys.stdin.read(), "· программа названа ключом:", bool(named))
sys.stdout.flush()
sys.stdout.buffer.write(b"\\xff\\n")          # не UTF-8: пробу такая строка не роняет
sys.stdout.buffer.flush()
for name in ("MEZO_PROBE", "PROBE"):
    if name in os.environ:
        print(f"{name} ведёт в копию:", pathlib.Path(os.environ[name]).is_relative_to(pathlib.Path(__file__).parents[2]))
if "--refs" in keys:
    here = pathlib.Path(__file__).resolve().parents[2]
    def git(*args):
        return subprocess.run(["git", "-C", str(here), *args], capture_output=True, encoding="utf-8").stdout.removesuffix("\\n")
    print("ветка сервера:", bool(git("rev-parse", "-q", "--verify", "origin/trunk")), "· адрес:", git("remote", "get-url", "origin"),
          "· commit в истории:", git("rev-list", "--count", "HEAD"), "· правок:", len(git("status", "--porcelain").splitlines()))
    print("сборка службы:", len(list((here / "vnext/service/wall-build").glob("*/wall-build.json"))),
          "· файл путей:", (here / "vnext/local/paths.json").is_file())
if "--fail" in keys:
    print("🔴 ② случай, который не проходит никогда")
    sys.exit(1)
said = module.answer()
if said == "перестановка":
    print("подготовка\\nслучаи\\nитог")
print(LEGEND)
if said == "перестановка":
    sys.exit(1)
print("подготовка\\nслучаи\\nитог")
if said == "без поломки":
    print("  🔴 НЕ ПОСТАВЛЕНА: образец найден 0 раз " + "х" * 300 + "\\n🔴 ③ якорь не найден")
    sys.exit(1)
if said == "без поломки под строкой":
    print("🔴 ② обратный ход\\n   якорь не найден\\n🔴 НЕ ПРИНЯТА — пройдено 1 из 2")
    sys.exit(1)
if said == "без поломки и итог":
    print("🔴 Л2 обратный ход — поломка не наложилась\\n🔴 ИТОГ: 23 из 24")
    sys.exit(1)
if said == "без поломки и провал":
    print("🔴 ① ответ программы неверный\\n🔴 ② обратный ход — якорь не найден")
    sys.exit(1)
if said == "счёт поломок":
    print("🔴 нарочных поломок поймано 3 из 4")
    sys.exit(1)
if said == "счёт поломок и провал":
    print("🔴 ① ответ программы неверный\\n🔴 нарочных поломок поймано 3 из 4")
    sys.exit(1)
if said == "ноль":
    print("ПРОВАЛОВ: 0")
    sys.exit(1)
if said == "пропуск":
    print("✅ ПРИНЯТА — пройдено 1, пропущено 2")
    sys.exit(0)
if said == "провал и пропуск":
    print("🔴 ① ответ программы неверный\\n🔴 НЕ ПРИНЯТА — пройдено 0, пропущено 2")
    sys.exit(1)
if said == "фраза":
    print("приёмка принята, часть случаев не проверена — для уборки это не отказ")
    sys.exit(2)
if said == "код 3":
    print("🔴 ① ответ программы неверный")
    sys.exit(3)
if said == "помеха":
    pathlib.Path(os.environ["PROBE_LOG"]).mkdir()
if said == "посреди":
    print("меряю…", end=" ", flush=True)
    int(said)
if said == "группой":
    raise ExceptionGroup("беда", [ValueError(said)])
if said == "цветом":
    print(f'Traceback (most recent call last):\\n  File \\x1b[35m"{__file__}"\\x1b[0m, line \\x1b[35m1\\x1b[0m, in \\x1b[35m<module>\\x1b[0m\\nValueError: беда')
    print("FAIL ① до случая")
    sys.exit(1)
if said == "долго":
    print(" ")
    for n in range(30):
        print(f"отказ {n} " + "х" * 300 + " конец длинной строки")
if said in ("нечем", "долго") or "--refuse" in keys or not module.COUNT:
    print("⛔ НЕ ЗАПУСТИЛАСЬ: мерить нечем")
    sys.exit(2)
if said == "молча":
    print("что-то пошло не так")
    sys.exit(1)
if said == "сама":
    int(said)
if said == "внутри":
    print('Traceback (most recent call last):\\n  File "probe_tool.py", line 3, in <module>\\nValueError: беда программы')
if said in ("много", "сорок"):
    for n in range(41 if said == "много" else 38):
        print(f"🔴 случай {n} " + "х" * 300 + " конец длинной строки")
    sys.exit(1)
if said not in (WANTED, "часть", "две"):
    print(f"{SIGNS.get(said, '🔴 ①')} ответ программы неверный: {said}")
    sys.exit(1)
print("✅ ① ответ программы верный")
skipped = 2 if said == "две" else int(said == "часть" or "--partial" in keys)
print(f"✅ ПРИНЯТА — пройдено 1, не проверено {skipped}; код 2" if skipped else "✅ ПРИНЯТА — пройдено 1 из 1")
sys.exit(2 if skipped else 0)
'''
NEIGHBOUR = 'SAMPLE = "return value  # строка для соседней приёмки пакета"\nRAW = b"# plain line for a sample kept as bytes\\r\\n"\nODD = b"\\xff"\n'
OWN = PROBE + "# ищет программы и так: LIVE_SCRIPTS\n"
ANSWER = '"верный ответ испытуемой программы"'


def git(folder: Path, *args, config=()) -> str:
    """Свою уборку git после commit не начинает: она идёт в фоне и меняет каталог .git, пока его сличают."""
    done = subprocess.run(["git", *(x for pair in ("gc.auto=0", "maintenance.auto=false", *config) for x in ("-c", pair)), "-C", str(folder), *args],
                          capture_output=True, encoding="utf-8", errors="replace", env=clean_env())
    if done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout


def clean_env() -> dict:
    """Среда без MEZO_*, без настроек git и Python этой машины и без её домашней папки."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("MEZO_", "GIT_", "PYTHON"))}
    return dict(env, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, PYTHONDONTWRITEBYTECODE="1")


class Stand:
    """Стенд одного случая: контейнер box с клоном gp, рядом — временный каталог place."""

    def __init__(self, root: Path):
        self.root, self.box, self.place = root, root / "box", root / "box-t"
        self.tree, self.link = self.box / "gp", root / "link"
        home = root / "home"
        self.env = clean_env()
        self.env.update({name: str(self.place) for name in PLACES}, MEZO_STAND_TEST_BIN=str(self.place / "bin"),
                        MEZO_STAND_MAX_AGE_H="0", MEZO_SCRIPTS_ROOT=str(self.tree / "scripts"),
                        MEZO_LIVE_DB=str(self.box / ".mezosync" / "mezosync.db"))
        if os.name == "nt":
            self.home, self.machine_temp, self.other_temp = home, root / "local" / "Temp", Path(os.environ["SYSTEMROOT"], "Temp")
            self.env.update(HOMEDRIVE=home.drive, HOMEPATH=str(home)[len(home.drive):], LOCALAPPDATA=str(root / "local"),
                            PROBE_DISK=home.anchor)     # значение «C:\» — начало любого пути: said_by не вправе принять его за целое
        else:
            import pwd
            self.home, self.machine_temp, self.other_temp = Path(pwd.getpwuid(os.getuid()).pw_dir), Path("/tmp"), Path("/var/tmp")
        self.over_temp = self.other_temp.parent

    def write(self, name: str, text: str) -> Path:
        path = self.box / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        return path

    def patch(self, name: str, old: str, new: str, plain: bool = False) -> None:
        """Файл правки edit.diff: в файле дерева old заменено на new; сам файл остаётся прежним. plain — git без настройки окончаний строк."""
        path = self.tree / name
        raw = path.read_bytes()
        assert raw.count(old.encode("utf-8")) == 1, (name, old)
        path.write_bytes(raw.replace(old.encode("utf-8"), new.encode("utf-8")))
        crlf = "true" if b"\r\n" in raw and not plain else "false"
        git(self.tree, "diff", f"--output={self.root / 'edit.diff'}", config=(f"core.autocrlf={crlf}",))
        path.write_bytes(raw)

    def write_raw(self, name: str, text: str) -> None:
        (self.root / name).write_bytes(text.encode("utf-8"))

    def commit(self) -> None:
        git(self.tree, "add", "-A")
        git(self.tree, "commit", "-q", "-m", "ещё", config=("user.name=probe", "user.email=probe@example.invalid"))

    def move_tree_away(self) -> None:
        away = self.root / "w w" / "gp"
        away.parent.mkdir()
        shutil.move(self.tree, away)
        self.tree = away
        self.env["MEZO_SCRIPTS_ROOT"] = str(away / "scripts")
        self.paths_json(self.box)

    def paths_json(self, container: Path) -> None:
        local = self.tree / "vnext" / "local"
        local.mkdir(parents=True, exist_ok=True)
        (local / "paths.json").write_text(json.dumps({"container": container.as_posix()}), encoding="utf-8")


def build_base(root: Path) -> None:
    """Годный стенд, с которого снимаются копии для случаев."""
    stand = Stand(root)
    tree = stand.tree
    for folder in ("scripts/hooks", "vnext/prototype", "vnext/tools", "vnext/service/GordiWall", "vnext/service/acceptance", "docs"):
        (tree / folder).mkdir(parents=True)
    source = PACKAGE / "vnext" / "prototype"
    for name in ("mezo_paths.py", "mezo_wall.py", "mezo_stand.py", "bite-all.py"):
        for path in (source / name, *mezo_stand.neighbours_of(source / name)):
            for folder in ("scripts", "vnext/prototype"):
                (tree / folder / path.name).write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
    texts = {"scripts/probe_tool.py": TOOL, "vnext/prototype/bite-probe.py": PROBE, "vnext/tools/bite-neighbour.py": NEIGHBOUR,
             "scripts/bite-own.py": OWN, "scripts/hooks/probe_hook.py": "# программа из подкаталога\n",
             **{f"{folder}/bite-twice.py": "# приёмки с одним именем\n" for folder in ("scripts", "vnext/prototype", "vnext/tools", "vnext/service/acceptance")},
             "docs/заметка.md": "первая строка заметки\n", "docs/crlf.txt": "в git лежит с CRLF\r\n", "docs/образец.md": 'В окне стоят "слова документа пробы, взятые в кавычки".\n', ".gitignore": "vnext/tools/check-stand.py\nlocal/\nvnext/service/wall-build/\n",
             "vnext/service/GordiWall/GordiWall.csproj": "<Project/>\n", "vnext/service/GordiWall/Program.cs": "// служба пробы\n"}
    for name, text in texts.items():
        (tree / name).write_bytes(text.encode("utf-8"))
    (tree / "scripts" / "init-group.py").write_bytes((PACKAGE / "scripts" / "init-group.py").read_bytes().replace(b"\r\n", b"\n"))
    (tree / "vnext" / "tools" / "bite-unparsed.py").write_bytes(b"def (\n")
    (tree / "vnext" / "tools" / "bite-unreadable.py").write_bytes(b"\xff\n")
    (tree / "docs" / "двоичный.bin").write_bytes(b"\0probe\0")
    git(tree, "init", "-q", "-b", "main")
    stand.commit()
    (tree / "docs" / "заметка.md").write_bytes("вторая строка заметки\n".encode("utf-8"))
    stand.commit()
    git(tree, "update-ref", "refs/remotes/origin/trunk", "HEAD")
    git(tree, "remote", "add", "origin", "https://example.invalid/pack.git")
    digest = mezo_wall.source_digest(tree / "vnext" / "service")
    built = tree / "vnext" / "service" / "wall-build" / digest[:mezo_wall.DIGEST_SHORT]
    built.mkdir(parents=True)
    (built / mezo_wall.EXE_NAME).write_bytes(b"probe")
    (built / mezo_wall.STAMP_NAME).write_text(json.dumps({"digest": digest}), encoding="utf-8")
    (stand.box / ".mezosync").mkdir()
    base = sqlite3.connect(stand.box / ".mezosync" / "mezosync.db")
    base.execute("CREATE TABLE messages (id INTEGER)")
    base.commit()
    base.close()
    shutil.copytree(tree / "scripts", stand.box / ".mezosync" / "scripts")
    shutil.copytree(tree / "vnext" / "prototype", stand.box / "vnext-tools")
    shutil.copytree(built, stand.box / ".mezosync" / "wall" / built.name)
    (stand.box / ".mezosync" / "wall" / mezo_wall.CURRENT_NAME).write_text(built.name + "\n", encoding="utf-8")
    for folder in (stand.place, root / "home", root / "local" / "Temp"):
        folder.mkdir(parents=True)


# ── Подготовка случаев стенда: каждая портит одно ──

def with_env(**values):
    """Среда случая: значение None — переменной нет; строка с {box}, {tree}, {place}, {root}, {home}, {machine_temp} — путь."""
    def prepare(stand):
        for name, value in values.items():
            if value is None:
                stand.env.pop(name, None)
            else:
                stand.env[name] = value.format(**{k: str(v) for k, v in vars(stand).items() if isinstance(v, Path)})
    return prepare


def drop_git(stand):
    shutil.rmtree(stand.tree / ".git", onexc=lambda func, path, _exc: (os.chmod(path, 0o700), func(path)))


def drop_git_inside_other(stand):
    drop_git(stand)
    git(stand.box, "init", "-q")


def shallow(stand):
    other = stand.root / "whole"
    shutil.move(stand.tree, other)
    git(stand.box, "clone", "-q", "--depth", "1", other.as_uri(), str(stand.tree))
    shutil.copytree(other / "vnext" / "service" / "wall-build", stand.tree / "vnext" / "service" / "wall-build")
    stand.paths_json(stand.box)


def crlf_tree(stand):
    """Дерево с CRLF, как у клона с настройкой машины core.autocrlf=true, которой стенд не видит; время файла сдвинуто."""
    other = stand.root / "whole"
    shutil.move(stand.tree, other)
    git(stand.box, "clone", "-q", str(other), str(stand.tree), config=("core.autocrlf=true",))
    git(stand.tree, "remote", "set-url", "origin", "https://example.invalid/pack.git")
    shutil.copytree(other / "vnext" / "service" / "wall-build", stand.tree / "vnext" / "service" / "wall-build")
    stand.paths_json(stand.box)
    tool = stand.tree / "scripts" / "probe_tool.py"
    assert b"\r\n" in tool.read_bytes()
    os.utime(tool, (1, 1))


def change_file(stand):
    (stand.tree / "docs" / "заметка.md").write_text("правка\n", encoding="utf-8")


def change_three(stand):
    for name in (".gitignore", "docs/заметка.md", "docs/образец.md"):
        path = stand.tree / name
        path.write_bytes(path.read_bytes() + "правка\n".encode("utf-8"))


def four_new_files(stand):
    for number in range(1, 5):
        (stand.tree / "docs" / f"{number}.md").write_text("новый\n", encoding="utf-8")


def new_file(stand):
    (stand.tree / "docs" / "новый.md").write_text("новый\n", encoding="utf-8")


def drop_service(stand):
    shutil.rmtree(stand.tree / "vnext" / "service" / "wall-build")


def other_service_sources(stand):
    (stand.tree / "vnext" / "service" / "GordiWall" / "Program.cs").write_text("// другая служба\n", encoding="utf-8", newline="\n")
    stand.commit()


def service_outside(folder):
    def prepare(stand):
        exe = stand.root / "outside" / mezo_wall.EXE_NAME
        exe.parent.mkdir()
        exe.write_bytes(b"other")
        mezo_wall.write_origin(stand.tree / folder, exe)
    return prepare


def broken_origin(stand):
    """Файл с адресом службы рядом с программами дерева негоден: в нём одна строка вместо двух."""
    (stand.tree / "scripts" / mezo_wall.ORIGIN_NAME).write_text("одна строка\n", encoding="utf-8")


def contour_origin_from_elsewhere(stand):
    """Инструменты контура скопированы вместе с адресом службы, написанным для другого каталога."""
    stand.write(f".mezosync/scripts/{mezo_wall.ORIGIN_NAME}", f"{sys.executable}\n{stand.root / 'other'}\n")


def contour_without_service(stand):
    shutil.rmtree(stand.box / ".mezosync" / "wall")


def contour_other_service(stand):
    wall = stand.box / ".mezosync" / "wall"
    next(p for p in wall.iterdir() if p.is_dir()).rename(wall / "0123456789abcdef")
    (wall / mezo_wall.CURRENT_NAME).write_text("0123456789abcdef\n", encoding="utf-8")


def no_commit(stand):
    drop_git(stand)
    git(stand.tree, "init", "-q", "-b", "main")


def settled(stand):
    """git уже записал в индекс размеры и времена этой копии: случай не зависит от того, чем копировали."""
    git(stand.tree, "status")


def no_git_program(stand):
    stand.env["PATH"] = str(stand.home if stand.home.is_relative_to(stand.root) else stand.place)


def no_base(stand):
    (stand.box / ".mezosync" / "mezosync.db").unlink()


def no_paths_file(stand):
    (stand.tree / "vnext" / "local" / "paths.json").unlink()


def no_base_no_paths_file(stand):
    no_base(stand)
    no_paths_file(stand)


def no_base_no_temp(stand):
    no_base(stand)
    del stand.env["TEMP"]


def empty_base(stand):
    (stand.box / ".mezosync" / "mezosync.db").write_bytes(b"")


def pointer(stand):
    """На месте базы — указатель, который ставит отказ чтения мимо службы, а самой базы рядом нет."""
    base = sqlite3.connect(stand.box / ".mezosync" / "mezosync.db")
    base.execute(f"PRAGMA application_id = {READ_GUARD_ID}")
    base.close()


def pointer_with_base(stand):
    moved = stand.box / ".mezosync" / "wall" / "base"
    moved.mkdir()
    shutil.copy(stand.box / ".mezosync" / "mezosync.db", moved / "mezosync.db")
    pointer(stand)


def two_bases(stand):
    """Приёмщик положил копию базы на место указателя, а база по новому адресу осталась."""
    moved = stand.box / ".mezosync" / "wall" / "base"
    moved.mkdir()
    shutil.copy(stand.box / ".mezosync" / "mezosync.db", moved / "mezosync.db")


def two_bases_away(stand):
    """То же, а контур назван только файлом путей."""
    two_bases(stand)
    stand.move_tree_away()


def base_only_moved(stand):
    """Включение отказа чтения оборвалось: база лежит только по новому адресу."""
    two_bases(stand)
    no_base(stand)


def live_with_two_bases(stand):
    two_bases(stand)
    live_contour(stand)


def live_and_all_else(stand):
    """Живой контур, служба в нём из других исходников, а среда не та: советы о службе и среде вели бы в живой."""
    live_contour(stand)
    contour_other_service(stand)
    del stand.env["TEMP"]


def stand_in_contour(stand):
    """Папка стенда лежит внутри другого контура: каталогу среды рядом со стендом места нет."""
    (stand.root / ".mezosync").mkdir()
    shutil.copy(stand.box / ".mezosync" / "mezosync.db", stand.root / ".mezosync" / "mezosync.db")


def empty_environment(stand):
    """Приёмщик ещё ничего не ставил: каталога среды нет, переменных нет, MEZO_CONTAINER унаследована."""
    shutil.rmtree(stand.place)
    for name in (*PLACES, "MEZO_STAND_MAX_AGE_H", "MEZO_SCRIPTS_ROOT", "MEZO_LIVE_DB"):
        stand.env.pop(name)
    other_container(stand)
    stand.env.update({name: str(stand.root / "other") for name in OTHER_PACK})


def empty_environment_away(stand):
    stand.move_tree_away()
    empty_environment(stand)


def paths_json_past(stand):
    no_base(stand)
    paths_file_past(stand)


def paths_file_past(stand):
    stand.paths_json(stand.root / "home")


def paths_file_other(stand):
    """База в папке выше — стенда, а файл путей называет соседний контур."""
    make_other(stand)
    stand.paths_json(stand.root / "other")


def paths_file_of_prototype_other(stand):
    """У программ scripts свой верный файл путей, а общий ведёт в соседний контур: его читают программы vnext/prototype."""
    make_other(stand)
    own = stand.tree / "local"
    own.mkdir()
    shutil.copy(stand.tree / "vnext" / "local" / "paths.json", own / "paths.json")
    stand.paths_json(stand.root / "other")


def unreadable_paths_json(stand):
    no_base(stand)
    stand.paths_json(stand.root)
    (stand.tree / "vnext" / "local" / "paths.json").write_text("{", encoding="utf-8")


def live_contour(stand):
    stand.write(".mezosync/.hook-state/ran-Stop", "1")


def hooks_never_ran(stand):
    stand.write(".mezosync/.hook-state/told-1.txt", "1")


def older_tools(folder, name):
    def prepare(stand):
        path = stand.box / folder / name
        path.write_bytes(path.read_bytes() + b"# older\n")
    return prepare


def crlf_and_foreign_tools(stand):
    path = stand.box / "vnext-tools" / "bite-probe.py"
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    stand.write("vnext-tools/own.py", "# программа, которой в пакете нет\n")


def tools_gone(stand):
    for name in ("bite-twice.py", "probe_tool.py", "bite-all.py", "bite-own.py"):
        tool_gone(".mezosync/scripts", name)(stand)


def tool_gone(folder, name, put_to=None):
    def prepare(stand):
        path = stand.box / folder / name
        if put_to:
            shutil.copy(path, stand.box / put_to / name)
        path.unlink()
    return prepare


def built_by_init_group(stand):
    """Контур, каким его собирает init-group.py: vnext-tools нет, а в scripts нет программ, которых сборщик не кладёт. Их перечень — из
    update-tools.py: разойдись он с перечнем самого сборщика, который читает программа, — случай провалится."""
    shutil.rmtree(stand.box / "vnext-tools")
    text = (PACKAGE / "scripts" / "update-tools.py").read_text(encoding="utf-8")
    for name in ast.literal_eval(re.search(r"^BUILDER_ONLY = (.+)$", text, re.M)[1]):
        (stand.box / ".mezosync" / "scripts" / name).unlink()


def linked_older(*names):
    """Рядом со scripts контура лежит программа из vnext/prototype, как её кладёт init-group.py, — прежней версии."""
    def prepare(stand):
        shutil.copy(stand.box / "vnext-tools" / "bite-probe.py", stand.box / ".mezosync" / "scripts")
        for name in ("bite-probe.py", *names):
            older_tools(".mezosync/scripts", name)(stand)
    return prepare


def older_away(stand):
    """Путь дерева — с пробелом."""
    stand.move_tree_away()
    older_tools(".mezosync/scripts", "probe_tool.py")(stand)


def link_to(stand, folder):
    """Второе имя папки — stand.link: ссылка, а в Windows — соединение каталогов, оно не требует прав."""
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(folder), str(stand.link))
    else:
        stand.link.symlink_to(folder)


def other_case(path) -> str:
    """Путь, а в Windows — буквами другого регистра, вместе с именем диска."""
    return str(path).swapcase() if os.name == "nt" else str(path)


def binary_touched(stand):
    """У двоичного файла дерева другое время, содержимое прежнее: так бывает после touch и cp -r."""
    os.utime(stand.tree / "docs" / "двоичный.bin", (1, 1))


def binary_edited(stand):
    (stand.tree / "docs" / "двоичный.bin").write_bytes(b"\0PROBE\0")


def undiffed_touched(stand):
    """Текст, который лежит в git с CRLF и который .gitattributes велит не сличать; у него сменилось одно время."""
    (stand.tree / ".gitattributes").write_bytes(b"docs/crlf.txt -diff\n")
    stand.commit()
    os.utime(stand.tree / "docs" / "crlf.txt", (1, 1))


def base_in_tree(stand):
    """База контура лежит в самом дереве пакета."""
    (stand.tree / ".mezosync").mkdir()
    shutil.copy(stand.box / ".mezosync" / "mezosync.db", stand.tree / ".mezosync")


def base_in_docs(stand):
    """База лежит глубже в дереве, и ведёт к ней файл путей."""
    stand.move_tree_away()
    shutil.copytree(stand.box / ".mezosync", stand.tree / "docs" / ".mezosync")
    stand.paths_json(stand.tree / "docs")


def linked_mezosync(stand):
    """Каталог .mezosync контура — ссылка: сам он лежит в другом месте."""
    away, stand.link = stand.root / "mz", stand.box / ".mezosync"
    shutil.move(stand.link, away)
    link_to(stand, away)


def linked_root(stand):
    """Второе имя всего, что лежит у случая: им назовут приёмку."""
    link_to(stand, stand.root)
    stand.link = Path(other_case(stand.link))


def bite_outside(stand):
    """Приёмка с тем же именем лежит вне дерева."""
    shutil.copy(stand.tree / "vnext" / "prototype" / "bite-probe.py", stand.root)


def other_spelling(stand):
    """Сама программа, те же база, дерево, испытуемый каталог и контур в файле путей — через ссылку, а в Windows и буквами другого регистра, с именем диска."""
    link_to(stand, stand.root)
    tree = stand.tree.relative_to(stand.root)
    stand.called = stand.link / tree
    for name, place in (("MEZO_SCRIPTS_ROOT", tree / "scripts"), ("MEZO_LIVE_DB", "box/.mezosync/mezosync.db"), *((n, tree) for n in OTHER_PACK)):
        stand.env[name] = other_case(stand.link / place)
    stand.paths_json(Path(other_case(stand.link / "box")))


def other_spelling_away(stand):
    stand.move_tree_away()
    other_spelling(stand)


def place_is_file(stand):
    stand.write_raw("file", "")
    stand.env["TMP"] = str(stand.root / "file")


def place_linked(stand):
    """TEMP — ссылка на временную папку машины."""
    link_to(stand, stand.machine_temp)
    stand.env["TEMP"] = str(stand.link)


def machine_upper(stand):
    """В Windows TEMP — временная папка машины, написанная заглавными буквами; на Linux регистр различает папки."""
    stand.upper = Path(str(stand.machine_temp).upper()) if os.name == "nt" else stand.machine_temp
    stand.env["TEMP"] = str(stand.upper)


def machine_linked(stand):
    """В Windows каталог временных файлов машины назван ссылкой, а TEMP — тот же каталог настоящим именем."""
    if os.name == "nt":
        link_to(stand, stand.machine_temp.parent)
        stand.env["LOCALAPPDATA"] = str(stand.link)
    stand.env["TEMP"] = str(stand.machine_temp)


def service_linked(stand):
    """Адрес службы рядом с программами дерева написан рукой, через ссылку: ведёт в то же дерево."""
    link_to(stand, stand.root)
    exe = next((stand.tree / "vnext" / "service" / "wall-build").glob("*/" + mezo_wall.EXE_NAME))
    lines = [(stand.link / exe.relative_to(stand.root)).as_posix(), (stand.tree / "scripts").resolve().as_posix(), ""]
    (stand.tree / "scripts" / mezo_wall.ORIGIN_NAME).write_text("\n".join(lines), encoding="utf-8", newline="\n")


def move_box(folder):
    """Контейнер стенда — в другой папке; дерево, если лежит в нём, — вместе с ним."""
    def prepare(stand):
        inside, box = stand.tree.is_relative_to(stand.box), stand.root / folder / "box"
        box.parent.mkdir()
        shutil.move(stand.box, box)
        stand.box, stand.tree = box, box / "gp" if inside else stand.tree
        stand.paths_json(box)
        stand.env.update(MEZO_SCRIPTS_ROOT=str(stand.tree / "scripts"), MEZO_LIVE_DB=str(box / ".mezosync" / "mezosync.db"))
    return prepare


def long_box(size):
    """Путь контейнера стенда — ровно в столько знаков, среды у приёмщика ещё нет."""
    def prepare(stand):
        box = stand.root / ("d" * (size - len(str(stand.root)) - 1))
        shutil.move(stand.box, box)
        stand.box, stand.tree = box, box / "gp"
        stand.paths_json(box)
        empty_environment(stand)
    return prepare


SPACE = move_box("п п")           # пробел и русские буквы в каждом пути, который программа печатает


def second_older(stand):
    """В vnext-tools контура лежит программа из scripts дерева — прежней версии."""
    shutil.copy(stand.box / ".mezosync" / "scripts" / "probe_tool.py", stand.box / "vnext-tools")
    older_tools("vnext-tools", "probe_tool.py")(stand)


def disk_root(stand):
    stand.up = Path(stand.root.anchor)
    stand.env["TMPDIR"] = str(stand.up)


def over_home(stand):
    """TMPDIR — папка, внутри которой только домашняя папка машины."""
    if os.name == "nt":
        stand.home = stand.root / "hh" / "home"
        stand.home.mkdir(parents=True)
        stand.env["HOMEPATH"] = str(stand.home)[len(stand.home.drive):]
    stand.up = stand.home.parent
    stand.env["TMPDIR"] = str(stand.up)


def no_home_named(stand):
    """В Windows домашняя папка не названа, а запуск — из каталога среды: за домашнюю его не принять."""
    stand.env.pop("HOMEDRIVE", None)
    stand.env.pop("HOMEPATH", None)
    stand.cwd = stand.place


def alien_paths(stand):
    """В PYTHONPATH лежит чужая программа mezo_paths.py: берётся своя, из дерева."""
    stand.write_raw("mezo_paths.py", "raise SystemExit('чужая')\n")
    stand.env["PYTHONPATH"] = str(stand.root)


def over_contour(stand):
    """В папке TEMP лежит контур стенда, а дерево — в другом месте, и файл путей называет контур через ссылку."""
    stand.move_tree_away()
    move_box("up")(stand)
    link_to(stand, stand.box)
    stand.paths_json(stand.link)
    stand.env["TEMP"] = str(stand.box.parent)


def no_tools(stand):
    """В контуре одна база: ни программ, ни службы. О службе молчим — звать её отсюда некому."""
    contour_without_service(stand)
    shutil.rmtree(stand.box / ".mezosync" / "scripts")
    shutil.rmtree(stand.box / "vnext-tools")


def tools_by_document(stand):
    """Каталоги инструментов собраны двумя командами порядка приёмки, как они в нём записаны."""
    for folder in (".mezosync/scripts", "vnext-tools"):
        shutil.rmtree(stand.box / folder)
    lines = re.findall(r"^cp -r <стенд>.*$", (PACKAGE / "ACCEPTING-A-BRANCH.md").read_text(encoding="utf-8"), re.M)
    assert len(lines) == 2, lines
    for line in lines:
        copy_tools(shlex.join(word.replace("<стенд>", stand.box.as_posix()) for word in shlex.split(line)))


def place_of_length(size):
    def prepare(stand):
        folder = str(stand.place) + os.sep
        folder += "d" * (size - len(folder))
        os.mkdir(folder)
        stand.env["TMPDIR"] = folder
    return prepare


def folder_in(name):
    """HOME в подпапке контейнера или дерева."""
    def prepare(stand):
        folder = getattr(stand, name) / "home-here"
        folder.mkdir()
        stand.env["HOME"] = str(folder)
    return prepare


def in_tree_away(stand):
    stand.move_tree_away()
    folder = stand.tree / "vnext" / "local" / "t"
    folder.mkdir()
    stand.env["TMP"] = str(folder)


def nothing(_stand):
    pass


def away(stand):
    stand.move_tree_away()


def make_other(stand):
    (stand.root / "other" / ".mezosync").mkdir(parents=True)
    shutil.copy(stand.box / ".mezosync" / "mezosync.db", stand.root / "other" / ".mezosync" / "mezosync.db")


def other_container(stand):
    make_other(stand)
    stand.env["MEZO_CONTAINER"] = str(stand.root / "other")


EMPTY = [*(f"среда: {name}: не задана" for name in PLACES), "среда: MEZO_CONTAINER: задана ({root}/other)",
         "среда: MEZO_STAND_MAX_AGE_H: не задана", "среда: MEZO_SCRIPTS_ROOT: не задана",
         *(f"среда: {name}: задана ({{root}}/other) и уводит приёмки в другое дерево пакета" for name in OTHER_PACK)]
NO_BASE = "среда: MEZO_LIVE_DB не задана"
PATHS_FILE = "{tree}/vnext/local/paths.json"
UNFIT = "контур {box}: на месте базы — не та единственная база, какая нужна стенду: "
NO_PATHS = "файл путей: без ключа --db программы {tree}/scripts базы не найдут — "
# имя: (что проверяет, подготовка, код, начала строк «⛔», начала строк «⚠️»); готовая команда среды сверяется отдельно
STAND_CASES = {
    "good": ("годный стенд — код 0, ни одной строки о беде", settled, 0, [], []),
    "crlf": ("файлы с CRLF, настройки autocrlf стенд не видит — правок сверх commit нет", crlf_tree, 0, [], []),
    "no-git": ("дерево без .git", drop_git, 2, ["дерево {tree} — не клон (код 128: fatal: not a git repository"], []),
    "no-git-inside": ("дерево без .git внутри другого репозитория", drop_git_inside_other, 2, ["дерево {tree} — не клон: приёмкам нужна история"], []),
    "no-commit": ("в репозитории дерева нет ни одного commit", no_commit, 2, ["commit дерева не назван: "], []),
    "no-git-program": ("программы git нет — это не «годен» и не код 1", no_git_program, 2, [], []),
    "shallow": ("неполный клон, в пути пробел", lambda stand: (shallow(stand), SPACE(stand)), 2, ["дерево {tree} — неполный клон"], []),
    "changed": ("правки сверх commit названы, стенд годен", change_three, 0, [],
                ["сверх commit изменено файлов 3: .gitignore, docs/заметка.md, docs/образец.md — вердикт"]),
    "untracked": ("файлы не в git названы, стенд годен", four_new_files, 0, [], ["не добавлено в git файлов 4: docs/1.md, docs/2.md, docs/3.md и ещё 1 — "]),
    "no-service": ("сборки службы нет", drop_service, 2, ["служба: в дереве пакета {tree} нет сборки службы для текущих исходников"], []),
    "other-service": ("сборка из других исходников", other_service_sources, 2, ["служба: в дереве пакета {tree} нет сборки службы для текущих исходников"], []),
    "service-outside": ("программы scripts находят службу вне дерева", service_outside("scripts"), 2,
                        ["служба: программы {tree}/scripts находят её вне дерева — {root}/outside/"], ["не добавлено в git файлов 1: scripts/wall-origin.txt"]),
    "service-outside-2": ("программы vnext/prototype находят службу вне дерева", service_outside("vnext/prototype"), 2,
                          ["служба: программы {tree}/vnext/prototype находят её вне дерева — {root}/outside/"],
                          ["не добавлено в git файлов 1: vnext/prototype/wall-origin.txt"]),
    "service-linked": ("адрес службы рядом с программами дерева написан через ссылку: служба та же, дерева", service_linked, 0, [],
                       ["не добавлено в git файлов 1: scripts/wall-origin.txt"]),
    "origin-broken": ("файл с адресом службы рядом с программами дерева негоден", broken_origin, 2,
                      ["служба: wall-origin.txt рядом со скриптом негоден"], ["не добавлено в git файлов 1: scripts/wall-origin.txt"]),
    "contour-origin": ("инструменты контура скопированы вместе с чужим адресом службы — названо, стенд годен", contour_origin_from_elsewhere, 0, [],
                       ["программы {box}/.mezosync/scripts службы не находят и ответят кодом 69 — wall-origin.txt написан для каталога"]),
    "contour-no-service": ("в контуре службы нет — названо, стенд годен; в пути пробел", lambda stand: (contour_without_service(stand), SPACE(stand)), 0, [],
                           ["программы {box}/.mezosync/scripts службы не находят и ответят кодом 69 — контур: служба сюда не установлена — нет файла {box}/.mezosync/wall/current.txt → "]),
    "contour-other-service": ("служба контура из других исходников — названо, стенд годен", contour_other_service, 0, [],
                              ["программы {box}/.mezosync/scripts зовут службу из других исходников, чем дерево: {box}/.mezosync/wall/0123456789abcdef/"]),
    "no-contour": ("базы нет, файла путей нет", no_base_no_paths_file, 2,
                   ["контур не найден: базы .mezosync/mezosync.db нет ни в одной папке выше дерева; файла путей нет → "], []),
    "no-contour-env": ("базы нет, и среда не та: готовой команды ещё нет", no_base_no_temp, 2,
                       ["контур не найден: ", "среда: TEMP: не задана"], []),
    "paths-past": ("файл путей ведёт мимо базы", paths_json_past, 2,
                   [f"контур не найден: базы .mezosync/mezosync.db нет ни в одной папке выше дерева; файл путей {PATHS_FILE} называет {{root}}/home, где базы нет"], []),
    "paths-broken": ("файл путей не читается", unreadable_paths_json, 2, ["контур не найден: "], []),
    "no-paths-file": ("база в папке выше есть, файла путей нет: программы без ключа --db её не найдут; в пути пробел и русские буквы",
                      lambda stand: (SPACE(stand), no_paths_file(stand)), 2,
                      [NO_PATHS + "файла путей нет → " + PATHS_FILE], []),
    "paths-file-past": ("база в папке выше есть, файл путей ведёт мимо", paths_file_past, 2,
                        [NO_PATHS + f"файл путей {PATHS_FILE} называет {{root}}/home, где базы нет"], []),
    "paths-other": ("база в папке выше есть, файл путей ведёт в другой контур", paths_file_other, 2,
                    [f"файл путей {PATHS_FILE} ведёт в другой контур, {{root}}/other/.mezosync"], []),
    "paths-prototype-other": ("файл путей ведёт в другой контур только программы vnext/prototype", paths_file_of_prototype_other, 2,
                              [f"файл путей {PATHS_FILE} ведёт в другой контур, {{root}}/other/.mezosync"], []),
    "empty-base": ("файл базы пуст", empty_base, 2, ["контур не найден: база {box}/.mezosync/mezosync.db пуста, 0 байт"], []),
    "pointer": ("на месте базы указатель, самой базы нет", pointer, 2, [UNFIT + "в {box}/.mezosync/mezosync.db только указатель"], []),
    "pointer-with-base": ("в контуре включён отказ чтения мимо службы", pointer_with_base, 2,
                          [UNFIT + "в контуре включён отказ чтения мимо службы"], []),
    "two-bases": ("копия базы легла на место указателя, а база по новому адресу осталась", two_bases, 2,
                  [UNFIT + "баз две: на прежнем месте {box}/.mezosync/mezosync.db и в {box}/.mezosync/wall/base/mezosync.db"], []),
    "two-bases-away": ("то же, а контур назван только файлом путей", two_bases_away, 2, [UNFIT + "баз две: "], []),
    "base-moved": ("база лежит только по новому адресу: включение отказа чтения оборвалось", base_only_moved, 2,
                   [UNFIT + "база цела и лежит в {box}/.mezosync/wall/base/mezosync.db"], []),
    "live-two-bases": ("то же в живом контуре: совета о его базе нет", live_with_two_bases, 2, ["контур {box} — живой"], []),
    "stand-in-contour": ("стенд лежит внутри другого контура: каталогу среды места нет, готовой команды тоже", stand_in_contour, 2,
                         [*(f"среда: {name}: {{place}}{'/bin' if name == PLACES[-1] else ''} — внутри контура {{root}}" for name in PLACES),
                          "готовой команды среды нет: {place} — внутри контура {root}"], []),
    "base-in-tree": ("база лежит в самом дереве", base_in_tree, 2, ["контур {tree} лежит в самом дереве пакета"], ["не добавлено в git"]),
    "base-in-tree-2": ("то же, в подкаталоге дерева", base_in_docs, 2, ["контур {tree}/docs лежит в самом дереве пакета"], ["не добавлено в git"]),
    "container-set": ("MEZO_CONTAINER ведёт в другой контур: контур стенда назван верно, переменная — беда", other_container, 2,
                      ["среда: MEZO_CONTAINER: задана ({root}/other)"], []),
    "away": ("дерево вне контура, путь — файлом: годен, случаи о раскладке названы", away, 0, [], ["дерево лежит не внутри контура"]),
    "ready": ("среда пуста: напечатанная команда ставит её целиком, повторный суд — годен", empty_environment, 2, EMPTY, [NO_BASE]),
    "ready-away": ("то же, когда дерево вне контура", empty_environment_away, 2, EMPTY, ["дерево лежит не внутри контура", NO_BASE]),
    "ready-space": ("то же, когда в пути стенда пробел", lambda stand: (SPACE(stand), empty_environment(stand)), 2, EMPTY, [NO_BASE]),
    "ready-long": ("путь контейнера 144 знака: каталоги готовой команды — не длиннее 150, и она годна", long_box(144), 2, EMPTY, [NO_BASE]),
    "long-stand": ("путь контейнера 145 знаков: каталог bin вышел бы длиннее 150, готовой команды нет", long_box(145), 2,
                   [*EMPTY, "готовой команды среды нет: путь длиной 151 знаков, а годятся не длиннее 150: {box}-t/bin"], [NO_BASE]),
    "live": ("в контуре работали hooks чата — живой", live_contour, 2, ["контур {box} — живой"], []),
    "live-env": ("живой контур со службой из других исходников, и среда не та: команд, которые его касаются, нет", live_and_all_else, 2,
                 ["контур {box} — живой", "среда: TEMP: не задана"], []),
    "not-live": ("каталог меток есть, а hooks не работали — не живой", hooks_never_ran, 0, [], []),
    "older-scripts": ("scripts контура другой версии", older_tools(".mezosync/scripts", "probe_tool.py"), 2,
                      ["инструменты {box}/.mezosync/scripts другой версии, чем дерево: probe_tool.py"], []),
    "older-tools": ("vnext-tools контура другой версии", older_tools("vnext-tools", "bite-probe.py"), 2,
                    ["инструменты {box}/vnext-tools другой версии, чем дерево: bite-probe.py"], []),
    "older-hook": ("другой версии программа из подкаталога", older_tools(".mezosync/scripts", "hooks/probe_hook.py"), 2,
                   ["инструменты {box}/.mezosync/scripts другой версии, чем дерево: hooks/probe_hook.py"], []),
    "tool-missing": ("в scripts контура нет программы дерева", tool_gone(".mezosync/scripts", "probe_tool.py"), 2,
                     ["в {box}/.mezosync/scripts нет программ дерева: probe_tool.py"], []),
    "tools-missing": ("в scripts контура нет четырёх программ дерева", tools_gone, 2,
                      ["в {box}/.mezosync/scripts нет программ дерева: bite-all.py, bite-own.py, bite-twice.py и ещё 1 → "], []),
    "bite-missing": ("в vnext-tools контура нет программы дерева", tool_gone("vnext-tools", "bite-probe.py"), 2,
                     ["в {box}/vnext-tools нет программ дерева: bite-probe.py"], []),
    "bite-in-scripts": ("программа vnext/prototype лежит в scripts контура, как её кладёт обновление", tool_gone("vnext-tools", "bite-probe.py", ".mezosync/scripts"),
                        0, [], []),
    "built": ("контур собран init-group.py: сборщика в нём нет, vnext-tools ещё не скопирован", built_by_init_group, 0, [],
              ["в контуре нет каталога {box}/vnext-tools"]),
    "document-tools": ("каталоги инструментов собраны командами cp из ACCEPTING-A-BRANCH.md", tools_by_document, 0, [], []),
    "older-linked": ("другой версии только программа vnext/prototype в scripts контура", linked_older(), 2,
                     ["инструменты {box}/.mezosync/scripts другой версии, чем дерево: bite-probe.py"], []),
    "older-mixed": ("другой версии программы обоих каталогов дерева, в пути пробел", lambda stand: (linked_older("probe_tool.py")(stand), SPACE(stand)), 2,
                    ["инструменты {box}/.mezosync/scripts другой версии, чем дерево: bite-probe.py, probe_tool.py"], []),
    "older-away": ("другой версии программа, а в пути дерева пробел", older_away, 2,
                   ["инструменты {box}/.mezosync/scripts другой версии, чем дерево: probe_tool.py"], ["дерево лежит не внутри контура"]),
    "other-spelling": ("те же места, названные через ссылку и другим регистром, — не беда", other_spelling, 0, [], []),
    "other-spelling-away": ("то же, когда дерево вне контура", other_spelling_away, 0, [], ["дерево лежит не внутри контура"]),
    "mezosync-linked": ("каталог .mezosync контура — ссылка на другое место", linked_mezosync, 0, [], []),
    "older-second": ("другой версии программа из scripts дерева, лежащая в vnext-tools контура", second_older, 2,
                     ["инструменты {box}/vnext-tools другой версии, чем дерево: probe_tool.py"], []),
    "alien-paths": ("в PYTHONPATH — чужая mezo_paths.py", alien_paths, 0, [], []),
    "home-not-named": ("домашняя папка Windows не названа", no_home_named, 0, [], []),
    "tools-crlf": ("те же инструменты с CRLF и своя программа контура — не беда", crlf_and_foreign_tools, 0, [], []),
    "no-tools": ("каталогов инструментов нет — названо, стенд годен", no_tools, 0, [],
                 ["в контуре нет каталога {box}/.mezosync/scripts", "в контуре нет каталога {box}/vnext-tools"]),
    **{f"no-{name}": (f"{name} не задана", with_env(**{name: None}), 2, [f"среда: {name}: не задана"], []) for name in PLACES},
    "place-missing": ("каталога TEMP нет", with_env(TEMP="{root}/nowhere"), 2, ["среда: TEMP: {root}/nowhere — такого каталога нет"], []),
    "place-odd": ("в имени каталога TEMP знак, которого в UTF-8 нет: суд не падает", with_env(TEMP="{root}/\udcff"), 2,
                  ["среда: TEMP: {root}/? — такого каталога нет"], []),
    "place-file": ("TMP — файл, а не каталог", place_is_file, 2, ["среда: TMP: {root}/file — такого каталога нет"], []),
    "place-relative": ("TMP — путь не от корня", with_env(TMP="box-t"), 2, ["среда: TMP: box-t — путь не от корня"], []),
    "place-in-contour": ("HOME внутри контура", folder_in("box"), 2, ["среда: HOME: {box}/home-here — внутри контура {box}"], []),
    "place-in-tree": ("TMP внутри дерева, лежащего вне контура", in_tree_away, 2, ["среда: TMP: {tree}/vnext/local/t — внутри дерева пакета"],
                      ["дерево лежит не внутри контура"]),
    "bin-in-contour": ("MEZO_STAND_TEST_BIN внутри контура, каталога ещё нет", with_env(MEZO_STAND_TEST_BIN="{box}/bin"), 2,
                       ["среда: MEZO_STAND_TEST_BIN: {box}/bin — внутри контура {box}"], []),
    "machine-home": ("USERPROFILE — домашняя папка машины", with_env(USERPROFILE="{home}"), 2, ["среда: USERPROFILE: {home} — домашняя папка этой машины"], []),
    "machine-temp": ("TEMP — временная папка машины", with_env(TEMP="{machine_temp}"), 2, ["среда: TEMP: {machine_temp} — временная папка этой машины"], []),
    "machine-temp-2": ("TMP — вторая временная папка машины", with_env(TMP="{other_temp}"), 2, ["среда: TMP: {other_temp} — временная папка этой машины"], []),
    "place-linked": ("TEMP — ссылка на временную папку машины", place_linked, 2, ["среда: TEMP: {link} — временная папка этой машины"], []),
    "machine-upper": ("TEMP — временная папка машины другим регистром букв", machine_upper, 2,
                      ["среда: TEMP: {upper} — временная папка этой машины"], []),
    "machine-linked": ("TEMP — временная папка машины, а машина называет её ссылкой", machine_linked, 2,
                       ["среда: TEMP: {machine_temp} — временная папка этой машины"], []),
    "over-tree": ("в папке TMPDIR лежит дерево пакета", with_env(TMPDIR="{root}"), 2, ["среда: TMPDIR: {root} — в этой папке лежит дерево пакета"], []),
    "over-contour": ("в папке TEMP лежит контур стенда, а дерево — в другой", over_contour, 2,
                     ["среда: TEMP: {root}/up — в этой папке лежит контур стенда"], ["дерево лежит не внутри контура"]),
    "over-machine": ("в папке HOME лежит временная папка машины", with_env(HOME="{over_temp}"), 2,
                     ["среда: HOME: {over_temp} — в этой папке лежит временная папка этой машины"], []),
    "place-root": ("TMPDIR — корень диска", disk_root, 2, ["среда: TMPDIR: {up} — корень диска"], []),
    "over-home": ("в папке TMPDIR лежит домашняя папка машины", over_home, 2, ["среда: TMPDIR: {up} — в этой папке лежит домашняя папка этой машины"], []),
    "template-other": ("MEZO_TEMPLATE ведёт в другое дерево", with_env(MEZO_TEMPLATE="{root}"), 2, ["среда: MEZO_TEMPLATE: задана ({root}) и уводит"], []),
    "pack-root-other": ("MEZO_PACK_ROOT ведёт в другое дерево", with_env(MEZO_PACK_ROOT="{root}"), 2, ["среда: MEZO_PACK_ROOT: задана ({root}) и уводит"], []),
    "template-same": ("MEZO_TEMPLATE называет это же дерево", with_env(MEZO_TEMPLATE="{tree}"), 0, [], []),
    "length-150": ("путь ровно 150 знаков — годен", place_of_length(150), 0, [], []),
    "length-151": ("путь 151 знак", place_of_length(151), 2, ["среда: TMPDIR: путь длиной 151 знаков"], []),
    "age-unset": ("MEZO_STAND_MAX_AGE_H не задана", with_env(MEZO_STAND_MAX_AGE_H=None), 2, ["среда: MEZO_STAND_MAX_AGE_H: не задана"], []),
    "age-other": ("MEZO_STAND_MAX_AGE_H не ноль", with_env(MEZO_STAND_MAX_AGE_H="168"), 2, ["среда: MEZO_STAND_MAX_AGE_H: 168"], []),
    "root-unset": ("MEZO_SCRIPTS_ROOT не задана", with_env(MEZO_SCRIPTS_ROOT=None), 2, ["среда: MEZO_SCRIPTS_ROOT: не задана"], []),
    "root-relative": ("MEZO_SCRIPTS_ROOT — путь не от корня: приёмка сменит рабочую папку и уйдёт мимо", with_env(MEZO_SCRIPTS_ROOT="gp/scripts"), 2,
                      ["среда: MEZO_SCRIPTS_ROOT: gp/scripts, а испытываются {tree}/scripts"], []),
    "binary-touched": ("у двоичного файла сменилось одно время — это не правка", binary_touched, 0, [], []),
    "binary-edited": ("двоичный файл изменён — назван", binary_edited, 0, [], ["сверх commit изменено файлов 1: docs/двоичный.bin — вердикт"]),
    "undiffed-touched": ("то же у текста с CRLF в git, который .gitattributes велит не сличать", undiffed_touched, 0, [], []),
    "root-contour": ("MEZO_SCRIPTS_ROOT — каталог контура, а не дерева", with_env(MEZO_SCRIPTS_ROOT="{box}/.mezosync/scripts"), 2,
                     ["среда: MEZO_SCRIPTS_ROOT: {box}/.mezosync/scripts, а испытываются {tree}/scripts"], []),
    "root-prototype": ("MEZO_SCRIPTS_ROOT — vnext/prototype дерева: годен", with_env(MEZO_SCRIPTS_ROOT="{tree}/vnext/prototype"), 0, [], []),
    "base-unset": ("MEZO_LIVE_DB не задана — названо, стенд годен", with_env(MEZO_LIVE_DB=None), 0, [], ["среда: MEZO_LIVE_DB не задана"]),
    "base-other": ("MEZO_LIVE_DB — не база стенда", with_env(MEZO_LIVE_DB="{tree}/scripts/probe_tool.py"), 2,
                   ["среда: MEZO_LIVE_DB: {tree}/scripts/probe_tool.py — не база контура стенда {box}/.mezosync/mezosync.db"], []),
    "base-missing": ("MEZO_LIVE_DB ведёт туда, где файла нет", with_env(MEZO_LIVE_DB="{root}/нет/mezosync.db"), 2,
                     ["среда: MEZO_LIVE_DB: {root}/нет/mezosync.db — не база контура стенда {box}/.mezosync/mezosync.db"], []),
}

# слова сверх строк о беде; кавычки вокруг путей сверяются, только когда названы
SAYS = {
    "good": ["✅ дерево: клон с историей, commit {head}, ветка main", "✅ служба: {tree}/vnext/service/wall-build/", "✅ контур стенда: {box}",
             "✅ среда: шесть мест — вне контуров, {place}", "СТЕНД ГОДЕН"],
    "live": ["СТЕНД НЕГОДЕН: строк с ⛔ — 1; ", " (есть {box}/.mezosync/.hook-state/ran-Stop). ", " → клон и копия базы — в отдельную папку вне этого контура"],
    "live-two-bases": [" → клон и копия базы — в отдельную папку вне этого контура"],
    "stand-in-contour": [" — внутри контура {root} → стенд — в короткую папку вне контуров"],
    "long-stand": ["{box}-t/bin → стенд — в короткую папку вне контуров"],
    "no-commit": [" → клон заново: git clone --branch <ветка> <адрес> <папка>"],
    "origin-broken": [" → уберите {tree}/scripts/wall-origin.txt"],
    "contour-origin": [" → уберите {box}/.mezosync/scripts/wall-origin.txt"],
    "container-set": ["✅ контур стенда: {box}"],
    "no-git": [" → git clone --branch <ветка> <адрес> <папка>"],
    "no-git-program": ["Traceback (most recent call last):", "СТЕНД НЕ ПРОВЕРЕН — сбой самой программы: FileNotFoundError"],
    "shallow": [" → git -C '{tree}' fetch --unshallow"],
    "service-outside": [" → уберите {tree}/scripts/wall-origin.txt"],
    "contour-no-service": [" → python '{tree}/scripts/mezo_wall.py' build --dest '{box}/.mezosync/wall'"],
    "contour-other-service": [" → python {tree}/scripts/mezo_wall.py build --dest {box}/.mezosync/wall"],
    "paths-broken": ["файл путей не читается: {tree}/vnext/local/paths.json"],
    "no-paths-file": ['→ {tree}/vnext/local/paths.json (шаг 3): {{"container": "{box}"}}'],
    "paths-other": ['писали бы туда → {tree}/vnext/local/paths.json (шаг 3): {{"container": "{box}"}}'],
    **{key: [" → стенд соберите заново в пустой папке, база — копией средствами sqlite или свежим контуром (шаг 2)"]
       for key in ("pointer", "pointer-with-base", "two-bases", "base-moved")},
    **{key: [" → cp -r {tree}/scripts/. {box}/.mezosync/scripts\n"] for key in ("older-scripts", "older-hook", "older-away", "tool-missing")},
    **{key: [" → cp -r {tree}/vnext/prototype/. {box}/vnext-tools\n"] for key in ("older-tools", "bite-missing", "built")},
    "no-tools": [" → cp -r {tree}/scripts/. {box}/.mezosync/scripts\n", " → cp -r {tree}/vnext/prototype/. {box}/vnext-tools\n"],
    "older-linked": [" → cp {tree}/vnext/prototype/bite-probe.py {box}/.mezosync/scripts/bite-probe.py\n"],
    "older-second": [" → cp {tree}/scripts/probe_tool.py {box}/vnext-tools/probe_tool.py\n"],
    "older-mixed": [" → cp -r {tree}/scripts/. {box}/.mezosync/scripts && "
                    "cp {tree}/vnext/prototype/bite-probe.py {box}/.mezosync/scripts/bite-probe.py\n"],
    "no-contour": ['{{"container": "<папка, внутри которой лежит .mezosync/mezosync.db>"}}', "{tree}/vnext/local/paths.json"],
    **{key: ["\nГотовая команда среды появится, когда найдётся годный контур."] for key in ("no-contour-env", "live-env")},
    "no-service": ["соберите: python {tree}/scripts/mezo_wall.py build"],
}


# ── Подготовка случаев поломки ──

def edit(new, old=ANSWER, name="scripts/probe_tool.py"):
    return lambda stand: stand.patch(name, old, new)


def by_document(stand, **more):
    """Две команды порядка приёмки: снять поломку, внесённую в дерево, в файл и вернуть дерево."""
    git(stand.tree, "diff", "HEAD", f"--output={stand.root / 'edit.diff'}", **more)
    git(stand.tree, "apply", "-R", str(stand.root / "edit.diff"), **more)


def edit_new_file(stand, **more):
    new_file(stand)
    git(stand.tree, "add", "-N", "docs/новый.md", **more)
    by_document(stand, **more)
    assert not (stand.tree / "docs" / "новый.md").exists()


def edit_by_document(stand):
    """Дерево с CRLF, а git приёмщика настроен на core.autocrlf=input: apply -R возвращает файл с LF, и git status зовёт его изменённым.
    Поломка вторая: после первой, с новым файлом, в индексе осталась его пометка."""
    crlf_tree(stand)
    machine = {"config": ("core.autocrlf=input",)}
    edit_new_file(stand, **machine)
    tool = stand.tree / "scripts" / "probe_tool.py"
    whole = tool.read_bytes()
    tool.write_bytes(whole.replace(ANSWER.encode("utf-8"), '"неверный"'.encode("utf-8")))
    by_document(stand, **machine)
    assert tool.read_bytes() == whole.replace(b"\r\n", b"\n") != whole


def edit_by_document_plain(stand):
    """Дерево с CRLF, а git приёмщика — без core.autocrlf: в правку попали все файлы дерева, и apply -R вернул их с LF. В копии их окончания —
    из правки, и нетронутый файл отличается от своего в дереве одними окончаниями."""
    crlf_tree(stand)
    not_seen_by_git(stand)
    machine = {"config": ("core.autocrlf=false",)}
    tool, bite = stand.tree / "scripts" / "probe_tool.py", stand.tree / "vnext" / "prototype" / "bite-probe.py"
    whole = bite.read_bytes()
    tool.write_bytes(tool.read_bytes().replace(ANSWER.encode("utf-8"), '"неверный"'.encode("utf-8")))
    by_document(stand, **machine)
    assert bite.read_bytes() == whole.replace(b"\r\n", b"\n") != whole


def edit_plain(stand):
    """Правка, снятая git без core.autocrlf с дерева с CRLF: в ней сменились все строки всех файлов дерева, и приёмки тоже."""
    plain_patch(stand, '"неверный"')


def edit_endings_only(stand):
    plain_patch(stand, ANSWER)


def not_seen_by_git(stand):
    for path in stand.tree.rglob("*"):
        if path.is_file() and ".git" not in path.parts:
            os.utime(path, (1, 1))                    # иначе git поверит записанному размеру и времени и в файл не заглянет


def plain_patch(stand, new):
    crlf_tree(stand)
    not_seen_by_git(stand)
    stand.patch("scripts/probe_tool.py", ANSWER, new, plain=True)
    made = (stand.root / "edit.diff").read_bytes()
    assert made.count(b"\r\n") > 5 and b"+++ b/vnext/prototype/bite-probe.py" in made


def edit_gone_file(stand):
    (stand.tree / "docs" / "заметка.md").unlink()
    by_document(stand)


def without_origin(stand):
    git(stand.tree, "remote", "remove", "origin")
    edit("правка", "вторая", "docs/заметка.md")(stand)


def log_blocked(stand):
    """Посреди пробы на месте файла вывода появляется каталог: записать вывод нельзя."""
    edit('"помеха"')(stand)
    stand.env["PROBE_LOG"] = str(stand.root / "edit.after.txt")


OLD_LOG = "вывод прежней пробы\n"


def with_old_logs(change):
    """Рядом с правкой лежат выводы прежней пробы."""
    def both(stand):
        change(stand)
        for when in ("before", "after"):
            stand.write_raw(f"edit.{when}.txt", OLD_LOG)
    return both


def lost_object(stand):
    """В репозитории дерева пропал текст файла: само дерево цело, а клон с него не снять."""
    edit('"неверный"')(stand)
    settled(stand)
    sha = git(stand.tree, "rev-parse", "HEAD:docs/crlf.txt").strip()
    path = stand.tree / ".git" / "objects" / sha[:2] / sha[2:]
    path.chmod(0o600)
    path.unlink()


def edit_odd_name(stand):
    """Правка файла, чьё имя — не UTF-8: такими же будут и слова git о ней."""
    name = b"docs/\xff.txt"
    (stand.root / "edit.diff").write_bytes(b"diff --git a/%b b/%b\n--- a/%b\n+++ b/%b\n@@ -1 +1 @@\n-a\n+b\n" % ((name,) * 4))


def edit_and(prepare, change):
    def both(stand):
        prepare(stand)
        change(stand)
    return both


def refuses_without_edit(stand):
    """Без правки испытуемая программа приёмке не годится, с правкой — годится."""
    stand.patch("scripts/probe_tool.py", '"archived", 3', '"archived", 0')
    git(stand.tree, "apply", str(stand.root / "edit.diff"))
    stand.commit()
    shutil.copy(stand.tree / "scripts" / "probe_tool.py", stand.box / ".mezosync" / "scripts")
    stand.patch("scripts/probe_tool.py", '"archived", 0', '"archived", 3')


def edit_old_text(stand):
    stand.patch("scripts/probe_tool.py", ANSWER, '"иной"')
    text = (stand.root / "edit.diff").read_text(encoding="utf-8")
    stand.write_raw("edit.diff", text.replace("def answer():", "def другая():"))


NOTICED = "ИТОГ: ПОЛОМКУ ЗАМЕТИЛА — без правки приёмка vnext/prototype/bite-probe.py прошла, с правкой провалилась"
LIVE = "⚠️ приёмка ищет программы и в каталогах контура (live_scripts)"
MISSED = "ИТОГ: НЕ ЗАМЕТИЛА — приёмка vnext/prototype/bite-probe.py прошла и с правкой"
OPEN = "ИТОГ: НЕ ДОКАЗАНО — "
MANY = "с правкой:  🔴 случай 37 "
RAN, NOT_RAN, KEPT = True, False, "прежние"        # KEPT — выводы прежней пробы обязаны остаться
# имя: (что проверяет, подготовка, --run, код, слова вывода («!» — таких быть не должно), запускалась ли приёмка)
BREAK_CASES = {
    "noticed": ("поломка замечена; отличаются только строки случая и итога", edit('"неверный"'), "bite-probe.py", 0,
                [NOTICED, "Копия дерева: {box}/check-stand-", "Строк разошлось 3", "концы строк CRLF: False", "без правки: ✅ ① ответ программы верный", "с правкой:  🔴 ① ответ программы неверный: неверный",
                 "без правки: код 0 · {root}/edit.before.txt", "с правкой:  код 1 · {root}/edit.after.txt"], RAN),
    **{f"sign-{sign}": (f"провал случая отмечен знаком «{shown}»", edit(f'"{sign}"'), "bite-probe.py", 0,
                        [NOTICED, f"с правкой:  {shown} ответ программы неверный"], RAN)
       for sign, shown in (("крест", "❌ ①"), ("слово", "① ПРОВАЛ:"), ("латиница", "FAIL ①"))},
    "many": ("разошлось больше строк, чем показывается, и они длинные", edit('"много"'), "bite-probe.py", 0,
             [NOTICED, "Строк разошлось 43, показано 40", MANY + "х" * 288, "!" + MANY + "х" * 289, "!🔴 случай 38 "], RAN),
    "forty": ("разошлось ровно столько строк, сколько показывается", edit('"сорок"'), "bite-probe.py", 0,
              [NOTICED, "Строк разошлось 40", "!показано", MANY], RAN),
    "noticed-crlf": ("то же на дереве с CRLF", edit_and(crlf_tree, edit('"неверный"')), "bite-probe.py", 0, [NOTICED, "Строк разошлось 3", "концы строк CRLF: True"], RAN),
    "only-break": ("названа правка без приёмки", edit('"неверный"'), "", 2, ["--break и --run называются вместе"], NOT_RAN),
    "only-run": ("названа приёмка без правки", nothing, "bite-probe.py", 2, ["--break и --run называются вместе"], NOT_RAN),
    "endings-only": ("в правке сменились только окончания строк", edit_endings_only, "bite-probe.py", 2,
                     [OPEN + "правка ничего не меняет, кроме окончаний строк"], NOT_RAN),
    "crlf-plain": ("дерево с CRLF, правка снята без настройки окончаний строк", edit_plain, "bite-probe.py", 0, [NOTICED, "Строк разошлось 3"], RAN),
    "noticed-away": ("то же, когда дерево вне контура", edit_and(away, edit('"неверный"')), "vnext/prototype/bite-probe.py", 0, [NOTICED], RAN),
    "noticed-document": ("поломка снята в файл командами порядка приёмки, git настроен на core.autocrlf=input", edit_by_document, "bite-probe.py", 0,
                         [NOTICED, "Строк разошлось 3"], RAN),
    "document-plain": ("то же, git без core.autocrlf: в правке все файлы дерева", edit_by_document_plain, "bite-probe.py", 0,
                       [NOTICED, "Строк разошлось 5", "с правкой:  кэш программ выключен: True · каталог: box · концы строк CRLF: True"], RAN),
    "missed": ("правка мимо испытуемого — не заметила", edit("правка", "вторая", "docs/заметка.md"), "bite-probe.py", 1, [MISSED, "Строк разошлось 0", "!" + LIVE], RAN),
    "missed-live": ("не заметила приёмка, которая ищет программы и в контуре, — об этом строка", edit("правка", "вторая", "docs/заметка.md"),
                    "bite-own.py", 1, [LIVE, MISSED.replace("vnext/prototype/bite-probe.py", "scripts/bite-own.py")], RAN),
    "new-file": ("правка добавляет файл", edit_new_file, "bite-probe.py", 1, [MISSED], RAN),
    "gone-file": ("правка удаляет файл", edit_gone_file, "bite-probe.py", 1, [MISSED], RAN),
    "no-origin": ("у дерева нет адреса сервера: нет его и у копии", without_origin, "bite-probe.py --refs", 1,
                  ["с правкой:  ветка сервера: False · адрес:  · commit в истории: 2 · правок: 1", MISSED], RAN),
    "noticed-link": ("испытуемый каталог назван через ссылку — приёмка всё равно берёт его из копии", edit_and(other_spelling, edit('"неверный"')),
                     "bite-probe.py", 0, [NOTICED], RAN),
    "copy": ("копия полна: история, ветки сервера, адрес, сборка, файл путей; кэш выключен, запуск из контура",
             edit("правка", "вторая", "docs/заметка.md"), "bite-probe.py --refs", 1,
             ["с правкой:  ветка сервера: True · адрес: https://example.invalid/pack.git · commit в истории: 2 · правок: 1",
              "кэш программ выключен: True · каталог: box · концы строк CRLF: False", "сборка службы: 1 · файл путей: True", "ключей: 1 · ввод пуст: True"], RAN),
    "key-equals": ("то же ключом вида --ключ=путь", edit('"неверный"'), "bite-probe.py --tool={tree}/scripts/probe_tool.py", 0, [NOTICED], RAN),
    "key-equals-up": ("то же, путь начат с «папка/..»: ключ не пропадает", edit('"неверный"'), "bite-probe.py --tool=docs/../gp/scripts/probe_tool.py", 0,
                      [NOTICED, "программа названа ключом: True"], RAN),
    "key-path": ("путь дерева в ключе приёмки ведёт в копию", edit('"неверный"'), "bite-probe.py --tool {tree}/scripts/probe_tool.py", 0, [NOTICED, "ключей: 2"], RAN),
    "key-name": ("то же ключом вида имя=путь", edit('"неверный"'), "bite-probe.py tool={tree}/scripts/probe_tool.py", 0, [NOTICED], RAN),
    "key-relative": ("путь дерева назван от каталога контура, откуда гонится приёмка", edit('"неверный"'), "bite-probe.py --tool gp/scripts/probe_tool.py", 0,
                     [NOTICED, "ключей: 2"], RAN),
    "env-places": ("пути дерева в MEZO_* ведут в копию, в прочих переменных — нет; знак «=» в пути — просто знак",
                   edit_and(with_env(MEZO_PROBE="{tree}/a=gp", PROBE="{tree}/docs"), edit('"неверный"')), "bite-probe.py", 0,
                   [NOTICED, "\nMEZO_PROBE ведёт в копию: True\nPROBE ведёт в копию: False\n"], RAN),
    "bite-full-path": ("приёмка названа полным путём", edit('"неверный"'), "{tree}/vnext/prototype/bite-probe.py", 0, [NOTICED], RAN),
    "bite-by-link": ("приёмка названа путём через ссылку, а в Windows и другим регистром: гонится всё равно из копии", edit_and(linked_root, edit('"неверный"')),
                     "{link}/box/gp/vnext/prototype/bite-probe.py", 0, [NOTICED], RAN),
    "bite-outside": ("приёмка с тем же именем вне дерева", edit_and(bite_outside, edit('"неверный"')), "{root}/bite-probe.py", 2,
                     [OPEN + "приёмки «{root}/bite-probe.py» в дереве нет"], NOT_RAN),
    "bite-folder": ("вместо приёмки назван каталог", edit('"неверный"'), "vnext/prototype", 2, [OPEN + "приёмки «vnext/prototype» в дереве нет"], NOT_RAN),
    "fails-before": ("приёмка не проходит и без правки", edit('"неверный"'), "bite-probe.py --fail", 2,
                     [OPEN + "и без правки приёмка не прошла (код 1)"], RAN),
    "refused-before": ("отказалась мерить приёмка только без правки", refuses_without_edit, "bite-probe.py", 2,
                       [OPEN + "и без правки приёмка не прошла (код 2)"], RAN),
    "refused-after": ("с правкой приёмка отказалась мерить: показан её вывод, второго прогона нет, вывод прежней пробы убран",
                      edit_and(edit('"нечем"'), lambda stand: stand.write_raw("edit.before.txt", "вывод прежней пробы\n")), "bite-probe.py", 2,
                      [OPEN + "с правкой приёмка не судила (код 2); её строки, задетые правкой: строка 2: в scripts/probe_tool.py было 1, стало 0",
                       "с правкой:  ⛔ НЕ ЗАПУСТИЛАСЬ: мерить нечем", ". Без правки её не гоняли", "!Строк разошлось"], "after"),
    "refused-always": ("приёмка отказалась бы мерить и без правки — об этом сказано", edit("правка", "вторая", "docs/заметка.md"), "bite-probe.py --refuse", 2,
                       [OPEN + "с правкой приёмка не судила (код 2). Без правки её не гоняли; отказ может быть и не от правки — запустите приёмку на дереве без неё"], "after"),
    "exit-three": ("строка о провале есть, а код — третий: не судила", edit('"код 3"'), "bite-probe.py", 2, [OPEN + "с правкой приёмка не судила (код 3)"], "after"),
    "refused-long": ("вывод отказа длинный", edit('"долго"'), "bite-probe.py", 2,
                     [OPEN + "с правкой приёмка не судила (код 2)", "с правкой:  отказ 26 " + "х" * 291 + "\n", "!отказ 27 "], "after"),
    "refused-untouched": ("то же, но слов приёмки правка не задела", edit('"archived", 0', '"archived", 3'), "bite-probe.py", 2,
                          [OPEN + "с правкой приёмка не судила (код 2)", "!её строки"], "after"),
    "partial-after": ("с правкой часть случаев осталась без проверки", edit('"часть"'), "bite-probe.py", 2,
                      [OPEN + "с правкой приёмка принята, но без проверки осталось случаев 1, а без правки — 0"], RAN),
    "partial-more": ("без проверки осталось больше случаев, чем без правки", edit('"две"'), "bite-probe.py --partial", 2,
                     [OPEN + "с правкой приёмка принята, но без проверки осталось случаев 2, а без правки — 1"], RAN),
    "partial-both": ("часть случаев не проверена и без правки — это «прошла»", edit("правка", "вторая", "docs/заметка.md"), "bite-probe.py --partial", 1, [MISSED], RAN),
    "skipped-zero": ("код 0, но случаев пропущено больше", edit('"пропуск"'), "bite-probe.py", 2,
                     [OPEN + "с правкой приёмка принята, но без проверки осталось случаев 2, а без правки — 0"], RAN),
    "partial-phrase": ("часть не проверена, а числа нет", edit('"фраза"'), "bite-probe.py", 2,
                       [OPEN + "с правкой приёмка принята, но без проверки осталось случаев больше, а без правки — 0"], RAN),
    "own-break-not-set": ("приёмка не поставила свою нарочную поломку — это не провал случая", edit('"без поломки"'), "bite-probe.py", 2,
                          [OPEN + "с правкой код 1, но приёмка не поставила свою нарочную поломку, и её провалы ничего не доказывают: " + ("🔴 НЕ ПОСТАВЛЕНА: образец найден 0 раз " + "х" * 300)[:200] + "\n"], RAN),
    "own-break-below": ("то же, когда слова об этом — строкой ниже знака, а за ними итог приёмки", edit('"без поломки под строкой"'), "bite-probe.py", 2,
                        [OPEN + "с правкой код 1, но приёмка не поставила свою нарочную поломку, и её провалы ничего не доказывают: 🔴 ② обратный ход"], RAN),
    "own-break-total": ("то же, а итог приёмки — своими словами", edit('"без поломки и итог"'), "bite-probe.py", 2,
                        [OPEN + "с правкой код 1, но приёмка не поставила свою нарочную поломку, и её провалы ничего не доказывают: 🔴 Л2 обратный ход"], RAN),
    "own-break-beside": ("свою поломку не поставила, а рядом провалился случай", edit('"без поломки и провал"'), "bite-probe.py", 2,
                         [OPEN + "с правкой код 1, но приёмка не поставила свою нарочную поломку, и её провалы ничего не доказывают: 🔴 ② обратный ход"], RAN),
    "own-break-count": ("счёт своих поломок — не провал случая", edit('"счёт поломок"'), "bite-probe.py", 2,
                        [OPEN + "с правкой код 1, но среди разошедшихся строк нет ни одной о провалившемся случае"], RAN),
    "count-beside": ("счёт своих поломок рядом с провалом случая не мешает", edit('"счёт поломок и провал"'), "bite-probe.py", 0, [NOTICED], RAN),
    "moved-line": ("строка со словом FAIL была и без правки, только на другом месте", edit('"перестановка"'), "bite-probe.py", 2,
                   ["с правкой:  легенда: FAIL", OPEN + "с правкой код 1, но среди разошедшихся строк нет ни одной о провалившемся случае"], RAN),
    "zero-count": ("«ПРОВАЛОВ: 0» — не строка о провале", edit('"ноль"'), "bite-probe.py", 2,
                   ["с правкой:  ПРОВАЛОВ: 0", OPEN + "с правкой код 1, но среди разошедшихся строк нет ни одной о провалившемся случае"], RAN),
    "fell-middle": ("упала сама приёмка посреди строки", edit('"посреди"'), "bite-probe.py", 2, [OPEN + "с правкой упала сама приёмка"], RAN),
    "fell-group": ("приёмка упала группой исключений", edit('"группой"'), "bite-probe.py", 2, [OPEN + "с правкой упала сама приёмка"], RAN),
    "fell-colour": ("трассировка приёмки цветная", edit('"цветом"'), "bite-probe.py", 2, [OPEN + "с правкой упала сама приёмка"], RAN),
    "word-not-temp": ("слово из восьми букв после чёрточки — не имя временной папки", edit('"restored"', '"archived"'), "bite-probe.py", 1,
                      [MISSED, "Строк разошлось 2", "с правкой:  каталог bite-restored"], RAN),
    "count-with": ("«3 с ошибкой» — счёт, а не секунды", edit('"archived", 5', '"archived", 3'), "bite-probe.py", 1,
                   [MISSED, "Строк разошлось 2", "случаев 5 с ошибкой"], RAN),
    "field-sample": ("код в поле f-строки — образец", edit("value_of_the_probe_tool + 2", "value_of_the_probe_tool + 1"), "bite-probe.py", 2,
                     [OPEN + "правка задела образцы поломок самой приёмки", "было 1, стало 0 — 'value_of_the_probe_tool + 1'"], NOT_RAN),
    "quotes-sample": ("строка кода вместе с кавычками — образец", edit('"иная строка"', '"строка вместе со своими кавычками"'), "bite-probe.py", 2,
                      [OPEN + "правка задела образцы поломок самой приёмки", "было 1, стало 0 — '\"строка вместе"], NOT_RAN),
    "text-appears": ("правка впервые вносит слова, которые есть в приёмке, — не образец", edit("⛔ НЕ ЗАПУСТИЛАСЬ: мерить нечем", "вторая", "docs/заметка.md"),
                     "bite-probe.py", 1, [MISSED, "!правка задевает"], RAN),
    "fails-and-skips": ("случай провалился, а пропущенных при этом больше — всё равно провал", edit('"провал и пропуск"'), "bite-probe.py", 0, [NOTICED], RAN),
    "document-sample": ("слова документа в кавычках — образец: литералы есть только у программ на Python", edit("иные слова", "слова документа", "docs/образец.md"),
                        "bite-probe.py", 2, [OPEN + "правка задела образцы поломок самой приёмки", "в docs/образец.md было 1, стало 0"], NOT_RAN),
    "silent-one": ("код 1 без строки о провале", edit('"молча"'), "bite-probe.py", 2, [OPEN + "с правкой код 1, но среди разошедшихся строк нет ни одной о провалившемся случае"], RAN),
    "fell": ("упала сама приёмка", edit('"сама"'), "bite-probe.py", 2, [OPEN + "с правкой упала сама приёмка"], RAN),
    "tool-fell": ("трассировка испытуемого внутри провалившегося случая — это провал случая", edit('"внутри"'), "bite-probe.py", 0, [NOTICED], RAN),
    "own-sample": ("правка задела образец поломки самой приёмки; выводы прежней пробы убраны",
                   with_old_logs(edit("def spare(item):  # запасной", "def spare(value):  # запасной")), "bite-probe.py", 2,
                   [OPEN + "правка задела образцы поломок самой приёмки",
                    "строка 5: в scripts/probe_tool.py было 1, стало 0 — 'def spare(value):  # запасной путь испытуемой программы проб' → ",
                    "откажутся мерить: scripts/bite-own.py\n"], NOT_RAN),
    "own-in-scripts": ("то же у приёмки из каталога scripts", edit("def spare(item):  # запасной", "def spare(value):  # запасной"), "scripts/bite-own.py", 2,
                       [OPEN + "правка задела образцы поломок самой приёмки"], NOT_RAN),
    "bytes-sample": ("образец другой приёмки записан байтами", edit("a line for", "plain line for"), "bite-probe.py", 1,
                     ["правка задевает и образцы других приёмок", "vnext/tools/bite-neighbour.py", MISSED], RAN),
    "sample-25": ("строка кода длиной 25 знаков — образец", edit("# грани", "# грань грань грань грань г"), "bite-probe.py", 2,
                  [OPEN + "правка задела образцы поломок самой приёмки", "строка 6: "], NOT_RAN),
    "sample-24": ("строка кода длиной 24 знака — не образец", edit("# кромки", "# кромка кромка кромка кро"), "bite-probe.py", 1, [MISSED], RAN),
    "f-string": ("ожидаемый текст внутри f-строки — не образец", edit("название", "подпись"), "bite-probe.py", 1, [MISSED, "!правка задевает"], RAN),
    "other-sample": ("образец другой приёмки назван, прогон идёт", edit("return item  # строка", "return value  # строка"), "bite-probe.py", 1,
                     ["правка задевает и образцы других приёмок", "vnext/tools/bite-neighbour.py", "!bite-unparsed.py", MISSED], RAN),
    "edits-bite": ("правка меняет саму приёмку", edit("ВЕРНЫЙ", "WANTED = \"верный ", "vnext/prototype/bite-probe.py"), "bite-probe.py", 2,
                   [OPEN + "правка меняет саму приёмку vnext/prototype/bite-probe.py"], NOT_RAN),
    "edits-bite-case": ("то же, а приёмка названа без пути, в Windows — буквами другого регистра", edit("ВЕРНЫЙ", "WANTED = \"верный ", "vnext/prototype/bite-probe.py"),
                        other_case("bite-probe.py"), 2, [OPEN + "правка меняет саму приёмку vnext/prototype/bite-probe.py"], NOT_RAN),
    "edits-service": ("правка меняет исходники службы", edit("другая", "служба", "vnext/service/GordiWall/Program.cs"), "bite-probe.py", 2,
                      [OPEN + "правка меняет исходники службы (vnext/service/GordiWall/Program.cs)"], NOT_RAN),
    "does-not-fit": ("правка не ложится", edit_old_text, "bite-probe.py", 2, [OPEN + "правка на дерево не ложится: код 1: error: patch failed"], NOT_RAN),
    "odd-name": ("в словах git об отказе есть знак не из UTF-8", edit_odd_name, "bite-probe.py", 2, [OPEN + "правка на дерево не ложится: код 1: error: "], NOT_RAN),
    "lost-object": ("клон с дерева не снимается", lost_object, "bite-probe.py", 2, [OPEN + "копия дерева не сделана: код "], NOT_RAN),
    "dirty-tree": ("в дереве правки сверх commit; выводы прежней пробы убраны", edit_and(with_old_logs(edit('"неверный"')), change_file), "bite-probe.py", 2,
                   [OPEN + "в дереве есть правки сверх commit (docs/заметка.md)"], NOT_RAN),
    "untracked-tree": ("в дереве файл не в git", edit_and(edit('"неверный"'), new_file), "bite-probe.py", 2,
                       [OPEN + "в дереве есть правки сверх commit (docs/новый.md)"], NOT_RAN),
    "bad-stand": ("стенд негоден — поломка не ставится, выводы прежней пробы целы", edit_and(with_old_logs(edit('"неверный"')), live_contour), "bite-probe.py", 2,
                  [OPEN + "стенд негоден"], KEPT),
    "bite-backslash": ("путь приёмки в --run — с обратными чертами", edit('"неверный"'), "vnext\\prototype\\bite-probe.py", 0, [NOTICED], RAN),
    "no-bite": ("такой приёмки нет", edit('"неверный"'), "bite-nothing.py --refs", 2, [OPEN + "приёмки «bite-nothing.py» в дереве нет"], NOT_RAN),
    "two-bites": ("приёмок с таким именем несколько", edit('"неверный"'), "bite-twice.py", 2,
                  [OPEN + "«bite-twice.py» — это и vnext/prototype/bite-twice.py и scripts/bite-twice.py и vnext/tools/bite-twice.py и "
                   "vnext/service/acceptance/bite-twice.py: назовите путь"], NOT_RAN),
    "empty-run": ("--run из одного пробела", edit('"неверный"'), " ", 2, [OPEN + "--run пуст: назовите приёмку"], NOT_RAN),
    "open-quote": ("в --run незакрытая кавычка; выводы прежней пробы убраны", with_old_logs(edit('"неверный"')), "bite-probe.py '--x", 2, [OPEN + "--run не разбирается на слова: "], NOT_RAN),
    "log-blocked": ("вывод записать некуда: сбой программы посреди пробы — не «не заметила», копия убрана", log_blocked, "bite-probe.py", 2,
                    [OPEN + "сбой самой программы: "], NOT_RAN),
    "help": ("справка о ключах", with_env(COLUMNS="500"), "", 0,
             ["Годен ли стенд приёмки ветки, и ловит ли приёмка нарочную поломку приёмщика.", "--break ПРАВКА.diff", "нарочная поломка: файл git diff",
              "--run «ПРИЁМКА.py КЛЮЧИ»", "приёмка, которая должна поломку заметить"], NOT_RAN),
    "empty-patch": ("файл правки пуст: её сняли с дерева, где поломки уже не было; выводы прежней пробы убраны",
                    with_old_logs(lambda stand: stand.write_raw("edit.diff", "")), "bite-probe.py", 2,
                    [OPEN + "файл правки {root}/edit.diff пуст: поломки в дереве не было → внесите её и снимите в файл заново"], NOT_RAN),
    "no-patch": ("файла правки нет", nothing, "bite-probe.py", 2, [OPEN + "файла правки {root}/edit.diff нет"], NOT_RAN),
}

# имя: (образец в check-stand.py, замена, случаи, которые обязаны провалиться)
# Разбор вывода и текста: вопросы функциям программы — (способ из ASK, что подать, верный ответ)
ASK = '''import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("check_stand", sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
ways = {"одно": lambda a, b: not m.differences(a, b), "разница": m.differences, "провал": lambda text: bool(m.FAILED_LINE.search(text)),
        "своя поломка": lambda text: bool(m.OWN_BREAK.search(text)), "провалены": m.failed_cases, "ожидаемый текст": lambda value, text: m.is_expected_text(value, text, m.literal_spans(text)),
        "упала": lambda text: m.fell_itself("vnext/prototype/bite-probe.py", text)}
print(json.dumps([ways[way](*args) for way, *args in json.load(sys.stdin)]))
'''
SAMPLE = "проба номер один"
FELL = 'Traceback (most recent call last):\n  File "/x/gp/vnext/prototype/bite-probe.py", line 12, in <module>\nValueError: беда'
TEXT_CASES = {
    "text-changing": ("имена временных папок, часы, длительности и номера процессов — не разница", [("одно", f"было {a} и всё", f"было {b} и всё", True) for a, b in (
        ("bite-ab12cd34", "bite-x9y8z7w6"), ("bite_ab_cdef1", "bite_zz_yxwv2"), ("wall.ab12cd34", "wall.zy98xw76"), ("tmpab12cd34", "tmpx9y8z7w6"),
        ("14:25", "09:07"), ("9:05", "8:16"), ("14:25:07", "13:26:18"), ("14:25:07.123", "14:25:08.4"), ("2026-12-30 14:25", "1999-01-19 13:36"),
        ("2026-12-30T14:25:07", "1999-01-19T13:36:18"), ("30.12 14:25", "19.01 13:36"), ("30.12.2026 14:25", "19.01.1999 13:36"),
        ("20261230-142507", "19990119-233618"), ("2026-12-30-142507", "1999-01-19-233618"), ("5 с.", "7 с."), ("12с.", "34с."), ("5 с ·", "7 с ·"), ("5 с - конец", "7 с - конец"), ("1.5 с.", "22.75 с."),
        ("1,5 с.", "22,75 с."), ("1.2e-05 с.", "3.4e-11 с."), ("3e12 с.", "4e7 с."), ("12 мс", "7 мс"), ("4 сек", "5 сек"), ("4 секунды", "15 секунд"),
        ("7 мин", "8 мин"), ("7 минут", "3 минуты"), ("3 ч", "4 ч"), ("250 ms", "9 ms"), ("9 s", "18 s"), ("pid 5", "pid 61"), ("PID: 5", "PID: 61"), ("pid=5", "pid=61"),
        ("процесс 5", "процесс 61"), ("процесса 5", "процесса 61"), ("ввод процесса 5", "ввод процесса 61"), ("номер потомка: 5", "номер потомка: 61"))]),
    "text-meaning": ("похожее на них — разница", [("одно", f"было {a} и всё", f"было {b} и всё", False) for a, b in (
        ("bite-restored", "bite-archived"), ("bite-abc1234", "bite-abc1235"), ("bite-number123", "bite-number124"), ("bite-ab12cd34e", "bite-ab12cd35e"),
        ("stampab12cd34", "stampab12cd35"), ("commit ab12cd34", "commit ab12cd35"),
        ("2026-12-30", "2026-12-31"), ("порты 5291:53", "порты 5391:53"), ("12:34:56:78", "13:34:56:78"), ("12:34:56:78", "12:34:56:79"), ("счёт 12:345", "счёт 13:345"), ("адрес :25", "адрес :26"), ("id 5", "id 6"),
        ("5 с ошибкой", "3 с ошибкой"), ("5 с  отказом", "3 с  отказом"), ("5 с «отказом»", "3 с «отказом»"), ("Г1 с --full", "Г2 с --full"), ("5 строк", "6 строк"), ("3 числа", "4 числа"), ("5 минусов", "6 минусов"),
        ("5 секций", "6 секций"), ("код 5", "код 6"), ("процессов 5", "процессов 6"), ("код процесса 0", "код процесса 1"), ("5 секун", "6 секун"), ("гомер потомка 5", "гомер потомка 6"), ("код потомка: 0", "код потомка: 1"))]),
    "text-failed": ("проваленный случай — строка со знаком и строки с отступом под ней; итог приёмки и прежняя строка — не случай", [
        ("провалены", "✅ ①", "🔴 ①\n  раз\n   два\n✅ ②\n  три", ["🔴 ①\n  раз\n   два"]), ("провалены", "✅ ①", "  🔴 ①\n    раз\n  ✅ ②", ["  🔴 ①\n    раз"]),
        ("провалены", "✅ ①", "🔴 ①\n🔴 ②\n  раз", ["🔴 ①", "🔴 ②\n  раз"]), *(("провалены", "✅ ①", f"✅ ①\n{line}", []) for line in ("🔴 НЕ ПРИНЯТА — пройдено 1 из 2", "ИТОГ: 🔴 НЕ ПРИНЯТА", "🔴 ИТОГ: ⛔ НЕ ПРИНЯТА", "🔴 ПРИЁМКА «БАЗА» НЕ ПРИНЯТА", "🔴 ИТОГ «ПОЛНЫЙ»: поломок поймано 3 из 4", "🔴 СБОРКА ЦЕЛИКОМ НЕ ПРИНЯТА — дошло случаев 1",
            "случаев 1 из 2 — 🔴 БАЗА НЕ ПРИНЯТА", "❌ ПРОВЕРКА dotnet НЕ ПРИНЯТА", "⛔ ПРОВАЛЕНО И НЕ ПРИНЯТО", "ПРОВАЛЕНО И НЕ ПРИНЯТО", "✅ ② без сверки ПРОВАЛИВАЕТСЯ: строк 3", '🔴 ② в выводе "поломок поймано 3 из 3" нет', "  ✅ ② 🔴 в выводе", "🔴 нарочных поломок поймано 3 из 4", "🔴 Поломок поймано 3 из 4")),
        *(("провалены", "✅ ①", f"✅ ①\n{line}", [line]) for line in ("🔴 ④б сборка сама сказала «НЕ ПРИНЯТА»", "🔴 ② в выводе «🔴 НЕ ПРИНЯТА»", "🔴 ② в выводе «СБОРКА НЕ ПРИНЯТА»",
            "🔴 ② ждали ✅", "🔴 НЕ ПРИНЯЛА ключ", "🔴 «ответ» НЕ ПРИНЯТ", "🔴 «НЕ ПРИНЯТ» — таков ответ", "ПРОВАЛ ② письмо не НЕ ПРИНЯТО", "🔴 ② без знака и НЕ ПРИНЯТ", "🔴 ② поломка поймана чужим случаем", "🔴 ② поломок пойдёт 4", "🔴 ② ВСЕ ПРИНЯТЫ", "🔴 ② сборка — код 1: ⛔ СБОРКА НЕ ПРИНЯТА",
            "🔴 ② в выводе «поломок поймано 3 из 3» нет")),
        ("провалены", "✅ ①", "🔴 ①\n\n  раз\n✅ ②", ["🔴 ①\n\n  раз"]), ("провалены", "✅ ①", "    🔴 ①\n  \n      раз", ["    🔴 ①\n  \n      раз"]),
        ("провалены", "FAIL — провал, 5 с.", "FAIL — провал, 7 с.\n✅ ①", [])]),
    "text-order": ("разошедшиеся строки: поровну — парами, не поровну — сперва все без правки; пустые не в счёт", [
        ("разница", "а\nб\nв", "г\nд\nв", [[False, "а"], [True, "г"], [False, "б"], [True, "д"]]),
        ("разница", "а\nв", "г\nд\nв", [[False, "а"], [True, "г"], [True, "д"]]),
        ("разница", "в\n\nа", "в\nа\n  ", []), ("разница", "в", "в\nа", [[True, "а"]]), ("разница", "а\nв", "в", [[False, "а"]]),
        ("разница", "и\n" * 300, "а\n" + "и\n" * 300, [[True, "а"]])]),
    "text-signs": ("строка о провале и строка о непоставленной поломке самой приёмки", [
        *(("провал", text, True) for text in ("🔴 ①", "❌ ①", "① ПРОВАЛ: ответ", "FAIL ①", "ПРОВАЛОВ: 3", "ПРОВАЛОВ 3")),
        *(("провал", text, False) for text in ("✅ ①", "ПРОВАЛОВ: 0", "ПРОВАЛОВ 0", "прошло", "СКОПИРОВАЛ", "EMAIL", "AFFAIR")),
        *(("своя поломка", f"🔴 {text}", True) for text in (
            "НЕ ПОСТАВЛЕНА", "поломка не поставлена", "не построена", "правка не применилась", "правка не легла", "образец найден 0 раз", "Образец встречается 2 раза",
            "приёмка не поставила поломку", "якорь не найден", "якорь встретился дважды", "образец найти не удалось", "поломка не наложилась", "поломка не собралась", "контур не собрался",
            "служба не ставилась", "Р1 НЕ ЗАПУСТИЛАСЬ — ОБРАТНЫЙ ХОД", "обратный ход не запустился", "поломки не запустились", "образец не лёг", "замена не легла", "ответ не построчный", "код не поставщика", "не поставлено 1", "не поставлено 01", "не поставлена 0 раз")),
        *(("своя поломка", f"🔴 {text}", False) for text in (
            "② ответ неверный", "② найден чужой образец", "② встречный случай: якорь", "② поставлена не та", "поломок 4", "не постарела", "не постриг", "не пример", "вовне поставлена",
            "не лезет", "в образе найден", "якобы найден", "образец на месте", "образец встроен", "образец поднайден", "поломок поймано 3 из 4", "не положена", "не налоговый", "прошло 12 из 18 · не прошло 6 · не поставлено 0", "образец ВСТРЕЧНЫЙ: чужой",
            "не легче", "не легко", "не легитимен", "не поставлено: 0", "не запустил отчёт", "не собрана", "не собрала отчёт", "не ставила меток"))]),
    "text-literals": ("ожидаемый текст стоит только внутри литералов; код, кавычки, поле f-строки — образец", [
        ("ожидаемый текст", value, text, wanted) for value, text, wanted in (
            (SAMPLE, f'x = "{SAMPLE}"', True), (SAMPLE, f"x = 'вот {SAMPLE} весь'", True), (SAMPLE, f'x = 1\ny = """\nв середине {SAMPLE}\n"""\n', True),
            (f'"{SAMPLE}"', f'x = "{SAMPLE}"', False), (f'"{SAMPLE}', f'x = "{SAMPLE}"', False), (f'{SAMPLE}"', f'x = "{SAMPLE}"', False),
            ("plain sample", 'x = rb"plain sample"', True), ('"plain sample', 'x = rb"plain sample"', False), ("y = total + 1", "x = 0\ny = total + 1", False),
            ("y = total + 1", 'y = total + 1\nx = "y = total + 1"', False), ("y = total + 1", 'x = "y = total + 1"\ny = total + 1', False),
            (SAMPLE, f'x = {{1: 2}}\ny = "{SAMPLE}"', True), (SAMPLE, f'x = "целая"\n# {SAMPLE}', False), (SAMPLE, f'x = "{SAMPLE}', False), (SAMPLE, "x = 1", False),
            (SAMPLE, f'x = f"{SAMPLE} {{a}} и {{b}} конец"', True), (SAMPLE, f'x = f"начало {{a}} {SAMPLE} {{b}} конец"', True), (SAMPLE, f'x = f"начало {{a}} и {{b}} {SAMPLE}"', True),
            ("total(a) + 1", 'x = f"начало {total(a) + 1} конец"', False), ("total(a) + 1", 'x = f"начало {a} и {total(a) + 1} конец"', False),
            ("begin {a} end", 'x = f"begin {a} end"', False), ("total(a) + 1", 'x = f"начало {({1: 2}, total(a) + 1)} конец"', False),
            ("total(a) + 1", 'x = f"начало {total(a) + 1:{width}} конец"', False), (SAMPLE, f'x = f"начало {{a:{{width}}}} {SAMPLE}"', True),
            ("total(a) + 1", 'x = f"{{{total(a) + 1}}} конец"', False), (SAMPLE, f'x = f"{{{{{{a}}}}}} {SAMPLE} {{b}}"', True),
            (SAMPLE, f"x = f\"начало {{f'внутри {SAMPLE}'}} конец\"", True), (SAMPLE, f"x = f\"начало {{f'{SAMPLE} {{a}} внутри'}} конец\"", True),
            (SAMPLE, f"x = f\"начало {{f'внутри {{a}} всё'}} {SAMPLE} {{b}} конец\"", True), ("total(a) + 1", "x = f\"начало {f'внутри {total(a) + 1} всё'} конец\"", False),
            ("total(a) + 1", "x = f\"начало {total(a) + 1, f'внутри {b}'} конец\"", False), ("total(a) + 1", 'x = f"{b}}}{total(a) + 1} конец"', False),
            (SAMPLE, f'x = f"начало {{total(a)}} {SAMPLE} {{b}} конец"', True), (SAMPLE, f"x = f\"начало {{ {{f'{{a}} {SAMPLE} {{b}}'}} }} конец\"", True),
            ("y = total + 1", 'y = total + 1\nx = f"начало {a} конец"', False), (SAMPLE, f'x = t"начало {{a}} {SAMPLE} конец"', True))]),
    "text-fell": ("упала сама приёмка — или трассировку напечатал провалившийся случай", [("упала", text, wanted) for text, wanted in (
        (FELL, True), (f"✅ ①\n{FELL}", True), (f"меряю… {FELL}", True), (f"меряю…{FELL}", True), (FELL.replace("  File", "  | File"), True),
        (FELL.replace('"/x', '\x1b[1;35m"/x').replace('py"', 'py"\x1b[0m'), True), (f"🔴 ①\n  {FELL}", False), (f"🔴 ①   {FELL}", False),
        (FELL.replace("bite-probe", "probe_tool"), False), (FELL.replace("<module>", "answer"), False), (FELL.replace("<module>", "<module"), False), ("ValueError: беда", False))]),
}

# имя → (что стоит в программе, что ставит поломка, какие случаи она обязана провалить)
BREAKS = {
    "судит чужой репозиторий": (" or inside.stdout.strip():", ":", ["no-git-inside"]),
    "неполный клон годен": ('.stdout.strip() == "true":', '.stdout.strip() == "yes":', ["shallow"]),
    "окончания строк не узнаются": ('" w/crlf" in line', '" w/none" in line', ["noticed-crlf"]),
    "концы строк, как в git, — тоже перемена": ('line.startswith("i/lf") and ', "", ["noticed"]),
    "правки сверх commit молча": ("    if changed:\n        out.append", "    if False:\n        out.append", ["changed"]),
    "изменённое — по ответу git status": ('tree_git("diff-index", "--numstat", "HEAD").stdout.splitlines()',
                                          '["1\\t1\\t" + row[3:] for row in git("--no-optional-locks", "status", "--porcelain", "-uno").stdout.splitlines()]', ["noticed-document"]),
    "двоичный файл с другим временем — правка": ('if added != "-" or ', "if True or ", ["binary-touched"]),
    "текст с CRLF в git — правка": (' for raw in ((), ("--no-filters",))]', " for raw in ((),)]", ["undiffed-touched"]),
    "контур в самом дереве годен": ("    if container.is_relative_to(TREE):", "    if False:", ["base-in-tree"]),
    "контур в подкаталоге дерева годен": ("    if container.is_relative_to(TREE):", "    if container == TREE:", ["base-in-tree-2"]),
    "ключ со знаком «=» пропал": ("        if inner != path:", "        if inner != path and TREE not in (container / value).resolve().parents:", ["key-equals-up"]),
    "правка двоичного файла не названа": ('if added != "-" or ', 'if added != "-" and ', ["binary-edited"]),
    "git diff вместо diff-index": ('"diff-index", "--numstat"', '"diff", "--numstat"', ["crlf"]),
    "файлы вне git молча": ("    if untracked:\n", "    if False:\n", ["untracked"]),
    "служба вне дерева годна": ("    if TREE not in exe.resolve().parents:", "    if False:", ["service-outside", "service-outside-2"]),
    "служба через ссылку — вне дерева": ("exe.resolve().parents", "exe.parents", ["service-linked"]),
    "служба спрошена только от scripts": ("    for folder in (PROTOTYPE, SCRIPTS):\n        try:", "    for folder in (SCRIPTS,):\n        try:", ["service-outside-2"]),
    "служба спрошена только от prototype": ("    for folder in (PROTOTYPE, SCRIPTS):\n        try:", "    for folder in (PROTOTYPE,):\n        try:", ["service-outside"]),
    "служба контура не спрошена": ("    if not folder.exists():\n        return []\n", "    if True:\n        return []\n", ["contour-no-service", "contour-other-service"]),
    "другая служба контура — молча": ("    if own.parent.name != exe.parent.name:", "    if False:", ["contour-other-service"]),
    "файл путей не судится": (" + judge_paths_file(mezo_paths, container)", "", ["no-paths-file", "paths-file-past", "paths-other"]),
    "файл путей спрошен при MEZO_CONTAINER": ("        with without_container():\n            try:\n                root", "        with contextlib.nullcontext():\n            try:\n                root",
                                              ["container-set"]),
    "файл путей в другой контур годен": ('        if not same_file(str(root), container / ".mezosync"):', "        if False:", ["paths-other"]),
    "каталог .mezosync ссылкой — другой контур": ('        if not same_file(str(root), container / ".mezosync"):', '        if root.resolve() != container / ".mezosync":',
                                                  ["mezosync-linked"]),
    "причина о файле путей не названа": ("где базы нет\" if named.path else named.words", "где базы нет\" if named.path else ''", ["paths-broken"]),
    "указатель годен": ("    if moved or mezo_paths.is_pointer(base):", "    if False:", ["pointer", "pointer-with-base"]),
    "указатель при целой базе годен": ("    if moved or mezo_paths.is_pointer(base):", "    if moved:", ["pointer-with-base"]),
    "пустая база не названа": ("empty = next((p for p in TREE.parents if", "empty = next((p for p in () if", ["empty-base"]),
    "commit не назван": ("commit {head.stdout.strip()}, ветка", "commit , ветка", ["good"]),
    "пишет в папку стенда": ("    for mark, words in lines:\n        print(", "    (TREE.parent / 'след.txt').write_text('')\n    for mark, words in lines:\n        print(", ["good"]),
    "сбой — код 1": ("    except Exception as e:  # noqa", "    except ImportError as e:  # noqa", ["no-git-program", "log-blocked"]),
    "незакрытая кавычка — сбой": ("    except ValueError as e:", "    except ImportError as e:", ["open-quote"]),
    "совет о выгрузке не напечатан": ("нужна история → {CLONE}", "нужна история", ["no-git"]),
    "совет о клоне без commit не напечатан": (" → клон заново: {CLONE}", "", ["no-commit"]),
    "совет о негодном адресе службы не напечатан": ('            fix = drop_origin(mezo_wall, folder)', '            fix = None', ["origin-broken"]),
    "адрес службы у контура — сборка вместо уборки": ("    fix = drop_origin(mezo_wall, folder) or f", "    fix = f", ["contour-origin"]),
    "совет о месте для стенда не напечатан": (" → стенд — в короткую папку вне контуров", "", ["stand-in-contour"]),
    "совет о непригодной базе не напечатан": ("{why} → стенд соберите заново", "{why}, стенд", ["pointer", "pointer-with-base", "two-bases", "base-moved"]),
    "файл путей спрошен только от scripts": ("    for folder in (SCRIPTS, PROTOTYPE):\n        script = folder", "    for folder in (SCRIPTS,):\n        script = folder",
                                             ["paths-prototype-other"]),
    "две базы — «базы нет»": ('                if mezo_paths.astray(folder / ".mezosync"', '                if False and mezo_paths.astray(folder / ".mezosync"',
                             ["two-bases", "two-bases-away", "base-moved", "live-two-bases"]),
    "две базы ищутся только над деревом": ("*([named.path] if named.path else [])", "", ["two-bases-away"]),
    "совет о неполном клоне не напечатан": (" → git -C {at(TREE)} fetch --unshallow", "", ["shallow"]),
    "совет о живом контуре не напечатан": ("→ клон и копия базы — в отдельную папку вне этого контура (шаги 1 и 2)", "", ["live"]),
    "совет о службе вне дерева не напечатан": (" → уберите \"\n", "\"\n", ["service-outside"]),
    "совет о версии инструментов не напечатан": ("{few(other)} → \" + copying(source, folder, here, other)", "{few(other)}\"", ["older-scripts", "older-tools", "older-linked"]),
    "совет о нехватке программ не напечатан": ("{few(absent)} → \" + copying(source, folder, here, absent)", "{few(absent)}\"", ["tool-missing", "bite-missing"]),
    "сборщик контура — нехватка": ("else builder_only()))", "else set()))", ["built"]),
    "каталог копируется внутрь себя": ("cp -r {at(source)}/. {at(folder)}", "cp -r {at(source)} {at(folder)}", ["older-scripts", "older-tools", "no-tools"]),
    "программы второго каталога не названы": ("for name in names if name not in here[source]])", "for name in ()])", ["older-linked", "older-mixed"]),
    "каталог копируется всегда": ("if not names or any(name in here[source] for name in names) else []", "", ["older-linked"]),
    "поимённо — и то, что скопировано с каталогом": ("for name in names if name not in here[source]])", "for name in names])", ["older-scripts", "older-mixed"]),
    "путь в команде без кавычек": ("    return shlex.quote(path.as_posix())", "    return path.as_posix()", ["older-away"]),
    "место сличается по написанию": ("os.path.samefile(a, b)", "os.path.normpath(a) == os.path.normpath(str(b))",
                                     ["other-spelling", "other-spelling-away"]),
    "место сличается по написанию без регистра": ("os.path.samefile(a, b)", "os.path.normcase(os.path.abspath(a)) == os.path.normcase(str(b))",
                                                 ["other-spelling", "other-spelling-away"]),
    "места нет — то же место": ("os.path.samefile(a, b)\n    except OSError:\n        return False", "os.path.samefile(a, b)\n    except OSError:\n        return True",
                                ["base-missing"]),
    "путь не от корня — то же место": ("os.path.isabs(a) and ", "", ["root-relative"]),
    "контур по ссылке — другой": ("container = Path(mezo_paths.container_root(script)).resolve()", "container = Path(mezo_paths.container_root(script))", ["over-contour"]),
    "ссылка в файле путей — другой контур": ('if not same_file(str(root), container / ".mezosync"):', 'if root != container / ".mezosync":', ["other-spelling", "other-spelling-away"]),
    "ссылка на место машины годна": ("    folder = Path(value).resolve()", "    folder = Path(value)", ["place-linked"]),
    "папка над деревом годна": ('{TREE: "дерево пакета", container', "{container", ["over-tree"]),
    "папка над контуром годна": ('container: "контур стенда", ', "", ["over-contour"]),
    "папка над местами машины годна": ("**machine}.items():", "}.items():", ["over-machine"]),
    "служба не ищется": ("            return [(BAD, f\"служба: {e}\" + (f\" → {fix}\" if fix else \"\"))], None", "            return [(GOOD, f\"служба: {e}\")], TREE / 'x'",
                         ["no-service", "other-service", "origin-broken"]),
    "MEZO_CONTAINER не снимается": ('os.environ.pop("MEZO_CONTAINER", None)', 'os.environ.get("MEZO_CONTAINER")', ["container-set"]),
    "советы и о живом контуре": ("return wrong, None ", "return wrong, container ", ["live-env"]),
    "живой контур годен": ("    if mark:", "    if False:", ["live", "live-two-bases"]),
    "метка — любой файл": ('.glob("ran-*")', '.glob("*")', ["not-live"]),
    "дерево вне контура молча": ("    if container not in TREE.parents:\n", "    if False:\n", ["away", "place-in-tree"]),
    "версия инструментов не сличается": ("        if other:\n", "        if False:\n", ["older-scripts", "older-tools", "older-hook"]),
    "подкаталоги инструментов не смотрятся": ('for p in folder.rglob("*.py")', 'for p in folder.glob("*.py")', ["older-hook"]),
    "нехватка программ молча": ("        if absent:\n", "        if False:\n", ["tool-missing", "bite-missing"]),
    "приёмка в scripts контура — беда": ("(set(first) if source == PROTOTYPE else builder_only())", "builder_only()", ["bite-in-scripts"]),
    "программа scripts в другом каталоге — не беда": ("(set(first) if source == PROTOTYPE else builder_only())", "(set(first) | {'probe_tool.py'})", ["tool-missing"]),
    "инструменты сличаются по байтам": ('p.read_bytes().replace(b"\\r\\n", b"\\n") for p in folder', "p.read_bytes() for p in folder", ["tools-crlf"]),
    "чужая программа контура — беда": ("if same[name] and text not in same[name]", "if text not in same[name]", ["tools-crlf"]),
    "нет каталога инструментов — молча": ("            out.append((NOTE, f\"в контуре нет каталога", "            str((NOTE, f\"в контуре нет каталога", ["no-tools"]),
    "каталог среды не проверен на месте": ("    if must_exist and not folder.is_dir():", "    if False:", ["place-missing"]),
    "каталог приёмок обязан быть": ('must_exist=name != "MEZO_STAND_TEST_BIN"', "must_exist=True", ["good"]),
    "путь не от корня годен": ("    if not os.path.isabs(value):", "    if False:", ["place-relative"]),
    "контур выше не ищется": ("    if over is not None:", "    if False:", ["place-in-contour", "bin-in-contour"]),
    "контур ищется только над папкой дальше": ("for p in (folder, *folder.parents) if (p", "for p in folder.parents[1:] if (p", ["place-in-contour", "bin-in-contour"]),
    "дерево пакета годно для среды": ("    if TREE in (folder, *folder.parents):", "    if False:", ["place-in-tree"]),
    "места машины годны": ("    if folder in machine:", "    if False:", ["machine-home", "machine-temp"]),
    "вторая временная папка машины годна": (*(('env.get("SYSTEMROOT", "")', '""') if os.name == "nt" else ('"/var/tmp": "временная папка"', '"/tmp": "временная папка"')),
                                            ["machine-temp-2"]),
    "другое дерево пакета годно": ("        if value and not same_file(value, TREE):", "        if False:", ["template-other", "pack-root-other"]),
    "это же дерево пакета — беда": ("        if value and not same_file(value, TREE):", "        if value:", ["template-same"]),
    "MEZO_PACK_ROOT не судится": ('OTHER_PACK = ("MEZO_TEMPLATE", "MEZO_PACK_ROOT")', 'OTHER_PACK = ("MEZO_TEMPLATE",)', ["pack-root-other"]),
    "предел длины включительно": ("    if len(value) > LONGEST_PLACE:", "    if len(value) >= LONGEST_PLACE:", ["length-150"]),
    "предел длины на один больше": ("LONGEST_PLACE = 150 ", "LONGEST_PLACE = 151 ", ["length-151"]),
    "судится не каждое место": ('PLACES = ("TEMP", "TMP", "TMPDIR",', 'PLACES = ("TEMP", "TMP",', ["no-TMPDIR", "length-151"]),
    "MEZO_CONTAINER не беда": ('    if env.get("MEZO_CONTAINER"):', "    if False:", ["container-set"]),
    "срок уборки не судится": ('    if env.get("MEZO_STAND_MAX_AGE_H") != "0":', "    if False:", ["age-unset", "age-other"]),
    "испытуемый каталог не судится": ("    if not any(same_file(tested, folder)", "    if False and not any(same_file(tested, folder)", ["root-unset", "root-contour"]),
    "второй каталог дерева — беда": ("for folder in (SCRIPTS, PROTOTYPE)):", "for folder in (SCRIPTS,)):", ["root-prototype"]),
    "чужая база годна": ("    if live and base and not same_file(live, base):", "    if False:", ["base-other"]),
    "базы нет — молча": ("    elif not live:\n", "    elif False:\n", ["base-unset"]),
    "негодный стенд — код 0": ("return 0 if good else 2", "return 0", ["no-git", "live", "no-TEMP"]),
    "один ключ из двух": ("    if bool(args.patch) != bool(args.run):", "    if False:", ["only-break", "only-run"]),
    "вывод записан не целиком": ("    log.write_text(text, encoding", "    log.write_text(text[:-1], encoding", ["noticed"]),
    "поломка на негодном стенде": ("        if not good:\n", "        if False:\n", ["bad-stand"]),
    "дерево с правками годно": ("    if changed or untracked:\n        raise", "    if changed:\n        raise", ["untracked-tree"]),
    "правка приёмки годна": ("    if bite in files:", "    if False:", ["edits-bite"]),
    "правка службы годна": ("    if service:\n", "    if False:\n", ["edits-service"]),
    "образцы не сличаются": ("        if own:\n", "        if False:\n", ["own-sample", "sample-25"]),
    "ожидаемый текст — образец": ("code = not is_expected_text(value, before, spans[name])", "code = True", ["noticed", "f-string"]),
    "f-строка — код": ("            elif token.type in f_start:", "            elif token.type in ():", ["f-string"]),
    "поле f-строки — текст": ("opened[-1] = [end, opened[-1][1] - 1]", "opened[-1][1] -= 1", ["field-sample", "text-literals"]),
    "кавычки — часть текста": (".start() + 1, end - 1))", ".start(), end))", ["quotes-sample", "text-literals"]),
    "новые слова — образец": ("                if was and was != now:", "                if was != now:", ["text-appears"]),
    "граница образца 26": ("SHORTEST_SAMPLE = 25 ", "SHORTEST_SAMPLE = 26 ", ["sample-25"]),
    "граница образца 24": ("SHORTEST_SAMPLE = 25 ", "SHORTEST_SAMPLE = 24 ", ["sample-24"]),
    "приёмки vnext/tools не смотрятся": ('(PROTOTYPE, SCRIPTS, TREE / "vnext" / "tools")', "(PROTOTYPE, SCRIPTS)", ["other-sample", "bytes-sample"]),
    "образцы ищутся не у той приёмки": ('for path in bites | {TREE / bite}:', 'for path in bites - {TREE / bite}:', ["own-sample", "own-in-scripts"]),
    "образец байтами не читается": ("            if isinstance(value, bytes):", "            if False:", ["bytes-sample"]),
    "строки делятся не как у Python": ('text.split("\\n"):\n        starts.append(starts[-1] + len(line) + 1)', 'text.splitlines(keepends=True):\n        starts.append(starts[-1] + len(line))', ["noticed", "f-string"]),
    "о каталогах контура молчит": ('        if "live_scripts" in', '        if "нет такого" in', ["missed-live"]),
    "о каталогах контура — всегда": ('        if "live_scripts" in read_text(TREE / bite).lower():', "        if True:", ["missed"]),
    "правка с копии не снята": ('checked(git("apply", "-R", str(patch), cwd=copy)', 'checked(git("status", cwd=copy)', ["noticed"]),
    "вывод прежней пробы остаётся": ("        path.unlink(missing_ok=True)", "        pass", ["refused-after", "empty-patch", "open-quote"]),
    "вывод прежней пробы стёрт на негодном стенде": ('            raise NotProven("стенд негоден")',
        '            Path(args.patch).with_suffix(".after.txt").unlink()\n            raise NotProven("стенд негоден")', ["bad-stand"]),
    "обратные черты в --run не поняты": ('run.replace("\\\\", "/")', "run", ["bite-backslash"]),
    "образец с CRLF не узнан": ('value.replace("\\r\\n", "\\n")         #', "value  #", ["bytes-sample"]),
    "каталог bin готовой команды не меряется": (' or place_fault(f"{folder.as_posix()}/bin", must_exist=False)', "", ["long-stand"]),
    "вывод отказа не показан": ("if line.strip()][:SHOWN_LINES]:", "if line.strip()][:0]:", ["refused-after"]),
    "вывод отказа на строку длиннее": ("if line.strip()][:SHOWN_LINES]:", "if line.strip()][:SHOWN_LINES + 1]:", ["refused-long"]),
    "строки отказа целиком": ('print(f"   с правкой:  {line[:300]}")', 'print(f"   с правкой:  {line}")', ["refused-long"]),
    "среда ведёт в дерево": ('moved(v) if k.startswith("MEZO_") else v', "v", ["noticed", "noticed-away"]),
    "прочие переменные ведут в копию": ('moved(v) if k.startswith("MEZO_") else v', "moved(v)", ["env-places"]),
    "знак «=» делит и простой путь": ("if TREE in (place, *place.parents) else value", 'if "=" not in value and TREE in (place, *place.parents) else value', ["env-places"]),
    "ключ без черточек путём не ведёт": ("if equals and key ==", 'if equals and key.startswith("--") and key ==', ["key-name"]),
    "путь от каталога контура остался в дереве": ("place = (container / value).resolve()", "place = Path(value).resolve() if os.path.isabs(value) else container", ["key-relative"]),
    "адрес сервера с концом строки": ("origin.stdout.strip())", "origin.stdout)", ["copy"]),
    "сбой без трассировки": ("        traceback.print_exc()\n", "", ["no-git-program"]),
    "нехватка программ не по порядку": ("absent = sorted(set(here[source]) - set(found) - (set(first) if source == PROTOTYPE else builder_only()))",
                                      "absent = sorted(set(here[source]) - set(found) - (set(first) if source == PROTOTYPE else builder_only()), reverse=True)", ["tools-missing"]),
    "пустой совет напечатан": ('(f" → {fix}" if fix else "")', 'f" → {fix}"', ["no-service"]),
    "после суда о стенде — пустая строка": ("    if last:\n        print(last)", "    print(last)", ["good"]),
    "пустые строки отказа показаны": ("for line in after.splitlines() if line.strip()][:SHOWN_LINES]", "for line in after.splitlines()][:SHOWN_LINES]", ["refused-long"]),
    "ключи ведут в дерево": ("*map(moved, keys)]", "*keys]", ["key-path", "key-equals"]),
    "путь после «=» ведёт в дерево": ("if equals and key ==", "if False and key ==", ["key-equals", "key-name"]),
    "«=» в имени папки — конец ключа": ("if equals and key == Path(key).name else path", "if equals else path", ["env-places"]),
    "кэш программ включён": ('    env["PYTHONDONTWRITEBYTECODE"] = "1"', '    env.pop("PYTHONDONTWRITEBYTECODE", None)', ["copy"]),
    "запуск не из контура": ("*map(moved, keys)], cwd=container,", "*map(moved, keys)], cwd=copy,", ["copy"]),
    "копия без веток сервера": ('"+refs/remotes/*:refs/remotes/*"', '"HEAD"', ["copy"]),
    "адрес копии — дерево": ('("set-url", "origin", origin.stdout.strip())', '("get-url", "origin")', ["copy"]),
    "копия без сборки": ("    shutil.copytree(exe.parent, target / exe.parent.relative_to(TREE))", "    (target / exe.parent.relative_to(TREE)).mkdir(parents=True)", ["copy"]),
    "нетронутые файлы правки считаются": ("files = [name for name in files if content(TREE / name) != content(copy / name)]", "files = list(files)",
                                         ["crlf-plain", "endings-only"]),
    "окончания строк не приводятся": ('return path.read_bytes().replace(b"\\r\\n", b"\\n") if path.exists()', "return path.read_bytes() if path.exists()", ["document-plain"]),
    "пустая правка годна": ("    if not files:", "    if False:", ["endings-only"]),
    "правка судится с чужими окончаниями строк": ('checked(tree_git("apply"', 'checked(git("apply"', ["noticed-crlf"]),
    "окончания строк копии другие": ('"-c", f"core.autocrlf={crlf}", str(TREE)', '"-c", "core.autocrlf=false", str(TREE)', ["noticed-crlf"]),
    "провал без правки годен": ('        if outcome_before not in ("passed", "partial"):', "        if False:", ["fails-before"]),
    "отказ мерить без правки годен": ('        if outcome_before not in ("passed", "partial"):', '        if outcome_before == "dead":', ["refused-before"]),
    "часть без проверки — не заметила": ('    if outcome_after in ("passed", "partial") and (', "    if False and (",
                                         ["partial-after", "partial-more", "skipped-zero", "partial-phrase"]),
    "больше случаев без проверки — не заметила": ("(skipped_after > skipped_before or ", "(", ["partial-more", "skipped-zero"]),
    "часть без числа — не заметила": (' or (outcome_before, outcome_after) == ("passed", "partial")', "", ["partial-phrase"]),
    "знак провала один": ('re.compile("🔴|❌|ПРОВАЛ(?!ОВ:? 0)|FAIL")', 're.compile("🔴")', ["sign-крест", "sign-слово", "sign-латиница"]),
    "«ПРОВАЛОВ: 0» — провал": ("ПРОВАЛ(?!ОВ:? 0)|FAIL", "ПРОВАЛ|FAIL", ["zero-count", "text-signs"]),
    "отказ поставить свою поломку — провал случая": ("    if not_set:", "    if False:", ["own-break-not-set", "own-break-below", "own-break-total", "own-break-beside"]),
    "провал рядом снимает вопрос о своей поломке": ("next((case for case in fell if OWN_BREAK.search(case)), None)",
                                                   "fell[0] if all(OWN_BREAK.search(case) for case in fell) else None", ["own-break-total", "own-break-beside"]),
    "счёт поломок — проваленный случай": ("НЕ ПРИНЯТ|^([^«]|«[^»]*»)*(?i:поломок пойм)", "НЕ ПРИНЯТ", ["own-break-count", "text-failed"]),
    "счёт с прописной буквы — проваленный случай": ("(?i:поломок пойм)", "поломок пойм", ["text-failed"]),
    "счёт в имени случая — итог": ("|^([^«]|«[^»]*»)*(?i:поломок пойм)", "|(?i:поломок пойм)", ["text-failed"]),
    "имя в «ёлочках» перед счётом — проваленный случай": ("^([^«]|«[^»]*»)*(?i", "^[^«]*(?i", ["text-failed"]),
    "имя в «ёлочках» перед итогом — проваленный случай": ("|«[^»а-яё]*»)*НЕ", ")*НЕ", ["text-failed"]),
    "провал с именем в «ёлочках» — итог": ("«[^»а-яё]*»", "«[^»]*»", ["text-failed"]),
    "второй знак в итоге — проваленный случай": ("([^а-яё«]|", "([^а-яё«🔴❌⛔]|", ["text-failed"]),
    "чужой итог в строке провала — итог": ("|^([^🔴❌⛔«]*[🔴❌⛔])?([^а-яё", "|(^|(?<!«)[🔴❌⛔])([^а-яё", ["text-failed"]),
    "пустая строка кончает провал": (" and lines[k].strip()), len(lines))", "), len(lines))", ["text-failed"]),
    "ноль непоставленных — поломка не поставлена": ("(?!лено:? 0\\b)", "", ["text-signs"]),
    "ноль за двоеточием — поломка не поставлена": ("лено:? 0", "лено 0", ["text-signs"]),
    "«не легче» — поломка не легла": ("(л|\\b)", "", ["text-signs"]),
    "слово «лёг» не узнаётся": ("л[её]г", "лег", ["text-signs"]),
    "встречный образец — встретился": ("встре(?!чн)", "встре", ["text-signs"]),
    "слово «собралась» не узнаётся": ("|собрала?с", "", ["text-signs"]),
    "слово «ставилась» не узнаётся": ("|ставилас|", "|", ["text-signs"]),
    "слово «запустилась» не узнаётся": ("|запустил[аи]?с)", ")", ["text-signs"]),
    "слово «наложилась» не узнаётся": ("|налож|", "|", ["own-break-total", "text-signs"]),
    "прежняя строка о провале — новая": (" and plain_line(line) not in known:", ":", ["moved-line", "text-failed"]),
    "показано на строку больше": ("SHOWN_LINES = 40 ", "SHOWN_LINES = 41 ", ["many", "refused-long"]),
    "длинные строки целиком": ("} {line[:300]}", "} {line}", ["many"]),
    "вывод с правкой не записан": ("    log.write_text(text, encoding", '    log.write_text(text if "before" in log.name else "", encoding', ["noticed"]),
    "копия не рядом": ("dir=TREE.parent))", "dir=None))", ["noticed"]),
    "отказ мерить — провал случая": ('        if outcome_after not in ("passed", "partial") and code_after != 1:', "        if False:", ["refused-after"]),
    "падение приёмки — провал случая": ("    if fell_itself(bite, after):", "    if False:", ["fell"]),
    "падение узнаётся только с начала строки": (r"r'[^ ] ?Traceback", r"r'\nTraceback", ["fell-middle", "fell-group", "text-fell"]),
    "падение группой не узнаётся": (r'last\):\n[ |]+File', r'last\):\n  File', ["fell-group"]),
    "цвет трассировки мешает": (r're.sub(r"\x1b\[[\d;]*m", "", text)', "text", ["fell-colour"]),
    "любая трассировка — падение приёмки": ("return any(Path(step).name == Path(bite).name for step in steps)", "return bool(steps)", ["tool-fell"]),
    "код 1 — уже провал случая": ("    if not fell:", "    if False:", ["silent-one", "own-break-count"]),
    "не заметила — код 0": ("прошла и с правкой\")\n        return 1", "прошла и с правкой\")\n        return 0", ["missed", "sample-24"]),
    "временные имена — разница": ('    line = re.sub(r"([-_.]', '    re.sub(r"([-_.]', ["noticed", "missed"]),
    "слово из восьми букв — временное имя": (r"(?=[a-z_]*\d)[a-z0-9_]{8}", "[a-z0-9_]{8}", ["word-not-temp"]),
    "часы — разница": (r'    line = re.sub(r"(\d{4}-', r'    re.sub(r"(\d{4}-', ["missed"]),
    "часы без секунд — разница": (r"\d{1,2}:\d\d(:\d\d)?(\.\d+)?(?!", r"\d{1,2}:\d\d(:\d\d)(\.\d+)?(?!", ["missed"]),
    "длительность — разница": (r'    line = re.sub(r"\d+([.,]', r'    re.sub(r"\d+([.,]', ["missed"]),
    "предлог «с» — секунды": (r"с(?!\s+(\w|«|--))|", "с|", ["count-with", "text-meaning"]),
    "«с» перед кавычкой — секунды": (r"(\w|«|--)", r"(\w|--)", ["text-meaning"]),
    "«с» перед ключом — секунды": (r"(\w|«|--)", r"(\w|«)", ["text-meaning"]),
    "номер процесса — разница": (r'    return re.sub(r"(?i)(pid', r'    return line or re.sub(r"(?i)(pid', ["missed", "text-changing"]),
    "код процесса — его номер": ("(?<!код )процесса?|номер потомка", "процесса?|потомка", ["text-meaning"]),
    "итог приёмки — проваленный случай": (" and not NOT_FAILED.search(line)", "", ["own-break-count", "text-failed"]),
    "всякое «НЕ ПРИНЯТ» — итог": ("not NOT_FAILED.search(line)", "\"НЕ ПРИНЯТ\" not in line", ["text-failed"]),
    "прошедший случай — провал": (r"^\\s*✅|^(", "^(", ["text-failed"]),
    "строки под знаком провала не читаются": ('out.append("\\n".join(lines[i:end]))', "out.append(line)", ["own-break-below", "text-failed"]),
    "готовая команда без базы": (" MEZO_LIVE_DB={shlex.quote(base)}", "", ["ready", "ready-away"]),
    "готовая команда не снимает MEZO_CONTAINER": ("unset MEZO_CONTAINER {", "unset {", ["ready", "ready-away"]),
    "готовая команда не снимает адрес другого дерева": ("unset MEZO_CONTAINER {' '.join(OTHER_PACK)};", "unset MEZO_CONTAINER;", ["ready", "ready-away"]),
    "готовая команда — не последняя строка": ("        print(last)\n", "        print(last + '\\nконец')\n", ["ready", "ready-away"]),
    "готовая команда ведёт внутрь контура": ("must_exist=False)\n    if fault:", "must_exist=False)\n    if False:",
                                             ["stand-in-contour"]),
    "каталог среды — внутри контура": ('folder = Path(f"{container.as_posix()}-t")', 'folder = Path(f"{container.as_posix()}/t")', ["ready", "ready-away"]),
    "имён показано на одно больше": ("names[:3]", "names[:4]", ["untracked"]),
    "три имени — уже с остатком": ("if len(names) > 3 else", "if len(names) > 2 else", ["changed"]),
    "причина git потеряна": ('else f" ({said(inside)})"', 'else ""', ["no-git"]),
    "причина git у целого репозитория": ('why = "" if inside.returncode == 0 else', 'why =', ["no-git-inside"]),
    "дерево по ссылке — другое": ("TREE = Path(__file__).resolve()", "TREE = Path(os.path.abspath(__file__))", ["other-spelling", "other-spelling-away", "noticed-link"]),
    "испытуемый каталог по ссылке остался в дереве": ("place = (container / value).resolve()", "place = container / value", ["noticed-link"]),
    "правка ищется не от текущей папки": ("try_break(Path(args.patch).resolve()", "try_break(Path(args.patch)", ["noticed"]),
    "ключ приёмки принят за файл дерева": ("place = (container / value).resolve()", "place = (TREE / value).resolve()", ["copy"]),
    "имя приёмки — и ключ": ("find_bite(words), words[1:]", "find_bite(words), words", ["key-path"]),
    "удалённый правкой файл не читается": ('read_text(copy / name) or "")', "read_text(copy / name))", ["gone-file"]),
    "задетые слова — уже образец": ("if name != bite and any(row[4] for row in rows))", "if name != bite)", ["f-string"]),
    "своя приёмка — среди других": ("if name != bite and any(", "if any(", ["own-sample"]),
    "приёмки vnext/tools не ищутся": ('"scripts", "vnext/tools", "vnext/service', '"scripts", "vnext/service', ["two-bites"]),
    "приёмки службы не ищутся": (', "vnext/service/acceptance")', ")", ["two-bites"]),
    "у копии без адреса остался адрес дерева": ('else ("remove", "origin")', 'else ("get-url", "origin")', ["no-origin"]),
    "файл вместо каталога годен": ("must_exist and not folder.is_dir()", "must_exist and not folder.exists()", ["place-file"]),
    "база в команде среды без кавычек": ("MEZO_LIVE_DB={shlex.quote(base)}", "MEZO_LIVE_DB={base}", ["ready-space"]),
    "место в команде среды без кавычек": ("place = shlex.quote(folder.as_posix())", "place = folder.as_posix()", ["ready-space"]),
    "каталог контура в команде без кавычек": ("/. {at(folder)}", "/. {folder.as_posix()}", ["older-mixed"]),
    "дерево в совете без кавычек": ("git -C {at(TREE)} fetch", "git -C {TREE.as_posix()} fetch", ["shallow"]),
    "служба спрошена у контура без программ": ("    if not folder.exists():\n        return []\n", "", ["no-tools"]),
    "корень диска годен": ("    if folder == folder.parent:", "    if False:", ["place-root"]),
    "пустая правка — просто не ложится": ("    if not patch.read_bytes():", "    if False:", ["empty-patch"]),
    "приёмка полным путём — из дерева": ("[place.relative_to(TREE).as_posix() for", '[name if "/" in name else place.relative_to(TREE).as_posix() for', ["bite-full-path", "bite-by-link"]),
    "написание приёмки не раскрыто": ("(TREE / folder / name).resolve()", "TREE / folder / name", ["bite-by-link", *(["edits-bite-case"] if os.name == "nt" else [])]),
    "каталог сойдёт за приёмку": ("if place.is_file() and TREE", "if place.exists() and TREE", ["bite-folder"]),
    "приёмка вне дерева — сбой программы": (" and TREE in place.parents]", "]", ["bite-outside"]),
    "убран один прежний вывод": ("    for path in outputs.values():", '    for path in [outputs["before"]]:', ["own-sample", "dirty-tree"]),
    "второй каталог — всегда vnext/prototype": ("second = next(place for place in here if place != source)", "second = PROTOTYPE", ["older-second"]),
    "домашняя папка в папке среды годна": ('"контур стенда", **machine}', '"контур стенда", **{p: w for p, w in machine.items() if "врем" in w}}', ["over-home"]),
    "чужая mezo_paths главнее своей": ("    sys.path.insert(0, str(SCRIPTS))", "    sys.path.append(str(SCRIPTS))", ["alien-paths"]),
    "отказ git копию не останавливает": ("    if result.returncode != 0:\n        raise", "    if False:\n        raise", ["lost-object", "does-not-fit"]),
    "третий код — провал": ('if outcome_after not in ("passed", "partial") and code_after != 1:', 'if outcome_after not in ("passed", "partial") and code_after == 2:', ["exit-three"]),
    "копия остаётся": ("        mezo_stand.remove_tree(home)", "        pass", ["noticed", "own-sample"]),
}


# ── Прогон ──

def run_text_case(folder: Path, key: str, program: str) -> list:
    """Таблица вопросов функциям программы: отдельный процесс, поэтому бесконечный цикл поломки остановит срок."""
    folder.mkdir()
    path = folder / "check-stand.py"
    path.write_text(program, encoding="utf-8", newline="\n")
    rows = TEXT_CASES[key][1]
    try:
        done = subprocess.run([sys.executable, "-X", "utf8", "-c", ASK, str(path)], input=json.dumps([row[:-1] for row in rows]),
                              capture_output=True, encoding="utf-8", timeout=ANSWER_S)
    except subprocess.TimeoutExpired:
        return [f"программа не ответила за {ANSWER_S} с"]
    if done.returncode != 0:
        return [f"программа не ответила: {done.stderr.strip()[-300:]}"]
    return [f"{row[:-1]} → {got}, а нужно {row[-1]}" for row, got in zip(rows, json.loads(done.stdout), strict=True) if got != row[-1]]


def said_by(stand: Stand, text: str) -> str:
    """Вывод, где каталог случая — «<R>», каким бы путём, коротким или полным, он ни был напечатан. Значения переменных программа печатает
    как есть, и в Windows там обратные черты: они заменены прямыми. Другие обратные черты остаются, и слова случая с ними не сойдутся."""
    for value in {value.encode("utf-8", errors="replace").decode("utf-8") for value in stand.env.values() if ":\\" in value}:
        text = re.sub(r"(?:(?<=[:,] )|(?<=\())" + re.escape(value) + r"(?![\\/\w.~-])", value.replace("\\", "/"), text)
    for name in (stand.root.resolve().as_posix(), stand.root.as_posix()):
        text = text.replace(name, "<R>")
    return text


def expected(stand: Stand, words: str) -> str:
    head = git(stand.tree, "rev-parse", "HEAD").strip() if "{head}" in words else ""
    return said_by(stand, words.format(head=head, **{k: v.as_posix() for k, v in vars(stand).items() if isinstance(v, Path)}))


def snapshot(root: Path) -> dict:
    """Всё, что лежит у случая: дерево, контур, каталоги среды; из .git — индекс, а у текстов — права на файл: их сменила бы уборка копии,
    которая делит эти файлы с деревом. Файлы вывода --break сверяются отдельно. По ссылкам не ходит: ссылка случая ведёт на его же корень."""
    files = []
    for folder, folders, names in os.walk(root):
        folders[:] = [name for name in folders if not os.path.isjunction(os.path.join(folder, name))]      # os.walk считает их папками
        files += [Path(folder, name) for name in names]
    return {p.relative_to(root).as_posix(): p.stat().st_mode if "objects" in p.parts else p.read_bytes() for p in files if p.is_file()
            and (".git" not in p.parts or p.name == "index" or "objects" in p.parts) and p.name not in ("edit.before.txt", "edit.after.txt")}


def launch(stand: Stand, *args) -> tuple:
    """Суд о стенде зовут из контейнера, пробу поломки — из дерева: там относительное имя легко принять за файл дерева. Команда — как в
    документе, без ключа о кодировке; на вводе ждёт чужой текст."""
    program = getattr(stand, "called", stand.tree) / "vnext" / "tools" / "check-stand.py"
    done = subprocess.run([sys.executable, str(program), *args], cwd=stand.tree if args else getattr(stand, "cwd", stand.box),
                          env=stand.env, capture_output=True, input=b"text", timeout=LIMIT_S)
    return done.returncode, said_by(stand, (done.stdout + done.stderr).decode("utf-8", errors="replace").replace("\r\n", "\n"))


def set_environment(stand: Stand, command: str) -> None:
    """Напечатанная команда среды, исполненная словами оболочки: unset, mkdir -p, export."""
    words = shlex.split(command.replace(";", " ; "))
    if words[0] == "unset":
        for name in words[1:words.index(";")]:
            stand.env.pop(name, None)
        words = words[words.index(";") + 1:]
    assert words[:2] == ["mkdir", "-p"] and words[3:5] == ["&&", "export"] and all("=" in word for word in words[5:]), command
    Path(words[2]).mkdir(parents=True)
    stand.env.update(word.split("=", 1) for word in words[5:])


def copy_tools(command: str) -> None:
    """Напечатанная команда копирования, исполненная так, как её исполнит cp."""
    for words in map(shlex.split, command.split(" && ")):
        if words[1] == "-r":
            assert len(words) == 4 and words[2].endswith("/."), command
            shutil.copytree(words[2][:-2], words[3], dirs_exist_ok=True)
        else:
            assert words[0] == "cp" and len(words) == 3, command
            shutil.copy(words[1], words[2])


def judge_lines(stand: Stand, out: str, mark: str, wanted: list) -> list:
    """Строки с этим знаком против ожидаемых начал, одна к одной → чем не сошлось."""
    got = [line[len(mark) + 1:] for line in out.splitlines() if line.startswith(mark + " ")]
    faults = []
    for start in (expected(stand, w) for w in wanted):
        hit = next((line for line in got if line.startswith(start)), None)
        if hit is None:
            faults.append(f"нет строки «{mark} {start}»")
        else:
            got.remove(hit)
    return faults + [f"лишняя строка «{mark} {line}»" for line in got]


def changed_since(before: dict, root: Path) -> list:
    now = snapshot(root)
    return sorted(name for name in before.keys() | now.keys() if before.get(name) != now.get(name))[:5]


def run_stand_case(stand: Stand, key: str) -> list:
    _title, _prepare, code, bad, notes = STAND_CASES[key]
    before = snapshot(stand.root)
    got, out = launch(stand)
    faults = [] if got == code else [f"код {got}, а нужен {code}"]
    faults += judge_lines(stand, out, "⛔", bad) + judge_lines(stand, out, "⚠️", notes)
    faults += [f"нет слов «{words}»" for words in (expected(stand, w) for w in SAYS.get(key, [])) if words not in (out if "'" in words else out.replace("'", ""))]
    faults += [f"изменилось: {name}" for name in changed_since(before, stand.root)]
    faults += [f"в выводе лишнее: {odd!r}" for odd in (" → None", "\n\n") if odd in out]
    faults += [f"обратная черта: {line[:200]}" for line in out.splitlines() if ":\\" in line and not line.startswith("  File ")]
    ready = (out.splitlines() or [""])[-1]
    if ready.startswith("unset ") != (any(w.startswith("среда: ") for w in bad) and key not in ("no-contour-env", "live-env", "stand-in-contour", "long-stand")):
        faults.append(f"последняя строка — «{ready[:80]}»")
    commands = [line.rsplit(" → ", 1)[1] for line in out.splitlines() if " → cp " in line]
    for command in commands:
        copy_tools(command.replace("<R>", stand.root.as_posix()))
    if commands:
        got, again = launch(stand)
        if got != 0 or " → cp " in again:
            faults.append(f"после напечатанных команд копирования код {got}: {again.strip()[-300:]}")
    if key.startswith("ready") and ready.startswith("unset "):
        set_environment(stand, ready.replace("<R>", stand.root.as_posix()))
        got, again = launch(stand)
        if got != 0 or judge_lines(stand, again, "⚠️", [w for w in notes if w != NO_BASE]):
            faults.append(f"после готовой команды код {got}: {again.strip()[-300:]}")
    return faults


def run_break_case(stand: Stand, key: str) -> list:
    _title, _prepare, run, code, words, ran = BREAK_CASES[key]
    before = snapshot(stand.root)
    patch = stand.root / "edit.diff"
    places = {k: v.as_posix() for k, v in vars(stand).items() if isinstance(v, Path)}
    asked = [*(() if key == "only-run" else ("--break", os.path.relpath(patch, stand.tree) if key == "noticed" else str(patch))),
             *(() if key == "only-break" else ("--run", run.format(**places)))]
    got, out = launch(stand, *(["--help"] if key == "help" else asked))
    faults = [] if got == code else [f"код {got}, а нужен {code}"]
    logs = {when: stand.root / f"edit.{when}.txt" for when in ("before", "after")}
    for when, path in logs.items():
        if path.is_file() != (ran in (RAN, KEPT, when)):
            faults.append(f"файл вывода {path.name} {'есть' if path.is_file() else 'не записан'}")
        elif ran == KEPT and path.read_text(encoding="utf-8") != OLD_LOG:
            faults.append(f"вывод прежней пробы {path.name} изменён")
    text = out + (logs["before"].read_text(encoding="utf-8") if logs["before"].is_file() else "")
    if ran is RAN and logs["after"].is_file() and "концы строк CRLF" not in logs["after"].read_text(encoding="utf-8"):
        faults.append("в файле вывода с правкой нет строк приёмки")
    faults += [f"файл вывода {path.name} обрезан" for path in logs.values() if key == "noticed" and path.is_file() and not path.read_bytes().endswith(b"\n")]
    faults += [f"нет слов «{w}»" for w in (expected(stand, w) for w in words if w[0] != "!") if w not in text]
    faults += [f"лишние слова «{w[1:]}»" for w in words if w[0] == "!" and w[1:] in text]
    faults += [f"изменилось: {name}" for name in changed_since(before, stand.root)]
    left = [p.name for p in stand.tree.parent.glob("check-stand-*")]
    return faults + ([f"копия не убрана: {left}"] if left else []) + ([f"вывод: {out.strip()[-600:]}"] if faults else [])


def run_case(root: Path, folder: str, key: str, program: str) -> list:
    """Случай на своей копии стенда с этим текстом программы → чем не сошёлся; пусто — прошёл."""
    if key in TEXT_CASES:
        return run_text_case(root / folder, key, program)
    shutil.copytree(root / "base", root / folder)
    stand = Stand(root / folder)
    stand.paths_json(stand.box)
    try:
        (STAND_CASES.get(key) or BREAK_CASES[key])[1](stand)
        (stand.tree / "vnext" / "tools" / "check-stand.py").write_text(program, encoding="utf-8", newline="\n")
        return run_stand_case(stand, key) if key in STAND_CASES else run_break_case(stand, key)
    except (OSError, AssertionError, RuntimeError, subprocess.TimeoutExpired) as e:
        return [f"случай не поставлен: {type(e).__name__}: {str(e)[:300]}"]


def refusal(root: Path, program: str) -> str | None:
    """Чем приёмке не обойтись; None — мерить можно."""
    if shutil.which("git") is None:
        return "нет git"
    above = next((p for p in root.resolve().parents if (p / ".mezosync" / "mezosync.db").is_file()), None)
    if above is not None:
        return f"временная папка лежит внутри контура {above.as_posix()} — назовите в TEMP и TMP папку вне контуров"
    if len(str(root.resolve())) > LONGEST_ROOT:
        return (f"полный путь каталога приёмки — {len(str(root.resolve()))} знаков, а годится не длиннее {LONGEST_ROOT}: "
                f"назовите в TEMP и TMP папку с путём короче")
    for name, (old, _new, _keys) in BREAKS.items():
        if program.count(old) != 1:
            return f"образец поломки «{name}» стоит в check-stand.py {program.count(old)} раз, а нужен ровно один"
    return None


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    began = time.monotonic()
    only = sys.argv[1:]
    alien = [name for name in only if name not in {**STAND_CASES, **BREAK_CASES, **TEXT_CASES, **BREAKS}]
    if alien:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: нет ни случая, ни поломки с именем {', '.join(alien)}", file=sys.stderr)
        return 2
    program = TARGET.read_text(encoding="utf-8")
    root = mezo_stand.new("bite-stand-").resolve()       # временная папка Windows бывает записана коротким именем: другое написание судят свои случаи
    print(f"приёмка проверки стенда · испытуемый {TARGET.relative_to(PACKAGE).as_posix()} · стенд {root.as_posix()}")
    why = refusal(root, program)
    if why:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {why}", file=sys.stderr)
        return mezo_stand.finish(2)
    build_base(root / "base")
    cases = {**STAND_CASES, **BREAK_CASES, **TEXT_CASES}
    cases = {k: v for k, v in cases.items() if not only or k in only}
    breaks = {k: v for k, v in BREAKS.items() if not only or k in only}
    number = itertools.count(1)     # каталог случая — порядковый номер: длинное имя съедало бы предел длины пути
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        clean = {key: pool.submit(run_case, root, str(next(number)), key, program) for key in cases}
        broken = {name: {key: pool.submit(run_case, root, str(next(number)), key, program.replace(old, new))
                         for key in dict.fromkeys(("good", *keys))} for name, (old, new, keys) in breaks.items()}
        passed = 0
        for key, job in clean.items():
            faults = job.result()
            passed += not faults
            print(f"{'🔴' if faults else '✅'} {key} — {cases[key][0]}" + "".join(f"\n      {f}" for f in faults), flush=True)
        caught = 0
        for name, jobs in broken.items():
            failed = {key for key, job in jobs.items() if job.result()}
            exact = failed == set(breaks[name][2])
            caught += exact
            print(f"{'✅' if exact else '🔴'} поломка «{name}» проваливает {', '.join(breaks[name][2])}"
                  + ("" if exact else f" — а провалила: {', '.join(sorted(failed)) or 'ничего'}"), flush=True)
    accepted = passed == len(cases) and caught == len(breaks)
    print(f"{'✅ ПРИНЯТА' if accepted else '🔴 НЕ ПРИНЯТА'} — случаев пройдено {passed} из {len(cases)} · нарочных поломок поймано "
          f"{caught} из {len(breaks)} · прогон {time.monotonic() - began:.1f} с" + (" · НЕПОЛНЫЙ ПРОГОН: названы имена" if only else ""))
    return mezo_stand.finish(0 if accepted else 1)


if __name__ == "__main__":
    sys.exit(main())
