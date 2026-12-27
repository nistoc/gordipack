# -*- coding: utf-8 -*-
r"""ПРИЁМКА СЛОЁВ ПАМЯТИ: сжатие по слоям, поиск по трём слоям, сверка версии и часа файла —
карточка #781, этап Э2 (критерии ② ③ ④ ⑥); порядок ухода при сжатии — карточка #796.

ЗАЧЕМ. Прежде слой записи памяти не был записан нигде, и «унести старое» значило вырезать
текст рукой. Теперь у записи есть поле слоя (hot · warm · permanent), а работа вокруг него
стоит на трёх инструментах: сжатие (`memory-records.py --сжать`), поиск по всем слоям
(`find-phoenix.py`) и защита записи раздела (`save-phoenix.py`: ожидаемая версия, час файла).
Приёмка судит ИХ ЖЕ запуском на подставной базе, а не чтением кода.

⛔ ЖИВОЙ БАЗЫ НЕ КАСАЕТСЯ. Подставная база — схема живого контура БЕЗ его строк
(mezo_stand.empty_db), роль посажена seed_roles. С живой базы берётся только схема
(переменная MEZO_LIVE_DB, на чтение), и годится ЛЮБАЯ — до шага слоя и после него (карточка #815):
  · база «без слоя» — с этой схемы приёмка СНИМАЕТ то, что заводит шаг слоя: поля, указатель
    и запись журнала шага. Перечень снимаемого берётся из САМОГО файла шага (имена VERSION, TABLE,
    COLUMNS, INDEX — разбором текста, без запуска), а не впечатан сюда. Так выглядит база, на
    которую шаг ещё не наведён. Что снялось на деле — судит случай ⑦-1 запросом к схеме;
  · база «со слоем» — на базу «без слоя» наводится шаг запуском файла шага из ИСПЫТУЕМОГО дерева.
До 23.11 приёмка требовала схему до шага и на живой базе со слоем отвечала кодом 2 — с 17.11
(шаг применён к живой базе) она там не запускалась вовсе.
Каждый вызов инструмента идёт через ОДИН помощник, который ПАДАЕТ, если путь --db лежит вне стенда.

Какую копию испытываем: переменная MEZO_SCRIPTS_ROOT (каталог scripts дерева ИЛИ
vnext/prototype того же дерева) — остальные каталоги выводятся от него. Либо каталог инструментов
контура (.mezosync/scripts) — так зовёт общий прогон набора ядра; тогда инструменты памяти берутся
из каталога самой приёмки (карточка #815). ⚠️ Следствие: установленные в контуре инструменты памяти
(vnext-tools) в этом режиме НЕ испытываются, и строка набора об их редакции ничего не говорит.
Не вышло — код 2 и название нужного каталога.

Исходы: 0 — все случаи прошли · 1 — есть не прошедшие · 2 — не запустилась (нет стенда,
не найден якорь поломки, инструмент не стартовал).

Случаи (РАЗЛИЧАЮЩИЙ — обязан ответить ИНАЧЕ на поломанном инструменте; КОНТРОЛЬ — не даёт
ложной тревоги и не прячет поломку):
  ④-1 … ④-16  сжатие слоя hot (память записей роли); ④-12 — без --section называет разделы
               с текстом и без записей; ④-13 — свежие записи не уходят, пока есть старше, запись
               без часа уходит раньше них; ④-14 — два раздела с противоположным направлением
               времени, в обоих первым уходит старое; ④-15 — свежие сами больше порога: уходят все
               несвежие, свежие остаются, код 3; ④-16 — записи без часа, появившиеся в слое сегодня
               и вчера, свежие
  ⑥-1 … ⑥-6    поиск по трём слоям одним вызовом; ⑥-6 — запрос из трёх слов, которые вместе
               не встречаются (ступень частичного совпадения), с --layer warm
  ⑦-1          подставные базы: «без слоя» на деле без полей, указателя и записи журнала шага,
               «со слоем» — со всеми (карточка #815); и с «без слоя» снято ТОЛЬКО заведённое шагом —
               сличением со схемой источника: журнал, объекты схемы и поля те же минус заведённое шагом
  ⑧-1          проверка «инструменты стартуют» (справка каждого) даёт один исход, код 0, при трёх
               состояниях MEZO_CONTAINER у вызывающего: снята · контейнер самого стенда · посторонний
               пустой каталог (карточка 837); состояния случай ставит сам и возвращает прежнее
  ②-1, ②-2     запись раздела с устаревшей и со свежей ожидаемой версией
  ③-1, ③-2     файл старше последней записи раздела и свежий файл
Поломки строит сама приёмка заменой текста в КОПИИ инструмента; якорь обязан найтись РОВНО
один раз, иначе код 2. Перед каждой — случай «поломанная копия ЗАПУСТИЛАСЬ» (числа, а не падение):
  П1 снята сверка ожидаемой версии ... не проходит ②-1; проходят ③-1, ④-1, ⑥-1
  П2 не сверяется час файла .......... не проходит ③-1; проходит ②-1
  П3 у поиска отнят один слой ........ не проходит ⑥-1; проходит ②-1
  П4 сжатие печатает, но не пишет .... не проходит ④-1; проходит ⑥-1
  П5 у ступени частичного совпадения
     снят отбор по слою .............. не проходит ⑥-6; проходят ⑥-1, ②-1
  П6 свежих записей нет вовсе ........ не проходит ④-13; проходят ④-14, ④-10, ④-1
  П7 порядок ухода не видит, куда
     идёт время в разделе ............ не проходит ④-14; проходят ④-13, ④-10, ④-1
  П8 свежие уходят последними,
     а не никогда .................... не проходит ④-15; проходят ④-13, ④-16, ④-1
  П9 свежесть записи без часа по
     появлению не судится ............ не проходит ④-16; проходят ④-15, ④-13, ④-1
  П10 запись без часа свежая, только
     если появилась сегодня .......... не проходит ④-16; проходят ④-15, ④-13, ④-1
  П11 построитель базы «без слоя»
     оставляет поле layer ............ не проходят ⑦-1, ④-8, ⑥-5 (все, кто судит на базе без слоя);
                                       проходят ④-1, ⑥-1. Это поломка САМОЙ приёмки, а не копии
                                       инструмента: база «без слоя» подменяется на время прогона
  П12 построитель снимает записи
     журнала ВСЕХ шагов .............. не проходит ⑦-1; проходят ④-8, ⑥-5, ④-1, ⑥-1
  П13 построитель снимает лишний
     указатель ....................... не проходит ⑦-1; проходят ④-1, ⑥-1
  П14 построитель снимает лишнее поле  не проходит ⑦-1; проходят ④-1, ⑥-1
     П12…П14 — тоже поломки самой приёмки, по одной на каждую часть сличения с источником
  П15 проверке старта возвращена среда
     вызывающего вместо среды стенда .. не проходит ⑧-1 (по состоянию «снята»). Поломка САМОЙ
                                       приёмки (подменена её функция запуска). Под ней при «постороннем
                                       пустом каталоге» проверка проходит молча — печатается как сведение

Зовут так:
    MEZO_SCRIPTS_ROOT=<дерево>/scripts MEZO_LIVE_DB=<живая база, схема> \
        MEZO_CONTAINER=<каталог контура> \
        python -u -X utf8 <дерево>/vnext/prototype/bite-memory-layers.py
MEZO_CONTAINER нужна, когда дерево лежит вне контура (клон): без неё инструменты отвечают
«контейнер группы НЕ НАЙДЕН», и приёмка честно кончается кодом 2.
"""
import ast
import contextlib
import hashlib
import itertools
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_stand    # noqa: E402
import mezo_target   # noqa: E402

ROLE = "PROTO"
OTHER_HAND = "COORD"
LAYER_STEP = "20261115-phoenix-records-layer.py"
SAFE_ENV = {"PYTHONIOENCODING": "utf-8"}

# ── якоря нарочных поломок: текст КОПИИ инструмента, должен встретиться РОВНО один раз ──────
BREAKS = {
    "П1": ("save-phoenix.py",
           "        refusal = expected_version_refusal(conn, role, args.section, args.expect_version, prev_body)",
           "        refusal = None"),
    "П2": ("save-phoenix.py",
           "    if args.file:\n        verdict = file_time_question(args.file, conn, role, args.section, body)",
           "    if False:\n        verdict = file_time_question(args.file, conn, role, args.section, body)"),
    "П3": ("find-phoenix.py",
           "    return conn.named(\"memory-search\", words=match_query, role=role, section=section, revoked=revoked_only, layer=layer,\n"
           "                      limit=limit).fetchall()",
           "    return [row for row in conn.named(\"memory-search\", words=match_query, role=role, section=section, revoked=revoked_only,\n"
           "                                      layer=layer, limit=limit) if row[-1] != 'permanent']"),
    "П4": ("memory-records.py",
           "    elif plan:\n",
           "    elif False:\n"),
    # у ступени частичного совпадения (_fetch_records_or) снят отбор по слою; якорь уникален за счёт cap
    "П5": ("find-phoenix.py",
           "candidates = _fetch_records(conn, role, or_query, args.section, args.revoked, cap, args.layer)",
           "candidates = _fetch_records(conn, role, or_query, args.section, args.revoked, cap)"),
    # карточка #796: свежих записей нет вовсе — ни по часу, ни по появлению
    "П6": ("memory-records.py",
           "def is_fresh(row, edge):\n",
           "def is_fresh(row, edge):\n    return False\n\n\ndef _was_is_fresh(row, edge):\n"),
    # карточка #796: при равном часе всегда уходит нижняя, куда бы ни шло время в разделе
    "П7": ("memory-records.py",
           "    step = 1 if direction == \"свежее снизу\" else -1",
           "    step = -1"),
    # карточка #796: свежие уходят последними, а не никогда (первая редакция этой карточки)
    "П8": ("memory-records.py",
           "        movable = order if fresh else order[:-1]",
           "        movable = (order + [(r, \"свежая\") for r in fresh])[:-1]"),
    # карточка #796: свежесть записи без часа по её появлению в слое не судится
    "П9": ("memory-records.py",
           "    seen = _day(row[6])\n    return bool(seen and seen >= edge)",
           "    return False"),
    # карточка #796, замечание Н1 COORD: запись без часа свежая, только если появилась сегодня, а не
    # «сегодня и вчера» (это её поломка К8; до случая №5 в ④-16 её не ловил никто)
    "П10": ("memory-records.py",
            "    return bool(seen and seen >= edge)",
            "    return bool(seen and seen > edge)"),
}

print(f"⚖️ испытуется: {mezo_target.label()}")


HERE = Path(__file__).resolve().parent


