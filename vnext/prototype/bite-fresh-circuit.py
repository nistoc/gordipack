# -*- coding: utf-8 -*-
r"""ПРИЁМКА СБОРКИ КОНТУРА ИЗ ШАБЛОНА (карточка #145).

КЛАСС: шаблон проверяли ЧТЕНИЕМ ФАЙЛОВ и прогоном СВОИХ приёмок по свежей базе — то есть
не тем, что получает потребитель. Первая же честная сборка (10.08 01:07–01:22 UTC) дала
СЕМЬ красных, и все были невидимы:
```
① контур — это ОДИН mezosync.db: ни одного скрипта. Роль не может вызвать ничего
② курсоры заведены в нижнем регистре ⇒ первая команда падает «роль COORD не в реестре»
③ версия схемы пуста: sсhema_version → (None,0,0) — контур не знает себя
④ сторожа читают базу РАЗРАБОТЧИКА ШАБЛОНА: путь машины впечатан в код
⑤ звенья ищутся в каталоге, которого у потребителя нет и не будет
⑥ звено приезжает без модуля, который зовёт ⇒ падает при первом запуске
⑦ зеркала правил нет, памяти ролей нет ⇒ три красных на пустом месте у первого читателя
```
⚖️ ЧТО ЭТА ПРИЁМКА СТЕРЕЖЁТ: контур, собранный ИЗ ШАБЛОНА, обязан быть РАБОЧИМ —
не «файлы на месте», а инструменты отвечают и сторожа судят СВОЮ базу.

⛔ Живой базы не касается: собирает контур во временном каталоге.
⛔ Число случаев печатает прогон.

СЛУЧАИ ⑪/⑫ (карточка #608, шаг 3, добавлены позже; ⑪б и «ВСЕ СЕМЬ» — возврат PROTO):
контур, собранный С ДОМЕНОМ (data-platform) из пакета, несущего базу правил
(rules/pack-rules.db), сразу получает опору правил пакета в meta.pack_rules_base и записывает
meta.pack_rule_sets ("universal" + взятый домен), а rules-from-pack.py --summary в нём тут же
показывает ВСЕ СЕМЬ чисел нулями — не три. Возврат PROTO: доменная сборка ловила «новых 3 ·
опоры нет 3» вместо нуля, потому что инструмент сравнивал контур со ВСЕМИ наборами пакета
(включая невзятый frontend-spa), а перекрытое доменом universal-описание читал как расхождение.
Повторный возврат PROTO (то же число дня): строка «снято» разведена по сторонам — «снято в
пакете» (removed) и «снято у вас» (retired-here — контур сам отключил правило); у
свежесобранного контура нечему быть снятым ни с одной стороны, оттого чисел семь, а не шесть.
Настоящий клон пакета сейчас без базы правил (её кладёт PROTO отдельно) — для своей проверки
случай строит ВРЕМЕННУЮ копию пакета и собирает её же строителем базу через --out (клон пакета
при этом НЕ открывается на запись ни разу). Если строитель базы сейчас не работает (его
дорабатывают) — случай печатает «неприменим: в пакете нет базы правил» и не красит остальную
приёмку. Делается ПОСЛЕДНИМ.
⚖️ С 25.09 (слово владельца 06:46:49 UTC «Новые — без будильников») пакет снимает правила
ритма сверок ПРИ СБОРКЕ, и ⑫ ждёт «снято у вас» = числу правил, снятых пакетом (ожидание
читается из rules/universal.sql), а шесть прочих чисел — нулями; ⑫-встречный снимает в копии
контура ещё одно правило и требует, чтобы суждение ⑫ это заметило.

СЛУЧАИ ⑬/⑭ (карточка #608, повторная приёмка Н1, возврат PROTO 2026-09-14 10:08 UTC):
⑬ — init-group.py с ОТНОСИТЕЛЬНЫМ --path (процесс запущен с рабочим каталогом-РОДИТЕЛЕМ
стенда, --path — только имя подкаталога) всё равно записывает опору правил пакета и
meta.pack_rule_sets, а последней строкой идёт «🎉», а не «готово» поверх непойманного отказа.
Прежде относительный путь уезжал В rules-from-pack.py НОВОГО (ещё не собранного) контура как
есть, а тот резолвит относительный --db от СВОЕГО корня — путь удваивался, опора не находила
базу. Поломка ⑬ — копия init-group.py БЕЗ резолва --path — живёт РЯДОМ (своим именем файла)
внутри копии пакета, а не поверх него: случаю ⑪ ниже ещё нужен целый init-group.py.
⑭ — если за прогон был хоть один ⛔ (соответствующий шаг — не fatal, сборка не падает),
голосом итога идёт «⚠️ … с отказами», а не «🎉»; код выхода сборки при этом НЕ меняется.
Отказ наводится порчей КОПИИ export-rules.py (зеркало правил, шаг 7в) во ВТОРОЙ временной
копии пакета, отдельной от той, что несёт ⑪/⑫/⑬ (своя копия, чтобы порча зеркала не
красила чужие случаи). Поломка ⑭ — условие «🎉 только без ⛔» отключено в копии
init-group.py, тоже своим именем файла рядом.

СЛУЧАЙ ⑮ (карточка #608, доводка по Н1, возврат PROTO 2026-09-14 10:41 UTC): отказ
rules-from-pack.py КОДОМ на шаге опоры (7б″) раньше шёл МИМО soft_failures — печаталась
строка «⚠️ опора правил пакета: … отказал», а голосом итога всё равно ехала «🎉»; вдобавок,
пока голос итога чинили первый раз, ветка «⚠️ … с отказами» обрывала функцию сразу за собой
и роль теряла подсказки «ПРОВЕРЬ ЗАПУСКОМ»/«следующий шаг» — эта доводка проверяет ОБЕ
починки разом: голос итога честен, а подсказки печатаются при любом исходе. ТРЕТЬЯ временная
копия пакета — export-rules.py в ней цел, портится только rules-from-pack.py. Поломка ⑮ —
soft_failures.append у отказа опоры снят обратно.

②б — собранный контур проходит проверку стенда приёмщика (vnext/tools/check-stand.py: judge_tools), а без одной программы
она её называет. Иначе программа, которую сборщик в контур не кладёт, делала бы негодным каждый стенд со свежим контуром. И обратно:
перечень таких программ, который проверка читает у сборщика, — ровно то, чего он не положил: лишняя в нём спрятала бы нехватку.

Каталог контура случая ⑬ зовётся не .mezosync, а строки hook ведут только туда: ⑬б ждёт, что сборка назвала это причиной и
настроек рядом с контуром не завела. Поломка — копия init-group.py, где эта строка не печатается; она последняя в прогоне.

⑳ (карточка #661, 26.09) — свежий контур рождается в режиме WAL: судим по PRAGMA journal_mode
самой базы и по строке сборки «Режим журнала: wal». Поломка ⑳ — копия init-group.py, которая
спрашивает режим, но не просит WAL (сборка до карточки): база в журнале отката, сборка говорит
«НЕ переключён».

㉑ (карточка #677, этап Э3, 05.10) — шаг без изменения схемы (перечень NOT_SCHEMA_STEPS в
schema_step_order.py) лежит в migrations/ законно: основная сборка называет его строкой «ℹ️»,
отставшим не считает и отвечает «🎉». Поломка ㉑ — перечень опустошён в копии пакета: шаг снова
«отставший», сборка «с отказами».

㉓ (М2 и М3 — находка OPSSRE при приёмке карточки #696, записка #5840; Э6, карточка #680) —
свежий контур несёт КАЖДУЮ таблицу и индекс, которые дают прежний файл базовой схемы (второй
по номеру) и файлы шагов, уже вошедшие в базу (все в migrations/, кроме STEPS и
NOT_SCHEMA_STEPS). С базой v6 эти объекты лежат в mezosync_v6.sql статикой, и выпавший из файла
объект сборка не замечала: код 0, «🎉», полный набор 37 из 37. Самый свежий файл схемы в эталон
НЕ берётся — иначе эталон пропадал бы вместе с объектом. Поломки ㉓ — из копии файла базовой
схемы убрана таблица hint_seen (М2), затем индекс idx_addressee_msg (М3), затем таблица
bridge_reviewed: случай обязан назвать ровно пропавшее имя. Третья поломка охраняет само решение
«прежний файл схемы, а не самый свежий»: hint_seen и idx_addressee_msg эталон получает ещё и из
шагов, поэтому правка `[schemas[-2]]` → `[schemas[-1]]` оставляла М2 и М3 пройденными, а случай
слепым на объектах, которых нет ни в одном шаге (19 из 69 на 17.10). bridge_reviewed — как раз
такой: её имени нет ни в одном файле migrations/, и это проверяется в коде перед поломкой
(приёмка COORD, записка #5898).
⚖️ Граница эталона: имя, собранное подстановкой (`{TABLE}` в 20260830-lease-waits), разбору
не видно; объекты, снятые неявно (индексы таблицы, удалённой DROP TABLE), он не вычитает.

ОСТАНОВКА ПОСРЕДИ ПРОГОНА (записка #5879, слово COORD записка #5881): если нарочную поломку
поставить не во что (якорь в испытуемом не найден), приёмка печатает итог дошедших случаев —
«НЕ ПРИНЯТА», сколько дошло и сколько провалено — и только потом строку «⛔ НЕ ЗАПУСТИЛАСЬ».
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mezo_paths  # пути машины ВЫВОДЯТСЯ, не впечатаны (карточка #208)
import mezo_stand  # noqa: E402 — временный каталог убирается при успехе, сохраняется при провале
import mezo_target  # noqa: E402 — испытуемое через общий выбор копии

import importlib.util
import json
import os
import re
import shutil
import subprocess
import pathlib
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
# шаблон ищем по известным раскладкам — тот же приём, что у звеньев (#145)
CANDIDATES = [mezo_paths.template_root(), HERE.parent.parent / "gordipack",
              HERE.parent / "gordipack"]
PACK = next((p for p in CANDIDATES if (p / "scripts" / "init-group.py").exists()), None)
if PACK is None:
    print(f"⛔ ШАБЛОНА НЕТ ни в одном из мест: {[str(c) for c in CANDIDATES]}"
          " — отказ мерить, не «чисто»")
    sys.exit(mezo_stand.finish(2))

CASES = 0
DIFFER = 0
FAILED = 0


def case(title, verdict, detail, differ=False):
    global CASES, DIFFER, FAILED
    CASES += 1
    DIFFER += bool(differ)
    FAILED += not verdict
    print(f"{'✅' if verdict else '🔴'} {title}")
    print(f"   {detail}")
    return verdict


def stop_unrunnable(reason: str):
    """Остановка посреди прогона: нарочную поломку поставить не во что — якорь в испытуемом не
    найден. Итог дошедших случаев печатается ДО строки об остановке. Иначе последней строкой
    стояло «не запустилась» после случаев, которые уже поймали дефект, и читающий решал, что
    сломана приёмка, а не испытуемое (замечание OPSSRE при приёмке М4, записка #5879: копия
    с поломкой шага доставки — ㉒ провален, затем «⛔ НЕ ЗАПУСТИЛАСЬ»; слово COORD, записка #5881)."""
    print()
    if FAILED:
        print(f"🔴 СБОРКА НЕ ПРИНЯТА — дошло случаев {CASES}, провалено {FAILED} (они выше); "
              "до конца прогон не дошёл — причина последней строкой")
    else:
        print(f"🔴 СБОРКА НЕ ПРИНЯТА — дошло случаев {CASES}, провалов среди них нет, но до конца "
              "прогон не дошёл — причина последней строкой")
    sys.exit(reason)


# ── случай ⑫: что пакет снимает при сборке, что снято в контуре, что говорит сверка ──────
# 🪤 Точка с запятой встречается ВНУТРИ строк причины снятия («…не заводить; вернуть…»),
# поэтому оператор не режется по «;» — ищется ближайший «WHERE rule_key IN (…)» после
# «SET status = 'revoked'».
BIRTH_REVOKE = re.compile(
    r"UPDATE\s+rules\s+SET\s+status\s*=\s*'revoked'.*?WHERE\s+rule_key\s+IN\s*\(([^)]*)\)",
    re.S | re.I)
SUMMARY_ZEROS = ("новых 0", "изменено в пакете 0", "уточнено у вас 0", "с обеих сторон 0",
                 "опоры нет 0", "снято в пакете 0")


def birth_revoked_keys(pack: pathlib.Path) -> set:
    """Ключи правил, которые пакет снимает ПРИ СБОРКЕ (блок в rules/universal.sql)."""
    text = (pack / "rules" / "universal.sql").read_text(encoding="utf-8")
    keys = set()
    for m in BIRTH_REVOKE.finditer(text):
        keys |= set(re.findall(r"'([^']+)'", m.group(1)))
    return keys


def revoked_rule_keys(db: pathlib.Path) -> set:
    """Ключи правил контура, у которых статус не «действует»."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        if "status" not in [r[1] for r in con.execute("PRAGMA table_info(rules)")]:
            return set()
        return {r[0] for r in con.execute(
            "SELECT rule_key FROM rules WHERE COALESCE(status, 'active') <> 'active'")}
    finally:
        con.close()


def revoke_one_more(db: pathlib.Path):
    """Снять в КОПИИ контура ещё одно действующее правило; вернуть его ключ (None — нечего)."""
    con = sqlite3.connect(str(db))
    try:
        row = con.execute("SELECT rule_key FROM rules WHERE COALESCE(status, 'active') = 'active' "
                          "ORDER BY rule_key LIMIT 1").fetchone()
        if row is None:
            return None
        con.execute("UPDATE rules SET status = 'revoked', revoked_at = '2026-09-25 00:00 UTC', "
                    "revoked_by = 'owner', revoked_reason = 'проба приёмки: встречный к ⑫' "
                    "WHERE rule_key = ?", (row[0],))
        con.commit()
        return row[0]
    finally:
        con.close()


def summary_matches_birth(out: str, retired_here: int) -> bool:
    """Сверка с пакетом: шесть чисел — нули, «снято у вас» — ровно retired_here."""
    return (all(z in out for z in SUMMARY_ZEROS)
            and re.search(rf"снято у вас {retired_here}(?!\d)", out) is not None)


def copy_pack_subdir(pack: pathlib.Path, name: str, dest_dir: pathlib.Path,
                     ignore_names=("__pycache__", "pack-rules.db")) -> list[str]:
    """Копия ОДНОГО подкаталога пакета (`rules`/`schema`/`scripts`/`templates`/`vnext`) из
    `pack` в `dest_dir / name` — ЕДИНЫЙ помощник для ВСЕХ мест, где приёмка копирует пакет
    (возврат COORD по приёмке карточки #633, 15.09).

    ⚡ НАХОДКА COORD. Рабочая копия пакета на диске может нести файл, которого НЕТ в git —
    владелец прямо велел его ХРАНИТЬ, не коммитить и не удалять (пример: живой
    `schema/mezosync_v6.sql`). Простой `shutil.copytree` тащит такой файл в копию приёмки,
    и копия перестаёт быть тем, что получает СОСЕД (тот берёт пакет ЧЕРЕЗ git — clone/pull,
    неотслеживаемого файла у него нет и не будет). Живой случай: `mezosync_v6.sql` уже несёт
    таблицы памяти статикой в самой схеме — поломка ⑯ (init-group не применяет шаги схемы)
    переставала краситься: таблицы приехали НЕ ОТ ШАГОВ, а от файла схемы, которого сосед
    не увидит вовсе.
    ⇒ Копия ЛЮБОГО подкаталога пакета берёт ТОЛЬКО файлы, отслеживаемые git (`git ls-files`),
    — КОГДА `pack` является рабочей копией git (есть `.git`). Git недоступен, или `pack` —
    не рабочая копия, — копируем ЦЕЛИКОМ, как раньше, и говорим об этом строкой: молчаливый
    откат к старому поведению был бы неотличим от намеренного решения.

    Возвращает список путей (relative to `pack`, вида `schema/mezosync_v6.sql`), которые НЕ
    поехали в копию из-за фильтра — пусто, если фильтр не применялся или ничего не отсеял.
    """
    src = pack / name
    if not src.is_dir():
        return []
    dest = dest_dir / name
    if not (pack / ".git").exists():
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns(*ignore_names))
        print(f"ℹ️ копия пакета: {pack} — не рабочая копия git (нет .git), {name}/ скопирован "
              f"ЦЕЛИКОМ, как раньше")
        return []
    r = subprocess.run(["git", "-C", str(pack), "ls-files", name],
                       capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns(*ignore_names))
        print(f"ℹ️ копия пакета: git ls-files отказал (код {r.returncode}) — {name}/ скопирован "
              f"ЦЕЛИКОМ, как раньше")
        return []
    tracked = {line.strip() for line in r.stdout.splitlines() if line.strip()}
    skipped: list[str] = []
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in ignore_names]
        for fname in files:
            if fname in ignore_names:
                continue
            fp = pathlib.Path(root) / fname
            rel = fp.relative_to(pack).as_posix()
            if rel in tracked:
                target = dest_dir / pathlib.Path(rel)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(fp, target)
            else:
                skipped.append(rel)
    for rel in skipped:
        print(f"ℹ️ копия пакета: {rel} не отслеживается git — сборка приёмки его не берёт: "
              f"сосед получает пакет из git")
    return skipped


# ── ГОТОВАЯ СБОРКА СЛУЖБЫ ДЛЯ КОПИЙ ПАКЕТА ──
# Копия пакета берёт только то, что отслеживает git, — готовой сборки службы (vnext/service/wall-build)
# в ней нет, и init-group.py из такой копии собирает службу из исходников сам (dotnet build — секунды
# на КАЖДУЮ сборку контура). Сборок контура из копий здесь около двух десятков: без общей сборки приёмка
# подходит вплотную к пределу 300 с полного набора (замер 03.12.2026: 295 с отдельным запуском, в полном
# наборе — обрыв по пределу).
# ⇒ Из исходников службу собирает ОДНА сборка контура — первая из копии пакета (случай ⑪а): это путь
# соседа, получившего пакет из git. Вставшая сборка затем кладётся в копии пакета туда, где установка
# ищет готовую (vnext/service/wall-build/<имя>/). Годность такой сборки установка судит сама — по отпечатку
# исходников и суммам файлов: копия с другими исходниками службы её не возьмёт и соберёт свою.
WALL_SEED = {"folder": None}


def remember_wall(mez: pathlib.Path) -> None:
    """Запомнить сборку службы, вставшую в контур `mez`. Запоминается первая; дальше не меняется."""
    if WALL_SEED["folder"] is not None:
        return
    try:
        name = (mez / "wall" / "current.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return
    if name and (mez / "wall" / name).is_dir():
        WALL_SEED["folder"] = mez / "wall" / name


def seed_wall(pack_dir: pathlib.Path) -> None:
    """Положить запомненную сборку службы в копию пакета как готовую. Класть нечего — копия соберёт сама."""
    folder = WALL_SEED["folder"]
    service = pack_dir / "vnext" / "service"
    if folder is None or not service.is_dir():
        return
    dest = service / "wall-build" / folder.name
    if not dest.exists():
        shutil.copytree(folder, dest)
        print(f"ℹ️ копия пакета {pack_dir.name}: готовая сборка службы {folder.name} положена из уже собранного "
              f"контура — повторной сборки из исходников в этой копии не будет")


# ⏱ ПРЕДЕЛ СБОРЩИКА БАЗЫ ПРАВИЛ — по замеру (записка #5905, записка #5909). Сборщик читает ВСЮ
# историю git пакета (git log/show по каждому файлу правил на каждый commit): время растёт с
# историей и плавает с нагрузкой машины. 17.10 отдельно, без приёмки: 469 с на чистом worktree,
# 522 с с правкой в рабочем каталоге. Прежний предел 300 с за день трижды оборвал прогон
# traceback'ом TimeoutExpired на ⑪ — до ㉓ не доходили; OPSSRE с пределом 900 с прошла 44 из 44.
# Запас — больше двух замеренных максимумов. Время сборщика печатается строкой «ℹ️ сборщик…»:
# по ней видно, когда запас кончается, раньше, чем прогон оборвётся.
RULES_DB_BUILD_LIMIT = 1200


def build_pack_copy_with_rules_db(dest: pathlib.Path) -> tuple[bool, str]:
    """Временная копия пакета (карточка #608, шаг 3) — С БАЗОЙ ПРАВИЛ, даже когда её нет
    в самом клоне (сейчас нет — её кладёт PROTO отдельным ходом; см. отчёт задачи).

    ЗАЧЕМ КОПИЯ, А НЕ ПРЯМО PACK: писать rules/pack-rules.db прямо в клон запрещено
    («rules/pack-rules.db в клоне не создавать») — сборщик пишет ТОЛЬКО в dest (--out),
    а в PACK ходит ИСКЛЮЧИТЕЛЬНО на чтение (git log/show для истории правил). rules-from-
    pack.py и init-group.py в самом PACK — ещё БЕЗ переезда шага 3 (эта поставка его
    отдельно не переносит, см. «ЧЕГО НЕ ДЕЛАТЬ» задачи) — поэтому копия получает СВЕЖИЕ
    копии обоих ОТСЮДА (mezo_target.scripts_root()), иначе она проверяла бы вчерашнее.

    Возвращает (True, "") при успехе; (False, причина) — сборщик базы правил (в разработке
    параллельно, карточка #608) не смог собрать — это НЕ повод чинить его отсюда.
    Не уложился в RULES_DB_BUILD_LIMIT — остановка с итогом дошедших случаев (stop_unrunnable).
    """
    builder = PACK / "vnext" / "tools" / "build-pack-rules-db.py"
    if not builder.exists():
        return False, f"в пакете нет сборщика базы правил ({builder})"
    for name in ("rules", "schema", "scripts", "templates", "vnext"):
        copy_pack_subdir(PACK, name, dest)
    if not (dest / "scripts").is_dir():
        return False, "у пакета нет scripts/ — копировать нечего"
    tested = mezo_target.scripts_root()
    for tool_name in ("rules-from-pack.py", "init-group.py"):
        tool = tested / tool_name
        if tool.exists():
            shutil.copy2(tool, dest / "scripts" / tool_name)
    started = time.monotonic()
    try:
        r = subprocess.run(
            [sys.executable, str(builder), "--pack-root", str(PACK), "--out",
             str(dest / "rules" / "pack-rules.db")],
            capture_output=True, text=True, encoding="utf-8", timeout=RULES_DB_BUILD_LIMIT)
    except subprocess.TimeoutExpired:
        # Обрыв по пределу — не «неприменим»: тот молча убрал бы из счёта ⑪ и всё после него.
        stop_unrunnable(f"⛔ НЕ ДОШЛА ДО КОНЦА: сборщик базы правил {builder.name} не уложился в предел "
                        f"{RULES_DB_BUILD_LIMIT} с — случай ⑪ и все после него не проверены. Время "
                        f"сборщика отдельно: python {builder} --pack-root {PACK} --out <файл>")
    print(f"ℹ️ сборщик базы правил: {time.monotonic() - started:.0f} с (предел {RULES_DB_BUILD_LIMIT} с)")
    if r.returncode != 0:
        reason = ((r.stderr or "") + (r.stdout or "")).strip().splitlines()
        return False, (reason[-1] if reason else f"код {r.returncode}, без сообщения")
    return True, ""


# ── случай ㉓: структура свежего контура против эталона, НЕЗАВИСИМОГО от файла базовой схемы ──
# Имя объекта берётся, только если за ним идёт «(», ON, USING или AS: так не ловятся подстановки
# f-строк (`{TABLE}`, `ix_{TABLE}_…`) и русский текст комментариев («CREATE TABLE на куски»).
SCHEMA_OBJECT_CREATE = re.compile(
    r"CREATE\s+(?:UNIQUE\s+)?(?:VIRTUAL\s+)?(TABLE|INDEX)\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    r"[\"'`\[]?([A-Za-z_][A-Za-z0-9_]*)[\"'`\]]?(?=\s*\(|\s+ON\b|\s+USING\b|\s+AS\b)", re.I)
SCHEMA_OBJECT_RENAME = re.compile(
    r"ALTER\s+TABLE\s+[\"'`\[]?([A-Za-z_][A-Za-z0-9_]*)[\"'`\]]?\s+RENAME\s+TO\s+"
    r"[\"'`\[]?([A-Za-z_][A-Za-z0-9_]*)", re.I)
SCHEMA_OBJECT_DROP = re.compile(
    r"DROP\s+(TABLE|INDEX)\s+(?:IF\s+EXISTS\s+)?[\"'`\[]?([A-Za-z_][A-Za-z0-9_]*)", re.I)


def schema_file_number(path: pathlib.Path) -> int:
    """Номер файла схемы `mezosync_vN.sql` — тот же разбор, что у случая ⑯."""
    return int("".join(ch for ch in path.stem.split("_v")[-1] if ch.isdigit()) or 0)


def folded_schema_reference(pack: pathlib.Path) -> tuple[dict, str, int]:
    """Эталон случая ㉓: таблицы и индексы, которые дают ПРЕЖНИЙ файл базовой схемы (второй
    по номеру) и файлы шагов, уже вошедшие в базу, — все в migrations/, кроме
    schema_step_order.STEPS и NOT_SCHEMA_STEPS (их сборка применяет сама или не применяет вовсе).
    Самый свежий файл схемы в эталон НЕ берётся: объект, выпавший из него, иначе выпадал бы
    и из эталона.
    Имя, которое шаг лишь переименовывает (`x_new … RENAME TO x`) или удаляет и в том же файле
    не создаёт заново, в эталон не идёт.
    Возвращает ({(вид, имя): файл-источник}, имя прежнего файла схемы, число файлов шагов);
    пустой эталон — если файлов схемы меньше двух."""
    schemas = sorted((pack / "schema").glob("mezosync_v*.sql"), key=schema_file_number)
    if len(schemas) < 2:
        return {}, "", 0
    spec = importlib.util.spec_from_file_location(
        "schema_step_order_bite23", pack / "scripts" / "schema_step_order.py")
    order = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(order)
    applied_by_build = set(order.STEPS) | set(getattr(order, "NOT_SCHEMA_STEPS", ()))
    folded = [p for p in sorted((pack / "scripts" / "migrations").glob("*.py"))
              if p.stem not in applied_by_build]
    reference: dict = {}
    renamed_away: set = set()
    for src in [schemas[-2]] + folded:
        body = src.read_text(encoding="utf-8")
        renames = SCHEMA_OBJECT_RENAME.findall(body)
        renamed_away |= {old for old, _ in renames}
        created = {(kind.lower(), name) for kind, name in SCHEMA_OBJECT_CREATE.findall(body)}
        created |= {("table", new) for _, new in renames}
        dropped = {(kind.lower(), name) for kind, name in SCHEMA_OBJECT_DROP.findall(body)}
        for key in created:
            reference.setdefault(key, src.name)
        for key in dropped - created:
            reference.pop(key, None)
    for old in renamed_away:
        reference.pop(("table", old), None)
    return reference, schemas[-2].name, len(folded)


def missing_schema_objects(db: pathlib.Path, reference: dict) -> set:
    """Объекты эталона, которых нет в базе контура (вид и имя — как в sqlite_master)."""
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        present = set(con.execute("SELECT type, name FROM sqlite_master"))
    finally:
        con.close()
    return {key for key in reference if key not in present}


def told_hooks_not_placed(out: str, mez: pathlib.Path) -> bool:
    """Каталог контура зовётся не .mezosync: названа причина, почему hook не поставлены, и настроек рядом с ним нет."""
    return (f"hook контура не поставлены: каталог зовётся «{mez.name}»" in out
            and not (mez.parent / ".claude" / "settings.json").exists())


def describe_objects(objects) -> str:
    """Перечень объектов для строки случая: «table hint_seen, index idx_…» либо «ничего»."""
    return ", ".join(f"{kind} {name}" for kind, name in sorted(objects)) if objects else "ничего"


def main() -> int:
    ok = True
    tmp = mezo_stand.new("bite-fresh-")
    env = mezo_stand.stand_env(tmp)  # среда закреплена за стендом: MEZO_CONTAINER вызывающего сюда не доезжает (записка #5096)
    try:
        mez = tmp / ".mezosync"
        r = subprocess.run([sys.executable, str(PACK / "scripts" / "init-group.py"),
                            "--name", "bite", "--path", str(mez), "--roles", "coord"],
                           capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
        out = (r.stdout or "") + (r.stderr or "")
        remember_wall(mez)  # запас на случай, когда блок ⑪ ниже неприменим: тогда копии возьмут эту сборку

        # ① СБОРКА ВООБЩЕ ПРОХОДИТ И НЕ ГОВОРИТ ДВУМЯ ГОЛОСАМИ
        ok &= case("① сборка завершается успехом и без «готово» поверх «не цел»",
                   r.returncode == 0 and not ("⛔ СБОРКА НЕ ПРИНЯТА" in out),
                   f"код {r.returncode}; два голоса про один исход — класс, уже оплаченный"
                   " аварийным выходом 09.08", differ=True)

        # ② ИНСТРУМЕНТЫ ДОЕХАЛИ. Без них «контур» — это файл базы.
        tools = sorted((mez / "scripts").glob("*.py")) if (mez / "scripts").is_dir() else []
        ok &= case("② инструменты доехали в контур",
                   len(tools) > 20,
                   f"скриптов {len(tools)} (ждём >20); до 10.08 сборка клала ОДИН .db",
                   differ=True)

        # ②б ПРОВЕРКА СТЕНДА ПРИЁМЩИКА согласна со сборщиком: контур годен таким, каким он его собрал. Сборщик кладёт из scripts
        # верхний уровень, hooks и migrations — программу новой подпапки приёмщик узнал бы только по отказу своего стенда.
        judge_file = PACK / "vnext" / "tools" / "check-stand.py"
        if judge_file.exists():
            spec = importlib.util.spec_from_file_location("check_stand", judge_file)
            judge = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(judge)
            clean = [words for mark, words in judge.judge_tools(tmp) if mark == judge.BAD]
            tool, hidden = mez / "scripts" / "set-rule.py", mez / "scripts" / "set-rule.hidden"
            tool.rename(hidden)
            named = [words for mark, words in judge.judge_tools(tmp) if mark == judge.BAD]
            hidden.rename(tool)
            left, listed = set(judge.programs(judge.SCRIPTS)) - set(judge.programs(mez / "scripts")), judge.builder_only()
            ok &= case("②б check-stand.py не находит беды в программах собранного контура, а убранную программу называет",
                       not clean and len(named) == 1 and "нет программ дерева: set-rule.py" in named[0] and left == listed,
                       f"беды собранного контура: {clean or 'нет'}; без set-rule.py: {named}; сборщик не положил {sorted(left)}, "
                       f"проверка читает у него {sorted(listed)}", differ=True)
        else:
            print(f"ℹ️ ②б не проверялся: в пакете нет {judge_file.as_posix()}")

        # ③ КОНТУР ЗНАЕТ СВОЮ ВЕРСИЮ — иначе его нечем ни проверить, ни обновить
        con = sqlite3.connect(str(mez / "mezosync.db"))
        ver = con.execute("SELECT version, steps_total FROM schema_version").fetchone()
        con.close()
        ok &= case("③ контур знает свою версию (журнал не пуст)",
                   bool(ver and ver[0]),
                   f"schema_version → {ver}; пустая версия = контур не знает себя", differ=True)

        # ⑳ СВЕЖИЙ КОНТУР В РЕЖИМЕ WAL (карточка #661, 26.09). Файлы схемы v3+ собираются из
        # живой базы и прагму режима не несут; без неё контур рождался в журнале отката, и
        # читатель держал писателя до «database is locked». Судим по БАЗЕ, а не по надписи
        # сборки: надпись проверяется отдельно — она обязана совпадать с тем, что в файле.
        jcon = sqlite3.connect(f"file:{(mez / 'mezosync.db').as_posix()}?mode=ro", uri=True)
        journal = str(jcon.execute("PRAGMA journal_mode").fetchone()[0]).lower()
        jcon.close()
        said = "Режим журнала: wal" in out
        ok &= case("⑳ свежий контур рождается в режиме WAL, и сборка называет режим вслух",
                   journal == "wal" and said,
                   f"PRAGMA journal_mode → {journal} (ждём wal); строка сборки о режиме: "
                   f"{'есть' if said else 'НЕТ'}", differ=True)

        # ④ ПЕРВАЯ КОМАНДА ПЕРВОЙ РОЛИ РАБОТАЕТ. Регистр имени роли — живой дефект.
        rd = subprocess.run([sys.executable, str(mez / "scripts" / "read-messages.py"),
                             "--role", "COORD"],
                            capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
        ok &= case("④ первая команда первой роли отвечает (регистр имени)",
                   rd.returncode == 0 and "не в реестре" not in (rd.stdout or "") + (rd.stderr or ""),
                   f"код {rd.returncode} (ждём 0: ленту читает служба, без неё был бы код 69); сборка заводила "
                   "отметку прочитанного «coord», читалка ждёт «COORD» — контур рождался сломанным", differ=True)

        # ④б РОЛЬ СБОРКИ — ЗАКОННЫЙ АДРЕСАТ. Заявка контура dominal (2026-09-26 00:34 UTC):
        #    сборка заводила роль читателем (read_cursors), но не строкой реестра (roles), а
        #    словарь адресатов write-message.py читает реестр ⇒ --to <РОЛЬ> отказывал ВСЕМ.
        #    Мерится двумя способами: строкой реестра и холостой запиской самой роли себе.
        con = sqlite3.connect(str(mez / "mezosync.db"))
        reg = con.execute("SELECT lifecycle, lifecycle_by FROM roles WHERE role='COORD'").fetchone()
        con.close()
        wm = subprocess.run([sys.executable, str(mez / "scripts" / "write-message.py"),
                             "--role", "COORD", "--to", "COORD", "--dry-run",
                             "--body", "проба приёмки: роль сборки — адресат"],
                            capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
        wout = (wm.stdout or "") + (wm.stderr or "")
        ok &= case("④б роль сборки стоит в реестре ролей живой и принимается адресатом записки",
                   bool(reg) and reg[0] == "alive" and wm.returncode == 0 and "ОТКАЗ" not in wout,
                   f"реестр: {reg} (ждём alive); write-message --to COORD --dry-run → код "
                   f"{wm.returncode} (ждём 0), отказ в выводе: {'ОТКАЗ' in wout}; пустой реестр "
                   "отказывал всем адресатам — нашёл сосед в первый день", differ=True)

        # ④в КООРДИНАТОР НАХОДИТСЯ ИЗ ДАННЫХ. gordi-issue.py (писатель канала заявок соседям)
        #    ищет координатора словом «координатор» в roles.lifecycle_reason ровно одной живой
        #    роли — литерал имени ему запрещён (карточка #645). Сборка 1e4d7c7 писала причину
        #    без этого слова ⇒ на свежем контуре create/close отвечали «координатор НЕ ОПРЕДЕЛЁН
        #    ОДНОЗНАЧНО» (bite-issue-loop 7 из 12 на свежем контуре, карточка #659, группа F).
        good_md = tmp / "good.md"
        good_md.write_text("## ЗАМЕР\nотказ дословно: «нет пути»\n## КЛАСС\nмолчащий отказ\n"
                           "## ПРЕДЛОЖЕНИЕ\nпечатать причину; цена — час\n", encoding="utf-8")
        gi = subprocess.run([sys.executable, str(mez / "scripts" / "gordi-issue.py"), "create",
                             "--role", "COORD", "--title", "проба приёмки", "--body-file",
                             str(good_md), "--dry-run"],
                            capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
        giout = (gi.stdout or "") + (gi.stderr or "")
        ok &= case("④в координатор контура находится из реестра (gordi-issue.py create --dry-run)",
                   gi.returncode == 0 and "разделы полны" in giout and "НЕ ОПРЕДЕЛЁН" not in giout,
                   f"код {gi.returncode} (ждём 0); «НЕ ОПРЕДЕЛЁН» в выводе: {'НЕ ОПРЕДЕЛЁН' in giout}"
                   " — без слова «координатор» в причине роли канал заявок у нового контура нем",
                   differ=True)

        # ⑤ СТОРОЖА СУДЯТ СВОЮ БАЗУ, А НЕ БАЗУ РАЗРАБОТЧИКА ШАБЛОНА.
        #    Различающий признак: в выводе не должно быть имён НАШИХ ролей.
        g = subprocess.run([sys.executable, str(mez / "scripts" / "guard-all.py")],
                           capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
        gout = (g.stdout or "") + (g.stderr or "")
        foreign = [n for n in ("RCC", "TAXO", "OPSSRE", "STUD", "CHROME") if n in gout]
        ok &= case("⑤ проверки судят СВОЮ базу, а не базу автора шаблона",
                   not foreign,
                   f"чужие имена в выводе: {foreign or 'нет'}; путь машины был впечатан"
                   " в код — потребитель читал бы чужие данные", differ=True)

        # ⑥ ЗВЕНЬЯ ЗАПУСКАЮТСЯ (замыкание перенесено целиком, а не наполовину)
        broke = [ln for ln in gout.splitlines() if "Traceback" in ln or "ModuleNotFound" in ln]
        ok &= case("⑥ звенья запускаются: замыкание перенесено целиком",
                   not broke,
                   f"падений {len(broke)}; звено без своего модуля выглядит доехавшим",
                   differ=True)

        # ⑦ У НОВОРОЖДЁННОГО КОНТУРА КРАСНЫХ НЕТ ВОВСЕ.
        #    ⚰️ Прежняя редакция допускала одно («источники учат снятому») — 10.08 06:33
        #    оно вылечено с двух сторон: правило шаблона поднято до v5 без «--md», а запись
        #    реестра про push объявляет себя НЕПРИМЕНИМОЙ там, где решение не принималось.
        #    Послабления в приёмке больше нет: красное новорождённого = дефект шаблона.
        reds = [ln for ln in gout.splitlines() if ln.startswith("⛔") and "НЕ ПРОШЛИ" not in ln]
        ok &= case("⑦ у новорождённого контура НЕТ строк с ошибками вовсе",
                   not reds,
                   f"строки с ошибками: {reds or 'нет'}; провал на пустом месте учит пролистывать"
                   " провалы вообще", differ=True)

        # ⑧ НЕПРИМЕНИМОСТЬ ЧУЖОГО РЕШЕНИЯ СКАЗАНА СТРОКОЙ, А НЕ ПРОМОЛЧАНА.
        #    Реестр снятого несёт решения ВЛАДЕЛЬЦА КОНТУРА-АВТОРА (у нас push снят);
        #    у новой команды это решение не принималось, и её правило живо. Молчаливый
        #    пропуск записи был бы неотличим от «проверено и чисто» — третий исход обязан
        #    называть себя (класс, оплаченный трижды за смену).
        #    ⚠️ Мерится ПРЯМЫМ вызовом проверки, не выводом сторожа-агрегатора: тот на
        #    зелёном печатает одну итоговую строку, и ⚖️-строка в ней не живёт (замер
        #    10.08 06:34 — первая редакция случая искала её не там и краснела на исправном).
        rm = subprocess.run([sys.executable, str(mez / "scripts" / "check-retired-mechanism.py"),
                             "--db", str(mez / "mezosync.db"), "--root", str(mez / "scripts")],
                            capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
        rmout = (rm.stdout or "") + (rm.stderr or "")
        # ⑩ ПОСЛЕДНЯЯ СТРОКА СБОРКИ НАЗЫВАЕТ СУЩЕСТВУЮЩИЙ ФАЙЛ.
        #    Она говорила «запусти COORD промптом из templates/coord.md» — файла с таким
        #    именем нет (заготовка зовётся coordinator.md), и в собранный контур заготовки
        #    не клались вовсе. Владелец пошёл бы по указанному пути и не нашёл ничего.
        #    Класс: подсказка пересказывает устройство вместо того, чтобы спросить диск.
        named = [tok for line in out.splitlines() if "Следующий шаг" in line
                 for tok in line.split() if tok.endswith(".md")]
        ok &= case("⑩ подсказка сборки называет ФАЙЛ, который на диске есть",
                   bool(named) and pathlib.Path(named[-1]).exists(),
                   f"названо {named[-1] if named else None!r} — подсказка, ведущая в пустоту,"
                   f" тратит первый шаг новой команды и учит не верить подсказкам", differ=True)

        # ⑨ КОНТУР ЗНАЕТ СВОЁ ИМЯ.
        #    Сборка писала имя обновлением строки, которой в свежей базе НЕТ (схема заводит
        #    пустую таблицу meta). Обновление нуля строк проходит без ошибки — контур рождался
        #    БЕЗЫМЯННЫМ, а сборка отчитывалась об успехе. Вскрылось 18.08 только при связывании
        #    со вторым проектом: связь записалась как «atlas ↔ unknown». До того дефект жил
        #    незаметно, потому что своё имя контуру самому не нужно — оно нужно СОСЕДЯМ.
        con = sqlite3.connect(str(mez / "mezosync.db"))
        row = con.execute("SELECT value FROM meta WHERE key = 'group_name'").fetchone()
        con.close()
        ok &= case("⑨ новорождённый контур знает своё имя (его спросят соседи)",
                   bool(row) and bool(row[0]),
                   f"в базе {(row[0] if row else None)!r} · ждали имя контура — безымянный контур"
                   f" выглядит исправным, пока к нему не пришли связываться", differ=True)

        ok &= case("⑧ запись реестра про чужое решение говорит «НЕПРИМЕНИМА», а не молчит",
                   "НЕПРИМЕНИМА" in rmout,
                   "строка есть — запись судилась и назвала исход; нет строки = пропуск"
                   " неотличим от проверки", differ=True)

        # ═══ НОВЫЙ СЛУЧАЙ (карточка #608, шаг 3): у контура, собранного С НУЛЯ, опора
        # правил пакета есть СРАЗУ, без отдельной команды. Сборка берёт ПАКЕТ (не живой
        # контур), а у настоящего клона пакета сейчас НЕТ rules/pack-rules.db (её положит
        # PROTO отдельным ходом) — для СВОЕЙ проверки строится ВРЕМЕННАЯ копия пакета с
        # базой, собранной её строителем (build-pack-rules-db.py, --out ТОЛЬКО в копию —
        # клон пакета на запись не открывается ни разу). ДЕЛАЕТСЯ ПОСЛЕДНИМ: если строитель
        # базы (в разработке параллельно) сейчас не работает — случай говорит «неприменим:
        # в пакете нет базы правил» и НЕ красит остальную приёмку (не участвует в счёте).
        pack_copy = tmp / "pack-with-rules-db"
        pack_copy.mkdir()
        built, why = build_pack_copy_with_rules_db(pack_copy)
        if not built:
            print(f"➖ неприменим: в пакете нет базы правил ({why}) — карточка #608 шаг 3 "
                  f"этим прогоном не проверена, остальные случаи этой приёмки не задеты")
        else:
            # ⚖️ ВОЗВРАТ PROTO: сборка идёт С ДОМЕНОМ (data-platform) — именно на доменной
            # сборке нашёлся шум («новых 3 · опоры нет 3» вместо нуля), потому что инструмент
            # сравнивал контур со ВСЕМИ наборами пакета, а контур взял только часть.
            mez2 = tmp / ".mezosync-608"
            r11 = subprocess.run(
                [sys.executable, str(pack_copy / "scripts" / "init-group.py"),
                 "--name", "bite608", "--path", str(mez2), "--domain", "data-platform",
                 "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
            out11 = (r11.stdout or "") + (r11.stderr or "")
            # Эта сборка контура — ЕДИНСТВЕННАЯ, что собирает службу из исходников (копия пакета пришла без
            # готовой сборки). Все следующие сборки из этой копии и из её копий берут готовую.
            remember_wall(mez2)
            seed_wall(pack_copy)
            con608 =sqlite3.connect(str(mez2 / "mezosync.db")) if (mez2 / "mezosync.db").exists() \
                else None
            base_map, rule_sets_recorded = {}, None
            if con608 is not None:
                row = con608.execute(
                    "SELECT value FROM meta WHERE key='pack_rules_base'").fetchone()
                row_sets = con608.execute(
                    "SELECT value FROM meta WHERE key='pack_rule_sets'").fetchone()
                con608.close()
                base_map = json.loads(row[0]) if row and row[0] else {}
                rule_sets_recorded = json.loads(row_sets[0]) if row_sets and row_sets[0] else None
            ok &= case("⑪а у контура, собранного с нуля из пакета с базой правил, опора уже "
                      "записана в meta.pack_rules_base",
                      r11.returncode == 0 and len(base_map) > 0,
                      f"код сборки {r11.returncode}; записей опоры {len(base_map)} (ждём > 0)"
                      + ("" if r11.returncode == 0 else f"\n   {out11[-400:]}"), differ=True)
            ok &= case("⑪б контур записал meta.pack_rule_sets — universal И взятый домен",
                      rule_sets_recorded == ["universal", "data-platform"],
                      f"записано: {rule_sets_recorded} (ждём ['universal', 'data-platform'])",
                      differ=True)

            r12 = subprocess.run(
                [sys.executable, str(mez2 / "scripts" / "rules-from-pack.py"),
                 "--db", str(mez2 / "mezosync.db"), "--source", str(pack_copy), "--summary"],
                capture_output=True, text=True, encoding="utf-8", timeout=120,
                env=mezo_stand.stand_env(tmp))
            out12 = (r12.stdout or "") + (r12.stderr or "")
            # ⚖️ ВОЗВРАТ PROTO: ждём ВСЕ СЕМЬ чисел строки, а не три — «новых» и «опоры нет»
            # тоже обязаны быть 0 (до правки на доменной сборке было «новых 3 · опоры нет 3»:
            # чужой набор пакета и перекрытое universal-описание давали шум).
            # ⚖️ ПОВТОРНЫЙ ВОЗВРАТ PROTO: «снято» разведено по сторонам — «снято в пакете» и
            # «снято у вас» (retired-here: у контура правило снято, пакет его держит).
            # ⚖️ 25.09 (слово владельца 06:46:49 UTC «Новые — без будильников»): пакет снимает
            # правила ритма сверок ПРИ СБОРКЕ — последним блоком rules/universal.sql, а база
            # правил пакета статуса не хранит. Поэтому у новорождённого контура «снято у вас»
            # равно числу правил, СНЯТЫХ ПАКЕТОМ ПРИ СБОРКЕ, а не нулю; шесть прочих чисел —
            # нули, как прежде. Ожидание берётся из самого пакета, а не впечатано числом:
            # пакет снимет ещё одно правило — случай узнает об этом сам.
            birth_keys = birth_revoked_keys(pack_copy)
            revoked_now = revoked_rule_keys(mez2 / "mezosync.db")
            ok &= case("⑫ rules-from-pack.py --summary в новом контуре: с пакетом, от "
                      "которого контур только что пошёл, расхождений нет — шесть чисел 0, "
                      "«снято у вас» ровно столько, сколько пакет снимает при сборке",
                      r12.returncode == 0 and summary_matches_birth(out12, len(birth_keys))
                      and revoked_now == birth_keys,
                      f"код {r12.returncode}; снято пакетом при сборке: {sorted(birth_keys)} · "
                      f"снято в контуре: {sorted(revoked_now)}; строка: {out12.strip()[:220]}",
                      differ=True)
            # ⑫-встречный: контур снял у себя ЕЩЁ одно правило — «снято у вас» выросло, и
            # суждение ⑫ обязано это заметить. Без встречного ⑫ мог бы проходить оттого,
            # что суждение принимает любое число снятых.
            db12b = mezo_stand.snapshot_db(mez2 / "mezosync.db", tmp / "fresh-608-plus-one.db")
            extra = revoke_one_more(db12b)
            r12b = subprocess.run(
                [sys.executable, str(mez2 / "scripts" / "rules-from-pack.py"),
                 "--db", str(db12b), "--source", str(pack_copy), "--summary"],
                capture_output=True, text=True, encoding="utf-8", timeout=120,
                env=mezo_stand.stand_env(tmp))
            out12b = (r12b.stdout or "") + (r12b.stderr or "")
            ok &= case("⑫-встречный: контур снял у себя ещё одно правило — суждение ⑫ это "
                      "замечает («снято у вас» на одно больше, чем снимает пакет)",
                      extra is not None and r12b.returncode == 0
                      and summary_matches_birth(out12b, len(birth_keys) + 1)
                      and not summary_matches_birth(out12b, len(birth_keys)),
                      f"снято дополнительно: {extra}; строка: {out12b.strip()[:220]}",
                      differ=True)

            # ═══ НОВЫЙ СЛУЧАЙ ⑬ (карточка #608, повторная приёмка Н1, возврат PROTO
            # 2026-09-14 10:08 UTC): init-group.py с ОТНОСИТЕЛЬНЫМ --path — процесс запущен
            # с рабочим каталогом-РОДИТЕЛЕМ стенда (cwd), а --path — только имя подкаталога,
            # а не полный путь. Прежде относительный путь уезжал В rules-from-pack.py НОВОГО
            # (ещё не собранного) контура как есть, а тот резолвит относительный --db от
            # СВОЕГО корня — путь удваивался (…\m2\.mezosync\m2\.mezosync\mezosync.db), опора
            # не находила базу. Ждём: опора записана, meta.pack_rule_sets есть, последняя
            # строка — «🎉», а во всём выводе НЕТ ни одного ⛔.
            n1_parent = tmp / "n1-rel-parent"
            n1_parent.mkdir()
            n1_rel_name = ".mezosync-608-rel"
            r14 = subprocess.run(
                [sys.executable, str(pack_copy / "scripts" / "init-group.py"),
                 "--name", "bite608rel", "--path", n1_rel_name, "--domain", "data-platform",
                 "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300, env=env,
                cwd=str(n1_parent))
            out14 = (r14.stdout or "") + (r14.stderr or "")
            mez4 = n1_parent / n1_rel_name
            base_map4, rule_sets4 = {}, None
            if (mez4 / "mezosync.db").exists():
                con4 = sqlite3.connect(str(mez4 / "mezosync.db"))
                row4 = con4.execute(
                    "SELECT value FROM meta WHERE key='pack_rules_base'").fetchone()
                row4s = con4.execute(
                    "SELECT value FROM meta WHERE key='pack_rule_sets'").fetchone()
                con4.close()
                base_map4 = json.loads(row4[0]) if row4 and row4[0] else {}
                rule_sets4 = json.loads(row4s[0]) if row4s and row4s[0] else None
            ok &= case("⑬а init-group.py с ОТНОСИТЕЛЬНЫМ --path (запуск из каталога-родителя "
                      "стенда) всё равно записывает опору правил пакета и meta.pack_rule_sets",
                      r14.returncode == 0 and len(base_map4) > 0
                      and rule_sets4 == ["universal", "data-platform"],
                      f"код {r14.returncode}; опоры {len(base_map4)} (ждём > 0); "
                      f"pack_rule_sets {rule_sets4} (ждём ['universal', 'data-platform'])"
                      + ("" if r14.returncode == 0 else f"\n   {out14[-400:]}"), differ=True)
            # ⚖️ «Последняя строка» у PROTO — про ИСХОД (какой из двух взаимоисключающих
            # голосов, «🎉» или «⚠️ … с отказами», прозвучал последним про итог сборки), а
            # не про физически последний байт stdout: «🎉» сама не последняя строка вывода —
            # следом идут подсказки «⚖️ ПРОВЕРЬ ЗАПУСКОМ»/«Следующий шаг» (та же схема, что
            # проверяет случай ⑭ ниже для ветки с отказом, где после «⚠️ …» уже ничего нет,
            # потому что она заканчивается return). Здесь ⛔ нет ни одного — значит, голос
            # «🎉» обязан прозвучать, а «⚠️ … с отказами» — нет.
            ok &= case("⑬б при относительном --path и без ⛔ голос про исход — «🎉», а не "
                      "«⚠️ … с отказами» поверх непойманного отказа; о непоставленных hook сказано",
                      "⛔" not in out14 and "🎉 Группа" in out14
                      and "собрана с отказами" not in out14 and told_hooks_not_placed(out14, mez4),
                      f"⛔ в выводе: {'⛔' in out14}; «🎉 Группа» в выводе: "
                      f"{'🎉 Группа' in out14}; «с отказами» в выводе: "
                      f"{'собрана с отказами' in out14}; о hook сказано: {told_hooks_not_placed(out14, mez4)}", differ=True)

            # ═══ НОВЫЙ СЛУЧАЙ ⑭ (карточка #608, повторная приёмка Н1, п.2 возврата PROTO):
            # если за прогон был хоть один ⛔ (сейчас единственный НЕ fatal такой источник —
            # незакончившееся зеркало правил, шаг 7в), последней строкой идёт честное «⚠️ …
            # с отказами», а не «🎉» поверх него; код выхода НЕ меняется (сборка не падает).
            # Отказ наводится порчей КОПИИ export-rules.py — во ВТОРОЙ временной копии пакета
            # (своя копия, чтобы порча зеркала не задела случаи ⑪/⑫/⑬ выше).
            pack_soft = tmp / "pack-softfail"
            shutil.copytree(pack_copy, pack_soft, ignore=shutil.ignore_patterns("__pycache__"))
            (pack_soft / "scripts" / "export-rules.py").write_text(
                "import sys\n"
                "sys.exit('⛔ ПОЛОМКА (карточка #608, повторная приёмка Н1, п.2): "
                "export-rules.py нарочно отказывает — проверяем условие «🎉»/«с отказами»')\n",
                encoding="utf-8")
            mez6 = tmp / ".mezosync-608-soft"
            r16 = subprocess.run(
                [sys.executable, str(pack_soft / "scripts" / "init-group.py"),
                 "--name", "bite608soft", "--path", str(mez6), "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
            out16 = (r16.stdout or "") + (r16.stderr or "")
            # ВОЗВРАТ PROTO (карточка #608, доводка по Н1, 10:41 UTC): голос итога — «⚠️ …
            # с отказами» вместо «🎉» — но подсказки после него («ПРОВЕРЬ ЗАПУСКОМ» и
            # далее) печатаются в ОБОИХ исходах, поэтому «⚠️ …» — не физически последняя
            # строка вывода; меняется только ПЕРВАЯ строка итога.
            ok &= case("⑭ отказ шага (зеркало правил) не меняет код сборки; голос итога — "
                      "«⚠️ … с отказами», а не «🎉», но подсказки «ПРОВЕРЬ ЗАПУСКОМ» всё равно "
                      "в выводе",
                      r16.returncode == 0 and "⛔ Зеркало правил" in out16
                      and "🎉" not in out16 and "собрана с отказами" in out16
                      and "ПРОВЕРЬ ЗАПУСКОМ" in out16,
                      f"код {r16.returncode} (ждём 0 — отказ не fatal); «с отказами» в выводе: "
                      f"{'собрана с отказами' in out16}; подсказка в выводе: "
                      f"{'ПРОВЕРЬ ЗАПУСКОМ' in out16}", differ=True)

            # ── КОНТРОЛЬ ⑬ нарочной поломкой: копия init-group.py БЕЗ .resolve() у --path —
            # тот самый прежний код, что и дал баг Н1. Живёт РЯДОМ своим именем файла внутри
            # pack_copy/scripts/ (не поверх init-group.py — он ещё целиком нужен случаю ⑪
            # ниже), чтобы SCRIPT_DIR/REPO_ROOT остались верны и падение было по СВОЕЙ причине
            # (удвоенный путь), а не по «не нашёл соседний schema/».
            n1_src = (pack_copy / "scripts" / "init-group.py").read_text(encoding="utf-8")
            n1_anchor = "Path(args.path).resolve()"
            if n1_src.count(n1_anchor) != 1:
                stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: строка резолва --path не найдена дословно в "
                         "init-group.py — испытуемое изменилось, поломка ⑬ бьёт мимо")
            n1_poisoned = pack_copy / "scripts" / "init-group-no-resolve.py"
            n1_poisoned.write_text(n1_src.replace(n1_anchor, "Path(args.path)"),
                                   encoding="utf-8")
            n1_parent2 = tmp / "n1-rel-parent-poison"
            n1_parent2.mkdir()
            n1_rel_name2 = ".mezosync-608-rel-poison"
            r15 = subprocess.run(
                [sys.executable, str(n1_poisoned), "--name", "bite608relpoison", "--path",
                 n1_rel_name2, "--domain", "data-platform", "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300, env=env,
                cwd=str(n1_parent2))
            mez5 = n1_parent2 / n1_rel_name2
            base_map5 = {}
            if (mez5 / "mezosync.db").exists():
                con5 = sqlite3.connect(str(mez5 / "mezosync.db"))
                row5 = con5.execute(
                    "SELECT value FROM meta WHERE key='pack_rules_base'").fetchone()
                con5.close()
                base_map5 = json.loads(row5[0]) if row5 and row5[0] else {}
            ok &= case("⑬ ПОЛОМКА (init-group.py без .resolve() у --path) ПРОВАЛИВАЕТ случай ⑬ — "
                      "опора не записана при относительном --path",
                      len(base_map5) == 0,
                      f"записей опоры {len(base_map5)} (ждём 0 — воспроизведён баг Н1)",
                      differ=True)

            # ── КОНТРОЛЬ ④б нарочной поломкой: копия init-group.py, которая заводит роль
            # читателем, но НЕ пишет строку реестра — ровно прежний код до заявки dominal.
            # Живёт рядом своим именем файла (init-group.py целиком ещё нужен ниже).
            # Ждём: реестр пуст и холостая записка роли себе отказана — иначе случай ④б
            # зеленел бы не от строки реестра, а сам по себе.
            reg_src = (pack_copy / "scripts" / "init-group.py").read_text(encoding="utf-8")
            reg_anchor = "        conn.execute(ROLE_REGISTRY_SQL, (role, reason))\n"
            if reg_src.count(reg_anchor) != 1:
                stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: строка записи реестра ролей не найдена дословно в "
                         "init-group.py — испытуемое изменилось, поломка ④б бьёт мимо")
            reg_poisoned = pack_copy / "scripts" / "init-group-no-roles.py"
            reg_poisoned.write_text(
                reg_src.replace(reg_anchor, "        pass  # нарочная поломка приёмки: реестр не заполняется\n"),
                encoding="utf-8")
            mez_nr = tmp / ".mezosync-noroles"
            r4b = subprocess.run(
                [sys.executable, str(reg_poisoned), "--name", "bitenoroles", "--path",
                 str(mez_nr), "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
            out4b = (r4b.stdout or "") + (r4b.stderr or "")
            reg_nr = None
            if (mez_nr / "mezosync.db").exists():
                con_nr = sqlite3.connect(str(mez_nr / "mezosync.db"))
                reg_nr = con_nr.execute("SELECT count(*) FROM roles").fetchone()[0]
                con_nr.close()
            wm_nr = subprocess.run([sys.executable, str(mez_nr / "scripts" / "write-message.py"),
                                    "--role", "COORD", "--to", "COORD", "--dry-run",
                                    "--body", "проба приёмки: поломка реестра"],
                                   capture_output=True, text=True, encoding="utf-8", timeout=120,
                                   env=env) if (mez_nr / "scripts" / "write-message.py").exists() else None
            wout_nr = ((wm_nr.stdout or "") + (wm_nr.stderr or "")) if wm_nr else ""
            ok &= case("④б ПОЛОМКА (сборка без строки реестра ролей) ПРОВАЛИВАЕТ случай ④б — реестр "
                      "пуст, записка роли себе отказана, сама сборка сказала «НЕ ПРИНЯТА»",
                      reg_nr == 0 and wm_nr is not None and wm_nr.returncode != 0
                      and "ОТКАЗ" in wout_nr and "СБОРКА НЕ ПРИНЯТА" in out4b,
                      f"строк реестра {reg_nr} (ждём 0); write-message → код "
                      f"{wm_nr.returncode if wm_nr else '—'} (ждём не 0); «СБОРКА НЕ ПРИНЯТА» "
                      f"в выводе сборки: {'СБОРКА НЕ ПРИНЯТА' in out4b} — проба адресата при "
                      "сборке обязана поймать это сама", differ=True)

            # ── КОНТРОЛЬ ④в нарочной поломкой: копия init-group.py, у которой причина роли
            # COORD в реестре БЕЗ слова «координатор» — ровно код 1e4d7c7 до этой правки.
            # Ждём: gordi-issue.py create --dry-run на таком контуре отказывает словами
            # «НЕ ОПРЕДЕЛЁН ОДНОЗНАЧНО» — иначе случай ④в зеленел бы не от слова в причине.
            coord_anchor = '"координатор контура; заведена сборкой контура (--roles)"'
            if reg_src.count(coord_anchor) != 1:
                stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: причина роли-координатора не найдена дословно в "
                         "init-group.py — испытуемое изменилось, поломка ④в бьёт мимо")
            coord_poisoned = pack_copy / "scripts" / "init-group-no-coordinator.py"
            coord_poisoned.write_text(
                reg_src.replace(coord_anchor, '"заведена сборкой контура (--roles)"'),
                encoding="utf-8")
            # ⚠️ СВОЙ контейнер и СВОЯ среда: gordi-issue.py ищет базу СНАЧАЛА по MEZO_CONTAINER
            # (mezo_paths, ①), и со средой основного стенда он читал бы базу ПЕРВОГО контура
            # (tmp/.mezosync, где слово есть) — поломка зеленела бы мимо (первый прогон 01:24 UTC:
            # код 0 вместо отказа). Отравленный контур живёт под своим корнем nocoord/.mezosync.
            nc_root = tmp / "nocoord"
            mez_nc = nc_root / ".mezosync"
            env_nc = mezo_stand.stand_env(nc_root)
            subprocess.run([sys.executable, str(coord_poisoned), "--name", "bitenocoord",
                            "--path", str(mez_nc), "--roles", "coord"],
                           capture_output=True, text=True, encoding="utf-8", timeout=300, env=env_nc)
            gi_nc = subprocess.run([sys.executable, str(mez_nc / "scripts" / "gordi-issue.py"),
                                    "create", "--role", "COORD", "--title", "проба приёмки",
                                    "--body-file", str(good_md), "--dry-run"],
                                   capture_output=True, text=True, encoding="utf-8", timeout=120,
                                   env=env_nc) if (mez_nc / "scripts" / "gordi-issue.py").exists() else None
            giout_nc = ((gi_nc.stdout or "") + (gi_nc.stderr or "")) if gi_nc else ""
            ok &= case("④в ПОЛОМКА (причина роли без слова «координатор») ПРОВАЛИВАЕТ случай ④в — "
                      "gordi-issue.py отказывает «НЕ ОПРЕДЕЛЁН ОДНОЗНАЧНО»",
                      gi_nc is not None and gi_nc.returncode != 0 and "НЕ ОПРЕДЕЛЁН" in giout_nc,
                      f"код {gi_nc.returncode if gi_nc else '—'} (ждём не 0); «НЕ ОПРЕДЕЛЁН» "
                      f"в выводе: {'НЕ ОПРЕДЕЛЁН' in giout_nc}", differ=True)

            # ── КОНТРОЛЬ ⑳ нарочной поломкой: копия init-group.py, которая спрашивает режим
            # журнала, но не просит WAL, — ровно сборка до карточки #661. Ждём: база не в wal,
            # и сборка говорит «НЕ переключён» — иначе ⑳ зеленел бы не от строки сборки.
            wal_anchor = 'conn.execute("PRAGMA journal_mode=WAL")'
            if reg_src.count(wal_anchor) != 1:
                stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: запрос режима WAL не найден дословно в init-group.py — "
                         "испытуемое изменилось, поломка ⑳ бьёт мимо")
            wal_poisoned = pack_copy / "scripts" / "init-group-no-wal.py"
            wal_poisoned.write_text(reg_src.replace(wal_anchor, 'conn.execute("PRAGMA journal_mode")'),
                                    encoding="utf-8")
            nw_root = tmp / "nowal"
            mez_nw = nw_root / ".mezosync"
            r_nw = subprocess.run([sys.executable, str(wal_poisoned), "--name", "bitenowal",
                                   "--path", str(mez_nw), "--roles", "coord"],
                                  capture_output=True, text=True, encoding="utf-8", timeout=300,
                                  env=mezo_stand.stand_env(nw_root))
            out_nw = (r_nw.stdout or "") + (r_nw.stderr or "")
            journal_nw = "нет базы"
            if (mez_nw / "mezosync.db").exists():
                jcon_nw = sqlite3.connect(f"file:{(mez_nw / 'mezosync.db').as_posix()}?mode=ro", uri=True)
                journal_nw = str(jcon_nw.execute("PRAGMA journal_mode").fetchone()[0]).lower()
                jcon_nw.close()
            ok &= case("⑳ ПОЛОМКА (сборка не просит WAL) ПРОВАЛИВАЕТ случай ⑳ — база не в wal, "
                      "и сборка говорит «НЕ переключён»",
                      journal_nw not in ("wal", "нет базы") and "Режим журнала НЕ переключён" in out_nw,
                      f"режим {journal_nw} (ждём не wal); «НЕ переключён» в выводе: "
                      f"{'Режим журнала НЕ переключён' in out_nw}", differ=True)

            # ── КОНТРОЛЬ ⑭ нарочной поломкой: условие «🎉 только без ⛔» отключено обратно
            # (условие всегда ложно) — «🎉» обязана появиться ДАЖЕ поверх непустого
            # soft_failures. Копия init-group.py живёт своим именем файла РЯДОМ внутри
            # pack_soft/scripts/ (export-rules.py в этой копии уже испорчен выше).
            gate_src = (pack_soft / "scripts" / "init-group.py").read_text(encoding="utf-8")
            gate_anchor = "if soft_failures:"
            if gate_src.count(gate_anchor) != 1:
                stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: строка условия «if soft_failures:» не найдена "
                         "дословно в init-group.py — испытуемое изменилось, поломка ⑭ бьёт мимо")
            gate_poisoned = pack_soft / "scripts" / "init-group-no-gate.py"
            gate_poisoned.write_text(gate_src.replace(gate_anchor, "if False:"),
                                     encoding="utf-8")
            mez7 = tmp / ".mezosync-608-soft-poison"
            r17 = subprocess.run(
                [sys.executable, str(gate_poisoned), "--name", "bite608softpoison", "--path",
                 str(mez7), "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
            out17 = (r17.stdout or "") + (r17.stderr or "")
            ok &= case("⑭ ПОЛОМКА (условие «🎉 только без ⛔» отключено) ПРОВАЛИВАЕТ случай ⑭ — "
                      "«🎉» снова едет поверх непойманного отказа",
                      "🎉" in out17,
                      f"«🎉» в выводе поломанной версии: {'🎉' in out17} (ждём True — "
                      f"поломка обязана вернуть старый дефект)", differ=True)

            # ═══ НОВЫЙ СЛУЧАЙ ⑮ (карточка #608, доводка по Н1, возврат PROTO 10:41 UTC):
            # rules-from-pack.py НОВОГО контура отказывает КОДОМ на шаге 7б″ (опора правил
            # пакета) — раньше это шло МИМО soft_failures: печаталось «⚠️ опора правил
            # пакета: rules-from-pack.py отказал», а итог всё равно «🎉». Контур без опоры
            # на КАЖДОМ следующем обновлении напишет «опоры нет» по всем правилам — это
            # отказ шага. Своя ТРЕТЬЯ временная копия пакета (export-rules.py в ней цел —
            # порча другого инструмента не должна путать причины).
            pack_rfpfail = tmp / "pack-rfpfail"
            shutil.copytree(pack_copy, pack_rfpfail, ignore=shutil.ignore_patterns("__pycache__"))
            (pack_rfpfail / "scripts" / "rules-from-pack.py").write_text(
                "import sys\n"
                "sys.exit('⛔ ПОЛОМКА (карточка #608, доводка по Н1): rules-from-pack.py "
                "нарочно отказывает кодом — проверяем, что это тоже отказ шага')\n",
                encoding="utf-8")
            mez8 = tmp / ".mezosync-608-rfpfail"
            r18 = subprocess.run(
                [sys.executable, str(pack_rfpfail / "scripts" / "init-group.py"),
                 "--name", "bite608rfpfail", "--path", str(mez8), "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
            out18 = (r18.stdout or "") + (r18.stderr or "")
            ok &= case("⑮ rules-from-pack.py нового контура отказывает КОДОМ (шаг опоры) → "
                      "голос итога — «⚠️ … с отказами», подсказка «ПРОВЕРЬ ЗАПУСКОМ» в "
                      "выводе всё равно есть",
                      r18.returncode == 0 and "🎉" not in out18
                      and "собрана с отказами" in out18
                      and "опора правил пакета не записана" in out18
                      and "ПРОВЕРЬ ЗАПУСКОМ" in out18,
                      f"код {r18.returncode} (ждём 0); «с отказами» в выводе: "
                      f"{'собрана с отказами' in out18}; подсказка в выводе: "
                      f"{'ПРОВЕРЬ ЗАПУСКОМ' in out18}", differ=True)

            # ── КОНТРОЛЬ ⑮ нарочной поломкой: soft_failures.append у отказа опоры снят —
            # «🎉» снова едет поверх отказавшего шага (тот самый прежний дефект доводки).
            # Строка-цель — из ДВУХ физических строк (f-string перенесён): ищем ПЕРВУЮ по
            # уникальной подстроке, ВТОРУЮ — как ближайшую ниже, несущую закрывающую скобку
            # вызова append(...), и убираем обе разом одним pass — тот же приём, что у ㊼.
            na_lines = (pack_rfpfail / "scripts" / "init-group.py").read_text(
                encoding="utf-8").splitlines(keepends=True)
            na_idx = [i for i, ln in enumerate(na_lines)
                     if "опора правил пакета не записана — rules-from-pack.py" in ln]
            if len(na_idx) != 1:
                stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: строка soft_failures.append (опора) не найдена "
                         "дословно в init-group.py — испытуемое изменилось, поломка ⑮ бьёт мимо")
            na_i = na_idx[0]
            na_j = na_i
            while ")" not in na_lines[na_j]:
                na_j += 1
            na_indent = na_lines[na_i][:len(na_lines[na_i]) - len(na_lines[na_i].lstrip())]
            na_lines = (na_lines[:na_i]
                       + [na_indent + "pass  # ПОЛОМКА: soft_failures.append(опора) снят\n"]
                       + na_lines[na_j + 1:])
            no_append_path = pack_rfpfail / "scripts" / "init-group-no-append.py"
            no_append_path.write_text("".join(na_lines), encoding="utf-8")
            mez9 = tmp / ".mezosync-608-rfpfail-poison"
            r19 = subprocess.run(
                [sys.executable, str(no_append_path), "--name", "bite608rfpfailpoison",
                 "--path", str(mez9), "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
            out19 = (r19.stdout or "") + (r19.stderr or "")
            ok &= case("⑮ ПОЛОМКА (append у отказа опоры снят) ПРОВАЛИВАЕТ ровно ⑮ — «🎉» снова "
                      "едет поверх отказавшего шага",
                      "🎉 Группа" in out19,
                      f"«🎉 Группа» в выводе поломанной версии: {'🎉 Группа' in out19} (ждём "
                      f"True — поломка обязана вернуть старый дефект)", differ=True)

            # ── КОНТРОЛЬ нарочной поломкой (требование задания, п2): init-group.py КОПИИ
            # пакета перестаёт звать --record-base (зовёт --summary вместо него — тоже
            # настоящую команду, чтобы отказ инструмента не спутался с отказом поломки).
            # Случай ⑪ обязан провалиться ИМЕННО по этой причине: опоры не будет, а не
            # сборка упадёт. Патч — в КОПИИ init-group.py внутри уже готовой pack_copy;
            # ни .mezosync/scripts/init-group.py, ни клон пакета не трогаются.
            poisoned_init = pack_copy / "scripts" / "init-group.py"
            poison_src = poisoned_init.read_text(encoding="utf-8")
            poison_anchor = '             "--record-base", "--apply", "--actor", "init-group.py"],\n'
            if poison_src.count(poison_anchor) != 1:
                stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: строка вызова --record-base не найдена дословно "
                         "в init-group.py — испытуемое изменилось, поломка бьёт мимо")
            poisoned_init.write_text(poison_src.replace(poison_anchor, '             "--summary"],\n'),
                                     encoding="utf-8")

            mez3 = tmp / ".mezosync-608-poison"
            r13 = subprocess.run(
                [sys.executable, str(poisoned_init), "--name", "bite608poison", "--path",
                 str(mez3), "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
            base_map3 = {}
            if (mez3 / "mezosync.db").exists():
                con608p = sqlite3.connect(str(mez3 / "mezosync.db"))
                row3 = con608p.execute(
                    "SELECT value FROM meta WHERE key='pack_rules_base'").fetchone()
                con608p.close()
                base_map3 = json.loads(row3[0]) if row3 and row3[0] else {}
            ok &= case("⑪ ПОЛОМКА (init-group больше не зовёт --record-base) ПРОВАЛИВАЕТ ровно "
                      "случай ⑪ — своей причиной (опоры нет, а не сборка упала)",
                      r13.returncode == 0 and len(base_map3) == 0,
                      f"код сборки {r13.returncode} (ждём 0 — сборка не обязана упасть); "
                      f"записей опоры {len(base_map3)} (ждём 0)", differ=True)

        # ═══ НОВЫЕ СЛУЧАИ ⑯–⑲ (карточка #633 — накат шагов схемы при сборке; карточка #640 —
        # различитель контура у отметок пересоздания и их перенос соседям). Своя ЛЁГКАЯ копия
        # пакета (без базы правил — она не нужна этим случаям, а строить её тут — цена без
        # пользы), чтобы поломки ниже не задели ⑪..⑮ выше (те уже держат СВОИ копии).
        pack_633 = tmp / "pack-633"
        for name in ("rules", "schema", "scripts", "templates", "vnext"):
            copy_pack_subdir(PACK, name, pack_633)
        seed_wall(pack_633)

        # ── ⑯ свежий контур (уже построен ВЫШЕ как `mez`): версия схемы v6, таблицы памяти
        # (архив · записи · индекс поиска · история версий памяти · чужие отметки) на месте;
        # find-phoenix.py отвечает БЕЗ отказа «накати шаг» (карточка #633: до правки init-group
        # не накатывал ни одного шага схемы — контур рождался без этих таблиц вовсе).
        con16 = sqlite3.connect(str(mez / "mezosync.db"))
        ver16 = con16.execute("SELECT version FROM schema_version").fetchone()
        tabs16 = {row[0] for row in con16.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        con16.close()
        want_tables_633 = {"phoenix_archive", "phoenix_records", "phoenix_records_fts",
                           "phoenix_history_archive", "role_rebirths_foreign"}
        fp16 = subprocess.run(
            [sys.executable, str(mez / "scripts" / "find-phoenix.py"),
             "--role", "COORD", "--actor", "COORD", "проверка карточки 633"],
            capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
        fpout16 = (fp16.stdout or "") + (fp16.stderr or "")
        ok &= case("⑯ свежий контур: версия схемы v6, таблицы памяти на месте, find-phoenix.py "
                  "отвечает БЕЗ отказа «накати шаг» (карточка #633)",
                  bool(ver16) and ver16[0] == "v6" and want_tables_633 <= tabs16
                  and "накати шаг" not in fpout16 and fp16.returncode in (0, 2),
                  f"версия {ver16}; таблиц не хватает {sorted(want_tables_633 - tabs16)}; "
                  f"find-phoenix код {fp16.returncode}, последняя строка: "
                  f"{fpout16.strip().splitlines()[-1] if fpout16.strip() else ''}", differ=True)

        # ── КОНТРОЛЬ ⑯ нарочной поломкой: init-group.py перестаёт применять список шагов
        # схемы (строка «considered = […]» обнулена) — старый дефект карточки #633
        # (контур без таблиц памяти) обязан вернуться. Поломка — КОПИЯ init-group.py рядом
        # со своим именем файла внутри pack_633/scripts/ (сам pack_633 остаётся исправен —
        # он ещё нужен случаям ⑰/⑱ ниже).
        # ⚖️ Поломка отнимает только то, что дают ШАГИ сверх базовой схемы, а не сам файл
        # схемы. С базой v5 это все пять таблиц памяти; с базой v6 (карточка #696) четыре
        # из них лежат в mezosync_v6.sql статикой, и шагам остаётся role_rebirths_foreign.
        # Судить «таблиц памяти снова нет» по всем пяти значило бы ждать от поломки
        # невозможного. Набор считаем от того же файла схемы, что берёт сборка (самый
        # свежий по номеру), а не впечатываем: при следующем подъёме базы он сдвинется сам.
        base_schema_633 = sorted(
            (pack_633 / "schema").glob("mezosync_v*.sql"),
            key=lambda p: int("".join(ch for ch in p.stem.split("_v")[-1] if ch.isdigit()) or 0))[-1]
        base_text_633 = base_schema_633.read_text(encoding="utf-8")
        from_steps_633 = {t for t in want_tables_633 if not re.search(
            r"CREATE\s+(?:VIRTUAL\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"']?" + t + r"\b",
            base_text_633)}
        if not from_steps_633:
            stop_unrunnable(f"⛔ НЕ ЗАПУСТИЛАСЬ: все таблицы случая ⑯ уже лежат в {base_schema_633.name} — "
                     "поломке «шаги не применяются» нечего отнять, случай ничего не различает")
        ig_src = (pack_633 / "scripts" / "init-group.py").read_text(encoding="utf-8")
        ig_anchor = "    considered = [s for s in schema_step_order.STEPS if s in on_disk]\n"
        if ig_src.count(ig_anchor) != 1:
            stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: строка «considered = […]» не найдена дословно в "
                     "init-group.py — испытуемое изменилось, поломка ⑯ бьёт мимо")
        ig_poisoned = pack_633 / "scripts" / "init-group-no-schema-steps.py"
        ig_poisoned.write_text(
            ig_src.replace(ig_anchor, "    considered = []  # ПОЛОМКА: список шагов не применяется\n"),
            encoding="utf-8")
        mez16p = tmp / ".mezosync-633-poison"
        r16p = subprocess.run(
            [sys.executable, str(ig_poisoned), "--name", "bite633poison", "--path", str(mez16p),
             "--roles", "coord"],
            capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
        tabs16p = set()
        if (mez16p / "mezosync.db").exists():
            con16p = sqlite3.connect(str(mez16p / "mezosync.db"))
            tabs16p = {row[0] for row in con16p.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            con16p.close()
        ok &= case("⑯ ПОЛОМКА (init-group не применяет шаги схемы) ПРОВАЛИВАЕТ случай ⑯ — таблиц "
                  "из шагов сверх базовой схемы снова нет",
                  r16p.returncode == 0 and not (from_steps_633 & tabs16p),
                  f"база {base_schema_633.name}; таблицы из шагов {sorted(from_steps_633)}; код "
                  f"сборки {r16p.returncode} (ждём 0 — сборка не обязана упасть); из них ошибочно "
                  f"найдены: {sorted(from_steps_633 & tabs16p)} (ждём пусто — старый дефект #633 "
                  f"обязан вернуться)", differ=True)

        # ── ⑰ свежий контур: отметок Atlas в role_rebirths 0 (карточка #640 — засев только
        # в САМ контур Atlas по meta.group_name, а не в любую базу подряд).
        con17 = sqlite3.connect(str(mez / "mezosync.db"))
        n17 = con17.execute("SELECT count(*) FROM role_rebirths").fetchone()[0]
        con17.close()
        ok &= case("⑰ свежий контур из пакета: отметок пересоздания контура Atlas в "
                  "role_rebirths 0 (карточка #640)",
                  n17 == 0, f"role_rebirths {n17} (ждём 0 — контур не Atlas)", differ=True)

        # ── КОНТРОЛЬ ⑰ нарочной поломкой: различитель контура (`if is_atlas else ()`) снят
        # в КОПИИ шага 20260905 — 18 отметок Atlas обязаны вернуться. Шаг гоним НАПРЯМУЮ на
        # СВОЕЙ синтетической копии базы (как случай ⑲ для шага 20260915), А НЕ через полную
        # сборку контура: полная сборка следом накатывает и шаг 20260915 (карточка #640 ②),
        # а он САМ убирает всё под тем же автором/источником в role_rebirths_foreign —
        # находка этого прогона (не баг: два шага честно делают каждый своё, но ВМЕСТЕ они
        # маскируют поломку ИМЕННО этого шага в role_rebirths). Различитель этого шага
        # проверяем в изоляции, тем же приёмом, что уже показал случай ⑲.
        pack_640 = tmp / "pack-640"
        for name in ("rules", "schema", "scripts", "templates", "vnext"):
            copy_pack_subdir(PACK, name, pack_640)
        seed_wall(pack_640)
        step_640_path = pack_640 / "scripts" / "migrations" / "20260905-phoenix-history-archive.py"
        step_640_src = step_640_path.read_text(encoding="utf-8")
        step_640_anchor = "    marks_to_seed = ATLAS_REBIRTH_MARKS if is_atlas else ()\n"
        if step_640_src.count(step_640_anchor) != 1:
            stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: строка различителя контура не найдена дословно в "
                     "20260905-phoenix-history-archive.py — испытуемое изменилось, поломка "
                     "⑰ бьёт мимо")
        step_640_poisoned = pack_640 / "scripts" / "migrations" / "20260905-phoenix-history-archive-no-guard.py"
        step_640_poisoned.write_text(
            step_640_src.replace(step_640_anchor, "    marks_to_seed = ATLAS_REBIRTH_MARKS  # ПОЛОМКА: различитель снят\n"),
            encoding="utf-8")
        db17p = tmp / "atlas-guard-17-poison.db"
        con17p = sqlite3.connect(str(db17p))
        con17p.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        con17p.execute("INSERT INTO meta(key,value) VALUES ('group_name','bite617poison')")
        con17p.execute("""CREATE TABLE phoenix_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section TEXT, body TEXT,
            body_chars INTEGER, saved_at TEXT, actor TEXT, reason TEXT, prev_chars INTEGER)""")
        con17p.execute("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT, note TEXT)")
        con17p.commit(); con17p.close()
        r17p = subprocess.run([sys.executable, str(step_640_poisoned), "--db", str(db17p)],
                              capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
        con17p = sqlite3.connect(str(db17p))
        n17p = con17p.execute("SELECT count(*) FROM role_rebirths").fetchone()[0]
        con17p.close()
        ok &= case("⑰ ПОЛОМКА (различитель контура снят в копии шага 20260905) ПРОВАЛИВАЕТ случай "
                  "⑰ — контур чужого имени получает все 18 отметок Atlas",
                  r17p.returncode == 0 and n17p == 18,
                  f"код {r17p.returncode} (ждём 0); role_rebirths {n17p} (ждём 18 — старый "
                  f"дефект #640 обязан вернуться)", differ=True)

        # ── ㉑ ШАГ БЕЗ ИЗМЕНЕНИЯ СХЕМЫ (schema_step_order.NOT_SCHEMA_STEPS, карточка #677, Э3)
        # лежит в migrations/ законно: сборка `mez` наверху назвала его строкой «ℹ️», отставшим
        # не сочла и голосом итога дала «🎉», а не «с отказами».
        # 🩸 Оплачено репетицией переноса в пакет 2026-10-05: шаг 20261005-local-paths-file
        # приехал в пакет без такого перечня, и свежий контур собирался «с отказами» — а ни
        # один случай этой приёмки голос итога ОСНОВНОЙ сборки не смотрел (① ищет только
        # «⛔ СБОРКА НЕ ПРИНЯТА»), так что поймала его не приёмка, а чтение вывода сборки.
        not_schema_step = "20261005-local-paths-file"
        # Шага нет в пакете (пакет до выпуска 05.10) — случай неприменим, а не пройден: строка
        # «➖ неприменим» говорит, что этим прогоном он не проверен.
        if (PACK / "scripts" / "migrations" / f"{not_schema_step}.py").exists():
            ok &= case("㉑ шаг без изменения схемы (NOT_SCHEMA_STEPS) не считается отставшим: "
                      "сборка называет его строкой «ℹ️» и отвечает «🎉», а не «с отказами»",
                      not_schema_step in out and "Шаги не-схемы" in out
                      and "НЕТ в schema_step_order.STEPS" not in out
                      and "🎉 Группа" in out and "собрана с отказами" not in out,
                      f"строка «ℹ️» с именем шага: "
                      f"{not_schema_step in out and 'Шаги не-схемы' in out}; "
                      f"предупреждение «НЕТ в STEPS»: {'НЕТ в schema_step_order.STEPS' in out} "
                      f"(ждём False); «🎉 Группа»: {'🎉 Группа' in out}; «с отказами»: "
                      f"{'собрана с отказами' in out} (ждём False)", differ=True)

            # ── ㉑ ПОЛОМКА: перечень NOT_SCHEMA_STEPS опустошён в копии пакета — шаг снова
            # «отставший», сборка «с отказами». Копия списка ВОССТАНАВЛИВАЕТСЯ сразу после сборки:
            # поломка ⑱ ниже портит тот же файл по-своему, и две причины в одном случае смешались бы.
            order_path21 = pack_633 / "scripts" / "schema_step_order.py"
            order_src21 = order_path21.read_text(encoding="utf-8")
            # перечень может нести несколько шагов и комментарии между ними: берём весь кортеж целиком
            m21 = re.search(r"NOT_SCHEMA_STEPS = \(\n.*?\n\)\n", order_src21, re.S)
            anchor21 = m21.group(0) if m21 else ""
            if not m21 or f'"{not_schema_step}"' not in anchor21 or order_src21.count(anchor21) != 1:
                stop_unrunnable(f"⛔ НЕ ЗАПУСТИЛАСЬ: перечень NOT_SCHEMA_STEPS с шагом «{not_schema_step}» "
                         "не найден дословно в schema_step_order.py — испытуемое изменилось, "
                         "поломка ㉑ бьёт мимо")
            order_path21.write_text(order_src21.replace(anchor21, "NOT_SCHEMA_STEPS = ()\n", 1),
                                    encoding="utf-8")
            mez21p = tmp / ".mezosync-677-not-schema-poison"
            try:
                r21p = subprocess.run(
                    [sys.executable, str(pack_633 / "scripts" / "init-group.py"),
                     "--name", "bite677notschema", "--path", str(mez21p), "--roles", "coord"],
                    capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
            finally:
                order_path21.write_text(order_src21, encoding="utf-8")
            out21p = (r21p.stdout or "") + (r21p.stderr or "")
            ok &= case("㉑ ПОЛОМКА (перечень NOT_SCHEMA_STEPS опустошён) ПРОВАЛИВАЕТ случай ㉑ — шаг "
                      "назван отставшим, сборка «с отказами»",
                      r21p.returncode == 0 and not_schema_step in out21p
                      and "НЕТ в schema_step_order.STEPS" in out21p
                      and "собрана с отказами" in out21p
                      and "Шаги не-схемы" not in out21p,
                      f"код сборки {r21p.returncode} (ждём 0 — отказ не fatal); предупреждение "
                      f"«НЕТ в STEPS»: {'НЕТ в schema_step_order.STEPS' in out21p}; голос «с "
                      f"отказами»: {'собрана с отказами' in out21p}; строка «ℹ️»: "
                      f"{'Шаги не-схемы' in out21p} (ждём False)", differ=True)
        else:
            print(f"➖ неприменим: в пакете нет шага «{not_schema_step}» (пакет до выпуска 05.10) — "
                  "случай ㉑ и его поломка этим прогоном не проверены, остальные случаи не задеты")

        # ── ⑱ список порядка (schema_step_order.STEPS) покрывает все файлы migrations/ новее
        # базовой отметки и наоборот (карточка #633) — голос итога основной сборки `mez`
        # проверяет случай ㉑ выше (до 05.10 здесь стояло «косвенно случаем ⑯», а ⑯ голоса
        # итога не смотрит);
        # здесь — ПРЯМАЯ поломка: один шаг убран из СПИСКА (файл на диске остаётся), и сборка
        # обязана и предупредить об этом громко, и не применить убранный шаг.
        # ⚖️ Убираем шаг ПОСЛЕ вехи v6 (20260913-role-rights-revoked-by), не один из шагов
        # ПОД вехой: убрать шаг из окна вехи 20260907-milestone-v6 попутно уронило бы саму
        # веху (её собственная сверка «набор шагов под отметкой» — не то, что тут проверяем)
        # и смешало бы две разные причины отказа в одном случае.
        order_path = pack_633 / "scripts" / "schema_step_order.py"
        order_src = order_path.read_text(encoding="utf-8")
        order_anchor = '    "20260913-role-rights-revoked-by",\n'
        if order_src.count(order_anchor) != 1:
            stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: строка «20260913-role-rights-revoked-by» не найдена "
                     "дословно в schema_step_order.py — испытуемое изменилось, поломка ⑱ бьёт мимо")
        order_path.write_text(order_src.replace(order_anchor, "", 1), encoding="utf-8")
        mez18p = tmp / ".mezosync-633-order-poison"
        r18p = subprocess.run(
            [sys.executable, str(pack_633 / "scripts" / "init-group.py"),
             "--name", "bite633orderpoison", "--path", str(mez18p), "--roles", "coord"],
            capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
        out18p = (r18p.stdout or "") + (r18p.stderr or "")
        applied18p = False
        if (mez18p / "mezosync.db").exists():
            con18p = sqlite3.connect(str(mez18p / "mezosync.db"))
            applied18p = bool(con18p.execute(
                "SELECT 1 FROM schema_migrations WHERE version='20260913-role-rights-revoked-by'"
            ).fetchone())
            con18p.close()
        ok &= case("⑱ ПОЛОМКА (шаг убран из schema_step_order.STEPS, файл на диске остался) "
                  "ПРОВАЛИВАЕТ случай ⑱ — громкое предупреждение с именем шага, сборка «с отказами», "
                  "убранный шаг НЕ применён",
                  r18p.returncode == 0 and "20260913-role-rights-revoked-by" in out18p
                  and "НЕТ в schema_step_order.STEPS" in out18p
                  and "собрана с отказами" in out18p and not applied18p,
                  f"код сборки {r18p.returncode} (ждём 0 — отказ не fatal); имя шага в выводе: "
                  f"{'20260913-role-rights-revoked-by' in out18p}; предупреждение в выводе: "
                  f"{'НЕТ в schema_step_order.STEPS' in out18p}; голос «с отказами»: "
                  f"{'собрана с отказами' in out18p}; шаг всё же применился вопреки поломке: "
                  f"{applied18p} (ждём False)", differ=True)

        # ── ⑲ шаг 20260915-foreign-rebirth-marks.py на КОПИИ базы с засеянными чужими
        # отметками (карточка #640 ②): 18 строк с автором tool:20260905-phoenix-history-
        # archive, ОДНА из них под переведённым именем вида COORD-A (случай AIA), плюс одна
        # СВОЯ отметка контура (source='rebirth-mark') — переносит РОВНО чужие 18, своя
        # остаётся, role_rebirths_foreign = 18.
        db19 = tmp / "foreign-marks-19.db"
        con19 = sqlite3.connect(str(db19))
        con19.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        con19.execute("INSERT INTO meta(key,value) VALUES ('group_name','bite619')")
        con19.execute("""CREATE TABLE phoenix_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section TEXT, body TEXT,
            body_chars INTEGER, saved_at TEXT, actor TEXT, reason TEXT, prev_chars INTEGER)""")
        con19.execute("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT, note TEXT)")
        con19.commit(); con19.close()
        step_905 = PACK / "scripts" / "migrations" / "20260905-phoenix-history-archive.py"
        step_915 = PACK / "scripts" / "migrations" / "20260915-foreign-rebirth-marks.py"
        subprocess.run([sys.executable, str(step_905), "--db", str(db19)],
                       capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
        con19 = sqlite3.connect(str(db19))
        foreign_roles_19 = [("CHROME", "2026-08-29 09:39:08"), ("CHROME", "2026-08-29 09:59:21"),
                            ("CHROME", "2026-08-30 21:59:37"), ("COORD-A", "2026-08-30 21:56:08"),
                            ("COORD-A", "2026-08-30 21:58:38"), ("CORE", "2026-08-29 10:43:06"),
                            ("CORE", "2026-08-30 21:59:08"), ("ING", "2026-08-30 22:04:47"),
                            ("OPSSRE", "2026-08-29 09:30:41"), ("OPSSRE", "2026-08-30 22:05:32"),
                            ("PROTO", "2026-08-30 09:54:19"), ("PROTO", "2026-08-30 22:33:19"),
                            ("RCC", "2026-08-30 22:01:49"), ("STUD", "2026-08-29 09:31:50"),
                            ("STUD", "2026-08-30 22:41:00"), ("TAXO", "2026-08-29 09:38:19"),
                            ("TAXO", "2026-08-29 09:50:34"), ("TAXO", "2026-08-30 22:03:26")]
        for role19, at19 in foreign_roles_19:
            con19.execute("INSERT INTO role_rebirths(role, at, source, noted_by) VALUES (?,?,?,?)",
                          (role19, at19, "transcript:seed19", "tool:20260905-phoenix-history-archive"))
        con19.execute("INSERT INTO role_rebirths(role, at, source, noted_by) VALUES (?,?,?,?)",
                      ("BITE619ROLE", "2026-09-10 08:00:00", "rebirth-mark", "BITE619ROLE"))
        con19.commit(); con19.close()
        r19 = subprocess.run([sys.executable, str(step_915), "--db", str(db19)],
                             capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
        con19 = sqlite3.connect(str(db19))
        n_foreign19 = con19.execute("SELECT count(*) FROM role_rebirths_foreign").fetchone()[0]
        own_left19 = con19.execute(
            "SELECT count(*) FROM role_rebirths WHERE source='rebirth-mark'").fetchone()[0]
        coord_a_moved19 = con19.execute(
            "SELECT count(*) FROM role_rebirths_foreign WHERE role='COORD-A'").fetchone()[0]
        con19.close()
        ok &= case("⑲ шаг 20260915 на копии базы с чужими отметками: переносит ровно 18 "
                  "(включая переведённое имя COORD-A), своя отметка остаётся",
                  r19.returncode == 0 and n_foreign19 == 18 and own_left19 == 1
                  and coord_a_moved19 == 2,
                  f"код {r19.returncode}; role_rebirths_foreign {n_foreign19} (ждём 18); "
                  f"своя отметка осталась: {own_left19} (ждём 1); COORD-A перенесено "
                  f"{coord_a_moved19} (ждём 2)", differ=True)

        # ── КОНТРОЛЬ ⑲ нарочной поломкой: различитель заменён С «автор + источник» НА «имя
        # роли из перечня ролей Atlas» — переведённая строка (COORD-A) под таким различителем
        # не считается чужой (её имени нет в перечне ролей Atlas) и остаётся на месте: вместо
        # 18 перенесётся только 16.
        db19p = tmp / "foreign-marks-19-poison.db"
        con19p = sqlite3.connect(str(db19p))
        con19p.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        con19p.execute("INSERT INTO meta(key,value) VALUES ('group_name','bite619poison')")
        con19p.execute("""CREATE TABLE phoenix_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT, section TEXT, body TEXT,
            body_chars INTEGER, saved_at TEXT, actor TEXT, reason TEXT, prev_chars INTEGER)""")
        con19p.execute("CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, applied_at TEXT, note TEXT)")
        con19p.commit(); con19p.close()
        subprocess.run([sys.executable, str(step_905), "--db", str(db19p)],
                       capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
        con19p = sqlite3.connect(str(db19p))
        for role19, at19 in foreign_roles_19:
            con19p.execute("INSERT INTO role_rebirths(role, at, source, noted_by) VALUES (?,?,?,?)",
                           (role19, at19, "transcript:seed19", "tool:20260905-phoenix-history-archive"))
        con19p.execute("INSERT INTO role_rebirths(role, at, source, noted_by) VALUES (?,?,?,?)",
                       ("BITE619ROLE", "2026-09-10 08:00:00", "rebirth-mark", "BITE619ROLE"))
        con19p.commit(); con19p.close()
        step_915_src = step_915.read_text(encoding="utf-8")
        step_915_anchor = (
            '    candidates = conn.execute(\n'
            '        "SELECT id, role, at, source, noted_by, noted_at FROM role_rebirths "\n'
            '        "WHERE noted_by = ? AND source LIKE ? ORDER BY role, at",\n'
            '        (FOREIGN_NOTED_BY, FOREIGN_SOURCE_LIKE)).fetchall()\n'
        )
        if step_915_src.count(step_915_anchor) != 1:
            stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: блок запроса candidates не найден дословно в "
                     "20260915-foreign-rebirth-marks.py — испытуемое изменилось, поломка ⑲ "
                     "бьёт мимо")
        atlas_role_names = ("CHROME", "COORD", "CORE", "ING", "OPSSRE", "PROTO", "RCC", "STUD", "TAXO")
        poisoned_query = (
            '    candidates = conn.execute(\n'
            '        "SELECT id, role, at, source, noted_by, noted_at FROM role_rebirths "\n'
            '        "WHERE role IN (' + ",".join(f"\'{r}\'" for r in atlas_role_names) + ') '
            'ORDER BY role, at").fetchall()  # ПОЛОМКА: различитель по имени роли\n'
        )
        step_915_poisoned = pack_633 / "scripts" / "migrations" / "20260915-foreign-rebirth-marks-by-role-name.py"
        step_915_poisoned.write_text(step_915_src.replace(step_915_anchor, poisoned_query, 1),
                                     encoding="utf-8")
        r19p = subprocess.run([sys.executable, str(step_915_poisoned), "--db", str(db19p)],
                              capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
        con19p = sqlite3.connect(str(db19p))
        n_foreign19p = con19p.execute("SELECT count(*) FROM role_rebirths_foreign").fetchone()[0]
        coord_a_moved19p = con19p.execute(
            "SELECT count(*) FROM role_rebirths_foreign WHERE role='COORD-A'").fetchone()[0]
        con19p.close()
        ok &= case("⑲ ПОЛОМКА (различитель по имени роли вместо автора/источника) ПРОВАЛИВАЕТ "
                  "случай ⑲ — переведённая строка COORD-A остаётся, перенесено 16, не 18",
                  r19p.returncode == 0 and n_foreign19p == 16 and coord_a_moved19p == 0,
                  f"код {r19p.returncode}; role_rebirths_foreign {n_foreign19p} (ждём 16 — "
                  f"COORD-A под этим различителем не считается чужой); COORD-A перенесено "
                  f"{coord_a_moved19p} (ждём 0)", differ=True)

        # ── ㉒ ДОСТАВКА ПРАВИЛ ДО ПОДСКАЗОК: слова шага сходятся с базой (М4 — находка OPSSRE,
        # записка #5840; Э6, карточка #680). Шаг 20260904-rule-skill-delivery в режиме
        # --fill-undecided печатал длину ПЛАНА как сделанное, а блок 6в сборки верил только
        # коду выхода: поломка «UPDATE … AND 0» давала код 0, «✅ проставлено yes: 56» и в базе
        # «не решено: 65» — полный набор этой приёмки (37 из 37) её не замечал.
        # Основная сборка `mez` наверху: шаг назвал «N из N по плану», сборка назвала разницу
        # по базе, и база с ней согласна.
        said22 = re.search(r"проставлено yes: (\d+) из (\d+) по плану", out)
        base22 = re.search(r"по базе 'yes' (\d+) → (\d+)", out)
        con22 = sqlite3.connect(str(mez / "mezosync.db"))
        yes22 = con22.execute("SELECT COUNT(*) FROM rules WHERE status='active' "
                              "AND skill_delivery='yes'").fetchone()[0]
        con22.close()
        ok &= case("㉒ доставка правил до подсказок: шаг называет «N из N по плану», сборка — "
                  "разницу по базе, и база с обоими согласна (М4, записка #5840)",
                  bool(said22 and base22) and said22.group(1) == said22.group(2)
                  and int(said22.group(1)) > 0
                  and int(base22.group(2)) - int(base22.group(1)) == int(said22.group(1))
                  and int(base22.group(2)) == yes22,
                  f"шаг: {said22.group(0) if said22 else 'строки «N из M по плану» НЕТ'}; сборка: "
                  f"{base22.group(0) if base22 else 'строки «по базе» НЕТ'}; в базе 'yes' у живых "
                  f"правил {yes22}", differ=True)

        # ── КОНТРОЛЬ ㉒ двумя нарочными поломками КОПИИ шага. Шаг подменяется в своей копии
        # пакета ПОД ТЕМ ЖЕ ИМЕНЕМ: сборка зовёт копию из каталога инструментов нового контура
        # по имени файла, другое имя она не позовёт.
        pack_696 = tmp / "pack-696"
        for name in ("rules", "schema", "scripts", "templates", "vnext"):
            copy_pack_subdir(PACK, name, pack_696)
        seed_wall(pack_696)
        step_696_path = pack_696 / "scripts" / "migrations" / "20260904-rule-skill-delivery.py"
        step_696_src = step_696_path.read_text(encoding="utf-8")
        step_696_update = '"WHERE rule_key=? AND skill_delivery IS NULL", (k,))\n'
        step_696_count = "        done += cur.rowcount\n"
        if step_696_src.count(step_696_update) != 1 or step_696_src.count(step_696_count) != 1:
            stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: условие правки или счёт задетых строк не найдены дословно "
                     "в 20260904-rule-skill-delivery.py — испытуемое изменилось, поломки ㉒ бьют мимо")
        update_missing = '"WHERE rule_key=? AND skill_delivery IS NULL AND 0", (k,))  # ПОЛОМКА\n'

        def build_696(label: str):
            mez696 = tmp / f".mezosync-696-{label}"
            r696 = subprocess.run(
                [sys.executable, str(pack_696 / "scripts" / "init-group.py"), "--name",
                 f"bite696{label}", "--path", str(mez696), "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300,
                env=mezo_stand.stand_env(tmp))
            return r696.returncode, (r696.stdout or "") + (r696.stderr or "")

        # (а) правка не задевает ни одной строки, шаг считает честно ⇒ шаг сам откатывает и
        #     выходит кодом 1, сборка останавливается и приводит его слова. Судим по словам
        #     ШАГА в выводе сборки: остановить сборку мог бы и её собственный сличитель, а
        #     здесь испытывается счёт шага.
        step_696_path.write_text(step_696_src.replace(step_696_update, update_missing, 1),
                                 encoding="utf-8")
        rc22a, out22a = build_696("miss")
        ok &= case("㉒ ПОЛОМКА (правка шага доставки не задевает строк) ПРОВАЛИВАЕТ случай ㉒ — шаг "
                  "откатывает и выходит кодом 1, сборка остановлена, «🎉» нет",
                  rc22a != 0 and "СБОРКА ОСТАНОВЛЕНА" in out22a and "(код 1)" in out22a
                  and "🔴 проставлено yes: 0 из" in out22a and "🎉 Группа" not in out22a,
                  f"код сборки {rc22a} (ждём ≠0); «СБОРКА ОСТАНОВЛЕНА»: "
                  f"{'СБОРКА ОСТАНОВЛЕНА' in out22a}; слова шага «🔴 проставлено yes: 0 из»: "
                  f"{'🔴 проставлено yes: 0 из' in out22a}; «🎉 Группа»: {'🎉 Группа' in out22a} "
                  f"(ждём False)", differ=True)

        # (б) прежний ЛЖИВЫЙ шаг: правка не задевает строк, а счёт берёт план (как до починки
        #     печать брала len(to_yes)) ⇒ шаг выходит кодом 0 и «56 из 56». Останавливает
        #     сборку только её собственное сличение с базой — его и испытываем.
        step_696_path.write_text(
            step_696_src.replace(step_696_update, update_missing, 1)
                        .replace(step_696_count, "        done += 1  # ПОЛОМКА: счёт по плану\n", 1),
            encoding="utf-8")
        rc22b, out22b = build_696("lie")
        ok &= case("㉒ ПОЛОМКА (шаг доставки печатает план как сделанное, код 0) ПРОВАЛИВАЕТ случай ㉒ — "
                  "сборка сличает слова шага с базой и останавливается",
                  rc22b != 0 and "его слова с базой не сходятся" in out22b
                  and "🎉 Группа" not in out22b,
                  f"код сборки {rc22b} (ждём ≠0); «слова с базой не сходятся»: "
                  f"{'его слова с базой не сходятся' in out22b}; «🎉 Группа»: "
                  f"{'🎉 Группа' in out22b} (ждём False) — без сличения сборка верила коду 0",
                  differ=True)
        step_696_path.write_text(step_696_src, encoding="utf-8")

        # ── ㉓ СТРУКТУРА СВЕЖЕГО КОНТУРА ПРОТИВ ЭТАЛОНА, НЕЗАВИСИМОГО ОТ ФАЙЛА БАЗОВОЙ СХЕМЫ
        # (М2 и М3 — находка OPSSRE при приёмке карточки #696, записка #5840; Э6, карточка #680).
        # С подъёмом базы до v6 таблицы и индексы шагов до отметки v6 лежат в mezosync_v6.sql
        # статикой, а сами шаги сборка не применяет. Объект, выпавший из этого файла, сборка не
        # замечала: код 0, «🎉», полный набор этой приёмки 37 из 37 (поломки М2 — из файла убрана
        # hint_seen, М3 — убран idx_addressee_msg). Эталон — прежний файл схемы и шаги, вошедшие
        # в базу (folded_schema_reference): каждый их объект обязан быть в контуре `mez`.
        ref23, prev23, steps23 = folded_schema_reference(PACK)
        if not ref23:
            stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: эталона ㉓ нет — у пакета меньше двух файлов схемы или разбор "
                     "не нашёл ни одного объекта; случай ничего не различал бы")
        miss23 = missing_schema_objects(mez / "mezosync.db", ref23)
        ok &= case("㉓ свежий контур несёт каждую таблицу и индекс прежней базовой схемы и шагов, "
                  "вошедших в базу (М2/М3, записка #5840)",
                  not miss23,
                  f"эталон: {prev23} и шагов {steps23} — имён {len(ref23)}; в контуре не хватает: "
                  f"{describe_objects(miss23)} (ждём «ничего»)", differ=True)

        # ── КОНТРОЛЬ ㉓ тремя нарочными поломками КОПИИ самого свежего файла схемы: из него
        # убирается таблица (М2), затем индекс (М3), затем таблица, которой нет ни в одном шаге.
        # Эталон берётся из ТОЙ ЖЕ копии пакета, что собирала контур: прежний файл схемы и шаги
        # в ней целы, поэтому пропажа видна. Объекты М2 и М3 эталон знает ещё и из шагов — они
        # не различают, какой файл схемы взят в эталон; третья поломка различает: её объект
        # эталон знает ТОЛЬКО из прежнего файла схемы (приёмка COORD, записка #5898).
        pack_m23 = tmp / "pack-m23"
        for name in ("rules", "schema", "scripts", "templates", "vnext"):
            copy_pack_subdir(PACK, name, pack_m23)
        seed_wall(pack_m23)
        base23_path = sorted((pack_m23 / "schema").glob("mezosync_v*.sql"), key=schema_file_number)[-1]
        base23_src = base23_path.read_text(encoding="utf-8")
        cuts23 = (  # (вид, имя, что вырезать, объект ТОЛЬКО прежнего файла схемы)
            ("table", "hint_seen",
             re.compile(r"CREATE TABLE IF NOT EXISTS hint_seen \(.*?\n\);\n", re.S), False),
            ("index", "idx_addressee_msg",
             re.compile(r"CREATE INDEX IF NOT EXISTS idx_addressee_msg\b[^\n]*\n"), False),
            ("table", "bridge_reviewed",
             re.compile(r"CREATE TABLE IF NOT EXISTS bridge_reviewed \([^\n]*\n"), True),
        )
        steps_text23 = "\n".join(p.read_text(encoding="utf-8") for p in
                                 sorted((pack_m23 / "scripts" / "migrations").glob("*.py")))
        for kind23, name23, cut23, prev_only23 in cuts23:
            if len(cut23.findall(base23_src)) != 1 or (kind23, name23) not in ref23:
                stop_unrunnable(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kind23} {name23} не найден ровно один раз в "
                         f"{base23_path.name} или его нет в эталоне ㉓ — испытуемое изменилось, "
                         "поломки ㉓ бьют мимо")
            if prev_only23 and re.search(rf"\b{name23}\b", steps_text23):
                stop_unrunnable(f"⛔ НЕ ЗАПУСТИЛАСЬ: {kind23} {name23} назван в файле шага migrations/ — "
                         "третья поломка ㉓ больше не различает, какой файл схемы взят в эталон; "
                         "нужен другой объект, которого нет ни в одном шаге")
        for n23, (kind23, name23, cut23, prev_only23) in enumerate(cuts23, 1):
            base23_path.write_text(cut23.sub("", base23_src, count=1), encoding="utf-8")
            # свой каталог и своё имя группы у каждой поломки: две из трёх режут таблицу
            mez23p = tmp / f".mezosync-m23-{n23}-{name23}"
            r23p = subprocess.run(
                [sys.executable, str(pack_m23 / "scripts" / "init-group.py"), "--name",
                 f"bitem23c{n23}", "--path", str(mez23p), "--roles", "coord"],
                capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
            ref23p, _, _ = folded_schema_reference(pack_m23)
            miss23p = (missing_schema_objects(mez23p / "mezosync.db", ref23p)
                       if (mez23p / "mezosync.db").exists() else None)
            what23 = "таблица" if kind23 == "table" else "индекс"
            only23 = ("; её нет ни в одном шаге — эталон знает её только из прежнего файла схемы"
                      if prev_only23 else "")
            ok &= case(f"㉓ ПОЛОМКА (из {base23_path.name} убран{'а' if kind23 == 'table' else ''} "
                      f"{what23} {name23}{only23}) ПРОВАЛИВАЕТ случай ㉓ — недостача названа ровно этим именем",
                      miss23p == {(kind23, name23)},
                      f"код сборки {r23p.returncode} (сама сборка пропажи не замечает — затем случай и "
                      f"нужен); в контуре не хватает: "
                      f"{describe_objects(miss23p) if miss23p is not None else 'базы нет'} "
                      f"(ждём ровно {kind23} {name23})", differ=True)
        base23_path.write_text(base23_src, encoding="utf-8")

        # ── КОНТРОЛЬ ⑬б нарочной поломкой: копия init-group.py молчит о том, что hook не поставлены
        quiet_src = (pack_m23 / "scripts" / "init-group.py").read_text(encoding="utf-8")
        quiet_anchor = '        print(f"  ℹ️ hook контура не поставлены: каталог зовётся '
        if quiet_src.count(quiet_anchor) != 1:
            stop_unrunnable("⛔ НЕ ЗАПУСТИЛАСЬ: строка о непоставленных hook не найдена дословно в "
                     "init-group.py — испытуемое изменилось, поломка ⑬б бьёт мимо")
        quiet = pack_m23 / "scripts" / "init-group-quiet-hooks.py"
        quiet.write_text(quiet_src.replace(quiet_anchor, '        str(f"'), encoding="utf-8")
        mez_q = tmp / ".mezosync-quiet-hooks"
        r_q = subprocess.run([sys.executable, str(quiet), "--name", "bitequiet", "--path", str(mez_q), "--roles", "coord"],
                             capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
        out_q = (r_q.stdout or "") + (r_q.stderr or "")
        ok &= case("⑬б ПОЛОМКА (сборка молчит о непоставленных hook) ПРОВАЛИВАЕТ случай ⑬б — причина не названа",
                  r_q.returncode == 0 and "🎉 Группа" in out_q and not told_hooks_not_placed(out_q, mez_q),
                  f"код {r_q.returncode}; о hook сказано: {told_hooks_not_placed(out_q, mez_q)} (ждём False)", differ=True)

    finally:
        mezo_stand.release(tmp)  # уборка отложена до исхода прогона

    print()
    print(f"{'✅ СБОРКА КОНТУРА ПРИНЯТА' if ok else '🔴 СБОРКА НЕ ПРИНЯТА'} — случаев {CASES},"
          f" различающих {DIFFER}; каждый случай — ЖИВОЙ дефект первой честной сборки")
    print("⚖️ ГРАНИЦА: приёмка судит СБОРКУ и стартовые правила НА МЕХАНИЗМ (не учат ли"
          " снятому — с 10.08 это её случаи ⑦⑧). СМЫСЛОВУЮ полноту правил шаблона она"
          " НЕ судит — это кураторская работа (#125), там приватность.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(mezo_stand.finish(main()))