def locate_halves():
    """Две половины испытуемого: каталог scripts (save-phoenix.py, find-phoenix.py, шаг слоя) и каталог
    инструментов памяти (memory-records.py, memory-archive.py, guard-phoenix-volume.py).
      · дерево пакета — MEZO_SCRIPTS_ROOT указывает на его scripts или vnext/prototype: обе половины
        из ОДНОГО дерева;
      · каталог инструментов контура — так приёмки зовёт общий прогон набора ядра (bite-all.py
        --set core, по умолчанию --target live): MEZO_SCRIPTS_ROOT = <контур>/.mezosync/scripts, рядом
        с ним vnext/prototype нет. Тогда инструменты памяти берутся из каталога САМОЙ приёмки — как
        у соседних приёмок набора (bite-memory-records.py). До карточки #815 приёмка здесь отвечала
        кодом 2, и общий прогон показал бы её «не запустилась»."""
    root = mezo_target.scripts_root()
    for base in (root, root.parent, root.parent.parent):
        if (base / "scripts" / "save-phoenix.py").is_file() and \
                (base / "vnext" / "prototype" / "memory-records.py").is_file():
            return base / "scripts", base / "vnext" / "prototype", f"дерево пакета {base.as_posix()}", False
    if (root / "save-phoenix.py").is_file() and (HERE / "memory-records.py").is_file():
        return root, HERE, (f"каталог инструментов {root.as_posix()} · инструменты памяти — "
                            f"из каталога приёмки {HERE.as_posix()}"), True
    print(f"⛔ НЕ ЗАПУСТИЛАСЬ: от MEZO_SCRIPTS_ROOT={root.as_posix()} не нашлось ни дерева пакета, ни каталога")
    print("   инструментов. Нужен каталог scripts либо vnext/prototype дерева, где рядом лежат")
    print("   scripts/save-phoenix.py и vnext/prototype/memory-records.py, либо каталог, где лежит")
    print("   save-phoenix.py, а memory-records.py — рядом с этой приёмкой.")
    print("   Это НЕ «сломано» и НЕ «в порядке»: испытывать нечего.")
    sys.exit(mezo_stand.finish(2))


SCRIPTS, MEMORY_TOOLS, HALVES, CONTOUR = locate_halves()
print(f"   половины испытуемого: {HALVES}")


def tool_paths(scripts, memory_tools):
    """(инструменты, файл шага слоя, проверка объёма) — от двух половин испытуемого."""
    tools = {
        "save": scripts / "save-phoenix.py",
        "find": scripts / "find-phoenix.py",
        "records": memory_tools / "memory-records.py",
    }
    return tools, scripts / "migrations" / LAYER_STEP, memory_tools / "guard-phoenix-volume.py"


TOOLS, MIGRATION, GUARD = tool_paths(SCRIPTS, MEMORY_TOOLS)
for _p in list(TOOLS.values()) + [MIGRATION, GUARD]:
    if not _p.is_file():
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в дереве нет {_p.as_posix()} — испытывать нечего.")
        sys.exit(mezo_stand.finish(2))


def step_declaration(path):
    """Что заводит шаг слоя — из САМОГО файла шага: имена VERSION, TABLE, COLUMNS, INDEX, разбором текста.

    Шаг не запускается. Перечень снимаемого не впечатан в приёмку (карточка #815): поменяет шаг свои
    поля — база «без слоя» снимет ровно то, что он заводит теперь.
    """
    names = {"VERSION", "TABLE", "COLUMNS", "INDEX"}
    found = {}
    for node in ast.parse(Path(path).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and \
                isinstance(node.targets[0], ast.Name) and node.targets[0].id in names:
            try:
                found[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                pass
    missing = sorted(names - set(found))
    if missing:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в файле шага {Path(path).name} не нашлись имена {', '.join(missing)} — "
              "что снимать с базы «без слоя», узнать неоткуда.")
        sys.exit(mezo_stand.finish(2))
    found["COLUMNS"] = tuple(found["COLUMNS"])
    return found


STEP = step_declaration(MIGRATION)
SOURCE = {}    # что из заведённого шагом было в схеме источника (MEZO_LIVE_DB) — для печати

STAND = mezo_stand.new("bite-memory-layers")
STAND_REAL = STAND.resolve()
COUNTER = itertools.count(1)

def lay_tree(tree):
    """Разложить испытуемое деревом пакета в каталог на стенде: scripts и рядом vnext/prototype с
    инструментами памяти. Память пишет служба: дерево получает адрес той же службы, что у испытуемого места;
    её нет — отказ мерить, код 2. Вернёт (scripts, инструменты памяти) копии."""
    shutil.copytree(SCRIPTS, tree / "scripts", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    why = mezo_stand.give_service(SCRIPTS, tree / "scripts")
    if why:
        mezo_stand.refuse(f"⛔ НЕ ЗАПУСТИЛАСЬ: память ролей пишет служба, а копии инструментов её не дать — {why}")
    for name in ("memory-records.py", "memory-archive.py", "guard-phoenix-volume.py"):
        mezo_stand.copy_tool(MEMORY_TOOLS / name, tree / "vnext" / "prototype")
    return tree / "scripts", tree / "vnext" / "prototype"


if CONTOUR:
    # Каталог инструментов контура испытывается КОПИЕЙ, разложенной на стенде деревом пакета.
    # Почему не на месте: приёмка зовёт инструменты со средой стенда, и корнем контура у них
    # становится стенд. find-phoenix.py ищет memory-archive.py от этого корня (vnext-tools), рядом
    # с собой или в соседнем vnext/prototype — на месте не находил ни там, ни там и падал на загрузке:
    # замер 23.11 ≈19:00 UTC, общий прогон набора ядра — все шесть случаев ⑥ с кодом 1.
    # В дереве на стенде инструменты памяти лежат в соседнем vnext/prototype — как в клоне пакета.
    SCRIPTS, MEMORY_TOOLS = lay_tree(STAND / "tree")
    TOOLS, MIGRATION, GUARD = tool_paths(SCRIPTS, MEMORY_TOOLS)
    print("   стенд: каталог инструментов скопирован на стенд деревом пакета, рядом — инструменты памяти")


def stand_container(db=None):
    """ЕДИНЫЙ выбор контейнера для ЛЮБОГО запуска испытуемого: инструмента памяти, шага схемы, справки.

    Карточка 837: проверка «инструменты стартуют» запускала их со средой ВЫЗЫВАЮЩЕГО. Без MEZO_CONTAINER
    инструмент не находил контейнер над деревом на стенде и отвечал кодом 1 (приёмка «не запустилась»);
    с чужим MEZO_CONTAINER проверка молча проходила с чужим контейнером. Теперь контейнер всегда внутри
    стенда: для вызова с базой — каталог на два уровня выше базы, для вызова без базы (справка) — сам стенд.
    Базу вне стенда эта функция не принимает — так же, как и прежний вход call().
    Среду оба входа (call и run_plain) строят из него сами, вызовом mezo_stand.stand_env на месте запуска:
    так закреплённую среду видит и проверка check-acceptance-env.py, судящая текст вызова.
    """
    if db is None:
        return STAND_REAL
    db_real = Path(db).resolve()
    if not db_real.is_relative_to(STAND_REAL):
        raise AssertionError(f"вызов вне стенда: --db {db_real} лежит не внутри {STAND_REAL}")
    return db_real.parent.parent


def call(tool, db, *args, role=ROLE, hand=ROLE, timeout=180):
    """ЕДИНСТВЕННЫЙ вход в испытуемые инструменты. Падает, если база не внутри стенда."""
    db_real = Path(db).resolve()
    r = subprocess.run([sys.executable, "-u", "-X", "utf8", str(tool), "--db", str(db_real),
                        "--role", role, *[str(a) for a in args]],
                       capture_output=True, text=True, encoding="utf-8", timeout=timeout,
                       env=mezo_stand.stand_env(stand_container(db_real), MEZO_ROLE=hand, **SAFE_ENV))
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def run_plain(*cmd, db=None, env=None):
    """Запуск шага схемы или справки инструмента (не случай): среда — стенда, контейнер из stand_container.

    db — база, с которой идёт вызов (обязана лежать в стенде); без неё контейнер — сам стенд.
    env — ТОЛЬКО для нарочной поломки П15: подмена среды стенда средой вызывающего.
    """
    r = subprocess.run([sys.executable, "-u", "-X", "utf8", *[str(c) for c in cmd]],
                       capture_output=True, text=True, encoding="utf-8", timeout=180,
                       env=env if env is not None else mezo_stand.stand_env(stand_container(db), **SAFE_ENV))
    return r.returncode, (r.stdout or "") + (r.stderr or "")


# ── подставные базы ─────────────────────────────────────────────────────────────────────────
def build_templates():
    live = Path(os.environ["MEZO_LIVE_DB"]) if os.environ.get("MEZO_LIVE_DB") else \
        mezo_target.scripts_root().parent / "mezosync.db"
    if not live.exists():
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: схему подставной базы брать неоткуда — нет {live}")
        print("   Это НЕ «сломано» и НЕ «в порядке»: испытывать нечего. Назови MEZO_LIVE_DB.")
        sys.exit(mezo_stand.finish(2))
    tdir = STAND / "templates"
    (tdir / "plain").mkdir(parents=True)
    plain = tdir / "plain" / "mezosync.db"
    mezo_stand.empty_db(live, plain)
    mezo_stand.seed_roles(plain, [ROLE])
    SOURCE.update(zip(("cols", "index", "journal"), layer_objects(plain, STEP)))
    SOURCE["shape"] = schema_shape(plain)    # с чем случай ⑦-1 сличает базу «без слоя»
    try:
        strip_layer(plain, STEP)
    except sqlite3.Error as e:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: снять поля шага слоя со схемы источника не вышло: {e}")
        sys.exit(mezo_stand.finish(2))
    # чистоту базы «без слоя» здесь НЕ проверяем: её судит случай ⑦-1 — иначе поломка П11
    # построителя упиралась бы в отказ, а не в случаи, и обратный ход ничего бы не доказал
    layered = tdir / "layered" / "mezosync.db"
    layered.parent.mkdir(parents=True)
    shutil.copy2(plain, layered)
    code, out = run_plain(MIGRATION, "--db", layered, db=layered)
    cols, index, _journal = layer_objects(layered, STEP)
    if code != 0 or tuple(cols) != STEP["COLUMNS"] or not index:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: шаг схемы слоя на подставной базе не навёлся (код {code}):\n{out}")
        sys.exit(mezo_stand.finish(2))
    return {"plain": plain, "layered": layered}


def layer_objects(db, step):
    """Что из заведённого шагом есть в базе — ЗАПРОСОМ к её схеме: (поля, указатель есть, запись журнала есть)."""
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        have = {r[1] for r in c.execute(f"PRAGMA table_info({step['TABLE']})")}
        cols = [x for x in step["COLUMNS"] if x in have]
        index = c.execute("SELECT 1 FROM sqlite_master WHERE type='index' AND name=?",
                          (step["INDEX"],)).fetchone() is not None
        journal = False
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone():
            journal = c.execute("SELECT 1 FROM schema_migrations WHERE version=?",
                                (step["VERSION"],)).fetchone() is not None
    return cols, index, journal


def strip_layer(db, step, keep=()):
    """Снять с базы заведённое шагом слоя: указатель, поля (в обратном порядке), запись журнала шага.

    Чего нет — того и не снимает: на схеме до шага это ничего не меняет. keep — поля, которые
    НЕ снимать; нужен только нарочной поломке П11 построителя.
    """
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        c.execute(f"DROP INDEX IF EXISTS {step['INDEX']}")
        have = {r[1] for r in c.execute(f"PRAGMA table_info({step['TABLE']})")}
        for col in reversed(step["COLUMNS"]):
            if col in have and col not in keep:
                c.execute(f"ALTER TABLE {step['TABLE']} DROP COLUMN {col}")
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone():
            c.execute("DELETE FROM schema_migrations WHERE version=?", (step["VERSION"],))
        c.commit()


def schema_shape(db):
    """Вид схемы для сличения с источником: записи журнала шагов, объекты схемы (вид, имя), поля всех таблиц.

    Множествами, а не списками: порядок полей после снятия и наведения шага может стать другим, а судим
    мы состав — что снято и что осталось (замечание Н1 приёмки COORD по карточке #815).
    """
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        objects = set(c.execute("SELECT type, name FROM sqlite_master"))
        fields = set()
        for kind, name in objects:
            if kind == "table":
                fields |= {(name, r[1]) for r in c.execute(f'PRAGMA table_info("{name}")')}
        journal = set()
        if ("table", "schema_migrations") in objects:
            journal = {r[0] for r in c.execute("SELECT version FROM schema_migrations")}
    return {"journal": journal, "objects": objects, "fields": fields}


def expected_plain():
    """Какой обязана быть база «без слоя»: схема источника минус заведённое шагом — и ничего сверх того."""
    src = SOURCE["shape"]
    return {"journal": src["journal"] - {STEP["VERSION"]},
            "objects": src["objects"] - {("index", STEP["INDEX"])},
            "fields": src["fields"] - {(STEP["TABLE"], col) for col in STEP["COLUMNS"]}}


SHAPE_PARTS = (("journal", "записей журнала", str),
               ("objects", "объектов схемы", lambda x: f"{x[0]} {x[1]}"),
               ("fields", "полей", lambda x: f"{x[0]}.{x[1]}"))


def shape_diff(got, want):
    """Расхождения базы с ожидаемым видом словами: что снято сверх шага и что осталось или прибавилось."""
    out = []
    for key, word, show in SHAPE_PARTS:
        for items, verb in ((want[key] - got[key], "снято сверх шага"),
                            (got[key] - want[key], "осталось или прибавилось")):
            if items:
                names = sorted(show(x) for x in items)
                more = f" и ещё {len(names) - 3}" if len(names) > 3 else ""
                out.append(f"{verb} {word} {len(names)}: {', '.join(names[:3])}{more}")
    return out


def source_said():
    """Схема источника словами: было ли в ней заведённое шагом слоя."""
    cols, index, journal = SOURCE.get("cols") or [], SOURCE.get("index"), SOURCE.get("journal")
    if not (cols or index or journal):
        return "без слоя — снимать было нечего"
    if not (cols or index):
        # так выглядит копия, с которой поля сняли рукой, а журнал оставили (команда раздела 4
        # документа выпуска карточки #796 делала именно так): журнал называет шаг применённым
        return "полей и указателя слоя нет, но журнал называет шаг применённым — запись журнала снята приёмкой"
    return (f"со слоем — снято приёмкой: полей {len(cols)} из {len(STEP['COLUMNS'])}, "
            f"указатель {'да' if index else 'его не было'}, запись журнала шага {'да' if journal else 'её не было'}")


def new_db(kind):
    d = STAND / "cases" / f"c{next(COUNTER):03d}"
    (d / ".mezosync").mkdir(parents=True)
    dst = d / ".mezosync" / "mezosync.db"
    shutil.copy2(TEMPLATES[kind], dst)
    return dst


# ── посадка данных SQL-ом (текст раздела = склейка записей, как у разбора) ───────────────────
def filler(size, head):
    """Тело ровно `size` знаков: заголовок и строки без редких слов, кончается переводом строки."""
    text = head + "\n"
    line = "служебная строка опыта про ничего\n"
    while len(text) < size - 1:
        text += line
    return text[:size - 1] + "\n"


def rec(size=2000, head="## Запись", **kw):
    # created_at — когда запись появилась в слое; None — давно (400 дней назад). Запись без часа,
    # появившаяся за последние сутки, свежая, и сжатие её не уносит (карточка #796)
    r = {"body": filler(size, head), "subject": "разное", "happened_at": None,
         "alive": "active", "layer": "hot", "moved_at": None, "moved_by": None, "created_at": None}
    r.update(kw)
    return r


def plant(db, section, recs):
    """Посадить раздел и его записи. Вернуть номера записей по порядку."""
    ids = []
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        # поля слоя сажаются ПО ОДНОМУ, какие есть: на базе с частью полей (поломка П11 построителя)
        # посадка не падает, и случай судит ответ инструмента, а не своё падение
        have = {r[1] for r in c.execute("PRAGMA table_info(phoenix_records)")}
        layer_fields = [(col, key) for col, key in (("layer", "layer"), ("layer_moved_at", "moved_at"),
                                                    ("layer_moved_by", "moved_by")) if col in have]
        whole = "".join(r["body"] for r in recs)
        c.execute("DELETE FROM phoenix WHERE role=? AND section=?", (ROLE, section))
        c.execute("INSERT INTO phoenix (role, section, body) VALUES (?,?,?)", (ROLE, section, whole))
        for n, r in enumerate(recs, 1):
            cols = ["role", "section", "subject", "body", "body_chars", "happened_at", "alive",
                    "ord", "origin_chars", "created_by", "created_at"]
            vals = [ROLE, section, r["subject"], r["body"], len(r["body"]), r["happened_at"],
                    r["alive"], n, len(whole), "стенд приёмки",
                    r["created_at"] or f"{days_ago(400)} 00:00:00"]
            for col, key in layer_fields:
                cols.append(col)
                vals.append(r[key])
            cur = c.execute(f"INSERT INTO phoenix_records ({', '.join(cols)}) "
                            f"VALUES ({', '.join('?' * len(cols))})", vals)
            ids.append(cur.lastrowid)
        c.commit()
    return ids


def file_fp(db):
    return hashlib.sha256(Path(db).read_bytes()).hexdigest()[:16]


def text_fp(db):
    """Отпечаток ТЕКСТА: тела разделов и тела записей (слой в него не входит)."""
    h = hashlib.sha256()
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        for row in c.execute("SELECT role, section, body FROM phoenix ORDER BY role, section"):
            h.update(repr(row).encode())
        for row in c.execute("SELECT id, body FROM phoenix_records ORDER BY id"):
            h.update(repr(row).encode())
    return h.hexdigest()[:16]


def layer_rows(db, section=None):
    """{id: (layer, moved_at, moved_by)} — слой записей."""
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        q = "SELECT id, layer, layer_moved_at, layer_moved_by FROM phoenix_records"
        rows = c.execute(q + (" WHERE section=?" if section else "") + " ORDER BY id",
                         (section,) if section else ()).fetchall()
    return {r[0]: (r[1], r[2], r[3]) for r in rows}


def hot_chars(db, section):
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        return c.execute("SELECT COALESCE(SUM(body_chars),0) FROM phoenix_records "
                         "WHERE section=? AND layer='hot'", (section,)).fetchone()[0]


def printed_moves(out):
    """Номера унесённых из ПЕЧАТИ сжатия — по порядку строк «#N · … · hot → warm · …»."""
    return [int(m.group(1)) for m in re.finditer(r"^\s*#(\d+) · .* · hot → warm · ", out, re.M)]


def volume_limit():
    """Порог — ТЕМ ЖЕ чтением LIMIT из guard-phoenix-volume.py, что у сжатия; числа здесь нет."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("guard_volume_probe", GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    limit = getattr(module, "LIMIT", None)
    if not isinstance(limit, int) or limit <= 0:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: в {GUARD.name} нет годного LIMIT ({limit!r})")
        sys.exit(mezo_stand.finish(2))
    return limit


# ── данные для сжатия: раздел выше порога ───────────────────────────────────────────────────
def over_threshold_records(limit):
    """14 записей по 2000 знаков (больше порога у любого LIMIT до 28 000), плюс одна warm и одна
    permanent с пометкой переноса. Снятая одна, датированных три, остальные без часа."""
    recs = []
    for n in range(1, 15):
        kw = {}
        if n == 3:
            kw = {"alive": "revoked"}
        if n in (6, 9, 12):
            kw = {"happened_at": f"2026-0{n // 3}-1{n % 3}"}
        recs.append(rec(2000, f"## Запись {n}", **kw))
    recs.append(rec(2000, "## Унесена раньше", layer="warm",
                    moved_at="2026-01-01 00:00:00", moved_by="СТЕНД"))
    recs.append(rec(2000, "## Вечная запись", layer="permanent",
                    moved_at="2026-01-02 00:00:00", moved_by="СТЕНД"))
    return recs


def need_over(limit, recs):
    hot = sum(len(r["body"]) for r in recs if r["layer"] == "hot")
    return hot > limit


# ── случаи ──────────────────────────────────────────────────────────────────────────────────
class Ctx:
    def __init__(self, tools):
        self.t = tools


def case_4_1(T):
    limit = volume_limit()
    recs = over_threshold_records(limit)
    if not need_over(limit, recs):
        return False, f"данные опыта не выше порога {limit}: случай не поставлен"
    db = new_db("layered")
    ids = plant(db, "state", recs)
    before = layer_rows(db)
    hot_before = hot_chars(db, "state")
    n_before = sum(1 for v in before.values() if v[0] == "hot")
    fp = text_fp(db)
    code, out = call(T.t["records"], db, "--section", "state", "--сжать")
    after = layer_rows(db)
    moved_db = sorted(i for i in after if after[i][0] == "warm" and after[i][2] == ROLE)
    moved_out = printed_moves(out)
    hot_after = hot_chars(db, "state")
    n_after = sum(1 for v in after.values() if v[0] == "hot")
    stamped = bool(moved_db) and all(
        re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", after[i][1] or "") for i in moved_db)
    numbers = f"было {hot_before} знаков в {n_before} записях → стало {hot_after} в {n_after}" in out
    same_set = sorted(moved_out) == moved_db and len(moved_out) == len(set(moved_out))
    ok = (code == 0 and same_set and bool(moved_db) and stamped and numbers and fp == text_fp(db)
          and hot_after <= limit and "hot → warm" in out)
    return ok, (f"код {code} (ждали 0) · в печати унесено {len(moved_out)}, в базе {len(moved_db)}, "
                f"номера совпали: {'да' if same_set else 'НЕТ'} · знаки до/после напечатаны верно: "
                f"{'да' if numbers else 'НЕТ'} ({hot_before} → {hot_after}, порог {limit}) · час и рука "
                f"записаны: {'да' if stamped else 'НЕТ'} · текст не менялся: "
                f"{'да' if fp == text_fp(db) else 'НЕТ'}")


def case_4_2(T):
    db = new_db("layered")
    plant(db, "state", [rec(1500, f"## Малая {n}") for n in range(1, 4)])
    before = layer_rows(db)
    code, out = call(T.t["records"], db, "--section", "state", "--сжать")
    ok = code == 0 and "уносить нечего" in out and layer_rows(db) == before
    return ok, (f"раздел ниже порога: код {code} (ждали 0) · «уносить нечего»: "
                f"{'да' if 'уносить нечего' in out else 'НЕТ'} · слои не менялись: "
                f"{'да' if layer_rows(db) == before else 'НЕТ'}")


def case_4_3(T):
    db = new_db("layered")
    limit = volume_limit()
    plant(db, "state", over_threshold_records(limit))
    fp0 = file_fp(db)
    got = []
    for flag in ("--threshold", "--порог"):
        code, out = call(T.t["records"], db, "--section", "state", "--сжать", flag, "100")
        got.append((flag, code, "unrecognized arguments" in out))
    ok = all(c == 2 and u for _f, c, u in got) and file_fp(db) == fp0
    return ok, ("выдуманный признак порога: " + " · ".join(
        f"{f} → код {c}, разбор аргументов отклонил: {'да' if u else 'НЕТ'}" for f, c, u in got)
        + f" · база не тронута: {'да' if file_fp(db) == fp0 else 'НЕТ'}")


def case_4_4(T):
    limit = volume_limit()
    db = new_db("layered")
    plant(db, "state", over_threshold_records(limit))
    fp0 = file_fp(db)
    code, dry = call(T.t["records"], db, "--section", "state", "--сжать", "--dry-run")
    fp1 = file_fp(db)
    dry_ids = printed_moves(dry)
    code2, real = call(T.t["records"], db, "--section", "state", "--сжать")
    ok = (code == 0 and fp0 == fp1 and bool(dry_ids) and dry_ids == printed_moves(real)
          and "база не тронута" in dry)
    return ok, (f"холостой прогон: код {code} (ждали 0) · в перечне {len(dry_ids)} записей · "
                f"отпечаток базы {fp0} → {fp1} · тот же перечень, что у настоящего вызова: "
                f"{'да' if dry_ids == printed_moves(real) else 'НЕТ'} (код {code2})")


def case_4_5(T):
    limit = volume_limit()
    db = new_db("layered")
    ids = plant(db, "state", over_threshold_records(limit))
    warm_id, perm_id = ids[-2], ids[-1]
    before = layer_rows(db)
    code, out = call(T.t["records"], db, "--section", "state", "--сжать")
    after = layer_rows(db)
    untouched = after[warm_id] == before[warm_id] and after[perm_id] == before[perm_id]
    moved_any = any(after[i][0] != before[i][0] for i in ids[:-2])
    return (code == 0 and untouched and moved_any,
            f"warm и permanent сжатием не тронуты: {'да' if untouched else 'НЕТ'} "
            f"(warm {before[warm_id][1:]} → {after[warm_id][1:]}, "
            f"permanent {before[perm_id][1:]} → {after[perm_id][1:]}) · сжатие что-то унесло: "
            f"{'да' if moved_any else 'НЕТ'} · код {code}")


def case_4_6(T):
    limit = volume_limit()
    db = new_db("layered")
    plant(db, "state", over_threshold_records(limit))
    code1, out1 = call(T.t["records"], db, "--section", "state", "--сжать")
    mid = layer_rows(db)
    fp_mid = file_fp(db)
    code2, out2 = call(T.t["records"], db, "--section", "state", "--сжать")
    ok = (code1 == 0 and bool(printed_moves(out1)) and code2 == 0 and not printed_moves(out2)
          and "уносить нечего" in out2 and layer_rows(db) == mid and file_fp(db) == fp_mid)
    return ok, (f"повтор после сжатия: первый унёс {len(printed_moves(out1))}, второй "
                f"{len(printed_moves(out2))} (код {code2}, ждали 0) · «уносить нечего»: "
                f"{'да' if 'уносить нечего' in out2 else 'НЕТ'} · база не менялась: "
                f"{'да' if file_fp(db) == fp_mid else 'НЕТ'}")


def case_4_7(T):
    limit = volume_limit()
    db = new_db("layered")
    plant(db, "state", over_threshold_records(limit))
    fp0 = file_fp(db)
    code, out = call(T.t["records"], db, "--section", "state", "--сжать", hand=OTHER_HAND)
    ok = code == 1 and "ОТКАЗ" in out and file_fp(db) == fp0
    return ok, (f"чужая рука ({OTHER_HAND} → {ROLE}): код {code} (ждали 1) · отказ назван: "
                f"{'да' if 'ОТКАЗ' in out else 'НЕТ'} · база не тронута: "
                f"{'да' if file_fp(db) == fp0 else 'НЕТ'}")


def case_4_8(T):
    limit = volume_limit()
    db = new_db("plain")
    plant(db, "state", over_threshold_records(limit))
    fp0 = file_fp(db)
    code, out = call(T.t["records"], db, "--section", "state", "--сжать")
    named = LAYER_STEP.removesuffix(".py") in out
    ok = code == 1 and named and file_fp(db) == fp0
    return ok, (f"база без поля слоя: код {code} (ждали 1) · шаг схемы назван: "
                f"{'да' if named else 'НЕТ'} · база не тронута: {'да' if file_fp(db) == fp0 else 'НЕТ'}")


def case_4_9(T):
    limit = volume_limit()
    db = new_db("layered")
    ids = plant(db, "state", [rec(limit + 1500, "## Одна огромная")])
    fp0 = file_fp(db)
    code, out = call(T.t["records"], db, "--section", "state", "--сжать")
    stays = layer_rows(db)[ids[0]][0] == "hot"
    ok = (code == 3 and "порог НЕ достигнут" in out and "сама больше порога" in out and stays
          and file_fp(db) == fp0)
    return ok, (f"одна запись больше порога: код {code} (ждали 3) · сказано, что порог не достигнут и "
                f"почему: {'да' if 'сама больше порога' in out else 'НЕТ'} · запись на месте: "
                f"{'да' if stays else 'НЕТ'}")


def case_4_10(T):
    limit = volume_limit()
    size = limit // 5
    # 10 записей по size знаков: уходить должны ровно 5 (остаток 5·size ≤ порога, а 6·size — больше)
    recs = [rec(size, f"## Порядок {n}") for n in range(1, 11)]
    recs[3]["alive"] = "revoked"                      # №4 снята, час у неё НОВЕЕ всех датированных
    recs[3]["happened_at"] = "2026-12-01"
    for n, day in ((2, "2026-03-01"), (7, "2026-01-01"), (9, "2026-02-01")):   # №2 №7 №9 датированы
        recs[n - 1]["happened_at"] = day
    # без часа: №1 №3 №5 №6 №8 №10 — час берут у ближайшей записи с часом (карточка #796):
    # №5 и №6 — у №7 (01-01), №8 и №10 — у №9 (02-01; №8 стоит между №7 и №9 — берётся свежая),
    # №1 и №3 — у №2 (03-01). Время в разделе идёт «свежее сверху»: при равном часе раньше нижняя
    db = new_db("layered")
    ids = plant(db, "state", recs)
    code, out = call(T.t["records"], db, "--section", "state", "--сжать")
    expected = [ids[3], ids[6], ids[5], ids[4], ids[9]]
    got = printed_moves(out)
    ok = code == 0 and got == expected
    names = lambda lst: [ids.index(i) + 1 for i in lst]
    return ok, (f"порядок ухода по номерам записей: напечатано {names(got)} (ждали {names(expected)}: "
                f"снятая №4 · час 01-01: №7 и без часа рядом с ней №6, №5 · затем 02-01: №10) · код {code}")


def utc_today():
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).date()


def days_ago(n):
    import datetime
    return (utc_today() - datetime.timedelta(days=n)).isoformat()


def case_4_13(T):
    limit = volume_limit()
    size = limit // 2
    # 10 записей по size знаков: уходят ровно 8 (остаток 2·size ≤ порога, 3·size — больше).
    # Время идёт «свежее сверху». С часом: №2 и №3 — сегодня, №4 — 30 дней назад, №6 — 60, №9 — 90;
    # без часа — №1 (сосед №2, сегодня), №5, №7, №8, №10
    days = {2: 0, 3: 0, 4: 30, 6: 60, 9: 90}
    recs = [rec(size, f"## Свежесть {n}", happened_at=days_ago(days[n]) if n in days else None)
            for n in range(1, 11)]
    db = new_db("layered")
    ids = plant(db, "state", recs)
    code, out = call(T.t["records"], db, "--section", "state", "--сжать")
    got = printed_moves(out)
    expected = [ids[n - 1] for n in (10, 9, 8, 7, 6, 5, 4, 1)]
    names = lambda lst: [ids.index(i) + 1 for i in lst]
    gone_fresh = sorted(names([i for i in got if i in (ids[1], ids[2])]))
    said_dir = "время в разделе — свежее сверху" in out
    ok = code == 0 and got == expected and not gone_fresh and said_dir
    return ok, (f"свежие не уходят, пока есть старше: напечатано {names(got)} (ждали {names(expected)}: от старших; без "
                f"часа — по соседней записи с часом; №1 без часа уходит раньше свежих №2 и №3) · свежих "
                f"унесено: {gone_fresh or 'ни одной'} · строка «свежее сверху» напечатана: "
                f"{'да' if said_dir else 'НЕТ'} · код {code}")


def case_4_14(T):
    limit = volume_limit()
    size = limit // 5
    # два раздела по 10 записей, в каждом уходят ровно 5. «plan» — свежее снизу: с часом №1 (90 дней
    # назад), №4 (60), №6 (30), №9 (вчера), №10 (сегодня); «state» — то же зеркально, свежее сверху
    below = {1: 90, 4: 60, 6: 30, 9: 1, 10: 0}
    above = {11 - n: d for n, d in below.items()}
    db = new_db("layered")
    planted = {}
    for sect, days in (("plan", below), ("state", above)):
        recs = [rec(size, f"## {sect} {n}", happened_at=days_ago(days[n]) if n in days else None)
                for n in range(1, 11)]
        planted[sect] = plant(db, sect, recs)
    code, out = call(T.t["records"], db, "--сжать")
    moved = printed_moves(out)
    want = {"plan": [1, 2, 3, 4, 5], "state": [10, 9, 8, 7, 6]}
    ok, parts = code == 0, []
    for sect in ("plan", "state"):
        ids = planted[sect]
        got = [ids.index(i) + 1 for i in moved if i in ids]
        ok = ok and got == want[sect]
        parts.append(f"{sect}: напечатано {got} (ждали {want[sect]})")
    both = "время в разделе — свежее снизу" in out and "время в разделе — свежее сверху" in out
    ok = ok and both
    return ok, (" · ".join(parts) + f" · оба направления напечатаны: {'да' if both else 'НЕТ'} · код {code}")


def case_4_15(T):
    limit = volume_limit()
    big, small = limit * 3 // 5, limit // 5
    # свежие сами больше порога (так у COORD 23.11: одна свежая запись state — 45 226 знаков).
    # С часом: №1 — сегодня, №2 — вчера (оба по big), №3 — 30 дней назад, №5 — 60; без часа и давние
    # по появлению — №4, №6. Уйти обязаны все четыре несвежие и ни одна свежая: код 3
    days = {1: 0, 2: 1, 3: 30, 5: 60}
    recs = [rec(big if n <= 2 else small, f"## Свежие больше порога {n}",
                happened_at=days_ago(days[n]) if n in days else None) for n in range(1, 7)]
    db = new_db("layered")
    ids = plant(db, "state", recs)
    code, out = call(T.t["records"], db, "--section", "state", "--сжать")
    got = printed_moves(out)
    names = lambda lst: [ids.index(i) + 1 for i in lst]
    expected = [ids[n - 1] for n in (6, 5, 4, 3)]
    gone_fresh = sorted(names([i for i in got if i in (ids[0], ids[1])]))
    hot = [i for i, v in layer_rows(db).items() if v[0] == "hot"]
    said_rest = "в слое остались только свежие записи — 2" in out
    ok = code == 3 and got == expected and not gone_fresh and sorted(hot) == sorted(ids[:2]) and said_rest
    return ok, (f"свежие сами больше порога: напечатано {names(got)} (ждали {names(expected)}: все несвежие, "
                f"от старших) · свежих унесено: {gone_fresh or 'ни одной'} · в hot остались "
                f"{sorted(names(hot))} (ждали [1, 2]) · сказано «остались только свежие записи — 2»: "
                f"{'да' if said_rest else 'НЕТ'} · код {code} (ждали 3)")


def case_4_16(T):
    limit = volume_limit()
    size, small = limit * 2 // 5, limit // 10
    # свежесть записи без часа — по появлению в слое. №1 — с часом 60 дней назад; №2 и №3 без часа,
    # появились 30 дней назад; №4 без часа, появилась сегодня, и №5 без часа, появилась ВЧЕРА, — обе
    # свежие. Уходят ровно две: №3, №2 (без них в слое 2·size + small — не больше порога).
    # №5 — замечание Н1 приёмщика COORD (карточка #796, 23.11): границу «вчера» у записи без часа
    # прежде не судил ни один случай, её поломка К8 «свежая — только сегодняшняя» проходила
    seen = {2: f"{days_ago(30)} 12:00:00", 3: f"{days_ago(30)} 12:00:00", 4: f"{days_ago(0)} 00:00:00",
            5: f"{days_ago(1)} 12:00:00"}
    recs = [rec(small if n == 5 else size, f"## Появление {n}", happened_at=days_ago(60) if n == 1 else None,
                created_at=seen.get(n)) for n in range(1, 6)]
    db = new_db("layered")
    ids = plant(db, "state", recs)
    code, out = call(T.t["records"], db, "--section", "state", "--сжать")
    got = printed_moves(out)
    names = lambda lst: [ids.index(i) + 1 for i in lst]
    expected = [ids[2], ids[1]]
    gone_new = sorted(names([i for i in got if i in (ids[3], ids[4])]))
    counted = f"свежих с {days_ago(1)}: 2," in out
    ok = code == 0 and got == expected and not gone_new and counted
    return ok, (f"записи без часа, появившиеся сегодня и вчера: напечатано {names(got)} (ждали "
                f"{names(expected)}) · из свежих №4, №5 унесены: {gone_new or 'ни одной'} · в строке порядка "
                f"ухода свежих 2: {'да' if counted else 'НЕТ'} · код {code}")


def case_4_11(T):
    limit = volume_limit()
    db = new_db("layered")
    ids = plant(db, "state", over_threshold_records(limit))
    code1, _o1 = call(T.t["records"], db, "--section", "state", "--сжать")
    after1 = layer_rows(db)
    warm_set = sorted(i for i in after1 if after1[i][0] == "warm")
    code2, out2 = call(T.t["records"], db, "--section", "state", "--пересобрать")
    after2 = layer_rows(db)
    ok = (code1 == 0 and code2 == 0 and bool(warm_set) and after2 == after1
          and "ПОЛЯ ПОТЕРЯНЫ" not in out2)
    return ok, (f"пересборка без правки текста: код {code2} (ждали 0) · слой warm цел у "
                f"{sum(1 for i in warm_set if after2.get(i, ('',))[0] == 'warm')} из {len(warm_set)} "
                f"унесённых · потерь полей не названо: {'да' if 'ПОЛЯ ПОТЕРЯНЫ' not in out2 else 'НЕТ'}")


LAYERS3 = ("hot", "warm", "permanent")


def plant_three(db, word, extra=""):
    recs = [rec(300, f"## Находка про {word} {layer}", layer=layer,
                body=f"## Находка про {word} {layer}\nпро {word} здесь сказано слово {extra}\n")
            for layer in LAYERS3]
    recs.append(rec(300, "## Посторонняя"))
    ids = plant(db, "state", recs)
    return dict(zip(LAYERS3, ids[:3]))


def headers(out):
    """{id: слой} по строкам заголовков найденных записей."""
    return {int(m.group(1)): m.group(2)
            for m in re.finditer(r"^#(\d+) · .* · слой (\w+)", out, re.M)}


def case_6_1(T):
    db = new_db("layered")
    planted = plant_three(db, "хризолит")
    code, out = call(T.t["find"], db, "хризолит")
    got = headers(out)
    want = {i: layer for layer, i in planted.items()}
    counts = "по слоям: hot 1 · warm 1 · permanent 1" in out
    ok = code == 0 and got == want and counts
    return ok, (f"три слоя одним вызовом: код {code} (ждали 0) · найдено {sorted(got.values())} "
                f"(ждали все три) · у каждой свой слой названа верно: {'да' if got == want else 'НЕТ'} "
                f"· счёт по слоям: {'да' if counts else 'НЕТ'}")


def case_6_2(T):
    db = new_db("layered")
    texts = {"hot": "ПРАВО на правку", "warm": "право владельца", "permanent": "Право роли"}
    recs = [rec(300, f"## О праве {layer}", layer=layer,
                body=f"## О праве {layer}\n{texts[layer]} записано здесь\n") for layer in LAYERS3]
    ids = plant(db, "state", recs)
    sets = {}
    for q in ("ПРАВО", "право"):
        code, out = call(T.t["find"], db, q)
        sets[q] = (code, headers(out))
    same = set(sets["ПРАВО"][1]) == set(sets["право"][1]) == set(ids)
    layers_found = set(sets["право"][1].values())
    ok = all(c == 0 for c, _h in sets.values()) and same and len(layers_found) == 3
    return ok, (f"«ПРАВО» и «право»: коды {[c for c, _h in sets.values()]} · одно множество номеров: "
                f"{'да' if same else 'НЕТ'} ({sorted(sets['ПРАВО'][1])} против {sorted(sets['право'][1])}) "
                f"· слоёв в нём {len(layers_found)} (ждали 3)")


def case_6_3(T):
    db = new_db("layered")
    recs = [rec(300, "## Про карточку", layer="permanent",
                body="## Про карточку\nрешено в карточка #462 и больше не трогаем\n"),
            rec(300, "## Соседняя карточка", layer="warm",
                body="## Соседняя карточка\nа тут карточка #463 про другое\n")]
    ids = plant(db, "state", recs)
    code, out = call(T.t["find"], db, "#462")
    got = headers(out)
    ok = code == 0 and ids[0] in got and ids[1] not in got
    return ok, (f"«#462»: код {code} (ждали 0) · найдена запись с «карточка #462»: "
                f"{'да' if ids[0] in got else 'НЕТ'} · соседняя «#463» не подмешана: "
                f"{'да' if ids[1] not in got else 'НЕТ'}")


def case_6_4(T):
    db = new_db("layered")
    planted = plant_three(db, "хризолит")
    code, out = call(T.t["find"], db, "хризолит", "--layer", "warm")
    got = headers(out)
    ok = code == 0 and got == {planted["warm"]: "warm"} and "по слоям: warm 1" in out
    return ok, (f"--layer warm: код {code} (ждали 0) · найдено слоёв {sorted(got.values())} "
                f"(ждали только warm) · ровно запись warm: {'да' if got == {planted['warm']: 'warm'} else 'НЕТ'}")


def case_6_5(T):
    db = new_db("plain")
    recs = [rec(300, "## Про хризолит", body="## Про хризолит\nпро хризолит здесь слово\n")]
    ids = plant(db, "state", recs)
    code, out = call(T.t["find"], db, "хризолит")
    said = out.count("слоя памяти в этой базе нет")
    found = f"#{ids[0]} · " in out
    code2, out2 = call(T.t["find"], db, "хризолит", "--layer", "warm")
    ok = code == 0 and said == 1 and found and code2 == 1 and "нет поля слоя" in out2
    return ok, (f"база без поля слоя: поиск код {code} (ждали 0) · запись найдена: "
                f"{'да' if found else 'НЕТ'} · «слоя нет» сказано раз: {said} (ждали 1) · "
                f"--layer: код {code2} (ждали 1), причина названа: {'да' if 'нет поля слоя' in out2 else 'НЕТ'}")


def case_6_6(T):
    """Три слова, которые ВМЕСТЕ не встречаются ни в одной записи: поиск доходит до ступени
    частичного совпадения. Каждая запись несёт по два слова из трёх, слои у них разные."""
    db = new_db("layered")
    pairs = {"hot": ("хризолит", "гранат"), "warm": ("гранат", "аметист"),
             "permanent": ("хризолит", "аметист")}
    recs = [rec(300, f"## Пара {layer}", layer=layer,
                body=f"## Пара {layer}\nздесь сказано про {a} и про {b}\n")
            for layer, (a, b) in pairs.items()]
    recs.append(rec(300, "## Посторонняя"))
    ids = plant(db, "state", recs)
    warm_id = ids[1]
    code, out = call(T.t["find"], db, "хризолит гранат аметист", "--layer", "warm")
    got = headers(out)
    partial = "все слова вместе не встречаются" in out
    ok = (code == 0 and bool(got) and set(got.values()) == {"warm"} and warm_id in got
          and not (set(got) & {ids[0], ids[2]}) and partial)
    return ok, (f"три слова врозь, --layer warm: код {code} (ждали 0) · найдено слоёв "
                f"{sorted(got.values())} (ждали только warm, хотя бы одну запись) · записей hot в ответе: "
                f"{'НЕТ' if ids[0] not in got else 'ЕСТЬ'} · дошло до частичного совпадения: "
                f"{'да' if partial else 'НЕТ'}")


def case_4_12(T):
    db = new_db("layered")
    plant(db, "state", [rec(1500, f"## Малая {n}") for n in range(1, 4)])
    bare_text = save_body(500, "без записей")
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        c.execute("INSERT INTO phoenix (role, section, body) VALUES (?,?,?)", (ROLE, "plan", bare_text))
        c.commit()
    fp0 = file_fp(db)
    code, out = call(T.t["records"], db, "--сжать", "--dry-run")
    named = "разделы без записей" in out and f"plan ({len(bare_text)} знаков)" in out
    # встречная половина: записи есть у всех разделов роли — строки нет
    db2 = new_db("layered")
    plant(db2, "state", [rec(1500, f"## Малая {n}") for n in range(1, 4)])
    plant(db2, "plan", [rec(500, "## Плановая")])
    code2, out2 = call(T.t["records"], db2, "--сжать", "--dry-run")
    absent = "разделы без записей" not in out2
    ok = code == 0 and code2 == 0 and named and absent and file_fp(db) == fp0
    return ok, (f"раздел с текстом и без записей: код {code} (ждали 0) · назван вместе с числом знаков "
                f"({len(bare_text)}): {'да' if named else 'НЕТ'} · база не тронута: "
                f"{'да' if file_fp(db) == fp0 else 'НЕТ'} · встречная половина (записи у всех "
                f"разделов): код {code2} (ждали 0), строки нет: {'да' if absent else 'НЕТ'}")


def save_body(size, mark):
    head = f"# раздел опыта {mark}\n"
    return head + ("строка опыта\n" * max(1, (size - len(head)) // 13))


def history_ids(db, section):
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        return [r[0] for r in c.execute(
            "SELECT id FROM phoenix_history WHERE role=? AND section=? ORDER BY id", (ROLE, section))]


def body_hash(db, section):
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        row = c.execute("SELECT body FROM phoenix WHERE role=? AND section=?", (ROLE, section)).fetchone()
    return hashlib.sha256(row[0].encode()).hexdigest()[:12] if row else None


def save_file(T, db, section, text, name, age=0):
    f = STAND / "files" / f"{name}-{next(COUNTER)}.md"
    f.parent.mkdir(exist_ok=True)
    f.write_text(text, encoding="utf-8")
    if age:
        t = time.time() - age
        os.utime(f, (t, t))
    return call(T.t["save"], db, "--section", section, "--file", f, "--actor", ROLE)


def two_versions(T):
    """База со слоем и разделом, записанным дважды; вернуть (база, номера версий)."""
    db = new_db("layered")
    for size, mark in ((500, "первая"), (600, "вторая")):
        code, out = save_file(T, db, "plan", save_body(size, mark), "v")
        if code != 0:
            return db, None, out
    return db, history_ids(db, "plan"), ""


def case_2_1(T):
    db, ids, why = two_versions(T)
    if not ids or len(ids) < 2:
        return False, f"опыт не поставлен: версий {ids}, {why}"
    h0 = body_hash(db, "plan")
    f = STAND / "files" / "stale-version.md"
    f.write_text(save_body(700, "поверх устаревшей"), encoding="utf-8")
    code, out = call(T.t["save"], db, "--section", "plan", "--file", f, "--actor", ROLE,
                     "--expect-version", ids[0])
    kept = body_hash(db, "plan") == h0
    ok = code == 1 and "ОТКАЗ" in out and kept
    return ok, (f"устаревшая ожидаемая версия (id={ids[0]}, новейшая id={ids[-1]}): код {code} (ждали 1) "
                f"· отказ напечатан: {'да' if 'ОТКАЗ' in out else 'НЕТ'} · тело не записано: "
                f"{'да' if kept else 'НЕТ'}")


def case_2_2(T):
    db, ids, why = two_versions(T)
    if not ids or len(ids) < 2:
        return False, f"опыт не поставлен: версий {ids}, {why}"
    h0 = body_hash(db, "plan")
    f = STAND / "files" / "fresh-version.md"
    f.write_text(save_body(700, "поверх свежей"), encoding="utf-8")
    code, out = call(T.t["save"], db, "--section", "plan", "--file", f, "--actor", ROLE,
                     "--expect-version", ids[-1])
    wrote = body_hash(db, "plan") != h0
    ok = code == 0 and wrote
    return ok, (f"свежая ожидаемая версия (id={ids[-1]}): код {code} (ждали 0) · записано: "
                f"{'да' if wrote else 'НЕТ'}")


def case_3_1(T):
    db, ids, why = two_versions(T)
    if not ids:
        return False, f"опыт не поставлен: {why}"
    h0 = body_hash(db, "plan")
    code, out = save_file(T, db, "plan", save_body(520, "старый файл"), "stale", age=29 * 60)
    kept = body_hash(db, "plan") == h0
    ok = code == 4 and "ВОПРОС ПЕРЕД ЗАПИСЬЮ" in out and kept
    return ok, (f"файл на 29 минут старше записи раздела: код {code} (ждали 4) · вопрос напечатан: "
                f"{'да' if 'ВОПРОС ПЕРЕД ЗАПИСЬЮ' in out else 'НЕТ'} · тело не записано: "
                f"{'да' if kept else 'НЕТ'}")


def case_3_2(T):
    db, ids, why = two_versions(T)
    if not ids:
        return False, f"опыт не поставлен: {why}"
    h0 = body_hash(db, "plan")
    code, out = save_file(T, db, "plan", save_body(540, "свежий файл"), "fresh")
    wrote = body_hash(db, "plan") != h0
    ok = code == 0 and wrote and "ВОПРОС ПЕРЕД ЗАПИСЬЮ" not in out
    return ok, (f"свежий файл: код {code} (ждали 0) · вопроса нет: "
                f"{'да' if 'ВОПРОС ПЕРЕД ЗАПИСЬЮ' not in out else 'НЕТ'} · записано: "
                f"{'да' if wrote else 'НЕТ'}")


def case_7_1(T):
    """Карточка #815, пункт ②: база «без слоя» на деле без слоя — ЗАПРОСОМ к её схеме, а не верой в построитель.

    И снято ТОЛЬКО заведённое шагом: база сличается со схемой источника — журнал, объекты схемы и поля
    те же, что у источника, минус заведённое шагом (замечание Н1 приёмки COORD: прежде случай не видел
    построителя, снявшего записи журнала всех шагов, — её поломка К2 прошла с кодом 0).
    """
    plain = new_db("plain")
    p_cols, p_index, p_journal = layer_objects(plain, STEP)
    l_cols, l_index, l_journal = layer_objects(new_db("layered"), STEP)
    diff = shape_diff(schema_shape(plain), expected_plain())
    n = len(STEP["COLUMNS"])
    ok = not p_cols and not p_index and not p_journal and tuple(l_cols) == STEP["COLUMNS"] and l_index and \
        l_journal and not diff
    return ok, (f"база «без слоя»: полей шага {len(p_cols)} из {n} (ждали 0)"
                f"{' — ' + ', '.join(p_cols) if p_cols else ''} · указатель {'ЕСТЬ' if p_index else 'нет'} · "
                f"запись журнала шага {'ЕСТЬ' if p_journal else 'нет'} · сличение с источником: "
                f"{'; '.join(diff) if diff else 'снято ровно заведённое шагом, прочее как в источнике'} · "
                f"база «со слоем»: полей {len(l_cols)} из {n}, "
                f"указатель {'есть' if l_index else 'НЕТ'}, запись журнала {'есть' if l_journal else 'НЕТ'} · "
                f"схема источника: {source_said()}")


# ── поломки САМОЙ приёмки: построитель базы «без слоя» снимает не то (карточка #815) ─────────────
# Каждая получает копию базы «со слоем» и возвращает (отработала ли, что сделала словами).
def keep_field(db):
    """П11: построитель оставляет первое поле шага (layer)."""
    keep = STEP["COLUMNS"][0]
    strip_layer(db, STEP, keep=(keep,))
    kept = layer_objects(db, STEP)[0]
    return kept == [keep], (f"поломанный построитель отработал: в базе «без слоя» осталось полей шага "
                            f"{kept or 'НИ ОДНОГО'} (ждали ['{keep}'])")


def over_strip_journal(db):
    """П12: построитель снимает записи журнала ВСЕХ шагов, а не одного (поломка К2 приёмки COORD)."""
    strip_layer(db, STEP)
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone():
            return False, "в базе нет журнала шагов — снять лишнее нечего"
        n = c.execute("SELECT count(*) FROM schema_migrations").fetchone()[0]
        c.execute("DELETE FROM schema_migrations")
        c.commit()
    return n > 0, f"поломанный построитель отработал: снято записей журнала других шагов {n} (ждали больше 0)"


def over_strip_index(db):
    """П13: построитель снимает сверх шага ещё один указатель (не уникальный: тот меняет поведение записи)."""
    strip_layer(db, STEP)
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        row = c.execute("SELECT name FROM sqlite_master WHERE type='index' AND sql IS NOT NULL "
                        "AND sql NOT LIKE 'CREATE UNIQUE%' AND name<>? ORDER BY name LIMIT 1",
                        (STEP["INDEX"],)).fetchone()
        if row:
            c.execute(f'DROP INDEX "{row[0]}"')
            c.commit()
    return row is not None, (f"поломанный построитель отработал: снят сверх шага указатель {row[0]}" if row
                             else "в схеме нет указателя сверх шага — снять лишнее нечего")


def over_strip_field(db):
    """П14: построитель снимает сверх шага ещё одно поле таблицы шага."""
    strip_layer(db, STEP)
    dropped = None
    with contextlib.closing(sqlite3.connect(str(db))) as c:
        for r in reversed(c.execute(f'PRAGMA table_info("{STEP["TABLE"]}")').fetchall()):
            if r[5]:
                continue                  # поле первичного ключа SQLite снять не даст
            try:
                c.execute(f'ALTER TABLE "{STEP["TABLE"]}" DROP COLUMN "{r[1]}"')
            except sqlite3.Error:
                continue                  # поле держит указатель или триггер — берём следующее
            dropped = r[1]
            break
        c.commit()
    return dropped is not None, (f"поломанный построитель отработал: снято сверх шага поле "
                                 f"{STEP['TABLE']}.{dropped}" if dropped
                                 else f"у {STEP['TABLE']} нет поля, которое можно снять сверх шага")


def builder_break(label, what, mutate, own_nums, other_nums):
    """Прогон одной поломки построителя: база «без слоя» подменяется поломанной, судят здоровые инструменты.

    Поломанная база строится из базы «со слоем»: там заведённое шагом есть всегда, каков бы ни был
    источник схемы. С источника без слоя поломка была бы слепой — снимать нечего.
    """
    bdir = STAND / "templates" / f"broken-{label}"
    bdir.mkdir(parents=True)
    broken_plain = bdir / "mezosync.db"
    shutil.copy2(TEMPLATES["layered"], broken_plain)
    started, said0 = mutate(broken_plain)
    check(f"{label}-0", started, said0, "КОНТР.")
    real_plain = TEMPLATES["plain"]
    TEMPLATES["plain"] = broken_plain
    try:
        own_res = [(n,) + safe(BY_NUM[n], healthy) for n in own_nums]
        other_res = [(n,) + safe(BY_NUM[n], healthy) for n in other_nums]
    finally:
        TEMPLATES["plain"] = real_plain
    for n, ok_n, said_n in own_res:
        print(f"   · на поломке {label}: {n} {'ПРОШЁЛ' if ok_n else 'не прошёл'} — {said_n}")
    for n, ok_n, said_n in other_res:
        print(f"   · на поломке {label}: {n} {'прошёл' if ok_n else 'НЕ ПРОШЁЛ'} — {said_n}")
    # случай, УПАВШИЙ исключением, своей проверкой не судил — под такой поломкой он слеп (норма
    # приёмки карточки #832: упал ≠ не прошёл)
    blind = [n for n, ok_n, said_n in own_res if not ok_n and said_n.startswith("случай упал")]
    good = started and not any(r[1] for r in own_res) and not blind and all(r[1] for r in other_res)
    check(label, good,
          f"поломка построителя ({what}) валит РОВНО свои случаи: не прошли "
          f"{', '.join(n for n, ok_n, _s in own_res if not ok_n) or 'никто'} (ждали {', '.join(own_nums)}) · "
          f"из них упали, а не провалились своей проверкой: {', '.join(blind) or 'ни один'} · "
          f"прошли {', '.join(n for n, ok_n, _s in other_res if ok_n) or 'никто'} (ждали {', '.join(other_nums)})",
          "РАЗЛ.")
    return good


BUILDER_BREAKS = [
    ("П11", "оставляет поле слоя", keep_field, ["⑦-1", "④-8", "⑥-5"], ["④-1", "⑥-1"]),
    # ④-8 и ⑥-5 судят на базе без слоя: пока ни один инструмент не читает журнал других шагов, они
    # обязаны пройти — начнут проваливаться здесь, значит, инструмент стал от журнала зависеть
    ("П12", "снимает записи журнала всех шагов", over_strip_journal, ["⑦-1"], ["④-8", "⑥-5", "④-1", "⑥-1"]),
    ("П13", "снимает лишний указатель", over_strip_index, ["⑦-1"], ["④-1", "⑥-1"]),
    ("П14", "снимает лишнее поле", over_strip_field, ["⑦-1"], ["④-1", "⑥-1"]),
]


def tools_start(tools, make_env=None):
    """Проверка «инструменты стартуют»: каждый из tools отвечает на --help кодом 0. Вернёт
    (код, инструмент, вывод) первого не стартовавшего, а когда стартовали все, — (0, None, "").

    Её зовёт и предварительная проверка приёмки (на самих испытуемых TOOLS), и случай ⑧-1 (карточка 837,
    на копии дерева — см. start_tools). make_env — только для нарочной поломки П15: функция, дающая
    среду запуска вместо среды стенда."""
    for tool in tools.values():
        code, out = run_plain(tool, "--help", env=make_env() if make_env else None)
        if code != 0:
            return code, tool, out
    return 0, None, ""


START_TOOLS = None    # инструменты случая ⑧-1 и поломки П15: копия дерева на стенде (см. start_tools)


def start_tools():
    """Инструменты, на которых судится случай ⑧-1 и поломка П15: копия дерева, разложенная на стенде
    (в режиме каталога контура это и есть TOOLS). Почему не дерево пакета на месте: над ним может
    лежать база (клон внутри контура или стенда приёмки ветки) — инструмент находит контейнер по своему
    расположению и стартует при любой среде вызывающего, поломка П15 осталась бы незамеченной."""
    global START_TOOLS
    if START_TOOLS is None:
        if CONTOUR:
            START_TOOLS = TOOLS
        else:
            start_scripts, start_memory = lay_tree(STAND / "start-tree")
            START_TOOLS = tool_paths(start_scripts, start_memory)[0]
    return START_TOOLS


def container_above_stand():
    """Контур, до которого инструмент со стенда дойдёт ПОДЪЁМОМ по каталогам (маркер .mezosync/mezosync.db),
    или None. Так бывает, когда каталог TEMP прогона лежит внутри контура: тогда при снятой MEZO_CONTAINER
    инструмент находит контейнер сам, и поломку П15 от исправной приёмки не отличить — мерить нечем."""
    for cand in (STAND_REAL, *STAND_REAL.parents):
        marker = cand / ".mezosync" / "mezosync.db"
        if marker.is_file() and marker.stat().st_size > 0:
            return cand
    return None


def caller_env():
    """Среда ВЫЗЫВАЮЩЕГО — то, что нарочная поломка П15 возвращает проверке старта."""
    return dict(os.environ, **SAFE_ENV)


def start_under_caller_states(make_env=None):
    """Проверка старта при трёх состояниях MEZO_CONTAINER у вызывающего: снята · контейнер самого стенда ·
    посторонний пустой каталог (внутри стенда). Состояние ставится ВРЕМЕННОЙ подменой os.environ и в
    finally возвращается прежнее: исход не зависит от того, из какой среды запущена сама приёмка.
    Вернёт [(название состояния, код, инструмент-неудачник или None)]."""
    foreign = STAND / "foreign-container"
    foreign.mkdir(exist_ok=True)
    states = [("снята", None), ("= контейнер стенда", str(STAND_REAL)), ("посторонний пустой каталог", str(foreign))]
    had = os.environ.get("MEZO_CONTAINER")
    res = []
    try:
        for name, value in states:
            if value is None:
                os.environ.pop("MEZO_CONTAINER", None)
            else:
                os.environ["MEZO_CONTAINER"] = value
            code, tool, _out = tools_start(start_tools(), make_env)
            res.append((name, code, tool))
    finally:
        if had is None:
            os.environ.pop("MEZO_CONTAINER", None)
        else:
            os.environ["MEZO_CONTAINER"] = had
    return res


def states_said(res):
    return " · ".join(f"{name}: код {code}" + (f" ({tool.name})" if tool else "") for name, code, tool in res)


def case_8_1(_t):
    """Карточка 837: проверка старта даёт ОДИН исход (все стартовали, код 0) при любом MEZO_CONTAINER вызывающего."""
    res = start_under_caller_states()
    codes = {code for _n, code, _t2 in res}
    return codes == {0}, f"инструменты стартуют при трёх состояниях среды вызывающего — {states_said(res)}"


def break_caller_env():
    """П15: проверке старта возвращена среда вызывающего. Это поломка САМОЙ приёмки (её функции запуска),
    а не копии инструмента. Обязана не пройти случай ⑧-1 по состоянию «снята».

    Когда над стендом лежит контур, мерить нечем — это третий исход, а не провал: функция говорит
    «НЕ ИЗМЕРЕНО» и возвращает None («не мерилась»). Приёмку она НЕ завершает: код выхода решается
    внизу, где видны провалы случаев и остальных поломок, — провал (код 1) сильнее, чем «нечем мерить»
    (код 2). Ранний выход отсюда прятал настоящий провал за кодом 2 (замечание З1 приёмки COORD)."""
    above = container_above_stand()
    if above is not None:
        print(f"⛔ НЕ ИЗМЕРЕНО: поломку П15 этим стендом не различить — над стендом лежит контур {above}: "
              "при снятой MEZO_CONTAINER инструмент находит его по расположению и стартует при любой среде.")
        return None
    res = start_under_caller_states(make_env=caller_env)
    by_name = {n: (c, t) for n, c, t in res}
    started = by_name["= контейнер стенда"][0] == 0
    check("П15-0", started, f"поломанная проверка старта запустилась: при MEZO_CONTAINER = контейнер стенда "
                            f"код {by_name['= контейнер стенда'][0]} (ждали 0)", "КОНТР.")
    case_ok = {c for _n, c, _t in res} == {0}
    print(f"   · на поломке П15: ⑧-1 {'ПРОШЁЛ' if case_ok else 'не прошёл'} — {states_said(res)}")
    foreign_code = by_name["посторонний пустой каталог"][0]
    if foreign_code == 0:
        print("   · сведение: при состоянии «посторонний пустой каталог» поломанная проверка проходит МОЛЧА "
              "(код 0, чужой контейнер не замечен) — провал случая требуется по состоянию «снята»")
    unset_code = by_name["снята"][0]
    good = started and unset_code != 0
    check("П15", good,
          "поломка П15 — проверке старта возвращена среда вызывающего вместо среды стенда (подменена функция "
          "самой приёмки, копия инструмента не тронута) — валит случай ⑧-1: при снятой MEZO_CONTAINER "
          f"инструмент {'не стартует (код ' + str(unset_code) + ')' if unset_code != 0 else 'СТАРТУЕТ — поломка не поймана'}",
          "РАЗЛ.")
    return good


CASES = [
    ("④-1", "РАЗЛ.", case_4_1, "раздел выше порога → сжатие: печать и база сходятся"),
    ("④-2", "РАЗЛ.", case_4_2, "раздел ниже порога → уносить нечего"),
    ("④-3", "КОНТР.", case_4_3, "признака порога нет"),
    ("④-4", "РАЗЛ.", case_4_4, "холостой прогон"),
    ("④-5", "РАЗЛ.", case_4_5, "permanent и warm не тронуты"),
    ("④-6", "КОНТР.", case_4_6, "повтор сжатия"),
    ("④-7", "КОНТР.", case_4_7, "чужая рука"),
    ("④-8", "РАЗЛ.", case_4_8, "база без поля слоя"),
    ("④-9", "РАЗЛ.", case_4_9, "одна запись больше порога"),
    ("④-10", "РАЗЛ.", case_4_10, "порядок ухода"),
    ("④-11", "КОНТР.", case_4_11, "пересборка без правки текста"),
    ("④-12", "РАЗЛ.", case_4_12, "разделы без записей названы"),
    ("④-13", "РАЗЛ.", case_4_13, "свежие записи не уходят, пока есть старше"),
    ("④-14", "РАЗЛ.", case_4_14, "два раздела с противоположным направлением времени"),
    ("④-15", "РАЗЛ.", case_4_15, "свежие сами больше порога — не уходят вовсе"),
    ("④-16", "РАЗЛ.", case_4_16, "записи без часа, появившиеся сегодня и вчера, свежие"),
    ("⑥-1", "РАЗЛ.", case_6_1, "три слоя одним вызовом"),
    ("⑥-2", "РАЗЛ.", case_6_2, "ПРАВО и право"),
    ("⑥-3", "РАЗЛ.", case_6_3, "карточка #462"),
    ("⑥-4", "КОНТР.", case_6_4, "--layer warm"),
    ("⑥-5", "КОНТР.", case_6_5, "база без поля слоя: поиск"),
    ("⑥-6", "РАЗЛ.", case_6_6, "три слова врозь + --layer warm (частичное совпадение)"),
    ("②-1", "РАЗЛ.", case_2_1, "устаревшая ожидаемая версия"),
    ("②-2", "РАЗЛ.", case_2_2, "свежая ожидаемая версия"),
    ("③-1", "РАЗЛ.", case_3_1, "файл старше записи раздела"),
    ("③-2", "РАЗЛ.", case_3_2, "свежий файл"),
    ("⑦-1", "РАЗЛ.", case_7_1, "база «без слоя» на деле без слоя — запросом к схеме"),
    ("⑧-1", "РАЗЛ.", case_8_1, "проверка старта не зависит от MEZO_CONTAINER вызывающего"),
]
BY_NUM = {c[0]: c[2] for c in CASES}

failures = []


def check(num, ok, said, kind=""):
    tag = f"[{kind}] " if kind else ""
    print(f"{'✅' if ok else '🔴'} {num} {tag}{said}")
    if not ok:
        failures.append(f"{num} {said}")
    return ok


def safe(fn, T):
    """Случай, упавший исключением, — провал с причиной, а не обрыв всей приёмки."""
    try:
        return fn(T)
    except AssertionError:
        raise                       # вызов вне стенда — не провал случая, а сорванная приёмка
    except Exception as e:          # noqa: BLE001
        return False, f"случай упал: {type(e).__name__}: {e}"


try:
    TEMPLATES = build_templates()
    print(f"   стенд: подставные базы «со слоем» и «без слоя» готовы; шаг схемы наведён файлом "
          f"{MIGRATION.name} из испытуемого дерева")
    print(f"   схема источника (MEZO_LIVE_DB): {source_said()}")

    # предварительно: инструменты стартуют
    start_code, start_tool, start_out = tools_start(TOOLS)
    if start_code != 0:
        print(f"⛔ НЕ ЗАПУСТИЛАСЬ: {start_tool.name} не стартовал (код {start_code}):\n{start_out[:600]}")
        sys.exit(mezo_stand.finish(2))

    healthy = Ctx(dict(TOOLS))
    results = {}
    for num, kind, fn, _name in CASES:
        ok, said = safe(fn, healthy)
        results[num] = ok
        check(num, ok, said, kind)

    # ══ ОБРАТНЫЙ ХОД: пять нарочных поломок в КОПИЯХ инструментов ═════════════════════════
    print()
    print("── нарочные поломки: приёмка сама правит КОПИЮ инструмента на стенде ──")
    breaks_ok = 0
    # (поломка → какой инструмент подменён; случай, который обязан не пройти; те, что обязаны пройти)
    PLAN = {"П1": ("②-1", ["③-1", "④-1", "⑥-1"]), "П2": ("③-1", ["②-1"]),
            "П3": ("⑥-1", ["②-1"]), "П4": ("④-1", ["⑥-1"]),
            "П5": ("⑥-6", ["⑥-1", "②-1"]),
            "П6": ("④-13", ["④-14", "④-10", "④-1"]),
            "П7": ("④-14", ["④-13", "④-10", "④-1"]),
            "П8": ("④-15", ["④-13", "④-16", "④-1"]),
            "П9": ("④-16", ["④-15", "④-13", "④-1"]),
            "П10": ("④-16", ["④-15", "④-13", "④-1"])}
    for label, (tool_name, anchor, replacement) in BREAKS.items():
        src = next(p for p in TOOLS.values() if p.name == tool_name)
        bdir = STAND / f"broken-{label}"
        copy = mezo_stand.copy_tool(src, bdir)
        # соседи, подключаемые по пути файла, а не по имени, копируются отдельно
        if tool_name == "find-phoenix.py":
            mezo_stand.copy_tool(SCRIPTS / "read-phoenix.py", bdir)
            mezo_stand.copy_tool(MEMORY_TOOLS / "memory-archive.py", bdir)
        if tool_name == "memory-records.py":
            mezo_stand.copy_tool(MEMORY_TOOLS / "memory-archive.py", bdir)
            mezo_stand.copy_tool(GUARD, bdir)
        text = copy.read_text(encoding="utf-8")
        hits = text.count(anchor)
        if hits != 1:
            print(f"⛔ НЕ ЗАПУСТИЛАСЬ: якорь поломки {label} нашёлся {hits} раз (ждали ровно один) в "
                  f"{tool_name}. Это НЕ «защита цела»: без поломки обратный ход ничего не доказывает.")
            print(f"   якорь: {anchor.strip()[:120]}")
            sys.exit(mezo_stand.finish(2))
        copy.write_text(text.replace(anchor, replacement), encoding="utf-8")
        tools = dict(TOOLS)
        key = {"save-phoenix.py": "save", "find-phoenix.py": "find", "memory-records.py": "records"}[tool_name]
        tools[key] = copy
        broken = Ctx(tools)

        # «поломанная копия ЗАПУСТИЛАСЬ»: числа, а не падение
        if label in ("П1", "П2"):
            db = new_db("layered")
            code, out = save_file(broken, db, "plan", save_body(500, "проба поломки"), "probe")
            started = code == 0 and "OK phoenix/" in out
            said = f"поломанная копия запустилась: код {code} (ждали 0) · строка записи есть: " \
                   f"{'да' if 'OK phoenix/' in out else 'НЕТ'}"
        elif label in ("П3", "П5"):
            db = new_db("layered")
            if label == "П3":
                plant_three(db, "хризолит")
                code, out = call(broken.t["find"], db, "хризолит")
            else:
                plant(db, "state", [rec(300, "## Пара", body="## Пара\nздесь про хризолит и про гранат\n")])
                code, out = call(broken.t["find"], db, "хризолит гранат аметист", "--layer", "warm")
            m = re.search(r"ОТВЕТ: (\d+) записей", out)
            started = code == 0 and m is not None and int(m.group(1)) >= 1
            said = f"поломанная копия запустилась: код {code} (ждали 0) · записей в ответе " \
                   f"{m.group(1) if m else 'нет строки ответа'}"
        else:
            limit = volume_limit()
            db = new_db("layered")
            plant(db, "state", over_threshold_records(limit))
            code, out = call(broken.t["records"], db, "--section", "state", "--сжать")
            m = re.search(r"унесено (\d+) записей", out)
            started = code == 0 and m is not None and int(m.group(1)) > 0
            said = f"поломанная копия запустилась: код {code} (ждали 0) · в печати унесено " \
                   f"{m.group(1) if m else 'строки итога нет'}"
        check(f"{label}-0", started, said, "КОНТР.")

        own, others = PLAN[label]
        own_ok, own_said = safe(BY_NUM[own], broken)
        other_res = [(n,) + safe(BY_NUM[n], broken) for n in others]
        good = started and (not own_ok) and all(r[1] for r in other_res)
        print(f"   · на поломке {label}: {own} {'ПРОШЁЛ' if own_ok else 'не прошёл'} — {own_said}")
        for n, ok_n, said_n in other_res:
            print(f"   · на поломке {label}: {n} {'прошёл' if ok_n else 'НЕ ПРОШЁЛ'} — {said_n}")
        check(label, good,
              f"поломка валит РОВНО свой случай: не прошёл {own if not own_ok else 'никто (ждали ' + own + ')'}"
              f" · прошли {', '.join(n for n, ok_n, _s in other_res if ok_n) or 'никто'}"
              f" (ждали {', '.join(others)})", "РАЗЛ.")
        breaks_ok += 1 if good else 0

    # ── П11…П14: поломки САМОЙ приёмки — построитель базы «без слоя» снимает не то (карточка #815, ③;
    # П12…П14 — замечание Н1 приёмки COORD: снято ли ТОЛЬКО заведённое шагом, по трём частям сличения)
    for _break in BUILDER_BREAKS:
        breaks_ok += 1 if builder_break(*_break) else 0
    # ── П15: поломка САМОЙ приёмки — проверке старта возвращена среда вызывающего (карточка 837)
    p15 = break_caller_env()
    p15_unmeasured = p15 is None        # над стендом лежит контур: поломку мерить нечем
    breaks_ok += 1 if p15 else 0
    breaks_n = len(BREAKS) + len(BUILDER_BREAKS) + 1

    def part(prefix):
        nums = [c[0] for c in CASES if c[0].startswith(prefix)]
        return sum(1 for n in nums if results.get(n)), len(nums)

    a, an = part("④")
    b, bn = part("⑥")
    s, sn = part("⑦")
    st, stn = part("⑧")
    k_nums = [c[0] for c in CASES if c[0][0] in "②③"]
    k = sum(1 for n in k_nums if results.get(n))
    print()
    print(f"ИТОГ: ④ {a} из {an} · ⑥ {b} из {bn} · ⑦ {s} из {sn} · ⑧ {st} из {stn} · ② ③ {k} из {len(k_nums)} · "
          f"поломки {breaks_ok} из {breaks_n}" + (" · П15 не измерена" if p15_unmeasured else ""))
    if failures:
        print(f"🔴 ПРОВАЛИЛОСЬ случаев: {len(failures)}")
        for f in failures:
            print(f"   · {f}")
        if p15_unmeasured:
            print("⛔ Сверх того НЕ ИЗМЕРЕНА поломка П15 (над стендом лежит контур). Сперва разбери провалы выше: "
                  "код выхода 1 — о них, а не о каталоге TEMP.")
    elif p15_unmeasured:
        print("⛔ НЕ ИЗМЕРЕНО: случаи и остальные поломки выше судились и прошли; не измерена только поломка П15. "
              "Запусти приёмку с каталогом TEMP вне контура (ACCEPTING-A-BRANCH.md: каталог рядом со стендом, "
              "а не внутри него).")
    else:
        print("✅ ВСЕ СЛУЧАИ ПРОШЛИ — сжатие пишет то, что печатает, свежие записи не уносит, "
              "поиск видит три слоя, защита записи раздела держит, база «без слоя» на деле без слоя, "
              "каждая поломка валит ровно свой случай.")
    print("⛔ Чего приёмка НЕ доказывает: она не гонит инструменты на живой базе и на её объёме "
          "(порог и слои судятся на посаженных записях); не судит, КАКИЕ записи роль захочет унести "
          "(порядок ухода проверен по номерам, а не по смыслу; час соседней записи на настоящей памяти "
          "ролей, день появления записей, переживших пересборку, и границу «вчера» у полуночи UTC она "
          "не судит — это прогон на копиях памяти, карточка #796, пункт ③); не проверяет поиск на записях из слов "
          "с «ё» и на словах, написанных иным корнем; причину переноса (--why) в базе не хранит и "
          "потому не проверяет.")
    if CONTOUR:
        print(f"⚠️ Установленные в контуре инструменты памяти (vnext-tools) эта приёмка НЕ испытывает: "
              f"в этом режиме они берутся из каталога приёмки {HERE.as_posix()}. Её итог говорит о них "
              f"ровно столько, сколько о любом другом каталоге, — то есть ничего (замечание Н2 приёмки COORD).")
    # три исхода: провал (1) сильнее, чем «нечем мерить» (2); «принято» (0) — только когда измерено всё
    sys.exit(mezo_stand.finish(1 if failures else (2 if p15_unmeasured else 0)))
finally:
    mezo_stand.release(STAND)
